import chess
from .pawn_structure import PawnStructureAnalyzer
from .square_weakness import SquareWeaknessAnalyzer
from .king_safety import KingSafetyAnalyzer
from .piece_activity import PieceActivityAnalyzer
from .piece_placement import PiecePlacementAnalyzer
from .tactics import TacticalMotifAnalyzer
from ..schema.feature_payload import FeatureDeltaVector

class FeatureExtractor:
    """
    Deterministic delta calculation engine comparing Position A (before move)
    and Position B (after move).
    """

    @classmethod
    def extract_deltas(cls, fen_before: str, fen_after: str, move_uci: str) -> FeatureDeltaVector:
        board_before = chess.Board(fen_before)
        board_after = chess.Board(fen_after)
        
        move = chess.Move.from_uci(move_uci)
        color = board_before.turn

        pawn_deltas = PawnStructureAnalyzer.compute_delta(board_before, board_after, move, color)
        square_deltas = SquareWeaknessAnalyzer.compute_delta(board_before, board_after, color)
        king_deltas = KingSafetyAnalyzer.compute_delta(board_before, board_after, color)
        activity_deltas = PieceActivityAnalyzer.compute_delta(board_before, board_after, color)
        placement_deltas = PiecePlacementAnalyzer.compute_delta(board_before, board_after, color)
        tactical_triggers = TacticalMotifAnalyzer.compute_triggers(board_before, board_after, color)

        return FeatureDeltaVector(
            pawn_deltas=pawn_deltas,
            king_safety_deltas=king_deltas,
            square_weakness_deltas=square_deltas,
            activity_deltas=activity_deltas,
            piece_placement_deltas=placement_deltas,
            tactical_triggers=tactical_triggers
        )
