"""A readable explanation of a move (the user, 2026-11-17: "Does the Gerundelle mind have an inspectable 'reason' for each move?";
"don't throw it away; show a readable explanation for the last N moves in the app"). Read off what the mind already keeps; nothing in
how it chooses changes:
- how it was chosen: the tournament's top pick among the moves on offer (SovAgent.winner), a step planned toward its held want
  (SovAgent.planned), the next step of a committed sequence (Params.commit), or an experiment's step; recorded by rung4p's player
- what it wanted (agent.goal, and the wants it served, agent.stack) and what it was avoiding (agent.anti)
- what the move was predicted to lead to (agent.push_leads, from the forces this slice), marked where the mind has lived such a
  loss before (loss_rels: a feared kind)
- the slice's tournament at its top level (agent.last_rec): the moves that won it with their bids, and the other thoughts there
explain(...) -> a dict with the fields and `text`, the readable lines."""
import re

KIND_STOP = {"stoppromote": "stop its promotion", "stopfork": "stop its fork", "stopmate": "stop its mate", "stopwin": "stop its win of a piece", "stopratio": "stop its trade to a bigger lead"}
KIND = {"piece": "a piece", "square": "a square", "outpost": "an outpost", "pin": "a pin on a piece", "discover": "a discovered attack on a piece", "promote": "a promotion", "line": "a forcing line (every answer loses something)", "tempo": "a tempo on a piece", "stoppromote": "its promotion stopped", "stopfork": "its fork stopped", "stopmate": "its mate stopped", "stopwin": "its win of a piece stopped", "stopratio": "its trade to a bigger lead stopped"}


def _dist(d):
    if d == "0":
        return "on the square the piece lands on"
    if d == "1":
        return "next to where it lands"
    if d == "x":
        return "elsewhere"
    return f"{d} squares from where it lands"


FORCE_WORDS = {"theirs": "their force on it", "p0": "the piece it moves on it", "mine": "its other pieces on it",
               "enabled": "a trade it enables", "none": "no force on it"}


def _forces_text(tag):
    return ", ".join(FORCE_WORDS.get(w, w) for w in tag.split("+"))


def effect_text(rel):
    """A potential effect (relative), in words."""
    rel = rel.split(":", 1)[1] if rel.startswith("potential:") else rel
    m = re.fullmatch(r"plan_(piece|square|outpost)\[([a-z0-9+]+)\]_(none|stoppable|unstoppable|made)", rel)   # (named by the forces:
    if m:                                                                                                   #  world.force_names)
        kind, tag, new = m.groups()
        where = f"({_forces_text(tag)})"
        return {"none": f"ends a plan of theirs to win {KIND[kind]} {where}",
                "stoppable": f"gives them a plan to win {KIND[kind]} {where} (one it could stop)",
                "unstoppable": f"gives them a plan to win {KIND[kind]} {where} that it couldn't stop",
                "made": f"lets them win {KIND[kind]} {where}"}[new]
    m = re.fullmatch(r"develop\[([a-z0-9+]+)\]_(developed|home)", rel)   # (a piece of its own developed, or back home)
    if m:
        return "develops the piece it moves" if m.group(2) == "developed" else "puts the piece it moves back home"
    m = re.fullmatch(r"way\[([a-z0-9+]+)\]_(blocked|open)", rel)   # (the blocking force: a way of its own piece closed or opened)
    if m:
        tag, new = m.groups()
        return (f"blocks a way of a piece of its own ({_forces_text(tag)})" if new == "blocked"
                else f"opens a way for a piece of its own ({_forces_text(tag)})")
    m = re.fullmatch(r"bearing\[([a-z0-9+]+)\]_(hanging|pressed|free|traded|endangered|mated|pinned|xrayed)", rel)
    if m:
        tag, new = m.groups()
        where = f"a piece of its own ({_forces_text(tag)})"
        if new == "endangered":
            return f"leaves its king open to a forced mate ({_forces_text(tag)})"
        if new == "mated":
            return f"lets them mate next move ({_forces_text(tag)})"
        return f"leaves {where} hanging" if new == "hanging" else f"leaves {where} {new}"
    m = re.fullmatch(r"plan_(piece|square|outpost)\+(\w+?)_(none|stoppable|unstoppable|made)", rel)
    if m:
        kind, d, new = m.groups()
        where = _dist(d)
        return {"none": f"ends a plan of theirs to win {KIND[kind]} {where}",
                "stoppable": f"gives them a plan to win {KIND[kind]} {where} (one it could stop)",
                "unstoppable": f"gives them a plan to win {KIND[kind]} {where} that it couldn't stop",
                "made": f"lets them win {KIND[kind]} {where}"}[new]
    if rel.startswith("mate+"):
        return "checkmates"
    if rel.startswith("forced_mate+"):
        return "reaches a new forced mate (Stockfish)"
    if rel.startswith("plan_stalemate+"):
        return "stalemates them (a draw)"
    if rel.startswith("standing_ratio+"):
        return "raises its lead to a new level (a trade when ahead)"
    if rel.startswith("plan_repetition+"):
        return "repeats the position a third time (a draw)" if rel.endswith("_made") else "lets them repeat the position a third time (a draw)"
    m = re.fullmatch(r"bearing\+(\d+)_(hanging|pressed|free|traded|endangered|mated|pinned|xrayed)", rel)
    if m:
        d, new = m.groups()
        where = "the piece it moves" if d == "0" else f"its piece {d} square{'' if d == '1' else 's'} from where it lands"
        if new == "endangered":
            return f"leaves its king open to a forced mate ({where})"
        if new == "mated":
            return f"lets them mate next move ({where})"
        return f"leaves {where} hanging" if new == "hanging" else f"stops {where} hanging ({new})"
    m = re.fullmatch(r"cover\+(\d)_(uncovered|covered|none)", rel)
    if m:
        n, new = m.groups()
        return {"uncovered": f"leaves {n} of its pieces under threats no one move can all answer (an overload)",
                "covered": f"makes {n} threats answerable by one move again",
                "none": f"ends an overload of {n} threats"}[new]
    return rel.replace("_", " ")


def region_text(r):
    """A want, an anti-want or a region, in words."""
    if r is None:
        return "nothing"
    if r.startswith("potential_"):   # (a territory row's name for a potential effect)
        r = "potential:" + r[len("potential_"):]
    if r.startswith("potential:"):
        return "a move that " + effect_text(r)
    if r.startswith("all:"):
        return " and ".join(region_text(x) for x in r[4:].split("&"))
    if r.startswith("anti:"):
        return region_text(r[5:])
    m = re.fullmatch(r"plan_(piece|square|outpost)_([a-h][1-8])_(none|stoppable|unstoppable|made)", r)
    if m:
        kind, sq, st = m.groups()
        return {"none": f"no plan of theirs to win the {kind} on {sq}",
                "stoppable": f"their plan to win the {kind} on {sq} stoppable",
                "unstoppable": f"their plan to win the {kind} on {sq} unstoppable",
                "made": f"their plan to win the {kind} on {sq} made"}[st]
    m = re.fullmatch(r"plan_(piece|square|outpost)_([a-h][1-8])", r)
    if m:
        return f"their plan to win the {m.group(1)} on {m.group(2)}"
    m = re.fullmatch(r"standing_(white|black)_(up|down|even)", r)
    if m:
        return f"{m.group(1).title()} {'ahead' if m.group(2) == 'up' else 'behind' if m.group(2) == 'down' else 'level'} in material"
    m = re.fullmatch(r"outcome_(white|black)_(\w+)", r)
    if m:
        return f"the game {m.group(2)} for {m.group(1).title()}"
    m = re.fullmatch(r"(white|black)_(\w+?)_([a-h][1-8])_(bearing|exerting|unique)_(\w+)", r)
    if m:
        side, piece, sq, what, st = m.groups()
        return f"{side.title()}'s {piece} from {sq} {st}"
    if r.startswith("cover_"):
        parts = re.findall(r"plan_piece_([a-h][1-8])", r)
        st = r.rsplit("_", 1)[1]
        return f"the pieces on {', '.join(parts)} {'overloaded' if st == 'uncovered' else 'answerable together' if st == 'covered' else 'not overloaded'}"
    m = re.fullmatch(r"file_([a-h])_(\w+)", r)
    if m:
        return f"the {m.group(1)}-file {m.group(2)}"
    if r.startswith("held_"):   # (an anti-want for a doing, anywhere: SovAgent.anti_update's held_<doing>)
        doing = r[5:].replace("_", " ")
        example = {"hanging": "one of its own pieces left hanging", "pressed": "one of its own pieces pressed",
                   "uncovered": "two of its pieces under threats one move can't all answer",
                   "covered": "threats on its pieces it must answer"}.get(doing, f"a plan of theirs becoming {doing}")
        return f"anything it holds becoming {doing} (e.g. {example})"
    return r.replace("_", " ")


def thought_text(i):
    """A thought in the tournament (a molecule's id), in words."""
    i = i.split("|")[0]
    m = re.fullmatch(r"\d{3} ([a-h][1-8][a-h][1-8][qrbn]?)_push:.*", i)
    if m:
        return f"the move {m.group(1)}"
    m = re.match(r"exp:(\w+):(.*)", i)
    if m:
        moves = re.findall(r"\d{3} ([a-h][1-8][a-h][1-8][qrbn]?)_push", m.group(2))
        return f"an experiment ({m.group(1)}): {' then '.join(moves) or m.group(2)}"
    m = re.match(r"own:(q:)?control:(.+)", i)
    if m:
        return f"{'a question about ' if m.group(1) else ''}a control slot for {region_text(m.group(2))}"
    m = re.search(r"commit_push[:_]potential[:_](.+?)[:_ ](\d{3} [a-h][1-8][a-h][1-8][qrbn]?)_push", i)
    if m:
        return f"a commitment: {m.group(2).split(' ')[1]}, a move that {effect_text(m.group(1))}"
    m = re.match(r"(?:sov:)?ask_push:(.+?)(?::|$)", i)
    if m:
        return f"asking the tool about {region_text(m.group(1))}"
    m = re.match(r"phase:(\w+):own:(\w+):(.+)", i)
    if m:
        return f"{m.group(1)} ({region_text(m.group(3))}: {m.group(2)})"
    m = re.match(r"own:q:unclaimed:(.+)", i)
    if m:
        return f"an unclaimed wish for {region_text(m.group(1))}"
    m = re.match(r"own:(mine|contested|lost):(.+)", i)
    if m:
        return f"{region_text(m.group(2))}: its territory, {'held' if m.group(1) == 'mine' else m.group(1)}"
    m = re.match(r"subwant:(.+)", i)
    if m:
        return f"a sub-want: {region_text(m.group(1))}"
    m = re.match(r"q:(\w+):(.+)", i)
    if m:
        return f"a question ({m.group(1)}) about {thought_text(m.group(2))}"
    m = re.match(r"sov:(.+)", i)
    if m:
        return region_text(m.group(1))
    return region_text(i)


def inv_id_of(inv):
    return f"{inv[0]}_push:{inv[1]}_{inv[2]}" if isinstance(inv, tuple) else str(inv)


def kind_text(kind):
    """An assumption's kind (assume.move_kind, force structure), in words."""
    base, _, gives = kind.partition(":gives_piece")
    land, _, act = base.partition(":")
    words = {"lands_free": "to a square they don't attack", "lands_pressed": "to a square they attack"}.get(land, land)
    out = ("a capture " if act == "takes" else "a quiet move ") + words
    return out + (", giving up a piece" if kind.endswith(":gives_piece") else "")


def learned_lines(agent, world, c):
    """What the explanation adds from the mind's own learning and doubt (the user, 2026-11-21: "make sure the interpretability trace on
    the right shows the traceback or other things we added"): its king's danger; whether the move was an assumption, questioned, and what
    the tool said; the lived losses since the last explained move, each with its own account traced back through its reasons; and the
    lived judgements of assumptions those losses made. Each read once (the lessons and judgements since the last explanation)."""
    out = []
    me = getattr(world, "me", None)
    for o, sq in (getattr(world, "where", {}) or {}).items():   # its king's danger (world.danger_read)
        if sq is not None and world.board.pieces[sq] == 6 and (me is None or world.board.colors[sq] == me):
            if (world.shown or {}).get(f"{o}_bearing") == "endangered":
                out.append("   its king: in danger as it moved (they have a forced mate, Stockfish's mate search)")
    kinds = agent.__dict__.get("_assumed_now") or {}
    breaks = agent.__dict__.get("assumption_breaks") or {}
    rec = agent.__dict__.get("assumed_record") or {}
    if c in kinds:   # the move as an assumption (assume.challenge_safety): its kind, the trust it had, the tool's answer
        k = kinds[c]
        h, b = rec.get(k, [0, 0])
        told = breaks.get(c)
        out.append(f"   assumed: {kind_text(k)} is fine (trust {(h + 1) / (h + b + 2):.2f}: {h} held, {b} broken)"
                   + (f"; questioned, and the tool says it loses — a told loss of {-told}" if told else ""))
    lessons = agent.__dict__.get("lived_lessons") or []
    seen = agent.__dict__.get("_why_lessons_read", 0)
    new = lessons[seen:]
    agent._why_lessons_read = len(lessons)
    order = lambda x: (0 if "_bearing_" in str(x.get("effect")) else 1 if str(x.get("effect")).startswith("cover_") else 2)
    shown = sorted(new, key=order)[:3]
    for les in shown:   # each lived loss, with the mind's own account of how it got there (SovAgent.reasons_back)
        steps = []
        for t_, mv, com, goal in les.get("back", [])[:4]:
            s = _uci(mv) or mv[:20]
            if com:
                s += " (a step of a commitment)"
            if goal:
                s += f" for {region_text(goal)}"
            steps.append(s)
        out.append(f"   learned from a loss: {region_text(les.get('effect'))} — feared from now on as {effect_text(les.get('kind'))}"
                   + (f"; its account, latest first: {' <- '.join(steps)}" if steps else ""))
    if len(new) > len(shown):
        out.append(f"   and {len(new) - len(shown)} other lived losses, each a lesson the same way")
    log = agent.__dict__.get("lived_assumption_log") or []
    seen_j = agent.__dict__.get("_why_judged_read", 0)
    agent._why_judged_read = len(log)
    for t_, k, mv, verdict, lesson in [x for x in log[seen_j:] if x[3] == "broken"][:2]:
        h, b = rec.get(k, [0, 0])
        out.append(f"   judged by what it lived: its {_uci(mv) or mv[:20]} ({kind_text(k)}) led to a lost piece — trust in that kind now "
                   f"{(h + 1) / (h + b + 2):.2f}")
    return out


def _uci(push_id):
    m = re.match(r"\d+ ([a-h][1-8][a-h][1-8][qrbn]?)_push", push_id)
    return m.group(1) if m else None


def every_move_lines(agent, rec, played):
    """Every move on offer at the decision (the user, 2026-11-23: "why can't you make the panel more detailed???"): its score in the
    tournament's first level and how many levels it reached; its felt value against waiting (SovAgent.defense_now, in parts: the held
    regions it loses, the ones it brings back, what it captures, the tool's say) with the regions named; and the best commitment through
    it (a sequence starting with this move, the effect it was committed for, its score)."""
    levels = rec.get("levels") or []
    if not levels:
        return []
    bids0 = levels[0].get("bids", {})
    reached = {}
    for i, lv in enumerate(levels):
        for k in lv.get("bids", {}):
            reached[k] = i + 1
    moves = [k for k in bids0 if _uci(k) and not k.startswith(("commit", "ask"))]
    commits = {}
    for k in bids0:
        if k.startswith("commit"):
            m = re.search(r"(\d{3} [a-h][1-8][a-h][1-8]\w*_push:\S+)$", k)
            if m:
                eff = re.search(r"potential[:_](.+?)_\d{3} ", k)
                cur = commits.get(m.group(1))
                score = max((levels[i]["bids"].get(k, -1e9) for i in range(len(levels))), default=bids0[k])
                if cur is None or score > cur[0]:
                    commits[m.group(1)] = (score, effect_text(eff.group(1)) if eff else k[:60], reached.get(k, 1))
    defense = agent.mind.__dict__.get("anti_defense") or {}
    parts = agent.__dict__.get("_defense_parts") or {}
    waiting = agent.__dict__.get("_defense_waiting")
    p = agent.mind.p
    out = [f"   every move on offer ({len(moves)}; score at the first level of {len(levels)}, levels reached; felt against waiting"
           f"{f' (waiting itself loses {waiting:g})' if waiting is not None else ''}, each felt point adding aversion {p.aversion:g} x "
           f"w_support {p.w_support:g} x T {p.T:g} to the score, times the anti-wants' heat; the best commitment through it):"]
    for k in sorted(moves, key=lambda k: -max(bids0[k], commits.get(k, (-1e9,))[0])):
        k0 = k.split("|")[0]   # (a bound molecule's felt is its move's, as Mind.support reads it: 2026-11-25, 16...b6 shown +0, felt 7.5)
        pt = parts.get(k) or parts.get(k0) or {}
        d = defense.get(k, defense.get(k0))
        bits = []
        if pt.get("lost"):
            bits.append("loses " + ", ".join(f"{region_text(e)} {v:g}" for e, v in sorted(pt["lost"].items(), key=lambda x: -x[1])))
        if pt.get("back"):
            bits.append("brings back " + ", ".join(f"{region_text(e)} {v:g}" for e, v in sorted(pt["back"].items(), key=lambda x: -x[1])))
        if pt.get("captures"):
            bits.append(f"captures +{pt['captures']:g}")
        if pt.get("tool"):
            bits.append(f"the tool {pt['tool']:+g}")
        cm = commits.get(k)
        out.append(f"      {_uci(k)}{' (played)' if k == played else ''}: score {bids0[k]:.2f}, levels {reached.get(k, 1)}/{len(levels)}; "
                   f"felt {d if d is not None else 0:+g}" + (f" ({'; '.join(bits)})" if bits else "")
                   + (f"; best commitment {cm[0]:.2f} (levels {cm[2]}/{len(levels)}), for: {cm[1]}" if cm else ""))
    return out


DANGER = ("hanging", "traded", "endangered", "trapped", "forkable")


def danger_lines(agent, world, fen_before, played_uci, pushes):
    """Its own pieces in danger at the decision (the user, 2026-11-25: "why not improve the 'why' output so that it makes it more clear",
    after 21...hxg6 left a rook hanging in 11 of 12 worlds): each piece the world's bearing reading (effective_bearing, on the board as
    it stood) reads hanging, traded, endangered or trapped; what the mind's world was showing for it then (a reading a slice behind
    shows here); and what the move played and the top moves on offer would leave it as. Read for the panel only: nothing decides by it."""
    import chess
    eb = getattr(world, "effective_bearing", None)
    if eb is None:
        return []
    try:
        from plansworld import seat
        me = bool(seat(world)[0])
        B = type(world.board)
        before = chess.Board(fen_before)
        at = {sq: o for o, sq in world.where.items() if sq is not None}   # (where the pieces stand after the move: map back by square)
        moved_to = chess.Move.from_uci(played_uci).to_square
        name_of = {}
        for sq in chess.SQUARES:
            p = before.piece_at(sq)
            if p is None or p.color != me:
                continue
            o = at.get(moved_to) if sq == chess.Move.from_uci(played_uci).from_square else at.get(sq)
            name_of[sq] = (o, f"{chess.piece_name(p.piece_type)} {chess.square_name(sq)}")
        bd0 = B.from_fen(fen_before)
        danger = {}
        for sq, (o, label) in name_of.items():
            r = eb(bd0, sq, me)
            r = r[0] if isinstance(r, tuple) else r
            if r in DANGER:
                danger[sq] = (o, label, r)
        if not danger:
            return ["   its pieces in danger (the world's reading): none"]
        moves = [played_uci] + [u for u in (_uci(p) for p in pushes[:4]) if u and u != played_uci][:3]
        after = {}
        for u in moves:
            mv = chess.Move.from_uci(u)
            if mv not in before.legal_moves:
                continue
            b1 = before.copy()
            b1.push(mv)
            bd1 = B.from_fen(b1.fen())
            out = {}
            for sq in danger:
                if sq == mv.from_square:
                    r = eb(bd1, mv.to_square, me)
                    out[sq] = ("moves to " + chess.square_name(mv.to_square) + ", ") + (r[0] if isinstance(r, tuple) else r)
                elif b1.piece_at(sq) is None or b1.piece_at(sq).color != me:
                    out[sq] = "gone"
                else:
                    r = eb(bd1, sq, me)
                    out[sq] = r[0] if isinstance(r, tuple) else r
            after[u] = (before.san(mv), out)
        lines = ["   its pieces in danger (the world's reading of the board as it stood):"]
        for sq, (o, label, r) in danger.items():
            shown = (world.shown or {}).get(f"{o}_bearing") if o else None
            seen = f"; its world was showing: {shown}" if shown is not None and shown != r else ""
            fate = "; ".join(f"{san}{' (played)' if u == played_uci else ''} leaves it {out[sq]}" for u, (san, out) in after.items())
            lines.append(f"      {label}: {r}{seen} — {fate}")
        return lines
    except Exception as x:   # (the panel only: a reading that fails is said, never in the way of the move)
        return [f"   its pieces in danger: (not read: {type(x).__name__}: {x})"]


def explain(agent, world, choice, route, fen_before, side, half_move, profile=""):
    import chess
    from force_world import inv_id
    c = inv_id(choice)
    uci = choice[0].split(" ", 1)[1]
    try:
        san = chess.Board(fen_before).san(chess.Move.from_uci(uci))
    except ValueError:
        san = uci
    feared = {r for r in agent.mind.understanding.__dict__.get("loss_rels", set())}
    leads = agent.__dict__.get("push_leads", {}) or {}

    def lead_lines(push):
        out = []
        for pot in sorted(leads.get(push, ())):
            rel = pot.split(":", 1)[1]
            out.append(effect_text(rel) + ("  [feared: a loss it has lived]" if rel in feared else ""))
        return out

    rec = agent.__dict__.get("last_rec") or {}
    top = (rec.get("levels") or [{}])[-1]
    bids = top.get("bids", {})
    winners = top.get("winners", [])
    pushes = sorted({w.split("|")[0] for w in winners if _uci(w)}, key=lambda w: -bids.get(w, 0.0))
    others = sorted([w for w in winners if not _uci(w)], key=lambda w: -bids.get(w, 0.0))
    kind, goal_then = route or (None, None)
    if kind == "commit-winner":   # a commitment won the tournament: its first step is this move
        commit = goal_then
        what = re.search(r"potential[:_](.+?)[:_ ]\d{3} ", inv_id_of(commit)) if commit else None
        goal_then = None
        how_commit = ("the tournament's top pick was a commitment: this move, the first step of a sequence it committed to (predicted: "
                      + (effect_text(what.group(1)) if what else "an effect it wants") + ")")
    else:
        how_commit = None
    how = {"winner": "the tournament's top pick among the moves on offer", "commit-winner": how_commit,
           "planned": f"a step planned toward its want ({region_text(goal_then)})",
           "commit": "the next step of a sequence it had committed to",
           "experiment": "a step of an experiment it was running"}.get(kind, "chosen another way")
    pulled = agent.mind.__dict__.get("plan_pull") or {}
    if kind == "winner" and c in pulled:
        how = f"the tournament's top pick, pulled by its want's planned step ({region_text(agent.goal or goal_then)})"
    elif kind == "winner" and pulled:
        how = (f"the tournament's top pick, over its want's planned step "
               f"({next(iter(pulled)).split('_push')[0].split(' ', 1)[-1]}, losses felt against it)")
    number = f"{(half_move + 1) // 2}{'.' if side == 'White' else '...'}"
    lines = [f"{number} {san} ({side}{', ' + profile if profile else ''}) — {how}"]
    # an experiment that reached the top but yielded to what was at stake (Params.experimentation): said, with the stakes
    t_now = agent.mind.t
    st = agent.__dict__.get("_stakes")
    for t_, eid, step in agent.__dict__.get("experiment_yields", [])[-3:]:
        if t_ >= t_now - 1:
            m = re.search(r"(\d+ [^_]+_push:.*)$", step)
            under = m.group(1) if m else step
            stake = st[1].get(under) if st and st[0] == t_ else None
            best = max(st[1].values()) if st and st[0] == t_ and st[1] else None
            lines.append(f"   an experiment yielded: {thought_text(eid)[:80]} — its move {_uci(under) or under[:30]} at stake {stake}, the best move "
                         f"on offer {best} (its experimentation {agent.mind.p.experimentation}: the experiment waits when the best is better "
                         f"by more than that)")
    lines.append(f"   wanted: {region_text(agent.goal)}" + (f" (serving {', '.join(region_text(s) for s in agent.stack)})" if agent.stack else ""))
    lines.append(f"   avoiding: {region_text(agent.__dict__.get('anti'))}")
    lines.extend(danger_lines(agent, world, fen_before, uci, pushes))
    # the move made, by its real squares: the one-move predictions it stood (push_predicted: absolute effect, its relative kind)
    absolute = [(eff, rel) for eff, n, rel, pid, cc in agent.__dict__.get("push_predicted", []) if cc == c]
    if absolute:
        ll = [("stops hanging: " if eff.endswith(("_free", "_pressed")) else "leaves ") + region_text(eff) if "_bearing_" in eff else
              region_text(eff).replace("no plan of theirs", "ends their plan") if eff.endswith("_none") else
              ("gives them " + region_text(eff).replace("their plan", "a plan").replace(" stoppable", " (one it can stop)")
               .replace(" unstoppable", " it can't stop")) if eff.startswith("plan_") else effect_text(rel)
              for eff, rel in sorted(absolute)]
        ll = [x + ("  [feared: a loss it has lived]" if rel in feared else "") for x, (eff, rel) in zip(ll, sorted(absolute))]
    else:
        ll = lead_lines(c)
    lines.append("   predicted to: " + ("; ".join(ll) if ll else "nothing it could foresee"))
    if pushes:
        lines.append("   top of the tournament: " + ", ".join(f"{_uci(p)} {bids.get(p, 0.0):.2f}" + (" (played)" if p == c else "")
                                                          for p in pushes[:5]))
        for p in pushes[:4]:
            if p != c and lead_lines(p):
                lines.append(f"      {_uci(p)} would: " + "; ".join(lead_lines(p)[:3]))
    if others:
        lines.append("   other thoughts at the top:")
        for o in others[:4]:
            lines.append(f"      {bids.get(o, 0.0):.2f}  {thought_text(o)[:110]}")
    lines.extend(every_move_lines(agent, rec, c))
    # what it learned and doubted (the user, 2026-11-21: "make sure the interpretability trace ... shows the traceback or other things we added")
    lines.extend(learned_lines(agent, world, c))
    return dict(side=side, half_move=half_move, uci=uci, san=san, how=kind, goal=agent.goal, stack=list(agent.stack),
                anti=agent.__dict__.get("anti"), leads=sorted(leads.get(c, ())), text="\n".join(lines))
