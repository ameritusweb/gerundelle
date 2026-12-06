"""Open middlegames manufactured to quota by king pressure on both kings (the user, 2026-11-23: "gather the evidence then", for whether a
race — both kings under pressure — and a siege — only the mover's — decide when waking and seizing help, gerund_moments' open-middlegame
split). As synth_positions.py: Stockfish self-play sampled among its top moves, from openings, now with sharper ones (opposite-side
castling, gambits) so races occur; positions kept only in the middlegame / open cell (LEELA_CLIMB.md 6.7's definitions), by the pair
(pressure on the mover's king, on the opponent's: structures.kingzone_pressure_fen, quiet / pressed / threatened / besieged), while the
pair has fewer than PER_PAIR positions with waking on offer, or with seizing on offer. Prints the fill at the end.
Run (PYTHONHASHSEED=0): python -u -X utf8 synth_pressure.py [--per-pair 20] [--games 600]"""
import argparse
import json
import os
import random
import sys

import chess
import chess.engine

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import synth_positions as sp  # noqa: E402
import structures  # noqa: E402
import plans  # noqa: E402
from mate_oracle import ENGINE  # noqa: E402

OPENINGS = dict(sp.OPENINGS)
OPENINGS.update({   # (sharper starts: opposite-side castling and gambits, where both kings come under fire)
    "dragon_yugoslav": "e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3 g7g6 c1e3 f8g7 f2f3 e8g8 d1d2 b8c6 e1c1",
    "evans_gambit": "e2e4 e7e5 g1f3 b8c6 f1c4 f8c5 b2b4 c5b4 c2c3 b4a5 d2d4 e5d4 e1g1",
    "danish_gambit": "e2e4 e7e5 d2d4 e5d4 c2c3 d4c3 f1c4 c3b2 c1b2",
    "sicilian_english_attack": "e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3 a7a6 c1e3 e7e5 d4b3 c8e6 f2f3 f8e7 d1d2 e8g8 e1c1",
})
LEVELS = ("quiet", "pressed", "threatened", "besieged")


def pressures(b):
    mine = structures.kingzone_pressure_fen(b.fen())
    t = b.copy(stack=False)
    t.turn = not t.turn
    t.ep_square = None
    return mine, structures.kingzone_pressure_fen(t.fen())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-pair", type=int, default=20)
    ap.add_argument("--games", type=int, default=600)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", default="traces/synth_pressure.jsonl")
    args = ap.parse_args()
    plans.PIN_READ = True
    plans.THROUGH_CHECK = "best"
    rng = random.Random(args.seed)
    pairs = [(a, b) for a in LEVELS for b in LEVELS]
    fill = {(p, g): 0 for p in pairs for g in ("waking", "seizing")}
    start = 0
    if os.path.exists(args.out):
        for x in open(args.out, encoding="utf-8"):
            if x.strip():
                r = json.loads(x)
                start = max(start, r["game"] - 20000 + 1)
                for g in ("waking", "seizing"):
                    if g in r["offer"]:
                        fill[(tuple(r["pair"]), g)] += 1
    eng = chess.engine.SimpleEngine.popen_uci(ENGINE)
    eng.configure({"Threads": 1})
    names = sorted(OPENINGS)
    kept = 0
    for gm in range(start, args.games):
        if all(v >= args.per_pair for v in fill.values()):
            break
        op = names[gm % len(names)]
        b = chess.Board()
        for u in OPENINGS[op].split():
            b.push_uci(u)
        while not b.is_game_over() and b.ply() < 160:
            ply = b.ply()
            if ply >= 16 and sp.phase(b, ply) == "middlegame" and sp.openness(b) == "open":
                pair = pressures(b)
                if any(fill[(pair, g)] < args.per_pair for g in ("waking", "seizing")):
                    offer = sp.on_offer(b.fen())
                    need = [g for g in ("waking", "seizing") if g in offer and fill[(pair, g)] < args.per_pair]
                    if need:
                        for g in ("waking", "seizing"):
                            if g in offer:
                                fill[(pair, g)] += 1
                        kept += 1
                        with open(args.out, "a", encoding="utf-8") as f:
                            f.write(json.dumps(dict(game=20000 + gm, ply=ply, fen=b.fen(), mover="synth", move=None, strong=None,
                                                    opening=op, pair=list(pair), offer=sorted(offer))) + "\n")
            if rng.random() < sp.RANDOM_P:
                m = rng.choice(list(b.legal_moves))
            else:
                info = eng.analyse(b, chess.engine.Limit(depth=sp.DEPTH), multipv=sp.TOPK)
                m = rng.choice([x["pv"][0] for x in info if x.get("pv")])
            b.push(m)
        if gm % 20 == 0:
            print(f"game {gm} ({op}): kept {kept}", flush=True)
    eng.quit()
    print("\nfill (mover / opponent: waking, seizing)")
    for p in pairs:
        print(f"  {p[0]:10} / {p[1]:10}  waking {fill[(p, 'waking')]:3}  seizing {fill[(p, 'seizing')]:3}")


if __name__ == "__main__":
    main()
