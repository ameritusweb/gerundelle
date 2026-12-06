"""Compare (2026-11-23): Black's (the mind's) move quality in saved app games — Stockfish loss per move (depth 14), mean and median, and
counts of ?? (>=3), ? (>=1), ?! (>=0.5)."""
import sys, glob, statistics as st
import chess, chess.engine
from mate_oracle import ENGINE
e = chess.engine.SimpleEngine.popen_uci(ENGINE)
for f in sys.argv[1:]:
    san = open(f, encoding="utf-8").readline().split(":", 1)[1].split()
    b = chess.Board(); losses = []
    for i, s in enumerate(san):
        m = b.parse_san(s)
        if b.turn == chess.BLACK:
            lim = chess.engine.Limit(depth=14)
            best = e.analyse(b, lim)["score"].pov(b.turn).score(mate_score=3000)
            b2 = b.copy(); b2.push(m)
            after = (-e.analyse(b2, lim)["score"].pov(b2.turn).score(mate_score=3000)) if not b2.is_game_over() else (3000 if b2.is_checkmate() else 0)
            losses.append(max(0, best - after) / 100)
        b.push(m)
    print(f"{f[-25:]:25} moves {len(losses):3}  mean loss {st.mean(losses):5.2f}  median {st.median(losses):4.2f}  "
          f"?? {sum(x >= 3 for x in losses):2}  ? {sum(1 <= x < 3 for x in losses):2}  ?! {sum(0.5 <= x < 1 for x in losses):2}  "
          f"good (<0.3) {sum(x < 0.3 for x in losses) / len(losses):.0%}", flush=True)
e.quit()
