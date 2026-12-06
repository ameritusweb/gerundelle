"""Territory assumptions on v4's core, checked against the pure-Python mind in lockstep (cognitivechess_v4, 2026-12-03).

Two minds of the same seed, the play app's build (match_server --code today --app) with territory_assumptions installed: one pure
(check_ta.py's form), one on the core (mind_core.install, the serve stub and serve_hook as territorialchess/harness.py wires them, the
kernel MIND_TICK_DIR names). White scripted (the first legal move in UCI order, r0.py's convention) or --opening; both minds think slice
by slice together. After every slice: the board, the assumption molecules in the pool (sov:territory:*), the ask experiments
(exp:ask:*), the module's counts (cued, won, asked). The first difference is printed with both sides' detail (each assumption
molecule's activation, its pay in served, the register's openness, the last tick's winners); the run goes on to --decisions and
prints both minds' moves and the module's summary. Nothing here changes how either mind decides.
  set PYTHONHASHSEED=0; set MIND_TICK_DIR=E:/.../core/kernel_build_ta; python -X utf8 -u ta_core_check.py --seed 7 --decisions 6"""
import argparse
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ.setdefault("MIND_TICK_DIR", os.path.join(HERE, "core", "kernel_build_ta"))
import play_core  # noqa: E402

PREFIX = "sov:territory:"


def build(mind_core, seed, core_on, depth):
    import match_server
    import r0
    import territory_assumptions
    g = r0.build("today", seed, {}, human_white=True)
    match_server.app_switches(g)
    terr = g.a.mind.territory
    if core_on:   # (territorialchess/harness.py core(): the core, then a stub as the Python serve the module wraps)
        mind_core.install(g.a)
        terr.__dict__["serve"] = lambda: (None if terr.__dict__.get("_core_served") is None else dict(terr.__dict__["_core_served"]))
    g.a.trusted_effects = True
    st = territory_assumptions.install(g, depth=depth)
    if core_on:   # (harness._hook: the core's hook runs the module's chain on the core's own served)
        def serve_hook(base):
            terr.__dict__["_core_served"] = base
            return terr.serve()
        terr.__dict__["serve_hook"] = serve_hook
    o_tick = g.a.tick

    def tick(force=None):
        choice, rec = o_tick(force)
        g.a.__dict__["_last_rec"] = rec
        return choice, rec
    g.a.tick = tick
    return g, st


def state(g, st):
    import chess
    pool = g.a.mind.pool
    ids = sorted(i for i in pool if isinstance(i, str) and (i.startswith(PREFIX) or i.startswith("exp:ask:")))
    return dict(fen=chess.Board(g.w.board.to_fen()).board_fen(), ids=tuple(ids), cued=len(st["cued"]), won=len(st["won"]),
                asked=len(st["asked"]), t=g.a.mind.t)


def detail(name, g, st):
    mind = g.a.mind
    und, terr = mind.understanding, mind.territory
    served = terr.served or {}
    lines = [f"--- {name}: t={mind.t} cued={len(st['cued'])} won={len(st['won'])} asked={len(st['asked'])}"]
    for i in sorted(x for x in mind.pool if isinstance(x, str) and x.startswith(PREFIX)):
        m = mind.pool[i]
        c = i[4:]
        try:
            op = und.needed_openness(c)
        except Exception as x:
            op = f"? {type(x).__name__}"
        lines.append(f"   {i}: act={m.act:.3f} pay={served.get(c, (0.0, ()))[0]:.3f} needs={served.get(c, (0.0, ()))[1]} openness={op}")
    for i in sorted(x for x in mind.pool if isinstance(x, str) and x.startswith("exp:ask:")):
        lines.append(f"   {i}: act={mind.pool[i].act:.3f}")
    rec = g.a.__dict__.get("_last_rec") or {}
    lv = rec.get("levels") or []
    if lv:
        lines.append(f"   top winners: {sorted(str(x) for x in lv[-1].get('winners', []))[:12]}")
    lines.append(f"   last cued: {st['cued'][-3:]}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--decisions", type=int, default=6)
    ap.add_argument("--depth", type=int, default=12)
    ap.add_argument("--opening", default="", help="White's moves in UCI, space-separated; the rest scripted")
    ap.add_argument("--all", action="store_true", help="print every difference, not only the first")
    args = ap.parse_args()
    mind_core = play_core.setup()
    import chess
    import web_chess
    print("kernel:", os.environ["MIND_TICK_DIR"], "| mind_tick:", sys.modules["mind_tick"].__file__)
    pure, st_p = build(mind_core, args.seed, False, args.depth)
    core, st_c = build(mind_core, args.seed, True, args.depth)
    opening = args.opening.split()
    moves = {"pure": [], "core": []}
    parted = None
    t0 = time.time()
    for d in range(args.decisions):
        b = chess.Board(pure.w.board.to_fen())
        if b.is_game_over():
            break
        mv = opening[d] if d < len(opening) else sorted(m.uci() for m in b.legal_moves)[0]
        for g in (pure, core):
            g.human(mv)
        b0 = chess.Board(pure.w.board.to_fen())
        done = {"pure": False, "core": False}
        for s in range(web_chess.MAX_SLICES):
            for name, g in (("pure", pure), ("core", core)):
                if not done[name]:
                    g.think()
                    if g.over() or chess.Board(g.w.board.to_fen()).board_fen() != b0.board_fen():
                        done[name] = True
            sp, sc = state(pure, st_p), state(core, st_c)
            if sp != sc and (parted is None or args.all):
                diff = {k: (sp[k], sc[k]) for k in sp if sp[k] != sc[k]}
                print(f"\n== decision {d + 1}, slice {s + 1}: the minds differ in {sorted(diff)}")
                for k, (x, y) in diff.items():
                    if k == "ids":
                        print(f"   only pure: {sorted(set(x) - set(y))}\n   only core: {sorted(set(y) - set(x))}")
                    else:
                        print(f"   {k}: pure {x} | core {y}")
                print(detail("pure", pure, st_p))
                print(detail("core", core, st_c))
                parted = parted or (d + 1, s + 1)
                sys.stdout.flush()
            if done["pure"] and done["core"]:
                break
        for name, g in (("pure", pure), ("core", core)):
            moves[name].append(g.last)
        print(f"decision {d + 1}: White {mv}; pure {pure.last} ({st_p['asked'] and len(st_p['asked'])} asks, cued {len(st_p['cued'])}), "
              f"core {core.last} ({len(st_c['asked'])} asks, cued {len(st_c['cued'])}); {time.time() - t0:.0f} s", flush=True)
    import territory_assumptions
    print("\nmoves equal:", moves["pure"] == moves["core"], "| first difference:", parted or "none")
    print("pure:", territory_assumptions.summary(st_p))
    print("core:", territory_assumptions.summary(st_c))
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
