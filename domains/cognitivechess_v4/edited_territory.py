"""Edited territory: a territory mapping composed in the app from the chess world's own primitives, read by the world from then on, so
the mind adjusts by itself. The design and each decision's source: DEBUGGER.md, "The territory and gerund editor".

What a territory is here (cognitivechess_v2/territory_space/PRIMITIVES.md and KINDS_AND_AXES.md: object x relation x operator; the
mapping as built, strategic.py's forms):
  object      a set of squares (the centre core, the ring, a half, a flank, a file, a king's zone, light/dark squares, or squares picked
              on the board) or a set of pieces (a side's pawns, knights, bishops, rooks, queen, king, minors, majors, all);
  force       a counted force relation read off the board, the world's own readings (plans.press's pressure maps, reach, the pieces'
              exerting / guarded / hanging as warpworld reads them, development as strategic reads it): presses, controls (pressed by one
              side only), occupies, guards, reaches; develops, pressing, guarded, hanging, mobility;
  measure     the comparison mine against theirs (the force world's counted forces: whoever has more holds it), or a count of one side's;
  gerunds     a ladder of three doings named by the person (mine / even / theirs by default), each at a level: held, contested or lost
              (the user's three levels, 2026-11-13), coloured; the doing is what the region is doing now, the level what it is to the mind;
  whose       mine, as a standing balance (held at the held doings, contested, lost); and theirs-to-stop: a plan region plan_<name>
              (none / stoppable / unstoppable, plansworld's own plan ladder) that reads their next move that would take the territory to a
              lost doing, and whether a move of the mind's now stops it — what needs to be stopped;
  granularity one region, or one per square / per piece;
  weight      what the region weighs (Params.region_weights); foundations (built on): the weight counts only once they are held
              (strategic.weight's form); for good: once held, held for ever (plansworld's HELD_FOREVER form).

How the mind adjusts: the regions are read by the world (read: shown, facts), held by reading only (read_held), tracked at their level
after each tick (give), predicted for every move on offer as potential forces (push_predictions, strategic_effects' form: the reading on
the board after the move, relative form <name>+0_<doing>), felt at once as predicted losses and regains (effects_after -> defense_now),
lived as losses and regains in the register, recorded as kinds by the mind's lived record (sov_agent._effect_key: the name is the family),
so the territory assumptions can challenge them and confliction can pair them. Nothing is told and nothing is placed: the mapping is the
world's, as the profile's strategic territory is.

A POC module installed on the Game as territory_assumptions and gerunds are; no shared Gerundelle code is touched. Its wrappers are
instance attributes of the world (gerunds.py's form) and web_chess's give; detach() takes them off for a save. State: g.a.edited_territory.
  install(g); apply(g, t); update(g, t); remove(g, slug); preview(g, t); set_mapping(g, weights, off); save_set / load_set."""
import json
import os
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.join(os.path.dirname(HERE), "cognitivechess_v2")
if V2 not in sys.path:
    sys.path.insert(0, V2)

WHITE, BLACK = True, False
LEVELS = ("held", "contested", "lost")
LEVEL_COLOUR = {"held": "#7fd18b", "contested": "#f0a35e", "lost": "#ff6b6b"}
PIECE_KINDS = {"pawn": (1,), "knight": (2,), "bishop": (3,), "rook": (4,), "queen": (5,), "king": (6,), "minors": (2, 3), "majors": (4, 5),
               "all": (1, 2, 3, 4, 5, 6)}
KIND_NAME = {1: "pawn", 2: "knight", 3: "bishop", 4: "rook", 5: "queen", 6: "king"}
HOMES_WHITE = {1: tuple(range(8, 16)), 2: (1, 6), 3: (2, 5), 4: (0, 7), 5: (3,), 6: (4,)}   # a kind's starting squares, White's side
SQUARE_SETS = ("core", "ring", "extended_center", "my_half", "their_half", "kingside", "queenside", "my_second_rank", "their_second_rank",
               "light", "dark", "long_diagonals", "my_king_zone", "their_king_zone",
               "file_a", "file_b", "file_c", "file_d", "file_e", "file_f", "file_g", "file_h", "custom")
RELATIONS = {"squares": ("controls", "presses", "occupies", "guards", "reaches"),
             "pieces": ("reach", "develops", "pressing", "guarded", "hanging", "mobility", "all")}
PIECE_TESTS = ("hanging", "pressed", "guarded", "pressing", "defends", "defends_alone", "developed", "home", "kickable", "secure")   # per-piece
#   tests, combined with AND; kickable = an enemy pawn's next move would attack the piece's square and that pawn would stand defended
#   (the user's fifth example, 2026-12-03); secure = not kickable
#   under the relation "all": hanging = pressed by the other side and unguarded (warpworld's bearing); pressed; guarded by its own side;
#   pressing an enemy piece (exerting); defends = guards a piece of its own side; defends_alone = the only guard of an own piece under their
#   pressure (warpworld's holds "alone"); developed / home (strategic's dev form)
RELATION_WORDS = {"controls": "pressed by one side only", "presses": "pressed", "occupies": "occupied", "guards": "occupied and guarded",
                  "reaches": "reachable by a move", "develops": "developed (off its starting square)", "pressing": "pressing an enemy piece",
                  "guarded": "guarded by its own side", "hanging": "pressed and unguarded", "mobility": "squares pressed (summed per piece)",
                  "reach": "the distinct squares any of them could move to (their potential forces)",
                  "all": "meeting every ticked test at once"}
MEASURES = ("compare", "count_mine", "count_theirs")
BUILTIN_FOUNDATIONS = ("material_level", "king_safe", "developed")   # strategic.foundations_held's
FAMILIES_OFF = ("center", "kingzone", "dev", "castling", "cover", "promo", "pawns", "plan_square", "plan_piece", "plan_outpost", "plan_pin",
                "plan_discover", "plan_promote", "plan_tempo", "plan_line", "plan_via", "plan_fork")   # plansworld.family_of's names
SLUG = re.compile(r"^[a-z][a-z0-9]{1,23}$")   # the kind's family: one word (sov_agent._effect_key takes the first word; no "_", no "-")
_INST = {}   # id(game) -> the originals, for detach (closures: never saved)


# ---- the territory as data --------------------------------------------------------------------------------------------------------

def new_territory(name="centercontrol", title="centre control", object_kind="squares", square_set="core", squares=(), side="mine",
                  pieces=("bishop",), relation="controls", measure="compare", margin=1, thresholds=(2, 1), doings=None,
                  standing=True, stop=True, granularity="one", weight=1.0, for_good=False, foundations=(), enabled=True, tests=()):
    return dict(name=name, title=title, object=dict(kind=object_kind, set=square_set, squares=list(squares), side=side, pieces=list(pieces)),
                relation=relation, tests=list(tests), measure=measure, margin=int(margin), thresholds=[int(thresholds[0]), int(thresholds[1])],
                doings=doings or [["mine", "held", LEVEL_COLOUR["held"]], ["even", "contested", LEVEL_COLOUR["contested"]],
                                  ["theirs", "lost", LEVEL_COLOUR["lost"]]],
                whose=dict(standing=bool(standing), stop=bool(stop)), granularity=granularity, weight=float(weight),
                for_good=bool(for_good), foundations=list(foundations), enabled=bool(enabled))


def example_center_control():
    """the user's first example (2026-12-03): stopping the opponent from having more centre control than you"""
    return new_territory("centercontrol", "centre control", "squares", "core", relation="controls", measure="compare", margin=1,
                         doings=[["mine", "held", LEVEL_COLOUR["held"]], ["even", "contested", LEVEL_COLOUR["contested"]],
                                 ["theirs", "lost", LEVEL_COLOUR["lost"]]], standing=True, stop=True, weight=1.0)


def example_bishop_development():
    """the user's second example: stopping the opponent from having more bishop development than you"""
    return new_territory("bishopdev", "bishop development", "pieces", side="mine", pieces=("bishop",), relation="develops",
                         measure="compare", margin=1,
                         doings=[["ahead", "held", LEVEL_COLOUR["held"]], ["level", "contested", LEVEL_COLOUR["contested"]],
                                 ["behind", "lost", LEVEL_COLOUR["lost"]]], standing=True, stop=True, weight=1.0)


def example_bishop_reach():
    """the user's third example (2026-12-03): the count of squares a bishop of mine could move to against the count for theirs"""
    return new_territory("bishopreach", "bishop reach", "pieces", side="mine", pieces=("bishop",), relation="reach", measure="compare",
                         margin=1, doings=[["wider", "held", LEVEL_COLOUR["held"]], ["level", "contested", LEVEL_COLOUR["contested"]],
                                           ["narrower", "lost", LEVEL_COLOUR["lost"]]], standing=True, stop=True, weight=1.0)


def example_overloaded_defender():
    """the user's fourth example (2026-12-03): their plan as making a piece of mine hang that is also a defender of another of mine. The
    standing region counts my pieces hanging and defending at once (0 = sound, held; 1 or more = overloaded, lost); theirs-to-stop reads
    their next move that makes one, and whether a move of the mind's now prevents it"""
    return new_territory("defenders", "defenders not hanging", "pieces", side="mine", pieces=("all",), relation="all", measure="count_mine",
                         thresholds=(2, 1), doings=[["overloadedtwice", "lost", LEVEL_COLOUR["lost"]], ["overloaded", "lost", LEVEL_COLOUR["lost"]],
                                                    ["sound", "held", LEVEL_COLOUR["held"]]], standing=True, stop=True, weight=1.0,
                         tests=("hanging", "defends"))


def example_pawn_secure():
    """the user's fifth example (2026-12-03): a move of a piece that is not a pawn, after which it cannot be challenged next move by a defended
    enemy pawn. One region per piece (minors and majors): secure = held, kickable = lost; a move's prediction is the reading on the board
    after it, so a move onto a square a defended pawn can kick is felt as that piece's region lost."""
    return new_territory("pawnsafe", "safe from a defended pawn's challenge", "pieces", side="mine", pieces=("minors", "majors"), relation="all",
                         measure="count_mine", thresholds=(1, 0),
                         doings=[["secure", "held", LEVEL_COLOUR["held"]], ["kickable", "lost", LEVEL_COLOUR["lost"]], ["gone", "lost", LEVEL_COLOUR["lost"]]],
                         standing=True, stop=False, granularity="piece", weight=1.0, tests=("secure",))


EXAMPLES = {"centre control": example_center_control, "bishop development": example_bishop_development, "bishop reach": example_bishop_reach,
            "overloaded defender": example_overloaded_defender, "pawn-safe pieces": example_pawn_secure}


def check_territory(t):
    """-> a list of what is wrong with the definition (empty when it can be applied)"""
    bad = []
    if not SLUG.match(str(t.get("name", ""))):
        bad.append("the name must be one lower-case word (letters and digits, 2-24 characters): it is the kind's family")
    nm = str(t.get("name", ""))
    if nm in ("plan", "center", "kingzone", "dev", "develop", "cover", "promo", "pawns", "file", "white", "black", "material", "won",
              "pressure") or nm.startswith(("castling", "learned", "struct", "standing", "outcome", "potential", "forced", "plan")):
        bad.append("the name collides with a family the world already reads (its first word, or an underscore-less prefix)")
    if t["object"]["kind"] not in RELATIONS:
        bad.append("the object is squares or pieces")
    elif t["relation"] not in RELATIONS[t["object"]["kind"]]:
        bad.append(f"the relation must be one of {RELATIONS[t['object']['kind']]} for {t['object']['kind']}")
    if t["object"]["kind"] == "squares" and t["object"]["set"] == "custom" and not t["object"]["squares"]:
        bad.append("pick at least one square for a custom set")
    if t["object"]["kind"] == "pieces" and not t["object"]["pieces"]:
        bad.append("pick at least one piece kind")
    if t["relation"] == "all" and not t.get("tests"):
        bad.append("the relation 'all' needs at least one ticked test")
    if any(x not in PIECE_TESTS for x in t.get("tests", ())):
        bad.append(f"a test must be one of {PIECE_TESTS}")
    if t["measure"] not in MEASURES:
        bad.append("the measure is compare, count_mine or count_theirs")
    if len(t["doings"]) != 3 or len({d[0] for d in t["doings"]}) != 3 or any(d[1] not in LEVELS for d in t["doings"]):
        bad.append("three doings with distinct names, each at a level held / contested / lost")
    if any(not re.match(r"^[a-z][a-z0-9]*$", str(d[0])) for d in t["doings"]):
        bad.append("a doing's name is one lower-case word")
    if t["granularity"] not in ("one", "square", "piece"):
        bad.append("granularity is one, square or piece")
    if t["granularity"] == "square" and t["object"]["kind"] != "squares" or t["granularity"] == "piece" and t["object"]["kind"] != "pieces":
        bad.append("per-square granularity needs a square object, per-piece a piece object")
    if t["granularity"] == "piece" and t["measure"] == "compare":
        bad.append("a per-piece region counts one side: use count_mine or count_theirs")
    if not (t["whose"]["standing"] or t["whose"]["stop"]):
        bad.append("at least one of: mine as a standing balance, theirs to stop")
    if t["whose"]["stop"] and not any(d[1] == "lost" for d in t["doings"]):
        bad.append("theirs-to-stop needs a doing at the level lost (what their move would take it to)")
    return bad


def describe(t):
    """the territory in a sentence, from its own definition"""
    o = t["object"]
    if o["kind"] == "squares":
        what = ("the squares " + " ".join(o["squares"])) if o["set"] == "custom" else "the " + o["set"].replace("_", " ")
        obj = f"{what}, each counted as {RELATION_WORDS[t['relation']]}"
    else:
        how = (" and ".join(x.replace("_", " ") for x in t.get("tests", ())) if t["relation"] == "all" else RELATION_WORDS[t["relation"]])
        obj = f"{o['side']} {'/'.join(o['pieces'])}, each counted as {how}"
    if t["measure"] == "compare":
        meas = f"mine against theirs (ahead by {t['margin']} or more)"
    else:
        meas = f"{'my' if t['measure'] == 'count_mine' else 'their'} count against {t['thresholds'][0]} and {t['thresholds'][1]}"
    lad = ", ".join(f"{d} = {lv}" for d, lv, _ in t["doings"])
    whose = " and ".join(x for x, on in (("mine as a standing balance", t["whose"]["standing"]),
                                          ("theirs to stop (their next move that would take it)", t["whose"]["stop"])) if on)
    gran = {"one": "one region", "square": "a region per square", "piece": "a region per piece"}[t["granularity"]]
    extra = (f"; weight {t['weight']:g}" + (f", once {', '.join(t['foundations'])} held" if t["foundations"] else "")
             + ("; for good once held" if t["for_good"] else ""))
    return f"{t['title']}: {obj}; measured as {meas}; its doings {lad}; {whose}; {gran}{extra}."


# ---- the primitives, read off a board (the world's own readings) ---------------------------------------------------------------------

def rel(sq, me):   # strategic.rel: a square as the seat sees it
    return sq if me == WHITE else sq ^ 56


def sq_name(sq):
    return "abcdefgh"[sq % 8] + str(sq // 8 + 1)


def sq_of(name):
    return (int(name[1]) - 1) * 8 + "abcdefgh".index(name[0])


def squares_of(t, board, me):
    """the object's squares (absolute) for a square territory"""
    import strategic
    o = t["object"]
    s = o["set"]
    if s == "custom":
        return {sq_of(n) for n in o["squares"]}
    if s in ("core", "ring", "extended_center"):
        names = (strategic.CORE if s == "core" else strategic.RING if s == "ring" else strategic.CORE | strategic.RING)
        return {sq_of(n) for n in names}
    if s in ("my_king_zone", "their_king_zone"):
        side = me if s == "my_king_zone" else not me
        king = next((q for q in range(64) if board.pieces[q] == 6 and bool(board.colors[q]) == bool(side)), None)
        if king is None:
            return set()
        f, r = king % 8, king // 8
        return {rr * 8 + ff for ff in (f - 1, f, f + 1) for rr in (r - 1, r, r + 1) if 0 <= ff < 8 and 0 <= rr < 8 and (ff, rr) != (f, r)}
    if s.startswith("file_"):
        f = "abcdefgh".index(s[-1])
        return {r * 8 + f for r in range(8)}
    if s == "light":
        return {q for q in range(64) if (q % 8 + q // 8) % 2 == 1}
    if s == "dark":
        return {q for q in range(64) if (q % 8 + q // 8) % 2 == 0}
    if s == "long_diagonals":
        return {i * 9 for i in range(8)} | {7 + i * 7 for i in range(8)}
    out = set()
    for q in range(64):   # the seat-relative sets: read from my side (strategic's mirror)
        v = rel(q, me)
        f, r = v % 8, v // 8
        if (s == "my_half" and r <= 3) or (s == "their_half" and r >= 4) or (s == "kingside" and f >= 4) or (s == "queenside" and f <= 3) \
                or (s == "my_second_rank" and r == 1) or (s == "their_second_rank" and r == 6):
            out.add(q)
    return out


def pieces_of(t, board, side):
    """the object's pieces: {square} of `side`'s pieces of the territory's kinds"""
    kinds = set()
    for k in t["object"]["pieces"]:
        kinds.update(PIECE_KINDS.get(k, ()))
    return {q for q in range(64) if board.pieces[q] in kinds and bool(board.colors[q]) == bool(side)}


def homes_of(t, side):
    kinds = set()
    for k in t["object"]["pieces"]:
        kinds.update(PIECE_KINDS.get(k, ()))
    return {rel(h, side) for k in kinds for h in HOMES_WHITE[k]}


def press_maps(board, me, memo):
    import plans
    return plans.press(board, me, memo), plans.press(board, not me, memo)


def square_count(t, board, me, side, sqs, memo):
    """how many of `sqs` the relation holds for `side` on (the force counted)"""
    import plans
    pm, pt = press_maps(board, side, memo)   # pm: side's pressure; pt: the other's
    r = t["relation"]
    if r == "reaches":
        try:
            reach = set(plans.reach(board, side, memo))
        except Exception:
            reach = set()
        return sum(1 for q in sqs if q in reach)
    n = 0
    for q in sqs:
        mine_p, their_p = bool(pm.get(q)), bool(pt.get(q))
        occ = bool(board.pieces[q]) and bool(board.colors[q]) == bool(side)
        if (r == "presses" and mine_p) or (r == "controls" and mine_p and not their_p) or (r == "occupies" and occ) \
                or (r == "guards" and occ and mine_p):
            n += 1
    return n


def piece_count(t, board, me, side, memo, only=None):
    """the relation counted over `side`'s pieces of the territory's kinds (only: one square, for a per-piece region)"""
    pm, pt = press_maps(board, side, memo)
    r = t["relation"]
    if r == "develops":   # strategic's dev form: a starting square with no piece of that kind of that side on it is developed
        homes = homes_of(t, side)
        if only is not None:
            homes = {h for h in homes if h == only}
        return sum(1 for h in homes if not (board.pieces[h] in {k for kk in t["object"]["pieces"] for k in PIECE_KINDS.get(kk, ())}
                                            and bool(board.colors[h]) == bool(side)))
    sqs = pieces_of(t, board, side)
    if only is not None:
        sqs = {q for q in sqs if q == only}
    if r == "reach":   # the squares the set's pieces could move to, each counted once: the potential forces of their moves (potential.py's
        return len({tg for tg, src in pm.items() if src & sqs})   # open force slots), read for either side through the pressure maps
    if r == "all":   # every ticked test at once (a conjunction of the world's per-piece readings)
        return sum(1 for q in sqs if all(piece_test(x, q, board, side, pm, pt, memo) for x in t.get("tests", ())))
    n = 0
    for q in sqs:
        if r == "pressing":   # warpworld's exerting: presses a square an enemy piece stands on
            n += int(any(q in src and board.pieces[tg] and bool(board.colors[tg]) != bool(side) for tg, src in pm.items()))
        elif r == "guarded":
            n += int(bool(pm.get(q)))
        elif r == "hanging":   # warpworld's bearing: pressed by the other side and unguarded
            n += int(bool(pt.get(q)) and not pm.get(q))
        elif r == "mobility":
            n += sum(1 for tg, src in pm.items() if q in src)
    return n


def guards_of(board, side, memo):
    """square of an own piece -> the squares of side's pieces guarding it (python-chess attackers: the pressure maps come from legal moves,
    which never land on an own piece, so guarding is not in them; warpworld's holds reading does the same)"""
    key = ("et_guards", board.zobrist_hash(), bool(side))
    if key not in memo:
        import chess
        cb = chess.Board(board.to_fen())
        out = {}
        for tg in range(64):
            if board.pieces[tg] and bool(board.colors[tg]) == bool(side):
                out[tg] = set(cb.attackers(bool(side), tg))
        memo[key] = out
    return memo[key]


def piece_test(x, q, board, side, pm, pt, memo):
    """one per-piece test (PIECE_TESTS) on the piece at q, of `side`; pm / pt its side's and the other side's pressure maps"""
    if x == "hanging":
        return bool(pt.get(q)) and not board.is_attacked_by(q, side)
    if x == "pressed":
        return bool(pt.get(q))
    if x == "guarded":
        return bool(board.is_attacked_by(q, side))
    if x == "pressing":
        return any(q in src and board.pieces[tg] and bool(board.colors[tg]) != bool(side) for tg, src in pm.items())
    if x in ("defends", "defends_alone"):
        g = guards_of(board, side, memo)
        if x == "defends":
            return any(q in gs for tg, gs in g.items() if tg != q)
        return any(q in gs and len(gs) == 1 and bool(pt.get(tg)) for tg, gs in g.items() if tg != q)
    if x in ("kickable", "secure"):
        import plans
        them = not side
        b_them, their_moves = plans.moves(board, them, memo)
        kick = False
        for m in their_moves:
            if b_them.pieces[m.from_square] != 1:
                continue
            fs = m.final_square
            f, r = fs % 8, fs // 8
            dr = 1 if them == WHITE else -1   # the pawn's attacks from where it would stand
            if not any(0 <= f + df < 8 and 0 <= r + dr < 8 and (r + dr) * 8 + f + df == q for df in (-1, 1)):
                continue
            after = plans._after(b_them, m)
            if after.pieces[fs] != 1:   # (promoted: no pawn stands there)
                continue
            if after.is_attacked_by(fs, them):   # the pawn defended where it would stand
                kick = True
                break
        return kick if x == "kickable" else not kick
    if x in ("developed", "home"):
        k = board.pieces[q]
        home = q in {rel(h, side) for h in HOMES_WHITE.get(k, ())}
        return (not home) if x == "developed" else home
    return False


def regions_of(t, w, board, me):
    """the territory's region ids on this board (one; per square; per piece), with what each counts over"""
    name = t["name"]
    if t["granularity"] == "one":
        return [(name, None)]
    if t["granularity"] == "square":
        return [(f"{name}_{sq_name(q)}", q) for q in sorted(squares_of(t, board, me))]
    side = me if t["object"]["side"] == "mine" else not me
    out = []
    for q in sorted(pieces_of(t, board, side)):
        try:
            pid = w.ids_at(q)
        except StopIteration:
            continue
        out.append((f"{name}_{pid}", q))
    return out


def counts(t, w, board, me, memo):
    """region -> (my count, their count)"""
    out = {}
    for r, at in regions_of(t, w, board, me):
        if t["object"]["kind"] == "squares":
            sqs = squares_of(t, board, me) if at is None else {at}
            out[r] = (square_count(t, board, me, me, sqs, memo), square_count(t, board, me, not me, sqs, memo))
        else:
            if at is None:
                out[r] = (piece_count(t, board, me, me, memo), piece_count(t, board, me, not me, memo))
            else:
                side = me if t["object"]["side"] == "mine" else not me
                v = piece_count(t, board, me, side, memo, only=at)
                out[r] = (v, 0) if side == me else (0, v)
    return out


def doing_of(t, mine, theirs):
    d = t["doings"]
    if t["measure"] == "compare":
        m = t["margin"]
        return d[0][0] if mine - theirs >= m else d[2][0] if theirs - mine >= m else d[1][0]
    v = mine if t["measure"] == "count_mine" else theirs
    hi, lo = t["thresholds"]
    return d[0][0] if v >= hi else d[1][0] if v >= lo else d[2][0]


def level_of(t, doing):
    return next((lv for d, lv, _ in t["doings"] if d == doing), "lost")


def held_doings(t):
    return [d for d, lv, _ in t["doings"] if lv == "held"]


def readings(t, w, board, me, memo):
    """region -> doing, the standing reading"""
    return {r: doing_of(t, m, th) for r, (m, th) in counts(t, w, board, me, memo).items()}


# ---- theirs-to-stop: their next move that would take it, and whether a move of the mind's now stops it (plansworld's plan ladder) -----

def plan_doing(t, r, at, w, board, me, memo, pmemo):
    """none / stoppable / unstoppable for the plan region of `r`: none where the region is lost already (nothing to stop; the standing
    region carries it) or no move of theirs takes it to a lost doing; stoppable where some move of the mind's now leaves them no such
    move (plansworld._stop_doing's form); unstoppable otherwise."""
    import plans
    key = (board.zobrist_hash(), r)
    if key in pmemo:
        return pmemo[key]
    them = not me

    def lost_on(bd):
        k2 = (bd.zobrist_hash(), r, "lost")
        if k2 not in pmemo:
            if t["object"]["kind"] == "squares":
                sqs = squares_of(t, bd, me) if at is None else {at}
                m_, t_ = square_count(t, bd, me, me, sqs, memo), square_count(t, bd, me, them, sqs, memo)
            elif at is None:
                m_, t_ = piece_count(t, bd, me, me, memo), piece_count(t, bd, me, them, memo)
            else:
                side = me if t["object"]["side"] == "mine" else them
                v = piece_count(t, bd, me, side, memo, only=at)
                m_, t_ = (v, 0) if side == me else (0, v)
            pmemo[k2] = level_of(t, doing_of(t, m_, t_)) == "lost"
        return pmemo[k2]
    if lost_on(board):
        pmemo[key] = "none"
        return "none"
    b_them, their_moves = plans.moves(board, them, memo)
    takes = [m for m in their_moves if lost_on(plans._after(b_them, m))]
    if not takes:
        pmemo[key] = "none"
        return "none"
    sqs = squares_of(t, board, me) if t["object"]["kind"] == "squares" else pieces_of(t, board, me) | pieces_of(t, board, them)
    b_me, my_moves = plans.moves(board, me, memo)
    out = "unstoppable"
    for x in sorted(my_moves, key=lambda x: -plans.touches(x, sqs)):
        bx = plans._after(b_me, x)
        if lost_on(bx):
            continue
        b2, tm = plans.moves(bx, them, memo)
        if not any(lost_on(plans._after(b2, m)) for m in tm):
            out = "stoppable"
            break
    pmemo[key] = out
    return out


def plan_region(t, r):
    return f"plan_{r}"   # plan_<name> / plan_<name>_<sq>: plansworld's plan family plan_<name> (sov_agent._PLAN_FAMILY; give's ladder)


def plan_detail(t, r, at, w, board, me, memo):
    """for the preview: their moves that take it (uci), and the mind's moves now that stop it (uci)"""
    import plans
    them = not me

    def lost_on(bd):
        if t["object"]["kind"] == "squares":
            sqs = squares_of(t, bd, me) if at is None else {at}
            return level_of(t, doing_of(t, square_count(t, bd, me, me, sqs, memo), square_count(t, bd, me, them, sqs, memo))) == "lost"
        if at is None:
            return level_of(t, doing_of(t, piece_count(t, bd, me, me, memo), piece_count(t, bd, me, them, memo))) == "lost"
        side = me if t["object"]["side"] == "mine" else them
        v = piece_count(t, bd, me, side, memo, only=at)
        return level_of(t, doing_of(t, *((v, 0) if side == me else (0, v)))) == "lost"
    if lost_on(board):
        return [], []
    b_them, their_moves = plans.moves(board, them, memo)
    takes = sorted(m.uci() for m in their_moves if lost_on(plans._after(b_them, m)))
    if not takes:
        return [], []
    b_me, my_moves = plans.moves(board, me, memo)
    stops = []
    for x in my_moves:
        bx = plans._after(b_me, x)
        if lost_on(bx):
            continue
        b2, tm = plans.moves(bx, them, memo)
        if not any(lost_on(plans._after(b2, m)) for m in tm):
            stops.append(x.uci())
    return takes, sorted(stops)


# ---- the module on the Game ------------------------------------------------------------------------------------------------------------

def state(g):
    return g.a.__dict__.get("edited_territory")


def install(g):
    """the wrappers on the world and on web_chess's give; idempotent per Game"""
    from plansworld import seat
    from sov_agent import inv_id
    import plans
    a, w = g.a, g.w
    mind = a.mind
    st = a.__dict__.get("edited_territory")
    if st is None:
        st = dict(territories={}, order=[], version=0, log=[], levels={}, plan_levels={}, for_good=set(), mapping_edits=0, timing={})
        a.__dict__["edited_territory"] = st
    if id(g) in _INST:
        return st
    orig = _INST.setdefault(id(g), {})
    for name in ("read", "push_predictions", "effects_after", "region_weight", "is_contested_state", "is_held_state", "lived_rel", "read_held"):
        orig[name] = w.__dict__.get(name)
    o_read, o_pp, o_ea, o_rw = w.read, w.push_predictions, w.effects_after, w.region_weight
    o_cs, o_hs, o_lr = w.is_contested_state, w.is_held_state, w.lived_rel
    me, them = seat(w)
    pmemo = {}   # (position, region) -> plan doing; bounded
    rmemo = {}   # (position, version) -> region -> doing (standing and plan)
    predmemo = {}   # (position, version) -> push id -> [(effect, n, forces, rel)]

    def active():
        return [st["territories"][s] for s in st["order"] if st["territories"][s].get("enabled", True)]

    def bound():
        if len(pmemo) > 50_000:
            pmemo.clear()
        if len(rmemo) > 2_000:
            rmemo.clear()
        if len(predmemo) > 500:
            predmemo.clear()

    def regions_now(board):
        """region -> doing for every active territory on `board`: the standing regions and the plan regions"""
        key = (board.zobrist_hash(), st["version"])
        if key in rmemo:
            return rmemo[key]
        bound()
        memo = w._plan_memo
        out = {}
        t0 = time.time()
        for t in active():
            if t["whose"]["standing"]:
                out.update(readings(t, w, board, me, memo))
            if t["whose"]["stop"]:
                for r, at in regions_of(t, w, board, me):
                    out[plan_region(t, r)] = plan_doing(t, r, at, w, board, me, memo, pmemo)
        st["timing"]["read_last"] = round(time.time() - t0, 4)
        rmemo[key] = out
        return out

    def read():
        out = o_read()
        if not st["order"]:
            return out
        for r, d in regions_now(w.board).items():
            w.objs.setdefault(r, None)
            out[r] = d
        return out
    w.read = read

    def predictions():
        """push id -> the edited regions' predicted effects for the move (strategic_effects' form: the reading on the board after it, where
        it differs from what is shown now)"""
        key = (w.board.zobrist_hash(), st["version"])
        if key in predmemo:
            return predmemo[key]
        bound()
        t0 = time.time()
        out = {}
        if active():
            b0 = plans.turned(w.board, me)
            for label, move in w.offers().items():
                try:
                    pid = f"{label}_push:{w.ids_at(move.from_square)}_present"
                except StopIteration:
                    continue
                b = plans._after(b0, move)
                after = regions_now(b)
                lst = []
                for r, d in after.items():
                    if w.shown.get(r) == d:
                        continue
                    if r.startswith("plan_"):
                        slug = r.split("_", 2)[1]
                        lst.append((f"{r}_{d}", 2, frozenset({("p0", f"plan+:{slug}")}), f"plan_{slug}+0_{d}"))
                    else:
                        slug = r.split("_", 1)[0]
                        lst.append((f"{r}_{d}", 2, frozenset({("p0", f"{slug}+region")}), f"{slug}+0_{d}"))
                if lst:
                    out[pid] = lst
        st["timing"]["predict_last"] = round(time.time() - t0, 3)
        predmemo[key] = out
        return out

    def push_predictions():
        out = list(o_pp())
        if not st["order"]:
            return out
        for pid, lst in predictions().items():
            for e, n, forces, rel_ in lst:
                out.append((e, n, forces, rel_, (pid,)))
        return out
    w.push_predictions = push_predictions

    def effects_after(inv):
        out = o_ea(inv)
        if not st["order"] or inv is None or inv[0] in ("commit", "ask"):
            return out
        lst = predictions().get(inv_id(inv))
        return (set(out) | {e for e, _, _, _ in lst}) if lst else out
    w.effects_after = effects_after

    def territory_of(r):
        """the territory a region (or an effect) belongs to, and whether it is the plan region"""
        plan = r.startswith("plan_")
        head = r.split("_", 2)[1] if plan else r.split("_", 1)[0]
        t = st["territories"].get(head)
        return t, plan

    def foundations_held(t, board):
        if not t["foundations"]:
            return True
        import strategic
        memo = w._plan_memo
        built = set()
        try:
            now = w.strategic_now() if board is w.board else w.strategic_on(board)
            built = strategic.foundations_held(board, me, plans.press(board, me, memo), plans.press(board, them, memo), now)
        except Exception:
            pass
        for f in t["foundations"]:
            if f in BUILTIN_FOUNDATIONS:
                if f not in built:
                    return False
            else:
                t2 = st["territories"].get(f)
                if t2 is None or not t2.get("enabled", True):
                    return False
                rd = readings(t2, w, board, me, memo)
                if not rd or any(level_of(t2, d) != "held" for d in rd.values()):
                    return False
        return True

    def region_weight(r):
        t, plan = territory_of(r)
        if t is None:
            return o_rw(r)
        return float(t["weight"]) if foundations_held(t, w.board) else 0.0
    w.region_weight = region_weight

    def is_contested_state(e):
        t, plan = territory_of(str(e))
        if t is None or plan:
            return o_cs(e)
        return level_of(t, str(e).rsplit("_", 1)[1]) == "contested"
    w.is_contested_state = is_contested_state

    def is_held_state(e):
        t, plan = territory_of(str(e))
        if t is None or plan:
            return o_hs(e)
        if not getattr(w, "held_level_read", False):
            return False
        return level_of(t, str(e).rsplit("_", 1)[1]) == "held"
    w.is_held_state = is_held_state

    def lived_rel(effect, inv):
        t, plan = territory_of(str(effect))
        if t is None:
            return o_lr(effect, inv)
        doing = str(effect).rsplit("_", 1)[1]
        return f"plan_{t['name']}+0_{doing}" if plan else f"{t['name']}+0_{doing}"
    w.lived_rel = lived_rel

    def track(agent, world):
        """the standing regions tracked at their level (give's place: after each tick); the plan regions give tracks itself (plan_);
        level changes logged as lived events"""
        if agent is not a or not st["order"]:
            return
        terr = mind.territory
        shown = world.shown
        for t in active():
            if t["whose"]["standing"]:
                hd = {f"{r}_{d}" for r, _ in regions_of(t, w, world.board, me) for d in held_doings(t)}
                for r, _ in regions_of(t, w, world.board, me):
                    d = shown.get(r)
                    if d is None:
                        continue
                    lv = level_of(t, d)
                    held, contested = lv != "lost", lv == "contested"
                    if t["for_good"]:
                        if lv == "held":
                            st["for_good"].add(r)
                        if r in st["for_good"]:
                            held, contested = True, lv != "held"
                    agent.track_region(r, held, contested=contested)
                    row = terr.rows[r]
                    row.setdefault("held_states", set()).update(x for x in hd if x.startswith(r + "_"))
                    if r in st["for_good"]:
                        row["for_good"] = True
                    old = st["levels"].get(r)
                    if old is not None and old != lv:
                        st["log"].append(dict(t=mind.t, kind="level", slug=t["name"], region=r, was=old, now=lv, doing=d))
                    st["levels"][r] = lv
            if t["whose"]["stop"]:
                for r, _ in regions_of(t, w, world.board, me):
                    pr = plan_region(t, r)
                    d = shown.get(pr)
                    if d is None:
                        continue
                    old = st["plan_levels"].get(pr)
                    if old is not None and old != d:
                        st["log"].append(dict(t=mind.t, kind="plan", slug=t["name"], region=pr, was=old, now=d))
                    st["plan_levels"][pr] = d
    st["_track"] = track   # (a closure on the state for the give wrapper; never pickled: detach drops it)

    wc = sys.modules.get("web_chess")
    if wc is not None and not getattr(wc.give, "_edited_territory", False):
        o_give = wc.give

        def give(agent, world):
            o_give(agent, world)
            tr = agent.__dict__.get("edited_territory", {}).get("_track")
            if tr is not None:
                tr(agent, world)
        give._edited_territory = True
        give._orig = o_give
        wc.give = give
    st["_regions_now"] = regions_now
    st["_predictions"] = predictions
    st["_memos"] = (pmemo, rmemo, predmemo)
    return st


def detach(g):
    """the wrappers taken off (closures a pickle can't carry); the state stays on the agent; install puts them back"""
    orig = _INST.pop(id(g), None)
    st = state(g)
    if st is not None:
        for k in ("_track", "_regions_now", "_predictions", "_memos"):
            st.pop(k, None)
    if orig is None:
        return
    for name in ("read", "push_predictions", "effects_after", "region_weight", "is_contested_state", "is_held_state", "lived_rel", "read_held"):
        if orig.get(name) is None:
            g.w.__dict__.pop(name, None)
        else:
            g.w.__dict__[name] = orig[name]


def _refresh(g, note):
    """after a change of the set: version up, memos cleared, read_held extended, the regions shown and tracked now, the change logged"""
    st = state(g)
    w, a = g.w, g.a
    st["version"] += 1
    for m in st.get("_memos", ()):
        m.clear()
    prefixes = tuple(sorted({t["name"] for t in st["territories"].values()}))
    base = tuple(x for x in (type(w).read_held if hasattr(type(w), "read_held") else ()) )
    w.read_held = base + tuple(p for p in prefixes if p not in base)
    a.mind.territory.read_held = tuple(w.read_held)
    now = st["_regions_now"](w.board)
    for r, d in now.items():
        w.objs.setdefault(r, None)
        if r not in w.shown:   # (shown now, so applying mid-game makes no news of "None -> doing")
            w.shown[r] = d
    st["_track"](a, w)
    st["log"].append(dict(t=a.mind.t, kind=note[0], slug=note[1], text=note[2]))
    try:
        from pathlib import Path
        folder = st.get("trace_dir")
        if folder:
            Path(folder).mkdir(parents=True, exist_ok=True)
            with open(os.path.join(folder, "territories.json"), "w", encoding="utf-8") as fh:
                json.dump(dict(territories=[st["territories"][s] for s in st["order"]], mapping=mapping_of(g)), fh, indent=1)
    except OSError:
        pass


def apply(g, t):
    """a new territory read by the world from now on"""
    st = install(g)
    bad = check_territory(t)
    if bad:
        raise ValueError("; ".join(bad))
    t = json.loads(json.dumps(t))
    if t["name"] in st["territories"]:
        return update(g, t)
    st["territories"][t["name"]] = t
    st["order"].append(t["name"])
    _refresh(g, ("applied", t["name"], describe(t)))
    return t


def update(g, t):
    st = install(g)
    bad = check_territory(t)
    if bad:
        raise ValueError("; ".join(bad))
    t = json.loads(json.dumps(t))
    if t["name"] not in st["territories"]:
        return apply(g, t)
    st["territories"][t["name"]] = t
    _refresh(g, ("updated", t["name"], describe(t)))
    return t


def remove(g, slug):
    """the territory no longer read, predicted or shown; the register's rows stay as history (gerunds.unify's form)"""
    st = install(g)
    t = st["territories"].pop(slug, None)
    if t is None:
        return None
    st["order"].remove(slug)
    for r in [r for r in g.w.shown if r == slug or r.startswith(slug + "_") or r == f"plan_{slug}" or r.startswith(f"plan_{slug}_")]:
        g.w.shown.pop(r, None)
        st["levels"].pop(r, None)
        st["plan_levels"].pop(r, None)
    _refresh(g, ("removed", slug, describe(t)))
    return t


def enable(g, slug, on):
    st = install(g)
    t = st["territories"].get(slug)
    if t is None:
        return
    t["enabled"] = bool(on)
    _refresh(g, ("enabled" if on else "disabled", slug, describe(t)))


# ---- the built-in mapping: the profile's sliders and the families pushed down (plansworld's own knobs) -----------------------------------

def mapping_of(g):
    """the world's territory profile (weights, centre regions, foundations) and the families pushed down, as data"""
    import strategic
    w = g.w
    prof = w.territory_profile or strategic.DEFAULT_PROFILE
    weights = dict(prof.get("weights", {}))
    center = dict(prof.get("center", {}))
    return dict(name=prof.get("name", "default"), foundations=list(prof.get("foundations", [])), weights=weights, center=center,
                off=list(getattr(w, "territory_off", None) or ()), families=list(FAMILIES_OFF))


def set_mapping(g, weights=None, center=None, off=None, foundations=None):
    """the profile's weights and centre regions changed on a copy (its name bumped, so strategic_now's memo re-reads), the families
    pushed down set (PlansWorld.territory_off)"""
    import strategic
    st = install(g)
    w = g.w
    prof = dict(w.territory_profile or strategic.DEFAULT_PROFILE)
    st["mapping_edits"] += 1
    base = str(prof.get("name", "default")).split("~", 1)[0]
    prof["name"] = f"{base}~{st['mapping_edits']}"
    if weights is not None:
        prof["weights"] = {k: float(v) for k, v in weights.items()}
    if center is not None:
        prof["center"] = {k: float(v) for k, v in center.items()}
    if foundations is not None:
        prof["foundations"] = list(foundations)
    w.territory_profile = prof
    if off is not None:
        w.territory_off = tuple(off) or None
    w.__dict__.pop("_effects_after", None)
    st["log"].append(dict(t=g.a.mind.t, kind="mapping", slug="", text=f"the built-in mapping changed: weights {prof['weights']}, centre "
                                                                       f"{prof['center']}, pushed down {list(off or ())}"))
    st["version"] += 1
    for m in st.get("_memos", ()):
        m.clear()
    return mapping_of(g)


# ---- preview and focus (read-only) ----------------------------------------------------------------------------------------------------

def preview(g, t, with_moves=True):
    """what this territory reads on the board now, and what the moves on offer and their next move would do to it"""
    from plansworld import seat
    import plans
    install(g)
    w = g.w
    me, them = seat(w)
    memo = w._plan_memo
    board = w.board
    bad = check_territory(t)
    out = dict(ok=not bad, problems=bad, sentence=describe(t) if not bad else "", regions={}, tint={}, object=[], moves=[], plan={},
               builtin={}, timing={}, fen=board.to_fen(), me_white=bool(me))
    if bad:
        return out
    t0 = time.time()
    pm, pt = press_maps(board, me, memo)
    if t["object"]["kind"] == "squares":
        sqs = squares_of(t, board, me)
        out["object"] = sorted(sq_name(q) for q in sqs)
    else:
        sqs = pieces_of(t, board, me) | pieces_of(t, board, them)
        if t["relation"] == "develops":
            sqs |= homes_of(t, me) | homes_of(t, them)
        out["object"] = sorted(sq_name(q) for q in sqs)
    for q in range(64):   # who presses each square: the control picture under the territory (strategic's centre form)
        m_, t_ = bool(pm.get(q)), bool(pt.get(q))
        out["tint"][sq_name(q)] = "mine" if m_ and not t_ else "theirs" if t_ and not m_ else "shared" if m_ and t_ else "none"
    cs = counts(t, w, board, me, memo)
    found = True
    st = state(g)
    for r, (m_, t_) in cs.items():
        d = doing_of(t, m_, t_)
        lv = level_of(t, d)
        out["regions"][r] = dict(mine=m_, theirs=t_, doing=d, level=lv, colour=next((c for dd, _, c in t["doings"] if dd == d), ""),
                                 weight=float(t["weight"]))
    if t["whose"]["stop"]:
        pmemo = {}
        for r, at in regions_of(t, w, board, me):
            pd = plan_doing(t, r, at, w, board, me, memo, pmemo)
            takes, stops = plan_detail(t, r, at, w, board, me, memo) if pd != "none" else ([], [])
            out["plan"][plan_region(t, r)] = dict(doing=pd, takes=takes, stops=stops)
    if with_moves:
        b0 = plans.turned(board, me)
        for label, move in sorted(w.offers().items(), key=lambda kv: kv[1].uci()):
            b = plans._after(b0, move)
            ch = {}
            for r, (m2, t2) in counts(t, w, b, me, memo).items():
                d2 = doing_of(t, m2, t2)
                d1 = out["regions"].get(r, {}).get("doing")
                if d2 != d1:
                    ch[r] = dict(doing=d2, level=level_of(t, d2), was=d1, mine=m2, theirs=t2)
            if t["whose"]["stop"]:
                pmemo2 = {}
                for r, at in regions_of(t, w, board, me):
                    pd2 = plan_doing(t, r, at, w, b, me, memo, pmemo2)
                    pd1 = out["plan"].get(plan_region(t, r), {}).get("doing", "none")
                    if pd2 != pd1:
                        ch[plan_region(t, r)] = dict(doing=pd2, level=("held" if pd2 == "none" else "contested" if pd2 == "stoppable" else "lost"),
                                                     was=pd1)
            if ch:
                out["moves"].append((move.uci(), ch))
    for o, d in w.shown.items():   # the built-in readings on the same ground, for comparison
        if o.startswith(("center_", "dev_", "castling", "kingzone_")) and (t["object"]["kind"] == "squares" and o.startswith("center_")
                                                                           or t["relation"] == "develops" and o.startswith("dev_")):
            out["builtin"][o] = d
    out["timing"] = dict(seconds=round(time.time() - t0, 3), read_last=(st or {}).get("timing", {}).get("read_last"),
                         predict_last=(st or {}).get("timing", {}).get("predict_last"))
    return out


def focus_text(g, slug):
    """the territory's state now, in sentences: its definition, each region's counts, doing and level, its plan, the moves that change it"""
    st = state(g)
    t = (st or {}).get("territories", {}).get(slug)
    if t is None:
        return ""
    pv = preview(g, t, with_moves=True)
    lines = [describe(t)]
    for r, x in pv["regions"].items():
        lines.append(f"  {r}: mine {x['mine']}, theirs {x['theirs']} -> doing '{x['doing']}', {x['level']}, weight {x['weight']:g}")
    for pr, x in pv["plan"].items():
        if x["doing"] == "none":
            lines.append(f"  {pr}: none (no move of theirs takes it next)")
        else:
            lines.append(f"  {pr}: {x['doing']}: their {', '.join(x['takes'][:6])} would take it"
                         + (f"; the mind's {', '.join(x['stops'][:6])} would stop it" if x["stops"] else "; no move of the mind's stops it"))
    if pv["moves"]:
        lines.append("  moves on offer that change it: " + "; ".join(
            f"{u} -> " + ", ".join(f"{r.split('_', 1)[-1] if r.startswith('plan_') else r} {c['doing']} ({c['level']})" for r, c in ch.items())
            for u, ch in pv["moves"][:8]))
    return chr(10).join(lines)


# ---- save and load ----------------------------------------------------------------------------------------------------------------------

def save_set(path, territories):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(dict(territories=list(territories)), fh, indent=1)


def load_set(path):
    with open(path, encoding="utf-8") as fh:
        d = json.load(fh)
    return d["territories"] if isinstance(d, dict) else list(d)


def summary(st):
    return dict(territories={s: describe(st["territories"][s]) for s in st["order"]}, version=st["version"], events=len(st["log"]),
                levels=dict(st["levels"]), plan_levels=dict(st["plan_levels"]), timing=dict(st["timing"]))
