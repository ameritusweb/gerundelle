"""The judge: a Gerundelle mind living the tournament world (judge_world.py) — learning orderings of the group's moves, its territory the pairs
it orders as Stockfish does, then ordering on its own with the pairs unread (the user, 2026-11-26: "a separate Gerundelle 'mind'"; "pairs; only
while it learns").

The mind is cognitive chess v2's, as zodiac builds it (zodiac/run.py SWITCHES: rung4p.build and chessduel.configure's set, the switches the
user decided since), less zodiac's walking switches (side_forces, unknown_slots, force_support, force_walks, plan_discovery, stack_pushes:
the user's for walking, zodiac/PLAN.md), with chess v2's app switches since (play_turn.APP_MIND). Left out, chess-only (as zodiac leaves them):
the chess tool, dreams, coverage, territory profiles, the Player class; the agent is SovAgent. No want is given: its wants are its own,
from the register's slots. The loop is zodiac's: the world gives (the pairs' territory), the potentials, a tick.
  PYTHONHASHSEED=0 python -X utf8 judge_run.py [--passes 3] [--dirs traces/judge2]
Reported per pass, and in a last pass with the pairs unread: the first ordering's (the group's consensus) and the judge's final ordering's
pairs agreeing with Stockfish, and its top-1 (the move it puts first within 0.3 of the best candidate's eval)."""
import argparse
import os
import sys

sys.path.insert(0, __import__("paths").GERUNDELLE)
sys.path.insert(0, __import__("paths").domain('warpchess'))
sys.path.insert(0, __import__("paths").domain('zodiac'))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run as zodiac_run  # noqa: E402  (zodiac's assembly of chess v2's mind)
from molecules import Params  # noqa: E402
from potential import ForceMind  # noqa: E402
from sov_agent import SovAgent  # noqa: E402

import judge_world as jw  # noqa: E402
import play_turn  # noqa: E402

WALKING = ("side_forces", "unknown_slots", "force_support", "force_walks", "plan_discovery", "stack_pushes")
SWITCHES = {k: v for k, v in zodiac_run.SWITCHES.items() if k not in WALKING}
SWITCHES.update({k: True for k in play_turn.APP_MIND})
SWITCHES.update(unknown_slots=True, force_support=True, challenge_assumptions=True, told_effects=True)   # (the user, 2026-11-26, "build all three": unread pairs
#   are unknowns, wanted agreeing, their wants supported by the tournament force on them; the settled order challenged while it learns;
#   told_effects: a told effect the world doesn't bring is refuted — the contradiction of what a broken assumption told, "as it's designed")


def build(dirs, learning, passes, seed=0):
    w = jw.Judging(dirs, learning=learning, seed=seed, passes=passes)
    a = SovAgent(w, ForceMind(Params(**SWITCHES)))
    return a, w


def score(ep, order):
    """(pairs agreeing with Stockfish, of all pairs; top-1 good: the first move within 0.3 of the best candidate's eval)"""
    sf = ep["stockfish"]
    n = len(order)
    agree = sum(1 for i in range(n) for j in range(i + 1, n) if sf[order[i]] >= sf[order[j]] - jw.TIE)
    return agree, n * (n - 1) // 2, max(sf.values()) - sf[order[0]] <= 0.3 + 1e-9


def live(a, w, cap):
    import time
    loaded, t0, seen = {}, time.time(), 0
    while not w.done() and w.t < cap:
        if w.ep is not None:
            loaded.setdefault(len(w.episodes), w.ep)
        jw.give(a, w)
        a.mind.potentials = w.potentials()
        from sov_agent import inv_id
        jw.challenge_now(a, w, {inv_id(i): i for i in w.invitations()})
        a.tick()
        if len(w.episodes) > seen:   # (a line an episode: its pairs agreeing, consensus -> judge; its top-1)
            seen = len(w.episodes)
            e, ep = w.episodes[-1], loaded[seen - 1]
            fa, n, ft = score(ep, e["first"])
            ja, _, jt = score(ep, e["order"])
            print(f"   {seen:3} {e['name']}: {e['swaps']} swaps in {e['slices']} slices; pairs {fa}->{ja} of {n}; top-1 {int(ft)}->{int(jt)} "
                  f"({time.time() - t0:.0f}s)", flush=True)
    return loaded


def report(label, w, eps):
    tot = dict(fa=0, ja=0, n=0, ft=0, jt=0, swaps=0)
    for k, e in enumerate(w.episodes):
        ep = eps[k]
        fa, n, ft = score(ep, e["first"])
        ja, _, jt = score(ep, e["order"])
        tot["fa"] += fa; tot["ja"] += ja; tot["n"] += n; tot["ft"] += ft; tot["jt"] += jt; tot["swaps"] += e["swaps"]
    m = len(w.episodes)
    print(f"{label}: {m} episodes, {tot['swaps']} swaps; pairs agreeing: consensus {tot['fa']}/{tot['n']} ({tot['fa'] / max(1, tot['n']):.0%}), "
          f"judge {tot['ja']}/{tot['n']} ({tot['ja'] / max(1, tot['n']):.0%}); top-1: consensus {tot['ft']}/{m}, judge {tot['jt']}/{m}", flush=True)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--passes", type=int, default=3)
    ap.add_argument("--dirs", default="traces/judge2")
    args = ap.parse_args()
    dirs = sorted(os.path.join(args.dirs, d) for d in os.listdir(args.dirs) if os.path.exists(os.path.join(args.dirs, d, "sf.json")))
    print(f"{len(dirs)} recorded decisions; the mind: {len(SWITCHES)} switches (zodiac's chess v2 set less walking, plus APP_MIND)", flush=True)
    a, w = build(dirs, True, args.passes)
    eps = live(a, w, cap=100000)
    per = len(dirs)
    for p in range(args.passes):
        sub = jw.Judging.__new__(jw.Judging)
        sub.episodes = w.episodes[p * per:(p + 1) * per]
        report(f"learning pass {p + 1}", sub, [eps[k] for k in range(p * per, (p + 1) * per)])
    # ordering on its own: the same mind, the pairs unread
    w2 = jw.Judging(dirs, learning=False)
    a.world = w2
    eps2 = live(a, w2, cap=100000)
    report("on its own (pairs unread)", w2, eps2)


if __name__ == "__main__":
    main()
