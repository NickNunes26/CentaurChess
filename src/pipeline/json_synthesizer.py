import chess
from typing import List, Optional
from ..schema.engine_payload import EngineEvaluation, MultiPVLine
from ..geometry import critical_moment
from ..schema.feature_payload import FeatureDeltaVector
from ..schema.diagnostic_payload import (
    ChessDiagnosticPayload, MoveKind, HumanMoveDistribution
)
from ..geometry.opportunity_analyzer import OpportunityAnalyzer

class JSONSynthesizer:
    """
    Compiles engine evaluations, human findability metrics, and feature deltas
    into a clean, structured diagnostic payload that attributes evaluation shifts
    directly to structural drivers and missed tactical opportunities.
    """

    @classmethod
    def synthesize(
        cls,
        move_number: int,
        is_white: bool,
        played_move_san: str,
        played_move_uci: str,
        fen_before: str,
        fen_after: str,
        eval_before_cp: float,
        eval_after_cp: float,
        engine_eval: EngineEvaluation,
        human_dist: HumanMoveDistribution,
        feature_deltas: FeatureDeltaVector,
        best_move_uci: Optional[str] = None,
        best_move_san: Optional[str] = None,
        game_phase: str = "Middlegame",
        phase_transition: Optional[str] = None,
        lines_before: Optional[List[MultiPVLine]] = None
    ) -> ChessDiagnosticPayload:
        side = "White" if is_white else "Black"
        
        # Centipawn swing from player's perspective
        raw_swing = eval_after_cp - eval_before_cp
        player_swing = raw_swing if is_white else -raw_swing
        eval_swing_cp = round(abs(player_swing), 2)

        classification = cls._classify_move(player_swing)

        # Attribute drivers
        board_before = chess.Board(fen_before)
        try:
            played_move = chess.Move.from_uci(played_move_uci)
        except Exception:
            played_move = None

        missed_drivers = []
        if played_move and best_move_uci:
            missed_drivers = OpportunityAnalyzer.analyze_missed_opportunity(
                board_before=board_before,
                played_move=played_move,
                best_move_uci=best_move_uci,
                best_move_san=best_move_san,
                player_swing_cp=player_swing
            )

        positional_drivers = cls._extract_primary_drivers(player_swing, feature_deltas)
        drivers = missed_drivers + positional_drivers

        moment = None
        if played_move and lines_before:
            # engine_eval scores fen_after for the opponent, so the mover's chance is the complement
            moment = critical_moment.detect(
                board_before, played_move, lines_before, human_dist,
                1.0 - critical_moment.win_chance(engine_eval.effective_cp)
            )
        if moment and moment.kind == critical_moment.MomentKind.BRILLIANT:
            classification = MoveKind.BRILLIANT

        return ChessDiagnosticPayload(
            critical_moment=moment,
            move_number=move_number,
            side=side,
            played_move_san=played_move_san,
            played_move_uci=played_move_uci,
            fen_before=fen_before,
            fen_after=fen_after,
            eval_before_cp=eval_before_cp,
            eval_after_cp=eval_after_cp,
            eval_swing_cp=eval_swing_cp,
            classification=classification,
            human_findability=human_dist,
            engine_analysis=engine_eval,
            feature_deltas=feature_deltas,
            game_phase=game_phase,
            phase_transition=phase_transition,
            primary_structural_drivers=drivers
        )



    @staticmethod
    def _classify_move(player_swing_cp: float) -> MoveKind:
        # Convert cp to pawn scale
        swing = player_swing_cp / 100.0

        if swing <= -2.0:
            return MoveKind.BLUNDER
        if swing <= -1.0:
            return MoveKind.MISTAKE
        if swing <= -0.5:
            return MoveKind.INACCURACY
        if swing >= 0.5:
            return MoveKind.GOOD
        return MoveKind.NORMAL

    @staticmethod
    def _extract_primary_drivers(player_swing_cp: float, deltas: FeatureDeltaVector) -> List[str]:
        drivers = []
        
        # Pawn structure drivers
        if deltas.pawn_deltas.isolated_pawns_delta > 0:
            drivers.append(f"Isolated Pawn Created (+{deltas.pawn_deltas.isolated_pawns_delta})")
        if deltas.pawn_deltas.doubled_pawns_delta > 0:
            drivers.append(f"Doubled Pawns Created (+{deltas.pawn_deltas.doubled_pawns_delta})")
        if deltas.pawn_deltas.islands_delta > 0:
            drivers.append(f"Pawn Structure Fragmented (+{deltas.pawn_deltas.islands_delta} island)")
        if deltas.pawn_deltas.passed_pawns_delta > 0:
            drivers.append(f"Passed Pawn Created (+{deltas.pawn_deltas.passed_pawns_delta})")
        if deltas.pawn_deltas.levers_created:
            drivers.append(f"Pawn Lever Engaged ({', '.join(deltas.pawn_deltas.levers_created)})")
        if deltas.pawn_deltas.chain_pawns_delta < 0:
            drivers.append(f"Pawn Chain Broken ({deltas.pawn_deltas.chain_pawns_delta})")
        if deltas.pawn_deltas.chain_base_exposed:
            drivers.append(f"Pawn Chain Base Exposed ({', '.join(deltas.pawn_deltas.chain_base_exposed)})")

        # King safety drivers
        if deltas.king_safety_deltas.shield_pawn_count_delta < 0:
            drivers.append(f"Pawn Shield Degradation ({deltas.king_safety_deltas.shield_pawn_count_delta} shield pawns)")
        if deltas.king_safety_deltas.king_ring_attackers_delta > 0:
            drivers.append(f"King Ring Attackers Increased (+{deltas.king_safety_deltas.king_ring_attackers_delta})")
        if deltas.king_safety_deltas.open_file_proximity_delta > 0:
            drivers.append("King Exposed to Open File Proximity")
        if deltas.king_safety_deltas.back_rank_weak_after and not deltas.king_safety_deltas.back_rank_weak_before:
            drivers.append("Back-Rank Vulnerability Created (No Luft)")
        if deltas.king_safety_deltas.castling_rights_lost:
            drivers.append("Castling Rights Lost Without Castling (King Stranded)")
        kc_delta = deltas.king_safety_deltas.weak_color_complex_king_delta
        if kc_delta.get("light", 0) > 0 or kc_delta.get("dark", 0) > 0:
            drivers.append(
                f"King-Side Color Complex Weakened (Light {kc_delta.get('light', 0):+d}, Dark {kc_delta.get('dark', 0):+d})"
            )

        # Square weakness drivers
        if deltas.square_weakness_deltas.outposts_gained:
            drivers.append(f"Outpost Established ({', '.join(deltas.square_weakness_deltas.outposts_gained)})")
        if deltas.square_weakness_deltas.holes_created:
            drivers.append(f"Square Holes Weakened ({', '.join(deltas.square_weakness_deltas.holes_created)})")

        # Activity drivers
        mob_sum = sum(deltas.activity_deltas.mobility_delta.values())
        if abs(mob_sum) >= 3:
            drivers.append(f"Piece Mobility Shift ({mob_sum:+d} square access)")
        if deltas.activity_deltas.center_control_delta != 0:
            drivers.append(f"Center Control Shift ({deltas.activity_deltas.center_control_delta:+d})")
        if deltas.activity_deltas.space_delta != 0:
            drivers.append(f"Space Advantage Shift ({deltas.activity_deltas.space_delta:+d} sq)")

        # Piece placement drivers
        placement = deltas.piece_placement_deltas
        if placement.rooks_on_seventh_delta > 0:
            drivers.append(f"Rook Infiltrated 7th Rank (+{placement.rooks_on_seventh_delta})")
        if placement.bishop_pair_gained:
            drivers.append("Bishop Pair Gained")
        if placement.bishop_pair_lost:
            drivers.append("Bishop Pair Lost")
        if placement.rooks_on_open_files_delta > 0:
            drivers.append(f"Rook Activated on Open File (+{placement.rooks_on_open_files_delta})")
        if placement.rooks_on_semi_open_files_delta > 0:
            drivers.append(f"Rook Activated on Semi-Open File (+{placement.rooks_on_semi_open_files_delta})")

        # Tactical triggers
        for pin in deltas.tactical_triggers.pins_created:
            drivers.append(f"Tactical Pin Triggered: {pin.description}")
        for fork in deltas.tactical_triggers.forks_created:
            drivers.append(f"Tactical Fork Triggered: {fork.description}")
        if deltas.tactical_triggers.undefended_pieces_created:
            drivers.append(f"Undefended Piece Left Exposed ({', '.join(deltas.tactical_triggers.undefended_pieces_created)})")

        if not drivers:
            drivers.append("General positional transition")

        return drivers
