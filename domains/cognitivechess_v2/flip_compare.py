"""What tells apart the positions where a structure had to be a gain from those where it had to be prevented (the user, 2026-11-23:
"lookahead generally depends on structure"; "yes, run that comparison"). From the climb's own finds (traces/climb/full, the default's
finds excluded), per structure: the positions whose found configuration made it a gain (gain, gain_split) against those that made it
prevented (prevent, prevent_split). Compared on what the mind perceives before choosing (key_search.features: A structures on offer,
B families on offer, C magnitudes, D its lean: the default advice's move), each item's share in the gain group against the prevent
group, ranked by the difference; and, labelled apart because the mind can't see it before choosing, what strong's move itself made.
python -X utf8 flip_compare.py [--min 15] [--top 10]"""
import argparse
import glob
import json
from collections import Counter

import key_search as ks
import leela_climb as lc

D_ = __import__("paths").domain('cognitivechess_v2', 'traces', 'climb')
GAIN, PREVENT = ("gain", "gain_split"), ("prevent", "prevent_split")


def strong_items(r):
    out = {f"strong_makes:{n}" for n, c in (r.get("strong_structures") or {}).items() if c}
    out |= {f"strong_family:{f}:{'+' if v > 0 else '-'}" for f, v in (r.get("strong_families") or {}).items() if v}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--min", type=int, default=15)
    ap.add_argument("--top", type=int, default=10)
    args = ap.parse_args()
    rows = [json.loads(l) for f in glob.glob(f"{D_}/full/g*.jsonl") for l in open(f, encoding="utf-8")]
    climbed = [r for r in rows if r["found"] and r["default_move"] != r["strong"]]
    for r in climbed:
        fe = ks.features(r.get("predicted"), r.get("predicted_families"), r.get("default_move"))
        r["_perceived"] = set().union(*fe.values())
        r["_strong"] = strong_items(r)
    print(f"{len(climbed)} climbed finds\n")
    base = {**lc.DEFAULT, **lc.DEFAULT_FAMILIES}
    for n in lc.structures.NAMES:   # (only forms the climb set, not ones left at the default: first the default's prevent for six of
        changed = [r for r in climbed if r["cfg"].get(n) != base[n]]   # the seven swamped the "prevented" group)
        g = [r for r in changed if r["cfg"].get(n) in GAIN]
        p = [r for r in changed if r["cfg"].get(n) in PREVENT]
        if len(g) < args.min or len(p) < args.min:
            print(f"=== {n}: gain {len(g)}, prevent {len(p)} (too few to compare)\n")
            continue
        print(f"=== {n}: needed as a GAIN at {len(g)} positions, PREVENTED at {len(p)}")
        for label, key in (("what the mind perceives before choosing", "_perceived"), ("what strong's move itself made", "_strong")):
            cg = Counter(x for r in g for x in r[key])
            cp = Counter(x for r in p for x in r[key])
            diff = sorted(((x, cg[x] / len(g) - cp[x] / len(p)) for x in set(cg) | set(cp)), key=lambda t: -abs(t[1]))
            print(f"  {label}:  (share in gain group / prevent group)")
            for x, d in diff[:args.top]:
                side = "GAIN" if d > 0 else "PREVENT"
                print(f"    {side:<7} {x:<34} {100 * cg[x] / len(g):5.1f}% / {100 * cp[x] / len(p):5.1f}%   ({d * 100:+.1f})")
        print()


if __name__ == "__main__":
    main()
