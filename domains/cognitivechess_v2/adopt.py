"""Adopted plans (the user, 2026-11-22: "the mind could take successful plans of the opponent and adopt them as its own"; "the adopted
plans would actually be the mind's plan, but tentatively; where if it doesn't work, it gets dropped"). A plan of theirs that a forcing
move enabled (plans.enabled: a check after which a piece of the mind's is theirs to take whatever it answers) and that succeeded — the
piece taken — is kept as a structure, relative to the force structure: (the checking piece's kind, the target's kind). At its own turn the
mind sees the same structure for itself: a move of its own that checks and after which a piece of theirs of that kind is its to take
whatever they answer. That move is its plan, tentatively: a told gain of the target's weight times the pattern's trust (its record:
(held + 1) / (held + broken + 2)), added to the move's felt territory at credulity (SovAgent.defense_now's assumption_breaks, as a tool's
answer is). Two of its turns after it plays one, the plan is judged: the target gone and its balance up — held; otherwise broken. Trust at
or below open-mindedness's threshold after round(5 * om) tries: dropped. Hooks: rung4p.DreamingPlayer.perceive (world.adopt_read).
The record: agent.adopted {pattern: [held, broken, dropped]}, agent.adopt_log."""
import chess

import plans

KIND = {1: "pawn", 2: "knight", 3: "bishop", 4: "rook", 5: "queen", 6: "king"}
VAL = {1: 1, 2: 3, 3: 3, 4: 5, 5: 9}


def _balance(board, me):
    return sum(plans.weigh(board, q) * (1 if bool(board.colors[q]) == me else -1) for q in range(64) if board.pieces[q])   # (the force
    #   reading with plans.FORCE_VALUES, the material table without: 2026-11-23)


def _piece_at(w, sq):
    return next((o for o, s in w.where.items() if s == sq), None)


def _moves_since(agent, t):
    """The mind's own moves made since slice t (its reason log)."""
    return sum(1 for r in agent.__dict__.get("reason_log") or () if r["t"] > t)


def observe(agent):
    """Their chains against the mind, watched: one standing (the mind in check, a piece of its own theirs whatever it answers) is noted;
    its target taken by a later turn of the mind's, the pattern is adopted."""
    w = agent.world
    me = bool(w.me)
    them = not me
    memo = w._plan_memo
    pend = agent.__dict__.setdefault("_adopt_theirs", [])
    adopted = agent.__dict__.setdefault("adopted", {})
    log = agent.__dict__.setdefault("adopt_log", [])
    keep = []
    for p in pend:   # (their chains noted earlier: the target taken now — the pattern adopted; still there two turns on — let go)
        if w.where.get(p["target"]) is None:
            rec = adopted.setdefault(p["pattern"], [0, 0, False])
            log.append((agent.mind.t, "adopted" if sum(rec[:2]) == 0 and not rec[2] else "seen again", p["pattern"]))
        elif _moves_since(agent, p["t"]) < 2:
            keep.append(p)
    agent._adopt_theirs = keep
    b = w.board
    if not b.is_in_check(me):
        return
    king = next((q for q in range(64) if b.pieces[q] == 6 and bool(b.colors[q]) == me), None)
    checkers = [q for q in (plans.press(b, them, memo).get(king) or ())] if king is not None else []
    for t in plans.enabled(b, them, me, memo):
        tid = _piece_at(w, t)
        for q in checkers:
            pat = (KIND.get(b.pieces[q]), KIND.get(b.pieces[t]))
            if tid and not any(p["target"] == tid for p in agent._adopt_theirs):
                agent._adopt_theirs.append(dict(t=agent.mind.t, pattern=pat, target=tid))


def pursue(agent, invs):
    """The mind's own moves that make an adopted structure: each a tentative plan of its own, a told gain (assumption_breaks)."""
    w = agent.world
    adopted = agent.__dict__.get("adopted") or {}
    agent._adopt_offer = {}
    live = {p: r for p, r in adopted.items() if not r[2]}
    if not live or not invs:
        return
    me = bool(w.me)
    them = not me
    memo = w._plan_memo
    base = plans.turned(w.board, me)
    takes_now = {t for t in plans.pieces_of(base, them) if plans.press(base, me, memo).get(t) and not plans.press(base, them, memo).get(t)}
    offers = w.offers()
    breaks = agent.__dict__.get("assumption_breaks")
    breaks = dict(breaks) if breaks else {}
    for c, inv in invs.items():
        if inv[0] in ("commit", "ask"):
            continue
        mv = offers.get(inv[0])
        if mv is None:
            continue
        after = plans._after(base, mv)
        if not after.is_in_check(them):
            continue
        for t in plans.enabled(after, me, them, memo) - takes_now:
            pat = (KIND.get(after.pieces[mv.final_square]), KIND.get(after.pieces[t]))
            if pat not in live:
                continue
            h, br, _ = live[pat]
            trust = (h + 1) / (h + br + 2)
            gain = w.piece_weight(after.pieces[t], them, t) * trust
            if gain > breaks.get(c, 0):
                breaks[c] = breaks.get(c, 0) + gain
                agent._adopt_offer[c] = (pat, _piece_at(w, t if t != mv.final_square else t), round(gain, 2))
    if agent._adopt_offer:
        agent.assumption_breaks = breaks


def judge(agent):
    """The mind's adopted plans it played, judged two of its turns on: the target gone and its balance up — held; else broken. A pattern
    whose trust falls to open-mindedness's threshold after enough tries is dropped."""
    w = agent.world
    me = bool(w.me)
    adopted = agent.__dict__.get("adopted") or {}
    log = agent.__dict__.setdefault("adopt_log", [])
    mine = agent.__dict__.setdefault("_adopt_mine", [])
    last = agent.__dict__.get("_last_own_push")
    prev = agent.__dict__.get("_adopt_prev") or {}
    from force_world import inv_id
    if last and last[0] != agent.__dict__.get("_adopt_seen_move"):
        agent._adopt_seen_move = last[0]
        hit = prev.get(inv_id(last[1]))
        if hit:   # it played an adopted plan: judged later
            mine.append(dict(pattern=hit[0], target=hit[1], balance=agent.__dict__.get("_adopt_balance_prev"), t=last[0]))
            log.append((agent.mind.t, "tried", hit[0], hit[2]))
    keep = []
    om = getattr(agent.mind.p, "open_mindedness", None) or 1.0
    for p in mine:
        if _moves_since(agent, p["t"]) < 2:   # (its move itself is in the log at t: two more of its own moves)
            keep.append(p)
            continue
        rec = adopted.get(p["pattern"])
        if rec is None:
            continue
        ok = w.where.get(p["target"]) is None and p["balance"] is not None and _balance(w.board, me) > p["balance"]
        rec[0 if ok else 1] += 1
        trust = (rec[0] + 1) / (rec[0] + rec[1] + 2)
        log.append((agent.mind.t, "held" if ok else "broken", p["pattern"], round(trust, 3)))
        if not ok and trust <= om / (1.0 + om) and rec[0] + rec[1] >= round(5 * om):
            rec[2] = True
            log.append((agent.mind.t, "dropped", p["pattern"]))
    agent._adopt_mine = keep
    agent._adopt_prev = dict(agent.__dict__.get("_adopt_offer") or {})
    agent._adopt_balance_prev = _balance(w.board, me)
