"""Why leela_climb's deep-copied minds don't move (traces/climb_smoke3.log: "default chose None" at half-moves 3, 7, 11, every trial, while
the real mind moved) and why the opening's lean read +0.49 for d2d4 while it played g2g4. The game played as leela_climb plays it, up to
the mind's second turn; there, a copy decides slice by slice, then the original, each slice's choice, what act did (moved, pend), the
route, and the lean's inputs. python -u -X utf8 trace_climb_copy.py"""
import copy
import sys

sys.setrecursionlimit(100000)
import leela_climb as lc  # noqa: E402
from plansworld import give, read_capture_passed, read_mate_passed  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")


def slices(a, w, label, cap=25):
    w.actor = "White"
    n = w.moved
    labels = {lab.split(" ", 1)[0]: m.uci() for lab, m in w.offers().items() if " " in lab}
    print(f"--- {label}: moved {w.moved}, turn {w.board.turn}, actor {w.actor}, offers {len(labels)}, pend {w.__dict__.get('pend')}")
    for s in range(cap):
        a._route = None
        choice, rec = a.tick()
        read_mate_passed(a, choice)
        read_capture_passed(a, choice)
        give(a, w)
        top = ((rec or {}).get("levels") or [{}])[-1]
        bids = top.get("bids", {})
        best = sorted(((v, k) for k, v in bids.items() if lc.move_of(k, labels)), reverse=True)[:3]
        print(f"  s{s}: choice {choice and choice[:2]}; moved {w.moved}; pend {w.__dict__.get('pend')}; route {a.__dict__.get('_route')}; "
              f"running {str(a.__dict__.get('running'))[:50]}; committed {bool(a.__dict__.get('committed'))}; watching "
              f"{a.__dict__.get('watching')}; quiet {a.quiet}; best move-bids {[(round(v, 2), lc.move_of(k, labels), k[:30]) for v, k in best]}")
        if w.moved > n:
            return
    print("  (no move)")


a, w, black = lc.build(0, 300)
lc.decide(a, w)   # the mind's first move, as the real game plays it
print("after the first move: moved", w.moved, "turn", w.board.turn)
black.tick()
w.actor = "White"
a.tick()
give(a, w)
print("after Black's reply: moved", w.moved, "turn", w.board.turn)
a2, w2, _ = copy.deepcopy((a, w, black))
slices(a2, w2, "copy")
slices(a, w, "original")
black.close()
