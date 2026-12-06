"""Checks for the seven structure gerunds (structures.py; PlansWorld.structures_read, 2026-11-22). Games replayed from
intrinsic-motivation/leela_fit/data/b50.jsonl in the mind's world as the site builds it (chessduel.new_mind + best_mind.apply(SITE)),
both seats, the switch on:
  S1 off by default: a world without the switch shows no struct_ region and predicts none
  S2 the world's reading of each seat move agrees with leela_fit's counts (conjunctions.py's definitions on the move's gerund
     transitions, g2_b50.npz): per structure, agreement and how often it occurred (each must occur: no vacuous pass)
  S3 what push_predictions predicts for the move played is what the world reads after playing it
python -u -X utf8 check_structures.py [--games 4]"""
import argparse
import json
import sys
from collections import Counter, defaultdict

sys.setrecursionlimit(100000)
sys.path.insert(0, __import__("paths").domain("intrinsic-motivation", "leela_fit"))
import best_mind  # noqa: E402
import chessduel  # noqa: E402
import structures  # noqa: E402

LF = __import__("paths").domain("intrinsic-motivation", "leela_fit")
RESULTS = []


def check(name, ok, detail):
    RESULTS.append(ok)
    print(f"{'ok ' if ok else 'FAIL'} {name}: {detail}", flush=True)


def world(colour, on=True):
    a, w = chessduel.new_mind(colour, half_moves=100000)
    best_mind.apply(a, w, best_mind.SITE)
    w.mates_read = False
    w.structures_read = on
    w.shown = w.read()
    return w


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", type=int, default=4)
    args = ap.parse_args()
    import numpy as np
    from conjunctions import C
    from fit import load
    z, X = load(f"{LF}/data/g2_b50.npz")
    names = list(z["pooled_names"])
    M = X["p"].tocsr()
    start, moves_at = z["start"], z["moves"]
    pos_index = {(int(g), int(p)): i for i, (g, p) in enumerate(zip(z["game"], z["ply"]))}

    def expected(i, uci):
        legal = str(moves_at[i]).split()
        f = {names[j] for j in M[start[i] + legal.index(uci)].indices}
        out = {}
        for n, key in zip(structures.NAMES, ["waking", "spending", "swinging", "seizing", "inviting", "inviting, by capture",
                                             "quiet growth"]):
            sets = next(v for k, v in C.items() if k.startswith(key))
            if sets is None:
                out[n] = ("theirs:present=present>captured" not in f and "mine:exerting=idle>pressing" in f
                          and not any(x.startswith("seat:plan_piece=none>") for x in f))
            else:
                out[n] = all(f & s for s in sets)
        return out

    off = world(True, on=False)
    preds = [e for e, *_ in off.push_predictions() if e.startswith("struct_")]
    check("S1 off by default", not any(o.startswith("struct_") for o in off.read()) and not preds,
          f"struct_ regions {sum(o.startswith('struct_') for o in off.read())}, predictions {len(preds)}")
    games = defaultdict(list)
    for line in open(f"{LF}/data/b50.jsonl", encoding="utf-8"):
        r = json.loads(line)
        if r["game"] < args.games:
            games[r["game"]].append(r)
    agree, occur, total, pred_ok, pred_n = Counter(), Counter(), 0, 0, 0
    mismatches, s3_miss = [], []
    for g, rows in sorted(games.items()):
        ws = {True: world(True), False: world(False)}
        for r in sorted(rows, key=lambda r: r["ply"]):
            white = r["fen"].split()[1] == "w"
            w = ws[white]
            w.shown = w.read()
            predicted = {}
            for e, n, forces, rel, chain in w.push_predictions():
                if e.startswith("struct_") and chain[0].split("_push")[0].endswith(r["move"]):
                    # (by the known regions: first split at the last underscore, and struct_quiet_growth_quiet_growth read as
                    #  region struct_quiet_growth_quiet, state growth: all 41 of S3's misses were the two names with underscores)
                    reg = next(structures.region(x) for x in sorted(structures.NAMES, key=len, reverse=True)
                               if e.startswith(structures.region(x) + "_"))
                    predicted[reg] = e[len(reg) + 1:]
            for x in ws.values():
                x.play(next(m for m in x.board.legal_moves if m.uci() == r["move"]))
            got = dict(w._struct_last)
            exp = expected(pos_index[(g, r["ply"])], r["move"])
            total += 1
            for n in structures.NAMES:
                agree[n] += got[n] == exp[n]
                occur[n] += exp[n]
                if got[n] != exp[n] and len(mismatches) < 8:
                    mismatches.append((g, r["ply"], r["move"], n, got[n], exp[n]))
            shown = structures.regions(w)
            for n in structures.NAMES:   # S3: a prediction where the region changes, none where it doesn't
                after = shown[structures.region(n)]
                pred_n += 1
                p_ = predicted.get(structures.region(n), w.__dict__.get("_prev_shown", {}).get(structures.region(n), "none"))
                pred_ok += p_ == after
                if p_ != after:
                    s3_miss.append((g, r["ply"], r["move"], n, "predicted " + p_, "read " + after,
                                    "in predictions" if structures.region(n) in predicted else "no prediction"))
            w._prev_shown = shown
    for n in structures.NAMES:
        check(f"S2 {n} agrees with leela_fit", agree[n] == total and occur[n] > 0,
              f"{agree[n]}/{total} agree, occurred {occur[n]} times")
    check("S3 predictions match what the world reads", pred_ok == pred_n,
          f"{pred_ok}/{pred_n}; by structure {Counter(m[3] for m in s3_miss)}; by kind {Counter(m[6] for m in s3_miss)}")
    for m in s3_miss[:12]:
        print("   ", m)
    print(f"\n{sum(RESULTS)}/{len(RESULTS)} checks pass")


if __name__ == "__main__":
    main()
