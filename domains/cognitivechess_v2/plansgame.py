import os
"""Full games of Warp chess with the opponent's plans as the mind's territory (PLAN.md step 4; the user, 2026-11-13: "Plans on the game
world"). GameWorld (rung 4: the rulebook's start, Black a second player, turns, the other side's news) with PlansWorld's plan objects,
three-level territory, plan predictions and read-held plans (plansworld.py). The mind plays White.

Timing (as duel.py): the mind's move lands in its own slice (only the piece moved changes); Black answers between the mind's slices; what
both moves did reaches the mind in its next slice. A plan prediction made for a move is due a slice after it (plansworld: 2), which is the
slice in which the mind sees Black's answer too, so Black's reply can change what was predicted: that is the other side moving
(world.others), where a commitment can dissolve.
"""
from gameworld import GameWorld, HALF_MOVES
from plansworld import KINDS, SQUARES, STALEMATE, PlansWorld, plan_obj

WHITE, BLACK = True, False


class PlansGame(PlansWorld, GameWorld):
    """PlansWorld's readings on GameWorld's game (MRO: PlansGame, PlansWorld, GameWorld, WarpDuel, WarpWorld)."""

    def __init__(self, seed=0, half_moves=HALF_MOVES, fen=None, me=WHITE):
        self._plan_memo = {}
        self._plan_read = {}
        GameWorld.__init__(self, seed=seed, half_moves=half_moves, fen=fen, me=me)
        self.objs.update({plan_obj(k, sq): None for k in KINDS for sq in SQUARES})
        self.objs[STALEMATE] = None   # (cognitivechess_v2: the opponent's stalemate plan)
        self.objs["forced_mate"] = None   # (cognitivechess_v2: a forced mate for White reached, new or known)
        self.shown = self.read()

    def over(self):
        """The game's own end, or ended early by the run (rung4p --stop-at-dream: the mind tried to dream on its second slice in this game;
        the user, 2026-11-14)."""
        return bool(self.__dict__.get("ended_early")) or super().over()

    def reset(self):
        why = self.__dict__.pop("ended_early", None)
        n = len(getattr(self, "games", []))
        super().reset()
        if why and len(self.games) > n:   # recorded as stopped, with why, in place of the engine's result
            self.games[-1] = (why,) + tuple(self.games[-1][1:])

    def renew(self):
        """A game is set back only when it is over or reaches the half-move cap: the mind keeps its turn however long it thinks or waits
        on the tool (the user, 2026-11-13, "Nothing: no idle limit"; first the puzzle rooms' rule, IDLE slices with no move end an
        episode, set the first game back after 6 half-moves while the mind asked the tool)."""
        if (self.moved >= self.moves or self.over()) and not any(self.pend.values()):
            self.reset()
            self.diffs = []

    def push_predictions(self):
        if self.actor != self.me_name:   # (only the seat's mind's moves are predicted; the other side's are its own)
            return []
        if os.environ.get("PP_MEMO", "1") == "0":   # (PP_MEMO=0: every call computed, as before 2026-12-03)
            return PlansWorld.push_predictions(self)
        # Memoized per position as the world shows it (territorialchess, 2026-12-03; rung4p's CACHES had reserved `_pp_memo` and nothing
        # used it): the mind takes several slices a decision and asked for the predictions on each, ~0.36 s a call, the position unchanged.
        # The key is everything the predictions read that can change between slices in one position: the board, the actor, the whole
        # shown state (readings land a slice after a move), the cover sets, the advice and the families pushed down, the repetition moves.
        # What a call writes on the world besides its answer is kept with it and put back on a hit (the priced threats and the structure
        # predictions, read by effects_after after calling this). Checked identical (moves and every slice's effects) on territorialchess's
        # smoke, PP_MEMO=0 against 1.
        key = (self.board.zobrist_hash(), self.actor, tuple(sorted(self.shown.items())), len(self.__dict__.get("_cover_sets", {})),
               tuple(sorted((self.advice_territory or {}).items())), tuple(sorted(self.territory_off or ())),
               tuple(sorted((self.__dict__.get("_repetition_moves") or {}).items())))
        memo = self.__dict__.get("_pp_memo")
        side = ("_tap_emitted", "_plan_price", "_struct_pred", "_struct_pred_counts")
        stats = self.__dict__.setdefault("_pp_stats", [0, 0, 0.0])   # (hits, misses, seconds computing: for traces)
        if memo is not None and memo[0] == key:
            stats[0] += 1
            for k_, v_ in memo[2].items():
                self.__dict__[k_] = dict(v_)
            return list(memo[1])
        import time as _time
        t0_ = _time.time()
        out = PlansWorld.push_predictions(self)
        stats[1] += 1
        stats[2] += _time.time() - t0_
        self.__dict__["_pp_memo"] = (key, list(out), {k_: dict(self.__dict__[k_]) for k_ in side if isinstance(self.__dict__.get(k_), dict)})
        return out
