"""POC v2 test: assumed safety, challenged by temperament (Params.open_mindedness; 2026-11-20). The 30 positions of
evidence/assume_positions.json (the mind's own games: its move lost material by two-ply SEE, and a move coming out at least even
existed). Arms:
- off: no challenge.
- om1: open_mindedness 1, a fresh mind at each position.
- om1_ask: the same, the tool asked, its answer not acted on (the control).
- om1_life: open_mindedness 1, ONE mind carried through the 30 positions in turn (its record of which kinds of "safe" break builds up):
  the dynamic part, whether it challenges less where its reading holds and keeps challenging where it doesn't.
Fresh minds as chessduel.new_mind (accepting_patient, every decided switch) plus held_losses_by_state and starved_experiments_go.
Measured per position: the chosen move's two-ply net, saved (>= 0), challenges made, assumptions broken.
Run: set PYTHONHASHSEED=0; python -u -X utf8 poc_safety.py --arm om1 --seed 0"""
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
ap.add_argument("--arm", choices=("off", "om1", "om1_ask", "om1_life"), required=True)
ap.add_argument("--seed", type=int, default=0)
args = ap.parse_args()
positions = json.load(open("evidence/assume_positions.json"))
out = open(f"evidence/poc_safety_{args.arm}_s{args.seed}.jsonl", "w", encoding="utf-8")


def fresh():
    a, w = new_mind(WHITE, PROFILES["accepting_patient"], seed=args.seed, half_moves=300)
    for k in ("held_losses_by_state", "starved_experiments_go"):
        setattr(a.mind.p, k, True)
    if args.arm != "off":
        a.mind.p.open_mindedness = 1.0
    a.assume_no_act = args.arm == "om1_ask"
    return a


a = fresh()
for k, p in enumerate(positions):
    if args.arm != "om1_life" and k > 0:
        del a
        gc.collect()
        a = fresh()
    n0 = len(a.__dict__.get("safety_log", []))
    w = seat_at(a, p["fen"], args.seed)
    uci, route, slices = choose(a, w)
    net = net_after(chess.Board(p["fen"]), chess.Move.from_uci(uci)) if uci else None
    log = a.__dict__.get("safety_log", [])[n0:]
    row = dict(k=k, arm=args.arm, seed=args.seed, chosen=uci, net=net, saved=net is not None and net >= 0, route=route,
               challenges=len(log), broken=sum(1 for x in log if x[4]), record={kk: list(v) for kk, v in a.__dict__.get("assumed_record", {}).items()})
    out.write(json.dumps(row) + "\n")
    out.flush()
    print(json.dumps(row), flush=True)
