"""Overnight (2026-11-20): resume the three traced fix_heldloss runs (paused for memory) whenever the machine has a chess-run slot under
the cap (all evidence_vs_random runs counted, as evidence_launch.py counts them), one at a time, each from its latest checkpoint.
Note: a resumed run does not replay its interrupted game identically (resuming isn't exact), and the explanations (why.jsonl) of that
game's first part stay in the file: analysis keeps a game's explanations from its last start only.
Run: python -u -X utf8 resume_fix_trace.py"""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
D = f"{HERE}/evidence/trace_heldloss"
CAP = 9


def lines():
    return subprocess.run(["powershell", "-NoProfile", "-Command",
                           "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | ForEach-Object { $_.CommandLine }"],
                          capture_output=True, text=True).stdout.splitlines()


def done(seed):
    p = f"{D}/fix_heldloss_s{seed}.jsonl"
    return os.path.exists(p) and sum(1 for l in open(p, encoding="utf-8") if l.strip()) >= 10


procs = {}
while not all(done(s) for s in range(3)):
    ls = lines()
    running = sum(1 for l in ls if "evidence_vs_random.py" in l)
    for s in range(3):
        live = any(f"--arm fix_heldloss --seed {s} " in l + " " for l in ls)
        if done(s) or live or running >= CAP:
            continue
        env = dict(os.environ, PYTHONHASHSEED="0")
        log = open(f"{D}/fix_heldloss_s{s}.log", "a", encoding="utf-8")
        procs[s] = subprocess.Popen([sys.executable, "-u", "-X", "utf8", "evidence_vs_random.py", "--arm", "fix_heldloss", "--seed", str(s),
                                     "--games", "10", "--out", f"{D}/fix_heldloss_s{s}.jsonl", "--ckpt-dir", D, "--trace", "--resume"],
                                    cwd=HERE, env=env, stdout=log, stderr=subprocess.STDOUT)
        print(f"{time.strftime('%H:%M')} resumed fix_heldloss s{s} (chess runs {running + 1})", flush=True)
        running += 1
        time.sleep(30)
    time.sleep(300)
for p in procs.values():
    p.wait()
print("all three traced fix runs done", flush=True)
