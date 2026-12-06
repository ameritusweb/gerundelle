"""Trace: why an experiment's or a commitment's step went ahead through a loss the mind predicted (ta_vs_plain/series5, game 5's
3...Ke7, mated next move). The saved Black mind after game 4 (minds/black_after3.pkl) is loaded as the series' server loaded it (the
core, the module), the page's new game, then White's moves given and Black's decisions replayed; SovAgent.yields and the stakes it
reads are logged at every call, with the felt values (mind.anti_defense) and the experiment or commitment in flight.
  python -X utf8 -u trace_yield.py --load ta_vs_plain/series5/minds/black_after3.pkl --white b1c3 d2d4 d1d4"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import play_core  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--load", required=True)
    ap.add_argument("--white", nargs="+", required=True)
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()
    mc = play_core.setup()
    import chess
    import match_server
    import r0
    import save_mind
    import territory_assumptions
    import web_chess
    g = r0.build("today", args.seed, {}, human_white=True)
    match_server.app_switches(g)
    save_mind.load(g, args.load)
    mc.install(g.a)
    terr = g.a.mind.territory
    terr.__dict__["serve"] = lambda: (None if terr.__dict__.get("_core_served") is None else dict(terr.__dict__["_core_served"]))
    g.a.trusted_effects = True
    territory_assumptions.install(g, depth=12)

    def serve_hook(base):
        terr.__dict__["_core_served"] = base
        return terr.serve()
    terr.__dict__["serve_hook"] = serve_hook
    g.new_game()
    a = g.a
    print("loaded; games", len(g.w.games), "| yield_by_felt", a.mind.p.yield_by_felt, "| experimentation", a.mind.p.experimentation,
          "| conflict_mitigation", a.mind.p.conflict_mitigation)
    log = []
    o_yields = a.yields

    def yields(step, invs, margin=None):
        st = a.stakes(invs)
        felt = a.mind.__dict__.get("anti_defense")
        out = o_yields(step, invs, margin)
        log.append(dict(t=a.mind.t, step=step, margin=margin, out=out, stakes_n=len(st or {}), felt_n=len(felt or {}),
                        felt_none=felt is None, step_stake=(st or {}).get(step), step_felt=(felt or {}).get(step),
                        best_stake=max(st.values()) if st else None, best_felt=max(felt.values()) if felt else None,
                        running=a.__dict__.get("running"), queue=list(a.__dict__.get("queue") or [])[:3],
                        committed=bool(a.__dict__.get("committed"))))
        return out
    a.yields = yields
    for k, mv in enumerate(args.white):
        g.human(mv)
        b0 = chess.Board(g.w.board.to_fen())
        n_log = len(log)
        n_e = len(g.explanations)
        for s in range(web_chess.MAX_SLICES):
            g.think()
            if g.over() or chess.Board(g.w.board.to_fen()).board_fen() != b0.board_fen():
                break
        print(f"\n== decision {k + 1} after {mv}: Black played {g.last} in {s + 1} slices")
        if len(g.explanations) > n_e:
            print("   " + g.explanations[-1].split("\n")[0][:160])
        for e in log[n_log:]:
            print("   yields?", e)
        felt = a.mind.__dict__.get("anti_defense")
        print("   felt values now (anti_defense):", None if felt is None else f"{len(felt)} entries, min {min(felt.values()):.2f}, max {max(felt.values()):.2f}" if felt else "{}")
        parts = a.__dict__.get("_defense_parts") or {}
        if g.last:
            cid = next((c for c in parts if c.endswith(" " + g.last)), None)
            if cid:
                pt = parts[cid]
                print(f"   the move's felt parts: loses {pt.get('loses', 0):.2f} regains {pt.get('regains', 0):.2f} | lost: "
                      + ", ".join(f"{e_}:{v:.1f}" for e_, v in sorted(pt.get("lost", {}).items(), key=lambda x: -x[1])[:5]))
        if g.over():
            print("   game over:", g.end_text())
            break
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
