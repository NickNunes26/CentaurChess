import sys
import os
import asyncio
import json
import argparse
from src.pipeline.diagnostic_pipeline import DiagnosticPipeline
from src.geometry.phase_analyzer import PhaseAnalyzer
from src.schema.diagnostic_payload import MoveKind, MomentKind
from src.schema.score import format_eval

DEFAULT_STOCKFISH_PATH = os.path.join(
    os.path.dirname(__file__),
    "stockfish",
    "stockfish",
    "stockfish-windows-x86-64-avx2.exe"
)

DEFAULT_LC0_PATH = os.path.join(os.path.dirname(__file__), "lc0", "lc0.exe")
DEFAULT_MAIA_WEIGHTS_PATH = os.path.join(os.path.dirname(__file__), "models", "maia-1500.pb.gz")

SAMPLE_PGN = """
[Event "Sample Game"]
[Site "Local"]
[Date "2026.08.28"]
[White "Player A"]
[Black "Player B"]
[Result "*"]

1. e4 e5 2. Nf3 Nc6 3. Bc4 Bc5 4. b4 Bxb4 5. c3 Ba5 6. d4 exd4 7. O-O d3 8. Qb3 Qf6 9. e5 Qg6 10. Re1 Nge7 11. Ba3 b5 *
"""

def format_delta(diag) -> str:
    # A pawn difference is meaningless when either side of the swing is a mate score
    if any(format_eval(cp).startswith("#") for cp in (diag.eval_before_cp, diag.eval_after_cp)):
        return ""
    return f" (Delta: {diag.eval_swing_cp / 100.0:.2f} pawns)"

def show_progress(done: int, total: int, move_san: str) -> None:
    print(f"  [{done}/{total}] {move_san}", flush=True)

def format_moment(diag) -> str:
    m = diag.critical_moment
    odds = "unknown" if m.human_probability is None else f"{m.human_probability * 100:.1f}%"
    lines = [f"\n [*] {m.kind.value.upper()}: Move {diag.move_number} ({diag.side}): {diag.played_move_san}"]
    if m.kind == MomentKind.BRILLIANT:
        lines.append(f"   * Sound sacrifice that a 1500 player picks {odds} of the time")
    else:
        outcome = "Found it" if m.found else f"Missed it, played {diag.played_move_san}"
        lines.append(f"   * Only {m.key_move_san} holds (next best loses {m.second_best_gap * 100:.0f}% winning chance)")
        lines.append(f"   * A 1500 player picks it {odds} of the time. {outcome}.")
    return "\n".join(lines)

async def main():
    parser = argparse.ArgumentParser(description="Neuro-Symbolic Chess Diagnostic Engine Pipeline")
    parser.add_argument("pgn_file", nargs="?", help="Path to a PGN file (e.g. my_game.pgn)")
    parser.add_argument("--depth", type=int, default=15, help="Stockfish engine depth (default: 15)")
    parser.add_argument("--max-moves", type=int, default=None, help="Max moves to analyze (default: analyze full game)")
    parser.add_argument("--output", type=str, default=None, help="Path to save output JSON payload")
    parser.add_argument("--json", type=str, nargs="?", const="true", default="false", help="Display JSON payload at the end (default: false, set --json=true to enable)")
    parser.add_argument("--swing-threshold", type=float, default=1.0, help="Eval swing threshold in pawns to display move (default: 1.0 pawn)")
    parser.add_argument("--refine-depth", type=int, default=20, help="Stockfish depth for the second-pass refinement of key moves (default: 20). Set to 0 to disable refinement.")
    
    side_group = parser.add_mutually_exclusive_group()
    side_group.add_argument("-w", "--w", "--white", dest="side_white", action="store_true", help="Analyze White's moves only")
    side_group.add_argument("-b", "--b", "--black", dest="side_black", action="store_true", help="Analyze Black's moves only")
    side_group.add_argument("--side", choices=["white", "black", "both"], default="both", help="Specify side to analyze (default: both)")
    
    args = parser.parse_args()

    show_json = str(args.json).lower() in ("true", "1", "yes")

    if args.side_white:
        selected_side = "white"
    elif args.side_black:
        selected_side = "black"
    else:
        selected_side = args.side

    stockfish_path = DEFAULT_STOCKFISH_PATH
    if not os.path.exists(stockfish_path):
        print(f"Error: Stockfish binary not found at {stockfish_path}")
        sys.exit(1)

    if args.pgn_file:
        if not os.path.exists(args.pgn_file):
            print(f"Error: File not found: {args.pgn_file}")
            sys.exit(1)
        with open(args.pgn_file, "r", encoding="utf-8") as f:
            pgn_text = f.read()
        print(f"Loaded PGN from file: {args.pgn_file}\n")
    else:
        print("No PGN file specified. Analyzing sample game (Evans Gambit)...\n")
        pgn_text = SAMPLE_PGN

    print("=========================================================")
    print(" Neuro-Symbolic Chess Diagnostic Engine Pipeline v1.0")
    print("=========================================================\n")

    pipeline = DiagnosticPipeline(
        stockfish_path=stockfish_path,
        lc0_path=DEFAULT_LC0_PATH,
        maia_weights_path=DEFAULT_MAIA_WEIGHTS_PATH
    )

    human_model = "Maia-1500 (real Lc0 policy network)" if pipeline.maia_runner.has_lc0 else "Heuristic fallback (Lc0/Maia weights not found)"
    print(f"Human Findability Model: {human_model}\n")

    print(f"Analyzing... (Side: {selected_side.capitalize()}, Depth: {args.depth}, Max Moves: {args.max_moves or 'Full Game'})\n")
    diagnostics = await pipeline.analyze_game(pgn_text, depth=args.depth, max_moves=args.max_moves, side=selected_side, on_progress=show_progress)

    swing_threshold_cp = args.swing_threshold * 100.0

    # Second pass: re-analyze only the key moves (phase transitions or significant
    # swings/classifications) at a deeper depth for a more reliable verdict.
    if args.refine_depth and args.refine_depth > 0:
        refine_indices = [
            i for i, diag in enumerate(diagnostics)
            if diag.phase_transition is not None
            or (diag.critical_moment is not None and diag.critical_moment.kind != MomentKind.ONLY_MOVE)
            or diag.eval_swing_cp >= swing_threshold_cp
            or diag.classification not in (MoveKind.NORMAL, MoveKind.GOOD)
        ]
        if refine_indices:
            print(f"Refining {len(refine_indices)} key move(s) at depth {args.refine_depth}...\n")
            await pipeline.refine_moves(diagnostics, refine_indices, depth=args.refine_depth, on_progress=show_progress)

    displayed_moves_count = 0

    for diag in diagnostics:
        is_phase_transition = diag.phase_transition is not None
        is_large_swing = (diag.eval_swing_cp >= swing_threshold_cp) or (diag.classification not in (MoveKind.NORMAL, MoveKind.GOOD))

        has_moment = diag.critical_moment is not None and diag.critical_moment.kind != MomentKind.ONLY_MOVE
        if has_moment:
            print(format_moment(diag))
            if not (is_phase_transition or is_large_swing):
                displayed_moves_count += 1

        # Only display key moves: Phase Transitions or Large Point Swings
        if is_phase_transition:
            displayed_moves_count += 1
            phase_from, phase_to = diag.phase_transition.split(" -> ")
            formatted_eval = PhaseAnalyzer.format_detailed_fen_eval(
                fen=diag.fen_after,
                move_number=diag.move_number,
                side_played=diag.side,
                move_san=diag.played_move_san,
                phase_from=phase_from,
                phase_to=phase_to,
                eval_cp=diag.eval_after_cp
            )
            print(formatted_eval)

        elif is_large_swing:
            displayed_moves_count += 1
            print(f"\n--------------------------------------------------------------------------------")
            print(f" [!] SIGNIFICANT EVAL SWING: Move {diag.move_number} ({diag.side}): {diag.played_move_san}  [{diag.classification.value}]")
            print(f"   * Eval Swing: {format_eval(diag.eval_before_cp)} -> {format_eval(diag.eval_after_cp)}{format_delta(diag)}")
            print(f"   * Human Findability: {diag.human_findability.intuition_classification} (Rank: #{diag.human_findability.played_move_rank}, Prob: {diag.human_findability.played_move_prob * 100:.1f}%)")
            print(f"   * Primary Structural Drivers:")
            for driver in diag.primary_structural_drivers:
                print(f"     - {driver}")
            print(f"--------------------------------------------------------------------------------")


    print(f"\nAnalysis complete. Displayed {displayed_moves_count} key move event(s) out of {len(diagnostics)} analyzed move(s).")

    # Output JSON file if requested
    if args.output and diagnostics:
        payloads = [diag.model_dump() for diag in diagnostics]
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(payloads, f, indent=2)
        print(f"\nSuccessfully saved diagnostic results to {args.output}")

    # Display JSON in console ONLY if --json=true / --json was specified
    if show_json and diagnostics:
        print("\n---------------------------------------------------------")
        print("Full Diagnostic JSON Payload:")
        print("---------------------------------------------------------")
        payloads = [diag.model_dump() for diag in diagnostics]
        print(json.dumps(payloads, indent=2))

if __name__ == "__main__":
    asyncio.run(main())


