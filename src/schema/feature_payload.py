from typing import List, Dict, Optional
from pydantic import BaseModel, Field

class PawnStructureDelta(BaseModel):
    islands_before: int = 0
    islands_after: int = 0
    islands_delta: int = 0
    doubled_pawns_delta: int = 0
    isolated_pawns_delta: int = 0
    backward_pawns_delta: int = 0
    passed_pawns_delta: int = 0
    levers_created: List[str] = Field(default_factory=list)
    chain_pawns_delta: int = 0
    chain_base_exposed: List[str] = Field(default_factory=list)

class KingSafetyDelta(BaseModel):
    shield_pawn_count_delta: int = 0
    king_ring_attackers_delta: int = 0
    king_ring_defenders_delta: int = 0
    open_file_proximity_delta: int = 0
    safety_score_delta: float = 0.0
    back_rank_weak_before: bool = False
    back_rank_weak_after: bool = False
    castling_rights_lost: bool = False
    weak_color_complex_king_delta: Dict[str, int] = Field(default_factory=lambda: {"light": 0, "dark": 0})

class SquareWeaknessDelta(BaseModel):
    outposts_gained: List[str] = Field(default_factory=list)
    outposts_lost: List[str] = Field(default_factory=list)
    holes_created: List[str] = Field(default_factory=list)
    color_complex_delta: Dict[str, int] = Field(default_factory=lambda: {"light": 0, "dark": 0})

class PieceActivityDelta(BaseModel):
    mobility_delta: Dict[str, int] = Field(default_factory=dict)
    center_control_delta: int = 0
    development_tempo_delta: int = 0
    space_delta: int = 0

class PiecePlacementDelta(BaseModel):
    rooks_on_seventh_delta: int = 0
    bishop_pair_gained: bool = False
    bishop_pair_lost: bool = False
    rooks_on_open_files_delta: int = 0
    rooks_on_semi_open_files_delta: int = 0

class TacticalMotif(BaseModel):
    motif_type: str  # pin, fork, skewer, undefended_piece
    source_square: str
    target_square: str
    description: str

class TacticalTriggers(BaseModel):
    pins_created: List[TacticalMotif] = Field(default_factory=list)
    forks_created: List[TacticalMotif] = Field(default_factory=list)
    skewers_created: List[TacticalMotif] = Field(default_factory=list)
    undefended_pieces_created: List[str] = Field(default_factory=list)

class FeatureDeltaVector(BaseModel):
    pawn_deltas: PawnStructureDelta = Field(default_factory=PawnStructureDelta)
    king_safety_deltas: KingSafetyDelta = Field(default_factory=KingSafetyDelta)
    square_weakness_deltas: SquareWeaknessDelta = Field(default_factory=SquareWeaknessDelta)
    activity_deltas: PieceActivityDelta = Field(default_factory=PieceActivityDelta)
    piece_placement_deltas: PiecePlacementDelta = Field(default_factory=PiecePlacementDelta)
    tactical_triggers: TacticalTriggers = Field(default_factory=TacticalTriggers)
