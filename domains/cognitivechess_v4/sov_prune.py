"""SOV relations rated after each game by how much they help the mind's moves rank among Stockfish's best; what keeps coming with the
unhelpful ones becomes what the mind doesn't want (an anti-want), so the moves leading there are pushed down through the SOV.

During a game each decision records the move and the SOV relations it held about that move (its und.rel row for the push). After the
game (before the page's new game) Stockfish ranks each move (its 5 best, --depth); each relation behind a move is credited +3 top-1,
+2 top-3, +1 top-5, -1 outside (my weights), summed over every game so far. Nothing is removed (first the unhelpful relations were
deleted: the moves' concepts opened again and their SOV molecules bound the moves and pulled harder — s16/check_rel_influence.py).
Instead each relation's object gets the sum of its relations' ratings; the objects below 0 — those that come more with bad moves than
good — are the targets of an anti-want, anti:sf_rated, whose threatening relation is "causes". Mind.support then pushes down every
push on offer whose SOV relations say it causes one of them, by the relation's funding x aversion x the anti-want's activation x
w_support x T (with Params.anti_own_targets: its own targets, from mind.anti_targets_by). The anti-want stands beside the one the mind
forms from its own losses (my addition: that one is held one at a time).
  install(g) after the mind is built; after_game(g) before g.new_game()."""
import dataclasses
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CREDIT = {1: 3.0, 3: 2.0, 5: 1.0}
MISS = -1.0
ANTI = "anti:sf_rated"
REWEIGHT = os.environ.get("SF_REWEIGHT") == "1"   # (the told verdicts re-weight the territory: each kind of felt effect worth what it
#   did in the decisions it weighed in — favouring a move outside the top 5 over the top-5 moves, misled; favouring the top-5 moves, right)
SITUATED = True   # (the verdict read in its situation: each rated position gives every move on offer a case — top 5 good, else bad — in
#   the facts it stood in; a move whose cases all went bad is told it causes sf_outside_top5; one that went both ways is split by the
#   meta layer's own boundary (Meta.boundary, Meta.differentiate) and only its bad half is told; one no fact separates is told nothing.
#   Read by Mind.support through Params.anti_reads_half. First the verdict was told to the move wherever it stood: Bh5, bad at 29...,
#   was pushed down at 27..., where it is in the top 5)
MOVE_VERDICT = "only"   # (a move outside the top 5 told after the game "this push causes sf_outside_top5", that object the anti-want's
#   target: "only" — its one target; "also" — beside the separating effects; None — the effects only. The effects alone were not selective
#   — relative forms good and bad moves both lead to; 16 decisions: 1 of 7 bad moves changed into a top-5 move, 48: 0 of 13)
SF_BAD = "potential:sf_outside_top5"
ANTI_HELD = True   # (Params.anti_held_levels: the anti-wants held at every level of the tournament, as a held want is)
WANT_SPLIT = os.environ.get("SF_WANT_SPLIT") == "1"  # (a reading conflated and split as the meta layer does for a change the mind holds a want about — Params.want_split:
#   twice or more each way, Meta.mode_boundary's test — the anti-want's target being one; first Meta.outcome's, the lesser a quarter, and
#   a move top 5 in 7 of 25 positions, 10...Bf5, was told 2.87 where it is top 5)
PLAN_WAYS = 3   # (how many other ways to the want the planner looks for around a step the anti-want minds: my number)
ALL_DEPTH = 10   # (each move's loss, every move on offer at once: my depth, shallower than the top 5's for time)
PER_TARGET = False  # (one anti-want a rated target, each pressing its own: a move leading to several is pushed down by each — first one for
#   them all, which pushed a move down once whatever it led to: 1 of 7 bad decisions changed)


def install(g, depth=14):
    from molecules import clause
    a = g.a
    mind = a.mind
    und = mind.understanding
    if not mind.p.anti_wants or not mind.p.anti_own_targets:
        raise RuntimeError("sov_prune needs Params.anti_wants and anti_own_targets (each anti-want presses its own targets)")
    if SITUATED:   # (the verdict told to a split push's half is read there: Params.anti_reads_half)
        try:
            mind.p.anti_reads_half = True
            mind.p.anti_held_levels = ANTI_HELD
        except dataclasses.FrozenInstanceError:
            mind.p = dataclasses.replace(mind.p, anti_reads_half=True, anti_held_levels=ANTI_HELD)
    st = a.__dict__.get("sov_prune")   # (a mind loaded from a checkpoint: its ratings so far, reinstalled on — save_mind.py)
    if st is None or "targets" not in st:
        st = dict(decisions=[], rating={}, targets=[], rounds=[], depth=depth)
        a.__dict__["sov_prune"] = st
    o_tick = a.tick

    def anti_ids():   # one anti-want a rated target, as the mind holds one a loss (PER_TARGET; else one for them all)
        return {f"{ANTI}:{i}": {o} for i, o in enumerate(st["targets"])} if PER_TARGET else (
            {ANTI: set(st["targets"])} if st["targets"] else {})

    def tick(force=None):
        ids_ = anti_ids()
        for k_ in [k_ for k_ in mind.pool if k_.startswith(ANTI) and k_ not in ids_]:   # (a target no longer rated: its anti-want let go)
            del mind.pool[k_]
        for aid in ids_:   # each anti-want presented, as the mind's own are (an input each tick, held)
            m = mind.pool.get(aid)
            if m is None:
                mind.pool[aid] = clause(aid, tags=("anti", "region:sf_rated"))
            elif m.act < 1.0:
                mind.pool[aid] = dataclasses.replace(m, act=1.0)
        if ids_:   # its targets with it from the first tick it is presented (first only in anti_update, which the mind had not yet run at
            by_ = dict(mind.__dict__.get("anti_targets_by") or {})   # a game's first move: 1... d5, told, bid the same on and off)
            for aid, objs in ids_.items():
                by_[aid] = (objs, ("causes",))
            mind.anti_targets_by = by_
        fen0 = g.w.board.to_fen()
        n0 = g.w.moved   # (the world's own count of the mind's moves, as web_chess.think reads a move made)
        from sov_agent import inv_id
        offer0 = {str(i[0]).split(" ", 1)[1]: inv_id(i) for i in g.w.invitations()
                  if i[0] not in ("commit", "ask") and " " in str(i[0])}   # (each move on offer's push, by its uci)
        offer_all = {}   # (every push on offer for each move: a move is often offered as more than one push — 6...f5 twice, 5.30 and
        for i in g.w.invitations():   #  3.20; first one a move, and the one that won was never rated)
            if i[0] not in ("commit", "ask") and " " in str(i[0]):
                offer_all.setdefault(str(i[0]).split(" ", 1)[1], []).append(inv_id(i))
        facts0 = a.facts_now() if (SITUATED or REWEIGHT) else ()
        choice, rec = o_tick(force)
        if g.w.moved > n0:   # a move made, whatever made it — the tournament's pick, a commitment's or a plan's step (first only a push
            import chess as _chess   # chosen directly: a commitment's step was never rated — 27...e3)
            b0_, b1_ = _chess.Board(fen0), _chess.Board(g.w.board.to_fen())
            uci = next((m.uci() for m in b0_.legal_moves if (lambda c_: (c_.push(m), c_.board_fen() == b1_.board_fen())[1])(b0_.copy())), None)
            c = offer0.get(uci)
            if isinstance(choice, tuple) and choice and choice[0] not in ("commit", "ask") and inv_id(choice) in offer_all.get(uci, ()):
                c = inv_id(choice)   # (the push that was chosen, of the move's)
            if c is None:
                return choice, rec
            row = und.rel.get(c) or {}
            told_ = mind.p.credulity   # (only the relations it held as it moved — funded, by Mind.support's own test: seen + worked +
            if SITUATED:   # the situation it decided in, and each move on offer's push (for the verdict read in its situation)
                st.setdefault("offers", []).append(dict(fen=fen0, uci=uci, offer=offer_all, facts=sorted(facts0), t=mind.t))
                for k_, m_ in mind.pool.items():   # (an offered push in the pool, or the half of it the situation selects)
                    if "invitation" in m_.tags and any(k_.split("|")[0] in v_ for v_ in offer_all.values()) and "|" not in k_:
                        st.setdefault("mols", {})[k_] = m_
            parts_now = a.__dict__.get("_defense_parts") or {}   # (each move on offer's felt parts as it decided: REWEIGHT)
            felt_ = {u_: {k_: dict(parts_now[p_].get(k_) or {}) for k_ in ("lost", "back")}
                     for u_, ps_ in offer_all.items() for p_ in ps_[:1] if p_ in parts_now} if REWEIGHT else None
            st["decisions"].append(dict(fen=fen0, uci=uci, push=c, felt=felt_, facts=sorted(facts0) if REWEIGHT else None, rels=[[c, r, o] for (r, o), e in dict(row).items()   # credulity x told > 0;
                                                                 if list(e)[0] + list(e)[2] + told_ * list(e)[1] > 0]))   # first every
            #   key in the row, most of them unfunded, left at 0 — the targets were built from relations the mind didn't hold)
        return choice, rec
    a.tick = tick

    o_plan_step = a.plan_step

    def verdict_(step):   # what the register says the step, read in this situation, costs: its told sf_outside_top5, funded as
        from sov_agent import inv_id   # Mind.support funds it (credulity x told), on its concept and the half it is read as
        pid = inv_id(step)
        x = mind.meta.reading(pid) if mind.meta else pid
        tot = 0.0
        for k_ in {pid, x}:
            e = (und.rel.get(k_) or {}).get(("causes", SF_BAD))
            if e is not None:
                tot = max(tot, list(e)[0] + list(e)[2] + mind.p.credulity * list(e)[1])
        return tot

    def plan_step(invs, *args, **kw):   # (PLAN_WAYS) among the ways to the want, the one the anti-want minds least: a way whose step it
        step = o_plan_step(invs, *args, **kw)   # says costs is planned around once more, and another way to the same want with a step
        if not PLAN_WAYS or step is None or not st["targets"] or len(step) != 3:   # it minds less is taken. First the planner
            return step                     # never read it: the want's planned step, pulled 1.0, won over its push-down (9 of 19)
        best, v = step, verdict_(step)
        tried, last = {inv_id(step)}, step
        for _ in range(PLAN_WAYS):
            if verdict_(last) <= 0:
                break
            left = ({k_: i for k_, i in invs.items() if inv_id(i) not in tried} if isinstance(invs, dict)   # (the chess agent's offer: a
                    else [i for i in invs if inv_id(i) not in tried])                                    #  dict, label -> push)
            alt = o_plan_step(left, *args, **kw)
            if alt is None or len(alt) != 3:
                break
            tried.add(inv_id(alt))
            last = alt
            va = verdict_(alt)
            if va < v:
                best, v = alt, va
        st.setdefault("plan_ways", []).append([mind.t, inv_id(step), round(verdict_(step), 3), inv_id(best), round(v, 3), len(tried)])
        return best
    a.plan_step = plan_step
    from sov_agent import inv_id

    o_anti_update = a.anti_update

    def anti_update(invs):   # its own targets beside the mind's own anti-wants' (Mind.support reads mind.anti_targets_by)
        out = o_anti_update(invs)
        ids_ = anti_ids()
        if ids_:
            by_ = {k_: v_ for k_, v_ in (mind.__dict__.get("anti_targets_by") or {}).items() if not k_.startswith(ANTI)}
            for aid, objs in ids_.items():
                by_[aid] = (objs, ("causes",))
            mind.anti_targets_by = by_
        return out
    a.anti_update = anti_update

    o_defense_now = getattr(a, "defense_now", None)
    if REWEIGHT and o_defense_now is not None:
        def defense_now(invs):   # each felt effect at its kind's worth: the lived trust's own place (defense_now, trusted_effects), from
            out = o_defense_now(invs)   # what the told verdicts say each kind did in the decisions it weighed in (after_game: worth)
            worth = st.get("worth")
            parts_ = a.__dict__.get("_defense_parts")
            defense = mind.anti_defense
            if not worth or not st.get("reweight_on", True) or not parts_:
                return out
            here = frozenset(a.facts_now())   # (the situation each kind is read in: its record's split halves — de-conflated)
            for c, pt in parts_.items():
                adj = 0.0
                for side, sign in (("lost", 1.0), ("back", -1.0)):   # (a loss worth less costs less; a regain, brings less)
                    for e, v in list((pt.get(side) or {}).items()):
                        f = worth_factor(st, e, here)
                        if f != 1.0:
                            adj += sign * (1.0 - f) * v
                            pt[side][e] = v * f
                if defense is not None and c in defense and adj:
                    defense[c] += adj
            return out
        a.defense_now = defense_now
    return st


def after_game(g):
    """Rate the game's decisions by Stockfish's ranks; the objects that come more with bad moves become the anti-want's targets."""
    import chess
    import chess.engine
    st = g.a.__dict__.get("sov_prune")
    if not st or not st["decisions"]:
        return None
    sys.path.insert(0, os.path.join(HERE, "..", "cognitivechess_v2"))
    from mate_oracle import ENGINE
    eng = chess.engine.SimpleEngine.popen_uci(ENGINE)
    eng.configure({"Threads": 1})   # (one thread: the same ranks every run)
    top3 = miss = 0
    tops_ = {}
    decided_top = []
    try:
        for d in st["decisions"]:
            if not d["uci"]:
                continue
            b = chess.Board(d["fen"])
            if b.is_game_over():
                continue
            infos = eng.analyse(b, chess.engine.Limit(depth=st["depth"]), multipv=5)
            top = [i["pv"][0].uci() for i in infos if i.get("pv")]
            rank = top.index(d["uci"]) + 1 if d["uci"] in top else None
            loss = 1.0
            if rank is None and infos and infos[0].get("pv"):   # how bad: its loss against the best, in pawns (1 to 5) — how strongly told
                best_cp = infos[0]["score"].pov(b.turn).score(mate_score=10000)
                b2 = b.copy()
                b2.push(chess.Move.from_uci(d["uci"]))
                if not b2.is_game_over():
                    mine_cp = -eng.analyse(b2, chess.engine.Limit(depth=st["depth"]))["score"].pov(b2.turn).score(mate_score=10000)
                    loss = min(5.0, max(1.0, (best_cp - mine_cp) / 100.0))
            credit = MISS if rank is None else (CREDIT[1] if rank == 1 else CREDIT[3] if rank <= 3 else CREDIT[5])
            top3 += rank is not None and rank <= 3
            miss += rank is None
            tops_[d["fen"]] = top
            decided_top.append((d, top))
            if d.get("push"):
                st.setdefault("loss", {})[d["fen"]] = loss if rank is None else 0.0
            if MOVE_VERDICT and not SITUATED and rank is None and d.get("push"):   # the verdict told to the push itself: its own relation
                g.a.mind.understanding.add(d["push"], "causes", SF_BAD, "told", loss * float(os.environ.get("SF_VERDICT_X", "1")))
            for c, r, o in d["rels"]:
                k = json.dumps([c, r, o])
                st["rating"][k] = st["rating"].get(k, 0.0) + credit
            objs = {o for c, r, o in d["rels"] if r == "causes"}   # what the move was known to cause: counted by the move's rank
            if rank is not None and rank <= 3:
                for o in objs:
                    st.setdefault("obj", {}).setdefault(o, [0, 0])[0] += 1
            elif rank is None:
                for o in objs:
                    st.setdefault("obj", {}).setdefault(o, [0, 0])[1] += 1
        if SITUATED and os.environ.get("SF_WRITE", "1") == "1":   # (SF_WRITE=0: nothing of Stockfish's written into the mind — no verdict
            situated(g, st, eng, tops_)                               #  relations, no meta splits made from its cases: a clean baseline)
    finally:
        eng.quit()
    # the targets: what separates bad moves from good ones — came with a move outside the top 5 and never with a top-3 move, over every
    # game so far (as explained_needs reads a contrast; first every object whose summed rating was below 0, and those were relative
    # forms nearly every move predicts — struct+2_none, plan_square[mine]_stoppable — so the anti-want pushed every move down alike)
    obj = st.get("obj", {})
    effects = sorted(o for o, (good, bad) in obj.items() if bad > 0 and good == 0)
    if REWEIGHT:
        reweigh(st, decided_top)
    st["targets"] = [SF_BAD] if MOVE_VERDICT == "only" else (effects + [SF_BAD] if MOVE_VERDICT == "also" else effects)
    summary = dict(decisions=len(st["decisions"]), top3=top3, outside_top5=miss, relations_rated=len(st["rating"]),
                   objects=len(obj), anti_targets=len(st["targets"]))
    st["rounds"].append(summary)
    st["decisions"] = []
    return summary


def situated(g, st, eng, tops_):
    """The verdict read in its situation (SITUATED). Each rated position's moves on offer: a case each — good in Stockfish's top 5,
    bad outside it (the move played weighed by its loss, the rest 1) — with the facts the mind decided in, kept over every game so
    far. Per push, its cases are read through the meta layer's splits (Meta.reading_in); a reading whose cases went both ways is split
    on the fact that separates them (Meta.boundary: each side at least 75% one way, two cases or more each) by Meta.differentiate, the
    split the mind makes of a conflated push (Meta.outcome's test); a reading not conflated whose cases went mostly bad is told it
    causes sf_outside_top5, by its summed loss less one a good case; a reading still mixed is told nothing (none outside it: what it was told before is taken back)."""
    import chess
    import chess.engine
    mind = g.a.mind
    meta, und = mind.meta, mind.understanding
    x_ = float(os.environ.get("SF_VERDICT_X", "1"))
    cases = st.setdefault("cases", {})   # push -> [(t, facts, +1/-1, loss)]
    for o_ in st.get("offers", []):
        b = chess.Board(o_["fen"])
        top = tops_.get(o_["fen"])
        if top is None:
            if b.is_game_over():
                continue
            top = [i["pv"][0].uci() for i in eng.analyse(b, chess.engine.Limit(depth=st["depth"]), multipv=5) if i.get("pv")]
        ctx = frozenset(o_["facts"])
        lost = {}   # each move's loss against the best, in pawns (1 to 5), as the move played is weighed (one all-moves look, ALL_DEPTH;
        if not b.is_game_over():   # first only the move played had its loss, every other move on offer told 1: 15...Bxe2+ as weakly as
            infos = eng.analyse(b, chess.engine.Limit(depth=ALL_DEPTH), multipv=500)   # a near miss)
            cps = {i["pv"][0].uci(): i["score"].pov(b.turn).score(mate_score=10000) for i in infos if i.get("pv")}
            if cps:
                fifth_ = sorted(cps.values(), reverse=True)[min(4, len(cps) - 1)]   # (how far outside the top 5: its loss against the 5th
                lost = {u: min(5.0, max(0.0, (fifth_ - v) / 100.0)) for u, v in cps.items()}   # best, 0 to 5 pawns — first against the
                #   best, at least 1: a near miss told as a blunder, and a sound move on offer in 20 positions, top 5 in a few, carried
                #   the largest verdicts — 10...h5 82, b6 85, where they were top 5 — while a queen's one-off excursions were told 1)
        for uci, pids in o_["offer"].items():
            good = uci in top
            w = lost.get(uci, (st.get("loss", {}).get(o_["fen"]) or 1.0) if uci == o_["uci"] else 1.0)   # (the move played as the rest)
            for pid in ([pids] if isinstance(pids, str) else pids):
                cases.setdefault(pid, []).append((o_["t"], ctx, 1 if good else -1, 0.0 if good else w))
    st["offers"] = []
    told = st.setdefault("told", {})   # reading -> what it has been told so far
    want = {}
    splits_made = 0
    for pid, hs in cases.items():
        for _ in range(8):   # (a half still mixed is split again, as the meta layer does, which nests without a limit: mine, 8)
            by = {}
            for h in hs:
                by.setdefault(meta.reading_in(pid, h[1]), []).append(h)
            again = False
            for x, hx in by.items():
                g_, b_ = sum(h[2] > 0 for h in hx), sum(h[2] < 0 for h in hx)
                if conflated_(g_, b_) and x not in meta.splits:
                    tag = boundary_(hx) if WANT_SPLIT else meta.boundary([(h[0], h[1], h[2]) for h in hx])
                    if tag is not None and split_(mind, st, x, tag):
                        splits_made += 1
                        again = True
            if not again:
                break
        for x, hx in by.items():
            g_, b_ = sum(h[2] > 0 for h in hx), sum(h[2] < 0 for h in hx)
            if b_ and not conflated_(g_, b_):   # (a reading not conflated: what it costs, as the meta layer predicts a reading by its cases;
                #   first only a reading all of whose cases went bad: g4e2, good once in 4, and f7f5, once in 5, were told nothing)
                want[x] = x_ * sum(h[3] for h in hx) / len(hx)   # (its mean loss beyond the top 5, a top-5 case 0 — what the move read here
                #   costs. First the sum, each case told: a move on offer in 40 positions, each a fraction of a pawn outside the top 5, was
                #   told 35 — 10...h5, pushed down 17 where it is top 5, against bids of 2 to 8 — and only moves rarely on offer were left)
    for x in set(told) | set(want):
        d = want.get(x, 0.0) - told.get(x, 0.0)
        if abs(d) > 1e-9:
            und.add(x, "causes", SF_BAD, "told", d)
            told[x] = want.get(x, 0.0)
    st.setdefault("situated", []).append(dict(pushes=len(cases), told=sum(1 for v in told.values() if v > 0), splits=splits_made))


def conflated_(g, b):
    """Meta.outcome's test: both ways twice or more, the lesser at least a quarter; with WANT_SPLIT, Meta.want_opposed's for a
    change the mind holds a want about (here the anti-want's own target): twice or more each way."""
    if WANT_SPLIT:
        return g >= 2 and b >= 2
    return g >= 2 and b >= 2 and min(g, b) / (g + b) >= 0.25


def boundary_(hx):
    """Meta.mode_boundary's test for the change sf_outside_top5: the fact that best separates its presence from its absence (two cases
    or more each side; one side 75% one way, the sides 0.5 apart), the purer first, then the first in order. None if none."""
    best = None
    for c in sorted(set().union(*(h[1] for h in hx))):
        yes = [h[2] < 0 for h in hx if c in h[1]]
        no = [h[2] < 0 for h in hx if c not in h[1]]
        if len(yes) < 2 or len(no) < 2:
            continue
        py, pn = sum(yes) / len(yes), sum(no) / len(no)
        if max(max(py, 1 - py), max(pn, 1 - pn)) >= 0.75 and abs(py - pn) >= 0.5:
            purity = max(py, 1 - py) + max(pn, 1 - pn)
            if best is None or purity > best[0]:
                best = (purity, c)
    return best[1] if best else None


def split_(mind, st, x, tag):
    """Meta.differentiate on x by tag; x's molecule put back for it when it is no longer in the pool (taken out again after)."""
    meta = mind.meta
    put = x not in mind.pool and not (x in mind.boxes)
    if put:
        par = x.rsplit("|", 1)[0] if "|" in x else None
        m = None
        if par and par in meta.splits:
            m = next((h for h in meta.splits[par]["mols"] if h.id == x), None)
        m = m or st.get("mols", {}).get(x)
        if m is None:
            return False
        mind.pool[x] = m
    before = set(mind.pool)
    ok = meta.differentiate(x, tag=tag)
    if put:
        for k in set(mind.pool) - before:
            mind.pool.pop(k, None)
        mind.pool.pop(x, None)
    return ok


PRACTICE_TRIES = 3   # (how many times a bad position is practised after the games: my number)


def practice_bad(g, prefixes, think):
    """After the games, each position where the mind's move fell outside Stockfish's top 5 practised (the Leela climb's per-position climb
    through the mind's own tournament, Stockfish judging only after the move): the world set to it (practice.setup), the mind decides as
    in play, and a move outside the top 5 is a new case for its push in that situation (its loss beyond the 5th best), the verdicts read
    again (situated); tried again, up to PRACTICE_TRIES. -> [(prefix length, [moves tried], whether the last was top 5)]"""
    import chess
    import chess.engine
    import practice as practice_
    st = g.a.__dict__["sov_prune"]
    sys.path.insert(0, os.path.join(HERE, "..", "cognitivechess_v2"))
    from mate_oracle import ENGINE
    eng = chess.engine.SimpleEngine.popen_uci(ENGINE)
    eng.configure({"Threads": 1})
    out = []
    try:
        for prefix in prefixes:
            tried, ok = [], False
            for _ in range(PRACTICE_TRIES):
                g.w.reset()
                b = practice_.setup(g.w, prefix)
                g.played, g.last, g.slices = [], None, 0
                n0 = len(st.get("offers", []))
                mv = think(chess.Board(g.w.board.to_fen()))
                if mv is None:
                    break
                tried.append(mv.uci())
                fen = b.fen()
                top = [i["pv"][0].uci() for i in eng.analyse(chess.Board(fen), chess.engine.Limit(depth=st["depth"]), multipv=5) if i.get("pv")]
                new = st.get("offers", [])[n0:]
                st["offers"] = st.get("offers", [])[:n0]
                st["decisions"] = []
                if mv.uci() in top:
                    ok = True
                    break
                for o_ in new[:1]:   # (the practised move's own case only: the rest of the offer was rated with the game)
                    o_["offer"] = {mv.uci(): o_["offer"].get(mv.uci(), [])}
                    st["offers"].append(o_)
                situated(g, st, eng, {o_["fen"]: top for o_ in new[:1]})
            out.append((len(prefix), tried, ok))
    finally:
        eng.quit()
    return out


def kind_of(e):
    """An effect's kind, the mind's own key for its lived trust (sov_agent._effect_key): family and doing."""
    from sov_agent import _effect_key
    f, d = _effect_key(e)
    return f"{f}|{d}"


def worth_reading(st, k, facts):
    """The reading of a kind in a situation: through its record's splits (as Meta.reading_in, a split's tag present: its yes half)."""
    sp = st.get("worth_splits") or {}
    while k in sp:
        k = sp[k]["yes"] if sp[k]["tag"] in facts else sp[k]["no"]
    return k


def worth_factor(st, e, facts):
    """A kind's worth, read in this situation: its reading's record (right, misled), (right + 1) / (right + misled + 2), the lived trust's
    form, times 2 so a kind with no record weighs as before (my scale)."""
    k = worth_reading(st, kind_of(e), facts)
    hs = (st.get("worth_cases") or {}).get(kind_of(e)) or []
    hx = [h for h in hs if worth_reading(st, kind_of(e), h[1]) == k] if k != kind_of(e) else hs
    if not hx:
        return 1.0
    r = sum(h[2] > 0 for h in hx)
    return 2.0 * (r + 1) / (len(hx) + 2)


def reweigh(st, decided_top):
    """REWEIGHT: at each decision outside Stockfish's top 5, each kind of felt effect (sov_agent._effect_key) — what it added to the move
    played (regains less losses) against its mean over the top-5 moves on offer: more, it misled; less, it pointed right."""
    worth = st.setdefault("worth", {})
    for d, top in decided_top:
        felt = d.get("felt")
        if not felt or d["uci"] in top or d["uci"] not in felt:
            continue
        tops = [u for u in top if u in felt]
        if not tops:
            continue
        def by_kind(pt):
            out = {}
            for e, v in (pt.get("back") or {}).items():
                out[kind_of(e)] = out.get(kind_of(e), 0.0) + v
            for e, v in (pt.get("lost") or {}).items():
                out[kind_of(e)] = out.get(kind_of(e), 0.0) - v
            return out
        mine = by_kind(felt[d["uci"]])
        theirs = [by_kind(felt[u]) for u in tops]
        ctx = frozenset(d.get("facts") or ())
        st.setdefault("facts_by_fen", {})[d["fen"].split(" ")[0]] = sorted(ctx)   # (for checking a replay reads the same situation)
        for k in set(mine) | set().union(*theirs):
            gap = mine.get(k, 0.0) - sum(t.get(k, 0.0) for t in theirs) / len(theirs)
            if abs(gap) > 1e-9:
                worth.setdefault(k, [0, 0])[1 if gap > 0 else 0] += 1
                st.setdefault("worth_cases", {}).setdefault(k, []).append((len(st["worth_cases"].get(k, [])), ctx, -1 if gap > 0 else 1))
    # a kind's record that went both ways is conflated, and split on the fact that separates its cases — the meta layer's own tests
    # (Meta.outcome: both ways twice or more, the lesser a quarter; Meta.boundary: each side 75% one way, two cases or more each), each
    # half split again while still conflated; a decision reads the half its facts select (worth_reading)
    from molecules import Meta
    sp = st.setdefault("worth_splits", {})
    for k, hs in st.get("worth_cases", {}).items():
        for _ in range(8):
            by = {}
            for h in hs:
                by.setdefault(worth_reading(st, k, h[1]), []).append(h)
            again = False
            for x, hx in by.items():
                g_, b_ = sum(h[2] > 0 for h in hx), sum(h[2] < 0 for h in hx)
                if x not in sp and conflated_(g_, b_):
                    tag = Meta.boundary(None, [(h[0], h[1], h[2]) for h in hx])
                    if tag is not None:
                        sp[x] = dict(tag=tag, yes=f"{x}|{tag}", no=f"{x}|not_{tag}")
                        again = True
            if not again:
                break
