import chess
from typing import Dict
from ..schema.feature_payload import PieceActivityDelta

CENTER_SQUARES = {chess.E4, chess.D4, chess.E5, chess.D5}

class PieceActivityAnalyzer:
    @staticmethod
    def compute_mobility(board: chess.Board, color: bool) -> Dict[str, int]:
        mobility = {"N": 0, "B": 0, "R": 0, "Q": 0, "K": 0}
        piece_map = {
            chess.KNIGHT: "N",
            chess.BISHOP: "B",
            chess.ROOK: "R",
            chess.QUEEN: "Q",
            chess.KING: "K"
        }
        
        for sq in range(64):
            piece = board.piece_at(sq)
            if piece and piece.color == color and piece.piece_type in piece_map:
                key = piece_map[piece.piece_type]
                attacks = board.attacks(sq)
                mobility[key] += len(attacks)
        return mobility

    @staticmethod
    def compute_center_control(board: chess.Board, color: bool) -> int:
        control = 0
        for sq in range(64):
            piece = board.piece_at(sq)
            if piece and piece.color == color:
                attacks = board.attacks(sq)
                control += len(attacks & CENTER_SQUARES)
        return control

    @staticmethod
    def compute_space(board: chess.Board, color: bool) -> int:
        """
        Space = squares on the far side of the board (enemy's half) that are controlled
        by `color` and not contested by an enemy pawn attack.
        """
        enemy_half_ranks = range(4, 8) if color == chess.WHITE else range(0, 4)
        enemy_pawns = board.pieces(chess.PAWN, not color)
        space = 0
        for sq in range(64):
            if chess.square_rank(sq) not in enemy_half_ranks:
                continue
            if not board.is_attacked_by(color, sq):
                continue
            if board.attackers(not color, sq) & enemy_pawns:
                continue
            space += 1
        return space

    @staticmethod
    def compute_development(board: chess.Board, color: bool) -> int:
        """Counts pieces that have moved from their starting squares."""
        dev = 0
        home_squares = {
            chess.WHITE: [chess.B1, chess.C1, chess.F1, chess.G1, chess.D1, chess.E1],
            chess.BLACK: [chess.B8, chess.C8, chess.F8, chess.G8, chess.D8, chess.E8]
        }
        for sq in home_squares[color]:
            piece = board.piece_at(sq)
            # If home square is empty or has a different piece, it counted as developed
            if not piece or piece.color != color:
                dev += 1
        return dev

    @classmethod
    def compute_delta(cls, board_before: chess.Board, board_after: chess.Board, color: bool) -> PieceActivityDelta:
        mob_b = cls.compute_mobility(board_before, color)
        mob_a = cls.compute_mobility(board_after, color)
        
        mob_delta = {k: mob_a[k] - mob_b[k] for k in mob_b}
        
        center_b = cls.compute_center_control(board_before, color)
        center_a = cls.compute_center_control(board_after, color)
        
        dev_b = cls.compute_development(board_before, color)
        dev_a = cls.compute_development(board_after, color)

        space_b = cls.compute_space(board_before, color)
        space_a = cls.compute_space(board_after, color)

        return PieceActivityDelta(
            mobility_delta=mob_delta,
            center_control_delta=center_a - center_b,
            development_tempo_delta=dev_a - dev_b,
            space_delta=space_a - space_b
        )
