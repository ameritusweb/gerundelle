"""Check (2026-11-23): a mind saved as play_mind now saves it before each move loads back (rung4p.load_run) and decides the same move."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rung4p
from trace_nf6c import build, human, mind
a, w = build(1, True)
human(a, w, "e2e4")
rung4p.save_run("traces/test_play_save.pkl", a, w, None, {"fen": w.board.to_fen()})
print("original:", mind(a, w).split()[0])
a2, w2, _, st = rung4p.load_run("traces/test_play_save.pkl")
print("reloaded:", mind(a2, w2).split()[0], st)
