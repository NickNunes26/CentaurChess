# Higher-Level Chess Concepts: Implementation Roadmap

Assessment of the requested motif list against `python-chess` capabilities and this
codebase's existing `src/geometry/` analyzers. Each entry: current status, static
feasibility (can it be computed from `board_before`/`board_after` alone, no search),
and a concrete implementation approach.

Feasibility key:
- **Easy** — direct bitboard/attack queries, no lookahead
- **Medium** — static but needs new ray-tracing or multi-condition logic
- **Hard** — requires move-sequence search or history across multiple plies, not a
  single-move diff

---

## Priority 1: Tactical & Material Motifs

| Motif | Status | Feasibility | Approach |
|---|---|---|---|
| Hanging Piece / En Prise | **Implemented** (`tactics.py: find_undefended_pieces`, `opportunity_analyzer.py`) | Easy | Extend to compare attacker *value* vs defender *value*, not just defender count == 0 (currently binary) |
| Pin — Absolute | **Implemented** (`tactics.py: find_pins` via `board.is_pinned`) | Easy | Already covers king pins |
| Pin — Relative | Not implemented | Medium | `board.is_pinned` only detects pins to the king. Relative pins (piece shields a higher-value non-king piece) need custom ray-casting: for each sliding attacker, walk its attack ray and check if it hits `[lower-value piece][higher-value piece]` in sequence |
| Fork / Double Attack | **Implemented** (`tactics.py: find_forks`) | Easy | Existing heuristic (≥2 targets, value-based) is reasonable; could tighten to require targets be genuinely undefended or winning |
| Skewer | Stubbed (`skewers_created` always `[]`) | Medium | Inverse of relative pin: ray hits `[higher-value piece][lower-value piece]`, and the front piece must be forced to move (i.e., attacked by something worth less) |
| Discovered Attack / Discovered Check | Not implemented | Medium | Diff attackers on a target/king before vs. after a move, filtered to attackers *other than the piece that moved*. If a stationary piece's attack on the king/target newly exists post-move, it's discovered |
| Overloaded Defender | Not implemented | Medium | For each defending piece, find all squares/pieces it uniquely defends (`board.attackers`). If a defender is the *sole* defender of 2+ critical targets, flag it |
| Deflection / Removal of the Guard | Not implemented | Hard | Requires evaluating a hypothetical move (remove/deflect defender) and checking if the previously-defended target becomes winnable — a 2-ply search, not a single-move diff. Best approximated using Stockfish's own best-move recommendation (already partially done in `opportunity_analyzer.py`) rather than pure geometry |
| Trapped Piece | Not implemented | Easy–Medium | For a given piece, if all its legal destination squares are attacked by the enemy with insufficient defense (and it has no safe retreat), flag as trapped. Static, computable from one position |
| Back-Rank Vulnerability | Not implemented | Easy | Check: king on back rank, pawn shield squares occupied (no luft), and king's own legal moves don't include an off-back-rank escape. All static queries |
| Zwischenzug (In-Between Move) | Not implemented | Hard | Definitionally about move *sequences* — an unexpected move played instead of an "expected" recapture. Requires comparing the position's PV/best-move against the naive recapture and detecting a diverging in-between threat. Not a single-position feature; would live in the pipeline/engine layer, not `geometry/` |

## Priority 2: Pawn Structure & Static Geometry

| Motif | Status | Feasibility | Approach |
|---|---|---|---|
| Isolated Pawn | **Implemented** (`pawn_structure.py`) | — | — |
| Doubled / Tripled Pawns | **Implemented** (`pawn_structure.py`, counts stack depth) | — | — |
| Backward Pawn | **Implemented** (`pawn_structure.py`) | — | — |
| Passed Pawn | **Implemented** (`pawn_structure.py`) | — | — |
| Pawn Islands | **Implemented** (`pawn_structure.py`) | — | — |
| Pawn Chain & Base | Not implemented | Easy | Chain: group pawns of the same color that diagonally defend each other (`board.attacks(pawn_sq) & friendly_pawns`, filtered to pawn-shaped diagonal). Base = chain member with no friendly pawn defending it from behind |
| Pawn Lever / Break | Partially implemented (`pawn_structure.py: find_levers` only detects a lever *just created* by the move played) | Easy | Extend to a static scan: any friendly pawn whose diagonal-forward square is occupied by an enemy pawn (tension already available, not just newly created) |
| Hole / Static Weakness | **Implemented** (`square_weakness.py: get_holes`) | — | — |

## Priority 3: Piece Activity & Square Control

| Motif | Status | Feasibility | Approach |
|---|---|---|---|
| Outpost | **Implemented** (`square_weakness.py: get_outposts`) | — | Currently generic to any piece landing there; could add a filter for "occupied by a minor piece" to match the classical definition |
| Open & Semi-Open Files | Partially implemented (`king_safety.py: get_open_file_proximity` only checks files near the king) | Easy | Generalize into its own function: for each file, 0 pawns = open, only enemy pawns = semi-open. Independent of king position, useful for rook placement scoring |
| Open Diagonals | Not implemented | Easy | For long diagonals (a1-h8, h1-a8, and generally any diagonal), check pawn occupancy; or more directly, measure bishop/queen mobility along diagonals (`board.attacks` length is already a proxy, but an explicit "diagonal open" flag is more legible) |
| Rook on the 7th Rank | Not implemented | Easy | `rook square rank == 7` (White) / `== 2` (0-indexed, Black) AND enemy still has pawns/king exposed on that rank |
| Bad vs. Good Bishop | Not implemented | Medium | Compare bishop's square color to count of own pawns fixed on that same color complex (especially pawns that are blocked, i.e., have an enemy pawn directly ahead) |
| Bishop Pair Advantage | Not implemented | Easy | `len(board.pieces(BISHOP, color)) == 2` and opponent doesn't have the pair — trivial count, high signal |
| Development Lead / Tempi | **Implemented** (`piece_activity.py: compute_development`) | — | Currently per-side count; could add a direct differential ("White is +1 tempo") in the synthesizer |
| Space Advantage / Central Clamping | Partially implemented (`piece_activity.py: compute_center_control` only covers d4/e4/d5/e5) | Easy | Generalize to "space" = squares beyond the player's own half attacked and not blocked by own pawns — a standard space-count metric, straightforward extension |
| Piece Coordination / Harmonious Defense | Not implemented | Medium–Hard | Build a mutual-defense graph (`board.attackers(color, sq)` for own pieces) and measure density/redundancy. Higher noise risk — this is the fuzziest motif on the list and will need tuning against real games before it's trustworthy |

## Priority 4: King Safety & Attack Vectors

| Motif | Status | Feasibility | Approach |
|---|---|---|---|
| Pawn Shield Integrity | **Implemented** (`king_safety.py: get_shield_pawn_count`) | — | Currently a raw count (0-3); could add "advancement state" (shield pawn still on 2nd/7th rank vs. pushed) for a richer signal |
| Pawn Storm | Not implemented | Hard | Needs tracking enemy pawn advances *toward* the king's file across several moves, not a single before/after diff — this is a longitudinal pattern (rate of advance), best computed at the pipeline level by watching king-file/adjacent-file pawn ranks move over a window of moves |
| King Ring Pressure | **Implemented** (`king_safety.py: get_king_ring_attackers_and_defenders`) | — | — |
| Weak Color Complex near King | Not implemented as king-localized (general version exists: `square_weakness.py: compute_color_complex_control`) | Easy | Intersect the existing color-complex control computation with `get_king_ring_mask` to localize it around the king instead of whole-board |
| Castling Right Denial / King Stranding | Not implemented | Easy | Check `board.has_kingside_castling_rights`/`has_queenside_castling_rights` transitioning to `False` without the king having actually castled, combined with king still on its home file in the middlegame |

---

## Suggested Build Order

1. **Cheap wins first** (all Easy, static, no new architecture): Rook on 7th, Bishop pair, Open/Semi-open files (generalized), Back-rank vulnerability, Castling right denial, Pawn chain/base, Space advantage generalization, King-localized color complex.
2. **Medium, still single-position**: Trapped piece, Relative pin, Skewer, Discovered attack, Overloaded defender, Bad/good bishop.
3. **Needs pipeline-level rework** (multi-ply or multi-move, not a pure `geometry/` delta): Zwischenzug, Deflection/removal of the guard, Pawn storm. These belong closer to `diagnostic_pipeline.py`/`opportunity_analyzer.py`, since they need either engine search or a window of moves rather than one `board_before`/`board_after` pair.
4. **Defer until tuned against real games**: Piece coordination/harmonious defense — highest risk of noisy, low-value output without calibration.

Each new motif should slot into the existing `FeatureDeltaVector` schema (`src/schema/feature_payload.py`) as a new delta field, following the pattern already used by `pawn_deltas`, `king_safety_deltas`, etc., and surfaced via `JSONSynthesizer._extract_primary_drivers`.
