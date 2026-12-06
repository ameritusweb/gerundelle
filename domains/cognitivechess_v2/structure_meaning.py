"""Which of the seven structures are most meaningful (the user, 2026-11-23: "But which structures are most meaningful?"), from the full
climb's records (traces/climb/full, 2,532 positions of the 50 Leela games). Per structure:
  strong makes   positions where strong Leela's move makes it (as the world predicts), and the share of those the climb reached
  climb changed  among the climb's own finds (strong's move reached, the default's finds excluded), how often its form differs from
                 the default's, and to what
  load-bearing   among those finds, how often a kept step of the climb (path) changed it: a change that moved the tournament toward
                 strong's move
Also the existing families (pushed down) for comparison. python -X utf8 structure_meaning.py"""
import glob
import json
from collections import Counter

import leela_climb as lc

D_ = __import__("paths").domain('cognitivechess_v2', 'traces', 'climb')
rows = [json.loads(l) for f in glob.glob(f"{D_}/full/g*.jsonl") for l in open(f, encoding="utf-8")]
base = {**lc.DEFAULT, **lc.DEFAULT_FAMILIES}
climbed = [r for r in rows if r["found"] and r["default_move"] != r["strong"]]
n_all = len(rows)
print(f"{n_all} positions; found {sum(r['found'] for r in rows)} ({100 * sum(r['found'] for r in rows) / n_all:.1f}%); "
      f"found by the climb itself {len(climbed)}\n")
print(f"{'structure':<22} {'strong makes':>13} {'found when':>11} {'found when':>11}   {'climb changed':>13}  "
      f"{'load-bearing':>12}  forms it changed to")
print(f"{'':<22} {'(positions)':>13} {'it does':>11} {'it does not':>11}   {'(of climbed)':>13}  {'(kept steps)':>12}")
for n in list(lc.structures.NAMES) + list(lc.FAMILIES):
    is_s = n in lc.structures.NAMES
    if is_s:
        makes = [r for r in rows if (r.get("strong_structures") or {}).get(n)]
        not_ = [r for r in rows if not (r.get("strong_structures") or {}).get(n)]
        fm = f"{100 * sum(r['found'] for r in makes) / len(makes):.1f}%" if makes else "-"
        fn = f"{100 * sum(r['found'] for r in not_) / len(not_):.1f}%" if not_ else "-"
        mk = len(makes)
    else:
        mk, fm, fn = "", "", ""
    changed = [r for r in climbed if r["cfg"].get(n) != base[n]]
    forms = Counter(r["cfg"].get(n) for r in changed)
    load = sum(1 for r in climbed if any(n in (p.get("step") or {}) for p in r["path"][1:]))
    print(f"{n:<22} {str(mk):>13} {fm:>11} {fn:>11}   {len(changed):>5} ({100 * len(changed) / len(climbed):4.1f}%)  "
          f"{load:>5} ({100 * load / len(climbed):4.1f}%)  {dict(forms.most_common(4))}")
