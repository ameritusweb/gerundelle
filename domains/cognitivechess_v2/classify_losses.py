"""Losses classified from complete games (2026-11-21, the user: "redo it", after a loss read across decision records several moves apart).
For every White move after which, once Black has answered, White's material is down 2 or more on before the move: Stockfish (depth
--depth) on the position before it — avoidable if its best move is at least 2 pawns better than the move played, else forced; the 2-ply
tool (assume.net_after) — visible within two plies, or deeper; and the mind's own record of that move (why.jsonl, matched by game and
half-move): what it predicted, or "commitment step" where no decision was recorded.
Run (PYTHONHASHSEED=0): python -X utf8 classify_losses.py traces/lct05_h_s0 [more dirs] [--depth 14]"""
import argparse
import collections
import glob
import json
import os
import sys

import chess
import chess.engine

sys.argv, _argv = sys.argv[:1], sys.argv
import assume  # noqa: E402
from mate_oracle import ENGINE  # noqa: E402
sys.argv = _argv

ap = argparse.ArgumentParser()
ap.add_argument("dirs", nargs="+")
ap.add_argument("--depth", type=int, default=14)
args = ap.parse_args()
VAL = {1: 1, 2: 3, 3: 3, 4: 5, 5: 9}
mat = lambda b: sum(VAL.get(p.piece_type, 0) * (1 if p.color else -1) for p in b.piece_map().values())
cp = lambda s: s.score(mate_score=10000)
eng = chess.engine.SimpleEngine.popen_uci(ENGINE)
eng.configure({"Threads": 1})
for d in args.dirs:
    games = [f for f in glob.glob(f"{d}/*.jsonl") if not f.endswith((".why.jsonl", ".games.jsonl"))]
    if not games:
        continue
    why = {}
    for f in glob.glob(f"{d}/*.why.jsonl"):
        for e in map(json.loads, open(f, encoding="utf-8")):
            why[(int(e["game"]), int(e["half_move"]))] = e
    C, P, rows = collections.Counter(), collections.Counter(), []
    for r in map(json.loads, open(games[0], encoding="utf-8")):
        b = chess.Board()
        mv = r["moves"]
        for i in range(0, len(mv) - 1, 2):
            pos = b.copy()
            m = chess.Move.from_uci(mv[i])
            before = mat(b)
            san = b.san(m)
            b.push(m)
            b.push(chess.Move.from_uci(mv[i + 1]))
            drop = before - mat(b)
            if drop < 2:
                continue
            best = eng.analyse(pos, chess.engine.Limit(depth=args.depth), game=object())
            pb = pos.copy()
            pb.push(m)
            played = eng.analyse(pb, chess.engine.Limit(depth=args.depth), game=object())
            gap = (cp(best["score"].white()) - cp(played["score"].white())) / 100
            kind = "avoidable" if gap >= 2 else "forced"
            seen2 = assume.net_after(pos, m) < 0
            e = why.get((r["game"], i + 1))
            if e is None:
                pred = "commitment step"
            else:
                pred = "predicted" if any(k in str(e["leads"]) for k in ("hanging", "traded", "endangered", "mated", "pinned", "xrayed",
                                                                         "unstoppable")) else "not predicted"
            C[kind] += 1
            P[(kind, "2-ply" if seen2 else "deeper", pred)] += 1
            rows.append((r["game"], pos.fullmove_number, san, drop, round(gap, 1), kind, "2-ply" if seen2 else "deeper", pred,
                         pos.san(best["pv"][0])))
    print(f"== {d}: {len(rows)} losing moves; forced {C['forced']}, avoidable {C['avoidable']}")
    for k, v in sorted(P.items()):
        print(f"   {k[0]:9s} {k[1]:6s} {k[2]:15s} {v}")
    for row in rows:
        if row[5] == "avoidable":
            print(f"      g{row[0]} {row[1]}. {row[2]:7s} -{row[3]} (best {row[8]}, {row[4]:+.1f} pawns better) {row[6]}, {row[7]}")
eng.quit()
