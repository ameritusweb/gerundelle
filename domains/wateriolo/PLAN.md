# Wateriolo: water coverage as territory on a grid of pipe tiles

Plan, 2026-12-05. Decisions are made from the theory and the code, each with its source (CLAUDE.md: "decide from the theory and the
code; don't ask for decisions"). The user's statements are rulings and are kept as stated.

**Before building, read:** this file; `E:/vscode/analogy/DRIFT.md` whole (habits included); `../civilization_v2/APPLYING_LESSONS.md`;
`../shared/WORLD_CONTRACT.md`; `../blockbreaker/world.py`, `run.py` and `PLAN.md` (the precedent for every force-layer and territory
decision here: the newest one-player world built for the newest mind); `../tetris/run.py` (own_open_rows: given territory held, lost
and held again by reading).

**Shared:** the mind is `shared/newest_mind.py`'s (`newest_params(extra=EXTRA, drop=CHESS_ONLY)`); the world is checked against
`shared/WORLD_CONTRACT.md` and by `check_world.py`. No shared Gerundelle code is touched.

## 1. The user's design (rulings, 2026-12-05, in the conversation that invented the game)

- An **11 x 11 grid**; each cell is **3 x 3** sub-cells.
- Each cell is **plumbing**: one continuous, contiguous pipe with **strictly one entrance and one exit**, which are **not on the same
  side**. Everything that is not pipe is **solid brick** water cannot pass.
- **Water pressure on all four sides** of the structure, no resistance other than the pipes: **if a pipe connects to the outside, it
  contains water**, simply (my pressure gradients were an over-complication, withdrawn).
- The grid **starts random**; each cell can be **rotated or reflected**.
- **One player; territory is more water coverage.**
- **Scoring by the grain** (the user's refinement of my scoring ideas): each tile has **bi-directional flow weighting**, one direction
  **1.2x** and the other **0.8x**; a 5-cell pipe scores 5 x 1.2 or 5 x 0.8 by the direction of flow, if connected to an edge; where the
  water in a tile runs both ways (the fronts of a chain open at both ends meet in it) the tile is scored cell by cell: **2.5 x 1.2 and
  2.5 x 0.8** when the meeting point is its middle.
- The name: **wateriolo**.

Verified in the conversation (my enumeration, matching the user's other AI's): 72 undirected shapes, 126 directed tiles, 18 grain-
reversible, 1004 placed states; in 624 of 806 (tile, pair of ports) configurations the connection pins the grain (`tiles.py` prints
them). The 1-cell corner tile is left out (`tiles.MIN_LEN`), my choice, named.

## 2. The end point (APPLYING_LESSONS moment 1: written first, at full size)

A mind that, from a random deal, raises the water's coverage toward the deal's ceiling (1.2 x the pipe cells dealt) by turning and
flipping tiles, whose understanding of the game is checkable against ground truth: every lived "this turn caused that pipe to fill (or
dry)" true by counterfactual; its splits on conditions the world really has (a side joining, a port opening to the sea); its trust in
its predictions calibrated against its own record; and, as evidence no other domain gives, **a territory that is fragile**: a wet chain is
held only while every tile in it lines up, so one push gains a long run or dries one out at once, and the trade the game is built on
(turning a filled tile to reach a dry one; closing a chain's wrong mouth so the rest fills along the grain) is lived as losses and gains of
the same regions. The evidence is written up as README_v2 writes it: expectations before the rung, seeds the unit, a sign test, nulls kept.

Not the end point: strength at the game (README_v2: understandable play, not strongest). The ceiling is a bar the deal sets, not a target
the mind is pushed toward.

## 3. The world (`world.py`; sources beside each decision)

| Decision | Source |
|---|---|
| Forces, no state machine: the sea presses on every port at the grid's edge; water passes where a port meets a port and is held where a port meets brick; the grain is the way a pipe lets water run easily | PHYSICS.md principle 1; the user's design |
| A tile is a simple path of sub-cells with its entrance and exit on different sides, a corner port declaring its side; a port joins a neighbour's port only at the same position along the shared side | the user's design; the catalog verified 2026-12-05 |
| **Two slices a move:** the push's slice (the tile turns; its four sides read against the board) and the landing (the water everywhere, every other side); pushes offered only while no landing is pending | PHYSICS.md principle 0; blockbreaker offers only at rest; the user: a connected pipe "contains water, simply" (pressure fills at once) |
| Pushes: `turn` (a quarter turn clockwise) and `flip` (a mirror left to right) of any tile, a flip offered only where it changes the placement | the user's design (rotate or reflect); legal-only offers (only where something changes); every placement reachable by sequences of the two |
| Every reading a doing, the whole grid perceived: pipes dry / filled; grains idle / along / athwart / meeting; sides bricked / opening / joining / blocked | LESSONS_LEARNED sec. 1; tetris's whole well and blocks' sides |
| No narrated news; nothing tells the mind what a push is worth; no doer named (only the mind acts) | WORLD_CONTRACT rules |
| `potential_effects` (the pending landing), `push_predictions` (each push followed to its landing), `effects_after`: ownership effects only in the predictions (pipes, grains), every fact in effects_after | tetris's three; sprouts' lesson (a side joining is not territory; predicting every change made every change owned and wanted) |
| `potentials` as the work a push would do on copies (with against without, gamma-weighted), every reading counted | maze v4's reading (NEWTONIAN sec. 14, D19); blockbreaker left the ball out as the instrument's motion, but a tile is a thing of the world: my reading, named |
| The relative form: `pipe+<k>` / `grain+<k>` by distance along the chain from the pushed tile (`pipe+0`), the structure the water's path from each mouth along the chain | blockbreaker's `brick+<k>` by order struck; WORLD_CONTRACT LIVED_RELATIVE |
| `horizon` 2, `gamma` 0.7; `still` False (the landing is a slice of the world's own) | WORLD_CONTRACT sec. 2; tetris's gamma; blockbreaker's `still` |
| Seeds are the deal (`random.Random(f"wateriolo:{seed}")`) | blockbreaker's lesson (five seeds of one deal were one run) |

**My choices, named** (in the docstring too): the catalog's minimum length 2; the uniform deal; clockwise and left-to-right as the two
pushes; the water landing in one slice; the structure's edges from each mouth toward the effect tile; the ever-filled record for to-gain
against lost (sec. 4); the grid size as a parameter (11 by the user) for cost measurements.

**Measured, not assumed** (`check_world.py --slices 400 0 1 2`, 2026-12-05, `runs/check_w1.txt`, 0 failures):
- deals of 710, 792, 710 pipe cells (ceilings 852.0, 950.4, 852.0); 91-155 wet at the start (scores 86-150); 726 objects perceived;
  241-242 pushes on offer at every offer;
- 200 random pushes a seed: 328 predictions came at their landing, 0 unpredicted; Principle 0 held at every push; an illegal flip and a
  push while pending changed nothing; every reading a doing; conservation (pipe cells, along + athwart = length, one meeting tile a
  two-mouth chain at most) every slice; what is shown after a landing is the forces' truth; lived_rel gave the prediction's relative
  form for all 328;
- random pushes: score 86 -> 107, 143 -> 170, 150 -> 141 over 200 pushes (max 134, 184, 188): the median gain of a random push is 0,
  the range -14 to +20; a random push is the best on offer 0-3 times in 200; the work of a push 0 to 11.7, median 3.4-4.1;
- the world alone with the instruments: 6 m 19 s for 1,200 slices (0.32 s a slice: the best-on-offer bar, push_predictions and one work()
  per push slice).

**Lessons applied (moment 3):** built on forces with the three layers: yes. Readings doings, no news: checked. Principle 0: checked (the
pushed tile's sides alone in the push's slice). The world tells no cost and names no doer: yes. Positions are in the names of tiles and
sides as tetris's cells are; the structure the mind reasons over is the chain (sea, pipe+k) and the sides' doings. Stepping-stone path:
every placement is reachable by turns and flips; a dry tile fills in one move when a neighbour's port is one turn away: the chain from
push to gain is one step. Choices named: yes. Conservation asserted every slice: yes.

## 4. Territory (the key design step: what counts as territory)

| Decision | Source |
|---|---|
| **Water coverage** is the territory; the sub-cells of a tile fill together, so the tile's pipe is the region and its length its weight (`region_weight`, Params.region_weights on in the newest mind) | the user's ruling; chess weighs pieces by kind read from the name; tetris folds the fall |
| **Two regions a tile:** the pipe, 0.8 a sub-cell, held while filled; the grain, 0.4 a sub-cell, held while the water runs along it. Together 1.2 along, 0.8 athwart, 0 dry: the user's score | the user's 1.2 / 0.8 ruling; `defense_now` sums a region's weight by the region, not by its state, so the grain's worth is a region of its own |
| Held by the runner's reading alone (`run.own_water`, `world.read_held`): held while filled / along, lost when not, held again when back | tetris's own_open_rows; Go's read_held |
| Never yet filled / along: the world's to gain (`regions_to_gain`, `gain_effects`, Params.world_gain_regions); once had and gone: lost, not to gain | blockbreaker's standing bricks; the register's reading (lost pulls, and regains count: `defense_gains`) |
| `is_held_state`: a pipe filled, a grain along | WORLD_CONTRACT sec. 4 (`held_contested_no_loss`, `defense_gains`) |
| Sides unclaimable (the structure) | tetris's cells; maze v4's body |
| **A meeting tile's grain is not held** (the exact score gives 0.4 a sub-cell for its along part; the register holds or not) | my reading, named, for the user |
| No want is placed; no win region (the game has no end) | REORG step 4; the user: no move budget was ruled, so a run is a number of slices |

**Lessons applied (moment 4):** every mechanism is a port (tetris, blockbreaker, Go's read_held); no shared mind code touched; nothing
selects or values in the world or the runner; nothing added the user didn't name except what the ported mechanisms need, and the one
switch below.

## 5. The mind (`run.py`)

The newest mind (`mind_today.json`, the chess v4 app's 102 Params), chess-only parts left out (`tool_use`, `dream_for_want`), with one
addition: **`Params.kind_pushes`** (civilization_v2's switch under the user's kind_counts ruling, on there; off by default). Reason: 241
pushes are on offer every slice, and `kind_counts` keys only chess's moves by kind, so every `turn_push:` / `flip_push:` option would be
its own kind and the raw co-occurrence records grow with the square of the options (civilization_v2: 43,000 touched pairs and 1 GB by
round 200). With it an option is counted as `kind:turn` / `kind:flip`. Its effect here is measured in M (the relations count and the
cost), not assumed. Temperament the newest mind's (acceptance 3, patience 6, experimentation 0, open_mindedness 1).

## 6. Scale and cost

- 11 x 11, 121 tiles, 726 objects perceived (121 pipes, 121 grains, 484 sides), 241-242 pushes on offer.
- Seconds per slice with the mind: **unknown until M** (measured there, below). The world alone with the instruments: 0.32 s a slice.
- Five seeds for the evidence rung; the arms (mind, random pushes, territory off, the greedy bar) are 20 runs. Memory per mind: unknown
  until M.

## 7. Steps (conditions, not outcomes)

| Step | What | Done when |
|---|---|---|
| **W** | `tiles.py`, `world.py`, `check_world.py` | the checks above pass on 3 seeds. **Done 2026-12-05** |
| **M** | `run.py`: the newest mind on the world, the water given as territory; a short run, no predictions (a POC) | nothing crashes over 200 slices; the mind pushes; the record saved; cost measured |
| **I** | the instruments: (a) the relation check by counterfactual (`trace_relations.py`, ported); (b) the condition check (blockbreaker's trace_conditions.py, to port); (c) the best-on-offer bar (in `run.py`: at every push, the score each push on offer would reach, from the forces, never shown to the mind); (d) the greedy and random arms as bars | each runs on an M record |
| **E** | the evidence rung: expectations written first, then 5 seeds x 4 arms x N slices (N from M's cost), a sign test | the expectations answered, held and failed, nulls kept |
| **S** | a viewer (the grid in sub-cells with the water's direction; `world.text()` is the first form) | **Done 2026-12-06** (the user: "a play_mind tkinter app where you can play or step through the mind's moves, and keep track of the score"): `play_mind.py`, play_core.py's pattern (the mind on a worker thread, the window drawing snapshots): left click turns, right click flips, shift-click shifts into the hole; Step / Run the mind; the score against the ceiling, wet cells, pushes and how many were the best on offer, the score's course; a Why panel per decision (push, work, the forces' predictions, the defense felt, the want in hand, the exact gain against the best on offer); `--hole`, `--chain`, `--names`, `--seed`; `--smoke N` drives it without a person (4 steps and a click-made push: canvas 953 items, Why 10 lines) |

**Lessons applied (moment 2):** every step is a condition (world, mind, instruments, scale); the phenomena (the mind closes a chain's wrong
mouth, brings a snake tile into a chain, turns a filled tile for a longer run) are on the watch list, never rungs. Epistemic order: a push
and its landing are one watch, so the chain from push to gain or loss is one step; nothing has to be learned before a gain can be lived.
Provenance across time: receipts in relative form (pipe+k) carry across the grid. Cost over time: measured in M; the record and the pool
are what grow.

### M, done (2026-12-05; `run.py`; runs in `runs/m0_s0` to `runs/m3_s0`, each a fresh folder; traces `trace_wants.py`, `trace_bids.py`,
`trace_loss.py`; bars `runs/g0_s0` (greedy), `runs/r0_s0` (random))

**What the mind achieved** (seed 0, 200 slices, the newest mind, nothing placed; `runs/m2_s0`, after the fixes below): the water's
coverage from 86.0 to 289.6 of the deal's ceiling 852.0 (91 to 273 wet sub-cells) in 74 pushes, 41 of them the best push on offer by the
exact score; the greedy bar reaches 296.0 at its 75th push and random pushes 104.8 at their 200th. Wants arose from owned predictions
(`potential:pipe+0_filled` three times, `potential:grain+0_along` twice) and every one was met; 89 predictions stood and all 89 came;
5 commitments made and all 5 came. In its first 50 slices it filled a 9-cell snake, a 7-cell and three 6-cell pipes by turning dry tiles
next to wet chains, and turned a filled tile twice (159.6 -> 150.0 -> 161.6): the trade the game is built on, lived as a loss and a regain.

**Traced and fixed, all in the world or the runner** (no mind code touched; each found by an instrument, none predicted):
1. **A loop on two dry tiles** (`runs/m0_s0`: 13 gaining pushes in 27 slices, then `turn:pipe9_6_3` and `turn:pipe5_5_1` by turns for
   170 slices, the score flat, no want ever set): `trace_bids.py` showed the dry nine-cell snake's turn bid 28.7 (activation 8.2 x binding
   3.3) against 2.5 for every want candidate, so pushes held the top of the tournament on every slice, the landing slices included
   (their molecules stay in the pool), and `own_subwant` never saw a candidate win. The activation was the work: every reading counted,
   so a dry snake's turn, flipping its own and its neighbours' eight side readings, did more "work" than a turn that filled a pipe. **My
   reading, named** (blockbreaker's, ported): work is done where a force crosses a reserve and the thing changes, the sea's pressure
   crossing a port into a pipe; the tile's turn and the sides are the hand's own motion, as the ball's flight is in blockbreaker. `work()`
   now counts pipes and grains (`WaterWorld.acted_on`); a turn that moves no water does no work (activation 1). After it: wants formed.
2. **Every grain change owned and committed to** (`commit:potential_grain+0_idle` at the top of the tournament in `runs/m0_s0`): the
   predictions carried every pipe and grain change, a grain going from athwart to idle included, which changes no holding. Sprouts'
   correction (2026-12-05) ported: potential effects are gains or losses of ownership, never every change (`ownership_effects`: a
   holding gained or lost, by `is_held_state`).
3. **A pipe's drying owned as a gain** (`trace_loss.py`: `pipe4_9_9_dry` stood with loss False while the pipe was filled and tracked
   held): `Territory.update` read the newly filled pipe as nobody's for one slice, because the runner tracked it before SovAgent.perceive
   refreshed the register's to-gain set, and the stale set still held the pipe. `run.own_water` now reads the to-gain set first, as
   perceive does. After it: no drying or idling prediction is owned (`trace_loss.py`, 30 slices).
4. **Speed, exact** (a profile of 40 slices, `runs/prof_m2.txt`: the world 73 of 125 s; `reaches` called 362 times a slice and
   `effects_after` 370, each a fresh simulation; every landing re-reading all 484 sides): one simulation per push per board state
   (`WaterWorld.after`), read by reaches, effects_after, push_predictions, work and score_after; side readings cached by the two tiles
   they depend on (`side_read`); the invitations memoized; a simulation's diffs unsorted. Identical pushes over 60 slices (`runs/m3_s0`
   against `runs/m2_s0`); 1.6 -> 0.6 s a slice; check_world 0.32 -> 0.09 s a slice, 0 failures on 3 seeds x 400 slices (`runs/check_w2.txt`).

**Seen, recorded, not changed:**
- The relation store after 200 slices is 211,389 relations, 98% of them `affords` (241 offers a slice x the facts held at each: the
  sov_capacity finding, amplified). **Test arm** `--on affords_evidence` (sov_capacity's switch, pending the user's word there; `runs/
  m1_ae_s0`): identical decisions over 100 slices, 182,456 -> 5,106 relations, and no change in speed (1.58 against 1.65 s a slice), so
  the store is not the cost; the cost is the tournament over a 600-900 pool and the world's hooks (now cut by fix 4).
- Commitments to predicted losses: `commit_push:potential_grain+0_athwart_flip_push:pipe4_6_10_filled` made at slice 53 and read "came at
  a loss" (the flip was predicted to turn its own grain athwart, a loss of 0.4 a sub-cell, while filling elsewhere). Go's ruling keeps
  predicted losses as predictions (anti-wants fear them) and says a commit on one that came gains nothing; whether a commit to a loss
  should be on offer at all is for the user.
- `Params.kind_pushes` on: its effect on the store is not separable here from `affords` (which dominates); the co-occurrence records are
  below the top of the growth.

**I.a and I.b on the fixed build** (seed 0, 100 slices, 42 pushes, 86.0 -> 280.0; `runs/relations_m2_s0.txt`, `runs/conditions_m2_s0.txt`):
204 of 205 lived `causes` relations from turn and flip pushes true by counterfactual, **86 of 86 on pipes and grains**; the one false is
`flip_push:pipe6_6_4_dry causes no_change` (the mind's record of a push that changed nothing, never a world fact). Splits: 5, all outcome
splits (good / bad), none a claim about a condition yet: nothing to judge true or false.

**Cost** (seed 0, after fix 4): 0.6 s a slice at 60 slices (36 s), the mind's perceive and think most of it; 200 slices before the
speed-up 338 s. Growth with the pool over longer runs: unknown until E. Memory per mind: unknown until E.

**Lessons applied (moment 8):** the event first (the coverage climbed to within a bar of greedy per push; the trade lived); every claim
above read from a run's record or a trace; the misses traced at once (the loop, the owned losses); nulls kept (the 33 pushes that were
not the best on offer are in the count).

## 9. Understanding (the user, 2026-12-05: "any ways or improvements to improve the mind's overall understanding of the game?"; then
"yes, please do 1 then 2": sequences first, structural push names second, each an arm against the current build on five seeds with
expectations written first)

### S1: sequences of pushes (tetris's and blockbreaker's chains, ported; `WaterWorld.CHAIN_DEPTH`, `run.py --chain 3`)

**Reason, measured** (M, `runs/m2_s0`): 33 of 74 pushes were not the best on offer; the predictions followed one push, and seven of a
tile's eight placements need two or three pushes (a flip after k turns is k turns the other way after a flip, so three suffice). Blockbreaker
found the same: single-bearing predictions left the last bricks unreachable for 65 trips until chains were ported.

**Built:** `push_predictions` follows every sequence of turns and flips on one tile up to CHAIN_DEPTH, each push followed by its landing,
keeping an effect with the shortest sequence that brings it (blockbreaker's rule); n is 2k for the k-th push's landing; the chain names each
push by its id as offered then. A tile that water cannot reach in any placement (not wet, not on the edge, no wet neighbour with a port
facing it) is skipped: the physics, not a rule, checked identical to the unskipped predictions on 12 boards. The landing reads the sides of
the pushed tile's neighbours only (exact: the board changed there alone; checked `shown == truth()` on every landing). Cost: 0.45 s a push
slice at depth 1, 0.9-1.1 s at depth 3 (58-74 one-push effects, 36-46 two-push, 1-5 three-push predicted a slice).

**Two bugs of the port, found by check_world and the identity run before the rung counted** (the first launch, `runs/s1`, ran on them and
was stopped; relaunched as `runs/s1b`): the shortest-sequence rule was keyed per effect, so a push lost its prediction of a fill another
tile's push also brought (39 pushes in 300 slices), then per effect and tile, so a flip lost its prediction when the turn of the same tile
brought the same effect; now per effect and first push. And the placement-seen rule hid a flip equal to a turn (a tile symmetric about a
diagonal); now only a strictly shorter sequence hides a placement. After both: the base mind identical to the M build over 60 slices
(`runs/m7_s0` against `runs/m3_s0`), check_world 0 failures at depth 1 (3 seeds x 300) and depth 3 (seed 0, 200).

**Expectations (written 2026-12-05 before the runs; seeds 0-4 the unit, 400 slices, arms base = the M build at depth 1 and seq = depth 3;
exact sign test, 5 of 5 the floor five seeds allow at p = 0.062):**
- **S1.1 (reach).** In the seq arm, commitments to sequences of two or more pushes are made in at least 4 of 5 seeds, and come (blockbreaker:
  every commitment came; the share here unknown).
- **S1.2 (coverage).** The score at 400 slices, seq above base in at least 4 of 5 seeds. The prior is weak: one-push gains are still
  plentiful at 400 slices (the greedy bar climbs through 200 pushes), so a null is possible; it is kept either way.
- **S1.3 (understanding against ground truth).** Lived `causes` relations from pushes true by counterfactual in at least 95% in both arms
  (base: 204 of 205). A sequence's first push is told its potential situationally and lives no fill of its own; every false relation traced.
- **S1.4 (a reading, not a test).** The share of pushes that are the best on offer by the one-push score is expected to fall in seq, since a
  set-up push is worse by that measure; recorded, not judged.

### S1, read (2026-12-05; `runs/s1b`, `analyze_arms.py runs/s1b base seq`)

**What the minds achieved.** With sequences, every seed's coverage rose: 342.8, 400.8, 401.6, 404.6, 326.4 against the base's 312.4, 377.8,
342.8, 320.0, 301.6 (ceilings 852-950), in 144-170 pushes against 133-137. Commitments to sequences were made on every seed and came:
two-push 15/15, 11/11, 10/10, 18/17, 8/8; three-push 12/11, 6/6, 12/11, 6/6, 2/2; one-push 58/58. Wants set 37-86 a run against 15-55,
met 19-41 against 8-24; predictions confirmed 255-442, none rejected.

| Expectation | Result |
|---|---|
| **S1.1** sequences committed to and come, >= 4 of 5 seeds | **Held: 5 of 5**; 109 of 112 two- and three-push commitments came |
| **S1.2** coverage at 400 slices, seq above base, >= 4 of 5 | **Held: 5 of 5**, p = 0.031 (final score); the best score reached also 5 of 5 |
| **S1.3** lived relations >= 95% true by counterfactual | **Held:** 272 of 275 true, the other 3 on two-push sequence concepts the instrument cannot judge (`runs/relations_seq_s0b.txt`, seed 0, 100 slices); **116 of 116** single-push relations on pipes and grains true |
| **S1.4** (a reading) the best-on-offer share falls | fell in 3 of 5 (0.49 -> 0.41, 0.68 -> 0.55, 0.55 -> 0.24; 0.38 -> 0.39 and 0.26 -> 0.33 rose): set-up pushes are worse by the one-push score, as expected |

Cost: 1,316-1,431 s a run against 951-1,004, ten runs sharing the machine. **The build from here is depth 3** (the measurement decided):
S2 is tested on top of it.

### S2: structural push names (sprouts' push_name / inv_of and Go's point-and-situation, ported; `WaterWorld.use_names`, `run.py --names`)

**Reason, measured** (M, `runs/conditions_m2_s0.txt`): no condition formed in 100 slices; a condition needs the same push tried both ways,
and each tile was pushed at most twice (39 distinct pushes in 42). Sprouts found the same (no split in 40 games) until pushes were named
by their structure.

**Built:** a push is named by its force structure, `<verb><length>_<sides before>-<sides after>` (each side b bricked, o opening, k blocked,
J joining a wet port, j joining a dry one, s spanning the hole, g gaping at it), and acts on the hand (a perceived object, holding, no
one's to claim); pushes alike in structure are one offer, the first tile in order made, `alike()` counting the rest. **Measured cost:**
33-69 of 121 tiles hidden behind alike offers on two seeds (`runs/check_names2.txt`), 185-200 offers a slice instead of 241.

**Expectations (written 2026-12-05 before the runs; seeds 0-4, 400 slices; arms seq = depth 3 (`runs/s1b/seq_s*`) and names = depth 3 with
structural names (`runs/s2/names_s*`); exact sign test):**
- **S2.1 (recurrence).** Push ids recur: the pushes made per distinct push id, median above 1 in every seed (seq: every push its own id but
  for repeats on one tile).
- **S2.2 (conditions, new).** At least one settled change split on a push whose condition names a side's or a pipe's doing, holding on every
  case since, in at least 3 of 5 seeds (seq and base: none; the prior is unknown).
- **S2.3 (coverage).** Names against seq at 400 slices: no expectation of a gain; the hidden tiles may cost coverage. Recorded either way, a
  fall of more than one seed's worth noted as the price of recurrence.
- **S2.4 (truth).** Lived relations ≥ 95% true by counterfactual; every false one traced.

### S2, read (2026-12-05; `runs/s2` against `runs/s1b/seq_s*`)

**Not held, and traced.** Coverage with names 315.2, 371.8, 369.2, 365.2, 325.2 against the depth-3 build's 342.8, 400.8, 401.6, 404.6,
326.4: below in 5 of 5 (p = 0.031 the other way). **S2.1 failed:** the structural ids recurred less than the plain ones, 111-136 distinct
ids in 146-152 pushes against 72-99 in 143-170 (the plain ids repeat because the mind turns the same tile again; a four-side name with
each side's letter before and after is nearly unique on an 11 x 11 grid). Commitments to sequences still made and came (every seed; one of
83 two- and three-push commitments did not come). **The cause is the name's grain,** sprouts' own finding (the global sums in the name
"recurred less and taught nothing"): the name must carry the force structure the water turns on and nothing else. **S2.2 at level 1 (seed 0, 400
slices, `runs/conditions_names_s0.txt`): not held, 172 splits, every one an outcome split, no condition claim.** **S2.4 held:** 682 of 719
lived relations true, 34 on sequence concepts the instrument cannot judge, 3 on the improvement territory's own pace facts; **277 of 277**
single-push relations on pipes and grains true (`runs/relations_names_s0b.txt`).

**S1.3 read** (`runs/relations_seq_s0.txt`, seed 0, 100 slices, depth 3): 272 of 275 lived `causes` relations true by counterfactual, 116
of 119 on pipes and grains; the 3 not confirmed are relations of two-push sequence concepts (`flip_push:...+turn_push:...`), which the
instrument does not simulate (it follows single pushes): untested, not false; the instrument is to extend.

**S2b (built after the reading, `WaterWorld.NAME_LEVEL`, `run.py --name-level 0`; sprouts' NAME_LEVEL arms are the precedent):** level 0
names the two ports alone, sorted, by what each meets before and after (`turn5_Jk-jo`): the compass and the bricked sides, which the water
does not turn on, are left out. Level 1 is the four-side form above. Expectations for the level-0 arm as S2's, with S2.1 now the test that
matters: distinct ids per push below the plain build's in at least 4 of 5 seeds.

### S2b, read (2026-12-05; `runs/s2b` against `runs/s1b/seq_s*`)

**Not held either.** Level-0 names (the two ports alone): coverage 328.0, 344.4, 350.8, 391.2, 335.2 against 342.8, 400.8, 401.6, 404.6,
326.4: below in 4 of 5. **S2.1 failed again:** 88-109 distinct ids in 143-155 pushes, no more recurrence than the plain ids (72-99 in
143-170), though the offers fold heavily (92-115 offers for 241 pushes; 126-149 tiles hidden behind alike offers, `runs/check_names0.txt`).
Commitments to sequences made and came on every seed (two- and three-push 128 of 130). Cost 312-369 s a run, five runs sharing the machine.

**Reading.** The plain ids recur because the mind comes back to the same tile; a structural id recurs only when the same force structure
comes round, and with lengths 2-9, three verbs and the ports' letters before and after, it seldom does within 400 slices even at the
coarse grain, while every alike fold costs the mind a tile it cannot choose. **The names stay off** (sprouts' tool_lines_stand precedent:
measured, not earned). What recurrence needs is a name that carries only what the water turns on (a port coming to meet a wet port, or
the sea) and nothing of the tile's length or its other port; that is a further grain, for the user, not built. **S2.2 at level 0 (seed 0, 400 slices, `runs/conditions_names0_s0b.txt`): not held either: 230 splits, every one an outcome split, no
condition claim.** So neither grain of structural name gave the meta layer a condition to find in 400 slices.

## 10. The hole variant (the user, 2026-12-05; `WaterWorld.use_hole`, `run.py --hole`, `check_world.py --hole`)

**The user's design (rulings):** the centre tile is empty to start; tiles shift so there is always one empty spot; the hole is never
directly at the edge; the hole acts as a transporter: the water does not fill it, it crosses it, so if the pipes line up across the hole
the water continues. (A first form, the hole as a reservoir with pressure of its own once flooded, was replaced by the user in the same
conversation; it is not built.)

| Decision | Source |
|---|---|
| The centre tile is taken out of the deal (the other 120 tiles are the base deal's, so the two games compare on the same seed); the ceiling is 1.2 x the 120 tiles' cells | the ruling; blockbreaker's lesson on comparable seeds |
| A third push, `shift`: a tile beside the hole slides into it, its placement kept; offered only for a tile not on the edge, since the hole would land where the tile was | the ruling (the hole never at the edge); legal-only offers |
| The hole is a link of length zero: a port facing it meets the port lined up across it at the same position (`spanning`), or nothing (`gaping`); two crossings (north-south, east-west) do not mix; the hole holds no water and scores nothing | the ruling (transporter) |
| Readings: the hole `gaping` / `bridging` (water crossing it); a side facing it `spanning` / `gaping` / `bricked` | every reading a doing |
| Names follow the tile (a pipe keeps its name from its dealt cell when it shifts; its sides too), so a region is the same tile wherever it lies | chess's pieces by kind and start square; the tile is the thing, not the cell |
| Principle 0: in a shift's slice the shifted tile's sides read anew at its new cell; the hole's doing, the tiles around the old cell and the tiles across the hole land the slice after | PHYSICS.md principle 0 |
| Sequences (S1) follow a tile by name, so a chain may shift it and then turn it; a tile beside the hole is never skipped by the physics test (it meets other neighbours when it shifts) | S1's rule, carried |
| Structural names (S2): `shift<L>_<sides>-<sides at the hole>`, with `s` and `g` letters for the hole | S2's rule, carried |

**My choices, named:** the hole scores nothing (the user: the water crosses "instead of filling it up"); the hole adds no node to a
prediction's structure; the relative distance of an effect after a shift is read from the tile's new cell (an effect on the old chain may
fall back to `pipe+?`).

**Checked (2026-12-05):** `check_world.py --hole` 0 failures on seeds 0 and 1 (300 slices; 109 predictions came at their landing, 0
unpredicted; the hole never on the edge; shown equal to the forces' truth after every landing), with `--names` (seed 0: 34-47 of 120 tiles
hidden behind alike offers) and with `--chain 3` (seed 0); the base game identical to the M build after every edit (`runs/m8_s0` against
`runs/m3_s0`).

**First mind run on the hole** (seed 0, 200 slices, `runs/h0_s0`): coverage 86.0 -> 293.6 of 847.2 in 73 pushes, 34 of them the best on
offer; wants from owned predictions set and met (pipes two away, grains along), 133 predictions all came, 14 commitments made (3 came, 11
"came at a loss"). **No shift was made** (the greedy bar shifted 8 times in 200 pushes, reaching 331.2; random pushes 84.4): the hole lies
at the centre and the water reached its neighbourhood late, and a shift's gain is predicted only where a chain lines up across the hole.
**The mind's first shift came in the play app** (2026-12-06, seed 0, the hole, Run: at slice 180, after 72 pushes at score 309.2 of 847.2) and crashed the app's snapshot (the shifted tile's new cell has no water entry until the landing; fixed in play_mind.snapshot). In the same session (the play app, Run on): three shifts by slice 204 (the hole from (5, 5) to (4, 7)), and at slice 198 **the first
self-inflicted loss recovered**: the first step of a committed sequence toward the want in hand (potential:pipe+1_filled) flipped a filled
8-cell pipe, felt as -49, exact -48 (309.2 -> 285.2); two slices later the mind flipped it back, +48 (333.2). A lived loss becoming a
lesson, the register's design at work (the user: "it's working splendid"). A commitment follows its sequence, the loss is lived and
learned: settled by the user (2026-12-06: "it's not an open question"). The grain game started at slices 290-292 (a pinned 7-cell grain reversed by two quarter turns through a one-slice loss, -29.6 then
+32.4, net +2.8 = 0.4 x 7, from a grain want), and at 310-312 the hole became a tool: a shift into it (+4.0) then a turn there (+8.4), the
second step predicted at the first ("pipe+1_filled in 2"); score 361.2 at slice 316 (the user: "it's beautiful!"). Still on the watch
list: whether a chain is ever made to leap the hole. Cost 2.5 s a slice with ten other runs on
the machine.

## 11. The grain layer (the user, 2026-12-06: at slice 204 of the hole game 330 wet cells scored 333.2, 1.01 a cell; "whether the
mind sees that layer is a real question"; "make sure it's correctly tied into an increase in territory")

Measured on that game (`trace_grain.py 204 --hole`, `trace_grain_tie.py 204 --hole`, `runs/trace_grain204.txt`, `runs/trace_grain_tie204.txt`):
- the mind sees the layer: 8 grain wants set against 6 pipe wants; 6 of its 80 pushes were direction-only (a grain reversed, the wet cells
  unchanged, +0.8 to +3.2 each), 43 raised coverage, 10 lost, 21 changed nothing;
- the layer's reachable part is small: 157 of 330 wet cells run athwart (62.8 if all were aligned), but a single push keeping coverage
  reaches 3.6 of it, two such pushes on offer (+2.0, +1.6), both predicted by the forces as grain+0_along; the rest of the grains are pinned
  by their connections (the catalog: 624 of 806 configurations), so aligning them means breaking and remaking chains;
- **the tie into territory holds:** for the best direction-only push (flip pipe5_4_9, +2.0) the forces predict grain+0_along, defense_now
  feels a regain of 2.0 (0.4 x 5) on the grain region alone and nothing lost, the region reads nobody's and to gain before, mine and along
  after the landing, the score 333.2 -> 335.2;
- at slice 204 no push on offer raises coverage (108 lose, 134 change nothing, 2 direction only): a one-push standstill that sequences and
  accepted losses carry the mind past.

## 8. Watch list (traced if they appear, never built)

- a filled tile turned to fill more than it dries (the trade);
- a chain's mouth closed so the rest fills along the grain (the grain trade);
- a snake tile brought into a chain before a straight;
- the mind idling with nothing wanted (sprouts' freeze), and which territory would move it;
- the pool and the relations with 241 options a slice (Params.kind_pushes' measurement).

## 9. The tabletop set (`print3d.py`, 2026-12-05; the user's rulings: 1.5-inch tiles, craft string as the water, STLs from Python;
then the design itself: the tile is the pipe's negative space as a solid 5 mm slab, no grooves, turned over to reflect, printed
without supports; the banks joined by a dam across the middle of each pipe with notches that mark it as a dam)

Not a rung: a physical version of sec. 1's game. `print3d.py --all --deal SEED` writes `stl/`: one STL a directed tile (126), a tray in nine sections, `catalog.txt` / `catalog.png`, and `deal_SEED.txt` (the game's own deal, `tiles.deal` with the
world's seeding, as tile numbers, turns and flips). `check_stl.py` checks every file is watertight and edge-matched (0 bad edges,
2026-12-05). `build_plates.py` (ported from contraption-junction's engineering/scripts/build_plates.py: the same shelf
packing for the A1 mini's 180 mm bed, manifest and read-back check, the 3MF written without trimesh) packs the full set on 8 plates,
the tray on 9, and `--deal SEED` the 121 dealt tiles on 8, each named for its cell. What the rules force beyond brick and void, each named in the docstring: lips closing every pipe cell's non-port edge
(only the entrance and exit open); partitions, the pipe wall between two pipe cells side by side but not consecutive in the path (the
user saw tile 035, a nine-cell spiral, come out as one open pit without them); dams, since every pipe cuts the tile into two banks (with
the partitions one dam joins every tile, none running along a channel), with the string notch on both faces, arched (the user's ruling, for printable angles: a half-ellipse 5 mm wide and
1.5 mm high, vertical at its springing, the height map refined to 0.24 mm steps across it); the exit mouth narrowed
to a nozzle to mark the grain, since a flat slab has no face to carry an arrow. The earlier grooved design (both faces grooved beneath each
other, chevrons in the floor) is kept as `print3d_grooved.py`, superseded. `stl/` is generated output, not for the repo.
