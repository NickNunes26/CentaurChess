import chess
import chess.pgn
import contextlib
import io
import os
from typing import Callable, List, Optional
from ..engine.stockfish_runner import StockfishRunner
from ..maia.maia_runner import MaiaRunner
from ..maia.lc0_runner import Lc0Runner
from ..geometry.feature_extractor import FeatureExtractor
from .json_synthesizer import JSONSynthesizer
from ..schema.diagnostic_payload import ChessDiagnosticPayload

from ..geometry.phase_analyzer import PhaseAnalyzer

class DiagnosticPipeline:
    """
    Complete 5-Layer Neuro-Symbolic Chess Diagnostic Engine Orchestrator.
    """

    def __init__(self, stockfish_path: str, lc0_path: Optional[str] = None, maia_weights_path: Optional[str] = None):
        self.stockfish_runner = StockfishRunner(executable_path=stockfish_path)

        self.lc0_runner: Optional[Lc0Runner] = None
        if lc0_path and maia_weights_path and os.path.exists(lc0_path) and os.path.exists(maia_weights_path):
            self.lc0_runner = Lc0Runner(executable_path=lc0_path, weights_path=maia_weights_path)

        self.maia_runner = MaiaRunner(lc0_runner=self.lc0_runner)

    async def analyze_game(
        self,
        pgn_text: str,
        depth: int = 20,
        max_moves: Optional[int] = None,
        side: Optional[str] = None,
        on_progress: Optional[Callable[[int, int, str], None]] = None
    ) -> List[ChessDiagnosticPayload]:
        pgn_io = io.StringIO(pgn_text)
        game = chess.pgn.read_game(pgn_io)
        if not game:
            raise ValueError("Invalid PGN text provided.")

        # Normalize side parameter
        target_side: Optional[bool] = None  # None = both, True = White, False = Black
        if side:
            side_str = side.lower().strip()
            if side_str in ("white", "w"):
                target_side = chess.WHITE
            elif side_str in ("black", "b"):
                target_side = chess.BLACK

        diagnostics: List[ChessDiagnosticPayload] = []
        board = game.board()

        current_phase = PhaseAnalyzer.detect_phase(board, 0)

        async with contextlib.AsyncExitStack() as stack:
            await stack.enter_async_context(self.stockfish_runner)

            if self.lc0_runner:
                try:
                    await stack.enter_async_context(self.lc0_runner)
                except Exception as exc:
                    print(f"Warning: Lc0/Maia failed to start ({exc}). Falling back to heuristic human-move model.")
                    self.lc0_runner = None
                    self.maia_runner.lc0_runner = None
                    self.maia_runner.has_lc0 = False

            # Initial position eval
            eval_before = await self.stockfish_runner.analyze_position(board.fen(), depth=depth)
            prev_cp = self._to_white_perspective(board.fen(), eval_before.effective_cp)

            total_moves = len(list(game.mainline_moves()))
            if max_moves:
                total_moves = min(total_moves, max_moves)

            move_count = 0
            for move in game.mainline_moves():
                move_count += 1
                if max_moves and move_count > max_moves:
                    break

                fen_before = board.fen()
                is_white = board.turn == chess.WHITE
                move_san = board.san(move)
                move_uci = move.uci()
                move_num = (move_count + 1) // 2

                if on_progress:
                    on_progress(move_count, total_moves, move_san)

                # Advance board
                board.push(move)
                fen_after = board.fen()

                # Phase transition check
                phase_after = PhaseAnalyzer.detect_phase(board, move_num)
                if phase_after != current_phase:
                    phase_transition = f"{current_phase} -> {phase_after}"
                    current_phase = phase_after
                else:
                    phase_transition = None

                # Layer 1: Stockfish Engine Analysis
                engine_eval = await self.stockfish_runner.analyze_position(fen_after, depth=depth)
                eval_after_cp = engine_eval.effective_cp

                # Note: UCI scores are from side-to-move's perspective
                # Normalize so positive is always White advantage
                normalized_eval_after = -eval_after_cp if is_white else eval_after_cp
                normalized_eval_before = prev_cp

                # Skip payload generation if move does not match target side
                if target_side is None or is_white == target_side:
                    # Layer 2: Maia Human Findability Analysis
                    human_dist = await self.maia_runner.evaluate_position(fen_before, move_san)

                    # Layer 3 & 4: Bitboard Feature Extraction
                    feature_deltas = FeatureExtractor.extract_deltas(fen_before, fen_after, move_uci)

                    # Layer 5: Synthesize Diagnostic Payload
                    payload = JSONSynthesizer.synthesize(
                        move_number=move_num,
                        is_white=is_white,
                        played_move_san=move_san,
                        played_move_uci=move_uci,
                        fen_before=fen_before,
                        fen_after=fen_after,
                        eval_before_cp=normalized_eval_before,
                        eval_after_cp=normalized_eval_after,
                        engine_eval=engine_eval,
                        human_dist=human_dist,
                        feature_deltas=feature_deltas,
                        best_move_uci=eval_before.best_move,
                        best_move_san=eval_before.best_move_san,
                        game_phase=current_phase,
                        phase_transition=phase_transition,
                        lines_before=eval_before.multi_pv
                    )

                    diagnostics.append(payload)

                prev_cp = normalized_eval_after
                eval_before = engine_eval


        return diagnostics

    async def refine_moves(
        self,
        diagnostics: List[ChessDiagnosticPayload],
        indices: List[int],
        depth: int = 20,
        on_progress: Optional[Callable[[int, int, str], None]] = None
    ) -> None:
        """
        Re-runs Stockfish analysis at a deeper depth for a subset of already-computed
        diagnostics (mutating the list in place). Only the engine evaluation is
        recomputed; human findability and geometric feature deltas are deterministic
        and reused from the first pass.
        """
        if not indices:
            return

        async with self.stockfish_runner:
            for count, idx in enumerate(indices, 1):
                diag = diagnostics[idx]
                if on_progress:
                    on_progress(count, len(indices), diag.played_move_san)
                is_white = diag.side == "White"

                eval_before = await self.stockfish_runner.analyze_position(diag.fen_before, depth=depth)
                eval_after = await self.stockfish_runner.analyze_position(diag.fen_after, depth=depth)

                normalized_before = self._to_white_perspective(diag.fen_before, eval_before.effective_cp)
                normalized_after = self._to_white_perspective(diag.fen_after, eval_after.effective_cp)

                diagnostics[idx] = JSONSynthesizer.synthesize(
                    move_number=diag.move_number,
                    is_white=is_white,
                    played_move_san=diag.played_move_san,
                    played_move_uci=diag.played_move_uci,
                    fen_before=diag.fen_before,
                    fen_after=diag.fen_after,
                    eval_before_cp=normalized_before,
                    eval_after_cp=normalized_after,
                    engine_eval=eval_after,
                    human_dist=diag.human_findability,
                    feature_deltas=diag.feature_deltas,
                    best_move_uci=eval_before.best_move,
                    best_move_san=eval_before.best_move_san,
                    game_phase=diag.game_phase,
                    phase_transition=diag.phase_transition,
                    lines_before=eval_before.multi_pv
                )

    @staticmethod
    def _to_white_perspective(fen: str, raw_score_cp: int) -> float:
        """Converts a raw UCI score (side-to-move perspective) into White's perspective."""
        board = chess.Board(fen)
        return raw_score_cp if board.turn == chess.WHITE else -raw_score_cp


