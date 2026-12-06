"""The traced replay of improve2 seed 7 (traces/enprise_s7): for each White move, whether it left a piece en prise (SEE, as
analyze_vs_random) and what the meta-territory did there: the chosen move's meta gain, and whether without meta gains a rival had more
felt territory than the chosen move (the meta gain decided it). Games 1-5 against 6-10. First checks the replay is the evidence run.
Run: python -X utf8 trace_enprise_why.py [--dir traces/enprise_s7]"""
import argparse
import json
import sys
from collections import defaultdict

import chess

sys.argv, _argv = sys.argv[:1], sys.argv
from analyze_vs_random import winning_captures  # noqa: E402
sys.argv = _argv

ap = argparse.ArgumentParser()
ap.add_argument("--dir", default="traces/enprise_s7")
ap.add_argument("--seed", type=int, default=7)
args = ap.parse_args()
ev = [json.loads(x) for x in open(f"evidence/improve2_s{args.seed}.jsonl", encoding="utf-8")]
rp = [json.loads(x) for x in open(f"{args.dir}/improve2_s{args.seed}.jsonl", encoding="utf-8")]
same = sum(1 for a, b in zip(ev, rp) if a["moves"] == b["moves"])
print(f"replay = evidence run: {same} of {len(rp)} games move for move")
why = [json.loads(x) for x in open(f"{args.dir}/improve2_s{args.seed}.why.jsonl", encoding="utf-8")]
stats = {h: defaultdict(int) for h in ("1-5", "6-10")}
for e in why:
    g, hm, uci = int(e["game"]), int(e["half_move"]), e["uci"]
    if g > len(rp):
        continue
    moves = rp[g - 1]["moves"]
    if hm - 1 >= len(moves) or moves[hm - 1] != uci:
        stats["mismatch"] = stats.get("mismatch", 0) + 1
        continue
    b = chess.Board()
    for m in moves[:hm]:
        b.push(chess.Move.from_uci(m))
    hang = len(winning_captures(b))
    s = stats["1-5" if e["game"] <= 5 else "6-10"]
    s["moves"] += 1
    s["hang_moves"] += hang > 0
    meta = e.get("meta_chosen") or 0
    s["meta_chosen"] += meta > 0
    dc, rb = e.get("defense_chosen"), e.get("defense_best_rival_bare")
    decided = meta > 0 and dc is not None and rb is not None and dc - meta < rb <= dc
    s["meta_decided"] += decided
    if hang:
        s["hang_meta_chosen"] += meta > 0
        s["hang_meta_decided"] += decided
        s["hang_" + str(e.get("how") or "tournament")] += 1
    s["route_" + str(e.get("how") or "tournament")] += 1
print("trace moves not matching the game record:", stats.pop("mismatch", 0))
for h, s in stats.items():
    n, nh = max(1, s["moves"]), max(1, s["hang_moves"])
    print(f"games {h}: {s['moves']} moves, {s['hang_moves']} left a piece en prise ({s['hang_moves'] / n:.0%})")
    print(f"  chosen move had a meta gain: all {s['meta_chosen'] / n:.0%}, hanging {s['hang_meta_chosen'] / nh:.0%}")
    print(f"  meta gain decided it (a rival led without it): all {s['meta_decided'] / n:.0%}, hanging {s['hang_meta_decided'] / nh:.0%}")
    print("  routes: " + ", ".join(f"{k[6:]} {v}" for k, v in sorted(s.items()) if k.startswith("route_")))
    print("  hanging by route: " + ", ".join(f"{k[5:]} {v}" for k, v in sorted(s.items()) if k.startswith("hang_") and k[5:] not in
                                                 ("moves", "meta_chosen", "meta_decided")))
