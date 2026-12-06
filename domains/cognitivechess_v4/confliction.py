"""Confliction (POC; the user, 2026-12-02: a conflict between two kinds of territory "can be a type of conflation, called 'confliction',
where the territory conflicts and how to resolve it"). TERRITORY_ASSUMPTIONS.md T3 holds the design and each decision's source.

A case: a decision where two kinds' favoured moves differ (each kind's felt contribution to each move on offer, regains less losses of
its effects, from the decision's felt parts; the move it favours most). The mind followed one of them. Its outcome, lived: the
territory register's net since the move once the other side has answered (lost -weight, regained +weight, as territory_outcomes reads
it). The case is filed under the pair's subject `confliction:<A>+<B>` in the meta layer's own mode register (Meta.observe_mode), with the
mode "the kind followed paid" (its lived net reached what the mind felt the other kind's move would bring) or "failed", in the situation's facts: a pair whose record goes both ways is conflated by the meta layer's
own test, its molecule competes in the meta lane, and winning the top it is split on the fact that separates its cases
(Meta.differentiate) or marked unexplained. Told, second: a pair in conflict whose record here is thin (as a kind's assumption is challengeable: neither kind trusted above
open_mindedness's threshold), or unexplained, can have its question put to the tool as the territory assumptions' are (sov:confliction:... cued, the question posed, the ask an experiment): Stockfish's five best moves say which kind's
favoured move is among them (paid) and which is not (failed), a told case at credulity read through the same splits.

Resolution, the priority path: in defense_now, where two kinds disagree in the present situation, each kind's effects are felt at its
trust in that conflict, 2 (paid + 1) / (paid + failed + 2) read in the situation's half (1 with no record): the kind the record says
pays counts more, the one that fails counts less. The compromise path (T3b) is not built here.
  install(g) after territory_assumptions.install; st = g.a.confliction. Pure Python only."""
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PREFIX = "confliction:"


def kind_of(e):
    from sov_agent import _effect_key
    return _effect_key(e)


def kid(k):
    return f"{k[0].replace('_', '-')}.{k[1].replace('_', '-')}"


def kind_of_kid(x):
    f, d = x.rsplit(".", 1)
    return (f.replace("-", "_"), d.replace("-", "_"))


def pair_id(a, b):
    x, y = sorted((kid(a), kid(b)))
    return f"{PREFIX}{x}+{y}"


def kinds_of_pair(c):
    x, y = c[len(PREFIX):].split("+")
    return kind_of_kid(x), kind_of_kid(y)


def install(g, compromise=False):
    from molecules import clause
    import dataclasses
    from sov_agent import inv_id
    import chess
    import chess.engine
    import territory_assumptions as TA
    a, w = g.a, g.w
    mind = a.mind
    und, terr, meta, p = mind.understanding, mind.territory, mind.meta, mind.p
    if meta is None:
        raise RuntimeError("confliction needs the meta layer (Params.meta)")
    if not p.tool_use or getattr(a, "tool", None) is None:
        raise RuntimeError("confliction's told path needs Params.tool_use and the agent's tool")
    w.unclaimable = tuple(getattr(w, "unclaimable", ()) or ()) + (PREFIX,)   # the assumption concepts are no one's to claim: the
    #   world's own declaration (plansworld.unclaimable; tetris's cells), so the register opens no rows on them. First the ask push, a push on
    #   its concept's region, made the concept a region: uniqueness slots opened on it and the register probed the ask as a claim
    #   (exp:probe:<ask push>, yielding by experimentation), 2026-12-02
    st = a.__dict__.get("confliction")
    if st is None:
        st = dict(pending=[], told={}, cases=0, pairs=set(), log=[], asked=[], cued=[], adjusted=0, depth=12)
        a.__dict__["confliction"] = st
    threshold = (p.open_mindedness or 0.0) / (1.0 + (p.open_mindedness or 0.0))
    last = {"rec": None}

    # ---- what the decision's felt parts say ----------------------------------------------------------------------------------
    def contributions():   # push -> {kind: regains less losses of the kind's effects}
        out = {}
        for c, pt in (a.__dict__.get("_defense_parts") or {}).items():
            d = {}
            for e, v in (pt.get("back") or {}).items():
                d[kind_of(e)] = d.get(kind_of(e), 0.0) + v
            for e, v in (pt.get("lost") or {}).items():
                d[kind_of(e)] = d.get(kind_of(e), 0.0) - v
            out[c] = d
        return out

    def tops(contrib):   # kind -> the push it favours most (a positive contribution; ties by id)
        best = {}
        for c in sorted(contrib):
            for k, v in contrib[c].items():
                if v > 1e-9 and (k not in best or v > best[k][1]):
                    best[k] = (c, v)
        return {k: c for k, (c, v) in best.items()}

    def pairs_now(in_play=False):   # the pairs in conflict now: kinds whose favoured moves differ. in_play: only the conflicts over the push
        top = tops(contributions())   # attention is on (the push that won the last tick's top level), the kinds favouring it against the
        ks = sorted(top, key=kid)     # rest: the register's own rule that what is cued is what is in play (an instance at the top). First
        pairs = {pair_id(x, y): (x, y) for i, x in enumerate(ks) for y in ks[i + 1:] if top[x] != top[y]}   # every pair was cued:
        if not in_play:               # 826 cues, 34 asks in three games, the SOV lane flooded and the kinds' own molecules never won it
            return pairs, top
        lv = ((last["rec"] or {}).get("levels") or [{}])[-1]
        leading = [i for i in lv.get("winners", []) if "_push:" in str(i) and not str(i).startswith(("sov:", "exp:", "meta:", "ask_push:", "commit_push:"))]
        lead = {str(i).split("|")[0] for i in leading}
        if not lead:
            return {}, top
        mine = {k for k, c in top.items() if c in lead}
        return {c: (x, y) for c, (x, y) in pairs.items() if (x in mine) != (y in mine)}, top

    # ---- the record, read in a situation ------------------------------------------------------------------------------------
    def counts(pair, k, facts):   # (paid, failed) for kind k in the pair, read in the situation's half: lived cases in the meta
        half = meta.reading_in(pair, facts)   # register's own halves; a told case (its tick marked in told_ticks) at credulity
        paid = failed = 0.0
        told_ticks = st.setdefault("told_ticks", set())
        for t_, _, mode in meta.modes.get(half, []):
            wgt = p.credulity if (pair, t_) in told_ticks else 1.0
            paid += wgt * (f"paid:{kid(k)}" in mode)
            failed += wgt * (f"failed:{kid(k)}" in mode)
        return paid, failed

    def trust(pair, k, facts):
        paid, failed = counts(pair, k, facts)
        return (paid + 1.0) / (paid + failed + 2.0), paid + failed

    def present_pair(pair, A, B):   # the pair's own molecule, so the meta layer has what to split (Meta.differentiate reads the pool or a box)
        mind.present(clause(pair, tags=("confliction", f"about:{kid(A)}", f"about:{kid(B)}")))
        st["pairs"].add(pair)

    # ---- lived cases -----------------------------------------------------------------------------------------------------------
    def settle(rec):   # pending decisions whose reply has come: the register's net since the move, filed as the pair's case
        mv = getattr(w, "moved", None)
        weigh = a.region_weigher()
        keep = []
        for pd in st["pending"]:
            if mv is not None and pd["moved"] is not None:
                if mv < pd["moved"]:   # a new game: nothing of that move to read
                    continue
                if mv < pd["moved"] + 2:   # the mind's own move lands a slice after the push (+1), the reply after it (+2): not answered yet
                    keep.append(pd)        # (first `mv == moved`, and every case settled the slice after the push, on an empty history: neutral)
                    continue
            net = 0.0
            for r, row in terr.rows.items():
                for _, ev in list(row.get("history", ()))[pd["mark"].get(r, 0):]:
                    if ev == "lost":
                        net -= weigh(r)
                    elif ev == "re-tested":
                        net += weigh(r)
            o = (net > 0) - (net < 0)
            st.setdefault("settled", []).append((mind.t, pd["t"], round(net, 2), o))
            predicted_ = pd.get("predicted") or {}
            for K in pd["mine"]:   # the kind(s) that pointed at the move made, against each kind that pointed elsewhere: the followed kind paid if
                for B in pd["others"]:   # the move's lived net reached what the mind felt the other kind's move would bring, failed if it fell
                    pair = pair_id(K, B)  # short of it (the theory's own comparison of alternatives: a lived outcome against the mind's prediction,
                    other_pred = predicted_.get(kid(B))   # as force predictions are confirmed or rejected; the user, 2026-12-03: "do what is
                    # consistent with the theory"). Checked against Stockfish (check_splits_t2d.txt): the lived net against the other move's felt value
                    # agreed 54%, the net's sign alone 64%, the base rate 70%: the felt value (regains and losses of every effect, as predicted) and the
                    # lived net (regions lost and regained after the reply) are not one scale, and the comparison is unsound. Kept: the sign, the lived
                    # cost of following this kind, which is all one lived branch can say; the comparison between the kinds comes told (the tool) or from
                    # the world-level counterfactual (the harness's instrument). The felt values stay in the case log for the record.
                    if o == 0:
                        continue
                    paid = o > 0
                    mode = frozenset({f"{'paid' if paid else 'failed'}:{kid(K)}"})
                    present_pair(pair, K, B)
                    meta.observe_mode(pair, mode, pd["facts"], rec if rec is not None else dict(meta=[], ops=[], questions=[]))
                    st["cases"] += 1
                    st.setdefault("case_facts", {})[(pd["t"], pair)] = pd["facts"]
                    st["log"].append((mind.t, pair, sorted(mode)[0], round(net, 2)))
                    st.setdefault("case_log", []).append(dict(t=mind.t, decided=pd["t"], pair=pair, followed=kid(K), other=kid(B), mode=sorted(mode)[0],
                                                              net=round(net, 2), predicted_other=other_pred, predicted_followed=predicted_.get(kid(K)),
                                                              sign_mode=("paid" if o > 0 else "failed" if o < 0 else "neutral"),
                                                              fen=pd.get("fen"), uci_followed=(pd.get("favoured") or {}).get(kid(K)),
                                                              uci_other=(pd.get("favoured") or {}).get(kid(B)), told=False,
                                                              reading=meta.reading_in(pair, pd["facts"])))
        st["pending"] = keep

    # ---- the told path: an unexplained pair's question to the tool (as the territory assumptions') ----------------------------------
    o_serve = terr.serve

    def serve():
        out = o_serve()
        if out is None:
            return out
        pairs, _ = pairs_now(in_play=True)
        facts = frozenset(a.facts_now())
        asked_pairs = [c for c in pairs if challengeable(c, pairs[c], facts)]
        if asked_pairs:
            pay = max((terr.pull(f"own:{kd}:{r}") + terr.momentum.get((kd, r), 0.0) for kd, r in terr.open_slots()), default=0.0)
            if pay > 0:
                for c in asked_pairs:
                    p_, needs_ = out.get(c, (0.0, ()))
                    out[c] = (max(p_, pay), tuple(sorted(set(needs_) | {"causes"})))
                    und.owners.setdefault(c, c)
        return out
    terr.serve = serve

    def challengeable(c, AB, facts):   # the pair's resolution is an assumption like a kind's: challengeable while its record here is thin
        A, B = AB                      # (neither kind trusted above the threshold in this situation), or while the pair is unexplained
        if c in meta.unexplained:
            return True
        return max(trust(c, A, facts)[0], trust(c, B, facts)[0]) <= threshold

    def refresh():   # a challengeable pair in conflict over the push in play: its SOV molecule cued, the register poses its question
        pairs, _ = pairs_now(in_play=True)
        facts = frozenset(a.facts_now())
        for c in pairs:
            if not challengeable(c, pairs[c], facts):
                continue
            A, B = pairs[c]
            i = f"sov:{c}"
            if i not in mind.pool:
                mind.pool[i] = clause(i, tags=("sov", "confliction", f"about:{c}"), sites=(f"causes?{c}",))
                st["cued"].append((mind.t, c))

    tool = a.tool
    o_can_answer, o_ask = tool.can_answer, tool.ask

    def can_answer(c):
        if isinstance(c, str) and c.startswith(PREFIX):
            pairs, _ = pairs_now(in_play=True)
            return c in pairs
        return o_can_answer(c)

    def ask(c):
        if not (isinstance(c, str) and c.startswith(PREFIX)):
            return o_ask(c)
        pairs, top = pairs_now()
        A, B = kinds_of_pair(c)
        facts = frozenset(a.facts_now())
        b = chess.Board(w.board.to_fen())
        t_eng = time.time()
        infos = TA.engine().analyse(b, chess.engine.Limit(depth=st["depth"]), multipv=5)
        eng_seconds = time.time() - t_eng
        five = [i_["pv"][0].uci() for i_ in infos if i_.get("pv")]
        uci_of = {inv_id(i_): str(i_[0]).split(" ", 1)[1] for i_ in w.invitations() if i_[0] not in ("commit", "ask") and " " in str(i_[0])}
        mode = set()
        for K in (A, B):
            u = uci_of.get(top.get(K))
            if u is not None:
                mode.add(f"{'paid' if u in five else 'failed'}:{kid(K)}")
        ta = a.__dict__.get("territory_assumptions") or {}
        rate = ta.get("slice_seconds") or eng_seconds
        slices = max(1, math.ceil(eng_seconds / max(rate, 1e-6)))
        st["asked"].append(dict(t=mind.t, pair=c, mode=sorted(mode), five=five, slices=slices, engine_seconds=round(eng_seconds, 3)))
        if not mode:
            return [], slices
        st["told"].setdefault(c, []).append((mind.t, sorted(mode)))
        st.setdefault("case_log", []).append(dict(t=mind.t, decided=mind.t, pair=c, followed=None, other=None, mode="|".join(sorted(mode)), net=None,
                                                  fen=b.fen(), uci_followed=uci_of.get(top.get(A)), uci_other=uci_of.get(top.get(B)), told=True,
                                                  five=five, reading=meta.reading_in(c, facts)))
        present_pair(c, A, B)
        st.setdefault("told_ticks", set()).add((c, mind.t))   # (provenance kept beside the register: read at credulity in counts)
        meta.observe_mode(c, frozenset(mode), facts, last["rec"] if last["rec"] is not None else dict(meta=[], ops=[], questions=[]))
        st["cases"] += 1
        return [(c, "causes", f"potential:{m}") for m in sorted(mode)], slices
    tool.can_answer, tool.ask = can_answer, ask

    def told_case(pair, decided_t, mode_token):
        """A verdict about a decision's conflict reached outside the mind's own branch and told to it: the harness's world-level counterfactual
        (the other kind's move lived by a copy of the mind: README_v2's recursive world-building, a sub-mind's trial in a world the parent set up;
        its report reaches the parent as told, at credulity, as the tool's answers do). Filed in the decision's situation as a told case."""
        facts = st.get("case_facts", {}).get((decided_t, pair))
        if facts is None:
            return False
        A, B = kinds_of_pair(pair)
        present_pair(pair, A, B)
        st.setdefault("told_ticks", set()).add((pair, mind.t))
        meta.observe_mode(pair, frozenset({mode_token}), facts, last["rec"] if last["rec"] is not None else dict(meta=[], ops=[], questions=[]))
        st["cases"] += 1
        st.setdefault("told_counterfactual", []).append((mind.t, pair, mode_token))
        return True
    st["told_case"] = told_case

    # ---- the priority path: each kind felt at its trust in its conflicts now ----------------------------------------------------------
    o_defense_now = a.defense_now

    def defense_now(invs):
        out = o_defense_now(invs)
        parts_ = a.__dict__.get("_defense_parts")
        if not parts_ or not st["pairs"]:
            return out
        pairs, _ = pairs_now()
        facts = frozenset(a.facts_now())
        factor = {}
        for c, (A, B) in pairs.items():
            if c not in st["pairs"]:
                continue
            for K in (A, B):
                tr, n = trust(c, K, facts)
                if n > 0:
                    factor.setdefault(K, []).append(2.0 * tr)
        if not factor:
            return out
        factor = {k: sum(v) / len(v) for k, v in factor.items()}
        defense = mind.anti_defense or {}   # (None when the mind's game has ended: nothing felt to adjust)
        for c, pt in parts_.items():
            adj = 0.0
            for side, sign in (("lost", 1.0), ("back", -1.0)):
                for e, v in list((pt.get(side) or {}).items()):
                    f = factor.get(kind_of(e))
                    if f is not None and f != 1.0:
                        adj += sign * (1.0 - f) * v
                        pt[side][e] = v * f
            if adj and c in defense:
                defense[c] += adj
                pt["conflicted"] = adj
                st["adjusted"] += 1
        return out
    a.defense_now = defense_now

    # ---- T3b, compromise (the user, 2026-12-02: compromise as a path when conflict is present; "great, sounds good" to the reading): no new
    # operator. Constrain over the two claims' feasible moves, through the register's own "don't lose" structure, the anti-want: for a pair in
    # conflict over the push in play whose record gives no priority here (both kinds trusted alike, or the pair conflated and unsplit), an
    # anti-want anti:compromise:<pair> targets the losses each kind's favoured move would inflict on the other kind's regions (the felt
    # parts' "lost" effects of the other kind), so Mind.support pushes down every move that collapses either claim and a move that keeps both
    # above their minimum can win on what remains. Held while the condition holds, dropped otherwise (sov_prune's own anti-wants' form:
    # presented each tick, targets in mind.anti_targets_by with Params.anti_own_targets). The load-bearing minimum is the register's state
    # ladder: a "lost" effect is the collapse; a contested one is partial satisfaction and is not targeted.
    ANTI = "anti:compromise:"

    def compromise_wants():   # pair -> the loss effects the two favoured moves would inflict on each other's kind
        if not compromise:
            return {}
        pairs, top = pairs_now(in_play=True)
        parts = a.__dict__.get("_defense_parts") or {}
        facts = frozenset(a.facts_now())
        out = {}
        for c, (A, B) in pairs.items():
            trA, nA = trust(c, A, facts)
            trB, nB = trust(c, B, facts)
            no_priority = (nA + nB == 0) or abs(trA - trB) < 0.1 or (c in meta.unexplained and c not in meta.splits)
            if not no_priority:
                continue
            mA, mB = top.get(A), top.get(B)
            invs = {inv_id(i_): i_ for i_ in w.invitations()}
            rel_of = getattr(w, "lived_rel", None)
            targets = set()
            for m_, other_kind in ((mA, B), (mB, A)):   # what each kind's move loses of the other kind, in the relative form the pushes'
                inv_ = invs.get(m_)                       # relations and the mind's own anti-wants use (potential:<rel>; Params.predicted_losses):
                for e, v in ((parts.get(m_) or {}).get("lost") or {}).items():   # an absolute effect id names a push's loss only once lived
                    if kind_of(e) == other_kind and v > 0:
                        r_ = rel_of(e, inv_) if (rel_of is not None and inv_ is not None) else None
                        targets.add(f"potential:{r_}" if r_ else e)
            if targets:
                out[f"{ANTI}{c[len(PREFIX):]}"] = targets
        return out

    comp_targets = {}   # anti-want id -> its targets while held

    def threatened(targets):   # the design's own drop rule for an anti-want: held while a push on offer is known to cause one of its targets
        for c_ in set(a.known) if hasattr(a, "known") else set():
            if "_push:" in str(c_):
                row_ = und.rel.get(c_) or {}
                if any(("causes", t_) in row_ for t_ in targets):
                    return True
        return False

    def hold_compromises():
        wants = compromise_wants()   # formed where a pair in play has no priority; once formed, held as an anti-want is: until no push on offer
        in_conflict, _ = pairs_now()  # threatens its targets, or the pair is no longer in conflict at all (first dropped as soon as the pair's
        for aid, targets in list(comp_targets.items()):   # record moved or the lead push changed within the turn: 5 formed, none held when a
            if aid in wants:                              # move was made; then held for good, a relative target being threatened by some push
                comp_targets[aid] = set(targets) | set(wants[aid])   # in nearly every position)
            elif not threatened(targets) or f"{PREFIX}{aid[len(ANTI):]}" not in in_conflict:
                del comp_targets[aid]
        for aid, targets in wants.items():
            if aid not in comp_targets:
                comp_targets[aid] = set(targets)
                st.setdefault("compromises", []).append((mind.t, aid, sorted(targets)))
        for k_ in [k_ for k_ in mind.pool if k_.startswith(ANTI) and k_ not in comp_targets]:
            del mind.pool[k_]
        for aid in comp_targets:
            m = mind.pool.get(aid)
            if m is None:
                mind.pool[aid] = clause(aid, tags=("anti", f"region:{aid[len(ANTI):]}"))
            elif m.act < 1.0:
                mind.pool[aid] = dataclasses.replace(m, act=1.0)
        set_targets()
        st["compromise_held"] = len(comp_targets)

    def set_targets():   # the targets beside the mind's own (Params.anti_own_targets): re-set after anti_update rebuilds the map each tick
        by_ = dict(mind.__dict__.get("anti_targets_by") or {})
        for k_ in [k_ for k_ in by_ if k_.startswith(ANTI) and k_ not in comp_targets]:
            del by_[k_]
        for aid, targets in comp_targets.items():
            by_[aid] = (set(targets), ("causes",))
        mind.anti_targets_by = by_

    if compromise:
        o_anti_update = a.anti_update

        def anti_update(*args, **kw):   # (sov_prune's form: the mind's anti_update rebuilds anti_targets_by, so the compromises' targets go back in)
            out = o_anti_update(*args, **kw)
            set_targets()
            return out
        a.anti_update = anti_update

    # ---- each tick ------------------------------------------------------------------------------------------------------------------
    o_tick = a.tick

    def tick(force=None):
        refresh()
        if compromise:
            hold_compromises()
        fen0 = w.board.to_fen()
        offer0 = {}   # uci -> the pushes on offer for it, before the tick (sov_prune's reading of the move made, whatever made it)
        for i_ in w.invitations():
            if i_[0] not in ("commit", "ask") and " " in str(i_[0]):
                offer0.setdefault(str(i_[0]).split(" ", 1)[1], []).append(inv_id(i_))
        choice, rec = o_tick(force)
        last["rec"] = rec
        settle(rec)
        made = None
        b0_, b1_ = chess.Board(fen0), chess.Board(w.board.to_fen())
        if b0_.board_fen() != b1_.board_fen() and b0_.turn == getattr(w, "me", b0_.turn):   # the mind moved this tick (a push chosen, a
            uci = next((m.uci() for m in b0_.legal_moves if (lambda c_: (c_.push(m), c_.board_fen() == b1_.board_fen())[1])(b0_.copy())), None)
            cands = offer0.get(uci, [])   # commitment's or a plan's step alike; first only a push the tournament chose, and most moves came
            if isinstance(choice, tuple) and choice and choice[0] not in ("commit", "ask") and inv_id(choice) in cands:   # through commitments)
                made = inv_id(choice)
            elif cands:
                made = cands[0]
        if made is not None:
            top = tops(contributions())
            mine = sorted((k for k, c in top.items() if c == made), key=kid)
            others = sorted((k for k, c in top.items() if c != made), key=kid)
            if mine and others:
                uci_of = {c_: u_ for u_, cs_ in offer0.items() for c_ in cs_}   # (the check against ground truth needs each kind's favoured move)
                felt_ = mind.__dict__.get("anti_defense") or {}   # what the mind felt each favoured move would bring, as it decided (its prediction,
                parts_ = a.__dict__.get("_defense_parts") or {}   # in region weights: the felt value, else the parts' regains less losses)
                def predicted(c_):
                    if c_ in felt_:
                        return felt_[c_]
                    pt_ = parts_.get(c_) or {}
                    return sum((pt_.get("back") or {}).values()) - sum((pt_.get("lost") or {}).values())
                st["pending"].append(dict(t=mind.t, moved=getattr(w, "moved", None), facts=frozenset(a.facts_now()), made=made, mine=mine,
                                          others=others, mark={r: len(row.get("history", ())) for r, row in terr.rows.items()},
                                          fen=fen0, favoured={kid(k_): uci_of.get(c_) for k_, c_ in top.items()},
                                          predicted={kid(k_): round(predicted(c_), 3) for k_, c_ in top.items()}))
        return choice, rec
    a.tick = tick
    return st


def summary(st, meta):
    import collections
    pairs = sorted(st["pairs"])
    settled = st.get("settled", [])
    return dict(cases=st["cases"], pairs=len(pairs), pending=len(st["pending"]), adjusted=st["adjusted"], cued=len(st["cued"]), asks=len(st["asked"]),
                compromises=len(st.get("compromises", [])), compromise_pairs=len({x[1] for x in st.get("compromises", [])}),
                told=sum(len(v) for v in st["told"].values()), settled=len(settled), settled_neutral=sum(1 for x in settled if x[3] == 0),
                conflated=[c for c in pairs if f"meta:conflated:{c}" in meta.watch or any(k.startswith(c) for k in meta.splits)],
                split=[c for c in pairs if c in meta.splits], unexplained=[c for c in pairs if c in meta.unexplained],
                modes={c: dict(collections.Counter(sorted(m)[0] for _, _, m in meta.modes.get(c, []))) for c in pairs if c in meta.modes})
