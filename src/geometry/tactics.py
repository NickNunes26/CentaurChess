import chess
from typing import List, Set, Dict
from ..schema.feature_payload import TacticalMotif, TacticalTriggers

PIECE_VALUES = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
    chess.KING: 100
}

class TacticalMotifAnalyzer:
    @staticmethod
    def find_pins(board: chess.Board, target_color: bool) -> List[TacticalMotif]:
        """Finds pieces belonging to target_color that are pinned to target_color's king."""
        pins = []
        attacker_color = not target_color
        for sq in range(64):
            piece = board.piece_at(sq)
            if piece and piece.color == target_color and piece.piece_type != chess.KING:
                if board.is_pinned(target_color, sq):
                    attackers = board.attackers(attacker_color, sq)
                    for attacker_sq in attackers:
                        pins.append(TacticalMotif(
                            motif_type="pin",
                            source_square=chess.square_name(attacker_sq),
                            target_square=chess.square_name(sq),
                            description=f"Piece on {chess.square_name(sq)} is pinned by {chess.square_name(attacker_sq)}"
                        ))
        return pins

    @staticmethod
    def find_forks(board: chess.Board, color: bool) -> List[TacticalMotif]:
        forks = []
        enemy_color = not color
        for sq in range(64):
            piece = board.piece_at(sq)
            if piece and piece.color == color:
                attacks = board.attacks(sq)
                targets = []
                for target_sq in attacks:
                    target_piece = board.piece_at(target_sq)
                    if target_piece and target_piece.color == enemy_color:
                        # Fork target if piece value >= attacker value or undefended
                        if PIECE_VALUES[target_piece.piece_type] >= PIECE_VALUES[piece.piece_type] or not board.is_attacked_by(enemy_color, target_sq):
                            targets.append(target_sq)
                if len(targets) >= 2:
                    target_names = ", ".join([chess.square_name(ts) for ts in targets])
                    forks.append(TacticalMotif(
                        motif_type="fork",
                        source_square=chess.square_name(sq),
                        target_square=target_names,
                        description=f"Piece on {chess.square_name(sq)} forks targets on {target_names}"
                    ))
        return forks

    @staticmethod
    def find_undefended_pieces(board: chess.Board, color: bool) -> List[str]:
        undefended = []
        for sq in range(64):
            piece = board.piece_at(sq)
            if piece and piece.color == color and piece.piece_type != chess.KING:
                defenders = board.attackers(color, sq)
                if not defenders:
                    undefended.append(chess.square_name(sq))
        return undefended

    @classmethod
    def compute_triggers(cls, board_before: chess.Board, board_after: chess.Board, color: bool) -> TacticalTriggers:
        pins_b = cls.find_pins(board_before, not color)
        pins_a = cls.find_pins(board_after, not color)
        
        # New pins created against enemy
        new_pins = [p for p in pins_a if p.target_square not in [pb.target_square for pb in pins_b]]
        
        forks_b = cls.find_forks(board_before, color)
        forks_a = cls.find_forks(board_after, color)
        new_forks = [f for f in forks_a if f.source_square not in [fb.source_square for fb in forks_b]]
        
        undef_b = set(cls.find_undefended_pieces(board_before, not color)) # enemy undefended
        undef_a = set(cls.find_undefended_pieces(board_after, not color))
        new_undefended = sorted(list(undef_a - undef_b))
        
        return TacticalTriggers(
            pins_created=new_pins,
            forks_created=new_forks,
            skewers_created=[],
            undefended_pieces_created=new_undefended
        )
