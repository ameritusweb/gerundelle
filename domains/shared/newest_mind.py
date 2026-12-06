"""The newest Gerundelle mind, as one import for every domain.

Use the user's switches by recency, never by domain similarity: the zodiac POC first ran an older domain's set, and both zodiac and
the maze still run sets older than chess v4's. This module makes "the newest" one call.

The snapshot is mind_today.json: the 102 Params that differ from the defaults in cognitivechess_v4's app mind
(`match_server.py --code today --app`), written by probe_mind.py. Refresh it with probe_mind.py whenever chess's app mind changes,
and keep the dated source line it writes.

    from newest_mind import newest_params
    p = newest_params(extra={"side_forces": True}, drop=CHESS_ONLY)   # a domain's additions; chess-only parts left out
    mind = ForceMind(p)                                                # or Mind(p)

CHESS_ONLY: Params that need chess's world or agent. zodiac/run.py's docstring names them: the chess tool (tool_use, with
rung4p.MindTool) and chess dreams (dream_for_want, with dream.py). A domain that has its own tool or dreamer passes drop=().
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SNAPSHOT = os.path.join(HERE, "mind_today.json")
CHESS_ONLY = ("tool_use", "dream_for_want")


def newest_dict():
    """The snapshot's Params as a dict, lists turned back into tuples (push_slots)."""
    with open(SNAPSHOT, encoding="utf-8") as fh:
        params = json.load(fh)["params"]
    return {k: tuple(v) if isinstance(v, list) else v for k, v in params.items()}


def newest_params(extra=None, drop=CHESS_ONLY):
    """molecules.Params with the newest mind's values; `drop` keys go back to their defaults; `extra` (a domain's own decided switches
    and temperament) is applied last."""
    from molecules import Params
    d = {k: v for k, v in newest_dict().items() if k not in drop}
    d.update(extra or {})
    unknown = [k for k in d if k not in Params.__dataclass_fields__]
    if unknown:
        raise KeyError(f"not Params fields in this Gerundelle: {unknown}")
    return Params(**d)


def source():
    with open(SNAPSHOT, encoding="utf-8") as fh:
        return json.load(fh).get("source", "")
