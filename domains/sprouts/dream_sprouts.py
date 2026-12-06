"""The want-dream for Sprouts (PLAN.md, the third part of the split fix): cognitivechess_v2/dream.py's dream_for_want ported onto the
seat's copy_world, so the mind's own predictions reach where this game's consequences land.

As chess has it (the user, 2026-11-16: dreams tied to the want in hand): on the mind's move, with a want held, each push on offer not
already known to bring the want is played on a copy of the seat, then the opponent's reply in their shoes, and what the position then
shows is read. A push the dream saw bring the want is written TOLD, as self-talk, until the world answers: the next real move is the
experiment, its lived answer funds the edge through noticing, or the told evidence is withdrawn (the refusal). What the push did to the
want's own regions is told the same way. One dream per (want, position), at most WANT_TRIALS pushes a dream (chess's budget).

In their shoes (chess's shoes.py, ported): the reply is the push the mind's own tournament picks from the opponent's seat (shoes()).

"Bring the want" is read on the copy after the reply, as chess reads it (SovAgent.held on the facts shown), with one more reading this
world gives: the mind's wants here are potential effects (potential:game_won, potential:region+0_sheltering), and after the reply it is
the mind's move again, so what the copy's own push_predictions say a push there would bring is added, in potential form, to what the
dream shows. **My reading, named:** the world's own one-ply prediction counts as what the position holds.

Nothing is written as lived; nothing imagined funds (the firewall). The seat is never touched: the dream plays on copies."""
from force_world import inv_id

WANT_TRIALS = 8   # pushes a want-dream may play in one position (chess's budget)


MINE_ONLY = ("own:", "subwant:", "phase:", "meta:", "exp:", "q:")   # the mind's own motivations and what they move (chess's shoes.py)


def shoes(agent, copy):
    """The opponent's reply as the mind would make it in their shoes (cognitivechess_v2/shoes.py, ported as it is): the mind's own
    tournament run over the opponent's pushes from the opponent's seat (Mind.imagined_levels, the firewall: nothing kept). The
    opponent's pushes enter the pool as offers with the potential force each would exert there (the seat's work, as the mind's own
    potentials are read) and the causes tags the mind's record gives them (push ids are the same from either seat); the mind's own
    wants, sub-wants, slots, phases, meta and experiments are set aside; what the mind imagines the opponent wants is the win from its
    side and the plan against it (their_wants: the ownership machinery's wants from the other seat, as chess runs its register from the
    other side). The reply is the push the tournament carried furthest; with none winning a slot, the highest first-level bid. First the
    reply was the push the record funded most toward the win: a shortcut, refused 7-8 times for every 1 cashed (runs/duel_s0)."""
    import os
    from molecules import clause
    mind, und = agent.mind, agent.mind.understanding
    them = copy.them_seat()
    offers = them.offered()
    if not offers:
        return None
    told = mind.p.credulity
    if os.environ.get("SPROUTS_SHOES", "mind") == "record":   # (the arm: the first shoes, the push the record funds most toward the win)
        best, best_f = None, -1.0
        for inv, mv in sorted(offers.items()):
            e = und.rel.get(inv_id(inv), {}).get(("causes", "potential:game_won"), (0.0, 0.0, 0.0))
            if e[0] + e[1] > best_f:
                best, best_f = mv, e[0] + e[1]
        return best
    cands, by = {}, {}
    for inv, mv in sorted(offers.items()):
        cid = inv_id(inv)
        causes = tuple(sorted(f"causes:{e}" for (r, e), f in und.rel.get(cid, {}).items() if r == "causes" and f[0] + f[2] + told * f[1] > 0))
        cands[cid] = clause(cid, tags=("invitation", inv[1]) + causes)
        cands[cid].act = max(1.0, them.work(inv))
        by[cid] = mv
    pool = {i: x for i, x in mind.pool.items()
            if "invitation" not in x.tags and "goal" not in x.tags and "subwant" not in x.tags and not i.startswith(MINE_ONLY)}
    theirs = [clause("own:control:potential_game_won", tags=("ownership", "region:potential_game_won"), sites=("control?potential_game_won",)),
              clause("subwant:potential:game_won", tags=("control?potential_game_won", "subwant", "region:potential_game_won"),
                     sites=("causes:potential:game_won",)),
              clause("subwant:plan_stuck_none", tags=("contested?plan_stuck", "subwant", "region:plan_stuck"), sites=("causes:plan_stuck_none",))]
    for x in theirs:
        x.act = 1.0
    pool.update({x.id: x for x in theirs})
    pool.update(cands)
    levels = mind.imagined_levels(pool, set(cands))
    for L in range(len(levels) - 1, -1, -1):
        won = [i for i in levels[L]["winners"] if i in by]
        if won:
            return by[won[0]]
    bids = levels[0]["bids"] if levels else {}
    return by[min(by, key=lambda i: (-bids.get(i, 0.0), i))]


def dream_for_want(agent, invs):
    """-> the number of pushes dreamed (0 when no want is held, nothing is on offer, or this (want, position) was dreamed already)."""
    mind, und, world = agent.mind, agent.mind.understanding, agent.world
    told_log = agent.__dict__.setdefault("dream_want_told", {})
    read_upto = agent.__dict__.get("_dream_want_read", 0)
    # the told edges are answered once the reply has landed and the mind reads again (its next turn), or at the game's end if the push ended
    # it (first only on a turn with pushes on offer, so a last push's edge was answered in the next game, from the next game's position:
    # 7 of 9 refusals, 2026-12-05); a told edge names a potential two plies on, so the answer is read in the same potential form: what the
    # forces predict a push here would bring, the state holding now, or the game won
    if not invs and world.over is None:
        return 0
    now = {f"potential:{rel}" for _, _, _, rel, _ in world.push_predictions()} if world.over is None else set()
    if world.over == world.me:
        now.add("potential:game_won")
    facts_now = set(agent.facts_now())
    keys = world.__dict__.get("push_keys", [])
    ptr = agent.__dict__.setdefault("_dream_key_ptr", 0)
    for pushed in agent.pushed[read_upto:]:
        inv, names = pushed[0], pushed[2]
        mid = inv_id(inv)
        made_from = None
        if inv[1] == "hand":   # a push on the game (asks and commits are not the world's pushes): the next of the world's record with this inv
            while ptr < len(keys) and keys[ptr][1] != inv:
                ptr += 1
            if ptr < len(keys):
                made_from = keys[ptr][0]
                ptr += 1
        agent._dream_key_ptr = ptr
        for (m, g), told_at in list(told_log.items()):
            if m != mid:
                continue
            # the edge was dreamed from one position and the push's id is its structure, which recurs: made from another position, the
            # edge is not answered but taken back, as a told link is when its situation is gone (situational_told); first every making of
            # the structure anywhere answered it, and 8 of 9 answers were refusals (2026-12-05)
            if isinstance(told_at, tuple) and told_at[1] != made_from:
                for c, rel, o in ((m, "causes", g), (g, "caused_by", m)):
                    e = und.rel.get(c, {}).get((rel, o))
                    if e is not None and e[1] > 0:
                        e[1] -= 1.0
                        und.changed(c)
                agent.__dict__.setdefault("dream_withdrawn", []).append((mind.t, m, g))
                told_log.pop((m, g), None)
                continue
            if g not in names and g not in now and g not in facts_now:   # refused: the self-talk withdrawn (a want named as a state holds
                #  now, or as a potential is predicted now, or came with the push)
                for c, rel, o in ((m, "causes", g), (g, "caused_by", m)):
                    e = und.rel.get(c, {}).get((rel, o))
                    if e is not None and e[1] > 0:
                        e[1] -= 1.0
                        und.changed(c)
                        und.log.append((mind.t, f"retract:{rel}", (c, o)))
                agent.__dict__.setdefault("dream_refused", []).append((mind.t, m, g))
            else:
                agent.__dict__.setdefault("dream_cashed", []).append((mind.t, m, g))
            told_log.pop((m, g), None)
    agent.__dict__["_dream_want_read"] = len(agent.pushed)
    goal = agent.goal
    if goal is None or not invs:
        return 0
    memo = agent.__dict__.setdefault("dream_want_memo", set())
    key = (goal, world.position_key())
    if key in memo:
        return 0
    memo.add(key)
    parts = goal[4:].split("&") if goal.startswith("all:") else [goal]
    objs = {agent.owner_of(x) for x in parts} - {None}
    before = world.read()
    n = 0
    for c, inv in sorted(invs.items()):
        if n >= WANT_TRIALS:
            break
        mid = inv_id(inv)
        e = und.rel.get(mid, {}).get(("causes", goal))
        if e is not None and (e[0] > 0 or e[1] > 0):
            continue   # already lived, or already told: nothing left to dream here
        copy = world.simulation()
        mv = copy.offered().get(inv)
        if mv is None:
            continue
        copy.act(inv)
        copy.act(None)   # the landing
        # every reply the opponent has (warpchess's line: held after every reply or only some; the user's commit rule: a line is for an
        # expected or forced reply): the edge is told only when the potential holds after every one. First the one reply the mind would
        # make in their shoes, refused 10 to 2 by a random mover (2026-12-05); the shoes' reply still gives the line to commit to
        replies = list(copy.pos.moves())   # every legal reply (first the opponent seat's offers, which fold alike moves into one, so
        # replies differing only in their spots were never imagined and "every reply" was not every reply: 7 of 9 edges refused, 2026-12-05)
        shoes_reply = shoes(agent, copy)
        branches = []
        for reply in (replies or [None]):
            c2 = copy.simulation()
            if reply is not None:
                c2.pos.apply(reply)
                c2.pending, c2.drawing = None, None
                if not c2.pos.moves():
                    c2.finish()
                c2.shown = c2.read()
            branches.append((reply, c2))
        if not branches:
            continue
        held_all = None
        for reply, c2 in branches:
            f2 = {f"{o}_{st}" for o, st in c2.shown.items()}
            if c2.over is None and c2.pos.player == c2.me:
                f2 |= {f"potential:{rel}" for _, _, _, rel, _ in c2.push_predictions()}
            elif c2.over == c2.me:
                f2.add("potential:game_won")
            held_all = f2 if held_all is None else (held_all & f2)
        copy = next((c2 for reply, c2 in branches if reply is shoes_reply), branches[0][1])   # the shoes' branch, for the line
        after = dict(copy.shown)
        facts = held_all
        # the mind's wants are potential effects (potential:<relative effect>); what the copy's own forces predict one ply on, after the
        # reply, is what the position holds in that form (first the win alone, as a state, which held() could never match: traced
        # 2026-12-05, 85 dreams told nothing)
        if copy.over is None and copy.pos.player == copy.me:
            preds = copy.push_predictions()
            # the line to the win (the user's commit design in its two-player form, noted for chess 2026-11-12 and built here): this push,
            # the reply in their shoes, then the push the copy's forces predict wins. Kept per position for the runner to offer as a
            # commitment (SproutsAgent.force_predict -> sequence_predicted); made, it dissolves if the reply is not the expected one
            # (commit_on_track: the forces no longer predict the win along what is left) and is answered where the game's outcome lands
            if goal == "potential:game_won":
                lines = agent.__dict__.setdefault("dream_lines", {}).setdefault(world.position_key(), [])
                for _, _, _, rel, chain in preds:
                    if rel == "game_won" and (mid, chain[0]) not in lines:
                        lines.append((mid, chain[0]))
        n += 1
        if agent.held(goal, facts):   # the dream saw this push bring the want (SovAgent.held)
            und.add(mid, "causes", goal, "told")
            und.add(goal, "caused_by", mid, "told")
            told_log[(mid, goal)] = (mind.t, key[1])   # (the position dreamed from: the edge is answered only by a making from it)
        for o in objs:   # and what the push did to the want's own regions, told as it stood
            st = after.get(o)
            if st is not None and st != before.get(o):
                f = f"{o}_{st}"
                if und.rel.get(mid, {}).get(("causes", f), (0, 0, 0))[1] <= 0:
                    und.add(mid, "causes", f, "told")
                    und.add(f, "caused_by", mid, "told")
                    told_log[(mid, f)] = (mind.t, key[1])
    agent.__dict__.setdefault("dream_log", []).append((mind.t, goal, n))
    return n
