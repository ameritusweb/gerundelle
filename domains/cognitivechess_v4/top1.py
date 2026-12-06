"""Stockfish top-1 share of each side's moves in a match (match.py's players' logs: one line a move, fen and uci), A and B apart;
ground truth only. Cached per (fen, depth) in <dir>/top1_cache.json, so it can be rerun as the games go on.
  python -X utf8 top1.py match_today [--depth 16]"""
import argparse
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dir")
    ap.add_argument("--depth", type=int, default=16)
    args = ap.parse_args()
    import chess
    import chess.engine
    sys.path.insert(0, os.path.join(HERE, "..", "cognitivechess_v2"))
    from mate_oracle import ENGINE
    cf = os.path.join(args.dir, "top1_cache.json")
    cache = json.load(open(cf, encoding="utf-8")) if os.path.exists(cf) else {}
    eng = chess.engine.SimpleEngine.popen_uci(ENGINE)
    eng.configure({"Threads": 8, "Hash": 256})
    tally = {"A": [0, 0], "B": [0, 0]}
    try:
        for f in sorted(glob.glob(os.path.join(args.dir, "game_*_*.jsonl"))):
            m_ = re.search(r"game_(\d+)_(white|black)\.jsonl$", f)
            if not m_:   # (the eval / why files beside them)
                continue
            n, color = m_.groups()
            a_white = int(n) % 2 == 0
            who = "A" if (color == "white") == a_white else "B"
            hit = tot = 0
            for l in open(f, encoding="utf-8"):
                r = json.loads(l)
                if not r.get("uci"):
                    continue
                k = f"{r['fen']}|{args.depth}"
                if k not in cache:
                    info = eng.analyse(chess.Board(r["fen"]), chess.engine.Limit(depth=args.depth))
                    cache[k] = info["pv"][0].uci() if info.get("pv") else None
                tot += 1
                hit += cache[k] == r["uci"]
            tally[who][0] += hit
            tally[who][1] += tot
            print(f"game {n} {color} ({who}): {hit}/{tot}" + (f" = {100 * hit / tot:.0f}%" if tot else ""), flush=True)
    finally:
        eng.quit()
        json.dump(cache, open(cf, "w", encoding="utf-8"))
    for who, (h, t) in tally.items():
        print(f"{who}: {h}/{t}" + (f" = {100 * h / t:.1f}%" if t else ""), flush=True)


if __name__ == "__main__":
    main()
