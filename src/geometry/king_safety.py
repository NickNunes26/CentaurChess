import chess
from typing import Dict, Tuple
from .bitboard_utils import get_king_ring_mask, get_pawn_shield_squares, FILE_MASKS, LIGHT_SQUARES, DARK_SQUARES
from ..schema.feature_payload import KingSafetyDelta

class KingSafetyAnalyzer:
    @staticmethod
    def get_shield_pawn_count(board: chess.Board, color: bool) -> int:
        king_sq = board.king(color)
        if king_sq is None:
            return 0
        shield_squares = get_pawn_shield_squares(king_sq, color)
        friendly_pawns = board.pieces(chess.PAWN, color)
        return sum(1 for sq in shield_squares if sq in friendly_pawns)

    @staticmethod
    def get_king_ring_attackers_and_defenders(board: chess.Board, color: bool) -> Tuple[int, int]:
        king_sq = board.king(color)
        if king_sq is None:
            return 0, 0
        ring_mask = get_king_ring_mask(king_sq)
        
        attackers_count = 0
        defenders_count = 0
        
        enemy_color = not color
        for sq in range(64):
            piece = board.piece_at(sq)
            if piece:
                attacks = board.attacks(sq)
                if attacks & ring_mask:
                    if piece.color == enemy_color:
                        attackers_count += 1
                    else:
                        defenders_count += 1
        return attackers_count, defenders_count

    @staticmethod
    def get_open_file_proximity(board: chess.Board, color: bool) -> int:
        """Counts open/semi-open files on or adjacent to the king's file."""
        king_sq = board.king(color)
        if king_sq is None:
            return 0
        file_idx = chess.square_file(king_sq)
        open_files = 0
        
        for f in range(max(0, file_idx - 1), min(7, file_idx + 1) + 1):
            mask = FILE_MASKS[f]
            pawns_on_file = len(board.pieces(chess.PAWN, chess.WHITE) & mask) + len(board.pieces(chess.PAWN, chess.BLACK) & mask)
            if pawns_on_file == 0:
                open_files += 2  # Fully open file
            elif len(board.pieces(chess.PAWN, color) & mask) == 0:
                open_files += 1  # Semi-open file towards king
        return open_files

    @staticmethod
    def is_back_rank_weak(board: chess.Board, color: bool) -> bool:
        """
        Detects back-rank vulnerability: king sits on its home back rank with no safe
        escape square (luft) among its surrounding squares that lies off the back rank.
        """
        king_sq = board.king(color)
        if king_sq is None:
            return False
        back_rank = 0 if color == chess.WHITE else 7
        if chess.square_rank(king_sq) != back_rank:
            return False

        ring_mask = get_king_ring_mask(king_sq)
        enemy_color = not color
        for sq in chess.SquareSet(ring_mask):
            if chess.square_rank(sq) == back_rank:
                continue
            piece = board.piece_at(sq)
            if piece and piece.color == color:
                continue
            if board.is_attacked_by(enemy_color, sq):
                continue
            return False  # Found a safe escape square off the back rank
        return True

    @staticmethod
    def has_castling_rights(board: chess.Board, color: bool) -> bool:
        return board.has_kingside_castling_rights(color) or board.has_queenside_castling_rights(color)

    @staticmethod
    def get_king_ring_color_complex_control(board: chess.Board, color: bool) -> Dict[str, int]:
        """Measures enemy attack density on light vs. dark squares immediately around the king."""
        king_sq = board.king(color)
        if king_sq is None:
            return {"light": 0, "dark": 0}
        ring_mask = get_king_ring_mask(king_sq)
        enemy_color = not color
        light = 0
        dark = 0
        for sq in range(64):
            piece = board.piece_at(sq)
            if piece and piece.color == enemy_color:
                overlap = board.attacks(sq) & ring_mask
                if overlap:
                    light += len(overlap & LIGHT_SQUARES)
                    dark += len(overlap & DARK_SQUARES)
        return {"light": light, "dark": dark}

    @classmethod
    def compute_delta(cls, board_before: chess.Board, board_after: chess.Board, color: bool) -> KingSafetyDelta:
        shield_b = cls.get_shield_pawn_count(board_before, color)
        shield_a = cls.get_shield_pawn_count(board_after, color)
        
        atk_b, def_b = cls.get_king_ring_attackers_and_defenders(board_before, color)
        atk_a, def_a = cls.get_king_ring_attackers_and_defenders(board_after, color)
        
        files_b = cls.get_open_file_proximity(board_before, color)
        files_a = cls.get_open_file_proximity(board_after, color)
        
        # Calculate heuristic safety score delta
        # Higher score = safer king. So negative delta = king safety degraded.
        safety_score_b = (shield_b * 2.0) + (def_b * 1.0) - (atk_b * 1.5) - (files_b * 1.0)
        safety_score_a = (shield_a * 2.0) + (def_a * 1.0) - (atk_a * 1.5) - (files_a * 1.0)

        back_rank_b = cls.is_back_rank_weak(board_before, color)
        back_rank_a = cls.is_back_rank_weak(board_after, color)

        rights_b = cls.has_castling_rights(board_before, color)
        rights_a = cls.has_castling_rights(board_after, color)
        home_sq = chess.E1 if color == chess.WHITE else chess.E8
        castling_rights_lost = rights_b and not rights_a and board_after.king(color) == home_sq

        kc_b = cls.get_king_ring_color_complex_control(board_before, color)
        kc_a = cls.get_king_ring_color_complex_control(board_after, color)
        king_color_complex_delta = {
            "light": kc_a["light"] - kc_b["light"],
            "dark": kc_a["dark"] - kc_b["dark"]
        }

        return KingSafetyDelta(
            shield_pawn_count_delta=shield_a - shield_b,
            king_ring_attackers_delta=atk_a - atk_b,
            king_ring_defenders_delta=def_a - def_b,
            open_file_proximity_delta=files_a - files_b,
            safety_score_delta=round(safety_score_a - safety_score_b, 2),
            back_rank_weak_before=back_rank_b,
            back_rank_weak_after=back_rank_a,
            castling_rights_lost=castling_rights_lost,
            weak_color_complex_king_delta=king_color_complex_delta
        )
