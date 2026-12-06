"""A match player's mind saved after a game and loaded to go on (pure Python minds: today's code without the mind core). rung4p.save_run
writes the agent and world, setting aside what pickle can't carry; here also the wrappers the setting molecules (setting_mols.py) and
the pruning (sov_prune.py) put on the mind's objects — closures, set aside while saving, put back after. Their data lives in the
mind's own state (agent.setting_state, agent.sov_prune), so it is saved with it; on load they are installed again on that state.
  save(g, path); g = load(g_fresh, path)  (g_fresh: a Game built as the player builds it; its agent and world replaced by the saved)"""

WRAPPED = (("a", ("tick", "anti_update", "plan_step", "defense_now")), ("und", ("add", "partners", "related")), ("mind", ("support", "tension")), ("terr", ("serve",)),
           ("tool", ("can_answer", "ask")))   # (territory_assumptions.py wraps the tool's two on the instance)


def _objs(g):
    a = g.a
    return dict(a=a, und=a.mind.understanding, mind=a.mind, terr=a.mind.territory, tool=getattr(a, "tool", None))


def save(g, path):
    import rung4p
    objs = _objs(g)
    held = {}
    for o, keys in WRAPPED:
        for k in keys:
            if objs[o] is not None and k in objs[o].__dict__:
                held[(o, k)] = objs[o].__dict__.pop(k)
    try:
        rung4p.save_run(path, g.a, g.w, None, {})
    finally:
        for (o, k), v in held.items():
            objs[o].__dict__[k] = v


def load(g, path, setting_names=None, prune=False, territory_assumptions=False):
    """g: a freshly built Game (the player's build); its agent and world replaced by the saved ones, the wrappers installed again"""
    import rung4p
    a, w, _, _ = rung4p.load_run(path)
    g.a, g.w = a, w
    if setting_names:
        import setting_mols
        setting_mols.install(g, setting_names)
    if prune:
        import sov_prune
        sov_prune.install(g)
    if territory_assumptions:
        import territory_assumptions as _ta
        _ta.install(g)
    return g
