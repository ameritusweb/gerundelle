"""Where a switch changed a decision:
the mind that played one side of a match game, replayed to the decision where its game with the switch and its game without parted —
the other side's moves given from the game, its own made by it (the same until there) — once with the switch, once without. At that
decision: the world's readings that differ (each own piece's bearing, as the world shows it and as effective_bearing reads it), and
what the world predicts each move on offer does (effects_after) where the two differ. Then the ground truth checks what differs.
  python -X utf8 trace_divergence.py --pgn match_smoke/game_0.pgn --color white --upto 25 --switch ahead_is_hanging=1"""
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
    ap.add_argument("--upto", type=int, required=True, help="the ply of the decision (0-based: the move about to be made)")
    ap.add_argument("--switch", action="append", default=[])
    ap.add_argument("--seed", type=int, default=100)
    ap.add_argument("--out", required=True)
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
    game = chess.pgn.read_game(open(args.pgn, encoding="utf-8"))
    moves = [m.uci() for m in game.mainline_moves()]
    off = {f"world.{k}": bool(int(v)) for k, v in (x.split("=", 1) for x in args.switch)}
    g = r0.build("site", args.seed, off, human_white=(args.color == "black"))
    core = mind_core.install(g.a)
    r0.CORE["core"], r0.CORE["owns"] = core, "observe" in mind_core.PARTS
    r0.SITE_ADDED.update(mind_core.SITE_MISSING_PARAMS)
    me = chess.WHITE if args.color == "white" else chess.BLACK
    dig = open(args.out + ".thinks.jsonl", "w", encoding="utf-8")   # (the whole mind after every think: where the two first part)
    M_ = type(g.a.mind)
    o_tick = M_.tick
    nth = [0]

    def tick_(self_, *a_, **kw_):
        rec_ = o_tick(self_, *a_, **kw_)
        if self_ is g.a.mind:
            nth[0] += 1
            dig.write(json.dumps(dict(think=nth[0], board=g.w.board.to_fen(), digest=r0.digest(g.a, rec_))) + "\n")
            if nth[0] == int(os.environ.get("TD_AT", "0")):   # (that think's predictions in full)
                json.dump([[str(x) for x in p_] for p_ in (g.a.__dict__.get("push_predicted") or [])],
                          open(args.out + f".pp{nth[0]}.json", "w", encoding="utf-8"))
        return rec_
    M_.tick = tick_
    b = chess.Board()
    for ply in range(args.upto):
        if b.turn != me:
            g.human(moves[ply])
        else:
            for _ in range(web_chess.MAX_SLICES + 5):
                g.think()
                if chess.Board(g.w.board.to_fen()).board_fen() != b.board_fen():
                    break
            made = next(m.uci() for m in b.legal_moves if (lambda c: (c.push(m), c.board_fen() == chess.Board(g.w.board.to_fen()).board_fen())[1])(b.copy()))
            assert made == moves[ply], f"the mind's own move at ply {ply}: {made}, the game's {moves[ply]}"
        b.push(chess.Move.from_uci(moves[ply]))
    w = g.w
    me_w = bool(me)
    read = w.read()
    bearings = {o: read.get(f"{o}_bearing") for o, sq in w.where.items() if sq is not None and w.board.colors[sq] == me_w}
    eff = {o: w.effective_bearing(w.board, sq, me_w)[0] for o, sq in w.where.items() if sq is not None and w.board.colors[sq] == me_w}
    after = {}
    for inv in w.invitations():
        after[inv[0]] = sorted(w.effects_after(inv))
    json.dump(dict(fen=w.board.to_fen(), bearings=bearings, effective=eff, effects_after=after), open(args.out, "w", encoding="utf-8"), indent=0)
    print(f"at ply {args.upto} ({w.board.to_fen()}): written {args.out}", flush=True)
    os._exit(0)


if __name__ == "__main__":
    main()
