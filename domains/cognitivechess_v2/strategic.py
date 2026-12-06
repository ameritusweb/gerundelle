"""Strategic territory from the experts' profiles (territory_space/style/PROFILES.md; the user, 2026-11-18: "yes, continue"): center
regions, the king's zone, development and castling, each read off the board from the seat's side, held / contested / lost, weighted by
the mind's territory profile, and the center counted only once the profile's foundations are held (builds on).

Regions (Black's board mirrored, as the profiles were read):
  center_<region>   core (d4 d5 e4 e5), ring (c3-f3, c6-f6, c4 c5 f4 f5), queen/king flank (files a-b / g-h) in my half or theirs, the middle
                    files' rest in each half. Doing: mine (more of its squares pressed by me only than by them only), even, theirs.
                    Only the profile's center regions are territory (the others aren't read).
  kingzone_<dir>    each of the eight squares around my king: safe (unpressed), guarded (pressed, guarded by a piece other than the
                    king), exposed (pressed, unguarded), none (off the board).
  dev_<square>      each minor piece's starting square (b1 c1 f1 g1, from my side): developed (no minor piece of mine there), home.
  castling          castled (king on g1/c1, my side), rights (not castled, a right left), lost.
Levels: held at mine / safe / none / developed / castled; contested at even / guarded / rights; lost at theirs / exposed / home / lost.
Foundations (read on the board): material_level (my piece count at least theirs), king_safe (no square of my king's zone exposed),
developed (all four minor pieces off their squares). Weights (region_weight): the profile's center weights; king zone, its king_zone
weight per square; development, half its development weight per piece and half for castling (my readings, for the user to change)."""
from rustboard import square_file, square_rank

WHITE, BLACK = True, False
CORE = {"d4", "d5", "e4", "e5"}
RING = {"c3", "d3", "e3", "f3", "c6", "d6", "e6", "f6", "c4", "c5", "f4", "f5"}
DIRS = {"n": (0, 1), "ne": (1, 1), "e": (1, 0), "se": (1, -1), "s": (0, -1), "sw": (-1, -1), "w": (-1, 0), "nw": (-1, 1)}
MINOR_HOMES = ("b1", "c1", "f1", "g1")
PREFIXES = ("center_", "kingzone_", "dev_", "castling", "promo_", "pawns_")
PROMOTION_STEP = 4.0   # (what a pawn step against a lone king weighs: measured 2026-11-24 on the play app's Leela game, 68...-71...: at 1 and 2
#   the rook and bishops shuffled (Rg7 Rg2 Rg7 Bh2), at 3 Rg2+, at 4 a pawn push at each of the four, b5 f5 f5 b5)
DEFAULT_PROFILE = dict(name="default", foundations=[], center={"core": 1.0, "ring": 1.0},
                       weights=dict(king_zone=1.0, development=2.0))   # (a mind with no expert's profile: the core and ring, equal weights)


def sq_name(sq):
    return "abcdefgh"[square_file(sq)] + str(square_rank(sq) + 1)


def rel(sq, me):
    """A square as the seat sees it (Black's board mirrored)."""
    return sq if me == WHITE else sq ^ 56


def region_of(name):
    if name in CORE:
        return "core"
    if name in RING:
        return "ring"
    half = "own" if int(name[1]) <= 4 else "theirs"
    if name[0] in "ab":
        return f"queen_flank_{half}"
    if name[0] in "gh":
        return f"king_flank_{half}"
    return f"middle_{half}"


MATE_WEIGHT = 3.0   # (what gaining the win weighs in the felt reading, the profile's "mate" weight by default; the user, 2026-11-24: "Why doesn't
#   mating default to 3?")


def readings(board, me, press_me, press_them, profile, castled_done=None):
    """region object -> its doing, from the seat's side. press_*: square -> the squares pressing it (plans.press)."""
    out = {}
    center = (profile or DEFAULT_PROFILE).get("center", {})
    if center:
        counts = {}
        for sq in range(64):
            m, t = bool(press_me.get(sq)), bool(press_them.get(sq))
            if m == t:
                continue
            reg = region_of(sq_name(rel(sq, me)))
            if reg in center:
                c = counts.setdefault(reg, [0, 0])
                c[0 if m else 1] += 1
        for reg in center:
            mine, theirs = counts.get(reg, [0, 0])
            out[f"center_{reg}"] = "mine" if mine > theirs else "theirs" if theirs > mine else "even"
    king = next((sq for sq in range(64) if board.pieces[sq] == 6 and board.colors[sq] == me), None)
    for d, (df, dr) in DIRS.items():
        doing = "none"
        if king is not None:
            f, r = square_file(king) + df * (1 if me == WHITE else 1), square_rank(king) + dr * (1 if me == WHITE else -1)
            if 0 <= f < 8 and 0 <= r < 8:
                sq = r * 8 + f
                if not press_them.get(sq):
                    doing = "safe"
                else:
                    guards = [s for s in press_me.get(sq, ()) if s != king]
                    doing = "guarded" if guards else "exposed"
        out[f"kingzone_{d}"] = doing
    for home in MINOR_HOMES:
        f, r = "abcdefgh".index(home[0]), int(home[1]) - 1
        sq = rel(r * 8 + f, me)
        minor = board.pieces[sq] in (2, 3) and board.colors[sq] == me
        out[f"dev_{home}"] = "home" if minor else "developed"
    castled = king is not None and rel(king, me) in (6, 2)   # g1, c1 from the seat's side
    if castled_done is not None:   # (castled read from a castling made, not the king's square: first a king walked to c8 read as castled,
        castled = castled_done     #  +3.25, and 74...Kc8 beat the mating line; plansworld.castling_by_move)
    rights = board.castling_rights_for(me) if hasattr(board, "castling_rights_for") else None
    if castled:
        out["castling"] = "castled"
    else:
        fen_rights = board.to_fen().split()[2]
        has = any(c in fen_rights for c in ("KQ" if me == WHITE else "kq"))
        out["castling"] = "rights" if has else "lost"
    return out


def endgame_for(board, me):
    """The endgame from my side (the user, 2026-11-24: "the endgame means a king PLUS any piece of value below 2"): the opponent has no
    piece but its king and pieces worth less than 2 (its pawns)."""
    them = not me
    return not any(board.pieces[sq] in (2, 3, 4, 5) and board.colors[sq] == them for sq in range(64))


def promo_readings(board, me):
    """The pawns' way to promotion against a lone king (the user, 2026-11-24: "an endgame with only one king opponent is different";
    yes to "each step a pawn takes toward its promotion square is territory gained, the square it reaches held"). Read only while the
    opponent has nothing but its king: on each file with a pawn of mine, the squares of its path from my third rank to my seventh,
    promo_<square> -> reached (my most advanced pawn on the file has reached it or passed it) or ahead. The last rank isn't one: the
    pawn becomes a piece there. A file whose pawn is gone (taken, or promoted) is no longer read: its squares stay as last shown."""
    if not endgame_for(board, me):   # (the endgame: first a lone king only; the user's definition, 2026-11-24: their king and pawns)
        return {}
    top = {}   # file -> my most advanced pawn's rank, from my side (0..7)
    for sq in range(64):
        if board.pieces[sq] == 1 and board.colors[sq] == me:
            f, r = square_file(sq), square_rank(rel(sq, me))
            top[f] = max(top.get(f, -1), r)
    out = {}
    for f, r_top in top.items():
        for r in range(2, 7):   # (my third rank to my seventh)
            out[f"promo_{sq_name(rel(r * 8 + f, me))}"] = "reached" if r_top >= r else "ahead"
    return out


PAWN_WEIGHT = 1.0   # (what each file's pawn structure weighs, the profile's "pawn_structure" weight by default; my number, for the user)
PAWN_ORDER = ("doubled", "isolated", "backward", "passed", "chained", "plain")   # (a file's state: the worst of its pawns' first)


def pawn_readings(board, me):
    """The mind's pawn structure (the user, 2026-11-24: "little pawn structure", "sure"): each file with a pawn of mine, pawns_<file> ->
    doubled (two or more of my pawns on it: lost), isolated (no pawn of mine on a neighbouring file: lost), backward (the square ahead
    pressed by an enemy pawn and no pawn of mine on a neighbouring file level with it or behind to guard it: contested), passed (no enemy
    pawn ahead on its file or a neighbour: held), chained (guarded by a pawn of mine: held), plain (held). Read from my side."""
    them = not me
    mine = [(square_file(q), square_rank(rel(q, me))) for q in range(64) if board.pieces[q] == 1 and bool(board.colors[q]) == bool(me)]
    theirs = [(square_file(q), square_rank(rel(q, me))) for q in range(64) if board.pieces[q] == 1 and bool(board.colors[q]) == bool(them)]
    files = {}
    for f, r in mine:
        files.setdefault(f, []).append(r)
    out = {}
    for f, ranks in files.items():
        if len(ranks) >= 2:
            out[f"pawns_{'abcdefgh'[f]}"] = "doubled"
            continue
        r = ranks[0]
        near = [(f2, r2) for f2, r2 in mine if abs(f2 - f) == 1]
        if not near:
            state = "isolated"
        else:
            ahead_attacked = any(abs(f2 - f) == 1 and r2 == r + 2 for f2, r2 in theirs)   # (an enemy pawn presses the square ahead)
            guard_possible = any(r2 <= r for f2, r2 in near)
            if ahead_attacked and not guard_possible:
                state = "backward"
            elif not any(abs(f2 - f) <= 1 and r2 > r for f2, r2 in theirs):
                state = "passed"
            elif any(r2 == r - 1 for f2, r2 in near):
                state = "chained"
            else:
                state = "plain"
        out[f"pawns_{'abcdefgh'[f]}"] = state
    return out


def level(obj, doing):
    """(held, contested) for a strategic region's doing."""
    if obj.startswith("pawns_"):
        return doing in ("chained", "passed", "plain", "backward"), doing == "backward"
    if obj.startswith("promo_"):
        return doing == "reached", False
    if obj.startswith("center_"):
        return doing != "theirs", doing == "even"
    if obj.startswith("kingzone_"):
        return doing != "exposed", doing == "guarded"
    if obj.startswith("dev_"):
        return doing == "developed", False
    return doing != "lost", doing == "rights"


def foundations_held(board, me, press_me, press_them, readings_now):
    """The foundations held on the board: material_level, king_safe, developed."""
    count = lambda colour: sum(1 for sq in range(64) if board.pieces[sq] in (1, 2, 3, 4, 5) and board.colors[sq] == colour)
    held = set()
    if count(me) >= count(not me):
        held.add("material_level")
    if not any(v == "exposed" for k, v in readings_now.items() if k.startswith("kingzone_")):
        held.add("king_safe")
    if all(v == "developed" for k, v in readings_now.items() if k.startswith("dev_")):
        held.add("developed")
    return held


def weight(obj, profile, foundations_now):
    """What a strategic region weighs (Params.region_weights), the profile's, the center only once its foundations are held."""
    p = profile or DEFAULT_PROFILE
    w = p.get("weights", {})
    if obj.startswith("center_"):
        if not set(p.get("foundations", ())) <= foundations_now:
            return 0
        return p.get("center", {}).get(obj[len("center_"):], 0)
    if obj.startswith("kingzone_"):
        return w.get("king_zone", 1.0)
    if obj.startswith("pawns_"):   # (a file's pawn structure: the profile's pawn_structure weight)
        return w.get("pawn_structure", PAWN_WEIGHT)
    if obj.startswith("outcome_"):   # (the win, gained: the profile's mate weight)
        return w.get("mate", MATE_WEIGHT)
    if obj.startswith("promo_"):   # (each step of a pawn's way to promotion against a lone king; 1 a step, my reading, for the user to change)
        return w.get("promotion", PROMOTION_STEP)
    if obj.startswith("dev_") or obj == "castling":   # (v2 profiles give development per minor and castling apart; v1 split one weight)
        if "castling" in w:
            return w["castling"] if obj == "castling" else w.get("development", 1.0)
        return w.get("development", 2.0) / 2
    return 1
