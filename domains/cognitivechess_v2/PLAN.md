# cognitivechess_v2: standard chess, matching warpchess rung 4p

Started 2026-11-16.

## Decided (the user, 2026-11-16)

- A cognitivechess_v2 that matches what was done in warpchess: rung 4p's stack (the plans territory, the tool, commit, in-game dreams, the mind in the opponent's shoes, the runner with a checkpoint after every game), on standard chess.
- **Standard chess, with checkmate read as the king's piece gain.** Thwarting the opponent's plans includes the plan to checkmate.

  How that reads on the chess board (my statement of it, after building; my proposal, which the user agreed to, said "a mate in one is a one-move plan", and that was imprecise): a **one-move plan on my king** is being in check now (their turned board can take it); it is thwartable when I have a legal escape. A **two-move plan on my king** is a mating move of theirs: after it I have no reply, so "whatever I reply" holds with nothing to reply, and the king's capture follows. Two chess-only rules in plans.py (`no_reply`): after a game-ending first move of theirs, mate leaves only my king as their gain, and stalemate leaves nothing (a draw).
- **The domain layer is copied** from warpchess into this folder and adapted. It is not shared, so a later warpchess edit can't break chess. The Gerundelle mind side is untouched.
- **The opponent is random Black,** as in rung 4p.
- **A chess Rust board,** as warpchess has `warp_board`: the same Python interface, so `rustboard.py` here mirrors warpchess's.

## My readings (for the user to change)

- **Turned boards allow taking the king.** The plans territory reads the opponent's moves on a turned board (the turn handed to them). In chess that board can be illegal: if they have just given check, restoring their turn lets them take the king. The chess board's moves are "every move that doesn't leave the mover's own king attacked", which in any legal position are exactly standard chess's legal moves, and on a turned board where the opponent's king is attacked they include taking it. So "your king taken" is a one-move plan of theirs, thwartable only by a move that escapes it, and an unthwartable one is checkmate. plans.py needs no new plan kind.
- **Pressure** (`press_map`, as warp_board's): a colour's legal moves with the turn set to it and no en passant square, by where each lands; a pawn's push and a castling king's two-square move press nothing.
- **Game over:** checkmate, stalemate, a king missing (a line in a plan search stops there), the fifty-move rule (the game world's clock), and the half-move cap. Insufficient material and repetition are not read (the board keeps no history across pickles, as warp_board's doesn't).
- **The move generation is mine**, with shakmaty for attack tables only: chess crates refuse turned positions as invalid. It is checked field by field against python-chess on random positions (`check_chessboard.py`).

## Done

- **Step 1, the board (2026-11-16):** `chess_board/` built (pyo3 0.22, no other dependency; the attack rays and move generation are its own). `check_chessboard.py`: perft exact on five standard positions (start depth 4 = 197,281; Kiwipete depth 3 = 97,862; positions 3-5); 200 seeded random games, 38,099 positions, with legal moves, the board after every move, attacks on every square, check, mate, stalemate and result identical to python-chess; pressure identical on all 74,093 readings whose turned position is legal chess (2,105 turned positions aren't, and are skipped); on the fool's-mate position turned to Black, the queen's capture of White's king is a move, and White, to move, is checkmated. ALL OK, 12 s.

- **Steps 2-3, the interface and the domain layer (2026-11-16):** `rustboard.py` and the copied stack; every change in `CHANGES.md`. A first game from the start ran (`rung4p.py --start`): plans read, a commit made and came, the tool asked, a checkpoint saved, about 0.1 s a slice early on.
- **Step 4, checks (2026-11-16):** `check_plans.py`, 3 named positions and 24 random ones. The plan to checkmate reads as decided: in check now is a one-move plan on the king, thwartable by the escape (Kxe2); Qh4 mate threatened (1.f3 e5 2.g4 d6) is a two-move plan on the king, thwartable (Kf2 named); the start has no king plan. Every one-move plan is made by its move; every named thwart thwarts; where none is named, none exists. The plans read differ from a full search in 8 gains over 4 positions, and every one is warpchess's documented reading (a two-move plan's candidates are what their second move would gain if the mind passed): a gain the mind's every reply creates, typically when it has a single forced reply. Kept, to match warpchess. Reading plans takes about 0.5 s a position. Two games with in-game dreams (`--dreams --stop-at-dream 4`): dreams ran, 10 trials in 1-8 s; commits 7 made, 6 came; no stall (`smoke_dreams.log`).

- **Dreaming (2026-11-17, the user: "update v2 to use the quiet register with want-dreams"):** `--dreams` is warpchess's arm G (want-dreams, the imagination register unread); `--old-dreamer` restores the original for control arms. Why, from warpchess's campaign (one seed, 14 games each from g18): the old dreamer changed no decisions and funded no understanding; D (no imagination) +23.6, G +20.8, F +18.2, C +15.2, all within noise; want-dreams work as specified and are unproven on outcome until a multi-seed cohort (`warpchess/DREAM_SPEED.md`).

- **The rules' conditions are always territory (the user, 2026-11-17).** The loss condition was territory already (Black's plans, including the plan to mate). The win condition is now built: a mating move is a potential effect (`outcome_white_won`), and a won game is territory for good. Games end only by the rules: checkmate, stalemate, insufficient material, threefold repetition, the fifty-move rule (`check_endings.py`). Stalemate is an opponent plan (the user, 2026-11-17), in the plans territory as `plan_stalemate`; the other draws are not territory ("only stalemate").

- **The league (2026-11-17, the user: "set up a league like we did with Go? With different temperaments"):** mind vs mind, seated by colour (`chessduel.py`), Go's 11 profiles, two lifelong minds each; endings by the rules, the 300 half-move cap as a draw, and either side resigning at its opponent's Nth new forced mate, for now the 3rd (`--resign-after`; 7 is seventh-heaven chess). `league.py`; checks `check_chessduel.py`; a one-sub-round trial ran clean (`league_trial/`). Run: `set PYTHONHASHSEED=0` then `python -u -X utf8 league.py --rounds 3`.

- **Coverage, option A (2026-11-17, the user: impossible_demands.md, "option A please", "piece plans only"; a percept "should win attention by the strength of the structural match").** `cover_` regions: sets of two or three of the opponent's piece plans each stoppable alone but not by any one move; held at none, contested at covered, lost at uncovered; named when the board or a prediction finds one uncovered. Predictions: `cover_<set>_uncovered` / `_covered` / `_none`, relative `cover+<n>_<doing>`, forces each member converging on the set (`member+<kind>@<distance>`) and `p0` when the piece moved answered a member before or after. Off unless `covers_read` (the league is unchanged). `check_covers.py`: ALL OK.
  **The walk-in room, expectations written before the run** (`check_cover_room.py`; `6rk/6pp/8/8/8/8/2nQ4/R5K1 w`: Black's knight on c2 attacks the rook on a1; White's queen on d2 guards c2; three queen moves, d2e1, d2e3, d2b4, walk into a fork of rook and queen; fresh minds, rung 4p's switches, 10 seeds, covers on and off):
  - E1: by the mind's second slice, the three fork sets are held regions of its territory, and each fork-walking move carries the predicted loss of its set (covers on).
  - E2: covers on, the fork-walking moves are chosen less often than covers off. (Both arms already read a walk-in as a loss: the queen's own new plan, stoppable, takes a held plan region to contested; covers on adds a set lost.)
  - E3: no boost anywhere: if E2 fails, the representation (its forces' convergence) is what gets looked at, not the bid (the user's ruling).
  **Run 1 (queen on d2):** no test: every mind in both arms took the knight (Qxc2) in its first slice; E1 printed met with no slice read (an empty all(), fixed). It showed a timing flaw: sets named only inside the predictions were held a slice too late; now the world names a walk-in's sets as it reads the board. **Run 2 (queen on f3, 6rk/6pp/8/8/8/5Q2/2n5/R5K1 w; walk-ins f3a3, f3e3):** E1 NOT met: the fork sets were held at the first slice (2/2, every seed), but no walk-in was predicted as a loss (0/2), and E1 was mis-specified: a push's predictions stand (and the register judges them loss or not) only for the push made; for the rest the mind keeps what each leads to (push_leads), and a kind of effect is feared once a predicted loss of it has stood and been lived (loss_rels, anti_update) — the mind learns the loss through failure. E2 NOT met: no walk-in in either arm (0/10, 0/10); fresh minds chose the same move seed by seed in both arms (nothing lived yet to tell them apart).
  **Lifelong rooms (the user, 2026-11-17: "Lifelong rooms"), expectations written before the run** (`cover_rooms.py`: 40 rooms from seeded random games, White to move, no uncovered set, at least one move that would uncover one; a random move walks in 10.1% of the time. `cover_lifelong.py`: one fresh mind per arm, seed 0, covers on and off, rung 4p's switches and v2's want-dreams; each episode a room, White's move and random Black's reply, then the next room; 3 passes of the pool, 120 episodes):
  - L1 (on): after its first walk-in, a cover loss kind (`cover+2_uncovered` or `cover+3_uncovered`) is among the mind's learned losses (loss_rels).
  - L2 (on): walk-ins in the last 40 episodes fewer than in the first 40.
  - L3: walk-ins over episodes 41-120 fewer with covers on than off.
  - E3 stands: no boost; a miss is read in the representation.
  **Results (both arms 120 episodes):** on 11/120 walk-ins (first 40: 5, last 40: 4, episodes 41-120: 6), off 8/120 (4, 2, 4); a random move 10.1%. L1 met late: the cover loss kind learned by episode 35, the first walk-in at 11. L2 met only by one walk-in (noise). L3 NOT met: on walked in more than off. Coverage, as represented, made no difference a mind could use; by E3, the representation is what to look at next (not done).

- **Evidence: games against random Black, with a baseline (2026-11-19; the user: "it needs more evidence, especially in the chess v2
  area"; chose "Games vs random, baseline", accepting_patient, and an expert territory profile "Both, as an arm").** `evidence_vs_random.py`:
  three arms, 12 seeds each (0-11), 10 games per seed, against random Black (RandomSide, 9000 + seed) under the world's own rules (the
  rules' endings, seventh-heaven resignation at the 7th new forced mate, the 300 half-move cap a draw). `mind`: a fresh lifelong mind as the
  play app and league build one (chessduel.new_mind, every decided switch), accepting_patient, no territory profile. `mind_nepo`: the same
  with nepomniachtchi's territory profile. `random`: White plays random legal moves in the same GameWorld. Moves recorded per game, read
  off the board. Analysis afterwards (`analyze_vs_random.py`): per seed, the arm's mean over its 10 games; arms compared seed by seed.
  Seeds 12 not 20: disk (a mind's checkpoint passes 500 MB by game 12; only each run's latest is kept). The smoke run already showed random
  White winning once by resignation (7 new forced mates in a 250 half-move game), so resignation wins alone are not evidence.
  **Expectations, written before the run:**
  - V1: the mind's mean final material balance is higher than random White's in at least 10 of the 12 seeds (both mind arms).
  - V2: the mind wins (checkmate or resignation) more of its 120 games than random White does.
  - V3: the mind loses (0-1) no more games than random White does.
  - V4: after White's moves, the mind leaves fewer of its pieces en prise (a capture by Black that wins material by static exchange,
    python-chess, independent of the mind's own readings) per move than random White does, in at least 10 of 12 seeds.
  - V5 (learning): in the mind arms, games 6-10 have a higher mean balance than games 1-5, in more seeds than not.
  - V6: no direction predicted for mind_nepo against mind; measured.
  **Final (2026-11-20, 120 games per arm, `analyze_vs_random.py --dir evidence/final_baseline`):**
  - V1 met: balance higher than random White in 12 of 12 seeds, both mind arms (p = 0.0005); +15.4 (mind), +15.5 (mind_nepo), +0.25.
  - V2 met: wins mind 109 (97 checkmates, 12 resignations), mind_nepo 114 (99, 15), random White 24 (7, 17).
  - V3 met: losses 0 and 0, random White 11.
  - V4 met: en prise per White move 0.196 and 0.172 against 1.279, 12 of 12 seeds (p = 0.0005); winning captures taken 37% and 38%
    against 11%.
  - V5 NOT met: games 6-10 better than 1-5 in 4 of 12 seeds (balance) and 5 of 12 (en prise), both arms; balance by game number flat
    (mind +18.3 at g1, +12.5 at g10). Traced below ("Why doesn't it get better?"): gains filed as lived losses; fix arm fix_heldloss.
  - V6: no difference (balance 6 of 12 each way; en prise 8-4, p = 0.39).
  Memory (2026-11-19, 16:07): minds reached 2.2-3.5 GB each after 2-6 games, 8.5 GB of 95 free with 24 running; the 12 mind_nepo runs
  were stopped (each keeps its checkpoint after its last finished game; the game in progress is played again) and resume after the mind
  arm (`evidence_vs_random.py --resume`, `evidence_launch.py --after mind --workers 12`).

- **Why doesn't it get better? (2026-11-19, a trace; the user: "as it adds more SOV relations and resolves contradictions and
  conflations, it should be getting better, not staying the same; so that's something to investigate").** Interim, 96 mind games: games
  6-10 no better than 1-5 (5 of 10 seeds each way, on balance and en prise); games not shorter (45.9 -> 50.3 half-moves), mate rate not
  rising, while seconds per game grew 269 -> 1,585. Not the balance measure's artifact (faster mates would lower it: they aren't faster).
  Trace: `evidence_vs_random.py --trace` on seeds 0-2 (evidence/trace/): a checkpoint after every game, each White move's explanation
  (why.py) with how many of its and the top contenders' predicted effects rest on lived losses (loss_rels), and a snapshot of what the
  mind holds after each game (relations by provenance and by shape: concrete push / relative / other; splits, refuted, wants). Same seeds
  as the evidence runs, so its games should match them move for move (determinism). Question: do the relations it adds reach its
  decisions? Two short smoke games: 65k relations held after game 2, 1 lived loss, 0 splits; none of the 9 contenders' predictions at
  the first move rested on a lived loss.
  Determinism: the traced games match the evidence runs move for move (6 of 6 games so far, seeds 0-2): the trace is a window on the
  evidence games themselves.
  **The diagnosis (the user: "diagnose reusability of gained knowledge and learning in future slices"; "map the 'kind' of relation and
  knowledge to what is reused in later slices and how often"):** `reuse.py` (A, B, D) and `experience_vs_fresh.py` (C), on the trace.
  - A. Applicability: the mind after game n against game n+1's positions (replayed in the run's GameWorld, so each move's push concept is
    named as the mind names it): the share of moves on offer it holds any relation about, by provenance; the same for the move made.
  - B. Reach: per game, the share of moves whose (and whose top contenders') predicted effects include a lived loss; routes.
  - C. Experience vs fresh: in later games' positions, the mind as it stood before that game against a fresh mind, each seated at the FEN
    (fresh_seat's way): same move or not; where not, en prise after and winning captures taken (SEE).
  - D. Kinds: every relation held after game n, read after n+1: re-funded (a count grew: met again), unchanged, retracted, or gone
    (dormant relations counted as held), grouped by relation type, provenance, and what its concept and object are about (concrete push,
    relative pattern, fact, prediction, potential, want). Smoke (2 games of 8 White moves; too short to read): re-funded 0-1.8% in every
    group; 66% of relations are `affords` (fact -> push).

- **Improvement is territory (the user, 2026-11-20).** "Based on the theory, the answer should be, in general, 'point territory at the
  problem' ... improvement should be territory. Like overall, gaining territory faster and faster. Throughout time. Recursive-like."
  And: "instead of 'err less and less', it's 'gain territory more and more, better, faster, and cheaper'." The mind acts only for
  territory, and nothing it owned grew when it got better, so nothing drove improvement. Design (not built; to settle with the user:
  the window, what counts as a gain, how far to recurse, the test): better (net territory gained per game or episode), faster (gains per
  slice), cheaper (gains per push or thinking slice, and losses taken on the way), each a region read from the register's own history
  ("my best so far": beating it a claim that takes, falling short contests it), domain-general (no chess knowledge), and recursive (the
  pace of improvement a region one level up). Precedents: zodiac's territory "gained on the discovery of a better plan"; tetris's owned
  correct predictions.
  **Design (the user, 2026-11-20, "design it"; decided: compare against its best, "granular at the plan level" — both the mind's own
  plans and the opponent's; cheaper = moves made, thinking slices and losses on the way; recursion now, one level up; test both arms).**
  Not built. A switch, `Params.improvement_territory` (shared register, default off), read by the agent each slice from records it
  already keeps; no domain knowledge.
  - **A way:** one stretch from a start to an end, with its costs: slices (faster), moves made, thinking slices (slices with no push:
    waiting, asking, experimenting) and territory lost meanwhile (cheaper), and whether it ended well (better).
    - The mind's own plans: a want set -> met (or dropped: ended badly), from sub_log.
    - The opponent's plans, and in general any threat: a region going contested -> held again (or lost: ended badly), from the
      register's history. In chess, a plan of Black's stopped; in tetris, a row threatened and kept; domain-general.
  - **Granular by kind:** each way is filed under its kind (the want's or region's kind: the world's own kind naming where it gives one,
    e.g. plan_square, plan_piece, bearing; else the region's name). Per kind, the best way so far on each measure is the ghost.
  - **Regions:** per kind, `better:<kind>`, `faster:<kind>`, `cheaper:<kind>`, tracked by the agent (given territory): a way that beats
    the best is a claim that takes (held, and the new best; a for-good record, as a won game); one that matches holds; one worse
    contests; a way that ends badly is a loss.
  - **One level up:** `improving`, held while the number of kinds whose best improved this game is at least the last game's; contested
    when fewer.
  - **How it reaches play:** as any territory: contested pace regions open wants and anti-wants; losses of them are felt; the mind's
    lived relations tie pushes and pauses to being ahead or behind (e.g. thinking slices that contest `cheaper:<kind>`). Open question,
    to be read in the test: whether wants on these regions find pushes that serve them, or they act mainly through felt losses.
  - **Test (evidence-first: new evidence):** arms `improve` (improvement territory + held_losses_by_state) and `improve_only`
    (improvement territory alone), 12 seeds x 10 games against `mind`; measures: V5's (games 6-10 against 1-5, balance and en prise),
    each kind's best over games (slices, moves, thinking slices, losses), slices per move. Expectations to be written before the run.
  **Built (2026-11-20).** The user corrected the first build ("the mind creates various 'options' that would improve the
  meta-territory"): improvement is worked for in advance, not only scored after. `SovAgent.improvement_update` (ways, per-kind bests,
  the pace regions settled when a way ends, `pace_improving`) and `SovAgent.improvement_gains`: each option on offer (a push, by the
  effects the forces predict for it; a commitment, by its sequence's effect and length) that would end an open way faster or cheaper
  than the best known for its kind is a predicted gain of 1 per meta-region beaten, added to the option's felt gains in defense_now
  (the path every predicted territory gain takes). Not yet: options generated from recall or imagination; perceived pace doings.
  Smoke (2 games of 40 half-moves, seed 0): 332 ways closed, 36 bests held; first build counted a gain per way ended (44 options a
  slice, gains up to 66, swamping everything); counted once per meta-region it is discriminating: options with a gain, median 10% of
  those on offer in a slice; size at most 5, median 2.
  **Expectations, written before the run:**
  - I1: in `improve`, games 6-10 better than games 1-5 (balance) in more seeds than in `mind` (4 of 12), and in at least 8 of 12.
  - I2: per kind, the best way's cost (slices; moves + thinking slices + losses) falls over games in `improve` and `improve_only`.
  - I3: slices per White move lower than `mind` in games 6-10 (cheaper counts thinking slices), in at least 8 of 12 seeds.
  - I4: no direction predicted between `improve` and `improve_only` (the fix's share); measured.
  **The fix, traced (2026-11-20, `fix_heldloss` traced on seeds 0-2, 10 games each; resumed once for memory, so not exact replays).**
  - H1 first half met: no gain kind left in loss_rels (7-13 genuine loss kinds per seed).
  - H1 second half NOT met as written: the chosen move still carried about 5x the 'feared' effects of an average top rival (1.1-1.6
    against 0.2-0.3; more in 67-72% of decisions). Traced: an artefact of raw counts. The chosen moves are active ones with about 5x the
    predicted effects (6.9-8.6 against 1.3-1.6); as a share of a move's predicted effects, chosen and rivals are feared alike (unfixed
    0.23-0.33 against 0.24-0.33; fixed 0.15-0.18 against 0.16-0.19). So "the chosen move is more feared" (the earlier diagnosis) was
    wrong: the tag is neutral in choice. The fix lowered the feared share (about 0.28 -> 0.17: the gains filed as losses gone).
  - H2 weakly met: balance in games 6-10 above 1-5 in 2 of 3 seeds fixed (s1 +8.4 -> +18.8, s2 +12.0 -> +22.4) against 1 of 3 unfixed;
    en prise better in 2 of 3 in both. Three seeds, resumed runs: no evidence either way.
  - Reading: the gains-as-losses bug was real and is fixed, but it was not what kept the mind from improving; the fear tag never
    discriminated. Improvement as territory (above) is the test of the theory's answer.
  **`improve` results (2026-11-20, 120 games, 12 seeds; evidence/final_improve).**
  - I1 NOT met: games 6-10 better than 1-5 on balance in 4 of 12 seeds (mind: 4 of 12); en prise 5 of 12 (mind 5).
  - Against mind, all games, seed by seed: checkmates 90% against 81%, improve more in 9 of 12 seeds, fewer in 2 (p = 0.065, a trend);
    balance 14.9 against 15.4 (5-7), en prise 0.205 against 0.196 (6-6), half-moves 51.0 against 50.7. The interim "shorter games" (48
    against 54 at 75 games) did not hold. By game number, improve's mates held at 10-12 of 12 after game 2, mind's dipped to 8-9.
  - I3 met at its threshold, not significant: slices per White move in games 6-10 lower than mind in 8 of 12 (p = 0.39).
  - I2 (way records kept for 3 improve seeds and 3 improve_only seeds: the first improve seeds' were deleted with their checkpoints,
    fixed since): kinds whose median way got cheaper from games 1-5 to 6-10: improve 14 cheaper, 9 dearer (faster 3, slower 0);
    improve_only 3 cheaper, 15 dearer. No consistent sign.
  - Reading: this build weighs only the options the forces already offer (a pull on about 10% of options a slice); the user's idea is
    that the mind creates options (from ways lived and from imagining) that would beat its best — not built. Choosing among the same
    options leaves little room to find better ways. Next: option generation.

- **Challenging assumptions, POC (2026-11-20; the user: "Do I really 'have' to lose this knight" ... "challenge the assumption with a
  tool"; "can it reason about what led to the wrong assumption? since it has interpretability"; "let's do a POC and test it").**
  `assume.py` and `Params.challenge_assumptions` (shared register, default off). An assumption: every move on offer leaves one of the
  mind's pieces hanging by its own one-move reading (effects_after and the bearings shown): a loss taken as forced. The tool (POC, my
  reading of "minimax"): two plies over material by SEE (the move's gain less Black's best winning capture after). Broken when a move
  comes out at least even: that move gets a told gain of what the reading said it would lose (region weights, at credulity, through
  defense_now), and why is written: the move prevents each predicted loss (told); "assumption:hanging" conditioned by the resource the
  reading missed (check, captures the attacker, counter-attack, moves the piece, defends; worked). Checked on three hand positions
  (Qxd5 captures the attacker; Rxa8+ check and capture; Nf6+ check and moves the piece).
  Test (`poc_assume.py`): 30 positions drawn from 419 in the mind's 120 baseline games where its move lost material by two-ply SEE and a
  move coming out at least even existed (3-4 a game); fresh minds seated at each, seeds 0-2, on and off.
  **Review (the user, pasting another session's, 2026-11-20), taken before the run:** (1) out of scope for the POC, named: losses
  accepted because a rescue loses on the tally (the boxed rook), and "do I have to keep this position?" (a piece tied to guarding);
  (2) the told gain is paid in region weights (1 + reach), the exchange evaluation only deciding whether the line works (as built);
  (3) the why read from force relations, not chess-teaching names: presses_their_king, lands_on_presser, presses_unbacked_theirs,
  presses_my_pressed_square, pressed_piece_moved; (4) false breaks counted (the tool's save checked by Stockfish deeper), a control arm
  `ask` (the tool asked, its answer not acted on), and the decided switches since the 19th on (held_losses_by_state,
  starved_experiments_go); (5) phase 2: the learned resource kinds fed back into detection, in lifelong minds (the mind needing the
  tool less over time). The first run (old names, no control) was stopped and restarted.
  **Expectations, written before the run:** P1: on, the chosen move comes out at least even (two plies) in more positions than off and
  than ask, in each seed. P2: where an assumption is detected, the tool breaks it in most. P3: no expectation on the kinds; recorded.
  P4: false breaks (Stockfish, depth 12, finds the refuting move loses 1.5 pawns or more against the position before) in a minority.

- **POC v1 result (2026-11-20, 30 positions x 3 seeds, on / off / ask).** Identical in every arm: came out at least even in 45 of 90;
  an assumption (every move leaving a piece hanging, by the mind's reading) detected in 6 of 90 seatings, broken by the tool in all 6,
  and the mind played the tool's move in none (the told gain didn't win; trace interrupted). The forced-loss assumption is rare: in
  most of these losses the mind's reading saw no loss at all — the move was assumed safe.
- **"Assumed" as a provenance (the user, 2026-11-20, from another session: every failure — contradiction, conflation, assumption,
  omission, miscalibration, staleness, fixation — is a belief taken for granted; "almost another provenance: lived, told, imagined,
  [assumed]").** What the mind fills in itself is held as assumed until tested; tested, it becomes told (the tool) or lived, or is
  refuted. Its weight is not a fixed number: "it can't be a static number, it needs to be dynamic based on temperament" (the user).
  Not yet in the formal core (the provenance grades are Lean's graded monad: a separate decision).
- **POC v2 (the user: "POC v2 now"): assumed safety, challenged by temperament.** `assume.challenge_safety`, `Params.open_mindedness`
  (shared register, None: off). Each move whose one-move reading leaves no piece newly hanging is assumed safe; its kind from force
  structure (lands on a square they press or not; takes or not); trust in a kind its record ((held + 1) / (held + broken + 2)); a kind
  challenged while trust <= om / (1 + om). Broken (two-ply net < 0): a told loss of the piece left winnable's region weight, at
  credulity; the kind's record counts it; the SOV writes the move causes that loss (told). Held: counted, the safety told.
  Test (`poc_safety.py`): the same 30 positions; arms off, om1 (fresh minds), om1_ask (the control), om1_life (one mind through all 30:
  its record builds); seeds 0-2.
  First run (2026-11-20) invalid, two bugs of mine, found tracing it: (1) the told loss went to the bare move only, and these minds play
  largely by commitment, a separate option: om1 refuted 1,664 assumed-safe moves and chose exactly what off chose (45 of 90 saved in
  every arm); (2) the record overwrote itself when several moves of one kind were challenged in a position (om1_life ended at "held 1,
  broken 0" for every kind after 323 breaks, and stopped challenging after position 5). Fixed: commitments starting with a refuted
  move carry its loss; the record updates from its current counts. Rerun.
  **Expectations, written before the run:** S1: om1 saves (two-ply net >= 0) more positions than off and om1_ask, in each seed. S2:
  om1_life saves at least as many as om1; its challenges per position fall over the 30 positions for kinds whose record holds. S3: no
  expectation on which kinds break most; recorded.

- **POC v2 rerun (2026-11-20, bugs fixed).** S1 met: om1 saved 64 of 90 against off's 45; position by position 19 saved that off
  lost, 0 the reverse (p < 0.001); om1_ask (asked, ignored) identical to off. S2 not met: the carried mind's trust rose past om1's
  threshold after one held challenge per kind and it stopped challenging (28 of 90 saved): the rule trusted too fast.
- **Calibration fix and assumption metrics (the user: "do 1").** A kind is challenged while its trust is at most om / (1 + om) OR its
  tested cases are fewer than round(5 x om) (an open mind wants evidence before it trusts; om 0 trusts at once). Every assumed-safe
  move is tested silently by the tool (shadow_log, the ground truth); the mind acts only on what it challenged. `--frozen`: trust never
  learned. `assume_metrics.py`: one mind carried through the 30 positions; om 0, 0.5, 1, 2, 4, learned and frozen; seeds 0-2.
  Metrics per run: formation (assumed-safe moves per position), challenge rate, break rate (truth), precision (challenged that broke /
  challenged), recall (broken that were challenged / broken), calibration (Brier of trust against held), cost (tool calls acted on),
  and performance (saved, mean net); learning curves (positions 1-10 against 21-30).
  **Expectations, written before the run:** M1: saved rises from om 0 with open-mindedness, then levels (questioning everything no
  better than a calibrated middle). M2: learned trust is better calibrated (lower Brier) late than early, frozen not. M3 (the user's
  prediction, from the other session): across the arms, saved tracks precision and calibration more than raw challenge rate.

- **Aiming it (2026-11-20; the user, on imagined better ways that changed no move: "discount the funding" of the old best way, then "Aim
  it properly until it works").** Built first as SOV's Anneal (`Params.anneal_rate`: the old best way's lived "causes" receipts
  discounted when a better way is imagined): 301 anneal events in two traced games, identical games — those receipts don't decide
  these moves. Traced the bids (`trace_commit_bid.py`): the mind chooses largely through commitments, a commitment's bid is mostly its
  felt board-territory gain, and two mapping gaps of mine kept new information off them: (1) a tool's told loss (assume.py) was attached
  to the commitments offered when it was computed, once per position, and commitments change slice to slice (a carried mind played
  Qd1-d2, told -12, through a commitment offered later with nothing against it); (2) a meta-territory gain (improvement_gains) reached
  the bare move only, never a commitment starting with it. Both now carried to every commitment starting with the move, every slice.
  Retraced: imagined options changed a gain in 113 slices (36 before), gave 2,059 moves a gain they lacked (150), beat the best 320 times
  (164); the games differ from those without options (material 0 and 6 against 3 and 11: two short games, no evidence either way). The
  traced carried position now plays Bf4-g3, not the losing Qd1-d2. Anneal stays off unless a test calls for it.
  Arm `improve2` (improvement territory + improvement_options + held_losses_by_state), 12 seeds x 10 games, after fix_heldloss.
  **Expectations, written before the run:** I5: games 6-10 better than 1-5 (balance) in at least 8 of 12 seeds; checkmates at least
  mind's (81%). Assumption metrics and POC v2 rerun on the fixed mapping; M1-M3 and S1-S2 as written.

- **The diagnosis, run (2026-11-19, `reuse.py` on the trace, seeds 0-2).** A: knowledge applies later: by games 6-10, 60-95% of the
  moves on offer have lived relations, 20-29% of moves made are split on a condition (openings and short games repeat). B: lived losses
  reach decisions: 70-100% of chosen moves and 85-100% of top rivals carry a predicted effect in loss_rels from game 3-4. D: almost
  nothing is re-funded (affords 1.85M held, 0.0%; seen 0.1-0.2%; causes ~1%; forces 9-15%).
  **Traced (the user: "did you trace it?"):** the chosen move carries more 'feared' effects than its rivals (1.2-3.5 against 0.2-0.8 from
  game 3; more-feared chosen in 80-100% of decisions), and the most-feared kinds include gains: "ends their plan to win the square"
  (271/422/564 times), "reaches a new forced mate". From the checkpoint's prediction records (mind_s0_g3): all 8 loss_rels were stood by
  commitments; 2 are gains: a commitment to keep a2 free of Black's plan (plan_square_a2_none, the region held mine in exactly that
  state: no change at all) and one to reach a new forced mate; stand_prediction filed them as losses because a region held "mine" took
  any predicted effect as a loss (against the user's own ruling in its comment: "a plan ended or stopped is a gain"). The other 6 are
  genuine losses. (A replay from the game-2 checkpoint diverged from the run, 47 half-moves against 51: resuming isn't exact; fresh seeded
  runs are.)
  **Fix (the user: "Yes, plus forced mates as gains"):** `Params.held_losses_by_state` (shared register, default off): a held region's
  predicted effect is a loss only out of its held states; an effect leaving it as it is, or in a held state, never is; nor one the world
  names a gain (`world.gain_prefixes`; plansworld: ("forced_mate",)). On the 8 recorded instances: the 2 gains no longer losses, the 6
  losses still losses. Arm `fix_heldloss` (the mind arm with it on): traced on seeds 0-2 (evidence/trace_heldloss/), to set beside the
  unfixed trace. **Expectations, written before the run:** H1: no gain kind (`_none` on a plan, forced_mate) in loss_rels; the chosen
  move no more feared than its average top rival in games 3-10, in at least 2 of 3 seeds. H2: games 6-10 better than 1-5 (balance and
  en prise) in more of the 3 seeds than the unfixed mind (which improved in 1 of 3 on balance).

- **Evidence, leg 3: territory (2026-11-19; the user chose the arms "No territory at all", "Opponent's plans off", "Own bearings off",
  "Felt losses off", "A filter in give()", and Tetris as the second domain).** Switches, default on (a seeded smoke game of the full mind
  replays exactly): `Params.territory` (shared register, analogy/molecules: off, every region is perceived and none is ever held,
  contested or lost; no ownership slot opens (Territory.open_slots) and no want is offered for being its own (SovAgent.own_candidates).
  Territory's three sources — give(), owned predictions, claims — all end in the register, so the one switch cuts them all) and
  `world.territory_kinds` (plansworld.give: which kinds it tracks; None, all). Arms, each the `mind` arm with one change, 12 seeds, 10
  games, paired by seed: `terr_off` (territory False), `terr_no_plans` (every kind but the opponent's plans), `terr_no_bearings`
  (world.bearings_read False, the existing switch), `terr_no_felt` (defense_still and defense_gains off: territory still wanted, a
  predicted loss not felt before it is lived). Smoke (seed 0, 24 half-moves): balance +10 full; 0, +5, -3, +5 in these arms.
  **Measures, fixed before the run:** as the operator ablations (balance, en prise per White move, slices per White move, per seed, sign
  test against `mind`, "makes a difference" = mind better in at least 10 of 12 on balance or en prise), plus wins by checkmate and the
  competency measures (competency.py).
  **Expectations, written before the run:**
  - T1 (terr_off): with nothing its own, the mind plays without purpose: balance near random White's (+0.25), en prise near random's
    (1.28 per move), few mates; worse than `mind` in all 12 seeds on balance and en prise.
  - T2 (terr_no_bearings): pieces left hanging are no loss: en prise per move higher than `mind` in at least 10 of 12 seeds.
  - T3 (terr_no_plans): Black's threats are no loss: balance lower than `mind` in at least 10 of 12 seeds; en prise higher.
  - T4 (terr_no_felt): losses are learned only by living them: more en prise than `mind`, most in games 1-5 (before losses are lived).
  - Second domain, Tetris (`tetris/evidence_territory.py`): run.py's mind, loop and switch set (SWITCHES, acceptance 6, luck 0.7), fresh
    per seed; arms `on` and `off` (Params.territory False); seeds 0-7, 4,000 slices each (the clean5 run had earned 15 luck steps and
    cleared 4 rows by then). **Measures, fixed before the run** (free luck can't count: a mind earning less keeps luck high and gets more
    free clears): clears its pushes made (`world.made_events`) and clears made and predicted (`world.earned`), per seed, sign test; also
    rows, clear events, games over, luck at the end, wants. Smoke (seed 0, 500 slices): identical counts in both arms (2 pushes each:
    luck did the clearing so far); off held 0 regions and set 0 wants against 74 and 16.
    **Expectation T5, written before the run:** off makes fewer clears of its own (made_clears) and earns fewer (earned) than on, in at
    least 7 of 8 seeds; its luck stays higher at the end.
    Open (for the user): run.py's switch set is from 2026-11-12; switches decided since in chess v2 (defense_still, defense_gains,
    region_weights, plan_as_pull, patience_reach, explained_needs, push_slots) aren't in it. The user, 2026-11-19: "not yet" — tetris
    runs on its own set for now.
    **Luck 0.7, 4,000 slices (7 of 8 seeds in; 2026-11-19):** T5 failing as written: off made more clears of its own in 5 of 7 seeds.
    Traced (seed 3, 13 against 22): the two minds clear nearly the same (clear events 49 and 47); the difference is which clears count as
    made by pushes, and that is not independent of luck as I claimed: a mind that earns a few early lowers its luck, so fewer pieces land
    well for free, so more clears must be pushed, so more are earned, and luck falls further (a snowball). Totals, 7 seeds: clear events
    342 on, 335 off; rows 37 on, 31 off (on ahead in 4 seeds, off in 1, 2 ties); pushes 1,529 and 1,333. Reading: no clear difference at
    luck 0.7 in 4,000 slices, where luck dominates (about 150-260 pushes in a run).
    **Luck 0, 10,000 slices (the user, 2026-11-19: "run tetris longer at luck 0"):** every piece the mind's, no luck to snowball. Seeds
    0-7, both arms, `evidence/territory_luck0.jsonl`. **Measures, fixed before the run:** clear events and rows cleared (every clear is
    the mind's at luck 0), games over (the well filled; fewer is better), pieces placed; per seed, sign test.
    **Expectation T6, written before the run:** on clears more (clear events and rows) and fills the well no more often than off, in at
    least 6 of 8 seeds. (For scale: the README's random pushes at luck 0 made 3 rows in 12,000 slices.)

- **Evidence: operator ablations (2026-11-19; the user: "I need proof or evidence that the operators that 'are' in use are making a
  difference"; chose Attest, Retract, Differentiate and the meta layer, and new Params switches).** The census of a 12-game mind
  (`operator_ablation/census*_g12.json`): 71k told entries, 56k retractions, 151 splits (147 from lived contrast, 124 in the last third),
  13,690 meta molecules (886 parkings). New shared switches `Params.differentiate` and `Params.retract` (analogy/molecules, default on: a
  seeded smoke game replays exactly). Arms, each the `mind` arm with one operator off, same 12 seeds, 10 games: `abl_attest`
  (credulity 0: told evidence funds nothing; confound: credulity is also the planner's belief in a told way), `abl_retract`,
  `abl_differentiate` (no splits, lived contrast and the meta op), `abl_meta` (no meta molecule of any of the 11 kinds forms; splits from
  lived contrast stay). Run after the mind arm, 12 at a time.
  **Measures, fixed before the run:** per seed, the mean over its games of (a) White's final balance, (b) White's pieces en prise per
  White move (SEE), (c) slices per White move (the mind's time to act: waiting, asking, looping), each compared with `mind` seed by seed
  (sign test); and the same over games 6-10 alone (the operators' records build up late). "Makes a difference" = `mind` better in at
  least 10 of 12 seeds on (a) or (b) (two-sided p about 0.04); fewer is reported as no demonstrated difference, whatever the means.
  **Expectations, written before the run:**
  - A1 (Attest): without told evidence the mind is worse: lower balance and more en prise than `mind`; commits rarer.
  - A2 (Retract): without retraction, relations whose evidence lapsed keep pulling: more slices per White move, lower balance.
  - A3 (Differentiate): without splits, worse in games 6-10 most (splits come late): lower balance there than `mind`.
  - A4 (meta): without the meta layer, stuck and looping states aren't noticed: more slices per White move; balance lower.

- **Evidence: competencies (2026-11-19; the user: "does the mind handle conflations, handle contradictions, follow causes and enables
  relations, things that an average human might do"; "DO IT").** The headline claims of the ablations; game results are secondary.
  `competency.py` reads each run's latest checkpoint (after its 10th game) and its jsonl (game boundaries by slice). A fifth ablation arm,
  `abl_subwants` (Params.subwants off: no nearer want set for what would enable the want held; the planner's known ways stay), joins the
  queue. **Measures, fixed before the ablation runs:**
  - Contradictions: the confirmation rate of the mind's predictions (`prediction_log`), games 1-5 and 6-10; contradictions taken per 100
    slices (`und.belied`); relations refuted (`und.refuted`). Against `abl_retract` and `abl_attest`.
  - Causes and enables: root wants reached per 100 slices (`reached`), all games and 6-10; wants set and the share met (`sub_log`).
    Against `abl_subwants`. Note (found in the smoke, before any ablation ran): `sub_log`'s "set" mixes territory wants that won the
    tournament (own_subwant: a root want, or a stacked one if a want is held) with the planner's nearer wants (Params.subwants); the
    ablation removes only the latter (the backward step from a known way's missing conditions), so "reached" is the measure and the
    set/met counts are descriptive.
  - Stuck: slices per White move (above). Against `abl_meta`.
  - Conflations: splits and conjunction splits, descriptive only. Chess splits come from lived contrast on push histories that carry no
    time, so before/after a split can't be read from the games; the meta layer's outcome records are empty in chess. The clean test is a
    designed room (one move good under a condition, bad without it, where the condition is not already a felt loss of territory, else the
    room tests territory, not Differentiate): not built yet.
  **Expectations, written before the run:**
  - K1: the mind's prediction confirmation rate is no lower in games 6-10 than 1-5, in more seeds than not (it stops predicting what it
    was contradicted on).
  - K2: `abl_subwants` reaches fewer root wants per 100 slices than `mind`, in at least 10 of 12 seeds; its balance lower.
  - K3: `abl_retract` and `abl_attest` take more contradictions per 100 slices than `mind` (stale or unfunded relations go on being
    acted on), in at least 10 of 12 seeds.
  The first reading (mind seed 1 after 7 games, a smoke of competency.py): confirmation 0.94 then 0.94; 100 wants set, 34% met;
  reached 0.79 per 100 slices (1.63 in games 6-7); 17 splits, 6 conjunctions; 21 contradictions, 17 refuted.
- **Learning from lived losses, against Stockfish** (2026-11-21; the user: lived losses thrown away is a bug, "A, through its reasons",
  "fix the check reading too", "WORK HARDER"; evidence/REPORT.md sec. 6). Arms `lived` (Params.lived_loss_lessons), `lived_check`
  (+ plans.THROUGH_CHECK), `lived_open` (+ open_mindedness 1 and held_losses_by_state: lived losses judge the assumed-safe kinds of
  move, assume.lived_feedback); opponent `sf:3:1:1`, seeds 0 and 1, 3 games, traced, against the plain mind's traced seeds 0 and 1.
  Found after game 1 (seed 1): trust in "a capture landing on a square they attack" 0.10 (1 held, 17 broken), the other kinds 0.48-0.67.
  **Expectations, written before games 2-3 finish:**
  - L1: `lived_open` makes fewer losing captures onto attacked squares (SEE < 0 for the capture) per White move in games 2-3 than in
    game 1, in both seeds; and fewer than `mind` in its games 2-3, in both seeds.
  - L2: in games 2-3, `lived_open` challenges a larger share of the captures onto attacked squares it was offered than in game 1.
  - L3: material lost on such captures (SEE) per game falls from game 1 to games 2-3 in `lived_open`, not in `mind`.
  Two seeds, three games: a direction and a trace, not significance; a confirming run takes the calibrated opponent and 12 seeds.

## Steps

1. `chess_board/` (Rust, pyo3 + shakmaty): the board. `check_chessboard.py` against python-chess: legal moves, push, FEN, attacks, check, mate, stalemate, pressure.
2. `rustboard.py`: warpchess's interface over it, for a single 8x8 board (no sides, flips or crabs).
3. The domain layer, copied and adapted: `warpworld.py` (single-board readings), `plans.py`, `plansworld.py`, `plansgame.py`, `gameworld.py`, `duel.py`, `tool.py`, `dream.py`, `imagine.py`, `shoes.py`, `carry.py`, `pairs3.py`, `offers.py`, `potential.py`, `pieceminds.py`, `rung0.py`, `rung1d.py`, `rung4.py`, `rung4p.py`, `dream_worker.py`, `rooms3.py`. Every change listed in `CHANGES.md`.
4. Checks before any games: `check_plans.py` (plans against a full search, including mate in one and forced mate in two), `check_plansgame.py`, and a seeded game compared before and after each speed change.
5. Games from the start, with expectations written first.
