"""
Finds moments that matter even when the evaluation does not move:
- critical: only one move holds the position, and players are unlikely to find it
- only move: only one move holds the position, but it is an easy one to find
- brilliant: a sound, surprising move that gives up material
"""
import math
from typing import List, Optional
import chess
from .tactics import PIECE_VALUES
from ..schema.diagnostic_payload import CriticalMoment, HumanMoveDistribution, MomentKind
from ..schema.engine_payload import MultiPVLine
from ..schema.score import to_cp

# Thresholds are first guesses and need tuning against known positions
ONLY_MOVE_GAP = 0.15    # winning-chance lost by playing the second-best move
HARD_TO_FIND = 0.15     # Maia probability below this counts as hard to find
SOUND_LOSS = 0.03       # a move this close to the best one is sound
SACRIFICE_PAWNS = 2     # net material offered


def win_chance(cp: float) -> float:
    """Side-to-move winning chance (0..1), using the logistic curve published by Lichess."""
    return 1.0 / (1.0 + math.exp(-0.00368208 * max(-10000.0, min(10000.0, cp))))


def _exchange_gain(board: chess.Board, square: chess.Square) -> int:
    """Material the side to move can win by capturing on `square` (0 if capturing doesn't pay)."""
    captures = [m for m in board.legal_moves if m.to_square == square and board.is_capture(m)]
    if not captures:
        return 0
    move = min(captures, key=lambda m: PIECE_VALUES[board.piece_type_at(m.from_square)])
    victim = board.piece_type_at(square)
    if victim is None:
        return 0
    after = board.copy(stack=False)
    after.push(move)
    return max(0, PIECE_VALUES[victim] - _exchange_gain(after, square))


def material_offered(board: chess.Board, move: chess.Move) -> int:
    """Net pawns the opponent can win on the destination square after `move`."""
    captured = board.piece_type_at(move.to_square)
    taken = PIECE_VALUES[captured] if captured else (1 if board.is_en_passant(move) else 0)
    after = board.copy(stack=False)
    after.push(move)
    return _exchange_gain(after, move.to_square) - taken


def detect(
    board_before: chess.Board,
    played_move: chess.Move,
    lines_before: List[MultiPVLine],
    human: HumanMoveDistribution,
    played_win_chance: float,
) -> Optional[CriticalMoment]:
    """`lines_before` and `played_win_chance` are from the mover's point of view."""
    lines = [l for l in lines_before if l.pv_moves and (l.score_cp is not None or l.mate_in is not None)]
    if not lines:
        return None
    best = chess.Move.from_uci(lines[0].pv_moves[0])
    best_chance = win_chance(to_cp(lines[0].score_cp, lines[0].mate_in))
    gap = 0.0
    if len(lines) > 1:
        gap = best_chance - win_chance(to_cp(lines[1].score_cp, lines[1].mate_in))

    best_san = board_before.san(best)
    played_san = board_before.san(played_move)
    found = played_move == best

    def build(kind: MomentKind, san: str) -> CriticalMoment:
        return CriticalMoment(
            kind=kind,
            key_move_san=san,
            found=found or kind == MomentKind.BRILLIANT,
            human_probability=human.move_probabilities.get(san),
            second_best_gap=round(gap, 3),
        )

    played_prob = human.move_probabilities.get(played_san)
    sound = found or best_chance - played_win_chance <= SOUND_LOSS
    if (sound and played_prob is not None and played_prob < HARD_TO_FIND
            and material_offered(board_before, played_move) >= SACRIFICE_PAWNS):
        return build(MomentKind.BRILLIANT, played_san)

    if gap >= ONLY_MOVE_GAP:
        prob = human.move_probabilities.get(best_san)
        hard = prob is not None and prob < HARD_TO_FIND
        return build(MomentKind.CRITICAL if hard else MomentKind.ONLY_MOVE, best_san)
    return None
