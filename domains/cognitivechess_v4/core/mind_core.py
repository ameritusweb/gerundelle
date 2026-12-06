"""The Rust core (mind_tick, PORT.md option A) installed on a mind: the hooks that keep the core's state current, and the mind's methods
the rungs built so far replace.
   install(agent, parts)   parts: a subset of PARTS (the rungs' pieces, each checked identical before the next was added)
      "levels"    Mind.levels_of                (R1)
      "novelty"   Mind.novelty                  (R2: the signature index, once per tick, kept by the core)
      "reread"    Meta.reread                   (R2)
      "upkeep"    Understanding.upkeep's retraction sweep (R3); its abstracts' upkeep after it, from its source
      "analogize" analogize_all's structures (R3: components of the edges and their cores), the rest of it from its source
      "edges"     Understanding._edge_refresh (R3: the abstracts' per-concept cache, its Python containers kept)
      "meta"      Meta.observe, Meta.boundary (R3: the meta layer's work each tick; its writers called as Python's)
      "observe"   Understanding.observe (R3; upkeep and analogize between its halves) — the core owns the SOV's records:
                  Understanding.evidence / related / touch go to the core for this mind, and its Python copies are no longer kept
      "body"      Mind.think up to its observers (R2: reread, the tournament, think's own body); then think's own tail, from its
                  source (Meta / Understanding / Phases / Inquiry / Territory.observe: R3 / R4)
The register (R6): und.rel is the core's (Core.adopt_register), Python's und.rel a view of it; Understanding.add and funding are the
core's for this mind. Hooks: without "observe", Understanding.upkeep's start (the SOV's records: observe has written them, and calls
upkeep last).
Only the installed agent's mind goes through the core; any other mind runs the Python."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.environ.get("MIND_TICK_DIR") or os.path.join(HERE, "kernel_build"))   # (MIND_TICK_DIR: another build of the core)
import mind_tick  # noqa: E402

PARTS = ("levels", "novelty", "reread", "body", "upkeep", "observe", "analogize", "meta", "edges", "r4", "owners", "defense", "setup",
         "readers", "situation")

THREAT_PY = """            return any(k in kinds and o in targets and e[0] + e[2] + told * e[1] > 0
                       for c in invs for (k, o), e in und.rel.get(c, {}).items())
"""
THREAT_CORE = """            return _core.threatened(invs, list(kinds), targets, told)   # (R6: the register's reading, in the core)
"""
ROLE_PY = """            for k, rels in list(und.rel.items()) if mind.inquiry else ():   # in the press; first no role was
                if k != x and und.rel[k].get(("causes", tag)):   # ever written for an action, and its slot
"""
ROLE_CORE = """            for k in (_core.concepts_with("causes", tag, x) if mind.inquiry else ()):   # (R6: the register's reading, in the core)
                if k != x:
"""


POST_INIT = "self.tags = frozenset(self.tags) | {self.id}"


def install_molecules(M_):
    """R6 stage 2: molecules.Molecule's fields held in the core's molecule table (mind_tick/src/mols.rs), once a process: the field
    descriptors on the class, and __init__ in the core — the dataclass's own signature and default objects bound here, the fields
    and __post_init__'s tags made by mind_tick.mol_init (which reproduces this __post_init__: checked)."""
    import dataclasses
    import inspect
    if M_.__dict__.get("_core_table") is not None:
        return M_._core_table
    assert tuple(f.name for f in dataclasses.fields(M_)) == ("id", "tags", "sites", "bond", "strength", "parts", "act", "c", "last_level")
    body = [x.strip() for x in inspect.getsource(M_.__post_init__).split("\n")[1:] if x.strip()]
    assert body == [POST_INIT], body
    params = list(inspect.signature(M_.__init__).parameters.values())[1:]
    ns = {"_mol_init": mind_tick.mol_init}
    for p in params:
        if p.default is not inspect.Parameter.empty:
            ns[f"_d_{p.name}"] = p.default   # (the dataclass's own default objects)
    args = ", ".join(p.name if p.default is inspect.Parameter.empty else f"{p.name}=_d_{p.name}" for p in params)
    exec(compile(f"def __init__(self, {args}):\n    _mol_init(self, {', '.join(p.name for p in params)})\n",
                 __file__ + " (Molecule.__init__, the core's)", "exec"), ns)
    assert "__del__" not in M_.__dict__
    ns["_mol_del"] = mind_tick.mol_del
    exec("def __del__(self):\n    _mol_del(self)\n", ns)   # (its record let go at its death: an address names a live molecule)
    table = mind_tick.install_molecules(M_)
    M_.__init__, M_.__del__ = ns["__init__"], ns["__del__"]
    M_._core_table = table
    return table


# v4 (cognitivechess_v4/PLAN.md): the site's mind (site/, 2026-11-21) predates these Params; its code never reads them, so each is off
# for it — the core reads them, so they're set on its Params at their off values before the core does (cfg_site.json against
# cfg_today.json: the fields today's Params has and the site's hasn't, with today's defaults)
SITE_MISSING_PARAMS = {'anti_own_targets': False, 'ask_own_questions': False, 'co_root_wants': False, 'commit_by_territory': False, 'commit_facts_now': False, 'commit_felt': False, 'felt_capture_gains': False, 'felt_robust': False, 'felt_znorm': False, 'held_contested_no_loss': False, 'held_state_no_loss': False, 'imagined_regions': False, 'improvement_contests': False, 'improvement_retested': False, 'kind_counts': False, 'live_lost_slots': False, 'loop_site_not_blocked': False, 'loops_when_free': False, 'mode_same': False, 'new_region_gains': False, 'open_loss_blame': False, 'others_not_caused': False, 'plan_step_outcomes': False, 'plan_step_tries': False, 'relative_wants_met': False, 'shared_situations': False, 'split_keeps_boundary': False, 'territory_acts_now': False, 'territory_outcome': False, 'threat_funding': False, 'watchfulness': None, 'world_gain_regions': False, 'yield_by_felt': False}


def install(agent, parts=PARTS):
    import molecules   # (on the path once the world's modules are)
    install_molecules(molecules.Molecule)   # (R6 stage 2: the molecules' fields the core's)
    mind = agent.mind
    und = mind.understanding
    for k_, v_ in SITE_MISSING_PARAMS.items():   # (v4: the site's Params, the fields it predates at their off values)
        if not hasattr(mind.p, k_):
            setattr(mind.p, k_, v_)
    if mind.p.kind_counts and not und.__dict__.get("_option_records_dropped"):   # (Params.kind_counts: what Understanding.observe
        und.drop_option_records()                                                 #  does on its first call; v4: off for the site's
        und.last = {und.qk(x) for x in und.last}                                  #  mind, its records per option as it keeps them)
    core = mind_tick.Core(mind)
    core.adopt_register(und)   # (und.rel the core's from here: a view)
    mind.pool = mind_tick.OrdDict(mind.pool)   # (R6 stage 2: the molecule holders the core's, read natively by it)
    mind.boxes = mind_tick.OrdDict(mind.boxes)
    if getattr(mind, "phases", None) is not None:
        mind.phases.stored = mind_tick.OrdDict(mind.phases.stored)
    U, M = molecules.Understanding, molecules.Mind
    o_upkeep, o_add, o_funding = U.upkeep, U.add, U.funding
    up_tail = None
    if "upkeep" in parts:   # the abstracts' upkeep, after the sweep: from upkeep's own source
        import inspect
        import textwrap
        src = inspect.getsource(U.upkeep)
        start = "        edges = self.edges()\n"
        assert src.count(start) == 1
        body = textwrap.indent(textwrap.dedent(src[src.index(start):]), "    ")
        ns_ = dict(molecules.__dict__)
        exec(compile("def upkeep_tail(self):\n    mind = self.mind\n" + body, molecules.__file__ + " (upkeep's tail)", "exec"), ns_)
        up_tail = ns_["upkeep_tail"]

    def upkeep(self):
        if self is not und:
            return o_upkeep(self)
        if "observe" not in parts:   # (Understanding.observe wrote the records, then calls upkeep: und.last in Python's order)
            core.observe(list(self.last))
        if up_tail is None:
            return o_upkeep(self)
        if mind.p.retract:
            for c, rel, o in core.retract(mind):   # (withdrawn as upkeep withdraws: the hooks may call the core, so it only decided)
                self.rel[c][(rel, o)][2] = 0.0
                self.changed(c)
                self.log.append((mind.t, f"retract:{rel}", (c, o)))
        return up_tail(self)

    def add(self, c, rel, other, how, w=1.0):
        return core.add(self, c, rel, other, how, w) if self is und else o_add(self, c, rel, other, how, w)

    def funding(self, c, rel):
        return core.funding(self, c, rel) if self is und and isinstance(c, str) else o_funding(self, c, rel)
    U.upkeep, U.add, U.funding = upkeep, add, funding
    if "observe" in parts:
        o_observe, o_ev, o_rel, o_touch = U.observe, U.evidence, U.related, U.touch

        def observe(self, rec, _o=o_observe):   # (bound here: the R4 loop below rebinds the name o_observe to Phases', Inquiry's,
            if self is not und:                  #  Territory's observe, and another mind's understanding called the territory's)
                return _o(self, rec)
            core.observe_a(mind, rec)
            self.upkeep()
            self.analogize(rec)
            core.observe_b(mind, rec)

        def evidence(self, c, k):
            return core.evidence(mind, c, k) if self is und else o_ev(self, c, k)

        def related(self, c, k):
            return core.related(mind, c, k) if self is und else o_rel(self, c, k)

        def touch(self, a, b):
            return core.touch(a, b) if self is und else o_touch(self, a, b)
        U.observe, U.evidence, U.related, U.touch = observe, evidence, related, touch
    if "edges" in parts:
        o_er = U._edge_refresh

        def edge_refresh(self):
            return core.edge_refresh(self) if self is und else o_er(self)
        U._edge_refresh = edge_refresh
        # R6 stage 3: the cache the core's (edges.rs) — edges and funding_index served from it (the full scans and their checks,
        # GERUNDELLE_FULL_EDGES / GERUNDELLE_EDGE_CHECK, are not built)
        assert not molecules._FULL_EDGES and not molecules._EDGE_CHECK, "R6: the full edge scans are not built"
        o_edges, o_fix = U.edges, U.funding_index
        U.edges = lambda self: core.edges(self) if self is und else o_edges(self)
        U.funding_index = lambda self: core.funding_index(self) if self is und else o_fix(self)
    if "meta" in parts:
        Meta_ = type(mind.meta)
        o_mobs, o_bound = Meta_.observe, Meta_.boundary

        def meta_observe(self, rec):
            return core.meta_observe(mind, rec) if self is mind.meta else o_mobs(self, rec)

        def boundary(self, hist):
            return mind_tick.boundary(hist) if self is mind.meta else o_bound(self, hist)   # (holds no core: see meta_observe.rs)
        Meta_.observe, Meta_.boundary = meta_observe, boundary
    if "analogize" in parts:
        import inspect
        import textwrap
        src = textwrap.dedent(inspect.getsource(U.analogize_all))
        old = """        comps = [(n, self.core(e)) for n, e in self.components(self._edges_now) if e]   # (the funding index stands: analogize)
        comps = [(frozenset(x for _, p, q in e for x in (p, q)), e) for _, e in comps]
"""   # (as dedented: the method's body at 4, the else's at 8)
        assert src.count(old) == 1
        src = src.replace(old, "        comps = _core.structures(self.mind, self._edges_now)   # (the core: components and cores)\n")
        ns_a = dict(molecules.__dict__, _core=core)
        exec(compile(src, molecules.__file__ + " (analogize_all, the core's structures)", "exec"), ns_a)
        o_aa = U.analogize_all

        def analogize_all(self, rec):
            return ns_a["analogize_all"](self, rec) if self is und else o_aa(self, rec)
        U.analogize_all = analogize_all
    if "r4" in parts:   # R4: Phases / Inquiry / Territory.observe (think's tail calls them in this order)
        for obj, name in ((mind.phases, "phases_observe"), (mind.inquiry, "inquiry_observe"), (mind.territory, "territory_observe")):
            cls = type(obj)
            o_observe = cls.observe

            def observe_(self, rec, _o=o_observe, _obj=obj, _name=name):
                if self is _obj and _name == "phases_observe" and mind.territory.served is None:   # (v4: the hand-written phases,
                    return _o(self, rec)   # the site's mind's — not built in the core yet: its own Python, the rest the core's)
                return getattr(core, _name)(mind, rec) if self is _obj else _o(self, rec)
            cls.observe = observe_
        T_ = type(mind.territory)   # R6 stage 4: Territory.base for Python's callers (a module function)
        o_base = T_.base
        T_.base = lambda self: mind_tick.territory_base(self) if self is mind.territory else o_base(self)
    if "owners" in parts or "defense" in parts:   # R5: SovAgent.owner_of over the core's prefix index (a class of its own: holds no core)
        import sov_agent
        owners = mind_tick.Owners()
        A = type(agent)
        o_owner = A.owner_of

        def owner_of(self, fact):
            return owners.owner_of(self.world, fact) if self is agent else o_owner(self, fact)
        A.owner_of = owner_of
    if "defense" in parts:   # R5: defense_now's computing block in the core
        import inspect
        import textwrap
        src = inspect.getsource(sov_agent.SovAgent.defense_now)
        start = "            w_ = effects_after(None)\n"
        end = "            self._decision_regains = regains_\n"
        block = "            defense, parts_ = _defense_block(self, invs, _owners)\n"
        if src.count(end) == 0:   # (v4: the site's defense_now, 2026-11-21 — its block computes waiting and each push's defense only;
            end = "                defense[c] = waiting - (lose(e_) - regain(e_))\n"   # the core's also keeps what the site's code
            block += ("            for _k in ('_decision_regions', '_decision_regains', '_defense_parts', '_defense_waiting'):\n"   # never has:
                      "                self.__dict__.pop(_k, None)\n")   # let go, so the agent holds what the site's would)
        assert src.count(start) == 1 and src.count(end) == 1
        i, j = src.index(start), src.index(end) + len(end)
        src = src[:i] + block + src[j:]
        ns_defense = dict(sov_agent.__dict__, _defense_block=mind_tick.defense_block, _owners=owners)
        exec(compile(textwrap.dedent(src), sov_agent.__file__ + " (defense_now, the core's block)", "exec"), ns_defense)
        o_defense = A.defense_now

        def defense_now(self, invs):
            return ns_defense["defense_now"](self, invs) if self is agent else o_defense(self, invs)
        A.defense_now = defense_now
    if "setup" in parts:   # R5: perceive's setup_support pass in the core (the facts read once, not once a move)
        import inspect
        import textwrap
        import sov_agent
        src = inspect.getsource(sov_agent.SovAgent.perceive)
        start = "        if mind.p.setup_support:   # a move not on offer is open on its conditions"
        end = "        if mind.p.meta_binds:   # a push that would change something here"
        assert src.count(start) == 1 and src.count(end) == 1
        i, j = src.index(start), src.index(end)
        src = src[:i] + "        if mind.p.setup_support:\n            _setup_sites(self, invs, _core)\n" + src[j:]
        if "owners" in parts:   # R6 stage 4: the affords_chain key's 135k owner_of calls, one core call a push
            key_py = "key = frozenset(f for f in now_ if self.owner_of(f) in objs)"
            assert src.count(key_py) == 1
            src = src.replace(key_py, "key = _owners.facts_of(self.world, now_, objs)")
        ns_setup = dict(sov_agent.__dict__, _setup_sites=mind_tick.setup_sites, _core=core,
                        _owners=owners if "owners" in parts else None)
        exec(compile(textwrap.dedent(src), sov_agent.__file__ + " (perceive, the core's setup pass)", "exec"), ns_setup)
        A_ = sov_agent.SovAgent
        o_perceive = A_.perceive

        def perceive(self):
            return ns_setup["perceive"](self) if self is agent else o_perceive(self)
        A_.perceive = perceive
    if "readers" in parts:   # R6: the register's hot Python readers, in the core (each spliced into its method's own source)
        import inspect
        import textwrap
        import sov_agent

        def spliced(cls, name, old, new, ns_from):
            src = textwrap.dedent(inspect.getsource(getattr(cls, name)))
            old_, new_ = textwrap.dedent(old), textwrap.dedent(new)   # (as dedented: the method's body at 4)
            k = len(old) - len(old.lstrip()) - 4
            old_, new_ = textwrap.indent(old_, " " * k), textwrap.indent(new_, " " * k)
            assert src.count(old_) == 1, (name, src.count(old_))
            ns_r = dict(vars(ns_from), _core=core)
            exec(compile(src.replace(old_, new_), ns_from.__file__ + f" ({name}, the core's register)", "exec"), ns_r)
            return ns_r[name]
        A_ = next(c for c in type(agent).__mro__ if "anti_update" in c.__dict__)
        o_anti, n_anti = A_.anti_update, spliced(A_, "anti_update", THREAT_PY, THREAT_CORE, sov_agent)
        A_.anti_update = lambda self, invs: n_anti(self, invs) if self is agent else o_anti(self, invs)
        Mt = next(c for c in type(mind.meta).__mro__ if "differentiate" in c.__dict__)
        o_diff, n_diff = Mt.differentiate, spliced(Mt, "differentiate", ROLE_PY, ROLE_CORE, molecules)
        Mt.differentiate = lambda self, x, tag=None, rec=None: n_diff(self, x, tag, rec) if self is mind.meta else o_diff(self, x, tag, rec)
    if "situation" in parts:   # R6 stage 2: Meta.reading / distinguish in the core (module functions: present calls them mid-think)
        Mt_ = type(mind.meta)
        o_reading, o_dist = Mt_.reading, Mt_.distinguish
        Mt_.reading = lambda self, id: mind_tick.meta_reading(self, id) if self is mind.meta else o_reading(self, id)
        Mt_.distinguish = lambda self, m: mind_tick.meta_distinguish(self, m) if self is mind.meta else o_dist(self, m)
    if "levels" in parts:
        o_lv = M.levels_of

        def levels_of(self, comps):
            return core.levels_of(self, comps) if self is mind else o_lv(self, comps)
        M.levels_of = levels_of
    if "novelty" in parts:
        o_nov = M.novelty

        def novelty(self, m):
            return core.novelty(self, m) if self is mind else o_nov(self, m)
        M.novelty = novelty
    if "reread" in parts:
        Meta = type(mind.meta)
        o_reread = Meta.reread

        def reread(self):
            return core.reread(mind) if self is mind.meta else o_reread(self)
        Meta.reread = reread
    if "body" in parts:
        import inspect
        import textwrap
        src = inspect.getsource(M.think)
        start = '        rec["meta"], rec["ops"], rec["questions"] = [], [], []\n'
        assert src.count(start) == 1
        tail = "def think_tail(self, rec):\n" + textwrap.dedent(src[src.index(start):]).replace("\n", "\n    ").rstrip() + "\n"
        tail = tail.replace("def think_tail(self, rec):\n", "def think_tail(self, rec):\n    ", 1)
        ns = dict(molecules.__dict__)
        exec(compile(tail, molecules.__file__ + " (think's tail)", "exec"), ns)
        o_think = M.think

        def think(self):
            if self is not mind:
                return o_think(self)
            return ns["think_tail"](self, core.think_body(self))
        M.think = think
    return core
