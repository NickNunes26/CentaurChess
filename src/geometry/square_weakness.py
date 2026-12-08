import chess
from typing import List, Set, Dict
from .bitboard_utils import get_adjacent_files_mask, LIGHT_SQUARES, DARK_SQUARES
from ..schema.feature_payload import SquareWeaknessDelta

class SquareWeaknessAnalyzer:
    @staticmethod
    def get_outposts(board: chess.Board, color: bool) -> Set[str]:
        """
        Outpost: Square in enemy territory (ranks 4-6 for White, 3-5 for Black)
        defended by a friendly pawn, where no enemy pawn on adjacent files can attack it.
        """
        outposts = set()
        ranks = range(3, 6) if color == chess.WHITE else range(2, 5) # 0-indexed ranks 4,5,6 or 3,4,5
        friendly_pawns = board.pieces(chess.PAWN, color)
        enemy_pawns = board.pieces(chess.PAWN, not color)

        for sq in range(64):
            if chess.square_rank(sq) in ranks:
                # Must be defended by friendly pawn
                pawn_defended = bool(board.attacks(sq) & friendly_pawns)
                if not pawn_defended:
                    continue
                
                # Check if any enemy pawn can ever attack this square
                f = chess.square_file(sq)
                r = chess.square_rank(sq)
                adj_mask = get_adjacent_files_mask(f)
                
                enemy_adj_pawns = enemy_pawns & adj_mask
                can_be_attacked = False
                for ep in enemy_adj_pawns:
                    er = chess.square_rank(ep)
                    if (color == chess.WHITE and er >= r) or (color == chess.BLACK and er <= r):
                        can_be_attacked = True
                        break
                
                if not can_be_attacked:
                    outposts.add(chess.square_name(sq))
        return outposts

    @staticmethod
    def get_holes(board: chess.Board, color: bool) -> Set[str]:
        """
        Hole: A square on ranks 2-4 (for White) or 5-7 (for Black)
        that can NEVER be guarded by a friendly pawn.
        """
        holes = set()
        ranks = range(1, 4) if color == chess.WHITE else range(4, 7)
        friendly_pawns = board.pieces(chess.PAWN, color)

        for sq in range(64):
            if chess.square_rank(sq) in ranks:
                f = chess.square_file(sq)
                r = chess.square_rank(sq)
                
                # Can any friendly pawn ever guard this square?
                can_guard = False
                for adj_f in [f - 1, f + 1]:
                    if 0 <= adj_f <= 7:
                        # Friendly pawns behind or on rank
                        for p_r in range(0, r) if color == chess.WHITE else range(r + 1, 8):
                            if chess.square(adj_f, p_r) in friendly_pawns:
                                can_guard = True
                                break
                if not can_guard:
                    holes.add(chess.square_name(sq))
        return holes

    @staticmethod
    def compute_color_complex_control(board: chess.Board, color: bool) -> Dict[str, int]:
        """Measures control (total attack targets) on light vs dark squares by minor/major pieces."""
        light_control = 0
        dark_control = 0
        
        for sq in range(64):
            piece = board.piece_at(sq)
            if piece and piece.color == color and piece.piece_type != chess.PAWN:
                attacks = board.attacks(sq)
                light_control += len(attacks & LIGHT_SQUARES)
                dark_control += len(attacks & DARK_SQUARES)
                
        return {"light": light_control, "dark": dark_control}

    @classmethod
    def compute_delta(cls, board_before: chess.Board, board_after: chess.Board, color: bool) -> SquareWeaknessDelta:
        outposts_b = cls.get_outposts(board_before, color)
        outposts_a = cls.get_outposts(board_after, color)
        
        gained = sorted(list(outposts_a - outposts_b))
        lost = sorted(list(outposts_b - outposts_a))
        
        holes_b = cls.get_holes(board_before, color)
        holes_a = cls.get_holes(board_after, color)
        holes_created = sorted(list(holes_a - holes_b))
        
        cc_b = cls.compute_color_complex_control(board_before, color)
        cc_a = cls.compute_color_complex_control(board_after, color)
        
        cc_delta = {
            "light": cc_a["light"] - cc_b["light"],
            "dark": cc_a["dark"] - cc_b["dark"]
        }
        
        return SquareWeaknessDelta(
            outposts_gained=gained,
            outposts_lost=lost,
            holes_created=holes_created,
            color_complex_delta=cc_delta
        )
