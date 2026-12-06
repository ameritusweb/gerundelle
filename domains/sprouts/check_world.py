"""Step W's checks of world.py against shared/WORLD_CONTRACT.md, with no mind: a seat driven by random pushes from its own invitations
against a RandomPlayer (PLAN.md sec. 7). Every reading a doing; Principle 0 at every push; only legal pushes offered; every
push_predictions effect of the push made lands at its slice and nothing of its kinds lands unpredicted; effects_after equals the
landing; lived_rel gives every landing fact the form the prediction told; plan_stuck agrees with the legal moves; others on the
opponent's slices only; the game's bookkeeping; the engine's invariants every slice.

    python -X utf8 check_world.py [--moves 2000] [--n 3]"""
import argparse
import random

from game import LIVES
from world import PLAN, RandomPlayer, Seat

import re
DOINGS = {"budding", "branching", "clinging", "spent", "open", "sealed", "sheltering", "drawing", "joining", "holding", "resting", "playing",
          "won", "lost", "none", "stoppable", "unstoppable"}
SUM_DOING = re.compile(r"^(holding|surviving|opening)\d+$")


def brute_plan(pos, me):
    if not pos.moves():
        return "none"
    if pos.player != me:
        return "unstoppable" if any(not pos.after(m).moves() for m in pos.moves()) else "none"
    flags = [any(not pos.after(m).after(r).moves() for r in pos.after(m).moves()) for m in pos.moves()]
    return "none" if not any(flags) else ("unstoppable" if all(flags) else "stoppable")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--moves", type=int, default=2000)
    ap.add_argument("--n", type=int, default=3)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    rng = random.Random(args.seed)
    w = Seat(n=args.n, seed=args.seed, me=0, opponent=RandomPlayer(args.seed))
    made, predicted_effects, slices, hidden = 0, 0, 0, 0
    kinds = ("spot_", "region_", "line_", "game", PLAN)
    while made < args.moves:
        assert all(st.replace("-bridging", "") in DOINGS or SUM_DOING.match(st) for st in w.shown.values()), set(w.shown.values()) - DOINGS
        w.pos.check()
        invs = w.invitations()
        if invs:
            alike = w.alike()
            assert len(invs) == len(set(invs)) == len(alike) and sum(len(v) for v in alike.values()) == len(w.pos.moves()), "every legal move behind one offer"
            hidden += sum(len(v) - 1 for v in alike.values())
            assert all(i[1] == "hand" and i[2] == "holding" for i in invs)
            assert w.shown["hand"] == "holding" and w.shown["game"] == "playing"
            assert w.plan(w.pos, None) == brute_plan(w.pos, 0), "plan_stuck on the mind's turn"
            inv = rng.choice(invs)
            rid = w.offered()[inv].rid
            preds = [(e, n, rel) for e, n, _, rel, chain in w.push_predictions() if chain[0] == f"{inv[0]}_push:{inv[1]}_{inv[2]}"]
            # (a push predicts only the potential effects among its landing's changes: the game, the plan; most pushes predict nothing)
            after = w.effects_after(inv)
            before = dict(w.shown)
            diffs = w.act(inv)
            # Principle 0: the region alone changes in the push's slice
            assert diffs == [f"region_{rid}: open -> drawing"], diffs
            assert not w.others
            land = w.act(None)
            facts = {f"{o}_{st}" for o, st in w.shown.items() if before.get(o) != st}
            assert facts == set(after), (facts ^ set(after))
            pe = {e for e, n, rel in preds}
            assert all(n == 2 for _, n, _ in preds)
            landed_kinds = {f for f in facts if f.startswith(("game", PLAN)) or (w.settled_gains and f.startswith("region_") and not f.endswith("_drawing"))}
            assert pe <= facts, ("predicted, did not land", pe - facts)
            assert landed_kinds <= pe, ("landed unpredicted", landed_kinds - pe)
            assert not w.others
            rels = {rel for _, _, rel in preds}
            for f in landed_kinds:
                r = w.lived_rel(f, inv)
                assert r in rels, (f, r, rels)
            assert w.plan(w.pos, w.over) == brute_plan(w.pos, 0), "plan_stuck after the landing"
            predicted_effects += len(pe)
            made += 1
        else:
            before = dict(w.shown)
            w.act(None)
            changed = {o for o in set(before) | set(w.shown) if before.get(o) != w.shown.get(o)}
            if changed and w.shown["game"] == "playing" and before.get("game") == "playing":
                assert w.others == changed, "the opponent's slices are another's"
                if any(st == "drawing" for st in w.shown.values()):
                    assert len(changed) == 1, ("Principle 0 on the opponent's push", changed)
            if w.over is not None and before.get("game") == "playing":
                assert w.shown["game"] in ("won", "lost")
                assert w.plan(w.pos, w.over) == "none"
        slices += 1
    g = w.games
    assert all(2 * args.n <= x["moves"] <= LIVES * args.n - 1 for x in g)
    assert all(x["starter"] == k % 2 for k, x in enumerate(g)), "starters alternate"
    mine = sum(1 for x in g if x["mine"])
    print(f"n={args.n}: {made} pushes made over {slices} slices, {len(g)} games (random vs random: the seat's side won {mine}), "
          f"{predicted_effects} predicted effects all landed at their slice, nothing unpredicted; Principle 0 held at every push; "
          f"plan_stuck agreed with the legal moves at every check; others on the opponent's slices only; regions kept {len(w.kept)}; "
          f"legal moves hidden behind an alike offer: {hidden} over the {made} positions pushed in")


if __name__ == "__main__":
    main()
