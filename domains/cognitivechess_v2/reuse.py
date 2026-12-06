"""Is what the mind learns reusable later? (2026-11-19; the user: "we need to diagnose reusability of gained knowledge and learning in
future slices"). Read from a --trace run (evidence/trace/: a checkpoint after every game, every White move explained). Read-only.

A. Applicability: the mind as it stood after game n, against the positions of game n+1 (replayed in the run's own GameWorld, so each
   move's push concept is named exactly as the mind names it: "<label>_push:<piece>_present"). Per White position, the share of moves on
   offer the mind holds any relation about, and relations of each provenance (seen: lived; worked: worked out; told). The same for the
   move it then made, and whether that move was ever made before (a seen relation on it).
B. Reach into decisions (from the explanations): per game, the share of White moves whose predicted effects include a loss the mind has
   lived (loss_rels), the same among the top contenders, and how moves were chosen (route).
Run (PYTHONHASHSEED=0, from cognitivechess_v2): python -X utf8 reuse.py --dir evidence/trace --seed 0"""
import argparse
import collections
import gc
import json
import os
import statistics as st
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def knowledge(path):
    """-> {push concept: (seen, told, worked) summed over its relations}, and counts, from a checkpoint."""
    import rung4p
    a, w, _, state = rung4p.load_run(path)
    und = a.mind.understanding
    out = {}
    for c, rels in und.rel.items():
        if "_push:" not in c:
            continue
        s = [0.0, 0.0, 0.0]
        for (rel, o), e in rels.items():
            for k in range(3):
                s[k] += e[k] if e[k] > 0 else 0
        out[c] = tuple(s)
    splits = {x.split("|")[0] for x in a.mind.meta.splits}
    n = state["games"]
    del a, w, und
    gc.collect()
    return out, splits, n


def positions(seed, moves):
    """Replay a game's moves in the run's GameWorld: -> [(push concepts on offer, the concept of the move made)] at White's turns."""
    from gameworld import GameWorld
    w = GameWorld(seed=seed, half_moves=10 ** 6)
    w.mates_read = False   # (a replay: Stockfish isn't needed)
    out = []
    for uci in moves:
        side = "White" if w.board.turn else "Black"
        w.actor = side
        offers = w.offers()
        label = next(l for l, m in offers.items() if m.uci() == uci)
        if side == "White":
            concepts = {l: f"{l}_push:{w.ids_at(m.from_square)}_present" for l, m in offers.items()}
            out.append((list(concepts.values()), concepts[label]))
        w.pend = {"White": {}, "Black": {}}
        w.act((label, w.ids_at(offers[label].from_square), "present"))
        w.pend = {"White": {}, "Black": {}}
    return out


def applicability(trace_dir, seed):
    games = [json.loads(l) for l in open(f"{trace_dir}/mind_s{seed}.jsonl", encoding="utf-8") if l.strip()]
    rows = []
    for n in range(1, len(games)):
        path = f"{trace_dir}/mind_s{seed}_g{n}.pkl"
        if not os.path.exists(path):
            continue
        know, splits, _ = knowledge(path)
        pos = positions(seed, games[n]["moves"])   # game n+1 (0-based index n)
        offered = [c for cs, _ in pos for c in cs]
        made = [m for _, m in pos]
        frac = lambda cs, k=None: sum(1 for c in cs if c in know and (k is None or know[c][k] > 0)) / max(1, len(cs))
        rows.append(dict(after_game=n, next_game=n + 1, pushes_known=len(know), white_positions=len(pos),
                         offered_any=frac(offered), offered_seen=frac(offered, 0), offered_told=frac(offered, 1),
                         offered_worked=frac(offered, 2), made_any=frac(made), made_seen=frac(made, 0),
                         made_split=sum(1 for m in made if m in splits) / max(1, len(made))))
        print(json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in rows[-1].items()}), flush=True)
    return rows


def reach(trace_dir, seed):
    p = f"{trace_dir}/mind_s{seed}.why.jsonl"
    if not os.path.exists(p):
        return []
    ex = [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
    rows = []
    for g in sorted({e["game"] for e in ex}):
        es = [e for e in ex if e["game"] == g]
        rows.append(dict(game=g, moves=len(es), feared_share=sum(e["feared_leads"] > 0 for e in es) / len(es),
                         contender_feared_share=sum(e["contender_feared"] > 0 for e in es) / len(es),
                         leads_per_contender=st.mean(e["contender_leads"] / max(1, e["contenders"]) for e in es),
                         routes=dict(collections.Counter(e["how"] for e in es))))
        print(json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in rows[-1].items()}), flush=True)
    return rows


def concept_class(c):
    """What a concept is about: a concrete push, a relative pattern (+n: by distance), a prediction, a potential effect, a want, or a fact
    of the board (a piece's or a region's doing)."""
    import re
    if c.startswith("prediction:"):
        return "prediction"
    if c.startswith("potential:"):
        return "potential"
    if c.startswith(("subwant:", "own:", "all:")):
        return "want"
    if "_push:" in c:
        return "push" if re.match(r"^\d{3} [a-h][1-8][a-h][1-8]", c) else "push_other"
    if re.search(r"\+\d", c):
        return "relative"
    return "fact"


def relations(path):
    """-> {(c, rel, o): (seen, told, worked)} from a checkpoint (compact; the mind freed)."""
    import rung4p
    a, w, _, _ = rung4p.load_run(path)
    und = a.mind.understanding
    out = {(c, rel, o): tuple(e[:3]) for c, rels in und.rel.items() for (rel, o), e in rels.items()}
    for c, rels in (und.__dict__.get("dormant_rel") or {}).items():   # stored (Params.dormancy), not gone: woken as it was when written to
        for (rel, o), e in rels.items():
            out.setdefault((c, rel, o), tuple(e[:3]))
    del a, w, und
    gc.collect()
    return out


def kinds(trace_dir, seed):
    """D. Which kinds of knowledge are reused: each relation held after game n, read again after game n+1: re-funded (a count grew: met
    again), unchanged (held, never touched), retracted (its worked count fell to 0), or gone. Grouped by relation type, by provenance at
    game n, and by what its concept and its object are about."""
    n_games = sum(1 for l in open(f"{trace_dir}/mind_s{seed}.jsonl", encoding="utf-8") if l.strip())
    tally = collections.defaultdict(collections.Counter)
    prev = None
    for n in range(1, n_games + 1):
        path = f"{trace_dir}/mind_s{seed}_g{n}.pkl"
        if not os.path.exists(path):
            prev = None
            continue
        cur = relations(path)
        if prev is not None:
            for key, e in prev.items():
                c, rel, o = key
                e2 = cur.get(key)
                fate = ("gone" if e2 is None else "refunded" if any(b > a_ for a_, b in zip(e, e2)) else
                        "retracted" if e[2] > 0 and e2[2] <= 0 else "unchanged")
                prov = "+".join(k for k, v in zip(("seen", "told", "worked"), e) if v > 0) or "none"
                for group in (f"rel:{rel}", f"prov:{prov}", f"about:{concept_class(c)}->{concept_class(o)}"):
                    tally[group][fate] += 1
        prev = cur
        print(f"   game {n}: {len(cur)} relations", flush=True)
    rows = []
    for group, ct in tally.items():
        total = sum(ct.values())
        rows.append(dict(group=group, held=total, refunded=ct["refunded"] / total, unchanged=ct["unchanged"] / total,
                         retracted=ct["retracted"] / total, gone=ct["gone"] / total))
    rows.sort(key=lambda r: (r["group"].split(":")[0], -r["held"]))
    for r in rows:
        print(f"{r['group'][:60]:60s} held {r['held']:8d}  re-funded {r['refunded']:6.1%}  unchanged {r['unchanged']:6.1%}  "
              f"retracted {r['retracted']:5.1%}  gone {r['gone']:5.1%}", flush=True)
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=f"{HERE}/evidence/trace")
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    print("== A. applicability: the mind after game n, the positions of game n+1")
    a = applicability(args.dir, args.seed)
    print("== B. reach into decisions, per game")
    b = reach(args.dir, args.seed)
    print("== D. which kinds of knowledge are reused: each relation after game n, read again after game n+1")
    d = kinds(args.dir, args.seed)
    with open(f"{args.dir}/reuse_s{args.seed}.json", "w", encoding="utf-8") as f:
        json.dump(dict(applicability=a, reach=b, kinds=d), f, indent=1)


if __name__ == "__main__":
    main()
