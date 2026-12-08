import chess
from src.geometry.opportunity_analyzer import OpportunityAnalyzer

def test_missed_hanging_piece_capture():
    # Position after 3... Nd4 where Knight on d4 is attacked by White Bishop on b2
    fen_before = "rn1qkbnr/ppp1pppp/8/1P6/3n4/8/PBPPPPPP/RN1QKBNR w KQkq - 1 4"
    board_before = chess.Board(fen_before)
    played_move = chess.Move.from_uci("e2e3")  # White played e3 instead of Bxd4
    best_move_uci = "b2d4"  # Bxd4
    best_move_san = "Bxd4"
    player_swing_cp = -368.0

    drivers = OpportunityAnalyzer.analyze_missed_opportunity(
        board_before=board_before,
        played_move=played_move,
        best_move_uci=best_move_uci,
        best_move_san=best_move_san,
        player_swing_cp=player_swing_cp
    )

    assert len(drivers) > 0
    assert "Bxd4" in drivers[0] and "Knight" in drivers[0]

def test_hanging_piece_left_exposed():
    fen_before = "rn1qkbnr/ppp1pppp/8/1P6/3n4/4P3/PB1P1PPP/RN1QKBNR b KQkq - 0 4"
    board_before = chess.Board(fen_before)
    played_move = chess.Move.from_uci("d4b5")  # Black played Nxb5 leaving Knight undefended
    best_move_uci = "d4e6"
    best_move_san = "Ne6"
    player_swing_cp = -335.0

    drivers = OpportunityAnalyzer.analyze_missed_opportunity(
        board_before=board_before,
        played_move=played_move,
        best_move_uci=best_move_uci,
        best_move_san=best_move_san,
        player_swing_cp=player_swing_cp
    )

    assert any("Hanging Piece Left Exposed" in d for d in drivers)

