"""Forced or freely chosen (the user, 2026-11-23: "how do you know that a strong Leela move wasn't forced? Versus non-forced where strong
Leela made the move in a relatively quiet position"). From strong Leela's own visit distribution at each position (leela_fit's
b50.jsonl): the share of its visits on its top move, and the gap to the second. Classes, my thresholds (named): forced, the top move
80%+ of the visits; clear, 40-80%; open choice, under 40%; and in check (the mover's king attacked), whatever the share. Per class: the
default's and the climb's share of strong's move (full climb), the transfer net on held-out games (keys AB and AC together), and the
structures strong's move made there. python -X utf8 forced_split.py"""
import glob
import json
from collections import Counter, defaultdict

import chess

import leela_climb as lc

D_ = __import__("paths").domain('cognitivechess_v2', 'traces', 'climb')
b50 = {}
for l in open(f"{lc.LF}/data/b50.jsonl", encoding="utf-8"):
    r = json.loads(l)
    b50[(r["game"], r["ply"])] = r


def klass(key):
    r = b50[key]
    v = sorted(r["strong"].values(), reverse=True)
    share = v[0] / sum(v) if sum(v) else 1.0
    if chess.Board(r["fen"]).is_check():
        return "in check", share
    return ("forced" if share >= 0.8 else "clear" if share >= 0.4 else "open choice"), share


full = [json.loads(l) for f in glob.glob(f"{D_}/full/g*.jsonl") for l in open(f, encoding="utf-8")]
tr = []
for folder in ("transfer2", "transfer_ac"):
    for f in glob.glob(f"{D_}/{folder}/g*.jsonl"):
        tr += [json.loads(l) for l in open(f, encoding="utf-8")]
cats = defaultdict(list)
shares = []
for r in full:
    k, s = klass((r["game"], r["ply"]))
    cats[k].append(r)
    shares.append(s)
print(f"{len(full)} positions; strong's top move's share of its visits: median {sorted(shares)[len(shares) // 2]:.2f}\n")
print(f"{'class':<12} {'positions':>9} {'default':>8} {'climb':>7} {'climb adds':>10}   transfer (held-out) net    structures strong's move made")
for k in ("forced", "in check", "clear", "open choice"):
    rows = cats.get(k, [])
    if not rows:
        continue
    d = sum(1 for r in rows if r["default_move"] == r["strong"]) / len(rows)
    c = sum(r["found"] for r in rows) / len(rows)
    sel = [t for t in tr if (t["game"], t["ply"]) in b50 and klass((t["game"], t["ply"]))[0] == k]
    g = sum(1 for t in sel if t["cluster"]["found"] and not t["default"]["found"])
    l_ = sum(1 for t in sel if t["default"]["found"] and not t["cluster"]["found"])
    st = Counter(n for r in rows for n, v in (r.get("strong_structures") or {}).items() if v)
    top = ", ".join(f"{n} {100 * v / len(rows):.0f}%" for n, v in st.most_common(4))
    print(f"{k:<12} {len(rows):9d} {100 * d:7.1f}% {100 * c:6.1f}% {100 * (c - d):+9.1f}   {len(sel):5d}: {g - l_:+3d} ({g}/{l_})"
          f"     {top}")
