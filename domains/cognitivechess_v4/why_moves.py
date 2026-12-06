"""The mind's reasons at each of its decisions in a match game: one side's mind replayed exactly over the game (the other side's moves given, its own made by it and checked
against the game's), and at each of its decisions, before it thinks: its own pieces' bearings (as the world shows them and as
effective_bearing reads them), what the world predicts its move and Stockfish's best move do (effects_after; the best from
<pgn>.eval.jsonl, eval_moves.py: ground truth, read only here, never by the mind); after: its own explanation (why.explain, as the page
shows it) and the top level's bids on both moves. Out: <pgn>.why_<color>.jsonl, one line a decision.
  python -X utf8 why_moves.py --pgn match_s200/game_3.pgn --color white --seed 203"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pgn", required=True)
    ap.add_argument("--color", choices=("white", "black"), required=True)
    ap.add_argument("--seed", type=int, required=True)
    args = ap.parse_args()
    os.environ["R0_FAST"] = "1"
    import r0
    r0.setup("site")
    import chess
    import chess.pgn
    import web_chess
    sys.path.insert(0, os.path.join(HERE, "core"))
    import mind_core
    import site_world
    site_world.install(check=False)
    moves = [m.uci() for m in chess.pgn.read_game(open(args.pgn, encoding="utf-8")).mainline_moves()]
    best = {}
    if os.path.exists(args.pgn + ".eval.jsonl"):
        best = {json.loads(l)["ply"]: json.loads(l)["best"] for l in open(args.pgn + ".eval.jsonl", encoding="utf-8")}
    g = r0.build("site", args.seed, {}, human_white=(args.color == "black"))
    mind_core.install(g.a)
    me = chess.WHITE if args.color == "white" else chess.BLACK
    me_w = bool(me)
    out = open(args.pgn + f".why_{args.color}.jsonl", "w", encoding="utf-8")

    def decide():   # (as match_server.py)
        b0 = chess.Board(g.w.board.to_fen())
        for _ in range(web_chess.MAX_SLICES + 5):
            g.think()
            if g.over() or chess.Board(g.w.board.to_fen()).board_fen() != b0.board_fen():
                break
        b1 = chess.Board(g.w.board.to_fen())
        return next((m.uci() for m in b0.legal_moves if (lambda c: (c.push(m), c.board_fen() == b1.board_fen())[1])(b0.copy())), None)

    def predicted(w, uci):
        for inv in w.invitations():
            if str(inv[0]).endswith(" " + uci):
                try:
                    return sorted(str(x) for x in w.effects_after(inv))
                except Exception as e:   # noqa: BLE001
                    return f"error: {e}"
        return None

    b = chess.Board()
    for ply in range(len(moves)):
        if b.turn != me:
            if g.over():
                break
            g.human(moves[ply])
        else:
            w = g.w
            read = w.read()
            mine = {o: sq for o, sq in w.where.items() if sq is not None and w.board.colors[sq] == me_w}
            bearings = {o: [read.get(f"{o}_bearing"), w.effective_bearing(w.board, sq, me_w)[0]] for o, sq in mine.items()}
            pred = dict(played=predicted(w, moves[ply]), best=predicted(w, best.get(ply)) if best.get(ply) else None)
            n_exp = len(g.explanations)
            made = decide()
            assert made == moves[ply], f"replay parted from the game at ply {ply}: {made}, the game's {moves[ply]}"
            rec = g.a.__dict__.get("last_rec") or {}
            top = (rec.get("levels") or [{}])[-1]
            bids = {k: v for k, v in (top.get("bids") or {}).items() if moves[ply] in str(k) or (best.get(ply) and best[ply] in str(k))}
            out.write(json.dumps(dict(ply=ply, fen=b.fen(), move=moves[ply], best=best.get(ply), bearings=bearings, predicted=pred,
                                      bids={str(k): v for k, v in bids.items()}, winners=[str(x) for x in (top.get("winners") or [])][:8],
                                      explanation=g.explanations[-1] if len(g.explanations) > n_exp else None), default=str) + "\n")
            out.flush()
        b.push(chess.Move.from_uci(moves[ply]))
    print(f"{args.pgn} {args.color}: done", flush=True)
    os._exit(0)


if __name__ == "__main__":
    main()
