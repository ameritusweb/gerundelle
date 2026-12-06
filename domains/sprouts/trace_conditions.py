"""Instrument I.c (PLAN.md): the mind's settled splits against the solver. A split on a push concept names a boundary tag (a fact of the
situation) separating its outcomes; here the question is whether that tag also separates winning moves from losing ones in the solver's
eyes over the decisions the mind recorded (run.py's decisions.jsonl holds each decision's position; the solver rebuilds it). The split's
own test (Meta.boundary's 75% each side) is applied to the solver's verdicts of the cases where the tag held and where it did not.

    PYTHONHASHSEED=0 python -X utf8 trace_conditions.py [seed] [games]"""
import collections
import sys

import run
from game import Position, Solver

sys.stdout.reconfigure(encoding="utf-8")
seed = int(sys.argv[1]) if len(sys.argv) > 1 else 0
games = int(sys.argv[2]) if len(sys.argv) > 2 else 40
a, w = run.build(seed)
solver = Solver()
cases = []   # (mind.t, the push made, the facts then, winning?)
real_act = w.act


def act(inv=None, hold=False):
    offered = w.offered()
    if inv is not None and inv in offered:
        wins = {w.inv_of(m) for m in solver.winning(w.pos)}
        if wins:
            cases.append((a.mind.t, inv, frozenset(a.facts_now()), offered[inv] in solver.winning(w.pos), a.goal))
    return real_act(inv, hold)


w.act = act
t = 0
while len(w.games) < games and t < 30000:
    run.give(a, w)
    a.mind.potentials = w.potentials()
    a.tick()
    t += 1
meta = a.mind.meta
splits = meta.splits if meta else {}
print(f"seed {seed}, {len(w.games)} games, {len(cases)} decisions with a winning move; splits in the meta layer: {len(splits)}")
by_push = collections.defaultdict(list)
by_goal = collections.defaultdict(list)
for tt, inv, facts, win, goal in cases:
    by_push[f"{inv[0]}_push:{inv[1]}_{inv[2]}"].append((facts, win))
    if goal is not None:
        by_goal[goal].append((facts, win))
judged = collections.Counter()
for x, sp in sorted(splits.items()):
    tag = sp["tag"]
    base = x.split("|")[0]
    # a push concept's cases are the decisions that made it; a want's (subwant:<want>, anti:...__want_<want>) are the decisions made
    # while that want was the goal (the solver judges the push made for it)
    if base.startswith("subwant:"):
        rows = by_goal.get(base[len("subwant:"):], [])
    elif "__want_" in base:
        rows = by_goal.get(base.split("__want_", 1)[1], [])
    else:
        rows = by_push.get(base, [])
    yes = [win for facts, win in rows if tag in facts]
    no = [win for facts, win in rows if tag not in facts]
    kind = "outcome" if x in (meta.outcomes or {}) or base in (meta.outcomes or {}) else "mode"
    if len(yes) < 2 or len(no) < 2:
        judged["too few solver cases"] += 1
        verdict = f"too few cases (yes {len(yes)}, no {len(no)})"
    else:
        py, pn = sum(yes) / len(yes), sum(no) / len(no)
        sep = max(py, 1 - py) >= 0.75 and max(pn, 1 - pn) >= 0.75 and (py > 0.5) != (pn > 0.5)
        judged["separates winning from losing" if sep else "does not"] += 1
        verdict = f"winning share with the tag {py:.2f} ({len(yes)}), without {pn:.2f} ({len(no)}): {'SEPARATES' if sep else 'no'}"
    print(f"  split {x[:60]} on {tag} [{kind}]: {verdict}")
print("judged:", dict(judged))
