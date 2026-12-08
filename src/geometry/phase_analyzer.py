import chess
from ..schema.score import format_eval
from .pawn_structure import PawnStructureAnalyzer
from .king_safety import KingSafetyAnalyzer
from .piece_activity import PieceActivityAnalyzer

class PhaseAnalyzer:
    """
    Analyzes game phase (Opening, Middlegame, Endgame) based on non-pawn material
    and piece development state, and provides detailed FEN evaluation formatting.
    """

    @staticmethod
    def get_non_pawn_material(board: chess.Board) -> int:
        piece_values = {
            chess.QUEEN: 9,
            chess.ROOK: 5,
            chess.BISHOP: 3,
            chess.KNIGHT: 3,
        }
        total = 0
        for piece_type, val in piece_values.items():
            total += len(board.pieces(piece_type, chess.WHITE)) * val
            total += len(board.pieces(piece_type, chess.BLACK)) * val
        return total

    @classmethod
    def detect_phase(cls, board: chess.Board, move_number: int) -> str:
        non_pawn_mat = cls.get_non_pawn_material(board)
        
        # Endgame: total non-pawn material <= 14 (e.g. Queens traded off + one minor piece left)
        if non_pawn_mat <= 14:
            return "Endgame"
        
        # Check minor piece development on home rank
        home_minors_w = len(board.pieces(chess.KNIGHT, chess.WHITE) & chess.BB_RANK_1) + len(board.pieces(chess.BISHOP, chess.WHITE) & chess.BB_RANK_1)
        home_minors_b = len(board.pieces(chess.KNIGHT, chess.BLACK) & chess.BB_RANK_8) + len(board.pieces(chess.BISHOP, chess.BLACK) & chess.BB_RANK_8)
        
        if move_number <= 10 or (move_number <= 14 and (home_minors_w > 0 or home_minors_b > 0) and non_pawn_mat >= 36):
            return "Opening"
        
        return "Middlegame"

    @classmethod
    def format_detailed_fen_eval(
        cls,
        fen: str,
        move_number: int,
        side_played: str,
        move_san: str,
        phase_from: str,
        phase_to: str,
        eval_cp: float
    ) -> str:
        board = chess.Board(fen)
        
        # Material evaluation
        w_p = len(board.pieces(chess.PAWN, chess.WHITE))
        w_n = len(board.pieces(chess.KNIGHT, chess.WHITE))
        w_b = len(board.pieces(chess.BISHOP, chess.WHITE))
        w_r = len(board.pieces(chess.ROOK, chess.WHITE))
        w_q = len(board.pieces(chess.QUEEN, chess.WHITE))
        w_mat = w_p*1 + w_n*3 + w_b*3 + w_r*5 + w_q*9

        b_p = len(board.pieces(chess.PAWN, chess.BLACK))
        b_n = len(board.pieces(chess.KNIGHT, chess.BLACK))
        b_b = len(board.pieces(chess.BISHOP, chess.BLACK))
        b_r = len(board.pieces(chess.ROOK, chess.BLACK))
        b_q = len(board.pieces(chess.QUEEN, chess.BLACK))
        b_mat = b_p*1 + b_n*3 + b_b*3 + b_r*5 + b_q*9

        # Pawn structure
        w_islands = PawnStructureAnalyzer.count_islands(board, chess.WHITE)
        w_iso = PawnStructureAnalyzer.count_isolated_pawns(board, chess.WHITE)
        w_db = PawnStructureAnalyzer.count_doubled_pawns(board, chess.WHITE)
        w_pas = PawnStructureAnalyzer.count_passed_pawns(board, chess.WHITE)

        b_islands = PawnStructureAnalyzer.count_islands(board, chess.BLACK)
        b_iso = PawnStructureAnalyzer.count_isolated_pawns(board, chess.BLACK)
        b_db = PawnStructureAnalyzer.count_doubled_pawns(board, chess.BLACK)
        b_pas = PawnStructureAnalyzer.count_passed_pawns(board, chess.BLACK)

        # King safety
        w_shield = KingSafetyAnalyzer.get_shield_pawn_count(board, chess.WHITE)
        b_shield = KingSafetyAnalyzer.get_shield_pawn_count(board, chess.BLACK)

        # Center control
        w_center = PieceActivityAnalyzer.compute_center_control(board, chess.WHITE)
        b_center = PieceActivityAnalyzer.compute_center_control(board, chess.BLACK)

        eval_str = format_eval(eval_cp)

        output = [
            f"\n================================================================================",
            f" [PHASE TRANSITION DETECTED]: {phase_from} -> {phase_to}",
            f" Transition Move: Move {move_number} ({side_played}): {move_san}",
            f"================================================================================",
            f" FEN: {fen}",
            f"",
            f" [Detailed Position Evaluation at Transition FEN]:",
            f"   * Material Balance : White {w_mat} pts (Q:{w_q} R:{w_r} B:{w_b} N:{w_n} P:{w_p}) | Black {b_mat} pts (Q:{b_q} R:{b_r} B:{b_b} N:{b_n} P:{b_p})",
            f"   * White Pawn Struct: {w_islands} island(s), {w_iso} isolated, {w_db} doubled, {w_pas} passed",
            f"   * Black Pawn Struct: {b_islands} island(s), {b_iso} isolated, {b_db} doubled, {b_pas} passed",
            f"   * King Shield Pawns: White ({w_shield}/3) | Black ({b_shield}/3)",
            f"   * Center Control   : White {w_center} sq | Black {b_center} sq",
            f"   * Engine Evaluation: {eval_str}",
            f"================================================================================"
        ]
        return "\n".join(output)

