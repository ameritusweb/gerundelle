"""POC test of Params.challenge_assumptions (2026-11-20). 30 positions from the mind's own games (evidence/assume_positions.json: its move
lost material by two-ply SEE, and a move coming out at least even existed). A fresh mind (chessduel.new_mind: accepting_patient, every
decided switch) is seated at each (experience_vs_fresh.seat_at) and given slices until it moves; arms on / off / ask (the control: the tool asked, its answer not acted on); seeds 0-2; with the switches decided since
the 19th (held_losses_by_state, starved_experiments_go).
Measured per position: the chosen move's net over two plies (assume.net_after) and whether it is >= 0 (saved); whether an assumption was
detected and broken, and the kinds of resource written as why.
Run: set PYTHONHASHSEED=0; python -u -X utf8 poc_assume.py --arm on --seed 0"""
import argparse
import gc
import json
import sys

import chess

sys.path.insert(0, ".")
from assume import net_after  # noqa: E402
from chessduel import WHITE, new_mind  # noqa: E402
from experience_vs_fresh import choose, seat_at  # noqa: E402
from league import PROFILES  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--arm", choices=("on", "off", "ask"), required=True)
ap.add_argument("--seed", type=int, default=0)
args = ap.parse_args()
positions = json.load(open("evidence/assume_positions.json"))
out = open(f"evidence/poc_assume_{args.arm}_s{args.seed}.jsonl", "w", encoding="utf-8")
for k, p in enumerate(positions):
    a, w = new_mind(WHITE, PROFILES["accepting_patient"], seed=args.seed, half_moves=300)
    a.mind.p.challenge_assumptions = args.arm in ("on", "ask")
    a.assume_no_act = args.arm == "ask"   # the control: the tool asked, its answer not acted on (the user's review, 2026-11-20)
    for k in ("held_losses_by_state", "starved_experiments_go"):   # the switches the user decided on since the 19th (the review:
        setattr(a.mind.p, k, True)                                  #  measure on the current mind, not a version behind)
    w = seat_at(a, p["fen"], args.seed)
    uci, route, slices = choose(a, w)
    net = net_after(chess.Board(p["fen"]), chess.Move.from_uci(uci)) if uci else None
    log = a.__dict__.get("assumption_log", [])
    row = dict(k=k, arm=args.arm, seed=args.seed, chosen=uci, net=net, saved=net is not None and net >= 0, route=route, slices=slices,
               played_in_game=p["played"], tool_save=p["save"], detected=len(log), broken=sum(1 for x in log if x[6]),
               kinds=sorted({kk for x in log for kk in x[4]}), refuting=[x[2] for x in log if x[6]][:2])
    out.write(json.dumps(row) + "\n")
    out.flush()
    print(json.dumps(row), flush=True)
    del a, w
    gc.collect()
