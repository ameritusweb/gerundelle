"""Variety in the mind's first ten moves (the user, 2026-11-24: "all I care about is the first ten moves", "so we don't always get the
'knight-tour' opening theory"): the same mind (the play app's game-2 start, every app switch on) plays its first 10 moves against Leela
(small net, temperature 0.5, the same seed for every setting) under each of a set of knob settings — the bid equation's weights, temperament
traits, the territory sliders — applied temporarily to a copy. Each setting's moves and Stockfish's eval after the mind's 10th (depth 14,
never shown to the mind) go to <out>/settings.jsonl. Then `--pick` reports the settings that together give the most different openings
(greedy coverage: each next setting the one adding the most new (half-move, move-so-far) prefixes), with their evals.

  PYTHONHASHSEED=0 python -X utf8 opening_variety.py --part 0/2      (and --part 1/2 alongside)
  python -X utf8 opening_variety.py --pick"""
import argparse
import copy
import json
import math
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chess  # noqa: E402
import chess.engine  # noqa: E402

N_SETTINGS = 30
MIND_MOVES = 10
BID_KNOBS = ("T", "w_pred", "aversion", "w_support", "curiosity", "persistence", "credulity")   # (scaled 1/3x to 3x)
SLIDERS = ("core", "ring", "king_zone", "development", "castling", "pawn_structure",
           "stop_pawn", "stop_knight", "stop_bishop", "stop_rook", "stop_queen", "stop_king")   # (0 to 5)


def settings():
    """Setting 0: the knobs as they are; the rest sampled (seeded, so a run is the same every time)."""
    rng = random.Random(7)
    out = [dict(name="as is")]
    for n in range(1, N_SETTINGS):
        s = dict(name=f"s{n}")
        for k in BID_KNOBS:
            s[k] = math.exp(rng.uniform(math.log(1 / 3), math.log(3)))   # (a multiple of the current value)
        s["patience"] = rng.choice((1, 2, 3, 4, 6, 8))
        for k in SLIDERS[:5]:
            s["slider_" + k] = round(rng.uniform(0, 5), 2)
        out.append(s)
    rng_p = random.Random(11)   # (the pawn structure weight, drawn apart so the other values stay as they were)
    for s in out[1:]:
        s["slider_pawn_structure"] = round(rng_p.uniform(0, 5), 2)
    rng_s = random.Random(13)   # (the stoppers, drawn apart too)
    for s in out[1:]:
        for k in SLIDERS[6:]:
            s["slider_" + k] = round(rng_s.uniform(0, 5), 2)
    return out


def apply(a, w, s):
    p = a.mind.p
    for k in BID_KNOBS:
        if k in s:
            setattr(p, k, getattr(p, k) * s[k])
    if "patience" in s:
        p.patience = s["patience"]
    for k, v in s.items():   # (a world switch for this world: world_<attr>; 2026-11-25, the "quiet moves" world)
        if k.startswith("world_"):
            setattr(w, k[len("world_"):], v)
    if any(k.startswith("slider_") for k in s):
        prof = copy.deepcopy(w.territory_profile or {})
        prof["name"] = f"{prof.get('name', 'profile')} ({s['name']})"   # (readings are memoized per profile name)
        for k in SLIDERS:
            v = s.get("slider_" + k)
            if v is None:
                continue
            if k in ("core", "ring"):
                prof.setdefault("center", {})[k] = v
            else:
                prof.setdefault("weights", {})[k] = v
        for k in ("tension", "tempo", "square_plans"):   # (sliders added since the random settings were drawn: set only by a world that
            v = s.get("slider_" + k)                     #  names them, so the drawn worlds stay as they were; 2026-11-25)
            if v is not None:
                prof.setdefault("weights", {})[k] = v
        w.territory_profile = prof


def play(s, start, leela_draws, sf):
    import play_turn
    import rung4p
    from chessduel import NAME
    from engine_side import EngineSide
    from plansworld import give, read_mate_passed, news_slice
    play_turn.switches()
    a, w, _, st = rung4p.load_run(start)
    for k, v in play_turn.APP_WORLD.items():
        setattr(w, k, v)
    for k in play_turn.APP_MIND:
        setattr(a.mind.p, k, True)
    apply(a, w, s)
    w._plan_memo.clear()
    w.__dict__.pop("_effects_after", None)
    w.shown.update(w.read())
    me = w.board.turn
    played = list(st.get("played") or [])
    lee = EngineSide(w, seed=0, spec="lc0t:0.5:small")
    for _ in range(leela_draws):
        lee.rng.random()
    made, t0 = 0, time.time()
    try:
        while made < MIND_MOVES:
            b = chess.Board(w.board.to_fen())
            if b.is_game_over():
                break
            if b.turn != me:
                lee.world = w
                w.actor = NAME[not me]
                offers = w.offers()
                labels = sorted(offers)
                lab = lee.policy_pick(w, offers, labels) or lee.rng.choice(labels)
                mv = chess.Move.from_uci(offers[lab].uci())
                played.append(b.san(mv))
                them = NAME[not me]
                w.pend[them] = {}
                w.act((w.label(mv), w.ids_at(mv.from_square), "present"))
                w.pend[them] = {}
                w.actor = NAME[me]
                continue
            n0 = w.moved
            if any((w.pend or {}).values()):
                w.actor = NAME[w.board.turn]
                news_slice(a, w)
            for _ in range(400):
                a._route = None
                w.actor = NAME[me]
                choice, _r = a.tick()
                read_mate_passed(a, choice)
                give(a, w)
                if w.moved > n0:
                    break
            if w.moved == n0:
                break
            b1 = chess.Board(w.board.to_fen())
            mv = next(x for x in b.legal_moves if (lambda c: (c.push(x), c.board_fen() == b1.board_fen())[1])(b.copy()))
            played.append(b.san(mv))
            made += 1
    finally:
        lee.close()
    b = chess.Board(w.board.to_fen())
    try:
        sc = sf.analyse(b, chess.engine.Limit(depth=14))["score"].pov(me)
        ev = sc.mate() * 100.0 if sc.is_mate() else sc.score() / 100
    except Exception:
        ev = None
    return dict(setting=s, played=played, mind_moves=made, eval_after=ev, seconds=round(time.time() - t0))


def pick(out):
    rows = [json.loads(l) for l in open(os.path.join(out, "settings.jsonl"), encoding="utf-8")]
    covered, chosen = set(), []
    prefixes = lambda r: {tuple(r["played"][:i]) for i in range(1, len(r["played"]) + 1)}
    left = list(rows)
    while left:
        best = max(left, key=lambda r: (len(prefixes(r) - covered), -abs(min(r["eval_after"] or 0, 0))))
        gain = len(prefixes(best) - covered)
        if gain == 0:
            break
        chosen.append((best, gain))
        covered |= prefixes(best)
        left.remove(best)
    fmt = lambda ms: " ".join((f"{i // 2 + 1}. " if i % 2 == 0 else "") + m for i, m in enumerate(ms))
    print(f"{len(rows)} settings, {len({tuple(r['played']) for r in rows})} different openings")
    for r, gain in chosen:
        s = r["setting"]
        knobs = ", ".join(f"{k} {v:.2f}" if isinstance(v, float) else f"{k} {v}" for k, v in s.items() if k != "name")
        print(f"+{gain:3} new | eval after move 10 (Black): {r['eval_after']} | {s['name']}: {knobs or 'the knobs as they are'}")
        print(f"          {fmt(r['played'])}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="play_traces/20261124_110058/g2_m002.pkl")
    ap.add_argument("--out", default="traces/opening_variety")
    ap.add_argument("--part", default="0/1")
    ap.add_argument("--leela-draws", type=int, default=45)
    ap.add_argument("--pick", action="store_true")
    args = ap.parse_args()
    if args.pick:
        pick(args.out)
        return
    os.makedirs(args.out, exist_ok=True)
    i, k = map(int, args.part.split("/"))
    from mate_oracle import ENGINE
    sf = chess.engine.SimpleEngine.popen_uci(ENGINE)
    for n, s in enumerate(settings()):
        if n % k != i:
            continue
        r = play(s, args.start, args.leela_draws, sf)
        with open(os.path.join(args.out, "settings.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(r) + "\n")
        print(s["name"], r["eval_after"], " ".join(r["played"]), f"({r['seconds']}s)", flush=True)
    sf.quit()


if __name__ == "__main__":
    main()
