"""Builds on, by held-out prediction, and each expert's center by region (the user, 2026-11-18: "yes, do it", after check2.py: per-square
control too noisy to read a center; builds-on's 20-refit percentile test too loose).
  1. Builds on: per player, a base mapping (granular and coarse readings, no gates) and the base with one foundation's gated readings,
     each fitted on the same fit positions; the gain in held-out mean log-likelihood, and a paired bootstrap over held-out games: the
     share of resamples where the gated mapping predicts better. A foundation is the player's when its gates help significantly.
  2. Center by region: the per-square readings summed into regions (core d4 d5 e4 e5; the ring c3-f3, c6-f6, c4 c5 f4 f5; each flank,
     files a-b and g-h, in each half; the rest), control (mine only, shared, theirs only) and placement (any piece of mine), with the other
     non-square readings; refitted on resampled fit games for intervals.
python -u -X utf8 check3.py <players...> [--l2 200] [--boot 300] [--region-boot 40]"""
import argparse
import json
import multiprocessing as mp
import sys
from pathlib import Path

import numpy as np
from scipy import sparse

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from check2 import SP, fit, load, pick, scale_of
from readings2 import BLOCKS, FOUNDATIONS, INDEX, NAMES

NF = len(NAMES)
GATED = {g: [INDEX[n] for n in BLOCKS[f"builds_on_{g}"]] for g in FOUNDATIONS}
BASE = [i for i in range(NF) if not NAMES[i].startswith("gate_")]
CORE = {"d4", "d5", "e4", "e5"}
RING = {"c3", "d3", "e3", "f3", "c6", "d6", "e6", "f6", "c4", "c5", "f4", "f5"}


def region(sq):
    if sq in CORE:
        return "core"
    if sq in RING:
        return "ring"
    f, r = sq[0], int(sq[1])
    half = "own" if r <= 4 else "theirs"
    if f in "ab":
        return f"queen_flank_{half}"
    if f in "gh":
        return f"king_flank_{half}"
    return f"middle_{half}"


REGIONS = ["core", "ring", "queen_flank_own", "queen_flank_theirs", "king_flank_own", "king_flank_theirs", "middle_own", "middle_theirs"]


def region_matrix():
    """A (NF x M) matrix taking the granular readings to the region model's: per-square control and placement summed by region, the
    other non-square, non-gated readings kept as they are. -> (matrix, names)"""
    cols, names = [], []
    rows = []
    for kind in ("ctl_mine", "ctl_shared", "ctl_theirs"):
        for reg in REGIONS:
            names.append(f"{kind}@{reg}")
            rows.append([INDEX[f"{kind}_{c}{r}"] for c in "abcdefgh" for r in range(1, 9) if region(f"{c}{r}") == reg])
    for reg in REGIONS:
        names.append(f"place@{reg}")
        rows.append([INDEX[f"occ_{k}_{c}{r}"] for k in "PNBRQK" for c in "abcdefgh" for r in range(1, 9) if region(f"{c}{r}") == reg])
    keep = [i for i in BASE if not NAMES[i].startswith(("ctl_", "occ_"))]
    for i in keep:
        names.append(NAMES[i])
        rows.append([i])
    M = sparse.lil_matrix((NF, len(rows)))
    for j, idx in enumerate(rows):
        for i in idx:
            M[i, j] = 1.0
    return M.tocsr(), names


def parts(name, sd):
    X, chosen, start, whose, game = load(name)
    return (X @ sparse.diags(1.0 / sd)).tocsr(), chosen, start, whose, game


def with_cols(P, cols):
    return SP(P.X[:, cols], P.chosen, P.start)


def work(job):
    name, sd, N, l2, seed, boot, rboot = job
    X, chosen, start, whose, game = parts(name, sd)
    rng = np.random.default_rng(seed)
    fit_ids = np.nonzero((game % 2 == 0) & (whose == 1))[0]
    sel = np.zeros(len(game), bool)
    sel[rng.choice(fit_ids, size=min(N, len(fit_ids)), replace=False)] = True
    F = pick(X, chosen, start, sel)
    held = (game % 2 == 1) & (whose == 1)
    H = pick(X, chosen, start, held)
    games = game[held]
    ug = np.unique(games)
    by = {g: np.nonzero(games == g)[0] for g in ug}
    resamples = [np.concatenate([by[g] for g in rng.choice(ug, size=len(ug), replace=True)]) for _ in range(boot)]
    # 1. builds on
    wb = fit(with_cols(F, BASE), l2)
    llb = with_cols(H, BASE).loglik(wb)
    found = {}
    for g in FOUNDATIONS:
        cols = BASE + GATED[g]
        wg = fit(with_cols(F, cols), l2)
        llg = with_cols(H, cols).loglik(wg)
        d = llg - llb
        share = float(np.mean([d[r].mean() > 0 for r in resamples]))
        found[g] = dict(gain=float(d.mean()), p_better=share)
    # 2. center by region
    R, rnames = region_matrix()
    FR = SP((F.X @ R).tocsr(), F.chosen, F.start)
    w = fit(FR, l2)
    fit_games = np.unique(game[sel])
    samples = []
    for _ in range(rboot):
        gs = rng.choice(fit_games, size=len(fit_games), replace=True)
        k2 = sel & np.isin(game, gs)
        P2 = pick(X, chosen, start, k2)
        samples.append(fit(SP((P2.X @ R).tocsr(), P2.chosen, P2.start), l2))
    samples = np.array(samples)
    reg = {}
    for j, n in enumerate(rnames):
        if "@" in n:
            reg[n] = (float(w[j]), float(np.percentile(samples[:, j], 2.5)), float(np.percentile(samples[:, j], 97.5)))
    return name, dict(found=found, regions=reg, base_ll=float(llb.mean()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("players", nargs="+")
    ap.add_argument("--l2", type=float, default=200.0)
    ap.add_argument("--boot", type=int, default=300)
    ap.add_argument("--region-boot", type=int, default=40)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    names = args.players
    sd = scale_of(names)
    counts = {n: int(np.sum((np.load(HERE / "data2" / f"{n}.npz")["game"] % 2 == 0) & (np.load(HERE / "data2" / f"{n}.npz")["whose"] == 1)))
              for n in names}
    N = min(counts.values())
    with mp.get_context("spawn").Pool(min(16, len(names))) as pool:
        res = dict(pool.map(work, [(n, sd, N, args.l2, args.seed, args.boot, args.region_boot) for n in names], chunksize=1))
    print(f"1. builds on: the gain in held-out log-likelihood from each foundation's gates, and the bootstrap share better (* above 0.975)")
    print(f"{'player':<15}" + "".join(f"{g:>17}" for g in FOUNDATIONS))
    for n in names:
        f = res[n]["found"]
        print(f"{n:<15}" + "".join(f"{f[g]['gain']:>+10.4f} {f[g]['p_better']:>4.2f}{'*' if f[g]['p_better'] > 0.975 else ' '}" for g in FOUNDATIONS))
    print("\n2. center by region: weights per square of the region (readings' scaled units), 95% interval over resampled fit games; "
          "* the interval excludes 0")
    for kind in ("ctl_mine", "place"):
        print(f"\n  {kind}" + "".join(f"{r:>22}" for r in REGIONS))
        for n in names:
            row = []
            for r in REGIONS:
                v, lo, hi = res[n]["regions"][f"{kind}@{r}"]
                row.append(f"{v:+.2f} [{lo:+.2f},{hi:+.2f}]{'*' if lo > 0 or hi < 0 else ' '}")
            print(f"  {n:<13}" + "".join(f"{x:>22}" for x in row))
    (HERE / "check3.json").write_text(json.dumps(dict(N=N, res=res, regions=REGIONS, foundations=FOUNDATIONS), indent=1))
    print(f"\nsaved {HERE / 'check3.json'}")


if __name__ == "__main__":
    main()
