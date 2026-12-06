"""Calibrate a Stockfish Black (engine_side.py; the user, 2026-11-21: "start the calibration now"): the plain mind (arm mind) plays a few
games at each strength, one run at a time (one process beside the evidence queue; started as -c so the launcher's count of
evidence_vs_random.py processes doesn't include it), and the summary gives the mind's wins, draws and losses per strength. The aim is
the strength where the mind wins about half, for the improvement test (mind against improve2 there).
Run (PYTHONHASHSEED=0): python -u -X utf8 opp_calibrate.py [--levels sf:3:1:1,...] [--seeds 0,1] [--games 3]"""
import argparse
import glob
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ap = argparse.ArgumentParser()
ap.add_argument("--levels", default="sf:3:1:1,sf:3:1:0.5,sf:3:1:0.25,sf:3:6:1")
ap.add_argument("--seeds", default="0,1")
ap.add_argument("--games", type=int, default=3)
ap.add_argument("--summary", action="store_true", help="only print the summary of what has been played")
args = ap.parse_args()
RUN = "import sys, evidence_vs_random as e; sys.argv = ['evidence_vs_random'] + sys.argv[1:]; e.main()"


def summary():
    for level in args.levels.split(","):
        d = f"{HERE}/evidence/opp/{level.replace(':', '_')}"
        rows = [json.loads(x) for p in sorted(glob.glob(f"{d}/mind_s*.jsonl")) for x in open(p, encoding="utf-8") if x.strip()]
        if not rows:
            continue
        w = sum(r["result"].startswith("1-0") for r in rows)
        l_ = sum(r["result"].startswith("0-1") for r in rows)
        print(f"{level:14s} games {len(rows):2d}: mind wins {w}, draws {len(rows) - w - l_}, losses {l_}; "
              f"balance mean {sum(r['balance'] for r in rows) / len(rows):+.1f}; half-moves mean "
              f"{sum(r['half_moves'] for r in rows) / len(rows):.0f}; results {[r['result'][:3] for r in rows]}", flush=True)


if not args.summary:
    env = dict(os.environ, PYTHONHASHSEED="0")
    for level in args.levels.split(","):
        d = f"{HERE}/evidence/opp/{level.replace(':', '_')}"
        os.makedirs(d, exist_ok=True)
        for seed in args.seeds.split(","):
            with open(f"{d}/mind_s{seed}.log", "a", encoding="utf-8") as log:
                r = subprocess.run([sys.executable, "-u", "-X", "utf8", "-c", RUN, "--arm", "mind", "--seed", seed,
                                    "--games", str(args.games), "--opponent", level, "--resume"],
                                   cwd=HERE, env=env, stdout=log, stderr=subprocess.STDOUT)
            print(f"{level} s{seed}: exit {r.returncode}", flush=True)
        summary()
summary()
