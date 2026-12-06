"""Challenging assumptions (POC; the user, 2026-11-20: "you have to challenge the assumption with a tool, either Stockfish or minimax. Do I
really 'have' to lose this knight"; "if it figures out that the assumption is wrong, can it reason about what led to the wrong
assumption? since it has interpretability"; "let's do a POC and test it").

- An assumption: every move on offer leaves one of the mind's own pieces hanging, as its own one-move reading says (world.effects_after,
  the bearings): the mind is about to accept a loss as forced.
- The tool (POC; my reading, to the user's "minimax"): two plies over material by static exchange (analyze_vs_random.see): for each move
  on offer, what it wins outright, less the best capture Black then has (Black to move, legal moves only, so a check limits the reply).
  An assumption is broken when some move comes out at least even (net >= 0), where the mind's reading saw a loss under every move.
  Simpler than the full territory reading; labelled so.
- Why it was wrong: the refuting move against the mind's reading, classified from the board: it gives check (the reply is forced), it
  captures the attacker, it counter-attacks (leaves a black piece worth at least the hanging one en prise), it moves the hanging piece,
  or it defends it. -> (move uci, net, kinds).
Read by rung4p.DreamingPlayer.perceive (Params.challenge_assumptions)."""
import chess
import chess.engine

from analyze_vs_random import VAL, see, winning_captures


def net_after(board, m):
    """Material White comes out with over two plies: what m wins outright (SEE of a capture) less Black's best winning capture after."""
    gain = see(board, m) if board.is_capture(m) else 0
    b = board.copy(stack=False)
    b.push(m)
    if b.is_checkmate():
        return 100
    theirs = winning_captures(b)
    if NET_NEW_ONLY:   # (only the captures the move newly allows: one already on offer before it, as good or better, isn't the move's —
        before = board.copy(stack=False)   # "blame only where the move made a difference", the user, 2026-11-21; 2026-11-25, f6 told
        before.turn = not before.turn       #  5 times it hangs the b8 knight, already loose each time)
        before.ep_square = None
        pre = winning_captures(before) if before.is_valid() else {}
        theirs = {sq: v for sq, v in theirs.items()
                  if not (sq in pre and pre[sq] >= v and sq != m.to_square and sq != m.from_square)}
    if NET_SEE_ONCE and board.is_capture(m):   # (the exchange on the square was counted in the SEE: their recapture there isn't theirs to
        theirs = {sq: v for sq, v in theirs.items() if sq != m.to_square}   # win again — 2026-11-25, 14...Qxe3 fxe3, an even trade, read -9)
    return gain - max(theirs.values(), default=0)


NET_NEW_ONLY = False   # (net_after: only the captures the move newly allows count against it; the user, 2026-11-25)
NET_SEE_ONCE = False   # (net_after: a capture's exchange counted once, the user, 2026-11-25; first a trade read as losing the piece)


def hanging_now(board):
    """White's pieces Black can win now (Black to move as if): {square: SEE gain}."""
    b = board.copy(stack=False)
    b.turn = chess.BLACK
    b.ep_square = None
    return winning_captures(b) if b.is_valid() else {}


def challenge(fen, ucis):
    """The tool: over the moves on offer (ucis), the best by net_after. -> (uci, net) or None."""
    board = chess.Board(fen)
    best = None
    for u in ucis:
        m = chess.Move.from_uci(u)
        if m not in board.legal_moves:
            continue
        n = net_after(board, m)
        if best is None or n > best[1]:
            best = (u, n)
    return best


def why(fen, uci):
    """What the refuting move does that the one-move reading missed, read as force relations (the user's review, 2026-11-20: the chess
    teaching names "check, capture the attacker, counter-threat" are close to authoring; read the kind from the force structure the world
    already gives). The board's presses (a piece presses a square it attacks; python-chess's attacks, which the world's press_map matches,
    check_chessboard.py) before and after the move:
    - presses_their_king: the moved piece presses their king;
    - lands_on_presser: it lands on a square whose piece pressed one of mine that was hanging;
    - presses_unbacked_theirs: it presses a piece of theirs that nothing of theirs presses back;
    - presses_my_pressed_square: it presses the square of a piece of mine that was hanging (another than itself);
    - pressed_piece_moved: the piece moved was one of mine that was hanging. -> sorted kinds"""
    board = chess.Board(fen)
    m = chess.Move.from_uci(uci)
    threatened = hanging_now(board)
    kinds = set()
    b = board.copy(stack=False)
    b.push(m)
    to = m.to_square
    presses = b.attacks(to)   # what the moved piece presses from where it lands
    king = b.king(chess.BLACK)
    if king is not None and king in presses:
        kinds.add("presses_their_king")
    pressers = {sq for t in threatened for sq in board.attackers(chess.BLACK, t)}
    if to in pressers:
        kinds.add("lands_on_presser")
    for sq in presses:
        pc = b.piece_at(sq)
        if pc is not None and pc.color == chess.BLACK and pc.piece_type != chess.KING and not b.attackers(chess.BLACK, sq):
            kinds.add("presses_unbacked_theirs")
            break
    if any(t in presses for t in threatened if t != m.from_square):
        kinds.add("presses_my_pressed_square")
    if m.from_square in threatened:
        kinds.add("pressed_piece_moved")
    return sorted(kinds) or ["other"]


def with_commitments(out, invs):
    """A move's told gain or loss carried to every commitment on offer now whose sequence starts with that move (2026-11-20: the tool's
    answer is kept per position, but commitments appear and change from slice to slice; first they were mapped once, when the answer was
    computed, and a commitment offered a slice later for the same losing move won with nothing told against it)."""
    full = dict(out)
    for c, inv in invs.items():
        if inv[0] == "commit" and inv[2] != "standing":
            first = str(inv[2]).split("+", 1)[0]
            if first in out:
                full[c] = out[first]
    return full


def challenge_now(agent, invs):
    """Params.challenge_assumptions, once a slice before the mind thinks (rung4p.DreamingPlayer.perceive). The mind's own one-move
    reading (world.effects_after; the bearings shown now): for each move on offer, its own pieces left hanging after it (hanging now and
    not freed by the move, or made hanging by it). An assumption stands when every move on offer leaves one: a loss taken as forced. The
    tool is asked; if a move comes out at least even, the assumption is broken: -> {that move's id: what the reading said it would lose,
    in the mind's own currency: the sum of world.region_weight over the pieces' bearings, 1 + reach, not material (the exchange
    evaluation only decides whether the line works; the user's review)}, set as agent.assumption_breaks (SovAgent.defense_now adds it, at credulity, as a told gain), and why is written:
    the move prevents each loss the reading predicted (told), and "assumption:hanging" is conditioned by the kind of resource the reading
    missed (worked). Logged in agent.assumption_log. One challenge per position (memo)."""
    w = agent.world
    und = agent.mind.understanding
    key = w.board.zobrist_hash()
    memo = agent.__dict__.setdefault("_assume_memo", {})
    if key in memo:
        agent.assumption_breaks = with_commitments(memo[key], invs)
        return agent.assumption_breaks
    mine = "white_" if w.me else "black_"
    hanging_now_ = {o[: -len("_bearing")] for o, d in w.shown.items() if o.startswith(mine) and o.endswith("_bearing") and d == "hanging"}
    pushes = {c: inv for c, inv in invs.items() if inv[0] not in ("commit", "ask") and " " in str(inv[0])}
    if not pushes:
        memo[key] = {}
        agent.assumption_breaks = {}
        return {}
    left = {}
    for c, inv in pushes.items():
        effs = set(w.effects_after(inv) or ())
        freed = {e[: -len("_bearing_free")] for e in effs if e.endswith("_bearing_free")} | \
                {e[: -len("_bearing_pressed")] for e in effs if e.endswith("_bearing_pressed")}
        made = {e[: -len("_bearing_hanging")] for e in effs if e.startswith(mine) and e.endswith("_bearing_hanging")}
        left[c] = (hanging_now_ - freed) | made
    out = {}
    if all(left.values()):   # every move leaves a piece of its own hanging: the loss is taken as forced
        fen = w.board.to_fen()
        by_uci = {str(inv[0]).split(" ", 1)[1]: c for c, inv in pushes.items()}
        best = challenge(fen, list(by_uci))
        log = agent.__dict__.setdefault("assumption_log", [])
        if best is not None and best[1] >= 0 and agent.__dict__.get("assume_no_act"):   # the control arm: asked, the answer not acted on
            log.append((agent.mind.t, fen, best[0], best[1], why(fen, best[0]), sorted(left[by_uci[best[0]]]), True))
        elif best is not None and best[1] >= 0:   # broken: some move comes out at least even
            c = by_uci[best[0]]
            rw = getattr(w, "region_weight", None) if agent.mind.p.region_weights else None
            weight = sum((rw(f"{p}_bearing") if rw else 1) for p in left[c]) or 1
            out[c] = weight
            kinds = why(fen, best[0])
            for p in left[c]:
                und.add(c, "prevents", f"{p}_bearing_hanging", "told")
            for k in kinds:
                und.add("assumption:hanging", "conditioned_by", f"resource:{k}", "worked")
            log.append((agent.mind.t, fen, best[0], best[1], kinds, sorted(left[c]), True))
        else:
            log.append((agent.mind.t, w.board.to_fen(), best[0] if best else None, best[1] if best else None, [], [], False))
    if len(memo) > 300:
        memo.clear()
    memo[key] = out
    agent.assumption_breaks = with_commitments(out, invs)
    return agent.assumption_breaks


DEEP_DEPTH, DEEP_PLIES = 8, 4   # (the deeper look: Stockfish's search depth, and how far its best line is played out; my choice)


def deep_net(board, m):
    """The deeper look at a move: Stockfish's best line after it, DEEP_PLIES plies on (theirs first), and the material the mind's side
    comes out with (P1 N3 B3 R5 Q9), and the squares of its pieces lost on the way. -> (net, lost squares) or None."""
    import mate_oracle
    b = board.copy(stack=False)
    me = b.turn
    before = sum(VAL.get(p.piece_type, 0) * (1 if p.color == me else -1) for p in b.piece_map().values() if p.piece_type != chess.KING)
    b.push(m)
    if b.is_game_over():
        return None
    try:
        info = mate_oracle.engine().analyse(b, chess.engine.Limit(depth=DEEP_DEPTH), game=object())
    except Exception:
        return None
    lost = []
    for mv in (info.get("pv") or [])[:DEEP_PLIES]:
        if mv not in b.legal_moves:
            break
        if b.turn != me and b.piece_at(mv.to_square) and b.piece_at(mv.to_square).color == me:
            lost.append(mv.to_square)
        b.push(mv)
    after = sum(VAL.get(p.piece_type, 0) * (1 if p.color == me else -1) for p in b.piece_map().values() if p.piece_type != chess.KING)
    return after - before, lost


def move_kind(board, m):
    """An assumption's kind, from force structure (the user's review: no taught names): whether the move lands on a square they press,
    and whether it takes a piece. -> e.g. "lands_pressed:takes" """
    pressed = board.is_attacked_by(not board.turn, m.to_square)
    return f"{'lands_pressed' if pressed else 'lands_free'}:{'takes' if board.is_capture(m) else 'quiet'}"


def challenge_fear(agent, c, inv, effs, board, out):
    """A predicted loss is an assumption (the user, 2026-11-21: "did it challenge the assumption of the queen in danger?", then "ok"):
    the move's one-move reading (effs) leaves pieces of the mind's own in bearings outside their regions' held states (the register's
    held_states), a loss it fills in that Black takes. Its kind is the move's kind with ":fears_piece"; trust in it is its record
    (agent.fear_record: [held, broken]), challenged by open-mindedness as challenge_safety's assumptions are. The tool (net_after, two
    plies): the move comes out at least even, the fear is broken: a told gain of what was feared (the regions' weights, at credulity in
    SovAgent.defense_now, as a broken loss assumption in challenge_now), the move prevents each feared loss (told), and the fear's kind
    conditioned by the break (worked). Otherwise it held. Logged in agent.fear_log (t, kind, trust, net, broken)."""
    w = agent.world
    mind = agent.mind
    om = mind.p.open_mindedness
    terr = mind.territory
    mine = "white_" if w.me else "black_"
    feared = []
    for e in effs:
        if not (e.startswith(mine) and "_bearing_" in e):
            continue
        r = agent.owner_of(e)
        row = terr.rows.get(r) or {}
        if e not in (row.get("held_states") or ()):
            feared.append((e, r))
    if not feared:
        return
    m = chess.Move.from_uci(str(inv[0]).split(" ", 1)[1])
    if m not in board.legal_moves:
        return
    kind = move_kind(board, m) + ":fears_piece"
    rec = agent.__dict__.setdefault("fear_record", {})
    held, broken = rec.get(kind, [0, 0])
    trust = (held + 1) / (held + broken + 2)
    threshold = om / (1.0 + om)
    if not (trust <= threshold or (held + broken) < round(5 * om)):
        return   # trusted enough: the fear stands untested
    n = net_after(board, m)
    log = agent.__dict__.setdefault("fear_log", [])
    und = mind.understanding
    if n >= 0:
        weigh = agent.region_weigher()
        out[c] = out.get(c, 0) + sum(weigh(r) for _, r in feared)
        for e, _ in feared:
            und.add(c, "prevents", e, "told")
        und.add(f"assumption:fear:{kind}", "conditioned_by", "broken", "worked")
        rec[kind] = [held, broken + 1]
    else:
        rec[kind] = [held + 1, broken]
    log.append((mind.t, kind, round(trust, 3), n, n >= 0))


def challenge_safety(agent, invs):
    """POC v2 (the user, 2026-11-20: "assumed" as a provenance — what the mind fills in itself, held until tested; "it can't be a static
    number, it needs to be dynamic based on temperament"). Each move on offer whose one-move reading (world.effects_after) leaves none of
    the mind's pieces newly hanging is assumed safe. Trust in an assumed kind (move_kind) is its record: (held + 1) / (held + broken + 2),
    1/2 untested. Params.open_mindedness (a temperament, >= 0) sets when trust is low enough to challenge: challenged while trust <=
    open_mindedness / (1 + open_mindedness) (so 0 never challenges, 1 challenges at 1/2 and below, larger more). Challenged moves go to
    the tool (two plies by SEE, net_after); broken (net < 0): the move gets a told loss of what its pieces left winnable weigh in region
    weights (agent.assumption_breaks, negative; SovAgent.defense_now adds it at credulity), the kind's record counts a break, and the SOV
    writes the move causes that loss (told) and the kind's assumption conditioned by the break (worked). Held: the record counts it, and
    the move's safety is told (tested), no longer assumed. One challenge per position (memo); log in agent.safety_log."""
    w = agent.world
    p = agent.mind.p
    om = getattr(p, "open_mindedness", None)
    if om is None:
        return {}
    key = w.board.zobrist_hash()
    memo = agent.__dict__.setdefault("_safety_memo", {})
    kinds_by_pos = agent.__dict__.setdefault("_assumed_kinds", {})   # position -> {move id: its kind}, the moves assumed safe there
    if key in memo:
        agent._assumed_now = kinds_by_pos.get(key, {})
        agent._assumed_facts = (agent.__dict__.get("_assumed_facts_by") or {}).get(key)   # (LIVED_RECEIPTS: this position's facts)
        agent._tool_held_now = agent.__dict__.setdefault("_tool_held", {}).get(key, {})
        agent.assumption_breaks = with_commitments(memo[key], invs)
        return agent.assumption_breaks
    assumed_here = kinds_by_pos[key] = {}
    agent._assumed_now = assumed_here
    tool_held_here = agent.__dict__.setdefault("_tool_held", {}).setdefault(key, {})   # (moves two plies held here: learned depth)
    agent._tool_held_now = tool_held_here
    rec = agent.__dict__.setdefault("assumed_record", {})   # kind -> [held, broken]
    log = agent.__dict__.setdefault("safety_log", [])
    und = agent.mind.understanding
    mine = "white_" if w.me else "black_"
    board = chess.Board(w.board.to_fen())
    rw = getattr(w, "region_weight", None) if p.region_weights else None
    threshold = om / (1.0 + om)
    out = {}
    facts_here_ = None   # (LIVED_RECEIPTS: the facts this position's moves are decided in, read once)
    hanging_ids, offers = [], {}
    if getattr(w, "question_sacrifices", False):   # (its own pieces it perceives hanging now: the world's bearings as shown)
        import plans as plans_mod
        offers = w.offers()
        hanging_ids = [(o, sq) for o, sq in w.where.items() if sq is not None and w.board.pieces[sq] and w.board.colors[sq] == w.board.turn
                       and w.shown.get(f"{o}_bearing") == "hanging"]
    for c, inv in invs.items():
        if inv[0] in ("commit", "ask") or " " not in str(inv[0]):
            continue
        effs = set(w.effects_after(inv) or ())
        gives = any(e.startswith(mine) and e.endswith("_bearing_hanging") for e in effs)
        if not gives and getattr(w, "question_sacrifices", False) and hanging_ids:   # or a piece already hanging left hanging: the
            mv = offers.get(inv[0])                                                    # reading names no change, the piece still goes
            if mv is not None:                                                         # (11. Qd7+ and 14. Qxe5+: queens already
                after = plans_mod._after(plans_mod.turned(w.board, w.board.turn), mv)   # hanging, the moves filed assumed safe)
                for o, sq in hanging_ids:
                    at = mv.final_square if sq == mv.from_square else sq
                    if after.pieces[at] and after.colors[at] == w.board.turn and w.effective_bearing(after, at, w.board.turn)[0] == "hanging":
                        gives = True
                        break
        if not gives and getattr(w, "question_fears", False):   # a fear (2026-11-21): the reading leaves a piece of its own in a state
            challenge_fear(agent, c, inv, effs, board, out)       # outside the held ones, a loss it assumes Black can take
        if gives and not getattr(w, "question_sacrifices", False):
            continue   # the reading itself sees a loss: not assumed safe
        m = chess.Move.from_uci(str(inv[0]).split(" ", 1)[1])
        if m not in board.legal_moves:
            continue
        kind = move_kind(board, m)
        if gives:   # assumed worth it (the user, 2026-11-21: "why wasn't the assumption questioned???"): a move its own reading says
            kind += ":gives_piece"   # gives up a piece is still offered for what it gains; that it pays is the assumption, its own kind
            #   (world.question_sacrifices; first only moves assumed safe were questioned, and 11. Qd7+, 14. Qxe5+ gave queens for checks)
        if LIVED_RECEIPTS:   # (the kind read in this situation, through the splits its lived cases made: _kind_case)
            if facts_here_ is None:
                facts_here_ = frozenset(agent.facts_now())
                agent._assumed_facts = facts_here_
                fb_ = agent.__dict__.setdefault("_assumed_facts_by", {})
                if len(fb_) > 300:
                    fb_.clear()
                fb_[key] = facts_here_
            kind = _kind_reading(agent, kind, facts_here_)
        assumed_here[c] = kind
        held, broken = rec.get(kind, [0, 0])
        trust = (held + 1) / (held + broken + 2)
        n = net_after(board, m)   # the shadow ground truth: every assumed-safe move tested silently, acted on only if challenged below
        need = round(5 * om)      # evidence an open mind wants before it trusts a kind (the user, 2026-11-20: trust "dynamic based on
        #                           temperament"; first one held challenge lifted trust past the threshold and checking stopped: POC v2's S2)
        challenged = trust <= threshold or (held + broken) < need
        agent.__dict__.setdefault("shadow_log", []).append((agent.mind.t, kind, round(trust, 3), challenged, n < 0))
        if not challenged:
            continue   # trusted enough: the assumption stands untested
        if agent.__dict__.get("assume_no_act"):   # the control: asked, the answer not acted on, nothing recorded
            log.append((agent.mind.t, kind, round(trust, 3), n, False))
            continue
        frozen = agent.__dict__.get("trust_frozen")   # (the measurement arm: trust never learned, the record not updated)
        if n < 0:
            b = board.copy(stack=False)
            b.push(m)
            lost = winning_captures(b)
            worst = max(lost, key=lost.get) if lost else None
            piece = None   # (the piece at risk, named where it stands now; the moved piece by its square of origin; none found, none:
            if worst is not None:   # first a square nothing stood on yet raised StopIteration, 2026-11-21, 3. Qa4+ against Leela)
                at_ = worst if worst != m.to_square else m.from_square
                piece = next((o for o, sq_ in w.where.items() if sq_ == at_), None)
            if worst == m.to_square:
                piece = inv[1]
            weight = (rw(f"{piece}_bearing") if (rw and piece) else (VAL.get(b.piece_type_at(worst), 1) if worst is not None else 1))   # (an en
            #   passant target is an empty square: no piece there to weigh, 1)
            out[c] = -weight
            h_, b_ = rec.get(kind, [0, 0])   # (the record as it stands now: first the counts read before the loop were written back, and
            if not frozen:                   #  several moves of one kind in a position overwrote each other: 323 breaks recorded as none)
                rec[kind] = [h_, b_ + 1]
            if piece:
                und.add(c, "causes", f"{piece}_bearing_hanging", "told")
            und.add(f"assumption:safe:{kind}", "conditioned_by", "broken", "worked")
            log.append((agent.mind.t, kind, round(trust, 3), n, True))
        else:
            deep_broke = False
            if LIVED_RECEIPTS and not getattr(w, "deep_read", False):   # (the tool's clearance a teller's word: kept for what is lived, and
                tool_held_here[c] = kind                                 #  where its record for this kind isn't trusted, the reading's own
                drec = agent.__dict__.setdefault("depth_record", {})     #  loss — the piece it says the move gives — stands)
                dh, db = drec.get(kind, [0, 0])
                if gives and (dh + 1) / (dh + db + 2) <= threshold and (dh + db) >= 1:
                    weight = 0
                    for e in effs:
                        if e.startswith(mine) and e.endswith("_bearing_hanging"):
                            pc_ = e[: -len("_bearing_hanging")]
                            weight += rw(f"{pc_}_bearing") if rw else 1
                    out[c] = -max(1, weight)
                    deep_broke = True   # (not counted held: the clearance wasn't taken)
                    log.append((agent.mind.t, kind, round(trust, 3), n, "tool not trusted"))
            if getattr(w, "deep_read", False):   # two plies held it: is two plies enough for this kind? (learned depth, 2026-11-21)
                drec = agent.__dict__.setdefault("depth_record", {})
                dh, db = drec.get(kind, [0, 0])
                dtrust = (dh + 1) / (dh + db + 2)
                tool_held_here[c] = kind
                if dtrust <= threshold:   # not trusted enough: look deeper
                    dn = deep_net(board, m)
                    agent.__dict__.setdefault("deep_log", []).append((agent.mind.t, kind, round(dtrust, 3), dn[0] if dn else None))
                    if dn is not None and dn[0] < 0:
                        deep_broke = True
                        weight = 0
                        for q in dn[1]:
                            pc = next((o for o, sq_ in w.where.items() if sq_ == (q if q != m.to_square else m.from_square)), None)
                            if q == m.to_square:
                                pc = inv[1]
                            weight += rw(f"{pc}_bearing") if (rw and pc) else VAL.get(board.piece_type_at(q), 1) if board.piece_at(q) else 1
                        out[c] = -max(1, weight)
                        und.add(f"assumption:deep:{kind}", "conditioned_by", "broken", "worked")
                        log.append((agent.mind.t, kind, round(trust, 3), dn[0], True))
            if not deep_broke:
                h_, b_ = rec.get(kind, [0, 0])
                if not frozen:
                    rec[kind] = [h_ + 1, b_]
                log.append((agent.mind.t, kind, round(trust, 3), n, False))
    if len(memo) > 300:
        memo.clear()
        kinds_by_pos.clear()
        kinds_by_pos[key] = assumed_here
    memo[key] = out   # (the moves' answers, kept per position; carried to the commitments on offer at every call)
    agent.assumption_breaks = with_commitments(out, invs)
    return agent.assumption_breaks


BLAME_BACK, BLAME_DEPTH, BLAME_GAP = 8, 10, 200   # (a blame's challenge: how many of its moves back, Stockfish's depth, the gap in
#   centipawns that says a move made a difference; my choices)


def made_difference(fen, uci):
    """Whether, at this position, a move other than `uci` would have done BLAME_GAP better (Stockfish, BLAME_DEPTH): the move made the
    difference. None if it can't be read."""
    import mate_oracle
    b = chess.Board(fen)
    m = chess.Move.from_uci(uci)
    if m not in b.legal_moves:
        return None
    try:
        eng = mate_oracle.engine()
        best = eng.analyse(b, chess.engine.Limit(depth=BLAME_DEPTH), game=object())["score"].pov(b.turn).score(mate_score=10000)
        b.push(m)
        played = -eng.analyse(b, chess.engine.Limit(depth=BLAME_DEPTH), game=object())["score"].pov(b.turn).score(mate_score=10000)
    except Exception:
        return None
    return best - played >= BLAME_GAP


BLAME_ALTS = 8   # (how many other moves are tried, the most plausible first: Stockfish's MultiPV order; my choice)


def prevents(fen, uci, sq, plies):
    """Whether another move than `uci`, at this position, keeps the piece on `sq` alive for `plies` plies of best play by both sides
    (the user, 2026-11-21: "it has to be based on whether another move prevents the downstream blunder", not centipawns): the line after
    each other move is Stockfish's best play (its lines only; the verdict is the piece's), the piece followed if it moves. -> bool or None."""
    import mate_oracle
    b = chess.Board(fen)
    played = chess.Move.from_uci(uci)
    if played not in b.legal_moves or not b.piece_at(sq):
        return None
    me = b.turn
    try:
        eng = mate_oracle.engine()
        infos = eng.analyse(b, chess.engine.Limit(depth=BLAME_DEPTH), multipv=BLAME_ALTS + 1, game=object())
    except Exception:
        return None
    alts = [i["pv"][0] for i in (infos if isinstance(infos, list) else [infos]) if i.get("pv") and i["pv"][0] != played][:BLAME_ALTS]
    for a in alts:
        bb = b.copy(stack=False)
        at = sq if a.from_square != sq else a.to_square
        bb.push(a)
        alive = True
        try:
            line = eng.analyse(bb, chess.engine.Limit(depth=BLAME_DEPTH), game=object()).get("pv") or []
        except Exception:
            continue
        for mv in line[: max(0, plies - 1)]:
            if mv not in bb.legal_moves:
                break
            if bb.turn != me and mv.to_square == at:
                alive = False
                break
            if bb.turn == me and mv.from_square == at:
                at = mv.to_square
            bb.push(mv)
        if alive and bb.piece_at(at) and bb.piece_at(at).color == me:
            return True
    return False


def _material(b, me):
    return sum(VAL.get(p.piece_type, 0) * (1 if p.color == me else -1) for p in b.piece_map().values() if p.piece_type != chess.KING)


def _quiesce(b, me, alpha, beta, depth=6):
    """Captures followed to the end (each side free to stop), from the side to move's view of `me`'s material."""
    stand = _material(b, me)
    maximizing = b.turn == me
    if depth == 0:
        return stand
    if maximizing:
        best = stand
        if best >= beta:
            return best
        alpha = max(alpha, best)
    else:
        best = stand
        if best <= alpha:
            return best
        beta = min(beta, best)
    for mv in [m for m in b.legal_moves if b.is_capture(m)]:
        b.push(mv)
        v = _quiesce(b, me, alpha, beta, depth - 1)
        b.pop()
        if maximizing:
            if v > best:
                best = v
            alpha = max(alpha, v)
        else:
            if v < best:
                best = v
            beta = min(beta, v)
        if alpha >= beta:
            break
    return best


def _minimax(b, me, plies, alpha, beta):
    """`me`'s material after `plies` plies of both sides' best play, captures then followed to the end (alpha-beta)."""
    if b.is_checkmate():
        return -100 if b.turn == me else 100
    if plies == 0 or b.is_game_over():
        return _quiesce(b, me, alpha, beta)
    maximizing = b.turn == me
    best = -1000 if maximizing else 1000
    moves = sorted(b.legal_moves, key=lambda m: not b.is_capture(m))
    for mv in moves:
        b.push(mv)
        v = _minimax(b, me, plies - 1, alpha, beta)
        b.pop()
        if maximizing:
            best = max(best, v)
            alpha = max(alpha, v)
        else:
            best = min(best, v)
            beta = min(beta, v)
        if alpha >= beta:
            break
    return best


def prevents_mm(fen, uci, worth, plies, lived=False):
    """The minimax tool (the user, 2026-11-21: "you would probably use the minimax tool"): whether, at this position, another move than
    `uci` keeps the mind's material loss over `plies` plies of both sides' best play (captures followed out) below `worth`, the lost
    piece's worth, where the move played loses at least it. Material and the rules only. -> bool or None."""
    b = chess.Board(fen)
    played = chess.Move.from_uci(uci)
    if played not in b.legal_moves:
        return None
    me = b.turn
    start = _material(b, me)
    b.push(played)
    v_played = _minimax(b, me, max(0, plies - 1), -1000, 1000)
    b.pop()
    if start - v_played < worth and not lived:   # (by the tool the move didn't lose the piece's worth: the loss came from somewhere
        return False                            #  else; lived: the loss is known to have followed, past the tool's horizon too)
    for alt in b.legal_moves:
        if alt == played:
            continue
        b.push(alt)
        v = _minimax(b, me, max(0, plies - 1), -1000, 1000)
        b.pop()
        if start - v < worth:
            return True
    return False


def force_change(fen, uci, sq):
    """What a move did to the forces on the square `sq` of a piece of its own side (the board's presses before and after it; the user,
    2026-11-21: blame "through the SOV from the force structure"): "moved_into" (the move took that piece onto a square they press),
    "guard_lost" (the moved piece pressed `sq` before and doesn't after: a guard taken away), "line_opened" (one of their pieces presses
    `sq` after that didn't before: the move cleared its line). -> (kind, the square the piece stands on after) or None."""
    b = chess.Board(fen)
    m = chess.Move.from_uci(uci)
    if m not in b.legal_moves:
        return None
    me = b.turn
    at = m.to_square if m.from_square == sq else sq
    guards_before = b.attackers(me, sq)
    theirs_before = b.attackers(not me, sq)
    b.push(m)
    if m.from_square == sq:
        return ("moved_into", at) if b.attackers(not me, at) else None
    if m.from_square in guards_before and m.to_square not in b.attackers(me, at):
        return "guard_lost", at
    if set(b.attackers(not me, at)) - set(theirs_before):
        return "line_opened", at
    return None


def _forces_on(b, sq, me):
    """The forces on `sq`: (its guards, its attackers), as sets of squares."""
    return frozenset(b.attackers(me, sq)), frozenset(b.attackers(not me, sq))


def _relevant(b, sq, me):
    """The moves on offer that change the forces on the square `sq` of `me`'s piece (or move that piece): the structure's own moves
    (the user, 2026-11-21: "prune minimax using the structure"). In check, every legal move."""
    if b.is_check():
        return list(b.legal_moves)
    f0 = _forces_on(b, sq, me)
    out = []
    for m in b.legal_moves:
        if m.from_square == sq or m.to_square == sq:
            out.append(m)
            continue
        b.push(m)
        f1 = _forces_on(b, sq, me)
        b.pop()
        if f1 != f0:
            out.append(m)
    return out


def _survives(b, sq, me, plies):
    """With both sides playing the structure's moves, does `me`'s piece on `sq` survive `plies` plies (followed if it moves)? -> bool"""
    pc = b.piece_at(sq)
    if pc is None or pc.color != me:
        return False
    if plies == 0:
        # the leaf: still there, and not winnable at once (more attackers than guards, or a lesser attacker)
        if b.turn != me:
            g, a_ = _forces_on(b, sq, me)
            if a_ and (len(a_) > len(g) or min(assume_val(b, x) for x in a_) < assume_val(b, sq)):
                return False
        return True
    moves = _relevant(b, sq, me)
    if not moves:   # (nothing touches it: as it stands)
        return _survives(b, sq, me, 0)
    if b.turn == me:
        for m in moves:
            to = m.to_square if m.from_square == sq else sq
            b.push(m)
            ok = _survives(b, to, me, plies - 1)
            b.pop()
            if ok:
                return True
        return False
    g, a_ = _forces_on(b, sq, me)
    for m in moves:
        if m.to_square == sq:   # their capture of it: a loss when they win it (more attackers than guards, or a lesser one
            if len(a_) > len(g) or assume_val(b, m.from_square) < assume_val(b, sq):   # takes it); a fair trade isn't
                return False
            continue
        b.push(m)
        ok = _survives(b, sq, me, plies - 1)
        b.pop()
        if not ok:
            return False
    return True


def assume_val(b, sq):
    p_ = b.piece_at(sq)
    return VAL.get(p_.piece_type, 100) if p_ else 0


BETTER_PLIES = 4   # (how deep "no worse" is read with the minimax tool: four plies, captures followed out; my choice, for cost)


def prevented_better(fen, uci, sq, plies, played_must_lose=True):
    """prevented, and no worse for it: another of the structure's moves keeps the piece on `sq` for `plies` plies AND comes out no worse
    over two plies (net_after) than `uci` (2026-11-22: a rewind went back to 19. Qc2 because 20. Rg2 kept the rook — and left the queen
    to Rxh7; Stockfish's best line lost the rook too, and the rewound Qc2, played again, was right). -> bool or None."""
    b = chess.Board(fen)
    played = chess.Move.from_uci(uci)
    if played not in b.legal_moves or not b.piece_at(sq):
        return None
    me = b.turn
    depth = BETTER_PLIES - 1   # (no worse over the minimax tool's line, four plies whatever the decision's distance — first the plies to the
    #                            loss, two at its last decision, and 20. Nxf3 kept the rook with ...Nxf3+ and ...Nxe1 beyond it: seed 1;
    #                            and not two plies of net_after: 2026-11-22, seed 1's 19. Kd2,
    horizon = max(plies, BETTER_PLIES) - 1
    b.push(played)                                  #  Stockfish's best, rewound because 2-ply "no worse" moves kept the rook and lost more
    base = _minimax(b, me, depth, -1000, 1000)      #  a move later)
    to_p = played.to_square if played.from_square == sq else sq
    kept_anyway = _survives(b, to_p, me, horizon)   # the move played keeps it too, over the same horizon: nothing to tell it from the
    b.pop()                                         # others there — not a cause (the user, 2026-11-22, "FIX IT": a queen lost at half-move
    if kept_anyway and played_must_lose:            # 64 rewound to 18, where every move "kept" it for 8 plies, the queen in no danger yet)
        return False                                # (played_must_lose False: the rewind's lived test, where the game decides)
    for m in _relevant(b, sq, me):
        if m == played:
            continue
        b.push(m)
        v = _minimax(b, me, depth, -1000, 1000)
        b.pop()
        if v < base:
            continue
        to = m.to_square if m.from_square == sq else sq
        b.push(m)
        ok = _survives(b, to, me, horizon)   # (kept over the same four plies, at least: first the plies to the
        #                                                            loss, one at its last decision, and 20. Bg2 "kept" the rook a ply)
        b.pop()
        if ok:
            return True
    return False


def prevented(fen, uci, sq, plies):
    """The structural counterfactual: at this position, another of the structure's moves than `uci` keeps the piece on `sq` alive
    for `plies` plies of the structure's best play. -> bool or None."""
    b = chess.Board(fen)
    played = chess.Move.from_uci(uci)
    if played not in b.legal_moves or not b.piece_at(sq):
        return None
    me = b.turn
    for m in _relevant(b, sq, me):
        if m == played:
            continue
        to = m.to_square if m.from_square == sq else sq
        b.push(m)
        ok = _survives(b, to, me, plies - 1)
        b.pop()
        if ok:
            return True
    return False


def challenge_blame(agent, les):
    """A blame is an assumption (the user, 2026-11-21: "why doesn't the assumption machinery challenge the blames?"; "it can't be lived
    fact"): the lesson's told link from its move to the loss, challenged by temperament (trust in "my last move caused it", its record
    agent.blame_record, the threshold open-mindedness sets). The tool asks whether, where the move was made, another would have done
    better: yes, the blame is worked; no, the told blame is taken back and the question goes to the move before, up to BLAME_BACK
    moves, until a move that made the difference is found and blamed (told and worked)."""
    import re
    om = getattr(agent.mind.p, "open_mindedness", None)
    if om is None or not les.get("blamed"):
        return
    rec = agent.__dict__.setdefault("blame_record", [0, 0])
    trust = (rec[0] + 1) / (rec[0] + rec[1] + 2)
    if not (trust <= om / (1.0 + om) or sum(rec) < round(5 * om)):
        return   # its first guesses trusted enough: the blame stands, told
    und = agent.mind.understanding
    kind = les["kind"]
    pot = f"potential:{kind}"
    fens = agent.__dict__.get("_fen_at") or {}
    rl = [r for r in (agent.__dict__.get("reason_log") or []) if r["t"] <= les["t"]]
    if not rl:
        return
    ep = rl[-1].get("episode")
    cands = [r for r in reversed(rl) if r.get("episode") == ep][:BLAME_BACK]
    log = agent.__dict__.setdefault("blame_log", [])
    piece = str(les["effect"]).rsplit("_bearing_", 1)[0]   # (the piece lost, by its identity; where it stood at each decision)
    wheres = agent.__dict__.get("_where_at") or {}
    def before(t, uci):   # the board the move was decided on: the latest recorded at or before its slice in which it is legal (a
        for tk in sorted((x for x in fens if x <= t), reverse=True)[:12]:   # move's reason is written once it has landed, and the board
            try:                                                            # at that slice is after it: first every blamed move was
                if chess.Move.from_uci(uci) in chess.Board(fens[tk]).legal_moves:   # tested where it was already played, 2026-11-21)
                    return tk
            except ValueError:
                continue
        return None
    tl = max((x for x in fens if x <= les["t"]), default=None)   # the board at the loss, and where the piece stood on it
    loss_b = chess.Board(fens[tl]) if tl is not None else None
    sq_loss = (wheres.get(tl) or {}).get(piece) if tl is not None else None

    def persists(fc, fen_c, uci_c, sq_c):   # the change still holds at the loss (2026-11-21: first a change undone before the loss could
        if loss_b is None or sq_loss is None:   # be named its cause: 41. Be1, its bishop unpressed when lost)
            return True
        me_ = chess.Board(fen_c).turn
        mv_ = chess.Move.from_uci(uci_c)
        if fc == "moved_into":
            return sq_loss == mv_.to_square and bool(loss_b.attackers(not me_, sq_loss))
        if fc == "guard_lost":
            return mv_.from_square not in loss_b.attackers(me_, sq_loss) and                 len(loss_b.attackers(not me_, sq_loss)) > len(loss_b.attackers(me_, sq_loss))
        if fc == "line_opened":
            ab = chess.Board(fen_c)
            at_ = sq_c
            new = set(chess.Board(ab.fen()).attackers(not me_, at_))
            ab.push(mv_)
            new = set(ab.attackers(not me_, at_)) - new
            return bool(new & set(loss_b.attackers(not me_, sq_loss)))
        return True
    for k, r in enumerate(cands):
        mm = re.match(r"\d+ ([a-h][1-8][a-h][1-8][qrbn]?)", r["move"])
        tk = before(r["t"], mm.group(1)) if mm else None
        fen = fens.get(tk) if tk is not None else None
        sq = (wheres.get(tk) or {}).get(piece) if tk is not None else None
        if not mm or not fen or sq is None:
            continue
        fc = force_change(fen, mm.group(1), sq)   # structural (the user, 2026-11-21: "through the SOV from the force structure"):
        if fc is not None:   # and a cause only if another of the structure's moves would have saved it ("prune minimax using the
            if not prevented(fen, mm.group(1), sq, min(6, 2 * k + 2)):   # structure"); the force change, its seen relation
                fc = None
        elif k == 0 and prevented(fen, mm.group(1), sq, 2):   # the last move changed nothing there, but a structure's move would have
            fc = ("ignored", sq)                              # saved it: the threat ignored (their new attacker, unanswered)
        if fc is not None:                        # the move changed the forces on the lost piece's square — seen, the board's
            und.add(r["move"], "causes", f"{piece}_{fc[0]}", "seen", 1.0)   # presses perceived; the blame from it, told
            und.add(f"{piece}_{fc[0]}", "caused_by", r["move"], "seen", 1.0)
            und.add(r["move"], "causes", pot, "told", 1.0)
            und.add(pot, "caused_by", r["move"], "told", 1.0)
            rec[0 if k == 0 else 1] += 1
            log.append((agent.mind.t, kind, les["last"], r["move"], k, fc[0]))
            return
        e = und.rel.get(r["move"], {}).get(("causes", pot))   # not this move: its told blame taken back
        if e is not None and e[1] > 0:
            e[1] = 0.0
            und.changed(r["move"])
    rec[1] += 1
    log.append((agent.mind.t, kind, les["last"], None, None, None))


LIVED_RECEIPTS = False   # (the assumed-safety records minted only from what was lived: a held receipt when the risk is discharged — the
#   moved piece moved on, or nothing presses it now — not when three moves pass without a complaint (11...Bc5 cost the bishop and was
#   counted held at t 86; 11 of 37 held receipts over three games); a piece lost where the move left it breaks the move's assumption
#   through the piece's identity, the link worked out from structure (worked), not only through the move's own prediction (blamed:
#   False, the bishop's region not in Bc5's prediction); and the tool's clearances held to account the same way, its record per kind
#   (depth_record) kept without the deeper look, and a clearance it isn't trusted for no longer cancels a reading that gives a piece)
UNRESOLVED_MAX = 20   # (an assumption still unresolved after this many of the mind's moves is let go, minting nothing: my number)


def _piece_of(move_id):
    rest = str(move_id).split("_push:", 1)[1] if "_push:" in str(move_id) else ""
    return rest.rsplit("_", 1)[0] if rest else None


def _resolve(agent, item, made, lessons, rec, frozen, log, label):
    """LIVED_RECEIPTS: an assumed-safe (or tool-cleared) move's outcome as lived. -> "broken", "held", "drop" or None (unresolved)."""
    t0, mv, kind = item[0], item[1], item[2]
    pc = _piece_of(mv)
    moved_at = min([t for t, m in made if t > t0 and _piece_of(m) == pc] or [None]) if pc else None
    for les in lessons:   # lost where the move left it: the piece's bearing region lost before it moved again
        lt = les.get("t", 0)
        if pc and str(les.get("effect", "")).startswith(pc + "_bearing_") and lt > t0 and (moved_at is None or lt < moved_at):
            return "broken", les
    if moved_at is not None:   # moved on: the risk the move left it in is discharged
        return "held", None
    w = agent.world
    if pc and w.where.get(pc) is not None and w.shown.get(f"{pc}_bearing") == "free" and sum(1 for t, _ in made if t > t0) >= HELD_AFTER:
        return "held", None   # (nothing presses it now, HELD_AFTER moves on)
    if sum(1 for t, _ in made if t > t0) >= UNRESOLVED_MAX:
        return "drop", None
    return None, None


def _kind_reading(agent, kind, facts):
    """An assumed kind read in a situation: through its splits (the facts each split's tag names), as Meta.reading_in reads a concept."""
    sp = agent.__dict__.get("assumed_splits") or {}
    while kind in sp:
        kind = sp[kind]["yes"] if sp[kind]["tag"] in facts else sp[kind]["no"]
    return kind


def _kind_case(agent, kind, facts, outcome):
    """LIVED_RECEIPTS: a lived case of an assumed kind (the facts its move was decided in, held +1 or broken -1). A reading of the kind
    whose cases go both ways is conflated (Meta.outcome's test) and split on the fact that separates them (Meta.boundary), its cases and
    record divided between the halves; with no fact separating them it is unexplained (Meta.unexplained: a distinction the mind lacks)."""
    from molecules import Meta
    root = kind.split("|")[0]
    cases = agent.__dict__.setdefault("assumed_cases", {}).setdefault(root, [])
    cases.append((agent.mind.t, frozenset(facts), outcome))
    sp = agent.__dict__.setdefault("assumed_splits", {})
    rec = agent.__dict__.setdefault("assumed_record", {})
    for _ in range(8):
        by = {}
        for h in cases:
            by.setdefault(_kind_reading(agent, root, h[1]), []).append(h)
        again = False
        for x, hx in by.items():
            g_, b_ = sum(h[2] > 0 for h in hx), sum(h[2] < 0 for h in hx)
            if x in sp or not (g_ >= 2 and b_ >= 2 and min(g_, b_) / (g_ + b_) >= 0.25):
                continue
            tag = Meta.boundary(None, [(h[0], h[1], h[2]) for h in hx])
            meta = agent.mind.meta
            if tag is None:
                if meta is not None:
                    meta.unexplained.add(f"assumption:safe:{x}")
                continue
            sp[x] = dict(tag=tag, yes=f"{x}|{tag}", no=f"{x}|not_{tag}", t=agent.mind.t)
            for half, sel in ((sp[x]["yes"], lambda h: tag in h[1]), (sp[x]["no"], lambda h: tag not in h[1])):
                hs_ = [h for h in hx if sel(h)]
                rec[half] = [sum(h[2] > 0 for h in hs_), sum(h[2] < 0 for h in hs_)]
            if meta is not None:
                meta.unexplained.discard(f"assumption:safe:{x}")
            agent.mind.understanding.add(tag, "conditions", f"assumption:safe:{x}", "worked")
            again = True
        if not again:
            break


HELD_AFTER = 3   # (an assumed-safe move counts held when this many more of the mind's own moves pass and no lived loss traced back to it)


def lived_feedback(agent):
    """Lived losses adjust assumptions (the user, 2026-11-21: "does the mind's traceback help it adjust its assumptions?"; "WORK
    HARDER"). With Params.lived_loss_lessons the mind traces each lived loss back through its own reasons (SovAgent.reasons_back:
    agent.lived_lessons); here each move it made while assuming it safe (challenge_safety's kinds, as they stood when it moved) is
    judged by what it lived: on a traced path to a loss, the assumption broke — its kind's record counts a break, and the SOV writes the
    kind's assumption conditioned by the break (seen: lived, not the tool's told answer); still off every traced path HELD_AFTER moves
    later, it held. So trust in a kind of move falls when that kind keeps leading to losses, and an open mind challenges it again.
    Call before challenge_safety in a slice (the kinds of the position the last move was made in are still current then)."""
    if not agent.mind.p.lived_loss_lessons or getattr(agent.mind.p, "open_mindedness", None) is None:
        return
    rec = agent.__dict__.setdefault("assumed_record", {})
    und = agent.mind.understanding
    frozen = agent.__dict__.get("trust_frozen")
    pending = agent.__dict__.setdefault("_assumed_moves", [])   # [slice, move id, kind], awaiting what it lived
    rl = agent.__dict__.get("reason_log") or []
    last_t = agent.__dict__.get("_rl_last_t", -1)   # (by slice: the log is trimmed at its front)
    now = agent.__dict__.get("_assumed_now") or {}
    dpend = agent.__dict__.setdefault("_depth_pending", [])   # [slice, move id, kind]: moves two plies held, awaiting what they lived
    held_now = agent.__dict__.get("_tool_held_now") or {}
    for r in rl:
        if r["t"] > last_t:
            kind = now.get(r["move"])
            if kind is not None:
                pending.append([r["t"], r["move"], kind] + ([agent.__dict__.get("_assumed_facts")] if LIVED_RECEIPTS else []))
            if (getattr(agent.world, "deep_read", False) or LIVED_RECEIPTS) and r["move"] in held_now:
                dpend.append([r["t"], r["move"], held_now[r["move"]]])
    if rl:
        agent._rl_last_t = rl[-1]["t"]
    lessons = agent.__dict__.get("lived_lessons") or []
    seen_l = agent.__dict__.get("_ll_read", 0)
    log = agent.__dict__.setdefault("lived_assumption_log", [])
    for les in lessons[seen_l:]:
        if getattr(agent.world, "blame_read", False) and str(les["effect"]).endswith("_bearing_hanging"):
            challenge_blame(agent, les)   # (the blame for a lost piece, an assumption: challenged by temperament, 2026-11-21)
        if not str(les["effect"]).endswith("_bearing_hanging"):   # (the assumption is "none of my pieces left hanging": only a piece lost
            continue                                               #  breaks it; a plan gone unstoppable is a loss, not this assumption's)
        back = {(t, mv) for t, mv, _c, _g in les["back"]}
        for item in list(dpend):   # two plies said fine, and the move led to a lost piece: two plies wasn't enough for its kind
            if (item[0], item[1]) in back:
                dpend.remove(item)
                drec = agent.__dict__.setdefault("depth_record", {})
                h_, b_ = drec.get(item[2], [0, 0])
                drec[item[2]] = [h_, b_ + 1]
                log.append((agent.mind.t, item[2], item[1], "depth broken", les["kind"]))
        for item in list(pending):
            if (item[0], item[1]) in back:
                pending.remove(item)
                if not frozen:
                    h_, b_ = rec.get(item[2], [0, 0])
                    rec[item[2]] = [h_, b_ + 1]
                und.add(f"assumption:safe:{item[2]}", "conditioned_by", "broken", "seen")
                log.append((agent.mind.t, item[2], item[1], "broken", les["kind"]))
    agent._ll_read = len(lessons)
    if LIVED_RECEIPTS:   # each pending assumption and tool clearance resolved by what was lived (three outcomes), not by a timeout
        made_ = [(r["t"], r["move"]) for r in rl]
        for lst, record_key, label in ((pending, "assumed_record", "assumed"), (dpend, "depth_record", "tool")):
            recd = agent.__dict__.setdefault(record_key, {})
            for item in list(lst):
                out_, les_ = _resolve(agent, item, made_, lessons, recd, frozen, log, label)
                if out_ is None:
                    continue
                lst.remove(item)
                if out_ == "drop":
                    log.append((agent.mind.t, item[2], item[1], f"{label} unresolved, let go", None))
                    continue
                if not frozen:
                    h_, b_ = recd.get(item[2], [0, 0])
                    recd[item[2]] = [h_ + 1, b_] if out_ == "held" else [h_, b_ + 1]
                if label == "assumed" and len(item) > 3 and item[3]:
                    _kind_case(agent, item[2], item[3], 1 if out_ == "held" else -1)
                if out_ == "broken":
                    if label == "assumed":
                        und.add(f"assumption:safe:{item[2]}", "conditioned_by", "broken", "seen")
                    und.add(item[1], "causes", f"potential:{les_.get('kind') or les_.get('effect')}", "worked")   # (the move placed the
                    #   piece where it was lost: the link read off the piece's identity, worked out from structure; the loss itself lived)
                log.append((agent.mind.t, item[2], item[1], f"{label} {out_}", les_.get("kind") if les_ else None))
        return
    made = [r["t"] for r in rl]
    for item in list(dpend):
        if sum(1 for t in made if t > item[0]) >= HELD_AFTER:
            dpend.remove(item)
            drec = agent.__dict__.setdefault("depth_record", {})
            h_, b_ = drec.get(item[2], [0, 0])
            drec[item[2]] = [h_ + 1, b_]
    for item in list(pending):
        if sum(1 for t in made if t > item[0]) >= HELD_AFTER:
            pending.remove(item)
            if not frozen:
                h_, b_ = rec.get(item[2], [0, 0])
                rec[item[2]] = [h_ + 1, b_]
            log.append((agent.mind.t, item[2], item[1], "held", None))
