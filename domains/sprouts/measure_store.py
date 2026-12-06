"""The relation store's growth by kind (PLAN.md, round four; sov_capacity's question in a still world): a mind over N games, the
understanding register's relations counted by relation kind and by what funds them (seen / told / worked) every 20 games.

    PYTHONHASHSEED=0 python -X utf8 measure_store.py [games]"""
import collections
import sys
import time

import run

sys.stdout.reconfigure(encoding="utf-8")
games = int(sys.argv[1]) if len(sys.argv) > 1 else 60
a, w = run.build(0)
t0, t, shown = time.time(), 0, 0
while len(w.games) < games and t < 20000:
    run.give(a, w)
    a.mind.potentials = w.potentials()
    a.tick()
    t += 1
    if len(w.games) >= shown + 20:
        shown = len(w.games)
        und = a.mind.understanding
        by_kind = collections.Counter()
        by_fund = collections.Counter()
        by_subject = collections.Counter()
        for c, rels in und.rel.items():
            for (r, o), e in rels.items():
                by_kind[r] += 1
                by_fund["seen" if e[0] > 0 else ("told" if e[1] > 0 else ("worked" if len(e) > 2 and e[2] > 0 else "none"))] += 1
                by_subject[("push" if "_push:" in c else "prediction" if c.startswith("prediction:") else "potential" if c.startswith("potential:") else
                            "way" if c.startswith("way") else "other")] += 1
        print(f"games {shown} slices {t} ({time.time() - t0:.0f} s): relations {sum(by_kind.values())}; kinds {by_kind.most_common(8)}; "
              f"funded {dict(by_fund)}; subjects {dict(by_subject)}; pool {len(a.mind.pool)}; boxes {len(a.mind.boxes)}", flush=True)
