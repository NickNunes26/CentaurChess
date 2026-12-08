import re
import chess
from typing import Dict, Optional
from ..engine.uci_protocol import UCIProtocol

# Matches lc0's "VerboseMoveStats" output, e.g.:
# info string e2e4  (322 ) N:       0 (+ 0) (P: 50.22%) (WL:  -.-----) (D: -.---) ...
_POLICY_LINE_RE = re.compile(r"^info string (\S+)\s+\(.*?\)\s+N:.*?\(P:\s*([\d.]+)%\)")

class Lc0Runner:
    """
    Async wrapper around an Lc0 subprocess loaded with Maia network weights.
    Extracts the network's raw policy distribution (its move-probability
    prediction) for a position via VerboseMoveStats, using a single-node
    search so the result is the untouched policy head output rather than
    an MCTS-refined visit distribution - this is how Maia is meant to be
    queried to approximate human move choice at its target rating.
    """

    def __init__(self, executable_path: str, weights_path: str, nodes: int = 1):
        self.executable_path = executable_path
        self.weights_path = weights_path
        self.nodes = nodes
        self.protocol: Optional[UCIProtocol] = None

    async def __aenter__(self):
        await self.start()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.stop()

    async def start(self):
        self.protocol = UCIProtocol(
            self.executable_path,
            extra_args=[f"--weights={self.weights_path}"]
        )
        await self.protocol.start()
        await self.protocol.send_command("setoption name VerboseMoveStats value true")
        await self.protocol.send_command("isready")
        await self.protocol.wait_for("readyok")

    async def stop(self):
        if self.protocol:
            await self.protocol.close()
            self.protocol = None

    async def get_move_policy(self, fen: str) -> Dict[str, float]:
        """Returns a {uci_move: probability} policy distribution for the given position."""
        if not self.protocol:
            await self.start()

        assert self.protocol is not None

        await self.protocol.send_command("ucinewgame")
        await self.protocol.send_command("isready")
        await self.protocol.wait_for("readyok")

        await self.protocol.send_command(f"position fen {fen}")
        await self.protocol.send_command(f"go nodes {self.nodes}")

        lines = await self.protocol.wait_for("bestmove")

        board = chess.Board(fen)
        policy: Dict[str, float] = {}
        for line in lines:
            match = _POLICY_LINE_RE.match(line)
            if not match:
                continue
            move_uci, prob_pct = match.group(1), match.group(2)
            try:
                move = chess.Move.from_uci(move_uci)
            except Exception:
                continue
            if not board.is_legal(move):
                continue
            policy[move_uci] = float(prob_pct) / 100.0

        return policy
