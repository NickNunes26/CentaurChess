import chess
from src.geometry.critical_moment import detect, material_offered
from src.schema.diagnostic_payload import HumanMoveDistribution, MomentKind
from src.schema.engine_payload import MultiPVLine

# Levitsky - Marshall, before 23...Qg3
MARSHALL = "5rk1/pp4pp/4p3/2R3Q1/3n4/2q4r/P1P2PPP/5RK1 b - - 1 23"


def _lines(*moves):
    return [MultiPVLine(pv_rank=i, score_cp=cp, pv_moves=[uci]) for i, (uci, cp) in enumerate(moves, 1)]


def _human(probs):
    return HumanMoveDistribution(fen="", played_move_san="", move_probabilities=probs)


def _detect(fen, uci, lines, probs, chance=0.5):
    return detect(chess.Board(fen), chess.Move.from_uci(uci), lines, _human(probs), chance)


def test_queen_offer_is_a_sacrifice():
    assert material_offered(chess.Board(MARSHALL), chess.Move.from_uci("c3g3")) >= 8


def test_equal_trade_is_not_a_sacrifice():
    board = chess.Board("4k3/8/3p4/4p3/8/5N2/8/4K3 w - - 0 1")
    assert material_offered(board, chess.Move.from_uci("f3e5")) == 2  # knight for a pawn
    board = chess.Board("4k3/8/3p4/4n3/8/5N2/8/4K3 w - - 0 1")
    assert material_offered(board, chess.Move.from_uci("f3e5")) == 0


def test_sound_surprising_sacrifice_is_brilliant():
    moment = _detect(MARSHALL, "c3g3", _lines(("c3g3", 900), ("d4e2", 800)), {"Qg3": 0.02}, 0.96)
    assert moment.kind == MomentKind.BRILLIANT


def test_hard_only_move_is_critical_even_when_missed():
    moment = _detect(chess.STARTING_FEN, "a2a3", _lines(("e2e4", 0), ("d2d4", -200)), {"e4": 0.05})
    assert (moment.kind, moment.key_move_san, moment.found) == (MomentKind.CRITICAL, "e4", False)


def test_obvious_only_move_is_not_critical():
    moment = _detect(chess.STARTING_FEN, "e2e4", _lines(("e2e4", 0), ("d2d4", -200)), {"e4": 0.8})
    assert moment.kind == MomentKind.ONLY_MOVE


def test_several_good_moves_is_quiet():
    assert _detect(chess.STARTING_FEN, "e2e4", _lines(("e2e4", 20), ("d2d4", 15)), {"e4": 0.5}) is None


def test_large_gap_in_a_won_position_is_quiet():
    assert _detect(chess.STARTING_FEN, "e2e4", _lines(("e2e4", 900), ("d2d4", 700)), {"e4": 0.5}) is None
