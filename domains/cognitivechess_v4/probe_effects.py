"""Probe: the world's reading of one move in a position reached by a move list (cognitivechess_v4, 2026-12-03). A fresh plain mind on the
core plays the position out: the other side's moves as a human's, its own as forced pushes (match_server's "force"), so the world's
shown state is the one a game reaches. Then, for --probe (a UCI move of the mind's), the world's effects_after, the mind's felt parts for
it (defense_now), and the bearing the world shows for the moved piece; --compare does the same for another move.
  python -X utf8 -u probe_effects.py --moves "b1c3 c7c6 g1f3 b8a6 f3g5 d8a5 d2d4 a5b4 d1d3 h7h6 g5h7 b4b6 c3a4 b6b4 d3f5 b4b5 a4c5 d7d6 f5e4" --probe b4c2 --compare c8d7"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import play_core  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--moves", required=True)
    ap.add_argument("--probe", required=True)
    ap.add_argument("--compare", default=None)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--play", default=None, help="the other side's reply: the probe move is made (forced), then this reply, then the watch's "
                                                 "slices, each slice's diffs that mention --filter printed")
    ap.add_argument("--filter", default="")
    args = ap.parse_args()
    mc = play_core.setup()
    import chess
    import web_chess
    from sov_agent import inv_id
    g = play_core.new(mc, args.seed, human_white=True, assumptions=False)
    a, w = g.a, g.w
    for u in args.moves.split():
        b = chess.Board(w.board.to_fen())
        if b.turn == chess.WHITE:
            g.human(u)
            continue
        inv = next((i for i in w.invitations() if str(i[0]).endswith(" " + u)), None)
        if inv is None:
            print("not on offer:", u, "| legal:", sorted(m.uci() for m in b.legal_moves))
            return
        if a.__dict__.get("committed"):
            a.commit_dissolved()
        for _ in range(web_chess.MAX_SLICES + 5):
            w.actor = web_chess.NAME[g.me]
            choice, _ = a.tick(force=inv)
            web_chess.read_mate_passed(a, choice)
            web_chess.give(a, w)
            if chess.Board(w.board.to_fen()).board_fen() != b.board_fen():
                break
        g.slices = 0
    b = chess.Board(w.board.to_fen())
    print("position:", b.fen())
    print(b)
    invs = {inv_id(i): i for i in w.invitations()}
    print("on offer:", len(invs), sorted(str(i[0]) for i in invs.values())[:8])
    for u in [args.probe] + ([args.compare] if args.compare else []):
        c = next((k for k in invs if str(invs[k][0]).endswith(" " + u) or u in str(invs[k][0])), None)
        if c is None:
            print("not on offer:", u)
            continue
        inv = invs[c]
        print(f"\n=== {u} ({c})")
        effs = sorted(str(e) for e in w.effects_after(inv))
        print("effects_after:", len(effs))
        for e in effs:
            print("   ", e)
    a.defense_now(invs)
    parts = a.__dict__.get("_defense_parts") or {}
    breaks = a.__dict__.get("assumption_breaks") or {}
    offer = a.__dict__.get("_adopt_offer") or {}
    for u in [args.probe] + ([args.compare] if args.compare else []):
        c = next((k for k in parts if u in k), None)
        if c:
            pt = parts[c]
            print(f"\nfelt parts of {u}: loses {pt.get('loses', 0):.2f} regains {pt.get('regains', 0):.2f} tool {pt.get('tool', 0):.2f}"
                  f" | assumption_breaks {breaks.get(c)} | adopted offer {offer.get(c)}")
            print("   lost:", {k: round(v, 2) for k, v in sorted(pt.get("lost", {}).items(), key=lambda x: -x[1])})
            print("   back:", {k: round(v, 2) for k, v in sorted(pt.get("back", {}).items(), key=lambda x: -x[1])[:12]})
    print("\nadopted patterns:", {k: v for k, v in (a.__dict__.get("adopted") or {}).items()})
    mover = w.ids_at(chess.Move.from_uci(args.probe).from_square)
    print("\nshown now for the mover:", {k: v for k, v in dict(w.shown).items() if k.startswith(mover + "_") and ("bearing" in k or "developed" in k)})
    import plans as plans_
    mv = chess.Move.from_uci(args.probe)
    me = bool(w.me)
    base = plans_.turned(w.board, me)
    after = plans_._after(base, mv)
    land = mv.to_square
    memo = w._plan_memo
    print(f"after {args.probe}: the moved piece's bearing where it lands (effective_bearing):", w.effective_bearing(after, land, me))
    print("   their press on it:", plans_.press(after, not me, memo).get(land), "| its own cover:", plans_.press(after, me, memo).get(land),
          "| they are in check:", after.is_in_check(not me) if hasattr(after, "is_in_check") else "?")
    if args.play:
        flt = [x for x in args.filter.split("|") if x]
        o_watch = a.watch

        def watch(diffs, rec):
            inv_, _, k_, effects_ = a.watching
            hits = [d for d in diffs if any(f in d for f in flt)] if flt else list(diffs)
            print(f"   watch k={k_} t={a.mind.t}: {len(diffs)} diffs; matching: {hits[:12]}")
            o_watch(diffs, rec)
            if a.watching is None:
                print("   watch ended; effects recorded:", sorted(e for e in effects_ if any(f in e for f in flt)) if flt else len(effects_))
                shown_ = {k_: v_ for k_, v_ in dict(w.shown).items() if any(f in k_ for f in flt)}
                print("   shown now (filtered):", shown_)
        a.watch = watch
        inv = invs[next(k for k in invs if args.probe in str(invs[k][0]))]
        b = chess.Board(w.board.to_fen())
        print(f"\n--- making {args.probe} (forced), then {args.play}")
        for _ in range(web_chess.MAX_SLICES + 5):
            w.actor = web_chess.NAME[g.me]
            choice, _ = a.tick(force=inv)
            web_chess.read_mate_passed(a, choice)
            web_chess.give(a, w)
            if chess.Board(w.board.to_fen()).board_fen() != b.board_fen():
                break
        print("   shown after the move (filtered):", {k_: v_ for k_, v_ in dict(w.shown).items() if any(f in k_ for f in flt)})
        g.human(args.play)
        print("   shown after the reply (filtered):", {k_: v_ for k_, v_ in dict(w.shown).items() if any(f in k_ for f in flt)})
        for _ in range(8):
            if a.watching is None:
                break
            g.think()
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
