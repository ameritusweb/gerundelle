"""One-off patch to calm_sov.py (2026-11-23; the user: "both" — a general composition operator instead of my list of composing pairs,
and the missing parts of pins and chains written by the world). Run once: python -X utf8 calm_sov_patch2.py"""
p = "calm_sov.py"
s = open(p, encoding="utf-8").read()

# 1. the world writes the missing parts: a pin's rear piece (part of the pin), a chain's checking square (enables the chain)
a = '''    for pl in live:
        und.add(f"piece:{pl.rsplit(':', 1)[1]}", "part_of", pl, "seen")   # (the plan's object: the piece on its square)'''
b = '''    for pl in live:
        und.add(f"piece:{pl.rsplit(':', 1)[1]}", "part_of", pl, "seen")   # (the plan's object: the piece on its square)
    for pl in live:   # a pin's other part: the piece of mine behind the pinned one, on a line of theirs through it (the user, "both")
        if pl.split(":")[1] != "pin":
            continue
        q = chess.parse_square(pl.rsplit(":", 1)[1])
        for sq, p in b.piece_map().items():
            if p.color != me and p.piece_type in (chess.BISHOP, chess.ROOK, chess.QUEEN) and q in b.attacks(sq):
                ray = chess.SquareSet(chess.ray(sq, q))
                behind = [x for x in ray if x not in chess.SquareSet(chess.between(sq, q)) and x not in (sq, q)
                          and chess.square_distance(sq, x) > chess.square_distance(sq, q)]
                for x in sorted(behind, key=lambda x: chess.square_distance(q, x)):
                    if b.piece_at(x):
                        if b.piece_at(x).color == me:
                            und.add(f"piece:{chess.square_name(x)}", "part_of", pl, "seen")
                        break
    them_board = b.copy()   # a chain's checking square: a check of theirs after which they take the chain's object whatever I answer
    them_board.turn = not me
    them_board.ep_square = None
    if not them_board.is_check():
        wb_t = rustboard.WarpBoard.from_fen(them_board.fen())
        for c in them_board.legal_moves:
            if not them_board.gives_check(c):
                continue
            b4 = them_board.copy()
            b4.push(c)
            try:
                got = plans.enabled(rustboard.WarpBoard.from_fen(b4.fen()), not me, me, {})
            except Exception:
                continue
            for t in got:
                pl = f"plan:via:{chess.square_name(t)}"
                if pl in live:
                    und.add(f"square:{chess.square_name(c.to_square)}", "enables", pl, "seen")'''
assert s.count(a) == 1
s = s.replace(a, b)

# 2. the moves' neutralising relations, written only where they hold (conditions in perception): frees, secures, guards
a = '''        for pl in live:   # defends (status transfer): the plan's object, not defended before, defended after
            t = chess.parse_square(pl.rsplit(":", 1)[1])
            t1 = m.to_square if t == m.from_square else t
            if b3.piece_at(t1) and b3.piece_at(t1).color == me and not b.attackers(me, t) and b3.attackers(me, t1):
                und.add(mv, "defends", f"piece:{chess.square_name(t1)}", "seen")'''
b = '''        if not b3.attackers(not me, m.to_square):   # frees (status transfer): the piece it moves lands where they don't press it
            und.add(mv, "frees", f"piece:{chess.square_name(m.from_square)}", "seen")
        for pl in live:   # secures (status transfer, conditioned): the plan's object defended enough after — as many defenders as
            t = chess.parse_square(pl.rsplit(":", 1)[1])   # attackers, and no attacker cheaper than it
            t1 = m.to_square if t == m.from_square else t
            pc = b3.piece_at(t1)
            if pc and pc.color == me and t1 != m.to_square:
                att, dfn = b3.attackers(not me, t1), b3.attackers(me, t1)
                cheap = any(VAL_.get(b3.piece_type_at(x), 0) < VAL_.get(pc.piece_type, 0) for x in att)
                if len(dfn) >= len(att) and not cheap and not (len(b.attackers(me, t)) >= len(b.attackers(not me, t))):
                    und.add(mv, "secures", f"piece:{chess.square_name(t1)}", "seen")
        for c_ in [c for c in und.rel if c.startswith("square:")]:   # guards (relation-to): it covers or occupies a square a chain needs
            sq_ = chess.parse_square(c_.split(":", 1)[1])
            if m.to_square == sq_ or (sq_ in b3.attacks(m.to_square) and not b.attackers(me, sq_)):
                und.add(mv, "guards", c_, "seen")'''
assert s.count(a) == 1
s = s.replace(a, b)

# 3. the general composition: any neutralising relation of the move's onto x, with any relation by which x supports a plan
i = s.index("def compose(und, mv, m, fen):")
j = s.index("VAL_ = {chess.PAWN")
s = s[:i] + '''NEUTRALISES = ("takes", "frees", "secures", "blocks", "exchanges", "guards")   # (a move's relations that neutralise what they're about)
SUPPORTS = ("enables", "part_of")                                               # (the relations by which something supports a plan)


def compose(und, mv, m, fen):
    """The composition operator, general (the user, 2026-11-23, "both": first a list of composing pairs, mine): any relation by which
    the move neutralises x, with any relation by which x supports a plan P  =>  the move prevents P (worked)."""
    prevented = set()
    for (r, x), e in list(und.rel.get(mv, {}).items()):
        if r not in NEUTRALISES:
            continue
        for (r2, p), e2 in und.rel.get(x, {}).items():
            if r2 in SUPPORTS:
                prevented.add(p)
    for p in prevented:
        und.add(mv, "prevents", p, "worked")
    return prevented


''' + s[j:]
# VAL_ must exist before write_moves uses it: move its definition to the top
s = s.replace('''VAL_ = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}


''', "", 1)
s = s.replace('''LIVE = ("piece",''', '''VAL_ = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}
LIVE = ("piece",''', 1)
open(p, "w", encoding="utf-8").write(s)
print("patched")
