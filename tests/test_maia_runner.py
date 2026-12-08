import chess
from src.maia.maia_runner import MaiaRunner

def test_knight_development_beats_rim_knight_move():
    board = chess.Board()
    probs = MaiaRunner()._heuristic_policy(board)
    assert probs["Nf3"] > probs["Nh3"]
    assert probs["Nc3"] > probs["Na3"]

def test_bishop_development_is_rewarded():
    # After 1. e4 e5 2. Nf3 Nc6, White's bishop can develop from f1
    fen = "r1bqkbnr/pppp1ppp/2n5/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R w KQkq - 2 3"
    board = chess.Board(fen)
    probs = MaiaRunner()._heuristic_policy(board)
    quiet_pawn_moves = [san for san in probs if san in ("h3", "g3", "a3")]
    assert probs["Bc4"] > probs[quiet_pawn_moves[0]]

def test_capture_weight_uses_real_piece_values_not_enum_ordinal():
    # A knight and a bishop are equal real material value (3 each), but chess.PieceType
    # enum ordinals differ (KNIGHT=2, BISHOP=3). A White pawn on c2 can capture either
    # one; both captures must be weighted equally under real piece values.
    fen = "4k3/8/8/8/8/1n1b4/2P5/4K3 w - - 0 1"
    board = chess.Board(fen)
    probs = MaiaRunner()._heuristic_policy(board)
    assert probs["cxb3"] == probs["cxd3"]

def test_en_passant_is_weighted_as_a_capture():
    fen = "4k3/8/8/8/3pP3/8/8/4K3 b - e3 0 1"
    board = chess.Board(fen)
    probs = MaiaRunner()._heuristic_policy(board)
    non_capture_king_moves = [san for san in probs if san.startswith("K")]
    assert probs["dxe3"] > probs[non_capture_king_moves[0]]
