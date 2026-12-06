"""Why does improve2 leave more pieces en prise in games 6-10 than 1-5 (2026-11-21: worse later in 10 of 12 seeds, 0.152 -> 0.225)?
Splits each White move's en prise pieces (SEE > 0 for Black, as analyze_vs_random) by how they came to be:
  moved   - the piece White just moved is en prise
  left    - en prise before the move too, not the moved piece (left hanging)
  exposed - newly en prise, not the moved piece (a defender left, a line opened)
  black   - newly en prise because of Black's previous move, and White's move didn't address it (counted under left from White's view)
and reports them per White move, games 1-5 vs 6-10, per arm, with the game lengths and the material on the board.
Run: python -X utf8 trace_enprise.py --arms mind,improve2"""
import argparse
import glob
import json
import os
import statistics as st
import sys
from collections import defaultdict

import chess

sys.argv, _argv = sys.argv[:1], sys.argv
from analyze_vs_random import winning_captures  # noqa: E402
sys.argv = _argv

ap = argparse.ArgumentParser()
ap.add_argument("--arms", default="mind,improve2")
ap.add_argument("--dir", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "evidence"))
args = ap.parse_args()


def split(moves):
    b = chess.Board()
    out = defaultdict(int)
    for uci in moves:
        m = chess.Move.from_uci(uci)
        if b.turn == chess.WHITE:
            b.push(chess.Move.null())
            before = set(winning_captures(b))   # White's pieces Black could win if it were Black's move now
            b.pop()
            b.push(m)
            after = set(winning_captures(b))
            out["white_moves"] += 1
            out["pieces"] += sum(1 for _ in b.piece_map())
            for sq in after:
                if sq == m.to_square:
                    out["moved"] += 1
                elif sq in before:
                    out["left"] += 1
                else:
                    out["exposed"] += 1
            out["was_hanging"] += len(before)
            out["rescued"] += len(before - after - {m.from_square}) + (1 if m.from_square in before and m.to_square not in after else 0)
        else:
            b.push(m)
    return out


for arm in args.arms.split(","):
    early, late = defaultdict(list), defaultdict(list)
    seeds_up = defaultdict(int)
    for p in sorted(glob.glob(os.path.join(args.dir, f"{arm}_s*.jsonl"))):
        rows = [json.loads(x) for x in open(p, encoding="utf-8") if x.strip()]
        per = {"e": defaultdict(int), "l": defaultdict(int)}
        for r in rows:
            o = split(r["moves"])
            half = "e" if r["game"] <= 5 else "l"
            for k, v in o.items():
                per[half][k] += v
            (early if half == "e" else late)["half_moves"].append(r["half_moves"])
        for half, store in (("e", early), ("l", late)):
            n = max(1, per[half]["white_moves"])
            for k in ("moved", "left", "exposed", "was_hanging", "rescued", "pieces"):
                store[k].append(per[half][k] / n)
        for k in ("moved", "left", "exposed"):
            if per["l"][k] / max(1, per["l"]["white_moves"]) > per["e"][k] / max(1, per["e"]["white_moves"]):
                seeds_up[k] += 1
    print(f"== {arm}: per White move, mean over seeds, games 1-5 -> 6-10 (seeds where later is higher)")
    for k in ("moved", "left", "exposed", "was_hanging", "rescued", "pieces"):
        print(f"  {k:12s} {st.mean(early[k]):.3f} -> {st.mean(late[k]):.3f}" + (f"   (higher later in {seeds_up[k]} of 12)" if k in seeds_up else ""))
    print(f"  half-moves   {st.mean(early['half_moves']):.0f} -> {st.mean(late['half_moves']):.0f}")
