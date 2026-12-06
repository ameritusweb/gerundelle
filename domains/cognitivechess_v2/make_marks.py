"""The mind's (Black's) mistakes and good moves in a saved app game (argv[1]: the Why text), by Stockfish (depth 14): a mistake loses >= 1;
a good move is Stockfish's best with the next best >= 0.5 worse. Positions with fewer than 4 legal moves are left out.
-> lines "<move number> <uci> <mistake|good>" on stdout."""
import sys
import chess, chess.engine
from mate_oracle import ENGINE
e = chess.engine.SimpleEngine.popen_uci(ENGINE)
san = open(sys.argv[1], encoding="utf-8").readline().split(":", 1)[1].split()
b = chess.Board()
for s in san:
    m = b.parse_san(s)
    if b.turn == chess.BLACK and b.legal_moves.count() >= 4:
        info = e.analyse(b, chess.engine.Limit(depth=14), multipv=2)
        sc = [i["score"].pov(b.turn).score(mate_score=3000) for i in info]
        b2 = b.copy(); b2.push(m)
        after = (-e.analyse(b2, chess.engine.Limit(depth=14))["score"].pov(b2.turn).score(mate_score=3000)) if not b2.is_game_over() else (3000 if b2.is_checkmate() else 0)
        loss = (sc[0] - after) / 100
        if loss >= 1:
            print(b.fullmove_number, m.uci(), "mistake", flush=True)
        elif info[0]["pv"][0] == m and len(sc) > 1 and (sc[0] - sc[1]) >= 50:
            print(b.fullmove_number, m.uci(), "good", flush=True)
    b.push(m)
e.quit()
