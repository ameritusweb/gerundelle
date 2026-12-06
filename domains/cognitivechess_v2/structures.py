"""Seven gerunds of a move's force and potential force structure (the user, 2026-11-22: "are there any new gerunds based on the structure
that are evident from the games? that are meaningful"; "if strong uses them, then all 7 are meaningful"; "yes, build it"). Found in
strong Leela's moves (intrinsic-motivation/leela_fit/conjunctions.py: 50 games of BT3 at 800 nodes against the small network, read in
this mind's own gerunds), each a conjunction of the world's own per-piece readings that the mind could only reach by adding them up:

  waking               a capture that brings an idle piece of theirs into pressing (9% of strong's moves)
  spending             a capture that leaves a pressing piece of mine idle (12%)
  swinging             a piece of mine starts pressing and one of theirs stops (7%)
  seizing              a piece of mine comes to press a target alone, and one of theirs stops pressing one alone (4%)
  inviting             a new plan of theirs to win a piece of mine (34%)
  inviting_by_capture  a capture that does so (12%)
  quiet_growth         no capture, a piece of mine starts pressing, and no new plan of theirs on a piece of mine (17%)

The names are mine (the user: rename any). Read as warpworld/plansworld read them: a piece is pressing if it presses a square an enemy
piece stands on (WarpWorld.read_forces' exerting); its uniqueness alone / shared / none by whether some target of it has no other
presser of its side, owns if it has captured this game (captured_by); a plan of theirs on a piece of mine, plan_piece_<square> from
read_plans. Regions: struct_<name>, the seat's, its state the gerund if the seat's last move made it, else "none"
(PlansWorld.structures_read, off by default); predicted for each move on offer in push_predictions."""
import plans

NAMES = ("waking", "spending", "swinging", "seizing", "inviting", "inviting_by_capture", "quiet_growth")


def region(name):
    return f"struct_{name}"


def piece_states(board, colour, press_c, owns):
    """square -> (exerting, unique) for colour's pieces on board, as WarpWorld.read_forces reads them; owns: squares of pieces that have
    captured this game."""
    out = {}
    for sq in plans.pieces_of(board, colour):
        targets = [t for t, src in press_c.items() if sq in src and board.pieces[t] and board.colors[t] != board.colors[sq]]
        ex = "pressing" if targets else "idle"
        if sq in owns:
            un = "owns"
        else:
            un = ("alone" if any(len(press_c[t]) == 1 for t in targets) else "shared") if targets else "none"
        out[sq] = (ex, un)
    return out


def made(before, after, move, me, memo, owns_before, plans_before, plans_after):
    """The structures a move of `me`'s makes: before / after the boards, owns_before the squares of pieces (either side) that have
    captured, plans_before / plans_after {square: state} of their plans to win a piece of mine. -> {name: bool}"""
    return {n: c > 0 for n, c in made_counts(before, after, move, me, memo, owns_before, plans_before, plans_after).items()}


SPLIT_CAP = 8   # regions a split structure is held as at most (my cap)


def made_counts(before, after, move, me, memo, owns_before, plans_before, plans_after):
    """made's structures, each with its instances, what it is about (the user, 2026-11-22, "yes, exactly", to splitting a structure
    into its parts so it weighs as many regions): quiet_growth, each piece of mine that starts pressing; swinging, each of mine that
    starts and each of theirs that stops; seizing, each of mine that comes to press a target alone and each of theirs that stops;
    waking, each of theirs the capture wakes; spending, each of mine it leaves idle; inviting (by capture), each new plan of theirs
    on a piece of mine. 0 where the structure isn't made. -> {name: count}"""
    them = not me
    capture = len(plans.pieces_of(after, them)) < len(plans.pieces_of(before, them))
    follow = lambda sq: move.final_square if sq == move.from_square else sq
    owns_after = {follow(sq) for sq in owns_before} | ({move.final_square} if capture else set())
    m0 = piece_states(before, me, plans.press(before, me, memo), owns_before)
    m1 = piece_states(after, me, plans.press(after, me, memo), owns_after)
    t0 = piece_states(before, them, plans.press(before, them, memo), owns_before)
    t1 = piece_states(after, them, plans.press(after, them, memo), owns_after)
    mine = [(m0[sq], m1[follow(sq)]) for sq in m0 if follow(sq) in m1]
    theirs = [(t0[sq], t1[sq]) for sq in t0 if sq in t1]   # (theirs don't move on my move; a taken one is gone, not idle)
    mine_start = sum(1 for a, b in mine if a[0] == "idle" and b[0] == "pressing")
    mine_stop = sum(1 for a, b in mine if a[0] == "pressing" and b[0] == "idle")
    woke = sum(1 for a, b in theirs if a[0] == "idle" and b[0] == "pressing")
    their_stop = sum(1 for a, b in theirs if a[0] == "pressing" and b[0] == "idle")
    seize_mine = sum(1 for a, b in mine if a[1] in ("none", "shared") and b[1] == "alone")
    seize_theirs = sum(1 for a, b in theirs if a[1] == "alone" and b[1] in ("none", "shared"))
    invite = sum(1 for sq, st in plans_after.items() if plans_before.get(sq, "none") == "none" and st in ("stoppable", "unstoppable"))
    return {"waking": woke if capture else 0, "spending": mine_stop if capture else 0,
            "swinging": mine_start + their_stop if mine_start and their_stop else 0,
            "seizing": seize_mine + seize_theirs if seize_mine and seize_theirs else 0,
            "inviting": invite, "inviting_by_capture": invite if capture else 0,
            "quiet_growth": mine_start if (not capture and not invite) else 0}


BUILDING = ("quiet_growth", "swinging", "seizing")   # the two rival families (LEELA_CLIMB.md 6.10): where strong's move captures, the
CAPTURING = ("spending", "waking", "inviting", "inviting_by_capture")   # building structures had to be prevented, and the reverse


def family_of_structures(made_):
    """Which family a move's structures belong to: building, capturing, both, neither. made_: {structure: instances or bool}."""
    b = any(made_.get(n) for n in BUILDING)
    c = any(made_.get(n) for n in CAPTURING)
    return "both" if b and c else "building" if b else "capturing" if c else "neither"


def pressure_state(pressed, exposed):
    """King-zone pressure as one graded gerund (the user, 2026-11-23, "build the king-zone pressure gerund"; LEELA_CLIMB.md 6.10: heavy
    king-zone stakes favoured the capture family, moderate the building one). From the squares next to the king the opponent presses
    (pressed) and, of those, the ones nothing else of the mind's guards (exposed). States and thresholds mine: quiet, none pressed;
    pressed, 1-2 pressed, all guarded; threatened, one exposed or 3+ pressed; besieged, 2+ exposed."""
    if exposed >= 2:
        return "besieged"
    if exposed == 1 or pressed >= 3:
        return "threatened"
    return "pressed" if pressed else "quiet"


def kingzone_pressure(world):
    """The gerund on the world, from its own kingzone_<direction> readings (strategic.py: safe / guarded / exposed)."""
    kz = [d for o, d in world.strategic_now().items() if o.startswith("kingzone_")]
    return pressure_state(sum(1 for d in kz if d in ("guarded", "exposed")), sum(1 for d in kz if d == "exposed"))


def kingzone_pressure_fen(fen):
    """The same gerund from a FEN, for the mover, with python-chess's attacks (the transfer test's training records have no world; it
    can differ from the world's reading at x-rays, which python-chess's attackers see through differently: named, not hidden)."""
    import chess
    b = chess.Board(fen)
    me = b.turn
    k = b.king(me)
    if k is None:
        return "quiet"
    pressed = exposed = 0
    for sq in chess.SquareSet(chess.BB_KING_ATTACKS[k]):
        if b.attackers(not me, sq):
            pressed += 1
            if not [s for s in b.attackers(me, sq) if s != k]:
                exposed += 1
    return pressure_state(pressed, exposed)


def split_region(name, k):
    return f"struct_{name}_{k}"


def split_names(world):
    """The structures the advice holds split (PlansWorld.advice_territory: gain_split / prevent_split)."""
    return [n for n, f in (getattr(world, "advice_territory", None) or {}).items() if str(f).endswith("_split")]


def region_of(effect):
    """(structure name, split index or None, state) of a struct effect `struct_<name>[_<k>]_<state>`, the name matched exactly (first by
    prefix, and struct_inviting_ also took struct_inviting_by_capture_...); None for anything else."""
    if not effect.startswith("struct_"):
        return None
    for n in sorted(NAMES, key=len, reverse=True):
        p = f"struct_{n}_"
        if effect.startswith(p):
            rest = effect[len(p):]
            head, _, tail = rest.partition("_")
            if head.isdigit() and tail:
                return n, int(head), tail
            return n, None, rest
    return None


def piece_plans(readings):
    """{square name: state} of plan_piece_<square> regions in read_plans' readings."""
    return {o[len("plan_piece_"):]: st for o, st in readings.items() if o.startswith("plan_piece_")}


def owns_squares(world):
    return {sq for o, sq in world.where.items() if sq is not None and world.captured_by.get(o)}


def regions(world):
    """The struct_* regions as the world shows them: the seat's last move's structures."""
    last = world.__dict__.get("_struct_last") or {}
    counts = world.__dict__.get("_struct_counts") or {}
    out = {}
    for n in NAMES:
        world.objs.setdefault(region(n), None)
        out[region(n)] = n if last.get(n) else "none"
    for n in split_names(world):   # a split structure's parts: part k made while the last move made k or more of it
        for k in range(1, SPLIT_CAP + 1):
            world.objs.setdefault(split_region(n, k), None)
            out[split_region(n, k)] = n if counts.get(n, 0) >= k else "none"
    world.objs.setdefault("pressure_kingzone", None)   # the king zone's pressure, graded (perceived; not territory: the user's to map;
    out["pressure_kingzone"] = kingzone_pressure(world)   # not kingzone_*: give() reads those as strategic territory)
    return out


def predicted(world, move, b, changes, current, push, me):
    """For a move on offer (b: the board after it), its structures as predictions: `struct_<name>_<name>` where it would make one the
    region doesn't show now, `struct_<name>_none` where the region shows one this move wouldn't make. changes / current: push_predictions'
    plan states (plan -> state) after and now."""
    from plansworld import square_name
    memo = world._plan_memo
    before = plans.turned(world.board, me)
    pb = {square_name(sq): st for (k, sq), st in current.items() if k == "piece"}
    pa = dict(pb)
    for (k, sq), st in changes.items():
        if k == "piece":
            pa[square_name(sq)] = st
    cnt = made_counts(before, b, move, me, memo, owns_squares(world), pb, pa)
    got = {n: c > 0 for n, c in cnt.items()}
    world.__dict__.setdefault("_struct_pred", {})[(world.board.zobrist_hash(), move.uci())] = frozenset(n for n, v in got.items() if v)
    #   (every structure each move on offer would make, kept by position and move: the advice climb's guide, leela_climb.guided)
    world.__dict__.setdefault("_struct_pred_counts", {})[(world.board.zobrist_hash(), move.uci())] = dict(cnt)
    out = []
    for n in NAMES:
        now = world.shown.get(region(n), "none")
        new = n if got[n] else "none"
        if new != now:
            out.append((f"{region(n)}_{new}", 2, frozenset({("p0", "struct+move")}), f"struct+0_{new}", (push,)))
    for n in split_names(world):   # a split structure's parts, each predicted as its own region
        for k in range(1, SPLIT_CAP + 1):
            now = world.shown.get(split_region(n, k), "none")
            new = n if cnt[n] >= k else "none"
            if new != now:
                out.append((f"{split_region(n, k)}_{new}", 2, frozenset({("p0", "struct+move")}), f"struct+{k}_{new}", (push,)))
    return out
