"""Trace of the loop in M's first run (PLAN.md, M; runs/m0_s0: from slice 30 two dry tiles turned by turns, their bids 28.7 against
candidates' 2.5, no want ever set). At each decision in the window: the bid terms of the top pushes (the mind's own _bid_log hook:
activation, binding, tension, forward, support), the prediction SOVs whose effect is a drying or an idling and whether they were read as
losses, and the regions the mind holds as owned predictions with their holders. Reads the mind's records only.
Run: PYTHONHASHSEED=0 python -X utf8 trace_bids.py [seed] [from] [to]"""
import collections
import sys

import run

sys.stdout.reconfigure(encoding="utf-8")
seed = int(sys.argv[1]) if len(sys.argv) > 1 else 0
lo = int(sys.argv[2]) if len(sys.argv) > 2 else 30
hi = int(sys.argv[3]) if len(sys.argv) > 3 else 36
a, w = run.build(seed)
orig = a.winner


def short(c):
    return c.split("_push:")[0] + ":" + c.split("_push:")[1].rsplit("_", 1)[0] if "_push:" in c else c[:60]


def winner(rec, invs):
    out = orig(rec, invs)
    t = a.mind.t
    if lo <= t <= hi and out is not None:
        mind, terr, und = a.mind, a.mind.territory, a.mind.understanding
        lv = rec["levels"][-1]
        top = sorted(((b, c) for c, b in lv["bids"].items() if "_push:" in c), reverse=True)[:3]
        print(f"t {t}: score {w.score():.1f}; chosen {short(f'{out[0]}_push:{out[1]}_{out[2]}')}; top pushes {[(round(b, 2), short(c)) for b, c in top]}")
        blog = mind.__dict__.get("_bid_log", [])
        want = {c for _, c in top}
        for entry in blog:
            tt, L, cid, act, s, tens, fwd, sup, bid, b = entry[:10]
            if cid in want:
                print(f"   bid L{L} {short(cid):28s} act {act:.2f} bind {s:.2f} tension {tens:.2f} forward {fwd:.2f} support {sup:.2f} = {bid:.2f}; bound {b[0]} {str(b[1:])[:90]}")
        mind._bid_log = []
        for c in [c for _, c in top[:2]]:
            rels = und.rel.get(c, {})
            told = sorted((o, round(e[0] + e[1], 2)) for (r, o), e in rels.items() if r == "causes" and (e[0] > 0 or e[1] > 0))
            print(f"   {short(c)} causes: {told[:10]}")
        parts = (a.__dict__.get("_defense_parts") or {})
        for c in [c for _, c in top[:2]]:
            pt = parts.get(c) or {}
            print(f"   {short(c)} defense parts: loses {round(pt.get('loses', 0), 2)} regains {round(pt.get('regains', 0), 2)} "
                  f"back {dict(list((pt.get('back') or {}).items())[:4])} lost {dict(list((pt.get('lost') or {}).items())[:4])}; "
                  f"anti_defense {round((mind.__dict__.get('anti_defense') or {}).get(c, 0), 2)}; waiting {round(a.__dict__.get('_defense_waiting', 0), 2)}")
        sovs = und.__dict__.get("prediction_sovs", {})
        flags = collections.Counter()
        for pid, sv in sovs.items():
            for ins in sv["instances"]:
                flags[(sv["effect"].rsplit("_", 1)[-1], "loss" if ins.get("loss") else "owned")] += 1
        print(f"   prediction instances by doing x loss flag: {dict(flags)}")
        preds = {r: row.get("holder") for r, row in terr.rows.items() if row.get("prediction")}
        print(f"   owned-prediction regions: {preds}")
    return out


a.winner = winner
a.mind._bid_log = []
for t in range(hi + 1):
    run.give(a, w)
    a.mind.potentials = w.potentials()
    a.tick()
