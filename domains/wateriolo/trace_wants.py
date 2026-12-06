"""Trace of M's first run (PLAN.md, M; runs/m0_s0: 13 gaining pushes in 27 slices, then two dry tiles turned by turns for 170 slices with
no want ever set). At each decision in the window: the open ownership slots by kind, the own: and subwant: molecules in the pool with their
best bids, the top level's winners and the push bids, what the forces predict for the push chosen, the want held, and the push chosen
with its work. At the end, the relation store by relation. Reads the mind's records only; changes nothing in how it decides.
Run: PYTHONHASHSEED=0 python -X utf8 trace_wants.py [seed] [from] [to] [every]"""
import collections
import sys

import run

sys.stdout.reconfigure(encoding="utf-8")
seed = int(sys.argv[1]) if len(sys.argv) > 1 else 0
lo = int(sys.argv[2]) if len(sys.argv) > 2 else 0
hi = int(sys.argv[3]) if len(sys.argv) > 3 else 60
every = int(sys.argv[4]) if len(sys.argv) > 4 else 1
ALL = len(sys.argv) > 5   # (a fifth argument: print the landing slices too, where nothing is chosen)
a, w = run.build(seed)
orig = a.winner


def short(c):
    return c.split("_push:")[0] + ":" + c.split("_push:")[1].rsplit("_", 1)[0] if "_push:" in c else c[:50]


def winner(rec, invs):
    out = orig(rec, invs)
    t = a.mind.t
    if lo <= t <= hi and (t - lo) % every == 0 and (out is not None or ALL):
        terr, mind = a.mind.territory, a.mind
        lv = rec["levels"][-1] if rec.get("levels") else {"bids": {}, "winners": []}
        slots = collections.Counter(k for k, r in terr.open_slots())
        own = sorted(((round(lv["bids"].get(i, 0), 2), i) for i in mind.pool if i.startswith("own:")), reverse=True)
        subs = sorted(((round(lv["bids"].get(i, 0), 2), i) for i in mind.pool if i.startswith("subwant:")), reverse=True)
        pushes = sorted(((round(b, 2), short(c)) for c, b in lv["bids"].items() if "_push:" in c), reverse=True)
        held_doings = {k: sorted(v) for k, v in (terr.__dict__.get("held_doings") or {}).items()}
        holders = collections.Counter(row.get("holder") for row in terr.rows.values())
        print(f"t {t}: score {w.score():.1f}, goal {a.goal}, stack {a.stack}; holders {dict(holders)}; open slots {dict(slots)}; "
              f"held_doings {held_doings}; push_leads {len(a.__dict__.get('push_leads') or {})}")
        print(f"   own: molecules {len(own)} (best {own[:4]}); subwant: molecules {len(subs)} (best {subs[:4]})")
        print(f"   top level: {len(lv['winners'])} winners {[short(c) for c in lv['winners']][:6]}; push bids (top 5) {pushes[:5]}; "
              f"non-push bids (top 5) {sorted(((round(b, 2), c[:50]) for c, b in lv['bids'].items() if '_push:' not in c), reverse=True)[:5]}")
        if out is not None:
            cid = f"{out[0]}_push:{out[1]}_{out[2]}"
            preds = [rel for e, n, f, rel, chain in w.push_predictions() if chain[0] == cid]
            print(f"   -> {short(cid)} work {mind.potentials.get(cid, 1.0):.2f}; forces predict {preds[:8]}; "
                  f"anti_defense {round((mind.__dict__.get('anti_defense') or {}).get(cid, 0), 2)}; loops {[m for m in mind.pool if m.startswith('meta:looping')][:3]}")
    return out


a.winner = winner
for t in range(hi + 1):
    run.give(a, w)
    a.mind.potentials = w.potentials()
    a.tick()
und = a.mind.understanding
by_rel = collections.Counter()
for c, rels in und.rel.items():
    for (r, o), e in rels.items():
        by_rel[r] += 1
print(f"relations after {hi + 1} slices: {sum(by_rel.values())} by relation {by_rel.most_common()}")
print(f"concepts {len(und.rel)}; pool {len(a.mind.pool)}; wants set {collections.Counter(g for _, g, k in a.sub_log if k == 'set').most_common(5)}")
