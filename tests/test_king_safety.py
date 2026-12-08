import chess
from src.geometry.king_safety import KingSafetyAnalyzer

def test_king_shield_starting_position():
    board = chess.Board()
    shield_w = KingSafetyAnalyzer.get_shield_pawn_count(board, chess.WHITE)
    assert shield_w == 3

def test_king_shield_degradation():
    # White king castled kingside, g2 pawn pushed to g4
    fen = "rnbq1rk1/pppppppp/8/8/6P1/5P2/PPPP3P/RNBQ1RK1 w - - 0 1"
    board = chess.Board(fen)
    shield_w = KingSafetyAnalyzer.get_shield_pawn_count(board, chess.WHITE)
    assert shield_w < 3

def test_back_rank_weak():
    # White king on g1 boxed in by its own pawns on f2/g2/h2, no rook/queen nearby - classic back-rank weakness
    fen = "6k1/8/8/8/8/8/5PPP/6K1 w - - 0 1"
    board = chess.Board(fen)
    assert KingSafetyAnalyzer.is_back_rank_weak(board, chess.WHITE) is True

def test_back_rank_not_weak_with_luft():
    # Same shield, but h2 pawn advanced to h3 giving the king luft on h2
    fen = "6k1/8/8/8/8/7P/5PP1/6K1 w - - 0 1"
    board = chess.Board(fen)
    assert KingSafetyAnalyzer.is_back_rank_weak(board, chess.WHITE) is False

def test_castling_rights():
    board = chess.Board()
    assert KingSafetyAnalyzer.has_castling_rights(board, chess.WHITE) is True

    # No castling rights left for White
    fen = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w kq - 0 1"
    board2 = chess.Board(fen)
    assert KingSafetyAnalyzer.has_castling_rights(board2, chess.WHITE) is False
