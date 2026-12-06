"""The Wateriolo force world (wateriolo/PLAN.md, step W).

The user's design (PLAN.md sec. 1): an 11 x 11 grid of tiles, each a 3 x 3 of sub-cells holding one continuous pipe with exactly one
entrance and one exit on different sides, brick everywhere else; water under pressure on all four sides of the grid, so a pipe chain open
to the outside is full of water and one closed off by brick is dry; the grid dealt at random; a move turns or reflects one tile; one
player; territory is water coverage; each tile's pipe has a grain: water running one way through it (entrance to exit) counts 1.2 a
sub-cell, the other way 0.8; a chain open at both mouths fills from both, the fronts meeting halfway along it (in sub-cells), the tile
they meet in scored cell by cell (half and half when the meeting point is its middle).

Forces, no state machine (civilization/PHYSICS.md principle 1; blockbreaker/world.py): the sea presses on every port at the grid's edge;
water passes where a port meets a port and is held where a port meets brick; a tile's grain is the way its pipe lets water run easily.
- A push: `turn` (a quarter turn clockwise) or `flip` (a mirror, left to right) of one tile, offered for every tile whose placement it
  changes (a flip of a mirror-symmetric tile changes nothing and is not offered), and only while no landing is pending (blockbreaker
  offers only at rest): one slice the push, one slice the water.
- Principle 0 (PHYSICS.md): in the push's slice only the pushed tile changes: its four sides read against the board as it now stands.
  The slice after, the water lands everywhere at once (pressure with no resistance: the user, "if the pipe connects to the outside, IT
  CONTAINS WATER; simply") and every other tile's sides read against the board.
- Every reading a doing (mysterymaze/LESSONS_LEARNED sec. 1), the whole grid perceived every slice (tetris: the whole well):
  - each tile's pipe, pipe<length>_<r>_<c>: dry, filled (the water in it);
  - its grain, grain<length>_<r>_<c>: idle (dry), along (all its water running entrance to exit), athwart (all of it the other way),
    meeting (water from both mouths meeting inside it);
  - each of its four sides, side_<r>_<c>_<N|E|S|W>: bricked (no port there), opening (its port opens to the sea), joining (its port
    meets the neighbour's port), blocked (its port meets the neighbour's brick).
- No narrated news; nothing tells the mind what a push is worth; who did what is never said (only the mind acts).

Territory (PLAN.md sec. 4; the user: "territory is more water coverage", scored 1.2 / 0.8 by the grain): the sub-cells of a tile fill
together, so the tile's pipe is the region and its length its weight (chess's pieces weigh by kind, read from the name; tetris folds the
fall). Two regions a tile: the pipe, worth 0.8 a sub-cell, held while filled; the grain, worth 0.4 a sub-cell, held while the water runs
along it; together 1.2 a sub-cell along, 0.8 athwart, 0 dry, the user's score. Both held by the runner's reading alone (read_held; given
by run.give, as tetris's open rows: held, lost when the water leaves, held again when it comes back); never filled yet, the world's to
gain (Params.world_gain_regions, blockbreaker's standing bricks); sides are no one's (the structure). **My reading, named:** a meeting
tile's grain is not held (its water runs both ways; the exact score, kept in score(), gives it 0.4 a sub-cell for the along part); the
ever-filled record decides to-gain against lost (a pipe once filled and dry again is lost, not to gain: the register's reading).

The force layers (WORLD_CONTRACT sec. 4; tetris's three, blockbreaker's forms): potential_effects is the pending landing (certain: nothing
can change the board before it lands); push_predictions follows each push on offer to its landing; effects_after for defense_now; the
potential of a push is the work it would do (maze v4's reading: the true readings that differ between a copy with the push and one
without, gamma-weighted; here every reading counts, the tile turned included, since the tile is a thing of the world and not the
mind's instrument); lived_rel files a lived receipt in the relative form the prediction told. The relative form of an effect on a tile
is its distance along the chain from the pushed tile (pipe+<k>, grain+<k>; pipe+0 the pushed tile) and the structure the water's path
from the sea along that chain (role_of: sea, pipe); ownership effects only (pipes and grains; sprouts' lesson: a side joining is not
territory and is not predicted).

My choices, stated (to change): the catalog and the deal (tiles.py); 11 x 11 by the user, the size a parameter for cost measurements;
`turn` clockwise and `flip` left-to-right as the two pushes (every placement is reachable by sequences of them); the water lands in one
slice; horizon 2 (the push's slice and the landing), gamma 0.7 (tetris's); ever-filled / ever-along as the to-gain record; the structure's
edges run from each mouth toward the effect tile.
"""
import copy
import functools
import random
import re

from tiles import OPPOSITE, SIDES, deal, flip, length, port, ports, rotate

ALONG, ATHWART = 1.2, 0.8
PUSHES = ("turn", "flip")
STEP = {"N": (-1, 0), "E": (0, 1), "S": (1, 0), "W": (0, -1)}


def inv_id(inv):
    return f"{inv[0]}_push:{inv[1]}_{inv[2]}"


@functools.lru_cache(maxsize=None)
def side_read_across(tile, side, nb2):
    """A side facing the hole (PLAN.md sec. 10, the user's transporter): spanning when the tile across the hole has a port lined up with
    this one, gaping when nothing lines up, bricked when this side has no port."""
    which = next((w for (sd, pos), w in ports(tile).items() if sd == side), None)
    if which is None:
        return "bricked"
    if nb2 is None:
        return "gaping"
    _, pos = port(tile, which)
    return "spanning" if (OPPOSITE[side], pos) in ports(nb2) else "gaping"


@functools.lru_cache(maxsize=None)
def side_read(tile, side, nb):
    """A side's doing from the two tiles alone (nb None: the sea beyond it): bricked, opening, joining, blocked."""
    which = next((w for (sd, pos), w in ports(tile).items() if sd == side), None)
    if which is None:
        return "bricked"
    if nb is None:
        return "opening"
    _, pos = port(tile, which)
    return "joining" if (OPPOSITE[side], pos) in ports(nb) else "blocked"


class WaterWorld:
    still = False               # the water lands in a slice of the world's own after a push
    unclaimable = ("side_",)    # the structure: no one's to claim
    read_held = ("pipe", "grain")   # held by the runner's reading only (Go's opportunity, zodiac's cities): never mine by claims
    returns = frozenset()       # nothing leaves view
    gamma = 0.7
    horizon = 2                 # the push's slice and the landing
    events = ()
    kept = ()
    lived_relative = True

    def __init__(self, seed=0, n=11):
        self.seed, self.n = seed, n
        self.board = deal(random.Random(f"wateriolo:{seed}"), n)
        self.pipe_name = {rc: f"pipe{length(t)}_{rc[0]}_{rc[1]}" for rc, t in self.board.items()}
        self.grain_name = {rc: f"grain{length(t)}_{rc[0]}_{rc[1]}" for rc, t in self.board.items()}
        self.side_name = {(rc, s): f"side_{rc[0]}_{rc[1]}_{s}" for rc in self.board for s in SIDES}
        self.tile_of = {v: k for k, v in self.pipe_name.items()}
        self.tile_of.update({v: k for k, v in self.grain_name.items()})
        self.objs = {name: None for name in list(self.pipe_name.values()) + list(self.grain_name.values()) + list(self.side_name.values())}
        self.total_cells = sum(length(t) for t in self.board.values())
        self.ceiling = ALONG * self.total_cells
        self.t, self.log, self.diffs, self.moved = 0, [], [], 0
        self.hole = None           # the empty cell (PLAN.md sec. 10, use_hole): None in the base game
        self.pending = False       # a push has landed on its tile; the water lands next slice
        self.last_push = None      # (tile, inv) of the latest push
        self.water = self.flow(self.board)
        self.shown = self.read(self.board, self.water)
        self.ever_filled, self.ever_along = set(), set()
        self.rel_index = {}        # (pushed tile, tile) -> distance along their chain, at the latest landing
        self.chains_before = self.water["chains"]
        self.history = [(0, self.score())]   # (slice, score) at the start and every landing
        self._cf = False
        self._note_ever()

    # ---- the forces: where the sea's pressure reaches ------------------------------------------------------------------------------

    def link(self, board, rc, which):
        """What the port `which` ("A" entrance, "B" exit) of the tile at rc meets: "sea", None (brick, or the hole with nothing lined up
        across it), or (tile, its port), the tile across the hole when the ports line up (the transporter: water continues)."""
        side, pos = port(board[rc], which)
        dr, dc = STEP[side]
        nb = (rc[0] + dr, rc[1] + dc)
        if nb == self.hole:
            nb = (nb[0] + dr, nb[1] + dc)
            if nb not in board:
                return None
        elif nb not in board:
            return "sea"
        other = ports(board[nb]).get((OPPOSITE[side], pos))
        return None if other is None else (nb, other)

    def use_hole(self):
        """The hole variant (PLAN.md sec. 10, the user's design): the centre tile is taken out of the deal and its cell is the hole; tiles
        beside it can shift into it (the hole never on the edge); water crosses the hole where the ports line up and never fills it."""
        n = self.n
        centre = (n // 2, n // 2)
        tid = self.pipe_name.pop(centre)
        self.grain_name.pop(centre)
        self.tile_of.pop(tid)
        self.tile_of.pop(f"grain{tid[4:]}")
        for s in SIDES:
            self.side_name.pop((centre, s))
        del self.board[centre]
        self.hole = centre
        self.objs = {name: None for name in list(self.pipe_name.values()) + list(self.grain_name.values()) + list(self.side_name.values())}
        self.objs["hole"] = None
        self.total_cells = sum(length(t) for t in self.board.values())
        self.ceiling = ALONG * self.total_cells
        self.water = self.flow(self.board)
        self.chains_before = self.water["chains"]
        self.shown = self.read(self.board, self.water)
        self.ever_filled, self.ever_along = set(), set()
        self._note_ever()
        self.history = [(0, self.score())]
        for k in ("_inv_memo", "_after_memo", "_pp_memo", "_work_memo"):
            self.__dict__.pop(k, None)

    def interior(self, rc):
        return 0 < rc[0] < self.n - 1 and 0 < rc[1] < self.n - 1

    def flow(self, board):
        """Where the water is, from the forces: every chain of joined ports open to the sea fills; from one mouth the water runs the whole
        chain one way; from two it runs in from both and the fronts meet halfway along it in sub-cells. -> dict(tiles={rc: dict(wet,
        along, athwart, chain, idx)}, chains=[dict(tiles=[(rc, entry port)], mouths)])."""
        tiles = {rc: dict(wet=False, along=0.0, athwart=0.0, chain=None, idx=None) for rc in board}
        chains, seen = [], set()
        for rc in sorted(board):
            for which in ("A", "B"):
                if rc in seen or self.link(board, rc, which) != "sea":
                    continue
                walk, cur, entry, mouths = [], rc, which, 1
                while True:
                    walk.append((cur, entry))
                    seen.add(cur)
                    lk = self.link(board, cur, "B" if entry == "A" else "A")
                    if lk == "sea":
                        mouths = 2
                        break
                    if lk is None or lk[0] in seen:
                        break
                    cur, entry = lk
                total = sum(length(board[c]) for c, _ in walk)
                d = 0
                for i, (c, e) in enumerate(walk):
                    L = length(board[c])
                    from1 = L if mouths == 1 else min(L, max(0.0, total / 2 - d))
                    along = from1 if e == "A" else L - from1
                    tiles[c] = dict(wet=True, along=along, athwart=L - along, chain=len(chains), idx=i)
                    d += L
                chains.append(dict(tiles=walk, mouths=mouths))
        return dict(tiles=tiles, chains=chains)

    def side_reading(self, board, rc, s, hole=None):
        dr, dc = STEP[s]
        nb = (rc[0] + dr, rc[1] + dc)
        hole = self.hole if hole is None else hole
        if nb == hole:
            return side_read_across(board[rc], s, board.get((nb[0] + dr, nb[1] + dc)))
        return side_read(board[rc], s, board.get(nb))

    def hole_reading(self, board, water):
        """The hole's doing: bridging while water crosses it, gaping otherwise."""
        for s, (dr, dc) in STEP.items():
            nb = (self.hole[0] + dr, self.hole[1] + dc)
            if nb in board and water["tiles"][nb]["wet"]:
                for (sd, pos), w in ports(board[nb]).items():
                    if sd == OPPOSITE[s] and isinstance(self.link(board, nb, w), tuple):
                        return "bridging"
        return "gaping"

    def read(self, board, water):
        out = {}
        for rc in board:
            w = water["tiles"][rc]
            out[self.pipe_name[rc]] = "filled" if w["wet"] else "dry"
            out[self.grain_name[rc]] = ("idle" if not w["wet"] else "along" if w["athwart"] == 0 else "athwart" if w["along"] == 0
                                        else "meeting")
            for s in SIDES:
                out[self.side_name[(rc, s)]] = self.side_reading(board, rc, s)
        if self.hole is not None:
            out["hole"] = self.hole_reading(board, water)
        return out

    def truth(self):
        """Every reading as the forces have it now (what lands next, when a landing is pending)."""
        out = self.read(self.board, self.flow(self.board))
        if self.NAMES:
            out["hand"] = "holding"
        return out

    def states(self, tree=None):
        return dict(self.shown)

    # ---- the score (ground truth; never shown to the mind) -----------------------------------------------------------------------------

    def score(self, water=None):
        w = water or self.water
        return sum(ALONG * t["along"] + ATHWART * t["athwart"] for t in w["tiles"].values())

    def wet_cells(self, water=None):
        w = water or self.water
        return sum(t["along"] + t["athwart"] for t in w["tiles"].values())

    def score_after(self, inv):
        """The score the board would show after this push lands (the instrument's bar; never read by the mind)."""
        return self.after(inv).score()

    # ---- what the mind can do ------------------------------------------------------------------------------------------------------

    NAMES = False   # structural push names (PLAN.md step S2, the arm `--names`): a push is named by its force structure and acts on the hand,
    # so the same structure anywhere is the same push and the meta layer can conflate and split it (sprouts' push_name / inv_of, Go's
    # point-and-situation); pushes alike in structure are one offer, the first tile in order made (alike() counts what one offer hides)

    SIDE_LETTER = {"bricked": "b", "opening": "o", "blocked": "k", "spanning": "s", "gaping": "g"}

    def use_names(self):
        """Turn the structural names on: the hand becomes a perceived object (holding), the pushes act on it."""
        self.NAMES = True
        self.objs["hand"] = None
        self.shown["hand"] = "holding"
        for k in ("_inv_memo", "_after_memo", "_pp_memo", "_work_memo"):
            self.__dict__.pop(k, None)

    def side_letters(self, rc, tile, hole=None):
        """A tile's four sides (N, E, S, W) as letters, the tile placed as `tile` at rc with the neighbours as they are and the hole at
        `hole`: b bricked, o opening to the sea, k blocked by the neighbour's brick, J joining a wet neighbour's port, j joining a dry one,
        s spanning the hole to a port lined up across it, g gaping at the hole."""
        hole = self.hole if hole is None else hole
        out = []
        for s in SIDES:
            dr, dc = STEP[s]
            nb = (rc[0] + dr, rc[1] + dc)
            if nb == hole:
                doing = side_read_across(tile, s, self.board.get((nb[0] + dr, nb[1] + dc)))
            else:
                doing = side_read(tile, s, self.board.get(nb))
            out.append(self.SIDE_LETTER.get(doing) or ("J" if self.water["tiles"][nb]["wet"] else "j"))
        return "".join(out)

    NAME_LEVEL = 1   # the grain of a structural name (sprouts' NAME_LEVEL arms): 1 the four sides' letters before and after (S2: nearly unique
    # on an 11 x 11 grid, 111-136 distinct ids in ~150 pushes, coverage below the plain build 5 of 5); 0 the two ports alone, sorted, by
    # what each meets (the water turns on the ports, not on the compass or the bricked sides)

    def port_letters(self, letters, tile):
        """Level 0: the letters of the tile's two port sides alone, sorted."""
        return "".join(sorted(letters[SIDES.index(sd)] for (sd, pos) in ports(tile)))

    def push_name(self, verb, rc):
        """The push's force structure: the verb, the pipe's length, and what its ports meet before and after the push (level 0: the two
        ports' letters, sorted; level 1: all four sides in compass order); a shift's after-sides are read at the hole, with the hole at the
        tile's own cell."""
        tile = self.board[rc]
        if verb == "shift":
            before, after_, placed = self.side_letters(rc, tile), self.side_letters(self.hole, tile, hole=rc), tile
        else:
            placed = rotate(tile) if verb == "turn" else flip(tile)
            before, after_ = self.side_letters(rc, tile), self.side_letters(rc, placed)
        if self.NAME_LEVEL == 0:
            before, after_ = self.port_letters(before, tile), self.port_letters(after_, placed)
        return f"{verb}{length(tile)}_{before}-{after_}"

    def verbs(self, rc):
        """The pushes a tile offers: turn always, flip where it changes the placement, shift where the tile lies beside the hole and is not
        on the edge (the hole would land there)."""
        out = ["turn"]
        if flip(self.board[rc]) != self.board[rc]:
            out.append("flip")
        if self.hole is not None and self.interior(rc) and abs(rc[0] - self.hole[0]) + abs(rc[1] - self.hole[1]) == 1:
            out.append("shift")
        return out

    def offered(self):
        """push tuple -> (verb, tile) for every push on offer: plain pushes name their tile; structural names (NAMES) fold alike pushes into
        the first tile in order."""
        if self.pending:
            return {}
        key = self._key()
        memo = self.__dict__.setdefault("_inv_memo", {})
        if memo.get("key") != key:
            out = {}
            for rc in sorted(self.board):
                name = self.pipe_name[rc]
                for verb in self.verbs(rc):
                    inv = (self.push_name(verb, rc), "hand", "holding") if self.NAMES else (verb, name, self.shown[name])
                    out.setdefault(inv, (verb, rc))
            memo.clear()
            memo.update(key=key, out=out, invs=sorted(out) if self.NAMES else list(out))
        return memo["out"]

    def alike(self):
        """push tuple -> every tile it stands for (the measure of what one structural offer hides)."""
        out = {}
        if not self.pending:
            for rc in sorted(self.board):
                for verb in self.verbs(rc):
                    inv = (self.push_name(verb, rc), "hand", "holding") if self.NAMES else (verb, self.pipe_name[rc], self.shown[self.pipe_name[rc]])
                    out.setdefault(inv, []).append(rc)
        return out

    def invitations(self, tree=None):
        if self.pending:
            return []
        self.offered()
        return list(self._inv_memo["invs"])

    def after(self, inv):
        """The world copied and this push landed (None: waiting), one simulation per push per board state (every force-layer hook reads
        it: reaches, effects_after, push_predictions, work, score_after; found 2026-12-05 by a profile: reaches was called 362 times a
        slice and effects_after 370, each a fresh simulation, three quarters of a slice)."""
        key = self._key()
        memo = self.__dict__.setdefault("_after_memo", {})
        if memo.get("key") != key:
            memo.clear()
            memo["key"] = key
            memo["sims"] = {}
        sims = memo["sims"]
        k = inv if inv is None or inv in self.invitations() else None
        if k not in sims:
            sim = self.simulation()
            WaterWorld.act(sim, k)
            WaterWorld.act(sim, None)
            sims[k] = sim
        return sims[k]

    def simulation(self):
        """The world alone, to follow its forces on (nothing of the mind; blockbreaker's)."""
        w = copy.copy(self)
        for k in ("act", "_noticed_by", "_after_memo", "_inv_memo", "_pp_memo", "_work_memo"):
            w.__dict__.pop(k, None)
        for k in ("board", "shown", "ever_filled", "ever_along", "rel_index", "pipe_name", "grain_name", "side_name", "tile_of"):
            setattr(w, k, copy.copy(getattr(self, k)))   # (the names move with a shifted tile)
        w.log, w.diffs, w.history, w._cf = [], [], [], True
        return w

    copy_world = simulation

    def reaches(self, inv):
        """What the push's force reaches: the tile turned, its sides, and everything whose reading the landing changes."""
        if inv not in self.invitations():
            return set()
        rc = self.offered()[inv][1]
        sim = self.after(inv)
        out = {inv[1], self.grain_name[rc]} | {self.side_name[(rc, s)] for s in SIDES}
        return out | {o for o, st in sim.shown.items() if self.shown.get(o) != st}

    def potentials(self):
        """push id -> the work it would do (maze v4's reading; ForceMind keeps at least the default 1)."""
        key = self._key()
        memo = self.__dict__.setdefault("_work_memo", {})
        if memo.get("key") != key:
            memo.clear()
            memo["key"] = key
            memo["out"] = {inv_id(i): self.work(i) for i in self.invitations()}
        return dict(memo["out"])

    def acted_on(self):
        """The true readings of what a push's force acts on: the water (pipes and grains). Work is done where a force crosses a reserve
        and the thing changes (PHYSICS.md principle 1): the sea's pressure crossing a port into a pipe. The tile's turn and the sides'
        readings are the hand's own motion, as the ball's flight is in blockbreaker (its acted_on counts the bricks, not the ball).
        Found 2026-12-05 (runs/m0_s0, trace_bids.py): with every reading counted, a dry nine-cell snake's turn did 8.2 of "work" (its
        own and its neighbours' sides flipping) against 2-4 for a turn that filled a pipe, and the mind turned two dry tiles by turns for
        170 slices."""
        return {o: st for o, st in self.shown.items() if o.startswith(("pipe", "grain"))}

    def work(self, inv):
        """The work a push would do (NEWTONIAN sec. 14; D19): two copies, one with the push and one waiting, followed to the landing; the
        objects the force acts on (acted_on) whose true reading differs between them, each slice, weighted gamma**k. A turn that moves
        no water does no work (ForceMind keeps the default activation 1)."""
        if self.pending or inv not in self.invitations():   # (nothing on offer while a landing is pending)
            a, b = self.simulation(), self.simulation()
            total = 0.0
            for k in range(self.horizon):
                WaterWorld.act(a, inv if k == 0 else None)
                WaterWorld.act(b, None)
                ta, tb = a.acted_on(), b.acted_on()
                total += self.gamma ** k * sum(1 for o in set(ta) | set(tb) if ta.get(o) != tb.get(o))
            return total
        # nothing pending: waiting changes nothing, and the push's slice moves no water (its sides alone), so the work is the landing's
        ta, tb = self.after(inv).acted_on(), self.acted_on()
        return self.gamma * sum(1 for o in set(ta) | set(tb) if ta.get(o) != tb.get(o))

    def _key(self):
        return (tuple(sorted(self.board.items())), self.pending, self.hole)

    # ---- the forces followed forward ----------------------------------------------------------------------------------------------

    def ownership_effects(self, shown_after):
        """The gains and losses of ownership the landing brings (tetris's rule, sprouts' correction of 2026-12-05: potential effects are
        gains or losses of ownership, never every change): a pipe filling or drying, a grain coming to run along or ceasing to. A grain
        going from athwart to idle, or idle to meeting, changes no holding and is not predicted (found 2026-12-05, runs/m0_s0: every such
        change was owned and committed to, `commit:potential_grain+0_idle` at the top of the tournament). Never a side."""
        out = []
        for o, st in sorted(shown_after.items()):
            was = self.shown.get(o)
            if was == st or not o.startswith(("pipe", "grain")):
                continue
            held_now, held_after = self.is_held_state(f"{o}_{was}"), self.is_held_state(f"{o}_{st}")
            if held_now != held_after:
                out.append(f"{o}_{st}")
        return out

    def relative(self, sim, effect):
        """The relative form of an effect the simulation landed: (structure, rel), from the simulation's own landing record."""
        obj, doing = effect.rsplit("_", 1)
        rc = self.tile_of[obj]
        X = sim.last_push[0]
        k = sim.rel_index.get((X, rc))
        kind = "pipe" if obj.startswith("pipe") else "grain"
        if k is None:
            return frozenset({("sea", f"{kind}+?")}), f"{kind}+?_{doing}"
        chain = sim.chain_with(X, rc)
        return sim.structure(chain, X, rc), f"{kind}+{k}_{doing}"

    def chain_with(self, X, Y):
        """The chain holding both tiles: after the landing if the water reached Y then, else before it."""
        for chains in (self.water["chains"], self.chains_before):
            for ch in chains:
                tiles = [c for c, _ in ch["tiles"]]
                if X in tiles and Y in tiles:
                    return ch
        return None

    def structure(self, chain, X, Y):
        """The water's path from each mouth along the chain toward Y, the tiles named by their distance from the pushed tile."""
        if chain is None:
            return frozenset({("sea", "pipe+?")})
        tiles = [c for c, _ in chain["tiles"]]
        ix, iy = tiles.index(X), tiles.index(Y)
        node = [f"pipe+{abs(i - ix)}" for i in range(len(tiles))]
        edges = {("sea", node[0])} | {(node[i], node[i + 1]) for i in range(iy)}
        if chain["mouths"] == 2:
            edges |= {("sea", node[-1])} | {(node[i + 1], node[i]) for i in range(iy, len(tiles) - 1)}
        return frozenset(edges)

    def potential_effects(self):
        """What the forces bring about with certainty: the pending landing's ownership effects, next slice (n = 1)."""
        if not self.pending:
            return []
        sim = self.simulation()
        WaterWorld.act(sim, None)
        out = []
        for e in self.ownership_effects(sim.shown):
            structure, rel = self.relative(sim, e)
            out.append((e, 1, structure, rel))
        return out

    def water_can_reach(self, rc):
        """Whether water can reach this tile in some placement: it is wet now, or on the grid's edge, or a wet neighbour has a port on the
        side facing it. Otherwise no placement of it changes any water (water enters a tile only from the sea or a wet neighbour's port,
        and no other tile's water runs through a dry tile), so the sequences it could make predict nothing: skipped exactly, not by a
        rule (checked by check_world against the unskipped predictions)."""
        if self.water["tiles"][rc]["wet"]:
            return True
        for s, (dr, dc) in STEP.items():
            nb = (rc[0] + dr, rc[1] + dc)
            if nb == self.hole:   # (across the hole; and a tile that can shift into the hole meets other neighbours there)
                if self.interior(rc):
                    return True
                nb = (nb[0] + dr, nb[1] + dc)
                if nb not in self.board:
                    continue
            elif nb not in self.board:
                return True
            if self.water["tiles"][nb]["wet"] and any(sd == OPPOSITE[s] for (sd, pos) in ports(self.board[nb])):
                return True
        return False

    CHAIN_DEPTH = 1   # pushes a predicted sequence may take, all on one tile (the arm `--chain 3`: every placement of a tile is within
    # three turns and flips, since a flip after k turns is k turns the other way after a flip; PLAN.md step S1)

    def push_predictions(self):
        """What the forces predict after each push on offer, and after each sequence of pushes on one tile up to CHAIN_DEPTH (tetris's
        and blockbreaker's sequences, ported: a tile two turns from joining predicts nothing on its first turn alone; found 2026-12-05,
        runs/m2_s0: 33 of 74 pushes were not the best on offer and the predictions saw only the two one-push placements of each tile).
        An effect is kept with the shortest sequence that brings it (blockbreaker keeps the shortest chain per brick); n counts slices from
        now, the k-th push's landing at 2k. The chain names each push by its whole id as offered then (pushes share the names turn and
        flip; WORLD_CONTRACT)."""
        if self.pending:
            return []
        key = self._key()
        memo = self.__dict__.setdefault("_pp_memo", {})
        if memo.get("key") != key:
            best = {}
            for rc in sorted(self.board):
                if self.CHAIN_DEPTH > 1 and not self.water_can_reach(rc):   # (the physics: no placement of this tile changes any water)
                    continue
                name = self.pipe_name[rc]   # (the tile by name: a shift moves it)
                seen = {(self.board[rc], rc)}
                frontier = [(self, ())]
                for depth in range(1, self.CHAIN_DEPTH + 1):
                    nxt, reached = [], set()
                    for base, chain in frontier:
                        for inv, (verb, rc_) in base.offered().items():
                            if base.pipe_name[rc_] != name:
                                continue
                            sim = base.after(inv)
                            at = sim.tile_of[name]
                            if (sim.board[at], at) in seen:   # (a placement reached by a strictly shorter sequence; two pushes of one length
                                continue                       # reaching the same placement each keep their own prediction: a flip can equal
                            reached.add((sim.board[at], at))   # a turn on a tile symmetric about a diagonal, and the flip lost its prediction)
                            full = chain + (inv_id(inv),)
                            for e in self.ownership_effects(sim.shown):   # (per effect and first push: every push on offer keeps its own
                                k_ = (e, full[0])                           # predictions, and a sequence is kept per effect only against
                                if k_ not in best or len(best[k_][4]) > len(full):   # longer sequences starting with the same push; first
                                    structure, rel = self.relative(sim, e)   # per effect alone, then per effect and tile, and check_world
                                    best[k_] = (e, 2 * len(full), structure, rel, full)   # found pushes whose prediction another had claimed)
                            nxt.append((sim, full))
                    seen |= reached
                    frontier = nxt
            memo.clear()
            memo.update(key=key, out=list(best.values()))
        return list(memo["out"])

    @staticmethod
    def role_of(node):
        if node == "sea":
            return "sea", False
        if node.startswith("pipe+"):
            return "pipe", True
        if node.startswith("grain+"):
            return "grain", True
        return node, False

    def effects_after(self, inv=None):
        """Every fact that differs from now once this push (None: nothing) has landed (ground truth for defense_now)."""
        sim = self.after(inv)
        return frozenset(f"{o}_{st}" for o, st in sim.shown.items() if self.shown.get(o) != st)

    def lived_rel(self, e, inv):
        """The relative form of a push's lived effect on a pipe or grain (the form push_predictions told); None for anything else."""
        if not inv or inv[0] == "commit" or self.last_push is None:
            return None
        obj, doing = e.rsplit("_", 1)
        if obj not in self.tile_of or not (obj.startswith("pipe") or obj.startswith("grain")):
            return None
        X = self.last_push[0] if tuple(inv) == tuple(self.last_push[1]) else self.tile_of.get(inv[1])   # (the pushed tile: the latest
        if X is None:                                                                                      #  push's, or the plain name's)
            return None
        k = self.rel_index.get((X, self.tile_of[obj]))
        if k is None:
            return None
        return f"{'pipe' if obj.startswith('pipe') else 'grain'}+{k}_{doing}"

    # ---- territory declarations (Params.world_gain_regions, region_weights; improvement_territory) ----------------------------------

    def regions_to_gain(self):
        """Pipes never yet filled and grains never yet along: the mind's to gain (once had and gone, a region is lost, not to gain)."""
        out = {p for p in self.pipe_name.values() if self.shown[p] == "dry" and p not in self.ever_filled}
        out |= {g for g in self.grain_name.values() if self.shown[g] != "along" and g not in self.ever_along}
        return out

    def gain_effects(self):
        return {f"{r}_{'filled' if r.startswith('pipe') else 'along'}" for r in self.regions_to_gain()}

    @staticmethod
    def is_gain_effect(e):
        return (e.startswith("pipe") and e.endswith("_filled")) or (e.startswith("grain") and e.endswith("_along"))

    is_held_state = is_gain_effect   # the states a region is held in: a pipe filled, a grain along

    _WEIGHT = re.compile(r"^(pipe|grain)(\d+)_")

    @classmethod
    def region_weight(cls, r):
        m = cls._WEIGHT.match(r)
        if not m:
            return 1.0
        L = int(m.group(2))
        return ATHWART * L if m.group(1) == "pipe" else (ALONG - ATHWART) * L

    @staticmethod
    def kind_of(name):
        return re.sub(r"_?\d+", "", name)

    # ---- a slice -------------------------------------------------------------------------------------------------------------------

    def _note_ever(self):
        for rc in self.board:
            if self.shown[self.pipe_name[rc]] == "filled":
                self.ever_filled.add(self.pipe_name[rc])
            if self.shown[self.grain_name[rc]] == "along":
                self.ever_along.add(self.grain_name[rc])

    def land(self):
        """The water lands and every side reads against the board as it stands; the landing's relative record is kept for lived_rel."""
        old = self.water
        self.chains_before = old["chains"]
        self.water = self.flow(self.board)
        if self.last_push is None:
            self.shown = self.read(self.board, self.water)
        else:   # (exact, the board changed at the pushed tile alone since the last landing: the water everywhere, the sides of its
            shown = dict(self.shown)   # neighbours; its own sides were read in the push's slice; checked against read() by check_world)
            for rc, w in self.water["tiles"].items():
                shown[self.pipe_name[rc]] = "filled" if w["wet"] else "dry"
                shown[self.grain_name[rc]] = ("idle" if not w["wet"] else "along" if w["athwart"] == 0 else "athwart" if w["along"] == 0
                                              else "meeting")
            X = self.last_push[0]
            around = [X] + ([self.hole] if self.hole is not None else [])   # (after a shift the hole is where the tile was: its neighbours
            for centre in around:                                             #  and the tiles across it read anew)
                for s, (dr, dc) in STEP.items():
                    nb = (centre[0] + dr, centre[1] + dc)
                    if nb == self.hole:
                        nb = (nb[0] + dr, nb[1] + dc)
                    if nb in self.board:
                        for s_ in SIDES:
                            shown[self.side_name[(nb, s_)]] = self.side_reading(self.board, nb, s_)
            if self.hole is not None:
                shown["hole"] = self.hole_reading(self.board, self.water)
            self.shown = shown
        self.rel_index = {}
        if self.last_push is not None:
            X = self.last_push[0]
            for chains in (old["chains"], self.water["chains"]):
                for ch in chains:
                    tiles = [c for c, _ in ch["tiles"]]
                    if X in tiles:
                        ix = tiles.index(X)
                        for i, c in enumerate(tiles):
                            self.rel_index.setdefault((X, c), abs(i - ix))
            self.rel_index.setdefault((X, X), 0)
        self._note_ever()
        if not self._cf:
            self.history.append((self.t, self.score()))

    def act(self, inv=None, hold=False):
        """One slice: a pending landing lands first; then the mind's push, which changes the pushed tile alone."""
        before = dict(self.shown)
        legal = inv is not None and inv in self.invitations()   # as offered this slice: nothing while a landing is pending
        if self.pending:
            self.land()
            self.pending = False
        if inv is not None and not self._cf:
            self.log.append((self.t, inv_id(inv), legal))
        if legal:
            verb, rc = self.offered()[inv]
            if verb == "shift":   # the tile slides into the hole, its placement kept; the hole is where the tile was
                new, self.hole = self.hole, rc
                self.board[new] = self.board.pop(rc)
                self.pipe_name[new] = self.pipe_name.pop(rc)
                self.grain_name[new] = self.grain_name.pop(rc)
                for s in SIDES:
                    self.side_name[(new, s)] = self.side_name.pop((rc, s))
                self.tile_of[self.pipe_name[new]] = self.tile_of[self.grain_name[new]] = new
                rc = new
            else:
                self.board[rc] = rotate(self.board[rc]) if verb == "turn" else flip(self.board[rc])
            for s in SIDES:
                self.shown[self.side_name[(rc, s)]] = self.side_reading(self.board, rc, s)
            self.pending = True
            self.last_push = (rc, inv)
            self.moved += 1
        changed = [(o, st) for o, st in self.shown.items() if before.get(o) != st]
        self.diffs = [f"{o}: {before.get(o)} -> {st}" for o, st in (changed if self._cf else sorted(changed))]   # (sorted for the mind)
        self.t += 1
        return self.diffs

    def renew(self):
        """Nothing: the game has no episodes (one grid, played on)."""

    # ---- a picture -----------------------------------------------------------------------------------------------------------------

    def text(self):
        """The grid drawn in sub-cells: '#' brick, '.' dry pipe, '>' water along the grain, '<' athwart, 'x' meeting."""
        n = self.n
        rows = [["#"] * (3 * n) for _ in range(3 * n)]
        if self.hole is not None:
            for i in range(3):
                for j in range(3):
                    rows[3 * self.hole[0] + i][3 * self.hole[1] + j] = " "
        for (r, c), t in self.board.items():
            w = self.water["tiles"][(r, c)]
            ch = "." if not w["wet"] else ">" if w["athwart"] == 0 else "<" if w["along"] == 0 else "x"
            for (i, j) in t[0]:
                rows[3 * r + i][3 * c + j] = ch
        return "\n".join("".join(row) for row in rows)
