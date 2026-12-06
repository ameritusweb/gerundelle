"""The structures split by kinds of position (the user, 2026-11-23: "What about open vs closed positions? And the piece distribution"). A
description, not a key the mind reads; the thresholds are mine, named:
  openness  blocked pairs (a pawn with an enemy pawn directly ahead) and open files (no pawn on the file): closed, 2+ blocked pairs and
            at most 1 open file; open, 3+ open files; else semi-open
  queens    both on, one on, none
  minors    the mover's: more bishops, more knights, equal (none counts as equal)
  rooks     on the board in total: 4, 2-3, 0-1
Per category: positions, the default's and the climb's share of strong's move (full climb), and on the held-out games (transfer, keys
AB and AC together) the net positions gained, plan_square pushed down's net, and each structure's net where strong's move made it.
python -X utf8 structure_split.py [openness|queens|minors|rooks ...]"""
import glob
import json
import sys
from collections import defaultdict

import leela_climb as lc

D_ = __import__("paths").domain('cognitivechess_v2', 'traces', 'climb')
base = {**lc.DEFAULT, **lc.DEFAULT_FAMILIES}


def grid(fen):
    rows = fen.split()[0].split("/")
    out = {}
    for r, row in enumerate(rows):   # r 0 = rank 8
        f = 0
        for c in row:
            if c.isdigit():
                f += int(c)
            else:
                out[(7 - r, f)] = c
                f += 1
    return out


def openness(fen, ply):
    g = grid(fen)
    blocked = sum(1 for (r, f), c in g.items() if c == "P" and g.get((r + 1, f)) == "p")
    open_files = sum(1 for f in range(8) if not any(g.get((r, f)) in ("P", "p") for r in range(8)))
    if blocked >= 2 and open_files <= 1:
        return "closed"
    return "open" if open_files >= 3 else "semi-open"


def queens(fen, ply):
    b = fen.split()[0]
    n = ("Q" in b) + ("q" in b)
    return {2: "both queens", 1: "one queen", 0: "no queens"}[n]


def minors(fen, ply):
    b = fen.split()[0]
    white = fen.split()[1] == "w"
    bs = b.count("B" if white else "b")
    ns = b.count("N" if white else "n")
    return "more bishops" if bs > ns else "more knights" if ns > bs else "equal minors"


def rooks(fen, ply):
    n = sum(1 for c in fen.split()[0] if c in "Rr")
    return "4 rooks" if n == 4 else "2-3 rooks" if n >= 2 else "0-1 rooks"


SPLITS = {"openness": openness, "queens": queens, "minors": minors, "rooks": rooks}
full = [json.loads(l) for f in glob.glob(f"{D_}/full/g*.jsonl") for l in open(f, encoding="utf-8")]
fullk = {(r["game"], r["ply"]): r for r in full}
tr = []
for folder, cfile in (("transfer2", "transfer_configs.json"), ("transfer_ac", "transfer_configs_ac.json")):
    configs = json.load(open(f"{D_}/{cfile}", encoding="utf-8"))
    for f in glob.glob(f"{D_}/{folder}/g*.jsonl"):
        for l in open(f, encoding="utf-8"):
            r = json.loads(l)
            if (r["game"], r["ply"]) not in fullk:
                continue
            cfg = configs["clusters"].get(r["key"]) or lc.nearest_config(tuple(r["key"].split("|")) if r["key"] else (), configs)[0]
            tr.append((r, cfg))

for name in (sys.argv[1:] or list(SPLITS)):
    fn = SPLITS[name]
    print(f"\n=== {name}")
    cats = defaultdict(list)
    for r in full:
        cats[fn(r["fen"], r["ply"])].append(r)
    for cat in sorted(cats, key=lambda c: -len(cats[c])):
        rows = cats[cat]
        d = sum(1 for r in rows if r["default_move"] == r["strong"])
        sel = [(r, c) for r, c in tr if fn(fullk[(r["game"], r["ply"])]["fen"], r["ply"]) == cat]
        g = sum(1 for r, _ in sel if r["cluster"]["found"] and not r["default"]["found"])
        l_ = sum(1 for r, _ in sel if r["default"]["found"] and not r["cluster"]["found"])
        ps = [0, 0]
        st = defaultdict(lambda: [0, 0])
        for r, c in sel:
            gg = r["cluster"]["found"] and not r["default"]["found"]
            ll = r["default"]["found"] and not r["cluster"]["found"]
            if c.get("plan_square") == "off":
                ps[0] += gg
                ps[1] += ll
            ss = fullk[(r["game"], r["ply"])].get("strong_structures") or {}
            for v in lc.structures.NAMES:
                if c.get(v) != base[v] and ss.get(v):
                    st[v][0] += gg
                    st[v][1] += ll
        tops = sorted(((v, a[0] - a[1]) for v, a in st.items() if a[0] + a[1]), key=lambda x: -x[1])
        print(f"  {cat:<13} {len(rows):5d} positions | default {100 * d / len(rows):4.1f}%, climb "
              f"{100 * sum(r['found'] for r in rows) / len(rows):4.1f}% | transfer {len(sel):4d} held-out, net {g - l_:+3d} ({g}/{l_}); "
              f"plan_square down {ps[0] - ps[1]:+d} | structures (strong makes): "
              f"{', '.join(f'{v} {n:+d}' for v, n in tops[:4])}")
