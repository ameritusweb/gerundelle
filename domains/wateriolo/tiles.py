"""The Wateriolo tile catalog (wateriolo/PLAN.md, step W).

A tile is a 3 x 3 of sub-cells holding one continuous pipe: a simple 4-connected path of sub-cells with exactly one entrance and one
exit, each a border sub-cell opening to a side of the tile, the two sides different (the user's design). A corner sub-cell touches two
sides, so a port there declares which side it opens to. Everything off the path is brick.

A tile is directed: water running from the entrance to the exit runs along its grain (1.2 a sub-cell), the other way athwart it (0.8).

My choices, stated: a pipe is at least 2 sub-cells long (MIN_LEN; the 1-cell corner tile, one sub-cell open to two sides, is left out:
with it the catalog is 73 shapes and 127 tiles); a port's position along its side is the sub-cell's column (north and south sides) or
row (east and west), so two neighbouring tiles join only where their ports sit at the same position; the deal draws, for every cell of
the grid, one of the 126 directed tiles and one of the eight placements (rotations and reflections) uniformly.

Counts (checked by check_world.py, matching an independent enumeration of 2026-12-05): 72 undirected shapes, 126 directed tiles, 18 of
them grain-reversible (some rotation or reflection reverses their grain), 1004 placed states; in 624 of the 806 (tile, pair of ports)
configurations the connection pins the grain.
"""
import functools
import random

N = 3
MIN_LEN = 2
SIDES = ("N", "E", "S", "W")
OPPOSITE = {"N": "S", "S": "N", "E": "W", "W": "E"}
ROT_SIDE = {"N": "E", "E": "S", "S": "W", "W": "N"}      # a quarter turn clockwise
FLIP_SIDE = {"N": "N", "S": "S", "E": "W", "W": "E"}     # a mirror left to right

CELLS = [(r, c) for r in range(N) for c in range(N)]


def sides_of(cell):
    r, c = cell
    out = []
    if r == 0:
        out.append("N")
    if r == N - 1:
        out.append("S")
    if c == 0:
        out.append("W")
    if c == N - 1:
        out.append("E")
    return out


def neighbours(cell):
    r, c = cell
    for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        rr, cc = r + dr, c + dc
        if 0 <= rr < N and 0 <= cc < N:
            yield (rr, cc)


def _paths():
    out = []

    def extend(path, seen):
        out.append(tuple(path))
        for n in neighbours(path[-1]):
            if n not in seen:
                seen.add(n)
                path.append(n)
                extend(path, seen)
                path.pop()
                seen.remove(n)

    for s in CELLS:
        extend([s], {s})
    return out


def _placed_forms():
    """Every placed tile: (path from entrance to exit, the entrance's side, the exit's side)."""
    forms = set()
    for p in _paths():
        if len(p) < MIN_LEN:
            continue
        for si in sides_of(p[0]):
            for so in sides_of(p[-1]):
                if si != so:
                    forms.add((p, si, so))
    return forms


@functools.lru_cache(maxsize=None)
def rotate(tile):
    """The tile turned a quarter turn clockwise."""
    p, si, so = tile
    return (tuple((c, N - 1 - r) for r, c in p), ROT_SIDE[si], ROT_SIDE[so])


@functools.lru_cache(maxsize=None)
def flip(tile):
    """The tile mirrored left to right."""
    p, si, so = tile
    return (tuple((r, N - 1 - c) for r, c in p), FLIP_SIDE[si], FLIP_SIDE[so])


def orbit(tile):
    out, cur = set(), tile
    for _ in range(4):
        cur = rotate(cur)
        out.add(cur)
        out.add(flip(cur))
    return out


def canon(tile):
    return min(orbit(tile))


def reverse(tile):
    p, si, so = tile
    return (tuple(reversed(p)), so, si)


PLACED = _placed_forms()
TILES = sorted({canon(t) for t in PLACED})          # the 126 directed tiles
SHAPES = sorted({min(canon(t), canon(reverse(t))) for t in PLACED})   # the 72 undirected shapes


def length(tile):
    return len(tile[0])


@functools.lru_cache(maxsize=None)
def port(tile, which):
    """The entrance ("A") or exit ("B") port: (side, position along that side)."""
    p, si, so = tile
    cell, side = (p[0], si) if which == "A" else (p[-1], so)
    r, c = cell
    return (side, c if side in ("N", "S") else r)


@functools.lru_cache(maxsize=None)
def ports(tile):
    return {port(tile, "A"): "A", port(tile, "B"): "B"}


def grain_reversible(tile):
    return canon(reverse(tile)) == canon(tile)


def deal(rng, n):
    """A random grid: for each cell a directed tile and a placement, both uniform (my choice)."""
    board = {}
    for r in range(n):
        for c in range(n):
            t = TILES[rng.randrange(len(TILES))]
            for _ in range(rng.randrange(4)):
                t = rotate(t)
            if rng.randrange(2):
                t = flip(t)
            board[(r, c)] = t
    return board


def text(tile):
    """The tile drawn: '#' brick, 'o' pipe, 'A' entrance, 'B' exit."""
    p, si, so = tile
    rows = [["#"] * N for _ in range(N)]
    for cell in p:
        rows[cell[0]][cell[1]] = "o"
    rows[p[0][0]][p[0][1]] = "A"
    rows[p[-1][0]][p[-1][1]] = "B"
    return "\n".join("".join(r) for r in rows)


if __name__ == "__main__":
    pinned = cases = 0
    for t in TILES:
        conf = {}
        for o in orbit(t):
            a, b = port(o, "A"), port(o, "B")
            conf.setdefault(frozenset((a, b)), set()).add(a)
        cases += len(conf)
        pinned += sum(1 for v in conf.values() if len(v) == 1)
    print(f"shapes {len(SHAPES)}, directed tiles {len(TILES)} ({sum(map(grain_reversible, TILES))} grain-reversible), placed states "
          f"{len(PLACED)}; configurations {cases}, grain pinned {pinned}")
    print(text(deal(random.Random(0), 1)[(0, 0)]))
