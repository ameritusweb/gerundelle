"""Assumption metrics (the user, 2026-11-20: "it's something you can measure, via assumption metrics and any correlation with
performance metrics"; "do 1": fix the calibration, then measure). One mind (chessduel.new_mind, accepting_patient, every decided switch,
plus held_losses_by_state and starved_experiments_go) carried through the 30 positions of evidence/assume_positions.json in turn, with
Params.open_mindedness = --om; --frozen: trust never learned (the record not updated). Every assumed-safe move is tested silently by the
tool (shadow_log: the ground truth); the mind acts only on those it challenged.
Per position: the chosen move's two-ply net and saved (>= 0); the shadow rows of that position (kind, trust, challenged, broke).
Run: set PYTHONHASHSEED=0; python -u -X utf8 assume_metrics.py --om 1 --seed 0 [--frozen]"""
import argparse
import json
import sys

import chess

sys.path.insert(0, ".")
from assume import net_after  # noqa: E402
from chessduel import WHITE, new_mind  # noqa: E402
from experience_vs_fresh import choose, seat_at  # noqa: E402
from league import PROFILES  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--om", type=float, required=True)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--frozen", action="store_true")
args = ap.parse_args()
tag = f"om{args.om:g}{'_frozen' if args.frozen else ''}_s{args.seed}"
positions = json.load(open("evidence/assume_positions.json"))
a, w = new_mind(WHITE, PROFILES["accepting_patient"], seed=args.seed, half_moves=300)
for k in ("held_losses_by_state", "starved_experiments_go"):
    setattr(a.mind.p, k, True)
a.mind.p.open_mindedness = args.om
a.trust_frozen = args.frozen
out = open(f"evidence/assume_metrics_{tag}.jsonl", "w", encoding="utf-8")
for k, p in enumerate(positions):
    n0 = len(a.__dict__.get("shadow_log", []))
    w = seat_at(a, p["fen"], args.seed)
    uci, route, slices = choose(a, w)
    net = net_after(chess.Board(p["fen"]), chess.Move.from_uci(uci)) if uci else None
    shadow = [list(x[1:]) for x in a.__dict__.get("shadow_log", [])[n0:]]
    row = dict(k=k, om=args.om, frozen=args.frozen, seed=args.seed, chosen=uci, net=net, saved=net is not None and net >= 0,
               shadow=shadow, record={kk: list(v) for kk, v in a.__dict__.get("assumed_record", {}).items()})
    out.write(json.dumps(row) + "\n")
    out.flush()
    print(json.dumps({x: row[x] for x in ("k", "chosen", "net", "saved")}), len(shadow), flush=True)
