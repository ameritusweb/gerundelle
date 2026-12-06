"""Instrument I.b (PLAN.md; blockbreaker's trace_conditions.py ported): are the SOV's conditions valid? The mind splits a push on a
condition (Meta.differentiate: conditioned_by). Checked against ground truth over the whole run: at every push, what its landing truly
brought (the world copied and landed, deterministic) and the facts the mind perceived when it chose. A split's condition holds if, on every
case of that push since the split formed (its parents' conditions selecting them), the change it claims comes with the condition and not
without (the meta layer's own test, 0.5 apart), not only on the few cases it was made from; and it bears on the water if it names the
world's structure (a side's doing or a pipe's), which is what decides where the water goes.
Run: PYTHONHASHSEED=0 python -X utf8 trace_conditions.py [seed] [slices] [n]"""
import collections
import sys

import run
from world import PUSHES, WaterWorld


def effects(world, inv):
    """The effects of this push landed, as "<object>_<state>" at the push's slice or the landing (trace_relations.py's; not imported from
    there, whose module runs its own mind)."""
    out = set()
    for d in WaterWorld.act(world, inv) + WaterWorld.act(world, None):
        o, ch = d.split(": ", 1)
        out.add(f"{o}_{ch.split(' -> ')[1]}")
    return out


sys.stdout.reconfigure(encoding="utf-8")
seed = int(sys.argv[1]) if len(sys.argv) > 1 else 0
n = int(sys.argv[2]) if len(sys.argv) > 2 else 300
size = int(sys.argv[3]) if len(sys.argv) > 3 else 11
chain = int(sys.argv[4]) if len(sys.argv) > 4 else 1
names = len(sys.argv) > 5
name_level = 0 if names and sys.argv[5].endswith("0") else 1   # ("names0": level 0)
a, w = run.build(seed, size, chain=chain, names=names, name_level=name_level)
cases = []   # (facts perceived when it chose, what the landing brought, slice, push id's stem)
real_act = w.act


def act(inv=None, hold=False):
    if inv is not None and inv[0].startswith(PUSHES) and inv in w.invitations():
        came_ = effects(w.simulation(), inv)
        cases.append((frozenset(f"{o}_{s}" for o, s in w.shown.items()), came_, a.mind.t, f"{inv[0]}_push:{inv[1]}"))
    return real_act(inv, hold)


w.act = act
for t in range(n):
    run.give(a, w)
    a.mind.potentials = w.potentials()
    a.tick()
print(f"seed {seed}, {n} slices: {len(cases)} pushes; score {w.history[0][1]:.1f} -> {w.score():.1f} of {w.ceiling:.1f}")

meta = a.mind.meta
out = collections.Counter()
rows = []
for k, sp in meta.splits.items():
    if not k.startswith(PUSHES):
        continue
    path = k.split("|")[1:]
    sel = lambda f: all((seg[4:] not in f) if seg.startswith("not_") else (seg in f) for seg in path)
    push_ = k.split("|")[0].rsplit("_", 1)[0]   # (the push's stem: its verb and object, whatever the pipe's doing was)
    mine_ = [(f, l) for f, l, tt, pu in cases if sel(f) and tt >= sp["t"] and pu == push_]
    if sp.get("cands"):
        out["in superposition (not yet a claim)"] += 1
        continue
    e_claim = sp.get("change")
    if e_claim is None:
        out["an outcome split (good / bad, not a change: not tested here)"] += 1
        continue
    c = sp["tag"]
    yes = [e_claim in l for f, l in mine_ if c in f]
    no = [e_claim in l for f, l in mine_ if c not in f]
    if len(yes) < 5 or len(no) < 5:
        out["too few cases"] += 1
        rows.append((None, k.split("|")[0][:40] + ("|.." if "|" in k else ""), c, e_claim, len(yes), len(no), "too few cases"))
        continue
    py, pn = sum(yes) / len(yes), sum(no) / len(no)
    holds = abs(py - pn) >= 0.5
    bears = c.lstrip("not_").startswith(("side_", "pipe", "grain"))
    v = ("holds" if holds else "does not hold") + (" (bears on it)" if bears else "")
    out[v] += 1
    rows.append((abs(py - pn), k.split("|")[0][:40] + ("|.." if "|" in k else ""), c, e_claim, f"{py:.2f} vs {pn:.2f}", len(yes), len(no), v))
print("conditions of the mind's splits on pushes, checked on all", len(cases), "pushes:", dict(out))
print("splits (claim, condition, change claimed, P(change | condition) vs P(change | not), cases yes / no, verdict):")
for r in sorted(rows, key=lambda r: (r[0] is None, -(r[0] or 0)))[:20]:
    print("  ", r)
