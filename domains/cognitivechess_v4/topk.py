"""Stockfish top-1 / top-3 / top-5 shares of each side's moves in a match (match.py's players' logs: one line a move, fen and uci), A
and B apart; ground truth only. Stockfish's 5 best moves per position (multipv 5, --depth), cached in <dir>/topk_cache.json. Top-1
here is from the same multipv search, so it can differ slightly from top1.py's single-line search.
  python -X utf8 topk.py match_setmols [--depth 16] [--upto-moves-of other_dir]"""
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
    cf = os.path.join(args.dir, "topk_cache.json")
    cache = json.load(open(cf, encoding="utf-8")) if os.path.exists(cf) else {}
    eng = chess.engine.SimpleEngine.popen_uci(ENGINE)
    eng.configure({"Threads": 8, "Hash": 256})
    tally = {"A": [0, 0, 0, 0], "B": [0, 0, 0, 0]}
    try:
        for f in sorted(glob.glob(os.path.join(args.dir, "game_*_*.jsonl"))):
            m_ = re.search(r"game_(\d+)_(white|black)\.jsonl$", f)
            if not m_:
                continue
            n, color = m_.groups()
            who = "A" if (color == "white") == (int(n) % 2 == 0) else "B"
            t = [0, 0, 0, 0]
            for l in open(f, encoding="utf-8"):
                r = json.loads(l)
                if not r.get("uci") or r.get("forced"):
                    continue
                k = f"{r['fen']}|{args.depth}"
                if k not in cache:
                    infos = eng.analyse(chess.Board(r["fen"]), chess.engine.Limit(depth=args.depth), multipv=5)
                    cache[k] = [i["pv"][0].uci() for i in infos if i.get("pv")]
                top = cache[k]
                t[0] += 1
                t[1] += top[:1] == [r["uci"]]
                t[2] += r["uci"] in top[:3]
                t[3] += r["uci"] in top[:5]
            for i in range(4):
                tally[who][i] += t[i]
            if t[0]:
                print(f"game {n} {color} ({who}): {t[0]} moves; top-1 {100 * t[1] / t[0]:.0f}%, top-3 {100 * t[2] / t[0]:.0f}%, "
                      f"top-5 {100 * t[3] / t[0]:.0f}%", flush=True)
    finally:
        eng.quit()
        json.dump(cache, open(cf, "w", encoding="utf-8"))
    for who, (n_, a1, a3, a5) in tally.items():
        if n_:
            print(f"{who}: {n_} moves; top-1 {a1} = {100 * a1 / n_:.1f}%, top-3 {a3} = {100 * a3 / n_:.1f}%, top-5 {a5} = {100 * a5 / n_:.1f}%",
                  flush=True)


if __name__ == "__main__":
    main()
