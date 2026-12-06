"""judge_world.py: what a switch's part acts on (the user, 2026-11-27: "is that something the Gerundelle parent mind judge could figure
out?", "so, fix it so it's able to" — the tempo conflation: a tempo plan on a pawn and on a piece read alike). For each candidate, the
effects behind each switch's part of its felt value — a plan on a square (plan_<kind>_<square>_...) or a piece's bearing
(<colour>_<type>_<square>_bearing_...) — are read for what they act on: the piece standing on the plan's square once the move is made
(empty if none), or the bearing's piece. A new reading a slot, slot_<k>_<switch>_on: acting_on_<kinds> (a doing; several joined by +).
Nothing else changes: the readings that set two slots apart already condition what the judge learns (assumption_breaks: resource:...)."""
import os

p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "judge_world.py")
s = open(p, encoding="utf-8").read()


def rep(a, b):
    global s
    assert s.count(a) == 1, a[:80]
    s = s.replace(a, b)


rep('''def felt_parts(f):''', '''_ON_MEMO = {}
_PLAN_SQ = __import__("re").compile(r"^plan_[a-z]+_([a-h][1-8])_")
_BEARING = __import__("re").compile(r"^(white|black)_(pawn|knight|bishop|rook|queen|king)_[a-h][1-8]_bearing_")


def acted_on(fen, u, effect):
    """what an effect behind a candidate's felt value acts on: the piece on a plan's square once the move u is made ("empty" if none),
    a bearing's piece; None for an effect that names neither"""
    m = _BEARING.match(effect)
    if m:
        return m.group(2)
    m = _PLAN_SQ.match(effect)
    if not m:
        return None
    key = (fen, u, m.group(1))
    if key not in _ON_MEMO:
        import chess
        b = chess.Board(fen)
        try:
            mv = chess.Move.from_uci(u)
            if mv in b.legal_moves:
                b.push(mv)
        except ValueError:
            pass
        pc = b.piece_at(chess.parse_square(m.group(1)))
        _ON_MEMO[key] = chess.piece_name(pc.piece_type) if pc else "empty"
    return _ON_MEMO[key]


def felt_on(f, fen, u):
    """{switch: the kinds its part of the move's felt value acts on} (acted_on), over the felt value's lost and brought-back parts"""
    out = {}
    for part in ("lost", "back"):
        for e in (f.get(part) or {}):
            k = acted_on(fen, u, e)
            if k is not None:
                out.setdefault(switch_of(e), set()).add(k)
    return out


def felt_parts(f):''')
rep('''    info = {u: dict(first=0, second=0, ranks=[], better=0, worse=0, bound=False, committed=False, switch={}) for u in cands}''',
    '''    info = {u: dict(first=0, second=0, ranks=[], better=0, worse=0, bound=False, committed=False, switch={}, switch_on={})
            for u in cands}''')
rep('''                cur = info[u]["switch"].get(sw)
                info[u]["switch"][sw] = "deciding" if dec or cur == "deciding" else "involved"''',
    '''                cur = info[u]["switch"].get(sw)
                info[u]["switch"][sw] = "deciding" if dec or cur == "deciding" else "involved"
            for sw, kinds in felt_on(felt[u], sf["fen"], u).items():   # (what each switch's part acts on)
                info[u]["switch_on"].setdefault(sw, set()).update(kinds)''')
rep('''            for sw, st in x["switch"].items():   # (the switches its bid rested on: involved or deciding; one not shown is absent)
                out[f"slot_{k}_{sw}"] = st''', '''            for sw, st in x["switch"].items():   # (the switches its bid rested on: involved or deciding; one not shown is absent)
                out[f"slot_{k}_{sw}"] = st
                on = x.get("switch_on", {}).get(sw)
                if on:   # (what that part acts on: a tempo plan on a pawn reads apart from one on a piece)
                    out[f"slot_{k}_{sw}_on"] = "acting_on_" + "+".join(sorted(on))''')
open(p, "w", encoding="utf-8").write(s)
print("ok")
