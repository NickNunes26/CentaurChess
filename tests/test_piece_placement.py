import chess
from src.geometry.piece_placement import PiecePlacementAnalyzer

def test_rook_on_seventh_rank():
    # White rook on a7 (seventh rank relative to White)
    fen = "4k3/R7/8/8/8/8/8/4K3 w - - 0 1"
    board = chess.Board(fen)
    assert PiecePlacementAnalyzer.count_rooks_on_seventh(board, chess.WHITE) == 1

def test_bishop_pair():
    board = chess.Board()
    assert PiecePlacementAnalyzer.has_bishop_pair(board, chess.WHITE) is True

    # Remove one White bishop
    board.remove_piece_at(chess.C1)
    assert PiecePlacementAnalyzer.has_bishop_pair(board, chess.WHITE) is False

def test_rook_open_and_semi_open_files():
    # White rooks on d1 (d-file has no pawns at all: open) and e1 (Black pawn on e2,
    # no White pawn on e-file: semi-open)
    fen = "4k3/8/8/8/8/8/4p3/K2RR3 w - - 0 1"
    board = chess.Board(fen)
    open_count, semi_count = PiecePlacementAnalyzer.count_rooks_on_open_files(board, chess.WHITE)
    assert open_count == 1
    assert semi_count == 1
