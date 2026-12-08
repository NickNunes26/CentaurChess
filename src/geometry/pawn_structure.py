import chess
from typing import List, Tuple
from .bitboard_utils import get_adjacent_files_mask, FILE_MASKS
from ..schema.feature_payload import PawnStructureDelta

class PawnStructureAnalyzer:
    @staticmethod
    def count_islands(board: chess.Board, color: bool) -> int:
        pawn_files = set()
        for sq in board.pieces(chess.PAWN, color):
            pawn_files.add(chess.square_file(sq))
        
        if not pawn_files:
            return 0
            
        sorted_files = sorted(list(pawn_files))
        islands = 1
        for i in range(1, len(sorted_files)):
            if sorted_files[i] > sorted_files[i-1] + 1:
                islands += 1
        return islands

    @staticmethod
    def count_doubled_pawns(board: chess.Board, color: bool) -> int:
        doubled = 0
        for f in range(8):
            mask = FILE_MASKS[f]
            pawns_on_file = len(board.pieces(chess.PAWN, color) & mask)
            if pawns_on_file > 1:
                doubled += (pawns_on_file - 1)
        return doubled

    @staticmethod
    def count_isolated_pawns(board: chess.Board, color: bool) -> int:
        isolated = 0
        pawns = board.pieces(chess.PAWN, color)
        for sq in pawns:
            f = chess.square_file(sq)
            adj_mask = get_adjacent_files_mask(f)
            if not (pawns & adj_mask):
                isolated += 1
        return isolated

    @staticmethod
    def count_backward_pawns(board: chess.Board, color: bool) -> int:
        backward = 0
        pawns = board.pieces(chess.PAWN, color)
        enemy_pawns = board.pieces(chess.PAWN, not color)
        
        for sq in pawns:
            f = chess.square_file(sq)
            r = chess.square_rank(sq)
            adj_mask = get_adjacent_files_mask(f)
            
            # Check if any friendly pawn can support this pawn from behind/beside
            friendly_adj_behind = 0
            for adj_f in [f - 1, f + 1]:
                if 0 <= adj_f <= 7:
                    for adj_r in range(0, r + 1) if color == chess.WHITE else range(r, 8):
                        if chess.square(adj_f, adj_r) in pawns:
                            friendly_adj_behind += 1
            
            # If no friendly pawn can support it from behind, and square ahead is controlled by enemy pawn
            if friendly_adj_behind == 0:
                stop_sq = chess.square(f, r + 1) if color == chess.WHITE else chess.square(f, r - 1)
                if 0 <= stop_sq <= 63:
                    enemy_attacks = board.attacks(stop_sq) & enemy_pawns
                    if enemy_attacks:
                        backward += 1
        return backward

    @staticmethod
    def count_passed_pawns(board: chess.Board, color: bool) -> int:
        passed = 0
        pawns = board.pieces(chess.PAWN, color)
        enemy_pawns = board.pieces(chess.PAWN, not color)
        
        for sq in pawns:
            f = chess.square_file(sq)
            r = chess.square_rank(sq)
            
            # Check files f-1, f, f+1 ahead of rank r
            is_passed = True
            file_indices = [idx for idx in [f - 1, f, f + 1] if 0 <= idx <= 7]
            
            ahead_ranks = range(r + 1, 8) if color == chess.WHITE else range(0, r)
            for enemy_sq in enemy_pawns:
                if chess.square_file(enemy_sq) in file_indices and chess.square_rank(enemy_sq) in ahead_ranks:
                    is_passed = False
                    break
            if is_passed:
                passed += 1
        return passed

    @staticmethod
    def count_chain_pawns(board: chess.Board, color: bool) -> int:
        """Counts pawns that are defended by another friendly pawn (i.e. part of a chain)."""
        pawns = board.pieces(chess.PAWN, color)
        count = 0
        for sq in pawns:
            if board.attackers(color, sq) & pawns:
                count += 1
        return count

    @staticmethod
    def find_chain_bases(board: chess.Board, color: bool) -> List[str]:
        """
        Finds the 'base' pawns of pawn chains: pawns that defend another chain pawn
        but are not themselves defended by a friendly pawn - the foundation of the chain.
        """
        pawns = board.pieces(chess.PAWN, color)
        bases = []
        for sq in pawns:
            defends_another = bool(board.attacks(sq) & pawns)
            is_defended = bool(board.attackers(color, sq) & pawns)
            if defends_another and not is_defended:
                bases.append(chess.square_name(sq))
        return bases

    @staticmethod
    def find_levers(board: chess.Board, move: chess.Move) -> List[str]:
        """Finds if pawn push creates a lever (attacks an enemy pawn)."""
        levers = []
        if board.piece_at(move.to_square) and board.piece_at(move.to_square).piece_type == chess.PAWN:
            color = board.turn
            attacks = board.attacks(move.to_square)
            enemy_pawns = board.pieces(chess.PAWN, not color)
            lever_sqs = attacks & enemy_pawns
            for sq in lever_sqs:
                levers.append(f"{chess.square_name(move.to_square)}x{chess.square_name(sq)}")
        return levers

    @classmethod
    def compute_delta(cls, board_before: chess.Board, board_after: chess.Board, move: chess.Move, color: bool) -> PawnStructureDelta:
        islands_b = cls.count_islands(board_before, color)
        islands_a = cls.count_islands(board_after, color)
        
        doubled_b = cls.count_doubled_pawns(board_before, color)
        doubled_a = cls.count_doubled_pawns(board_after, color)
        
        iso_b = cls.count_isolated_pawns(board_before, color)
        iso_a = cls.count_isolated_pawns(board_after, color)
        
        back_b = cls.count_backward_pawns(board_before, color)
        back_a = cls.count_backward_pawns(board_after, color)
        
        pass_b = cls.count_passed_pawns(board_before, color)
        pass_a = cls.count_passed_pawns(board_after, color)
        
        levers = cls.find_levers(board_after, move)

        chain_b = cls.count_chain_pawns(board_before, color)
        chain_a = cls.count_chain_pawns(board_after, color)

        bases_after = cls.find_chain_bases(board_after, color)
        enemy_color = not color
        chain_base_exposed = [
            sq for sq in bases_after
            if board_after.attackers(enemy_color, chess.parse_square(sq))
        ]

        return PawnStructureDelta(
            islands_before=islands_b,
            islands_after=islands_a,
            islands_delta=islands_a - islands_b,
            doubled_pawns_delta=doubled_a - doubled_b,
            isolated_pawns_delta=iso_a - iso_b,
            backward_pawns_delta=back_a - back_b,
            passed_pawns_delta=pass_a - pass_b,
            levers_created=levers,
            chain_pawns_delta=chain_a - chain_b,
            chain_base_exposed=chain_base_exposed
        )
