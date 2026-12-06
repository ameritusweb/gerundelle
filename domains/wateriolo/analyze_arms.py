"""Read a rung's arms seed by seed (PLAN.md sec. 9; blockbreaker's analyze_e.py pattern): the final and best score, pushes, the best-on-offer
share, wants set and met, predictions, commitments by sequence length (made, came), and an exact sign test between two arms.
Run: python -X utf8 analyze_arms.py runs/s1 [armA armB]"""
import collections
import glob
import json
import math
import os
import sys

root = sys.argv[1]
arms = sys.argv[2:4] if len(sys.argv) > 3 else None


def read(folder):
    d = json.load(open(os.path.join(folder, "record.json"), encoding="utf-8"))
    commits = collections.Counter()
    for entry in d.get("commit_log", []):
        t, cid, kind = entry[0], entry[1], entry[2]
        seq = cid.split("_push:", 1)[1] if "_push:" in cid else cid
        n = seq.count("_push:")   # pushes in the sequence's name (each push id holds one "_push:")
        commits[(min(n, 3), kind)] += 1
    wants = collections.Counter(k for _, g, k in d.get("sub_log", []))
    preds = collections.Counter(o for _, _, o, _ in d.get("prediction_answers", []))
    return dict(final=d["final"], best=d["best"], pushes=d["pushes"], best_taken=d["best_taken"], ceiling=d["ceiling"], seconds=d["seconds"],
                commits=commits, wants=wants, preds=preds, relations=d.get("relations"))


runs = {}
for folder in sorted(glob.glob(os.path.join(root, "*_s*"))):
    if not os.path.isdir(folder) or not os.path.exists(os.path.join(folder, "record.json")):
        continue
    name, seed = os.path.basename(folder).rsplit("_s", 1)
    runs.setdefault(name, {})[int(seed)] = read(folder)

for name, by_seed in sorted(runs.items()):
    print(f"arm {name}:")
    for seed, r in sorted(by_seed.items()):
        c = r["commits"]
        seqs = {n: (c[(n, 'made')], c[(n, 'came')] + c[(n, 'came at a loss')]) for n in (1, 2, 3) if any(k[0] == n for k in c)}
        print(f"  seed {seed}: score {r['final']:.1f} (best {r['best']:.1f}) of {r['ceiling']:.0f}; pushes {r['pushes']}, best on offer "
              f"{r['best_taken']} ({r['best_taken'] / max(1, r['pushes']):.2f}); wants set {r['wants']['set']} met {r['wants']['met']}; "
              f"predictions {dict(r['preds'])}; commits by sequence length (made, came) {seqs}; {r['seconds']} s")

if arms and all(a in runs for a in arms):
    a, b = arms
    seeds = sorted(set(runs[a]) & set(runs[b]))
    for key in ("final", "best"):
        wins = sum(1 for s in seeds if runs[b][s][key] > runs[a][s][key])
        ties = sum(1 for s in seeds if runs[b][s][key] == runs[a][s][key])
        n = len(seeds) - ties
        p = sum(math.comb(n, k) for k in range(wins, n + 1)) / 2 ** n if n else 1.0
        print(f"{key}: {b} above {a} in {wins} of {len(seeds)} seeds ({ties} ties); one-sided sign test p = {p:.3f}; "
              f"pairs {[(round(runs[a][s][key], 1), round(runs[b][s][key], 1)) for s in seeds]}")
