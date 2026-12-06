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
PREFIXES = ("center_", "kingzone_", "dev_", "castling")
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


def readings(board, me, press_me, press_them, profile):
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
    rights = board.castling_rights_for(me) if hasattr(board, "castling_rights_for") else None
    if castled:
        out["castling"] = "castled"
    else:
        fen_rights = board.to_fen().split()[2]
        has = any(c in fen_rights for c in ("KQ" if me == WHITE else "kq"))
        out["castling"] = "rights" if has else "lost"
    return out


def level(obj, doing):
    """(held, contested) for a strategic region's doing."""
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
    if obj.startswith("dev_") or obj == "castling":   # (v2 profiles give development per minor and castling apart; v1 split one weight)
        if "castling" in w:
            return w["castling"] if obj == "castling" else w.get("development", 1.0)
        return w.get("development", 2.0) / 2
    return 1
