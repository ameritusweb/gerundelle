"""Do the gerunds move sharpness? (the user, 2026-11-23, "yes, run it", to testing whether the capture family raises sharpness and quiet
growth lowers it — the lever a mind would need to "flip" a gerund by changing sharpness.) For a sample of gerund_moments' positions (both
datasets), every legal move: the sharpness points and level before (sharpness.py, the mover to move) and after (the opponent to move),
and the structures the move makes (from the gerund_moments record). Summary per gerund: mean change in points, share of moves raising
the level / lowering it, against moves making no structure. One JSON line per position (--out); summary printed at the end.
Run (PYTHONHASHSEED=0): python -u -X utf8 sharpness_moves.py [--per-dataset 150]"""
import argparse
import json
import os
import statistics as st
import sys
from collections import defaultdict

import chess

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sharpness  # noqa: E402
import structures  # noqa: E402

LV = {n: i for i, n in enumerate(sharpness.LEVELS)}


def summarize(path):
    rows = [json.loads(x) for x in open(path, encoding="utf-8") if x.strip()]
    by = defaultdict(list)
    for r in rows:
        for u, v in r["moves"].items():
            d_pts = v["after_pts"] - r["before_pts"]
            d_lv = LV[v["after_level"]] - LV[r["before_level"]]
            keys = [n for n in structures.NAMES if v["made"].get(n)] or ["(none)"]
            for k in keys:
                by[(r["dataset"], k)].append((d_pts, d_lv))
    for ds in sorted({k[0] for k in by}):
        print(f"\n{ds}: change in sharpness from before the move to after it (points; level up / down)")
        print(f"  {'gerund':20} {'moves':>6} {'mean change':>12} {'level up':>9} {'level down':>11}")
        for n in list(structures.NAMES) + ["(none)"]:
            v = by.get((ds, n), [])
            if v:
                print(f"  {n:20} {len(v):>6} {st.mean(x[0] for x in v):>+12.2f} {sum(1 for x in v if x[1] > 0) / len(v):>9.0%} "
                      f"{sum(1 for x in v if x[1] < 0) / len(v):>11.0%}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-dataset", type=int, default=150)
    ap.add_argument("--out", default="traces/sharpness_moves.jsonl")
    ap.add_argument("--summary-only", action="store_true")
    args = ap.parse_args()
    if not args.summary_only:
        done = set()
        if os.path.exists(args.out):
            done = {(json.loads(x)["dataset"], json.loads(x)["game"], json.loads(x)["ply"]) for x in open(args.out, encoding="utf-8") if x.strip()}
        for ds, path in (("leela", "traces/gerund_moments.jsonl"), ("synth", "traces/gerund_moments_synth.jsonl")):
            rows = [json.loads(x) for x in open(path, encoding="utf-8") if x.strip()]
            step = max(1, len(rows) // args.per_dataset)
            for i, r in enumerate(rows[::step][: args.per_dataset]):
                if (ds, r["game"], r["ply"]) in done:
                    continue
                lv0, c0 = sharpness.sharpness_fen(r["fen"])
                b = chess.Board(r["fen"])
                moves = {}
                for u, v in r["moves"].items():
                    b.push(chess.Move.from_uci(u))
                    lv1, c1 = sharpness.sharpness_fen(b.fen())
                    b.pop()
                    moves[u] = dict(made=v["made"], loss=v["loss"], after_level=lv1, after_pts=c1["points"])
                with open(args.out, "a", encoding="utf-8") as f:
                    f.write(json.dumps(dict(dataset=ds, game=r["game"], ply=r["ply"], fen=r["fen"], before_level=lv0,
                                            before_pts=c0["points"], moves=moves)) + "\n")
                if i % 10 == 0:
                    print(f"{ds} {i}/{args.per_dataset}", flush=True)
    summarize(args.out)


if __name__ == "__main__":
    main()
