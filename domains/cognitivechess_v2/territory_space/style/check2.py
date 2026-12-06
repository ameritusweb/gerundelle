"""Granular mappings (readings2.py), on equal samples (the user, 2026-11-18: "be more granular"; "once some territory is acquired, then
other territory is built on top"; "maybe center control is slightly different, where maybe one square is included in one
interpretation but not another").
  1. Each player's mapping fitted on the same number of fit positions (the smallest player's), sparse conditional logit with L2.
  2. Every mapping scored on every player's held-out moves; a paired bootstrap over games: is each player's own mapping better than
     every other, significantly? (the count of distinct styles)
  3. Each player's square-control weights ("mine only" control) as an 8x8 map, from the player's side: their center, read off the fit.
  4. Builds on: each foundation's gated weights, bootstrapped over fit games; the gated readings whose weight differs from 0
     significantly (B valued differently once A is held).
python -u -X utf8 check2.py <players...> [--l2 5] [--boot 300]"""
import argparse
import json
import multiprocessing as mp
import sys
from pathlib import Path

import numpy as np
from scipy import sparse
from scipy.optimize import minimize

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from readings2 import BLOCKS, FOUNDATIONS, INDEX, NAMES

NF = len(NAMES)


class SP:
    """Positions with sparse move rows."""

    def __init__(self, X, chosen, start):
        self.X, self.chosen, self.start = X, chosen, start
        self.n = len(chosen)
        self.seg = np.repeat(np.arange(self.n), np.diff(start))
        self.idx = start[:-1] + chosen
        self.counts = np.diff(start)

    def loglik(self, w):
        s = self.X @ w
        m = np.maximum.reduceat(s, self.start[:-1])
        z = np.log(np.add.reduceat(np.exp(s - m[self.seg]), self.start[:-1])) + m
        return s[self.idx] - z


def load(name):
    d = np.load(HERE / "data2" / f"{name}.npz")
    X = sparse.csr_matrix((d["data"], d["indices"], d["indptr"]), shape=(len(d["indptr"]) - 1, NF))
    return X, d["chosen"], d["start"], d["whose"], d["game"]


def pick(X, chosen, start, keep):
    """Positions where keep: their rows stacked."""
    ids = np.nonzero(keep)[0]
    rows = np.concatenate([np.arange(start[i], start[i + 1]) for i in ids]) if len(ids) else np.zeros(0, int)
    counts = start[ids + 1] - start[ids]
    st = np.concatenate([[0], np.cumsum(counts)])
    return SP(X[rows], chosen[ids], st)


def scale_of(names):
    """Each feature's std over all move rows, pooled over the players (the same scale for everyone)."""
    n, s1, s2 = 0, np.zeros(NF), np.zeros(NF)
    for nm in names:
        X = load(nm)[0]
        n += X.shape[0]
        s1 += np.asarray(X.sum(0)).ravel()
        s2 += np.asarray(X.multiply(X).sum(0)).ravel()
    sd = np.sqrt(np.maximum(s2 / n - (s1 / n) ** 2, 0))
    sd[sd == 0] = 1.0
    return sd


def fit(P, l2):
    X = P.X

    def f(w):
        s = X @ w
        m = np.maximum.reduceat(s, P.start[:-1])
        e = np.exp(s - m[P.seg])
        zs = np.add.reduceat(e, P.start[:-1])
        ll = s[P.idx] - (np.log(zs) + m)
        p = e / zs[P.seg]
        r = -p
        r[P.idx] += 1.0
        grad = X.T @ r
        return -ll.sum() + 0.5 * l2 * w @ w, -grad + l2 * w

    return minimize(f, np.zeros(X.shape[1]), jac=True, method="L-BFGS-B", options=dict(maxiter=400)).x


def parts(name, sd):
    X, chosen, start, whose, game = load(name)
    X = (X @ sparse.diags(1.0 / sd)).tocsr()
    return X, chosen, start, whose, game


def work_fit(job):
    name, sd, N, l2, seed, boot = job
    X, chosen, start, whose, game = parts(name, sd)
    fit_mask = (game % 2 == 0) & (whose == 1)
    idx = np.nonzero(fit_mask)[0]
    rng = np.random.default_rng(seed)
    chosen_ids = rng.choice(idx, size=min(N, len(idx)), replace=False)
    keep = np.zeros(len(fit_mask), bool)
    keep[chosen_ids] = True
    w = fit(pick(X, chosen, start, keep), l2)
    # builds on: the gated weights bootstrapped over fit games (refits on resampled games)
    gated = [INDEX[n] for b in FOUNDATIONS for n in BLOCKS[f"builds_on_{b}"]]
    games = np.unique(game[chosen_ids])
    samples = []
    for _ in range(boot):
        gs = set(rng.choice(games, size=len(games), replace=True).tolist())
        k2 = keep & np.isin(game, list(gs))
        samples.append(fit(pick(X, chosen, start, k2), l2)[gated])
    samples = np.array(samples) if samples else np.zeros((0, len(gated)))
    return name, dict(w=w.tolist(), gated_idx=gated, gated_lo=np.percentile(samples, 2.5, axis=0).tolist() if boot else None,
                      gated_hi=np.percentile(samples, 97.5, axis=0).tolist() if boot else None)


def work_score(job):
    name, sd, maps, nboot, seed = job
    X, chosen, start, whose, game = parts(name, sd)
    held = (game % 2 == 1) & (whose == 1)
    H = pick(X, chosen, start, held)
    games = game[held]
    ll = {a: H.loglik(np.array(w)) for a, w in maps.items()}
    ug = np.unique(games)
    by = {g: np.nonzero(games == g)[0] for g in ug}
    rng = np.random.default_rng(seed)
    wins = {a: 0 for a in maps if a != name}
    for _ in range(nboot):
        rows = np.concatenate([by[g] for g in rng.choice(ug, size=len(ug), replace=True)])
        o = ll[name][rows].mean()
        for a in wins:
            wins[a] += o > ll[a][rows].mean()
    return name, dict(mean={a: float(v.mean()) for a, v in ll.items()}, p_own_better={a: c / nboot for a, c in wins.items()},
                      n_held=int(H.n), random=float(-np.log(H.counts).mean()))


def board_map(w, sd, prefix):
    """An 8x8 map of a block's per-square weights (in readings' units), from the player's side: rank 8 at the top."""
    rows = []
    for r in range(7, -1, -1):
        rows.append(" ".join(f"{w[INDEX[f'{prefix}{chr(97 + f)}{r + 1}']] / sd[INDEX[f'{prefix}{chr(97 + f)}{r + 1}']]:+5.2f}"
                             for f in range(8)))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("players", nargs="+")
    ap.add_argument("--l2", type=float, default=5.0)
    ap.add_argument("--boot", type=int, default=300)
    ap.add_argument("--gate-boot", type=int, default=20)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    names = args.players
    sd = scale_of(names)
    counts = {}
    for n in names:
        d = np.load(HERE / "data2" / f"{n}.npz")
        counts[n] = int(np.sum((d["game"] % 2 == 0) & (d["whose"] == 1)))
    N = min(counts.values())
    print(f"granular: {NF} readings; every mapping fitted on {N} positions (the smallest player's)", flush=True)
    with mp.get_context("spawn").Pool(min(16, len(names))) as pool:
        fits = dict(pool.map(work_fit, [(n, sd, N, args.l2, args.seed, args.gate_boot) for n in names], chunksize=1))
        maps = {n: fits[n]["w"] for n in names}
        scored = dict(pool.map(work_score, [(n, sd, maps, args.boot, args.seed) for n in names], chunksize=1))
    print("\n1-2. each player's held-out moves: own mapping's rank, and whether it beats every other significantly (bootstrap over games)")
    distinct = 0
    for b in names:
        m = scored[b]["mean"]
        rank = 1 + sum(1 for a in names if m[a] > m[b])
        p = scored[b]["p_own_better"]
        sig = all(v > 0.975 for v in p.values())
        distinct += sig
        close = [a for a, v in p.items() if v <= 0.975]
        print(f"  {b:<15} own rank {rank:>2} (own {m[b]:.4f}, random {scored[b]['random']:.4f}); "
              + ("distinct from every other" if sig else f"not separable from {', '.join(close)}"))
    print(f"\n{distinct} of {len(names)} players distinct from every other, on equal samples")
    print("\n3. square control (mine only), from the player's side, rank 8 at the top: each player's center, read off the fit")
    for n in names:
        print(f"  {n}")
        for row in board_map(maps[n], sd, "ctl_mine_"):
            print("    " + row)
    print("\n4. builds on: gated readings whose weight differs from 0 (95% bootstrap over fit games), per player")
    for n in names:
        f = fits[n]
        if f["gated_lo"] is None:
            continue
        sig = [(NAMES[i], (lo + hi) / 2 / sd[i]) for i, lo, hi in zip(f["gated_idx"], f["gated_lo"], f["gated_hi"]) if lo > 0 or hi < 0]
        sig.sort(key=lambda x: -abs(x[1]))
        print(f"  {n:<15} {len(sig)} significant: " + "; ".join(f"{s.replace('gate_', '').replace('__', ' -> ')} {v:+.2f}" for s, v in sig[:8]))
    (HERE / "check2.json").write_text(json.dumps(dict(N=N, sd=sd.tolist(), fits=fits, scored=scored), indent=1))
    print(f"\nsaved {HERE / 'check2.json'}")


if __name__ == "__main__":
    main()
