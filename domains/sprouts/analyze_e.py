"""E's reading (PLAN.md "E: expectations"): the arms seed by seed from runs/<e>/<arm>_s<seed>/summary.json and decisions.jsonl, with
exact sign tests; E2 and E4 from the traces' files where present.

    python -X utf8 analyze_e.py runs/e1"""
import glob
import json
import math
import os
import re
import sys

ARMS = ("mind", "askpush", "nodream", "notool", "settled", "noterritory", "random")


def sign_p(k, n):
    """Two-sided exact sign test: k of n in one direction."""
    if n == 0:
        return 1.0
    t = sum(math.comb(n, i) for i in range(0, min(k, n - k) + 1)) / 2 ** n
    return min(1.0, 2 * t)


def read(folder):
    s = json.load(open(os.path.join(folder, "summary.json"), encoding="utf-8"))
    d = [json.loads(l) for l in open(os.path.join(folder, "decisions.jsonl"), encoding="utf-8")]
    return s, d


def share(rows):
    rows = [r for r in rows if r["winning"]]
    return (sum(1 for r in rows if r["chosen_winning"]) / len(rows)) if rows else None


def main():
    base = sys.argv[1]
    runs = {}
    for folder in sorted(glob.glob(os.path.join(base, "*_s*"))):
        if not os.path.isdir(folder) or not os.path.exists(os.path.join(folder, "summary.json")):
            continue
        m = re.match(r"(.+)_s(\d+)$", os.path.basename(folder))
        arm, seed = m.group(1), int(m.group(2))
        s, d = read(folder)
        games = s["games"]
        second = [g for g in games if g["starter"] == 1]
        first_q = [r for r in d if r["game"] < 10]
        rest = [r for r in d if r["game"] >= 10]
        runs[(arm, seed)] = dict(won=s["won"], second=sum(1 for g in second if g["mine"]), starter=sum(1 for g in games if g["starter"] == 0 and g["mine"]),
                                 share=share(d), early=share(first_q), late=share(rest), games=len(games), slices=s["slices"],
                                 dream_cashed=s.get("dream_cashed"), dream_refused=s.get("dream_refused"), splits=s.get("splits"),
                                 relations=s.get("relations"), stalled=s.get("stalled"))
    seeds = sorted({k[1] for k in runs})
    print(f"{base}: seeds {seeds}")
    print(f"{'arm':12} " + " ".join(f"s{sd}: won/2nd/share " for sd in seeds))
    for arm in ARMS:
        row = []
        for sd in seeds:
            r = runs.get((arm, sd))
            row.append(f"{r['won']:2}/{r['second']:2}/{r['share']:.2f}      " if r and r["share"] is not None else "   -            ")
        print(f"{arm:12} " + " ".join(row))

    def compare(a, b, key, label):
        pairs = [(runs[(a, sd)][key], runs[(b, sd)][key]) for sd in seeds if (a, sd) in runs and (b, sd) in runs and runs[(a, sd)][key] is not None and runs[(b, sd)][key] is not None]
        up = sum(1 for x, y in pairs if x > y)
        down = sum(1 for x, y in pairs if x < y)
        print(f"  {label}: {a} > {b} in {up} of {len(pairs)} seeds ({down} below, {len(pairs) - up - down} tied), sign p = {sign_p(up, up + down):.3f}; "
              + "; ".join(f"{x:.2f}/{y:.2f}" if isinstance(x, float) else f"{x}/{y}" for x, y in pairs))

    print("E1 (the drive at work)")
    compare("mind", "random", "share", "winning move taken when one existed")
    compare("mind", "random", "second", "games won as the second player")
    print("E3 (the mapping is load-bearing)")
    compare("mind", "settled", "share", "winning-move share")
    compare("mind", "noterritory", "share", "winning-move share")
    compare("mind", "settled", "won", "games won")
    compare("mind", "noterritory", "won", "games won")
    print("E5 (learning within the run)")
    pairs = [(runs[("mind", sd)]["late"], runs[("mind", sd)]["early"]) for sd in seeds if ("mind", sd) in runs]
    up = sum(1 for l, e in pairs if l is not None and e is not None and l > e)
    print(f"  games 11-40 above games 1-10 in {up} of {len(pairs)} seeds: " + "; ".join(f"{e:.2f} -> {l:.2f}" for l, e in pairs if l is not None and e is not None))
    print("E2-1 (the tool)")
    compare("mind", "notool", "share", "winning-move share")
    compare("mind", "notool", "won", "games won")
    compare("mind", "notool", "second", "games won as second")
    print("E3-1 (the ask lane against the ask as a push)")
    compare("askpush", "mind", "share", "winning-move share")
    compare("askpush", "mind", "won", "games won")
    print("E6 (the dream)")
    compare("mind", "nodream", "won", "games won")
    compare("mind", "nodream", "share", "winning-move share")
    print("  dream told edges cashed / refused per seed: " + "; ".join(f"s{sd}: {runs[('mind', sd)]['dream_cashed']}/{runs[('mind', sd)]['dream_refused']}" for sd in seeds if ("mind", sd) in runs))
    print("splits per seed (mind): " + "; ".join(f"s{sd}: {runs[('mind', sd)]['splits']}" for sd in seeds if ("mind", sd) in runs))
    for sd in seeds:
        f = os.path.join(base, f"relations_s{sd}.txt")
        if os.path.exists(f):
            lines = open(f, encoding="utf-8").read().splitlines()
            head = next((l for l in lines if l.startswith("lived causes")), "")
            print(f"E2 s{sd}: {head}")
    for sd in seeds:
        f = os.path.join(base, f"conditions_s{sd}.txt")
        if os.path.exists(f):
            lines = open(f, encoding="utf-8").read().splitlines()
            print(f"E4 s{sd}: {lines[0] if lines else ''} | {lines[-1] if lines else ''}")


if __name__ == "__main__":
    main()
