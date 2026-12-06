"""One-off patch (2026-11-21, the user: "why doesn't the assumption machinery challenge the blames?"; "it can't be lived fact"): a blame
is an assumption, challenged by temperament with the tool. world.blame_read. Run once: python -X utf8 blame_patch.py"""
p = "assume.py"
s = open(p, encoding="utf-8").read()
a = '''HELD_AFTER = 3'''
b = '''BLAME_BACK, BLAME_DEPTH, BLAME_GAP = 4, 10, 200   # (a blame's challenge: how many of its moves back, Stockfish's depth, the gap in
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
    for k, r in enumerate(cands):
        mm = re.match(r"\\d+ ([a-h][1-8][a-h][1-8][qrbn]?)", r["move"])
        fen = fens.get(r["t"])
        if not mm or not fen:
            continue
        made = made_difference(fen, mm.group(1))
        if made is None:
            continue
        if made:
            und.add(r["move"], "causes", pot, "told" if k else "worked", 1.0)
            und.add(r["move"], "causes", pot, "worked", 1.0) if k else None
            und.add(pot, "caused_by", r["move"], "worked", 1.0)
            rec[0 if k == 0 else 1] += 1
            log.append((agent.mind.t, kind, les["last"], r["move"], k))
            return
        e = und.rel.get(r["move"], {}).get(("causes", pot))   # not this move: its told blame taken back
        if e is not None and e[1] > 0:
            e[1] = 0.0
            und.changed(r["move"])
    rec[1] += 1
    log.append((agent.mind.t, kind, les["last"], None, None))


HELD_AFTER = 3'''
assert s.count(a) == 1
s = s.replace(a, b, 1)
a = '''    for les in lessons[seen_l:]:
        if not str(les["effect"]).endswith("_bearing_hanging"):'''
b = '''    for les in lessons[seen_l:]:
        if getattr(agent.world, "blame_read", False) and str(les["effect"]).endswith("_bearing_hanging"):
            challenge_blame(agent, les)   # (the blame for a lost piece, an assumption: challenged by temperament, 2026-11-21)
        if not str(les["effect"]).endswith("_bearing_hanging"):'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)

p = "rung4p.py"
s = open(p, encoding="utf-8").read()
a = '''        if getattr(self.world, "passed_read", False):   # their hanging pieces it could take this slice (plansworld.capturable, 2026-11-21)'''
b = '''        if getattr(self.world, "blame_read", False) and self.world.board.turn == (1 if self.world.me else 0):   # the board at each of
            fa = self.__dict__.setdefault("_fen_at", {})                                                         # its decisions, for a
            fa[self.mind.t] = self.world.board.to_fen()                                                          # blame's challenge
            if len(fa) > 600:
                for k_ in sorted(fa)[:200]:
                    del fa[k_]
        if getattr(self.world, "passed_read", False):   # their hanging pieces it could take this slice (plansworld.capturable, 2026-11-21)'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)

p = "plansworld.py"
s = open(p, encoding="utf-8").read()
a = '''    deep_read = False'''
b = '''    blame_read = False   # (a blame challenged as an assumption: assume.challenge_blame, 2026-11-21)
    deep_read = False'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)

p = "evidence_vs_random.py"
s = open(p, encoding="utf-8").read()
a = '''                "world.deep_read": True},   # (+ learned depth: the user, 2026-11-21, "yes")'''
b = a + '''
    "lived_b": {"lived_loss_lessons": True, "plans.THROUGH_CHECK": "best", "open_mindedness": 1.0, "held_losses_by_state": True,
                "world.repetition_read": True, "world.ratio_read": True, "world.resting_one_state": True,
                "world.question_sacrifices": True, "world.traded_read": True, "world.danger_read": True,
                "faithful_choice": True, "counted_pull": True, "anti_unbinds": True,
                "abstract_grows": True, "held_edges": True, "undo_loops": True, "condition_subwants": True, "loop_unbinds": True,
                "contested_losses": True, "world.passed_read": True, "plans.PIN_READ": True, "world.myplans_read": True,
                "world.blame_read": True},   # (+ blame told, and challenged as an assumption: the user, 2026-11-21)'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)
print("patched")
