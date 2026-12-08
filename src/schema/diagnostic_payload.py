from enum import Enum
from typing import List, Dict, Optional
from pydantic import BaseModel, Field
from .engine_payload import EngineEvaluation
from .feature_payload import FeatureDeltaVector

class MoveKind(str, Enum):
    NORMAL = "Normal"
    GOOD = "Good !"
    INACCURACY = "Inaccuracy ?!"
    MISTAKE = "Mistake ?"
    BLUNDER = "Blunder ??"
    BRILLIANT = "Brilliant !!"

class MomentKind(str, Enum):
    CRITICAL = "Critical Moment"
    ONLY_MOVE = "Only Move"
    BRILLIANT = "Brilliant Sacrifice"

class CriticalMoment(BaseModel):
    kind: MomentKind
    key_move_san: str
    found: bool
    human_probability: Optional[float] = None
    second_best_gap: float = 0.0  # winning chance (0..1)

class HumanMoveDistribution(BaseModel):
    fen: str
    played_move_san: str
    move_probabilities: Dict[str, float] = Field(default_factory=dict)
    played_move_rank: int = 1
    played_move_prob: float = 1.0
    top_human_move_san: str = ""
    top_human_move_prob: float = 1.0
    intuition_classification: str = "Standard"

class ChessDiagnosticPayload(BaseModel):
    move_number: int
    side: str  # "White" or "Black"
    played_move_san: str
    played_move_uci: str
    fen_before: str
    fen_after: str
    eval_before_cp: float
    eval_after_cp: float
    eval_swing_cp: float
    classification: MoveKind
    human_findability: HumanMoveDistribution
    engine_analysis: EngineEvaluation
    feature_deltas: FeatureDeltaVector
    game_phase: str = "Middlegame"
    phase_transition: Optional[str] = None
    primary_structural_drivers: List[str] = Field(default_factory=list)
    critical_moment: Optional[CriticalMoment] = None

