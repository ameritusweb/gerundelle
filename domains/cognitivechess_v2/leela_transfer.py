"""The transfer test's configurations (the user, 2026-11-22, "yes, set them up"): from the guided climb's records on the EVEN games
(traces/climb/full), the climbed finds (not the default's own) grouped by the position as the mind perceives it before choosing
(leela_climb.perceived_key_from: the structures some move on offer would make, the families some move would change; first phase and
piece count, my own key, which the user rejected), each group's configuration the majority form of every variable among its finds,
and a global majority over all of them. The odd games are the held-out half (leela_positions.py --mode transfer --odd-only).
python -u -X utf8 leela_transfer.py [--from traces/climb/full] [--out traces/climb/transfer_configs.json]"""
import argparse
import glob
import json
from collections import Counter, defaultdict

import leela_climb as lc


def majority(cfgs):
    out = {}
    for v in list(lc.structures.NAMES) + list(lc.FAMILIES):
        c = Counter(cfg.get(v) for cfg in cfgs if cfg.get(v) is not None)
        out[v] = max(sorted(c), key=lambda f: c[f]) if c else {**lc.DEFAULT, **lc.DEFAULT_FAMILIES}[v]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="src", default="traces/climb/full")
    ap.add_argument("--out", default="traces/climb/transfer_configs.json")
    ap.add_argument("--key", default="AB", help="the perception key's groups (key_search.py: A structures, B families, C magnitudes, D "
                                                "the lean); AB is perceived_key_from's")
    args = ap.parse_args()
    import key_search as ks
    by = defaultdict(list)
    allf = []
    n = 0
    for fn in glob.glob(f"{args.src}/*.jsonl"):
        for line in open(fn, encoding="utf-8"):
            r = json.loads(line)
            if r["game"] % 2 or not r["found"] or r["default_move"] == r["strong"]:   # (only what the climb found: the default's own
                continue                                                           #  finds, the default configuration, swamped the majorities)
            n += 1
            if args.key in ("LK", "ALK"):   # the lean family and king-zone pressure (and, ALK, the structures on offer)
                key = "|".join(lc.lean_key(r.get("predicted"), r.get("default_move"), r["fen"], with_a=args.key == "ALK"))
            else:
                feats = ks.features(r.get("predicted"), r.get("predicted_families"), r.get("default_move"))
                key = "|".join(ks.key_of(feats, tuple(args.key))) if args.key != "AB" else \
                    "|".join(lc.perceived_key_from(r.get("predicted"), r.get("predicted_families")))
            by[key].append(r["cfg"])
            allf.append(r["cfg"])
    out = dict(global_=None, clusters={k: majority(v) for k, v in by.items()}, sizes={k: len(v) for k, v in by.items()},
               found_train=n, key=args.key)
    out["global"] = majority(allf)
    del out["global_"]
    json.dump(out, open(args.out, "w", encoding="utf-8"), indent=1)
    print(f"{n} found climbs in the even games; clusters {out['sizes']}")
    print("global:", out["global"])
    for k, v in sorted(out["clusters"].items()):
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
