"""Reproducible runs (the user, 2026-11-21, "Fix the hash seed"): the mind iterates sets of strings (e.g. Meta.after's closed | reopened |
filled), whose order follows Python's per-process hash seed, so two runs of one seed went different ways (det_check.py: hash seeds 0
and 1 differ from slice 154; one hash seed, the memory layout shifted, no difference). Imported first by run.py (and so by battle.py
and every trace): with no PYTHONHASHSEED set, the same command is launched again with it set to 0; set it to another value on purpose
for another sample. SEED is the hash seed in force, printed by the runners."""
import os
import sys

if os.environ.get("PYTHONHASHSEED") is None:
    import subprocess
    os.environ["PYTHONHASHSEED"] = "0"
    sys.stdout.flush()
    # (a child, waited for: first os.execv, which on Windows starts a new process and ends this one at once, so a caller waiting on
    # the run, a timeout or a background job, saw it end while the run went on detached)
    sys.exit(subprocess.call([sys.executable] + sys.orig_argv[1:]))

SEED = os.environ["PYTHONHASHSEED"]
