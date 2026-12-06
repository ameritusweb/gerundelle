"""Fitting territory mappings to players' choices (STYLE.md). A mapping is a weight per reading; a move's value is its readings' change
weighted; the choice model is a softmax over the legal moves (conditional logit), fitted by L-BFGS with L2. Games are split by game (even
fit, odd held out). For each player: their own moves and, as the baseline, their opponents' moves in the same games.
  - held-out mean log-likelihood per position, top-1 and top-3 accuracy, against random and material alone
  - forward selection over the concept groups: the combination that most matches, in the order it was chosen
  - each player's full mapping scored on every player's held-out moves (does a mapping match its own player best?)
  - the full mapping's weights, per player (in readings' own units)
python -X utf8 fit.py carlsen kasparov karpov anand kramnik [--l2 1.0]"""
import argparse
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

sys.path.insert(0, str(Path(__file__).parent))
from readings import FEATURES, GROUPS, INDEX

HERE = Path(__file__).parent


class Positions:
    def __init__(self, X, chosen, start):
        self.X, self.chosen, self.start = X, chosen, start
        self.n = len(chosen)
        self.seg = np.repeat(np.arange(self.n), np.diff(start))   # the position of every move row
        self.idx = start[:-1] + chosen                              # the row of each chosen move
        self.counts = np.diff(start)

    def loglik(self, w, cols):
        s = self.X[:, cols] @ w
        m = np.maximum.reduceat(s, self.start[:-1])
        z = np.log(np.add.reduceat(np.exp(s - m[self.seg]), self.start[:-1])) + m
        return s[self.idx] - z, s

    def stats(self, w, cols):
        ll, s = self.loglik(w, cols)
        # ties broken at random, in expectation (first a tie counted as a win, and material alone, tying every quiet move, out-scored
        # the full mapping); vectorized over positions
        v = s[self.idx][self.seg]
        greater = np.add.reduceat((s > v).astype(np.int64), self.start[:-1])
        equal = np.add.reduceat((s == v).astype(np.int64), self.start[:-1]) - 1
        top1 = np.where(greater == 0, 1.0 / (1 + equal), 0.0)
        slots = 3 - greater
        top3 = np.where(slots > 0, np.minimum(1.0, slots / (1 + equal)), 0.0)
        return dict(ll=float(ll.mean()), top1=float(np.mean(top1)), top3=float(np.mean(top3)),
                    random_ll=float(-np.log(self.counts).mean()), random_top1=float(np.mean(1.0 / self.counts)))


def subset(P, keep):
    """Positions P restricted to positions where keep (bool per position)."""
    starts, rows, chosen = [0], [], []
    for i in np.nonzero(keep)[0]:
        a, b = P.start[i], P.start[i + 1]
        rows.append(P.X[a:b])
        chosen.append(P.chosen[i])
        starts.append(starts[-1] + (b - a))
    return Positions(np.concatenate(rows) if rows else np.zeros((0, P.X.shape[1]), np.float32), np.array(chosen), np.array(starts))


def fit(P, cols, l2):
    k = len(cols)
    X = P.X[:, cols].astype(np.float64)

    def f(w):
        s = X @ w
        m = np.maximum.reduceat(s, P.start[:-1])
        e = np.exp(s - m[P.seg])
        zsum = np.add.reduceat(e, P.start[:-1])
        ll = s[P.idx] - (np.log(zsum) + m)
        p = e / zsum[P.seg]
        grad = X[P.idx].sum(0) - (X * p[:, None]).sum(0)
        return -(ll.sum()) + 0.5 * l2 * w @ w, -(grad) + l2 * w

    r = minimize(f, np.zeros(k), jac=True, method="L-BFGS-B", options=dict(maxiter=500))
    return r.x


def load(name):
    d = np.load(HERE / "data" / f"{name}.npz")
    X, chosen, start, whose, game = d["X"], d["chosen"], d["start"], d["whose"], d["game"]
    sd = X.std(0)
    sd[sd == 0] = 1.0
    P = Positions(X, chosen, start)
    return P, whose, game


def split_of(name, sd):
    P, whose, game = load(name)
    P.X = (P.X / sd).astype(np.float32)
    fit_mask, held_mask = (game % 2 == 0), (game % 2 == 1)
    return dict(me_fit=subset(P, fit_mask & (whose == 1)), me_held=subset(P, held_mask & (whose == 1)),
                opp_fit=subset(P, fit_mask & (whose == 0)), opp_held=subset(P, held_mask & (whose == 0)))


def work_fit(job):
    """One player's fits (a worker process): the full mapping, material alone, the opponents' mapping, and forward selection."""
    name, sd, l2 = job
    s = split_of(name, sd)
    allcols = list(range(len(FEATURES)))
    mat = [INDEX[f] for f in GROUPS["material"]]
    w = fit(s["me_fit"], allcols, l2)
    wm = fit(s["me_fit"], mat, l2)
    wo = fit(s["opp_fit"], allcols, l2)
    out = dict(name=name, n_fit=s["me_fit"].n, n_held=s["me_held"].n, full=w.tolist(), opp=wo.tolist(),
               stats=s["me_held"].stats(w, allcols), material=s["me_held"].stats(wm, mat), opp_stats=s["opp_held"].stats(wo, allcols))
    chosen, cols, steps = [], [], []
    prev = float(-np.log(s["me_held"].counts).mean())
    while len(chosen) < len(GROUPS):
        cand = []
        for g, fs in GROUPS.items():
            if g in chosen:
                continue
            c = cols + [INDEX[f] for f in fs]
            wc = fit(s["me_fit"], c, l2)
            cand.append((float(s["me_held"].loglik(wc, c)[0].mean()), g, c))
        ll, g, c = max(cand)
        steps.append((g, ll - prev))
        chosen.append(g)
        cols, prev = c, ll
    out["steps"] = steps
    return out


def work_cross(job):
    """One player's held-out moves scored by every player's mapping (a worker process)."""
    name, sd, maps = job
    s = split_of(name, sd)
    allcols = list(range(len(FEATURES)))
    return name, {a: float(s["me_held"].loglik(np.array(w), allcols)[0].mean()) for a, w in maps.items()}


def pooled_sd(names):
    """The std of every move row's readings, pooled over the players (the same scale for every player, so weights compare)."""
    n, s1, s2 = 0, 0.0, 0.0
    for name in names:
        X = np.load(HERE / "data" / f"{name}.npz")["X"].astype(np.float64)
        n += len(X)
        s1 = s1 + X.sum(0)
        s2 = s2 + (X * X).sum(0)
    sd = np.sqrt(np.maximum(s2 / n - (s1 / n) ** 2, 0))
    sd[sd == 0] = 1.0
    return sd


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("players", nargs="+")
    ap.add_argument("--l2", type=float, default=1.0)
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--out", default=str(HERE / "fit_results.json"))
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    import json
    import multiprocessing as mp
    names = args.players
    sd = pooled_sd(names)
    with mp.get_context("spawn").Pool(min(args.workers, len(names))) as pool:
        res = {r["name"]: r for r in pool.map(work_fit, [(n, sd, args.l2) for n in names], chunksize=1)}
        maps = {n: res[n]["full"] for n in names}
        cross = dict(pool.map(work_cross, [(n, sd, maps) for n in names], chunksize=1))
    print(f"{'player':<15} {'positions fit/held':>18} {'random top1':>11} {'material top1':>13} {'full top1':>9} {'full top3':>9} "
          f"{'ll random':>9} {'ll full':>8} {'opp top1':>8}")
    for n in names:
        r = res[n]
        st, sm, so = r["stats"], r["material"], r["opp_stats"]
        print(f"{n:<15} {r['n_fit']:>8}/{r['n_held']:<9} {st['random_top1']:>11.3f} {sm['top1']:>13.3f} {st['top1']:>9.3f} "
              f"{st['top3']:>9.3f} {st['random_ll']:>9.3f} {st['ll']:>8.3f} {so['top1']:>8.3f}")
    print("\nforward selection over concept groups (held-out mean log-likelihood gained by each addition):")
    for n in names:
        print(f"  {n:<14} " + " > ".join(f"{g} ({d:+.3f})" for g, d in res[n]["steps"]))
    print("\neach player's mapping on each player's held-out moves: for each player's moves, the mapping that matches them best")
    for b in names:
        best = max(names, key=lambda a: cross[b][a])
        own = cross[b][b]
        rank = 1 + sum(1 for a in names if cross[b][a] > own)
        print(f"  {b:<14} best: {best:<14} own mapping ranks {rank} of {len(names)} (own {own:.4f}, best {cross[b][best]:.4f})")
    print("\nweights of the full mapping, in readings' own units (a move's value per unit change):")
    print(f"{'reading':<20}" + "".join(f"{n[:9]:>10}" for n in names))
    for i, f in enumerate(FEATURES):
        print(f"{f:<20}" + "".join(f"{res[n]['full'][i] / sd[i]:>10.3f}" for n in names))
    Path(args.out).write_text(json.dumps(dict(features=FEATURES, groups=GROUPS, sd=sd.tolist(), results=res, cross=cross), indent=1))
    print(f"\nsaved {args.out}")


def main_old():
    ap = argparse.ArgumentParser()
    ap.add_argument("players", nargs="+")
    ap.add_argument("--l2", type=float, default=1.0)
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    data = {}
    for name in args.players:
        P, whose, game = load(name)
        # scale by the pooled std of all move rows, the same for every player (so weights compare)
        data[name] = (P, whose, game)
    pooled = np.concatenate([data[n][0].X for n in args.players])
    sd = pooled.std(0)
    sd[sd == 0] = 1.0
    for n in args.players:
        data[n][0].X = (data[n][0].X / sd).astype(np.float32)
    split = {}
    for n in args.players:
        P, whose, game = data[n]
        fit_mask, held_mask = (game % 2 == 0), (game % 2 == 1)
        split[n] = dict(me_fit=subset(P, fit_mask & (whose == 1)), me_held=subset(P, held_mask & (whose == 1)),
                        opp_fit=subset(P, fit_mask & (whose == 0)), opp_held=subset(P, held_mask & (whose == 0)))
    allcols = list(range(len(FEATURES)))
    mat = [INDEX[f] for f in GROUPS["material"]]
    full = {}
    print(f"{'player':<10} {'positions fit/held':>18} {'random top1':>11} {'material top1':>13} {'full top1':>9} {'full top3':>9} "
          f"{'ll random':>9} {'ll full':>8}")
    for n in args.players:
        s = split[n]
        w = fit(s["me_fit"], allcols, args.l2)
        full[n] = w
        wm = fit(s["me_fit"], mat, args.l2)
        st, sm = s["me_held"].stats(w, allcols), s["me_held"].stats(wm, mat)
        print(f"{n:<10} {s['me_fit'].n:>8}/{s['me_held'].n:<9} {st['random_top1']:>11.3f} {sm['top1']:>13.3f} {st['top1']:>9.3f} "
              f"{st['top3']:>9.3f} {st['random_ll']:>9.3f} {st['ll']:>8.3f}")
        wo = fit(s["opp_fit"], allcols, args.l2)
        full[n + "_opp"] = wo
        so = s["opp_held"].stats(wo, allcols)
        print(f"{'  opponents':<10} {s['opp_fit'].n:>8}/{s['opp_held'].n:<9} {so['random_top1']:>11.3f} {'':>13} {so['top1']:>9.3f} "
              f"{so['top3']:>9.3f} {so['random_ll']:>9.3f} {so['ll']:>8.3f}")

    print("\nforward selection over concept groups (held-out mean log-likelihood after each addition):")
    for n in args.players:
        s = split[n]
        chosen, cols, steps = [], [], []
        best_prev = s["me_held"].stats(np.zeros(0), [])["ll"] if False else float(-np.log(s["me_held"].counts).mean())
        while len(chosen) < len(GROUPS):
            cand = []
            for g, fs in GROUPS.items():
                if g in chosen:
                    continue
                c = cols + [INDEX[f] for f in fs]
                w = fit(s["me_fit"], c, args.l2)
                cand.append((float(s["me_held"].loglik(w, c)[0].mean()), g, c))
            ll, g, c = max(cand)
            steps.append((g, ll - best_prev))
            chosen.append(g)
            cols = c
            best_prev = ll
        print(f"  {n:<9} " + " > ".join(f"{g} (+{d:.3f})" for g, d in steps))

    print("\neach player's mapping on each player's held-out moves (mean log-likelihood; the row's best in brackets):")
    names = args.players
    print("mapping / moves".ljust(16) + "".join(f"{m:>11}" for m in names))
    table = {}
    for a in names:
        table[a] = {b: split[b]["me_held"].stats(full[a], allcols)["ll"] for b in names}
    for a in names:
        print(f"{a:<16}" + "".join(f"{table[a][b]:>11.3f}" for b in names))
    print("  (a style is visible where each column's best is its own player's mapping)")
    for b in names:
        best = max(names, key=lambda a: table[a][b])
        print(f"  {b}'s moves are matched best by {best}'s mapping" + ("" if best == b else f" (own: {table[b][b]:.3f}, best {table[best][b]:.3f})"))

    print("\nweights of the full mapping, in readings' own units (a move's value per unit change):")
    print(f"{'reading':<20}" + "".join(f"{n:>11}" for n in names) + "".join(f"{n[:6] + '_opp':>11}" for n in names))
    for i, f in enumerate(FEATURES):
        print(f"{f:<20}" + "".join(f"{full[n][i] / sd[i]:>11.3f}" for n in names) + "".join(f"{full[n + '_opp'][i] / sd[i]:>11.3f}" for n in names))


if __name__ == "__main__":
    main()
