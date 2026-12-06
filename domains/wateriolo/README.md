# Wateriolo

A one-player game invented on 2026-12-05, and a Gerundelle domain built on it the same day.

## The game

- An **11 x 11 grid** of tiles; each tile is a **3 x 3** of sub-cells holding **one continuous pipe** with exactly one entrance and one
  exit, on different sides. Everything else is solid brick.
- **Water presses on all four sides** of the grid. A pipe chain open to the outside is full of water; one closed off by brick is dry.
- The grid is **dealt at random**. A move **turns** a tile a quarter turn or **flips** it left to right.
- **Score = water coverage, weighted by the grain:** each tile's pipe has a direction. Water running entrance to exit counts **1.2** a
  sub-cell, the other way **0.8**. A chain open at both mouths fills from both, the fronts meeting halfway; the tile they meet in is scored
  cell by cell. The deal's ceiling is 1.2 x the pipe cells dealt.
- **The hole variant** (`--hole`): the centre tile is empty; a tile beside the hole can **shift** into it (the hole never at the edge); water
  **crosses** the hole where the pipes line up on either side, and never fills it.

The tile catalog (`tiles.py`): 72 undirected shapes, 126 directed tiles, 1,004 placed states; in 624 of 806 (tile, pair of ports)
configurations the connection pins the grain. A physical set is in `print3d.py` and `build_plates.py` (3-D printed slabs, string as the
water).

## The domain

- `world.py`: the force world (WORLD_CONTRACT): every reading a doing (pipes dry / filled; grains idle / along / athwart / meeting; sides
  bricked / opening / joining / blocked, and spanning / gaping at the hole); two slices a move (the tile, then the water landing); the
  three force layers (`potential_effects`, `push_predictions` with sequences of up to three pushes on one tile, `effects_after`); the
  work potential; receipts in relative form (`pipe+k`, `grain+k`).
- **Territory** (`run.py`): each tile's pipe, 0.8 a sub-cell, held while filled; its grain, 0.4 a sub-cell, held while the water runs along
  it; both by the runner's reading; never had = the world's to gain. So the register's weights are the game's score.
- `run.py`: the newest mind (`domains/shared/newest_mind.py`) on the world; arms `mind`, `random`, `noterritory`, `greedy`; `--chain 3`
  (the build), `--hole`, `--names` (an arm that did not earn its place).
- `play_mind.py`: a tkinter window to play by clicks or step / run the mind, the score kept, a Why panel per decision, before / after views.
- `check_world.py`, `trace_*.py`, `analyze_arms.py`, `launch_arms.py`: the world's checks and the instruments (relations by counterfactual,
  conditions, the grain layer).
- `PLAN.md`: the design with its sources, every measurement, the rungs read (sequences held 5 of 5 seeds; structural names did not).

## Run

```
cd domains/wateriolo
set PYTHONHASHSEED=0
python -X utf8 check_world.py --slices 200 0           the world's checks
python -X utf8 run.py --seed 0 --slices 200 --chain 3   the mind on a deal
python -X utf8 play_mind.py --hole                       play, or watch the mind
```

Gerundelle is `reference/v6` (`paths.py`, or set `GERUNDELLE`).
