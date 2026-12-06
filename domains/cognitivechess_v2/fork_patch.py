"""One-off patch (2026-11-22; the user: "yes, build it"): the opponent's fork as a plan of theirs, read from the force structure as pins
and discovered attacks are (plans.FORK_READ). Found by the rewind: 19. Qc2 allowed ...Nf3+, a knight fork of king e1 and rook g1; no
plan of theirs named it (a plan to win a piece is a capture in one move; a fork wins in two), so the rook's loss had no predicted kind
to be a lesson of, and the rewound Qc2 was played again. Run once: python -X utf8 fork_patch.py"""
p = "plans.py"
s = open(p, encoding="utf-8").read()
a = '''PIN_READ = False   # (the user, 2026-11-21: pins "from the force structure"; an arm's "plans.PIN_READ")'''
b = '''PIN_READ = False   # (the user, 2026-11-21: pins "from the force structure"; an arm's "plans.PIN_READ")
FORK_READ = False   # (their forks, from the force structure: the user, 2026-11-22, "yes, build it"; an arm's "plans.FORK_READ")


def fork_targets(board, s, them, me, memo):
    """What a piece of theirs on `s` forks: the pieces of mine it presses that it would win — worth more than it, or pressed by nothing
    of mine — and whether it presses my king (a check: the answer is forced, so the other target goes). A fork: two such, or one and
    the king. -> (the winnable squares, checks) or None if it isn't a fork."""
    if not board.pieces[s] or board.colors[s] != them:
        return None
    pt, pm = press(board, them, memo), press(board, me, memo)
    forker = PIN_VALUE.get(board.pieces[s], 0)
    hit = [t for t, by in pt.items() if s in by and board.pieces[t] and board.colors[t] == me]
    king = any(board.pieces[t] == 6 for t in hit)
    win = [t for t in hit if board.pieces[t] != 6 and (PIN_VALUE.get(board.pieces[t], 0) > forker or not pm.get(t))]
    if win and len(win) + (1 if king else 0) >= 2:
        return win, king
    return None'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''            for q in xrays_from(after, s, me, them) - had_x:   # a discovered attack set up: a line piece of theirs lands behind one of
                out.add(("discover", q))                       # their own, aimed at mine (…Re8 behind the e5 knight onto the queen)
    return out'''
b = '''            for q in xrays_from(after, s, me, them) - had_x:   # a discovered attack set up: a line piece of theirs lands behind one of
                out.add(("discover", q))                       # their own, aimed at mine (…Re8 behind the e5 knight onto the queen)
    if FORK_READ:   # their move forks pieces of mine: named by the square the forking piece lands on (2026-11-22: 19. Qc2 allowed ...Nf3+,
        for s in landed(before, after, them):   # king e1 and rook g1, and no plan of theirs named it)
            if fork_targets(after, s, them, me, memo):
                out.add(("fork", s))
    return out'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''    if kind in ("pin", "discover", "promote"):   # (a pin or a discovered attack set up: any move of theirs after which it newly stands)'''
b = '''    if kind in ("pin", "discover", "promote", "fork"):   # (a pin, a discovered attack or a fork set up: any move of theirs after which it
        #                                                  newly stands)'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)

p = "plansworld.py"
s = open(p, encoding="utf-8").read()
a = '''    return KINDS + (("pin", "discover", "promote") if plans.PIN_READ else ())'''
b = '''    return KINDS + (("pin", "discover", "promote") if plans.PIN_READ else ()) + (("fork",) if plans.FORK_READ else ())'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''                if k in ("pin", "discover", "promote"):'''
b = '''                if k in ("pin", "discover", "promote", "fork"):'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''        if self.danger_read and r.startswith(("plan_piece_", "plan_pin_", "plan_discover_")):'''
b = '''        if r.startswith("plan_fork_"):   # their fork weighs the least of what it would win (what it can't fail to take), as it would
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
        if self.danger_read and r.startswith(("plan_piece_", "plan_pin_", "plan_discover_")):'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)

p = "evidence_vs_random.py"
s = open(p, encoding="utf-8").read()
a = '''"loop.rewind": True, "world.captured_read": True,
                "loop.rewind_assert": True}'''
b = '''"loop.rewind": True, "world.captured_read": True,
                "loop.rewind_assert": True, "plans.FORK_READ": True}'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)
print("patched")
