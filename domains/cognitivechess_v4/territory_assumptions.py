"""Territory assumptions (POC; the user, 2026-12-02: the mind can ask Stockfish whether what it counts as territory is appropriate, or
whether what counts should change for a situation; the assumptions go through the same tournament as everything else; the tool tells
whether an assumption is valid; the mind decides when to invoke it by challenging the assumption through experience).

What the mind counts as territory in a decision is each move's felt effects by kind (sov_agent._effect_key: family and doing). That a
kind counts, at the weight it is felt, is an assumption. Its experience is its lived record (SovAgent.trusted_effects' effect_record:
held, broken) and the tool's told cases at credulity, read in the present situation through the record's own splits. While its trust is
at most open_mindedness / (1 + open_mindedness) (assume.challenge_safety's threshold) and the kind is at stake in the moves on offer, the
assumption is an SOV molecule `sov:territory:<kind>` in the SOV lane, paid by the open ownership slots of the regions its effects are
about; the register poses its question at the top; the question suggests the experiment "ask" (Params.ask_experiments), which
competes in the experiments' lane and yields to the board's stakes by the mind's experimentation; made, Stockfish's five best moves against the
moves on offer say whether the kind pointed right or misled here (sov_prune.reweigh's test, in play); the answer is told, a case for
the kind in this situation, and defense_now feels the kind's effects at the told factor beside the lived trust. The design and each
decision's source: TERRITORY_ASSUMPTIONS.md. Pure Python only (as setting_mols and sov_prune).
  install(g, depth=12) after the mind is built and its switches set; st = g.a.territory_assumptions."""
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.join(os.path.dirname(HERE), "cognitivechess_v2")
PREFIX = "territory:"
MISLED, RIGHT = "potential:sf_misled", "potential:sf_right"
RECORD = os.environ.get("TA_RECORD", "effects")   # the lived record the challenge reads: "effects" (effect_record: did the kind's predicted
#   effects come; as built) or "validity" (agent.kind_validity: did counting the kind pay, the register's net after the reply when the kind's
#   favoured move was made; territorialchess/validity.py, 2026-12-02: the effects record measured another thing than the kind's validity)
_ENGINE = None   # the module's Stockfish (never on the agent: a saved mind carries no process)


def engine():
    global _ENGINE
    if _ENGINE is None:
        import chess.engine
        if V2 not in sys.path:
            sys.path.insert(0, V2)
        from mate_oracle import ENGINE
        _ENGINE = chess.engine.SimpleEngine.popen_uci(ENGINE)
        _ENGINE.configure({"Threads": 1, "Hash": 64})   # (one thread: the same five every run)
    return _ENGINE


def kind_of(e):
    """an effect's kind, the mind's own key for its lived trust: (family, doing)"""
    from sov_agent import _effect_key
    return _effect_key(e)


def kkey(k):
    return f"{k[0]}|{k[1]}"


def concept_of_kind(k):
    """the assumption's concept id: no "_" (its region is itself: owner_of's stem), no "_push:", no "|" (not a half)"""
    return f"{PREFIX}{k[0].replace('_', '-')}.{k[1].replace('_', '-')}"


def kind_of_concept(c):
    f, d = c[len(PREFIX):].rsplit(".", 1)
    return (f.replace("-", "_"), d.replace("-", "_"))


def conflated_(g, b):
    """Meta.outcome's test (sov_prune.conflated_): both ways twice or more, the lesser at least a quarter."""
    return g >= 2 and b >= 2 and min(g, b) / (g + b) >= 0.25


def install(g, depth=12):
    from molecules import clause
    from sov_agent import inv_id
    import chess
    import chess.engine
    if V2 not in sys.path:
        sys.path.insert(0, V2)
    import tool as tool_mod
    a, w = g.a, g.w
    mind = a.mind
    und, terr, p = mind.understanding, mind.territory, mind.p
    if not p.tool_use or getattr(a, "tool", None) is None:
        raise RuntimeError("territory assumptions need Params.tool_use and the agent's tool (the ask path)")
    if p.open_mindedness is None:
        raise RuntimeError("territory assumptions need the temperament Params.open_mindedness (when an assumption is challenged)")
    if not a.__dict__.get("trusted_effects"):
        a.trusted_effects = True   # the lived record the challenge reads (match_server --trusted)
    p.ask_experiments = True   # the ask is an experiment in the experiments' lane, not a push (Params.ask_experiments; the user, 2026-12-02:
    #   it resolves SOV conflict rather than directing action, "yes, I say so"): first it was a push, bid bare against the moves (offered 20
    #   ticks, never made), then bound to its question (Params.ask_binds_questions, left off here), still never made
    if p.conflict_mitigation is None:
        p.conflict_mitigation = 10.0   # the trait's value for the POC (the user, 2026-12-02, multiple choice: 10; measured one ask in 11 chances)
    w.unclaimable = tuple(getattr(w, "unclaimable", ()) or ()) + (PREFIX,)   # the assumption concepts are no one's to claim: the
    #   world's own declaration (plansworld.unclaimable; tetris's cells), so the register opens no rows on them. First the ask push, a push on
    #   its concept's region, made the concept a region: uniqueness slots opened on it and the register probed the ask as a claim
    #   (exp:probe:<ask push>, yielding by experimentation), 2026-12-02
    st = a.__dict__.get("territory_assumptions")
    if st is None:
        st = dict(cases={}, splits={}, asked=[], cued=[], won=[], log=[], depth=depth)
        a.__dict__["territory_assumptions"] = st
    threshold = p.open_mindedness / (1.0 + p.open_mindedness)

    # ---- the record, read in a situation ------------------------------------------------------------------------------------
    def reading(k, facts):   # (sov_prune.worth_reading: through the record's splits, a split's tag present -> its yes half)
        x, sp = kkey(k), st["splits"]
        while x in sp:
            x = sp[x]["yes"] if sp[x]["tag"] in facts else sp[x]["no"]
        return x

    def told_counts(k, facts):   # the told cases read in this situation: (valid weight, invalid weight)
        hs = st["cases"].get(kkey(k)) or []
        if not hs:
            return 0.0, 0.0
        x = reading(k, facts)
        hx = [h for h in hs if reading(k, h[1]) == x]
        return sum(h[3] for h in hx if h[2] > 0), sum(h[3] for h in hx if h[2] < 0)

    def trust(k, facts):   # (assume.challenge_safety's form; the lived receipts at 1, the told ones at credulity)
        h, b = (a.__dict__.get("kind_validity" if RECORD == "validity" else "effect_record") or {}).get(k, (0, 0))
        v, i = told_counts(k, facts)
        return (h + v + 1.0) / (h + b + v + i + 2.0)

    def factor(k, facts):   # (sov_prune.worth_factor's form, told cases only: x2 so a kind with no told case weighs as before)
        v, i = told_counts(k, facts)
        if v + i <= 0:
            return 1.0
        return 2.0 * (v + 1.0) / (v + i + 2.0)

    def resplit():   # (sov_prune.reweigh's loop: a record that went both ways is split on the fact that separates its cases)
        from molecules import Meta
        sp = st["splits"]
        for kk, hs in st["cases"].items():
            for _ in range(8):
                by = {}
                for h in hs:
                    x = kk
                    while x in sp:
                        x = sp[x]["yes"] if sp[x]["tag"] in h[1] else sp[x]["no"]
                    by.setdefault(x, []).append(h)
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

    # ---- what is at stake now ------------------------------------------------------------------------------------------------
    def kinds_at_stake():   # kind -> the regions its felt effects are about, over the moves on offer (last decision's felt parts)
        out = {}
        for c, pt in (a.__dict__.get("_defense_parts") or {}).items():
            for side in ("lost", "back"):
                for e in (pt.get(side) or {}):
                    out.setdefault(kind_of(e), set()).add(a.owner_of(e))
        return out

    def challengeable(facts):
        return {k: regions for k, regions in kinds_at_stake().items() if trust(k, facts) <= threshold}

    # ---- paid for by the regions at stake (D4), as setting_mols pays its settings --------------------------------------------
    o_serve = terr.serve

    def serve():
        out = o_serve()
        if out is None:
            return out
        facts = frozenset(a.facts_now())
        slots = list(terr.open_slots())
        pay_all = None
        for k, regions in challengeable(facts).items():
            pays = [terr.pull(f"own:{kd}:{r}") + terr.momentum.get((kd, r), 0.0) for kd, r in slots if r in regions]
            pay = max(pays, default=0.0)
            if pay <= 0:   # (none of the kind's regions has an open slot: the most any slot pays, setting_mols' form)
                if pay_all is None:
                    pay_all = max((terr.pull(f"own:{kd}:{r}") + terr.momentum.get((kd, r), 0.0) for kd, r in slots), default=0.0)
                pay = pay_all
            if pay > 0:
                c = concept_of_kind(k)
                p_, needs_ = out.get(c, (0.0, ()))
                out[c] = (max(p_, pay), tuple(sorted(set(needs_) | {"causes"})))
                und.owners.setdefault(c, c)
        return out
    terr.serve = serve

    # ---- the molecule, cued while challengeable (D2); the register keeps or drops it by what pays ------------------------------
    def refresh():
        facts = frozenset(a.facts_now())
        for k in challengeable(facts):
            c = concept_of_kind(k)
            i = f"sov:{c}"
            if i in mind.pool:
                continue
            opens = list(und.open_slots(c) or []) or ["causes"]
            mind.pool[i] = clause(i, tags=("sov", "territory", f"about:{c}"), sites=tuple(f"{r}?{c}" for r in opens))
            st["cued"].append((mind.t, kkey(k), round(trust(k, facts), 3)))

    # ---- the tool (D5, D6) -----------------------------------------------------------------------------------------------------
    tool = a.tool
    o_can_answer, o_ask = tool.can_answer, tool.ask

    def can_answer(c):
        if isinstance(c, str) and c.startswith(PREFIX):
            return kind_of_concept(c) in kinds_at_stake()
        return o_can_answer(c)

    def ask(c):
        if not (isinstance(c, str) and c.startswith(PREFIX)):
            return o_ask(c)
        k = kind_of_concept(c)
        facts = frozenset(a.facts_now())
        b = chess.Board(w.board.to_fen())
        t_eng = time.time()
        infos = engine().analyse(b, chess.engine.Limit(depth=st["depth"]), multipv=5)
        eng_seconds = time.time() - t_eng
        top = [i_["pv"][0].uci() for i_ in infos if i_.get("pv")]
        nodes = max((i_.get("nodes", 0) for i_ in infos), default=0)
        uci_of = {inv_id(i_): str(i_[0]).split(" ", 1)[1] for i_ in w.invitations()
                  if i_[0] not in ("commit", "ask") and " " in str(i_[0])}
        contrib = {}   # move -> the kind's felt contribution to it (regains less losses of effects of this kind)
        for c_, pt in (a.__dict__.get("_defense_parts") or {}).items():
            u = uci_of.get(c_)
            if u is None or u in contrib:
                continue
            contrib[u] = (sum(v for e, v in (pt.get("back") or {}).items() if kind_of(e) == k)
                          - sum(v for e, v in (pt.get("lost") or {}).items() if kind_of(e) == k))
        tops = [contrib[u] for u in top if u in contrib]
        rest = [v for u, v in contrib.items() if u not in top]
        gap = (sum(rest) / len(rest) - sum(tops) / len(tops)) if tops and rest else 0.0
        sign = -1 if gap > 1e-9 else (1 if gap < -1e-9 else 0)   # misled: it favours the moves outside the five; right: the five
        # the ask costs the time the engine took, at the mind's own slice rate (the user, 2026-12-02, multiple choice: "engine time at the
        # mind's slice rate", the literal reading of "it just costs time"); the rate is the mean wall-clock of the last ticks without an
        # ask (tick wrapper below). First Stockfish's nodes over the Tool's SLICE_POSITIONS: about 100 slices an ask at depth 12
        rate = st.get("slice_seconds") or eng_seconds   # (no ticks timed yet: one slice)
        slices = max(1, math.ceil(eng_seconds / max(rate, 1e-6)))
        st["asked"].append(dict(t=mind.t, kind=kkey(k), fen=b.fen(), top=top, gap=round(gap, 3), sign=sign, slices=slices,
                                engine_seconds=round(eng_seconds, 3), slice_seconds=round(rate, 4), nodes=nodes,
                                trust_before=round(trust(k, facts), 3)))
        if sign == 0:   # the kind doesn't separate the five from the rest here: the tool can't tell, and tells nothing
            return [], slices
        cases = st["cases"].setdefault(kkey(k), [])
        cases.append((len(cases), frozenset(facts), sign, p.credulity))
        resplit()
        st["asked"][-1]["trust_after"] = round(trust(k, facts), 3)
        return [(c, "causes", MISLED if sign < 0 else RIGHT)], slices
    tool.can_answer, tool.ask = can_answer, ask

    # ---- where the verdict acts (D7): the kind's effects felt at the told factor, beside the lived trust --------------------
    o_defense_now = a.defense_now

    def defense_now(invs):
        out = o_defense_now(invs)
        parts_ = a.__dict__.get("_defense_parts")
        if not parts_ or not st["cases"]:
            return out
        facts = frozenset(a.facts_now())
        defense = mind.anti_defense or {}   # (None when the mind's game has ended: nothing felt to adjust)
        for c, pt in parts_.items():
            adj = 0.0
            for side, sign in (("lost", 1.0), ("back", -1.0)):   # (a loss worth less costs less; a regain, brings less)
                for e, v in list((pt.get(side) or {}).items()):
                    f = factor(kind_of(e), facts)
                    if f != 1.0:
                        adj += sign * (1.0 - f) * v
                        pt[side][e] = v * f
            if adj and c in defense:
                defense[c] += adj
                pt["assumed"] = adj
        return out
    a.defense_now = defense_now

    # ---- each tick ----------------------------------------------------------------------------------------------------------
    o_tick = a.tick

    def tick(force=None):
        refresh()
        t0 = time.time()
        asking_before = bool(a.__dict__.get("asking"))
        choice, rec = o_tick(force)
        if not asking_before and not (isinstance(choice, tuple) and choice and choice[0] == "ask"):   # a tick's own time: the slice rate
            recent = st.setdefault("tick_seconds", [])
            recent.append(time.time() - t0)
            del recent[:-20]
            st["slice_seconds"] = sum(recent) / len(recent)
        lv = (rec or {}).get("levels") or [{}]
        won = [i_ for i_ in lv[-1].get("winners", []) if str(i_).startswith(f"sov:{PREFIX}")]
        if won:
            st["won"].append((mind.t, [x[4:] for x in won]))
        if isinstance(choice, tuple) and choice and choice[0] == "ask" and str(choice[2]).startswith(PREFIX):
            st["log"].append((mind.t, "asked", choice[2]))
        return choice, rec
    a.tick = tick
    refresh()
    return st


def summary(st):
    """the POC's own account of a life: cued, won, asked, told"""
    import collections
    return dict(cued=len(st["cued"]), kinds_cued=sorted({k for _, k, _ in st["cued"]}), won=len(st["won"]),
                asks=len(st["asked"]), told=dict(collections.Counter(("misled" if x["sign"] < 0 else "right" if x["sign"] > 0 else "cant_tell")
                                                                      for x in st["asked"])),
                slices=sum(x["slices"] for x in st["asked"]), splits=len(st["splits"]),
                cases={k: [(h[0], h[2]) for h in v] for k, v in st["cases"].items()})
