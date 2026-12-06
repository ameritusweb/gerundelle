"""v2 against v3l in play, judged by Stockfish decision by decision (the user, 2026-11-23: compare "via stockfish evaluation diffs").
For each run's traced decisions (why.jsonl: the position and the move the mind chose), the chosen move's loss against Stockfish's best
(depth --depth, every legal move), cached per position. Per arm, per seed, per game: mean and median loss, good (<= 0.3) and mistake
(>= 1.5) rates; and the arms side by side, game by game (v3l's later games against its first: whether lived evidence improves its
decisions). Run (PYTHONHASHSEED=0): python -u -X utf8 v3l_score.py [--depth 10]"""
import argparse
import glob
import json
import os
import statistics as st
import sys

import chess
import chess.engine

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mate_oracle import ENGINE  # noqa: E402

CACHE = "traces/v3l_score_cache.json"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--depth", type=int, default=10)
    args = ap.parse_args()
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    eng = chess.engine.SimpleEngine.popen_uci(ENGINE)
    eng.configure({"Threads": 1})
    rows = {}
    for d in sorted(glob.glob("traces/v3cmp_*_s*")):
        arm, seed = d.rsplit("_s", 1)[0].split("v3cmp_")[1], d.rsplit("_s", 1)[1]
        why = glob.glob(f"{d}/*.why.jsonl")
        if not why:
            continue
        for x in open(why[0], encoding="utf-8"):
            e = json.loads(x)
            fen, uci = e.get("fen"), e.get("uci")
            if not fen or not uci:
                continue
            key = f"{fen}|{uci}"
            if key not in cache:
                b = chess.Board(fen)
                legal = list(b.legal_moves)
                info = eng.analyse(b, chess.engine.Limit(depth=args.depth), multipv=len(legal))
                sc = {i["pv"][0].uci(): i["score"].pov(b.turn).score(mate_score=3000) for i in info if i.get("pv")}
                cache[key] = round((max(sc.values()) - sc.get(uci, min(sc.values()))) / 100, 2) if sc else None
            if cache[key] is not None:
                rows.setdefault((arm, seed, e.get("game", 1)), []).append(cache[key])
        json.dump(cache, open(CACHE, "w"))
    eng.quit()
    print(f"{'arm':10} {'seed':>4} {'game':>4} {'decisions':>9} {'mean':>6} {'median':>7} {'good':>6} {'mistake':>8}")
    for (arm, seed, g), v in sorted(rows.items()):
        print(f"{arm:10} {seed:>4} {g:>4} {len(v):>9} {st.mean(v):>6.2f} {st.median(v):>7.2f} {sum(x <= 0.3 for x in v) / len(v):>6.0%} "
              f"{sum(x >= 1.5 for x in v) / len(v):>8.0%}")
    for arm in sorted({k[0] for k in rows}):
        v = [x for k, vs in rows.items() if k[0] == arm for x in vs]
        print(f"{arm:10} all  {len(v):>9} {st.mean(v):>6.2f} {st.median(v):>7.2f} {sum(x <= 0.3 for x in v) / len(v):>6.0%} "
              f"{sum(x >= 1.5 for x in v) / len(v):>8.0%}")


if __name__ == "__main__":
    main()
