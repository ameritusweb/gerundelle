"""The rewind (the user, 2026-11-22: "the mind should rewind"; "which means you have to reset the territory register"; "it becomes the
real game"). At a real loss — a region of the register lost: a piece's bearing taken, a plan of theirs made or made unstoppable — the
mind goes back to the root, the earliest of its recent decisions where its move made the difference to that region (check()), and the
game goes on from there: the board, the world's readings, the territory register, the position-bound state of the agent and of
the mind (its want in hand and stack, commitments, anti-wants, activations) and the opponent's sampler are set back to that decision.
What it has learned stays: the understanding (lived lessons, the loss's lesson among them, blames, feared kinds), the records of trust,
the experience logs. The move made there is blamed (told: causes the loss's kind), so the same move in the same position now carries
it. Each position is rewound to at most once (a mind that makes the same move again plays on), at most REWINDS_PER_GAME a game.
Used by evidence_vs_random's loop (an arm's "loop.rewind"). With "loop.rewind_assert" the run stops at the first sign of an issue (no
lesson or no anti-want from the loss) or a repeat (the same move again at the rewound root), its state saved for the trace (RewindAssert).
"""


class RewindAssert(RuntimeError):
    """The run stopped at a rewind's first sign of an issue (the user, 2026-11-22)."""
import copy

import chess

REWIND_BACK, REWINDS_PER_GAME, LOSS_MIN = 3, 12, 3   # (where its look-back starts: three of its decisions)
BACK_STEP, BACK_MAX, SNAP_KEEP = 4, 31, 32   # (the look-back widens by four after every repeat — the user, 2026-11-22, "why not widen it by
#                                             four, after every repeat; from three" — up to BACK_MAX; the snapshots kept for it)


def look_back(a):
    """The mind's own look-back, in its decisions: REWIND_BACK to start, widened by BACK_STEP after each repeat (kept, as its trust
    records are: a repeat says the root was too recent)."""
    return a.__dict__.get("rewind_back", REWIND_BACK)


def widen(a):
    """After a repeat: the look-back four wider (up to BACK_MAX). -> the new look-back, or None at the cap."""
    cur = look_back(a)
    if cur >= BACK_MAX:
        return None
    a.rewind_back = min(BACK_MAX, cur + BACK_STEP)
    return a.rewind_back   # (how many of its decisions back it looks, rewinds a game, and the material lost
#                                                     that counts as a piece taken: a knight or more; my choices)
VAL = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}

AGENT_KEYS = ("goal", "stack", "intent", "committed", "watching", "queue", "running", "kept", "serving",
              "loop_want", "loop_since", "meeting", "asking", "budget", "room", "predicted", "predicted_now", "assumption_breaks",
              "_assumed_now", "_tool_held_now", "_stakes", "_capturable", "_offered_before", "_route", "sub_since", "last_seen",
              "seen_objs", "watched_objs", "_lost_read", "_last_own_push", "_regions_at_move", "_decision_regions",
              "_decision_regains", "_open_losses", "noticed", "news", "just", "woken", "quiet", "sealed", "recalled", "gave_up")
MIND_KEYS = ("anti_defense", "perceived", "prev", "prev_tags", "pending", "held_wants", "wants_above",
             "plan_pull", "potentials", "S", "S_prev", "energy")
# (the anti-want — anti, anti_doing, the mind's anti_targets and anti_threats — is not set back: what it doesn't want arises from the loss
#  it rewound for, and is learned as the lessons are; 2026-11-22: first it was set back to the root's, from before the loss, and after
#  the rewind 4. Nh3 was played again, its told blame reaching nothing)


def _material(fen):
    """White's balance: its material less Black's (2026-11-22: first White's own only, and an exchange it lost by 2, Rxe7+ Kxe7, read
    as a rook taken)."""
    b = chess.Board(fen)
    return sum(VAL.get(p.piece_type, 0) * (1 if p.color == chess.WHITE else -1) for p in b.piece_map().values())


def snapshot(a, w, black, tr):
    """The position-bound state at a decision of the mind's (White to move), shared references to the mind and opponent kept."""
    memo = {id(a): a, id(a.mind): a.mind, id(black): black, id(a.mind.territory): a.mind.territory}
    terr = a.mind.territory
    return dict(
        t=a.mind.t, moved=w.moved, game=len(w.games), fen=w.board.to_fen(), move=None,
        world=copy.deepcopy(w.__dict__, memo),
        terr=copy.deepcopy({k: v for k, v in terr.__dict__.items() if k != "mind"}, memo),
        agent={k: copy.deepcopy(a.__dict__[k], memo) for k in AGENT_KEYS if k in a.__dict__},
        mind={k: copy.deepcopy(a.mind.__dict__[k], memo) for k in MIND_KEYS if k in a.mind.__dict__},
        rng=black.rng.getstate() if hasattr(black, "rng") else None,
        tr_moves=list(tr.moves))


def restore(s, a, w, black, tr):
    """The game set back to snapshot s: it becomes the real game from there."""
    memo = {id(a): a, id(a.mind): a.mind, id(black): black, id(a.mind.territory): a.mind.territory}
    w.__dict__.clear()
    w.__dict__.update(copy.deepcopy(s["world"], memo))
    terr = a.mind.territory
    for k in [k for k in terr.__dict__ if k != "mind"]:
        del terr.__dict__[k]
    terr.__dict__.update(copy.deepcopy(s["terr"], memo))
    for k in AGENT_KEYS:
        if k == "last_seen" and k in s["agent"] and isinstance(a.__dict__.get(k), dict):   # (in place: the world's noticed() hook holds
            a.__dict__[k].clear()                                                          #  this dict; a new one would go unwritten)
            a.__dict__[k].update(copy.deepcopy(s["agent"][k], memo))
        elif k in s["agent"]:
            a.__dict__[k] = copy.deepcopy(s["agent"][k], memo)
        else:
            a.__dict__.pop(k, None)
    for k in MIND_KEYS:
        if k in s["mind"]:
            a.mind.__dict__[k] = copy.deepcopy(s["mind"][k], memo)
        else:
            a.mind.__dict__.pop(k, None)
    for k in ("reason_log",):   # (its record of the moves it made: the abandoned line's moves go, the line is the game's)
        if k in a.__dict__:
            a.__dict__[k] = [r for r in a.__dict__[k] if r["t"] < s["t"]]
    for k in ("_fen_at", "_where_at"):
        d = a.__dict__.get(k)
        if d:
            for t_ in [t_ for t_ in d if t_ > s["t"]]:
                del d[t_]
    if s["rng"] is not None:
        black.rng.setstate(s["rng"])
    tr.moves = list(s["tr_moves"])
    tr.cb = chess.Board()
    for u in tr.moves:
        tr.cb.push(chess.Move.from_uci(u))


def no_worse(s, other):
    """Whether the move `other` (a push id) at decision s comes out no worse over two plies (assume.net_after) than the move made there:
    a root needs an alternative that keeps what was lost without losing more (2026-11-22)."""
    import re
    import assume
    mm = re.search(r"([a-h][1-8][a-h][1-8][qrbn]?)", str(other))
    if not mm or not s.get("move"):
        return False
    b = chess.Board(s["fen"])
    try:
        alt, played = chess.Move.from_uci(mm.group(1)), chess.Move.from_uci(s["move"])
    except ValueError:
        return False
    if alt not in b.legal_moves or played not in b.legal_moves:
        return False
    return assume.net_after(b, alt) >= assume.net_after(b, played)


def check(a, w, snaps, state):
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
    cands = [s for s in snaps[-look_back(a):] if s["game"] == len(w.games) and s["move"] is not None]
    since = cands[0]["t"] if cands else last["t"]   # (lost since the earliest decision it looks back over, and lost still: 2026-11-22, first
    lost_regions = [r for r, row in terr.rows.items()   # only since the last, and a rook lost when it went hanging three slices before it
                    if row.get("holder") == "lost" and any(ev == "lost" and t_ > since for t_, ev in row["history"])]   # was taken was
    #                                                     passed over for a king-zone square, weight 1)
    taken = [f"{o}_bearing" for o, sq in last["world"]["where"].items() if o.startswith("white_") and sq is not None
             and w.where.get(o) is None and f"{o}_bearing" in terr.rows]   # (a piece taken on their last move comes first, whenever its
    if taken:                                                             #  region went lost: 2026-11-22, the queen, lost to the register
        lost_regions = taken                                              #  when first attacked, was passed over for a pawn's plan)
    if not lost_regions:
        state["issue"] = f"a loss of {drop} (back {back}) at half-move {w.moved}, and no region of the register lost"
        return None
    ws = copy.copy(w)   # (weighed as they stood before the loss: the world at the earliest decision it looks back over — a piece's weight is
    ws.__dict__ = dict((cands[0] if cands else last)["world"])   # what it reaches, and a piece taken reaches nothing: 2026-11-22, a rook
    region = max(lost_regions, key=lambda r: ws.region_weight(r) if hasattr(ws, "region_weight") else weigh(r))   # taken weighed 1)
    if state.get("widen_for") != (len(w.games), region):   # a new loss: the look-back back at three (the user, 2026-11-22, "I told you to
        a.rewind_back = REWIND_BACK                        # reset at 3"; first the widening was kept, and every later loss started wide)
        state["widen_for"] = (len(w.games), region)
    elif state.get("tried", {}).get((len(w.games), region)):   # the same loss again after a rewind for it: the lived test failed — the
        nb = widen(a)                                           # look-back four wider (the user, 2026-11-22, option 2: "the game tests it")
        if nb is not None:
            state.setdefault("notes", []).append(f"LOOK-BACK widened to {nb} of its decisions: {region} lost again after its rewind")
    cands = [s for s in snaps[-look_back(a):] if s["game"] == len(w.games) and s["move"] is not None]
    t_lost = max(t_ for t_, ev in terr.rows[region]["history"] if ev == "lost")   # (when the loss was lived: the register's event)
    piece = region[: -len("_bearing")] if region.endswith("_bearing") and region.startswith("white_") else None
    root, why = None, None
    for k, s in enumerate(reversed(cands)):   # k = 0: its last decision; the NEAREST that qualifies is the root (the user, 2026-11-22,
        if root is not None:                   # "FIX IT": first the earliest, and each widening leapt to the window's far end)
            break
        if (s["game"], s["moved"]) in state["rewound"]:
            continue
        h = (s["terr"]["rows"].get(region) or {}).get("holder")
        made, regs = s.get("at_move") or (None, {})
        regains = s.get("regains_at_move") or {}
        mine_ = regs.get(made) if made is not None else None
        nxt = cands[len(cands) - k] if k > 0 else None   # the decision after this one (none: now)
        h_next = (nxt["terr"]["rows"].get(region) or {}).get("holder") if nxt else terr.rows.get(region, {}).get("holder")
        worse = (h == "mine" and h_next in ("contested", "lost")) or (h == "contested" and h_next == "lost")
        if worse and mine_ is not None and region in mine_ and                 any(region not in v and no_worse(s, k_) for k_, v in regs.items() if k_ != made):   # (and worse by its next decision: touching the region and
            #                                                                    keeping it held is no difference made, 2026-11-22)
            root, why = s, "made_difference"   # held there, and its move's prediction touched it where another's left it alone
            continue
        if h in ("lost", "contested") and made is not None and region not in regains.get(made, ()) and                 any(region in v and no_worse(s, k_) for k_, v in regains.items() if k_ != made):
            root, why = s, "not_brought_back"   # lost there, another move predicted to bring it back, its own not (2026-11-22: first
            continue                            # asked only where it was still held, and a hanging rook it could have saved was never asked)
        if piece is not None:
            sq = s["world"]["where"].get(piece)
            if sq is not None:
                fc = assume.force_change(s["fen"], s["move"], sq)
                if fc is not None and assume.prevented_better(s["fen"], s["move"], sq, min(8, 2 * k + 2)):
                    root, why = s, fc[0]
                elif assume.prevented_better(s["fen"], s["move"], sq, min(8, 2 * k + 2)):
                    root, why = s, "ignored"
    if root is None and piece is not None:   # none where the move played lost it within the horizon: the lived test — the nearest decision
        for k, s in enumerate(reversed(cands)):   # where some move keeps the piece over its horizon for no more, the game left to show
            if (s["game"], s["moved"]) in state["rewound"]:   # whether the loss comes again (the user, 2026-11-22, option 2)
                continue
            sq = s["world"]["where"].get(piece)
            if sq is not None and assume.prevented_better(s["fen"], s["move"], sq, min(8, 2 * k + 2), played_must_lose=False):
                root, why = s, "lived_test"
                break
    if root is None:   # no decision of its last REWIND_BACK had a move that kept it without losing more: forced there, not an issue
        state["forced"] = f"{region} lost at half-move {w.moved}: forced in its last {len(cands)} decisions (no move kept it for less)"
        return None   # (2026-11-22: with roots needing a no-worse alternative, a loss like the g1 rook, lost even on Stockfish's best line,
        #               is forced, and first stopped the run as an issue)
    state["rewound"].add((root["game"], root["moved"]))
    state["game_rewinds"] += 1
    state.setdefault("tried", {})[(len(w.games), region)] = state.get("tried", {}).get((len(w.games), region), 0) + 1
    problems = []   # (the first signs of an issue, for the run's asserts: the user, 2026-11-22)
    les = [x for x in a.__dict__.get("lived_lessons", []) if x["t"] >= t_lost and str(x["effect"]).startswith(region)]
    if not les:   # (a lesson from the loss when it was lived, its "lost" event, read on the tick after: 2026-11-22, first asked at the capture)
        problems.append(f"no lived lesson for {region} since its loss at t{t_lost}")
    if not any(ev == "set" and t_ >= t_lost for t_, _, ev in a.__dict__.get("anti_log", [])):
        problems.append(f"the loss of {region} at t{t_lost} set no anti-want (anti-want {a.__dict__.get('anti')})")
    und = a.mind.understanding
    kind = les[-1]["kind"] if les else region
    mid = (root.get("at_move") or (None,))[0] or next((r["move"] for r in a.__dict__.get("reason_log", []) if r["t"] >= root["t"]), None)
    if mid is not None and les and hasattr(w, "lived_rel"):   # the loss's kind relative to the root's move, as its own prediction names it
        wr = copy.copy(w)                                      # (2026-11-22: the lesson was named relative to the move before the loss was
        wr.__dict__ = dict(root["world"])                      #  lived, bearing+4_hanging, while 19. Qc2 predicted "leaves its piece 5
        k_root = wr.lived_rel(les[-1]["effect"], (mid,))       #  squares from where it lands hanging", bearing+5: the fear and the blame
        if k_root:                                             #  never met its prediction, and Qc2 was played again, 24.82 then 24.83)
            kind = k_root
            und.__dict__.setdefault("loss_rels", set()).add(kind)
    if les:   # the anti-want it carries back is the loss it rewound for (2026-11-22: the mind holds one anti-want at a time, the latest, and
        doing = str(les[-1]["effect"])[len(region) + 1:]   # one set aside comes back only when none is held; the rook's "held, hanging",
        if doing:                                          # set aside by a later king-zone loss, never came back, and 19. Qc2, its told
            cur = (a.__dict__.get("anti"), a.__dict__.get("anti_doing"))   # blame threatening only that one, was played again)
            stored_ = a.__dict__.setdefault("anti_stored", [])
            if cur[0] is not None and cur != (f"held_{doing}", doing) and cur not in stored_:
                stored_.append(cur)
            if (f"held_{doing}", doing) in stored_:
                stored_.remove((f"held_{doing}", doing))
            a.anti, a.anti_doing = f"held_{doing}", doing
            a.__dict__.setdefault("anti_log", []).append((a.mind.t, a.anti, "rewound"))
    if mid is not None:   # the move made at the root causes the loss (told: a blame, held until tested)
        und.add(mid, "causes", f"potential:{kind}", "told", 1.0)
        und.add(f"potential:{kind}", "caused_by", mid, "told", 1.0)
    a.__dict__.setdefault("rewind_log", []).append(dict(t=a.mind.t, game=len(w.games) + 1, piece=region, to_moved=root["moved"],
                                                       from_moved=w.moved, move=root["move"], blamed=mid, kind=kind, why=why,
                                                       problems=problems))
    return root
