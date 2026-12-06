"""Leg 4, interpretability: faithfulness under intervention (the user, 2026-11-19: "how do you even measure the difference??"; queued as
the centerpiece; "do 1, 2, then 3", 2026-11-20). Are the causes the mind's explanation cites the real causes of its move?

From a --trace run (evidence/trace: a checkpoint after every game; deterministic): positions of game n (every 4th White move), the mind
as it stood after game n-1 seated at each (experience_vs_fresh.seat_at), three times from the same checkpoint:
- base: it chooses; the move's cited effects are those the forces predicted for it (push_predicted: what why.py says it is "predicted
  to" do), each on a region the mind weighs (SovAgent.region_weigher, the felt gains and losses in defense_now).
- cited: the same, with the cited region of largest weight weighing 0 (the one cause removed; nothing else changed).
- control: the same, with an uncited region weighing 0 instead: one that some other move on offer was predicted to change, not the
  chosen one, its weight the closest to the cited region's.
Faithful: removing the cited cause changes the move far more often than removing an uncited one of similar weight. Decisions are kept
by route (the tournament's own pick, `winner`, is where the felt weights decide; commitments and experiments reported apart).
-> evidence/faithfulness_s<seed>.jsonl. Run (PYTHONHASHSEED=0): python -u -X utf8 faithfulness.py --seed 0 [--games 6,7,8,9,10]"""
import argparse
import gc
import json
import sys

import chess

sys.path.insert(0, ".")
import rung4p  # noqa: E402
from experience_vs_fresh import choose, seat_at  # noqa: E402


def decide(ckpt, fen, seed, zero=None):
    """Seat the checkpoint's mind at fen and let it choose; zero: a region weighing 0. -> (uci, route, cited, effects by move, weigh)"""
    a, w, _, _ = rung4p.load_run(ckpt)
    w = seat_at(a, fen, seed)
    if zero is not None:
        real = a.region_weigher

        def weigher():
            base = real()
            return lambda r: 0 if r == zero else base(r)
        a.region_weigher = weigher
    uci, route, slices = choose(a, w)
    weigh = a.region_weigher()
    by_move = {}
    for eff, n, rel, pid, cc in a.__dict__.get("push_predicted", []) or []:
        by_move.setdefault(cc, set()).add(a.owner_of(eff))
    chosen_id = next((cc for cc in by_move if " " in cc and cc.split(" ", 1)[1].startswith(uci or "~")), None)
    cited = sorted(((weigh(r), r) for r in by_move.get(chosen_id, ()) if weigh(r)), reverse=True)
    out = (uci, route, cited, {k: sorted(v) for k, v in by_move.items()}, chosen_id, {r: weigh(r) for v in by_move.values() for r in v})
    del a, w
    gc.collect()
    return out


ap = argparse.ArgumentParser()
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--games", default="6,7,8,9,10")
ap.add_argument("--dir", default="evidence/trace")
args = ap.parse_args()
games = {json.loads(l)["game"]: json.loads(l) for l in open(f"{args.dir}/mind_s{args.seed}.jsonl") if l.strip()}
out = open(f"evidence/faithfulness_s{args.seed}.jsonl", "w", encoding="utf-8")
for n in [int(x) for x in args.games.split(",")]:
    ckpt = f"{args.dir}/mind_s{args.seed}_g{n - 1}.pkl"
    b = chess.Board()
    fens = []
    for u in games[n]["moves"]:
        if b.turn == chess.WHITE:
            fens.append(b.fen())
        b.push(chess.Move.from_uci(u))
    for i, fen in enumerate(fens):
        if i == 0 or i % 4:
            continue
        uci, route, cited, by_move, chosen_id, weights = decide(ckpt, fen, args.seed)
        row = dict(seed=args.seed, game=n, white_move=i + 1, fen=fen, chosen=uci, route=route, cited=cited[:3])
        if cited and uci:
            top_w, top_r = cited[0]
            others = {r for k, v in by_move.items() if k != chosen_id for r in v} - set(by_move.get(chosen_id, ()))
            controls = sorted(((abs(weights.get(r, 0) - top_w), r) for r in others if weights.get(r, 0)))
            c_uci, c_route, *_ = decide(ckpt, fen, args.seed, zero=top_r)
            row.update(cited_region=top_r, cited_weight=top_w, cited_choice=c_uci, cited_flip=c_uci != uci)
            if controls:
                ctl_r = controls[0][1]
                k_uci, k_route, *_ = decide(ckpt, fen, args.seed, zero=ctl_r)
                row.update(control_region=ctl_r, control_weight=weights.get(ctl_r), control_choice=k_uci, control_flip=k_uci != uci)
        out.write(json.dumps(row) + "\n")
        out.flush()
        print(json.dumps({k: row.get(k) for k in ("game", "white_move", "chosen", "route", "cited_region", "cited_flip", "control_region",
                                                    "control_flip")}), flush=True)
