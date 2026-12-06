"""v2 / v3 / v3a against Stockfish, position by position (v3_compare.py's decisions): losses in pawns against Stockfish's best.
Run: python -X utf8 v3_report.py"""
import json
import statistics as st
import sys

sys.path.insert(0, ".")
import sharpness

arms = {}
for a in ("v2", "v3", "v3a"):
    try:
        arms[a] = {(r["dataset"], r["game"], r["ply"]): r for r in map(json.loads, open(f"traces/v3_compare_{a}.jsonl", encoding="utf-8"))}
    except FileNotFoundError:
        pass


def table(title, pairs):
    print(f"\n{title}")
    for x, y in pairs:
        if x not in arms or y not in arms:
            continue
        ks = [k for k in arms[x] if k in arms[y] and arms[x][k]["loss"] is not None and arms[y][k]["loss"] is not None]
        if not ks:
            continue
        lx, ly = [arms[x][k]["loss"] for k in ks], [arms[y][k]["loss"] for k in ks]
        better = sum(1 for a, b in zip(lx, ly) if b < a - 0.05)
        worse = sum(1 for a, b in zip(lx, ly) if b > a + 0.05)
        print(f"  {y} vs {x}: {len(ks)} positions | {x} mean {st.mean(lx):.2f} median {st.median(lx):.2f} good {sum(v <= 0.3 for v in lx) / len(ks):.0%}"
              f" | {y} mean {st.mean(ly):.2f} median {st.median(ly):.2f} good {sum(v <= 0.3 for v in ly) / len(ks):.0%}"
              f" | {y} better {better}, worse {worse}, same {len(ks) - better - worse}")
        lv = {k: sharpness.sharpness_fen(arms[x][k]["fen"])[0] for k in ks}
        for l in sharpness.LEVELS:
            kk = [k for k in ks if lv[k] == l]
            if kk:
                a_, b_ = [arms[x][k]["loss"] for k in kk], [arms[y][k]["loss"] for k in kk]
                print(f"      {l:9} {len(kk):3}: {x} mean {st.mean(a_):.2f} | {y} mean {st.mean(b_):.2f} | {y} better "
                      f"{sum(1 for a, b in zip(a_, b_) if b < a - 0.05)}, worse {sum(1 for a, b in zip(a_, b_) if b > a + 0.05)}")


table("paired comparisons", [("v2", "v3"), ("v2", "v3a"), ("v3", "v3a")])
