import chess
from src.geometry.feature_extractor import FeatureExtractor

def test_feature_extractor_pawn_push():
    fen_before = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
    fen_after = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1"
    move_uci = "e2e4"

    deltas = FeatureExtractor.extract_deltas(fen_before, fen_after, move_uci)
    assert deltas.activity_deltas.center_control_delta > 0
    assert deltas.pawn_deltas.islands_delta == 0
    assert deltas.piece_placement_deltas.bishop_pair_gained is False
    assert deltas.piece_placement_deltas.rooks_on_seventh_delta == 0
