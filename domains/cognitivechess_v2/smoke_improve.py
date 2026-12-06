"""Smoke check of Params.improvement_territory (2026-11-20): two 40-half-move games, seed 0, with the gains-as-losses fix. Reports the
ways closed, the bests held, and how often options were weighed as predicted gains of meta-territory (share of options, gain size).
Run: set PYTHONHASHSEED=0; python -u -X utf8 smoke_improve.py"""
import statistics as st_
import sys

sys.path.insert(0, ".")
from chessduel import WHITE, new_mind  # noqa: E402
from gameworld import RandomSide  # noqa: E402
from league import PROFILES  # noqa: E402
from plansworld import give, read_mate_passed  # noqa: E402
from rung4 import TURN_STEPS  # noqa: E402

a, w = new_mind(WHITE, PROFILES["accepting_patient"], seed=0, half_moves=40)
a.mind.p.improvement_territory = True
a.mind.p.held_losses_by_state = True
black = RandomSide(w, 0)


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
og = st.get("option_gains", [])
print("games", w.games, "| slices", a.mind.t, "| ways closed", len(st["log"]), "| bests held", len(st["best"]))
print(f"slices with some option a predicted gain: {len(og)} of {a.mind.t}")
if og:
    print(f"share of options with a gain, per slice: median {st_.median(x[1] / max(1, x[2]) for x in og):.2f}; "
          f"gain size: max {max(x[3] for x in og)}, median of the slice's max {st_.median(x[3] for x in og)}")
print("first few (slice, options with a gain, options, max gain):", og[:8])
