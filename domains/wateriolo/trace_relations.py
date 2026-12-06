"""Instrument I.a (PLAN.md): are the SOV's lived relations valid? Ground truth by counterfactual (zodiac's trace_relations.py, ported
through blockbreaker's): at every push the mind makes, a copy of the world lands it, and copies land every other push on offer and
waiting; an effect the push caused is one that came with it and not with some alternative. Then every lived 'causes' relation from a
turn or flip push is compared with what the pushes truly did.
Run: PYTHONHASHSEED=0 python -X utf8 trace_relations.py [seed] [slices] [n]"""
import collections
import sys

import run
from world import PUSHES, WaterWorld, inv_id

sys.stdout.reconfigure(encoding="utf-8")
seed = int(sys.argv[1]) if len(sys.argv) > 1 else 0
n = int(sys.argv[2]) if len(sys.argv) > 2 else 300
size = int(sys.argv[3]) if len(sys.argv) > 3 else 11
chain = int(sys.argv[4]) if len(sys.argv) > 4 else 1
names = len(sys.argv) > 5
name_level = 0 if names and sys.argv[5].endswith("0") else 1   # ("names0": level 0)
a, w = run.build(seed, size, chain=chain, names=names, name_level=name_level)
made_n = collections.Counter()      # push id -> times made
caused = collections.Counter()      # (push id, effect) -> times the push truly caused it
came = collections.Counter()        # (push id, effect) -> times it came after the push at all
real_act = w.act


def effects(world, inv):
    """The effects of this push landed (None: waiting), as "<object>_<state>" at the push's slice or the landing."""
    out = set()
    for d in WaterWorld.act(world, inv) + WaterWorld.act(world, None):
        o, ch = d.split(": ", 1)
        out.add(f"{o}_{ch.split(' -> ')[1]}")
    return out


def act(inv=None, hold=False):
    if inv is not None and inv[0].startswith(PUSHES) and inv in w.invitations():
        with_ = effects(w.simulation(), inv)
        alts = [effects(w.simulation(), alt) for alt in [None] + [i for i in w.invitations() if i != inv]]
        k = inv_id(inv)
        made_n[k] += 1
        for e in with_:
            came[(k, e)] += 1
            if any(e not in alt for alt in alts):
                caused[(k, e)] += 1
    return real_act(inv, hold)


w.act = act
for t in range(n):
    run.give(a, w)
    a.mind.potentials = w.potentials()
    a.tick()
print(f"seed {seed}, {n} slices: pushes made {sum(made_n.values())} ({len(made_n)} distinct); score {w.history[0][1]:.1f} -> {w.score():.1f} "
      f"of {w.ceiling:.1f}")

und = a.mind.understanding
rows = []
for c, rels in und.rel.items():
    if not c.startswith(PUSHES) or "_push:" not in c:
        continue
    k = c.split("|")[0]
    for (r, o), e in rels.items():
        if r == "causes" and e[0] > 0 and not o.startswith("potential:"):
            rows.append((e[0], c[:50] + ("|.." if "|" in c else ""), o, k))
verdict = collections.Counter()
false = []
for lived, c, o, k in rows:
    tc, cm = caused[(k, o)], came[(k, o)]
    if "+" in k:   # (a sequence concept, several pushes: the instrument follows single pushes, so it cannot judge these)
        v = "sequence (untested)"
    elif o.startswith("pace_"):   # (the improvement territory's own facts, not the world's)
        v = "pace (not a world fact)"
    else:
        v = "true" if tc > 0 else ("never caused" if cm > 0 else "never came")
    verdict[v] += 1
    if v not in ("true", "sequence (untested)", "pace (not a world fact)"):
        false.append((round(lived, 1), c, o, v, f"{tc}/{cm}/{made_n[k]}"))
print(f"lived causes relations from turn/flip pushes: {len(rows)} | {dict(verdict)}")
water = [r for r in rows if r[2].startswith(("pipe", "grain"))]
single = [r for r in water if "+" not in r[3]]
print(f"  of them on pipes and grains: {len(water)}, single-push {len(single)}, true {sum(1 for r in single if caused[(r[3], r[2])] > 0)}")
for f in sorted(false, reverse=True)[:30]:
    print("  FALSE:", f)
rel_rows = [(e[0], c, o) for c, rels in und.rel.items() if c.startswith(PUSHES) and "_push:" in c
            for (r, o), e in rels.items() if r == "causes" and o.startswith("potential:") and e[0] > 0]
print(f"relative (potential:) causes from pushes: {len(rel_rows)}: " + ", ".join(f"{c.split('_push')[0]} -> {o} {f:.1f}" for f, c, o in sorted(rel_rows, reverse=True)[:12]))
