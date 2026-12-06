"""Why didn't the told gain change the move? (POC, 2026-11-20: in the 6 seatings where an assumption was detected and broken, the mind
played another move.) Seats a fresh mind (on) at a position and, on each slice until it moves, prints the felt defense of the tool's move
against the move chosen and the top of the defense, the told gain added, and how the move was chosen.
Run: set PYTHONHASHSEED=0; python -u -X utf8 trace_assume.py <position index>"""
import json
import sys

sys.path.insert(0, ".")
from chessduel import WHITE, new_mind  # noqa: E402
from experience_vs_fresh import seat_at  # noqa: E402
from league import PROFILES  # noqa: E402
from plansworld import give, read_mate_passed  # noqa: E402

k = int(sys.argv[1])
p = json.load(open("evidence/assume_positions.json"))[k]
a, w = new_mind(WHITE, PROFILES["accepting_patient"], seed=0, half_moves=300)
a.mind.p.challenge_assumptions = True
for s_ in ("held_losses_by_state", "starved_experiments_go"):
    setattr(a.mind.p, s_, True)
w = seat_at(a, p["fen"], 0)
for i in range(40):
    m0 = w.moved
    a._route = None
    c, _ = a.tick()
    read_mate_passed(a, c)
    give(a, w)
    br = a.__dict__.get("assumption_breaks") or {}
    d = a.mind.__dict__.get("anti_defense") or {}
    top = sorted(d.items(), key=lambda x: -x[1])[:3]
    print(f"slice {i}: breaks {br} | defense of the tool's move {[(x, round(d.get(x, 0), 2)) for x in br]} | top defense {[(x[-25:], round(v, 2)) for x, v in top]}")
    if w.moved > m0:
        print("moved", c, "route", a.__dict__.get("_route"), "| its defense", round(d.get(f'{c[0]}_push:{c[1]}_{c[2]}', 0), 2))
        break
