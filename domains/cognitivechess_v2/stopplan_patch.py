"""One-off patch (2026-11-21, the user: "an opponent plan should also be to 'stop' the mind's promotion, or 'stop' the mind's fork, or
'stop' the mind's mate"; "why didn't you listen to me???"): Black's plans to stop the mind's promotion, fork and mate, as opponent
plans (plan_stoppromote_<sq>, plan_stopfork_<sq>, plan_stopmate_<sq>), read with world.myplans_read and handled as every plan of
theirs is (give(): held at none, lost at unstoppable or made). Replaces the myplan_ regions. Run once."""
p = "plansworld.py"
s = open(p, encoding="utf-8").read()

start = s.index("    def myplan_effects(self, b, move, push, memo):")
end = s.index("    passed_read = False")
new_block = '''    def myplan_effects(self, b, move, push, memo):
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
        if self.danger_read:   # my mate: a forced mate of mine after the move (them to move), against one before it
            k_ = next((q for q in range(64) if b.pieces[q] == 6 and b.colors[q] == them), None)
            if k_ is not None:
                had = self.__dict__.get("_my_mate_now")
                has = self.mate_in(b, them) is not None   # (their king's danger: my forced mate, them to move)
                if has:
                    eff("mate", k_, "none")
                elif had:
                    eff("mate", k_, "made")
        return out

    def is_gain(self, effect):
        """A predicted state that is territory gained even where nothing was held before (Params.new_region_gains): a plan of the
        mind's that their plan to stop can't touch (plan_stop<kind>_<sq>_none)."""
        return effect.startswith("plan_stop") and effect.endswith("_none")

'''
s = s[:start] + new_block + s[end:]

# the reading at the mind's turn: their stop-plans on what it has now, held at none; my forced mate now (for "made")
a = '''        if self.myplans_read:   # the mind's own plans this turn: held (it can make them now); the rest none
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
b = '''        if self.myplans_read:   # their plans to stop mine, at the mind's turn: none on what it has now (it moves first); others kept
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
            for o in [o for o in self.objs if o.startswith("plan_stop")]:
                out.setdefault(o, "none")'''
assert s.count(a) == 1
s = s.replace(a, b)

# remove the myplan_ tracking in give(): plan_stop* regions are plan_ regions, tracked by the plan branch
a = '''    if getattr(world, "myplans_read", False):   # the mind's own plans: held while unstoppable or made, contested while stoppable,
        for o, doing in world.shown.items():      # lost when gone (stopped by them, or let go); made, held for good (2026-11-21)
            if o.startswith("myplan_") and (doing != "none" or o in agent.mind.territory.rows):
                agent.track_region(o, doing in ("unstoppable", "made"), contested=(doing == "stoppable"))
                if doing == "made":
                    agent.mind.territory.rows[o]["for_good"] = True
'''
assert s.count(a) == 1
s = s.replace(a, "")

# weights
a = '''        if self.danger_read and r.startswith("myplan_"):   # the mind's own plan: the piece it would win, a queen for a promotion
            import chess as _c
            kind_, sqn = r[len("myplan_"):].rsplit("_", 1)
            sq_ = _c.parse_square(sqn)
            me_ = bool(seat(self)[0])
            if kind_ == "promote":
                return self.piece_weight(5, me_, sq_)
            if kind_ == "fork":   # a fork weighs the lesser of its two biggest targets: what it must win, whichever they save
                tg = (self.__dict__.get("_fork_targets") or {}).get(r) or []
                ws = sorted((self.piece_weight(self.board.pieces[q], not me_, q) for _, q in tg
                             if self.board.pieces[q] and self.board.pieces[q] != 6), reverse=True)
                return ws[1] if len(ws) > 1 else (ws[0] if ws else 1)
            if self.board.pieces[sq_] and bool(self.board.colors[sq_]) != me_ and self.board.pieces[sq_] != 6:
                return self.piece_weight(self.board.pieces[sq_], not me_, sq_)
            return 1'''
b = '''        if self.danger_read and r.startswith("plan_stop"):   # their plan to stop mine weighs what mine would win: a queen for my
            import chess as _c                              # promotion; the least of what my fork can't fail to win; for my mate,
            kind_, sqn = r[len("plan_stop"):].rsplit("_", 1)   # the game: everything of theirs (as their mate of mine weighs mine)
            sq_ = _c.parse_square(sqn)
            me_ = bool(seat(self)[0])
            if kind_ == "promote":
                return self.piece_weight(5, me_, sq_)
            if kind_ == "fork":
                tg = (self.__dict__.get("_fork_targets") or {}).get(r) or []
                ws = sorted((self.piece_weight(self.board.pieces[q], not me_, q) for _, q in tg
                             if self.board.pieces[q] and self.board.pieces[q] != 6), reverse=True)
                return ws[-1] if ws else 1
            if kind_ == "mate":
                return sum(self.piece_weight(self.board.pieces[q], not me_, q) for q in range(64)
                           if self.board.pieces[q] and bool(self.board.colors[q]) != me_)
            return 1'''
assert s.count(a) == 1
s = s.replace(a, b)
s = s.replace('''                if effect.startswith(("plan_", "myplan_", COVER) + strategic.PREFIXES) or "_bearing_" in effect:''',
              '''                if effect.startswith(("plan_", COVER) + strategic.PREFIXES) or "_bearing_" in effect:''')
open(p, "w", encoding="utf-8").write(s)

p = "why.py"
s = open(p, encoding="utf-8").read()
a = '''KIND = {'''
b = '''KIND_STOP = {"stoppromote": "stop its promotion", "stopfork": "stop its fork", "stopmate": "stop its mate"}
KIND = {'''
assert s.count(a) == 1
s = s.replace(a, b, 1)
s = s.replace('"promote": "a promotion"}', '"promote": "a promotion", "stoppromote": "its promotion stopped", "stopfork": "its fork stopped", '
                                          '"stopmate": "its mate stopped"}')
open(p, "w", encoding="utf-8").write(s)
print("patched")
