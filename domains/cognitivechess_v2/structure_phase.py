"""Do the structures differ by phase (the user, 2026-11-23: "But do they differ based on middlegame or endgame, etc?")? A description,
not a key the mind reads. Phase, my thresholds (named): early (half-moves 16-39), middlegame (40+ with more than 6 non-pawn pieces on
the board), endgame (6 or fewer non-pawn pieces). Per phase, from the full climb (traces/climb/full): positions, the default's and
the climb's share of strong's move, and per structure / family how often the climb's own finds changed it and to which form; from the
transfer tests (transfer2, transfer_ac, together), per structure the held-out positions gained and lost where the applied
configuration changed it, split by whether strong's move made it there. python -X utf8 structure_phase.py"""
import glob
import json
from collections import Counter, defaultdict

import leela_climb as lc

D_ = __import__("paths").domain('cognitivechess_v2', 'traces', 'climb')
base = {**lc.DEFAULT, **lc.DEFAULT_FAMILIES}
PHASES = ("early", "middlegame", "endgame")


def phase(fen, ply):
    board = fen.split()[0]
    nonpawn = sum(1 for c in board if c.isalpha() and c.lower() not in "pk")
    if nonpawn <= 6:
        return "endgame"
    return "early" if ply < 40 else "middlegame"


full = [json.loads(l) for f in glob.glob(f"{D_}/full/g*.jsonl") for l in open(f, encoding="utf-8")]
fullk = {(r["game"], r["ply"]): r for r in full}
print("CLIMB (all 50 games)")
for ph in PHASES:
    rows = [r for r in full if phase(r["fen"], r["ply"]) == ph]
    if not rows:
        continue
    climbed = [r for r in rows if r["found"] and r["default_move"] != r["strong"]]
    d = sum(1 for r in rows if r["default_move"] == r["strong"])
    print(f"\n{ph}: {len(rows)} positions; default {100 * d / len(rows):.1f}%, climb {100 * sum(r['found'] for r in rows) / len(rows):.1f}%; "
          f"climbed finds {len(climbed)}")
    for v in list(lc.structures.NAMES) + list(lc.FAMILIES):
        ch = Counter(r["cfg"].get(v) for r in climbed if r["cfg"].get(v) != base[v])
        makes = [r for r in rows if (r.get("strong_structures") or {}).get(v)]
        mk = (f"strong makes it at {len(makes):4d} ({100 * len(makes) / len(rows):4.1f}%), reached "
              f"{100 * sum(r['found'] for r in makes) / len(makes):4.1f}%") if v in lc.structures.NAMES and makes else ""
        if sum(ch.values()) or mk:
            print(f"   {v:<20} changed in {100 * sum(ch.values()) / max(len(climbed), 1):4.1f}% of finds {dict(ch.most_common(2))!s:<42} {mk}")

print("\n\nTRANSFER (held-out odd games, keys AB and AC together): net positions gained where the applied configuration changed the "
      "structure, when strong's move made it / didn't")
tr = []
for folder, cfile in (("transfer2", "transfer_configs.json"), ("transfer_ac", "transfer_configs_ac.json")):
    configs = json.load(open(f"{D_}/{cfile}", encoding="utf-8"))
    for f in glob.glob(f"{D_}/{folder}/g*.jsonl"):
        for l in open(f, encoding="utf-8"):
            r = json.loads(l)
            cfg = configs["clusters"].get(r["key"]) or lc.nearest_config(tuple(r["key"].split("|")) if r["key"] else (), configs)[0]
            tr.append((r, cfg))
for ph in PHASES:
    sel = [(r, c) for r, c in tr if (r["game"], r["ply"]) in fullk and phase(fullk[(r["game"], r["ply"])]["fen"], r["ply"]) == ph]
    if not sel:
        continue
    g = sum(1 for r, _ in sel if r["cluster"]["found"] and not r["default"]["found"])
    l_ = sum(1 for r, _ in sel if r["default"]["found"] and not r["cluster"]["found"])
    print(f"\n{ph}: {len(sel)} held-out positions; overall gained {g}, lost {l_}, net {g - l_:+d}")
    for v in list(lc.structures.NAMES) + list(lc.FAMILIES):
        acc = defaultdict(lambda: [0, 0])
        for r, c in sel:
            if c.get(v) == base[v]:
                continue
            ss = (fullk[(r["game"], r["ply"])].get("strong_structures") or {}) if v in lc.structures.NAMES else {}
            k = "makes" if ss.get(v) else "not"
            acc[k][0] += r["cluster"]["found"] and not r["default"]["found"]
            acc[k][1] += r["default"]["found"] and not r["cluster"]["found"]
        if acc:
            parts = [f"{k}: {a[0] - a[1]:+d} ({a[0]}/{a[1]})" for k, a in sorted(acc.items())]
            print(f"   {v:<20} {'; '.join(parts)}")
