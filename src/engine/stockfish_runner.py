import chess
import asyncio
import os
from typing import Optional, List, Dict
from .uci_protocol import UCIProtocol
from ..schema.engine_payload import EngineEvaluation, MultiPVLine
from ..schema.score import to_cp

class StockfishRunner:
    def __init__(self, executable_path: str, multi_pv: int = 3, threads: Optional[int] = None, hash_mb: int = 512):
        self.executable_path = executable_path
        self.multi_pv = multi_pv
        # Leave two logical processors free for the rest of the system
        self.threads = threads or max(1, (os.cpu_count() or 2) - 2)
        self.hash_mb = hash_mb
        self.protocol: Optional[UCIProtocol] = None
        self._cache: Dict[tuple, EngineEvaluation] = {}

    async def __aenter__(self):
        await self.start()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.stop()

    async def start(self):
        self.protocol = UCIProtocol(self.executable_path)
        await self.protocol.start()
        await self.protocol.send_command(f"setoption name Threads value {self.threads}")
        await self.protocol.send_command(f"setoption name Hash value {self.hash_mb}")
        await self.protocol.send_command(f"setoption name MultiPV value {self.multi_pv}")
        # Once per session: the hash table is then reused across positions
        await self.protocol.send_command("ucinewgame")
        await self.protocol.send_command("isready")
        await self.protocol.wait_for("readyok")

    async def stop(self):
        if self.protocol:
            await self.protocol.close()
            self.protocol = None

    async def analyze_position(self, fen: str, depth: int = 20) -> EngineEvaluation:
        cached = self._cache.get((fen, depth))
        if cached:
            return cached

        if not self.protocol:
            await self.start()

        assert self.protocol is not None

        await self.protocol.send_command(f"position fen {fen}")
        await self.protocol.send_command(f"go depth {depth}")

        lines = await self.protocol.wait_for("bestmove")

        # Parse output lines
        shallow_eval_cp: Optional[int] = None
        deep_eval_cp: Optional[int] = None
        deep_mate_in: Optional[int] = None
        best_move_uci: str = ""
        multipv_dict: Dict[int, MultiPVLine] = {}

        board_base = chess.Board(fen)

        for line in lines:
            if "lowerbound" in line or "upperbound" in line:
                continue

            parts = line.split()

            if line.startswith("info") and "score" in line:
                # Extract depth
                if "depth" not in parts:
                    continue
                d_idx = parts.index("depth")
                try:
                    d = int(parts[d_idx + 1])
                except (ValueError, IndexError):
                    continue

                # Extract MultiPV rank
                pv_rank = 1
                if "multipv" in parts:
                    mpv_idx = parts.index("multipv")
                    try:
                        pv_rank = int(parts[mpv_idx + 1])
                    except (ValueError, IndexError):
                        pass

                # Extract Score
                score_cp = None
                mate_in = None
                if "cp" in parts:
                    cp_idx = parts.index("cp")
                    try:
                        score_cp = int(parts[cp_idx + 1])
                    except (ValueError, IndexError):
                        pass
                elif "mate" in parts:
                    m_idx = parts.index("mate")
                    try:
                        mate_in = int(parts[m_idx + 1])
                    except (ValueError, IndexError):
                        pass

                # Extract PV moves
                pv_moves: List[str] = []
                if "pv" in parts:
                    pv_start = parts.index("pv") + 1
                    pv_moves = parts[pv_start:]

                # Convert PV UCI moves to SAN
                pv_san: List[str] = []
                temp_board = board_base.copy()
                for m_str in pv_moves:
                    try:
                        move = chess.Move.from_uci(m_str)
                        if temp_board.is_legal(move):
                            pv_san.append(temp_board.san(move))
                            temp_board.push(move)
                        else:
                            break
                    except Exception:
                        break

                # Track shallow eval (depth <= 12 for line 1)
                has_score = score_cp is not None or mate_in is not None
                if d <= 12 and pv_rank == 1 and has_score:
                    shallow_eval_cp = to_cp(score_cp, mate_in)

                # Track final deep eval
                # Replace both together so a stale cp score can't outlive a later mate
                if pv_rank == 1 and has_score:
                    deep_eval_cp, deep_mate_in = score_cp, mate_in

                # Save or update MultiPV dict
                multipv_dict[pv_rank] = MultiPVLine(
                    pv_rank=pv_rank,
                    score_cp=score_cp,
                    mate_in=mate_in,
                    pv_moves=pv_moves,
                    pv_san=pv_san
                )

            elif line.startswith("bestmove"):
                best_move_uci = parts[1]

        # Convert best move to SAN
        best_move_san = None
        if best_move_uci and best_move_uci != "(none)":
            try:
                bm = chess.Move.from_uci(best_move_uci)
                if board_base.is_legal(bm):
                    best_move_san = board_base.san(bm)
            except Exception:
                pass

        multipv_list = [multipv_dict[k] for k in sorted(multipv_dict.keys())]
        has_deep = deep_eval_cp is not None or deep_mate_in is not None
        depth_delta = (to_cp(deep_eval_cp, deep_mate_in) - shallow_eval_cp) if (has_deep and shallow_eval_cp is not None) else None

        result = EngineEvaluation(
            fen=fen,
            depth=depth,
            score_cp=deep_eval_cp,
            mate_in=deep_mate_in,
            best_move=best_move_uci,
            best_move_san=best_move_san,
            multi_pv=multipv_list,
            shallow_eval_cp=shallow_eval_cp,
            depth_delta_cp=depth_delta
        )
        self._cache[(fen, depth)] = result
        return result
