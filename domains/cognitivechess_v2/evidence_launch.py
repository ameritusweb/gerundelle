"""Launch evidence runs (evidence_vs_random.py), each its own process with its own log (evidence/<arm>_s<seed>.log, appended). A run
whose jsonl already has all its games is skipped; a partial run resumes from its latest checkpoint (--resume).
Memory (2026-11-19): a chess mind passes 3 GB by its 5th game, so at most --workers runs at once (12 fits in 95 GB); --after waits until
no run of the named arm is still going (the first launcher's runs).
Run: python -u -X utf8 evidence_launch.py --arms mind_nepo,abl_attest,abl_retract,abl_differentiate,abl_meta --workers 12 --after mind"""
import argparse
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))


def games_done(arm, seed):
    p = f"{HERE}/evidence/{arm}_s{seed}.jsonl"
    if not os.path.exists(p):
        return 0
    with open(p, encoding="utf-8") as f:
        return sum(1 for line in f if line.strip())


import threading

SLOT = threading.Lock()
CAP = [12]   # (--cap: evidence runs on the machine at once, counting the other launcher's; memory, 2026-11-19)


def live(arm, seed):
    """Whether a run of this arm and seed is going now (started by another launcher): never start a second copy of it (2026-11-19)."""
    out = subprocess.run(["powershell", "-NoProfile", "-Command",
                          "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | ForEach-Object { $_.CommandLine }"],
                         capture_output=True, text=True).stdout
    return any(f"--arm {arm} --seed {seed} " in line + " " and "--ckpt-dir" not in line for line in out.splitlines())


def run(arm, seed, games):
    while live(arm, seed):   # (a run another launcher started: wait for it, then resume it if it stopped short)
        time.sleep(120)
    if games_done(arm, seed) >= games:
        return arm, seed, "already done"
    env = dict(os.environ, PYTHONHASHSEED="0")
    with SLOT:   # a slot frees when any evidence run ends (first: --after waited for every run of an arm, slots idle)
        while running_all() >= CAP[0]:
            time.sleep(60)
        log = open(f"{HERE}/evidence/{arm}_s{seed}.log", "a", encoding="utf-8")
        proc = subprocess.Popen([sys.executable, "-u", "-X", "utf8", "evidence_vs_random.py", "--arm", arm, "--seed", str(seed),
                                 "--games", str(games), "--resume"], cwd=HERE, env=env, stdout=log, stderr=subprocess.STDOUT)
        time.sleep(20)   # (so the next count sees this one)
    rc = proc.wait()
    log.close()
    return arm, seed, rc


def running_all():
    out = subprocess.run(["powershell", "-NoProfile", "-Command",
                          "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | ForEach-Object { $_.CommandLine }"],
                         capture_output=True, text=True).stdout
    return sum(1 for line in out.splitlines() if "evidence_vs_random.py" in line)


def run_old(arm, seed, games):
    env = dict(os.environ, PYTHONHASHSEED="0")
    with open(f"{HERE}/evidence/{arm}_s{seed}.log", "a", encoding="utf-8") as log:
        r = subprocess.run([sys.executable, "-u", "-X", "utf8", "evidence_vs_random.py", "--arm", arm, "--seed", str(seed),
                            "--games", str(games), "--resume"], cwd=HERE, env=env, stdout=log, stderr=subprocess.STDOUT)
    return arm, seed, r.returncode


def running(arm):
    out = subprocess.run(["powershell", "-NoProfile", "-Command",
                          "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | ForEach-Object { $_.CommandLine }"],
                         capture_output=True, text=True).stdout
    return sum(1 for line in out.splitlines() if f"--arm {arm} " in line)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", default="random,mind,mind_nepo")
    ap.add_argument("--seeds", type=int, default=12)
    ap.add_argument("--games", type=int, default=10)
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--after", default=None, help="wait until no run of this arm is going")
    ap.add_argument("--cap", type=int, default=12, help="evidence runs on the machine at once, all launchers counted")
    args = ap.parse_args()
    CAP[0] = args.cap
    if args.after:
        while running(args.after):
            print(f"{time.strftime('%H:%M')} waiting: {running(args.after)} {args.after} runs going", flush=True)
            time.sleep(300)
    jobs = [(arm, s) for arm in args.arms.split(",") for s in range(args.seeds)]
    with ThreadPoolExecutor(args.workers) as ex:
        for arm, seed, rc in ex.map(lambda j: run(j[0], j[1], args.games), jobs):
            print(f"{time.strftime('%H:%M')} {arm} s{seed}: {rc}", flush=True)
    print(json.dumps({"finished": True}), flush=True)


if __name__ == "__main__":
    main()
