"""The search for the best perception key (the user, 2026-11-23: "why would you not try to find the optimal keying????"). Candidate keys
are every combination of four groups of what the mind perceives before choosing, all from the full climb's records:
  A  which of the seven structures some move on offer would make (presence)
  B  which territory families some move on offer would change, as the register feels it (presence)
  C  magnitudes: per structure, the most instances any move on offer makes (1 / 2+); per family, the worst felt territory any move
     on offer takes (-1 / -2..-3 / -4 or worse), the best (+1 / +2 or more)
  D  what the mind leans toward: the structures and families (with the sign felt) of the move it plays with the default advice
(Register state, which regions are held / contested / lost going in, isn't in the records: left out, named as such.)
The even games are split: games = 0 mod 4 learn (each key's configuration, the majority form per variable over its climbed finds, the
nearest key by overlap where unseen), games = 2 mod 4 validate. The odd games are untouched until the winner's test.
  plan   -> traces/climb/keysearch/plan.json: per validation position, the distinct configurations the 15 keys give it
  score  -> each key's share of validation positions where its configuration's decision is strong's move (from the evaluated trials)
python -u -X utf8 key_search.py plan | score"""
import glob
import itertools
import json
import sys
from collections import Counter, defaultdict

import leela_climb as lc

D_ = __import__("paths").domain('cognitivechess_v2', 'traces', 'climb')
GROUPS = "ABCD"


def bucket_count(c):
    return "1" if c == 1 else "2+"


def bucket_net(v):
    if v <= -4:
        return "-4"
    if v <= -2:
        return "-2"
    if v < 0:
        return "-1"
    return "+2" if v >= 2 else "+1"


def features(pred, fam, lean_move):
    """{group: set of items} for one position (pred: {uci: {structure: instances}}, fam: {uci: {family: net felt}})."""
    pred, fam = pred or {}, fam or {}
    out = {g: set() for g in GROUPS}
    best = {}
    for d in pred.values():
        for n, c in d.items():
            if c:
                out["A"].add(f"s:{n}")
                best[n] = max(best.get(n, 0), c)
    for n, c in best.items():
        out["C"].add(f"s:{n}:{bucket_count(c)}")
    worst, top = {}, {}
    for d in fam.values():
        for f, v in d.items():
            if v:
                out["B"].add(f"f:{f}")
                worst[f] = min(worst.get(f, 0), v)
                top[f] = max(top.get(f, 0), v)
    for f, v in worst.items():
        if v < 0:
            out["C"].add(f"f:{f}:{bucket_net(v)}")
    for f, v in top.items():
        if v > 0:
            out["C"].add(f"f:{f}:{bucket_net(v)}")
    for n, c in (pred.get(lean_move) or {}).items():
        if c:
            out["D"].add(f"lean_s:{n}")
    for f, v in (fam.get(lean_move) or {}).items():
        if v:
            out["D"].add(f"lean_f:{f}:{'+' if v > 0 else '-'}")
    return out


def key_of(feats, combo):
    return tuple(sorted(x for g in combo for x in feats[g]))


COMBOS = [c for r in range(1, 5) for c in itertools.combinations(GROUPS, r)]


def majority(cfgs):
    out = {}
    base = {**lc.DEFAULT, **lc.DEFAULT_FAMILIES}
    for v in base:
        c = Counter(cfg.get(v) for cfg in cfgs if cfg.get(v) is not None)
        out[v] = max(sorted(c), key=lambda f: c[f]) if c else base[v]
    return out


def learn(rows, combo):
    by = defaultdict(list)
    for r in rows:
        by[key_of(r["_feats"], combo)].append(r["cfg"])
    return {k: (majority(v), len(v)) for k, v in by.items()}


def lookup(model, key):
    if key in model:
        return model[key][0]
    s = set(key)
    best = None
    for k, (cfg, size) in model.items():
        u = s | set(k)
        j = len(s & set(k)) / len(u) if u else 1.0
        if best is None or (j, size) > best[0]:
            best = ((j, size), cfg)
    return best[1] if best else {**lc.DEFAULT, **lc.DEFAULT_FAMILIES}


def records():
    rows = [json.loads(l) for f in glob.glob(f"{D_}/full/g*.jsonl") for l in open(f, encoding="utf-8")]
    for r in rows:
        r["_feats"] = features(r.get("predicted"), r.get("predicted_families"), r.get("default_move"))
    return rows


def cfg_id(cfg):
    return json.dumps(cfg, sort_keys=True)


def plan():
    rows = records()
    train = [r for r in rows if r["game"] % 4 == 0 and r["found"] and r["default_move"] != r["strong"]]
    val = [r for r in rows if r["game"] % 4 == 2]
    models = {"".join(c): learn(train, c) for c in COMBOS}
    out = {}
    for r in val:
        cfgs = {}
        for c in COMBOS:
            cfg = lookup(models["".join(c)], key_of(r["_feats"], c))
            cfgs.setdefault(cfg_id(cfg), []).append("".join(c))
        out[f"{r['game']}:{r['ply']}"] = [dict(cfg=json.loads(k), keys=v) for k, v in cfgs.items()]
    import os
    os.makedirs(f"{D_}/keysearch", exist_ok=True)
    json.dump(out, open(f"{D_}/keysearch/plan.json", "w", encoding="utf-8"))
    n = sum(len(v) for v in out.values())
    print(f"{len(train)} training finds (games = 0 mod 4), {len(val)} validation positions (games = 2 mod 4); {n} decisions to make "
          f"({n / max(len(val), 1):.1f} distinct configurations per position over {len(COMBOS)} keys)")
    for c in COMBOS:
        m = models["".join(c)]
        print(f"  key {''.join(c):<5} {len(m)} learned keys")


def score():
    plan_ = json.load(open(f"{D_}/keysearch/plan.json", encoding="utf-8"))
    res = {}
    for f in glob.glob(f"{D_}/keysearch/eval_*.jsonl"):
        for l in open(f, encoding="utf-8"):
            x = json.loads(l)
            res[(x["game"], x["ply"], cfg_id(x["cfg"]))] = x["found"]
    tally = Counter()
    n = Counter()
    for pos, items in plan_.items():
        g, p = (int(v) for v in pos.split(":"))
        for it in items:
            k = (g, p, cfg_id(it["cfg"]))
            if k not in res:
                continue
            for key in it["keys"]:
                n[key] += 1
                tally[key] += res[k]
    print("key   validation positions  strong's move played")
    for key in sorted(n, key=lambda k: -tally[k] / n[k]):
        print(f"  {key:<5} {n[key]:5d}  {tally[key]:4d}  ({100 * tally[key] / n[key]:.1f}%)")
    d = Counter()
    nd = 0
    for f in glob.glob(f"{D_}/keysearch/eval_*.jsonl"):
        for l in open(f, encoding="utf-8"):
            x = json.loads(l)
            if x.get("default") is not None:
                nd += 1
                d["found"] += x["default"]
    print(f"  (the default advice on the same positions: {d['found']}/{nd})")


if __name__ == "__main__":
    {"plan": plan, "score": score}[sys.argv[1]]()
