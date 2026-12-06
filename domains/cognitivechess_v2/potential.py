"""Potential forces (LADDER.md, rung 1e; the user's idea). A move on offer is an open force slot, and it carries the force it would exert, read from the position before it's tried.

Gerundelle is unchanged: ForceMind is a Mind whose invitations enter the tournament with that force as their activation, where every invitation otherwise enters at 1.0.
"""
from molecules import Mind
from sov_agent import inv_id

HANGING, PRESSED, QUIET = 3.0, 2.0, 1.0   # the force a move would put on what it reaches (my scale, not piece values)


def potential(world):
    """push id -> the force that move would exert: onto an enemy piece with no reserve against it, onto one held by a defender, or none."""
    out = {}
    if getattr(world, "potential_flat", False):   # (every move enters alike: a world where quiet moves aren't outweighed by captures and
        return {inv_id(inv): QUIET for inv in world.invitations()}   # threats — the user, 2026-11-25, "increase the variety")
    states = world.states()
    kinds = {}   # (FORCE_RECORD: each push's kind of force — take or reach, onto hanging or pressed — and its target squares)
    for inv in world.invitations():
        move = world.offers().get(inv[0])
        force = QUIET
        kind_, targets_ = None, ()
        if move is not None:
            target = move.final_square
            taken = next((o for o, sq in world.where.items() if sq == target and world.board.colors[target] != world.board.colors[move.from_square]), None)
            if taken is not None:
                force = HANGING if states.get(f"{taken}_bearing") == "hanging" else PRESSED
                kind_, targets_ = ("take_hanging" if force == HANGING else "take_pressed"), (target,)
                if getattr(world, "potential_net", False) and leaves_own_hanging(world, move):
                    force = QUIET   # (a capture that leaves a piece of its own hanging exerts no free force: the user, 2026-11-25,
                    #                 "but doesn't hxg6 leave a piece hanging?" — 22...hxg6 entered at 3.0, Bh6 at 1.0, the bishop lost)
        if move is not None and getattr(world, "potential_reach", False) and force < HANGING:
            reach = reach_force(world, move)   # (the force it exerts on what it reaches from where it lands, not only what it takes: the
            if reach > force and not (getattr(world, "potential_net", False) and leaves_own_hanging(world, move)):   # user, 2026-11-25,
                force = reach   # 13...Rd8 hitting the queen on d2, entered at 1.0)
                kind_, targets_ = ("reach_hanging" if force == HANGING else "reach_pressed"), reach_targets(world, move)
        if move is not None and getattr(world, "win_always", False) and gives_mate(world, move):
            force = HANGING   # (a mating move: force onto their king with no reserve against it — the strongest, as onto a piece
            #                   with none; the user, 2026-11-25: 43...Qf2# entered at 1.0, Bxc5 of a loose pawn at 3.0)
        out[inv_id(inv)] = force
        if kind_ is not None and force > QUIET:
            kinds[inv_id(inv)] = (kind_, tuple(targets_))
    world._potential_kinds = kinds
    return out


def reach_targets(world, move):
    """FORCE_RECORD: the enemy pieces (their king aside) the moved piece attacks from where it lands, by square."""
    import chess
    b = chess.Board(world.board.to_fen())
    mv = chess.Move(move.from_square, move.final_square, promotion=getattr(move, "promotion", None) or None)
    if mv not in b.legal_moves:
        return ()
    me = b.turn
    b.push(mv)
    return tuple(sq for sq in b.attacks(mv.to_square) if b.piece_at(sq) and b.piece_at(sq).color != me
                 and b.piece_at(sq).piece_type != chess.KING)


def reach_force(world, move):
    """The force the moved piece exerts from where it lands on the enemy pieces it then attacks (their king aside): HANGING onto one
    undefended or worth more than the mover, PRESSED onto one defended; QUIET if it attacks none (python-chess's attack reading)."""
    import chess
    b = chess.Board(world.board.to_fen())
    mv = chess.Move(move.from_square, move.final_square, promotion=getattr(move, "promotion", None) or None)
    if mv not in b.legal_moves:
        return QUIET
    me = b.turn
    b.push(mv)
    val = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}
    mover = val[b.piece_at(mv.to_square).piece_type]
    best = QUIET
    for sq in b.attacks(mv.to_square):
        p = b.piece_at(sq)
        if p is None or p.color == me or p.piece_type == chess.KING:
            continue
        if not b.is_attacked_by(not me, sq) or val[p.piece_type] > mover:
            return HANGING
        best = PRESSED
    return best


def gives_mate(world, move):
    """Whether the move checkmates (python-chess on the board as it stands)."""
    import chess
    b = chess.Board(world.board.to_fen())
    mv = chess.Move(move.from_square, move.final_square, promotion=getattr(move, "promotion", None) or None)
    if mv not in b.legal_moves:
        return False
    b.push(mv)
    return b.is_checkmate()


def leaves_own_hanging(world, move):
    """Whether the move leaves a piece of the mover's own hanging (the world's bearing reading, effective_bearing, on the board after the
    move; the piece moved read where it lands): one it makes hang or one it leaves hanging."""
    import chess
    eb = getattr(world, "effective_bearing", None)
    if eb is None:
        return False
    me = bool(world.board.colors[move.from_square])
    B = type(world.board)
    fen = world.board.to_fen()
    before = chess.Board(fen)
    mv = chess.Move(move.from_square, move.final_square, promotion=getattr(move, "promotion", None) or None)
    if mv not in before.legal_moves:
        return False
    after = before.copy()
    after.push(mv)
    b0, b1 = B.from_fen(fen), B.from_fen(after.fen())
    read = lambda b, sq: (lambda r: r[0] if isinstance(r, tuple) else r)(eb(b, sq, me))
    traded = False
    if before.is_capture(mv):   # (a trade: the capture's exchange even or better — its own piece taken back is the price of the one it
        import assume           #  took, not a piece left hanging; 2026-11-25, 14...Qxe3 fxe3 entered at 1.0)
        traded = assume.see(before, mv) >= 0
    for sq in chess.SQUARES:
        p = after.piece_at(sq)
        if p is None or p.color != me or p.piece_type == chess.KING:
            continue
        if traded and sq == mv.to_square:
            continue
        if read(b1, sq) not in ("hanging", "forkable", "trapped"):   # (a lost bearing: hanging, or forkable/trapped where the world reads them)
            continue
        return True   # (hanging after it, whether the move left it so or left it as it was: the user, "doesn't hxg6 leave a piece hanging?")
    return False


FORCE_RECORD = False   # (the potential forces as territory's weights are: the scale (hanging 3, pressed 2) a reading, its worth the lived
#   record of each kind of force — cashed (the target fell to the mind) or answered (it moved away, or nothing of the mind's presses it
#   now) — (cashed + 1) / (cashed + answered + 2), times 2 so a kind with no record enters as before (my scale); a kind whose record goes
#   both ways split on the facts its pushes were decided in (Meta.outcome, Meta.boundary) and read in its half; unresolved mints
#   nothing; and a push enters at its force now (FRESH_POTENTIAL). Game 2: the queen's "hanging" reaches, answered move after move,
#   entered at 3.0 every time)
FORCE_WAIT = 2   # (how many of the mind's own moves a force is given to cash before it is let go unresolved: my number)
FRESH_POTENTIAL = False   # (a move already in the pool re-enters at its potential force now; 2026-11-25)


class ForceMind(Mind):
    """A Mind whose invitations enter with their potential force as activation."""

    potentials = {}

    def present(self, m, act=1.0):
        if (FRESH_POTENTIAL or FORCE_RECORD) and m.id in self.potentials and m.id in self.pool:   # (a move perceived again enters at its force now, not the
            self.pool[m.id].act = self.potentials[m.id]   #  force it had in an earlier position: the user, 2026-11-25 — at 16..., Rc8
            #   still at 2.0 and Bxf3 at 3.0 from 15..., in the "quiet moves" world too, and b6 at 1.0; what the tick adds after stands)
        return super().present(m, act=max(act, self.potentials.get(m.id, act)))


def feel(agent, world):
    """Before the agent perceives: the potential forces of what's on offer now."""
    agent.mind.potentials = potential(world)
    if FORCE_RECORD:
        force_record(agent, world)


def force_record(agent, world):
    """FORCE_RECORD: the force a move was made with, resolved by what was lived; each push's force now read through its kind's record."""
    st = agent.__dict__.setdefault("force_state", dict(pending=[], cases={}, splits={}, moves=0, last_t=None, prev={}, prev_facts=None,
                                                         log=[]))
    me_turn = world.board.turn == (1 if world.me else 0)
    last = agent.__dict__.get("_last_own_push")
    if last is not None and last[0] != st["last_t"]:   # a move of the mind's made since: recorded with the force it entered with
        st["last_t"] = last[0]
        st["moves"] += 1
        pid = inv_id(last[1])
        if pid in st["prev"]:
            kind, tsq = st["prev"][pid]
            tids = [o for o, sq in world.where.items() if sq in tsq] if tsq else []
            facts_ = (st["prev_facts"] or frozenset()) | st.get("prev_effects", {}).get(pid, frozenset())   # (the case carries the
            #   world's own prediction for the push made — the mover's predicted bearing among it — so a split can see the push, not only
            #   the position)
            st["pending"].append(dict(moves=st["moves"], pid=pid, kind=kind, targets=tids, facts=facts_, t=last[0]))
    if me_turn:   # (judged with the mind to move: the opponent has answered)
        for item in list(st["pending"]):
            taken = [o for o in item["targets"] if world.where.get(o) is None]
            live = [o for o in item["targets"] if world.where.get(o) is not None]
            mine = bool(world.me)
            if taken:
                out = 1   # cashed
            elif not any(world.board.is_attacked_by(world.where[o], mine) for o in live):
                out = -1   # answered: moved off, or nothing of the mind's presses it now
            elif st["moves"] - item["moves"] >= FORCE_WAIT:
                st["pending"].remove(item)   # let go: neither cashed nor answered
                st["log"].append((agent.mind.t, item["pid"], item["kind"], "unresolved"))
                continue
            else:
                continue
            st["pending"].remove(item)
            st["log"].append((agent.mind.t, item["pid"], item["kind"], "cashed" if out > 0 else "answered"))
            if item["facts"] is not None:
                _force_case(agent, st, item["kind"], item["facts"], out)
    facts = frozenset(agent.facts_now())
    kinds = getattr(world, "_potential_kinds", {}) or {}
    invs_now = {inv_id(i): i for i in world.invitations()}
    pots = agent.mind.potentials
    for pid, (kind, _) in kinds.items():
        eff_ = frozenset(world.effects_after(invs_now[pid]) or ()) if pid in invs_now else frozenset()
        x = _force_reading(st, kind, facts | eff_)   # (read with the push's own prediction, as its cases were filed)
        hs = [h for h in st["cases"].get(kind, []) if _force_reading(st, kind, h[1]) == x]
        if hs and pid in pots:
            trust = (sum(h[2] > 0 for h in hs) + 1) / (len(hs) + 2)
            pots[pid] = max(QUIET, QUIET + (pots[pid] - QUIET) * min(1.0, 2.0 * trust))   # (trust only discounts: a kind with no record
            #   enters as its reading has it, a kind answered falls toward quiet, none rises above its reading — first x 2 trust, uncapped)
    st["prev"], st["prev_facts"] = dict(kinds), facts
    invs_ = {inv_id(i): i for i in world.invitations()}
    st["prev_effects"] = {pid: frozenset(world.effects_after(invs_[pid]) or ()) for pid in kinds if pid in invs_}


def _force_reading(st, kind, facts):
    while kind in st["splits"]:
        kind = st["splits"][kind]["yes"] if st["splits"][kind]["tag"] in facts else st["splits"][kind]["no"]
    return kind


def _force_case(agent, st, kind, facts, outcome):
    """A lived case of a kind of force; a reading of it that went both ways split on the separating fact (Meta.outcome's test,
    Meta.boundary), or marked unexplained (Meta.unexplained) when no fact separates it."""
    from molecules import Meta
    root = kind.split("|")[0]
    cases = st["cases"].setdefault(root, [])
    cases.append((agent.mind.t, frozenset(facts), outcome))
    for _ in range(8):
        by = {}
        for h in cases:
            by.setdefault(_force_reading(st, root, h[1]), []).append(h)
        again = False
        for x, hx in by.items():
            g_, b_ = sum(h[2] > 0 for h in hx), sum(h[2] < 0 for h in hx)
            if x in st["splits"] or not (g_ >= 2 and b_ >= 2 and min(g_, b_) / (g_ + b_) >= 0.25):
                continue
            tag = Meta.boundary(None, [(h[0], h[1], h[2]) for h in hx])
            if tag is None:
                if agent.mind.meta is not None:
                    agent.mind.meta.unexplained.add(f"force:{x}")
                continue
            st["splits"][x] = dict(tag=tag, yes=f"{x}|{tag}", no=f"{x}|not_{tag}", t=agent.mind.t)
            if agent.mind.meta is not None:
                agent.mind.meta.unexplained.discard(f"force:{x}")
            again = True
        if not again:
            break
