"""Would a switch have changed (improved) this decision?
One side's mind of a match game between two site minds (match.py, no switches), replayed exactly to its decision at --ply (the other
side's moves given from the game, its own made by it and checked against the game's), then the switches given turned on for that one
decision only: its move then. The mind's state is the game's; only that decision's readings see the switch. (A copy of the mind can't
be branched instead: mind_core.install binds the core to the original's objects.)
Out: one json line to --out: game, ply, fen, the game's move, the switch's move.
  python -X utf8 cf_switch.py --pgn match_s200/game_0.pgn --color white --seed 200 --ply 24 --switch ahead_is_hanging=1 --out x.jsonl"""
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
    ap.add_argument("--ply", type=int, required=True, help="0-based: the move about to be made, the mind's own")
    ap.add_argument("--switch", action="append", default=[])
    ap.add_argument("--param", action="append", default=[], help="a mind parameter for this decision only: name=1|0")
    ap.add_argument("--setting", default=None, help="one of MultiMind's 16 (settings16.json), applied for this decision only")
    ap.add_argument("--settings-file", default="settings16.json", help="where --setting is looked up")
    ap.add_argument("--today", action="store_true",
                    help="the mind as match_server.py --code today --app --core v4 builds it: the page's build on today's code, the "
                         "play app's switches, v4's core")
    ap.add_argument("--setting-mols", default=None, help="(--today, pure: no core) the setting SOV molecules, as match_server.py")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    os.environ["R0_FAST"] = "1"
    import r0
    r0.setup("today" if args.today else "site")
    if args.today:
        sys.path.insert(0, os.path.join(r0.V2, "traces", "gf_new"))
        sys.path.append(os.path.join(r0.SITE, "app", "cognitivechess_v2"))
    import chess
    import chess.pgn
    import web_chess
    sys.path.insert(0, os.path.join(HERE, "core"))
    import mind_core
    if args.today:
        import match_server
        import play_turn
        import world_core
        play_turn.switches()
        if not args.setting_mols:   # (as match_server.py builds each: the core's world readings only with the core; the setting
            world_core.install()    #  molecules' runs were pure — first installed always, and a replay parted from its game at ply 72)
    else:
        import site_world
        site_world.install(check=False)
    moves = [m.uci() for m in chess.pgn.read_game(open(args.pgn, encoding="utf-8")).mainline_moves()]
    g = r0.build("today" if args.today else "site", args.seed, {}, human_white=(args.color == "black"))
    if args.today:
        match_server.app_switches(g)
    if args.setting_mols:   # (pure Python, as the match ran it: no core)
        import setting_mols
        setting_mols.install(g, ["as is", "s16", "s15", "s2", "pawns", "minor pieces"] if args.setting_mols == "six"
                             else args.setting_mols.split("|"))
    else:
        mind_core.install(g.a)
    me = chess.WHITE if args.color == "white" else chess.BLACK

    def decide():   # (as match_server.py: thinks until the board changes or the game is over)
        b0 = chess.Board(g.w.board.to_fen())
        for _ in range(web_chess.MAX_SLICES + 5):
            g.think()
            if g.over() or chess.Board(g.w.board.to_fen()).board_fen() != b0.board_fen():
                break
        b1 = chess.Board(g.w.board.to_fen())
        return next((m.uci() for m in b0.legal_moves if (lambda c: (c.push(m), c.board_fen() == b1.board_fen())[1])(b0.copy())), None)

    b = chess.Board()
    for ply in range(args.ply):
        if b.turn != me:
            g.human(moves[ply])
        else:
            made = decide()
            assert made == moves[ply], f"replay parted from the game at ply {ply}: {made}, the game's {moves[ply]}"
        b.push(chess.Move.from_uci(moves[ply]))
    assert b.turn == me
    for k, v in (x.split("=", 1) for x in args.switch):
        setattr(g.w, k, bool(int(v)))
    for k, v in (x.split("=", 1) for x in args.param):
        setattr(g.a.mind.p, k, bool(int(v)))
    missing = None
    if args.setting:   # (applied as opening_variety.apply does; the core reads the knobs at every tick, P::read)
        import settings_at
        S = json.load(open(os.path.join(HERE, args.settings_file), encoding="utf-8"))
        missing = settings_at.apply(g, next(x for x in S["settings"] if x["name"] == args.setting), S["bid_knobs"], S["sliders"])
    n_exp = len(g.explanations)
    mv = decide()
    why_ = g.explanations[-1] if len(g.explanations) > n_exp else None   # (the page's explanation of the move made)
    if os.environ.get("CF_SHOW"):   # (what the commitment did at this decision: its log, the yields, the stakes)
        print("plan_repetition shown:", g.w.shown.get("plan_repetition"), "| read:", g.w.read().get("plan_repetition"),
              "| repetition moves:", g.w.__dict__.get("_repetition_moves"), flush=True)
        print("commit_log tail:", (g.a.__dict__.get("commit_log") or [])[-4:], "| yielded:", g.a.__dict__.get("commit_yielded"), flush=True)
    rec = dict(pgn=args.pgn, color=args.color, seed=args.seed, ply=args.ply, fen=b.fen(), game_move=moves[args.ply],
               switch=args.switch, setting=args.setting, missing=missing, switch_move=mv, why=why_)
    with open(args.out, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")
    print(json.dumps(rec), flush=True)
    os._exit(0)


if __name__ == "__main__":
    main()
