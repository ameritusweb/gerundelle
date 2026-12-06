"""The Warp world with the opponent's plans as the mind's territory (PLAN.md step 2; the user, 2026-11-13: territory is "being able to
'thwart' the hypothetical plans of the opponent"; "a plan is a gain of a piece, a square, or an outpost").

The mind plays White; the opponent's plans are Black's (plans.py). Each plan has an object, by kind and square: plan_piece_<sq>,
plan_square_<sq>, plan_outpost_<sq>, 3 x 64 (chess; 3 x 112 in warpchess). A plan on the mind's king is the plan to checkmate it
(cognitivechess_v2/PLAN.md). Its doing, read each time the board changes (memoized by position):
  stoppable    a gain one of Black's moves would make now, and the mind has a move after which it is no longer there (one move: the
               two-move reading is the tool's, PLAN.md "Tool use", and too slow for every slice: check_plans.py)
  unstoppable  a gain one of Black's moves would make now that no move of the mind's stops
  none         no gain there for Black now
Territory (give), three levels (the user, 2026-11-13): no plan there, held; a plan the mind can stop, contested; one it can't, lost.
Held by reading only (read_held). Potential effects (push_predictions, PLAN.md step 3): what each move on offer would do to the plans. The pieces and files are no one's to claim (unclaimable), as Go's stones are once territory moved off them; `material` is left
claimable (a placed want, rung 1's, is about it).
"""
import plans
import re
from rustboard import TOTAL_SQUARES, square_name, square_rank
from warpworld import WarpWorld

KINDS = ("piece", "square", "outpost")


def kinds():
    """The opponent's plan kinds read: KINDS, and their pins with plans.PIN_READ (2026-11-21)."""
    return (KINDS + (("pin", "discover", "promote") if plans.PIN_READ else ()) + (("fork",) if plans.FORK_READ else ())
            + (("via",) if plans.ENABLE_READ else ()) + (("line",) if plans.LINE_READ else ()) + (("tempo",) if plans.TEMPO_READ else ()))
WHITE, BLACK = True, False


SQUARES = list(range(TOTAL_SQUARES))   # (chess: all 64 squares; warpchess listed the 112 real squares of two 7-rank boards)


def plan_obj(kind, sq):
    return f"plan_{kind}_{square_name(sq)}"


# Stalemate, an opponent plan (cognitivechess_v2; the user, 2026-11-17: "stalemate is an opponent plan", "only stalemate"): a draw that
# turns the opponent's loss into their gain. The mind's own move makes it (leaving them no legal move while not in check), so its doing is
# read off the mind's moves: none (no move of mine stalemates them), stoppable (some do, some don't), unstoppable (every move does), made
# (the board is stalemate). Territory as the other plans: held at none, contested at stoppable, lost at unstoppable or made (give).
STALEMATE = "plan_stalemate"


def stalemates(after, them=BLACK):
    """Whether the board, them to move, is stalemate: no legal move, not in check (the mind's move left it so)."""
    return not after.legal_moves and not after.is_in_check(them)


def stalemate_doing(board, memo, me=WHITE):
    """plan_stalemate's doing on this board: made if it is stalemate with them to move; else read off my moves (me to move, as the
    opponent's plans are read off their turned board)."""
    them = not me
    if board.turn == them and stalemates(board, them):
        return "made"
    b, mine = plans.moves(board, me, memo)
    if not mine:
        return "none"
    n = sum(1 for x in mine if stalemates(plans._after(b, x), them))
    return "none" if n == 0 else ("unstoppable" if n == len(mine) else "stoppable")


# Threefold repetition, an opponent plan (the user, 2026-11-21: "make it an opponent plan", after a +3.6 position against Stockfish was
# drawn by 52. Qe7, the third repetition, which nothing in the mind's world showed as anything; as stalemate, ruled 2026-11-17). A
# draw the mind's move makes (the position a third time) or allows (Black then has a reply that is the position a third time). Read off
# the mind's moves: none (no move of mine makes or allows it), stoppable (some do), unstoppable (every move does), made (the position
# stands a third time). Territory as the other plans (give). PlansWorld.repetition_read, default off.
REPETITION = "plan_repetition"


def repetition_doing(world, board, memo, me=WHITE):
    """plan_repetition's doing (me to move): made, or read off my moves: -> (doing, {my move uci: "made" | "allowed"})."""
    reps = world.__dict__.get("_reps", {})
    if reps.get(world._rep_key(board), 0) >= 3:
        return "made", {}
    if not any(v >= 2 for v in reps.values()):   # (no position stands twice: nothing can be a third time)
        return "none", {}
    them = not me
    b, mine = plans.moves(board, me, memo)
    bad = {}
    for x in mine:
        after = plans._after(b, x)
        if reps.get(world._rep_key(after), 0) >= 2:
            bad[x.uci()] = "made"
            continue
        a2, theirs = plans.moves(after, them, memo)
        if any(reps.get(world._rep_key(plans._after(a2, y)), 0) >= 2 for y in theirs):
            bad[x.uci()] = "allowed"
    if not bad:
        return "none", bad
    return ("unstoppable" if len(bad) == len(mine) else "stoppable"), bad


# The lead as a ratio, a staircase of territory (the user, 2026-11-21: "when it's leading, it should be trying to trade pieces";
# "territory of course"). The standing's "up" is held forever once reached, so a trade when ahead gained nothing the mind could feel
# and cost it a held piece's bearing: it took even piece trades in 2% of its chances when 3+ ahead, 8% when level. The lead read as
# White's material over Black's (kings out), in steps of 1/RATIO_STEPS, after Black has answered: each new highest level of a game is
# territory for good (as each new forced mate is), so an even trade when ahead (20 v 17 to 17 v 14) reaches a new one. A move is
# predicted to reach one when the exchange it starts settles there (static exchange: Black loses what is taken, White what the exchange
# costs it). PlansWorld.ratio_read, default off.
WORSE = {"free": 0, "pressed": 0, "checked": 1, "pinned": 1, "xrayed": 1, "traded": 1, "trading": 1, "forkable": 1, "hanging": 2, "trapped": 2, "endangered": 3, "mated": 4}   # (a bearing's states by how much of it they would win)
DANGER_DEPTH = 8   # (the king's danger: Stockfish's search for their forced mate, shallower than the mind's own mates' DEPTH)
RATIO = "standing_ratio"
RATIO_STEPS = 20


def side_material(board, colour):
    from rustboard import PIECE_VALUES
    return sum(PIECE_VALUES[board.pieces[sq]] for sq in range(TOTAL_SQUARES) if board.pieces[sq] and board.colors[sq] == colour)


def ratio_level(mine, theirs):
    """The lead's level: floor(ratio x RATIO_STEPS); RATIO_STEPS is even (1:1)."""
    return int(RATIO_STEPS * mine / max(1, theirs))


# Coverage (cognitivechess_v2; the user, 2026-11-17: impossible_demands.md; "option A please"; piece plans only): plans of the opponent's that the mind can
# stop one at a time but not together, since it has one move. A plan is stoppable when some move of the mind's ends it; a set of
# stoppable plans is uncovered when no single move ends them all ("logical defeat precedes material defeat": one of them falls, the
# opponent's choice). Each smallest uncovered set is a region of its own, named by its member plans, cover_<plan>_and_<plan>[...]:
#   none       not all its members stand as stoppable plans now
#   covered    they all stand, and one move of the mind's ends them all
#   uncovered  they all stand, and no move of the mind's ends them all
# Territory as the plans': held at none, contested at covered, lost at uncovered (give). The members keep their own readings
# (each still stoppable, contested); the set's loss is what they can't say alone. My readings, for the user to change: sets of two
# and three plans (an uncovered four would need every three of it covered: not read); a set is named the first time it is uncovered
# on the game's board (not in a dream), and read from then on.
COVER = "cover_"


def cover_obj(members):
    return COVER + "_and_".join(sorted(plan_obj(*g) for g in members))


COVER_KINDS = ("piece",)   # (the user, 2026-11-17: "Piece plans only": the plans to win a piece, the king's included; square and
#   outpost plans keep their own readings. First all kinds: a small fork position had 21 square plans and hundreds of sets of them)


def coverage(board, memo, me, them):
    """-> (the opponent's stoppable one-move piece plans, {my move: the plans it ends}) on a board (whoever is to move: read as
    read_plans reads, the plans theirs as if they moved, the stops mine as if I did)."""
    one = [g for g in plans.one_move(board, them, me, memo) if g[0] in COVER_KINDS]
    if len(one) < 2:
        return frozenset(one), {}
    b, mine = plans.moves(board, me, memo)
    stops = {x: frozenset(g for g in one if not plans.there(g, plans._after(b, x), them, me, memo)) for x in mine}
    stoppable = frozenset(g for g in one if any(g in s for s in stops.values()))
    return stoppable, stops


def uncovered_sets(stoppable, stops):
    """The smallest sets (two or three plans) of stoppable plans no single move ends together."""
    from itertools import combinations
    ends = list(stops.values())

    def covered(t):
        return any(t <= s for s in ends)

    s = sorted(stoppable)
    pairs = [frozenset(p) for p in combinations(s, 2) if not covered(frozenset(p))]
    triples = [frozenset(t) for t in combinations(s, 3)
               if not covered(frozenset(t)) and all(covered(frozenset(p)) for p in combinations(t, 2))]
    return pairs + triples


def cover_doing(members, stoppable, stops):
    if not members <= stoppable:
        return "none"
    return "covered" if any(members <= s for s in stops.values()) else "uncovered"


def seat(world):
    """(me, them): the seat's colours (GameWorld.me; White for a world with no seat)."""
    me = getattr(world, "me", WHITE)
    return me, not me


class _ContestedLoss:
    """PlansWorld.contested_loss_regions: the draws, and (with via_now) their chains on the mind's pieces."""

    def __init__(self, via, own_bearings=None):
        self.via = via
        self.own = own_bearings   # (with endangered_now_lost: the mind's own pieces' bearings, "white_"/"black_"; 2026-11-23, 27...Kf8:
        #                            the king x-rayed, contested, walked into mate in 5, felt as nothing)

    def __contains__(self, r):
        r = str(r)
        return (r in (STALEMATE, REPETITION) or (self.via and r.startswith(("plan_via_", "plan_piece_")))
                or (self.own is not None and r.startswith(self.own) and r.endswith("_bearing")))


def force_tag(forces):
    """The forces acting on a region after the move, as a name (world.force_names; the user, 2026-11-23: "distances and positions and
    materials are inferred, never used"): who presses or guards it — theirs, p0 (the piece moved), mine (its others), enabled."""
    who = sorted({w for w, _ in forces if w in ("theirs", "p0", "mine", "enabled")})
    return "[" + ("+".join(who) or "none") + "]"


class PlansWorld(WarpWorld):
    unclaimable = ("white_", "black_", "file_", "standing_", "outcome_")   # (cognitivechess_v2: standing_ and outcome_ are held only by
    #   reading, forever once reached: give, HELD_FOREVER)
    read_held = ("plan_", COVER, "center_", "kingzone_", "dev_", "castling", "promo_", "pawns_")
    covers_read = False   # (coverage: off unless a world turns it on, so the league running on this code is unchanged)

    def read_covers(self):
        """cover object -> its doing on the board as it stands: every set named so far, and any uncovered set found now (named here,
        on the game's board only: a dream's or imagining's board names none)."""
        me, them = seat(self)
        key = ("covers", self.board.zobrist_hash())
        memo = self._plan_memo
        if key not in memo:
            memo[key] = coverage(self.board, memo, me, them)
        stoppable, stops = memo[key]
        named = self.__dict__.setdefault("_cover_sets", {})
        if not self.__dict__.get("dreaming") and not self.__dict__.get("imagining"):
            for t in uncovered_sets(stoppable, stops):
                named.setdefault(cover_obj(t), t)
            if self.board.turn == me:   # the sets a move on offer would uncover, named as the board is read, so they are shown and held
                b, mine = plans.moves(self.board, me, memo)   # before the mind's slice (first named only by the predictions, inside
                for x in mine:                                 # the slice: a walk-in wasn't a loss the slice it was first seen, and a
                    after = plans._after(b, x)                 # mind that moved then never read it as one; check_cover_room.py)
                    k = ("covers", after.zobrist_hash())
                    if k not in memo:
                        memo[k] = coverage(after, memo, me, them)
                    for t in uncovered_sets(*memo[k]):
                        named.setdefault(cover_obj(t), t)
        return {o: cover_doing(t, stoppable, stops) for o, t in named.items()}

    def cover_effects(self, b, move, land, push, now, stoppable_now, stops_now):
        """What a move would do to coverage, as the world will show it a slice after (the plan effects' timing, 2): sets named now that
        it changes, and uncovered sets it would make. Force structure, relative to the move: each member plan converging on the set
        (member+<kind>@<distance from where the piece lands>, the members' identities), and p0 if the piece moved answered a member
        before the move (a defender drawn off) or answers one after it."""
        from rustboard import square_file, square_rank, square_side
        me, them = seat(self)
        memo = self._plan_memo
        key = ("covers", b.zobrist_hash())
        if key not in memo:
            memo[key] = coverage(b, memo, me, them)
        stoppable, stops = memo[key]
        named = self.__dict__.setdefault("_cover_sets", {})
        after = {o: cover_doing(t, stoppable, stops) for o, t in named.items()}
        for t in uncovered_sets(stoppable, stops):
            after.setdefault(cover_obj(t), "uncovered")
        sets = dict(named)
        sets.update({cover_obj(t): t for t in uncovered_sets(stoppable, stops)})
        if not self.__dict__.get("dreaming") and not self.__dict__.get("imagining"):
            # a set a move on offer would uncover is named now, held while none (give), as every plan region is from the start: else
            # walking into a new fork predicted the loss of a region not yet the mind's, which is no loss
            for o, t in sets.items():
                named.setdefault(o, t)
        out = []
        for o, new in after.items():
            if now.get(o, "none") == new:
                continue
            members = sets[o]
            forces = set()
            for kind, sq in members:
                d = (max(abs(square_file(sq) - square_file(land)), abs(square_rank(sq) - square_rank(land)))
                     if square_side(sq) == square_side(land) else "x")
                forces.add((f"member+{kind}" if self.force_names else f"member+{kind}@{d}", "cover"))
            answered_before = any(x.from_square == move.from_square and (s & members) for x, s in stops_now.items())
            answers_after = any(x.from_square == land and (s & members) for x, s in stops.items())
            if answered_before or answers_after:
                forces.add(("p0", "cover"))
            out.append((f"{o}_{new}", 2, frozenset(forces), f"cover+{len(members)}_{new}", (push,)))
        return out

    def __init__(self, fen, **kw):
        self._plan_memo = {}
        self._plan_read = {}
        kw["forces"] = True
        super().__init__(fen, **kw)
        self.objs.update({plan_obj(k, sq): None for k in KINDS for sq in SQUARES})
        self.objs[STALEMATE] = None

    DIRS = {(0, 1): "n", (1, 1): "ne", (1, 0): "e", (1, -1): "se", (0, -1): "s", (-1, -1): "sw", (-1, 0): "w", (-1, 1): "nw"}

    def block_map(self, board=None):
        """The blocking force (block_forces_read): each piece's force along each way it moves, held back at the first square it can't enter —
        its own piece there, or any piece in front of a pawn's push. -> {(blocked square, way): blocker square}, ways named by the push's
        direction (a knight's by its jump, e.g. "n2e1"). Memoized by position."""
        board = self.board if board is None else board
        key = ("blocks", board.zobrist_hash())
        memo = self._plan_memo
        if key in memo:
            return memo[key]
        import chess as _c
        b = _c.Board(board.to_fen())
        out = {}
        for sq, p in b.piece_map().items():
            f0, r0 = _c.square_file(sq), _c.square_rank(sq)
            if p.piece_type == _c.KNIGHT:
                steps = [((dx, dy), 1) for dx, dy in ((1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2))]
            elif p.piece_type == _c.PAWN:
                steps = [((0, 1 if p.color else -1), 1)]
            else:
                dirs = (list(self.DIRS) if p.piece_type in (_c.QUEEN, _c.KING) else
                        [d for d in self.DIRS if (d[0] == 0 or d[1] == 0)] if p.piece_type == _c.ROOK else [d for d in self.DIRS if d[0] and d[1]])
                steps = [(d, 1) for d in dirs]
            for (dx, dy), _ in steps:
                f, r = f0 + dx, r0 + dy
                if not (0 <= f < 8 and 0 <= r < 8):
                    continue   # (the edge: no way there, nothing to block)
                t = _c.square(f, r)
                q = b.piece_at(t)
                if q is not None and (q.color == p.color or p.piece_type == _c.PAWN):
                    way = self.DIRS.get((dx, dy)) or (("n" if dy > 0 else "s") + str(abs(dy)) + ("e" if dx > 0 else "w") + str(abs(dx)))
                    out[(sq, way)] = t
        memo[key] = out
        return out

    HOMES = {"white_rook_a1": "a1", "white_knight_b1": "b1", "white_bishop_c1": "c1", "white_queen_d1": "d1", "white_king_e1": "e1",
             "white_bishop_f1": "f1", "white_knight_g1": "g1", "white_rook_h1": "h1", "black_rook_a8": "a8", "black_knight_b8": "b8",
             "black_bishop_c8": "c8", "black_queen_d8": "d8", "black_king_e8": "e8", "black_bishop_f8": "f8", "black_knight_g8": "g8",
             "black_rook_h8": "h8"}

    def read_develop(self, at=None):
        """Each piece, pawns included, developed or at home (develop_read): <piece>_developed -> home while it stands on its starting square,
        developed once it has left it. `at`: piece id -> square (default where they stand now)."""
        from rustboard import square_name as _sqn
        at = {o: sq for o, sq in self.where.items() if sq is not None} if at is None else at
        homes = {o: o.rsplit("_", 1)[1] for o in at if re.fullmatch(r"(white|black)_[a-z]+_[a-h][1-8]", o)}   # (every piece, pawns
        return {f"{o}_developed": ("home" if _sqn(at[o]) == h else "developed") for o, h in homes.items()}   #  too: its id names its home)

    def develop_effects(self, move, land, push):
        """The development predicted (develop_read), as any reading is: the piece the move takes off its starting square developed (p0), or
        one the move puts back on it at home. Relative: develop[p0]_developed / _home (force_names), else develop+0_..."""
        me, _ = seat(self)
        mine_ = "white_" if me else "black_"
        mover = self.ids_at(move.from_square)
        at = {o: sq for o, sq in self.where.items() if sq is not None}
        at[mover] = land
        out = []
        for k, new in self.read_develop(at).items():
            if k.startswith(mine_) and self.shown.get(k) is not None and self.shown.get(k) != new:
                forces = frozenset({("p0", "develop")})
                rel = f"develop{force_tag(forces)}_{new}" if self.force_names else f"develop+0_{new}"
                out.append((f"{k}_{new}", 2, forces, rel, (push,)))
        return out

    def read_blocks(self, board=None, at=None):
        """Each piece's ways, open or blocked by a piece (the blocking force, block_map): <piece>_way_<way> -> blocked_by_<blocker> or open.
        On `board` (default the world's) with `at` (square -> piece id; default where the pieces stand now)."""
        import chess as _c
        board = self.board if board is None else board
        at = {sq: o for o, sq in self.where.items() if sq is not None} if at is None else at
        blocks = self.block_map(board)
        out = {}
        b = _c.Board(board.to_fen())
        for sq, p in b.piece_map().items():
            o = at.get(sq)
            if o is None:
                continue
            f0, r0 = _c.square_file(sq), _c.square_rank(sq)
            if p.piece_type == _c.KNIGHT:
                ways = [(("n" if dy > 0 else "s") + str(abs(dy)) + ("e" if dx > 0 else "w") + str(abs(dx)), dx, dy)
                        for dx, dy in ((1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2))]
            elif p.piece_type == _c.PAWN:
                ways = [("n" if p.color else "s", 0, 1 if p.color else -1)]
            else:
                ds = (list(self.DIRS) if p.piece_type in (_c.QUEEN, _c.KING) else
                      [d for d in self.DIRS if (d[0] == 0 or d[1] == 0)] if p.piece_type == _c.ROOK else [d for d in self.DIRS if d[0] and d[1]])
                ways = [(self.DIRS[d], d[0], d[1]) for d in ds]
            for way, dx, dy in ways:
                if not (0 <= f0 + dx < 8 and 0 <= r0 + dy < 8):
                    continue
                t = blocks.get((sq, way))
                out[f"{o}_way_{way}"] = f"blocked_by_{at.get(t, 'a piece')}" if t is not None else "open"
        return out

    def read_plans(self):
        """plan object -> its doing, for the board as it stands (memoized by position)."""
        key = self.board.zobrist_hash()
        if key in self._plan_read:
            if not self.repetition_read:
                return self._plan_read[key]
            me_, _ = seat(self)
            rd, self._repetition_moves = repetition_doing(self, self.board, self._plan_memo, me_)
            return dict(self._plan_read[key], **({REPETITION: rd} if rd != "none" else {}))
        if len(self._plan_memo) > 200_000:   # (a bound on memory: the memo is a cache, cleared when large)
            self._plan_memo.clear()
        memo = self._plan_memo
        me, them = seat(self)
        one = plans.one_move(self.board, them, me, memo)
        out = {}
        if one:
            b, mine_moves = plans.moves(self.board, me, memo)
            for g in one:
                squares = {g[1]}
                stop = any(not plans.there(g, plans._after(b, x), them, me, memo)
                           for x in sorted(mine_moves, key=lambda x: -plans.touches(x, squares)))
                out[plan_obj(*g)] = "stoppable" if stop else "unstoppable"
        if plans.ENABLE_READ and self.board.is_in_check(me):   # a chain of theirs that stands is made: I am in check and they take the
            for t_ in plans.enabled(self.board, them, me, memo):   # piece after any answer (lost, as a made stalemate is; 2026-11-22)
                out[plan_obj("via", t_)] = "made"
        if plans.FORK_READ:   # a fork of theirs that stands is made: lost, as a made stalemate is (2026-11-22: once ...Nf3+ was played the
            for s_ in range(len(self.board.pieces)):   # fork was no longer a plan to make, read "none", and its landing read as their plan
                if plans.fork_targets(self.board, s_, them, me, memo):   # ending — a gain — the moment it struck)
                    out[plan_obj("fork", s_)] = "made"
        st = stalemate_doing(self.board, memo, me)
        if st != "none":
            out[STALEMATE] = st
        if self.repetition_read:   # (the position's repetitions are history, not the board: read fresh, kept out of the memo below)
            self._plan_read[key] = out
            rd, self._repetition_moves = repetition_doing(self, self.board, memo, me)
            out = dict(out)
            if rd != "none":
                out[REPETITION] = rd
            return out
        self._plan_read[key] = out
        return out

    def push_predictions(self):
        """What each move on offer would do to the opponent's plans (PLAN.md step 3; the user, 2026-11-13: ending a plan or stopping one
        is a gain, a new plan or one made unstoppable a loss; which is which the mind's register reads). For each move: the plans it
        ends (no longer a one-move plan after it) and the plans it creates (stoppable or not, read afresh); each as the world will show
        it a slice after the move (the move's slice changes only the
        piece moved: principle 0). Read relative to the move: the plan's kind, how far its square is from where the piece lands (steps
        on the same board, "x" across), and what presses the square after the move (`p0` the piece moved, `mine` the mind's others,
        `theirs` the opponent's). Whether a plan already there becomes stoppable is not predicted here: it is the tool's (tool.MindTool
        stands its answers as predictions). Checked by check_plans_effects.py. -> [(effect, 2, force structure, relative effect, (the move's push id,))]."""
        from rustboard import square_file, square_rank, square_side
        invs = self.invitations()
        if not invs:
            return []
        memo = self._plan_memo
        me, them = seat(self)
        now = self.read_plans()   # plan object -> stoppable / unstoppable
        current = {g: now[plan_obj(*g)] for g in ((k, sq) for k in kinds() for sq in SQUARES) if plan_obj(*g) in now}
        out = []
        if self.covers_read:   # (coverage now: the sets named and their doings, and which of my moves end which plans)
            covers_now = self.read_covers()
            stoppable_now, stops_now = memo[("covers", self.board.zobrist_hash())]
        for inv in invs:
            move = self.offers().get(inv[0])
            if move is None:
                continue
            b = plans._after(plans.turned(self.board, me), move)
            one_after = plans.one_move(b, them, me, memo)
            touched = {move.from_square, move.final_square}
            land = move.final_square
            pm, pt = plans.press(b, me, memo), plans.press(b, them, memo)
            changes = {}
            for g, doing in current.items():   # the plans it ends
                if g not in one_after:
                    changes[g] = "none"
            for g in set(one_after) - set(current):   # the plans it creates, each read afresh: stoppable or not
                changes[g] = self._stop_doing(g, b, memo)
            if (self.check_shield_read and b.is_in_check(them)
                    and not (self.board.pieces[land] and bool(self.board.colors[land]) != me)):   # (a check shields for one move only:
                for g in [g for g, v in changes.items() if v == "none" and g in current and g[1] != move.from_square]:   # a plan of
                    if g[1] != land and land not in pm.get(g[1], ()):   # theirs isn't ended by their having to answer check, only where
                        del changes[g]   # the moved piece now covers its square; 2026-11-23, 24...Qh1+ "ended their plan to win the
                        #                  piece on g7", +15; 37...Qc1+ ended their pins on c8 and d6, +12)
            if self.capture_follow_read and not b.is_in_check(them):   # (a move that leaves a piece of its own hanging: their taking
                rb_, ms2 = plans.moves(b, them, memo)                     # it is their answer, and a plan of theirs it ends counts only
                hang = [m2 for m2 in ms2 if b.pieces[m2.final_square] and bool(b.colors[m2.final_square]) == me   # if still ended
                        and self.effective_bearing(b, m2.final_square, me)[0] in self._taken_next()]   # after it; 2026-11-23, 9...b5?? cut
                if hang:   # the queen's defence of the a5 knight, felt +12.5 for blocking Qa4's diagonal, gains Qxa5 undid)
                    m2 = max(hang, key=lambda x: plans.weigh(b, x.final_square))
                    caps_ = ([x for x in hang if x.final_square == m2.final_square] if self.capture_follow_every else [m2])
                    again_ = set()   # (capture_follow_every: a plan stays ended only if it is ended after every capture of that piece
                    for x in caps_:  #  they have — not the first one listed; 2026-11-24, 12...Ne3: Bxe3 and fxe3 undo different gains)
                        again_ |= set(plans.one_move(plans._after(rb_, x), them, me, memo))
                    for g in [g for g, v in changes.items() if v == "none" and g in current]:
                        if g in again_ or g[1] == m2.final_square:
                            del changes[g]
            if self.via_now:   # after its move it is their turn: a chain of theirs that wins a piece of mine and is there for them to make is
                for g in one_after:   # made next, not a threat it can still answer (the user, 2026-11-22, "yes, fix it": 24. Kf3 left ...Nh4+,
                    if g[0] == "via":  # king and queen forked, read "stoppable" — as if it moved again — and cost Kf3 nothing)
                        changes[g] = "unstoppable"
                    elif g[0] == "piece" and b.pieces[g[1]] and bool(b.colors[g[1]]) == me:   # a piece of its own already hanging and
                        o_ = self.ids_at(move.from_square) if g[1] == move.final_square else self.ids_at(g[1])   # still so after its move:
                        traded_ = (g[1] == move.final_square and self.board.pieces[move.final_square]
                                   and bool(self.board.colors[move.final_square]) != me
                                   and plans.weigh(self.board, move.final_square)
                                   >= plans.weigh(self.board, move.from_square))   # (it took as much as it is: a
                        if o_ and not traded_ and self.shown.get(f"{o_}_bearing") == "hanging" and                                 self.effective_bearing(b, g[1], me)[0] in (("hanging", "traded") if self.traded_now_lost else ("hanging",)):   # trade, 3. exd5 Qxd5, not a loss)   # taken next — the bearings, already lost, read no
                            #   (traded too, with traded_now_lost: they take next and come out ahead; 2026-11-23, 6...Nf6?? into exf6, the
                            #   knight hanging on e4 read as saved, "ends their plan to win the piece on e4", +9)
                            changes[g] = "unstoppable"   # change (2026-11-22: 3. e5, the e4 pawn hit by d5 then by ...Nxe5, felt as
                            #                              saved, "ends their plan to win e4", every seed-1 game a pawn down by move 3)
                if changes.get(("piece", move.final_square)) == "unstoppable" and changes.get(("piece", move.from_square)) == "none":
                    del changes[("piece", move.from_square)]   # the threat followed the piece: the plan on the square it left isn't ended
                    #                                            (2026-11-22: 3. e5 "ended their plan to win e4" for the pawn's weight
                    #                                            while losing it on e5, net zero)
            if self.chain_read:   # its own chain: a forcing move whose follow-up ends plans of theirs, whatever they answer (2026-11-22)
                for g in self.chain_ends(move, b, current, memo, push=f"{inv[0]}_push:{inv[1]}_{inv[2]}"):
                    if g not in changes:
                        changes[g] = "none"
            # (whether a plan already there becomes stoppable or not is the tool's to answer: the user, 2026-11-13, "Stoppability as
            # the tool's prediction"; first re-read for the plans the move touched, 12 s a slice and 60 changes missed in 16 moves,
            # check_plans_effects.py: a rook flipped across makes plans far from its squares stoppable)
            push = f"{inv[0]}_push:{inv[1]}_{inv[2]}"
            for g, new in changes.items():
                if current.get(g, "none") != new:
                    out.append(self.plan_effect(g, new, land, pm, pt, push, self.force_names))
            if self.wins_read:   # the win condition (cognitivechess_v2): a move after which the opponent has no reply while in check
                _, replies = plans.moves(b, them, memo)
                if not replies and b.is_in_check(them):
                    out.append(self.win_effect(b, land, pm, push, them, getattr(self, "outcome_obj", "outcome_white")))
            if self.stalemate_read and stalemates(b, them):   # the opponent's stalemate plan, made by this move (cognitivechess_v2)
                out.append(self.stalemate_effect(b, land, pm, push, them))
            if self.repetition_read:   # the opponent's repetition plan, made or allowed by this move (2026-11-21)
                rep = (self.__dict__.get("_repetition_moves") or {}).get(move.uci())
                if rep:
                    new = "made" if rep == "made" else "unstoppable"
                    out.append((f"{REPETITION}_{new}", 2, frozenset({("p0", "position")}), f"plan_repetition+0_{new}", (push,)))
            if self.ratio_read:   # the lead's ratio at a new level, where this move's exchange settles (2026-11-21)
                eff = self.ratio_effect(move, land, push)
                if eff:
                    out.append(eff)
            if getattr(self, "mates_read", False) and self.qualifies(self.board, move, b):   # a new forced mate this move would reach
                found = self.read_mate(b)
                if found and found[0] == "new":
                    out.append(self.mate_effect(b, land, pm, push, them))
            if self.persist_read:   # a move that changes a structure the mind holds an unknown on (persist.py, 2026-11-22)
                import persist
                out.extend(persist.effects(self, move, b, push))
            if self.myplans_read:   # the mind's own plans (2026-11-21): made, kept (unstoppable or stoppable by them), or let go
                out.extend(self.myplan_effects(b, move, push, memo))
            if self.covers_read:   # coverage: the sets this move would uncover or cover again
                out.extend(self.cover_effects(b, move, land, push, covers_now, stoppable_now, stops_now))
            if self.bearings_read:   # its own pieces' bearings: the move leaving one hanging, or one no longer hanging
                out.extend(self.bearing_effects(b, move, land, push, pm, pt))
            if self.block_forces_read and not (self.endgame_no_ways and self.in_endgame()):   # the blocking force on its own pieces' ways,
                #   predicted as any force (2026-11-24); not in the endgame (endgame_no_ways)
                out.extend(self.way_effects(b, move, land, push))
            if self.develop_read:   # its pieces developed or at home, predicted as any reading (2026-11-24)
                out.extend(self.develop_effects(move, land, push))
            out.extend(self.strategic_effects(b, push))   # the profile's strategic territory (strategic.py)
            if self.structures_read:   # the move's force and potential force structures (structures.py, 2026-11-22)
                import structures
                out.extend(structures.predicted(self, move, b, changes, current, push, me))
        return out

    bearings_read = True   # (the user, 2026-11-17: "the gerund changing to 'hanging' should be a loss of territory")

    territory_profile = None   # the mind's territory profile (territory_space/style/profiles.json); None: strategic.DEFAULT_PROFILE

    castling_by_move = False   # (2026-11-24: castled read from a castling made — the king from its home square to g1/c1 in one move — not
    #   from where the king stands; strategic.readings)

    def castled_on(self, board):
        """Whether the mind has castled on `board` (castling_by_move): castled already this game, or the king gone from its home square to
        g1/c1 in one move from the board as it stands (a castling move predicted). None when the switch is off (the board's own reading)."""
        if not self.castling_by_move:
            return None
        import strategic
        me, _ = seat(self)
        k_now = next((q for q in range(64) if self.board.pieces[q] == 6 and bool(self.board.colors[q]) == bool(me)), None)
        k_b = next((q for q in range(64) if board.pieces[q] == 6 and bool(board.colors[q]) == bool(me)), None)
        if self.__dict__.get("_castled_done"):
            return True
        return (k_now is not None and k_b is not None and strategic.rel(k_now, me) == 4 and strategic.rel(k_b, me) in (6, 2))

    def strategic_on(self, board):
        """The strategic readings (strategic.py) on a board, from the seat's side. -> region object -> doing"""
        import strategic
        me, them = seat(self)
        memo = self._plan_memo
        out = strategic.readings(board, me, plans.press(board, me, memo), plans.press(board, them, memo), self.territory_profile,
                                 castled_done=self.castled_on(board))
        if self.promote_read:   # (the pawns' way to promotion against a lone king: the user, 2026-11-24; strategic.promo_readings)
            out.update(strategic.promo_readings(board, me))
        if self.pawn_structure_read:   # (the pawn structure, file by file: the user, 2026-11-24; strategic.pawn_readings)
            out.update(strategic.pawn_readings(board, me))
        return out

    endgame_no_ways = False   # (the user, 2026-11-24: "But why should it care about way blocked in the endgame???": the blocking force
    #   neither read nor predicted in the endgame; the stuck want "a move that blocks a way of a piece of its own" and the commitments
    #   to it outbid the mating line there, 3.6 against 3.08)
    STOPMATE_DEPTH = 20   # (the stop-mate plan's own reading of the mind's mate, once a turn; my number: 20 found the mates 14 missed)
    stopmate_tool = False   # (2026-11-24, the user: "add plan_stopmate; but only for the endgame": the tool answers the mind's questions
    #   about their plan to stop its mate, in the endgame — tool.MindTool.ask_mate)

    def co_root_wants(self):
        """The wants always held beside the mind's own (Params.co_root_wants): the win (the user, 2026-11-24: "a win should always be a
        co-root want"), as a mating move is predicted — potential:mate+0 (win_effect)."""
        return ["potential:mate+0"]

    def note_castling(self):
        """(castling_by_move) The king's square read each slice: from its home square to g1/c1 in one step is a castling, kept for the game."""
        if not self.castling_by_move:
            return
        import strategic
        me, _ = seat(self)
        k = next((q for q in range(64) if self.board.pieces[q] == 6 and bool(self.board.colors[q]) == bool(me)), None)
        prev = self.__dict__.get("_king_prev")
        if prev is not None and k is not None and strategic.rel(prev, me) == 4 and strategic.rel(k, me) in (6, 2):
            self._castled_done = True
        self._king_prev = k

    def gain_effects(self):
        """The effects that gain a region of regions_to_gain (Params.world_gain_regions): the win, won."""
        return {f"{r}_won" for r in self.regions_to_gain()}

    STOPPERS = {1: "stop_pawn", 2: "stop_knight", 3: "stop_bishop", 4: "stop_rook", 5: "stop_queen", 6: "stop_king"}

    def stopper_factor(self, inv, e):
        """What ending a plan of theirs weighs by the piece that ends it (the user, 2026-11-24: "sliders for the type of piece that stops an
        opponent's plan. Such that you can weight pawns higher", "that should stop queen overloads"): the profile's stop_<piece> weight
        for the piece the move moves, on an effect plan_<...>_none; 1 otherwise and by default."""
        if not (e.startswith("plan_") and e.endswith("_none")):
            return 1.0
        weights = (self.territory_profile or {}).get("weights") or {}
        if not any(k.startswith("stop_") for k in weights):
            return 1.0
        mv = self.offers().get(inv[0]) if inv and inv[0] not in ("commit", "ask") else None
        if mv is None:
            return 1.0
        return float(weights.get(self.STOPPERS.get(self.board.pieces[mv.from_square], ""), 1.0))

    def is_gain_effect(self, e):
        """A predicted effect that gains a region never held (Params.world_gain_regions): the win (gain_effects), and, with win_plans_read,
        their plan to stop my win of a piece created — plan_stopwin_<square>_none."""
        return (e in self.gain_effects() or (self.win_plans_read and e.startswith("plan_stopwin_") and e.endswith("_none"))
                or (self.ratio_plans_read and e.startswith("plan_stopratio_") and e.endswith("_none"))
                or (self.mate_plans_gain and e.startswith("plan_stopmate_") and e.endswith("_none")))   # (a forced mate of mine they can't
        #   stop, new: a region gained, at the game's weight — the user, 2026-11-25, "we need to tweak the mind's endgame strategy": 39...Qe3+,
        #   mate in 4 read and predicted, felt as nothing, the mate region never held before)

    mate_plans_gain = False   # (their plan to stop my new forced mate, unable: a gain of a region never held; is_gain_effect)

    def regions_to_gain(self):
        """The regions the mind's to gain (Params.world_gain_regions): the win, in the endgame, while not won (the user, 2026-11-24: "it's
        supposed to ask how it gains the territory, not why it lost"; the tool answers how: its mating line)."""
        if (self.win_always or (self.stopmate_tool and self.in_endgame())) and self.shown.get(self.outcome_obj) != "won":
            return {self.outcome_obj}   # (win_always: the win is the mind's to gain in every position, not only the endgame — the user,
        return set()                    #  2026-11-25, "yes": 43...Qf2#, read "checkmates", felt +5.5, White's bishop making it no endgame)

    tempo_now_lost = False   # (their tempo plan, there for them to play next, is a loss when it appears: the user, 2026-11-25)
    dedupe_piece_plans = False   # (a piece's bearing and their plan to win it counted once: the bearing; 2026-11-25)
    trade_gains = False   # (a capture with SEE >= 0 counts as taking their piece, a trade; felt_gains; 2026-11-25)
    win_always = False   # (the win a region to gain everywhere, weighed at least as their plan to stop my mate: the game)

    def acts_now_here(self):
        """Where territory involved means acting without the watch (Params.territory_acts_now): the endgame only (the user, 2026-11-24)."""
        return self.in_endgame()

    def live_lost_regions(self):
        """The regions whose lost slots stay live (Params.live_lost_slots): in the endgame, every region the world shows (the user,
        2026-11-24, "why not just for the endgame?"); else none."""
        if not self.in_endgame():
            return set()
        gone = {o for o, sq in self.where.items() if sq is None}   # (a piece taken: its readings are no region to win back; first the
        return {r for r in self.shown if not any(r.startswith(o + "_") for o in gone)}   # knights lost in the opening woke as lost slots)

    mate_tool_checks = False   # (the tool's mate question asked whenever the mind can give check, not only in the endgame: 2026-11-25)

    def tool_questions(self):
        """Questions put to the mind's tool on offer without a question of the mind's standing (mate_tool_checks): whether the mind has a
        forced mate — asked about the game's outcome, whenever it can give check (the user, 2026-11-25: 40...Qg3+, mate in 4, found by the
        tool's own search in 0.9 s and never asked: no mate in view, so no question)."""
        if not self.mate_tool_checks or not self.can_check():
            return []
        return [getattr(self, "outcome_obj", "outcome_white")]

    def can_check(self):
        """Whether the mind, to move, has a move that checks their king (the tool's mate question then has something to search)."""
        me, them = seat(self)
        key = ("can_check", self.board.zobrist_hash(), me)
        memo = self._plan_memo
        if key not in memo:
            b, ms = plans.moves(plans.turned(self.board, me), me, memo)
            memo[key] = any(plans._after(b, m).is_in_check(them) for m in ms)
        return memo[key]

    def in_endgame(self, board=None):
        """The endgame (the user, 2026-11-24: "the endgame means a king PLUS any piece of value below 2"): the opponent has its king and
        no piece worth 2 or more (pawns only, rustboard.PIECE_VALUES)."""
        import strategic
        b = self.board if board is None else board
        return strategic.endgame_for(b, seat(self)[0])

    pawn_structure_read = False   # (2026-11-24, the user, "sure": the pawn structure as territory, strategic.pawn_readings)
    promote_read = False   # (2026-11-24: against a lone king, each step of a pawn's way to promotion is territory; strategic.promo_readings)

    def strategic_now(self):
        key = ("strategic", self.board.zobrist_hash(), (self.territory_profile or {}).get("name"))   # (the profile too: first keyed by
        #   position alone, and a world built before its profile was set kept the default profile's regions)
        memo = self._plan_memo
        if key not in memo:
            memo[key] = self.strategic_on(self.board)
        return memo[key]

    def strategic_effects(self, b, push):
        """What a move would do to the strategic territory, as the world will show it a slice after (2): `<region>_<doing>`, relative
        `<kind>+0_<doing>`, the force the piece moved (p0) on the region."""
        import strategic
        now = {o: self.shown.get(o, d) for o, d in self.strategic_now().items()}
        out = []
        for o, d in self.strategic_on(b).items():
            if now.get(o) != d:
                kind = o.split("_", 1)[0]
                out.append((f"{o}_{d}", 2, frozenset({("p0", f"{kind}+region")}), f"{kind}+0_{d}", (push,)))
        return out

    def region_weight(self, r):
        """What a region weighs where the register sums what a push loses or brings back (Params.region_weights; the user, 2026-11-17,
        "include what it can reach"): a piece's bearing weighs 1 and what the piece can reach, the squares its force reaches from where
        it stands on an open board (rook moves for a rook, a knight's jumps; a pawn's captures and its step), so what it could do once
        the lines open counts, not only what it holds up now; a strategic region, its profile's weight (strategic.weight: the center
        only once the profile's foundations are held); every other region 1."""
        import strategic
        if r.startswith("outcome_") and r in self.regions_to_gain():   # (the win, the mind's to gain: the profile's mate weight)
            w_ = strategic.weight(r, self.territory_profile, set())
            if self.win_always:   # (and never less than the game itself, everything of theirs, as their plan to stop my mate weighs: giving
                me_ = bool(seat(self)[0])   # mate is never felt as less than threatening it; 2026-11-25, Qh2 +31.5 against Qf2# +5.5)
                w_ = max(w_, sum(self.piece_weight(self.board.pieces[q], not me_, q) for q in range(64)
                                 if self.board.pieces[q] and bool(self.board.colors[q]) != me_))
            return w_
        if r.startswith(strategic.PREFIXES):
            key = ("foundations", self.board.zobrist_hash())
            memo = self._plan_memo
            if key not in memo:
                me, them = seat(self)
                memo[key] = strategic.foundations_held(self.board, me, plans.press(self.board, me, memo),
                                                       plans.press(self.board, them, memo), self.strategic_now())
            return strategic.weight(r, self.territory_profile, memo[key])
        if self.danger_read and r in (STALEMATE, REPETITION):   # a draw ends the game: everything held in it goes, as with the king
            me_ = bool(seat(self)[0])                            # (2026-11-21: 40. Bg4 stalemated a bare king with 20 v 0 on the board,
            return sum(self.piece_weight(self.board.pieces[q], me_, q) for q in range(64)   # its own prediction "stalemates them",
                       if self.board.pieces[q] and bool(self.board.colors[q]) == me_)       # the plan weighing 1)
        if self.danger_read and r.startswith("plan_stop"):   # their plan to stop mine weighs what mine would win: a queen for my
            import chess as _c                              # promotion; the least of what my fork can't fail to win; for my mate,
            kind_, sqn = r[len("plan_stop"):].rsplit("_", 1)   # the game: everything of theirs (as their mate of mine weighs mine)
            sq_ = _c.parse_square(sqn)
            me_ = bool(seat(self)[0])
            if kind_ == "promote":
                return self.piece_weight(5, me_, sq_)
            if kind_ == "ratio":   # (ratio_plans_read: the least piece the forced trade takes off)
                return (self.__dict__.get("_ratio_weights") or {}).get(r, 1)
            if kind_ == "win":   # (win_plans_read: the least of the pieces it wins)
                return (self.__dict__.get("_win_weights") or {}).get(r, 1)
            if kind_ == "fork":
                tg = (self.__dict__.get("_fork_targets") or {}).get(r) or []
                ws = sorted((self.piece_weight(self.board.pieces[q], not me_, q) for _, q in tg
                             if self.board.pieces[q] and self.board.pieces[q] != 6), reverse=True)
                return ws[-1] if ws else 1
            if kind_ == "mate":
                return sum(self.piece_weight(self.board.pieces[q], not me_, q) for q in range(64)
                           if self.board.pieces[q] and bool(self.board.colors[q]) != me_)
            return 1
        if self.danger_read and r.startswith("plan_promote_"):   # their new piece: weighed as a queen of theirs on that square
            import chess as _c
            sq_ = _c.parse_square(r.rsplit("_", 1)[1])
            q_ = self.piece_weight(5, not bool(seat(self)[0]), sq_)
            if self.promote_per_pawn:   # one pawn promotes once: its queen shared among the promotion plans it makes (2026-11-25, the user:
                return q_ / self.promote_share(sq_)   # "yes, fix it": the g6 pawn read as two queens, on g8 and h8, +44 for hxg6 over Bh6)
            return q_
        if r.startswith("plan_tempo_"):   # their plan to gain a tempo on my piece: a free move for them, one piece's development
            import strategic                  # (the profile's "tempo" slider, development's per-piece weight by default; the user,
            w_ = (self.territory_profile or {}).get("weights", {})   # 2026-11-25, "free developing moves as territory", "Why not create a tempo slider???")
            return w_["tempo"] if "tempo" in w_ else strategic.weight("dev_b1", self.territory_profile, set())
        if r.startswith("plan_square_"):   # their plan to win a square: the profile's "their square plans" slider (the user, 2026-11-25:
            return (self.territory_profile or {}).get("weights", {}).get("square_plans", 1.0)   # "boost a slider for preventing" them)
        if r.startswith("plan_line_"):   # their forcing line weighs the least an answer loses: its value, and for a shelter pawn the
            import chess as _c                                          # king-zone squares its loss exposes at the king zone's weight
            import strategic                                            # (plans.line_loss; the user, 2026-11-25)
            val, exposed = self._plan_memo.get(("line_loss", _c.parse_square(r.rsplit("_", 1)[1])), (1, 0))
            return val + exposed * strategic.weight("kingzone_n", self.territory_profile, set())
        if r.startswith("plan_fork_"):   # their fork weighs the least of what it would win (what it can't fail to take), as it would
            import chess as _c             # stand: over their moves onto the square, the fork that wins most (2026-11-22)
            sq_ = _c.parse_square(r.rsplit("_", 1)[1])
            me_, them_ = seat(self)
            memo_ = self._plan_memo
            best = 1
            try:
                b_, ms_ = plans.moves(self.board, them_, memo_)
                boards = [plans._after(b_, m_) for m_ in ms_ if m_.final_square == sq_] or [self.board]
            except Exception:
                boards = [self.board]
            for ab in boards:
                ft = plans.fork_targets(ab, sq_, them_, me_, memo_)
                if ft:
                    best = max(best, min(self.piece_weight(ab.pieces[t], me_, t) for t in ft[0]))
            return best
        if self.lived_weight_read and r in (self.__dict__.get("_plans_made") or {}):   # (their plan on a square where they took a piece of
            return self._plans_made[r]                                                    #  mine: what the piece weighed)
        if self.threats_as_plans and r in (self.__dict__.get("_plan_price") or {}):   # (threats_as_plans: a priced plan weighs its price)
            return self._plan_price[r]
        if self.danger_read and r.startswith(("plan_piece_", "plan_pin_", "plan_discover_", "plan_via_")):   # their plan to win (or pin) a piece weighs the piece: what rests on
            import chess as _c                                   # a pawn blocking the long diagonal is the rook behind it (2026-11-21:
            sq_ = _c.parse_square(r.rsplit("_", 1)[1])           # 10...Bxc3+ forked king and the a1 rook, the plan to win a1 weighing 1,
            me_ = bool(seat(self)[0])                            # the rook 15)
            if self.board.pieces[sq_] and bool(self.board.colors[sq_]) == me_ and self.board.pieces[sq_] != 6:
                return self.piece_weight(self.board.pieces[sq_], me_, sq_)
            if r.startswith("plan_via_") and self.via_now and not self.board.pieces[sq_]:   # a chain on a square empty now: what would stand
                memo_ = self._plan_memo                                                    # there — the most a piece of mine that can move
                b_, ms_ = plans.moves(plans.turned(self.board, me_), me_, memo_)            # there weighs (2026-11-22: 38. Qg2 into ...Nxe3+,
                ws_ = [self.piece_weight(b_.pieces[m_.from_square], me_, sq_) for m_ in ms_   # the chain on g2 weighed 1, the queen 24, and
                       if m_.final_square == sq_ and b_.pieces[m_.from_square] not in (1, 6)]   # Qg2 felt no worse than Qe2)
                if ws_:
                    return max(ws_)
            return 1
        if not r.endswith("_bearing"):
            return 1
        piece = r[:-len("_bearing")]
        sq = self.where.get(piece)
        if sq is None:
            if self.lived_weight_read:   # (a piece taken: lost at what it weighed while it stood — 2026-11-23, the knight taken on a5
                return (self.__dict__.get("_held_weight") or {}).get(r, 1)   # felt at 1, a piece gone reaching nothing, and 9...b5 lived as fine)
            return 1
        if self.danger_read and self.board.pieces[sq] == 6:   # the king holds up everything: what rests on it goes with it (the user,
            me_ = bool(self.board.colors[sq])                  # 2026-11-17, "a piece's loss is the loss of every region it alone
            return sum(self.piece_weight(self.board.pieces[q], me_, q) for q in range(64)   # holds up"): all its own pieces' weights
                       if self.board.pieces[q] and bool(self.board.colors[q]) == me_)
        memo = self.__dict__.setdefault("_reach_memo", {})
        kind = self.board.pieces[sq]
        colour = bool(self.board.colors[sq])
        key = (kind, colour, sq)
        if key not in memo:
            import chess
            open_board = chess.BaseBoard.empty()
            open_board.set_piece_at(sq, chess.Piece(kind, colour))
            n = len(open_board.attacks(sq))
            if kind == chess.PAWN:
                n += 1   # (its step forward, besides its captures)
            memo[key] = n
        return 1 + memo[key]

    def piece_weight(self, kind, colour, sq):
        """A piece's weight where it stands: 1 and its open-board reach (region_weight's reading, by kind and square)."""
        memo = self.__dict__.setdefault("_reach_memo", {})
        key = (kind, bool(colour), sq)
        if key not in memo:
            import chess
            ob = chess.BaseBoard.empty()
            ob.set_piece_at(sq, chess.Piece(kind, bool(colour)))
            memo[key] = len(ob.attacks(sq)) + (1 if kind == chess.PAWN else 0)
        return 1 + memo[key]

    TRADE_DEPTH = 3   # captures read in an exchange: theirs, the one it enables for me, theirs again (my reading, for the user to change)

    def _captures(self, board, side):
        """The captures `side` can make on the board (turned to it). -> [(move, captured weight, board after)]"""
        b, moves = plans.moves(board, side, self._plan_memo)
        out = []
        for m in moves:
            t = m.final_square if hasattr(m, "final_square") else m.to_square
            if b.pieces[t] and b.colors[t] != side:
                out.append((m, self.piece_weight(b.pieces[t], b.colors[t], t), plans._after(b, m)))
        return out

    def _best_line(self, board, side, depth):
        """What `side` gains by its best capture line from here, each side free to stop (0)."""
        if depth <= 0:
            return 0
        key = ("line", board.zobrist_hash(), side, depth)
        memo = self._plan_memo
        if key not in memo:
            best = 0
            for m, w, after in self._captures(board, side):
                best = max(best, w - self._best_line(after, not side, depth - 1))
            memo[key] = best
        return memo[key]

    def _chain_answer(self, board, me):
        """(exchange_chains) My best forcing answer on `board` (me to move): over my checks and captures, the most a piece of theirs that I can
        take after every reply weighs (plans.enabled, as their forks are read), plus what the capture itself took. 0 if none."""
        memo = self._plan_memo
        key = ("chainans", board.zobrist_hash(), me, self.chain_sound_answer)
        if key in memo:
            return memo[key]
        them = not me
        b_, ms = plans.moves(board, me, memo)
        best = 0
        for m in ms:
            took = b_.pieces[m.final_square] and bool(b_.colors[m.final_square]) == them
            c = plans._after(b_, m)
            if not c.is_in_check(them) and not took:
                continue
            got = self.piece_weight(b_.pieces[m.final_square], b_.colors[m.final_square], m.final_square) if took else 0
            ts = plans.enabled(c, me, them, memo, None if c.is_in_check(them) else m.final_square)
            if ts:
                cost = 0
                if self.chain_sound_answer and plans._lost_on(c, m.final_square, them, memo):   # (the forcing piece itself simply theirs to
                    cost = self.piece_weight(c.pieces[m.final_square], c.colors[m.final_square], m.final_square)   # take where it lands:
                    #   its weight given back — chain_sound_answer; the user, 2026-11-25: at 16..., after Bh5 Bxa7, ...Rd1+ "won" the f3
                    #   knight after every answer, the rook lost to Kxd1 or Bxd1 uncounted, and a7 read pressed, not hanging)
                best = max(best, got - cost + max(self.piece_weight(c.pieces[t], c.colors[t], t) for t in ts))
        memo[key] = best
        return best

    trading_my_move = False   # (2026-11-25: "trading" only with me to move; after my move, them to move, a piece they can take is hanging)
    trading_read = False   # (a piece of mine read hanging that is attacked by an equal piece it can itself take, evenly: "trading")

    def trades_back(self, board, sq, me):
        """Whether my piece on sq, attacked, can take an attacker of theirs worth at least as much, the exchange even or better (SEE)."""
        import chess as _c
        import assume as _as
        b = _c.Board(plans.turned(board, me).to_fen())
        val = lambda t: {1: 1, 2: 3, 3: 3, 4: 5, 5: 9}.get(t, 0)
        mine = b.piece_at(sq)
        if mine is None:
            return False
        if any(val(b.piece_at(q).piece_type) < val(mine.piece_type) for q in b.attackers(not me, sq)):
            return False   # (a cheaper piece of theirs can take it: hanging, not a trade — 2026-11-25, 14...Rd3 read trading, Bxd3 to come)
        for m in b.legal_moves:
            if m.from_square == sq and b.is_capture(m):
                taken = b.piece_at(m.to_square)
                if taken is not None and val(taken.piece_type) >= val(mine.piece_type) and sq in b.attacks(m.to_square)                         and _as.see(b, m) >= 0:
                    return True
        return False

    forkable_net = False   # (2026-11-25: an answer to the forking check that takes a piece worth as much as mine keeps it: a trade)
    forkable_read = False   # (a piece of mine one of their checks would leave hanging: "forkable", a lost state; the user, 2026-11-25)

    def effective_bearing(self, board, sq, me):
        """The bearing as an exchange (_bearing_core, below), and with forkable_read: a piece read free or pressed that one of their checks
        — attacking it as it gives check — would leave hanging (the same exchange reading, after the check) is "forkable" (the user,
        2026-11-25, "what about a new gerund that we can use for the forcing line?": 25...Rxh4 left the rook held once, by the queen,
        where Qe4+ or Qxh6+ makes it hang; Rd4, defended by a pawn, isn't). -> (doing, whether an enabled reply decided it)"""
        out = self._bearing_core(board, sq, me)
        if self.trading_read and out[0] == "hanging" and board.pieces[sq] not in (0, 6) and self.trades_back(board, sq, me)                 and not (self.trading_my_move and board.turn != me):   # (with them to move they take first and nothing comes back: hanging —
            #   trading_my_move; the user, 2026-11-25: at 18..., Bb5 read trading, Bxb5+ to come, nine worlds played it, -5.6)
            return ("trading", out[1])   # (attacked by a piece of theirs worth as much, which it can take back in an even exchange: a trade
            #                              on offer, not a loss — the gerund "trading"; the user, 2026-11-25, "why not add a gerund?")
        if not self.forkable_read or out[0] not in ("free", "pressed") or board.pieces[sq] in (0, 1, 6):
            return out
        key = ("forkable", board.zobrist_hash(), sq, me, self.forkable_net)
        memo = self._plan_memo
        if key not in memo:
            them = not me
            tb = plans.turned(board, them)
            b_, theirs = plans.moves(tb, them, memo)
            found = False
            for m in theirs:
                if m.final_square == sq:
                    continue
                c = plans._after(b_, m)
                if not c.is_in_check(me) or m.final_square not in plans.press(c, them, memo).get(sq, ()):
                    continue   # (a check that attacks the piece: the forking check)
                b2, answers = plans.moves(c, me, memo)   # (every answer to the check: taking the checker, blocking, stepping away, or
                lost = bool(answers)                     #  moving the piece itself; forkable only if it is lost whatever I answer —
                mine_w = self.piece_weight(board.pieces[sq], board.colors[sq], sq)
                for r in answers:                        #  2026-11-25, Qe8+ read the d8 queen forkable, the checker taken by Nxe8)
                    if self.forkable_net and b2.pieces[r.final_square] and bool(b2.colors[r.final_square]) == them                             and self.piece_weight(b2.pieces[r.final_square], b2.colors[r.final_square], r.final_square) >= mine_w:
                        lost = False   # (an answer taking a piece of theirs worth as much as mine: whatever follows is a trade, not a loss —
                        break          #  forkable_net; the user, 2026-11-25: 23...Ke7, Rxd7+ Rxd7 read the d8 rook lost, the rook it took uncounted)
                    at = r.final_square if r.from_square == sq else sq
                    if self._bearing_core(plans._after(b2, r), at, me)[0] != "hanging":
                        lost = False
                        break
                if lost:
                    found = True
                    break
            memo[key] = found
        return ("forkable", out[1]) if memo[key] else out

    def _bearing_core(self, board, sq, me):
        """A piece of mine's bearing as an exchange (the user, 2026-11-19: "it still needs to understand the concept of a 'fair trade' ...
        a 'capture' of the queen potentially 'enables' a fair trade capture of the other queen; where in that sense, it wouldn't be
        hanging"): free if no piece of theirs presses it; else their best capture of it, followed by the best capture that capture
        enables for me (anywhere on the board), and theirs after, each side free to stop, weighed by reach (piece_weight): hanging when
        they come out ahead, pressed when they don't (a fair trade, or worse for them). -> (doing, whether an enabled reply decided it)"""
        them = not me
        key = ("trade", board.zobrist_hash(), sq, me, self.traded_read, plans.PIN_READ, self.exchange_chains, self.ahead_is_hanging,
               self.chain_sound_answer)
        memo = self._plan_memo
        if key in memo:
            return memo[key]
        if not board.is_attacked_by(sq, them):
            memo[key] = (("pinned" if sq in plans.pinned(board, them, me) else "xrayed" if sq in plans.xrayed(board, them, me) else "free")
                         if plans.PIN_READ else "free", False)   # (pinned: a force through it to more behind; xrayed: a discovered attack aimed at it; a force
            return memo[key]   # through it to more behind, held in place; contested, as traded: the user, 2026-11-21, "build it")
        mine = self.piece_weight(board.pieces[sq], board.colors[sq], sq)
        best, enabled = None, False
        for m, w, after in self._captures(board, them):
            t = m.final_square if hasattr(m, "final_square") else m.to_square
            if t != sq:
                continue
            reply = self._best_line(after, me, self.TRADE_DEPTH - 1)
            if self.exchange_chains:   # (and its own forcing answers: a check or capture of mine after which a piece of theirs is mine to take
                reply = max(reply, self._chain_answer(after, me))   # whatever they reply — plans.enabled, as their forks are read; the user,
                #                                                     2026-11-24, "why not?": 12...Nxd4, d5 read hanging to Nxd5, which ...Nc2+ forks)
            g = mine - reply
            if best is None or g > best:
                best, enabled = g, reply > 0
        if best is None or best <= 0:
            memo[key] = (("pinned" if sq in plans.pinned(board, them, me) else "xrayed" if sq in plans.xrayed(board, them, me) else "pressed")
                         if plans.PIN_READ else "pressed", enabled)
        elif enabled and self.traded_read and not self.ahead_is_hanging:   # they come out ahead but must give something back: traded (the
        #   user, 2026-11-21, "sure"; with ahead_is_hanging, coming out ahead is hanging, whatever is given back: the user, 2026-11-24,
        #   "it should be considered hanging" — 12...Ne3?? lost the knight for a pawn, read traded, and nothing built for hanging saw it)
            memo[key] = ("traded", enabled)   # to a gerund of its own: first "hanging" was all or nothing, and taking away a defended
        else:                                 # piece's last defender — traded to free for them — read as no change: 7. Qb3 left f2 to
            memo[key] = ("hanging", enabled)  # Nxf2+ forking h1; held, as a fair trade is (2026-11-19), so traded to hanging is a loss)
        return memo[key]

    def resting_on(self, b, sq):
        """What rests on the piece standing on `sq` (b: the board after a move, them to move): the opponent's plans (one-move gains)
        that stand only without it, read by taking it off the board and reading their gains again (the plans it alone prevents; the
        register's liens, read off the board). Its own square excluded (that is the piece's own loss). -> set of gains, memoized."""
        me, them = seat(self)
        memo = self._plan_memo
        key = ("resting", b.zobrist_hash(), sq)
        if key not in memo:
            without = b.copy()
            without.set_piece_at(sq, 0, False)
            plans.rehash(without)
            had = set(plans.one_move(b, them, me, memo))
            memo[key] = {g for g in plans.one_move(without, them, me, memo) if g not in had and g[1] != sq}
        return memo[key]

    def effects_after(self, inv):
        """What a push would do to the regions that are territory here (the opponent's plans, coverage, its own pieces' bearings), as
        the forces predict it (push_predictions; read by SovAgent.anti_update with Params.defense_still: the register presses for
        everything it holds, so a predicted loss of territory is felt at once; the user, 2026-11-17: "loss of territory is always
        felt"). Waiting (None) changes nothing on the board. -> set of effects (`<region>_<doing>`), memoized by position."""
        if inv is not None and inv[0] == "commit" and len(inv) > 2 and inv[2] == "tree":   # (the tool's mating line: the win it commits to)
            return set(self.gain_effects())
        me_, them_ = seat(self)
        if inv is None:   # waiting: every piece of its own hanging now stays hanging, and what rests on it is still to be lost (the
            # play app: 7... Bc6 attacked the queen on b7; waiting, and every move leaving it there, read as costing nothing, and the
            # queen's escape, giving them a few square plans, read worse than leaving it: a hanging piece only counted when a move
            # made it hang)
            out = set()
            if self.bearings_read and self.board.turn == me_:
                b_them = plans.turned(self.board, them_)
                for o, sq in self.where.items():
                    if sq is not None and self.board.colors[sq] == me_ and self.shown.get(f"{o}_bearing") == "hanging":
                        out.update(f"{plan_obj(*g)}_stoppable" for g in self.resting_on(b_them, sq))
            off_ = self.territory_off or ()   # (a family pushed down stays out here too: trace_climb_gap.py, plan_square_c5 came back through
            return {e for e in out if family_of(e) not in off_} if off_ else out   # waiting's baseline and what rests on a hanging piece)
        key = (self.board.zobrist_hash(), len(self.__dict__.get("_cover_sets", {})),   # (and the bearings as shown: a reading
               tuple(sorted((o, s) for o, s in self.shown.items() if o.endswith("_bearing") or o.startswith("struct_"))),
               tuple(sorted((self.advice_territory or {}).items())), tuple(sorted(self.territory_off or ())))   # (and the advice, the families
        #   pushed down and the struct regions shown: DRIFT rule 10)   # reaches the mind a slice after the
        #   board changes, and the memo kept by position alone held answers read before: a rook just attacked read free, its
        #   rescues no gain, waiting no loss; check_rook_rescue.py)
        memo = self.__dict__.get("_effects_after")
        if memo is None or memo[0] != key:
            by = {}
            if self.threats_as_plans:   # (the priced plans are this position's: read afresh with its predictions)
                self._plan_price = {}
                self._tap_emitted = {}
            offers = None
            import strategic
            adv = (self.advice_territory or {}) if self.structures_read else {}
            off = self.territory_off or ()
            import structures as _st
            for effect, n, forces, rel, chain in self.push_predictions():
                if off and family_of(effect) in off:   # (a family pushed down: never at stake, its effects not felt)
                    continue
                if effect.startswith("struct_"):   # the advice's regions felt (a prevent region lost, a split gain's part regained),
                    ro = _st.region_of(effect)     # matched by its exact region (first by prefix: struct_inviting_ took inviting_by_capture)
                    f_ = adv.get(ro[0]) if ro else None
                    if f_ == "prevent" and ro[1] is None or f_ in ("prevent_split", "gain_split") and ro[1] is not None:
                        by.setdefault(chain[0], set()).add(effect)
                    continue
                if effect.startswith(("plan_", COVER) + strategic.PREFIXES) or "_bearing_" in effect or \
                        (effect in self.gain_effects()):   # (and the win, where it is the mind's to gain: felt as gained)
                    by.setdefault(chain[0], set()).add(effect)
                if effect.endswith("_bearing_hanging") or (self.forkable_read and effect.endswith("_bearing_forkable")):   # a piece left hanging
                    # (or forkable: a lost state too, their check takes it; 2026-11-25, 28...Rxf4 credited with plans its rook ended on f4,
                    #  29. Ng6+ and Nxf4 to come): what rests on it goes with it (the user, 2026-11-17,
                    if offers is None:                       # "yes, exactly": a piece's loss is the loss of every region it alone holds
                        offers = self.offers()               # up, so a queen weighs what it does on the board, not a value table)
                    move = offers.get(chain[0].split("_push")[0])
                    if move is not None:
                        piece = effect.rsplit("_bearing_", 1)[0]
                        me_, _ = seat(self)
                        b = plans._after(plans.turned(self.board, me_), move)
                        at = move.final_square if self.ids_at(move.from_square) == piece else self.where.get(piece)
                        if at is not None:
                            self._resting(by.setdefault(chain[0], set()), self.resting_on(b, at))
            if self.threats_as_plans:   # one threat read once: a priced plan on a square replaces every other plan on it in that prediction
                for c_, mine_ in (self.__dict__.get("_tap_emitted") or {}).items():
                    if c_ not in by:
                        continue
                    sqs_ = {e.split("_")[2] for e in mine_}
                    by[c_] = {e for e in by[c_] if e in mine_ or not (e.startswith(("plan_piece_", "plan_via_", "plan_pin_", "plan_discover_"))
                                                                       and e.split("_")[2] in sqs_)}
            if self.trade_follow_read:   # a trade the move offers them, read after the answer the mind would choose (trade_follow)
                if offers is None:
                    offers = self.offers()
                for label, move in offers.items():
                    c_ = f"{label}_push:{self.ids_at(move.from_square)}_present"
                    extra_ = self.trade_follow(move)
                    if extra_:
                        by.setdefault(c_, set()).update(extra_)
            if self.bearings_read:   # and a piece that stays hanging after the move: what rests on it is still to be lost (as waiting)
                if offers is None:
                    offers = self.offers()
                me_, them_ = seat(self)
                hanging_now = [(o, sq) for o, sq in self.where.items() if sq is not None and self.board.colors[sq] == me_
                               and self.shown.get(f"{o}_bearing") == "hanging"]
                if hanging_now:
                    for label, move in offers.items():
                        b = plans._after(plans.turned(self.board, me_), move)
                        pt = plans.press(b, them_, self._plan_memo)
                        c_ = f"{label}_push:{self.ids_at(move.from_square)}_present"
                        for o, sq in hanging_now:
                            at = move.final_square if sq == move.from_square else sq
                            if b.pieces[at] == 0 or b.colors[at] != me_:
                                continue
                            if self.effective_bearing(b, at, me_)[0] == "hanging":   # still hanging after this move (as an exchange)
                                self._resting(by.setdefault(c_, set()), self.resting_on(b, at))
            if self.dedupe_piece_plans:   # (a piece's bearing and their plan to win that piece are one piece: its bearing stands for
                for cc, es in by.items():   #  it, the plan's effect dropped — the user, 2026-11-25: 14...Qa4 felt +56 for one queen,
                    ids_with_bearing = {e.rsplit("_bearing_", 1)[0] for e in es if "_bearing_" in e}   # "free 28" and "no plan ... e4 28")
                    drop = set()
                    for e in es:
                        if e.startswith("plan_piece_"):
                            sqn = e[len("plan_piece_"):].rsplit("_", 1)[0]
                            o_ = next((o for o, sq_ in self.where.items() if sq_ is not None and square_name(sq_) == sqn), None)
                            if o_ is not None and o_ in ids_with_bearing:
                                drop.add(e)
                    es -= drop
            memo = self._effects_after = (key, by)
        c = f"{inv[0]}_push:{inv[1]}_{inv[2]}"
        if c not in memo[1]:   # a commitment (commit_push:<potential>_<push>): what the push it commits to would do (first nothing,
            import re          # so a commitment to a move leaving a knight hanging carried no felt loss: trace_defense.py)
            m = re.search(r"(\d+ [^_]+_push:.*)$", c)
            c = m.group(1) if m else c
        off_ = self.territory_off or ()   # (every path filtered: the resting plans of a hanging piece are added after the predictions' filter)
        return {e for e in memo[1].get(c, ()) if family_of(e) not in off_} if off_ else set(memo[1].get(c, ()))

    resting_one_state = False   # (2026-11-21, the user: "FIX IT"; an arm's "world.resting_one_state")
    traded_read = False   # (2026-11-21, the user: "sure" to a "traded" bearing; an arm's "world.traded_read")
    traded_now_lost = False   # (2026-11-23: a bearing its move leaves traded is a predicted loss, not contested; is_contested_state)
    danger_depth = DANGER_DEPTH   # (the king's danger's search depth; 2026-11-23: 8 missed 24...Re7's mate in 4 and 27...Kf8's in 5, 10 sees both)
    endangered_now_lost = False   # (2026-11-23: the king its move leaves endangered is a predicted loss, not contested)
    check_shield_read = False   # (2026-11-23: a check rescues nothing beyond one move; bearing_effects, push_predictions)
    chain_sound_read = False   # (2026-11-23: its chain's follow-up capture counts only if it doesn't lose the capturing piece)
    capture_follow_read = False   # (2026-11-23: plans a move ends count only if still ended after their capture of a piece it leaves hanging)
    lived_weight_read = False   # (2026-11-23: a piece taken is lived at its weight while it stood, and their plan that took it isn't a regain)
    force_names = False   # (2026-11-23: predictions and lessons named by the forces involved, not by distances; force_tag)
    capture_follow_traded = False   # (2026-11-24: capture_follow_read for a piece left traded too)
    capture_follow_every = False   # (2026-11-24: the follow-through over every capture of the piece, not the first listed)
    ahead_is_hanging = False   # (2026-11-24: a piece they win coming out ahead reads hanging, not traded; effective_bearing)
    chain_sound_answer = False   # (2026-11-25: a forcing answer that loses its own piece where it lands gives that piece back)
    exchange_chains = False   # (2026-11-24: the exchange reading counts its own forcing answers, plans.enabled; effective_bearing)
    block_forces_read = False   # (2026-11-24: the blocking force, each piece's ways open or blocked by a piece; read_blocks)
    develop_read = False   # (2026-11-24: each piece developed or at home, read and predicted; read_develop, develop_effects)
    held_level_read = False   # (2026-11-23: a contested region going to a state give() levels held is no loss; is_held_state)
    danger_read = False   # (the user, 2026-11-21: "why not have a king danger gerund? powered by mate finding"; "world.danger_read")
    structures_read = False   # seven gerunds of a move's force and potential force structure, found in strong Leela's moves (the user,
    #                           2026-11-22, "yes, build it"; structures.py): struct_<name> regions of the seat's last move, predicted for
    #                           each move on offer. Off by default; "world.structures_read"
    def own_mate_after(self, b, me):
        """Their forced mate on board b (them to move, after my move), by the mind's own search: plans.mate_first within MATE_SEARCH_MOVES."""
        memo = self._plan_memo
        key = ("own_mate_after", b.zobrist_hash(), me)
        if key not in memo:
            memo[key] = plans.mate_first(b, not me, self.MATE_SEARCH_MOVES, memo) is not None
        return memo[key]

    def own_mated_in_check(self, board, me):
        """In check with me to move: whether every answer leaves their forced mate (the mind's own search); no answer at all is mate."""
        memo = self._plan_memo
        key = ("own_mated_in_check", board.zobrist_hash(), me)
        if key not in memo:
            b_, answers = plans.moves(board, me, memo)
            memo[key] = all(self.own_mate_after(plans._after(b_, r), me) for r in answers)
        return memo[key]

    def threat_price(self, b, at, me, depth=1):
        """threats_as_plans: the opponent's best plan to win my piece on `at` (b: the board after my move, them to move), read by every
        answer of mine. -> ("stoppable", 0.0) if some answer to every such threat costs nothing; else ("unstoppable", price): the
        threat they'd choose, at the cheapest answer's price, never more than the piece's netted stake."""
        memo = self._plan_memo
        key = ("threat_price", b.zobrist_hash(), at, me, depth)
        if key in memo:
            return memo[key]
        them = not me
        lost = ("hanging", "traded")
        stake = self.piece_weight(b.pieces[at], b.colors[at], at)
        everything = sum(self.piece_weight(b.pieces[q], me, q) for q in range(64) if b.pieces[q] and bool(b.colors[q]) == me)
        pressed0 = set(plans.press(b, them, memo).get(at, ()))
        bb, theirs = plans.moves(b, them, memo)
        worst = 0.0
        for m in theirs:
            if m.final_square == at:
                continue   # (taking it at once: the hanging reading's)
            c = plans._after(bb, m)   # (me to move)
            if not c.pieces[at] or bool(c.colors[at]) != me:
                continue
            c_them = plans.turned(c, them)
            newly = set(plans.press(c_them, them, memo).get(at, ())) - pressed0
            if not newly and not c.is_in_check(me):
                continue   # (not a threat to it: nothing new on it, no check)
            if self.effective_bearing(c_them, at, me)[0] not in lost and not c.is_in_check(me):
                continue   # (attacked but not lost where it stands)
            cb, mine = plans.moves(c, me, memo)
            cheapest = None
            firsts = []   # (each answer's piece cost first: the cheap part; the rest only where it could still be the cheapest)
            for r in mine:
                d = plans._after(cb, r)   # (them to move)
                sq2 = r.final_square if r.from_square == at else at
                pc = 0.0
                if not d.pieces[sq2] or bool(d.colors[sq2]) != me or self.effective_bearing(d, sq2, me)[0] in lost:
                    pc = self.net_stake(d, sq2, me, stake)
                firsts.append((pc, r, d))
            firsts.sort(key=lambda x: x[0])
            for pc, r, d in firsts:
                if cheapest is not None and pc >= cheapest:
                    break   # (no answer left can be cheaper)
                cost = pc
                if r.from_square != at:   # (what rested on the answering piece where it stood: each threat to a piece of mine priced as
                    for g in self.resting_on(c_them, r.from_square):   # this one is, one level deep; the rest at its weight)
                        if depth > 0 and g[0] in ("piece", "pin", "discover", "via", "fork") and d.pieces[g[1]] and bool(d.colors[g[1]]) == me:
                            cost += self.threat_price(d, g[1], me, depth - 1)[1]
                        else:
                            cost += self.region_weight(plan_obj(*g))
                        if cheapest is not None and min(cost, stake) >= cheapest:
                            break
                if (cheapest is None or min(cost, stake) < cheapest) and self.own_mate_after(d, me):
                    cost = max(cost, everything)
                cost = min(cost, stake) if cost < everything else cost
                if cheapest is None or cost < cheapest:
                    cheapest = cost
                if cheapest == 0.0:
                    break
            if cheapest is None:   # (no answer: mated, or the piece simply lost)
                cheapest = stake
            worst = max(worst, cheapest)
        out = ("stoppable", 0.0) if worst <= 0.0 else ("costly", worst)   # (stoppable at a price: costly, a loss of its price — never
        memo[key] = out                                                    #  unstoppable, which is lost)
        return out

    def threat_targets(self, b, me):
        """threats_as_plans: the squares of the mind's pieces their one-move gains are on (b: them to move) — to win, pin, discover,
        chain onto or fork them: the plan reading's own threats."""
        memo = self._plan_memo
        key = ("threat_targets", b.zobrist_hash(), me)
        if key not in memo:
            them = not me
            gains = plans.one_move(b, them, me, memo)
            out_ = {g[1] for g in gains if g[0] in ("piece", "pin", "discover", "via") and b.pieces[g[1]] and bool(b.colors[g[1]]) == me}
            forks = {g[1] for g in gains if g[0] == "fork"}
            if forks:   # (a fork is keyed by where the forking piece lands: its targets, the mind's pieces it attacks from there)
                import chess as _c
                cb_ = _c.Board(b.to_fen())
                for mv_ in list(cb_.legal_moves):
                    if mv_.to_square in forks:
                        c2_ = cb_.copy(stack=False)
                        c2_.push(mv_)
                        out_ |= {t for t in c2_.attacks(mv_.to_square) if c2_.piece_at(t) and c2_.piece_at(t).color == bool(me)
                                 and c2_.piece_at(t).piece_type != _c.KING}
            memo[key] = out_
        return memo[key]

    def net_stake(self, d, sq, me, stake):
        """The piece on sq's stake less what wins it, where the capturer is lost after (d: them to move): their cheapest capture of it,
        and the capturer then hanging to me, or trapped where it lands (the traded precedent: they win it but give something back)."""
        them = not me
        if not d.pieces[sq] or bool(d.colors[sq]) != me:
            return stake
        db, theirs = plans.moves(d, them, self._plan_memo)
        caps = [x for x in theirs if x.final_square == sq]
        if not caps:
            return stake
        cap = min(caps, key=lambda x: self.piece_weight(d.pieces[x.from_square], d.colors[x.from_square], x.from_square))
        w_cap = self.piece_weight(d.pieces[cap.from_square], d.colors[cap.from_square], sq)
        e = plans._after(db, cap)   # (me to move)
        e_them = plans.turned(e, them)
        cap_lost = self.effective_bearing(plans.turned(e, me), sq, them)[0] in ("hanging", "traded") or \
            (self.trapped_static and self.trapped_by_forces(plans.turned(e, me), sq, them))
        return max(0.0, stake - w_cap) if cap_lost else stake

    threats_as_plans = False   # (a threat to a piece of the mind's read as the opponent's plan to win it, priced by every answer: threat_price)

    check_answerable = False   # (the mind's king in check read on the real position: mated if they force mate, else "checked", contested)
    forced_mate_lost = False   # (their forced mate after the mind's own move reads mated, at any distance)
    stake_once = False   # (one region read twice merged: their plan to win, pin, discover or chain onto a piece of mine, and that piece's own
    #                       bearing lost in the same prediction — the plan dropped, the piece's region kept; unify_stake. 11...Nb4 lost "plan
    #                       via a8" 15 and "the rook from a8 forkable" 15 for one threat to one rook; 24 of 418 moves read so)

    def unify_stake(self, es):
        """stake_once: the effects with each threat to a piece of mine read once — a plan region on the square of a piece whose own bearing
        is lost in the same effects is dropped. -> the effects (unchanged when stake_once is off)."""
        if not self.stake_once:
            return es
        lost_ = {e.split("_bearing_", 1)[0] for e in es if "_bearing_" in e
                 and e.split("_bearing_", 1)[1] in ("hanging", "forkable", "trapped", "endangered")}
        if not lost_:
            return es
        import chess as _c
        out = set()
        for e in es:
            parts = e.split("_")
            if e.startswith("plan_") and len(parts) >= 3 and parts[1] in ("piece", "pin", "discover", "via"):
                try:
                    sq_ = _c.parse_square(parts[2])
                except ValueError:
                    sq_ = None
                if sq_ is not None and next((o for o, s_ in self.where.items() if s_ == sq_), None) in lost_:   # (an empty square: none)
                    continue
            out.add(e)
        return out

    trade_follow_read = False   # (a move that leaves a piece of mine attacked and guarded, so they can trade on it: read after the answer the
    #                              mind would choose — recapture, losing what rested on the recapturing piece where it stood, or decline,
    #                              losing the piece — the lesser added to the move's prediction; 11...Bc5: Bxc5, and Nxc5 takes the a6 knight
    #                              off c7 — via a8, the c7 pawn — while declining gives up the bishop; neither was in Bc5's prediction)

    def trade_follow(self, move):
        """trade_follow_read: the effects of the trade the move offers them, after the cheaper answer. -> set of effects."""
        import chess as _c
        memo = self._plan_memo
        key = ("trade_follow", self.board.zobrist_hash(), str(move))
        if key in memo:
            return memo[key]
        out = set()
        me_, them_ = seat(self)
        me_c = bool(me_)
        b0 = _c.Board(self.board.to_fen())
        mv = _c.Move.from_uci(move.uci()) if hasattr(move, "uci") else _c.Move.from_uci(str(move))
        if mv not in b0.legal_moves:
            memo[key] = out
            return out
        b1 = b0.copy(stack=False)
        b1.push(mv)   # them to move
        rb1 = plans._after(plans.turned(self.board, me_), move)
        before = set(plans.one_move(rb1, them_, me_, memo))
        best = None
        wt = lambda bd, q: self.piece_weight(bd.piece_at(q).piece_type, bd.piece_at(q).color, q)   # (the mind's currency: what a
        #   piece reaches where it stands, region_weight's reading — no table of piece values)
        for sq in [q for q in _c.SQUARES if b1.piece_at(q) and b1.piece_at(q).color == me_c and b1.piece_at(q).piece_type != _c.KING]:
            attackers = list(b1.attackers(not me_c, sq))
            guards = [r for r in b1.attackers(me_c, sq)]
            if not attackers or not guards:   # (not a trade: unattacked, or hanging — the hanging reading has it)
                continue
            a_sq = min(attackers, key=lambda a: wt(b1, a))   # (their capture: the one that costs them least, in the same currency)
            if wt(b1, a_sq) < wt(b1, sq):
                continue   # (what takes it weighs less than it: their gain, the hanging reading's, not a trade)
            b2 = b1.copy(stack=False)
            b2.push(_c.Move(a_sq, sq))
            r_sq = min(guards, key=lambda r: wt(b2, r) if b2.piece_at(r) else 1e9)   # (the recapture that costs the mind least)
            if b2.piece_at(r_sq) is None or b2.piece_at(r_sq).color != me_c:
                continue
            b3 = b2.copy(stack=False)
            b3.push(_c.Move(r_sq, sq))   # them to move, the recapturing piece off its square
            try:
                rb3 = type(self.board).from_fen(b3.fen()) if hasattr(type(self.board), "from_fen") else None
            except Exception:
                rb3 = None
            if rb3 is None:
                continue
            new = [g for g in plans.one_move(rb3, them_, me_, memo) if g not in before and g[1] != sq]
            cost_recapture = sum(self.region_weight(plan_obj(*g)) for g in new)
            piece = next((o for o, s_ in self.where.items() if s_ == (sq if sq != mv.to_square else mv.from_square)), None)
            if sq == mv.to_square:
                piece = self.ids_at(mv.from_square)
            cost_decline = self.region_weight(f"{piece}_bearing") if piece else wt(b1, sq)
            cand = (min(cost_recapture, cost_decline), cost_recapture < cost_decline, new, piece)
            if best is None or cand[0] > best[0]:
                best = cand
        if best is not None and best[0] > 0:
            if best[1]:   # recapturing is cheaper: what rested on the recapturing piece is theirs to win
                self._resting(out, set(best[2]))
            elif best[3]:   # declining is cheaper: the piece is given up
                out.add(f"{best[3]}_bearing_hanging")
        memo[key] = out
        return out

    territory_off = None   # families of the existing territory pushed down (the user, 2026-11-22: "but it can push down the existing
    #                        territory, right? strategically"): a set of family names (family_of: center, kingzone, dev, castling,
    #                        plan_<kind>, cover); give() holds their regions, never at stake, and effects_after drops their predicted
    #                        effects. None: every family as before
    advice_territory = None   # Leela's advice as territory (the user, 2026-11-22: "it should apply the advice directly as territory in the
    #                           territory register"): {structure name: "gain" | "prevent"}, read by give() with structures_read. Prevent:
    #                           struct_<name> held at none, lost when a move of the mind's makes it (as a plan region); gain: its prediction
    #                           owned from the start and each one made held for good (as the ratio's levels). None: no advice

    def play(self, move):
        """The move, and with structures_read, the structures a move of the seat's made (structures.made), read from the boards
        before and after and the plans of theirs on its pieces before and after. Dreams and imaginings are left unread."""
        if not self.structures_read or self.__dict__.get("dreaming") or self.__dict__.get("imagining"):
            return super().play(move)
        import structures
        me, _ = seat(self)
        if bool(self.board.colors[move.from_square]) != bool(me):
            return super().play(move)
        before, owns = self.board.copy(), structures.owns_squares(self)
        plans_before = structures.piece_plans(self.read_plans())
        out = super().play(move)
        self._struct_counts = structures.made_counts(before, self.board, move, me, self._plan_memo, owns, plans_before,
                                                     structures.piece_plans(self.read_plans()))
        self._struct_last = {n: c > 0 for n, c in self._struct_counts.items()}
        log = self.__dict__.setdefault("struct_made_log", [])   # (each structure made, for the gain advice's for-good regions)
        log.extend((len(getattr(self, "games", ())), n) for n, v in self._struct_last.items() if v)
        return out

    def endangered(self, board, me):
        """The king's danger (danger_read): whether they have a forced mate on this board, them to move (mate_oracle, DANGER_DEPTH).
        Against Leela every game ended in mate, 9 of 12 with a move on offer that stopped mate in one, which the mind read only as their
        plan to win its king's square, weighing 1 (2026-11-21)."""
        import chess
        import mate_oracle
        fen = board.to_fen()
        if board.turn == me:   # (my turn: their threat as if I passed)
            parts = fen.split()
            parts[1] = "b" if me else "w"
            parts[3] = "-"
            fen = " ".join(parts)
        return mate_oracle.forced_mate(fen, chess.WHITE if not me else chess.BLACK, depth=self.danger_depth) is not None

    def mate_in(self, board, me):
        """Their forced mate on this board, them to move: in how many moves (mate_oracle, DANGER_DEPTH), or None."""
        import chess
        import mate_oracle
        return mate_oracle.forced_mate(board.to_fen(), chess.WHITE if not me else chess.BLACK, depth=self.danger_depth)

    def _resting(self, effects, gains):
        """What rests on a piece that will be lost is still to be lost: each such plan `_stoppable`. With resting_one_state, that state
        replaces any other the move's own prediction gave the plan (first both stood: 14. Qxe5+, the queen hanging on e5, was predicted
        to end 16 plans — "_none", read as regains — that rest on the queen and go with it, "_stoppable"; the move felt -2 against
        Qh3's -1 rescue, and the queen was lost; trace_option_dump.py, seed 1 game 3)."""
        objs = [plan_obj(*g) for g in gains]
        if self.resting_one_state:
            for o in objs:
                effects.difference_update({x for x in effects if x.startswith(o + "_")})
        effects.update(f"{o}_stoppable" for o in objs)

    def _taken_next(self):
        """The bearings their capture follows through (capture_follow_read): hanging; with capture_follow_traded, traded too (they take next
        and come out ahead; 2026-11-24, 12...Ne3?? read traded, its gains that fxe3 undoes counted)."""
        return ("hanging", "traded") if self.capture_follow_traded else ("hanging",)

    def capture_boards(self, b, me, them):
        """(capture_follow_every) The boards after each capture they have of the piece capture_followed follows."""
        cf_ = self.capture_followed(b, me, them)
        if cf_ is None:
            return []
        rb_, ms2 = plans.moves(b, them, self._plan_memo)
        return [plans._after(rb_, m2) for m2 in ms2 if m2.final_square == cf_[1]]

    def capture_followed(self, b, me, them):
        """(capture_follow_read) After a move of mine (board b, them to move) that leaves a piece of mine hanging: the board after their
        taking it — the most valuable such piece — or None. Memoized per board."""
        memo = self._plan_memo
        key = ("capfollow", b.zobrist_hash(), me)
        if key not in memo:
            out = None
            if not b.is_in_check(them):
                rb_, ms2 = plans.moves(b, them, memo)
                hang = [m2 for m2 in ms2 if b.pieces[m2.final_square] and bool(b.colors[m2.final_square]) == me
                        and self.effective_bearing(b, m2.final_square, me)[0] in self._taken_next()]
                if hang:
                    m2 = max(hang, key=lambda x: plans.weigh(b, x.final_square))
                    out = (plans._after(rb_, m2), m2.final_square)
            memo[key] = out
        return memo[key]

    def way_effects(self, b, move, land, push):
        """The blocking force predicted, as any force is (the user, 2026-11-24, "the predictions must use them just like any force"): after
        the move (board b), each way of its own pieces that the move closes (blocked, and by what) or opens. Forces: p0 when the piece moved
        is the blocked one or the blocker, mine for another of its own, theirs for one of theirs. Relative: way[forces]_blocked / _open
        (force_names), else way+<distance from where the piece lands>_..."""
        from rustboard import square_file, square_rank
        me, _ = seat(self)
        mine_ = "white_" if me else "black_"
        mover = self.ids_at(move.from_square)
        at = {sq: o for o, sq in self.where.items() if sq is not None and sq not in (move.from_square, land)}
        at[land] = mover
        after = self.read_blocks(b, at)
        now = {k: v for k, v in self.shown.items() if "_way_" in k}
        sq_of = {o: sq for sq, o in at.items()}
        out = []
        for k, new in after.items():
            if not k.startswith(mine_) or now.get(k) == new or k not in now and new == "open":
                continue
            o = k.split("_way_")[0]
            forces = set()
            if o == mover:
                forces.add(("p0", "way"))
            src = new if new.startswith("blocked_by_") else (now.get(k) or "")
            blocker = src[len("blocked_by_"):] if src.startswith("blocked_by_") else None
            if blocker == mover:
                forces.add(("p0", "way"))
            elif blocker and blocker.startswith(mine_):
                forces.add(("mine", "way"))
            elif blocker:
                forces.add(("theirs", "way"))
            doing = "blocked" if new.startswith("blocked_by_") else "open"
            at_sq = sq_of.get(o, land)
            d = max(abs(square_file(at_sq) - square_file(land)), abs(square_rank(at_sq) - square_rank(land)))
            rel = f"way{force_tag(forces)}_{doing}" if self.force_names else f"way+{d}_{doing}"
            out.append((f"{k}_{new}", 2, frozenset(forces), rel, (push,)))
        return out

    ratio_plans_read = False   # (2026-11-25, the user: a forcing move whose trade raises the lead's ratio, whatever they answer, as
    #   their plan to stop it — plan_stopratio_<square>, held at none; "it can be an opponent plan to stop"; 43...Rc3+ Kx Rxf3)
    win_plans_read = False   # (2026-11-24, the user: "'creating a trapped piece', or 'creating a forced move that results in 1 or more
    #   pieces hanging' is considered territory", "DO IT": a move after which every answer of theirs still leaves me a piece of theirs to
    #   win — a trapped piece, a fork, a forcing move — is their plan to stop my win, plan_stopwin_<square>, held at none; creating it a
    #   felt gain, weighed as the least of the pieces it wins; forced_win)

    def forced_ratio(self, b, memo):
        """(ratio_plans_read) After my move (b: them to move), whether every answer of theirs leaves me a capture whose exchange comes out
        even or better (SEE >= 0) and settles the lead's ratio at a new highest level this game (ratio_level, ratio_best): a trade when ahead
        they can't avoid. -> the least weight among the pieces such a capture takes (over their answers), or None. Only after a check or a
        capture of mine (a forcing move: the user, 2026-11-25, 43...Rc3+ forcing Rxf3, read as nothing; "it can be an opponent plan to stop")."""
        import chess as _c
        from analyze_vs_random import see
        from rustboard import PIECE_VALUES
        me, them = seat(self)
        key = ("forced_ratio", b.zobrist_hash(), me, self.ratio_best())
        if key in memo:
            return memo[key]
        out = None
        cb0 = _c.Board(b.to_fen())
        if cb0.is_check():
            floor = max(self.ratio_best(), ratio_level(side_material(self.board, me), side_material(self.board, them)))
            least = None
            for r in list(cb0.legal_moves):
                cb0.push(r)
                best = None
                for m in list(cb0.legal_moves):
                    if not cb0.is_capture(m) or cb0.piece_at(m.to_square) is None:
                        continue
                    g = see(cb0, m)
                    if g < 0:
                        continue
                    v = PIECE_VALUES[cb0.piece_at(m.to_square).piece_type]
                    mine_m = sum(PIECE_VALUES[p.piece_type] for p in cb0.piece_map().values() if p.color == bool(me)) - (v - g)
                    theirs_m = sum(PIECE_VALUES[p.piece_type] for p in cb0.piece_map().values() if p.color == bool(them)) - v
                    if ratio_level(mine_m, theirs_m) > floor:
                        w_ = self.piece_weight(cb0.piece_at(m.to_square).piece_type, bool(them), m.to_square)
                        best = w_ if best is None else max(best, w_)
                cb0.pop()
                if best is None:
                    least = None
                    break
                least = best if least is None else min(least, best)
            out = least
        memo[key] = out
        return out

    def forced_win(self, b, move, memo):
        """(win_plans_read) After my move (b: them to move), whether every answer of theirs still leaves me one of their pieces (not the king,
        not a pawn) lost — read as their bearing is, hanging or traded. Only for a move that newly attacks a piece of theirs. -> the least
        weight among the pieces it wins (over their answers), or None."""
        me, them = seat(self)
        key = ("forced_win", b.zobrist_hash(), me)
        if key in memo:
            return memo[key]
        lost = ("hanging", "traded")
        theirs = [q for q in range(64) if b.pieces[q] in (2, 3, 4, 5) and bool(b.colors[q]) == bool(them)]
        before = plans.turned(self.board, me)
        pm_b, pm_a = plans.press(before, me, memo), plans.press(b, me, memo)
        newly = [q for q in theirs if set(pm_a.get(q, ())) - set(pm_b.get(q, ()))] or (theirs if b.is_in_check(them) else [])
        out = None
        if newly:
            bb, replies = plans.moves(b, them, memo)
            least = None
            for r in replies:
                c = plans._after(bb, r)   # (me to move)
                won = [q for q in range(64) if c.pieces[q] in (2, 3, 4, 5) and bool(c.colors[q]) == bool(them)
                       and self.effective_bearing(c, q, them)[0] in lost]
                took = (self.piece_weight(bb.pieces[r.final_square], bool(me), r.final_square)   # (what their answer itself takes of mine:
                        if bb.pieces[r.final_square] and bool(bb.colors[r.final_square]) == bool(me) else 0)   # the win is net of it;
                net = max((self.piece_weight(c.pieces[q], bool(them), q) for q in won), default=0) - took   # first 21...Qd2+, the
                if net <= 0:                                                                             # queen taken by their
                    least = None                                                                         # answer and a piece of
                    break                                                                                # theirs still hanging,
                least = net if least is None else min(least, net)                                        # read as a win)
            out = least
        memo[key] = out
        return out

    trapped_static = False   # (2026-11-26: trapped read off the force structure, no search: the trap search's memory, 10+ GB a mind)
    trapped_any = False   # (2026-11-26: trapped read for every piece of mine, and in the position now; a rescue from it)
    trap_check_delays = False   # (2026-11-26: a check saves a trapped piece only if it is safe or savable after each answer)
    trap_save_net = False   # (2026-11-26: a trap's "saving" answer that loses the answering piece doesn't save)
    trapped_read = False   # (2026-11-24, the user, "you mean a new gerund?", "DO IT": a piece its move leaves where a reply of theirs
    #   traps it — attacked, and no answer of mine saves it — reads trapped, a loss as hanging is; 5...Qc6 into 6. Bb5, the queen with no
    #   square, read as nothing: plans are named by square, and a trapped piece's every escape is another one)

    def trapped_by_forces(self, b, at, me):
        """(trapped_static) Trapped, read off the force structure, no search (the user, 2026-11-26: "but is it supposed to be doing search at
        all?"): one move of theirs attacks my piece on `at` so that it is lost where it stands (undefended, or attacked by a cheaper piece),
        and none of its own moves reaches a square where it isn't (each attacked by them, and undefended there or attacked by a cheaper
        piece). b: them to move. Piece values 1/3/3/5/9 (my choice for this reading). Nothing cached but the answer."""
        import chess as _c
        key = ("trapped_static", b.zobrist_hash(), at, me)
        memo = self._plan_memo
        if key in memo:
            return memo[key]
        val = {1: 1, 2: 3, 3: 3, 4: 5, 5: 9, 6: 0}
        board = _c.Board(b.to_fen())
        me_c = bool(me)
        p_ = board.piece_at(at)
        if p_ is None or p_.color != me_c or p_.piece_type in (_c.PAWN, _c.KING):
            memo[key] = False
            return False
        v_ = val[p_.piece_type]

        def lost_at(bd, sq, v):
            att = bd.attackers(not me_c, sq)
            if not att:
                return False
            if not bd.attackers(me_c, sq):
                return True
            return min(val[bd.piece_at(q).piece_type] for q in att) < v
        found = False
        for m in list(board.legal_moves):   # (their move: one ply)
            if board.is_capture(m):
                continue
            bd = board.copy(stack=False)
            bd.push(m)
            if bd.piece_at(at) is None or not lost_at(bd, at, v_):
                continue
            bd.turn = me_c   # (my answer: the piece's own moves only)
            safe = False
            for e in list(bd.legal_moves):
                if e.from_square != at:
                    continue
                if bd.is_capture(e) and val[bd.piece_at(e.to_square).piece_type] >= v_:
                    safe = True   # (taking something worth as much: no loss)
                    break
                b2 = bd.copy(stack=False)
                b2.push(e)
                if not lost_at(b2, e.to_square, v_):
                    safe = True
                    break
            if not safe:
                found = True
                break
        memo[key] = found
        return found

    def trappable(self, b, at, me):
        """(trapped_read) Whether their reply can trap my piece on `at` (b: the board after my move, them to move): some move of theirs that
        newly attacks it, after which it is lost (hanging or traded, read as if I passed) and no move of mine — the piece's own escape,
        a capture of the attacker, a guard — leaves it unlost. Memoized by position."""
        if self.trapped_static:
            return self.trapped_by_forces(b, at, me)
        memo = self._plan_memo
        key = ("trappable", b.zobrist_hash(), at, me, self.trap_save_net, self.trap_check_delays)
        if key in memo:
            return memo[key]
        them = not me
        lost = ("hanging", "traded")
        pressed0 = set(plans.press(b, them, memo).get(at, ()))
        bb, replies = plans.moves(b, them, memo)
        found = False
        for r in replies:
            c = plans._after(bb, r)   # (me to move)
            if not c.pieces[at] or bool(c.colors[at]) != me:
                continue   # (taken at once: the hanging reading's)
            c_them = plans.turned(c, them)
            if set(plans.press(c_them, them, memo).get(at, ())) <= pressed0:
                continue   # (no new attack on it)
            if self.effective_bearing(c_them, at, me)[0] not in lost:
                continue
            cb, mine = plans.moves(c, me, memo)
            saved = False
            for m2 in mine:
                d = plans._after(cb, m2)   # (them to move)
                sq2 = m2.final_square if m2.from_square == at else at
                if not d.pieces[sq2] or bool(d.colors[sq2]) != me:
                    continue
                if self.trap_save_net and m2.from_square != at and d.pieces[m2.final_square]                         and self.effective_bearing(d, m2.final_square, me)[0] in lost:
                    continue   # (an answer that gives the answering piece away saves nothing — trap_save_net; the user, 2026-11-26:
                    #            g3 3...d5 4. f3, read as saved by 4...Bg4, the bishop lost to fxg4)
                if self.effective_bearing(d, sq2, me)[0] not in lost:
                    if self.trap_check_delays and d.is_in_check(them) and not self._saved_after_check(d, sq2, me, lost):
                        continue   # (a check only delays: after their answer the piece must still be safe or savable — trap_check_delays;
                        #            the user, 2026-11-26: g3 3...c5 read as escaping the trap by 4. f3 Qa5+, the knight lost after c3)
                    saved = True
                    break
            if not saved:
                found = True
                break
        memo[key] = found
        return found

    def _saved_after_check(self, d, sq, me, lost):
        """(trap_check_delays) After my check (d: them to move, in check), whether every answer of theirs leaves my piece on sq safe (as if I
        passed) or savable by a move of mine that is not itself a check."""
        them = not me
        bd, answers = plans.moves(d, them, self._plan_memo)
        for r in answers:
            e = plans._after(bd, r)   # (me to move)
            if not e.pieces[sq] or bool(e.colors[sq]) != me:
                return False
            if self.effective_bearing(plans.turned(e, them), sq, me)[0] not in lost:
                continue
            be, mine = plans.moves(e, me, self._plan_memo)
            ok = False
            for m3 in mine:
                f = plans._after(be, m3)
                if f.is_in_check(them):
                    continue
                sq3 = m3.final_square if m3.from_square == sq else sq
                if f.pieces[sq3] and bool(f.colors[sq3]) == me and self.effective_bearing(f, sq3, me)[0] not in lost                         and not (m3.from_square != sq and f.pieces[m3.final_square] and self.effective_bearing(f, m3.final_square, me)[0] in lost):
                    ok = True
                    break
            if not ok:
                return False
        return True

    def bearing_effects(self, b, move, land, push, pm, pt):
        """Its own pieces' bearings after a move (them to move: b), as the world reads a bearing (WarpWorld.read_forces): hanging when
        their pieces press the square and none of its own guard it, pressed when guarded, free when unpressed. A change into or out of
        hanging is a potential effect: `<piece>_bearing_<doing>`, as the world will show it a slice after (2), relative
        `bearing+<distance from where the piece lands>_<doing>`. Forces: theirs pressing the square, p0 if the piece moved guards it
        (or is it), mine if others do."""
        from rustboard import square_file, square_rank
        me, them = seat(self)
        out = []
        for o, sq in self.where.items():
            if sq is None or self.board.colors[sq] != me:
                continue
            now = self.shown.get(f"{o}_bearing")
            at = land if sq == move.from_square else sq
            if b.pieces[at] == 0 or b.colors[at] != me:
                continue   # (a piece that isn't there after the move: castling's rook is read where it stood)
            attacked = at in pt
            new, enabled = self.effective_bearing(b, at, me)   # (an exchange: their capture, what it enables for me; a fair trade
            if self.danger_read and b.pieces[at] == 6:   # (the king: their forced mate after this move; in one, mated: lost, else
                n_ = self.mate_in(b, me)                    #  endangered, contested: mate in 1 and in 4 read alike before,
                if n_ is not None:                          #  and 28. Qa5 allowed mate in 1 where Bd3 held 4; 2026-11-21)
                    new = "mated" if (n_ <= 1 or (self.forced_mate_lost and self.own_mate_after(b, me))) else "endangered"
                    #   (forced_mate_lost: their forced mate after my own move, found by the mind's own search, is a plan I can't stop:
                    #   lost at any distance it sees; one only the oracle finds stays endangered — told, not worked out)
                elif self.check_shield_read and now == "endangered" and b.is_in_check(them):   # (a check that only delays their
                    bb_, replies_ = plans.moves(b, them, self._plan_memo)                         #  mate: still endangered after an
                    if any(self.endangered(plans._after(bb_, r_), me) for r_ in replies_):        #  answer of theirs; 2026-11-23,
                        new = "endangered"                                                        #  27...Qh1+ Kxh1 read the king free, +104)
            if (self.traded_now_lost and at == land and new in ("traded", "hanging") and self.board.pieces[land]
                    and bool(self.board.colors[land]) != me
                    and plans.weigh(self.board, land) >= plans.weigh(self.board, move.from_square)):
                new = "trading" if self.trading_read else "pressed"   # (trading: the user, 2026-11-25, "it doesn't hang; CHANGE IT TO TRADING")
                #   (it took as much as it is: a fair trade, as via_now reads 3. exd5 Qxd5; 2026-11-23, 11...Qxg5 Nxg5,
                #                    the queen "traded" felt -22 with the queen it took not counted, and 11...f6 played)
            if self.trapped_read and (at == land or (self.trapped_any and b.pieces[at] not in (1, 6))) and new in ("free", "pressed")                     and self.trappable(b, at, me):   # (trapped_any: every piece of mine, not only the one moved — g3 3...d5 left the e4 knight to f3)
                new = "trapped"   # (the piece it moves, walked into a trap: their reply attacks it and nothing saves it; trapped_read)
            worse = self.traded_read and WORSE.get(new, 0) > WORSE.get(now, 0)   # isn't hanging)
            out_of_danger = (now == "endangered" and new not in ("endangered", "mated")) or (now in ("traded", "pinned", "xrayed") and new in ("free", "pressed"))                 or (self.trapped_any and now == "trapped" and new in ("free", "pressed"))   # (freed from a trap: a rescue, trapped_any)   # (the king
            #   saved from their forced mate, a piece from a losing trade: a rescue, as from hanging)
            if self.capture_follow_read and WORSE.get(new, 0) < WORSE.get(now, 0):   # (a piece of mine eased by a move that leaves
                cf_ = self.capture_followed(b, me, not me)                            #  another hanging: eased only if still so after
                boards_ = self.capture_boards(b, me, not me) if (cf_ is not None and self.capture_follow_every) else (
                    [cf_[0]] if cf_ is not None else [])                               #  (every capture: capture_follow_every)
                if cf_ is not None and at != cf_[1] and any(   #  their taking it; 2026-11-23, 9...b5 "freed" c7, +4, Qxa5 hitting it again)
                        not c2_.pieces[at] or WORSE.get(self.effective_bearing(c2_, at, me)[0], 0) >= WORSE.get(now, 0) for c2_ in boards_):
                    continue
            if (self.check_shield_read and WORSE.get(new, 0) < WORSE.get(now, 0) and at != land and land not in pm.get(at, ())
                    and b.is_in_check(them) and not (self.board.pieces[land] and bool(self.board.colors[land]) != me)):   # (not a capture:
                #   an x-ray or pin through which they can't move while in check is back after their answer, as a press is; 27...Qg2+ read
                #   the x-rayed king free, +104)
                continue   # (a check shields for one move only: a piece they still attack, not guarded by the moved piece, isn't
                #            rescued by their having to answer check; 2026-11-23, 24...Qh1+ Kxh1 read as saving four pieces, +31)
            if self.threats_as_plans and b.pieces[at] != 6 and (new in ("forkable", "trapped") or at in self.threat_targets(b, me)):
                st_, price_ = self.threat_price(b, at, me)   # (threats_as_plans: a threat to the piece is the opponent's plan to win it,
                if new in ("forkable", "trapped"):           #  priced by every answer; its bearing the exchange's — found from their
                    new = self._bearing_core(b, at, me)[0]   #  gains on it, not only where a bearing said forkable or trapped)
                    if new not in ("hanging", "traded"):
                        worse = self.traded_read and WORSE.get(new, 0) > WORSE.get(now, 0)
                reg_ = f"plan_piece_{square_name(at)}"
                if st_ == "costly":
                    self.__dict__.setdefault("_plan_price", {})[reg_] = price_
                out.append((f"{reg_}_{st_}", 2, frozenset({("theirs", "plan+piece:square")}), f"plan_piece+0_{st_}", (push,)))
                self.__dict__.setdefault("_tap_emitted", {}).setdefault(push, set()).add(f"{reg_}_{st_}")
            if (now == "hanging") == (new == "hanging") and not worse and not out_of_danger:   # (with traded: every change for the worse, into traded too;
                continue                                                   #  first only hanging-ness, and a piece moved into a losing
                #  trade, traded, read as no change: lived_t lost 60 on such moves against 14, trace 2026-11-21)
            node = "bearing+piece:square"
            forces = set()
            if attacked:
                forces.add(("theirs", node))
            if enabled:   # their capture enables a capture of mine: the trade's relation, in the prediction's structure
                forces.add(("enabled", node))
            if at == land or land in pm.get(at, ()):
                forces.add(("p0", node))
            if set(pm.get(at, ())) - {land}:
                forces.add(("mine", node))
            d = max(abs(square_file(at) - square_file(land)), abs(square_rank(at) - square_rank(land)))
            rel_ = f"bearing{force_tag(forces)}_{new}" if self.force_names else f"bearing+{d}_{new}"   # (force_names: by the forces, not
            out.append((f"{o}_bearing_{new}", 2, frozenset(forces), rel_, (push,)))                    #  the distance)
        return out

    def lived_rel(self, effect, inv):
        """A lived loss's kind, relative to the mind's last move (Params.lived_loss_lessons; the user, 2026-11-21: "they're thrown away
        before they can become lessons"), named as a prediction of the same effect is (bearing_effects, plan_effect, cover_effects):
        bearing+<distance from where the move landed>_<doing>, plan_<kind>+<distance or x>_<doing>, cover+<members>_<doing>. None where
        the world has no relative name (strategic regions: their names are the same wherever they are)."""
        import re
        from rustboard import square_file, square_rank, square_side
        m = re.search(r"\b([a-h][1-8])([a-h][1-8])", str(inv[0]))
        if not m:
            return None
        land = SQUARES[[square_name(s) for s in SQUARES].index(m.group(2))] if m.group(2) in {square_name(s) for s in SQUARES} else None
        if land is None:
            return None
        dist = lambda sq: max(abs(square_file(sq) - square_file(land)), abs(square_rank(sq) - square_rank(land)))
        if self.lived_relative:   # (strategic regions and structures named as their predictions are — strategic_effects' <kind>+0_<doing>,
            #   structures.predicted's struct+<0 or part>_<state>; 2026-11-28: first None, and a strategic prediction that held, center+0_mine,
            #   could never be lived)
            for o in sorted(self.strategic_now(), key=len, reverse=True):
                if effect.startswith(o + "_"):
                    return f"{o.split('_', 1)[0]}+0_{effect[len(o) + 1:]}"
            if effect.startswith("struct_"):
                import structures as _st
                r_ = _st.region_of(effect)
                if r_ is not None:
                    return f"struct+{r_[1] or 0}_{r_[2]}"
        if "_developed_" in effect:   # (a piece developed or back home: named as its prediction is)
            return f"develop[p0]_{effect.rsplit('_', 1)[1]}" if self.force_names else f"develop+0_{effect.rsplit('_', 1)[1]}"
        if "_way_" in effect:   # (a way of its own piece, blocked or opened: named as its prediction is, by the forces — the blocker)
            o_, rest = effect.split("_way_", 1)
            doing = "blocked" if "_blocked_by_" in rest else "open"
            blocker = rest.split("_blocked_by_", 1)[1] if doing == "blocked" else None
            mover = self.ids_at(land) if self.board.pieces[land] else None
            forces = set()
            if o_ == mover:
                forces.add(("p0", "x"))
            mine_w = "white_" if seat(self)[0] else "black_"
            if blocker:
                forces.add(("p0", "x") if blocker == mover else ("mine", "x") if blocker.startswith(mine_w) else ("theirs", "x"))
            return f"way{force_tag(forces)}_{doing}" if self.force_names else f"way+x_{doing}"
        if self.force_names and ("_bearing_" in effect or effect.startswith("plan_")):   # (by the forces on the region's square now,
            me_, them_ = seat(self)                                                      #  as a prediction names them)
            memo_ = self._plan_memo
            pm_, pt_ = plans.press(self.board, me_, memo_), plans.press(self.board, them_, memo_)
            if "_bearing_" in effect:
                piece, doing = effect.split("_bearing_", 1)
                at = self.where.get(piece)
                if at is None:   # (taken: the forces on it before their move took it — 2026-11-23, 16...Bd5 lost to Qxd5 was read on
                    at = (self.__dict__.get("_last_sq") or {}).get(piece)   # the board after, the queen on the square, "no force on it")
                    bt = self.__dict__.get("_board_their_turn")
                    if bt is not None:
                        pm_, pt_ = plans.press(bt, me_, memo_), plans.press(bt, them_, memo_)
                kind_ = "bearing"
            else:
                g = re.match(r"plan_([a-z_]+?)_([a-h][1-8])_(.+)$", effect)
                if not g:
                    return None
                at = [s_ for s_ in SQUARES if square_name(s_) == g.group(2)][0]
                kind_, doing = f"plan_{g.group(1)}", g.group(3)
            forces = set()
            if at is not None:
                if pt_.get(at):
                    forces.add(("theirs", "x"))
                if (kind_ == "bearing" and at == land) or land in pm_.get(at, ()):
                    forces.add(("p0", "x"))
                if set(pm_.get(at, ())) - {land}:
                    forces.add(("mine", "x"))
            return f"{kind_}{force_tag(forces)}_{doing}"
        if "_bearing_" in effect:
            piece, doing = effect.split("_bearing_", 1)
            at = self.where.get(piece)
            return f"bearing+{dist(at)}_{doing}" if at is not None else f"bearing+x_{doing}"
        g = re.match(r"plan_([a-z_]+?)_([a-h][1-8])_(.+)$", effect)
        if g:
            sq = [s for s in SQUARES if square_name(s) == g.group(2)][0]
            d = dist(sq) if square_side(sq) == square_side(land) else "x"
            return f"plan_{g.group(1)}+{d}_{g.group(3)}"
        if effect.startswith(COVER):
            body, doing = effect.rsplit("_", 1)
            return f"cover+{body.count('_and_') + 1}_{doing}"
        return None

    @staticmethod
    def mate_effect(b, land, pm, push, them=BLACK):
        """A move reaching a forced-mate position for White not reached before (Stockfish; cognitivechess_v2, the user, 2026-11-17: a
        mate-in-X situation is territory, never given back, every distinct one): the world shows forced_mate: new in the mind's next
        slice (the plan effects' timing, 2). Force structure as the win effect's: p0 and/or mine pressing their_king. -> (effect, 2,
        forces, "forced_mate+0_new", (push,))."""
        king = b._king_sq[them]
        src = set(pm.get(king, ()))
        forces = set()
        if land in src:
            forces.add(("p0", "their_king"))
        if src - {land}:
            forces.add(("mine", "their_king"))
        return ("forced_mate_new", 2, frozenset(forces), "forced_mate+0_new", (push,))

    stalemate_read = True   # (cognitivechess_v2, the user, 2026-11-17: "stalemate is an opponent plan")
    lived_advice = False   # (the structure advice learned from lived outcomes, split when conflated: lived_advice.py, 2026-11-23)
    persist_read = False   # (what it takes for granted: persisting structures, their ledger, unknowns that pull; persist.py, 2026-11-22)
    via_now = False   # (after its move, their chain that wins a piece is made next: unstoppable in its predictions; 2026-11-22)
    takeback_read = False   # (their pieces the mind can take with no take backs: capturable(), plans.no_takebacks, 2026-11-22)
    pend_fresh = False   # (news pending from the move before, made stale by the next, brought up to date: duel.act, 2026-11-22)
    lived_relative = __import__('os').environ.get('LIVED_RELATIVE', '1') == '1'   # (what followed a push filed lived in its prediction's relative form too: SovAgent.watch, 2026-11-28)
    promote_per_pawn = False   # (a pawn's promotion plans share one queen: promote_share; the user, 2026-11-25)

    def promote_share(self, sq):
        """How many of their promotion plans standing now the pawn nearest this promotion square makes (its own squares within its
        reach: as many moves to the last rank as files across, at most two moves, as plans reads promotions): the queen it would win
        is shared among them. At least 1."""
        import chess as _c
        key = ("promote_share", self.board.zobrist_hash(), sq)
        memo = self._plan_memo
        if key in memo:
            return memo[key]
        me, them = seat(self)
        live = {_c.parse_square(o.rsplit("_", 1)[1]) for o, d in self.read_plans().items()
                if o.startswith("plan_promote_") and d in ("stoppable", "unstoppable", "made")}
        last = 7 if them == WHITE else 0
        def reach(p, t):
            n = abs(last - _c.square_rank(p))
            return _c.square_rank(t) == last and n <= 2 and abs(_c.square_file(t) - _c.square_file(p)) <= n
        pawns = [q for q in range(64) if self.board.pieces[q] == 1 and bool(self.board.colors[q]) == them and reach(q, sq)]
        if not pawns:
            memo[key] = 1
            return 1
        p = min(pawns, key=lambda q: (abs(last - _c.square_rank(q)), abs(_c.square_file(q) - _c.square_file(sq)), q))
        memo[key] = max(1, sum(1 for t in live if reach(p, t)))
        return memo[key]

    chain_enables_read = False   # (a chain credits the forcing move only with plans its follow-up couldn't end without it: the user,
    #   2026-11-25, "yes, fix it and replay 22...")
    chain_read = False   # (the mind's own chains: a forcing move credited with the plans of theirs its follow-up ends; 2026-11-22)
    adopt_read = False   # (the opponent's plans that worked, adopted as the mind's own, tentatively: adopt.py, 2026-11-22)
    captured_read = False   # (a piece of its own taken: its tracked bearing lost, read as hanging; give(), 2026-11-22)
    question_fears = False   # (a predicted loss of its own piece challenged as an assumption: assume.challenge_fear, 2026-11-21)
    blame_read = False   # (a blame challenged as an assumption: assume.challenge_blame, 2026-11-21)
    deep_read = False   # (learned depth: "two plies is enough" an assumption per kind, deeper looks where it isn't; assume.py, 2026-11-21)
    myplans_read = False   # (the user, 2026-11-21: Black's plans include stopping the mind's; "world.myplans_read")
    MYPLAN_KINDS = ("promote",)   # (the user, 2026-11-21: "I only said promotions, forks, and mates": promotion here, forks below,
    #   mates as they were (forced mates, the win); first every capture of the mind's was a plan of its own)

    def my_plans_now(self, memo):
        """The mind's plans it can make this turn (its one-move gains: win a piece, promote): {(kind, square)}."""
        me, them = seat(self)
        return {g for g in plans.one_move(plans.turned(self.board, me), me, them, memo) if g[0] in self.MYPLAN_KINDS}

    def myplan_effects(self, b, move, push, memo):
        """Black's plans to stop the mind's own (b: the board after the move, them to move), as opponent plans, each as the world will
        show it: none (they can't stop it: held), unstoppable (they can, and the mind has no move between: lost), made (it was the
        mind's and is gone: lost). The mind's promotion (a pawn of its own reaching the last rank next turn), its fork (two or more of
        their pieces threatened at once, every reply leaving one to win; named by the forking piece's square), its mate (a forced mate
        of its own; named by their king's square). Read before the move too: what it has now, by my_plans_now."""
        me, them = seat(self)
        now = self.my_plans_now(memo)
        after_me = plans.turned(b, me)
        _, replies = plans.moves(b, them, memo)
        out = []
        eff = lambda kind, sq, doing: out.append((f"plan_stop{kind}_{square_name(sq)}_{doing}", 2, frozenset({("p0", "myplan")}),
                                                  f"plan_stop{kind}+0_{doing}", (push,)))
        nxt = {g for g in plans.one_move(after_me, me, them, memo) if g[0] == "promote"}
        for g in nxt:   # my promotion next turn: can they stop it?
            stop = any(not plans.there(g, plans.turned(plans._after(b, r), me), me, them, memo) for r in replies)
            eff("promote", g[1], "unstoppable" if stop else "none")
        for g in {x for x in now if x[0] == "promote"} - nxt:
            if move.final_square != g[1]:   # (a promotion of mine on offer now, not made and gone next turn: let go)
                eff("promote", g[1], "made")
        threats = {g for g in plans.one_move(after_me, me, them, memo) if g[0] == "piece" and b.pieces[g[1]] not in (0, 1)}
        if len(threats) >= 2:   # my fork: they save one, not all
            land_ = move.final_square if hasattr(move, "final_square") else move.to_square
            left = lambda r: sum(1 for g in threats if b.pieces[g[1]] != 6 and plans.there(g, plans.turned(plans._after(b, r), me), me, them, memo))
            self.__dict__.setdefault("_fork_targets", {})[f"plan_stopfork_{square_name(land_)}"] = sorted(threats)
            eff("fork", land_, "unstoppable" if any(left(r) < 1 for r in replies) else "none")
        if self.win_plans_read:   # my win of a piece, whatever they answer (win_plans_read)
            land_ = move.final_square if hasattr(move, "final_square") else move.to_square
            least = self.forced_win(b, move, memo)
            if least is not None:
                self.__dict__.setdefault("_win_weights", {})[f"plan_stopwin_{square_name(land_)}"] = least
                eff("win", land_, "none")
        if self.ratio_plans_read:   # my trade to a new ratio level, whatever they answer (ratio_plans_read): their plan to stop it
            land_ = move.final_square if hasattr(move, "final_square") else move.to_square
            least = self.forced_ratio(b, memo)
            if least is not None:
                self.__dict__.setdefault("_ratio_weights", {})[f"plan_stopratio_{square_name(land_)}"] = least
                eff("ratio", land_, "none")
        if self.danger_read:   # my mate: a forced mate of mine after the move (them to move), against one before it
            k_ = next((q for q in range(64) if b.pieces[q] == 6 and b.colors[q] == them), None)
            if k_ is not None:
                had = self.__dict__.get("_my_mate_now")
                has = self.mate_in(b, them) is not None   # (their king's danger: my forced mate, them to move)
                if not has and getattr(self, "mate_search_read", False):   # (or the mind's own minimax finds it: mate_search_read, 2026-11-25)
                    has = self.searched_mate(b) is not None
                held_o = self.__dict__.get("_stopmate_obj") if self.stopmate_tool else None   # (the region shown for it, its name kept)
                if held_o:
                    from rustboard import square_from_name
                    k_ = square_from_name(held_o.rsplit("_", 1)[1])
                if has:
                    eff("mate", k_, "none")
                elif had:
                    eff("mate", k_, "made")
        return out

    def is_gain(self, effect):
        """A predicted state that is territory gained even where nothing was held before (Params.new_region_gains): a plan of the
        mind's that their plan to stop can't touch (plan_stop<kind>_<sq>_none)."""
        return effect.startswith("plan_stop") and effect.endswith("_none")

    passed_read = False   # (2026-11-21: a missed mate read again; their hanging pieces as owned gains, taken or passed: "world.passed_read")
    repetition_read = False   # (the user, 2026-11-21: threefold repetition "make it an opponent plan"; an arm's "world.repetition_read")
    ratio_read = False   # (the user, 2026-11-21: the lead's ratio as territory, "territory of course"; an arm's "world.ratio_read")
    # the contested regions whose loss is felt (Params.contested_losses): the draws, which end the game — not every contested plan
    @property
    def contested_loss_regions(self):
        """The draws, and with via_now their chains on its pieces (2026-11-22: a chain on the queen, contested, made unstoppable by 24.
        Kf3, was felt as nothing — only the draws counted, the opening's square plans having flooded felt territory)."""
        return _ContestedLoss(self.via_now, (("white_" if seat(self)[0] == WHITE else "black_") if self.endangered_now_lost else None))

    def ratio_best(self):
        """This game's highest level reached so far (1:1 to begin with)."""
        return self.__dict__.setdefault("_ratio_best", {}).get(len(getattr(self, "games", ())), RATIO_STEPS)

    def restand(self, side, new):
        super().restand(side, new)
        if self.ratio_read and side == self.me_name:   # (read when its turn comes round, after the other side has answered)
            me, them = seat(self)
            lvl = ratio_level(side_material(self.board, me), side_material(self.board, them))
            g = len(getattr(self, "games", ()))
            if lvl > self.ratio_best():
                self._ratio_best[g] = lvl
                self.__dict__.setdefault("ratio_log", []).append((g, lvl))
                self.pend[self.me_name][RATIO] = (self.__dict__.get("ratio_state", "none"), "new")
                self.ratio_state = "new"
            elif self.__dict__.get("ratio_state") == "new":
                self.pend[self.me_name][RATIO] = ("new", "none")
                self.ratio_state = "none"

    def ratio_effect(self, move, land, push):
        """The new level a move's exchange would settle at, as a potential effect, or None."""
        if not self.board.pieces[move.to_square]:
            return None
        import chess
        from analyze_vs_random import see
        b = chess.Board(self.board.to_fen())
        m = chess.Move.from_uci(move.uci())
        if m not in b.legal_moves:
            return None
        g = see(b, m)
        if g < 0:
            return None
        me, them = seat(self)
        from rustboard import PIECE_VALUES
        v = PIECE_VALUES[self.board.pieces[move.to_square]]
        mine, theirs = side_material(self.board, me) - (v - g), side_material(self.board, them) - v
        if ratio_level(mine, theirs) <= max(self.ratio_best(), ratio_level(side_material(self.board, me), side_material(self.board, them))):
            return None
        return (f"{RATIO}_new", 2, frozenset({("p0", "exchange")}), f"{RATIO}+0_new", (push,))

    @staticmethod
    def stalemate_effect(b, land, pm, push, them=BLACK):
        """A move that stalemates them: their stalemate plan made, as the world shows it in the mind's next slice (plan_stalemate:
        made; the plan effects' timing, 2). Its force structure, relative: the piece moved (p0) presses a square their king could step
        to, and/or the mind's other pieces do. -> (effect, 2, forces, "plan_stalemate+0_made", (push,))."""
        from rustboard import square_file, square_rank
        king = b._king_sq[them]
        around = {sq for sq in range(64) if sq != king and max(abs(square_file(sq) - square_file(king)),
                                                               abs(square_rank(sq) - square_rank(king))) == 1}
        src = set().union(*(pm.get(sq, ()) for sq in around)) if around else set()
        forces = set()
        if land in src:
            forces.add(("p0", "their_king_box"))
        if src - {land}:
            forces.add(("mine", "their_king_box"))
        return (f"{STALEMATE}_made", 2, frozenset(forces), "plan_stalemate+0_made", (push,))

    wins_read = True   # (cognitivechess_v2, the user, 2026-11-17: "the rules conditions should ALWAYS be territory")
    gain_prefixes = ("forced_mate", RATIO)   # effects that are never a loss (Params.held_losses_by_state; the user, 2026-11-19: "plus forced mates
    #                                     as gains": each distinct forced mate reached is territory for good)

    @staticmethod
    def win_effect(b, land, pm, push, them=BLACK, outcome="outcome_white"):
        """The win condition as a potential effect (the user, 2026-11-17: the rules' conditions are always territory; checkmating the
        opponent is the rules' win). A move that mates: the game's outcome for White becomes won, as the world shows it in the mind's
        next slice (GameWorld.act; the plan effects' timing, 2). Its force structure, relative: the piece moved (p0) presses the
        opponent's king, and/or the mind's other pieces do (a discovered or double check). -> (effect, 2, forces, "mate+0", (push,))."""
        king = b._king_sq[them]
        src = set(pm.get(king, ()))
        forces = set()
        if land in src:
            forces.add(("p0", "their_king"))
        if src - {land}:
            forces.add(("mine", "their_king"))
        return (f"{outcome}_won", 2, frozenset(forces), "mate+0", (push,))

    def is_contested_state(self, e):
        """Whether an effect names a contested state, as give() levels it: a plan of theirs it can stop, a coverage set covered, a bearing
        traded / pinned / x-rayed / endangered, a strategic region's contested doing (SovAgent.defense_now, Params.held_contested_no_loss)."""
        e = str(e)
        if e.startswith("plan_"):
            if self.tempo_now_lost and e.startswith("plan_tempo_"):
                return False   # (a tempo they can play next: answering it is the move lost — a loss, not a threat it can still answer;
            #                    tempo_now_lost, 2026-11-25)
            return e.endswith("_stoppable")
        if e.startswith(COVER):
            return e.endswith("_covered")
        if "_bearing_" in e:
            if self.endangered_now_lost and e.rsplit("_bearing_", 1)[1] == "endangered":
                return False   # (the king its move leaves endangered: their forced mate is theirs to play next, a loss, not contested;
                #                2026-11-23, 24...Re7 into mate in 4, read "endangered" and felt as nothing)
            if self.traded_now_lost and e.rsplit("_bearing_", 1)[1] == "traded":
                return False   # (a piece the mind's move leaves traded: they take on their move and come out ahead, a threat it can't
            #   answer, so a predicted loss, not contested — the user, 2026-11-22: a threat they can play right after its move is
            #   unstoppable; 2026-11-23, 3...Nf6?? into exf6, "it left its knight hanging out to dry")
            return e.rsplit("_bearing_", 1)[1] in ("traded", "trading", "pinned", "xrayed", "endangered", "checked")
        import strategic
        if e.startswith(strategic.PREFIXES):
            obj, doing = (e.rsplit("_", 1) + [""])[:2]
            try:
                return bool(strategic.level(obj, doing)[1])
            except Exception:
                return False
        return False

    def is_held_state(self, e):
        """Whether an effect names a state give() levels as held: no plan of theirs on it, a bearing free or pressed, a strategic region's
        held doing (SovAgent.defense_now, Params.contested_losses: a contested region going to a held state isn't lost for never having
        been held in it; 2026-11-23, 22...Qg6 felt as losing "no plan of theirs to win the piece on f4", -12). Off unless held_level_read."""
        if not self.held_level_read:
            return False
        e = str(e)
        if e.startswith("plan_"):
            return e.endswith("_none")
        if "_bearing_" in e:
            return e.rsplit("_bearing_", 1)[1] in ("free", "pressed")
        import strategic
        if e.startswith(strategic.PREFIXES):
            obj, doing = (e.rsplit("_", 1) + [""])[:2]
            try:
                lv = strategic.level(obj, doing)
                return bool(lv[0]) and not bool(lv[1])
            except Exception:
                return False
        return False

    def tension_gains(self, invs):
        """Relative tension (the profile's "tension" slider; the user, 2026-11-25, "add a slider for relative tension based on sharpness"):
        the sharpness gerund's points (sharpness.py: free captures 2, chains 2, a check 1, a king threatened 1 or besieged 2), the mind's
        side less theirs — its forcing assets and the pressure on their king, against theirs and the pressure on its own — read after
        each move against now, times the slider. {} with the slider at 0 (the default)."""
        k = ((self.territory_profile or {}).get("weights") or {}).get("tension", 0.0)
        if not k:
            return {}
        import chess as _c
        import sharpness
        kp = {"quiet": 0, "pressed": 0, "threatened": 1, "besieged": 2}
        side = lambda s: 2 * (s["free"] > 0) + 2 * (s["chains"] > 0) + (s["checks"] > 0)
        memo = self._plan_memo
        def rel(fen, mine_to_move):
            key = ("tension_rel", fen, mine_to_move)
            if key not in memo:
                _, c = sharpness.sharpness_fen(fen)
                if mine_to_move:   # (the mind to move: "mine" is the mind's side)
                    memo[key] = side(c["mine"]) + kp[c["king_theirs"]] - side(c["theirs"]) - kp[c["king_mine"]]
                else:              # (them to move: "mine" is theirs)
                    memo[key] = side(c["theirs"]) + kp[c["king_mine"]] - side(c["mine"]) - kp[c["king_theirs"]]
            return memo[key]
        fen = self.board.to_fen()
        now = rel(fen, True)
        b = _c.Board(fen)
        out = {}
        for c, inv in invs.items():
            if inv[0] in ("commit", "ask") or " " not in str(inv[0]):
                continue
            try:
                m = _c.Move.from_uci(str(inv[0]).split(" ", 1)[1])
            except ValueError:
                continue
            if m not in b.legal_moves:
                continue
            b.push(m)
            out[c] = k * (rel(b.fen(), False) - now)
            b.pop()
        return out

    def felt_gains(self, invs):
        """What each push on offer takes with no take-back (plans.no_takebacks: the user, 2026-11-22, "no take backs"), as territory
        gained, weighed as a piece of theirs where it stands (piece_weight: 1 and its reach, the region weights' measure) — read by
        SovAgent.defense_now (Params.felt_capture_gains). -> {push id: gain}."""
        if not self.takeback_read:
            return {}
        me, them = seat(self)
        free = plans.no_takebacks(plans.turned(self.board, me), me, them, self._plan_memo)
        out = {}
        if self.trade_gains:   # (a capture whose exchange comes out even or better — SEE >= 0 — takes their piece too, as a trade: the
            import chess as _c   #  user, 2026-11-25; first only captures with no take-back counted, and 14...Qxe3 fxe3 read as gaining nothing)
            import assume as _as
            cb = _c.Board(self.board.to_fen())
            for c, inv in invs.items():
                if inv[0] in ("commit", "ask") or " " not in str(inv[0]):
                    continue
                uci = str(inv[0]).split(" ", 1)[1]
                try:
                    m = _c.Move.from_uci(uci)
                except ValueError:
                    continue
                if m in cb.legal_moves and cb.is_capture(m) and not free.get(uci) and _as.see(cb, m) >= 0:
                    sq = m.to_square
                    if self.board.pieces[sq]:
                        out[c] = self.piece_weight(self.board.pieces[sq], them, sq)
        if not free:
            return out
        for c, inv in invs.items():
            if inv[0] in ("commit", "ask") or " " not in str(inv[0]):
                continue
            uci = str(inv[0]).split(" ", 1)[1]
            got = free.get(uci)
            if got:
                sq = got[0]
                out[c] = self.piece_weight(self.board.pieces[sq], them, sq)
        return out

    def chain_ends(self, move, b, current, memo, push=None):
        """The mind's own chain (world.chain_read; the user, 2026-11-22, "how would a human see Qxh8 via the force and enables
        structure?"): `move`, made (board b, their turn), forcing — a check, or a capture they answer by recapturing — and after each
        answer they have, its best follow-up capture: the plans of theirs standing now (`current`) that it ends, weighed by the regions'
        weights. They choose the answer: the worst case's plans, if any. -> set of plans (their kinds and squares). The chain is kept
        (self._chains[push]: answer, follow-up, plans ended), its enables relation for the record."""
        me, them = seat(self)
        took = self.board.pieces[move.final_square] and bool(self.board.colors[move.final_square]) == them
        rb, ms_ = plans.moves(b, them, memo)
        if b.is_in_check(them):
            answers = ms_
        elif took:
            answers = [r for r in ms_ if r.final_square == move.final_square]
        else:
            return set()
        if not answers or len(answers) > 8:
            return set()
        live = {g for g, d in current.items() if d in ("stoppable", "unstoppable", "made")}
        if not live:
            return set()
        weigh = lambda g: self.region_weight(plan_obj(*g))

        def survives(g, r, y):   # a plan on a piece of mine ends only if the piece is still mine at the chain's end, followed as it moves
            if g[0] not in ("piece", "via", "pin", "discover"):   # (2026-11-22: 20. Qxf7, Nxf7 and Qf5+, Qxf5 were credited with ending
                return True                                        #  "their plan to win the queen on h7" — by losing the queen)
            at = g[1]
            if not (self.board.pieces[at] and bool(self.board.colors[at]) == me):
                return True
            if move.from_square == at:
                at = move.final_square
            if r.final_square == at:
                return False
            if y.from_square == at:
                at = y.final_square
            return True
        now_ends = {}   # (world.chain_enables_read: what the same follow-up would end if played now, without the forcing move)

        def ended_now(y):
            key = (y.from_square, y.final_square)
            if key not in now_ends:
                b_now, mine_now = plans.moves(plans.turned(self.board, me), me, memo)
                y_now = next((x for x in mine_now if (x.from_square, x.final_square) == key), None)
                now_ends[key] = (live - set(plans.one_move(plans._after(b_now, y_now), them, me, memo))) if y_now is not None else set()
            return now_ends[key]
        worst, worst_v, kept = None, None, None
        for r in answers:
            c = plans._after(rb, r)
            cb, mine_ = plans.moves(c, me, memo)
            best, best_v, best_y = set(), 0, None
            for y in mine_:
                if not (c.pieces[y.final_square] and c.colors[y.final_square] == them):
                    continue   # (follow-ups: its captures)
                d = plans._after(cb, y)
                if self.chain_sound_read and self.effective_bearing(d, y.final_square, me)[0] in ("hanging", "traded"):
                    continue   # (a follow-up that loses the piece it takes with ends nothing; 2026-11-23, 37...Qc1+ Kg2 Bxh3+ Kxh3
                    #            credited with ending their pin on c8 and eleven plans, +23, Bxh3 at once the better move)
                ended = {g for g in live - set(plans.one_move(d, them, me, memo)) if survives(g, r, y)}
                if self.chain_enables_read:   # only what the forcing move enables: a plan the same follow-up ends played now, without it,
                    ended -= ended_now(y)      # isn't the chain's (2026-11-25: 22...Bxh4 and Rxf2 credited +44 for hxg6 ending White's
                    #                            promotion plans, hxg6 on offer already; Bh6, +4.5 for Stockfish, read 19 points below)
                v = sum(weigh(g) for g in ended)
                if v > best_v:
                    best, best_v, best_y = ended, v, y
            if worst_v is None or best_v < worst_v:
                worst, worst_v, kept = best, best_v, (r, best_y)
            if not worst_v:
                return set()
        if push is not None and worst:
            self.__dict__.setdefault("_chains", {})[push] = (str(kept[0]), str(kept[1]), sorted(plan_obj(*g) for g in worst))
        return worst or set()

    @staticmethod
    def plan_effect(g, new, land, pm, pt, push, force_names=False):
        """A plan's change as a potential effect: (as the world will show it, 2 slices, the force structure relative to the move, the
        relative effect, (the push,))."""
        from rustboard import square_file, square_rank, square_side
        kind, sq = g
        d = (max(abs(square_file(sq) - square_file(land)), abs(square_rank(sq) - square_rank(land)))
             if square_side(sq) == square_side(land) else "x")
        node = f"plan+{kind}:square"
        forces = set()
        if land in pm.get(sq, ()):
            forces.add(("p0", node))
        if set(pm.get(sq, ())) - {land}:
            forces.add(("mine", node))
        if pt.get(sq):
            forces.add(("theirs", node))
        rel_ = f"plan_{kind}{force_tag(forces)}_{new}" if force_names else f"plan_{kind}+{d}_{new}"
        return (f"{plan_obj(*g)}_{new}", 2, frozenset(forces), rel_, (push,))

    def potential_effects(self, pushes=()):
        """No-push predictions: none (the board is still between the mind's moves); defined so the mind reads push_predictions
        (SovAgent.force_predict runs where a world has potential_effects)."""
        return []

    def _stop_doing(self, g, board_black_to_move, memo):
        """A plan's doing on a board where the opponent is to move: stoppable if some move of the mind's then ends it."""
        me, them = seat(self)
        b, mine_moves = plans.moves(board_black_to_move, me, memo)
        stop = any(not plans.there(g, plans._after(b, x), them, me, memo)
                   for x in sorted(mine_moves, key=lambda x: -plans.touches(x, {g[1]})))
        return "stoppable" if stop else "unstoppable"

    @staticmethod
    def role_of(node):
        """A node of a plan effect's force structure: its role kind, and whether it is on the effect's side (the plan's square)."""
        if node.startswith("plan+"):
            return node.split(":", 1)[-1], True
        if node == "their_king":   # (the win effect's side: the opponent's king, cognitivechess_v2)
            return "king", True
        if node == "their_king_box":   # (the stalemate effect's side: the squares their king could step to)
            return "king_box", True
        if node == "cover":   # (a coverage effect's side: the set of plans one move can't end together)
            return "cover", True
        if node.startswith("bearing+"):   # (a bearing effect's side: the square its piece stands on)
            return "bearing", True
        if node.startswith(("center+", "kingzone+", "dev+", "castling+")):   # (a strategic effect's side: its region, strategic.py)
            return node.split("+", 1)[0], True
        if node.startswith("struct+"):   # (a structure's side: the move that makes it, structures.py)
            return "struct", True
        if node.startswith("member+"):   # (a member plan converging on the set: its kind)
            return "plan_" + node.split("+", 1)[1].split("@", 1)[0], False
        return ("part" if node == "p0" else node), False

    def read_forces(self):
        out = super().read_forces()
        if self.bearings_read:   # its own pieces' bearings as exchanges (effective_bearing; the user, 2026-11-19, a fair trade),
            me_b, _ = seat(self)   # not attacked-and-unguarded
            for o, sq in self.where.items():
                if sq is not None and self.board.pieces[sq] and self.board.colors[sq] == me_b and f"{o}_bearing" in out:
                    out[f"{o}_bearing"] = self.effective_bearing(self.board, sq, me_b)[0]
                    if (self.trapped_any and self.board.turn == me_b and self.board.pieces[sq] not in (1, 6)
                            and out[f"{o}_bearing"] in ("free", "pressed")
                            and self.trappable(plans.turned(self.board, not me_b), sq, me_b)):
                        out[f"{o}_bearing"] = "trapped"   # (a piece they could trap were I to pass: trapped now, a rescue to free it —
                        #   trapped_any; the user, 2026-11-26, "yes, build both": g3 3..., the e4 knight read free before 4. f3)
                    if self.danger_read and self.board.pieces[sq] == 6 and self.endangered(self.board, me_b):
                        out[f"{o}_bearing"] = "endangered"   # (the king: they have a forced mate; 2026-11-21)
                    if (self.check_answerable and self.board.pieces[sq] == 6 and self.board.turn == me_b
                            and self.board.is_in_check(me_b)):   # (check_answerable: a king in check read on the real position, the mind
                        import chess as _c                     #  to move — "as if I passed" is not a legal position in check, and the
                        import mate_oracle as _mo              #  king read hanging, its region lost, every danger to it free)
                        mated_ = self.own_mated_in_check(self.board, me_b)   # (by its own search: every answer leaves their mate)
                        out[f"{o}_bearing"] = "mated" if mated_ else "checked"
        if self.block_forces_read and not (self.endgame_no_ways and self.in_endgame()):   # (the blocking force: the user, 2026-11-24, "blocked by 'some piece', such that it can't move in that
            out.update(self.read_blocks())   #  direction", "it needs to also be a force")
        if self.develop_read:   # (each piece developed or at home: the user, 2026-11-24, "did you add the developed gerund???")
            out.update(self.read_develop())
        if self.__dict__.get("no_plans"):   # (a reading that never looks at the plans: imagine.Imagines.imagined_start, whose start keeps a
            return out                      # piece's own readings and the files' pressure only, carry.start_of; 2026-11-13, exact)
        readings = self.read_plans()
        for k in kinds():
            for sq in SQUARES:
                o = plan_obj(k, sq)
                if k in ("pin", "discover", "promote", "fork", "via"):
                    self.objs.setdefault(o, None)   # (their pins, read with plans.PIN_READ: regions made when first read)
                out[o] = readings.get(o, "none")
        out[STALEMATE] = readings.get(STALEMATE, "none")
        if self.repetition_read:
            self.objs.setdefault(REPETITION, None)
            out[REPETITION] = readings.get(REPETITION, "none")
        if self.myplans_read:   # their plans to stop mine, at the mind's turn: none on what it has now (it moves first); others kept
            me_m, them_m = seat(self)
            if self.board.turn == me_m:
                now_m = self.my_plans_now(self._plan_memo)
                for k, sq in now_m:
                    o = f"plan_stop{k}_{square_name(sq)}"
                    self.objs.setdefault(o, None)
                    out[o] = "none"
                if self.danger_read:   # my forced mate now (as if they moved): read once a turn, for a later "made"
                    pass_ = plans.turned(self.board, them_m)
                    self._my_mate_now = self.mate_in(pass_, them_m) is not None
                if self.stopmate_tool and self.danger_read and self.in_endgame():   # their plan to stop my mate, shown as my promotion's is
                    # (the user, 2026-11-24: "add plan_stopmate; but only for the endgame"; first only promotion had an object, and the mate
                    # was predicted — plan_stopmate_<sq>_none, myplan_effects — but never shown, so never held, lost or questioned): none
                    # while I have a forced mate (their king's square names it), made once it is gone
                    k_ = next((q for q in range(64) if self.board.pieces[q] == 6 and bool(self.board.colors[q]) != bool(me_m)), None)
                    if k_ is not None:
                        import chess as _ch
                        import mate_oracle as _mo   # (read deeper than the danger reading: depth 14 lost the mate at 76... and found it at
                        has_ = _mo.forced_mate(plans.turned(self.board, them_m).to_fen(),   # 77..., Stockfish at 22 seeing it throughout)
                                               _ch.WHITE if me_m else _ch.BLACK, depth=self.STOPMATE_DEPTH) is not None
                        held_ = [o for o in self.objs if o.startswith("plan_stopmate_") and self.shown.get(o) == "none"]
                        for o in [o for o in self.objs if o.startswith("plan_stopmate_")]:
                            out[o] = "made"   # (a mate shown before and gone: made)
                        if has_:   # (one region while the mate lasts, named by where their king stood when it came: first renamed at
                            o = held_[0] if held_ else f"plan_stopmate_{square_name(k_)}"   # every king step, the old one read as lost)
                            self.objs.setdefault(o, None)
                            out[o] = "none"
                        self._stopmate_obj = out and next((o for o in out if o.startswith("plan_stopmate_") and out[o] == "none"), None)
            for o in [o for o in self.objs if o.startswith("plan_stop")]:
                out.setdefault(o, "none")
        if self.ratio_read:
            self.objs.setdefault(RATIO, None)
            out[RATIO] = self.__dict__.get("ratio_state", "none")
        if self.covers_read:
            out.update(self.read_covers())
        out.update(self.strategic_now())   # the profile's strategic territory (strategic.py)
        if getattr(self, "mates_read", False):
            out["forced_mate"] = self.__dict__.get("forced_mate_state", "none")
        if self.structures_read:   # the seat's last move's force and potential force structures (structures.py, 2026-11-22)
            import structures
            out.update(structures.regions(self))
        return out


STANDING = "standing_white"
HELD_FOREVER = ((STANDING, "up"), ("outcome_white", "won"))   # (region, the state that, once reached, is the mind's forever; give
#   reads them for the seat's colour: standing_<colour>, outcome_<colour>)
OWNED_FROM_START = ("potential:mate+0", "potential:forced_mate+0_new")   # (the rules' win, owned before it is ever reached)


MATE = "potential:mate+0"


def read_mate_passed(agent, choice):
    """A mate passed up is a loss of territory (the user, 2026-11-17: "did you fix it so a loss of mate is a loss of territory??"; the
    owned prediction's own law, SovAgent.own_prediction: "if you lose the prediction by intervening, you've lost what you own"). Called
    after each of the mind's ticks with what it chose. If a move on offer this slice led to mate (SovAgent.situational, from the
    forces' predictions) and the mind made a push that wasn't one of them, the mate is lost; whenever a move on offer leads to mate and
    the mind hasn't passed it, the mate is held (held again when one stands again)."""
    from sov_agent import inv_id
    situational = agent.__dict__.get("situational") or {}
    if getattr(agent.world, "passed_read", False):   # (the agent's record is push_leads since it was renamed: read as `situational`,
        situational = agent.__dict__.get("push_leads") or situational   # nothing was found and no passed mate was ever a loss; 2026-11-21)
    mating = {c for c, effects in situational.items() if MATE in effects}
    if not mating:
        return
    made_push = choice is not None and choice[0] not in ("commit", "ask")
    if made_push and inv_id(choice) not in mating:
        agent.own_prediction(MATE, False)
        agent.__dict__.setdefault("mates_passed", []).append((agent.mind.t, inv_id(choice), sorted(mating)))
    else:
        agent.own_prediction(MATE, True)


CAPTURE = "potential:capture+0_won"   # (an owned gain: a piece of theirs the mind's own reading shows hanging or traded, taken)


def capturable(agent):
    """The mind's moves on offer that take a piece of theirs its own reading shows hanging (theirs to lose for nothing) or traded (the
    mind comes out ahead): {move id: (piece, doing)}. Each is told it causes CAPTURE, as an owned prediction's way (world.passed_read;
    the user, 2026-11-21, "is there any lived gain for capturing a 'hanging' piece of the opponent?"; "yes")."""
    w = agent.world
    me, them = seat(w)
    theirs_ = "black_" if me == WHITE else "white_"
    if getattr(w, "takeback_read", False):   # their pieces with no take-back plan: the mind's to take (the user, 2026-11-22, "no take
        free = plans.no_takebacks(plans.turned(w.board, me), me, them, w._plan_memo)   # backs")
        w._takebacks = dict(free)
        squares_ = {v[0] for v in free.values()}
        at = {sq: o for o, sq in w.where.items() if sq is not None and o.startswith(theirs_) and sq in squares_}
    else:
        at = {sq: o for o, sq in w.where.items() if sq is not None and o.startswith(theirs_)
              and w.shown.get(f"{o}_bearing") in ("hanging", "traded")}
    if not at:
        return {}
    und = agent.mind.understanding
    out = {}
    for label, move in w.offers().items():
        sq = move.final_square if hasattr(move, "final_square") else move.to_square
        if sq in at and w.board.pieces[sq] and w.board.colors[sq] == them:
            c = f"{label}_push:{w.ids_at(move.from_square)}_present"
            if getattr(w, "takeback_read", False) and move.uci() not in w._takebacks:
                continue   # (this capture of that piece has a take-back: not the free one)
            out[c] = (at[sq], "no take backs" if getattr(w, "takeback_read", False) else w.shown.get(f"{at[sq]}_bearing"))
            e = und.rel.get(c, {}).get(("causes", CAPTURE))
            if e is None or e[0] + e[1] <= 0:
                und.add(c, "causes", CAPTURE, "told", 1.0)
                und.add(CAPTURE, "caused_by", c, "told", 1.0)
    return out


def read_capture_passed(agent, choice):
    """A piece of theirs left hanging is a gain passed up, a loss of territory; taken, a lived gain held for good (the user's rulings: a
    missed gain is a lived loss, 2026-11-?; a mate passed up is lost, 2026-11-17; "yes", 2026-11-21). Called after each tick with what
    the mind chose, from the moves capturable() read before it."""
    from sov_agent import inv_id
    if not getattr(agent.world, "passed_read", False):
        return
    cap = agent.__dict__.get("_capturable") or {}
    if not cap:
        return
    made_push = choice is not None and choice[0] not in ("commit", "ask")
    if not made_push:
        return
    c = inv_id(choice)
    if c in cap:
        agent.own_prediction(CAPTURE, True)
        n = len(agent.__dict__.setdefault("captures_won", [])) + 1
        agent.captures_won.append((agent.mind.t, c, cap[c]))
        agent.track_region(f"won_piece_{n}", True)   # a lived gain, held for good (as each forced mate is)
        agent.mind.territory.rows[f"won_piece_{n}"]["for_good"] = True
    else:
        agent.own_prediction(CAPTURE, False)
        agent.__dict__.setdefault("captures_passed", []).append((agent.mind.t, c, sorted(cap)))


def family_of(name):
    """A region's (or a predicted effect's, `<region>_<state>`) territory family, for PlansWorld.territory_off: plan_<kind> for the
    opponent's plans (plan_square_e4, plan_stopfork_c7_none -> plan_square, plan_stopfork), the first word for the strategic regions and
    coverage (center, kingzone, dev, castling, cover); None for anything else (bearings, structures, wins: never pushed down)."""
    if name.startswith("plan_"):
        return "_".join(name.split("_")[:2])
    head = name.split("_", 1)[0]
    return head if head in ("center", "kingzone", "dev", "castling", "cover", "promo", "pawns") else None


def give(agent, world):
    """The mind's territory, after each tick, in three levels (the user, 2026-11-13: "Yes, three levels"): a square where the opponent
    has no plan is held; a plan the mind can stop is contested (a threat it can still answer); one it can't stop is lost. Every plan
    region is tracked from the start (SovAgent.track_region, by reading). (First, the user's "Thwartable ones": only stoppable plans
    held, a plan ending let go; then "ending a plan is a gain" and a new plan for them a loss, which needs no plan to be held.)"""
    mine_ = ("white_" if seat(world)[0] == WHITE else "black_")
    if getattr(world, "castling_by_move", False):
        world.note_castling()
    kinds = getattr(world, "territory_kinds", None)   # which kinds of territory give() tracks (the user, 2026-11-19, leg 3: "A filter in
    on = lambda k: kinds is None or k in kinds         # give()"): plans, covers, strategic, bearings, wins, standing, owned, mates; None: all
    off_ = getattr(world, "territory_off", None) or ()
    if getattr(world, "force_names", False) and world.board.turn != (mine_ == "white_"):   # (the board as its own move left it, their
        world._board_their_turn = type(world.board).from_fen(world.board.to_fen())            #  turn: a lived loss's forces are read on it
    made_now = set()                                                                          #  when their move took the piece; force_names)
    if getattr(world, "lived_weight_read", False):   # (2026-11-23: what each piece of its own weighs while it stands, kept for its loss; a
        import chess as _c                            #  piece of its own gone since the last reading: their plan on its square was made)
        hw = world.__dict__.setdefault("_held_weight", {})
        pm_ = world.__dict__.setdefault("_plans_made", {})
        last = world.__dict__.setdefault("_last_sq", {})
        for o, sq in list(world.where.items()):
            if not o.startswith(mine_):
                continue
            if sq is not None:
                hw[f"{o}_bearing"] = world.region_weight(f"{o}_bearing")
                last[o] = sq
            elif sq is None and o in last and o not in world.__dict__.setdefault("_taken_seen", set()):
                world._taken_seen.add(o)   # (its last square kept: the lesson for its loss is named by the forces there, lived_rel)
                r_ = f"plan_piece_{_c.square_name(last[o])}"
                pm_[r_] = hw.get(f"{o}_bearing", 1)
                made_now.add(r_)
        for r_ in list(pm_):   # (a piece of its own standing there again: the square is a new story)
            q_ = _c.parse_square(r_.rsplit("_", 1)[1])
            if world.board.pieces[q_] and bool(world.board.colors[q_]) == (mine_ == "white_") and r_ not in made_now:
                del pm_[r_]
    for o, doing in world.shown.items():
        if off_ and family_of(o) in off_:   # a family pushed down (PlansWorld.territory_off): held, never at stake, so it neither loses nor
            agent.track_region(o, True)     # offers a want
            continue
        if o.startswith("plan_") and not on("plans"):
            continue
        if o.startswith(COVER) and not on("covers"):
            continue
        if o.startswith(("center_", "kingzone_", "dev_", "castling", "promo_", "pawns_")) and not on("strategic"):
            continue
        if o.endswith("_bearing") and not on("bearings"):
            continue
        if o.startswith("plan_") and o in (getattr(world, "_plans_made", None) or {}) and doing == "none":
            continue   # (their plan that took its piece: not ended, made — left as it was, never a regain; lived_weight_read)
        if o.startswith("plan_"):   # (made: the stalemate plan achieved, lost as an unstoppable plan is)
            agent.track_region(o, doing not in ("unstoppable", "made"), contested=(doing == "stoppable"))
        elif o.startswith(COVER):   # coverage (impossible_demands.md): held at none, contested at covered, lost at uncovered
            agent.track_region(o, doing != "uncovered", contested=(doing == "covered"))
        elif o.startswith(("center_", "kingzone_", "dev_", "castling", "promo_", "pawns_")):   # the profile's strategic territory (strategic.py)
            import strategic
            held, contested = strategic.level(o, doing)
            agent.track_region(o, held, contested=contested)
        elif getattr(world, "bearings_read", False) and o.startswith(mine_) and o.endswith("_bearing"):
            if getattr(world, "captured_read", False) and o[: -len("_bearing")] in world.where and \
                    world.where.get(o[: -len("_bearing")]) is None:
                continue   # (a taken piece's last reading, stale in shown: not read as its bearing — 2026-11-22, it set the queen taken
                #            on g2 held again each slice)
            # its own piece's bearing (the user, 2026-11-17: "the gerund changing to 'hanging' should be a loss of territory"): held
            # while free or pressed, lost when hanging
            agent.track_region(o, doing not in ("hanging", "mated", "trapped", "forkable"), contested=(doing in ("traded", "trading", "pinned", "xrayed", "endangered", "checked")))   # (endangered: the king, a
            #   forced mate theirs; traded: a threat it can still answer, contested, so saving the piece is a regain — first held, and the
            #   queen attacked on d3 read the same whether it moved to safety or stayed: lost to Bxd3 in every game against Leela, 2026-11-21)
    if getattr(world, "captured_read", False) and getattr(world, "bearings_read", False) and on("bearings"):
        # a piece of its own taken: its bearing is lost (2026-11-22: a bearing is a region the agent tracks, set only while its piece is
        # shown, and tracked rows skip the register's "gone from view"; a piece taken from a held bearing — moved into their press and
        # taken at once, 4. Nh3, Rxe7+ — stayed held for good, never a lived loss, no lesson, no anti-want for the rewind's blame to reach)
        rows_ = agent.mind.territory.rows
        for o, row in list(rows_.items()):
            piece_ = o[: -len("_bearing")]   # (gone: where the world says its pieces stand has it nowhere; first "not in shown", and
            gone_ = piece_ in world.where and world.where.get(piece_) is None   # a taken piece's last reading stays in shown for good:
            #                                                                     the queen taken on g2, 2026-11-22, never lost)
            if row.get("tracked") and o.startswith(mine_) and o.endswith("_bearing") and gone_ and \
                    row.get("holder") in ("mine", "contested"):
                agent.__dict__.setdefault("last_seen", {})[o] = "hanging"   # (what it was doing as it went: taken, so theirs to take — the
                agent.track_region(o, False)                                 #  world's "hanging"; its last reading, "free" or "pressed",
                #                                                              would make the lesson fear safe moves)
    advice = getattr(world, "advice_territory", None) if getattr(world, "structures_read", False) else None
    for name, form in (advice or {}).items():   # Leela's advice as territory (the user, 2026-11-22; PlansWorld.advice_territory)
        o = f"struct_{name}"
        if form in ("prevent_split", "gain_split"):   # split into its parts, one region each (the user, 2026-11-22, "yes, exactly"):
            import structures as _st                  # part k made while the move made k or more of the structure
            for k in range(1, _st.SPLIT_CAP + 1):
                ok = _st.split_region(name, k)
                st_ = world.shown.get(ok, "none")
                if form == "prevent_split":   # each part held at none, lost when a move makes it
                    agent.track_region(ok, st_ == "none")
                    agent.mind.territory.rows[ok].setdefault("held_states", set()).add(f"{ok}_none")
                else:   # each part contested, held when made: a move predicted to make it regains it (defense_gains), one that
                    agent.track_region(ok, True, contested=True)   # doesn't costs nothing (not among the contested-loss regions)
                    agent.mind.territory.rows[ok].setdefault("held_states", set()).add(f"{ok}_{name}")
            continue
        if form == "prevent":   # held while no move of the mind's makes it, lost when one does (as a plan region)
            agent.track_region(o, world.shown.get(o, "none") == "none")
            agent.mind.territory.rows[o].setdefault("held_states", set()).add(f"{o}_none")   # (its held state is none by what the advice
            #   is, set as HELD_FOREVER's are: a region advised mid-game has no history of readings to record it from)
        elif form == "gain":   # owned from the start, so a move making it is offered as a want; each one made, for good (as the ratio's)
            p = f"potential:struct+0_{name}"
            if p.replace(":", "_", 1) not in agent.mind.territory.rows:
                agent.own_prediction(p, True)
    if advice:
        slog = world.__dict__.get("struct_made_log", [])
        for k in range(agent.__dict__.get("_struct_read", 0), len(slog)):
            g_, name = slog[k]
            if advice.get(name) == "gain":
                r_ = f"struct_{name}_g{g_ + 1}_{k + 1}"
                agent.track_region(r_, True)
                agent.mind.territory.rows[r_]["for_good"] = True
        agent._struct_read = len(slog)
    for o in (world.__dict__.get("_cover_sets", {}) if on("covers") else ()):   # a set named but not yet shown (named by a prediction):
        if o not in world.shown:                                                 # none on the board, held
            agent.track_region(o, True)
    # the win condition, for good (cognitivechess_v2; the user, 2026-11-17: the rules' conditions are always territory): each game the
    # mind won, by checkmate, is its territory for good, as tetris's cleared rows are (run.own_clears)
    me, them = seat(world)
    name = "white" if me == WHITE else "black"
    games = getattr(world, "games", [])
    seen = agent.__dict__.get("_wins_read", 0)
    for k in (range(seen, len(games)) if on("wins") else ()):
        if str(games[k][0]).startswith("1-0" if me == WHITE else "0-1"):
            agent.track_region(f"won_game_{k + 1}", True)
            agent.mind.territory.rows[f"won_game_{k + 1}"]["for_good"] = True
    agent._wins_read = len(games)
    # White being up in material: once it is, the mind holds it forever (the user, 2026-11-17: "just like territory that is kept for
    # all-time"; "up can still be a want, because it's held"; "once it gets that territory of being up, it holds it forever"). Held while
    # White is up; held but contested while it isn't (never lost), so its contested slot offers back the one state held, up, as a want;
    # down and even are never held, never wanted. Before White is first up the region is no one's to claim (unclaimable "standing_"):
    # first it was held by claims, went lost when the mind's moves stopped changing it, and its lost slot offered standing_white_up and
    # then standing_white_down as wants (trace_standing_want.py)
    # The same for the game's outcome: once White has won, won is the mind's forever (the user, 2026-11-17: "why not make it permanent
    # territory like the standing??"; first the register claimed outcome_white as the mind's, drawn, at the end of the full run's game 1)
    # The win's potential effects are owned from the start (the user, 2026-11-17: "the rules conditions should ALWAYS be territory";
    # "FIX ALL THIS"): a potential effect becomes a want only through an owned prediction, and a prediction is owned only once one has
    # stood, so a mind that had never mated could never want mate. Traced on the full run's game 1 (trace_missed_mate.py): with h7h8q
    # and h7h8r mating (both told "causes potential:mate+0"), the mind played c5d7, which stalemated, for its held want
    # potential:plan_square+1_none; the mate+0 prediction had never stood, so nothing wanted it. Owned, held for good: whenever a move
    # on offer leads to one, own_candidates offers it as a want
    for p in (OWNED_FROM_START if on("owned") else ()):   # (owned from the start; held or lost after that by read_mate_passed)
        if p.replace(":", "_", 1) not in agent.mind.territory.rows:
            agent.own_prediction(p, True)
    terr = agent.mind.territory
    for region, state in (((f"standing_{name}", "up"), (f"outcome_{name}", "won")) if on("standing") else ()):   # (HELD_FOREVER)
        now = world.shown.get(region) == state
        row = terr.rows.get(region)
        if now or (row is not None and row.get("for_good")):
            agent.track_region(region, True, contested=not now)
            row = terr.rows[region]
            row["for_good"] = True
            row["held_states"] = {f"{region}_{state}"}
    # each distinct forced-mate position the game reached, territory for good, never given back (the user, 2026-11-17: "every
    # distinct; it forces diverse understanding"): read from the world's record of them, once each
    if getattr(world, "ratio_read", False):   # the lead's new levels, owned from the start and each territory for good (2026-11-21)
        if "potential_standing_ratio+0_new" not in agent.mind.territory.rows:
            agent.own_prediction(f"potential:{RATIO}+0_new", True)
        rlog = world.__dict__.get("ratio_log", [])
        for k in range(agent.__dict__.get("_ratio_read", 0), len(rlog)):
            g_, lvl = rlog[k]
            agent.track_region(f"{RATIO}_g{g_ + 1}_{lvl}", True)
            agent.mind.territory.rows[f"{RATIO}_g{g_ + 1}_{lvl}"]["for_good"] = True
        agent._ratio_read = len(rlog)
    log = world.__dict__.get("forced_mate_log", [])
    seen = agent.__dict__.get("_mates_read", 0)
    for k in (range(seen, len(log)) if on("mates") else ()):
        agent.track_region(f"forced_mate_{k + 1}", True)
        agent.mind.territory.rows[f"forced_mate_{k + 1}"]["for_good"] = True
    agent._mates_read = len(log)


NEWS_IN_WATCH = __import__("os").environ.get("NEWS_IN_WATCH", "1") == "1"   # (off: the news shown outside the watch, as before 2026-11-28)


def news_slice(agent, world):
    """The world's waiting slice that shows the news of their move before the mind decides (play_mind, 2026-11-23: 27...Qh1+ decided
    with the king still shown hanging), then give. When the mind is watching a push, the slice is a slice of its watch and the news goes
    through it (the user, 2026-11-28, "fix it"): the rest of what its move did and the other side's answer are what followed its push —
    the duel's watch "spans the other side's answer". First the slice delivered them outside the watch, and the watch's own slices then
    saw nothing: d5c3, a capture, filed one lived relation (standing_white_down) and none of the 42 changes that followed it."""
    from chessduel import NAME
    world.actor = NAME[world.board.turn]
    diffs = world.act(None)
    if NEWS_IN_WATCH and getattr(agent, "watching", None):
        from collections import defaultdict
        agent.watch(diffs, defaultdict(list))   # (a waiting slice of the mind's: no tick's record — its meta noted in one of its own)
    give(agent, world)
