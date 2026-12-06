"""What the mind made of its losses (Params.lived_loss_lessons, 2026-11-21): from a traced run's per-game checkpoints, the lived lessons
(each loss, its kind, and the chain of its own reasons it traced back: move, commitment, want), the anti-wants set aside rather than
dropped, and, with open-mindedness, the lived judgements of assumed-safe moves (held / broken) and the trust per kind they leave.
Run (PYTHONHASHSEED=0): python -X utf8 trace_lived.py --dir traces/sf311_open_s1 --tag lived_open_s1 [--show 8]"""
import argparse
import collections
import glob
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chessduel  # noqa: E402,F401
import rung4p  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--dir", required=True)
ap.add_argument("--tag", required=True)
ap.add_argument("--show", type=int, default=8)
args = ap.parse_args()
paths = sorted(glob.glob(f"{args.dir}/{args.tag}_g*.pkl"), key=lambda p: int(re.search(r"_g(\d+)\.pkl$", p).group(1)))
prev = 0
for p in paths:
    g = int(re.search(r"_g(\d+)\.pkl$", p).group(1))
    a, w, black, state = rung4p.load_run(p)
    les = a.__dict__.get("lived_lessons", [])
    new = les[prev:]
    prev = len(les)
    kinds = collections.Counter(x["kind"] for x in new)
    pieces = [x for x in new if str(x["effect"]).endswith("_bearing_hanging")]
    print(f"== after game {g}: {len(new)} lived lessons this game ({len(pieces)} a piece hanging); feared kinds now "
          f"{len(a.mind.understanding.__dict__.get('loss_rels', ()))}; anti-wants set aside {len(a.__dict__.get('anti_stored', []))}")
    print("   kinds:", kinds.most_common(6))
    lens = [len(x["back"]) for x in new]
    if lens:
        print(f"   traced back: mean {sum(lens) / len(lens):.1f} moves, max {max(lens)}; with a commitment "
              f"{sum(1 for x in new if any(c for _, _, c, _ in x['back']))}, with a want {sum(1 for x in new if any(gl for *_, gl in x['back']))}")
    for x in pieces[: args.show]:
        print(f"   t{x['t']} lost {x['effect']} (kind {x['kind']}); its account, newest first:")
        for t, mv, c, gl in x["back"][:5]:
            print(f"      t{t} {mv[:40]}" + (f"  step of {c[:60]}" if c else "") + (f"  for want {gl}" if gl else ""))
    rec = a.__dict__.get("assumed_record")
    if rec is not None:
        log = a.__dict__.get("lived_assumption_log", [])
        print(f"   assumed-safe judgements so far: {collections.Counter(x[3] for x in log)}")
        print("   trust per kind: " + ", ".join(f"{k} {(h + 1) / (h + b + 2):.2f} ({h} held, {b} broken)" for k, (h, b) in sorted(rec.items())))
        sl = a.__dict__.get("safety_log", [])
        print(f"   challenges made (lifetime): {len(sl)}, broken by the tool {sum(1 for x in sl if x[4])}")
