"""The regularisation for the granular fit (check2.py): one player's fit half against their held-out half, over a range of L2
strengths; the one predicting held-out moves best is used for every player. (The smoke test overfit: 889 weights on ~390 positions
scored worse than random.)  python -u -X utf8 tune2.py <player> [--l2 1 5 20 50 200 500]"""
import argparse
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from check2 import fit, parts, pick, scale_of


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("player")
    ap.add_argument("--l2", type=float, nargs="+", default=[1, 5, 20, 50, 200, 500])
    args = ap.parse_args()
    sd = scale_of([args.player])
    X, chosen, start, whose, game = parts(args.player, sd)
    F = pick(X, chosen, start, (game % 2 == 0) & (whose == 1))
    H = pick(X, chosen, start, (game % 2 == 1) & (whose == 1))
    print(f"{args.player}: fit {F.n} positions, held {H.n}; random {-np.log(H.counts).mean():.4f}", flush=True)
    for l2 in args.l2:
        w = fit(F, l2)
        print(f"  l2 {l2:>6}: held-out mean log-likelihood {H.loglik(w).mean():.4f}", flush=True)


if __name__ == "__main__":
    main()
