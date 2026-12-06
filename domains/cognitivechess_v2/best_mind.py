"""The best chess mind so far, one switch set for every place it plays (the user, 2026-11-21: "update the site with the latest and best
lived_f5 version"): evidence_vs_random's arm lived_f5 and the site's one-on-one (web/web_chess.py) both apply SWITCHES through apply(),
so the mind on the site is the mind the evidence measured. What each switch is: evidence/REPORT.md sec. 6, PLAN.md, and each switch's
own comment (Params in analogy/molecules/molecules.py; plansworld.PlansWorld's world readings; plans.THROUGH_CHECK).
Keys: a Params name; "world.<attr>" a reading of the world's (set on the mind's world); "plans.<NAME>" the plans module's reading."""

SWITCHES = {
    # lived losses are lessons, traced back through the mind's reasons, judging its assumptions (2026-11-21)
    "lived_loss_lessons": True, "open_mindedness": 1.0, "held_losses_by_state": True,
    # the world's readings fixed or added (2026-11-21): a check read through the answer they'd choose; repetition an opponent plan;
    # the lead's ratio as territory; one state per region for what rests on a piece that will be lost; a move giving up a piece
    # questioned; the "traded" bearing; the king's danger by mate finding (and draws weighed as the game)
    "plans.THROUGH_CHECK": "best", "world.repetition_read": True, "world.ratio_read": True, "world.resting_one_state": True,
    "world.question_sacrifices": True, "world.traded_read": True, "world.danger_read": True,
    # the user's switches of 2026-11-15, found off in chess v2 by the audit of 2026-11-21
    "faithful_choice": True, "counted_pull": True, "anti_unbinds": True,
    # the clean-code balance fixes of 2026-11-16, general mechanisms (the user, 2026-11-21: "sure, test them")
    "abstract_grows": True, "held_edges": True, "undo_loops": True, "condition_subwants": True, "loop_unbinds": True,
}


# The site plays the measured mind and one bug fix found while putting it there (2026-11-21): the mind as Black set "their plan ...
# unstoppable" as a want — wanting its own loss — through own_subwant's unguarded gate (Params.no_loss_wants). Not in SWITCHES, so the
# evidence arm lived_f5 stays the mind it measured.
# And the stalemate fix (the user, 2026-11-21, "also, please add the stalemate fix"): a contested region taken to a state it was never held
# in is a felt loss (Params.contested_losses) — Black's stalemate plan, contested whenever a move could make it, had cost nothing, and
# against Leela the mind stalemated three won positions (+14 to +20); 61. Nxc7 went from the top move (+1) to -66. Being tested as the
# evidence arm lived_f5c; site-only until then.
SITE = {**SWITCHES, "no_loss_wants": True, "contested_losses": True}


def apply(agent, world, switches=SWITCHES, say=None):
    """Sets each switch: Params on the agent's mind, world readings on its world (and the world's readings again), the plans module's."""
    import plans
    for k, v in switches.items():
        if k.startswith("plans."):
            setattr(plans, k[len("plans."):], v)
        elif k.startswith("world."):
            setattr(world, k[len("world."):], v)
            world.shown = world.read()
        elif not hasattr(agent.mind.p, k):
            raise AttributeError(f"Params has no {k}")
        else:
            setattr(agent.mind.p, k, v)
        if say:
            say(f"ablation: {k} = {v}")
