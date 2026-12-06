# shared (what the domains import in common)

- `newest_mind.py`: the newest Gerundelle mind as one import (`newest_params(extra=..., drop=CHESS_ONLY)`): the Params that differ from the
  defaults in the cognitive chess v4 app's mind, read from `mind_today.json` (the snapshot, with its dated source line).
- `mind_today.json`: that snapshot.

A domain puts this folder on its path through its `paths.py` (`domain("shared")`).
