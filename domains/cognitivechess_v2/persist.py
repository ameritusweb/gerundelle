"""What the mind takes for granted (the user, 2026-11-22: "have the SOV figure out if a certain structure has even been a reason for
gaining territory or only lost territory; like that rook stranded at its original position"; "when a certain force or potential force
structure persists, so you take it for granted"; "it basically opens up an SOV unknown, which creates a tournament pull"; "build it").

- A structure: for each piece of the mind's (not pawns, not the king), its potential force as its own pieces block it — the squares of
  its own pieces standing first on its lines (a line piece) or on its jumps (a knight): its signature. Named relative, for the ledger:
  (its kind, "boxed" when it has no move at all, else "blocked" when any line or jump is), so it carries across games and squares.
- Persisting: the same signature over PERSIST of the mind's decisions — taken for granted, never read (the mind reads changes).
- The ledger (agent.structure_ledger {key: [gains, losses]}): a piece of its own lived lost while standing in a persisting structure —
  a loss for the key; a capture made by a piece standing in one — a gain.
- An unknown: a key with LEDGER_MIN losses or more and no gain opens, for every piece standing in such a structure now, a register row
  structure_<piece> flagged unknown, its unknown state "structure_<piece>_changed": an ownership slot of its own kind, which pulls (the
  register's open slots; the slot's want, the changed state). The world names that effect for each move that would change the piece's
  signature (plansworld.push_predictions, world.persist_read). Changed: the unknown closes, and the region is held.
Hooks: rung4p.DreamingPlayer.perceive (world.persist_read). Log: agent.persist_log."""
import plans

PERSIST, LEDGER_MIN = 3, 2   # (decisions a signature must stand to be taken for granted; losses, with no gain, to open an unknown; my choices)
KIND = {2: "knight", 3: "bishop", 4: "rook", 5: "queen"}
_LINES = {3: ((1, 1), (1, -1), (-1, 1), (-1, -1)), 4: ((1, 0), (-1, 0), (0, 1), (0, -1)),
          5: ((1, 1), (1, -1), (-1, 1), (-1, -1), (1, 0), (-1, 0), (0, 1), (0, -1))}
_JUMPS = ((1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2))


def signature(board, sq, me):
    """(the squares of its own pieces blocking its potential force, whether it has any move at all) for the piece on sq, or None."""
    k = board.pieces[sq]
    if k not in KIND or bool(board.colors[sq]) != me:
        return None
    f0, r0 = sq % 8, sq // 8
    block, free = set(), 0
    steps = [((df, dr), True) for df, dr in _LINES.get(k, ())] if k != 2 else [(j, False) for j in _JUMPS]
    for (df, dr), slide in steps:
        f, r = f0 + df, r0 + dr
        while 0 <= f < 8 and 0 <= r < 8:
            q = r * 8 + f
            if board.pieces[q]:
                if bool(board.colors[q]) == me:
                    block.add(q)
                else:
                    free += 1
                break
            free += 1
            if not slide:
                break
            f, r = f + df, r + dr
    return frozenset(block), free == 0


def key_of(kind, sig):
    if sig is None or not sig[0]:
        return None
    return (KIND[kind], "boxed" if sig[1] else "blocked")


def observe(agent):
    """At its turn: each piece's signature and how long it has stood; the ledger from what was lived since; unknowns opened and closed."""
    w = agent.world
    me = bool(w.me)
    b = w.board
    t = agent.mind.t
    decisions = len(agent.__dict__.get("reason_log") or ())
    track = agent.__dict__.setdefault("_persist", {})   # piece -> [signature, key, since (decisions)]
    ledger = agent.__dict__.setdefault("structure_ledger", {})
    log = agent.__dict__.setdefault("persist_log", [])
    terr = agent.mind.territory
    now = {}
    for o, sq in w.where.items():
        if sq is None or not o.startswith("white_" if me else "black_"):
            continue
        sig = signature(b, sq, me)
        if sig is None:
            continue
        now[o] = sig
        old = track.get(o)
        if old is None or old[0] != sig:
            track[o] = [sig, key_of(b.pieces[sq], sig), decisions]
    for o in [o for o in track if o not in now]:   # (a piece no longer on the board leaves the record: 2026-11-22, two knights taken
        del track[o]                                # stayed in it, and their unknowns opened and closed every slice)
    persisting = {o: v for o, v in track.items() if v[1] is not None and decisions - v[2] >= PERSIST}
    # the ledger: pieces lived lost since its last turn, and captures its pieces made
    seen_l = agent.__dict__.get("_persist_lessons", 0)
    lessons = agent.__dict__.get("lived_lessons") or []
    for les in lessons[seen_l:]:
        eff = str(les["effect"])
        if "_bearing_" not in eff:
            continue
        o = eff.split("_bearing_", 1)[0]
        v = agent.__dict__.get("_persist_prev", {}).get(o)
        if v is not None:
            rec = ledger.setdefault(v, [0, 0])
            rec[1] += 1
            log.append((t, "loss", v, o))
    agent._persist_lessons = len(lessons)
    last = agent.__dict__.get("_last_own_push")
    if last and last[0] != agent.__dict__.get("_persist_move"):
        agent._persist_move = last[0]
        took = agent.__dict__.get("_persist_material")
        mover = last[1][1] if len(last[1]) > 1 else None
        if took is not None and mover in agent.__dict__.get("_persist_prev", {}) and _theirs_count(b, me) < took:
            v = agent._persist_prev[mover]
            rec = ledger.setdefault(v, [0, 0])
            rec[0] += 1
            log.append((t, "gain", v, mover))
    agent._persist_prev = {o: v[1] for o, v in persisting.items()}
    agent._persist_material = _theirs_count(b, me)
    # unknowns: opened for pieces standing in a loss-only structure; closed when the structure changes
    opened = agent.__dict__.setdefault("structure_unknowns", {})   # region -> (piece, signature at opening)
    for r, (o, sig0) in list(opened.items()):
        if o not in now:   # the piece gone: its unknown closes with it, nothing held (being taken is not the structure changed)
            row = terr.rows.get(r)
            if row is not None:
                row.pop("unknown", None)
            del opened[r]
            log.append((t, "gone", r))
            continue
        if now.get(o) != sig0:
            row = terr.rows.get(r)
            if row is not None:
                row.pop("unknown", None)
            agent.track_region(r, True)
            del opened[r]
            log.append((t, "changed", r))
    for o, v in persisting.items():
        rec = ledger.get(v[1])
        r = f"structure_{o}"
        if rec and rec[1] >= LEDGER_MIN and rec[0] == 0 and r not in opened:
            row = terr.row(r)
            row["unknown"] = True
            row["unknown_states"] = {f"{r}_changed"}
            opened[r] = (o, v[0])
            log.append((t, "unknown", r, v[1], tuple(rec)))


def _theirs_count(b, me):
    return sum(1 for q in range(64) if b.pieces[q] and bool(b.colors[q]) != me)


def effects(world, move, b_after, push):
    """The world's effect for a move that changes a piece's structure the mind holds an unknown on: structure_<piece>_changed."""
    agent = world.__dict__.get("_noticed_by")
    opened = (agent.__dict__.get("structure_unknowns") or {}) if agent is not None else {}
    if not opened:
        return []
    me = bool(world.me)
    out = []
    for r, (o, sig0) in opened.items():
        sq = world.where.get(o)
        if sq is None:
            continue
        at = move.final_square if move.from_square == sq else sq
        sig = signature(b_after, at, me)
        if sig != sig0:
            out.append((f"{r}_changed", 2, frozenset(), "structure+0_changed", (push,)))
    return out
