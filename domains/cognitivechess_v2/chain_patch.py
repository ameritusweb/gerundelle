"""One-off patch (2026-11-22; the user: "so, how would a human see Qxh8 via the force and enables structure?", then "build it"):
(A) a capture of theirs is a forcing move too: answered by recapturing, it enables a plan of theirs where after every recapture a piece of
mine worth more than a pawn is theirs to take (plans.enabled with the capture's square); (B) the mind's own chains (world.chain_read): a
forcing move of its own — a check, or a capture they must answer by recapturing — is credited, as its own prediction, with the plans of
theirs that its best follow-up capture ends, whichever answer they choose (the worst case: they choose); (C) so removing what enables
their plans is credited with every plan it ends: 19. Qxh8 Qxh8 20. Rxg2 takes the g2 pawn, and with it their promotion and both chains
on the g1 rook end. Run once: python -X utf8 chain_patch.py"""
p = "plans.py"
s = open(p, encoding="utf-8").read()
a = '''def enabled(after, them, me, memo):'''
b = '''def enabled(after, them, me, memo, cap_sq=None):'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''    key = ("enabled", after.zobrist_hash(), them)
    if key in memo:
        return memo[key]
    out = set()
    if after.is_in_check(me):
        b, replies = moves(after, me, memo)
        if replies:'''
b = '''    key = ("enabled", after.zobrist_hash(), them, cap_sq)
    if key in memo:
        return memo[key]
    out = set()
    forced = None
    if after.is_in_check(me):
        b, forced = moves(after, me, memo)
    elif cap_sq is not None:   # (a capture of theirs: my answers that matter are the recaptures; none, and the capture just wins — a
        b, ms_ = moves(after, me, memo)   # plan to win a piece, read already; 2026-11-22)
        forced = [r for r in ms_ if r.final_square == cap_sq]
    if forced:
        replies = forced
        if replies:'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''    if ENABLE_READ and after.is_in_check(me):   # their forcing move enables a plan: a piece of mine they can take after every answer, which
        before_takes = {t for t in pieces_of(before, me)                        # they could not take before it (2026-11-22: 19. Qc2
                        if press(before, them, memo).get(t) and not press(before, me, memo).get(t)}   # allowed ...Nf3+, the g1 rook)
        for t in enabled(after, them, me, memo) - before_takes:
            out.add(("via", t))'''
b = '''    if ENABLE_READ:   # their forcing move enables a plan: a piece of mine they can take after every answer, which they could not take
        took = pieces_of(before, me) - pieces_of(after, me)   # before it (2026-11-22: 19. Qc2 allowed ...Nf3+, the g1 rook); forcing: a
        cap = next(iter(took)) if took else None               # check, or a capture I answer by recapturing
        if after.is_in_check(me) or cap is not None:
            before_takes = {t for t in pieces_of(before, me)
                            if press(before, them, memo).get(t) and not press(before, me, memo).get(t)}
            for t in enabled(after, them, me, memo, None if after.is_in_check(me) else cap) - before_takes:
                out.add(("via", t))'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)

p = "plansworld.py"
s = open(p, encoding="utf-8").read()
a = '''    adopt_read = False'''
b = '''    chain_read = False   # (the mind's own chains: a forcing move credited with the plans of theirs its follow-up ends; 2026-11-22)
    adopt_read = False'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''            for g in set(one_after) - set(current):   # the plans it creates, each read afresh: stoppable or not
                changes[g] = self._stop_doing(g, b, memo)'''
b = '''            for g in set(one_after) - set(current):   # the plans it creates, each read afresh: stoppable or not
                changes[g] = self._stop_doing(g, b, memo)
            if self.chain_read:   # its own chain: a forcing move whose follow-up ends plans of theirs, whatever they answer (2026-11-22)
                for g in self.chain_ends(move, b, current, memo, push=f"{inv[0]}_push:{inv[1]}_{inv[2]}"):
                    if g not in changes:
                        changes[g] = "none"'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''    @staticmethod
    def plan_effect(g, new, land, pm, pt, push):'''
b = '''    def chain_ends(self, move, b, current, memo, push=None):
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
        worst, worst_v, kept = None, None, None
        for r in answers:
            c = plans._after(rb, r)
            cb, mine_ = plans.moves(c, me, memo)
            best, best_v, best_y = set(), 0, None
            for y in mine_:
                if not (c.pieces[y.final_square] and c.colors[y.final_square] == them):
                    continue   # (follow-ups: its captures)
                d = plans._after(cb, y)
                ended = live - set(plans.one_move(d, them, me, memo))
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
    def plan_effect(g, new, land, pm, pt, push):'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)

p = "evidence_vs_random.py"
s = open(p, encoding="utf-8").read()
a = '''                "world.adopt_read": True}'''
b = '''                "world.adopt_read": True, "world.chain_read": True}'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)
print("patched")
