"""The user's app games (the moves line of a saved Why text, argv[1]; first chess111l.png, 2026-11-23), Black = the v3l mind with traded_now_lost: each move's loss against Stockfish's best
(depth 14), both sides, and the eval after each move (White's view)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chess, chess.engine
from mate_oracle import ENGINE
SAN = open(sys.argv[1], encoding="utf-8").readline().split(":", 1)[1].split()
eng = chess.engine.SimpleEngine.popen_uci(ENGINE)
b = chess.Board()
for i, s in enumerate(SAN):
    m = b.parse_san(s)
    info = eng.analyse(b, chess.engine.Limit(depth=14), multipv=3)
    best = info[0]["score"].pov(b.turn).score(mate_score=3000)
    bm = b.san(info[0]["pv"][0])
    b2 = b.copy(); b2.push(m)
    after = eng.analyse(b2, chess.engine.Limit(depth=14))["score"].pov(b.turn).score(mate_score=3000)
    loss = (best - after) / 100
    side = "W" if b.turn else "B"
    ev = eng.analyse(b2, chess.engine.Limit(depth=14))["score"].white().score(mate_score=3000) / 100
    flag = "  <<" if loss >= 1.0 else ""
    print(f"{i // 2 + 1:>3}{'.' if side == 'W' else '...'} {s:7} {side} loss {loss:5.2f}  best {bm:7} eval(W) {ev:6.2f}{flag}", flush=True)
    b.push(m)
print(b.fen())
eng.quit()
