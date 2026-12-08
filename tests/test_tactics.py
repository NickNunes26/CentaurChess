import chess
from src.geometry.tactics import TacticalMotifAnalyzer

def test_pin_detection():
    # White bishop on b5 pinning Black knight on c6 to Black king on e8 (open diagonal)
    fen = "r1bqkbnr/ppp2ppp/2n5/1B2p3/4P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 0 1"
    board = chess.Board(fen)
    pins = TacticalMotifAnalyzer.find_pins(board, chess.BLACK)
    assert len(pins) >= 1
    assert any(p.target_square == "c6" for p in pins)

def test_fork_detection():
    # White knight on c7 forking king on e8 and rook on a8
    fen = "r3kbnr/ppNppppp/8/8/4P3/8/PPPP1PPP/R1BQKBNR b KQkq - 0 1"
    board = chess.Board(fen)
    forks = TacticalMotifAnalyzer.find_forks(board, chess.WHITE)
    assert len(forks) >= 1
    assert any(f.source_square == "c7" for f in forks)
