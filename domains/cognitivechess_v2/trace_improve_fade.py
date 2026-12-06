"""Does improve2's meta pull fade over games (2026-11-21 trace of the en-prise rise: improve2 starts with fewer pieces under attack than
mind, 0.45 vs 0.52 per move, and drifts back to mind's level by games 6-10)? Per game, from evidence/improve_ways/improve2_s*.json
(option_gains: (slice, options with a meta gain, options on offer, top gain); log: (slice, kind, ended well, slices, cost)) and the
run log's slice counts per game: slices with any meta gain, the share of options gaining, ways ended and ended well, and the en prise
pieces per White move (analyze_vs_random's measure).
Run: python -X utf8 trace_improve_fade.py [--arm improve2]"""
import argparse
import json
import os
import re
import statistics as st
import sys

sys.argv, _argv = sys.argv[:1], sys.argv
from analyze_vs_random import game_measures  # noqa: E402
sys.argv = _argv

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("--arm", default="improve2")
args = ap.parse_args()
rows = {k: [] for k in ("gain_slices", "gain_share", "ended", "good", "en_prise", "slices")}
for seed in range(12):
    p = f"{HERE}/evidence/improve_ways/{args.arm}_s{seed}.json"
    if not os.path.exists(p):
        continue
    d = json.load(open(p))
    ends, t = [], 0
    for line in open(f"{HERE}/evidence/{args.arm}_s{seed}.log", encoding="utf-8"):
        m = re.match(r"game (\d+): .*?; (\d+) slices", line)
        if m:
            t += int(m.group(2))
            ends.append(t)
    games = [json.loads(x) for x in open(f"{HERE}/evidence/{args.arm}_s{seed}.jsonl", encoding="utf-8")]

    def game_of(s):
        return next((i for i, e in enumerate(ends) if s <= e), len(ends) - 1)
    per = [dict(gs=0, opts=0, gain=0, ended=0, good=0) for _ in ends]
    for s, ng, n, top in d["option_gains"]:
        g = per[game_of(s)]
        g["gs"] += 1
        g["opts"] += n
        g["gain"] += ng
    for s, kind, good, sl, cost in d["log"]:
        g = per[game_of(s)]
        g["ended"] += 1
        g["good"] += bool(good)
    for i, g in enumerate(per):
        n = ends[i] - (ends[i - 1] if i else 0)
        rows["slices"].append((seed, i + 1, n))
        rows["gain_slices"].append((seed, i + 1, g["gs"] / max(1, n)))
        rows["gain_share"].append((seed, i + 1, g["gain"] / max(1, g["opts"])))
        rows["ended"].append((seed, i + 1, g["ended"] / max(1, n)))
        rows["good"].append((seed, i + 1, g["good"] / max(1, g["ended"])))
        rows["en_prise"].append((seed, i + 1, game_measures(games[i]["moves"])["en_prise_per_move"]))
print(f"== {args.arm}: per game number, mean over seeds")
for k, label in (("slices", "slices in the game"), ("gain_slices", "share of slices with a meta gain"),
                 ("gain_share", "share of options with a meta gain"), ("ended", "ways ended per slice"),
                 ("good", "share of ended ways ended well"), ("en_prise", "en prise per White move")):
    line = [st.mean(v for s, g, v in rows[k] if g == n) for n in range(1, 11)]
    early, late = st.mean(line[:5]), st.mean(line[5:])
    print(f"  {label:36s} " + " ".join(f"{x:6.3f}" if x < 10 else f"{x:6.0f}" for x in line) + f"   1-5 {early:.3f} -> 6-10 {late:.3f}")
# seed by seed: does a seed's fall in meta-gain share go with its rise in en prise?
pairs = []
for seed in sorted({s for s, _, _ in rows["gain_slices"]}):
    def half(k, lo, hi):
        return st.mean(v for s, g, v in rows[k] if s == seed and lo <= g <= hi)
    pairs.append((seed, half("gain_slices", 6, 10) - half("gain_slices", 1, 5), half("en_prise", 6, 10) - half("en_prise", 1, 5)))
print("seed: change in share of slices with a meta gain, change in en prise (games 6-10 minus 1-5)")
for s, a, b in pairs:
    print(f"  s{s:<2d} {a:+.3f}  {b:+.3f}")
both = sum(1 for _, a, b in pairs if (a < 0) == (b > 0))
print(f"meta gain fell where en prise rose (or rose where it fell): {both} of {len(pairs)} seeds")
