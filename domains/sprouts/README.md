# Sprouts

The paper-and-pencil game (Conway and Paterson, 1967), as a Gerundelle domain built on 2026-12-05.

## The game

- Start with n spots. A move draws a line from a spot to a spot (or back to itself) that crosses no line, and puts a new spot on it.
- A spot may have at most three lines. The last player able to move wins.
- The world plays n = 3 to start (`--n 3`); n = 4 is the second rung. `game.Solver` solves positions exactly at n <= 4 (lands and nimbers),
  as ground truth for the record and as the mind's tool.

## The domain

- `game.py`: the engine (boundaries as cyclic walks of visits, the Applegate / Jacobson / Sleator representation) and the solver.
- `world.py`: the force world on two seats: every reading a doing (spots budding / branching / clinging / spent; regions open / settled /
  drawing, sealed / sheltering); the sums as gerunds (lives, survivors, open regions); the opponent's plan to leave the mind without a
  move (`plan_stuck`), one reply forward; pushes named by their relative force structure (the spots as the object), moves alike in
  structure as one offer; Principle 0 by the Go landing; the work potential; a clock of 60 idle slices (the forfeit).
- **Territory** (`run.py`, decided from the theory): the rules' conditions alone. The win, owned from the start, contested while the game
  plays, lost when lost, claimed by the last push; the opponent's plan to leave the mind stuck, held / contested / lost. A first mapping
  (regions the mind's own move settled as its own) is kept as the arm `--arm settled`.
- `sprouts_tool.py`: the solver as the mind's tool (MindTool's interface): asked about a push on offer when the ask binds to the win's
  open slot, its answers leads and lines to commit to; the mind decides when to ask and trusts by its record.
- `dream_sprouts.py`: cognitive chess v2's want-dream on the seat's copies (off in the final build: measured).
- `run.py` (arms `mind`, `noterritory`, `random`, `settled`), `duel_run.py` and `match.py` (two full minds against each other),
  `check_game.py`, `check_world.py`, `trace_relations.py`, `trace_conditions.py`, `analyze.py`, `analyze_e.py`, `measure_store.py`.
- `PLAN.md`: the design with its sources, every rung and its reading, the nulls traced and fixed on the way.

## Results (PLAN.md E17, the final build, 5 seeds)

- n = 3, 40 games a seed: the winning move taken (when one existed) 0.74-0.81 against random's 0.62-0.66; games won 24-26 against 16-24;
  games won as second 5-7 against 1-5: above random 5 of 5 on all three, the share rising within every run.
- n = 4, 60 games a seed: share and games above random 4 of 5.
- 100% of the mind's lived relations true by counterfactual.

## Run

```
cd domains/sprouts
set PYTHONHASHSEED=0
python -u -X utf8 check_game.py                                  the engine and the solver
python -u -X utf8 run.py --seed 0 --games 40 --n 3 --arm mind    the mind against a random mover
python -u -X utf8 duel_run.py --seed 0 --games 20 --n 3          two minds against each other
```

Gerundelle is `reference/v6` (`paths.py`, or set `GERUNDELLE`).
