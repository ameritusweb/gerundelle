"""MultiMind (the user, 2026-11-24: "It would run a group of slices with each of N variety settings. Then stockfish would choose which
chosen move out of them to do"; "IT LIVED IT"; many worlds): at each of the mind's first moves, the one mind branches once per setting
(branchmind: its big records journaled, the rest copied; each branch undone after it), each branch living its own decision and its move
under its setting; Stockfish (depth 14, never shown to the mind) picks the branch whose move leaves the mind best off; that branch is
switched in — the mind that carries on is the one that lived that move — and its knobs set back to the mind's own. After the first
`--moves` moves, the mind plays alone. Leela (small net, temperature 0.5, game 2's generator) plays White.

  PYTHONHASHSEED=0 python -X utf8 multimind.py [--moves 10] [--settings as_is,s2,...] [--out traces/multimind]"""
import argparse
import copy
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chess  # noqa: E402
import chess.engine  # noqa: E402

import branchmind  # noqa: E402
import opening_variety as ov  # noqa: E402
import play_turn  # noqa: E402
import rung4p  # noqa: E402
import why  # noqa: E402
from chessduel import NAME  # noqa: E402
from engine_side import EngineSide  # noqa: E402
from mate_oracle import ENGINE  # noqa: E402
from plansworld import give, read_mate_passed, news_slice  # noqa: E402

EXTRA = {   # (chosen worlds aimed at what the Alekhine game lacked, today's knobs otherwise; the user, 2026-11-24, "yes, restart please")
    "pawns": dict(slider_pawn_structure=3.0, slider_stop_pawn=3.0),
    "no queen errands": dict(slider_stop_queen=0.3),
    "minor pieces": dict(slider_stop_knight=2.0, slider_stop_bishop=2.0),
    "pawns + no queen errands": dict(slider_pawn_structure=3.0, slider_stop_pawn=3.0, slider_stop_queen=0.3),
    "quiet moves": dict(world_potential_flat=True),
    "tension": dict(slider_tension=3.0),
    "quiet + tension": dict(world_potential_flat=True, slider_tension=3.0),   # (both: quiet moves at one activation, tension weighed)   # (relative tension from sharpness, weighed: the user, 2026-11-25, "add a slider for relative tension")   # (every move at one activation: felt territory decides; the user, 2026-11-25,
    #                                                    "we need to increase the variety, such that quiet moves are supported")
    "pieces over squares": dict(slider_square_plans=0.5),   # (its pieces weighed above their square plans: the user, 2026-11-26, "but we're
    #   aiming for variety" — g3 3..., every world let the e4 knight be trapped for square plans at 1.5; 0.5 my choice)
}
DEFAULT = ("as is", "s2", "s15", "s10", "s16", "s17", "s9", "s1") + tuple(EXTRA)   # (today's knobs and the 7 settings that covered the most different
#   openings in opening_variety's search)


def decide(a, w, me, slices=400):
    """The mind's move, as the app decides it. -> (san, uci, Why's first line) or None."""
    n0 = w.moved
    if any((w.pend or {}).values()):
        w.actor = NAME[w.board.turn]
        news_slice(a, w)
    b0 = chess.Board(w.board.to_fen())
    for _ in range(slices):
        a._route = None
        fen0 = w.board.to_fen()
        w.actor = NAME[me]
        choice, _r = a.tick()
        read_mate_passed(a, choice)
        give(a, w)
        if w.moved > n0:
            e = why.explain(a, w, choice, a.__dict__.get("_route"), fen0, NAME[me], w.moved, "multimind")
            b1 = chess.Board(w.board.to_fen())
            mv = next(x for x in b0.legal_moves if (lambda c: (c.push(x), c.board_fen() == b1.board_fen())[1])(b0.copy()))
            return b0.san(mv), mv.uci(), e["text"].splitlines()[0]
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="play_traces/20261124_110058/g2_m002.pkl")
    ap.add_argument("--out", default="traces/multimind")
    ap.add_argument("--moves", type=int, default=10)
    ap.add_argument("--settings", default=",".join(DEFAULT))
    ap.add_argument("--net", default="small")
    ap.add_argument("--margin", type=float, default=0.05)   # (the user, 2026-11-24: "dirichlet noise on the moves that are within 0.05 of each
    ap.add_argument("--alpha", type=float, default=0.3)     #  other according to Stockfish"; alpha: my number, AlphaZero's root noise)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    log = open(os.path.join(args.out, "log.txt"), "a", encoding="utf-8")

    def say(t):
        print(t, flush=True)
        log.write(t + "\n")
        log.flush()

    names = [n.strip() for n in args.settings.split(",") if n.strip()]
    by_name = {s["name"]: s for s in ov.settings()}
    by_name.update({n: dict(name=n, **v) for n, v in EXTRA.items()})
    settings = [by_name[n] for n in names]
    play_turn.switches()
    a, w, _, st = rung4p.load_run(args.start)
    for k, v in play_turn.APP_WORLD.items():
        setattr(w, k, v)
    for k in play_turn.APP_MIND:
        setattr(a.mind.p, k, True)
    if a.mind.meta is not None and not a.mind.meta.__dict__.get("_situations_shared"):   # (once, before any branch: Params.shared_situations)
        a.mind.meta.share_situations()
        a.mind.meta._situations_shared = True
    w._plan_memo.clear()
    w.__dict__.pop("_effects_after", None)
    w.shown.update(w.read())
    from plansworld import seat
    me = bool(seat(w)[0])
    base_p = {k: getattr(a.mind.p, k) for k in ov.BID_KNOBS + ("patience",)}
    base_profile = copy.deepcopy(w.territory_profile)
    br = branchmind.Branch(a, w)
    lee = EngineSide(w, seed=0, spec=f"lc0t:0.5:{args.net}")
    for _ in range(45):
        lee.rng.random()
    sf = chess.engine.SimpleEngine.popen_uci(ENGINE)
    played = list(st.get("played") or [])
    import random
    noise = random.Random(args.seed)
    say(f"   (choice: the moves within {args.margin} of the best world's eval, picked by Dirichlet({args.alpha}) weights, seed {args.seed})")
    say(f"== MultiMind from {args.start} at {time.strftime('%H:%M:%S')}: {len(settings)} worlds per move for {args.moves} moves | {' '.join(played)}")
    mind_moves = 0
    while True:
        b = chess.Board(w.board.to_fen())
        if b.is_game_over() or w.moved >= w.moves:
            say(f"== game over: {b.result(claim_draw=False)}")
            break
        if b.turn != me:
            lee.world = w
            w.actor = NAME[not me]
            offers = w.offers()
            labels = sorted(offers)
            lab = lee.policy_pick(w, offers, labels) or lee.rng.choice(labels)
            mv = chess.Move.from_uci(offers[lab].uci())
            played.append(b.san(mv))
            w.pend[NAME[not me]] = {}
            w.act((w.label(mv), w.ids_at(mv.from_square), "present"))
            w.pend[NAME[not me]] = {}
            w.actor = NAME[me]
            say(f"   {b.fullmove_number}. {played[-1]}")
            if mind_moves >= args.moves:
                break
            continue
        t0 = time.time()
        if mind_moves >= args.moves:
            break
        seen_now = dict(w.shown)   # (the situation as the mind perceives it before it decides: its readings, for the analysis of which
        #   settings do best in which situations; the user, 2026-11-24, "analyze which situations a setting performs best in, and worst in")
        worlds = []
        for s in settings:   # each world: the one mind, branched, living its own decision under its setting
            br.begin(a, w)
            ov.apply(a, w, s)
            got = decide(a, w, me)
            branch, (a, w) = br.end(a, w)
            if got is None:
                continue
            san, uci, head = got
            c = b.copy()
            c.push(chess.Move.from_uci(uci))
            sc = sf.analyse(c, chess.engine.Limit(depth=14))["score"].pov(me)
            ev = sc.score(mate_score=10000) / 100
            worlds.append(dict(setting=s["name"], san=san, uci=uci, eval=ev, head=head, branch=branch))
        top = max(x["eval"] for x in worlds)
        near = {}   # (each distinct move within the margin of the best: its best world)
        for x in sorted(worlds, key=lambda x: -x["eval"]):
            if top - x["eval"] <= args.margin + 1e-9:
                near.setdefault(x["uci"], x)
        cand = list(near.values())
        g = [noise.gammavariate(args.alpha, 1.0) for _ in cand]   # (a Dirichlet sample: gammas, normalised)
        tot = sum(g) or 1.0
        weights = [x / tot for x in g]
        best = noise.choices(cand, weights=weights)[0] if len(cand) > 1 else cand[0]
        if len(cand) > 1:
            say("   near-best: " + ", ".join(f"{c_['san']} {c_['eval']:+.2f} (w {w_:.2f})" for c_, w_ in zip(cand, weights)))
        a, w = br.switch_in(best["branch"])
        for k, v in base_p.items():   # (the mind's own knobs again: a setting is for its world's decision only)
            setattr(a.mind.p, k, v)
        w.territory_profile = copy.deepcopy(base_profile)
        played.append(best["san"])
        mind_moves += 1
        import json
        with open(os.path.join(args.out, "situations.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(dict(move=b.fullmove_number, fen=b.fen(), chosen=best["setting"], chosen_san=best["san"],
                                    worlds=[dict(setting=x["setting"], san=x["san"], eval=x["eval"]) for x in worlds],
                                    readings={k: v for k, v in seen_now.items() if v is not None and not isinstance(v, (dict, list))})) + chr(10))
        say(f"{b.fullmove_number}... {best['san']} — chosen from the world of '{best['setting']}' (eval {best['eval']:+.2f}) | {time.time() - t0:.0f}s")
        for x in sorted(worlds, key=lambda x: -x["eval"]):
            say(f"      {x['setting']:6} {x['san']:6} {x['eval']:+6.2f}  {x['head'][len(x['san']) + 6:][:110]}")
    fmt = " ".join((f"{i // 2 + 1}. " if i % 2 == 0 else "") + m for i, m in enumerate(played))
    say(f"== moves: {fmt}")
    final = chess.Board(w.board.to_fen())
    sc = sf.analyse(final, chess.engine.Limit(depth=16))["score"].pov(me)
    say(f"== eval at the end (its side): {sc.score(mate_score=10000) / 100:+.2f}")
    lee.close()
    sf.quit()


if __name__ == "__main__":
    main()
