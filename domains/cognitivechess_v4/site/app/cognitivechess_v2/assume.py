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

from analyze_vs_random import VAL, see, winning_captures


def net_after(board, m):
    """Material White comes out with over two plies: what m wins outright (SEE of a capture) less Black's best winning capture after."""
    gain = see(board, m) if board.is_capture(m) else 0
    b = board.copy(stack=False)
    b.push(m)
    if b.is_checkmate():
        return 100
    theirs = winning_captures(b)
    return gain - max(theirs.values(), default=0)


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


def move_kind(board, m):
    """An assumption's kind, from force structure (the user's review: no taught names): whether the move lands on a square they press,
    and whether it takes a piece. -> e.g. "lands_pressed:takes" """
    pressed = board.is_attacked_by(not board.turn, m.to_square)
    return f"{'lands_pressed' if pressed else 'lands_free'}:{'takes' if board.is_capture(m) else 'quiet'}"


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
        agent.assumption_breaks = with_commitments(memo[key], invs)
        return agent.assumption_breaks
    assumed_here = kinds_by_pos[key] = {}
    agent._assumed_now = assumed_here
    rec = agent.__dict__.setdefault("assumed_record", {})   # kind -> [held, broken]
    log = agent.__dict__.setdefault("safety_log", [])
    und = agent.mind.understanding
    mine = "white_" if w.me else "black_"
    board = chess.Board(w.board.to_fen())
    rw = getattr(w, "region_weight", None) if p.region_weights else None
    threshold = om / (1.0 + om)
    out = {}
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
        if gives and not getattr(w, "question_sacrifices", False):
            continue   # the reading itself sees a loss: not assumed safe
        m = chess.Move.from_uci(str(inv[0]).split(" ", 1)[1])
        if m not in board.legal_moves:
            continue
        kind = move_kind(board, m)
        if gives:   # assumed worth it (the user, 2026-11-21: "why wasn't the assumption questioned???"): a move its own reading says
            kind += ":gives_piece"   # gives up a piece is still offered for what it gains; that it pays is the assumption, its own kind
            #   (world.question_sacrifices; first only moves assumed safe were questioned, and 11. Qd7+, 14. Qxe5+ gave queens for checks)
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
            piece = None   # (v4: today's fix of 2026-11-21, ported — the served code raised StopIteration on a square nothing stood
            if worst is not None:   #  on: an en passant capture's target square; the match players died on it, 2026-11-30)
                at_ = worst if worst != m.to_square else m.from_square
                piece = next((o for o, sq_ in w.where.items() if sq_ == at_), None)
            if worst == m.to_square:
                piece = inv[1]
            weight = (rw(f"{piece}_bearing") if (rw and piece) else (VAL.get(b.piece_type_at(worst), 1) if worst is not None else 1))
            out[c] = -weight
            h_, b_ = rec.get(kind, [0, 0])   # (the record as it stands now: first the counts read before the loop were written back, and
            if not frozen:                   #  several moves of one kind in a position overwrote each other: 323 breaks recorded as none)
                rec[kind] = [h_, b_ + 1]
            if piece:
                und.add(c, "causes", f"{piece}_bearing_hanging", "told")
            und.add(f"assumption:safe:{kind}", "conditioned_by", "broken", "worked")
            log.append((agent.mind.t, kind, round(trust, 3), n, True))
        else:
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
    for r in rl:
        if r["t"] > last_t:
            kind = now.get(r["move"])
            if kind is not None:
                pending.append([r["t"], r["move"], kind])
    if rl:
        agent._rl_last_t = rl[-1]["t"]
    lessons = agent.__dict__.get("lived_lessons") or []
    seen_l = agent.__dict__.get("_ll_read", 0)
    log = agent.__dict__.setdefault("lived_assumption_log", [])
    for les in lessons[seen_l:]:
        if not str(les["effect"]).endswith("_bearing_hanging"):   # (the assumption is "none of my pieces left hanging": only a piece lost
            continue                                               #  breaks it; a plan gone unstoppable is a loss, not this assumption's)
        back = {(t, mv) for t, mv, _c, _g in les["back"]}
        for item in list(pending):
            if (item[0], item[1]) in back:
                pending.remove(item)
                if not frozen:
                    h_, b_ = rec.get(item[2], [0, 0])
                    rec[item[2]] = [h_, b_ + 1]
                und.add(f"assumption:safe:{item[2]}", "conditioned_by", "broken", "seen")
                log.append((agent.mind.t, item[2], item[1], "broken", les["kind"]))
    agent._ll_read = len(lessons)
    made = [r["t"] for r in rl]
    for item in list(pending):
        if sum(1 for t in made if t > item[0]) >= HELD_AFTER:
            pending.remove(item)
            if not frozen:
                h_, b_ = rec.get(item[2], [0, 0])
                rec[item[2]] = [h_ + 1, b_]
            log.append((agent.mind.t, item[2], item[1], "held", None))
