"""Settings as SOV molecules (POC). One mind; each setting (a knob profile, settings16.json) is a special SOV molecule about the
concept setting:<name>, in a lane of its own (Params.setting_slots, molecules.py). The lane's winner at the tournament's last level is
the setting the mind uses from then on (its knobs, relative to the mind's own). The setting's experience is its concept's relations:
each receipt the watch files for a push ("<push> causes <effect>", seen) is filed for the setting in force too, so its relations are
lived, and what the mind does with a concept's relations it does with the setting's.
Pure Python only: the v4 core runs its own copy of the tournament's lanes (no setting lane in Rust yet).
  install(g, names) after the mind is built and its switches set."""
import copy
import dataclasses
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def install(g, names, slots=(1, 1, 1)):
    from molecules import clause
    import settings_at
    S = json.load(open(os.path.join(HERE, "settings16.json"), encoding="utf-8"))
    by = {s["name"]: s for s in S["settings"]}
    a, w = g.a, g.w
    mind = a.mind
    und = mind.understanding
    p = mind.p
    p.setting_slots = tuple(slots)
    state = a.__dict__.get("setting_state")   # (a mind loaded from a checkpoint: its saved state, reinstalled on — save_mind.py)
    if state is None:
        state = dict(now="as is", log=[], felt={n: [0.0, 0.0] for n in names}, decided={n: set() for n in names}, pushed={},
                     base_p={k: getattr(p, k) for k in S["bid_knobs"] + ["patience"] if hasattr(p, k)},
                     base_prof=copy.deepcopy(w.territory_profile),
                     base_world={k[len("world_"):]: getattr(w, k[len("world_"):], None) for s in S["settings"] for k in s
                                 if k.startswith("world_")})
        a.__dict__["setting_state"] = state
    base_p, base_prof, base_world = state["base_p"], state["base_prof"], state["base_world"]   # (the mind's own knobs, kept)

    def mol_id(n):
        return f"sov:setting:{n}"

    def concept(n):
        return f"setting:{n}"

    def refresh():   # each setting's SOV molecule cued when it isn't in the pool, as the SOV cues its molecules (formed, then left
        for n in names:   # to the mind's own dynamics: first its activation was reset to 1.0 every tick — my construction)
            i = mol_id(n)
            if i in mind.pool:
                continue
            opens = []
            try:
                opens = list(und.open_slots(concept(n)) or [])
            except Exception:
                opens = []
            sites = tuple(f"{r}?{concept(n)}" for r in (opens or ["causes"]))
            mind.pool[i] = clause(i, tags=("sov", "setting", f"about:{concept(n)}"), sites=sites)

    def apply(n):   # the winning setting's knobs, relative to the mind's own; the rest back to its own
        for k, v in base_p.items():
            setattr(p, k, v)
        w.territory_profile = copy.deepcopy(base_prof)
        for k, v in base_world.items():
            setattr(w, k, v)
        if n != "as is":
            settings_at.apply(g, by[n], S["bid_knobs"], S["sliders"])
        state["now"] = n

    from sov_agent import inv_id
    pushed = state["pushed"]   # push id -> the setting in force when it was made (its receipts are that setting's)
    felt = state["felt"]       # setting -> [felt total, receipts]: each receipt felt when the watch files it
    decided = state["decided"]   # setting -> the pushes it was relied on for whose watch has answered (decisions lived)

    def felt_now(e):   # an effect, felt against the register as it stands when lived, as SovAgent.stakes feels an effect: a held
        owner = a.owner_of(e)   # region taken out of its held state -weight, a lost or contested one brought back +weight
        reg = mind.territory.rows.get(owner)
        if not reg:
            return 0.0
        held = reg.get("held_states") or ()
        if reg.get("holder") == "mine" and e not in held:
            return -a.region_weigher()(owner)
        if reg.get("holder") in ("lost", "contested") and e in held:
            return a.region_weigher()(owner)
        return 0.0

    def felt_value(n):   # the setting's felt value: the mean of its receipts, each felt when it was lived
        tot, k = felt[n]
        return tot / k if k else 0.0

    o_support = mind.support

    def support(res, comps):   # the knowns: each setting's felt value as its z-score among the settings (felt_znorm's comparison
        out = o_support(res, comps)   # of options), at a want's scale (w_support x T); all alike, 0
        ids = [x.id for x in comps if x.id.startswith("sov:setting:")]
        allv = {n: felt_value(n) for n in names if felt[n][1] > 0}   # (the known settings only — one with nothing lived has no
        if ids and len(allv) > 1:                    #  knowns: no support, its unknowns pull instead; first its 0 ranked it above every
            mu = sum(allv.values()) / len(allv)      #  tried setting felt below 0. Against all the known ones at every level: first among
            sd = (sum((v - mu) ** 2 for v in allv.values()) / len(allv)) ** 0.5   # those at the level only, 0 at levels 1-2)
            if sd > 0:
                for i in ids:
                    n_ = i[len("sov:setting:"):]
                    if n_ in allv:
                        out[i] = out.get(i, 0.0) + (allv[n_] - mu) / sd * p.w_support * p.T
        return out
    mind.support = support

    terr = mind.territory
    o_serve = terr.serve

    def serve():   # the unknowns paid for: each open ownership slot pays every setting for causes (what relying on it does), at the
        out = o_serve()   # slot's pay (its pull plus momentum), as it pays a claim on its region; the most a setting is paid by any slot
        if out is None:
            return out
        pay = max((terr.pull(f"own:{k}:{r}") + terr.momentum.get((k, r), 0.0) for k, r in terr.open_slots()), default=0.0)
        if pay > 0:
            for n in names:
                p_, needs_ = out.get(concept(n), (0.0, ()))
                out[concept(n)] = (max(p_, pay), tuple(sorted(set(needs_) | {"causes"})))
        return out
    terr.serve = serve

    memo_ = {}

    def lived_effects(c):   # what a setting has lived: the effects its relations say it causes, with lived (seen or worked) funding
        key = ("lived", c, mind.t)
        if key not in memo_:
            if len(memo_) > 5000:
                memo_.clear()
            row = und.rel.get(c) or {}
            memo_[key] = {e for (r, e), f in dict(row).items() if r == "causes" and (list(f)[0] + list(f)[2]) > 0}
        return memo_[key]

    def causes_of(k):   # what a push is known to cause (any provenance: its told predictions too), this tick
        key = ("causes", k, mind.t)
        if key not in memo_:
            row = und.rel.get(k) or {}
            memo_[key] = {e for (r, e), f in dict(row).items() if r == "causes"}
        return memo_[key]

    o_partners = und.partners

    def partners(c):   # a setting's partners in the SOV: the pushes (the pool's moves; with kind_counts, the kind "kind:move"), so
        base = o_partners(c)   # its molecule's candidates are the pushes on offer (Mind.candidates); which of them it binds is related()'s
        if isinstance(c, str) and c.startswith("setting:") and decided.get(c[len("setting:"):]):
            return set(base) | ({"kind:move"} if mind.p.kind_counts else {x for x in mind.pool if "_push:" in x})
        return base
    und.partners = partners

    o_related = und.related

    def on_offer():   # the pushes on offer now (a past move still in the pool, not playable, is no partner: first a setting stayed
        key = ("offer", mind.t)   # bound to 1...e5's molecule, its strength that molecule's fading activation)
        if key not in memo_:
            memo_[key] = {inv_id(i) for i in w.invitations() if i[0] not in ("commit", "ask")}
        return memo_[key]

    def related(c, k):   # a push on offer now is related to a setting when the setting made that very push before, or the push leads to
        if isinstance(c, str) and c.startswith("setting:"):   # effects the setting has lived (their causes relations share objects):
            if k not in on_offer():                            # the pair's own record (Mind.outcome's good / neutral / bad) is then how
                return False                                   # that kind of move went under that setting — its binding force, its
            n_ = c[len("setting:"):]                           # strength (first its own past moves only: rarely on offer again, 3 of 84)
            return k in decided.get(n_, ()) or bool(lived_effects(c) & causes_of(k))
        return o_related(c, k)
    und.related = related

    o_tension = mind.tension

    def tension(m, binding):   # a setting's pull by the served branch's own formula, T x openness x pay; its openness the share of its
        if m.id.startswith("sov:setting:") and m.sites and terr.served is not None:   # one relation (what relying on it does) still
            n = m.id[len("sov:setting:"):]   # open: decisions lived against the SOV's funding threshold (sov_m0), one receipt a decision
            openness = 1.0 - min(1.0, len(decided.get(n, ())) / max(p.sov_m0, 1e-9))
            return p.T * openness * terr.served.get(m.id[4:], (0.0, ()))[0]
        return o_tension(m, binding)
    mind.tension = tension

    o_tick = a.tick

    def tick(force=None):
        refresh()
        choice, rec = o_tick(force)
        if choice is not None and isinstance(choice, tuple) and choice[0] not in ("commit", "ask"):
            pushed[inv_id(choice)] = state["now"]
        won = [i for i in ((rec or {}).get("levels") or [{}])[-1].get("winners", []) if str(i).startswith("sov:setting:")]
        if won:
            n = won[0][len("sov:setting:"):]
            state["log"].append((mind.t, n))
            if n != state["now"]:
                apply(n)
        return choice, rec
    a.tick = tick

    o_add = und.add

    def add(c, rel, other, how, *args, **kw):   # a push's lived receipt, filed for the setting it was made under too; felt now, as it is
        out = o_add(c, rel, other, how, *args, **kw)   # lived; the push one of that setting's decisions lived
        if how == "seen" and rel == "causes" and isinstance(c, str) and "_push:" in c:
            n = pushed.get(c, state["now"])
            o_add(concept(n), "causes", other, "seen", *args, **kw)
            w_ = args[0] if args else kw.get("w", 1.0)
            felt[n][0] += felt_now(other) * w_
            felt[n][1] += w_
            decided[n].add(c)
        return out
    und.add = add
    refresh()
    return state
