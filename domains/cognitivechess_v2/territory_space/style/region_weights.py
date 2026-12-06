"""The region model's full weights per player (check3.py's center-by-region fit, refitted without the bootstrap), saved with their
names, so the center can be converted in the same unit as piece safety in the same fit (make_profiles.py, v2).
python -u -X utf8 region_weights.py <players...> [--l2 200]  -> region_weights.json"""
import argparse
import json
import multiprocessing as mp
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from check2 import SP, fit, pick, scale_of
from check3 import parts, region_matrix


def work(job):
    name, sd, N, l2, seed = job
    X, chosen, start, whose, game = parts(name, sd)
    rng = np.random.default_rng(seed)
    fit_ids = np.nonzero((game % 2 == 0) & (whose == 1))[0]
    sel = np.zeros(len(game), bool)
    sel[rng.choice(fit_ids, size=min(N, len(fit_ids)), replace=False)] = True
    F = pick(X, chosen, start, sel)
    R, rnames = region_matrix()
    # the scale of each region column, in raw counts: the mean of its squares' scales (a region column is a sum of scaled squares)
    Rd = np.asarray(R.todense())
    col_scale = []
    for j in range(Rd.shape[1]):
        rows = np.nonzero(Rd[:, j])[0]
        col_scale.append(float(np.mean([sd[i] for i in rows])))
    w = fit(SP((F.X @ R).tocsr(), F.chosen, F.start), l2)
    return name, dict(names=rnames, w=w.tolist(), scale=col_scale)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("players", nargs="+")
    ap.add_argument("--l2", type=float, default=200.0)
    args = ap.parse_args()
    names = args.players
    sd = scale_of(names)
    counts = {n: int(np.sum((np.load(HERE / "data2" / f"{n}.npz")["game"] % 2 == 0) & (np.load(HERE / "data2" / f"{n}.npz")["whose"] == 1)))
              for n in names}
    N = min(counts.values())
    with mp.get_context("spawn").Pool(min(16, len(names))) as pool:
        res = dict(pool.map(work, [(n, sd, N, args.l2, 0) for n in names], chunksize=1))
    (HERE / "region_weights.json").write_text(json.dumps(res, indent=1))
    print(f"saved {HERE / 'region_weights.json'} ({len(res)} players)")


if __name__ == "__main__":
    main()
