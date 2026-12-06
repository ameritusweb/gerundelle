"""Sprouts: the planar map, its legal moves, and exact ground truth (PLAN.md sec. 1 and step G).

The representation is Applegate, Jacobson and Sleator's (1991): a position is a set of regions; a region a set of boundaries; a
boundary the cyclic walk of spot *visits* around it. A spot of degree d is visited max(1, d) times over the whole map (one visit per
angular sector between its lines; an isolated spot has one sector). Spots and regions are named in the order made and never reused.

A move joins two visits in one region (lives: a spot takes at most three lines; a loop takes two of one spot's):
- on different boundaries P = (a, A...) and Q = (b, B...) the boundaries merge into one, (a, n, b, B..., b, n, a, A...), each endpoint's
  sector split in two by the new line, except an isolated endpoint, whose one sector stays one: (a, n, b, B..., b, n);
- on the same boundary P at visits i <= j the region divides: side 1 is (a, n, b, p[j+1], ..., p[i-1]) and side 2 is
  (a, p[i+1], ..., p[j-1], b, n); a loop in one sector (i == j) has side 1 (a, n, a, p[i+1], ..., p[i-1]) and side 2 (a, n) inside the
  loop (an isolated spot's loop: (a, n) both sides). Every other boundary of the region goes to one side or the other, and every
  distribution is a move of its own (the game has them all; on the sphere the two sides are alike).

Ground truth (the solver): the game is impartial, so a position's value is the nim-sum of its lands (regions joined by spots that
still have lives; a region nobody can move in is settled and counts nothing). nimber(land) = mex over its moves of the nim-sum of
what results. The player to move wins iff the nim-sum is not 0; a move wins iff it leaves 0. Lands are memoized by a canonical key:
spent spots are alike (each spent visit a placeholder, runs of them folded), live spots relabelled by colour refinement, ties broken
by trying every relabelling of a tied class.

My choices, named: the sphere (no outer region); a boundary of spent visits only is dropped from the key (nothing can happen on it) and
a settled region from the land (nothing can happen in it); the names of the doings live in world.py, not here."""
import itertools
from functools import lru_cache


LIVES = 3


class Move:
    """One legal move: in region `rid`, join visit (b1, i) to visit (b2, j); for a division, `side2` is the frozenset of the region's
    other boundaries (by their index in the region's sorted boundary list) sent to side 2."""
    __slots__ = ("rid", "b1", "i", "b2", "j", "side2", "a", "b", "kind")

    def __init__(self, rid, b1, i, b2, j, side2, a, b):
        self.rid, self.b1, self.i, self.b2, self.j, self.side2, self.a, self.b = rid, b1, i, b2, j, side2, a, b
        self.kind = "merge" if b1 != b2 else "split"

    def key(self):
        return (self.rid, self.b1, self.i, self.b2, self.j, self.side2)

    def __eq__(self, other):
        return isinstance(other, Move) and self.key() == other.key()

    def __hash__(self):
        return hash(self.key())

    def __repr__(self):
        return f"Move({self.rid}: {self.a}@{self.b1}.{self.i} - {self.b2}.{self.j}@{self.b}, side2={sorted(self.side2)})"


class Position:
    """The map. `regions`: rid -> sorted list of boundaries (tuples of spot ids). `degree`: spot -> lines at it. `lines`: in the order
    drawn, (a, n, b, rid drawn in). History the world reads: `settled_by`, `made` (the last move's record)."""

    def __init__(self, n=3, spot0=0, region0=0, line0=0):
        """spot0 / region0 / line0: where this game's names start (a seat plays game after game and never reuses a name)."""
        self.n = n
        self.degree = {spot0 + k: 0 for k in range(n)}
        self.regions = {region0: sorted((spot0 + k,) for k in range(n))}
        self.lines = []
        self.line0 = line0
        self.next_spot, self.next_region = spot0 + n, region0 + 1
        self.moves_made = 0
        self.settled_by = {}     # rid -> the player (0/1) whose move settled it, read when it settles
        self.made = None         # the last move's record: dict(move, player, spot, lines, children, gone, settled)
        self.player = 0          # whose turn (0 starts)

    # ---- readings ------------------------------------------------------------------------------------------------------------------

    def lives(self, s):
        return LIVES - self.degree[s]

    def live_spots(self, rid):
        return {s for b in self.regions[rid] for s in b if self.lives(s) > 0}

    def settled(self, rid):
        """No move can be made in the region: fewer than two lives usable there (a spot with two lives can loop; two live spots join)."""
        usable = sum(min(self.lives(s), 2) for s in self.live_spots(rid))
        return usable < 2

    def total_lives(self):
        return sum(self.lives(s) for s in self.degree)

    def touching(self):
        """spot -> the regions it is visited in."""
        out = {}
        for rid, bs in self.regions.items():
            for b in bs:
                for s in b:
                    out.setdefault(s, set()).add(rid)
        return out

    def survivors(self):
        """Spots with a life left that no region they touch lets act any more (every such region settled): the game's survivors so far."""
        settled = {rid for rid in self.regions if self.settled(rid)}
        touching = {}
        for rid, bs in self.regions.items():
            for b in bs:
                for s in b:
                    touching.setdefault(s, set()).add(rid)
        return sum(1 for s in self.degree if self.lives(s) > 0 and touching.get(s, set()) <= settled)

    def visits(self, s):
        return sum(b.count(s) for bs in self.regions.values() for b in bs)

    def copy(self):
        p = Position.__new__(Position)
        p.n = self.n
        p.degree = dict(self.degree)
        p.regions = {r: list(bs) for r, bs in self.regions.items()}
        p.lines = list(self.lines)
        p.next_spot, p.next_region, p.moves_made, p.player = self.next_spot, self.next_region, self.moves_made, self.player
        p.line0 = self.line0
        p.settled_by = dict(self.settled_by)
        p.made = self.made
        return p

    # ---- legal moves ---------------------------------------------------------------------------------------------------------------

    def moves_in(self, rid):
        bs = self.regions[rid]
        out = []
        for b1 in range(len(bs)):
            P = bs[b1]
            for i, a in enumerate(P):
                if self.lives(a) < 1:
                    continue
                # the same boundary, visits i <= j
                for j in range(i, len(P)):
                    b = P[j]
                    if a == b:
                        if self.lives(a) < 2:
                            continue
                    elif self.lives(b) < 1:
                        continue
                    others = [k for k in range(len(bs)) if k != b1]
                    for m in range(len(others) + 1):
                        for side2 in itertools.combinations(others, m):
                            out.append(Move(rid, b1, i, b1, j, frozenset(side2), a, b))
                # a different boundary, unordered pairs
                for b2 in range(b1 + 1, len(bs)):
                    for j, b in enumerate(bs[b2]):
                        if self.lives(b) < 1:
                            continue
                        out.append(Move(rid, b1, i, b2, j, frozenset(), a, b))
        return out

    def moves(self):
        return [m for rid in sorted(self.regions) for m in self.moves_in(rid)]

    # ---- a move ---------------------------------------------------------------------------------------------------------------------

    def apply(self, mv):
        """The move made, in place. Records `made` for the world: the new spot, the lines, the regions made and gone, the regions that
        settled by it."""
        bs = self.regions[mv.rid]
        n = self.next_spot
        self.next_spot += 1
        self.degree[n] = 2
        a, b = mv.a, mv.b
        iso_a, iso_b = self.degree[a] == 0, self.degree[b] == 0
        self.degree[a] += 1
        self.degree[b] += 1
        if mv.b1 != mv.b2:
            P, Q = bs[mv.b1], bs[mv.b2]
            A = P[mv.i + 1:] + P[:mv.i]
            B = Q[mv.j + 1:] + Q[:mv.j]
            merged = (a, n, b) + B + (() if iso_b else (b,)) + (n,) + (() if iso_a else (a,)) + A
            rest = [bs[k] for k in range(len(bs)) if k not in (mv.b1, mv.b2)]
            self.regions[mv.rid] = sorted(rest + [merged])
            children, gone = (), ()
            touched = (mv.rid,)
        else:
            P = bs[mv.b1]
            if mv.i == mv.j:
                side1 = (a, n) if iso_a else (a, n, a) + P[mv.i + 1:] + P[:mv.i]
                side2 = (a, n)
            else:
                side1 = (a, n, b) + P[mv.j + 1:] + P[:mv.i]
                side2 = (a,) + P[mv.i + 1:mv.j] + (b, n)
            r1, r2 = self.next_region, self.next_region + 1
            self.next_region += 2
            others = [k for k in range(len(bs)) if k != mv.b1]
            self.regions[r1] = sorted([side1] + [bs[k] for k in others if k not in mv.side2])
            self.regions[r2] = sorted([side2] + [bs[k] for k in others if k in mv.side2])
            del self.regions[mv.rid]
            children, gone = (r1, r2), (mv.rid,)
            touched = (r1, r2)
        self.lines.append((a, n, b, mv.rid))
        settled = []
        for rid in self.regions:   # any region can settle by this move: an endpoint's lives fell wherever it is visited
            if rid not in self.settled_by and self.settled(rid):
                self.settled_by[rid] = self.player
                settled.append(rid)
        self.made = dict(move=mv, player=self.player, spot=n, line=self.line0 + len(self.lines) - 1, children=children, gone=gone,
                         settled=tuple(settled), touched=touched)
        self.moves_made += 1
        self.player ^= 1
        return self

    def after(self, mv):
        return self.copy().apply(mv)

    # ---- invariants (check_game.py asserts them every move) --------------------------------------------------------------------------

    def check(self):
        assert self.total_lives() == LIVES * self.n - self.moves_made, (self.total_lives(), self.moves_made)
        for s, d in self.degree.items():
            assert 0 <= d <= LIVES, (s, d)
            assert self.visits(s) == max(1, d), (s, d, self.visits(s))
        assert len(self.lines) == self.moves_made
        return True

    # ---- ground truth --------------------------------------------------------------------------------------------------------------

    def lands(self):
        """The regions not settled, grouped by the live spots they share: [[rid, ...], ...]."""
        live = {rid: self.live_spots(rid) for rid in self.regions if not self.settled(rid)}
        rids = sorted(live)
        parent = {r: r for r in rids}

        def find(r):
            while parent[r] != r:
                parent[r] = parent[parent[r]]
                r = parent[r]
            return r
        by_spot = {}
        for rid in rids:
            for s in live[rid]:
                if s in by_spot:
                    parent[find(rid)] = find(by_spot[s])
                else:
                    by_spot[s] = rid
        groups = {}
        for rid in rids:
            groups.setdefault(find(rid), []).append(rid)
        return sorted(groups.values())

    def land_key(self, rids):
        """A canonical key of the land: its regions' boundaries with spent visits folded to one placeholder each run, live spots relabelled
        canonically (colour refinement, then every relabelling within a tied class, the least key kept)."""
        live = sorted({s for rid in rids for s in self.live_spots(rid)})
        folded = []   # per region: the boundaries as tuples of ("x" or spot id), runs of x folded, spent-only boundaries dropped
        for rid in rids:
            region = []
            for b in self.regions[rid]:
                seq = [s if self.lives(s) > 0 else "x" for s in b]
                if all(v == "x" for v in seq):
                    continue
                out = []
                for v in seq:
                    if v == "x" and out and out[-1] == "x":
                        continue
                    out.append(v)
                if len(out) > 1 and out[0] == "x" and out[-1] == "x":
                    out.pop()
                region.append(tuple(out))
            folded.append(region)
        # colour refinement on the live spots
        colour = {s: (self.lives(s),) for s in live}
        for _ in range(len(live) + 1):
            sig = {}
            for s in live:
                around = []
                for region in folded:
                    for b in region:
                        if s in b:
                            k = len(b)
                            nb = lambda v: colour[v] if v != "x" else (-1,)
                            around.append(tuple(sorted(nb(b[(t + 1) % k]) for t in range(k) if b[t] == s))
                                          + tuple(sorted(nb(b[(t - 1) % k]) for t in range(k) if b[t] == s)))
                sig[s] = (colour[s], tuple(sorted(around)))
            ranks = {c: r for r, c in enumerate(sorted(set(sig.values())))}
            new = {s: (ranks[sig[s]],) for s in live}
            if len(set(new.values())) == len(set(colour.values())):
                colour = new
                break
            colour = new
        classes = {}
        for s in live:
            classes.setdefault(colour[s], []).append(s)
        ordered = [classes[c] for c in sorted(classes)]
        best = None
        for perm in itertools.product(*(itertools.permutations(cls) for cls in ordered)):
            label = {}
            k = 0
            for cls in perm:
                for s in cls:
                    label[s] = k
                    k += 1
            lives = tuple(self.lives(s) for s in sorted(label, key=label.get))   # (the key names each label's lives: first it did not, and
            for flip in (False, True):   # two lands alike in shape with other lives shared a key, _plain_check.py 2026-12-05)
                key = (lives, tuple(sorted(tuple(sorted(canon_cycle(tuple(label[v] if v != "x" else -1 for v in b), flip) for b in region))
                                           for region in folded)))
                if best is None or key < best:
                    best = key
        return best


def canon_cycle(seq, flip=False):
    """The least rotation of a cyclic sequence; `flip` walks it the other way (the whole land reflected at once: one boundary reversed
    alone is not the same map, so the reflection is taken over every boundary together, in land_key)."""
    if flip:
        seq = tuple(reversed(seq))
    k = len(seq)
    return min(seq[t:] + seq[:t] for t in range(k))


class Solver:
    """nimber(land) memoized by land_key; nimber(position) = XOR over lands. `winning(pos)`: the moves that leave nim-sum 0."""

    def __init__(self):
        self.memo = {}
        self.nodes = 0

    def nimber(self, pos):
        total = 0
        for rids in pos.lands():
            total ^= self.land_nimber(pos, rids)
        return total

    def land_nimber(self, pos, rids):
        key = pos.land_key(rids)
        if key in self.memo:
            return self.memo[key]
        self.nodes += 1
        seen = set()
        for rid in rids:
            for mv in pos.moves_in(rid):
                nxt = pos.after(mv)
                # the move changed only this land: the other lands' nimbers are unchanged, so the land's result is the XOR over the lands
                # that came of it (those whose regions are among this land's regions, its children, or settled away)
                mine = (set(rids) - set(nxt.made["gone"])) | set(nxt.made["children"])   # this land's regions after the move (others
                # untouched; a merge keeps the region's id, a division replaces it by its children: first the region was dropped either way,
                # so a merge's result counted as nothing and n = 2 read as a first-player win)
                v = 0
                for sub in nxt.lands():
                    if set(sub) & mine:
                        v ^= self.land_nimber(nxt, sub)
                seen.add(v)
        g = 0
        while g in seen:
            g += 1
        self.memo[key] = g
        return g

    def winning(self, pos):
        """The moves after which the opponent is in a losing position (nim-sum 0)."""
        return [mv for mv in pos.moves() if self.nimber(pos.after(mv)) == 0]

    def first_player_wins(self, n):
        return self.nimber(Position(n)) != 0


@lru_cache(maxsize=None)
def shared_solver():
    return Solver()
