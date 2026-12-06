"""Step W's checks on the Wateriolo world alone, no mind (PLAN.md; blockbreaker's check_world.py pattern):
0. The tile catalog: 72 shapes, 126 directed tiles, 1004 placed states (tiles.py).
1. Principle 0: in a push's slice only the pushed tile's sides change; the water and every other side land the slice after; nothing
   changes in a slice with no push and no landing pending.
2. Only legal pushes: a flip not on offer (a mirror-symmetric tile) or any push while a landing is pending changes nothing.
3. Every reading is a doing (DOINGS); every diff is "obj: from -> to" with "to" what is shown now, on an object of the world.
4. The forces followed exactly: push_predictions for the push taken; every predicted pipe or grain effect comes at the landing and none
   comes unpredicted; effects_after agrees with the landing; a simulation leaves the world untouched; lived_rel gives the prediction's
   relative form for every predicted effect.
5. Conservation: the pipe sub-cells are the deal's every slice; after a landing what is shown is the forces' truth; in every tile along +
   athwart = its length when wet, 0 when dry; at most one meeting tile a chain, and only in a chain with two mouths; the score never
   above the ceiling.
6. Random pushes over many slices: the score's course, the pushes on offer, the work of pushes and the share of pushes that are the best
   on offer, measured.
Run: python -X utf8 check_world.py [--n 11] [--slices 400] [seed ...]"""
import argparse
import collections
import random

import tiles
from world import WaterWorld, inv_id

DOINGS = {"dry", "filled", "idle", "along", "athwart", "meeting", "bricked", "opening", "joining", "blocked", "holding", "spanning", "gaping", "bridging"}   # (holding: the hand, S2; spanning, gaping, bridging: the hole, sec. 10)
fails = []


def check(cond, what):
    if not cond:
        fails.append(what)
        print("FAIL", what)


def changed(before, after):
    return {o for o in set(before) | set(after) if before.get(o) != after.get(o)}


def readings_ok(w, tag):
    bad = {o: s for o, s in w.shown.items() if s not in DOINGS}
    check(not bad, f"{tag}: readings not doings {list(bad.items())[:3]}")
    for d in w.diffs:
        o, rest = d.split(": ", 1)
        to = rest.split(" -> ")[1]
        check(o in w.objs, f"{tag}: diff on an unknown object {d}")
        check(w.shown.get(o) == to, f"{tag}: diff not what is shown {d}")


def conservation_ok(w, tag):
    if w.hole is not None:
        check(w.interior(w.hole) and w.hole not in w.board and len(w.board) == w.n * w.n - 1, f"{tag}: hole {w.hole} on the edge or a tile in it")
    check(sum(tiles.length(t) for t in w.board.values()) == w.total_cells, f"{tag}: pipe cells changed")
    for rc, t in w.water["tiles"].items():   # (the landed water is the board's as it stood at the landing: while a shift is pending the
        if w.pending and rc not in w.board:    #  shifted tile's old cell is the hole)
            continue
        L = tiles.length(w.board[rc])
        check(abs(t["along"] + t["athwart"] - (L if t["wet"] else 0)) < 1e-9, f"{tag}: tile {rc} water {t}")
    for ch in w.water["chains"]:
        meets = [c for c, _ in ch["tiles"] if 0 < w.water["tiles"][c]["along"] < tiles.length(w.board[c])]
        check(len(meets) <= 1 and (not meets or ch["mouths"] == 2), f"{tag}: meeting tiles {meets} in a chain with {ch['mouths']} mouths")
    check(w.score() <= w.ceiling + 1e-9, f"{tag}: score {w.score()} above the ceiling {w.ceiling}")


def run_seed(seed, n, slices, names=False, chain=1, hole=False, name_level=1):
    rng = random.Random(seed)
    w = WaterWorld(seed=seed, n=n)
    w.CHAIN_DEPTH = chain
    if hole:
        w.use_hole()
    if names:
        w.NAME_LEVEL = name_level
        w.use_names()
    hidden = [sum(len(v) - 1 for v in w.alike().values())]   # (tiles hidden behind an alike offer, measured along the run)
    print(f"seed {seed}: {n} x {n}, {w.total_cells} pipe cells, ceiling {w.ceiling:.1f}, start {w.score():.1f} ({w.wet_cells():.0f} wet), "
          f"{len(w.objs)} objects, {len(w.invitations())} pushes on offer" + (f", {hidden[0]} tiles hidden behind alike offers" if names else ""))
    predicted_ok = predicted_n = unpredicted = best_taken = pushes = 0
    offers, works, gains = [], [], []
    pending_eff, expect_after, before_push, rel_expected = {}, None, None, {}
    for t in range(slices):
        w.renew()
        before = dict(w.shown)
        invs = w.invitations()
        if invs:
            offers.append(len(invs))
            if names:
                hidden.append(sum(len(v) - 1 for v in w.alike().values()))
            # 2. a flip of a mirror-symmetric tile is not offered and changes nothing
            for rc, tile in w.board.items():
                if tiles.flip(tile) == tile:
                    if w.NAMES:   # (a structural name may stand for another tile's flip: the symmetric tile itself must not be behind it)
                        inv_ = (w.push_name("flip", rc), "hand", "holding")
                        check(rc not in w.alike().get(inv_, []), f"seed {seed} t {t}: symmetric flip offered for {rc}")
                        break
                    inv_ = ("flip", w.pipe_name[rc], w.shown[w.pipe_name[rc]])
                    check(inv_ not in invs, f"seed {seed} t {t}: symmetric flip offered {inv_}")
                    sim = w.simulation()
                    WaterWorld.act(sim, inv_)
                    check(not sim.pending and changed(before, sim.shown) == set(), f"seed {seed} t {t}: an illegal flip changed something")
                    break
            inv = rng.choice(invs)
            pushes += 1
            preds = [(e, nn, rel) for e, nn, f, rel, chain_ in w.push_predictions() if chain_ == (inv_id(inv),)]
            snapshot = (dict(w.shown), dict(w.board), w.pending, w.t, w.water)
            ea = w.effects_after(inv)
            works.append(w.work(inv))
            scores = {inv_id(i): w.score_after(i) for i in invs}
            best = max(scores.values())
            check((dict(w.shown), dict(w.board), w.pending, w.t, w.water) == snapshot, f"seed {seed} t {t}: a simulation touched the world")
            if abs(scores[inv_id(inv)] - best) < 1e-9:
                best_taken += 1
            gains.append(scores[inv_id(inv)] - w.score())
            rc = w.offered()[inv][1]   # (the tile pushed, read while the push is on offer)
            allowed = {w.side_name[(rc, s)] for s in tiles.SIDES}   # (its side names, which move with it if it shifts)
            w.act(inv)
            # 1. principle 0: only the pushed tile's sides change in the push's slice
            check(changed(before, w.shown) <= allowed, f"seed {seed} t {t}: push changed {changed(before, w.shown) - allowed}")
            check(w.pending, f"seed {seed} t {t}: no landing pending after a push")
            check(all(nn == 2 for e, nn, rel in preds), f"seed {seed} t {t}: a prediction not due at the landing")
            pending_eff = {e: rel for e, nn, rel in preds}
            predicted_n += len(preds)
            expect_after, before_push, push_inv = ea, before, inv
            # 4. the pending landing is what potential_effects predicts now
            pe = {e for e, nn, f, rel in w.potential_effects()}
            check(pe == set(pending_eff), f"seed {seed} t {t}: potential_effects {sorted(pe - set(pending_eff))[:3]} vs push_predictions "
                                          f"{sorted(set(pending_eff) - pe)[:3]}")
        else:
            # 2. a push while a landing is pending is not offered and changes nothing beyond the landing
            sim = w.simulation()
            some = ("turn", w.pipe_name[(0, 0)], w.shown[w.pipe_name[(0, 0)]])
            WaterWorld.act(sim, some)
            w.act(None)
            check(sim.shown == w.shown, f"seed {seed} t {t}: a push while pending changed something")
            # 5. after the landing what is shown is the forces' truth
            check(w.shown == w.truth(), f"seed {seed} t {t}: shown differs from the truth after the landing")
            # 4. every predicted pipe or grain effect came, none unpredicted; effects_after held; lived_rel agrees
            came_now = {f"{o}_{st}" for o, st in w.shown.items()   # (the ownership effects: a holding gained or lost, as predicted)
                        if before.get(o) != st and o.startswith(("pipe", "grain"))
                        and w.is_held_state(f"{o}_{before.get(o)}") != w.is_held_state(f"{o}_{st}")}
            for e in came_now:
                if e in pending_eff:
                    predicted_ok += 1
                    lr = w.lived_rel(e, push_inv)
                    check(lr == pending_eff[e], f"seed {seed} t {t}: lived_rel {lr} vs predicted {pending_eff[e]} for {e}")
                else:
                    unpredicted += 1
            missing = set(pending_eff) - came_now
            check(not missing, f"seed {seed} t {t}: predicted and not come {sorted(missing)[:3]}")
            shown_now = {f"{o}_{s}" for o, s in w.shown.items()} - {f"{o}_{s}" for o, s in before_push.items()}
            check(shown_now == set(expect_after), f"seed {seed} t {t}: effects_after {sorted(set(expect_after) - shown_now)[:3]} vs "
                                                  f"landed {sorted(shown_now - set(expect_after))[:3]}")
        readings_ok(w, f"seed {seed} t {t}")
        conservation_ok(w, f"seed {seed} t {t}")
    # 1. nothing changes with no push and no landing pending
    while w.pending:
        w.act(None)
    before = dict(w.shown)
    w.act(None)
    check(changed(before, w.shown) == set(), f"seed {seed}: the world changed on its own")
    sc = [s for _, s in w.history]
    if names:
        print(f"  alike offers: tiles hidden min/median/max {min(hidden)}/{sorted(hidden)[len(hidden)//2]}/{max(hidden)} of {len(w.board)}")
    print(f"  {pushes} random pushes: score {sc[0]:.1f} -> {sc[-1]:.1f} (max {max(sc):.1f}; ceiling {w.ceiling:.1f}), predictions "
          f"{predicted_ok}/{predicted_n} came at the landing, unpredicted {unpredicted}; pushes on offer {min(offers)}-{max(offers)}; "
          f"work min/median/max {min(works):.1f}/{sorted(works)[len(works)//2]:.1f}/{max(works):.1f}; best push taken {best_taken}/{pushes}; "
          f"gain of the push taken min/median/max {min(gains):.1f}/{sorted(gains)[len(gains)//2]:.1f}/{max(gains):.1f}")
    check(unpredicted == 0, f"seed {seed}: {unpredicted} unpredicted effects")
    return w


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=11)
    ap.add_argument("--slices", type=int, default=400)
    ap.add_argument("--names", action="store_true", help="structural push names (PLAN.md S2)")
    ap.add_argument("--chain", type=int, default=1, help="CHAIN_DEPTH (PLAN.md S1)")
    ap.add_argument("--hole", action="store_true", help="the hole variant (PLAN.md sec. 10)")
    ap.add_argument("--name-level", type=int, default=1)
    ap.add_argument("seeds", nargs="*", type=int, default=[0, 1, 2])
    args = ap.parse_args()
    # 0. the catalog
    check(len(tiles.SHAPES) == 72 and len(tiles.TILES) == 126 and len(tiles.PLACED) == 1004,
          f"catalog {len(tiles.SHAPES)} shapes, {len(tiles.TILES)} tiles, {len(tiles.PLACED)} placed states")
    for s in args.seeds:
        w = run_seed(s, args.n, args.slices, args.names, args.chain, args.hole, args.name_level)
    print(w.text())
    print("OK" if not fails else f"{len(fails)} failures")
