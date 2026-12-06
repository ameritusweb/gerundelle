"""Launch the arms of a rung in parallel, each into a fresh folder (PLAN.md sec. 9; blockbreaker's E launch, as a script so the command
line holds no backslashes). Every run gets PYTHONHASHSEED=0 and its own stdout file beside its folder.
Run: python -X utf8 launch_arms.py runs/s1 --seeds 0 1 2 3 4 --slices 400 --arm base --arm "seq:--chain 3"
Each --arm is "<name>" or "<name>:<extra run.py arguments>"."""
import argparse
import os
import subprocess
import sys

ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("--seeds", nargs="+", type=int, default=[0, 1, 2, 3, 4])
ap.add_argument("--slices", type=int, default=400)
ap.add_argument("--arm", action="append", default=[])
args = ap.parse_args()
os.makedirs(args.out, exist_ok=True)
env = dict(os.environ, PYTHONHASHSEED="0")
here = os.path.dirname(os.path.abspath(__file__))
procs = []
for arm in args.arm:
    name, _, extra = arm.partition(":")
    for seed in args.seeds:
        folder = os.path.join(args.out, f"{name}_s{seed}")
        cmd = [sys.executable, "-u", "-X", "utf8", os.path.join(here, "run.py"), "--seed", str(seed), "--slices", str(args.slices),
               "--out", folder] + extra.split()
        log = open(folder + ".txt", "w", encoding="utf-8")
        procs.append((folder, subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, env=env, cwd=here)))
        print("launched", folder, " ".join(cmd[5:]), flush=True)
for folder, p in procs:
    p.wait()
    print("done", folder, "exit", p.returncode, flush=True)
