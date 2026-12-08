import chess
from typing import Dict, Optional
from ..schema.diagnostic_payload import HumanMoveDistribution
from ..geometry.tactics import PIECE_VALUES
from .lc0_runner import Lc0Runner

KNIGHT_HOME_SQUARES = {chess.WHITE: (chess.B1, chess.G1), chess.BLACK: (chess.B8, chess.G8)}
BISHOP_HOME_SQUARES = {chess.WHITE: (chess.C1, chess.F1), chess.BLACK: (chess.C8, chess.F8)}
RIM_FILES = (0, 7)  # a-file, h-file

class MaiaRunner:
    """
    Evaluates human move probability distributions using a real Maia network (via Lc0)
    when an `Lc0Runner` is supplied, or a human-intuition heuristic model as a graceful
    fallback when Lc0/Maia weights aren't available.
    """

    def __init__(self, lc0_runner: Optional[Lc0Runner] = None):
        self.lc0_runner = lc0_runner
        self.has_lc0 = lc0_runner is not None

    async def evaluate_position(self, fen: str, played_move_san: str) -> HumanMoveDistribution:
        board = chess.Board(fen)
        legal_moves = list(board.legal_moves)

        if not legal_moves:
            return HumanMoveDistribution(
                fen=fen,
                played_move_san=played_move_san,
                move_probabilities={},
                played_move_rank=1,
                played_move_prob=1.0,
                top_human_move_san=played_move_san,
                top_human_move_prob=1.0,
                intuition_classification="Standard"
            )

        probs: Dict[str, float] = {}

        if self.has_lc0:
            # Lc0 / Maia evaluation path
            probs = await self._run_lc0_policy(fen)
        else:
            # Fallback heuristic human-intuition distribution model
            probs = self._heuristic_policy(board)

        # Ensure played move exists in SAN
        top_move_san = max(probs.keys(), key=lambda k: probs[k]) if probs else played_move_san
        top_prob = probs.get(top_move_san, 0.0)

        # Sort moves by probability
        sorted_moves = sorted(probs.items(), key=lambda item: item[1], reverse=True)
        move_ranks = {move_san: rank + 1 for rank, (move_san, _) in enumerate(sorted_moves)}

        played_rank = move_ranks.get(played_move_san, len(sorted_moves))
        played_prob = probs.get(played_move_san, 0.01)

        # Classify intuition vs calculation
        if played_rank == 1 or played_prob >= 0.35:
            classification = "Natural / Intuitive"
        elif played_rank <= 3 or played_prob >= 0.15:
            classification = "Calculated / Natural Option"
        else:
            classification = "Counter-Intuitive / Engine-Only"

        return HumanMoveDistribution(
            fen=fen,
            played_move_san=played_move_san,
            move_probabilities=probs,
            played_move_rank=played_rank,
            played_move_prob=played_prob,
            top_human_move_san=top_move_san,
            top_human_move_prob=top_prob,
            intuition_classification=classification
        )

    async def _run_lc0_policy(self, fen: str) -> Dict[str, float]:
        """Invokes Lc0 with Maia network weights to fetch the real policy distribution."""
        assert self.lc0_runner is not None
        board = chess.Board(fen)

        uci_policy = await self.lc0_runner.get_move_policy(fen)
        san_policy: Dict[str, float] = {}
        for move_uci, prob in uci_policy.items():
            move = chess.Move.from_uci(move_uci)
            san_policy[board.san(move)] = prob

        # Graceful fallback if lc0 produced no usable policy lines for this position
        return san_policy if san_policy else self._heuristic_policy(board)

    def _heuristic_policy(self, board: chess.Board) -> Dict[str, float]:
        """
        Computes a human move probability distribution based on chess intuition:
        - Captures, checks, threats, and forward pawn pushes have higher weights.
        - Quiet backward moves have lower weights.
        """
        scores: Dict[str, float] = {}
        total_score = 0.0
        color = board.turn

        for move in board.legal_moves:
            san = board.san(move)
            weight = 1.0

            # 1. Checks are highly intuitive for humans
            if board.gives_check(move):
                weight += 4.0

            # 2. Captures are highly attractive to human eyes
            if board.is_capture(move):
                if board.is_en_passant(move):
                    weight += 3.0  # pawn takes pawn, no material value difference
                else:
                    captured_piece = board.piece_at(move.to_square)
                    attacker_piece = board.piece_at(move.from_square)
                    if captured_piece and attacker_piece:
                        val_diff = PIECE_VALUES[captured_piece.piece_type] - PIECE_VALUES[attacker_piece.piece_type]
                        weight += 3.0 + max(0, val_diff)
                    else:
                        weight += 3.0

            # 3. Castling is very natural
            if board.is_castling(move):
                weight += 5.0

            # 4. Center pawn pushes e4/d4/e5/d5
            to_sq = chess.square_name(move.to_square)
            if to_sq in ["e4", "d4", "e5", "d5"]:
                weight += 2.5

            # 5. Piece development in opening - only rewarded if landing off the rim
            moved_piece = board.piece_at(move.from_square)
            if moved_piece:
                to_file = chess.square_file(move.to_square)
                if moved_piece.piece_type == chess.KNIGHT and move.from_square in KNIGHT_HOME_SQUARES[color]:
                    if to_file not in RIM_FILES:
                        weight += 2.0
                elif moved_piece.piece_type == chess.BISHOP and move.from_square in BISHOP_HOME_SQUARES[color]:
                    weight += 2.0

            scores[san] = weight
            total_score += weight

        # Normalize to probability distribution
        return {san: round(w / total_score, 4) for san, w in scores.items()}
