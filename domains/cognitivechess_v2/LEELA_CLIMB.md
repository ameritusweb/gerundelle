# Leela's advice as territory: the structures, the climb, and what transfers

Written 2026-11-23. The full record of the work begun in `intrinsic-motivation/leela_fit/LEELA_FIT.md` (2026-11-22), from the harvest
of strong-vs-weak Leela to the per-position climb through the mind's own tournament and the tests of what transfers. Numbers marked
*(running)* were read while a run was still going; the scripts that produce each are named, and rerun them for the final figures.

## 1. The goal and the user's rulings

The goal (the user, 2026-11-22): "discover which force and potential force structures as territory to gain OR territory to prevent,
would motivate the mind to more likely do a strong Leela move than a weak Leela move." Then the advice becomes the mind's told
knowledge, taken in through a temperament, `listening`, based on trust ("tentative territory that the mind can test if it fits the
situation": fits where the structure can be reached in a few moves).

The rulings that shaped the method, in order:

| ruling | what it changed |
|---|---|
| "curve-fitting" was a metaphor ("why are you doing it statistically???") | no fitted weights: tellings counted through the mind's own world |
| "but are you using the gerunds???" | every reading in the chess mind's own gerunds (plansworld), not the finder's labels |
| the structures that follow the declined capture | read force and potential force structure, not material |
| "if strong uses them, then all 7 are meaningful" | seven new gerunds, all built |
| "it should take the advice as default, and do hill climbing on the advice for each chess position" | the per-position climb |
| "it should use the thought molecule tournament just like everything else" | every trial decided by the mind's own tournament |
| "it should apply the advice directly as territory in the territory register" | the advice as territory (plansworld.give), not told gains |
| "the listening part is strictly for AFTER we have found the optimal territory" | listening deferred |
| "the disagreement was only for gathering the advice ... what matters is what strong Leela would do" | climb every position toward strong's move |
| "the positions from the 50 Leela games" | the climb runs on the harvest's games |
| "but it can push down the existing territory, right? strategically" | strategic families pushed down |
| "you can strategically 'split' certain strong leela territories into multiple" | split forms, one region per instance |
| "do it all" | the guided climb |
| "why would you not try to find the optimal keying????" | the key search |

My mistakes, recorded so they aren't repeated (memory: feedback-no-substituted-categories, feedback-metaphors-not-statistics): a
statistical fit; the finder's labels; a material story instead of structures; a climb that only ran where the engines disagreed; and a
transfer key built from game phase and piece count (no transfer; replaced by the mind's own perception, which transfers).

## 2. The data

`intrinsic-motivation/leela_fit/gen.py`: 50 games of strong Leela (BT3-768x15x24h, 800 nodes) against weak Leela (the 791556 network,
policy only, temperature 0.5), colours alternating; strong won 49, drew 1. At every position both engines' distributions are recorded.
3,332 positions; the climb uses the 2,532 from half-move 16 on.

## 3. Seven structure gerunds (`structures.py`; `plansworld.PlansWorld.structures_read`)

Harvested from the 1,184 positions where the two engines' top moves differ, read in the mind's own world: conjunctions of its per-piece
readings it could only reach by adding them up.

| gerund | what the move does | strong's moves making it |
|---|---|---|
| waking | a capture that brings an idle enemy piece into pressing | 9% |
| spending | a capture that leaves a pressing piece of mine idle | 12% |
| swinging | a piece of mine starts pressing and one of theirs stops | 7% |
| seizing | a piece of mine comes to press a target alone, one of theirs stops pressing one alone | 4% |
| inviting | a new plan of theirs to win a piece of mine | 34% |
| inviting_by_capture | a capture that does so | 12% |
| quiet_growth | no capture, a piece of mine starts pressing, no new plan of theirs | 17% |

Each counts its instances (`made_counts`: each piece starting to press, each piece woken, each new plan…). Regions `struct_<name>`
(the seat's last move), predicted for every move on offer in `push_predictions`. `check_structures.py`: 9/9 (off by default; the
world's reading agrees with the harvest's counting at every seat move; predictions match what the world then reads, 1,099/1,099).

## 4. The advice as territory (`plansworld.give`, `effects_after`)

`world.advice_territory = {structure: form}`:

| form | in the register |
|---|---|
| prevent | `struct_<name>` held at none, lost when a move makes it (as a plan region) |
| gain | its prediction owned from the start (a move making it offered as a want); each one made held for good (as the ratio's levels) |
| prevent_split | `struct_<name>_1..k` each held at none: a move making k instances loses k regions |
| gain_split | each part contested, held when made: a move making k instances is felt as k regains (defense_gains); not making it costs nothing |
| off | not territory |

`world.territory_off = {family}`: an existing family pushed down, held and never at stake (no losses, no wants; its predicted effects
not felt). The climb may push down `center`, `kingzone`, `dev`, `castling`, `plan_square`, `plan_outpost`, `cover`; the tactical plan
kinds, draws and bearings stay (my split, the mind's piece safety). Default advice (from the harvest's counts): swinging gain, the rest
prevent.

## 5. The climb (`leela_climb.py`, `leela_positions.py`)

Two minds per game (seated White and Black, the site's: `chessduel.new_mind` + `best_mind.SITE`, every switch on), replaying the game;
at each position the mind to move climbs toward strong Leela's move:

- **Every trial is the mind's own tournament**, on a `dill` copy of mind and world (not `copy.deepcopy`: the world's `act` and
  `in_their_shoes` are closures over the original, and copies played their moves on the original world: `check_climb_copy.py`).
- **The lean**: the best bid of any push that would play strong's move (the move push, a commitment to it, an experiment on it) less
  the best for any other move, at the highest tournament level where strong's move is bid at all.
- **The guide** (not a blind search): the world's predictions say which structures (with instances) each move on offer would make and
  how each move changes each family as the register feels it (`predicted_families`, defense_now's own reading per family). Against the
  rivals nearest strong's move: strong's move making more instances votes gain_split; a rival's more votes prevent (then
  prevent_split); a family felt worse for strong's move than for a rival votes it pushed down. The voted changes together first, then
  singly; the tournament decides; until found, `saturated`, `unseparated` or `stuck`.
- **Bugs found and fixed**: a lean that ignored experiments and commitments (the opening's g2g4 won as an experiment); a decision cap
  too low; pushed-down families leaking back through waiting's baseline and the resting plans of a hanging piece
  (`trace_climb_gap.py`); struct effects matched by prefix (`struct_inviting_` took `inviting_by_capture`).

## 6. Results

### 6.1 The climb (`traces/climb/full`, all 2,532 positions)

| | positions | share |
|---|---|---|
| **strong Leela's move played** | **1,032** | **40.8%** |
| of which by the default advice | 420 | 16.6% |
| of which found by the climb | 612 | 24.2% |
| stuck | 821 | 32% |
| saturated | 617 | 24% |
| unseparated | 62 | 2% |

### 6.2 The random control (`traces/climb/random`, stopped at 483 positions: its answer was clear)

Same positions, same trial budget, configurations at random: **20.1%** against the guided climb's **40.2%**. About half of the
climb's finds are what any search stumbles on; the other half come from the guide's structural reading.

### 6.3 Which structures matter (`structure_meaning.py`, the climb's 612 own finds)

| structure | climb changed it | mostly to | reached when strong's move makes it | when it doesn't |
|---|---|---|---|---|
| inviting | 44% | gain_split | 27% | 49% |
| quiet_growth | 41% | gain_split | **61%** | 36% |
| spending | 31% | gain_split | **66%** | 37% |
| inviting_by_capture | 25% | gain_split | 32% | 42% |
| swinging | 19% | gain_split | **66%** | 39% |
| waking | 19% | gain_split / prevent_split | 29% | 42% |
| seizing | 13% | gain_split | **71%** | 39% |

Existing territory pushed down: **plan_square in 71%** of the finds, plan_outpost 26%, kingzone 11%, cover 10%, center 7%.

- **Building force** (seizing, swinging, spending, quiet_growth): when strong's move makes one, the mind follows 61-71% of the time,
  held as a split gain. What the mind can learn from strong Leela.
- **Concessions** (inviting, inviting_by_capture, waking): strong Leela allows plans against its pieces, or wakes enemy pieces, knowing
  they come to nothing; the mind fears them (27-32% when strong's move makes them).
- **The opponent's square plans** are over-weighed by the mind; strong Leela ignores most of them.

### 6.4 Transfer to unseen games (`leela_transfer.py`, `--mode transfer --odd-only`)

Configurations learned from the climb's own finds in the even games (the default's own finds excluded: they swamped the majorities),
per perceived key; applied on the odd games, the mind deciding once with the key's configuration, once with the default.

| key | held-out positions | learned configuration | default | gained / lost | sign test |
|---|---|---|---|---|---|
| phase + piece count (mine, rejected) | 642 | 14.2% | 13.1% | 25 / 18 | p 0.36 |
| AB: structures + families on offer | 909 *(running)* | 16.7% | 15.1% | 50 / 35 | p 0.13 |
| AC: structures on offer + magnitudes | 683 *(running)* | 15.2% | 13.8% | 32 / 22 | p 0.22 |

Positions within a game aren't independent; the per-position p-values overstate certainty (a per-game test is the fair one).

### 6.5 The key search (`key_search.py`, *(running)*, 591 of 626 validation positions)

Groups (all the mind's perception before choosing): A structures on offer, B families on offer, C magnitudes (instances, felt
territory bucketed), D the mind's lean (the default advice's move). Learned on games = 0 mod 4, scored on games = 2 mod 4, the odd
games untouched.

| key | strong's move | | key | strong's move |
|---|---|---|---|---|
| AB | 128 (21.7%) | | CD, ABCD | 116 (19.6%) |
| ABD | 126 (21.3%) | | ABC | 115 |
| AD | 125 (21.2%) | | BC | 114 |
| A | 124 (21.0%) | | C, BCD | 112 |
| BD | 120 (20.3%) | | AC | 111 |
| B | 119 (20.1%) | | D | 110 |
| *default* | *104 (17.6%)* | | ACD | 107 |

A (the structures on offer) is the core; B, D add nothing measurable on top; magnitudes (C) make keys too rare to transfer. AC's
in-sample lead early on didn't survive: on held-out games, keys that recur carry over.

### 6.6 What transfers, and when (`structure_transfer.py`)

| change | key AB net | key AC net |
|---|---|---|
| spending -> gain_split | **+13** (18/5, p 0.01) | +5 |
| plan_square pushed down | +12 | **+14** (29/15, p 0.05) |
| swinging | +5 | +4 |
| inviting | +5 | +3 |
| quiet_growth | +3 | +3 |
| waking, inviting_by_capture | +4, +5 | -3, -3 |
| seizing | -2 | +2 |
| kingzone pushed down | -3 | -2 |

Every structure's advice transfers **where strong's move makes it** (AB / AC: spending +9/+8, quiet_growth +9/+6, inviting +9/+4,
swinging +6/+5) and is neutral or harmful where it doesn't (quiet_growth -6/-3, inviting -4/-1). The structures transfer; knowing
*when* a structure-making move is the strong one doesn't yet.

### 6.7 By kind of position (descriptions, my thresholds: `structure_phase.py`, `structure_split.py`)

Phase (early: half-moves 16-39; middlegame: 40+, more than 6 non-pawn pieces; endgame: 6 or fewer):

| phase | positions | default | climb | transfer net | plan_square down |
|---|---|---|---|---|---|
| early | 1,167 | 11.3% | 36.1% | **+20** (38/18) | +24 |
| middlegame | 620 | 18.9% | 43.9% | **+15** (33/18) | +11 |
| endgame | 745 | 23.0% | 45.5% | **-11** (6/17) | **-9** |

The transfer's drift during the run was the endgame arriving last (each process works through its games in move order). In the
endgame squares matter (king routes, passed pawns): pushing the square plans down costs moves. The climb's choices shift too: inviting
a gain early and in the middlegame, prevent leading in the endgame; kingzone pushed down from the middlegame on; cover mostly early.

Openness (closed: 2+ blocked pawn pairs and at most 1 open file; open: 3+ open files; else semi-open):

| | positions | default | climb | transfer net | plan_square down |
|---|---|---|---|---|---|
| semi-open | 1,878 | 14.5% | 39.6% | **+24** | +24 |
| open | 554 | 24.9% | 45.7% | **-4** | -1 |
| closed | 100 | 9.0% | 36.0% | +3 | +2 |

Pieces (queens on the board; the mover's minors; rooks on the board):

| split | category | positions | default | climb | transfer held-out | transfer net | plan_square down | structures that transfer (strong makes them) |
|---|---|---|---|---|---|---|---|---|
| queens | both queens | 1,288 | 12.6% | 37.0% | 977 | **+14** (44/30) | +15 | spending +12, inviting +9, swinging +7, quiet_growth +6 |
| | no queens | 877 | 17.2% | 42.6% | 448 | **+12** (28/16) | +9 | quiet_growth +8, spending +7, inviting +4, swinging +4 |
| | one queen | 367 | 29.2% | 49.3% | 128 | -3 (7/10) | +1 | quiet_growth +1, spending -1 |
| minors | equal minors | 1,160 | 15.9% | 37.9% | 725 | **+19** (41/22) | +19 | inviting +10, quiet_growth +9, spending +8, swinging +5 |
| | more bishops | 754 | 17.8% | 42.2% | 488 | **-2** (20/22) | +4 | spending +6, swinging +3, waking +2, inviting_by_capture +2 |
| | more knights | 618 | 16.5% | 44.3% | 340 | +6 (18/12) | +2 | quiet_growth +5, spending +4, inviting +3, swinging +3 |
| rooks | 4 rooks | 1,627 | 13.5% | 37.7% | 1,163 | +16 (54/38) | +18 | spending +12, quiet_growth +11, inviting +9, swinging +6 |
| | 2-3 rooks | 646 | 20.9% | 44.7% | 329 | +8 (23/15) | +7 | spending +6, inviting +4, swinging +4, seizing +3 |
| | 0-1 rooks | 259 | 25.5% | 50.2% | 61 | -1 (2/3) | +0 | quiet_growth +1, swinging +1 |

Openness, structures that transfer where strong makes them: semi-open spending +13, quiet_growth +12, inviting +10, swinging +9; open
spending +3, quiet_growth +2, swinging +2, inviting +1; closed inviting, waking, spending, inviting_by_capture +2 each.

The learned advice holds in semi-open, balanced, piece-rich positions and fails in open positions, endgames and imbalances, where the
opponent's square plans are real and long-range pieces (bishops) matter more than the local pressing the seven structures capture.

### 6.8 Phase in detail (`structure_phase.py`)

How often the climb's own finds changed each variable, per phase (and to what), and where strong's move made the structure how often
the climb reached it:

| variable | early: changed | early: reached when strong makes it | middlegame: changed | middlegame: reached | endgame: changed | endgame: reached |
|---|---|---|---|---|---|---|
| waking | 20.1% (prevent_split 29, gain_split 29) | 21.0% (138) | 27.7% (gain_split 24, prevent_split 19) | 36.2% (80) | 10.1% (gain_split 12, prevent_split 5) | 38.1% (42) |
| spending | 24.6% (gain_split 59, prevent_split 12) | 62.8% (145) | 37.4% (gain_split 41, prevent_split 17) | 67.0% (91) | 33.9% (gain_split 36, prevent_split 21) | 68.9% (90) |
| swinging | 21.1% (gain_split 42, prevent 17) | 71.4% (70) | 19.4% (gain_split 25, prevent 5) | 57.7% (78) | 16.7% (gain_split 25, prevent 3) | 70.4% (54) |
| seizing | 15.9% (gain_split 37, prevent_split 9) | 83.3% (48) | 10.3% (gain_split 11, prevent_split 5) | 52.9% (34) | 10.7% (gain_split 15, prevent_split 3) | 71.4% (28) |
| inviting | 46.7% (gain_split 95, prevent_split 40) | 24.5% (486) | 45.2% (gain_split 49, prevent_split 21) | 29.1% (265) | 35.7% (**prevent_split 32**, gain_split 28) | 31.8% (176) |
| inviting_by_capture | 27.0% (gain_split 49, prevent_split 29) | 27.9% (190) | 32.3% (gain_split 30, prevent_split 20) | 35.8% (106) | 12.5% (gain_split 15, prevent_split 6) | 37.7% (53) |
| quiet_growth | 44.6% (gain_split 92, prevent_split 37) | 60.0% (185) | 32.3% (gain_split 34, prevent_split 16) | 63.2% (114) | 41.7% (gain_split 57, prevent_split 13) | 61.1% (157) |
| center | 9.0% (off 26) | | 4.5% (off 7) | | 6.5% (off 11) | |
| kingzone | 5.5% (off 16) | | 16.1% (off 25) | | 16.7% (off 28) | |
| dev | 0.7% (off 2) | | | | 1.2% (off 2) | |
| castling | | | 0.6% (off 1) | | 2.4% (off 4) | |
| plan_square | 69.9% (off 202) | | 70.3% (off 109) | | 70.2% (off 118) | |
| plan_outpost | 23.2% (off 67) | | 25.2% (off 39) | | 31.0% (off 52) | |
| cover | 14.2% (off 41) | | 9.7% (off 15) | | 3.6% (off 6) | |

Transfer per phase (keys AB and AC together): net positions gained where the applied configuration changed the variable, where strong's
move made the structure / didn't (gained/lost):

| variable | early: makes | early: not | middlegame: makes | middlegame: not | endgame: makes | endgame: not |
|---|---|---|---|---|---|---|
| waking | +1 (1/0) | -1 (4/5) | +2 (2/0) | +1 (6/5) | +0 | -2 (0/2) |
| spending | +5 (7/2) | +3 (3/0) | **+10** (11/1) | +2 (7/5) | +2 (2/0) | -5 (1/6) |
| swinging | +5 (7/2) | +3 (7/4) | +3 (3/0) | -2 (5/7) | +3 (3/0) | -3 (0/3) |
| seizing | -1 (1/2) | -2 (0/2) | +3 (3/0) | -1 (2/3) | +2 (2/0) | -1 (0/1) |
| inviting | +6 (7/1) | -1 (8/9) | +7 (9/2) | +0 (10/10) | +0 | -4 (1/5) |
| inviting_by_capture | +2 (2/0) | -1 (4/5) | +3 (3/0) | +2 (7/5) | +0 | -4 (0/4) |
| quiet_growth | **+9** (12/3) | -3 (5/8) | +3 (3/0) | -2 (5/7) | +3 (4/1) | -4 (0/4) |
| center | | +1 (1/0) | | +2 (2/0) | | +0 |
| kingzone | | -2 (1/3) | | -1 (1/2) | | -2 (0/2) |
| plan_square | | **+24** (37/13) | | **+11** (26/15) | | **-9** (4/13) |
| plan_outpost | | +2 (4/2) | | +2 (5/3) | | -3 (2/5) |
| cover | | +4 (4/0) | | +3 (6/3) | | -2 (0/2) |

### 6.9 Transfer per change, in full (`structure_transfer.py`)

Key AB (854 held-out positions at the time; overall gained 45, lost 33):

| changed variable | positions | gained | lost | net | p |
|---|---|---|---|---|---|
| spending -> gain_split | 224 | 18 | 5 | +13 | 0.011 |
| plan_square -> off | 665 | 38 | 26 | +12 | 0.169 |
| spending (any) | 238 | 18 | 6 | +12 | 0.023 |
| inviting (any) | 312 | 21 | 16 | +5 | 0.511 |
| swinging (any) | 132 | 15 | 10 | +5 | 0.424 |
| inviting_by_capture (any) | 138 | 11 | 6 | +5 | 0.332 |
| inviting_by_capture -> gain_split | 97 | 8 | 3 | +5 | 0.227 |
| inviting -> gain_split | 254 | 18 | 14 | +4 | 0.597 |
| waking (any) | 125 | 9 | 5 | +4 | 0.424 |
| swinging -> gain_split | 129 | 13 | 10 | +3 | 0.678 |
| quiet_growth (any) | 264 | 18 | 15 | +3 | 0.728 |
| waking -> gain_split | 86 | 6 | 3 | +3 | 0.508 |
| cover -> off | 24 | 4 | 1 | +3 | 0.375 |
| quiet_growth -> gain_split | 236 | 16 | 14 | +2 | 0.856 |
| waking -> prevent_split | 39 | 3 | 2 | +1 | 1.000 |
| inviting -> prevent_split | 58 | 3 | 2 | +1 | 1.000 |
| quiet_growth -> prevent_split | 28 | 2 | 1 | +1 | 1.000 |
| center -> off | 15 | 1 | 0 | +1 | 1.000 |
| inviting_by_capture -> prevent_split | 41 | 3 | 3 | +0 | 1.000 |
| plan_outpost -> off | 95 | 4 | 5 | -1 | 1.000 |
| spending -> prevent_split | 14 | 0 | 1 | -1 | 1.000 |
| seizing -> gain_split | 71 | 4 | 6 | -2 | 0.754 |
| kingzone -> off | 44 | 2 | 5 | -3 | 0.453 |

Key AC (630 held-out positions at the time; overall gained 32, lost 20):

| changed variable | positions | gained | lost | net | p |
|---|---|---|---|---|---|
| plan_square -> off | 432 | 29 | 15 | +14 | 0.049 |
| spending (any) | 179 | 13 | 8 | +5 | 0.383 |
| spending -> gain_split | 133 | 11 | 6 | +5 | 0.332 |
| swinging (any) | 134 | 10 | 6 | +4 | 0.454 |
| inviting -> gain_split | 183 | 12 | 9 | +3 | 0.664 |
| quiet_growth (any) | 266 | 11 | 8 | +3 | 0.648 |
| swinging -> gain_split | 118 | 8 | 5 | +3 | 0.581 |
| center -> off | 43 | 2 | 0 | +2 | 0.500 |
| plan_outpost -> off | 151 | 7 | 5 | +2 | 0.774 |
| cover -> off | 52 | 6 | 4 | +2 | 0.754 |
| seizing -> gain_split | 69 | 4 | 2 | +2 | 0.688 |
| quiet_growth -> prevent_split | 53 | 4 | 2 | +2 | 0.688 |
| quiet_growth -> gain_split | 213 | 7 | 6 | +1 | 1.000 |
| swinging -> prevent | 16 | 2 | 1 | +1 | 1.000 |
| waking -> prevent_split | 46 | 0 | 0 | +0 | 1.000 |
| inviting_by_capture -> prevent_split | 58 | 0 | 0 | +0 | 1.000 |
| inviting -> prevent_split | 91 | 2 | 2 | +0 | 1.000 |
| spending -> prevent_split | 46 | 2 | 2 | +0 | 1.000 |
| dev -> off | 11 | 0 | 0 | +0 | 1.000 |
| kingzone -> off | 30 | 0 | 2 | -2 | 0.500 |
| waking -> gain_split | 75 | 4 | 7 | -3 | 0.549 |
| inviting_by_capture -> gain_split | 96 | 5 | 8 | -3 | 0.581 |

By whether strong's move made the structure (positions, gained, lost, net):

| structure | AB: strong makes it | AB: doesn't | AC: strong makes it | AC: doesn't |
|---|---|---|---|---|
| spending | 61: 11/2, **+9** | 177: 7/4, +3 | 47: 9/1, **+8** | 132: 4/7, -3 |
| quiet_growth | 73: 12/3, **+9** | 191: 6/12, -6 | 49: 7/1, **+6** | 217: 4/7, -3 |
| inviting | 135: 10/1, **+9** | 177: 11/15, -4 | 110: 6/2, +4 | 164: 8/9, -1 |
| swinging | 30: 7/1, **+6** | 102: 8/9, -1 | 28: 6/1, +5 | 106: 4/5, -1 |
| inviting_by_capture | 35: 3/0, +3 | 103: 8/6, +2 | 37: 2/0, +2 | 117: 3/8, -5 |
| waking | 24: 3/0, +3 | 101: 6/5, +1 | 24: 0/0, +0 | 97: 4/7, -3 |
| seizing | 19: 3/1, +2 | 53: 1/5, -4 | – | 64: 1/1, +0 |

### 6.10 What decides a structure's sign (`flip_compare.py`; the user: "lookahead generally depends on structure")

Among the climb's own finds, the positions where it set a structure to a gain form against those where it set it to a prevent form
(only forms it changed: the default's prevent, left untouched, first swamped the prevented group):

| structure | set as gain / prevent | what strong's move made, gain vs prevent group | what the mind perceived, gain vs prevent group |
|---|---|---|---|
| waking | 65 / 53 | inviting_by_capture 98.5% vs 9.4%; spending 56.9% vs 5.7%; quiet_growth 0% vs 30.2% | spending on offer 73.8% vs 52.8%; kingzone at stake -4: 60.0% vs 45.3% |
| spending | 136 / 50 | quiet_growth 0% vs 52.0%; swinging 2.9% vs 30.0%; seizing 1.5% vs 24.0% | the lean already spends 3.7% vs **24.0%**; kingzone -2: 35.3% vs 54.0%; kingzone -4: 54.4% vs 38.0% |
| swinging | 92 / 27 | quiet_growth 63.0% vs 11.1%; inviting_by_capture 5.4% vs 37.0%; spending 4.3% vs 33.3% | the lean already swings 9.8% vs **59.3%**; the lean makes quiet_growth 13.0% vs 51.9%; the lean costs kingzone 5.4% vs 29.6% |
| seizing | 63 / 17 | swinging 73.0% vs 5.9%; inviting_by_capture 3.2% vs 52.9%; spending 3.2% vs 41.2% | the lean already seizes 7.9% vs **41.2%**; kingzone -2: 47.6% vs 23.5% |
| inviting | 172 / 93 | quiet_growth 0% vs 37.6%; cover lost 31.4% vs 1.1% | inviting_by_capture on offer 91.9% vs 72.0%; the lean already invites 5.8% vs 17.2% |
| inviting_by_capture | 94 / 55 | waking 68.1% vs 0%; spending 54.3% vs 3.6%; quiet_growth 0% vs 36.4% | spending on offer 73.4% vs 52.7%; kingzone -4: 60.6% vs 41.8% |
| quiet_growth | 183 / 66 | inviting 0% vs 63.6%; inviting_by_capture 0% vs 36.4%; spending 0% vs 33.3% | the lean already grows quietly 4.9% vs **56.1%**; the lean costs plan_square 34.4% vs 69.7%; the lean costs kingzone 1.6% vs 28.8%; kingzone -2: 48.1% vs 25.8% |

1. **Two rival families.** Building (quiet_growth, swinging, seizing) and capturing / conceding (spending, waking, inviting,
   inviting_by_capture). Where strong's move captures, the building structures had to be prevented, and the reverse: "prevent" is
   mostly "the other family's move is the strong one here".
2. **The mind's lean predicts the flip.** Where the mind's default move already makes a structure, strong Leela usually does something
   else and the climb prevented it (swinging 59% vs 10%, quiet_growth 56% vs 5%, seizing 41% vs 8%, spending 24% vs 4%).
3. **King-zone stakes decide between the families.** Heavy (a move on offer could cost kingzone -4 or worse): the capture family a gain.
   Moderate (-2): the building family a gain. The lean costing king-zone territory: building prevented.

Built (the user, 2026-11-23, "build the king-zone pressure gerund and lean-family keying"):

- **`pressure_kingzone`** (structures.py, with `structures_read`): the squares next to the king the opponent presses, and those of them
  nothing else guards; states and thresholds mine: quiet (none pressed), pressed (1-2, all guarded), threatened (one exposed or 3+
  pressed), besieged (2+ exposed). Read from the world's own kingzone_<direction> regions; the transfer test reads it from the FEN with
  python-chess (it can differ at x-rays). Perceived, not territory (named `pressure_kingzone`, not `kingzone_*`, which give() reads as
  strategic territory).
- **Lean-family keys**: LK, the family the mind's default move makes (building, capturing, both, neither) and the pressure; ALK, the
  same with the structures on offer (A). LK: 13 keys over the 306 training finds, `lean:neither` (the default move makes no structure)
  in 251 of them; where the mind leans to a family, the learned configuration prevents that family and gains the other (lean building,
  pressed: swinging prevent, quiet_growth prevent_split, inviting gain_split). ALK: 131 keys. Transfer runs: traces/climb/transfer_lk,
  transfer_alk.

### 6.11 Forced or freely chosen (`forced_split.py`; the user: "how do you know that a strong Leela move wasn't forced?")

From strong Leela's own visits at each position (median share of its top move 0.60). Classes, my thresholds: in check (the mover's king
attacked); forced, top move 80%+ of the visits; clear, 40-80%; open choice, under 40%.

| class | positions | default | climb | climb adds | transfer net (held-out) | strong's move makes |
|---|---|---|---|---|---|---|
| in check | 263 | 57.0% | 76.4% | +19.4 | -3 (9/12) | quiet_growth 37%, inviting 35%, spending 16%, swinging 16% |
| forced | 627 | 18.7% | 47.0% | +28.4 | **+14** (32/18) | inviting 42%, inviting_by_capture 21%, spending 20%, waking 14% |
| clear | 917 | 9.2% | 34.0% | +24.9 | +9 (32/23) | inviting 40%, quiet_growth 16%, inviting_by_capture 16%, waking 13% |
| open choice | 725 | 9.5% | 30.9% | +21.4 | +4 (16/12) | inviting 29%, quiet_growth 18%, spending 7%, inviting_by_capture 7% |

- Check inflates the default (57%): without check and forced positions, the default is about 9% and the climb about 32%.
- The climb still adds +21 points in open-choice positions: per position, the vocabulary expresses strong Leela's judgement there too.
- The transfer lives mostly in forced positions (+14), the capture family's: how to handle tactical moments generalizes; quiet judgement
  (open choice +4, clear +9) generalizes weakly.
- A high visit share means strong Leela was sure, not that the move was forced: a clearly best quiet move counts as "forced" here. A
  second signal (a capture or threat pending) would separate them.

## 7. What's open

1. **The key search's winner on the odd games** (A or AB; AB already running) and a per-game significance test.
2. **When a structure is right**: the advice transfers where strong's move makes the structure; the key needs a reading, from the
   mind's perception, of when that move is the strong one.
3. **Endgame and open positions** need their own territory (keep the square plans); the mind can perceive the endgame (fewer pressers,
   fewer plans) without a label of mine.
4. **Register state** as a key group (held / contested / lost going in): not in the records yet.
5. **Listening**, after the territory is settled: how much the mind takes it in, trust earned from its own record.
6. **Long-range force**: the vocabulary is local pressing; bishops and open files are where it fails.

## 8. Files

| file | what |
|---|---|
| `intrinsic-motivation/leela_fit/LEELA_FIT.md` | the design, rulings, the first (finder-label) results |
| `intrinsic-motivation/leela_fit/gen.py`, `gerund_features.py`, `harvest.py`, `conjunctions.py`, `declined.py` | games, the mind's gerund readings, the harvest |
| `structures.py`, `check_structures.py` | the seven gerunds and their checks |
| `plansworld.py` (`structures_read`, `advice_territory`, `territory_off`, `family_of`, `give`) | the register side |
| `leela_climb.py` | trial, lean, guided climb, random search, perceived keys |
| `leela_positions.py` | runs on the Leela games: `--mode climb / random / transfer / evalplan` |
| `leela_transfer.py`, `key_search.py` | transfer configurations, the key search |
| `climb_report.py`, `structure_meaning.py`, `structure_transfer.py`, `structure_phase.py`, `structure_split.py` | the analyses |
| `trace_climb_gap.py`, `trace_climb_copy.py`, `check_climb_copy.py`, `trace_structures.py` | the traces behind the fixes |
| `traces/climb/{full,random,transfer2,transfer_ac,keysearch}` | the records |

## Appendix: the grids along the way

### A.1 The first transition harvest (`harvest.py` on `g2_b50.npz`, 1,184 disagreements; counts are told / contrary)

What weak's move does that strong's doesn't:

| transition | told / contrary |
|---|---|
| captures an opponent piece (`theirs:present=present>captured`) | 197 / 98 |
| wins material (`seat:material=even>up`) | 84 / 41 |
| a piece of its own becomes a target's sole presser by capture (`mine:unique=alone>owns`) | 131 / 70 |
| leaves an opponent piece hanging (`theirs:bearing=free>hanging`) | 176 / 116 |
| leaves its own piece hanging (`mine:bearing=pressed>hanging`) | 62 / 41 |

What strong's move does that weak's doesn't:

| transition | told / contrary |
|---|---|
| lets an opponent's hanging piece go free (`theirs:bearing=hanging>free`) | 45 / 23 |
| gives up castling rights (`seat:castling=rights>lost`) | 30 / 13 |
| takes its king out of danger (`mine:bearing=endangered>free`) | 8 / 1 |

(`seat:plan_square=unstoppable>stoppable` 512 / 378 and the other per-square plan states mostly cancel out.)

### A.2 What follows the declined capture (`declined.py`: 197 positions where weak's top move captures and strong's doesn't; strong / weak)

Force structures strong's move makes instead:

| transition | strong | weak |
|---|---|---|
| mine:exerting=idle>pressing | 71 | 23 |
| mine:unique=none>alone | 41 | 17 |
| theirs:bearing=pressed>free | 46 | 24 |
| theirs:exerting=pressing>idle | 63 | 43 |
| theirs:unique=alone>none | 43 | 24 |
| seat:dev=home>developed | 23 | 5 |
| mine:unique=alone>none | 15 | 0 |
| mine:unique=none>shared | 22 | 7 |
| mine:bearing=hanging>pressed | 49 | 38 |
| theirs:bearing=hanging>free | 13 | 6 |
| seat:castling=rights>lost | 6 | 0 |

Force structures weak's capture makes:

| transition | strong | weak |
|---|---|---|
| theirs:present=present>captured | 0 | 197 |
| theirs:bearing=pressed>absent | 0 | 135 |
| mine:unique=alone>owns | 0 | 123 |
| theirs:exerting=pressing>absent | 0 | 113 |
| theirs:exerting=idle>pressing | 25 | 115 |
| seat:material=even>up | 0 | 84 |
| theirs:bearing=free>pressed | 64 | 116 |
| theirs:unique=none>shared | 3 | 54 |
| theirs:unique=none>alone | 16 | 53 |
| mine:exerting=pressing>idle | 20 | 57 |

Potential force structures (the opponent's plans):

| transition | strong | weak |
|---|---|---|
| seat:plan_piece=none>stoppable | 66 | 143 |
| seat:plan_piece=stoppable>none | 81 | 136 |
| seat:plan_square=unstoppable>stoppable | 123 | 172 |
| seat:plan_outpost=stoppable>none | 74 | 107 |
| seat:plan_square=none>unstoppable | 1 | 23 |
| seat:plan_piece=unstoppable>stoppable | 7 | 18 |
| seat:plan_outpost=stoppable>unstoppable | 6 | 4 |
| seat:plan_square=unstoppable>none | 2 | 0 |

Read as advice:

| territory to gain | territory to prevent |
|---|---|
| your idle pieces start pressing | the opponent's idle pieces start pressing |
| you press a target alone | they gain targets they press alone |
| the opponent's pressing pieces go idle | new opponent plans on your pieces |
| they lose sole targets | squares becoming unstoppable for them |
| your hanging pieces become defended | your pressing pieces going idle |
| minor pieces develop | |

### A.3 The seven candidates in the disagreements (`conjunctions.py`, 1,184 positions; strong's and weak's top moves)

| conjunction | strong | weak | strong, all positions | any legal move |
|---|---|---|---|---|
| waking | 91 | 144 | 0.093 | 0.040 |
| spending | 76 | 97 | 0.122 | 0.026 |
| swinging | 92 | 91 | 0.067 | 0.032 |
| seizing | 56 | 60 | 0.039 | 0.021 |
| inviting | 417 | 441 | 0.343 | 0.379 |
| inviting by capture | 112 | 185 | 0.124 | 0.046 |
| quiet growth | 168 | 212 | 0.174 | 0.118 |

### A.4 The gap at game 0, half-move 20 (`trace_climb_gap.py`)

With quiet_growth gain_split and plan_square pushed down, before the leak fix (defense enters a bid at heat 0.5):

| move | level-0 bid | defense | felt by family | losses | regains |
|---|---|---|---|---|---|
| c3d1 | 3.69 | 2 | plan_outpost -1, struct +2 | plan_outpost_e7 | struct_inviting, struct_quiet_growth_1 |
| c3e2 | 3.69 | 2 | plan_outpost -1, struct +2 | plan_outpost_e7 | struct_inviting, struct_quiet_growth_1 |
| c1e3 | 3.69 | 2 | struct +1 | | struct_inviting |
| h2h4 | 3.19 | 1 | plan_square -1, struct +1 | plan_square_c5 | struct_inviting |
| **c1g5 (strong)** | 3.19 | 1 | cover -1, plan_square -1, struct +2 | cover_plan_piece_d4_and_plan_piece_e4, plan_square_c5 | struct_inviting, struct_quiet_growth_1 |

After the leak fix, with cover also pushed down:

| move | level-0 bid | defense |
|---|---|---|
| c2b3 | 3.69 | 2 (chosen, through an experiment) |
| **c1g5 (strong)** | **3.69** | **2** |
| g2g3 | 3.19 | 1 |
| e1g1 | 3.19 | 1 |

### A.5 The smoke tests (game 0)

Structures alone (first guided climb):

| half-move | strong | strong's move makes | default | lean | outcome | trials, time |
|---|---|---|---|---|---|---|
| 20 (W) | c1g5 | quiet_growth | g2g3 | level 0, -3.6 | saturated (quiet_growth gain) | 2, 17 s |
| 21 (B) | h7h6 | inviting | d6b4 | level 0, -6.1 | saturated (swinging prevent, inviting gain) | 4, 36 s |
| 22 (W) | g5h4 | none | g5e3 | level 0, -2.5 | unseparated | 1, 12 s |
| 23 (B) | d8c7 | none | d6b4 | level 0, -3.5 | saturated (swinging prevent) | 2, 21 s |

With families pushed down (per-family felt territory):

| half-move | strong | default lean | after the climb | kept |
|---|---|---|---|---|
| 20 (W) | c1g5 | level 0, -3.6 | level 0, -1.5 | quiet_growth gain, plan_square down |
| 21 (B) | h7h6 | level 0, -6.1 | level 0, -5.1 | swinging prevent, inviting gain, plan_square down |
| 22 (W) | g5h4 | level 0, -2.5 | level 1, -1.0 | plan_square down |
| 23 (B) | d8c7 | level 0, -3.5 | level 0, -2.5 | swinging prevent, plan_square down |

With the fixes and splits, half-moves 20-68 (49 positions):

| outcome | positions |
|---|---|
| strong's move played | 15 (31%) |
| by the default | 7 |
| after the climb | 8 |
| stuck | 21 |
| saturated | 13 |

Strong's move reached level 1 or higher at 30 of the 49; 5 trials and 82 s a position on average.

### A.6 The finder-label batch (`LEELA_FIT.md`, batch 1)

The first fit, in the finder's labels before the switch to the gerunds, is recorded in full in `intrinsic-motivation/leela_fit/
LEELA_FIT.md` ("Results", batch 1): the four fits' cross-entropies, the expectations against them, and the reach table.
