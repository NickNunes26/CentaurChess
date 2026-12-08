from src.pipeline.json_synthesizer import JSONSynthesizer
from src.schema.diagnostic_payload import MoveKind, HumanMoveDistribution
from src.schema.engine_payload import EngineEvaluation
from src.schema.feature_payload import FeatureDeltaVector

FEN_BEFORE = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
FEN_AFTER = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1"

def _human_dist():
    return HumanMoveDistribution(fen=FEN_BEFORE, played_move_san="e4")

def _synthesize(is_white: bool, depth_delta_cp: int) -> MoveKind:
    engine_eval = EngineEvaluation(
        fen=FEN_AFTER,
        depth=20,
        score_cp=depth_delta_cp,
        best_move="e7e5",
        best_move_san="e5",
        shallow_eval_cp=0,
        depth_delta_cp=depth_delta_cp
    )
    payload = JSONSynthesizer.synthesize(
        move_number=1,
        is_white=is_white,
        played_move_san="e4",
        played_move_uci="e2e4",
        fen_before=FEN_BEFORE,
        fen_after=FEN_AFTER,
        eval_before_cp=0,
        eval_after_cp=20,  # small positive swing, avoids the swing-only classification branches
        engine_eval=engine_eval,
        human_dist=_human_dist(),
        feature_deltas=FeatureDeltaVector(),
        best_move_uci=None,
        best_move_san=None
    )
    return payload.classification

def test_shallow_vs_deep_difference_does_not_change_the_label():
    assert _synthesize(is_white=True, depth_delta_cp=-80) == MoveKind.NORMAL
    assert _synthesize(is_white=False, depth_delta_cp=80) == MoveKind.NORMAL
