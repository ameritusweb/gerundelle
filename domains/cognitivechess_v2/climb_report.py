"""The climb's checks, summarized from traces/climb: the random control against the guided climb on the same positions, and the transfer
test (perception-keyed, transfer2) against the default, paired. python -X utf8 climb_report.py"""
import glob
import json
from math import comb

D = __import__("paths").domain('cognitivechess_v2', 'traces', 'climb')


def load(pat):
    return [json.loads(l) for f in glob.glob(f"{D}/{pat}") for l in open(f, encoding="utf-8")]


full = {(r["game"], r["ply"]): r for r in load("full/g*.jsonl")}
rr = load("random/g*.jsonl")
if rr:
    g = sum(1 for r in rr if full[(r["game"], r["ply"])]["found"])
    rf = sum(r["found"] for r in rr)
    print(f"RANDOM: {len(rr)} of {len(full)} positions; random found {rf} ({100 * rf / len(rr):.1f}%) | guided on the same {g} "
          f"({100 * g / len(rr):.1f}%)")
for folder, name in (("transfer2", "AB"), ("transfer_ac", "AC"), ("transfer_lk", "LK"), ("transfer_alk", "ALK")):
  tt = load(f"{folder}/g*.jsonl")
  n = len(tt)
  if n:
    print(f"TRANSFER (key {name}): {n} held-out positions; exact key matches {sum(1 for r in tt if r['similarity'] == 1.0)}, "
          f"mean similarity {sum(r['similarity'] for r in tt) / n:.2f}")
    for k in ("default", "global", "cluster"):
        s = sum(r[k]["found"] for r in tt)
        print(f"  {k}: {s}/{n} ({100 * s / n:.1f}%)")
    for k in ("global", "cluster"):
        a = sum(1 for r in tt if r[k]["found"] and not r["default"]["found"])
        b = sum(1 for r in tt if r["default"]["found"] and not r[k]["found"])
        m = a + b
        p = min(1.0, 2 * sum(comb(m, i) for i in range(max(a, b), m + 1)) / 2 ** m) if m else 1.0
        print(f"  {k} vs default, paired: gained {a}, lost {b}; two-sided sign test p = {p:.3f}")
