"""One-off patch (2026-11-21, the user: "does it know enough to discern what it should look deeper than 2 ply?"; "yes"): learned depth.
"Two plies is enough" is an assumption per kind of move (agent.depth_record), broken when a move the 2-ply tool held is on a traced path
to a lived loss of a piece, held when no loss follows HELD_AFTER moves; while its trust is at or below open-mindedness' threshold, a
challenged move the 2-ply tool holds is looked at deeper (deep_net: Stockfish's best line 4 plies on, depth 8, the material it costs).
world.deep_read. Run once: python -X utf8 deep_patch.py"""
p = "assume.py"
s = open(p, encoding="utf-8").read()

a = '''def move_kind(board, m):'''
b = '''DEEP_DEPTH, DEEP_PLIES = 8, 4   # (the deeper look: Stockfish's search depth, and how far its best line is played out; my choice)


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


def move_kind(board, m):'''
assert s.count(a) == 1
s = s.replace(a, b, 1)
if "import chess.engine" not in s:
    s = s.replace("import chess\n", "import chess\nimport chess.engine\n", 1)

a = '''        else:
            h_, b_ = rec.get(kind, [0, 0])
            if not frozen:
                rec[kind] = [h_ + 1, b_]
            log.append((agent.mind.t, kind, round(trust, 3), n, False))
    if len(memo) > 300:'''
b = '''        else:
            deep_broke = False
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
    if len(memo) > 300:'''
assert s.count(a) == 1
s = s.replace(a, b)

a = '''    assumed_here = kinds_by_pos[key] = {}
    agent._assumed_now = assumed_here'''
b = '''    assumed_here = kinds_by_pos[key] = {}
    agent._assumed_now = assumed_here
    tool_held_here = agent.__dict__.setdefault("_tool_held", {}).setdefault(key, {})   # (moves two plies held here: learned depth)
    agent._tool_held_now = tool_held_here'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''    if key in memo:
        agent._assumed_now = kinds_by_pos.get(key, {})'''
b = '''    if key in memo:
        agent._assumed_now = kinds_by_pos.get(key, {})
        agent._tool_held_now = agent.__dict__.setdefault("_tool_held", {}).get(key, {})'''
assert s.count(a) == 1
s = s.replace(a, b)

# lived_feedback: judge "two plies is enough" by what the move lived
a = '''    for r in rl:
        if r["t"] > last_t:
            kind = now.get(r["move"])
            if kind is not None:
                pending.append([r["t"], r["move"], kind])'''
b = '''    dpend = agent.__dict__.setdefault("_depth_pending", [])   # [slice, move id, kind]: moves two plies held, awaiting what they lived
    held_now = agent.__dict__.get("_tool_held_now") or {}
    for r in rl:
        if r["t"] > last_t:
            kind = now.get(r["move"])
            if kind is not None:
                pending.append([r["t"], r["move"], kind])
            if getattr(agent.world, "deep_read", False) and r["move"] in held_now:
                dpend.append([r["t"], r["move"], held_now[r["move"]]])'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''        back = {(t, mv) for t, mv, _c, _g in les["back"]}
        for item in list(pending):'''
b = '''        back = {(t, mv) for t, mv, _c, _g in les["back"]}
        for item in list(dpend):   # two plies said fine, and the move led to a lost piece: two plies wasn't enough for its kind
            if (item[0], item[1]) in back:
                dpend.remove(item)
                drec = agent.__dict__.setdefault("depth_record", {})
                h_, b_ = drec.get(item[2], [0, 0])
                drec[item[2]] = [h_, b_ + 1]
                log.append((agent.mind.t, item[2], item[1], "depth broken", les["kind"]))
        for item in list(pending):'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''    made = [r["t"] for r in rl]
    for item in list(pending):'''
b = '''    made = [r["t"] for r in rl]
    for item in list(dpend):
        if sum(1 for t in made if t > item[0]) >= HELD_AFTER:
            dpend.remove(item)
            drec = agent.__dict__.setdefault("depth_record", {})
            h_, b_ = drec.get(item[2], [0, 0])
            drec[item[2]] = [h_ + 1, b_]
    for item in list(pending):'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)

p = "plansworld.py"
s = open(p, encoding="utf-8").read()
a = '''    myplans_read = False'''
b = '''    deep_read = False   # (learned depth: "two plies is enough" an assumption per kind, deeper looks where it isn't; assume.py, 2026-11-21)
    myplans_read = False'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)

p = "evidence_vs_random.py"
s = open(p, encoding="utf-8").read()
a = '''    #   user, 2026-11-21, "undo it" — new_region_gains off: a stop-plan region held is defended, not wanted)'''
b = a + '''
    "lived_d": {"lived_loss_lessons": True, "plans.THROUGH_CHECK": "best", "open_mindedness": 1.0, "held_losses_by_state": True,
                "world.repetition_read": True, "world.ratio_read": True, "world.resting_one_state": True,
                "world.question_sacrifices": True, "world.traded_read": True, "world.danger_read": True,
                "faithful_choice": True, "counted_pull": True, "anti_unbinds": True,
                "abstract_grows": True, "held_edges": True, "undo_loops": True, "condition_subwants": True, "loop_unbinds": True,
                "contested_losses": True, "world.passed_read": True, "plans.PIN_READ": True, "world.myplans_read": True,
                "world.deep_read": True},   # (+ learned depth: the user, 2026-11-21, "yes")'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)
print("patched")
