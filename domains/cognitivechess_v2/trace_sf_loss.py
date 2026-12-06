"""Why does the mind fall behind against a Stockfish Black (the user, 2026-11-21: "why not trace the stockfish game?")? From a traced
run (evidence_vs_random --trace --opponent ...): every White move after which White's material, once Black has answered, is down 2 or
more on what it was before the move, with the mind's own explanation of the move (why.py: how it was chosen, the region it defended,
the leads it followed, its text), the piece Black took, and whether that piece was en prise right after White's move (SEE) — so a seen
threat let through and an unseen one can be told apart. Then what the mind held after each game (games.jsonl: lived loss relations).
Run: python -X utf8 trace_sf_loss.py --dir traces/sf311_s0 [--seed 0] [--min 2]"""
import argparse
import json
import sys

import chess

sys.argv, _argv = sys.argv[:1], sys.argv
from analyze_vs_random import winning_captures  # noqa: E402
sys.argv = _argv

VAL = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}
ap = argparse.ArgumentParser()
ap.add_argument("--dir", required=True)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--arm", default="mind")
ap.add_argument("--min", type=int, default=2)
args = ap.parse_args()


def material(b):
    return sum(VAL.get(p.piece_type, 0) * (1 if p.color == chess.WHITE else -1) for p in b.piece_map().values())


games = [json.loads(x) for x in open(f"{args.dir}/{args.arm}_s{args.seed}.jsonl", encoding="utf-8") if x.strip()]
why = {}
for x in open(f"{args.dir}/{args.arm}_s{args.seed}.why.jsonl", encoding="utf-8"):
    e = json.loads(x)
    why[(int(e["game"]), int(e["half_move"]))] = e
for g in games:
    b = chess.Board()
    mv = g["moves"]
    lost_total = 0
    print(f"== game {g['game']}: {g['result']}, balance {g['balance']:+d}, {g['half_moves']} half-moves")
    for i in range(0, len(mv), 2):
        before = material(b)
        b.push(chess.Move.from_uci(mv[i]))
        hanging = winning_captures(b)
        if i + 1 >= len(mv):
            break
        reply = chess.Move.from_uci(mv[i + 1])
        took = b.piece_at(reply.to_square)
        was_hanging = reply.to_square in hanging
        b.push(reply)
        drop = before - material(b)
        if drop >= args.min:
            lost_total += drop
            e = why.get((g["game"], i + 1), {})
            print(f"  {i // 2 + 1}. {mv[i]} then Black {mv[i + 1]} took {took.symbol() if took else '-'}: -{drop} "
                  f"({'en prise after the move' if was_hanging else 'not en prise by SEE'}); how {e.get('how')}, "
                  f"defended {e.get('anti')}, goal {e.get('goal')}")
            print(f"      leads {str(e.get('leads'))[:150]}")
            print(f"      {str(e.get('text'))[:240]}")
    print(f"  lost on such moves: {lost_total}")
try:
    for x in open(f"{args.dir}/{args.arm}_s{args.seed}.games.jsonl", encoding="utf-8"):
        s = json.loads(x)
        print(f"after game {s['game']}: relations {s['relations']}, lived loss relations {s['loss_rels']}, splits {s['splits']}, "
              f"belied {s['belied']}, provenance {s['provenance']}")
except FileNotFoundError:
    pass
