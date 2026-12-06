"""The Sprouts force world (PLAN.md sec. 3): a seat on a game of Sprouts, read from one player's side, behind the interface SovAgent
reads (shared/WORLD_CONTRACT.md). The map and its legal moves are game.py's.

Forces, no state machine (PHYSICS.md principle 1; go/world.py): a life is a potential force, a connection the spot can still make into a
region it touches; a line is a force that holds (nothing crosses it); a region is the space the forces can still act in. A move is a force
crossing two reserves (two lives used) and raising one (the new spot's). A spot with no life left is spent, a dead opportunity (Go).

What the mind perceives, all of it every slice, doings only (LESSONS_LEARNED sec. 1):
- each spot (spot_<k>, named in the order made, never reused): budding (3 lives), branching (2), clinging (1), spent (0);
- each region (region_<r>, likewise): open (a move can be made in it), sealed (none can and no life is inside) or sheltering (none can
  and a life is inside: a survivor's, unless the spot can still act in another region), both for good (a region's lives only fall and
  its boundary never gains a spot), drawing (the push's own slice: Principle 0, only the pushed region changes);
- the sums the mind could only reach by adding up, each its own gerund (the user's rule): lives (holding<L>, the lives remaining),
  survivors (surviving<k>, spots with a life that no region lets act any more), regions (opening<k>, the open regions). Perceived, so a
  boundary can name them; never predicted (a counted state is not territory, clean code's law: the first smoke run owned and wanted
  potential:lives_holding6);
- each line (line_<j>): joining;
- hand: holding (the mind's turn, nothing pending) or resting (Go's hand);
- game: playing, won, lost (from this seat's side; nimworld.py's outcome object: the rules' conditions are territory);
- plan_stuck, the opponent's plan to leave the mind without a move, read one reply forward from the legal moves (plansworld's plan
  ladder, zodiac's plan_weak, Go's `hanging`): on the mind's turn, none (no move of the mind's leaves the opponent a reply after which
  the mind is stuck) / stoppable (some do, some don't) / unstoppable (every one does); on the opponent's turn, unstoppable if it has
  such a reply now, else none; none when the game is over.

Slices (Principle 0; go/world.py's stone landing then the loads read): a move takes two. In the push's slice the pushed region alone
reads drawing; in the next everything the move did lands: the lives used, the new spot, the region's children or its merged boundary,
the line, the game, the plan, the hand. The opponent's move does the same two slices in this seat, as another's (world.others: the world
says who, as Go and chess do). A finished game is set back in a slice of the world's own (blockbreaker's reform), nothing on offer while
it does; the starter alternates game by game (Go's league: alternate colours). Regions the mind settled stay held out of view (kept).

The force layers (WORLD_CONTRACT sec. 4; tetris's three): push_predictions, each push on offer followed through its landing, the effects
relative to the push (spot+end_<doing> for its endpoints, spot+new_clinging, region+0_<doing> for the region it acted in or that region's
children, line+0_joining, game_won, plan_stuck_<level>); potential_effects, what is certain from now with nothing pushed: nothing, the
world is still; effects_after, every fact the landing shows that differs from now; lived_rel, the receipt in the form the prediction
told; role_of; reaches, the two spots and the region; potentials, the work a push would do (maze v4's reading, blockbreaker's work()).

Territory declarations (PLAN.md sec. 4): spots, lines, the hand, the game and the sums are unclaimable (the space and the instruments);
regions are held by reading only (read_held: run.give tracks a region the mind's own move settled, for good; never by claims);
open regions are the mind's to gain (regions_to_gain, gain_effects: a region sealed or sheltering; Params.world_gain_regions).

My choices, named: the doings' words; n = 3 to start; the structure folded to the roles end / new / region (tetris folds the fall);
the push named by its force structure (join or loop, the endpoints' lives, merge or split, the lives usable on each side after) and by
what makes it one move (the visits joined and the boundaries sent to the far side); the sphere; horizon 4 (the push, its landing, the
reply, its landing: Go's watch spans the other's answer); gamma 0.7 (tetris's); the work of a push counts the spots, regions, lines and
the game it changes, not the hand.
"""
import copy
import random
import re

from game import LIVES, Position

import os
DOING = {3: "budding", 2: "branching", 1: "clinging", 0: "spent"}
NAME_LEVEL = int(os.environ.get("SPROUTS_NAMES", "0"))   # the push name's grain (push_name): 0, the force structure alone (decided by
# measurement 2026-12-05, runs/e7: the lands and the bridging in the name cost the three-spot share 0.76 -> 0.67, below in 5 of 5 seeds,
# since a finer name recurs less and its lived relations teach less; what they bought at four spots was 1-2 moves a run). 1 and 2 are arms
PLAN = "plan_stuck"
SUMS = ("lives", "survivors", "regions")   # the sums the mind could only reach by adding up, each its own gerund (the user's rule)


def spot(k):
    return f"spot_{k}"


def region(r):
    return f"region_{r}"


def line(j):
    return f"line_{j}"


class RandomPlayer:
    """The baseline opponent: a seeded random legal move (chess v2's random Black)."""

    def __init__(self, seed=0):
        self.rng = random.Random(f"sprouts-random:{seed}")

    def choose(self, pos):
        mvs = pos.moves()
        return self.rng.choice(mvs) if mvs else None


class Seat:
    """One player's seat on a game: the world object its mind holds (WORLD_CONTRACT sec. 2: a world object per mind). `me` is 0 or 1.
    With `opponent` a RandomPlayer, the seat drives the whole game; with None, another seat's mind moves through Match (two minds)."""
    still = True
    gamma = 0.7
    horizon = 4
    events = ()
    returns = frozenset()
    lived_relative = True
    unclaimable = ("spot_", "line_", "hand", "game", "lives", "survivors", "regions")   # (the sums: the game's own readings)
    IDLE_CAP = int(os.environ.get("SPROUTS_IDLE_CAP", "60"))   # 60 (2026-12-05, runs/e14: a mind with its one legal push settled in storage and
    # nothing wanting it idled for good; the clock is the game's own rule for a player who will not move, set past any wait for the tool's
    # answer (at most 9 slices at four spots) so thinking is never cut off; the forfeit is a lived loss of the win, and the want it opens
    # brings the pushes back). First none: (the user's Warp chess ruling, 2026-11-13: "no idle limit: in a game the mind
    # keeps its turn however long it thinks"; adopted 2026-12-05 after the clock at 12 cut off the mind's waiting for the tool's answer at four
    # spots, 3-4 forfeits of 30, runs/e4b. The arm SPROUTS_IDLE_CAP=12 keeps the forfeit; run.py's --idle-cap still ends a stalled run)
    # First: slices the hand may hold its turn with pushes on offer and none made before the turn is forfeit: the game lost (Go's
    # turn passes after 6 slices on offer; in Sprouts a turn cannot pass, and the rule's condition for a player who does not move is the
    # loss). My number. Found 2026-12-05 (runs/m7_s0): the one push on offer sat settled in storage, nothing wanted it, and the mind idled
    # for good; a forfeit is the rules' answer, and the lived loss is what brings the pushes back (a want for the win, needed_now)
    settled_gains = False   # the territory mapping (PLAN.md sec. 4, decided 2026-12-05 from the theory): the rules' conditions alone are
    # territory (the win, the opponent's plan); a settled region is no one's (the opponent cannot act there, nor can the mind). True: the
    # first mapping, regions to gain and held when the mind's move settled them (run.give), kept as an arm
    read_held = ("region_",)

    def __init__(self, n=3, seed=0, me=0, opponent=None, match=None):
        self.n, self.seed, self.me, self.them = n, seed, me, 1 - me
        self.opponent = opponent
        self.match = match
        self.t, self.diffs, self.log, self.games = 0, [], [], []
        self.others = set()
        self.kept = set()          # regions the mind settled, out of view after their game (held for good)
        self.moved = 0             # pushes made (Params.territory_outcome)
        self.spot0, self.region0, self.line0 = 0, 0, 0
        self.game_no = 0
        self.pos = None
        self.pending = None        # "land" after a push, "reset" when the game is over
        self.drawing = None        # the region drawn in during the push's slice
        self.last_made = None      # the mind's last move's record (lived_rel)
        self.last_push = None
        self.over = None           # the winner (0/1) once the game is over
        self.idle = 0              # slices on offer with no push (run.py reports)
        self._cf = False
        self.new_game()
        self.shown = self.read()

    # ---- the game -------------------------------------------------------------------------------------------------------------------

    def new_game(self):
        self.pos = Position(self.n, self.spot0, self.region0, self.line0)
        self.pos.player = self.game_no % 2   # the starter alternates: player 0 starts even games
        self.starter = self.pos.player
        self.over = None
        self.pending = None
        self.drawing = None
        self._plan_memo = {}

    def finish(self):
        """The game is over: the player to move has no move and has lost (normal play)."""
        self.over = 1 - self.pos.player
        if not self._cf:
            self.games.append(dict(game=self.game_no, starter=self.starter, winner=self.over, moves=self.pos.moves_made,
                                   mine=(self.over == self.me), slice=self.t))

    def reset(self):
        """A slice of the world's own: the finished game leaves view (the mind's settled regions kept), a new one begins."""
        for r in self.pos.regions:
            if self.pos.settled_by.get(r) == self.me:
                self.kept.add(region(r))
        self.spot0, self.region0, self.line0 = self.pos.next_spot, self.pos.next_region, self.line0 + len(self.pos.lines)
        self.game_no += 1
        self.new_game()

    # ---- readings -----------------------------------------------------------------------------------------------------------------

    @property
    def objs(self):
        return {o: None for o in self.read()}

    def read(self, pos=None):
        pos = pos or self.pos
        out = {}
        touching = pos.touching()
        for s in sorted(pos.degree):   # a spot reads its lives, and whether it bridges regions (touches two or more): the incidence the
            out[spot(s)] = DOING[pos.lives(s)] + ("-bridging" if pos.lives(s) > 0 and len(touching.get(s, ())) > 1 else "")   # alike moves
            # differ in (decided from the theory 2026-12-05: tetris's blocks and Go's stones read each side, the user's ruling)
        for r in sorted(pos.regions):   # a settled region: sealed (no life inside) or sheltering (a life inside, a survivor's unless it
            out[region(r)] = ("sheltering" if pos.live_spots(r) else "sealed") if pos.settled(r) else "open"   # can still act elsewhere)
        out["lives"] = f"holding{pos.total_lives()}"   # the lives remaining in all (3n - the moves made)
        out["survivors"] = f"surviving{pos.survivors()}"   # spots with a life that no region lets act any more: the game's survivors so far
        out["regions"] = f"opening{sum(1 for r in pos.regions if not pos.settled(r))}"   # the open regions
        for j in range(len(pos.lines)):
            out[line(pos.line0 + j)] = "joining"
        over = self.over if pos is self.pos else (None if pos.moves() else 1 - pos.player)
        out["game"] = "playing" if over is None else ("won" if over == self.me else "lost")
        # the hand: the mind's while its move is in hand or landing (Principle 0: the push's slice changes the region alone), the other's
        # once the landing has passed the turn
        holder = pos.made["player"] if (pos is self.pos and self.pending == "land") else pos.player
        out["hand"] = "holding" if (over is None and holder == self.me) else "resting"
        out[PLAN] = self.plan(pos, over)
        return out

    def plan(self, pos, over):
        """The opponent's plan to leave the mind without a move, from the legal moves one reply forward."""
        if over is not None:
            return "none"
        key = (pos.player, tuple(sorted((r, tuple(bs)) for r, bs in pos.regions.items())), tuple(sorted(pos.degree.items())))
        memo = self._plan_memo if pos is self.pos else {}
        if key in memo:
            return memo[key]
        if pos.player == self.them:
            level = "unstoppable" if any(not pos.after(m).moves() for m in pos.moves()) else "none"
        else:
            mvs = pos.moves()
            stuck_after = [any(not pos.after(m).after(r).moves() for r in pos.after(m).moves()) for m in mvs]
            level = "none" if not any(stuck_after) else ("unstoppable" if all(stuck_after) else "stoppable")
        memo[key] = level
        return level

    def states(self, tree=None):
        return dict(self.shown)

    def tool_questions(self):
        """The question the world puts to the mind's tool on its own (SovAgent.perceive; chess's world puts its mate question when the mind
        can give check, 2026-11-25): on the mind's turn, with the win at stake (contested while the game plays), how is the win made mine
        from here. Offered as an ask the tournament may make or not (ask_once_here: not twice in one situation). Decided from the theory
        2026-12-05: the ownership question about the win formed in the pool 3 slices of 163 at four spots, so the tool was asked twice in
        six games and no want for the win formed mid-game (E4's null)."""
        if os.environ.get("SPROUTS_TOOLQ", "1") == "1" and self.over is None and self.pos.player == self.me and self.pending is None and self.offered():
            return ["potential_game_won"]   # (SPROUTS_TOOLQ=0: the arm without the world's question)
        return []

    def position_key(self):
        return (self.pos.player, tuple(sorted((r, tuple(bs)) for r, bs in self.pos.regions.items())), tuple(sorted(self.pos.degree.items())))

    def them_seat(self):
        """This seat read from the opponent's side (the dream's shoes): the same game, me and them swapped, nothing shared but the position."""
        w = copy.copy(self)
        for k in ("act", "_noticed_by"):
            w.__dict__.pop(k, None)
        w.me, w.them = self.them, self.me
        w._plan_memo = {}
        w._cf = True
        w.shown = w.read()
        return w

    def truth(self):
        return self.read()

    # ---- what the mind can do ----------------------------------------------------------------------------------------------------------

    def push_name(self, mv, pos=None):
        """A push's name is its force structure, relative, and nothing else (the concept that recurs across games: join or loop, the
        endpoints' lives, merge or split, the lives usable on each side after). The spots joined are the object pushed (inv_of), as Go's
        placement keeps its point; which boundaries went to which side is not in the push at all: two legal moves alike in structure and
        spots are one offer, the first made (the mind cannot tell them apart; alike() counts them). First the whole move was the name,
        and no concept ever came round twice (trace_conditions.py, 2026-12-05: no split in 40 games)."""
        pos = pos or self.pos
        touching = pos.touching()
        level = NAME_LEVEL   # (the arms of the name's grain: 0 the structure alone, 1 and the lands, 2 and the bridging; SPROUTS_NAMES)
        la = f"{pos.lives(mv.a)}{'b' if level >= 2 and len(touching.get(mv.a, ())) > 1 else ''}"   # (b: the spot bridges regions)
        lb = f"{pos.lives(mv.b)}{'b' if level >= 2 and len(touching.get(mv.b, ())) > 1 else ''}"
        kind = "loop" if mv.a == mv.b else "join"
        after = pos.after(mv)
        sides = sorted(sum(min(after.lives(s), 2) for s in after.live_spots(r)) for r in after.made["touched"])
        # and what the push does to the lands (the independent sub-games the position splits into, Sprague-Grundy's atoms; decided from the
        # theory 2026-12-05: a push is its relative force structure, and at n = 4 the structure in play is the lands, Go's "what the stone
        # does to the other's groups"): each land after, as its usable lives and its live spots, sorted. Relative, recurring. (Tried and
        # taken out before it: the global sums in the name, _s<survivors>r<open regions>, which recurred less and taught nothing.)
        lands = sorted((sum(min(after.lives(s_), 2) for s_ in {s_ for r in rids for s_ in after.live_spots(r)}),
                        len({s_ for r in rids for s_ in after.live_spots(r)})) for rids in after.lands())
        land_str = "-".join(f"{u}l{k}" for u, k in lands) or "0"
        if level == 0:
            return f"{kind}{la}{lb}_{mv.kind}_{'v'.join(str(x) for x in sides)}"
        return f"{kind}{la}{lb}_{mv.kind}_{'v'.join(str(x) for x in sides)}_L{land_str}"

    def inv_of(self, mv, pos=None):
        """The push: its force structure, on the hand (Go's pass pushes the hand; the Nim world's take pushes the pile). First the spots
        joined were the object pushed, as Go's placement keeps its point; but a point recurs and spots never do, so no push id ever came
        round twice and the meta layer had no push to conflate (E, 2026-12-05: 0 splits). The spots a push acts on are its reach."""
        return (self.push_name(mv, pos), "hand", "holding")

    def offered(self):
        """push tuple -> the move made for it (the mind's turn, nothing pending, the game playing); moves alike in structure and spots are
        one offer, the first in the engine's order (alike() has the rest)."""
        if self.over is not None or self.pending is not None or self.pos.player != self.me:
            return {}
        out = {}
        for m in self.pos.moves():
            out.setdefault(self.inv_of(m), m)
        return out

    def alike(self):
        """push tuple -> every legal move it stands for (the measure of what one offer hides)."""
        out = {}
        for m in self.pos.moves():
            out.setdefault(self.inv_of(m), []).append(m)
        return out

    def invitations(self, tree=None):
        return sorted(self.offered())

    def reaches(self, inv):
        mv = self.offered().get(inv)
        return {spot(mv.a), spot(mv.b), region(mv.rid)} if mv else set()

    def potentials(self):
        return {f"{i[0]}_push:{i[1]}_{i[2]}": self.work(i) for i in self.invitations()}

    def acted_on(self, pos):
        """The true readings of what a push's force acts on: spots, regions, lines and the game, not the hand (an instrument)."""
        return {o: st for o, st in self.read(pos).items() if o != "hand"}

    def work(self, inv):
        """The work a push would do (maze v4's reading; blockbreaker's work()): the objects whose reading differs between a copy with the
        push and one waiting, through the landing, weighted gamma**k. Nothing moves while waiting (still), so it is the landing's changes."""
        mv = self.offered().get(inv)
        if mv is None:
            return 1.0
        before = self.acted_on(self.pos)
        after = self.acted_on(self.pos.after(mv))
        return self.gamma * sum(1 for o in set(before) | set(after) if before.get(o) != after.get(o))

    # ---- the forces followed forward -------------------------------------------------------------------------------------------------------

    def simulation(self):
        """The world alone, for the instruments' counterfactuals (copy_world): nothing of the mind (self_noticed wraps act as an instance
        attribute, maze v4's lesson), the opponent's random state copied."""
        w = copy.copy(self)
        for k in ("act", "_noticed_by"):
            w.__dict__.pop(k, None)
        w.pos = self.pos.copy()
        w.opponent = copy.deepcopy(self.opponent)
        w.kept, w.log, w.games, w.diffs, w.others = set(self.kept), [], [], list(self.diffs), set(self.others)
        w.push_keys = []   # (a copy's pushes are not the mind's: first the list was shared, and the dream's imagined pushes doubled it)
        w.shown = dict(self.shown)
        w._plan_memo = {}
        w._cf = True
        return w

    copy_world = simulation

    def landing(self, mv):
        """What the landing slice will show after this move (as the world will show it), and the move's record."""
        nxt = self.pos.after(mv)
        return self.read(nxt), nxt.made

    def relative(self, o, st, made):
        """The relative form of an effect of the move `made`: spot+end, spot+new, region+0, line+0, or the object's own name."""
        mv = made["move"]
        if o in (spot(mv.a), spot(mv.b)):
            return f"spot+end_{st}"
        if o == spot(made["spot"]):
            return f"spot+new_{st}"
        if o in {region(r) for r in made["touched"]}:
            return f"region+0_{st}"
        if o.startswith("region_"):   # another region an endpoint touches: settled by the life it used, or its sheltered life spent
            return f"region+1_{st}"
        if o == line(made["line"]):
            return f"line+0_{st}"
        if o in ("game", PLAN) or o in SUMS:   # (the same objects every game: their own names recur)
            return f"{o}_{st}"
        return None

    STRUCTURE = frozenset([("p0", "spot+end"), ("p0", "region+0"), ("spot+end", "region+0"), ("p0", "spot+new"), ("spot+new", "region+0"),
                           ("spot+end", "region+1")])

    def predicted(self, o):
        """Whether a change of this object is a potential effect the forces report (tetris's rule, zodiac's record: potential effects
        are gains in ownership, or losses of it, never every change): the game and the opponent's plan (the rules' conditions), and
        the regions under the settled arm. First every landing fact was predicted, so every one was owned and wanted (a line joining,
        a spot spent: potential:region+0_sheltering led the wants with the settled gains off, runs/m5_s0)."""
        return o in ("game", PLAN) or (self.settled_gains and o.startswith("region_"))

    def push_predictions(self):
        """Each push on offer followed through its landing: -> [(effect as the world will show it, slices from now, the relative force
        structure, the relative effect, (the push's whole id,))], for the objects whose change is a potential effect (predicted). Every
        change of the landing is certain once the push is made; effects_after has them all, for the stakes."""
        out = []
        for inv, mv in sorted(self.offered().items()):
            shown, made = self.landing(mv)
            cid = f"{inv[0]}_push:{inv[1]}_{inv[2]}"
            for o, st in sorted(shown.items()):
                if self.shown.get(o) == st or not self.predicted(o):
                    continue
                rel = self.relative(o, st, made)
                if rel is None:
                    continue
                out.append((f"{o}_{st}", 2, self.STRUCTURE, rel, (cid,)))
        return out

    def potential_effects(self, pushes=(), limit=4):
        """What is certain from now with nothing pushed: nothing (the world is still). With pushes given, the first push's landing."""
        if not pushes:
            return []
        by_name = {i[0]: m for i, m in self.offered().items()}
        by_name.update({f"{i[0]}_push:{i[1]}_{i[2]}": m for i, m in self.offered().items()})
        mv = by_name.get(pushes[0])
        if mv is None:
            return []
        shown, made = self.landing(mv)
        out = []
        for o, st in sorted(shown.items()):
            if self.shown.get(o) == st or not self.predicted(o):
                continue
            rel = self.relative(o, st, made)
            if rel is not None:
                out.append((f"{o}_{st}", 2, self.STRUCTURE, rel))
        return out

    @staticmethod
    def role_of(node):
        if node == "p0":
            return "push", False
        if node == "spot+end":
            return "spot", False
        if node == "spot+new":
            return "spot", True
        if node in ("region+0", "region+1"):
            return "region", True
        return node, False

    def effects_after(self, inv=None):
        """Every fact the landing shows that differs from now, if this push is made (None: nothing changes, the world is still)."""
        mv = self.offered().get(inv) if inv is not None else None
        if mv is None:
            return frozenset()
        shown, _ = self.landing(mv)
        return frozenset(f"{o}_{st}" for o, st in shown.items() if self.shown.get(o) != st)

    def lived_rel(self, e, inv):
        """The relative form of the last push's lived effect (the form push_predictions told), else None (the raw effect stands)."""
        made = self.last_made
        if not inv or made is None or inv != self.last_push:
            return None
        o, _, st = e.rpartition("_")
        return self.relative(o, st, made)

    # ---- territory declarations ----------------------------------------------------------------------------------------------------------

    def regions_to_gain(self):
        if not self.settled_gains:
            return set()
        return {region(r) for r in self.pos.regions if not self.pos.settled(r)}

    def gain_effects(self):
        return {f"{r}_{d}" for r in self.regions_to_gain() for d in ("sealed", "sheltering")}

    def is_gain_effect(self, e):
        return self.settled_gains and e.startswith("region_") and e.endswith(("_sealed", "_sheltering"))

    @staticmethod
    def kind_of(name):
        return re.sub(r"_?\d+", "", name)

    # ---- a slice ---------------------------------------------------------------------------------------------------------------------

    def renew(self):
        """Nothing here: a finished game is set back in a slice of the world's own (act), never in the mind's tick (blockbreaker's lesson)."""

    def act(self, inv=None, hold=False):
        before = dict(self.shown)
        theirs = False
        if self.__dict__.get("_forfeit_from") is not None:   # the other seat's mind forfeited its turn this slice (Match.forfeited): this
            self.over = self._forfeit_from                     # seat shows the same end, in step, and both reset next slice
            self._forfeit_from = None
            if not self._cf:
                self.games.append(dict(game=self.game_no, starter=self.starter, winner=self.over, moves=self.pos.moves_made,
                                       mine=(self.over == self.me), slice=self.t, forfeit=True))
            self.pending = "reset"
            self.shown = self.read()
            self.diffs = [f"{o}: {before.get(o)} -> {st}" for o, st in sorted(self.shown.items()) if before.get(o) != st]
            self.others = {o for o in set(before) | set(self.shown) if before.get(o) != self.shown.get(o)}
            self.t += 1
            return self.diffs
        offered = self.offered()
        legal = inv is not None and inv in offered
        if inv is not None and not self._cf:
            self.log.append((self.t, inv[0], legal))
        if self.pending == "land":   # the last move lands: everything it did
            self.pending = None
            self.drawing = None
            theirs = self.pos.made["player"] == self.them
            if not self.pos.moves():
                self.finish()
                self.pending = "reset"
        elif self.pending == "reset":   # the world's own slice: the finished game leaves, a new one begins
            self.pending = None
            self.reset()
            theirs = True
        elif legal:   # the mind's push: only the region changes
            mv = offered[inv]
            self._key_before_push = self.position_key()   # (the position it is made from: the dream's told edges are answered by it)
            self.__dict__.setdefault("push_keys", []).append((self._key_before_push, inv))   # (one per push of the mind's, in order)
            self.drawing = mv.rid
            self.pos.apply(mv)
            self.last_made, self.last_push = self.pos.made, inv
            self.moved += 1
            self.idle = 0
            self.pending = "land"
        elif self.over is None and self.pos.player == self.them:   # the opponent's push, as another's: only the region changes
            mv = self.opponent.choose(self.pos) if self.opponent is not None else (self.match.reply(self) if self.match else None)
            if mv is not None:
                self.drawing = mv.rid
                self.pos.apply(mv)
                self.pending = "land"
                theirs = True
        elif offered:
            self.idle += 1
            if self.idle >= self.IDLE_CAP:   # the turn forfeit: the game is lost by the clock
                self.over = self.them
                if not self._cf:
                    self.games.append(dict(game=self.game_no, starter=self.starter, winner=self.over, moves=self.pos.moves_made,
                                           mine=False, slice=self.t, forfeit=True))
                self.pending = "reset"
                self.idle = 0
                theirs = True
                if self.match is not None:
                    self.match.forfeited(self)
        if self.pending == "land" and self.drawing is not None:   # Principle 0 (Go's landing: the shown state is last slice's with the
            self.shown = dict(before)                                #  one object changed): the pushed region alone reads drawing
            self.shown[region(self.drawing)] = "drawing"
        else:
            self.shown = self.read()
        self.diffs = [f"{o}: {before.get(o)} -> {st}" for o, st in sorted(self.shown.items()) if before.get(o) != st]
        changed = {o for o in set(before) | set(self.shown) if before.get(o) != self.shown.get(o)}
        self.others = changed if theirs else set()
        self.t += 1
        return self.diffs
