"""Stockfish top-1 / top-3 / top-5 per round of a series match (match.py --series): each player's log split at its "again" lines (one
round a game), the forced opening moves left out, A and B apart. Stockfish's 5 best per position (multipv 5, --depth), cached in
<dir>/topk_cache.json (shared with topk.py). Ground truth only.
  python -X utf8 topk_rounds.py match_prune2 [--depth 16] [--rounds 0,1]"""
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
    ap.add_argument("--rounds", default=None, help="only these rounds (0-based, comma-separated)")
    args = ap.parse_args()
    import chess
    import chess.engine
    sys.path.insert(0, os.path.join(HERE, "..", "cognitivechess_v2"))
    from mate_oracle import ENGINE
    want = {int(x) for x in args.rounds.split(",")} if args.rounds else None
    cf = os.path.join(args.dir, "topk_cache.json")
    cache = json.load(open(cf, encoding="utf-8")) if os.path.exists(cf) else {}
    eng = chess.engine.SimpleEngine.popen_uci(ENGINE)
    eng.configure({"Threads": 8, "Hash": 256})
    tally = {}
    try:
        for f in sorted(glob.glob(os.path.join(args.dir, "game_*_*.jsonl"))):
            m_ = re.search(r"game_(\d+)_(white|black)\.jsonl$", f)
            if not m_:
                continue
            n, color = m_.groups()
            who = "A" if (color == "white") == (int(n) % 2 == 0) else "B"
            rnd = 0
            for l in open(f, encoding="utf-8"):
                r = json.loads(l)
                if r.get("again"):
                    rnd += 1
                    continue
                if not r.get("uci") or r.get("forced") or (want is not None and rnd not in want):
                    continue
                k = f"{r['fen']}|{args.depth}"
                if k not in cache:
                    infos = eng.analyse(chess.Board(r["fen"]), chess.engine.Limit(depth=args.depth), multipv=5)
                    cache[k] = [i["pv"][0].uci() for i in infos if i.get("pv")]
                top = cache[k]
                t = tally.setdefault((rnd, who), [0, 0, 0, 0])
                t[0] += 1
                t[1] += top[:1] == [r["uci"]]
                t[2] += r["uci"] in top[:3]
                t[3] += r["uci"] in top[:5]
    finally:
        eng.quit()
        json.dump(cache, open(cf, "w", encoding="utf-8"))
    for (rnd, who), (n_, a1, a3, a5) in sorted(tally.items()):
        print(f"round {rnd + 1} {who}: {n_} moves; top-1 {100 * a1 / n_:.1f}%, top-3 {100 * a3 / n_:.1f}%, top-5 {100 * a5 / n_:.1f}%",
              flush=True)


if __name__ == "__main__":
    main()
