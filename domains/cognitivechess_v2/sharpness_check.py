"""Does the mind's sharpness reading (sharpness.py) track how costly a wrong move is? Against Stockfish's spread on the positions of
gerund_moments (both datasets): per level, the share of legal moves losing MISTAKE pawns or more, the median mean loss, and the gap from
the best move to the second. Run: python -X utf8 sharpness_check.py"""
import json
import statistics as st
import sys
from collections import defaultdict

sys.path.insert(0, ".")
import sharpness

MISTAKE = 1.5
for name, path in (("leela", "traces/gerund_moments.jsonl"), ("synth", "traces/gerund_moments_synth.jsonl")):
    rows = [json.loads(x) for x in open(path, encoding="utf-8") if x.strip()]
    by = defaultdict(list)
    for r in rows:
        lv, _ = sharpness.sharpness_fen(r["fen"])
        losses = sorted(v["loss"] for v in r["moves"].values())
        by[lv].append((sum(1 for x in losses if x >= MISTAKE) / len(losses), st.mean(losses), losses[1] - losses[0] if len(losses) > 1 else 0))
    print(f"\n{name}: {len(rows)} positions")
    print(f"  {'level':9} {'positions':>9} {'share of moves losing 1.5+':>27} {'median mean loss':>17} {'median gap best-2nd':>20}")
    for lv in sharpness.LEVELS:
        v = by.get(lv, [])
        if v:
            print(f"  {lv:9} {len(v):>9} {st.mean(x[0] for x in v):>27.0%} {st.median(x[1] for x in v):>17.2f} {st.median(x[2] for x in v):>20.2f}")
