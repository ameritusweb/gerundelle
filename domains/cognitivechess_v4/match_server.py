"""One v4 mind as a match player (cognitivechess_v4):
the site mind as r0.py builds it (web_chess.Game, the page's defaults), on v4's core, v4's world readings and the site's Rust kernels,
with the world switches given (--switch name=value, ...), playing --color. Over a local connection (match.py): ("new", seed) a fresh
mind; ("move", the other side's move or None) -> its move, or ("over", text); ("quit",).
  python -X utf8 match_server.py --port P --color black --switch ahead_is_hanging=1"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def app_switches(g):
    """the play app's v3l switches (play_turn.fresh) on the page's mind: lived_v3l's world and mind settings, APP_WORLD, APP_MIND"""
    import evidence_vs_random as evr
    import play_turn
    a, w = g.a, g.w
    for k, v in evr.ABLATIONS["lived_v3l"].items():
        if k.startswith("loop.") or k.startswith("plans."):
            continue
        if k.startswith("world."):
            setattr(w, k[len("world."):], v)
        else:
            setattr(a.mind.p, k, v)
    for k, v in play_turn.APP_WORLD.items():
        setattr(w, k, v)
    for k in play_turn.APP_MIND:
        setattr(a.mind.p, k, True)
    w.shown = w.read()


def evidence(g):
    """How well backed this mind's evidence about the moves on offer is (multi_server.py chooses whom to rely on by it): for each push
    on offer, each effect the world predicts for it weighed by the mind's lived trust in that kind of effect (its effect_record: held
    and broken, sov_agent._effect_trust) times the lived share of its own relation "the push causes it" (seen and worked against
    told: provenance); a push's evidence the mean over its effects; the mind's, its best-backed push's. -> (evidence, that push)"""
    import sov_agent
    a, w = g.a, g.w
    und = a.mind.understanding
    record = a.__dict__.get("effect_record") or {}
    best = (0.0, None)
    for inv in w.invitations():
        if inv[0] in ("commit", "ask"):
            continue
        effs = list(w.effects_after(inv))
        if not effs:
            continue
        row = und.rel.get(sov_agent.inv_id(inv))
        row = (row.to_py() if hasattr(row, "to_py") else dict(row)) if row is not None else {}
        tot = 0.0
        for e in effs:
            f = row.get(("causes", e))
            f = list(f) if f is not None else [0.0, 0.0, 0.0]
            fund = f[0] + f[1] + f[2]
            lived = (f[0] + f[2]) / fund if fund > 0 else 0.0
            tot += sov_agent._effect_trust(record, e) * lived
        ev = tot / len(effs)
        if ev > best[0]:
            best = (ev, str(inv[0]))
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--color", choices=("white", "black"), required=True)
    ap.add_argument("--switch", action="append", default=[], help="a world switch for this mind: name=1|0")
    ap.add_argument("--param", action="append", default=[], help="a mind parameter (Params) for this mind: name=1|0")
    ap.add_argument("--log", default=None)
    ap.add_argument("--code", choices=("site", "today"), default="site",
                    help="today: the page's build (web_chess.Game) on today's modules, with --app the play app's switches on")
    ap.add_argument("--core", choices=("none", "v4"), default="none",
                    help="(--code today) v4: today's mind on v4's Rust core (core/: v3's, with the site's fallbacks) and its world readings")
    ap.add_argument("--app", action="store_true", help="(--code today) every switch the play app's v3l mind has on: play_turn's")
    ap.add_argument("--setting", default=None, help="one of MultiMind's 16 (settings16.json), applied to this mind for all its games")
    ap.add_argument("--setting-mols", default=None, help="(POC) settings as SOV molecules in their own lane, e.g. 'as is|s16|s15|s2|pawns|minor pieces' (pure Python only)")
    ap.add_argument("--world-core", action="store_true", help="(--code today, no mind core) today's world readings in Rust: world_core.install (speed)")
    ap.add_argument("--save-prefix", default=None, help="save the mind after each game (after pruning): <prefix>_after<k>.pkl (save_mind.py)")
    ap.add_argument("--resume", default=None, help="start from a mind saved by --save-prefix: its next game")
    ap.add_argument("--territory-assumptions", action="store_true", help="(POC, pure Python) territory assumptions as SOV molecules, challenged through the tool (territory_assumptions.py)")
    ap.add_argument("--sov-prune", action="store_true", help="(POC, pure Python) SOV relations rated by Stockfish's top-1/3/5 after each game, the unhelpful dropped (sov_prune.py)")
    ap.add_argument("--trusted", action="store_true", help="its lived record kept and read (SovAgent.trusted_effects; TRUSTED_EFFECTS)")
    args = ap.parse_args()
    os.environ["R0_FAST"] = "1"
    import r0
    r0.setup(args.code)
    if args.code == "today":   # (today's Rust kernels for today's molecules, as the v3 runs' PYTHONPATH gives them)
        sys.path.insert(0, os.path.join(r0.V2, "traces", "gf_new"))
        sys.path.append(os.path.join(r0.SITE, "app", "cognitivechess_v2"))   # (last: only web_chess from the bundle, as r0.build does)
    import chess
    import web_chess
    from multiprocessing.connection import Listener
    if args.code == "site":
        sys.path.insert(0, os.path.join(HERE, "core"))
        import mind_core
        import site_world
        site_world.install(check=False)
    if args.code == "today" and args.app:
        import play_turn   # (the play app's v3l: its module switches now, its world's and mind's at each new mind — play_turn.fresh)
        play_turn.switches()
    v3core = None
    if args.code == "today" and args.world_core and args.core != "v4":   # (the world's readings in Rust for a pure-Python mind)
        sys.path.insert(0, os.path.join(HERE, "core"))
        import world_core
        world_core.install()
    if args.code == "today" and args.core == "v4":   # (as play_solved.py: world_core once, mind_core at each new mind)
        sys.path.insert(0, os.path.join(HERE, "core"))
        import mind_core as v3core
        import world_core
        world_core.install()
    off = {f"world.{k}": bool(int(v)) for k, v in (x.split("=", 1) for x in args.switch)}
    off.update({k: bool(int(v)) for k, v in (x.split("=", 1) for x in args.param)})   # (r0.build: a key without "world." is the mind's)
    log = open(args.log, "a", encoding="utf-8") if args.log else None
    lst = Listener(("127.0.0.1", args.port), authkey=b"v4-match")
    conn = lst.accept()
    g = None
    games_done = 0
    try:
        while True:
            msg = conn.recv()
            if msg[0] == "quit":   # (after the last game too: pruned and saved, so a run can go on from its end — first only
                if g is not None and args.save_prefix:   # between games, and a finished series' last round was never saved)
                    if args.sov_prune:
                        import sov_prune
                        summary_ = sov_prune.after_game(g)
                        if log:
                            log.write(json.dumps(dict(sov_prune=summary_)) + "\n")
                    import save_mind
                    path_ = f"{args.save_prefix}_after{games_done}.pkl"
                    save_mind.save(g, path_)
                    if log:
                        log.write(json.dumps(dict(saved=path_)) + "\n")
                        log.flush()
                conn.send(("ok",))
                break
            if msg[0] == "new" and args.resume:   # (a mind saved after a game, its next game: save_mind.load, then the page's new game)
                import save_mind
                g = r0.build(args.code, int(msg[1]), off, human_white=(args.color == "black"))
                names_ = (["as is", "s16", "s15", "s2", "pawns", "minor pieces"] if args.setting_mols == "six" else
                          [x.strip() for x in (args.setting_mols or "").split("|") if x.strip()])
                save_mind.load(g, args.resume, setting_names=names_, prune=args.sov_prune, territory_assumptions=args.territory_assumptions)
                g.new_game()
                games_done = int(args.resume.rsplit("_after", 1)[1].split(".")[0]) + 1 if "_after" in args.resume else 0
                conn.send(("ok",))
                continue
            if msg[0] == "new":
                g = r0.build(args.code, int(msg[1]), off, human_white=(args.color == "black"))
                if args.code == "site":
                    mind_core.install(g.a)
                elif args.app:
                    app_switches(g)
                if v3core is not None:
                    v3core.install(g.a)
                if args.trusted:
                    g.a.trusted_effects = True
                if args.sov_prune:
                    import sov_prune
                    sov_prune.install(g)
                if args.territory_assumptions:
                    import territory_assumptions
                    territory_assumptions.install(g)
                if args.setting_mols:
                    import setting_mols
                    names_ = (["as is", "s16", "s15", "s2", "pawns", "minor pieces"] if args.setting_mols == "six" else
                              [x.strip() for x in args.setting_mols.split("|") if x.strip()])
                    setting_mols.install(g, names_)
                if args.setting:
                    import settings_at
                    S = json.load(open(os.path.join(HERE, "settings16.json"), encoding="utf-8"))
                    settings_at.apply(g, next(x for x in S["settings"] if x["name"] == args.setting), S["bid_knobs"], S["sliders"])
                conn.send(("ok",))
                continue
            if msg[0] == "force":   # (multi_server.py) this move as its own push, after the other side's last: it watches what
                if msg[1]:          # follows as after any push of its own, and its predictions about it hold or break
                    g.human(msg[1])
                w = g.w
                b = chess.Board(w.board.to_fen())
                inv = next((i for i in w.invitations() if str(i[0]).endswith(" " + msg[2])), None)
                if inv is None:
                    conn.send(("error", f"{msg[2]} not on offer"))
                    continue
                if g.a.__dict__.get("committed"):   # (its own commitment let go, as when another does the unexpected)
                    g.a.commit_dissolved()
                for _ in range(web_chess.MAX_SLICES + 5):
                    w.actor = web_chess.NAME[g.me]
                    choice, _ = g.a.tick(force=inv)
                    web_chess.read_mate_passed(g.a, choice)
                    web_chess.give(g.a, w)
                    if chess.Board(w.board.to_fen()).board_fen() != b.board_fen():
                        break
                g.slices = 0
                made = chess.Board(w.board.to_fen()).board_fen() != b.board_fen()
                if log:
                    log.write(json.dumps(dict(fen=b.fen(), uci=msg[2], forced=True)) + "\n")
                    log.flush()
                conn.send(("ok",) if made else ("error", "the forced move was never made"))
                continue
            if msg[0] == "evidence_after":   # (multi_server.py) the other side's last move seen, then how well backed its evidence
                if msg[1]:                   # about the moves on offer is (evidence())
                    g.human(msg[1])
                conn.send(("over", g.end_text()) if g.over() else ("evidence", evidence(g)))
                continue
            if msg[0] == "again":   # the next game, the same mind: the page's new game (web_chess.Game.new_game). First the move
                if msg[1]:          # that ended the last one, if it was the other side's: the mind sees how its game ended
                    g.human(msg[1])
                if args.sov_prune:   # (the game's decisions rated, the unhelpful relations dropped, before the next game)
                    import sov_prune
                    summary_ = sov_prune.after_game(g)
                    if log:
                        log.write(json.dumps(dict(sov_prune=summary_)) + "\n")
                        log.flush()
                if args.save_prefix:   # (the mind after its game, pruned, saved: a run can go on from here — save_mind.py)
                    import save_mind
                    path_ = f"{args.save_prefix}_after{games_done}.pkl"
                    save_mind.save(g, path_)
                    if log:
                        log.write(json.dumps(dict(saved=path_)) + "\n")
                        log.flush()
                games_done += 1
                fen0 = chess.Board().board_fen()
                g.new_game()
                first = None
                if chess.Board(g.w.board.to_fen()).board_fen() != fen0:   # (it moved in the slice that set its world back: White's first)
                    first = g.last
                if log:
                    log.write(json.dumps(dict(again=True, first=first)) + "\n")
                    log.flush()
                conn.send(("ok", first))
                continue
            if msg[0] == "move":
                if msg[1]:
                    g.human(msg[1])
                if g.over():
                    conn.send(("over", g.end_text()))
                    continue
                b = chess.Board(g.w.board.to_fen())
                for _ in range(web_chess.MAX_SLICES + 5):
                    g.think()
                    if g.over() or chess.Board(g.w.board.to_fen()).board_fen() != b.board_fen():
                        break
                b1 = chess.Board(g.w.board.to_fen())
                uci = next((m.uci() for m in b.legal_moves if (lambda c: (c.push(m), c.board_fen() == b1.board_fen())[1])(b.copy())), None)
                if log:
                    log.write(json.dumps(dict(fen=b.fen(), uci=uci, setting=(g.a.__dict__.get("setting_state") or {}).get("now"))) + "\n")
                    log.flush()
                conn.send(("move", uci) if uci else ("over", g.end_text() if g.over() else "no move"))
    except BaseException:   # (written out before the exit below, which would otherwise drop it unwritten: a player died silently)
        import traceback
        traceback.print_exc()
        sys.stderr.flush()
        sys.stdout.flush()
        raise
    finally:
        conn.close()
        lst.close()
        sw = sys.modules.get("site_world")
        if sw is not None and sw.PREFETCH.get("pool") is not None:
            q = sw.PREFETCH["pool"]
            while not q.empty():
                try:
                    q.get_nowait().quit()
                except Exception:
                    pass
        js = sys.modules.get("js")
        if js is not None and getattr(js, "_eng", None) is not None:
            js._eng.quit()
        os._exit(0)


if __name__ == "__main__":
    main()
