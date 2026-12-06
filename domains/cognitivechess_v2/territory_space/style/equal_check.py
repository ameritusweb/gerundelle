"""Are the mismatches style or sample size? (The user, 2026-11-18: "I wonder if it's a coincidence that Vachier-Lagrave and Carlsen
match..."; the three players not matched best by their own mapping, Vachier-Lagrave, Ivanchuk and Gelfand, were among the smallest
samples, matched by three of the largest.)
  1. Equal samples: every player's mapping refitted on the same number of fit positions (the smallest player's, drawn at random), then
     every mapping scored on every player's held-out moves.
  2. Significance: for each player, a paired bootstrap over held-out games (positions within a game aren't independent) of the
     difference in mean log-likelihood between their own mapping and every other: the share of resamples where their own is better,
     and the 95% interval against the best other mapping.
python -u -X utf8 equal_check.py <players...> [--boot 1000] [--seed 0]"""
import argparse
import json
import multiprocessing as mp
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
from fit import Positions, fit, load, pooled_sd, subset
from readings import FEATURES

HERE = Path(__file__).parent
ALL = list(range(len(FEATURES)))


def parts(name, sd):
    P, whose, game = load(name)
    P.X = (P.X / sd).astype(np.float32)
    fit_mask = (game % 2 == 0) & (whose == 1)
    held_mask = (game % 2 == 1) & (whose == 1)
    return P, fit_mask, held_mask, game


def work_fit(job):
    name, sd, n, l2, seed = job
    P, fit_mask, _, _ = parts(name, sd)
    idx = np.nonzero(fit_mask)[0]
    pick = np.zeros(len(fit_mask), bool)
    pick[np.random.default_rng(seed).choice(idx, size=min(n, len(idx)), replace=False)] = True
    return name, fit(subset(P, pick), ALL, l2).tolist()


def work_score(job):
    """One player's held-out positions, each scored under every mapping: per-position log-likelihoods and the game of each."""
    name, sd, maps, boot, seed = job
    P, _, held_mask, game = parts(name, sd)
    H = subset(P, held_mask)
    games = game[held_mask]
    ll = {a: H.loglik(np.array(w), ALL)[0] for a, w in maps.items()}
    mean = {a: float(v.mean()) for a, v in ll.items()}
    others = [a for a in maps if a != name]
    best_other = max(others, key=lambda a: mean[a])
    # paired bootstrap over games
    ug = np.unique(games)
    by_game = {g: np.nonzero(games == g)[0] for g in ug}
    rng = np.random.default_rng(seed)
    own = ll[name]
    wins = {a: 0 for a in others}
    diffs_best = []
    for _ in range(boot):
        rows = np.concatenate([by_game[g] for g in rng.choice(ug, size=len(ug), replace=True)])
        o = own[rows].mean()
        for a in others:
            d = o - ll[a][rows].mean()
            if d > 0:
                wins[a] += 1
            if a == best_other:
                diffs_best.append(d)
    lo, hi = np.percentile(diffs_best, [2.5, 97.5])
    return name, dict(mean=mean, best_other=best_other, ci_vs_best=[float(lo), float(hi)],
                      p_own_better={a: wins[a] / boot for a in others}, n_held=int(H.n), n_games=int(len(ug)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("players", nargs="+")
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--l2", type=float, default=1.0)
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    names = args.players
    sd = pooled_sd(names)
    counts = {}
    for n in names:
        d = np.load(HERE / "data" / f"{n}.npz")
        counts[n] = int(np.sum((d["game"] % 2 == 0) & (d["whose"] == 1)))
    N = min(counts.values())
    print(f"equal samples: every mapping refitted on {N} fit positions (the smallest player's: {min(counts, key=counts.get)})", flush=True)
    with mp.get_context("spawn").Pool(min(16, len(names))) as pool:
        maps = dict(pool.map(work_fit, [(n, sd, N, args.l2, args.seed) for n in names], chunksize=1))
        scored = dict(pool.map(work_score, [(n, sd, maps, args.boot, args.seed) for n in names], chunksize=1))
    print("\nfor each player's held-out moves: the best mapping, the own mapping's rank, and the bootstrap (over games) of own minus the "
          "best other mapping")
    distinct = 0
    for b in names:
        r = scored[b]
        m = r["mean"]
        rank = 1 + sum(1 for a in names if m[a] > m[b])
        best = max(names, key=lambda a: m[a])
        lo, hi = r["ci_vs_best"]
        sig_worse = [a for a, p in r["p_own_better"].items() if p < 0.025]
        sig_better_all = all(p > 0.975 for p in r["p_own_better"].values())
        distinct += sig_better_all
        verdict = ("own mapping better than every other, significantly" if sig_better_all else
                   f"not separable from {', '.join(a for a, p in r['p_own_better'].items() if 0.025 <= p <= 0.975)}" +
                   (f"; significantly worse than {', '.join(sig_worse)}" if sig_worse else ""))
        print(f"  {b:<15} best {best:<15} own rank {rank:>2}; own - {r['best_other']}: [{lo:+.4f}, {hi:+.4f}] "
              f"({r['n_games']} games): {verdict}")
    print(f"\n{distinct} of {len(names)} players' own mapping beats every other significantly, on equal samples")
    (HERE / "equal_check.json").write_text(json.dumps(dict(N=N, maps=maps, scored=scored), indent=1))
    print(f"saved {HERE / 'equal_check.json'}")


if __name__ == "__main__":
    main()
