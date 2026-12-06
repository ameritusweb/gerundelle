# Sprouts: a Gerundelle mind learns Sprouts through territorial motivation

Plan, 2026-12-05. The user's words: "Sprouts!!!!!!" (a new domain). Everything else here is decided from the theory and the code,
each decision with its source (CLAUDE.md: decide from the theory and the code; port, don't reinvent). Where neither says anything,
the decision is named as mine, with the alternative, for the user to overrule.

**Before building, read:** this file; `E:/vscode/analogy/DRIFT.md` whole; `../civilization_v2/APPLYING_LESSONS.md`;
`../shared/WORLD_CONTRACT.md`; `../go/README.md` and `../go/goduel.py` (the two-player precedent: seats, territory as what the opponent
can't do); `../zodiac/battle.py` (the win owned from the start, the opponent's plan ladder); `../blockbreaker/world.py` and `run.py`
(the newest world built for the newest mind); `../tetris/world.py` (the three force layers); the site's Nim world
(`../site/play/bundle.txt`, app/nimworld.py: the one earlier impartial game, an older build with a placed want, so a precedent for its
objects, pile and outcome, not for its territory).

**Shared:** the mind is `shared/newest_mind.py`'s (`newest_params(extra={}, drop=CHESS_ONLY)`), nothing added; no shared mind code
touched; the world checked against `shared/WORLD_CONTRACT.md` and by `check_world.py`.

## 1. The game

Sprouts (Conway and Paterson, 1967): n spots on a sheet. A move draws a curve from one spot to another, or from a spot back to
itself, crossing nothing, and places a new spot on the curve. A spot has at most three lines (three *lives*); the new spot has one life
left. The player who cannot move loses (normal play). A game lasts at least 2n and at most 3n - 1 moves: each move uses two lives and
makes one. With s the spots left with a life at the end (survivors), the moves are 3n - s, so the whole fight is over parity. Known
(Applegate, Jacobson, Sleator 1991): the first player wins at n = 3, 4, 5 and loses at n = 1, 2, 6, 7. The game is impartial (both
players have the same moves) and a position decomposes into independent lands (regions joined by live spots) whose nimbers add
(Sprague-Grundy), so **exact ground truth is cheap**: for every position of a small game, who wins and which moves win.

Why it is new evidence (the user's evidence-first rule, 2026-11-19): no domain yet has an impartial game, a topological world (no
positions, no distances, only incidences), or exact ground truth for every decision (chess has Stockfish's verdict, told and approximate;
the maze and tetris have oracles for a route or a placement, not for every position's value).

## 2. The end point (APPLYING_LESSONS moment 1: at full size, first)

A mind that plays Sprouts as a person who understands it does: it takes the win when it is one move away, it learns that what matters is
who makes the last move, and it comes to tell apart the settlements that leave a survivor from those that don't, since that is what
turns the parity. Its understanding is checkable against exact ground truth: every lived "this move settled that region" true by
counterfactual; its splits on conditions the world has (a spot left clinging in the region it closes, a region it opens with lives on
both sides) and that the solver confirms separate winning moves from losing ones; its trust in its own predictions calibrated against its
record; the share of its moves that are winning moves (when one exists) rising with experience against a random mover and a
territory-off mind, seed by seed. Written up as README_v2 writes it: expectations before the run, seeds the unit, a sign test, nulls kept.
Not claimed: strength at large n (understandable play, not strongest).

## 3. The world (`game.py`, `world.py`, `match.py`; sources beside each decision)

| Decision | Source |
|---|---|
| **The engine (`game.py`) is the planar map itself:** a position is a set of regions; a region a set of boundaries; a boundary the cyclic walk of spot *visits* around it (a spot of degree d is visited max(1, d) times over all regions). A move joins two visits in one region: on different boundaries the boundaries merge (one region); on the same boundary the region divides and each other boundary of it goes to either side (every distribution a distinct move, as the game has it). Spots and regions are named in the order made, never reused | Applegate / Jacobson / Sleator's representation; Go's lesson on reused names |
| **Forces, no state machine:** a life is a potential force (a connection the spot can still make into a region it touches); a line is a force that holds (a boundary nothing crosses); a region is the space the forces can still act in. A move is a force crossing two reserves (two lives used) and raising one (the new spot's). A spot with no life left is spent: a dead opportunity (Go) | PHYSICS.md principle 1; go-design.md |
| **Every reading a doing**, the whole position perceived: `spot_<k>` budding (3 lives) / branching (2) / clinging (1) / spent (0); `region_<r>` open (a move can be made in it) / settled (none can, for good: a region's lives only fall and its boundary never gains a spot); `line_<j>` joining; `hand` holding (the mind's turn) / resting (Go's hand); `game` playing / won / lost (the Nim world's outcome, from the seat's side) | LESSONS_LEARNED sec. 1; go/world.py; nimworld.py |
| **The opponent's plan to leave the mind without a move**, `plan_stuck`: none / stoppable / unstoppable, read one reply forward from the legal moves (none: no move of the mind's leaves the opponent a reply after which the mind is stuck; stoppable: some do, some don't; unstoppable: every one does) | plansworld's plan ladder; zodiac's plan_weak; Go's `hanging` (the physics read one reply forward); the user: "defend, don't seek" (the mind's own winning tactic is the opponent's plan to stop it) |
| **Principle 0:** the push's slice changes the pushed region alone (open -> drawing); the slice after, everything the move did lands: lives used, the new spot, the region's children or its merged boundary, lines, the game, the plan. The opponent's move does the same two slices in the mind's seat, as another's (`others`) | PHYSICS.md principle 0; go/world.py act (the stone lands, then the loads are read); WORLD_CONTRACT sec. 3 (`others`: the world says who, as Go and chess do) |
| **Two seats, one game** (`match.py`): each player a seat on the shared game, the mind's seat reading `hand`, `game` and `plan_stuck` from its side; the opponent a seeded random legal mover (the baseline, chess v2's random Black) or a second mind (later, Go's league) | goduel.py (Duel, GoSeat); WORLD_CONTRACT sec. 2 (a world object per mind) |
| **Only legal pushes offered**, on the mind's turn with the game playing; a push is named by its force structure, relative (`join`/`loop`, the endpoints' lives, merge/split, the lives on each side after), and by the spots and distribution that make it one move (a placement keeps its point and adds its situation; the SOV generalizes) | the user, 2026-11-11 (Go's placement names); WORLD_CONTRACT sec. 1 (inv_id unique; no `_` in inv[2]) |
| **No narrated news; the world tells no cost**, names no value. The plan ladder and `game` are the rules' conditions read from the legal moves | WORLD_CONTRACT rules; the user, 2026-11-21: "the rules' conditions are always territory" |
| **The three force layers:** `push_predictions` (each push followed through its landing slice, relative: `spot+end_<doing>`, `spot+new_clinging`, `region+0_settled`, `game_won`, `plan_stuck_<level>`), `potential_effects` (what is certain from now: nothing between pushes, the game is still), `effects_after` (every fact the push's landing shows), `role_of`, `lived_rel` (the receipt in the form the prediction told) | tetris's three (the user, 2026-11-10/12); WORLD_CONTRACT sec. 4 |
| `reaches(inv)`: the two spots and the region the push's force acts in | Go's reaches; Params.reach_relations / reach_claims (on in the newest mind) |
| `potentials`: the work a push would do, two copies followed through the landing (the objects whose reading differs: spots, regions, lines, game) | maze v4's work (blockbreaker's `work()`); replacing the 3/2/1 scale DRIFT.md found carried |
| `horizon` 4 (the push, its landing, the reply, its landing), `gamma` 0.7 | Go's watch spans the other's answer; tetris's gamma |
| `still` True: nothing moves between the mind's pushes but the opponent's reply | nimworld.py |
| A finished game is set back in a slice of the world's own, nothing on offer while it does; the starter alternates game by game | blockbreaker's reform; Go's league (alternate colours) |

**My choices, named** (in the docstrings too): the doings' words; n = 3 spots to start (a first-player win in 6-8 moves; n = 2 and 4 as
later arms); the structure folded to roles end / new / region (tetris folds the fall; Go folds to p0 / presser / opportunity+d); the
distribution named by the boundaries sent to the far side; the sphere (no outer region: both sides of a dividing curve alike).

**Lessons applied (moment 3):** forces with three layers: yes. Doings, no news: yes. Principle 0: the region alone in the push's slice.
No cost told: the plan ladder and `game` are rule conditions, with the Go precedent (one reply forward) named and recorded in DRIFT.md as
Go's note was. Positions: none exist (topology only). Stepping-stone path: a win one move away is readable from the first game (the
push's own prediction `game_won`); parity two moves away needs a lived loss, which every lost game gives at n = 3. Choices named: yes.
Conservation asserted every slice: lives = 3n - moves made; visits of a spot = max(1, degree); a region's boundary count conserved on a
merge, split exactly on a division.

## 4. Territory (the key design step: what counts as territory)

| Decision | Source |
|---|---|
| **The win, owned from the start:** `own_prediction("potential:game_won")`; `push_predictions` names the pushes that bring it (the opponent left without a move) | zodiac/battle.py (as chess owns mate+0; the user, 2026-11-21: "the rules' conditions are always territory") |
| **The opponent's plan to leave the mind stuck**, `plan_stuck`: held at none, contested at stoppable, lost at unstoppable | plansworld.give's plan ladder; zodiac's plan_weak_<k>; the user: "defend, don't seek", "learns through failure" (a game lost is a lived loss) |
| **A region the mind's own move settled is the mind's for good** (held by reading only, `read_held`; never by claims): where nobody can move any more, by the mind's hand | tetris's cleared rows ("cleared blocks and rows ARE TERRITORY", the user 2026-11-11); go-design.md ("what the opponent can't do"); Go's opportunities held by reading only (the user, 2026-11-13) |
| **Open regions are the mind's to gain:** `regions_to_gain` the open regions, `gain_effects` a region settled (Params.world_gain_regions, on) | blockbreaker's standing bricks; chess v2's to-gain regions |
| Spots, lines, the hand, the game object and open regions: unclaimable (the space and the instruments) | tetris's cells and blocks; Go's points and stones; maze v4's body |
| No want is placed | REORG step 4; the Nim world's `WANT = "outcome_won"` is the older design and is not carried |

**The fork, named (mine, for the user).** In an impartial game nothing is one side's by what it holds: both players have the same moves,
and the only asymmetry is whose move settles what. So "settled by my own move" is my reading of Go's "what the opponent can't do"; it
leans the mind toward making the last move in each region, which is the game's whole point (the last move overall), and leaves parity
to be learned from lived losses through `plan_stuck`. The alternative I rejected: survivors (a spot left clinging alone) as territory,
since the first player wants an *even* number of them at n = 3 and the mind would want to make them; and "time territory" (cleancode's,
each move made while winning), since "winning" is the solver's answer and the world may not tell it. If the user's mapping differs, the
world's readings stay and only `run.give` changes.

**Lessons applied (moment 4):** every mechanism is a port (zodiac's owned win and plan ladder, tetris's for-good regions, chess v2's
to-gain regions, Go's read_held and seats); nothing in the world or the runner selects or values; no shared mind code; nothing added the
precedents don't carry.

## 5. The mind (`run.py`)

The newest mind (mind_today.json, the chess v4 app's 102 Params; `tool_use` and `dream_for_want` left out), nothing added. Temperament the
newest mind's. `self_noticed` is on: each mind has its own seat (WORLD_CONTRACT sec. 2).

## 6. Scale and cost

- n = 3: 3 + up to 8 spots, up to 8 lines, up to 9 regions, a hand and a game: under 30 objects. Legal moves 3-20 a position (measured in
  G). Games of 6-8 moves, 4 slices a move: 24-32 slices a game.
- Seconds per slice, memory per mind: **unknown until M**.
- The solver: n = 3 and 4 exact (measured in G); n = 5, 6 as far as it reaches in a minute (measured, else marked out of reach).

## 7. Steps (conditions, not outcomes)

| Step | What | Done when |
|---|---|---|
| **G** | `game.py` (the map, legal moves, the solver by lands and nimbers), `check_game.py` | visits = max(1, degree) and lives = 3n - moves on every position of 2,000 random games at n = 2-5; game length within [2n, 3n - 1]; the solver gives L, L, W, W, W for n = 1-5 (AJS) |
| **W** | `world.py`, `match.py`, `check_world.py` | Principle 0 at every push; every reading a doing; only legal pushes; every push_predictions effect lands at its slice and nothing of its kinds lands unpredicted (2,000 random moves); `plan_stuck` agrees with the legal moves two plies on; the seats one game every slice |
| **M** | `run.py`: the mind against a seeded random mover at n = 3, starters alternating; a short run, no predictions (a POC); the territory audit (the register dumped at start, middle, end) | nothing crashes over 40 games; the mind pushes; the record saved; cost measured |
| **I** | instruments: (a) `truth.py`: every decision against the solver (a winning move existed / was taken; the position's nimber; which moves win); (b) `trace_relations.py` (zodiac's / blockbreaker's, ported): each lived `causes` from a push by counterfactual on a copy of the game; (c) `trace_conditions.py`: each settled split against the solver's own separation of winning from losing moves | each runs on an M record |
| **E** | expectations written below after M (evidence-first), then 5 seeds x 3 arms (mind, noterritory, random) x N games (N from M's cost), a sign test | the expectations answered, held and failed, nulls kept |
| **S** | a viewer (a planar drawing of the map, the spots' lives, the regions) | later; not before E |

**Lessons applied (moment 2):** every step a condition (world, mind, instruments, scale); the phenomena (taking the win one move away,
learning parity, splitting settlements by the survivor left) are on the watch list, never rungs. Epistemic order: the first lesson is one
ply (a push's own `game_won`), the second two plies (a lived loss through `plan_stuck`), the third a condition on settlements; each
testable given the one before. Provenance across time: receipts in relative form (`region+0_settled`, `game_won`) carry across games.
Cost over time: measured in M; the record and the pool are what grow.

## 8. Watch list (traced if they appear, never built)

- the win taken whenever it is one move away (the owned prediction's want);
- a lost game traced back through its reasons to the settlement that turned the parity (lived_loss_lessons, reasons_back);
- a split on a settlement by the survivor it leaves (`spot+end_clinging` in a settled region), and whether the solver agrees it separates
  winning from losing moves;
- wants for settling regions crowding out the win (the fork in sec. 4);
- the mind idling on its turn (no push wins), and which territory would move it.

## G and W, done (2026-12-05; `check_game.py`, `check_world.py`, results in runs/check_world_2000.txt)

- **Engine:** invariants (lives = 3n - moves made; a spot's visits = max(1, degree); every end position settled, every survivor with one life)
  held on every move of 2,000 random games at n = 2-5; lengths within [2n, 3n - 1] (n = 3: 6-8); legal moves per position 1-29 at n = 3
  (mean 9.8), 1-73 at n = 4, 1-143 at n = 5. The solver gives nimber 0, 0, 1, 1 for n = 1-4 (the first player loses, loses, wins,
  wins: as AJS), n = 3 in 0.4 s and n = 4 in 51 s; **n = 5 did not finish in ten minutes** (out of reach as built; ground truth is for
  n <= 4). A plain minimax with no lands or canonical key agreed with it on 300 random positions at n = 2-3 (`_plain_check.py`).
- **Two solver bugs found by that comparison, fixed:** the land key did not name each label's lives (two lands alike in shape with other
  lives shared a key), and a merge's result was dropped from a land's value (the region keeps its id on a merge; the code removed it as if
  divided), which made n = 2 read as a first-player win. Also my first canonical cycle reversed each boundary alone; the reflection is now
  taken over the whole land at once.
- **World (random pushes from its own invitations against a random mover):** 2,000 pushes at n = 3 (567 games) and 300 each at n = 2 and
  4: every reading a doing; Principle 0 at every push (the pushed region alone reads drawing) and at every push of the opponent's; one push
  offered per legal move; every push_predictions effect landed at its slice (11,698 at n = 3) and nothing of its kinds landed unpredicted;
  effects_after equal to the landing; lived_rel gave every landing fact the form the prediction told; plan_stuck agreed with the legal
  moves at every check; others on the opponent's slices only; starters alternate.
- **Found by the checks, fixed in the world:** the push's slice showed the landing (read from the position already applied; now the shown
  state is last slice's with the region drawing, Go's landing); two moves differing only in the boundary sent across shared a name ("0" for
  none and for boundary 0); a region an endpoint also touches, settled by the life it used, landed unpredicted (now `region+1_settled`).
- **Seen in the random baseline (runs/m1_random_s0):** at n = 3 random against random, the starter wins 19 of 20 games (random play
  mostly runs 7 moves); so "games won as the starter" measures little at n = 3, and the record's measure is the winning move taken when
  one existed (random: 69 of 104) and the games won as the second player (random: 3 of 20).

## M, read (2026-12-05; runs/m1_*, runs/m2_*; `analyze.py`, `trace_relations.py`)

**What the mind achieved** (seed 0, 40 games at n = 3 against a random mover, starters alternating; runs/m2_s0 with the switch below):
it won 34 of 40, and **as the second player 19 of 20**, where random play wins 3 of 20 and the territory-off mind 14 of 20. Of its
decisions where a winning move existed it took one in 86 of 115 (0.75; random 69 of 104, 0.66; territory off 68 of 115, 0.59), by
quarter 19/26, 23/32, 22/30, 22/27. Wants formed for the owned win (`potential:game_won`, 19 set, 3 met) and for regions settling
(`region_<r>_settled`). As the starter it won 15 of 20 against random play's 19 of 20: at n = 3 random play as the starter nearly always
wins (the games run 7 moves), so the mind's losses as starter are the one place it does worse than chance; to be traced (watch list).
Cost: 100 s for 665 slices (0.15 s a slice); pool 326; 56,817 relations after 40 games (what grows: to be measured over E).

**Instruments, and what they found, fixed in the runner (no shared code):**
- `trace_relations.py` (20 games, m1's mind): 620 lived causes relations from pushes, 373 true by counterfactual and **247 the reply's**:
  the opponent's region drawing, written as the mind's push's effect (the watch spans the reply; the world says who moved, but the mind
  did not read it). The user's switch for exactly this, `others_not_caused` (zodiac, 2026-11-22/23: another's doing is not the watched
  push's effect), is not in the chess app's set because chess routes the other side's slice through NEWS_IN_WATCH; on here (run.build),
  as in every world that says who moved what. With it: **350 of 350 true** (117 on regions, 135 on spots, 15 on the game, 10 on the plan).
- `analyze.py`: the record against the solver per decision and per quarter.

**Found, a shared-mind defect (to fix behind a switch, suite before and after; DRIFT.md):** no push prediction ever stood. The world's
push_predictions name every landing effect (72 at the start), the prediction SOVs form (11), but `SovAgent.force_predict` looks for the
push made at `t - 1` in `did_log`, which logs the push at the clock value the next tick's force_predict reads as `t` (the mind's clock
advances inside the tick between force_predict and the push's watch), and the tick after that the list of predicted pushes has been
rebuilt empty (nothing on offer on the landing slice). So `predicted` stayed empty, `prediction_answers` empty, and the owned win's
want was met only through the lived landing (`relative_wants_met`). Tetris, blockbreaker and Go answered their predictions through
`potential_effects` (the piece falling, the ball in flight, the stone's loads), which this still world has none of; the push path
seems never to have fired anywhere. Probes: a wrapper on force_predict and stand_prediction (this session, not kept).

**The starter's losses, traced** (runs/m2_s0/decisions.jsonl; 5 lost as starter, 1 as second): in every lost game as starter the first
move was the winning join (join33_merge_7, 19 of 20 first moves), and the second move, made while a want to settle a region was held
(`region_<r>_settled`, the gain the to-gain mapping offers), was a dividing move that leaves a one-life side settled (loop22_split_1v6,
join11_split_1v5) and is not among the 5-8 winning moves of 12-18. From there the position's nim-sum was 0 and the random mover kept
it. So the fork of sec. 4 shows its cost at once: the want for a settled region pulls toward divisions that make a survivor, which
turns the parity against the mover. The lesson the game offers is two plies deep (the loss arrives at the game's end, 2-3 moves later),
which is where `plan_stuck` going unstoppable and the lived loss of the win should reach the decision (lived_loss_lessons, reasons_back);
whether they do is E's question, not something to patch. **For the user:** whether regions settled are territory at all here.
- `trace_conditions.py` (40 games): **no split formed** in the meta layer. Each push is its own concept (named by its spots, visits and
  distribution, Go's point-and-situation naming), and at n = 3 a given spot-and-distribution move comes round rarely across games (spot
  names never repeat), so no push concept gathers outcomes both ways. Go met the same: "decisions are spread thin". What the SOV has to
  generalize over is the structural part of the name (join33_merge_7, loop22_split_1v6); whether Abstract does is E's question. The
  alternative, naming a push by its structure alone (one concept per structure), would let conflations form but drops what makes a push
  one move; for the user.

## The split fix, built (2026-12-05; the user: "build all three")

A split needs a concept that recurs, a situation that recurs, and an outcome that reaches the decision; the world as first built denied
all three (every object new each game; the loss two or three moves after the decisive push). Built:

1. **Structural push names** (`world.py` push_name / inv_of / offered / alike; backup `world.py.before_structural_names`): the push's name
   is its relative force structure alone (join33_merge_7, loop22_split_1v6); the spots joined are the object pushed, as Go's placement
   keeps its point; the inv's doing is the endpoints' lives. Which boundaries went to which side is not in the push: legal moves alike
   in structure and spots are one offer, the first made. **Measured** (check_world, 400 positions pushed in): 1,200 legal moves hidden
   behind alike offers, about 3 of 10 a position (the distribution variants). run.py's record judges the move actually made
   (`chosen_winning`) and counts offers hiding both winning and losing moves (`ambiguous`).
2. **Recurring situation** (world.py): settled regions read sealed (no life inside) or sheltering (a life inside), and three sums the mind
   could only reach by adding up, each its own gerund (the user's rule): lives holding<L>, survivors surviving<k>, regions opening<k>.
   Perceived, so a boundary can name them; **never predicted** (the first smoke run owned and wanted potential:lives_holding6, a counted
   state, against clean code's law; push_predictions and potential_effects now skip the sums). A beside-region whose sheltered life is
   spent reads region+1 in predictions (found by check_world).
3. **The want-dream** (`dream_sprouts.py`, run.py's SproutsAgent.perceive; cognitivechess_v2/dream.py's dream_for_want ported onto the
   seat's copies): on the mind's move with a want held, each push on offer not already known to bring the want is played on a copy,
   then the reply in their shoes (the push the mind's own record funds most toward the win from the opponent's side: the structural
   names make its knowledge apply to the opponent's pushes), and what shows is read, with the copy's own one-ply prediction of the win
   added; a push the dream saw bring the want is told, as self-talk, cashed or withdrawn when the real push answers. `dream_for_want`
   stays on from the newest mind (its own dreamer: newest_mind.py's rule); `--arm nodream` turns it off.

**Shared mind code, one switch** (`Params.stand_made_push`, off by default; backups `molecules.py.before_stand_made_push`,
`sov_agent.py.before_stand_made_push`; suite before runs/suite_before_stand.txt 72/80, 2 pending; after 72/80, 2 pending, the same PASS/FAIL lines, runs/suite_after_stand.txt):
the push just made is found in did_log at this tick's clock, so what the forces predicted for it stands. On in run.build. Checked: 83
predictions stood and were answered in 4 games (all confirmed), where before there were none.

**Seen in the smoke runs, not changed:** wants form on `potential:region+0_open` (a new open region after a merge, a predicted effect the
mind owns): wanting the game to go on. Noted for the user with the fork of sec. 4.

Runs launched (seed 0, 40 games, n = 3): runs/m3_s0 (mind), m3_nodream_s0, m3_noterr_s0, m3_random_s0; traces runs/relations_s0_v3.txt,
conditions_s0_v3.txt. No predictions: these are fixes and a rebuild (results below when read).

### Rebuilt world, arms read so far (runs/m3_noterr_s0, m3_random_s0; the mind arms still running)

- Territory off: 30 of 40 (as starter 16, as second 14); winning move taken when one existed 96 of 109 (0.88) against random's 62 of 98
  (0.63). Its first move is the winning join 29 of 30 times (random: 10 of 19): with structural names the merge is one offer among 5-7
  and its activation (the work it does) wins; nothing here is chosen for a want (none form). Offers per position 5.2 for 8.6 legal
  moves; 6 of 136 decisions had an offer hiding both winning and losing moves; the move made was never a losing one behind a winning
  offer. Random: 7 of 142 ambiguous, 1 such move.
- The suite after the shared switch: in progress (T65 passed; T8x running).

### Rebuilt world, the mind arms read (runs/m3_s0, m3_nodream_s0, relations_s0_v3.txt, conditions_s0_v3/v4.txt)

- **What the mind achieved:** 33 of 40 (as starter 17 of 20, as second 16 of 20); winning move taken when one existed 102 of 116 (0.88;
  before the rebuild 0.75, random 0.63); by quarter 27/33, 25/27, 29/31, 21/25. 919 predictions stood and all were confirmed. Wants:
  potential:region+0_sheltering 25, potential:game_won 24, region+0_open 10, region+1_sheltering 10. **The dream arm and the no-dream
  arm were the same run** (identical games, 157 s against 81 s): the dream told nothing in 85 dreams.
- **Lived relations:** 496 of 496 true by counterfactual (121 on regions, 131 on spots, 16 on the game, 8 on the plan).
- **Splits: 7 formed** (none before the rebuild), all on sub-want molecules, and their boundaries name the recurring facts the rebuild
  gave: `lives_holding6`, `lives_holding9`, `mine?potential_region+0_open`. Against the solver: too few judgeable cases yet (a sub-want's
  cases are the decisions made for it while the tag held: 0-17 a side). Nothing false, nothing confirmed.
- **The dream traced and fixed twice (dream_sprouts.py; probes this session):** (1) it read the copy's facts as plain states while the
  mind's wants are potentials (potential:game_won), so "the want brought" could never match; now what the copy's own forces predict one
  ply on after the reply is added in potential form; (2) its told edges were answered against the push's lived names, which are plain
  states too, so none could be cashed; now they are answered on the mind's next turn, after the reply, in the same potential form.
  Ten games after both: 30 told edges, 3 cashed (potential:region+0_open), 0 refused. runs/m4_s0 (the mind with the working dream, 40
  games) and conditions_s0_v5.txt launched.

### The mind with the working dream (runs/m4_s0, conditions_s0_v5.txt; 2026-12-05)

Identical games to the arm without the dream (33 of 40; 102 of 116 winning moves; the same 647 slices): the dream dreamed 85 times
(404 pushes), told 9 edges that were cashed and 1 refused, and none of it reached a decision in 40 games. The 7 splits are the same
seven, on sub-wants, naming lives_holding6 / lives_holding9 / mine?potential_region+0_open; still too few judgeable cases against the
solver (yes 0-1, no 0-17). Cost 70 s for 647 slices (0.11 s a slice).

**State of the split fix:** concepts recur (structural names), situations recur (seven splits name the sums), outcomes still do not
reach the decisive push: the dream's told edges name potentials one reply on, cashed when the forces still predict them, and the loss
at the game's end is not yet written against the division that caused it. What would carry it: the pursuit's loss traced back through
its moves (lived_loss_lessons / reasons_back, on in the newest mind) needs a prediction that touched the lost region at the decisive
move; the dream's told edge to potential:game_won is that prediction when the dream reaches the end, which at n = 3 needs the dream
to look one move further than it does (move, reply, the forces' one ply). **Not built:** a deeper dream is the next thing to decide,
with the user's word on the territory fork (sec. 4), since the wants that drive the divisions (potential:region+0_sheltering, 25 of the
wants set) come from that mapping.

## Territory decided from the theory (2026-12-05; the user: "what follows or is consistent with the theory???")

**The rules' conditions alone are territory:** the win, owned from the start, and the opponent's plan to leave the mind without a move.
A region settled by the mind's move is no one's (the opponent cannot act there, nor can the mind): the first mapping was my proxy for the
drive, kept as the arm `--arm settled`. And **potential effects are gains or losses of ownership, never every change** (tetris's rule,
zodiac's record): first every landing fact was predicted, so every one was owned and wanted (with the settled gains off, runs/m5_s0 still
set 21 wants for potential:region+0_sheltering, from the predictions alone); now push_predictions and potential_effects report the game and
the plan only (and the regions under the settled arm); effects_after keeps every fact for the stakes. `world.settled_gains`,
`Seat.predicted`, run.build's arm; check_world adjusted (44 predicted effects in 200 pushes, all landed, nothing unpredicted).

**Read (seed 0, 40 games, n = 3; runs/m6_*):**

| Arm | Won (starter / second) | Winning move taken when one existed | by quarter |
|---|---|---|---|
| the theory's mapping, dream on (m6_s0) | 35 (19 / 16) | 117 of 129 (0.91) | 26/32, 32/33, 32/32, 27/32 |
| the same, dream off (m6_nodream_s0) | 36 (19 / 17) | 116 of 127 (0.91) | 26/32, 31/33, 32/32, 27/30 |
| the settled mapping (m6_settled_s0) | 32 (16 / 16) | 93 of 116 (0.80) | 29/35, 27/31, 17/25, 20/25 |
| random (m3_random_s0) | 22 (19 / 3) | 62 of 98 (0.63) | |

Wants under the theory's mapping: potential:game_won (10-21) and plan_stuck_none (4); nothing else. Relations 22,046 (31,212 under the
settled arm, 50,120 before the gains-only correction). The dream arm and the no-dream arm differ by one game. One seed: E decides.

## E: expectations (written 2026-12-05 before E ran; evidence-first, this domain gives new evidence)

Seeds 0-4 are the unit (the random opponent's seed; the mind is deterministic under PYTHONHASHSEED=0, so its games differ by the
opponent's), five arms (mind: the theory's mapping with the dream; nodream; settled; noterritory: Params.territory False; random), 40
games each at n = 3, arms compared seed by seed, exact sign test, nulls kept. Numbers from seed 0 are the only measurements in hand.

- **E1 (the drive at work).** Winning move taken when one existed: the mind above random in 5 of 5 seeds (seed 0: 0.91 against 0.63),
  and games won as the second player above random's in 5 of 5 (seed 0: 16 against 3 of 20).
- **E2 (understanding against ground truth).** Lived causes relations from pushes true by counterfactual: at least 99% in every seed
  (seed 0: 496 of 496 on the rebuilt world); every false one traced to its cause.
- **E3 (the mapping is load-bearing).** The theory's mapping above the settled mapping on the winning-move share in at least 4 of 5
  seeds (seed 0: 0.91 against 0.80), and above territory off in at least 4 of 5 (unknown: territory off scored 0.88 on the earlier world;
  tetris's null is the prior, blockbreaker's "the want carries the plan" the counter-prior).
- **E4 (discernment).** Splits form naming the sums (lives_holding<k>, survivors, regions) in at least 4 of 5 seeds (seed 0: 7, all on
  sub-wants); of the splits with two or more solver-judged cases a side, the share whose boundary separates winning from losing moves
  is unknown; each that fails is traced.
- **E5 (learning within the run).** The winning-move share over games 11-40 above games 1-10 in at least 4 of 5 seeds (seed 0: 0.94
  against 0.81). Weak evidence at best: the shares are near the ceiling.
- **E6 (the dream, a null expected).** The dream arm and the no-dream arm within one game and 0.03 of each other at n = 3 (seed 0: one
  game apart); the dream's told edges cashed in every seed (seed 0: 9 cashed, 1 refused). The dream's reach is one reply plus the forces'
  ply, and the measured games end in 6-8 moves: whether it ever decides a move at n = 3 is what this answers.

**The run:** runs/e1/<arm>_s<seed>/ (summary.json, decisions.jsonl), launched 2026-12-05 after these lines were written; `analyze.py`
answers E1, E3, E5, E6; `trace_relations.py <seed> 20` E2 (runs/e1/relations_s<seed>.txt); `trace_conditions.py <seed> 40` E4
(runs/e1/conditions_s<seed>.txt).

## E, read (2026-12-05; runs/e1, 5 seeds x 5 arms x 40 games at n = 3; `analyze_e.py runs/e1`)

**What the minds achieved.** Every seed of the theory's mapping won 33-35 of 40 against the random mover and 13-16 of 20 as the second
player, where random play wins 2-4; it took a winning move in 0.85-0.91 of the decisions where one existed (random 0.54-0.70), and its
share rose from games 1-10 to games 11-40 in every seed.

| | won (of 40) | won as second (of 20) | winning move taken when one existed |
|---|---|---|---|
| the theory's mapping (mind) | 35, 33, 33, 34, 33 | 16, 15, 14, 16, 13 | 0.91, 0.87, 0.85, 0.90, 0.90 |
| the same, dream off | 36, 31, 33, 34, 33 | 17, 12, 14, 16, 14 | 0.91, 0.87, 0.85, 0.89, 0.85 |
| the settled-region mapping | 32, 34, 31, 35, 37 | 16, 17, 15, 18, 18 | 0.80, 0.85, 0.86, 0.82, 0.80 |
| territory off | 29, 30, 26, 26, 32 | 13, 13, 12, 13, 17 | 0.78, 0.83, 0.74, 0.75, 0.78 |
| random | 22, 20, 21, 16, 19 | 3, 4, 4, 2, 2 | 0.63, 0.54, 0.70, 0.59, 0.64 |

| Expectation | Result |
|---|---|
| **E1** winning-move share and games won as second, mind > random, 5 of 5 | **Held, 5 of 5 on both** (p = 0.062, the floor five seeds allow) |
| **E2** lived causes relations true by counterfactual, >= 99% | **Held: 2,490 of 2,490** over the five seeds (501, 491, 492, 498, 508), none false |
| **E3** the theory's mapping > the settled mapping on the share, >= 4 of 5; > territory off, >= 4 of 5 | **Share: held, 4 of 5 against settled** (0.91/0.80, 0.87/0.85, 0.85/0.86, 0.90/0.82, 0.90/0.80; p = 0.375) **and 5 of 5 against territory off** (p = 0.062). **Games won against the settled arm: not held, 2 of 5** (35/32, 33/34, 33/31, 34/35, 33/37): the settled mapping wins more games as the second player (15-18 against 13-16) while taking fewer winning moves. Against territory off, games won 5 of 5 |
| **E4** splits naming the sums in >= 4 of 5 seeds | **Not held: 0 splits in every seed.** The seven splits of M were on the settled mapping's sub-wants (potential:region+0_sheltering and the like); the theory's mapping holds two regions, so few wants, few sub-wants, and no concept gathers outcomes both ways. Nothing to judge against the solver |
| **E5** share over games 11-40 > games 1-10, >= 4 of 5 | **Held, 5 of 5** (0.81 -> 0.94, 0.85 -> 0.88, 0.78 -> 0.88, 0.88 -> 0.91, 0.88 -> 0.90); near the ceiling, weak as written |
| **E6** dream and no-dream within one game and 0.03 | **Held as a null:** games 35/36, 33/31, 33/33, 34/34, 33/33 (one seed two apart); shares within 0.05 (0.90/0.85 on seed 4). Told edges cashed 0-1 a seed, refused 1-4: the dream reaches no decision at n = 3 |

**Reading.** The drive from the rules' conditions alone is load-bearing for the move chosen (E1, E3 share, E5) and its relations are
exactly true (E2). Two things it does not give: a game-count edge over the settled mapping as the second player (E3, games won), and
any conflation at all (E4): with two regions the register's outcomes are nearly all one way, so the meta layer has nothing to split and
the parity lesson has no concept to land on. The settled mapping's wants made the sub-want concepts that did split (M: seven, naming the
sums), at the cost of worse moves. What the theory says about that is open: wants that are not territory made the record that discernment
needs. **For the user.** Not claimed: strength (understandable play, not strongest); n = 4 and beyond unmeasured. Cost: 40 games 70-320 s
a run with 25 processes sharing the machine.

## After E: the two open issues, built (2026-12-05; the user: "did you come up with a way to fix the open issues?")

1. **Push ids that recur** (`world.py` inv_of; backup `world.py.before_hand_object`): the object pushed is the hand (Go's pass pushes the
   hand, Nim's take the pile); the spots are the push's reach. With the spots in the id no push id ever came round twice, so the meta
   layer had no push to conflate (E4). **Measured:** 1,793 legal moves hidden behind alike offers over 300 positions (about 6 of 10 a
   position: moves alike in structure now collapse whatever their spots); the record's `ambiguous` counts the offers that hide both kinds.
2. **The dream's lines as commitments** (dream_sprouts.py, run.py SproutsAgent.force_predict; `commit_facts_now` on, the user's zodiac
   switch): a dream for the win that sees, after the reply in their shoes, a push the copy's forces predict wins, keeps the line (this
   push, that push) for the position; force_predict offers it as a sequence (`sequence_predicted`, due 6 slices) that commit_offers turns
   into a commit; made, it waits for its turn (commit_waits_turn), dissolves if the reply is not the expected one (commit_on_track: the
   forces no longer predict the win along what is left), and is answered where the game's outcome lands, so the line's first push gets an
   outcome both ways in the situation of its last push. The user's commit design in its two-player form (DRIFT.md "Commit", noted for chess).

**Traced at once (probe, 20 games):** the want for the win is held almost only when a direct win is on offer (15 of 25 want-slices at the
last move; 3 at the first), so the dream for it runs at the first move, where the win is five plies off and no line exists, or at the
last, where the forces already predict it. Mid-game the mind holds no want (its two regions are held and unthreatened until plan_stuck
turns stoppable), so the lines mechanism has nothing to work from at n = 3. By the theory that is as it should be: a want arises from an
open slot, and the mid-game pull is the plan's defense and the lived relations on recurring pushes, not a want for a win out of reach.
What the recurring ids give instead: a push conflated within 6 games (1 split; 0 in 40 before). runs/m7_s0 and conditions_s0_v7.txt running.

### Recurring push ids, read (runs/m7_s0 stalled at game 13; m8_s0 with the forfeit; m9_s0 with the sums in the name)

- **The stall (m7):** with recurring ids the one push on offer sat settled in storage (Mind.present: a finished thought stays stored until
  something needs or questions it), nothing was wanted, and the mind idled for good. The rules' answer: a turn never taken is forfeit
  (`Seat.IDLE_CAP` 12 slices on offer, my number; Go's turn passes after 6). One forfeit in 40 games after it.
- **Play fell: 21 of 40 (as second 5 of 20), winning move 0.73 (m8), against 35 and 0.91 with ids that never recurred.** Not the hiding:
  the record shows every position with a winning legal move had a winning offer, and the move made never lost behind a winning alike
  (0 of 139). The cause is what recurrence does inside the mind: a push made and finished settles into storage and comes back only when a
  want needs it; with two held, unthreatened regions nothing is wanted mid-game, so the mind chooses among the pushes not yet settled,
  which is to say the ones it has least made. The earlier 0.91 was not understanding either: every push was new each game, and the
  activation (the work a push does: a winning or settling push changes the most objects) decided. Both are what a mind with no mid-game
  want does.
- **Splits: 4 (m8), on a push (join11_split_1v1), on recurring facts (survivors_surviving0, lives_holding3, lives_holding5), each with
  15-34 solver-judged cases a side; none separates winning from losing moves** (both sides 0.88-1.00 winning): the push is a winning one
  nearly always, and the splits are about its modes, not its worth. First judgeable splits in the domain.
- **Tried and taken out:** the sums a push brings in its name (m9: 23 of 40, 0.70, 7 splits all with too few cases). Names recur less and
  nothing was gained. Reverted to the structure alone.

**Where this leaves the domain (for the user).** The mind's drive mid-game is the open question in the theory's own terms: with the rules'
conditions alone as territory it wants nothing between the first move and a win in sight, so it neither dreams for the win nor needs the
pushes it has settled. The earlier mapping (regions settled by its move) supplied a want and lost games to it. What territory a Sprouts
player holds mid-game, the thing a person maps the game onto, is not derived yet: candidates are the lands (a region joined to no other
by a live spot: whether the mind will make the last move in it is a prediction it could own, as the win is owned) and nothing else I can
source. Measured so far and kept: the solver's ground truth, 100% true lived relations in every arm, the E table.

## The mid-game pull, decided from the theory (2026-12-05; the user: "what follows or is consistent with the theory?")

Chess's three pulls are the win condition, forced mates and being up. The win Sprouts owns from the start; being up has no honest reading
in an impartial game; forced mates in chess are not wanted toward but **read by a tool the mind asks**, told, standing as its predictions,
the mind deciding when to ask and how far to trust by its own record (the user, 2026-11-13: "use 'tool use'"; "told of course"; "it just
costs time"; and the boundary: Stockfish deciding moves crosses the line, a tool answering a question does not). Sprouts has an exact tool
beside the world: the solver. **Built** (`sprouts_tool.py`, chess v2's and warpchess's MindTool ported; run.build keeps tool_use from the
newest mind and attaches the tool; `--arm notool`): asked about a push on offer, whether it wins with correct play after it (the position
it leaves has nim-sum 0), told as "<push> causes potential:game_won" and stood as a prediction of the win due by the game's end; asked
about the win's region (the ownership question), the same for every winning push on offer; a push that does not win gets nothing told
(chess's reading); never a value or a choice. Cost: the lands solved, 50 a slice (my number); from the table, one slice.

What this is meant to supply: a told push toward the win mid-game, so the want for the win forms, the settled pushes are needed again and
come back from storage, and the dream has a want to work from; and a record of told answers against lived outcomes for the mind's trust in
the tool to calibrate on (README_v2's claim, with an exact tool). Not territory: the lands, settled regions and survivors stay no one's.

Smoke (6 games): 3 asks, 1 told, 8 predictions confirmed, 3 splits. **Seen, to trace:** sub-wants on the sums (`lives_holding3`,
`all:lives_holding3&regions_opening2`) formed as conditions (condition_subwants); a counted state as a means is against clean code's law
(neither counted states nor counted changes are territory); the guard in own_prediction covers predictions only. runs/m10_s0 (tool),
m10_notool_s0, conditions_s0_v10.txt running.

### The tool, read (runs/m10_s0 against m10_notool_s0; conditions_s0_v10.txt; seed 0, 40 games)

**What the mind achieved:** with the tool 25 of 40 (as starter 19 of 20) against 21 without; winning move taken when one existed 76 of 99
(0.77) against 69 of 95 (0.73); **by quarter 16/25, 18/23, 22/29, 20/22 (0.64 -> 0.91)**, where without the tool the quarters stay flat
(0.73, 0.52, 0.87, 0.78). It asked 7 times in 40 games (3 answers told, each one slice), stood 42 predictions, all confirmed, and **made
3 commitments, all of which came** (the first commitments in the domain). 7 splits on pushes, on recurring facts (lives_holding3,
lives_holding4, lives_holding5); the two judgeable ones don't separate winning from losing (the push wins either way). One forfeit without
the tool, none with it. One seed: E2 below decides.

**Seen, to trace before E2 is read:** sub-wants on counted states (lives_holding3, regions_opening2, all:lives_holding3&regions_opening2)
in both arms, one each.

## E2: expectations (written 2026-12-05 before E2 ran)

Seeds 0-4, arms mind (the tool, the dream, recurring ids, the forfeit), notool, random; 40 games at n = 3; compared seed by seed, exact
sign test. Numbers from seed 0 only.
- **E2-1 (the tool's told answers reach the move).** Winning-move share, mind above notool in at least 3 of 5 seeds (seed 0: 0.77 against
  0.73, a small gap: a null is possible and would say the asks are too few); mind above random in 5 of 5.
- **E2-2 (learning within the run, the tool's answers accumulating as told relations on recurring pushes).** The share over games 21-40
  above games 1-20 in at least 4 of 5 seeds for the mind (seed 0: 0.71 -> 0.82); for notool, unknown.
- **E2-3 (the tool is exact):** every prediction stood from a told answer confirmed; every commitment made comes or dissolves on an
  unexpected reply, none rejected (seed 0: 3 of 3 came).
- **E2-4 (relations):** lived causes relations true by counterfactual, at least 99% (every arm so far 100%).
- **E2-5 (discernment):** splits on pushes naming recurring facts in 5 of 5 seeds; of those with two or more solver-judged cases a side,
  the share separating winning from losing moves is unknown (seed 0: 0 of 2).
- **E2-6 (asks):** 3-12 asks a run; the mind's trust in told answers is not measured here (no challenge yet).
The run: runs/e2/<arm>_s<seed>/; analyze_e.py runs/e2 (E2-1, E2-2); trace_conditions.py per seed (E2-5); trace_relations.py (E2-4).

**The counted sub-wants, traced** (probe, seed 0, slice 83): the goal `plan_stuck_none` (the plan defended) had a known way, a push
whose way's needs are the whole situation it was made in (`affords_chain` with `ways_whole`: a way's needs are the board as it stood,
Go's note; the user there: "Not now"), and the needs included `lives_holding3` and `regions_opening2`, perceived facts, so the whole became
the sub-want `all:lives_holding3&regions_opening2`. A means-condition read from the situation, not a counted state wanted as an end: the
sums are perceived, so they enter ways as any fact does. Left as it is, under Go's precedent; named for the user (whether the sums should be
kept out of ways as they are kept out of predictions).

## E2, read (2026-12-05; runs/e2, 5 seeds x mind / notool / random x 40 games at n = 3; `analyze_e.py runs/e2`)

**What the minds achieved.** Every seed of the full mind (the tool, the dream, recurring push ids, the forfeit) won 24-28 of 40 against the
random mover and 6-10 of 20 as the second player (random 1-5), took a winning move in 0.73-0.83 of the decisions where one existed
(random 0.62-0.66), **and its share rose from the first half of the run to the second in every seed** (0.71 -> 0.82, 0.79 -> 0.86,
0.65 -> 0.89, 0.71 -> 0.75, 0.75 -> 0.85). It asked the tool 5-7 times a run, every prediction it stood came true (34-42 a run), and of 9
commitments made 8 came and 1 dissolved on an unexpected reply. One split, in seed 2, names a boundary the solver confirms:
`join11_split_1v3` is the winning push when `regions_opening2` holds (5 of 5) and the losing one when it does not (0 of 2): the first
discernment in the domain checked true against ground truth, on a recurring sum, small as it is.

| | won | as second | share | share, games 1-20 -> 21-40 |
|---|---|---|---|---|
| mind | 25, 25, 24, 25, 28 | 6, 6, 7, 8, 10 | 0.77, 0.83, 0.78, 0.73, 0.80 | .71->.82, .79->.86, .65->.89, .71->.75, .75->.85 |
| notool | 21, 26, 20, 28, 26 | 5, 7, 3, 8, 8 | 0.73, 0.78, 0.72, 0.81, 0.81 | .63->.83, .85->.73, .60->.87, .77->.85, .67->.94 |
| random | 21, 24, 16, 16, 21 | 2, 5, 2, 1, 3 | 0.63, 0.64, 0.63, 0.62, 0.66 | |

| Expectation | Result |
|---|---|
| **E2-1** tool above no tool on the share, >= 3 of 5; above random 5 of 5 | **3 of 5 (0.77/0.73, 0.83/0.78, 0.78/0.72, 0.73/0.81, 0.80/0.81; p = 1.0): a null.** The tool's answers reach the move (8 commitments came) but 5-7 asks a run are too few to show in the share. Above random: 5 of 5 (p = 0.062) |
| **E2-2** share rising within the run, >= 4 of 5 | **Held, 5 of 5 for the mind; 4 of 5 without the tool.** The learning is the recurring ids' (lived relations and told edges on pushes that come round again), not the tool's |
| **E2-3** the tool exact: told predictions confirmed, commitments come or dissolve | **Held:** 195 of 195 predictions confirmed; 8 came, 1 dissolved, 0 rejected |
| **E2-4** lived relations >= 99% true | **Held: 1,835 of 1,835** (350, 367, 366, 368, 384; the 8 "never came" were the ask push's own `answered_<concept>` record, not a world effect: trace_relations now leaves asks out) |
| **E2-5** splits on recurring facts in 5 of 5; share separating unknown | **Held on forming (7, 5, 7, 3, 3); judged: 1 separates (seed 2, above), 9 do not (the push wins either way), 15 too few cases** |
| **E2-6** 3-12 asks a run | Held: 7, 6, 6, 5, 6 |

**Reading.** Recurring push ids are what carry learning across games here (E2-2 in both arms), at the price measured before (play 0.73-0.83
against 0.85-0.91 when every push was new and the activation chose); the tool as built is exact and trusted but asked too rarely to
change the share (its ask competes as a push, chess v2's app form; chess v4 moved the ask into the experiments' lane under a temperament
of its own, `ask_experiments` + `conflict_mitigation`, the user's, on in that POC only). The first true boundary against the solver is
small (7 cases) and sits exactly where the theory put the lesson: a push's worth split by a sum of the position. Not claimed: strength;
n = 4 unmeasured; the ask rate is the next measured knob, by the user's temperament rulings.

## After E2: the four decisions built and first read (2026-12-05)

1. **The ask lane** (`ask_experiments`, `conflict_mitigation` 10: the user's chess v4 rulings), seed 0, 40 games (runs/m11_s0 = m12_asklane_s0):
   asks 12 (7 as a push), 25 of 40, **winning move 0.63, falling by quarter (0.70, 0.75, 0.50, 0.57)** against 0.73-0.77 with the ask as a
   push (E2's form, m12_needs_s0: 26 of 40, 0.73, rising 0.64 -> 0.70). One told prediction rejected: the tool tells "this push wins with
   correct play", and a later blunder refuses it, which is the trust the design wants calibrated. One seed; **E3 below** across seeds. The
   user's switches stay on by the rule; the ask-as-push form is the arm.
2. **The needs guard** (`Params.needs_claimable`, shared, off by default; backups `*.before_needs_claimable`; suite after 72/80, 2 pending, the same PASS/FAIL lines, runs/suite_after_needs2.txt): a fact of an
   unclaimable object is never a way's need, the condition guard's test carried to whole wants. Found on the first probe: the sums have rows
   (holder unknown), so a test on the row's absence never fired; the test now reads the holder. With it the plain counted wants are gone
   (m12_needs_s0: none; without it lives_holding3 x5, lives_holding4 x4, regions_opening2 x3); one `causes:lives_holding7` tag want remains
   (a split half's situation tag wanted; noted).
3. **The two-mind match** (`match.py`, `duel_run.py`: Go's Duel on the seats; each mind the full build): smoke 4 games, both minds asking,
   one commitment made and came. runs/duel_s0, duel_s1 (40 games each) running.
4. **Four spots** (runs/n4_s0 against n4_random_s0, 30 games): the mind 16 of 30 (as second 6 of 15) against random's 18 (8 of 15); winning
   move 0.71 against 0.65; 16 asks (38 slices: the solver costs more at n = 4), 14 splits, one forfeit. **The hidden alike moves now cost:**
   of 136 decisions, 21 chose an offer hiding both kinds, 3 made a losing move behind a winning alike, and 4 positions had a winning legal
   move but no winning offer (offers 5.3 for 16.4 legal moves). At n = 4 the structural name is too coarse; what to add to it that recurs
   (the lands' live counts, canonical?) is the next design point, from the theory: a push is its force structure, and at n = 4 more of the
   structure is in play.

## E3: expectations (written 2026-12-05 before E3 ran)

Seeds 0-4, arms mind (the ask lane, the user's switches) and askpush (the ask as a push), both with the needs guard, 40 games at n = 3.
- **E3-1.** Winning-move share, askpush above the ask lane in at least 3 of 5 seeds (seed 0: 0.73 against 0.63); if the ask lane is above
  in 3 or more, seed 0 was noise. Either way the user's rulings stand; this measures their cost here.
- **E3-2.** Asks per run: ask lane 8-16, askpush 3-8 (seed 0: 12 and 4).
- **E3-3.** Told predictions: confirmed except where a later move of the mind's refuses them (seed 0: 1 of 41); commitments come or dissolve.
runs/e3/<arm>_s<seed>; analyze_e.py runs/e3 (arms mind, askpush).

### The two-mind match, read (runs/duel_s0, duel_s1; 40 games each)

Two full minds, 40 games: 20-20, the starter won 28 of 40 (the game is the starter's at n = 3 under good play); **each mind took a winning
move in 0.82-0.83 of its decisions with one** (70 of 85, 72 of 87), above every arm against the random mover (0.73-0.83). Asks 4 and 7;
one mind made 2 commitments, both came; splits 3 and 4; the dream's told edges refused 8 and 7 against 1 and 0 cashed: the shoes (the
reply the mind's own record funds most toward the win) are wrong against a mind too, since the other mind chooses by its own record and
tournament, not by this one's relations. **Seeds were not the unit:** nothing in a match is random, so seeds 0 and 1 were one run twice
(blockbreaker's lesson again); duel_run.py now runs seed k under hash seed k, the sanctioned second sample (hashseed.py). Seeds 1-2 rerun.

## E3, read (2026-12-05; runs/e3, 5 seeds x ask lane / ask as a push x 40 games at n = 3)

| | won | as second | share | asks | told | splits |
|---|---|---|---|---|---|---|
| the ask lane (the user's switches) | 24, 25, 27, 28, 25 | 8, 7, 8, 9, 6 | 0.78, 0.67, 0.80, 0.63, 0.77 | 8, 8, 21, 9, 13 | 6, 2, 13, 6, 7 | 4, 6, 2, 33, 6 |
| the ask as a push | 26, 28, 24, 25, 28 | 7, 8, 7, 8, 10 | 0.73, 0.83, 0.78, 0.73, 0.80 | 4, 6, 6, 5, 6 | 1, 4, 5, 1, 3 | 8, 4, 5, 3, 3 |

- **E3-1: a null.** The ask as a push above the ask lane in 3 of 5 seeds on the share and on games won (p = 1.0 both): seed 0's gap was
  noise. The user's rulings stand with no cost measured here.
- **E3-2: held.** Asks 8-21 a run in the lane (more told: 2-13) against 4-6 as a push.
- **E3-3: held.** Told predictions confirmed 37-47 a run; rejected 1-2 a run in the lane (a later move of the mind's refusing the tool's
  "wins with correct play"), none as a push; 8 commitments made in the lane, 8 came; 9 as a push, 7 came, 1 dissolved, 1 came at a loss.
- Seed 3 in the lane formed 33 splits (the others 2-8) with the lowest share (0.63): to be read against the solver before anything is
  said of it (trace_conditions.py 3 40 under the lane).
- **The hash seed changed nothing either** (runs/duel_h1, duel_h2 identical to duel_s0 slice for slice): the match is fully deterministic;
  the mind's set iterations did not reach a decision in 1,050 slices. So the two-mind match is **one sample**, and its numbers above are
  one run's. More samples need a real source of variation; Go's is the league of temperament profiles (the user's design, 2026-11-13), the
  precedent to port if the duel is to be measured; not built here.
- **Seed 3's 33 splits, read against the solver** (runs/e3/conditions_lane_s3.txt): 9 judgeable, none separating winning from losing; 24
  with too few cases. Many splits, no discernment: the lane's extra asks give the pushes told relations and situations that conflate on
  modes (what came), not on worth. Nothing claimed for them.

## From the theory, round three (2026-12-05; the user: "what follows or is consistent with the theory?")

1. **The push named by what it does to the lands** (`world.py` push_name, backup `world.py.before_land_names`): a push is its relative force
   structure, and the structure a Sprouts move changes is the lands (Sprague-Grundy's atoms); each land after, as its usable lives and live
   spots, sorted, joins the name (`_L2l1-4l2`). Go's "what the stone does to the other's groups" at the land level. **Measured:** hidden
   alike moves 1,809 over 300 positions at n = 3 (as before) and 1,692 over 150 at n = 4 (as before): the lands' sums do not tell the alike
   moves apart; what differs between them is finer topology (which boundary a spot sits on). runs/n4L_s0 measures whether the cost moved.
2. **The dream's shoes, the real ones** (`dream_sprouts.shoes`; cognitivechess_v2/shoes.py ported): the reply is the push the mind's own
   tournament picks from the opponent's seat (Mind.imagined_levels, nothing kept), the opponent's pushes entering as offers with their
   work and causes tags, the mind's own motivations set aside, the opponent imagined wanting the win and the plan from its side. My first
   shoes (the push the record funded most toward the win) were a shortcut, refused 7-8 for every 1 cashed. runs/m13_s0 measures the ratio.
3. **The match's samples: temperament** (`duel_run.py --profiles a,b`, Go's league PROFILES as they are): different parameters are different
   characters (the user), and the league is the user's design for samples of a deterministic match. runs/duel_steady_unflinching first.
4. **The needs guard reaches the tag wants** (`causes:<fact>` naming a counted fact: the same object, the same test; suite after 72/80, 2
   pending, the same lines, runs/suite_after_needs3.txt).
5. **Growth:** runs/long_s0, 200 games (launched before the land names: the earlier names), to read relations, pool and slice time over time.
- **n = 4 with the land names, read (runs/n4L_s0 against n4_s0):** the alike offers cost less (12 of 140 decisions chose an offer hiding
  both kinds, against 21; 1 losing move behind a winning alike, against 3; 2 positions with no winning offer, against 4), but the share
  fell to 0.61 (60 of 98) from 0.71 and the games to 15 of 30 from 16: one seed, within the noise seen between arms at n = 3, and the
  finer names recur less (splits 2 against 14). Kept, since it is the structure's own reading; E at n = 4 across seeds would judge it.
- **The real shoes, read (runs/m13_s0, 40 games):** 25 of 40, share 0.71 (70 of 99); 31 dreams, 0 lines, told edges 0 cashed and 3 refused
  (the shortcut shoes: 1-3 cashed, 7-21 refused). The mind's own tournament from the opponent's seat rarely leaves a position where the
  copy's forces predict the win, so the dream tells little and is wrong less; it still decides nothing at n = 3 (the want for the win is
  held only with a win in sight). Kept: the mechanism as designed, named.
- **The first temperament match (runs/duel_steady_unflinching):** steady 23, unflinching 17 (the starter won 25 of 40); shares 0.68 and
  0.66; dreams refused 10 and 17 against 1 and 0 cashed (the other mind's choices are not this mind's tournament's either). A different
  sample from steady-steady's 20-20: temperament is the match's unit, as in Go. A league (every pair of profiles, Elo) is the step not
  taken.
- **Growth, read (runs/long_s0: 200 games, the build before the land names and the real shoes):** 143 of 200 won, **as the second player
  54 of 100** (random 2-5 of 20), 89 of 100 as starter; winning move 436 of 535 (0.81), by 40 games 0.78, 0.86, 0.83, 0.84, 0.77: a
  plateau from game 40, a dip at the end. 18 asks, 4 commitments (3 came, 1 dissolved), 26 splits. **The cost grows with the record:** a
  slice 0.13 s over games 1-40, 0.30, 0.38, 0.42, 0.49 over games 161-200 (3.8x); relations 33,864 (about 170 a game), the pool (186)
  and the register (184 rows) flat. What grows is the relation store, read each tick (sov_capacity's finding, measured here in a still
  world); its split by relation kind is the next measurement if long runs are wanted.

## From the theory, round four (2026-12-05)

- **The late dip, traced** (runs/long_s0/decisions.jsonl): of the 26 losing choices in games 161-200, 22 were made with no want held (the
  mid-game gap again: nothing wanted, the choice among the pushes not yet settled), 9 of them the first move of the game (a loop at the
  start, loop33_split_2v3, where the join wins: 9 in the last 40 games against 9 in the 120 before), 9 the division leaving a one-life side
  (join11_split_1v5). Not a new defect: the drive gap at its earliest move, as the record grows and the winning first push sits settled.
- **Spots read whether they bridge regions** (`world.py`, backup `world.py.before_bridging`; game.Position.touching): a spot's doing
  carries `-bridging` when it is visited in two or more regions, and a push's name carries `b` on such an endpoint (the incidence alike
  moves differ in; tetris's and Go's sides, the user's ruling that a block reads each side). **Measured:** hidden alike moves 1,709 over 300
  positions at n = 3 (from 1,809) and 1,621 over 150 at n = 4 (from 1,692): a little less hidden; the rest is finer still.

## E4: expectations (written 2026-12-05 before E4 ran; n = 4, the land and bridging names, the real shoes)

Seeds 0-4, arms mind and random, 30 games at n = 4 (the first player's game; a solve of n = 4 costs the tool ~50 s once a process).
- **E4-1.** Winning-move share, mind above random in at least 4 of 5 seeds (seed 0 so far: 0.71 and 0.61 against 0.65: unsure).
- **E4-2.** Games won as the second player, mind above random in at least 3 of 5 (seed 0: 6-7 against 8 of 15: unsure; n = 4 is less
  lopsided than n = 3 for the starter, random wins 8 of 15 as second).
- **E4-3.** Lived relations true by counterfactual, 100% (every arm so far).
- **E4-4.** The alike offers' cost: losing moves made behind a winning alike at most 2 a run, positions without a winning offer at most 3
  (seed 0 with the land names: 1 and 2).
- **E4-5.** Splits form in 5 of 5 seeds; any that separates winning from losing by the solver is read; count unknown.
runs/e4/<arm>_s<seed>; analyze_e.py runs/e4; trace_relations.py <seed> 15 at n = 4 (relations_s<seed>.txt).
- **The small league, read** (runs/league: six of Go's profiles, every pair, 40 games, the land and bridging names, the real shoes): impatient
  (patience 2) won 106 of 160 (0.66; winning-move share 0.75), restless 103 of 200, grieving 101, steady 96, dogged 93, unflinching
  (aversion 0.5) 61 of 160 (0.38; share 0.63). Go's league had unflinching leading and the patience profiles last; here the order is
  reversed: in a game whose turn cannot pass, the mind that acts sooner takes more winning moves (a patient mind's pushes settle while it
  waits). The starter won 21-31 of 40 a pair. 14 of 15 pairs finished (impatient-unflinching below). One sample a pair; readings, not claims.

## E4, read (2026-12-05; runs/e4, 5 seeds x mind / random x 30 games at n = 4)

| | won (of 30) | as second (of 15) | share | share games 1-10 -> 11-30 |
|---|---|---|---|---|
| mind | 11, 18, 15, 13, 17 | 5, 8, 8, 7, 9 | 0.58, 0.67, 0.64, 0.51, 0.64 | .52->.62, .58->.71, .64->.64, .58->.48, .56->.68 |
| random | 18, 15, 16, 14, 12 | 8, 8, 7, 6, 5 | 0.71, 0.57, 0.64, 0.59, 0.54 | |

| Expectation | Result |
|---|---|
| **E4-1** share, mind > random, >= 4 of 5 | **Not held: 3 of 5** (p = 1.0). At four spots the mind is not better than a random mover on the move chosen |
| **E4-2** as second, mind > random, >= 3 of 5 | **3 of 5, 1 tied** (p = 0.62): a null |
| **E4-3** lived relations 100% | not yet run at n = 4 (relations_s<seed>.txt, launched) |
| **E4-4** the alike offers' cost: <= 2 losing moves behind a winning alike, <= 3 positions without a winning offer | **Held:** 1, 0, 1, 0, 0 and 0, 0, 0, 1, 2 |
| **E4-5** splits in 5 of 5 | 4 of 5 (0, 2, 27, 1, 3); none read against the solver yet |

Forfeits 2, 1, 0, 0, 1 a run: the mind idles on a settled push at four spots too. Asks 7-14.

**Reading.** What carried the three-spot result (the rules' conditions as territory; a direct win or a one-reply plan read by the forces;
recurring pushes with lived relations) does not reach four spots: games of 8-11 moves put the win and the plan beyond the forces' one
reply for most of the game, the tool is asked 7-14 times a run (every ask a solve of a four-spot land), and mid-game the mind still
wants nothing. The names and the shoes are not the cause (E4-4 held; the shoes tell little). Not claimed: anything at n = 4 beyond "the
instruments work there and the mind does not yet understand the game there." What the theory says about it is the same open point as
before: the pull toward a win out of sight is the tool's, and the mind asks it rarely; the user's temperament for the ask lane is 10.
- **The store's growth by kind, read** (runs/store_growth.txt, 80 games): relations 7,220 at game 20, 12,131 at 40, 17,346 at 60, 22,548
  at 80; `affords` 61%, 60%, 60%, 59% of them (4,395 -> 13,405), reaches 12-15%, causes / caused_by 9-10% each, co_occurs 5%; funded
  seen 93%, worked 5%, told under 1%. sov_capacity's finding in a still world: the affordance record is what grows and what slows the
  slice. Its fix exists (`Params.affords_evidence`, the user's request; the word on turning it on pending): runs/affords_s0 against
  base80_s0 measure it here as an arm.
- **The league pair rerun** (runs/league/impatient_unflinching_b, the seats kept in step at a forfeit): impatient 26, unflinching 14, two
  forfeits; impatient's lead stands (132 of 200 over its five pairs).

## Fixing the nulls (2026-12-05; the user: "your job isn't to report nulls, it's to fix them")

**E4's null, traced to its gate.** The win is held by reading (an owned prediction, tracked), so the register had no claim on it; the
contested slot's pull is 1 + holding strength x the uniqueness weight (Territory.pull), and with no claims the strength is 0: the slot
pulled exactly 1.0 on every one of the mind's turns at four spots, pushes outbid it, the ownership question (posed only when the slot wins
the top) formed in 3 slices of 163, the tool was asked twice in six games, and no want for the win formed before a win was in the forces'
sight. **Fixed in the runner's territory (run.give), from the theory:** (1) the win tracked as zodiac tracks a road, contested while the
game plays, held when won, lost when lost (first held through every loss: a game lost was never a lived loss); (2) the game's end written
as the claim on the win by the mind's last push, taking when won and failing when lost (the register's own claim record; "joy is a claim
that took"); (3) the world puts the win question to the tool on the mind's turn (world.tool_questions, chess's mate question when the
mind can give check). Ten games at four spots after it: the slot's pull 1.0 -> 1.53 as the record grows, 6 asks (4 told), 7 dreams, 6
wants for the win, 5 of 10 won. runs/e4b (5 seeds) measures it.

**The three-spot share fell across the round** (0.77-0.83 at E2 with the structure alone in the name; 0.71 with the lands and the real
shoes; 0.59 over 80 games with the lands, the bridging and the ask lane, runs/base80_s0): the finer the name, the less a push recurs and
the less its lived relations teach. The grain is now an arm (`SPROUTS_NAMES` 0 / 1 / 2); runs/names (5 seeds x 3 grains x 40 games)
decides it by measurement, not by my reading.

**The affordance record** (runs/affords_s0 against base80_s0, 80 games, the build before this section): with `Params.affords_evidence` on
(the user's requested fix, 2026-12-02; the word on turning it on pending, so an arm) relations 18,798 against 22,868, a slice 0.19 s against
0.29 s over games 41-80, the share 0.67 against 0.59, 46 against 48 won. **For the user:** the switch's word.

**E4b, read (runs/e4b; 5 seeds, n = 4, the win contested / claimed / asked):** share 0.66, 0.64, 0.68, 0.68, 0.61 against random's 0.71,
0.57, 0.64, 0.59, 0.54: **above random in 4 of 5** (E4: 3 of 5), as second 4 of 5; games won 3 of 5. Asks 17-26 a run (E4: 7-14).
**Forfeits 3-4 a run** (E4: 0-2): the clock at 12 idle slices was cutting off the mind while it waited for the tool's answer (a solve at
four spots costs several slices). The user's Warp chess ruling is no idle limit in a game; adopted (`Seat.IDLE_CAP` from
SPROUTS_IDLE_CAP, default none; the runner's stall report stays). runs/e4c reruns the five seeds without the forfeit.
**The name's grain (runs/names, 5 seeds x 3 grains, n = 3):** a null between grains (2-3 of 5 either way); all three at 0.59-0.79, below
E2's 0.73-0.83, so the regression is not the names: runs/sep separates the two new win mechanisms (the world's question; the win
contested and claimed) from E2's build.
**The regression at three spots, separated (runs/sep, 5 seeds):** with neither of the two new win mechanisms the share is 0.72 against E2's
0.78 (below E2 in 5 of 5 seeds), with both 0.68; so the two mechanisms are not the cause either. What else changed since E2: the ask lane
(E3's askpush arm, the ask as a push with everything else as at E3, scored 0.73-0.83, E2's level; its lane arm 0.63-0.80: the sign test
on five seeds had no power to see a 0.07 drop), and the real shoes. **Arms launched (runs/cm):** the ask temperament across its range
(conflict_mitigation 3, 30, 100; 10 is the run above), and the first shoes as an arm (SPROUTS_SHOES=record), five seeds each.
**E4c, read (runs/e4c; 5 seeds, n = 4, no idle limit):** games won 21, 19, 17, 15, 19 against random's 18, 15, 16, 14, 12: **above random
in 5 of 5** (p = 0.062, the floor); as second 11, 7, 9, 8, 10 against 8, 8, 7, 6, 5 (4 of 5); the share 0.71, 0.72, 0.58, 0.63, 0.67
against 0.71, 0.57, 0.64, 0.59, 0.54 (3 of 5, still a null on the move chosen). No forfeits, no stalls; asks 18-25 a run (about one
decision in six has a told answer behind it). From E4's null (3 of 5 on games) to 5 of 5 by: the win contested while the game plays and
lost when lost, the game's end written as the claim on the win, the world's question to the tool on the mind's turn, and no clock on the
mind's turn. The share is the understanding measure and it is not yet above random; the ask rate is the next lever (runs/cm4: the
temperament at 30 and 100 at four spots).
**The temperament and the shoes, read (runs/cm, 5 seeds, n = 3):** conflict_mitigation 3, 30 and 100 gave **the identical run** to 10 in
every seed, and the record shoes the same run in four of five: the ask lane never decides anything here (the asks, 25-31 a run, are all
the world's question and the ownership question, pushes in the push lane; the experiments' lane is inert), and the dream decides nothing
either. All at 0.68-0.69 against E2's and E3-askpush's 0.77-0.78 (below in 5 of 5 seeds). **Traced to the tool's answers:** `ask` wrote a
bare told relation "<push> causes potential:game_won" on the push's structural id, which then stood in every later position where the
same structure is offered and loses (a structural id is not a position; the user: told links are situational); with asks up from 6 to
25-31 a run, the misleading told links multiplied. **Fixed as warpchess's ask_line reads it:** nothing told beyond the predictions; the
standing prediction is told through force_predict and taken back when the position no longer predicts it. runs/e5 (n = 3 and 4, five
seeds each) measures it.
(runs/cm4: the temperament at 30 and 100 at four spots gave the identical runs to 10, every seed: the experiments' lane decides nothing
there either.)
**E5, read (runs/e5; the tool's answers as situational predictions only; 5 seeds):** n = 3: 24, 22, 21, 21, 24 won, share 0.71, 0.59,
0.68, 0.62, 0.80 (mean 0.68): unchanged from before the fix in most seeds, still below E2's 0.78 (0 of 5 on games won). So the bare told
relations were not the cost. Commitments to the tool's standing predictions are now made 8-9 a run and 3-7 of them dissolve: the mind
commits to "this push wins" and the random mover's reply takes it off the line it imagined. n = 4: 21, 20, 17, 15, 21 won against random's
18, 15, 16, 14, 12 (5 of 5), as second 4 of 5, share 3 of 5: as E4c. **Next separation (runs/e6):** the ask as a push on this build; the
same without the two win mechanisms; and an E3-like arm (the structure-only names, the record shoes, no world question, the win held
through) to find which change carries the 0.10.
**E6, read (runs/e6, 5 seeds, n = 3):** the E3-like arm (the structure-only names, the record shoes, no world question, the win held
through, the ask as a push) **restores the share: 0.76** (0.76, 0.72, 0.78, 0.74, 0.79), level with E2 (2 above, 3 below). The ask as a
push on the current build: 0.68; the same without the two win mechanisms: 0.67. So the ask lane is not the cost, and the two win
mechanisms cost nothing at three spots (0.68 against 0.67) while they carry four spots; the cost lies in the land-and-bridging names
and/or the real shoes, the two things left between the arms. runs/e7 varies each alone on the restored build.
**E7, read (runs/e7, 5 seeds):** the names alone (the lands and the bridging) take the restored build from 0.76 to 0.67, **below in 5 of
5 seeds**; the real shoes alone change nothing (the identical runs: the dream decides nothing, so its reply model cannot matter). **The
grain decided by measurement:** the force structure alone (`SPROUTS_NAMES` default 0); a finer name recurs less and its lived relations
teach less, and what it bought at four spots was 1-2 moves a run. The real shoes stay (the mechanism as designed, at no cost).
**The final build, E8 (runs/e8):** the structure-only names, the real shoes, the ask lane (the user's), the needs guard, the win contested
and claimed, the world's question to the tool, the tool's answers as predictions, no idle limit; five seeds at three and at four spots.
**E8, the final build so far, read (runs/e8, 5 seeds):** n = 3: won 25, 26, 27, 22, 26 (random 21, 24, 16, 16, 21), as second 6, 8, 8, 6, 8
(random 2, 5, 2, 1, 3), share 0.68, 0.70, 0.76, 0.63, 0.73 (random 0.63-0.66): **above random 5 of 5 on all three** (p = 0.062), the
share rising within every run (0.66 -> 0.69, 0.65 -> 0.71, 0.71 -> 0.77, 0.61 -> 0.63, 0.71 -> 0.74). n = 4: won 16, 18, 22, 18, 14
(random 18, 15, 16, 14, 12), share 0.62, 0.58, 0.71, 0.60, 0.61 (random 0.71, 0.57, 0.64, 0.59, 0.54): above random 4 of 5 on share
and games, 3 of 5 as second. No forfeits. Asks 17-47 a run (the world's question every turn), commitments 10-12 made at three spots with
most dissolving or coming at a loss. **Against the restored build without the win mechanisms (E6's E3-like, 0.76 at three spots), E8's
0.70 is below**: the mechanisms that carry four spots cost at three. runs/e9 runs each alone at both sizes to keep what earns its place.
**E9, read (runs/e9, each win mechanism alone, 5 seeds):** n = 3 share means: neither 0.76 (above random 5/5/5 on share, games, second),
the world's question alone 0.74 (5/4/5), the win claimed alone 0.71 (4/5/5), both 0.70 (5/5/5). n = 4: both 0.62 (4/4/3), the claim
alone 0.64 (3/3/3, one seed at 6 of 30), the question alone 0.60 (2/3/2). The two together are what carries four spots (E4c: games
5 of 5); at three spots they cost 0.06 of share, mostly through commitments to the tool's lines that a random reply dissolves (10-12 made
a run, most dissolved or come at a loss). Being traced: what the commitments are.
**The false lesson, traced and fixed (2026-12-05):** a win the tool tells stands as a prediction due by the game's end, but SovAgent marks
an open prediction broken the moment the forces stop predicting its effect (force_predict: `predicted_now` is the world's
potential_effects, nothing pushed), and the forces' one-ply reading never predicts a far win: so every told win was broken the next tick,
its `broken_by` the winning push itself, and when the game was lost that push was told to prevent the win and the owned win lost: a false
lesson on the right move, multiplying with the asks. Commitments to the line dissolved the same way (commit_on_track reads predicted_now).
**Fixed with a shared switch, `Params.tool_lines_stand`** (off by default; backups `*.before_tool_lines_stand`; suite after:
runs/suite_after_tool_lines2.txt): a tool prediction with no pushes (the line itself: "from here the win comes with correct play") is read
with what the forces predict now, one open instance an effect, and a chain-less item names no push. `sprouts_tool.stand` stands each told
win twice, as the winning push's (a want's lead) and as the line; `predictions` carries the line to later positions while the position is
still a win with correct play (the solver's table), with the winning push on offer there (chess's mating line stays on track while the board
is on the tree). Now the line is broken only when the mind leaves it, and the push that left it is the one told to prevent the win: the true
lesson. Smoke (20 games, n = 3): 13 won, 24 confirmed, 7 rejected (the blunders), 1 commitment made and came, 18 asks. runs/e10 measures it.
**E10, read (runs/e10): worse** (n = 3 games above random 2 of 5; n = 4 1 of 5; rejections 8-25 a run). Traced: the line was carried on
the mind's turn only, so on every reply slice it was absent from what is predicted now, and the mind's own winning push was marked as
breaking it: the false lesson again, now on every move. Fixed: the line stands on the opponent's turn too (the position left to it a loss
with correct play, nim-sum 0) and is dropped only when the mind leaves it. Smoke (20 games): 13 won, 29 confirmed, 6 rejected. runs/e11.
**E11, read (runs/e11; the line standing on both turns):** n = 3: games and games as second above random 5 of 5, the share 3 of 5 (0.67
against e8's 0.70); n = 4: games above random 2 of 5 (e8: 4 of 5), the share 3 of 5; rejections still 4-23 a run, asks up to 56. **Standing
the tool's line did not earn its place**; the switch stays off here (`--arm standlines` keeps it as an arm) and e8's build stands. What
is left at four spots is the share on the move chosen, at 0.62 against random's 0.61 on 30 games; whether it is a matter of experience
(the three-spot share kept rising to game 40 and plateaued by game 80) is runs/e12: 60 games at four spots, five seeds, against random.
**E12, read (runs/e12; e8's build, 60 games at four spots, 5 seeds, against random over the same 60):** share 0.60, 0.56, 0.66, 0.66, 0.64
against random's 0.62, 0.65, 0.56, 0.48, 0.60 (3 of 5; over games 21-60, 4 of 5); games 31, 28, 33, 27, 37 against 34, 35, 29, 23, 30 (3 of 5);
rising from the first twenty games to the last in 4 of 5 seeds (0.49 -> 0.63, 0.58 -> 0.52, 0.56 -> 0.72, 0.60 -> 0.71, 0.63 -> 0.71).
Rejections 17-28 a run: the false lesson (the tool's told win marked broken by the forces, the winning push blamed) at full force over 60
games. **Fixed from the other side (`Params.tool_leads_only`, shared, off by default; backups `*.before_tool_leads_only`; suite running):**
the tool's items are leads (the push told to bring the win, situationally, and a line to commit to) and are not stood as predictions the
forces must track; stood predictions stay the forces' own. Smoke (20 games, n = 3): 19 confirmed, 0 rejected, 2 commitments made and
came. runs/e13 (five seeds; 40 games at three spots, 60 at four) measures it against e8 and e12.

## The nulls traced (2026-12-05; the user: "did you trace the nulls?")

- **The experiments' lane:** exp:ask molecules form (47 slice-counts in 15 games) but the lane is held by the register's other experiments
  (conditions 65 runs, caused_by 57, probes 12, causes 9); exp:ask never ran. The 13 asks made were pushes (7 the world's question, 6
  questions about pushes). So conflict_mitigation has nothing to act on: traced.
- **The dream:** runs mid-game now that the win is contested (10 dreams in 20 games, at moves 0-3, for plan_stuck_none and game_won), writes
  told edges (15) and lines (4), and the world refuses them 10 to 2: the reply imagined (this mind's tournament from the other seat) is not
  the reply a random mover makes. The refusals are the design working; the dream earns nothing against this opponent: traced.
- **The losing decisions at four spots (runs/e12, seeds 1 and 2):** 54 of 74 and 53 of 65 made with **no want held**, concentrated at the
  mind's second and third moves (34 + 23 of 74; 29 + 20 of 65), among 7-8 offers of which 2 win: the mid-game gap again. The win's slot is
  contested all game, but a want for it forms only when a push on offer is predicted or told to bring it, and the tool is asked about once
  a game: the world's question is offered every turn and loses the tournament, bidding bare (ask_tags binds an ask to the region's
  ownership *question*, which forms only when the slot wins the top and fades by h0). **From the theory:** the slot is the hole and its
  question its voice; the ask answers the hole. `Params.ask_binds_slots` (shared, off by default; backups `*.before_ask_binds_slots`):
  the ask fills the open site of the region's slot instance, in the pool while the slot is open. On here; measured next.
**E13, read (runs/e13; the tool's answers as leads only; 5 seeds; suite after 72/80, the same lines, runs/suite_after_tool_leads.txt):**
n = 4 over 60 games: share 0.67, 0.64, 0.68, 0.68, 0.65 against e12's 0.60, 0.56, 0.66, 0.66, 0.64 (**above the previous build in 5 of 5**)
and random's 0.62, 0.65, 0.56, 0.48, 0.60 (4 of 5); games 36, 34, 40, 34, 34 against random's 34, 35, 29, 23, 30 (4 of 5); rejections 6-9 a
run (e12: 17-28). n = 3: share 0.66, 0.74, 0.68, 0.61, 0.75 (above random 4 of 5; as second 5 of 5), games 22, 23, 22, 20, 23 against e8's
25, 26, 27, 22, 26 (below in 5 of 5): what the false lesson's removal gives at four spots it takes at three, where the stood prediction's
answer ("came" when the win follows the told push) was funding the right pushes. The two forms are both consistent with the theory (chess
stands its tool's lines and commits through them); the measurement splits by the game's depth. runs/e14 (the ask bound to the win's slot,
leads only) is the next reading before deciding.
**E14, read (runs/e14; the ask bound to the win's slot, leads only; 5 seeds; suite after 72/80, the same lines,
runs/suite_after_ask_binds_slots.txt):** n = 4 over 60 games: share 0.67, 0.66, 0.62, 0.68, 0.69 against random's 0.62, 0.65, 0.56, 0.48,
0.60 and games 36, 38, 38, 37, 38 against 34, 35, 29, 23, 30: **above random 5 of 5 on both** (p = 0.062, the floor); asks 44-70 a run.
**E4's null is fixed at four spots.** n = 3: share 0.79, 0.74, 0.77, 0.73, 0.74 (mean 0.75, E2's level; above random 5 of 5), as second 5 of
5, games 3 of 5 because **seed 0 stalled at game 11** (10 won of 11): traced below.
**The stall, traced:** the one push on offer sat in storage; the mind was `running` the experiment `exp:probe:ask_push:potential_game_won`
(a probe of a claim on the contested win region: the ask push is written as a claim on the region it asks about, SovAgent's claim record)
whose one step, the ask, was not on offer (ask_once_here: asked in this situation already), and the experiment held the mind waiting with
nothing to do. The user's zodiac switch for this, `starved_experiments_go` (2026-11-19/20: a starved experiment lets go), is not in the chess
app's set; on here.
**E15, read (runs/e15; the final build with the clock at 60; three spots, 5 seeds, 40 games):** share 0.70, 0.74, 0.77, 0.73, 0.74 against
random's 0.63, 0.64, 0.63, 0.62, 0.66 (**5 of 5**); as second 9, 6, 4, 6, 7 against 2, 5, 2, 1, 3 (**5 of 5**); games 27, 23, 23, 24, 23
against 21, 24, 16, 16, 21 (4 of 5: seed 1's random mover wins 24); no stall, 2 forfeits in seed 0, none elsewhere. With E14's four spots
(share and games above random 5 of 5 over 60 games), **the build stands above random at both sizes**, and every null in its way was traced
to a mechanism and fixed or measured off.

## State (end of 2026-12-05)

The build: the rules' conditions as territory (the win owned from the start, contested while the game plays, claimed by the last push at the
game's end; the opponent's plan to leave the mind stuck); the solver as the mind's tool, asked when the ask binds to the win's open slot,
its answers leads and lines to commit to; the world's win question each turn; structural push names on the hand; the want-dream with
chess's shoes; the user's switches (others_not_caused, commit_facts_now, the ask lane); five shared switches of mine, on here only
(stand_made_push, needs_claimable, tool_leads_only, ask_binds_slots; tool_lines_stand measured off); the sums as gerunds, never predicted;
a clock at 60 idle slices. Open, for the user: the affordance record's switch (your fix; 60% of the store); the shared switches elsewhere.
Open, measurement: a temperament league (the match is deterministic; one pair is one sample); five spots (beyond the solver as built); the
relation store's growth over long runs. Nulls that stand by measurement, traced: the dream (its imagined replies refused 10 to 2 by a random
mover), the experiments' lane (held by the register's other experiments).

## The dream's null, traced to the mechanism (2026-12-05, after E15)

Its told edges were refused 10 to 2. Traced in four steps, each a probe: (1) the edges rested on one imagined reply; made to hold after
every reply (warpchess's "every / some reply"; the user's commit rule: a line is for an expected or forced reply): refusals unchanged.
(2) The opponent seat's offers fold alike moves, so "every reply" was not every reply; every legal reply imagined: unchanged. (3) The
refused edges were answered in the *next game*: an edge dreamed from a late position, its push made as the game's last move, was judged
on the next turn with pushes on offer, which is the next game's second position; and a push's id is its structure, which recurs, so an
edge dreamed from one position was answered by a making of the same structure anywhere. Now an edge is answered by a push made from the
position it was dreamed in (the world records the position before each of the mind's pushes), at the game's end if the push ended it,
and an edge whose push is made from another position is taken back, not refused (situational_told's reading). (4) The record of positions
was shared with the dream's own copies and doubled; and asks are not the world's pushes: aligned by the push itself. After all four
(20 games): cashed 1, refused 2, taken back 9 of 12 edges: the dream's edges are mostly never tested (the mind makes another push from the
dreamed position), and wrong about as often as right when tested. runs/e16 measures the whole build at both sizes.
**E16, read (runs/e16; the dream's edges answered by position; 5 seeds):** the edges now cash (4-17 a run) and are refused 0-22; **play fell**
at both sizes (n = 3: 24, 23, 21, 22, 27 against e15's 27, 23, 23, 24, 23; n = 4: 27, 33, 36, 44, 34 against e14's 36-38; share below the
previous runs in 2 and 4 of 5 seeds). Read: a cashed edge funds "this structure causes the win" as lived, and the structure recurs in
positions where it loses; the register's splits on the sums are what would sort that out, and in 40-60 games they have not. **The dream is
off by default, by measurement** (`--arm dream` keeps it as an arm): the mechanism as chess designed it does not earn its place in a game
whose forces see one reply. runs/e17 measures the build without it at both sizes.
**E17, read (runs/e17; the final build, the dream off; 5 seeds):** n = 3 (40 games): share 0.77, 0.81, 0.74, 0.79, 0.74 against random's
0.62-0.66, games 25, 25, 24, 26, 26 against 21, 24, 16, 16, 21, as second 7, 6, 5, 7, 6 against 2, 5, 2, 1, 3: **above random 5 of 5 on
all three** (p = 0.062), the share rising within every run (0.69 -> 0.79, 0.62 -> 0.89, 0.65 -> 0.77, 0.62 -> 0.85, 0.73 -> 0.74), one
forfeit in 200 games. n = 4 (60 games): share 0.62, 0.66, 0.63, 0.68, 0.69 against 0.62, 0.65, 0.56, 0.48, 0.60 and games 32, 41, 33, 39, 33
against 34, 35, 29, 23, 30: above random 4 of 5 on both (seed 0 level), as second 3 of 5. Asks 23-71 a run.

## State (end of 2026-12-05, final)

The build: the rules' conditions as territory (the win owned from the start, contested while the game plays, lost when lost, claimed by the
last push at the game's end; the opponent's plan to leave the mind stuck); the solver as the mind's tool, asked when the ask binds to the
win's open slot, its answers leads and lines to commit to (not predictions the forces must track); the world's win question each turn;
structural push names on the hand; the sums as gerunds, perceived and never predicted; the user's switches (others_not_caused,
commit_facts_now, the ask lane at 10); four shared switches of mine on here only (stand_made_push, needs_claimable, tool_leads_only,
ask_binds_slots; tool_lines_stand measured off); a clock at 60 idle slices; the dream off by measurement (an arm). Measured: three spots
above random 5 of 5 on every measure with the share rising within every run; four spots above random 4 of 5 on the share and on games over
60 games. Lived relations 100% true in every arm measured. Open, for the user: the affordance switch (your fix; 60% of the store); the
shared switches outside Sprouts; whether the dream has a form for a game whose forces see one reply. Open, measurement: a temperament
league for the deterministic match; five spots (beyond the solver as built); seed 0 at four spots sits level with random.

## Closing the open items from the theory (2026-12-05; the user: "why don't you close them based on the theory?")

- **The dream:** consistent and premature here. Its generalization is the design's (a relative structure in its situation, differentiated by
  the meta layer where it goes both ways; the sums are its situations); what it lacks at three and four spots is cases, with the tool already
  giving the win's pull in games of 6-11 moves. Off at these sizes by measurement, the design's where games are long enough. Closed.
- **The affordance switch (`Params.affords_evidence`):** the user's requested fix of affords, measured good here on every count; on.
  runs/e18/n3 confirms over five seeds.
- **My shared switches outside Sprouts:** stand_made_push and needs_claimable repair designed mechanisms (a prediction stands; a means is a
  state a push can make) and are consistent in every domain; tool_leads_only and ask_binds_slots are the tool path's, and chess stands its
  lines deliberately. By the project's rule for shared edits they stay switches, off elsewhere, recorded in DRIFT.md as consistent repairs
  for each domain's own run to take. Closed by the rule.
- **The match's samples:** temperament is range and Go's league is the user's design; runs/league2, eight profiles, every pair, 40 games.
- **Five spots:** claims are about understanding against ground truth and the solver is the ground truth; beyond its reach nothing is claimed.
  An engine step (a faster canonical form, AJS's strings), not a question about the mind. Scheduled, not open.
- **The share at four spots over time:** measurement in the steps; runs/e18/n4long, 150 games, seeds 0 and 3.

### The closures, measured (2026-12-05, last)

- **The affordance switch, five seeds at three spots (runs/e18/n3 against e17):** share 0.71, 0.67, 0.71, 0.71, 0.70 against 0.77, 0.81, 0.74,
  0.79, 0.74 (**below in 5 of 5**), games below in 4 of 5, relations 10% fewer. The one-seed 80-game reading that favoured it was noise.
  **Off here by measurement**, the arm `--arm affords` kept; what it removes from the store, the mind here was using. The theory's fix
  stands as a fix of the store's size; what it costs in play is the measurement's to say, and it says so at this size.
- **Four spots over 150 games (runs/e18/n4long, seeds 0 and 3):** seed 0, the one level with random over 60 games, won 83 of 150 with the
  share 0.62, 0.62, 0.72, 0.63, 0.72 by thirty games; seed 3 won 93 of 150, share 0.71 -> 0.77. Random play wins about half and takes the
  winning move 0.48-0.65. **The four-spot share rises with experience**: the level seed was the first 60 games. Closed. Cost: 4,561-6,723 s
  for 150 games (the relation store at 49,000-51,000).
- **The league of eight (runs/league2, every pair, 40 games; one sample a pair):** impatient 0.56 (share 0.78), trusting 0.55, dogged 0.54,
  steady 0.51, unflinching 0.50, grieving 0.46, patient 0.45, restless 0.42. The patience profiles last, as in Go's first league; the mind
  that acts sooner takes more winning moves in a game whose turn cannot pass. A reading of temperament as range (the user), not a claim.
