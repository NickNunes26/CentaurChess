# Neuro-Symbolic Chess Diagnostic Engine Pipeline v1.0
## Project Documentation & Architectural Reference

### 1. Project Overview & Objectives
The **Neuro-Symbolic Chess Diagnostic Engine** is an advanced 5-layer diagnostic system designed to analyze chess games from PGN files. It bridges deep engine analysis (Stockfish), human move findability modeling (Maia/Lc0), bitboard geometric feature extraction, and comparative opportunity diagnostics to explain **why** evaluation swings occur in plain language.

---

### 2. Core Architecture & Pipeline Layers

```
   [ PGN Input / Game Sequence ]
                 │
                 ▼
 ┌──────────────────────────────────────────────────────┐
 │  Layer 1: Stockfish Engine Analysis                  │
 │  - Deep Centipawn Eval & MultiPV variations          │
 │  - Recommended Best Move & Shallow vs Deep Deltas    │
 └───────────────────────┬──────────────────────────────┘
                         │
                         ▼
 ┌──────────────────────────────────────────────────────┐
 │  Layer 2: Maia Human Findability Model               │
 │  - Move probability distribution                     │
 │  - Intuition classification (Natural, Calculated)   │
 │  - Real Maia-1500 policy network via Lc0 (lc0/,      │
 │    models/); falls back to a heuristic model only if │
 │    the Lc0 binary or weights are missing/fail to load│
 └───────────────────────┬──────────────────────────────┘
                         │
                         ▼
 ┌──────────────────────────────────────────────────────┐
 │  Layer 3 & 4: Bitboard Geometric & Tactical Features │
 │  - Pawn Structure: Islands, Isolated, Doubled, Passed│
 │  - King Safety: Shield pawns, attackers/defenders    │
 │  - Square Weaknesses: Outposts, holes, color complex │
 │  - Piece Activity: Square mobility, center control   │
 │  - Tactical Triggers: Pins, forks, skewers, undefended│
 └───────────────────────┬──────────────────────────────┘
                         │
                         ▼
 ┌──────────────────────────────────────────────────────┐
 │  Comparative Opportunity Analysis Layer              │
 │  - Compares Played Move vs Engine Best Move          │
 │  - Detects Missed Hanging Pieces, Material Wins,     │
 │    Missed Mates, & Exposed Undefended Pieces          │
 └───────────────────────┬──────────────────────────────┘
                         │
                         ▼
 ┌──────────────────────────────────────────────────────┐
 │  Layer 5: JSON Synthesizer & Phase Analyzer           │
 │  - Game Phase Detection (Opening, Middlegame, Endgame)│
 │  - Selective Key Event Filtering & FEN Evaluations   │
 └──────────────────────────────────────────────────────┘
```

---

### 3. Key Components & File Directory

#### Core Source (`src/`)
- [`src/pipeline/diagnostic_pipeline.py`](file:///d:/Sysmaqs/ChessProject/src/pipeline/diagnostic_pipeline.py): Main orchestrator executing the 5-layer analysis loop for each move.
- [`src/pipeline/json_synthesizer.py`](file:///d:/Sysmaqs/ChessProject/src/pipeline/json_synthesizer.py): Synthesizes engine metrics, human findability, feature deltas, and missed opportunity diagnostics into structured JSON payloads.
- [`src/geometry/opportunity_analyzer.py`](file:///d:/Sysmaqs/ChessProject/src/geometry/opportunity_analyzer.py): Compares played move vs `best_move` on `board_before` to diagnose missed captures, material wins, and tactical blunders.
- [`src/geometry/phase_analyzer.py`](file:///d:/Sysmaqs/ChessProject/src/geometry/phase_analyzer.py): Detects game phase transitions (`Opening -> Middlegame`, `Middlegame -> Endgame`) and formats detailed FEN position evaluations.
- [`src/geometry/feature_extractor.py`](file:///d:/Sysmaqs/ChessProject/src/geometry/feature_extractor.py): Orchestrates delta calculation across all geometric analyzers below, comparing Position A (before move) and Position B (after move).
- [`src/geometry/pawn_structure.py`](file:///d:/Sysmaqs/ChessProject/src/geometry/pawn_structure.py): Computes pawn islands, doubled/isolated/backward/passed pawns, and lever pushes.
- [`src/geometry/king_safety.py`](file:///d:/Sysmaqs/ChessProject/src/geometry/king_safety.py): Computes pawn shield count, king-ring attackers/defenders, open-file proximity, and a heuristic safety score.
- [`src/geometry/square_weakness.py`](file:///d:/Sysmaqs/ChessProject/src/geometry/square_weakness.py): Detects outposts, permanent holes, and light/dark color-complex control.
- [`src/geometry/piece_activity.py`](file:///d:/Sysmaqs/ChessProject/src/geometry/piece_activity.py): Computes per-piece mobility, center control, and development tempo.
- [`src/geometry/tactics.py`](file:///d:/Sysmaqs/ChessProject/src/geometry/tactics.py): Detects newly created pins, forks, and undefended pieces between two positions.
- [`src/geometry/bitboard_utils.py`](file:///d:/Sysmaqs/ChessProject/src/geometry/bitboard_utils.py): Shared bitboard masks/helpers (file masks, king ring, pawn shield squares) used across geometry analyzers.
- [`src/engine/stockfish_runner.py`](file:///d:/Sysmaqs/ChessProject/src/engine/stockfish_runner.py): Parses Stockfish MultiPV UCI output into structured `EngineEvaluation` payloads (best move, score, shallow-vs-deep delta).
- [`src/engine/uci_protocol.py`](file:///d:/Sysmaqs/ChessProject/src/engine/uci_protocol.py): Low-level async subprocess wrapper implementing raw UCI command send/receive.
- [`src/maia/maia_runner.py`](file:///d:/Sysmaqs/ChessProject/src/maia/maia_runner.py): Evaluates human move distributions and findability ranks, using the real Maia policy (via `Lc0Runner`) when available and a hand-tuned heuristic fallback otherwise.
- [`src/maia/lc0_runner.py`](file:///d:/Sysmaqs/ChessProject/src/maia/lc0_runner.py): Async Lc0 subprocess wrapper. Loads a Maia weights file, enables `VerboseMoveStats`, and parses lc0's per-move `(P: xx.xx%)` policy output into a `{uci_move: probability}` distribution using a single-node search (raw policy head, not MCTS-refined visits).
- **`lc0/`** and **`models/`** (project root, not under `src/`): the downloaded Lc0 CPU binary (`lc0/lc0.exe`, from the [lc0 releases](https://github.com/LeelaChessZero/lc0/releases), Windows CPU/OpenBLAS build) and Maia network weights (`models/maia-1500.pb.gz`, from [CSSLab/maia-chess](https://github.com/CSSLab/maia-chess)). If either is missing, `MaiaRunner` automatically falls back to the heuristic model.
- [`src/schema/diagnostic_payload.py`](file:///d:/Sysmaqs/ChessProject/src/schema/diagnostic_payload.py): Pydantic schema for the final output payload and move classification enum.
- [`src/schema/engine_payload.py`](file:///d:/Sysmaqs/ChessProject/src/schema/engine_payload.py): Pydantic schema for Stockfish evaluation results and MultiPV lines.
- [`src/schema/feature_payload.py`](file:///d:/Sysmaqs/ChessProject/src/schema/feature_payload.py): Pydantic schema for all geometric feature deltas (pawn, king safety, square weakness, activity, tactical triggers).

#### Entry Point & Tests
- [`main.py`](file:///d:/Sysmaqs/ChessProject/main.py): CLI interface supporting user PGN files, side selection, depth control, move filtering (`--max-moves`), and JSON output control.
- [`tests/`](file:///d:/Sysmaqs/ChessProject/tests): Automated test suite (feature extractor, king safety, opportunity analyzer, pawn structure, tactics, piece placement, JSON synthesizer classification, Maia heuristic policy). No tests yet for the pipeline orchestration, engine runners, or the real Lc0/Maia policy path (requires the downloaded binaries).

---

### 4. Summary of Improvements & Feature Additions

1. **Selective Key Move Rendering**:
   - Suppressed move-by-move output spam.
   - Outputs only **Phase Transitions** and **Significant Eval Swings** ($\Delta \ge 1.0$ pawn or non-normal classifications).

2. **Detailed FEN Evaluation at Phase Changes**:
   - On phase transitions (`Opening -> Middlegame` or `Middlegame -> Endgame`), outputs a comprehensive position evaluation of the exact **FEN at that moment** (Material balance, Pawn structure, King safety, Center control, and Stockfish eval).

3. **Side Selection Filtering**:
   - Added `-w` / `--white` for White moves only.
   - Added `-b` / `--black` for Black moves only.
   - Added `--side {white,black,both}` for explicit selection.

4. **Comparative Opportunity Analysis Layer (`OpportunityAnalyzer`)**:
   - Solved the issue where blunders caused by missing a free piece (e.g. `4. e3` instead of `4. Bxd4` in `test.pgn`) were previously misattributed to passive geometric side-effects (`Pawn Shield Degradation`).
   - Prioritizes missed tactical/material opportunities at the top of `primary_structural_drivers`.

5. **JSON Output Suppression by Default**:
   - JSON payload output is hidden by default to keep console output clean.
   - Enabled only when `--json=true` (or `--json`) is passed.

6. **Windows Terminal Encoding Compatibility**:
   - Converted all console strings to 100% ASCII-safe formatting to avoid `UnicodeEncodeError` on Windows CP1252 terminals.

7. **Two-Pass Depth Refinement**:
   - First pass analyzes the full game at `--depth` (default 15).
   - Key moves (phase transitions, significant swings, or non-normal classifications) are then re-analyzed at a deeper `--refine-depth` (default 20) for a more reliable verdict, reusing the deterministic feature deltas/human findability from pass one. Set `--refine-depth 0` to disable.

8. **Real Maia/Lc0 Human Findability Integration**:
   - `src/maia/lc0_runner.py` drives a real Lc0 subprocess loaded with Maia network weights, extracting the network's genuine move-policy distribution via `VerboseMoveStats` (a single-node search returns the raw policy head - Maia's intended query mode for modeling human move choice at its target rating).
   - Fixes bugs found in the heuristic fallback along the way: bishop development bonus checked the wrong home squares (knight squares) and so never fired; knight development didn't check destination quality (`Nh3` tied with `Nf3`); capture weighting used `chess.PieceType` enum ordinals instead of real piece values; en passant was miscounted as a non-capture.
   - Also fixed a `_classify_move` sign-inversion bug where White moves that improved on deeper search were mislabeled `Hidden Blunder ??` instead of `Brilliant !!` (the opponent-perspective raw depth delta was compared against the wrong sign for White).

---

### 5. Command Quick Reference

#### Run sample game (Evans Gambit):
```bash
python main.py
```

#### Analyze a custom PGN file:
```bash
python main.py my_game.pgn
```

#### Analyze White's moves only:
```bash
python main.py my_game.pgn -w
```

#### Analyze Black's moves only:
```bash
python main.py my_game.pgn -b
```

#### Output full JSON payload:
```bash
python main.py my_game.pgn --json=true
```

#### Save JSON results to a report file:
```bash
python main.py my_game.pgn --output report.json
```

#### Adjust Stockfish depth & swing threshold:
```bash
python main.py my_game.pgn --depth 20 --swing-threshold 0.5
```

#### Limit analysis to the first N plies:
```bash
python main.py my_game.pgn --max-moves 20
```

#### Control the second-pass refinement depth (or disable it):
```bash
python main.py my_game.pgn --refine-depth 24
python main.py my_game.pgn --refine-depth 0   # disable the second pass
```

#### Run automated unit tests:
```bash
pytest
```

---

### 6. Human Findability Setup (Lc0 + Maia)

Real Maia integration requires two downloads that are **not** checked into this
repository (they're large binaries, fetched on demand):

- **Lc0 binary**: [LeelaChessZero/lc0 releases](https://github.com/LeelaChessZero/lc0/releases) - the `windows-cpu-openblas` build was used here (no GPU dependency), extracted to `lc0/lc0.exe` (plus its accompanying DLLs in the same folder).
- **Maia weights**: [CSSLab/maia-chess](https://github.com/CSSLab/maia-chess/tree/master/maia_weights) - `maia-1500.pb.gz` (a network trained to predict ~1500-rated human moves) placed at `models/maia-1500.pb.gz`.

If either file is missing at those default paths, `DiagnosticPipeline` silently
falls back to the heuristic model in `MaiaRunner._heuristic_policy` - the CLI
prints which mode is active at the start of every run (`Human Findability Model: ...`).
Other Maia rating buckets (1100-1900) are available at the same GitHub path if a
different target rating is wanted; swap the filename in `DEFAULT_MAIA_WEIGHTS_PATH`
in `main.py`.
