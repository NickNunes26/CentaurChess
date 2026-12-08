from typing import List, Optional
from pydantic import BaseModel, Field
from .score import to_cp

class MultiPVLine(BaseModel):
    pv_rank: int = Field(..., description="Rank of the variation (1-based)")
    score_cp: Optional[int] = Field(None, description="Centipawn evaluation from side to move")
    mate_in: Optional[int] = Field(None, description="Moves to mate if applicable")
    pv_moves: List[str] = Field(default_factory=list, description="Sequence of moves in UCI format")
    pv_san: List[str] = Field(default_factory=list, description="Sequence of moves in SAN format")

class EngineEvaluation(BaseModel):
    fen: str = Field(..., description="FEN string of evaluated position")
    depth: int = Field(..., description="Target search depth")
    score_cp: Optional[int] = Field(None, description="Centipawn score from side to move's perspective")
    mate_in: Optional[int] = Field(None, description="Moves to mate")
    best_move: str = Field(..., description="Best move in UCI format")
    best_move_san: Optional[str] = Field(None, description="Best move in SAN format")
    multi_pv: List[MultiPVLine] = Field(default_factory=list, description="List of top PV lines")
    shallow_eval_cp: Optional[int] = Field(None, description="Centipawn score at shallow depth (~12)")
    depth_delta_cp: Optional[int] = Field(None, description="Difference between deep and shallow score")

    @property
    def effective_cp(self) -> int:
        """Score from side to move, with mates mapped onto the centipawn scale."""
        return to_cp(self.score_cp, self.mate_in)
