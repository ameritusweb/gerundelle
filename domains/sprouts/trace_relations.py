"""Instrument I.b (PLAN.md): are the SOV's lived relations valid? Ground truth by counterfactual (zodiac's trace_relations.py, as
blockbreaker ported it): at every push the mind makes, a copy of the seat plays the push and its landing, and copies play every other push
on offer and waiting; an effect the push caused is one that came with it and not with some alternative. Then every lived 'causes'
relation from a push is compared with what the pushes truly did. Effects that land on the opponent's slices (world.others) are counted
apart: the mind's watch spans the reply (horizon 4), and whether the reply's changes are written as the push's effects is what this
trace measures first.

Run: PYTHONHASHSEED=0 python -X utf8 trace_relations.py [seed] [games] [out.txt]"""
import collections
import sys

import run
from world import Seat

sys.stdout.reconfigure(encoding="utf-8")
seed = int(sys.argv[1]) if len(sys.argv) > 1 else 0
games = int(sys.argv[2]) if len(sys.argv) > 2 else 20
n_spots = int(sys.argv[3]) if len(sys.argv) > 3 else 3
a, w = run.build(seed, n_spots)
made_n = collections.Counter()      # push kind (the structural part of its name) -> times made
caused = collections.Counter()      # (kind, effect) -> times the push truly caused it (in its landing)
came = collections.Counter()        # (kind, effect) -> times it came in the landing after the push at all
reply_effects = collections.Counter()   # (kind, effect) -> times the effect came on the opponent's slices within the watch
real_act = w.act
pending_watch = []   # (kind, slices left) for the pushes whose watch is still running


def kind_of(inv):
    return "_".join(inv[0].split("_")[:3])   # join33_merge_7: the structure without the spots and distribution


def effects(world, inv):
    """The effects of the push and its landing from here (None: waiting two slices), as "<object>_<state>"."""
    out = set()
    for k in range(2):
        diffs = Seat.act(world, inv if k == 0 else None)
        for d in diffs:
            o, ch = d.split(": ", 1)
            out.add(f"{o}_{ch.split(' -> ')[1]}")
    return out


def act(inv=None, hold=False):
    offered = w.invitations()
    if inv is not None and inv[0] != "commit" and inv in offered:
        with_ = effects(w.simulation(), inv)
        alts = [effects(w.simulation(), alt) for alt in [None] + [i for i in offered if i != inv]]
        k = kind_of(inv)
        made_n[k] += 1
        for e in with_:
            came[(k, e)] += 1
            if any(e not in alt for alt in alts):
                caused[(k, e)] += 1
        pending_watch.append([k, w.horizon])
    diffs = real_act(inv, hold)
    if w.others:
        for item in pending_watch:
            for d in diffs:
                o, ch = d.split(": ", 1)
                reply_effects[(item[0], f"{o}_{ch.split(' -> ')[1]}")] += 1
    for item in pending_watch:
        item[1] -= 1
    pending_watch[:] = [x for x in pending_watch if x[1] > 0]
    return diffs


w.act = act
t = 0
while len(w.games) < games and t < 20000:
    run.give(a, w)
    a.mind.potentials = w.potentials()
    a.tick()
    t += 1
print(f"seed {seed}, {len(w.games)} games in {t} slices: pushes made {sum(made_n.values())}, kinds {len(made_n)}; won {sum(1 for g in w.games if g['mine'])}")

und = a.mind.understanding
rows = []
for c, rels in und.rel.items():
    if "_push:" not in c or c.startswith(("commit", "ask")):   # (an ask's "answered_<concept>" is the agent's own record, not a world effect)
        continue
    k = "_".join(c.split("_push")[0].split("|")[0].split("_")[:3])
    for (r, o), e in rels.items():
        if r == "causes" and e[0] > 0 and not o.startswith("potential:"):
            rows.append((e[0], c.split("_push")[0][:50] + ("|.." if "|" in c else ""), o, k))
verdict = collections.Counter()
false = []
for lived, c, o, k in rows:
    tc, cm, rp = caused[(k, o)], came[(k, o)], reply_effects[(k, o)]
    v = "true" if tc > 0 else ("never caused (came in the landing)" if cm > 0 else ("the reply's" if rp > 0 else "never came"))
    verdict[v] += 1
    if v != "true":
        false.append((round(lived, 1), c, o, v, f"caused {tc} / came {cm} / reply {rp} / made {made_n[k]}"))
print(f"lived causes relations from pushes: {len(rows)} | {dict(verdict)}")
for key in ("region_", "spot_", "game_", "plan_", "line_", "hand_"):
    sub = [r for r in rows if r[2].startswith(key)]
    print(f"  on {key}*: {len(sub)}, true {sum(1 for r in sub if caused[(r[3], r[2])] > 0)}")
for f in sorted(false, reverse=True)[:30]:
    print("  FALSE:", f)
rel_rows = [(e[0], c, o) for c, rels in und.rel.items() if "_push:" in c and not c.startswith("commit")
            for (r, o), e in rels.items() if r == "causes" and o.startswith("potential:") and e[0] > 0]
print(f"relative (potential:) causes from pushes: {len(rel_rows)}: " + ", ".join(f"{c.split('_push')[0][:30]} -> {o} {f:.1f}" for f, c, o in sorted(rel_rows, reverse=True)[:12]))
