"""Trace (2026-11-24): the decision at 18... (game 4, g1_m036) slice by slice, blocking predictions off and on (argv[1]): per slice, the
commitments on offer, the top bid at the first level and what was chosen."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rung4p, play_turn
from plansworld import give, read_mate_passed
play_turn.switches()
a, w, _, _ = rung4p.load_run("play_traces/20261123_193240/g1_m036.pkl")
for k, v in play_turn.APP_WORLD.items():
    setattr(w, k, v)
w.block_forces_read = sys.argv[1] == "1"
w.shown.update(w.read())
for k in ("felt_znorm", "threat_funding", "commit_by_territory", "territory_outcome", "anti_own_targets"):
    setattr(a.mind.p, k, True)
n0 = w.moved
for s in range(60):
    ch, _ = a.tick(); read_mate_passed(a, ch); give(a, w)
    bids = a.last_rec["levels"][0]["bids"]
    commits = [k for k in bids if k.startswith("commit")]
    top = sorted(bids, key=lambda k: -bids[k])[:2]
    print(f"slice {s + 1}: commitments {len(commits)}, top {[(k[:60], round(bids[k], 2)) for k in top]}, chose {str(ch[0])[:60] if ch else None}")
    if w.moved > n0:
        break
