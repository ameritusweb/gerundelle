"""Replay a decision of a mind the play app saved (play_traces/<start>/g<game>_m<half-move>.pkl, saved before its move; 2026-11-23):
the mind loaded as it was, the arm's module switches re-applied (plans.*: module globals, not in the pickle), world switches overridden
from the command line, and its move decided the app's way, with the Why panel's text printed.
Run (PYTHONHASHSEED=0): python -X utf8 replay_play.py <pkl> [--arm lived_v3l] [--set world.traded_now_lost=False ...]"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chess  # noqa: E402

import evidence_vs_random as evr  # noqa: E402
import plans as plans_mod  # noqa: E402
import rung4p  # noqa: E402
import why  # noqa: E402
from chessduel import NAME  # noqa: E402
from plansworld import give, read_mate_passed, news_slice  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pkl")
    ap.add_argument("--arm", default="lived_v3l")
    ap.add_argument("--set", nargs="*", default=[])
    ap.add_argument("--slices", type=int, default=400)
    args = ap.parse_args()
    a, w, _, st = rung4p.load_run(args.pkl)
    for k, v in evr.ABLATIONS[args.arm].items():
        if k.startswith("plans."):
            setattr(plans_mod, k[len("plans."):], v)
    if getattr(w, "traded_now_lost", False):   # (a mind of the play app's v3l / v2: the module switches play_mind turns on, not in the
        for k in ("ENABLE_DECLINE", "ENABLE_DEFENDED", "PROMOTE_TWO", "ENABLE_PROMOTE", "KING_NO_SQUARE",   # pickle; 2026-11-23)
                  *(("FORCE_VALUES",) if getattr(w, "force_names", False) else ())):
            setattr(plans_mod, k, True)
    for s in args.set:
        k, v = s.split("=", 1)
        v = {"True": True, "False": False}.get(v, v)
        if k.startswith("profile."):   # (a territory profile weight, e.g. profile.promotion=3: the profile's weights, 2026-11-24)
            import copy as _copy
            prof = _copy.deepcopy(w.territory_profile or {})
            prof.setdefault("weights", {})[k.split(".", 1)[1]] = float(v)
            w.territory_profile = prof
            continue
        tgt = w if k.startswith("world.") else plans_mod if k.startswith("plans.") else a.mind.p
        setattr(tgt, k.split(".", 1)[1], v)
    w._plan_memo.clear()   # (readings memoized before the switches were set: read again with them; 2026-11-24, KING_NO_SQUARE)
    w.__dict__.pop("_effects_after", None)
    w.shown.update(w.read())   # (the position as the switches read it now: a saved world's shown state was read without them)
    me = w.board.turn
    n0 = w.moved
    if any((w.pend or {}).values()):   # the news of their move shown before it decides (2026-11-23: 27...Qh1+ decided on its first
        w.actor = NAME[w.board.turn]     # slice, the king still shown hanging from the check before, and felt as saved, +104): the
        news_slice(a, w)                  # world's waiting slice, its news in world.diffs for the mind's first perception
                              # (and the register read on it, as after a waiting slice of its own; plansworld.news_slice: through the
                              #  mind's watch when it is watching a push, 2026-11-28)
    for s in range(args.slices):
        a._route = None
        fen0 = w.board.to_fen()
        w.actor = NAME[me]
        choice, _ = a.tick()
        read_mate_passed(a, choice)
        give(a, w)
        if w.moved > n0:
            route = a.__dict__.get("_route")
            e = why.explain(a, w, choice, route, fen0, NAME[me], w.moved, f"replay {os.path.basename(args.pkl)}")
            print(e["text"])
            return
    print("no move in", args.slices, "slices")


if __name__ == "__main__":
    main()
