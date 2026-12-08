import chess
from typing import Tuple
from .bitboard_utils import FILE_MASKS
from ..schema.feature_payload import PiecePlacementDelta

class PiecePlacementAnalyzer:
    """
    Analyzes static piece placement quality: rook infiltration, the bishop pair,
    and rook activity on open/semi-open files.
    """

    @staticmethod
    def count_rooks_on_seventh(board: chess.Board, color: bool) -> int:
        seventh_rank = 6 if color == chess.WHITE else 1
        return sum(1 for sq in board.pieces(chess.ROOK, color) if chess.square_rank(sq) == seventh_rank)

    @staticmethod
    def has_bishop_pair(board: chess.Board, color: bool) -> bool:
        return len(board.pieces(chess.BISHOP, color)) >= 2

    @staticmethod
    def count_rooks_on_open_files(board: chess.Board, color: bool) -> Tuple[int, int]:
        """Returns (rooks_on_open_files, rooks_on_semi_open_files) for `color`."""
        own_pawns = board.pieces(chess.PAWN, color)
        enemy_pawns = board.pieces(chess.PAWN, not color)
        open_count = 0
        semi_count = 0
        for rook_sq in board.pieces(chess.ROOK, color):
            mask = FILE_MASKS[chess.square_file(rook_sq)]
            own_on_file = len(own_pawns & mask)
            enemy_on_file = len(enemy_pawns & mask)
            if own_on_file == 0 and enemy_on_file == 0:
                open_count += 1
            elif own_on_file == 0 and enemy_on_file > 0:
                semi_count += 1
        return open_count, semi_count

    @classmethod
    def compute_delta(cls, board_before: chess.Board, board_after: chess.Board, color: bool) -> PiecePlacementDelta:
        seventh_b = cls.count_rooks_on_seventh(board_before, color)
        seventh_a = cls.count_rooks_on_seventh(board_after, color)

        pair_b = cls.has_bishop_pair(board_before, color)
        pair_a = cls.has_bishop_pair(board_after, color)

        open_b, semi_b = cls.count_rooks_on_open_files(board_before, color)
        open_a, semi_a = cls.count_rooks_on_open_files(board_after, color)

        return PiecePlacementDelta(
            rooks_on_seventh_delta=seventh_a - seventh_b,
            bishop_pair_gained=(not pair_b and pair_a),
            bishop_pair_lost=(pair_b and not pair_a),
            rooks_on_open_files_delta=open_a - open_b,
            rooks_on_semi_open_files_delta=semi_a - semi_b
        )
