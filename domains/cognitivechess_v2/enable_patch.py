"""One-off patch (2026-11-22; the user: "Why not have dynamic plans, via the enables relation and the force structure that lead to the
current opponent plans", then "build it"): a plan of theirs that a move of theirs enables (plans.ENABLE_READ), replacing the hand-named
fork (plans.FORK_READ, left in the code, off). A forcing move of theirs — a check: my answers are few and forced — enables a plan where,
after every answer I have, they can take a piece of mine worth more than a pawn they could not take before it: the fork, the discovered
check, the check that deflects a guard, none named. The plan is named by the piece's square (kind "via"), weighed by the piece; it is made
while I am in check and the chain stands (lost, as a made stalemate is). Run once: python -X utf8 enable_patch.py"""
p = "plans.py"
s = open(p, encoding="utf-8").read()
a = '''FORK_READ = False   # (their forks, from the force structure: the user, 2026-11-22, "yes, build it"; an arm's "plans.FORK_READ")'''
b = '''FORK_READ = False   # (their forks, from the force structure: the user, 2026-11-22, "yes, build it"; an arm's "plans.FORK_READ";
#                       replaced by ENABLE_READ the same day, the fork named by hand)
ENABLE_READ = False   # (plans their move enables, from the force structure: the user, 2026-11-22; an arm's "plans.ENABLE_READ")


def enabled(after, them, me, memo):
    """With me in check on `after` (their forcing move just made), the pieces of mine worth more than a pawn that they can take after
    every answer I have: what the check enables (the user, 2026-11-22: plans "via the enables relation and the force structure"). The
    answers' own captures are mine to make (a check answered by taking the checker ends it). -> set of squares (the pieces, where they
    stand now; a piece that answers by moving is followed to its square)."""
    key = ("enabled", after.zobrist_hash(), them)
    if key in memo:
        return memo[key]
    out = set()
    if after.is_in_check(me):
        b, replies = moves(after, me, memo)
        if replies:
            cands = {t for t in pieces_of(after, me) if after.pieces[t] not in (1, 6)}
            for t in cands:
                ok = True
                for r in replies:
                    at = r.final_square if r.from_square == t else t
                    c = _after(b, r)
                    if not c.pieces[at] or c.colors[at] != me or not any(m.final_square == at for m in moves(c, them, memo)[1]):
                        ok = False
                        break
                    if not press(c, them, memo).get(at):
                        ok = False
                        break
                if ok:
                    out.add(t)
    memo[key] = out
    return out'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''    if FORK_READ:   # their move forks pieces of mine: named by the square the forking piece lands on (2026-11-22: 19. Qc2 allowed ...Nf3+,'''
b = '''    if ENABLE_READ and after.is_in_check(me):   # their forcing move enables a plan: a piece of mine they can take after every answer, which
        before_takes = {t for t in pieces_of(before, me)                        # they could not take before it (2026-11-22: 19. Qc2
                        if press(before, them, memo).get(t) and not press(before, me, memo).get(t)}   # allowed ...Nf3+, the g1 rook)
        for t in enabled(after, them, me, memo) - before_takes:
            out.add(("via", t))
    if FORK_READ:   # their move forks pieces of mine: named by the square the forking piece lands on (2026-11-22: 19. Qc2 allowed ...Nf3+,'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''    if kind in ("pin", "discover", "promote", "fork"):'''
b = '''    if kind in ("pin", "discover", "promote", "fork", "via"):'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)

p = "plansworld.py"
s = open(p, encoding="utf-8").read()
a = '''    return KINDS + (("pin", "discover", "promote") if plans.PIN_READ else ()) + (("fork",) if plans.FORK_READ else ())'''
b = '''    return (KINDS + (("pin", "discover", "promote") if plans.PIN_READ else ()) + (("fork",) if plans.FORK_READ else ())
            + (("via",) if plans.ENABLE_READ else ()))'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''                if k in ("pin", "discover", "promote", "fork"):'''
b = '''                if k in ("pin", "discover", "promote", "fork", "via"):'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''        if plans.FORK_READ:   # a fork of theirs that stands is made'''
b = '''        if plans.ENABLE_READ and self.board.is_in_check(me):   # a chain of theirs that stands is made: I am in check and they take the
            for t_ in plans.enabled(self.board, them, me, memo):   # piece after any answer (lost, as a made stalemate is; 2026-11-22)
                out[plan_obj("via", t_)] = "made"
        if plans.FORK_READ:   # a fork of theirs that stands is made'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''        if self.danger_read and r.startswith(("plan_piece_", "plan_pin_", "plan_discover_")):'''
b = '''        if self.danger_read and r.startswith(("plan_piece_", "plan_pin_", "plan_discover_", "plan_via_")):'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)

p = "evidence_vs_random.py"
s = open(p, encoding="utf-8").read()
a = '''"loop.rewind_assert": True, "plans.FORK_READ": True}'''
b = '''"loop.rewind_assert": True, "plans.ENABLE_READ": True}'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)
print("patched")
