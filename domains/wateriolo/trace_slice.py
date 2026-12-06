"""Trace one decision of the mind in the play app's build (PLAN.md sec. 10): the bid terms of the push chosen and of the best push on
offer by the exact score, the want in hand, what the push was told to cause, and the defense parts. Reads the mind's records only.
Run: PYTHONHASHSEED=0 python -X utf8 trace_slice.py <slice> [--hole] [--chain 3] [--seed 0]"""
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
orig = a.winner


def short(c):
    return c.split("_push:")[0] + ":" + c.split("_push:")[1].rsplit("_", 1)[0] if "_push:" in c else c[:70]


def winner(rec, invs):
    out = orig(rec, invs)
    t = a.mind.t
    if t == args.slice and out is not None:
        mind, und = a.mind, a.mind.understanding
        lv = rec["levels"][-1]
        cid = inv_id(out)
        bar = {inv_id(i): w.score_after(i) for i in invs.values()}
        best = max(bar, key=bar.get)
        print(f"slice {t}: score {w.score():.1f}; chosen {short(cid)} (exact {bar[cid] - w.score():+.1f}); best on offer {short(best)} ({bar[best] - w.score():+.1f})")
        print(f"   goal {a.goal}; stack {a.stack}")
        anti = mind.__dict__.get("anti_defense") or {}
        parts = a.__dict__.get("_defense_parts") or {}
        for c in (cid, best):
            pt = parts.get(c) or {}
            print(f"   {short(c)}: bid {lv['bids'].get(c, 0):.2f}; anti_defense {anti.get(c, 0):+.2f}; loses {pt.get('loses', 0):.1f} regains {pt.get('regains', 0):.1f}; "
                  f"work {mind.potentials.get(c, 1.0):.1f}")
            told = sorted((o, round(e[0] + e[1], 1)) for (r, o), e in (und.rel.get(c) or {}).items() if r == "causes" and o.startswith("potential:") and (e[0] > 0 or e[1] > 0))
            print(f"      told to cause: {told[:8]}")
        for entry in mind.__dict__.get("_bid_log", []):
            tt, L, c, act, s_, tens, fwd, sup, bid, b = entry[:10]
            if c in (cid, best):
                print(f"      L{L} {short(c):26s} act {act:.2f} bind {s_:.2f} tension {tens:.2f} forward {fwd:.2f} support {sup:.2f} = {bid:.2f}; bound {b[0]} {str(b[1:])[:70]}")
        top = sorted(((b, c) for c, b in lv["bids"].items()), reverse=True)[:6]
        print(f"   top bids: {[(round(b, 2), short(c)) for b, c in top]}")
    return out


a.winner = winner
a.mind._bid_log = []
for t in range(args.slice + 1):
    run.give(a, w)
    a.mind.potentials = w.potentials()
    a.tick()
    if a.mind.t <= args.slice - 3:
        a.mind._bid_log = []
