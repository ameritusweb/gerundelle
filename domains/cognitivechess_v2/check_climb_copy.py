"""Is a trial's copy of the mind isolated (trace_climb_copy.py: a deep-copied mind never moved, and the original world advanced a move
meanwhile: closures on the world, in_their_shoes and the noticing hook, were shared, deepcopy not copying functions)? Copies by
copy.deepcopy and by a dill round trip: does any closure on the copy still reach the original; does the copy move; is the original
untouched. python -u -X utf8 check_climb_copy.py"""
import copy
import sys
import time

sys.setrecursionlimit(100000)
import dill  # noqa: E402

import leela_climb as lc  # noqa: E402
from plansworld import give  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")


def closures_reaching(obj, targets, seen=None, path="", out=None, depth=0):
    """Functions reachable from obj (through __dict__s, lists, dicts) whose closure cells hold one of targets."""
    out = [] if out is None else out
    seen = set() if seen is None else seen
    if id(obj) in seen or depth > 6:
        return out
    seen.add(id(obj))
    if callable(obj) and getattr(obj, "__closure__", None):
        for c in obj.__closure__:
            try:
                if any(c.cell_contents is t for t in targets):
                    out.append(path)
            except ValueError:
                pass
    d = getattr(obj, "__dict__", None)
    if isinstance(d, dict):
        for k, v in d.items():
            closures_reaching(v, targets, seen, f"{path}.{k}", out, depth + 1)
    return out


a, w, black = lc.build(0, 300)
lc.decide(a, w)
black.tick()
w.actor = "White"
a.tick()
give(a, w)
MAKERS = {"deepcopy": lambda: copy.deepcopy((a, w, black)), "dill": lambda: dill.loads(dill.dumps((a, w, black), recurse=True))}
for name in (sys.argv[1:] or ["dill"]):   # (one at a time: the deepcopy's leaked act moved the original, and the dill copy made after
    make = MAKERS[name]                     #  it was of Black's turn)
    t0 = time.time()
    a2, w2, b2 = make()
    t = time.time() - t0
    leaks = closures_reaching(a2, [a, w]) + closures_reaching(w2, [a, w], path="world")
    moved0 = w.moved
    mv, bids, labels = lc.decide(a2, w2)
    print(f"{name}: copy {t:.1f}s; closures on the copy reaching the originals: {leaks[:6]}; the copy chose {mv}; "
          f"original moved {moved0} -> {w.moved}")
black.close()
