"""Territory readings for one side of a chess position (STYLE.md), from python-chess bitboards. Each reading is a count; a move's
features are the change in every reading from the mover's side (after minus before). Names and groups below; nothing is valued here
(weights come from the fit)."""
import chess

KINDS = (chess.PAWN, chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN)
KIND_NAME = {chess.PAWN: "P", chess.KNIGHT: "N", chess.BISHOP: "B", chess.ROOK: "R", chess.QUEEN: "Q"}
CENTER = chess.BB_D4 | chess.BB_D5 | chess.BB_E4 | chess.BB_E5
HALF = {chess.WHITE: chess.BB_RANK_5 | chess.BB_RANK_6 | chess.BB_RANK_7 | chess.BB_RANK_8,   # the opponent's half, for each side
        chess.BLACK: chess.BB_RANK_1 | chess.BB_RANK_2 | chess.BB_RANK_3 | chess.BB_RANK_4}
MINOR_HOME = {chess.WHITE: chess.BB_B1 | chess.BB_G1 | chess.BB_C1 | chess.BB_F1,
              chess.BLACK: chess.BB_B8 | chess.BB_G8 | chess.BB_C8 | chess.BB_F8}

FEATURES = ([f"mat_{KIND_NAME[k]}_mine" for k in KINDS] + [f"mat_{KIND_NAME[k]}_theirs" for k in KINDS] +
            ["hanging_mine", "pressed_mine", "hanging_theirs", "pressed_theirs",
             "center_mine", "center_shared", "center_theirs",
             "space_mine", "space_shared",
             "kingzone_safe", "kingzone_guarded", "kingzone_exposed",
             "theirking_pressed",
             "developed", "castled", "castle_rights",
             "mobility_mine", "mobility_theirs",
             "passed_mine", "passed_theirs", "passed_advance",
             "isolated_mine", "doubled_mine",
             "heavy_open_file",
             "check_given"])
GROUPS = {
    "material": [f for f in FEATURES if f.startswith("mat_")],
    "safety": ["hanging_mine", "pressed_mine", "hanging_theirs", "pressed_theirs"],
    "center": ["center_mine", "center_shared", "center_theirs"],
    "space": ["space_mine", "space_shared"],
    "king_safety": ["kingzone_safe", "kingzone_guarded", "kingzone_exposed"],
    "king_attack": ["theirking_pressed"],
    "development": ["developed", "castled", "castle_rights"],
    "mobility": ["mobility_mine", "mobility_theirs"],
    "passed_pawns": ["passed_mine", "passed_theirs", "passed_advance"],
    "structure": ["isolated_mine", "doubled_mine"],
    "files": ["heavy_open_file"],
    "check": ["check_given"],
}
INDEX = {f: i for i, f in enumerate(FEATURES)}
pop = chess.popcount


def pressure(board, colour):
    """(the union of squares a side's pieces attack, the sum of their attack counts)."""
    mask, total = 0, 0
    for sq in chess.scan_forward(board.occupied_co[colour]):
        a = board.attacks_mask(sq)
        mask |= a
        total += pop(a)
    return mask, total


def passed(board, colour):
    """(passed pawns of a side, the sum of their ranks advanced)."""
    n, adv = 0, 0
    theirs = board.pieces_mask(chess.PAWN, not colour)
    for sq in chess.scan_forward(board.pieces_mask(chess.PAWN, colour)):
        f, r = chess.square_file(sq), chess.square_rank(sq)
        files = 0
        for ff in (f - 1, f, f + 1):
            if 0 <= ff < 8:
                files |= chess.BB_FILES[ff]
        ahead = 0
        for rr in (range(r + 1, 8) if colour == chess.WHITE else range(0, r)):
            ahead |= chess.BB_RANKS[rr]
        if not (theirs & files & ahead):
            n += 1
            adv += r if colour == chess.WHITE else 7 - r
    return n, adv


def readings(board, side):
    """The readings for `side` on `board` (whoever is to move). -> list of counts, in FEATURES order."""
    other = not side
    mine_mask, mine_total = pressure(board, side)
    their_mask, their_total = pressure(board, other)
    out = [pop(board.pieces_mask(k, side)) for k in KINDS] + [pop(board.pieces_mask(k, other)) for k in KINDS]
    my_pieces = board.occupied_co[side] & ~board.pieces_mask(chess.KING, side)
    their_pieces = board.occupied_co[other] & ~board.pieces_mask(chess.KING, other)
    out += [pop(my_pieces & their_mask & ~mine_mask), pop(my_pieces & their_mask & mine_mask),
            pop(their_pieces & mine_mask & ~their_mask), pop(their_pieces & mine_mask & their_mask)]
    out += [pop(CENTER & mine_mask & ~their_mask), pop(CENTER & mine_mask & their_mask), pop(CENTER & their_mask & ~mine_mask)]
    out += [pop(HALF[side] & mine_mask & ~their_mask), pop(HALF[side] & mine_mask & their_mask)]
    k = board.king(side)
    zone = chess.BB_KING_ATTACKS[k] if k is not None else 0
    guard = 0   # the king's squares guarded by my pieces other than the king (first the king's own reach counted, so every square of
    for sq in chess.scan_forward(board.occupied_co[side] & ~board.pieces_mask(chess.KING, side)):   # the zone read guarded and
        guard |= board.attacks_mask(sq)                                                            # "exposed" never once changed)
    out += [pop(zone & ~their_mask), pop(zone & their_mask & guard), pop(zone & their_mask & ~guard)]
    tk = board.king(other)
    out += [pop((chess.BB_KING_ATTACKS[tk] if tk is not None else 0) & mine_mask)]
    minors = board.pieces_mask(chess.KNIGHT, side) | board.pieces_mask(chess.BISHOP, side)
    castled = int(k is not None and k in ((chess.G1, chess.C1) if side == chess.WHITE else (chess.G8, chess.C8)))
    out += [pop(minors & ~MINOR_HOME[side]), castled,
            int(board.has_kingside_castling_rights(side)) + int(board.has_queenside_castling_rights(side))]
    out += [mine_total, their_total]
    pm, adv = passed(board, side)
    pt, _ = passed(board, other)
    out += [pm, pt, adv]
    my_pawns = board.pieces_mask(chess.PAWN, side)
    iso, dbl = 0, 0
    for f in range(8):
        n = pop(my_pawns & chess.BB_FILES[f])
        if n:
            neigh = (chess.BB_FILES[f - 1] if f > 0 else 0) | (chess.BB_FILES[f + 1] if f < 7 else 0)
            if not (my_pawns & neigh):
                iso += n
            if n > 1:
                dbl += n - 1
    out += [iso, dbl]
    heavy = board.pieces_mask(chess.ROOK, side) | board.pieces_mask(chess.QUEEN, side)
    open_files = sum(1 for f in range(8) if heavy & chess.BB_FILES[f] and not (my_pawns & chess.BB_FILES[f]))
    out += [open_files]
    out += [int(tk is not None and board.is_attacked_by(side, tk))]
    return out


def move_features(board):
    """For the side to move: (the legal moves, each one's change in the readings: after minus before)."""
    side = board.turn
    before = readings(board, side)
    moves, rows = [], []
    for m in board.legal_moves:
        board.push(m)
        after = readings(board, side)
        board.pop()
        moves.append(m)
        rows.append([a - b for a, b in zip(after, before)])
    return moves, rows
