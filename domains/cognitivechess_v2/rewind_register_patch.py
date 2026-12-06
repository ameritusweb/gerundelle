"""One-off patch (2026-11-22; the user: "does a promotion count as an opponent plan?", then "yes"): the rewind's loss and root read from
the territory register. Run once: python -X utf8 rewind_register_patch.py"""
p = "rewind.py"
s = open(p, encoding="utf-8").read()
i = s.index("def check(a, w, snaps, state):")
new = '''def check(a, w, snaps, state):
    """After Black's move: a real loss since its last decision? -> the snapshot to rewind to, or None (state["issue"] set when a real loss
    can't be rewound). What was lost is the register's (the user, 2026-11-22: "does a promotion count as an opponent plan?", then "yes"):
    the regions that went lost since its last decision, the heaviest by the mind's region weights — a piece's bearing taken, a plan of
    theirs made or made unstoppable (a promotion, a piece won, a pin). Real: the material balance down LOSS_MIN or more after what White
    wins back at once (a trade is not a loss). The root, from the register too: the earliest of its last REWIND_BACK decisions at which
    that region was still held or contested and its move made the difference — its prediction touched the region where another move's
    left it alone, or another move was predicted to bring it back and its move wasn't (the lessons' difference rule). For a piece, the
    force structure as well: its move changed the forces on the piece (assume.force_change) where a move of the structure's would have
    kept it (assume.prevented), or the threat ignored where one would still have. The move made there is blamed, told."""
    import assume
    if not snaps or w.board.turn != 1 or state["game_rewinds"] >= REWINDS_PER_GAME:
        return None
    last = snaps[-1]
    if last["move"] is None or last["game"] != len(w.games):
        return None
    from analyze_vs_random import see
    now = chess.Board(w.board.to_fen())
    back = max((see(now, m) for m in now.legal_moves if now.is_capture(m)), default=0)   # what White wins back at once (static
    drop = _material(last["fen"]) - _material(now.fen())                                   # exchange): a trade is not a loss (2026-11-22:
    if drop - max(0, back) < LOSS_MIN:                                                      # first 4...Bxh3, gxh3 to come, was rewound)
        return None
    n_log = len(a.__dict__.get("anti_log", []))
    if a.mind.p.anti_wants:   # the loss read before the register is set back (2026-11-22: the capture is written to the register at the end
        a.anti_update({})     # of Black's slice and read on the next tick; rewound first, it was never read: no lesson, no anti-want)
    terr = a.mind.territory
    weigh = a.region_weigher()
    lost_regions = [r for r, row in terr.rows.items() if any(ev == "lost" and t_ > last["t"] for t_, ev in row["history"])]
    if not lost_regions:
        state["issue"] = f"a loss of {drop} (back {back}) at half-move {w.moved}, and no region of the register lost"
        return None
    region = max(lost_regions, key=weigh)
    piece = region[: -len("_bearing")] if region.endswith("_bearing") and region.startswith("white_") else None
    cands = [s for s in snaps[-REWIND_BACK:] if s["game"] == len(w.games) and s["move"] is not None]
    root, why = None, None
    for k, s in enumerate(reversed(cands)):   # k = 0: its last decision; the earliest that qualifies is the root
        if (s["game"], s["moved"]) in state["rewound"]:
            continue
        if (s["terr"]["rows"].get(region) or {}).get("holder") not in ("mine", "contested"):
            continue   # already lost there: not where it was lost
        made, regs = s.get("at_move") or (None, {})
        regains = s.get("regains_at_move") or {}
        mine_ = regs.get(made) if made is not None else None
        if mine_ is not None and region in mine_ and any(region not in v for k_, v in regs.items() if k_ != made):
            root, why = s, "made_difference"
            continue
        if made is not None and region not in regains.get(made, ()) and any(region in v for k_, v in regains.items() if k_ != made):
            root, why = s, "not_brought_back"
            continue
        if piece is not None:
            sq = s["world"]["where"].get(piece)
            if sq is not None:
                fc = assume.force_change(s["fen"], s["move"], sq)
                if fc is not None and assume.prevented(s["fen"], s["move"], sq, 2 * k + 2):
                    root, why = s, fc[0]
                elif assume.prevented(s["fen"], s["move"], sq, 2 * k + 2):
                    root, why = s, "ignored"
    if root is None:   # a real loss with no root found: an issue (the user, 2026-11-22: stop at the first sign of one)
        state["issue"] = f"{region} lost at half-move {w.moved}, no root found in its last {len(cands)} decisions"
        return None
    state["rewound"].add((root["game"], root["moved"]))
    state["game_rewinds"] += 1
    problems = []   # (the first signs of an issue, for the run's asserts: the user, 2026-11-22)
    les = [x for x in a.__dict__.get("lived_lessons", []) if x["t"] == a.mind.t and str(x["effect"]).startswith(region)]
    if not les:
        problems.append(f"no lived lesson for {region} at the loss")
    if not any(ev == "set" and t_ == a.mind.t for t_, _, ev in a.__dict__.get("anti_log", [])[n_log:]):
        problems.append(f"the loss of {region} set no anti-want (anti-want {a.__dict__.get('anti')})")
    und = a.mind.understanding
    kind = les[-1]["kind"] if les else region
    mid = (root.get("at_move") or (None,))[0] or next((r["move"] for r in a.__dict__.get("reason_log", []) if r["t"] >= root["t"]), None)
    if mid is not None:   # the move made at the root causes the loss (told: a blame, held until tested)
        und.add(mid, "causes", f"potential:{kind}", "told", 1.0)
        und.add(f"potential:{kind}", "caused_by", mid, "told", 1.0)
    a.__dict__.setdefault("rewind_log", []).append(dict(t=a.mind.t, game=len(w.games) + 1, piece=region, to_moved=root["moved"],
                                                       from_moved=w.moved, move=root["move"], blamed=mid, kind=kind, why=why,
                                                       problems=problems))
    return root
'''
s = s[:i] + new
a = '''real game"). When a piece of the mind's is taken, the mind goes back to the earliest of its own recent decisions whose move changed the
forces on that piece (assume.force_change: moved into their press, a guard taken away, their line opened) where a move of the
structure's would have kept it (assume.prevented, the structure-pruned minimax, over the plies to the loss); none, its last decision if
the threat was ignored there,
and the game goes on'''
b = '''real game"). At a real loss — a region of the register lost: a piece's bearing taken, a plan of theirs made or made unstoppable — the
mind goes back to the root, the earliest of its recent decisions where its move made the difference to that region (check()), and the
game goes on'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)

p = "evidence_vs_random.py"
s = open(p, encoding="utf-8").read()
a = '''                snaps[-1]["move"] = tr.moves[n]
'''
b = '''                snaps[-1]["move"] = tr.moves[n]
                snaps[-1]["at_move"] = a.__dict__.get("_regions_at_move")   # (each move on offer's predicted regions, and those each would
                snaps[-1]["regains_at_move"] = dict(a.__dict__.get("_decision_regains") or {})   # bring back, as the move was made)
'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)
print("patched")
