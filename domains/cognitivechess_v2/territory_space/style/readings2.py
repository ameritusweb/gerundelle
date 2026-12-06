"""Granular territory readings (the user, 2026-11-18: "be more granular"; "some territory is seen more foundational than others ... once
some territory is acquired, then other territory is built on top"). From the mover's side, Black's board mirrored (squares mean the same
for both colours). A move's features: the change in every granular reading, the change in the coarse readings (readings.py), and the
coarse change gated by each foundation held before the move (builds on: B's value given A held).

Blocks (my readings, for the user to change):
  occ_<kind>_<sq>      my piece of a kind on a square (6 x 64)
  ctl_<state>_<sq>     a square's control: mine only, shared, theirs only (3 x 64)
  mat_<kind>_<side>    material by kind (5 x 2)
  out_<kind>_<side>    pieces of a kind outnumbered: attackers more than defenders (count) (5 x 2)
  hang_<kind>_mine, pressed_<kind>_mine, hang_<kind>_theirs   safety by kind (5 x 3)
  mob_<kind>_mine, mob_theirs   squares reached, by kind (6 + 1)
  kz_<dir>_<state>     my king's eight squares by direction: safe, guarded (by pieces other than the king), exposed (8 x 3)
  tkz_<dir>            their king's eight squares I press (8)
  passed_<file>, isolated_<file>, doubled_<file>, passed_theirs   pawns by file (8 x 3 + 1)
  developed, castled, castle_rights, check   (4)
  coarse_<reading>     the 34 coarse readings (readings.py)
  gate_<foundation>__<reading>   the coarse readings' change, when the foundation was held before the move (5 x 34)
Foundations: castled; developed (all four minor pieces off their squares); king_safe (no square of my king's zone exposed); center
(at least two of d4 d5 e4 e5 mine only); material_level (my piece count at least theirs, by kind summed)."""
import chess

from readings import FEATURES as COARSE, readings as coarse_readings

KINDS6 = (chess.PAWN, chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN, chess.KING)
KINDS5 = KINDS6[:5]
KN = {chess.PAWN: "P", chess.KNIGHT: "N", chess.BISHOP: "B", chess.ROOK: "R", chess.QUEEN: "Q", chess.KING: "K"}
DIRS = {"n": 8, "ne": 9, "e": 1, "se": -7, "s": -8, "sw": -9, "w": -1, "nw": 7}
CENTER = (chess.D4, chess.D5, chess.E4, chess.E5)
FOUNDATIONS = ("castled", "developed", "king_safe", "center", "material_level")

NAMES = ([f"occ_{KN[k]}_{chess.square_name(s)}" for k in KINDS6 for s in chess.SQUARES] +
         [f"ctl_{st}_{chess.square_name(s)}" for st in ("mine", "shared", "theirs") for s in chess.SQUARES] +
         [f"mat_{KN[k]}_{sd}" for sd in ("mine", "theirs") for k in KINDS5] +
         [f"out_{KN[k]}_{sd}" for sd in ("mine", "theirs") for k in KINDS5] +
         [f"{w}_{KN[k]}_{sd}" for w, sd in (("hang", "mine"), ("pressed", "mine"), ("hang", "theirs")) for k in KINDS5] +
         [f"mob_{KN[k]}_mine" for k in KINDS6] + ["mob_theirs"] +
         [f"kz_{d}_{st}" for d in DIRS for st in ("safe", "guarded", "exposed")] + [f"tkz_{d}" for d in DIRS] +
         [f"passed_{f}" for f in "abcdefgh"] + [f"isolated_{f}" for f in "abcdefgh"] + [f"doubled_{f}" for f in "abcdefgh"] +
         ["passed_theirs", "developed", "castled", "castle_rights", "check"])
N_GRAN = len(NAMES)
NAMES += [f"coarse_{c}" for c in COARSE]
NAMES += [f"gate_{g}__{c}" for g in FOUNDATIONS for c in COARSE]
INDEX = {n: i for i, n in enumerate(NAMES)}
BLOCKS = {
    "placement": [n for n in NAMES if n.startswith("occ_")],
    "control": [n for n in NAMES if n.startswith("ctl_")],
    "material": [n for n in NAMES if n.startswith("mat_")],
    "count": [n for n in NAMES if n.startswith("out_")],
    "safety": [n for n in NAMES if n.startswith(("hang_", "pressed_"))],
    "mobility": [n for n in NAMES if n.startswith("mob_")],
    "king": [n for n in NAMES if n.startswith(("kz_", "tkz_"))],
    "pawns": [n for n in NAMES if n.startswith(("passed_", "isolated_", "doubled_"))],
    "development": ["developed", "castled", "castle_rights", "check"],
    "coarse": [n for n in NAMES if n.startswith("coarse_")],
}
for g in FOUNDATIONS:
    BLOCKS[f"builds_on_{g}"] = [n for n in NAMES if n.startswith(f"gate_{g}__")]
MINOR_HOME = {chess.WHITE: (chess.B1, chess.G1, chess.C1, chess.F1), chess.BLACK: (chess.B8, chess.G8, chess.C8, chess.F8)}


def rel(sq, side):
    """A square as the side sees it (Black's board mirrored)."""
    return sq if side == chess.WHITE else chess.square_mirror(sq)


def granular(board, side):
    other = not side
    v = [0] * N_GRAN
    att = {side: [0] * 64, other: [0] * 64}
    guard_no_king = [0] * 64
    mob = {k: 0 for k in KINDS6}
    mob_t = 0
    for colour in (side, other):
        for sq in chess.scan_forward(board.occupied_co[colour]):
            a = board.attacks_mask(sq)
            kind = board.piece_type_at(sq)
            for t in chess.scan_forward(a):
                att[colour][t] += 1
                if colour == side and kind != chess.KING:
                    guard_no_king[t] += 1
            if colour == side:
                mob[kind] += chess.popcount(a)
                v[KINDS6.index(kind) * 64 + rel(sq, side)] = 1
            else:
                mob_t += chess.popcount(a)
    base = 384
    for sq in chess.SQUARES:
        m, t = att[side][sq] > 0, att[other][sq] > 0
        r = rel(sq, side)
        if m and not t:
            v[base + r] = 1
        elif m and t:
            v[base + 64 + r] = 1
        elif t:
            v[base + 128 + r] = 1
    i = base + 192
    for sd in (side, other):
        for k in KINDS5:
            v[i] = chess.popcount(board.pieces_mask(k, sd))
            i += 1
    for sd in (side, other):
        od = not sd
        for k in KINDS5:
            v[i] = sum(1 for sq in chess.scan_forward(board.pieces_mask(k, sd)) if att[od][sq] > att[sd][sq])
            i += 1
    for k in KINDS5:   # hanging mine
        v[i] = sum(1 for sq in chess.scan_forward(board.pieces_mask(k, side)) if att[other][sq] and not att[side][sq]); i += 1
    for k in KINDS5:   # pressed mine
        v[i] = sum(1 for sq in chess.scan_forward(board.pieces_mask(k, side)) if att[other][sq] and att[side][sq]); i += 1
    for k in KINDS5:   # hanging theirs
        v[i] = sum(1 for sq in chess.scan_forward(board.pieces_mask(k, other)) if att[side][sq] and not att[other][sq]); i += 1
    for k in KINDS6:
        v[i] = mob[k]; i += 1
    v[i] = mob_t; i += 1
    k_ = board.king(side)
    for d, step in DIRS.items():
        st = None
        if k_ is not None:
            r_ = rel(k_, side) + step
            if 0 <= r_ < 64 and abs(chess.square_file(r_) - chess.square_file(rel(k_, side))) <= 1:
                sq = rel(r_, side)
                st = "safe" if not att[other][sq] else ("guarded" if guard_no_king[sq] else "exposed")
        for s_ in ("safe", "guarded", "exposed"):
            v[i] = int(st == s_); i += 1
    tk = board.king(other)
    for d, step in DIRS.items():
        val = 0
        if tk is not None:
            r_ = rel(tk, side) + step
            if 0 <= r_ < 64 and abs(chess.square_file(r_) - chess.square_file(rel(tk, side))) <= 1:
                val = int(att[side][rel(r_, side)] > 0)
        v[i] = val; i += 1
    mine_p, their_p = board.pieces_mask(chess.PAWN, side), board.pieces_mask(chess.PAWN, other)
    passed_files, iso, dbl = [0] * 8, [0] * 8, [0] * 8
    for f in range(8):
        n = chess.popcount(mine_p & chess.BB_FILES[f])
        neigh = (chess.BB_FILES[f - 1] if f > 0 else 0) | (chess.BB_FILES[f + 1] if f < 7 else 0)
        if n and not (mine_p & neigh):
            iso[f] = n
        if n > 1:
            dbl[f] = n - 1
    for sq in chess.scan_forward(mine_p):
        f, r = chess.square_file(sq), chess.square_rank(sq)
        files = chess.BB_FILES[f] | (chess.BB_FILES[f - 1] if f > 0 else 0) | (chess.BB_FILES[f + 1] if f < 7 else 0)
        ahead = 0
        for rr in (range(r + 1, 8) if side == chess.WHITE else range(0, r)):
            ahead |= chess.BB_RANKS[rr]
        if not (their_p & files & ahead):
            passed_files[f] += 1
    theirs_passed = 0
    for sq in chess.scan_forward(their_p):
        f, r = chess.square_file(sq), chess.square_rank(sq)
        files = chess.BB_FILES[f] | (chess.BB_FILES[f - 1] if f > 0 else 0) | (chess.BB_FILES[f + 1] if f < 7 else 0)
        ahead = 0
        for rr in (range(r + 1, 8) if other == chess.WHITE else range(0, r)):
            ahead |= chess.BB_RANKS[rr]
        if not (mine_p & files & ahead):
            theirs_passed += 1
    for arr in (passed_files, iso, dbl):
        for x in arr:
            v[i] = x; i += 1
    v[i] = theirs_passed; i += 1
    v[i] = sum(1 for sq in MINOR_HOME[side] if board.piece_at(sq) is None or board.piece_at(sq).color != side
               or board.piece_type_at(sq) not in (chess.KNIGHT, chess.BISHOP)); i += 1
    v[i] = int(k_ is not None and k_ in ((chess.G1, chess.C1) if side == chess.WHITE else (chess.G8, chess.C8))); i += 1
    v[i] = int(board.has_kingside_castling_rights(side)) + int(board.has_queenside_castling_rights(side)); i += 1
    v[i] = int(tk is not None and att[side][tk] > 0); i += 1
    return v


def foundations(board, side):
    """Which foundations are held, before the move."""
    other = not side
    k_ = board.king(side)
    castled = k_ is not None and k_ in ((chess.G1, chess.C1) if side == chess.WHITE else (chess.G8, chess.C8))
    developed = all(board.piece_at(sq) is None or board.piece_at(sq).color != side or board.piece_type_at(sq) not in (chess.KNIGHT, chess.BISHOP)
                    for sq in MINOR_HOME[side])
    exposed = False
    if k_ is not None:
        for sq in chess.scan_forward(chess.BB_KING_ATTACKS[k_]):
            if board.is_attacked_by(other, sq) and not any(board.piece_type_at(a) != chess.KING for a in board.attackers(side, sq)):
                exposed = True
                break
    center = sum(1 for sq in CENTER if board.is_attacked_by(side, sq) and not board.is_attacked_by(other, sq)) >= 2
    mine = sum(chess.popcount(board.pieces_mask(k, side)) for k in KINDS5)
    theirs = sum(chess.popcount(board.pieces_mask(k, other)) for k in KINDS5)
    return (castled, developed, not exposed, center, mine >= theirs)


def move_rows(board):
    """For the side to move: (legal moves, each move's sparse feature change as {index: value})."""
    side = board.turn
    g0, c0 = granular(board, side), coarse_readings(board, side)
    held = foundations(board, side)
    moves, rows = [], []
    nc = len(COARSE)
    for m in board.legal_moves:
        board.push(m)
        g1, c1 = granular(board, side), coarse_readings(board, side)
        board.pop()
        row = {j: g1[j] - g0[j] for j in range(N_GRAN) if g1[j] != g0[j]}
        dc = [c1[j] - c0[j] for j in range(nc)]
        for j, d in enumerate(dc):
            if d:
                row[N_GRAN + j] = d
                for gi, h in enumerate(held):
                    if h:
                        row[N_GRAN + nc + gi * nc + j] = d
        moves.append(m)
        rows.append(row)
    return moves, rows
