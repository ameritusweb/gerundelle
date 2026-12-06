"""One-off patch (2026-11-21, the user: "but it should perceive it from the force structure"; "build it"): pins from the force world.
A force through a piece: along a line piece's lines, the first piece of mine it meets and what stands behind; worth more behind (or
the king), the front piece is pinned. (1) the bearing "pinned" (contested); (2) the opponent plan "pin" (a move of theirs that pins a
piece of mine), weighted by the piece. Run once: python -X utf8 pin_patch.py"""
p = "plans.py"
s = open(p, encoding="utf-8").read()
a = '''THROUGH_CHECK = False'''
b = '''PIN_READ = False   # (the user, 2026-11-21: pins "from the force structure"; an arm's "plans.PIN_READ")
PIN_VALUE = {1: 1, 2: 3, 3: 3, 4: 5, 5: 9, 6: 100}   # (a piece's worth for "more behind": pawn .. queen, the king above all)
_LINES = {3: ((1, 1), (1, -1), (-1, 1), (-1, -1)), 4: ((1, 0), (-1, 0), (0, 1), (0, -1)),
          5: ((1, 1), (1, -1), (-1, 1), (-1, -1), (1, 0), (-1, 0), (0, 1), (0, -1))}


def pins_from(board, at, me):
    """The pieces of mine a line piece of theirs on `at` pins: along each of its lines, the first piece it meets is mine and the next
    is mine and worth more (or my king). -> set of squares (the front pieces)."""
    kind = board.pieces[at]
    out = set()
    for df, dr in _LINES.get(kind, ()):
        f, r = square_file(at) + df, square_rank(at) + dr
        front = None
        while 0 <= f < 8 and 0 <= r < 8:
            sq = r * 8 + f
            if board.pieces[sq]:
                if board.colors[sq] != me:
                    break
                if front is None:
                    front = sq
                else:
                    if PIN_VALUE.get(board.pieces[sq], 0) > PIN_VALUE.get(board.pieces[front], 0):
                        out.add(front)
                    break
            f, r = f + df, r + dr
    return out


def pinned(board, them, me):
    """Every piece of mine a line piece of theirs pins on this board. -> set of squares."""
    out = set()
    for sq in range(len(board.pieces)):
        if board.pieces[sq] in _LINES and board.colors[sq] == them:
            out |= pins_from(board, sq, me)
    return out


THROUGH_CHECK = False'''
assert s.count(a) == 1
s = s.replace(a, b, 1)
a = '''    for s in pt:
        if len(pt[s]) > len(pm.get(s, ())) and not leads(before, them, me, s, memo):
            out.add(("square", s))
    return out'''
b = '''    for s in pt:
        if len(pt[s]) > len(pm.get(s, ())) and not leads(before, them, me, s, memo):
            out.add(("square", s))
    if PIN_READ:   # their move pins a piece of mine (a force through it to more behind): named by the pinned piece's square
        had = pinned(before, them, me)
        for s in landed(before, after, them):
            for q in pins_from(after, s, me) - had:
                out.add(("pin", q))
    return out'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''    if kind == "piece":
        if s in pieces_of(b, me):'''
b = '''    if kind == "pin":   # (a pin of theirs: any move of theirs after which the piece on s is newly pinned)
        found = any(("pin", s) in gains(b, _after(b, m), them, me, memo) for m in ms)
    elif kind == "piece":
        if s in pieces_of(b, me):'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)

p = "plansworld.py"
s = open(p, encoding="utf-8").read()
a = '''KINDS = ("piece", "square", "outpost")'''
b = '''KINDS = ("piece", "square", "outpost")


def kinds():
    """The opponent's plan kinds read: KINDS, and their pins with plans.PIN_READ (2026-11-21)."""
    return KINDS + (("pin",) if plans.PIN_READ else ())'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''        current = {g: now[plan_obj(*g)] for g in ((k, sq) for k in KINDS for sq in SQUARES) if plan_obj(*g) in now}'''
b = '''        current = {g: now[plan_obj(*g)] for g in ((k, sq) for k in kinds() for sq in SQUARES) if plan_obj(*g) in now}'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''        for k in KINDS:
            for sq in SQUARES:
                o = plan_obj(k, sq)
                out[o] = readings.get(o, "none")'''
b = '''        for k in kinds():
            for sq in SQUARES:
                o = plan_obj(k, sq)
                if k == "pin":
                    self.objs.setdefault(o, None)   # (their pins, read with plans.PIN_READ: regions made when first read)
                out[o] = readings.get(o, "none")'''
assert s.count(a) == 1
s = s.replace(a, b)
# the bearing: pinned
a = '''        if best is None or best <= 0:
            memo[key] = ("pressed", enabled)'''
b = '''        if best is None or best <= 0:
            memo[key] = ("pinned", enabled) if plans.PIN_READ and sq in plans.pinned(board, them, me) else ("pressed", enabled)'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''        if not board.is_attacked_by(sq, them):
            memo[key] = ("free", False)
            return memo[key]'''
b = '''        if not board.is_attacked_by(sq, them):
            memo[key] = ("pinned" if plans.PIN_READ and sq in plans.pinned(board, them, me) else "free", False)   # (pinned: a force
            return memo[key]   # through it to more behind, held in place; contested, as traded: the user, 2026-11-21, "build it")'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''        key = ("trade", board.zobrist_hash(), sq, me, self.traded_read)'''
b = '''        key = ("trade", board.zobrist_hash(), sq, me, self.traded_read, plans.PIN_READ)'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''WORSE = {"free": 0, "pressed": 0, "traded": 1, "hanging": 2, "endangered": 3, "mated": 4}'''
b = '''WORSE = {"free": 0, "pressed": 0, "pinned": 1, "traded": 1, "hanging": 2, "endangered": 3, "mated": 4}'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''            out_of_danger = (now == "endangered" and new not in ("endangered", "mated")) or (now == "traded" and new in ("free", "pressed"))'''
b = '''            out_of_danger = (now == "endangered" and new not in ("endangered", "mated")) or (now in ("traded", "pinned") and new in ("free", "pressed"))'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''            agent.track_region(o, doing not in ("hanging", "mated"), contested=(doing in ("traded", "endangered")))'''
b = '''            agent.track_region(o, doing not in ("hanging", "mated"), contested=(doing in ("traded", "pinned", "endangered")))'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''        if self.danger_read and r.startswith("plan_piece_"):   # their plan to win a piece weighs the piece it would win: what rests on'''
b = '''        if self.danger_read and r.startswith(("plan_piece_", "plan_pin_")):   # their plan to win (or pin) a piece weighs the piece: what rests on'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''            sq_ = _c.parse_square(r[len("plan_piece_"):])        # 10...Bxc3+ forked king and the a1 rook, the plan to win a1 weighing 1,'''
b = '''            sq_ = _c.parse_square(r.rsplit("_", 1)[1])           # 10...Bxc3+ forked king and the a1 rook, the plan to win a1 weighing 1,'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)

p = "why.py"
s = open(p, encoding="utf-8").read()
a = '''KIND = {"piece": "a piece", "square": "a square", "outpost": "an outpost"}'''
b = '''KIND = {"piece": "a piece", "square": "a square", "outpost": "an outpost", "pin": "a pin on a piece"}'''
assert s.count(a) == 1
s = s.replace(a, b)
s = s.replace('(hanging|pressed|free|traded|endangered|mated)', '(hanging|pressed|free|traded|endangered|mated|pinned)')
open(p, "w", encoding="utf-8").write(s)

p = "evidence_vs_random.py"
s = open(p, encoding="utf-8").read()
a = '''    #   read again: the user, 2026-11-21, "yes")'''
b = a + '''
    "lived_p": {"lived_loss_lessons": True, "plans.THROUGH_CHECK": "best", "open_mindedness": 1.0, "held_losses_by_state": True,
                "world.repetition_read": True, "world.ratio_read": True, "world.resting_one_state": True,
                "world.question_sacrifices": True, "world.traded_read": True, "world.danger_read": True,
                "faithful_choice": True, "counted_pull": True, "anti_unbinds": True,
                "abstract_grows": True, "held_edges": True, "undo_loops": True, "condition_subwants": True, "loop_unbinds": True,
                "contested_losses": True, "world.passed_read": True, "plans.PIN_READ": True},   # (+ pins from the force structure:
    #   the user, 2026-11-21, "build it")'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)
print("patched")
