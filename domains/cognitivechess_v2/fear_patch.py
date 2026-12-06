"""One-off patch (2026-11-21; the user, "did it challenge the assumption of the queen in danger?", then "ok"): a predicted loss is an
assumption too. 10. c4 (lct05_m4 seed 0 game 2) gave up the bishop because 10. Bh5+ was read to leave the queen pressed after Black's
answer, a fear nothing tested; the tool (net_after) says Bh5+ loses nothing. world.question_fears. Run once: python -X utf8 fear_patch.py"""
p = "assume.py"
s = open(p, encoding="utf-8").read()
a = '''        if gives and not getattr(w, "question_sacrifices", False):
            continue   # the reading itself sees a loss: not assumed safe'''
b = '''        if not gives and getattr(w, "question_fears", False):   # a fear (2026-11-21): the reading leaves a piece of its own in a state
            challenge_fear(agent, c, inv, effs, board, out)       # outside the held ones, a loss it assumes Black can take
        if gives and not getattr(w, "question_sacrifices", False):
            continue   # the reading itself sees a loss: not assumed safe'''
assert s.count(a) == 1
s = s.replace(a, b)
a = '''def challenge_safety(agent, invs):'''
b = '''def challenge_fear(agent, c, inv, effs, board, out):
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


def challenge_safety(agent, invs):'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)

p = "plansworld.py"
s = open(p, encoding="utf-8").read()
a = '''    blame_read = False'''
b = '''    question_fears = False   # (a predicted loss of its own piece challenged as an assumption: assume.challenge_fear, 2026-11-21)
    blame_read = False'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)

print("patched (the arm: fear_patch_arm.py)")
