"""Smoke check of Params.improvement_options (2026-11-20): two 40-half-move games, seed 0, with improvement_territory and the fix.
Run: set PYTHONHASHSEED=0; python -u -X utf8 smoke_improve2.py"""
import statistics as st_
import sys
import time

sys.path.insert(0, ".")
from chessduel import WHITE, new_mind  # noqa: E402
from gameworld import RandomSide  # noqa: E402
from league import PROFILES  # noqa: E402
from plansworld import give, read_mate_passed  # noqa: E402
from rung4 import TURN_STEPS  # noqa: E402

a, w = new_mind(WHITE, PROFILES["accepting_patient"], seed=0, half_moves=40)
for k in ("improvement_territory", "improvement_options", "held_losses_by_state"):
    setattr(a.mind.p, k, True)
black = RandomSide(w, 0)
t0 = time.time()


def step():
    c, _ = a.tick()
    read_mate_passed(a, c)
    give(a, w)


while len(w.games) < 2:
    if w.board.turn == 1 and not w.over():
        w.actor = "White"
        m0 = w.moved
        for _ in range(TURN_STEPS):
            step()
            if w.moved > m0:
                break
    elif not w.over():
        black.tick()
        w.actor = "White"
        step()
    else:
        w.actor = "White"
        w.pend["Black"] = {}
        step()
st = a._improve
om = st.get("options_made", [])
og = st.get("option_gains", [])
print(f"games {w.games} | slices {a.mind.t} | {time.time() - t0:.0f}s ({(time.time() - t0) / a.mind.t:.1f}s a slice)")
print(f"ways closed {len(st['log'])}, bests {len(st['best'])}, best chains kept {len(st.get('best_chain', {}))}")
if om:
    print(f"imaginings {len(om)}: lines tried median {st_.median(x[1] for x in om)}, plays median {st_.median(x[2] for x in om)}, "
          f"options found (first moves ending an open way) median {st_.median(x[3] for x in om)}, slices with any {sum(x[3] > 0 for x in om)}")
if og:
    print(f"slices with a predicted meta gain: {len(og)}; share of options with one, median {st_.median(x[1] / max(1, x[2]) for x in og):.2f}; "
          f"max gain {max(x[3] for x in og)}")
