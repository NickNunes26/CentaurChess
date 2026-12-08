from typing import Optional

# Mate scores sit far outside any real centipawn evaluation. Faster mates score higher.
MATE_CP = 10000
_MATE_THRESHOLD = MATE_CP - 1000


def to_cp(score_cp: Optional[float], mate_in: Optional[int]) -> int:
    """
    Collapses a UCI score (centipawns OR mate distance, side-to-move perspective)
    into one comparable number. `mate 0` means the side to move is checkmated.
    """
    if mate_in is not None:
        return MATE_CP - mate_in if mate_in > 0 else -MATE_CP - mate_in
    if score_cp is None:
        raise ValueError("Engine returned neither a centipawn nor a mate score.")
    return int(score_cp)


def format_eval(cp: float) -> str:
    """Formats a White-perspective score: '+1.25', '#+3' (White mates), '#-2', '#+' (mate on board)."""
    if abs(cp) < _MATE_THRESHOLD:
        return f"{cp / 100.0:+.2f}"
    moves = int(MATE_CP - abs(cp))
    sign = "+" if cp > 0 else "-"
    return f"#{sign}{moves}" if moves else f"#{sign}"
