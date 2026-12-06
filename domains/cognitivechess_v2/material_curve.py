"""Does the mind hold off falling behind longer, game after game (the user, 2026-11-21: "does it delay being down 5 next time next
game")? For each game in a folder: the half-move at which White's material balance (P1 N3 B3 R5 Q9) first reaches -3 and -5 (never:
the game's length), and the worst balance in the game. Per seed in game order, and game by game across seeds.
Run: python -X utf8 material_curve.py --dir evidence/opp/sf_3_1_1 [--arm mind]"""
import argparse
import glob
import json
import os
import statistics as st

import chess

VAL = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}
ap = argparse.ArgumentParser()
ap.add_argument("--dir", required=True)
ap.add_argument("--arm", default="mind")
args = ap.parse_args()


def curve(moves):
    b = chess.Board()
    first = {3: None, 5: None}
    worst = 0
    for i, u in enumerate(moves, 1):
        b.push(chess.Move.from_uci(u))
        bal = sum(VAL.get(p.piece_type, 0) * (1 if p.color == chess.WHITE else -1) for p in b.piece_map().values())
        worst = min(worst, bal)
        for k in first:
            if first[k] is None and bal <= -k:
                first[k] = i
    n = len(moves)
    return {k: (v if v is not None else n) for k, v in first.items()}, worst, n


by_game = {}
for p in sorted([q for q in glob.glob(os.path.join(args.dir, f"{args.arm}_s*.jsonl")) if not q.endswith((".games.jsonl", ".why.jsonl"))]):
    rows = [json.loads(x) for x in open(p, encoding="utf-8") if x.strip()]
    print(f"seed {rows[0]['seed'] if rows else '?'}:")
    for r in rows:
        f, worst, n = curve(r["moves"])
        by_game.setdefault(r["game"], []).append((f[3], f[5], worst, n))
        print(f"  game {r['game']:2d} {r['result'][:7]:7s} down 3 at {f[3]:3d}{'*' if f[3] == n else ' '}, down 5 at "
              f"{f[5]:3d}{'*' if f[5] == n else ' '}, worst {worst:+d}, {n} half-moves   (* never)")
print("game by game, mean over seeds: half-move first down 3 / down 5, worst balance")
for g in sorted(by_game):
    xs = by_game[g]
    print(f"  game {g:2d}: {st.mean(x[0] for x in xs):5.1f} / {st.mean(x[1] for x in xs):5.1f}, worst {st.mean(x[2] for x in xs):+.1f}"
          f"  ({len(xs)} seeds)")
