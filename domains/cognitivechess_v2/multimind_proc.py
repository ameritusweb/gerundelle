"""MultiMind with each world in its own process (the user, 2026-11-25: "you need it to do separate processes, right?" — "yes, build it
and start full3"). multimind.py's game, its choice and its log, but where it branches the one mind in one process (branchmind's
journal) and lives the worlds one after another, here the mind is saved once a move and every world loads it in a process of its own,
sets its knobs, lives the decision and its move, and saves the mind that lived it; Stockfish picks among the worlds as before, and the
chosen world's saved mind is the one that carries on (its knobs set back to the mind's own). With shared situations and kind counts a
mind is small enough for a dozen copies at once (2026-11-25: 5.5 GB of records down to about 1 GB).

  PYTHONHASHSEED=0 python -X utf8 multimind_proc.py [--moves 1000] [--net t3d2] [--out traces/multimind_full3]"""
import argparse
import copy
import json
import os
import random
import sys
import time
from multiprocessing import get_context

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chess  # noqa: E402
import chess.engine  # noqa: E402

import multimind as mm  # noqa: E402
import opening_variety as ov  # noqa: E402
import play_turn  # noqa: E402
import rung4p  # noqa: E402
from chessduel import NAME  # noqa: E402


def decide_full(a, w, me, slices=400):
    """multimind.decide, keeping the whole Why text (the user, 2026-11-25: "improve the 'why' output so that it makes it more clear").
    -> (san, uci, Why's first line, Why's whole text) or None."""
    import why
    from plansworld import give, read_mate_passed, news_slice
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
            return b0.san(mv), mv.uci(), e["text"].splitlines()[0], e["text"]
    return None


def world_run(job):
    """(a worker) One world: the mind loaded from the move's save, its setting applied, its decision and move lived, the mind that lived
    it saved. -> (setting name, san, uci, Why's first line, seconds, peak memory in GB) or (name, None, ...)."""
    pkl_in, setting, me, pkl_out, why_out = job
    t0 = time.time()
    play_turn.switches()   # (the plans module's switches: module globals, not in the save)
    a, w, _, st = rung4p.load_run(pkl_in)
    ov.apply(a, w, setting)
    got = decide_full(a, w, me)
    if got is None:
        return setting["name"], None, None, None, time.time() - t0, None
    with open(why_out, "w", encoding="utf-8") as f:   # (each world's whole Why, kept: why/m<move>_<world>.txt)
        f.write(f"world: {setting['name']}" + chr(10) + got[3] + chr(10))
    got = got[:3]
    rung4p.save_run(pkl_out, a, w, None, st)
    try:
        import psutil
        mem = psutil.Process().memory_info().peak_wset / 1e9
    except Exception:
        mem = None
    return (setting["name"], *got, time.time() - t0, mem)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="play_traces/20261124_110058/g2_m002.pkl")
    ap.add_argument("--out", default="traces/multimind_full3")
    ap.add_argument("--moves", type=int, default=1000)
    ap.add_argument("--settings", default=",".join(mm.DEFAULT))
    ap.add_argument("--net", default="t3d2")
    ap.add_argument("--margin", type=float, default=0.05)
    ap.add_argument("--alpha", type=float, default=0.3)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    os.makedirs(os.path.join(args.out, "minds"), exist_ok=True)
    os.makedirs(os.path.join(args.out, "why"), exist_ok=True)
    log = open(os.path.join(args.out, "log.txt"), "a", encoding="utf-8")

    def say(t):
        print(t, flush=True)
        log.write(t + "\n")
        log.flush()

    names = [n.strip() for n in args.settings.split(",") if n.strip()]
    by_name = {s["name"]: s for s in ov.settings()}
    by_name.update({n: dict(name=n, **v) for n, v in mm.EXTRA.items()})
    settings = [by_name[n] for n in names]
    play_turn.switches()
    a, w, _, st = rung4p.load_run(args.start)
    for k, v in play_turn.APP_WORLD.items():
        setattr(w, k, v)
    for k in play_turn.APP_MIND:
        setattr(a.mind.p, k, True)
    if a.mind.meta is not None and not a.mind.meta.__dict__.get("_situations_shared"):   # (once: Params.shared_situations)
        a.mind.meta.share_situations()
        a.mind.meta._situations_shared = True
    und = a.mind.understanding
    if a.mind.p.kind_counts and not und.__dict__.get("_option_records_dropped"):   # (once: Params.kind_counts)
        und.drop_option_records()
        und.last = {und.qk(x) for x in und.last}
    w._plan_memo.clear()
    w.__dict__.pop("_effects_after", None)
    w.shown.update(w.read())
    from plansworld import seat
    me = bool(seat(w)[0])
    base_p = {k: getattr(a.mind.p, k) for k in ov.BID_KNOBS + ("patience",)}
    base_profile = copy.deepcopy(w.territory_profile)
    from engine_side import EngineSide
    from mate_oracle import ENGINE
    lee = EngineSide(w, seed=0, spec=f"lc0t:0.5:{args.net}")
    for _ in range(45):
        lee.rng.random()
    sf = chess.engine.SimpleEngine.popen_uci(ENGINE)
    played = list(st.get("played") or [])
    noise = random.Random(args.seed)
    pool = get_context("spawn").Pool(processes=len(settings))
    say(f"   (choice: the moves within {args.margin} of the best world's eval, picked by Dirichlet({args.alpha}) weights, seed {args.seed}; "
        f"each world in its own process; Leela net {args.net})")
    say(f"== MultiMind (processes) from {args.start} at {time.strftime('%H:%M:%S')}: {len(settings)} worlds per move for {args.moves} moves | "
        f"{' '.join(played)}")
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
        if mind_moves >= args.moves:
            break
        t0 = time.time()
        seen_now = dict(w.shown)
        now_pkl = os.path.join(args.out, "minds", "now.pkl")
        rung4p.save_run(now_pkl, a, w, None, {"played": played})
        t_save = time.time() - t0
        jobs = [(now_pkl, s, me, os.path.join(args.out, "minds", f"world_{i:02}.pkl"),
                 os.path.join(args.out, "why", f"m{b.fullmove_number:03}_{s['name'].replace(' ', '_').replace('+', 'and')}.txt"))
                for i, s in enumerate(settings)]
        results = pool.map(world_run, jobs)
        worlds = []
        for (name, san, uci, head, secs, mem), job in zip(results, jobs):
            if san is None:
                continue
            c = b.copy()
            c.push(chess.Move.from_uci(uci))
            sc = sf.analyse(c, chess.engine.Limit(depth=14))["score"].pov(me)
            worlds.append(dict(setting=name, san=san, uci=uci, eval=sc.score(mate_score=10000) / 100, head=head, pkl=job[3],
                               secs=secs, mem=mem))
        top = max(x["eval"] for x in worlds)
        near = {}
        for x in sorted(worlds, key=lambda x: -x["eval"]):
            if top - x["eval"] <= args.margin + 1e-9:
                near.setdefault(x["uci"], x)
        cand = list(near.values())
        g = [noise.gammavariate(args.alpha, 1.0) for _ in cand]
        tot = sum(g) or 1.0
        weights = [x / tot for x in g]
        best = noise.choices(cand, weights=weights)[0] if len(cand) > 1 else cand[0]
        if len(cand) > 1:
            say("   near-best: " + ", ".join(f"{c_['san']} {c_['eval']:+.2f} (w {w_:.2f})" for c_, w_ in zip(cand, weights)))
        a, w, _, _ = rung4p.load_run(best["pkl"])   # (the chosen world's mind carries on)
        for k, v in base_p.items():
            setattr(a.mind.p, k, v)
        w.territory_profile = copy.deepcopy(base_profile)
        played.append(best["san"])
        mind_moves += 1
        with open(os.path.join(args.out, "situations.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(dict(move=b.fullmove_number, fen=b.fen(), chosen=best["setting"], chosen_san=best["san"],
                                    worlds=[dict(setting=x["setting"], san=x["san"], eval=x["eval"]) for x in worlds],
                                    readings={k: v for k, v in seen_now.items() if v is not None and not isinstance(v, (dict, list))})) + chr(10))
        slowest = max(x["secs"] for x in worlds)
        mems = [x["mem"] for x in worlds if x["mem"]]
        say(f"{b.fullmove_number}... {best['san']} — chosen from the world of '{best['setting']}' (eval {best['eval']:+.2f}) | {time.time() - t0:.0f}s "
            f"(save {t_save:.0f}s, slowest world {slowest:.0f}s" + (f", worlds' peak memory up to {max(mems):.1f} GB" if mems else "") + ")")
        for x in sorted(worlds, key=lambda x: -x["eval"]):
            say(f"      {x['setting']:6} {x['san']:6} {x['eval']:+6.2f}  {x['head'][len(x['san']) + 6:][:110]}")
    fmt = " ".join((f"{i // 2 + 1}. " if i % 2 == 0 else "") + m for i, m in enumerate(played))
    say(f"== moves: {fmt}")
    final = chess.Board(w.board.to_fen())
    sc = sf.analyse(final, chess.engine.Limit(depth=16))["score"].pov(me)
    say(f"== eval at the end (its side): {sc.score(mate_score=10000) / 100:+.2f}")
    pool.close()
    lee.close()
    sf.quit()


if __name__ == "__main__":
    main()
