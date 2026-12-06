"""One-off patch (2026-11-21): world.passed_read — the missed mate read from push_leads, and captures of their hanging pieces as owned
gains (taken: a lived gain held for good; passed up: a lived loss). Run once: python -X utf8 passed_patch.py"""
p = "plansworld.py"
s = open(p, encoding="utf-8").read()

a = '''    from sov_agent import inv_id
    situational = agent.__dict__.get("situational") or {}
    mating = {c for c, effects in situational.items() if MATE in effects}'''
b = '''    from sov_agent import inv_id
    situational = agent.__dict__.get("situational") or {}
    if getattr(agent.world, "passed_read", False):   # (the agent's record is push_leads since it was renamed: read as `situational`,
        situational = agent.__dict__.get("push_leads") or situational   # nothing was found and no passed mate was ever a loss; 2026-11-21)
    mating = {c for c, effects in situational.items() if MATE in effects}'''
assert s.count(a) == 1
s = s.replace(a, b)

a = '''def give(agent, world):'''
b = '''CAPTURE = "potential:capture+0_won"   # (an owned gain: a piece of theirs the mind's own reading shows hanging or traded, taken)


def capturable(agent):
    """The mind's moves on offer that take a piece of theirs its own reading shows hanging (theirs to lose for nothing) or traded (the
    mind comes out ahead): {move id: (piece, doing)}. Each is told it causes CAPTURE, as an owned prediction's way (world.passed_read;
    the user, 2026-11-21, "is there any lived gain for capturing a 'hanging' piece of the opponent?"; "yes")."""
    w = agent.world
    me, them = seat(w)
    theirs_ = "black_" if me == WHITE else "white_"
    at = {sq: o for o, sq in w.where.items() if sq is not None and o.startswith(theirs_)
          and w.shown.get(f"{o}_bearing") in ("hanging", "traded")}
    if not at:
        return {}
    und = agent.mind.understanding
    out = {}
    for label, move in w.offers().items():
        sq = move.final_square if hasattr(move, "final_square") else move.to_square
        if sq in at and w.board.pieces[sq] and w.board.colors[sq] == them:
            c = f"{label}_push:{w.ids_at(move.from_square)}_present"
            out[c] = (at[sq], w.shown.get(f"{at[sq]}_bearing"))
            e = und.rel.get(c, {}).get(("causes", CAPTURE))
            if e is None or e[0] + e[1] <= 0:
                und.add(c, "causes", CAPTURE, "told", 1.0)
                und.add(CAPTURE, "caused_by", c, "told", 1.0)
    return out


def read_capture_passed(agent, choice):
    """A piece of theirs left hanging is a gain passed up, a loss of territory; taken, a lived gain held for good (the user's rulings: a
    missed gain is a lived loss, 2026-11-?; a mate passed up is lost, 2026-11-17; "yes", 2026-11-21). Called after each tick with what
    the mind chose, from the moves capturable() read before it."""
    from sov_agent import inv_id
    if not getattr(agent.world, "passed_read", False):
        return
    cap = agent.__dict__.get("_capturable") or {}
    if not cap:
        return
    made_push = choice is not None and choice[0] not in ("commit", "ask")
    if not made_push:
        return
    c = inv_id(choice)
    if c in cap:
        agent.own_prediction(CAPTURE, True)
        n = len(agent.__dict__.setdefault("captures_won", [])) + 1
        agent.captures_won.append((agent.mind.t, c, cap[c]))
        agent.track_region(f"won_piece_{n}", True)   # a lived gain, held for good (as each forced mate is)
        agent.mind.territory.rows[f"won_piece_{n}"]["for_good"] = True
    else:
        agent.own_prediction(CAPTURE, False)
        agent.__dict__.setdefault("captures_passed", []).append((agent.mind.t, c, sorted(cap)))


def give(agent, world):'''
assert s.count(a) == 1
s = s.replace(a, b)

a = '''    stalemate_read = True   # (cognitivechess_v2, the user, 2026-11-17: "stalemate is an opponent plan")'''
b = a + '''
    passed_read = False   # (2026-11-21: a missed mate read again; their hanging pieces as owned gains, taken or passed: "world.passed_read")'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)

p = "rung4p.py"
s = open(p, encoding="utf-8").read()
a = '''        if self.mind.p.improvement_territory and self.mind.p.improvement_options:   # options the mind makes for its open ways'''
b = '''        if getattr(self.world, "passed_read", False):   # their hanging pieces it could take this slice (plansworld.capturable, 2026-11-21)
            import plansworld
            self._capturable = plansworld.capturable(self)
            if self._capturable and plansworld.CAPTURE.replace(":", "_", 1) not in self.mind.territory.rows:
                self.own_prediction(plansworld.CAPTURE, True)   # (owned from the first time one is on offer, as the win's potential is)
        if self.mind.p.improvement_territory and self.mind.p.improvement_options:   # options the mind makes for its open ways'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)

p = "evidence_vs_random.py"
s = open(p, encoding="utf-8").read()
a = '''    from plansworld import give, read_mate_passed'''
assert s.count(a) == 1
s = s.replace(a, '''    from plansworld import give, read_capture_passed, read_mate_passed''')
a = '''        read_mate_passed(a, choice)'''
assert s.count(a) == 1
s = s.replace(a, '''        read_mate_passed(a, choice)
        read_capture_passed(a, choice)''')
a = '''                  "contested_losses": True},   # (+ a contested region lost is felt: 61. Nxc7 stalemated at +17, 2026-11-21)'''
assert s.count(a) == 1
s = s.replace(a, a + '''
    "lived_g": {"lived_loss_lessons": True, "plans.THROUGH_CHECK": "best", "open_mindedness": 1.0, "held_losses_by_state": True,
                "world.repetition_read": True, "world.ratio_read": True, "world.resting_one_state": True,
                "world.question_sacrifices": True, "world.traded_read": True, "world.danger_read": True,
                "faithful_choice": True, "counted_pull": True, "anti_unbinds": True,
                "abstract_grows": True, "held_edges": True, "undo_loops": True, "condition_subwants": True, "loop_unbinds": True,
                "contested_losses": True, "world.passed_read": True},   # (+ their hanging pieces as owned gains, and the missed mate
    #   read again: the user, 2026-11-21, "yes")''')
open(p, "w", encoding="utf-8").write(s)
print("patched")
