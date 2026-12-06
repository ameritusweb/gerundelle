"""Which structures' advice transfers best (the user, 2026-11-23: "But which of these transfer the best?"), from the transfer tests on the
held-out odd games (traces/climb/transfer2, key AB; transfer_ac, key AC). For every structure and family, over the held-out positions
where the configuration the key applied set it to a non-default form (and per form): positions gained (its configuration played strong's
move, the default didn't) and lost (the reverse), net, and the two-sided sign test. A configuration changes several variables at once:
this shows which changes go with transfer, not which one caused it. Also split by whether strong's move made the structure there (from
the full climb's records of the same positions). python -X utf8 structure_transfer.py"""
import glob
import json
from collections import defaultdict
from math import comb

import leela_climb as lc

D_ = __import__("paths").domain('cognitivechess_v2', 'traces', 'climb')
base = {**lc.DEFAULT, **lc.DEFAULT_FAMILIES}
full = {(r["game"], r["ply"]): r for f in glob.glob(f"{D_}/full/g*.jsonl") for r in map(json.loads, open(f, encoding="utf-8"))}


def sign_p(a, b):
    m = a + b
    return min(1.0, 2 * sum(comb(m, i) for i in range(max(a, b), m + 1)) / 2 ** m) if m else 1.0


def applied_cfg(r, configs):
    cfg, _, _ = lc.nearest_config(tuple(r["key"].split("|")) if r["key"] else (), configs)
    return cfg


for folder, cfile, name in (("transfer2", "transfer_configs.json", "AB"), ("transfer_ac", "transfer_configs_ac.json", "AC")):
    configs = json.load(open(f"{D_}/{cfile}", encoding="utf-8"))
    rows = [json.loads(l) for f in glob.glob(f"{D_}/{folder}/g*.jsonl") for l in open(f, encoding="utf-8")]
    if not rows:
        continue
    by = defaultdict(lambda: [0, 0, 0])   # variable or (variable, form) -> [positions, gained, lost]
    made = defaultdict(lambda: [0, 0, 0])  # (structure, strong makes it?) -> ...
    for r in rows:
        cfg = configs["clusters"].get(r["key"]) or applied_cfg(r, configs)
        g = r["cluster"]["found"] and not r["default"]["found"]
        l_ = r["default"]["found"] and not r["cluster"]["found"]
        ss = (full.get((r["game"], r["ply"])) or {}).get("strong_structures") or {}
        for v, f in cfg.items():
            if f == base.get(v):
                continue
            for k in (v, (v, f)):
                by[k][0] += 1
                by[k][1] += g
                by[k][2] += l_
            if v in lc.structures.NAMES:
                k2 = (v, bool(ss.get(v)))
                made[k2][0] += 1
                made[k2][1] += g
                made[k2][2] += l_
    gained = sum(1 for r in rows if r["cluster"]["found"] and not r["default"]["found"])
    lost = sum(1 for r in rows if r["default"]["found"] and not r["cluster"]["found"])
    print(f"\n=== key {name}: {len(rows)} held-out positions; overall gained {gained}, lost {lost}")
    print(f"{'changed variable':<34} {'positions':>9} {'gained':>7} {'lost':>5} {'net':>5}  p")
    for k in sorted(by, key=lambda k: -(by[k][1] - by[k][2])):
        n, g, l_ = by[k]
        if n >= 10:
            label = k if isinstance(k, str) else f"  {k[0]} -> {k[1]}"
            print(f"{label:<34} {n:9d} {g:7d} {l_:5d} {g - l_:+5d}  {sign_p(g, l_):.3f}")
    print("  by whether strong's move made the structure there:")
    for k in sorted(made):
        n, g, l_ = made[k]
        if n >= 10:
            print(f"    {k[0]:<20} strong {'makes it' if k[1] else 'does not':<9} {n:5d} positions, gained {g}, lost {l_}, net {g - l_:+d}")
