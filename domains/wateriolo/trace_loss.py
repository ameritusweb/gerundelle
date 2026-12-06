"""Trace of the owned drying predictions in M's first run (PLAN.md, M; runs/m0_s0: potential_pipe+1_dry and potential_grain+1_idle
were owned regions, so the mind held its own losses as gains). At every prediction stood (SovAgent.stand_prediction, wrapped from
outside) whose effect is a drying or an idling: the region's row (holder, held states, tracked, to-gain) and the loss flag the instance
got. Reads the mind's records only.
Run: PYTHONHASHSEED=0 python -X utf8 trace_loss.py [seed] [slices]"""
import sys

import run

sys.stdout.reconfigure(encoding="utf-8")
seed = int(sys.argv[1]) if len(sys.argv) > 1 else 0
n = int(sys.argv[2]) if len(sys.argv) > 2 else 30
a, w = run.build(seed)
orig = a.stand_prediction


def stand(effect, t0, n_, rel, pid, by):
    ins = orig(effect, t0, n_, rel, pid, by)
    if effect.endswith(("_dry", "_idle", "_athwart", "_meeting")) and ins is not None:
        terr = a.mind.territory
        r = a.owner_of(effect)
        row = terr.rows.get(r, {})
        print(f"t {a.mind.t}: stood {effect} (rel {rel}, by {by[:40]}): loss {ins.get('loss')}; region {r} holder {row.get('holder')} "
              f"held_states {sorted(row.get('held_states') or ())} tracked {row.get('tracked')} gone {row.get('gone')} "
              f"to_gain {r in (terr.__dict__.get('to_gain') or ())} shown {w.shown.get(r)}")
    return ins


a.stand_prediction = stand
for t in range(n):
    run.give(a, w)
    a.mind.potentials = w.potentials()
    a.tick()
preds = {r: row.get("holder") for r, row in a.mind.territory.rows.items() if row.get("prediction")}
print("owned-prediction regions:", preds)
