"""Does the mind delay a Stockfish checkmate (the user, 2026-11-21: "so you can see if it delays a stockfish checkmate at all")?
For every White move in the games of a folder (evidence/opp/<level>/) where Black has a forced mate (mate_oracle, depth 14), each
legal White move is read again: Black's mate after it (moves), or none (escaped). The mind's move against them: the longest delay on
offer (escape counts as the longest), the mean over all legal moves (a random mover's expectation), and the mind's choice.
Run: python -X utf8 mate_delay.py --dir evidence/opp/sf_3_1_1 [--arm mind]"""
import argparse
import glob
import json
import os
import statistics as st
import sys

import chess

sys.argv, _argv = sys.argv[:1], sys.argv
import mate_oracle  # noqa: E402
sys.argv = _argv

ESCAPE = 99   # (an escaped mate, ranked above any delay)
ap = argparse.ArgumentParser()
ap.add_argument("--dir", required=True)
ap.add_argument("--arm", default="mind")
args = ap.parse_args()


def after(board, m):
    board.push(m)
    try:
        if board.is_checkmate():
            return 0
        x = mate_oracle.forced_mate(board.fen(), chess.BLACK)
        return ESCAPE if x is None else x
    finally:
        board.pop()


rows = []
for p in sorted(glob.glob(os.path.join(args.dir, f"{args.arm}_s*.jsonl"))):
    for line in open(p, encoding="utf-8"):
        r = json.loads(line)
        b = chess.Board()
        for i, uci in enumerate(r["moves"]):
            m = chess.Move.from_uci(uci)
            if b.turn == chess.WHITE:
                m0 = mate_oracle.forced_mate(b.fen(), chess.BLACK)
                if m0:
                    opts = {x.uci(): after(b, x) for x in b.legal_moves}
                    vals = list(opts.values())
                    rows.append(dict(seed=r["seed"], game=r["game"], ply=i, mate_in=m0, n=len(vals), chosen=opts[uci],
                                     best=max(vals), mean=st.mean(min(v, m0 + 5) for v in vals),
                                     rank_share=sum(v < opts[uci] for v in vals) / max(1, len(vals) - 1) if len(vals) > 1 else 1.0,
                                     only=len(vals) == 1))
            b.push(m)
mate_oracle.close()
if not rows:
    print("no White move faced a forced mate")
    sys.exit()
free = [x for x in rows if not x["only"]]
print(f"White moves facing a Black forced mate: {len(rows)} ({len(rows) - len(free)} with one legal move), "
      f"in {len({(x['seed'], x['game']) for x in rows})} games")
cap = lambda v, x: min(v, x["mate_in"] + 5)   # (an escape counted as 5 moves beyond the mate it faced, for the means)
print(f"  chose the longest delay on offer (or an escape where one existed): {sum(x['chosen'] == x['best'] for x in free)} of {len(free)}")
esc = [x for x in free if x["best"] == ESCAPE]
print(f"  escape on offer: {len(esc)}; taken: {sum(x['chosen'] == ESCAPE for x in esc)}")
print(f"  mate after the move, mean (escape = faced + 5): mind {st.mean(cap(x['chosen'], x) for x in free):.2f}, "
      f"random legal move {st.mean(x['mean'] for x in free):.2f}, best {st.mean(cap(x['best'], x) for x in free):.2f}")
print(f"  share of other legal moves the mind's move beat: mean {st.mean(x['rank_share'] for x in free):.2f} (random 0.5 minus ties)")
print(f"  moves that let mate come sooner than the best defence: {sum(x['chosen'] < x['best'] for x in free)}")
