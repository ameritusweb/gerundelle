"""Does the mind see the grain layer? (the user, 2026-12-06: at slice 204 of the hole game, 330 wet cells scored 333.2, an average of
1.01 a cell; aligning them all would give ~396, "pure direction-work with zero coverage change"; "its log is full of pipe_filled wants".)
Replays the game to the slice and reads: the wants set so far by kind (pipe / grain); every push the mind made, classed by its exact
effect (coverage up, direction only: the score up with the wet cells unchanged, a loss, nothing); and at the slice, the pushes on offer
classed the same way, with the direction-only ones' gains and whether the forces predict a grain effect for them. The reachable direction
gain on this board is the sum over tiles of what a grain reversal keeping the tile's connections would add (most tiles pin their grain to
their connection: 624 of 806 configurations).
Run: PYTHONHASHSEED=0 python -X utf8 trace_grain.py <slice> [--hole] [--chain 3] [--seed 0]"""
import argparse
import collections
import sys

import run
from world import ALONG, ATHWART, inv_id

sys.stdout.reconfigure(encoding="utf-8")
ap = argparse.ArgumentParser()
ap.add_argument("slice", type=int)
ap.add_argument("--hole", action="store_true")
ap.add_argument("--chain", type=int, default=3)
ap.add_argument("--seed", type=int, default=0)
args = ap.parse_args()
a, w = run.build(args.seed, chain=args.chain, hole=args.hole)


def classify(score0, wet0, score1, wet1):
    if score1 > score0 + 1e-9 and abs(wet1 - wet0) < 1e-9:
        return "direction only"
    if score1 > score0 + 1e-9:
        return "coverage up"
    if score1 < score0 - 1e-9:
        return "loss"
    return "nothing"


made = collections.Counter()
made_dir = []
real_act = w.act


def act(inv=None, hold=False):
    if inv is not None and inv in w.invitations():
        sim = w.after(inv)
        kind = classify(w.score(), w.wet_cells(), sim.score(), sim.wet_cells())
        made[kind] += 1
        if kind == "direction only":
            made_dir.append((w.t, inv_id(inv), round(sim.score() - w.score(), 1)))
    return real_act(inv, hold)


w.act = act
for t in range(args.slice):
    run.give(a, w)
    a.mind.potentials = w.potentials()
    a.tick()
while w.pending:
    w.act(None)
wants = collections.Counter(("grain" if "grain" in g else "pipe" if "pipe" in g else "other") for _, g, k in a.sub_log if k == "set")
print(f"slice {w.t}: score {w.score():.1f}, wet {w.wet_cells():.0f} (average {w.score() / max(1, w.wet_cells()):.3f} a cell); wants set by kind {dict(wants)}")
print(f"pushes made by exact effect: {dict(made)}; direction-only pushes made: {made_dir}")
# the offers now
offers = collections.Counter()
dirs = []
preds = {}
for e, n, f, rel, chain in w.push_predictions():
    preds.setdefault(chain[0], []).append(rel)
for inv in w.invitations():
    sim = w.after(inv)
    kind = classify(w.score(), w.wet_cells(), sim.score(), sim.wet_cells())
    offers[kind] += 1
    if kind == "direction only":
        dirs.append((round(sim.score() - w.score(), 1), inv_id(inv), [r for r in preds.get(inv_id(inv), []) if "grain" in r]))
print(f"pushes on offer by exact effect: {dict(offers)}")
print(f"direction-only pushes on offer (gain, push, the grain effects predicted): {sorted(dirs, reverse=True)[:12]}")
# the reachable direction gain: per wet tile, the best score among its placements that keep its wet cells, against now
reach = 0.0
for rc in sorted(w.board):
    name = w.pipe_name[rc]
    best = w.score()
    for inv, (verb, rc_) in w.offered().items():
        if rc_ == rc:
            sim = w.after(inv)
            if abs(sim.wet_cells() - w.wet_cells()) < 1e-9:
                best = max(best, sim.score())
    reach += best - w.score()
athwart = sum(t["athwart"] for t in w.water["tiles"].values())
print(f"cells athwart now {athwart:.0f} of {w.wet_cells():.0f} wet (aligning all would add {athwart * (ALONG - ATHWART):.1f}); "
      f"reachable by one push a tile keeping coverage: {reach:.1f}")
