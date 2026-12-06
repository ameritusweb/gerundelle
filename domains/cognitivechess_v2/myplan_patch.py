"""One-off patch (2026-11-21, the user: "an opponent plan should also be to 'stop' the mind's promotion, or 'stop' the mind's fork, or
'stop' the mind's mate"; "yes, of course"): the mind's own plans as territory (world.myplans_read), and new held regions felt as gains
(Params.new_region_gains). Run once: python -X utf8 myplan_patch.py"""
p = "plansworld.py"
s = open(p, encoding="utf-8").read()

a = '''            if self.covers_read:   # coverage: the sets this move would uncover or cover again'''
b = '''            if self.myplans_read:   # the mind's own plans (2026-11-21): made, kept (unstoppable or stoppable by them), or let go
                out.extend(self.myplan_effects(b, move, push, memo))
            if self.covers_read:   # coverage: the sets this move would uncover or cover again'''
assert s.count(a) == 1
s = s.replace(a, b)

a = '''    passed_read = False'''
b = '''    myplans_read = False   # (the user, 2026-11-21: Black's plans include stopping the mind's; "world.myplans_read")
    MYPLAN_KINDS = ("piece", "promote")

    def my_plans_now(self, memo):
        """The mind's plans it can make this turn (its one-move gains: win a piece, promote): {(kind, square)}."""
        me, them = seat(self)
        return {g for g in plans.one_move(plans.turned(self.board, me), me, them, memo) if g[0] in self.MYPLAN_KINDS}

    def myplan_effects(self, b, move, push, memo):
        """What a move does to the mind's own plans (b: the board after it, them to move). Each plan it has now: made (the move
        makes it), else kept or let go as read below. Each plan it will have next turn: unstoppable (no reply of theirs ends it) or
        stoppable (some reply does: their plan to stop it). A plan it has now and won't have next turn: none (let go or stopped)."""
        me, them = seat(self)
        now = self.my_plans_now(memo)
        made = {g for g in now if (g[0] == "piece" and move.final_square == g[1]) or (g[0] == "promote" and move.final_square == g[1])}
        after_me = plans.turned(b, me)
        nxt = {g for g in plans.one_move(after_me, me, them, memo) if g[0] in self.MYPLAN_KINDS}
        out = []
        for g in made:
            out.append((f"myplan_{g[0]}_{square_name(g[1])}_made", 2, frozenset({("p0", "myplan")}), f"myplan_{g[0]}+0_made", (push,)))
        _, replies = plans.moves(b, them, memo)
        for g in nxt:
            stop = any(not plans.there(g, plans.turned(plans._after(b, r), me), me, them, memo) for r in replies)
            doing = "stoppable" if stop else "unstoppable"
            out.append((f"myplan_{g[0]}_{square_name(g[1])}_{doing}", 2, frozenset({("p0", "myplan")}), f"myplan_{g[0]}+0_{doing}", (push,)))
        for g in now - made - nxt:
            out.append((f"myplan_{g[0]}_{square_name(g[1])}_none", 2, frozenset({("p0", "myplan")}), f"myplan_{g[0]}+0_none", (push,)))
        return out

    def is_gain(self, effect):
        """A predicted state that is territory gained even where nothing was held before (Params.new_region_gains): a plan of the
        mind's made, or kept unstoppable."""
        return effect.startswith("myplan_") and effect.endswith(("_made", "_unstoppable"))

    passed_read = False'''
assert s.count(a) == 1
s = s.replace(a, b, 1)

a = '''        if self.repetition_read:
            self.objs.setdefault(REPETITION, None)
            out[REPETITION] = readings.get(REPETITION, "none")'''
b = '''        if self.repetition_read:
            self.objs.setdefault(REPETITION, None)
            out[REPETITION] = readings.get(REPETITION, "none")
        if self.myplans_read:   # the mind's own plans this turn: held (it can make them now); the rest none
            me_m, _ = seat(self)
            now_m = self.my_plans_now(self._plan_memo) if self.board.turn == me_m else set()
            for k in self.MYPLAN_KINDS:
                for sq in SQUARES:
                    o = f"myplan_{k}_{square_name(sq)}"
                    if (k, sq) in now_m:
                        self.objs.setdefault(o, None)
                        out[o] = "unstoppable"
                    elif o in self.objs:
                        out[o] = "none"'''
assert s.count(a) == 1
s = s.replace(a, b)

a = '''        if self.danger_read and r.startswith("plan_promote_"):   # their new piece: weighed as a queen of theirs on that square'''
b = '''        if self.danger_read and r.startswith("myplan_"):   # the mind's own plan: the piece it would win, a queen for a promotion
            import chess as _c
            kind_, sqn = r[len("myplan_"):].rsplit("_", 1)
            sq_ = _c.parse_square(sqn)
            me_ = bool(seat(self)[0])
            if kind_ == "promote":
                return self.piece_weight(5, me_, sq_)
            if self.board.pieces[sq_] and bool(self.board.colors[sq_]) != me_ and self.board.pieces[sq_] != 6:
                return self.piece_weight(self.board.pieces[sq_], not me_, sq_)
            return 1
        if self.danger_read and r.startswith("plan_promote_"):   # their new piece: weighed as a queen of theirs on that square'''
assert s.count(a) == 1
s = s.replace(a, b)

a = '''    if getattr(world, "ratio_read", False):   # the lead's new levels, owned from the start and each territory for good (2026-11-21)'''
b = '''    if getattr(world, "myplans_read", False):   # the mind's own plans: held while unstoppable or made, contested while stoppable,
        for o, doing in world.shown.items():      # lost when gone (stopped by them, or let go); made, held for good (2026-11-21)
            if o.startswith("myplan_") and (doing != "none" or o in agent.mind.territory.rows):
                agent.track_region(o, doing in ("unstoppable", "made"), contested=(doing == "stoppable"))
                if doing == "made":
                    agent.mind.territory.rows[o]["for_good"] = True
    if getattr(world, "ratio_read", False):   # the lead's new levels, owned from the start and each territory for good (2026-11-21)'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)

p = "evidence_vs_random.py"
s = open(p, encoding="utf-8").read()
a = '''    #   the user, 2026-11-21, "build it")'''
b = a + '''
    "lived_m": {"lived_loss_lessons": True, "plans.THROUGH_CHECK": "best", "open_mindedness": 1.0, "held_losses_by_state": True,
                "world.repetition_read": True, "world.ratio_read": True, "world.resting_one_state": True,
                "world.question_sacrifices": True, "world.traded_read": True, "world.danger_read": True,
                "faithful_choice": True, "counted_pull": True, "anti_unbinds": True,
                "abstract_grows": True, "held_edges": True, "undo_loops": True, "condition_subwants": True, "loop_unbinds": True,
                "contested_losses": True, "world.passed_read": True, "plans.PIN_READ": True,
                "world.myplans_read": True, "new_region_gains": True},   # (+ the mind's own plans, theirs to stop: the user, 2026-11-21)'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)
print("patched")
