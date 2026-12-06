"""One-off patch (2026-11-22; the user: "Based on the children's concept of 'no take backs'"; "an opponent's plan: of: if you take a
piece, the opponent can't take it back at all; meaning win back the same material or more"; "I didn't say 'when', I said 'if'"; "yeah"):
the opponent's take-back plan, conditional and standing — for each piece of theirs the mind could take, IF it takes it, they win back
the same material or more on their move (a recapture, any other capture the capture allows, or a chain of theirs it enables). A piece
with no such plan for some capture of the mind's is "no take backs": the mind's to take (world.takeback_read: what capturable() reads,
in place of the shown bearing "hanging"/"traded", which is weighed by reach and reads only the exchange on that square).
Run once: python -X utf8 takeback_patch.py"""
p = "plans.py"
s = open(p, encoding="utf-8").read()
a = '''def fork_targets(board, s, them, me, memo):'''
b = '''TAKE_VALUE = {1: 1, 2: 3, 3: 3, 4: 5, 5: 9}   # (material, for "the same material or more": the user, 2026-11-22)


def win_back(after, them, me, memo):
    """After a capture of mine (board `after`, them to move): the most material they win back on their move — what a move of theirs
    takes, or, for a forcing move of theirs (a check, or a capture I answer by recapturing), the most a chain it enables takes (enabled).
    A mate of theirs: everything. -> material."""
    key = ("winback", after.zobrist_hash(), them)
    if key in memo:
        return memo[key]
    b, ms = moves(after, them, memo)
    best = 0
    for r in ms:
        took = after.pieces[r.final_square] if after.pieces[r.final_square] and after.colors[r.final_square] == me else 0
        v = TAKE_VALUE.get(took, 0)
        c = _after(b, r)
        if c.is_in_check(me):
            _, replies = moves(c, me, memo)
            if not replies:
                memo[key] = 100
                return 100
            ts = enabled(c, them, me, memo)
            if ts:
                v = max(v, max(TAKE_VALUE.get(c.pieces[t], 0) for t in ts))
        elif took and ENABLE_READ:
            ts = enabled(c, them, me, memo, r.final_square)
            if ts:
                v = max(v, max(TAKE_VALUE.get(c.pieces[t], 0) for t in ts))
        best = max(best, v)
    memo[key] = best
    return best


def no_takebacks(board, me, them, memo):
    """Their pieces with no take-back plan (the user, 2026-11-22, "no take backs"): for some capture of mine (me to move), what they
    win back (win_back) is less than what I take. -> {my capture's uci: (their piece's square, taken, won back)} — the captures free of
    any take-back (Rxh8 can be, where Qxh8 isn't)."""
    key = ("notake", board.zobrist_hash(), me)
    if key in memo:
        return memo[key]
    from rustboard import square_name as _sqn
    b, ms = moves(board, me, memo)
    out = {}
    for m in ms:
        t = m.final_square
        if not (board.pieces[t] and board.colors[t] == them) or board.pieces[t] == 6:
            continue
        v = TAKE_VALUE.get(board.pieces[t], 0)
        wb = win_back(_after(b, m), them, me, memo)
        if wb < v:
            out[_sqn(m.from_square) + _sqn(t)] = (t, v, wb)
    memo[key] = out
    return out


def fork_targets(board, s, them, me, memo):'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)

p = "plansworld.py"
s = open(p, encoding="utf-8").read()
a = '''    theirs_ = "black_" if me == WHITE else "white_"
    at = {sq: o for o, sq in w.where.items() if sq is not None and o.startswith(theirs_)
          and w.shown.get(f"{o}_bearing") in ("hanging", "traded")}'''
b = '''    theirs_ = "black_" if me == WHITE else "white_"
    if getattr(w, "takeback_read", False):   # their pieces with no take-back plan: the mind's to take (the user, 2026-11-22, "no take
        free = plans.no_takebacks(plans.turned(w.board, me), me, them, w._plan_memo)   # backs")
        w._takebacks = dict(free)
        squares_ = {v[0] for v in free.values()}
        at = {sq: o for o, sq in w.where.items() if sq is not None and o.startswith(theirs_) and sq in squares_}
    else:
        at = {sq: o for o, sq in w.where.items() if sq is not None and o.startswith(theirs_)
              and w.shown.get(f"{o}_bearing") in ("hanging", "traded")}'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''            out[c] = (at[sq], w.shown.get(f"{at[sq]}_bearing"))'''
b = '''            if getattr(w, "takeback_read", False) and move.uci() not in w._takebacks:
                continue   # (this capture of that piece has a take-back: not the free one)
            out[c] = (at[sq], "no take backs" if getattr(w, "takeback_read", False) else w.shown.get(f"{at[sq]}_bearing"))'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''    pend_fresh = False'''
b = '''    takeback_read = False   # (their pieces the mind can take with no take backs: capturable(), plans.no_takebacks, 2026-11-22)
    pend_fresh = False'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)

p = "evidence_vs_random.py"
s = open(p, encoding="utf-8").read()
a = '''"held_state_no_loss": True, "world.pend_fresh": True}'''
b = '''"held_state_no_loss": True, "world.pend_fresh": True,
                "world.takeback_read": True}'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)
print("patched")
