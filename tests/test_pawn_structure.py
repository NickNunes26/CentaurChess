import chess
from src.geometry.pawn_structure import PawnStructureAnalyzer

def test_pawn_islands_starting_position():
    board = chess.Board()
    islands_w = PawnStructureAnalyzer.count_islands(board, chess.WHITE)
    islands_b = PawnStructureAnalyzer.count_islands(board, chess.BLACK)
    assert islands_w == 1
    assert islands_b == 1

def test_isolated_pawn():
    # Position with isolated White d4 pawn (no pawns on c or e files)
    fen = "rnbqkbnr/pppp1ppp/8/8/3P4/8/P3PPPP/RNBQKBNR w KQkq - 0 1"
    board = chess.Board(fen)
    iso = PawnStructureAnalyzer.count_isolated_pawns(board, chess.WHITE)
    assert iso == 1

def test_doubled_pawns():
    # Position with doubled White c3 and c4 pawns
    fen = "rnbqkbnr/pppppppp/8/8/2P5/2P5/PP1PPPPP/RNBQKBNR w KQkq - 0 1"
    board = chess.Board(fen)
    doubled = PawnStructureAnalyzer.count_doubled_pawns(board, chess.WHITE)
    assert doubled == 1

def test_pawn_chain_and_base():
    # White pawns c4-d5 form a chain: c4 defends d5, c4 is undefended (the base)
    fen = "4k3/8/8/3P4/2P5/8/8/4K3 w - - 0 1"
    board = chess.Board(fen)
    chain_count = PawnStructureAnalyzer.count_chain_pawns(board, chess.WHITE)
    assert chain_count == 1  # d5 is defended by c4

    bases = PawnStructureAnalyzer.find_chain_bases(board, chess.WHITE)
    assert bases == ["c4"]
