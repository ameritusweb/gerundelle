"""Why leela_climb's lean read +0.49 for strong's d2d4 while the mind played g2g4 (traces/climb_smoke.log, the opening position): one
decision on a copy, every slice's choice and route, and the levels' winners and the bids of d2d4, g2g4 and the top bids.
python -u -X utf8 trace_climb_lean.py"""
import copy
import sys

sys.setrecursionlimit(100000)
import leela_climb as lc  # noqa: E402
from plansworld import give, read_capture_passed, read_mate_passed  # noqa: E402
from rung4 import TURN_STEPS  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
a, w, black = lc.build(0, 300)
a2, w2, _ = copy.deepcopy((a, w, black))
w2.actor = "White"
n = w2.moved
for s in range(TURN_STEPS):
    a2._route = None
    choice, rec = a2.tick()
    read_mate_passed(a2, choice)
    read_capture_passed(a2, choice)
    give(a2, w2)
    print(f"slice {s}: choice {choice and choice[:2]}; route {a2.__dict__.get('_route')}; goal {a2.goal}; running "
          f"{a2.__dict__.get('running')}; queue {a2.__dict__.get('queue')}; committed {bool(a2.__dict__.get('committed'))}")
    for i, lv in enumerate((rec or {}).get("levels") or []):
        bids = lv.get("bids", {})
        mv = lambda u: [(k[:40], round(v, 3)) for k, v in bids.items() if f" {u}_push:" in k]
        top = sorted(bids.items(), key=lambda kv: -kv[1])[:4]
        print(f"   level {i}: winners {[x[:40] for x in lv.get('winners', [])][:5]}; d2d4 {mv('d2d4')}; g2g4 {mv('g2g4')}; "
              f"top {[(k[:40], round(v, 3)) for k, v in top]}")
    if w2.moved > n:
        break
w.close() if hasattr(w, "close") else None
black.close()
