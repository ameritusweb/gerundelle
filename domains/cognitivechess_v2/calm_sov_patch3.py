"""One-off patch to calm_sov.py (2026-11-23; the user: "yes, add both"): conditions on the perceived exchanges and guards (written only
where they hold), and the ledger's capture terms through "no take backs" — a free capture a gain, a capture won back for more a loss.
Run once: python -X utf8 calm_sov_patch3.py"""
p = "calm_sov.py"
s = open(p, encoding="utf-8").read()

a = '''        if any(r.to_square == m.to_square for r in b.legal_moves if b.is_capture(r)):   # (they can take it back at once)
            und.add(mv, "exchanges", f"piece:{chess.square_name(m.from_square)}", "seen")   # (the moved piece by its square of'''
b = '''        recap = [r for r in b.legal_moves if b.is_capture(r) and r.to_square == m.to_square]
        mover_v = VAL_.get(b.piece_type_at(m.to_square), 0)
        took_v = VAL_.get(chess.Board(fen).piece_type_at(m.to_square), 0) if chess.Board(fen).is_capture(m) else 0
        holds = recap and (took_v >= mover_v or (b.attackers(me, m.to_square)
                                                  and min(VAL_.get(b.piece_type_at(r.from_square), 0) for r in recap) >= mover_v))
        if holds:   # (an exchange that holds: it took as much, or it's defended and their cheapest taker is worth as much: the condition)
            und.add(mv, "exchanges", f"piece:{chess.square_name(m.from_square)}", "seen")   # (the moved piece by its square of'''
assert s.count(a) == 1
s = s.replace(a, b)

a = '''            if m.to_square == sq_ or (sq_ in b3.attacks(m.to_square) and not b.attackers(me, sq_)):
                und.add(mv, "guards", c_, "seen")'''
b = '''            covered = m.to_square == sq_ or (sq_ in b3.attacks(m.to_square) and not b.attackers(me, sq_))
            if covered and (m.to_square == sq_ or len(b3.attackers(me, sq_)) >= len(b3.attackers(not me, sq_))):
                und.add(mv, "guards", c_, "seen")   # (guarded enough: as many of mine bear on it as of theirs — the condition)'''
assert s.count(a) == 1
s = s.replace(a, b)

a = '''        out[mv.uci()] = (None, loss)
    return out'''
b = '''        if wld.board.pieces[mv.final_square] and bool(wld.board.colors[mv.final_square]) != bool(wld.me):   # a capture: through "no
            them_ = not bool(wld.me)                                                                          # take backs" (plans.win_back)
            base = plans.turned(wld.board, bool(wld.me))
            after = plans._after(base, mv)
            took = plans.TAKE_VALUE.get(wld.board.pieces[mv.final_square], 0)
            back = plans.win_back(after, them_, bool(wld.me), wld._plan_memo)
            if back < took:   # free: a gain of the piece taken, at its weight
                loss -= wld.piece_weight(wld.board.pieces[mv.final_square], them_, mv.final_square)
            elif back > took:   # won back for more: the moved piece lost, less what it took
                loss += max(0, wld.piece_weight(wld.board.pieces[mv.from_square], bool(wld.me), mv.final_square)
                            - wld.piece_weight(wld.board.pieces[mv.final_square], them_, mv.final_square))
        out[mv.uci()] = (None, loss)
    return out'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)
print("patched")
