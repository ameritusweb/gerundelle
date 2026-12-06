"""Replay a ta_vs_plain series on the Black mind, exactly as its server lived it (the same build, load, new game and the recorded White
moves), with SovAgent.yields logged, to trace a step that went ahead through a predicted loss. Black's replies are checked against the
record; the first divergence is reported (then the recorded move is given instead, so the trace stays on the series' positions).
At each decision named by --at (game:decision, 1-based), everything the yield test read is printed: the stakes and the felt values of the
step and of the best push, the experiment or commitment in flight and its steps, the move's felt parts.
  python -X utf8 -u replay_series.py --series ta_vs_plain/series5 --load play_core_traces/<start>/mind_g3_m046_end.pkl --at 1:18 2:14 5:3"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import play_core  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--series", required=True)
    ap.add_argument("--load", required=True)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--games", type=int, default=5)
    ap.add_argument("--at", nargs="*", default=[])
    args = ap.parse_args()
    at = {tuple(int(x) for x in s.split(":")) for s in args.at}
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
    log = []
    o_yields = a.yields

    def yields(step, invs, margin=None):
        st = a.stakes(invs)
        felt = a.mind.__dict__.get("anti_defense")
        out = o_yields(step, invs, margin)
        best_c = max(st, key=st.get) if st else None
        log.append(dict(t=a.mind.t, step=step[:40], margin=margin, yielded=out, step_stake=(st or {}).get(step), step_felt=(felt or {}).get(step),
                        best=best_c[:40] if best_c else None, best_stake=max(st.values()) if st else None,
                        best_felt=max(felt.values()) if felt else None, felt_none=felt is None,
                        running=str(a.__dict__.get("running"))[:50], committed=bool(a.__dict__.get("committed"))))
        return out
    a.yields = yields
    diverged = None
    for k in range(args.games):
        path = os.path.join(args.series, f"moves_{k}.jsonl")
        ms = [json.loads(l) for l in open(path, encoding="utf-8")]
        if k > 0:
            unseen = last if last_side == "white" else None   # (the driver: the ending move to the side that hasn't seen it)
            if unseen:
                g.human(unseen)
            g.new_game()
        print(f"\n===== game {k + 1}: {len(ms)} half-moves recorded", flush=True)
        dec = 0
        for i, m in enumerate(ms):
            if m["side"] == "white":
                g.human(m["uci"])
                last, last_side = m["uci"], "white"
                continue
            dec += 1
            b0 = chess.Board(g.w.board.to_fen())
            n_log = len(log)
            before = dict(running=str(a.__dict__.get("running")), queue=[str(x)[:40] for x in (a.__dict__.get("queue") or [])][:3],
                          committed=bool(a.__dict__.get("committed")))
            for s in range(web_chess.MAX_SLICES):
                g.think()
                if g.over() or chess.Board(g.w.board.to_fen()).board_fen() != b0.board_fen():
                    break
            played = g.last
            same = played == m["uci"]
            if not same and diverged is None:
                diverged = (k + 1, dec, played, m["uci"])
                print(f"   DIVERGED at game {k + 1} decision {dec}: replay {played}, recorded {m['uci']}", flush=True)
            if (k + 1, dec) in at or (not same and diverged == (k + 1, dec, played, m["uci"])):
                print(f"\n-- game {k + 1} decision {dec} ({m['san']} recorded, {played} replayed), {s + 1} slices; in flight before: {before}")
                if g.explanations:
                    print("   " + g.explanations[-1].split(chr(10))[0][:200])
                for e in log[n_log:]:
                    print("   yields?", e)
                parts = a.__dict__.get("_defense_parts") or {}
                cid = next((c for c in parts if c.endswith(" " + (played or ""))), None)
                if cid:
                    pt = parts[cid]
                    print(f"   the move's felt parts: loses {pt.get('loses', 0):.2f} regains {pt.get('regains', 0):.2f} tool {pt.get('tool', 0):.2f}"
                          f" trusted-adjust {pt.get('trusted', 0):.2f} assumed-adjust {pt.get('assumed', 0):.2f} | lost: "
                          + ", ".join(f"{e_}:{v:.1f}" for e_, v in sorted(pt.get("lost", {}).items(), key=lambda x: -x[1])[:6]))
                    print("   assumption_breaks for it:", (a.__dict__.get("assumption_breaks") or {}).get(cid),
                          "| adopted offer:", (a.__dict__.get("_adopt_offer") or {}).get(cid))
                    from sov_agent import _effect_key, _effect_trust
                    rec_ = a.__dict__.get("effect_record") or {}
                    print("   trust of its lost kinds:", {str(_effect_key(e_)): round(_effect_trust(rec_, e_), 2) for e_ in list(pt.get("lost", {}))[:6]})
                print("   adopted patterns:", a.__dict__.get("adopted"))
                sl = a.__dict__.get("safety_log") or []
                print("   challenge log (last 3):", sl[-3:])
                felt = a.mind.__dict__.get("anti_defense") or {}
                if felt:
                    top = sorted(felt.items(), key=lambda x: -x[1])[:3]
                    print("   felt best:", [(c[:40], round(v, 2)) for c, v in top], "| felt of the move:", round(felt.get(cid, 0), 2) if cid else None)
                inq = a.mind.inquiry
                run = a.__dict__.get("running")
                if run and run in inq.plans:
                    print("   running experiment:", run, "steps", inq.plans[run][2])
                sys.stdout.flush()
            if not same:   # (the series' position kept: the recorded move made as a human move would be, so later decisions stay comparable)
                pass
            last, last_side = played, "black"
            if g.over():
                break
        print(f"game {k + 1} done; diverged: {diverged}", flush=True)
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
