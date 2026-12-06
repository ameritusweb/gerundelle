"""Why don't challenges help a carried mind? (2026-11-20: fresh minds with open_mindedness 1 saved 21 of 30 against 15 off; a mind
carried through the 30 positions saved 9-10 whatever its open-mindedness.) One carried mind (om 2: it challenges nearly everything),
seed 0, the first 12 positions; for each: how the move was chosen (route), whether the tool had told it the chosen move loses
(assumption_breaks), how many moves on offer carried a told loss, the chosen move's felt defense, and the best defense on offer.
Run (PYTHONHASHSEED=0): python -u -X utf8 trace_carried.py"""
import json
import sys

import chess

sys.path.insert(0, ".")
from assume import net_after  # noqa: E402
from chessduel import WHITE, new_mind  # noqa: E402
from experience_vs_fresh import seat_at  # noqa: E402
from league import PROFILES  # noqa: E402
from plansworld import give, read_mate_passed  # noqa: E402

positions = json.load(open("evidence/assume_positions.json"))
a, w = new_mind(WHITE, PROFILES["accepting_patient"], seed=0, half_moves=300)
for k in ("held_losses_by_state", "starved_experiments_go"):
    setattr(a.mind.p, k, True)
a.mind.p.open_mindedness = 2.0
for k, p in enumerate(positions[:12]):
    w = seat_at(a, p["fen"], 0)
    seen = []
    for i in range(60):
        m0 = w.moved
        a._route = None
        committed = bool(a.__dict__.get("committed"))
        c, _ = a.tick()
        read_mate_passed(a, c)
        give(a, w)
        br = a.__dict__.get("assumption_breaks") or {}
        d = a.mind.__dict__.get("anti_defense") or {}
        if w.moved > m0:
            cid = f"{c[0]}_push:{c[1]}_{c[2]}"
            route = a.__dict__.get("_route") or (("commit", None) if committed or a.__dict__.get("committed") else ("?", None))
            uci = c[0].split(" ", 1)[1] if " " in c[0] else c[0]
            print(json.dumps(dict(k=k, slices=i + 1, chosen=uci, route=route[0], told_loss_on_chosen=br.get(cid),
                                  told_losses=sum(1 for v in br.values() if v < 0), defense_chosen=round(d.get(cid, 0), 2),
                                  defense_best=round(max(d.values()), 2) if d else None, net=net_after(chess.Board(p["fen"]), chess.Move.from_uci(uci)),
                                  goal=str(a.goal)[:40], stack=len(a.stack))), flush=True)
            break
    else:
        print(json.dumps(dict(k=k, moved=False)), flush=True)
