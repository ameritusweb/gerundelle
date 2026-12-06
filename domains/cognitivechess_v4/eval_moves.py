"""Ground truth for every move of a match game: the position's best move and
eval, the played move's eval, the loss (centipawns, the mover's view; a mate as 100000), and the played move's rank among all legal
moves. Nothing here decides a move. Out: <pgn>.eval.jsonl, one line a ply.
  python -X utf8 eval_moves.py match_s200/game_3.pgn [more.pgn ...] --depth 18"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pgns", nargs="+")
    ap.add_argument("--depth", type=int, default=18)
    args = ap.parse_args()
    import chess
    import chess.engine
    import chess.pgn
    sys.path.insert(0, os.path.join(HERE, "..", "cognitivechess_v2"))   # (the engine r0.setup gives the site mind)
    from mate_oracle import ENGINE
    eng = chess.engine.SimpleEngine.popen_uci(ENGINE)
    eng.configure({"Threads": 8, "Hash": 256})
    for pgn in args.pgns:
        game = chess.pgn.read_game(open(pgn, encoding="utf-8"))
        b = game.board()
        out = open(pgn + ".eval.jsonl", "w", encoding="utf-8")
        for ply, mv in enumerate(game.mainline_moves()):
            fen = b.fen()
            n = b.legal_moves.count()
            infos = eng.analyse(b, chess.engine.Limit(depth=args.depth), multipv=n)
            ranked = [(i["pv"][0].uci(), i["score"].pov(b.turn).score(mate_score=100000)) for i in infos if i.get("pv")]
            played = next((cp for u, cp in ranked if u == mv.uci()), None)
            rank = next((k + 1 for k, (u, _) in enumerate(ranked) if u == mv.uci()), None)
            rec = dict(ply=ply, side="white" if b.turn else "black", fen=fen, san=b.san(mv), uci=mv.uci(), best=ranked[0][0],
                       best_san=b.san(chess.Move.from_uci(ranked[0][0])), best_cp=ranked[0][1], played_cp=played,
                       loss=None if played is None else ranked[0][1] - played, rank=rank, of=n)
            out.write(json.dumps(rec) + "\n")
            out.flush()
            b.push(mv)
        out.close()
        print(f"{pgn}: {ply + 1} plies evaluated", flush=True)
    eng.quit()


if __name__ == "__main__":
    main()
