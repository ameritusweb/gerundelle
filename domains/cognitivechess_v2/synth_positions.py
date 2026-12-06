"""Positions manufactured for the gerund analysis (the user, 2026-11-23: "why not synthetically manufacture the positions, by all nine, then
by force/potential force/gerund structure?"). Real play, not pieces placed at random (a random placement has no structure anyone played
into): Stockfish against itself from openings that lead to each kind of position (closed, semi-open, open), each move sampled among its
top TOPK at depth DEPTH, sometimes a random legal move (RANDOM_P), so the games vary. Every position from half-move 16 is classified into
the nine categories (phase x openness, LEELA_CLIMB.md 6.7's definitions, as gerund_moments_report reads them) and kept while its cell
is under quota — PER_CELL positions, and in each cell PER_GERUND where each structure gerund is on offer (some legal move makes it). The
fill of every cell is printed at the end, reached or not. One JSON line per position (--out), in b50.jsonl's shape for
gerund_moments.py --data.
Run (PYTHONHASHSEED=0): python -u -X utf8 synth_positions.py [--per-cell 60] [--per-gerund 15] [--games 400]"""
import argparse
import json
import os
import random
import sys

import chess
import chess.engine

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chessduel  # noqa: E402,F401
import plans  # noqa: E402
import rustboard  # noqa: E402
import structures  # noqa: E402
from mate_oracle import ENGINE  # noqa: E402

TOPK, DEPTH, RANDOM_P = 3, 6, 0.08   # (my choices: variety without nonsense)
OPENINGS = {   # (closed, semi-open and open starts; standard lines)
    "french_advance": "e2e4 e7e6 d2d4 d7d5 e4e5 c7c5 c2c3 b8c6 g1f3",
    "kings_indian": "d2d4 g8f6 c2c4 g7g6 b1c3 f8g7 e2e4 d7d6 g1f3 e8g8 f1e2 e7e5 d4d5",
    "stonewall": "d2d4 f7f5 c2c4 e7e6 g2g3 g8f6 f1g2 d7d5 g1f3 c7c6",
    "closed_ruy": "e2e4 e7e5 g1f3 b8c6 f1b5 a7a6 b5a4 g8f6 e1g1 f8e7 f1e1 b7b5 a4b3 d7d6 c2c3 e8g8 h2h3",
    "caro_advance": "e2e4 c7c6 d2d4 d7d5 e4e5 c8f5 g1f3 e7e6",
    "benoni": "d2d4 g8f6 c2c4 c7c5 d4d5 e7e6 b1c3 e6d5 c4d5 d7d6",
    "sicilian": "e2e4 c7c5 g1f3 d7d6 d2d4 c5d4 f3d4 g8f6 b1c3 a7a6",
    "scandinavian": "e2e4 d7d5 e4d5 d8d5 b1c3 d5a5 d2d4 g8f6",
    "italian_open": "e2e4 e7e5 g1f3 b8c6 f1c4 f8c5 c2c3 g8f6 d2d4 e5d4 c3d4",
    "kings_gambit": "e2e4 e7e5 f2f4 e5f4 g1f3 g7g5",
    "queens_gambit_accepted": "d2d4 d7d5 c2c4 d5c4 e2e3 e7e5 f1c4 e5d4 e3d4",
}


def phase(b, ply):
    mm = sum(1 for p in b.piece_map().values() if p.piece_type not in (chess.PAWN, chess.KING))
    if mm <= 6:
        return "endgame"
    return "opening" if ply < 40 else "middlegame"


def openness(b):
    wp, bp = b.pieces(chess.PAWN, chess.WHITE), b.pieces(chess.PAWN, chess.BLACK)
    open_files = sum(1 for f in range(8) if not any(chess.square_file(q) == f for q in wp | bp))
    blocked = sum(1 for q in wp if q + 8 < 64 and (q + 8) in bp)
    if blocked >= 2 and open_files <= 1:
        return "closed"
    return "open" if open_files >= 3 else "semi-open"


def on_offer(fen):
    """The structure gerunds some legal move makes here."""
    wb = rustboard.WarpBoard.from_fen(fen)
    me = bool(chess.Board(fen).turn)
    them = not me
    memo = {}
    from rustboard import square_name
    pp = lambda bd: {square_name(g[1]): "stoppable" for g in plans.one_move(bd, them, me, memo) if g[0] == "piece"}
    base = plans.turned(wb, me)
    pb = pp(base)
    b_, ms = plans.moves(base, me, memo)
    got = set()
    for m in ms:
        after = plans._after(b_, m)
        for n, c in structures.made_counts(base, after, m, me, memo, set(), pb, pp(after)).items():
            if c:
                got.add(n)
    return got


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per-cell", type=int, default=60)
    ap.add_argument("--per-gerund", type=int, default=15)
    ap.add_argument("--games", type=int, default=400)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default="traces/synth_positions.jsonl")
    args = ap.parse_args()
    plans.PIN_READ = True
    plans.THROUGH_CHECK = "best"
    rng = random.Random(args.seed)
    cells = [(p, o) for p in ("opening", "middlegame", "endgame") for o in ("semi-open", "open", "closed")
             if (p, o) != ("endgame", "closed")]   # (the user, 2026-11-23: "don't worry about closed endgames, that's an oxymoron")
    fill = {c: 0 for c in cells}
    gfill = {(c, n): 0 for c in cells for n in structures.NAMES}
    start_game = 0
    if os.path.exists(args.out):   # (resumed: the counts from what is already written, and the games after it)
        for x in open(args.out, encoding="utf-8"):
            if not x.strip():
                continue
            r = json.loads(x)
            c = tuple(r["cell"])
            start_game = max(start_game, r["game"] - 10000 + 1)
            if c in fill:
                fill[c] += 1
                for n in r["offer"]:
                    gfill[(c, n)] += 1
    eng = chess.engine.SimpleEngine.popen_uci(ENGINE)
    eng.configure({"Threads": 1})
    names = sorted(OPENINGS)
    kept = 0
    for g in range(start_game, args.games):
        if all(fill[c] >= args.per_cell and all(gfill[(c, n)] >= args.per_gerund for n in structures.NAMES) for c in cells):
            break
        op = names[g % len(names)]
        b = chess.Board()
        for u in OPENINGS[op].split():
            b.push_uci(u)
        while not b.is_game_over() and b.ply() < 200:
            ply = b.ply()
            if ply >= 16:
                cell = (phase(b, ply), openness(b))
                need_cell = cell in fill and fill[cell] < args.per_cell
                offer = on_offer(b.fen()) if cell in fill and (need_cell or any(gfill[(cell, n)] < args.per_gerund
                                                                                 for n in structures.NAMES)) else set()
                need_g = [n for n in offer if cell in fill and gfill[(cell, n)] < args.per_gerund]
                if need_cell or need_g:
                    fill[cell] += 1
                    for n in offer:
                        gfill[(cell, n)] += 1
                    kept += 1
                    with open(args.out, "a", encoding="utf-8") as f:
                        f.write(json.dumps(dict(game=10000 + g, ply=ply, fen=b.fen(), mover="synth", move=None, strong=None,
                                                opening=op, cell=list(cell), offer=sorted(offer))) + "\n")
            if rng.random() < RANDOM_P:
                m = rng.choice(list(b.legal_moves))
            else:
                info = eng.analyse(b, chess.engine.Limit(depth=DEPTH), multipv=TOPK)
                m = rng.choice([x["pv"][0] for x in info if x.get("pv")])
            b.push(m)
        if g % 10 == 0:
            print(f"game {g} ({op}): kept {kept}; " + ", ".join(f"{p[:3]}/{o[:4]} {fill[(p, o)]}" for p, o in cells), flush=True)
    eng.quit()
    print("\nfill per cell (positions; and per gerund on offer)")
    for c in cells:
        print(f"  {c[0]:10} / {c[1]:9} {fill[c]:4}  " + "  ".join(f"{n[:6]} {gfill[(c, n)]}" for n in structures.NAMES))


if __name__ == "__main__":
    main()
