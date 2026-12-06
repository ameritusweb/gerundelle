"""Run a Gerundelle mind in the Wateriolo force world (PLAN.md step M; world.py).

The mind is the newest (shared/newest_mind.py: the chess v4 app's Params, chess-only parts left out), with one addition named in
PLAN.md sec. 5: Params.kind_pushes (civilization_v2's, under the user's kind_counts ruling), because some 200 pushes are on offer every
slice and the raw co-occurrence records grow with the square of the options otherwise. No want is placed: the mind's wants form through
ownership (own_wants), its gains through the world's to-gain regions (world_gain_regions: pipes never filled, grains never along) and its
owned predictions (force_predictions: a pipe filling, a grain running along).

Territory given by the runner (tetris/run.py own_open_rows, ported): each tile's pipe is held while filled, lost when dry again, held
again when filled again; its grain held while the water runs along it. Both by the runner's reading alone (world.read_held).

Ground truth for the record (never shown to the mind): the exact score, the ceiling (1.2 x the pipe cells dealt), and at every push the
score each push on offer would have reached (instrument I.c: was the push taken the best on offer?).

Arms: --arm mind; --arm random (a seeded random push at every offer: the baseline); --arm noterritory (Params.territory False: tetris's
evidence arm); --arm greedy (the best push on offer by the exact score, ties by the seed: a bar, not a mind).

Run: PYTHONHASHSEED=0 python -u -X utf8 run.py [--seed 0] [--slices 600] [--n 11] [--arm mind] [--out DIR]"""
import argparse
import collections
import json
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hashseed  # noqa: E402,F401  (zodiac's: relaunches with PYTHONHASHSEED=0 unless set)
sys.path.insert(0, __import__("paths").GERUNDELLE)
sys.path.insert(0, __import__("paths").domain('warpchess'))
sys.path.insert(0, __import__("paths").domain('shared'))
from newest_mind import CHESS_ONLY, newest_params, source  # noqa: E402
from sov_agent import SovAgent  # noqa: E402
from potential import ForceMind  # noqa: E402

from world import WaterWorld, inv_id  # noqa: E402

EXTRA = dict(kind_pushes=True)   # PLAN.md sec. 5


def build(seed, n=11, on=(), chain=1, names=False, hole=False, name_level=1):
    """The newest mind on a fresh world; `on` names test switches for an arm of their own (never folded into EXTRA without the user);
    `chain` is the world's CHAIN_DEPTH (PLAN.md step S1: 3 for the sequences arm); `names` turns structural push names on (S2)."""
    w = WaterWorld(seed=seed, n=n)
    w.CHAIN_DEPTH = chain
    if hole:
        w.use_hole()   # (PLAN.md sec. 10: the hole variant)
    if names:
        w.NAME_LEVEL = name_level   # (PLAN.md S2b: the names' grain)
        w.use_names()
    extra = dict(EXTRA, **{k: True for k in on})
    a = SovAgent(w, ForceMind(newest_params(extra=extra, drop=CHESS_ONLY)))
    return a, w


def own_water(agent, world):
    """The water is the mind's territory (the user): each pipe held while filled, lost when dry, held again when filled again (tetris's
    open rows); each grain held while the water runs along it. Regions never yet had are the world's to gain (world.regions_to_gain).
    The to-gain set is read here first, as SovAgent.perceive reads it (sov_agent.py, Params.world_gain_regions): found 2026-12-05
    (trace_loss.py, runs/m0_s0 slice 29) that a pipe filled at the landing was tracked held while the register's to-gain set was last
    tick's, so Territory.update read it as nobody's for a slice, and the forces' prediction of its drying was owned as a gain."""
    terr = agent.mind.territory
    if agent.mind.p.world_gain_regions:
        terr.to_gain = set(world.regions_to_gain())
    for rc in world.board:
        p, g = world.pipe_name[rc], world.grain_name[rc]
        agent.track_region(p, world.shown[p] == "filled")
        agent.track_region(g, world.shown[g] == "along")


def give(agent, world):
    own_water(agent, world)


def best_on_offer(world, invs):
    """Ground truth: the score after each push on offer (never shown to the mind)."""
    return {inv_id(i): world.score_after(i) for i in invs}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--slices", type=int, default=600)
    ap.add_argument("--n", type=int, default=11)
    ap.add_argument("--arm", choices=("mind", "random", "noterritory", "greedy"), default="mind")
    ap.add_argument("--out", default=None, help="a fresh folder for the record (record.json)")
    ap.add_argument("--no-bar", action="store_true", help="skip the best-on-offer instrument (it costs a simulation per push on offer)")
    ap.add_argument("--on", nargs="*", default=(), help="Params switches turned on for this arm only (a test arm, e.g. affords_evidence)")
    ap.add_argument("--chain", type=int, default=1, help="pushes a predicted sequence on one tile may take (PLAN.md S1: 3)")
    ap.add_argument("--names", action="store_true", help="structural push names, the hand as the object (PLAN.md S2)")
    ap.add_argument("--name-level", type=int, default=1, help="the structural names' grain (PLAN.md S2b: 0 the ports alone)")
    ap.add_argument("--hole", action="store_true", help="the hole variant: the centre empty, tiles shift into it, water crosses it (PLAN.md sec. 10)")
    args = ap.parse_args()
    if args.out:
        os.makedirs(args.out, exist_ok=False)
    rng = random.Random(f"push:{args.seed}")
    if args.arm in ("random", "greedy"):
        w = WaterWorld(seed=args.seed, n=args.n)
        a = None
    else:
        a, w = build(args.seed, args.n, args.on, args.chain, args.names, args.hole, args.name_level)
        if args.arm == "noterritory":
            a.mind.p.territory = False
    if a is None and args.hole:
        w.use_hole()
    if a is None and args.names:
        w.NAME_LEVEL = args.name_level
        w.use_names()
    print(f"hash seed {hashseed.SEED}; arm {args.arm}{' on ' + ' '.join(args.on) if args.on else ''}; chain {args.chain}; names {args.names}; hole {args.hole}; "
          f"mind: {source() if a else 'none'}", flush=True)
    print(f"wateriolo seed {args.seed}: {w.n} x {w.n}, {w.total_cells} pipe cells, ceiling {w.ceiling:.1f}, start {w.score():.1f} "
          f"({w.wet_cells():.0f} wet), {len(w.objs)} objects perceived, {len(w.invitations())} pushes on offer", flush=True)
    record, t0, best_taken, pushes, bar_time = [], time.time(), 0, 0, 0.0
    for t in range(args.slices):
        invs = w.invitations()
        bar = None
        if invs and not args.no_bar:
            tb = time.time()
            bar = best_on_offer(w, invs)
            bar_time += time.time() - tb
        if a is not None:
            give(a, w)
            a.mind.potentials = w.potentials()
            before = len(w.log)
            a.tick()
            push = w.log[-1][1] if len(w.log) > before and w.log[-1][2] else None
        else:
            w.renew()
            if invs and args.arm == "greedy":
                top = max(bar.values()) if bar else None
                choice = rng.choice([i for i in invs if abs(bar[inv_id(i)] - top) < 1e-9]) if bar else rng.choice(invs)
            else:
                choice = rng.choice(invs) if invs else None
            w.act(choice)
            push = inv_id(choice) if choice else None
        if push is not None:
            pushes += 1
            if bar is not None and abs(bar[push] - max(bar.values())) < 1e-9:
                best_taken += 1
        record.append([t, round(w.score(), 2), w.wet_cells(), push, a.goal if a else None, len(a.mind.pool) if a else None,
                       round(bar[push], 2) if (bar and push) else None, round(max(bar.values()), 2) if bar else None])
        if (t + 1) % 50 == 0:
            extra = f", goal {a.goal}, stack {len(a.stack)}, pool {len(a.mind.pool)}, rows {len(a.mind.territory.rows)}" if a else ""
            print(f"    slice {t + 1} ({time.time() - t0:.0f} s, bar {bar_time:.0f} s): score {w.score():.1f} / {w.ceiling:.1f} "
                  f"({w.wet_cells():.0f} wet), pushes {pushes}, best taken {best_taken}{extra}", flush=True)
    summary = dict(seed=args.seed, arm=args.arm, n=args.n, slices=args.slices, seconds=round(time.time() - t0),
                   ceiling=w.ceiling, start=w.history[0][1], final=w.score(), best=max(s for _, s in w.history),
                   wet=w.wet_cells(), pushes=pushes, best_taken=best_taken,
                   push_kinds=sorted(collections.Counter(p.split("_push")[0] for _, p, ok in w.log if ok).items()))
    if a is not None:
        terr = a.mind.territory
        summary.update(wants_set=collections.Counter(g for _, g, k in a.sub_log if k == "set").most_common(10),
                       wants_met=collections.Counter(g for _, g, k in a.sub_log if k == "met").most_common(6),
                       held=sum(1 for row in terr.rows.values() if row.get("holder") == "mine"),
                       lost=sum(1 for row in terr.rows.values() if row.get("holder") == "lost"),
                       predictions=collections.Counter(o for _, _, o, _ in a.__dict__.get("prediction_answers", [])),
                       commits=collections.Counter(k for _, _, k, *_ in a.__dict__.get("commit_log", [])),
                       pool=len(a.mind.pool), relations=sum(len(v) for v in a.mind.understanding.rel.values()))
    print("summary:", json.dumps(summary, default=str), flush=True)
    print(w.text())
    if args.out:
        extra = dict(commit_log=list(a.__dict__.get("commit_log", [])), sub_log=list(a.sub_log),
                     prediction_answers=list(a.__dict__.get("prediction_answers", []))) if a is not None else {}
        json.dump(dict(summary, record=record, history=w.history, log=w.log, **extra), open(os.path.join(args.out, "record.json"), "w"),
                  default=str, separators=(",", ":"))


if __name__ == "__main__":
    main()
