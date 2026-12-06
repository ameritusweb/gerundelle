"""One-off patch to calm_sov.py (2026-11-23; the user: "YES", to adding defends and blocks, weighing plans by what they'd win, and the
pasted idea of the SOV reporting its own unfunded slots — plans the board shows gone that no composition accounts for — as the shape of
a missing gerund). Run once: python -X utf8 calm_sov_patch.py"""
p = "calm_sov.py"
s = open(p, encoding="utf-8").read()

a = '''        for pl in after - live:
            und.add(mv, "causes", pl, "seen")
        actual[mv] = (live - after, after - live, m)
    return actual'''
b = '''        for pl in after - live:
            und.add(mv, "causes", pl, "seen")
        b3 = b.copy()
        b3.push(m)
        for pl in live:   # defends (status transfer): the plan's object, not defended before, defended after
            t = chess.parse_square(pl.rsplit(":", 1)[1])
            t1 = m.to_square if t == m.from_square else t
            if b3.piece_at(t1) and b3.piece_at(t1).color == me and not b.attackers(me, t) and b3.attackers(me, t1):
                und.add(mv, "defends", f"piece:{chess.square_name(t1)}", "seen")
        for (r_, pl), e_ in list(und.rel.get(f"piece:{chess.square_name(m.to_square)}", {}).items()):
            pass
        for c_, rels_ in list(und.rel.items()):   # blocks (relation-to): it lands between an enabler and its plan's object, on a line
            if not c_.startswith("piece:"):
                continue
            esq = chess.parse_square(c_.split(":", 1)[1])
            for (r_, pl), e_ in rels_.items():
                if r_ != "enables":
                    continue
                t = chess.parse_square(pl.rsplit(":", 1)[1])
                if m.to_square in chess.SquareSet(chess.between(esq, t)):
                    und.add(mv, "blocks", c_, "seen")
        actual[mv] = (live - after, after - live, m)
    return actual'''
assert s.count(a) == 1
s = s.replace(a, b)

a = '''    for p in prevented:
        und.add(mv, "prevents", p, "worked")
    return prevented'''
b = '''        if r == "defends":   # defends T, T part of P  =>  prevents P
            for (r2, p), e2 in und.rel.get(x, {}).items():
                if r2 == "part_of":
                    prevented.add(p)
        if r == "blocks":   # blocks E's line, E enables P  =>  prevents P
            for (r2, p), e2 in und.rel.get(x, {}).items():
                if r2 == "enables":
                    prevented.add(p)
    for p in prevented:
        und.add(mv, "prevents", p, "worked")
    return prevented


VAL_ = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}


def plan_weight(fen, pl):
    """What a plan would win: the piece on its square (1 where none)."""
    p_ = chess.Board(fen).piece_at(chess.parse_square(pl.rsplit(":", 1)[1]))
    return VAL_.get(p_.piece_type, 1) if p_ else 1


def hole(und, fen, mv, m, pl):
    """An unfunded slot: plan pl gone after move m with no composition accounting for it — its typed context, for the gap report:
    the plan's kind, the relations the move has, and what it does to the plan's enablers and object."""
    b = chess.Board(fen)
    me = b.turn
    kinds = sorted({r for (r, _), e in und.rel.get(mv, {}).items() if r != "causes"})
    ens = [chess.parse_square(c.split(":", 1)[1]) for c, rels in und.rel.items() if c.startswith("piece:") and ("enables", pl) in rels]
    t = chess.parse_square(pl.rsplit(":", 1)[1])
    b2 = b.copy()
    b2.push(m)
    feats = []
    if b2.is_check():
        feats.append("gives_check")
    if any(e in b2.attacks(m.to_square) for e in ens):
        feats.append("attacks_enabler")
    if any(b2.is_pinned(not me, e) for e in ens):
        feats.append("pins_enabler")
    if not ens:
        feats.append("no_enabler_known")
    if m.from_square == t:
        feats.append("moves_object")
    elif b2.piece_at(t) is None:
        feats.append("object_gone")
    if b.is_capture(m):
        feats.append("capture")
    if b2.attackers(me, m.to_square) and b.attackers(not me, m.to_square):
        feats.append("lands_contested")
    return (pl.split(":")[1], tuple(kinds), tuple(feats))'''
assert s.count(a) == 1
s = s.replace(a, b)

a = '''        for mv, (gone, new, m) in actual.items():
            prev = compose(und, mv, m, r["fen"])
            caused = {p for (rr, p), e in und.rel.get(mv, {}).items() if rr == "causes"}
            score[mv] = len(prev) - len(caused)
            if prev:
                res["precision"].append(len(prev & gone) / len(prev))'''
b = '''        for mv, (gone, new, m) in actual.items():
            prev = compose(und, mv, m, r["fen"])
            caused = {p for (rr, p), e in und.rel.get(mv, {}).items() if rr == "causes"}
            score[mv] = sum(plan_weight(r["fen"], p) for p in prev) - sum(plan_weight(r["fen"], p) for p in caused)   # (weighed: what
            if prev:                                                                                              #  each plan would win)
                res["precision"].append(len(prev & gone) / len(prev))
            if gone:
                res.setdefault("recall", []).append(len(prev & gone) / len(gone))
            for pl in gone - prev:   # the SOV's unfunded slots: plans gone that no composition accounts for
                holes[hole(und, r["fen"], mv, m, pl)] += 1'''
assert s.count(a) == 1
s = s.replace(a, b)

a = '''    rng = random.Random(0)'''
b = '''    rng = random.Random(0)
    from collections import Counter
    holes = Counter()'''
assert s.count(a) == 1
s = s.replace(a, b)

a = '''    print(f"  composition's precision (composed 'prevents' the board then shows gone): {st.mean(res['precision']):.0%}")'''
b = '''    print(f"  composition's precision (composed 'prevents' the board then shows gone): {st.mean(res['precision']):.0%}")
    print(f"  composition's recall (plans the board shows gone that a composition accounts for): {st.mean(res['recall']):.0%}")'''
assert s.count(a) == 1
s = s.replace(a, b)

a = '''if __name__ == "__main__":'''
b = '''def report_holes(holes, top=15):
    """The SOV's own gaps: the typed shapes of the prevents it can see happen but can't derive."""
    tot = sum(holes.values())
    print(f"\\nthe SOV's unfunded slots: {tot} plans gone with no composition accounting for them; the commonest shapes")
    print(f"  {'plan kind':9} {'the move is seen to':38} {'what it does':48} {'count':>6}")
    for (k, rels, feats), n in holes.most_common(top):
        print(f"  {k:9} {', '.join(rels):38} {', '.join(feats):48} {n:>6}")
    by_feat = Counter()
    for (k, rels, feats), n in holes.items():
        for f in feats:
            by_feat[f] += n
    print("  by feature: " + ", ".join(f"{f} {n / tot:.0%}" for f, n in by_feat.most_common()))


if __name__ == "__main__":'''
assert s.count(a) == 1
s = s.replace(a, b)

a = '''    if res["factored_good"]:'''
b = '''    report_holes(holes)
    if res["factored_good"]:'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)
print("patched")
