import asyncio
import os
import sys
from typing import List, Optional, Callable, Dict

class UCIProtocol:
    def __init__(self, executable_path: str, extra_args: Optional[List[str]] = None):
        if not os.path.exists(executable_path):
            raise FileNotFoundError(f"Engine binary not found at: {executable_path}")
        self.executable_path = executable_path
        self.extra_args = extra_args or []
        self.process: Optional[asyncio.subprocess.Process] = None

    async def start(self):
        """Starts the UCI subprocess."""
        self.process = await asyncio.create_subprocess_exec(
            self.executable_path,
            *self.extra_args,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.DEVNULL
        )
        await self.send_command("uci")
        await self.wait_for("uciok")
        await self.send_command("isready")
        await self.wait_for("readyok")

    async def send_command(self, command: str):
        """Sends a single line UCI command to stdin."""
        if not self.process or not self.process.stdin:
            raise RuntimeError("Engine process is not running.")
        self.process.stdin.write(f"{command}\n".encode('utf-8'))
        await self.process.stdin.drain()

    async def wait_for(self, expected_keyword: str) -> List[str]:
        """Reads stdout lines until a line containing `expected_keyword` is encountered."""
        lines = []
        if not self.process or not self.process.stdout:
            raise RuntimeError("Engine process is not running.")
        
        while True:
            line_bytes = await self.process.stdout.readline()
            if not line_bytes:
                break
            line = line_bytes.decode('utf-8', errors='ignore').strip()
            lines.append(line)
            if expected_keyword in line:
                break
        return lines

    async def close(self):
        """Terminates the UCI subprocess gracefully."""
        if self.process:
            try:
                await self.send_command("quit")
                await asyncio.wait_for(self.process.wait(), timeout=2.0)
            except Exception:
                if self.process:
                    self.process.kill()
            self.process = None
