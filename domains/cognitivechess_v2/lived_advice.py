"""Structure advice learned from lived outcomes, split when conflated (the user, 2026-11-23: "why are you using the tool at all to split
conflations?" — "DUH"). The tool challenges single moves; conflation is a judgement over what the mind lived.

The tree (agent.advice_tree, kept across games): per structure gerund, assumptions "making it is a gain", starting with one each, no
conditions. At each decision of the mind's (world.lived_advice): the context it perceives (learn_advice.tags_of: phase, openness,
sharpness, king pressure each side, check, captures, material) picks each structure's most specific assumption; its trust (held + 1) /
(held + broken + 2) gives the advice (gain_split >= GAIN_AT, prevent_split <= PREVENT_AT, off between), set as the world's
advice_territory for that decision. After its move, the structures it made (world._struct_last) are kept with the decision's tags. WINDOW of
its own moves later the outcome is lived: what the register lived since the decision — each region going lost against it, each brought
back for it, by the mind's own region weights; not negative: held. Each structure the move made gets the outcome on its leaf; a leaf whose
record is conflated (Meta's kind: held and broken both >= 2, the minority >= 25%) is split by the mind's own boundary operator
(molecules.Meta.boundary) on the tags, its record partitioned. Log: agent.advice_log (printed by the game loop as ADVICE)."""
import sys

import chess

GAIN_AT, PREVENT_AT, WINDOW, NEED = 0.6, 0.4, 2, 5   # (NEED: lived outcomes before the record, not the assumed form, gives the advice)   # (advice thresholds and the outcome's window in the mind's own moves: my choices)


def _tree(agent):
    """The assumptions, starting as v3 (the user, 2026-11-23: "so it should be the same as v3, except it challenges the assumptions with
    lived evidence?"): per structure, one assumption per sharpness level, its starting form v3's (v3_compare.ADVICE) — assumed, acted on
    until its lived record is enough to speak for itself."""
    import structures
    from learn_advice import Assumption
    from v3_compare import ADVICE
    import sharpness
    t = agent.__dict__.get("advice_tree")
    if t is None:
        t = {}
        for n in structures.NAMES:
            root = Assumption(n)
            kids = []
            for lv in sharpness.LEVELS:
                ch = Assumption(n, (f"sharp:{lv}",))
                ch.assumed = ADVICE[lv].get(n)   # (v3's form, held until the lived record says otherwise)
                kids.append(ch)
            root.children = tuple(kids)
            t[n] = root
        agent.advice_tree = t
    return t


def _form(a):
    """The advice an assumption gives: while its lived record is thin (fewer than NEED outcomes), the form it was assumed with (v3's);
    after, its trust: gain_split >= GAIN_AT, prevent_split <= PREVENT_AT, off between. A split's halves inherit the assumed form."""
    if a.held + a.broken < NEED:
        return getattr(a, "assumed", None)
    tr = a.trust()
    return "gain_split" if tr >= GAIN_AT else "prevent_split" if tr <= PREVENT_AT else None


def decide(agent):
    """At its turn: the advice for the context it perceives, as the world's advice_territory; the decision's tags kept."""
    from learn_advice import tags_of
    w = agent.world
    fen = w.board.to_fen()
    ply = w.moved
    tags = tags_of(fen, ply)
    tree = _tree(agent)
    adv = {}
    for n, root in tree.items():
        f = _form(root.leaf(tags))
        if f:
            adv[n] = f
    w.advice_territory = adv
    agent._advice_tags = tags
    agent._advice_moved = w.moved


def _lived_net(agent, t0):
    """What the register lived since slice t0: regions lost against, brought back for, by the mind's region weights."""
    terr = agent.mind.territory
    weigh = agent.region_weigher()
    net = 0.0
    for r, row in terr.rows.items():
        for t_, ev in row.get("history", ()):
            if t_ > t0:
                if ev == "lost":
                    net -= weigh(r)
                elif ev == "re-tested":
                    net += weigh(r)
    return net


def observe(agent):
    """At its turn: a move it made since the last decision noted with what it made; outcomes lived WINDOW moves on, and the tree updated
    (conflated leaves split by the mind's boundary operator)."""
    import chessduel  # noqa: F401
    import molecules
    w = agent.world
    pend = agent.__dict__.setdefault("_advice_pending", [])
    log = agent.__dict__.setdefault("advice_log", [])
    moves_now = len(agent.__dict__.get("reason_log") or ())
    if agent.__dict__.get("_advice_moved") is not None and w.moved > agent._advice_moved and agent.__dict__.get("_advice_tags"):
        made = [n for n, v in (w.__dict__.get("_struct_last") or {}).items() if v]
        if made:
            pend.append(dict(t=agent.mind.t, moves=moves_now, tags=agent._advice_tags, made=made, game=len(getattr(w, "games", ()))))
        agent._advice_tags = None
    keep = []
    tree = _tree(agent)
    meta = molecules.Meta.__new__(molecules.Meta)
    for p in pend:
        if p["game"] != len(getattr(w, "games", ())):
            continue   # (a game ended between: the outcome isn't this game's to read)
        if moves_now - p["moves"] < WINDOW:
            keep.append(p)
            continue
        held = _lived_net(agent, p["t"]) >= 0
        for n in p["made"]:
            a = tree[n].leaf(p["tags"])
            a.hist.append((agent.mind.t, p["tags"], 1 if held else -1))
            log.append((agent.mind.t, "lived", a.name(), "held" if held else "broken", a.held, a.broken))
            if a.conflated() and (a.no_boundary_at is None or len(a.hist) >= a.no_boundary_at + 4):
                used = {c for c in a.conds if not c.startswith("not:")}
                tag = meta.boundary([(tt, set(tg) - used, o) for tt, tg, o in a.hist])
                if tag is None:
                    a.no_boundary_at = len(a.hist)
                    log.append((agent.mind.t, "conflated, no boundary", a.name(), a.held, a.broken))
                    continue
                from learn_advice import Assumption
                yes, no = Assumption(n, a.conds + (tag,)), Assumption(n, a.conds + (f"not:{tag}",))
                yes.assumed = no.assumed = getattr(a, "assumed", None)
                for h in a.hist:
                    (yes if tag in h[1] else no).hist.append(h)
                a.children = (yes, no)
                log.append((agent.mind.t, "split", a.name(), tag, (yes.held, yes.broken), (no.held, no.broken)))
    agent._advice_pending = keep
