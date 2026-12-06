"""Verify (2026-11-23, the user: "why can't you verify that it does that????"): does the mind learn from 9...b5?? (the a5 knight lost to
Qxa5)? A later mind of the same game — after it lived the loss — is put back at the position before b5, as the rewind does
(rewind.restore's split: the position-bound state of the saved mind before b5, everything learned kept from the later one), and decides.
Same app switches as the game (the saved worlds carry the world switches; the module ones re-applied)."""
import copy
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plans as plans_mod  # noqa: E402
import rewind  # noqa: E402
import rung4p  # noqa: E402
from chessduel import NAME  # noqa: E402
from plansworld import give, read_mate_passed  # noqa: E402

D = "play_traces/20261123_164621/"
LESSON_COUNTS = os.environ.get("LESSON_COUNTS") == "1"
for k in ("ENABLE_DECLINE", "ENABLE_DEFENDED", "PROMOTE_TWO", "ENABLE_PROMOTE"):
    setattr(plans_mod, k, True)


def decide_at_b5(later):
    a0, w0, _, _ = rung4p.load_run(D + "g1_m018.pkl")   # the position before b5
    a, w, _, _ = rung4p.load_run(D + later)              # the mind after living more
    memo = {id(a0): a, id(a0.mind): a.mind, id(a0.mind.territory): a.mind.territory}
    w.__dict__.clear()
    w.__dict__.update(copy.deepcopy(w0.__dict__, memo))
    terr = a.mind.territory
    for k in [k for k in terr.__dict__ if k != "mind"]:
        del terr.__dict__[k]
    terr.__dict__.update(copy.deepcopy({k: v for k, v in a0.mind.territory.__dict__.items() if k != "mind"}, memo))
    for k in rewind.AGENT_KEYS:
        if k in a0.__dict__:
            a.__dict__[k] = copy.deepcopy(a0.__dict__[k], memo)
        else:
            a.__dict__.pop(k, None)
    for k in rewind.MIND_KEYS:
        if k in a0.mind.__dict__:
            a.mind.__dict__[k] = copy.deepcopy(a0.mind.__dict__[k], memo)
        else:
            a.mind.__dict__.pop(k, None)
    a.world = w
    a.mind.p.lesson_counts = LESSON_COUNTS
    w.shown.update(w.read())
    w.actor = NAME[False]
    w.act(None)
    give(a, w)
    from sov_agent import inv_id
    a.anti_update({inv_id(i): i for i in w.invitations()})   # (the targets a slice at this position leaves: anti_update runs after each
    #                                                          tournament, so a tournament presses the last slice's lessons)
    a.tick()   # one tournament at the position (the user, 2026-11-23: "you just have to re-run the tournament")
    bids = a.last_rec["levels"][0]["bids"]
    d = a.mind.__dict__.get("anti_defense") or {}
    moves = {k: v for k, v in bids.items() if " " in k and "_push:" in k and not k.startswith(("commit", "ask"))}
    b5 = next(k for k in moves if "b7b5" in k)
    top = sorted(moves, key=lambda k: -moves[k])
    les = [x for x in a.__dict__.get("lived_lessons", []) if "hanging" in str(x["effect"])]
    return (f"b5 bid {moves[b5]:.2f} (felt {d.get(b5, 0):+g}, rank {top.index(b5) + 1}/{len(top)}); top: "
            + ", ".join(f"{k.split(' ')[1][:4]} {moves[k]:.2f} (felt {d.get(k, 0):+g})" for k in top[:3])), len(les)


for later in sys.argv[1:] or ("g1_m018.pkl", "g1_m020.pkl", "g1_m040.pkl", sorted(os.listdir(D))[-1]):
    mv, n = decide_at_b5(later)
    print(f"mind from {later} (hanging lessons lived: {n}): {mv}", flush=True)
