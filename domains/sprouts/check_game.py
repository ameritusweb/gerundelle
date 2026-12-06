"""Step G's checks of game.py, with no mind (PLAN.md sec. 7): invariants on random games, game lengths, and the solver against the known
results (Applegate, Jacobson, Sleator 1991: the first player wins at n = 3, 4, 5 and loses at n = 1, 2, 6, 7).

    python -X utf8 check_game.py [--games 2000] [--max-n 5] [--solve-n 5]"""
import argparse
import random
import sys
import time

from game import LIVES, Position, Solver


def random_game(n, rng):
    pos = Position(n)
    pos.check()
    lengths = []
    while True:
        mvs = pos.moves()
        if not mvs:
            break
        lengths.append(len(mvs))
        pos.apply(rng.choice(mvs))
        pos.check()
    return pos, lengths


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", type=int, default=2000)
    ap.add_argument("--max-n", type=int, default=5)
    ap.add_argument("--solve-n", type=int, default=5)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()
    rng = random.Random(args.seed)
    for n in range(2, args.max_n + 1):
        lens, branch, survivors = [], [], []
        for _ in range(args.games // (args.max_n - 1)):
            pos, b = random_game(n, rng)
            lens.append(pos.moves_made)
            branch += b
            survivors.append(sum(1 for s in pos.degree if pos.lives(s) > 0))
            assert 2 * n <= pos.moves_made <= LIVES * n - 1, (n, pos.moves_made)
            assert pos.moves_made == LIVES * n - sum(pos.lives(s) for s in pos.degree), "moves = 3n - lives left"
            assert all(pos.lives(s) <= 1 for s in pos.degree), "a survivor has one life (two could loop)"
            assert all(pos.settled(r) for r in pos.regions)
        print(f"n={n}: {len(lens)} random games, length {min(lens)}-{max(lens)} (bounds {2 * n}-{LIVES * n - 1}), "
              f"survivors {min(survivors)}-{max(survivors)}, legal moves per position {min(branch)}-{max(branch)} "
              f"(mean {sum(branch) / len(branch):.1f}); invariants held every move", flush=True)
    expected = {1: False, 2: False, 3: True, 4: True, 5: True, 6: False, 7: False}
    for n in range(1, args.solve_n + 1):
        s = Solver()
        t0 = time.time()
        g = s.nimber(Position(n))
        dt = time.time() - t0
        ok = (g != 0) == expected[n]
        print(f"n={n}: nimber {g}, first player {'wins' if g else 'loses'} ({'as known' if ok else 'WRONG'}); "
              f"{s.nodes} lands solved, {dt:.1f} s", flush=True)
        if not ok:
            sys.exit(1)
    # a few positions: the winning moves exist iff the nim-sum is not 0
    s = Solver()
    for _ in range(50):
        pos = Position(3)
        for _ in range(rng.randrange(0, 4)):
            mvs = pos.moves()
            if not mvs:
                break
            pos.apply(rng.choice(mvs))
        wins = s.winning(pos)
        assert (len(wins) > 0) == (s.nimber(pos) != 0), (pos.regions, wins)
    print("winning moves exist exactly where the nim-sum is not 0 (50 positions at n=3)")


if __name__ == "__main__":
    main()
