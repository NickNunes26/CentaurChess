import chess
from typing import List, Set

FILE_MASKS = [chess.BB_FILE_A << i for i in range(8)]
RANK_MASKS = [chess.BB_RANK_1 << (8 * i) for i in range(8)]

LIGHT_SQUARES = chess.BB_LIGHT_SQUARES
DARK_SQUARES = chess.BB_DARK_SQUARES

def get_file_mask(square: int) -> int:
    return FILE_MASKS[chess.square_file(square)]

def get_adjacent_files_mask(file_idx: int) -> int:
    mask = 0
    if file_idx > 0:
        mask |= FILE_MASKS[file_idx - 1]
    if file_idx < 7:
        mask |= FILE_MASKS[file_idx + 1]
    return mask

def get_king_ring_mask(king_square: int) -> int:
    """Returns bitmask of 8 surrounding squares of the king."""
    return chess.BB_KING_ATTACKS[king_square]

def get_pawn_shield_squares(king_square: int, color: bool) -> List[int]:
    """Returns 3 squares directly in front of king shield."""
    file_idx = chess.square_file(king_square)
    rank_idx = chess.square_rank(king_square)
    shield_rank = rank_idx + 1 if color == chess.WHITE else rank_idx - 1
    
    if not (0 <= shield_rank <= 7):
        return []
        
    squares = []
    for f in range(max(0, file_idx - 1), min(7, file_idx + 1) + 1):
        squares.append(chess.square(f, shield_rank))
    return squares
