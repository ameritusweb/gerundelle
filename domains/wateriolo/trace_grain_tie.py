"""Is a grain gain tied into the territory register? (the user, 2026-12-06: "make sure it's correctly tied into an increase in territory".)
At the slice, for the best direction-only push on offer (the score up, the wet cells unchanged): what the forces predict for it (the grain
effects, relative), what defense_now feels for it (its regains and the regions behind them, against the best coverage push), the grain
rows it touches (holder, weight) before; then the push is made on the world and landed, the runner's give reads the water, and the rows
are read again (held now?) with the mind's lived receipt for the push. Reads the mind's records; the one push it makes is the trace's.
Run: PYTHONHASHSEED=0 python -X utf8 trace_grain_tie.py <slice> [--hole] [--chain 3] [--seed 0]"""
import argparse
import sys

import run
from world import inv_id

sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser()
ap.add_argument("slice", type=int)
ap.add_argument("--hole", action="store_true")
ap.add_argument("--chain", type=int, default=3)
ap.add_argument("--seed", type=int, default=0)
args = ap.parse_args()
a, w = run.build(args.seed, chain=args.chain, hole=args.hole)
for t in range(args.slice):
    run.give(a, w)
    a.mind.potentials = w.potentials()
    a.tick()
while w.pending:
    w.act(None)
run.give(a, w)
terr = a.mind.territory
score0, wet0 = w.score(), w.wet_cells()
cands = []
for inv in w.invitations():
    sim = w.after(inv)
    if sim.score() > score0 + 1e-9 and abs(sim.wet_cells() - wet0) < 1e-9:
        cands.append((sim.score() - score0, inv))
if not cands:
    print(f"slice {w.t}: no direction-only push on offer")
    sys.exit()
gain, inv = max(cands)
cid = inv_id(inv)
print(f"slice {w.t}: score {score0:.1f}, wet {wet0:.0f}; best direction-only push {cid} (+{gain:.1f}); {len(cands)} such on offer")
preds = [(e, n, rel, chain) for e, n, f, rel, chain in w.push_predictions() if chain[0] == cid]
print("  the forces predict for it:", [(e, rel) for e, n, rel, chain in preds])
# the felt defense, as the mind computes it this tick
invs = {inv_id(i): i for i in w.invitations()}
a.defense_now(invs)
parts = (a.__dict__.get("_defense_parts") or {}).get(cid) or {}
anti = (a.mind.__dict__.get("anti_defense") or {}).get(cid)
print(f"  defense felt {anti}; loses {parts.get('loses')} regains {parts.get('regains')}; regions back {parts.get('back')}; lost {parts.get('lost')}")
best_cov = max(((w.after(i).score() - score0, inv_id(i)) for i in w.invitations()), default=None)
print(f"  the best push on offer by exact score: {best_cov[1]} (+{best_cov[0]:.1f}), felt {(a.mind.__dict__.get('anti_defense') or {}).get(best_cov[1])}")
effects = sorted(w.effects_after(inv))
grains = [e for e in effects if e.startswith("grain")]
rows = {e.rsplit("_", 1)[0]: terr.rows.get(e.rsplit("_", 1)[0], {}) for e in grains}
print("  grain effects:", grains)
for r, row in rows.items():
    print(f"    before: {r}: holder {row.get('holder')}, held_states {sorted(row.get('held_states') or ())}, weight {w.region_weight(r)}, to_gain {r in (terr.__dict__.get('to_gain') or ())}")
# make the push and land it, the runner reading the water
w.act(inv)
w.act(None)
run.give(a, w)
print(f"  after: score {w.score():.1f}, wet {w.wet_cells():.0f}")
for r in rows:
    row = terr.rows.get(r, {})
    print(f"    after: {r}: holder {row.get('holder')}, shown {w.shown.get(r)}")
