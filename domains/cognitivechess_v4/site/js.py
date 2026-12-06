"""The page's bridge, on the desktop (cognitivechess_v4; site_baseline.py, r0.py): sfMate(fen, depth) -> mate in N from the side to move's
view (negative: it is mated), or None — read as site/chess's sf_bridge.js reads Stockfish: before each search `ucinewgame` (its hash
cleared), then `position fen` and `go depth`, every output line read until `bestmove`: a ` score mate N` keeps N, a ` score cp ` lets it
go, the last kept is the answer. Here from the local Stockfish (SITE_SF), over a plain pipe (2026-11-29: first python-chess's analyse,
whose parsing of every info line was 22% of a run's samples, in a thread holding the interpreter; and it kept the hash between searches,
which the page doesn't)."""
import os
import re
import subprocess

_MATE = re.compile(r" score mate (-?\d+)")


class Engine:
    """one Stockfish over a pipe, read as sf_bridge.js reads it"""

    def __init__(self, path=None, threads=1, hash_mb=16):
        self.p = subprocess.Popen([path or os.environ["SITE_SF"]], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, bufsize=1,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self._send("uci")
        self._until("uciok")
        self._send(f"setoption name Threads value {threads}")
        self._send(f"setoption name Hash value {hash_mb}")
        self._send("isready")
        self._until("readyok")

    def _send(self, line):
        self.p.stdin.write(line + "\n")
        self.p.stdin.flush()

    def _until(self, word):
        for line in self.p.stdout:
            if line.startswith(word):
                return line

    def mate(self, fen, depth):
        self._send("ucinewgame")
        self._send(f"position fen {fen}")
        self._send(f"go depth {int(depth)}")
        last = None
        for line in self.p.stdout:
            if line.startswith("bestmove"):
                return last
            if " score " in line:
                m = _MATE.search(line)
                last = int(m.group(1)) if m else None
        return last

    def quit(self):
        try:
            self._send("quit")
            self.p.wait(timeout=5)
        except Exception:   # noqa: BLE001
            self.p.kill()


_eng = None


def sfMate(fen, depth):
    global _eng
    if _eng is None:
        _eng = Engine()
    m = _eng.mate(fen, depth)
    return m if m else None


def _close():   # (the engine closed when Python exits)
    if _eng is not None:
        _eng.quit()


__import__("atexit").register(_close)
