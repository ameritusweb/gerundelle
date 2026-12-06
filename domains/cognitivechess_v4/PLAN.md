# cognitivechess_v4: the site's chess mind on the Rust core

The user, 2026-11-28: "Can you also figure out the code for the site mind? And port it to use the Rust core; into cognitivechess_v4".

## The site mind's code

`site/` is site/chess's `bundle.txt` unpacked: the code as served on 2026-11-21 (48 files), run in the browser by Pyodide as
`web_chess.Game`. The mind:

- built by `rung4p.build(seed, None, dreams=True, half_moves=300, me=...)`, a fresh mind each game;
- `chessduel.configure(a, PROFILES["accepting_patient"], load_territory("nepomniachtchi"))`: every switch the user had decided on, the
  temperament, the nepo territory mapping;
- `best_mind.apply(a, w, best_mind.SITE)`: evidence arm lived_f5's switches (`best_mind.SWITCHES`) plus the two site fixes
  (`no_loss_wants`, `contested_losses`);
- `w.RESIGN_AFTER_NEW_MATES = 0`; mates read by the page's Stockfish (`mate_oracle` through `js.sfMate`) when the page has it;
- the board: the Rust board compiled to WebAssembly (`chess_board.py` over `js.WasmBoard`); the mind pure Python (`GERUNDELLE_PURE=1`).

Against today's code (2026-11-28): `plansworld.py` 961 -> 2435 lines (1532 differ), `sov_agent.py` 3337 -> 3865 (596), `molecules.py`
5897 -> 6337 (472), `plans.py` 361 -> 933, `assume.py` 323 -> 848, `why.py` 303 -> 458; 20 of the 39 Python files outside python-chess
the same. Every change since, from the sessions' transcripts: `cognitivechess_v3/changes/CHANGES.md` (changes_from_transcripts.py).

## Desktop stand-ins (labelled)

- `site/js.py`: the page's `js.sfMate(fen, depth)` answered by the local Stockfish at the same depth.
- The board: the native build of the same Rust board (`cognitivechess_v2/traces/rust_w`; no build of 2026-11-21 survives; today's and the
  2026-11-16 build gave the same first moves).

## Rungs

The user, 2026-11-29: "Why not just copy the Rust core to v4 and edit it there?" — so v4's core is its own copy, edited until it
reproduces the site's Python; v3's core stays as it is (proven against today's code), and today's code isn't involved.

- **R0, the reference.** `r0.py --code site`: the site mind as the page runs it (web_chess.Game), the world seeded, White scripted, the
  whole mind digested after every think, pure Python.
- **R1, the core copied.** `core/`: v3's `mind_tick` crate (source), `mind_core.py`, `world_core.py`; built into `core/kernel_build`.
- **R2, the core reproducing the site mind.** `r0.py --code site --core v4` (mind_core.install after new_mind): digests identical to R0
  think by think; each difference fixed in v4's copy (the core reproducing the site's older molecules / sov_agent where they differ from
  today's; CHANGES.md says what changed between).
- **R3, the world's readings.** `world_core.py` ported to the site's plansworld (today's patches functions the site's hasn't), checked
  the same way.
- **R4, playing.** The v4 mind against the site mind as served (site_server.py's match): the same moves, and its time a move.

## State

- **R0 passes** (2026-11-28): `r0.py --code site`, seed 7, White scripted (the first legal move in UCI order, through the page's
  `human()`), 60 thinks: two runs identical think by think, once the want-dream log's wall-clock seconds are left out of the digest.
- (Superseded, 2026-11-29: the today's-code route.) **R1 begun:** `r0.py --code today` (the bundle's `web_chess.py` on today's modules; today's own switches off by env: NEWS_IN_WATCH,
  NEWS_BY_CHANGE, LIVED_RELATIVE, SERVED_SUBWANTS). Params: today's has 33 fields the site's hasn't, all default off; the 236 shared set the
  same. The world's settings: compared on the leaf class only so far (to redo over the MRO). The boards first differ at think 20 of 60.
- Next: the first behavioural difference before think 20 (the digest without today-only attributes and `mind.p`), each traced to its change
  in cognitivechess_v3/changes/CHANGES.md and switched; the world's settings over the MRO; R0's files regenerated (an old run overwrote
  them after the digest fix).
- **R1 done, R2's tournament matches** (2026-11-29): `core/` built; `r0.py --code site --core v4`, seed 7, 60 thinks: the boards the same
  at every think, and every level's bids identical (largest difference 0.0) with the same winners. v4's edits to the core for the site's
  mind: `api.rs` (the records let go only with kind_counts), `meta_observe.rs` (Meta.boundary without molecules.Situation),
  `tournament.rs` (anti_own_targets off: Mind.support's own targets; kind_counts off: the guard removed, ids.qk the identity as
  Understanding.qk is), `understanding.rs` (the guard, the same), `mind_core.py` (the site's Params given the 33 later fields at their
  off values; the records let go only with kind_counts; defense_now's block found by the site's markers, the core's extra agent
  attributes let go; **Phases.observe for the hand-written phases left the site's Python**, not built in the core yet).
- Next: the whole mind's state compared as test_r2 compares it (the core's records by content, its OrdDicts as dicts, its caches
  skipped); the hand-written phases in Rust; world_core.py for the site's world (60 thinks: 27s on the core, 36s pure — the world's
  readings are the rest); then the match against the site mind as served (the same games expected).
- **The mind's state** (2026-11-29): r0's digest now compares as test_r2 does (the core's records by content, its views as plain
  dicts, its caches skipped; the site's own Params fields), each attribute's contents and its iteration order apart. 60 thinks (seed 7):
  all 211 attributes identical in content. Two full games (seeds 7, 11; 249 and 243 thinks): the boards identical throughout, but
  push_predicted / sequence_predicted (the same entries, another order) and later mind.pool / und.log differed.
- **The site mind isn't deterministic run to run, by itself**: two pure runs part at the 84th push_predictions call. Traced: the native
  board's press_map (and reach) are built from a Rust HashMap seeded at random per process — the same position gives its squares in
  another order each process (three runs: [6, 38, 36, ...], [19, 12, 16, ...], [12, 40, 16, ...]); plans.gains iterates it, so the plans a
  move creates came in another order. Fixed in v4's copy of the site code (the user: "sure, continue"): `rustboard.py` returns press_map
  and reach in sorted order (the same contents). So v4's reference differs from the served bundle only in that order, which the bundle
  didn't keep fixed.
- Open: the core's run holds one more memo entry than the pure run from slice 1 (the core asks the world one reading the Python
  doesn't); the hand-written phases in Rust; world_core.py for the site's world (two full games: 512 s on the core, 510 s pure — no gain
  yet: the time is in the world's readings).
- **The state matches** (2026-11-29): two full games (seed 11, 243 thinks; seed 7, 249 thinks), the site mind pure against it on v4's
  core: every attribute identical in content at every think, the boards the same throughout. The last difference was one activation
  one ulp apart (seed 11, think 214, anti:held_unstoppable): every write of it traced — the decay 0.5 ** (1/h), h identical in both;
  LLVM had rewritten the core's pow(0.5, x) as exp2(-x) (math.exp2(-1/h) = the core's value, Python's pow one ulp off it). Fixed:
  `py.rs` pypow, the C runtime's pow with the base hidden from the optimizer (std::hint::black_box), used for every Python `**` the
  core reproduces. Left: four sets iterated in another order (und.last, und.before, the sets in mind.boxes' values, mind.index), the
  same members; each read only by membership, unions, counts or a union then sorted (traced), so the order changes nothing.
- **Speed** (2026-11-29; the user: "the speed should be at least 5x faster"; "the world's reading has to be ported whole, as bitsets in
  Rust, not piece by piece"). Timed without the digest (it was 36 s of a 61 s profile): 60 thinks, seed 11 — the site mind pure 14.0 s,
  v4 5.0 s (2.8x). The mind's tick on the core ~16 ms a think; the rest the agent's perception and the world's readings, Python.
  Ported so far into v4's own board crate (`board/`, chess_board's copy, built into board/kernel) and routed by `site_world.py`, each
  checked against the site's Python on every call (no disagreement): gains (10,230), there (112,992), one_move with its order (524),
  read_plans' stoppable scan (7,274), the mate prefetch (365; parallel engines, each search a new game as the page's sf_bridge.js does —
  the stand-in js.py fixed to do the same, and reading Stockfish as the bridge does, over a plain pipe); press_map / reach in square
  order from the board itself; the labels remembered. Left: the world's whole reading, as bitsets in Rust, in this order —
  1 WarpWorld.read_forces (presence, bearing, exerting, unique, files, material); 2 effective_bearing (the exchange search, reach
  weights); 3 read_plans whole (one_move, the scan, stalemate); 4 read_covers; 5 strategic.readings; 6 the same per move on offer
  (effects_after, push_predictions). The mate searches' wait (~18 ms a think) is close to a floor: the reading comes right after the move.

## Strength (2026-11-29)

Measured as Stockfish's top-1 share (depth 16) of a mind's moves in games against the site mind as served (match.py, seeds 200-203,
colours alternating; top1.py). The site mind against itself: 14.5% (match_s200). match.py first drew a game whenever a threefold
repetition could be claimed; now only when it happens (the position a third time) or at 100 half-moves, as the site's world does.

- The site mind's build on today's code with the play app's switches (match_server.py --code today --app): 23.6%, and it won 4-0.
- `Params.commit_yields` (v4, site/g: a commitment's step yields to the stakes, as an experiment's does; off by default): no gain,
  10.8% against the site mind's 12.3% in the same games. Traced where it acted: game 1, 10...e5 (-182) gave way to exd5 (-327); game 2,
  10. Ng1 (-200) to Rg1 (-132). The stakes it yields to read one move ahead, so they share the readings' blind spots (forks, a
  defender driven off). Left off.
- In the site mind's own games, a commitment's step is Stockfish's top-1 in 5% of cases (59 of game 3's 99 moves), the tournament's
  top move in 21%.

## Playing it (2026-12-03)

`play_core.py`: a tkinter window to play the strongest measured build — the play app's build on today's code (sec. "Strength": 23.6%
top-1, 4-0 against the site mind) — on v4's core. It makes the mind in-process with the same calls match_server.py makes for
`--code today --app --core v4` (r0.setup, play_turn.switches, world_core.install, r0.build, match_server.app_switches, mind_core.install)
and plays it as the page does (web_chess.Game.human / think), its explanation (why.explain) in the Why panel after each move, a blunder
check beside it (Stockfish depth 14, for the person only), New game lifelong, Save mind (save_mind.save) into
`play_core_traces/<start>/` next to games.pgn and why.txt. Found building it: mind_tick's pyclasses are `unsendable` (bound to the
thread that made them), so every touch of the mind runs on one worker thread and the window only draws what that thread sends
(position, balance, the pieces' bearing gerunds). `play_core_check.py` checks it without a person: headless three moves, or `--window`
(New mind, a click-made move, the mind's answer with its verdict, New game, Save mind). Checked 12-03: seed 7 as Black answers
1. e4 with d5 in 4 slices, 1.4 s; as White opens Nc3; identical to the match_server process's moves.
  cd cognitivechess_v4; set PYTHONHASHSEED=0; python -X utf8 play_core.py

**Territory assumptions on the core (2026-12-03; the user: "it needs to be in Rust").** On the core the module's molecules were paid
only once territorialchess added the `serve_hook` (territory.rs, kernel_build_hook), and even then nothing was asked: the core's
`Inquiry.suggest` (inquiry.rs) had no `Params.ask_experiments` branch, so the question `q:causes:territory:<kind>` suggested no
`exp:ask` experiment, and the ask path (sov_agent: the ask kept in the invitations, the experiment's step, conflict_mitigation's yield,
Inquiry.result) never started. Built: the branch, as Python's (the asks on offer about the concept, sorted, each the experiment's one
step; the flag read tolerantly, since the site's Params predate it; backup `inquiry.rs.before_ask_experiments`), into its own kernel
`core/kernel_build_ta` (build_ta.log; the shared `kernel_build` and `kernel_build_hook` untouched). Checked by `ta_core_check.py`, the pure
mind and the core mind in lockstep with the module on (the same seed, White scripted or an opening, every slice compared: board, the
assumption molecules in the pool, the ask experiments, cued / won / asked): seed 7, 6 decisions, and seed 11 with an opening, 8 decisions,
no difference at any slice (ta_core_check_s7.txt, ta_core_check_s11.txt: the same moves, cued 18 and 27, 1 ask each, told right, won 6 and
20). The other session's "390-410 cues, none asked" on the core was this missing branch: with it the core cues as the pure mind does.
`play_core.py` plays this mind (the box "territory assumptions", on by default; an ask made during a move is written under that
move's explanation: the kind, the tool's verdict, the slices it cost, the trust before and after). Without the flag the kernel's path is
the hook kernel's; without the module, the shared kernel's.

**Series, plain build vs the saved territory-assumptions mind (2026-12-03, ta_vs_plain.py, ta_vs_plain/series5):** five games back to
back, both minds lifelong (the page's new game between games, each mind saved after each in minds/), White the plain build fresh, Black
the mind play_core.py saved after its three games against the user (mind_g3_m046_end.pkl). 4.5-0.5 for the plain build: 1-0 (101
half-moves, a replay of the first match game: deterministic minds from the same states), 1-0 (117), 1-0 (169), a draw at the 300
half-move cap with Black fifteen points up and Stockfish seeing mate for Black from about move 110 (an unconverted win: to trace), 1-0 in
7 half-moves (1.Nc3 e5 2.d4 exd4 3.Qxd4 Ke7 4.Qe5#). Black asked the tool in none of the games; its ask experiments formed and 58 yielded
under conflict_mitigation 10, three of them about territory kinds. Judge (Stockfish depth 14, per game in judge_<k>.json): in the long
games Black's top-5 share matched or beat White's (59/84 against 45/85 in game 3); the results came from single moves.
**Traced (the user: "did you trace if it's a bug?"; probe_effects.py on fresh minds in the positions, the live explanations, the saved
minds' records; replay_series.py replays the series on the Black mind with the yield test logged — the mind reloaded from a save does
not retrace the live one past its second decision, the series' replay from the original save does):**
- *3...Ke7 into mate (game 5).* The world read `black_king_e8_bearing_mated` for it (a fresh mind feels it at -112). The live mind felt
  the mate at 27: its lived trust in the kind bearing|mated was 0.25 (effect_record [0, 2]: two mate predictions that didn't come, the
  opponent not delivering) — trusted_effects, by design. And "the tool +58": assume.challenge_fear cleared the fear — net_after, a
  two-ply SEE of captures, found nothing lost after Ke7 and told a gain of everything feared (the king's weight at credulity), so the
  move's felt value became +35.6, the best on the board, and the running experiment's step did not yield (yield_by_felt: the step was the
  felt best). **Bug:** a fear the mate search read is cleared by a material reading that never asks whether the opponent mates.
- *18...Qxe4+ (game 1).* "Their plan to win the piece on e4 unstoppable" weighed 0.5: plansworld.region_weight weighs `plan_piece_<sq>`
  by the piece of the mind's own standing on sq now; the queen isn't on e4 before the move, so the plan weighed 1 (x the kind's trust 0.5),
  while ending their plan on b4 regained 19.6. **Bug:** a plan to win the piece the move itself puts on the square weighs 1 (plan_via has
  the "what would stand there" reading, via_now; plan_piece doesn't).
- *10...Nxc2+ (game 2).* The knight on c2, attacked by the queen and covered by nothing, reads `pressed`, not hanging: _bearing_core
  counts, after their capture, the best capture it "enables" for the mind anywhere — dxc5, which was already on offer before the move —
  so the exchange reads even. **A reading to decide, not a bug by its own definition:** the enabled capture isn't new (the tool's
  NET_NEW_ONLY principle, "blame only where the move made a difference", isn't applied here). The move was then valued +48 for the check
  freeing the queen.
- *14...Kd8 (game 2).* A commitment's step; commitments don't yield (commit_yields measured worse, left off). Its felt +6.5 counted the
  queen on h4 at "their plan to win the piece on h4 unstoppable 2", the queen already read hanging before the move (a held-state loss is
  no new loss), while the retreat Qa4 regained 12.7 — the commitment's score at the top outranked it.
No fix built; proposed with the trace: (F1) a fear carrying a mated / endangered bearing is not the two-ply tool's to clear (assume.py,
a module flag as NET_NEW_ONLY); (F2) `plan_piece_<sq>` on a square empty of the mind's pieces weighs the piece that would stand there
(plansworld, a world flag as via_now); (F3) the enabled capture in _bearing_core only where the capture newly enables it (design).

**The territory and gerund editor (2026-12-03):** built into the debugger (DEBUGGER.md, "The territory and gerund editor", D17-D26):
`edited_territory.py` (the world module), `territory_editor.py` (the window, opened from the debugger's top bar), `edited_territory_check.py`
and `debugger_check.py --editor` (the checks). A territory composed from the world's own primitives is given to the world, never told to
the mind.
**The lived effect record (SovAgent.trusted_effects) traced (2026-12-03; the user: "so trusted effects is broken"):** the record judges each
predicted felt effect at the watch's end by its exact name — held if the name is among the watch's diffs or stands in the facts then,
broken otherwise (sov_agent.watch). On the saved Black mind after the series every loss kind sits at the bottom of the record
(plan_piece|unstoppable [2, 28] -> 0.09, bearing|mated [0, 2] -> 0.25, cover|uncovered [0, 3], plan_stopwin|none [0, 3]) and every quiet
kind at the top (struct|none [95, 0] -> 0.99, plan_tempo|none [113, 3] -> 0.97). trace_effect_record.py over 31 decisions of the series'
first game: 47 broken verdicts, all "never shown" — the predicted state never appeared in the watch's diffs nor stood at its end. Probed on
the decisive move (probe_effects.py --play): after 18...Qxe4+ the world's own reading shows `plan_piece_e4: none` before and after the
move and after 19.dxe4 ("black_queen_d8: present -> captured"), while effects_after had predicted `plan_piece_e4_unstoppable`: the
prediction and the reading name the same loss differently (the plan to win a hanging piece is carried by the piece's bearing in the
reading, dedupe_piece_plans; "hanging" predicted where the reading says "trading"), and a loss that is executed leaves no state to stand.
So the most accurate loss predictions are scored broken, their kinds' trust collapses, and the mind discounts exactly the losses it should
fear; the quiet kinds, read in the same vocabulary, are confirmed. That is what put 3...Ke7's mate at 27 of 108. **Not a design flaw of the
record's idea** (trust from one's own lived record); **a flaw in how held is judged**: by name at the horizon's end instead of by the
region's state in the push's own slice, in the reading's vocabulary, with an executed loss counted as the prediction come true. Fix proposed,
not built: judge each predicted effect at k = 0 against the world's reading of its region (the same reading effects_after predicts), and
count a loss realized within the watch (the piece captured, the plan made) as held. Shared code (sov_agent.watch): a switch, backup, suite.

**Against Rebel 14.2 (2026-12-04, vs_rebel.py; the user: "can you play the plain mind vs the Rebel UCI?"):** the plain build on the core,
fresh, one game each colour, Rebel at a fixed depth 4 (my choice; no earlier run recorded a Rebel setting), book off, its best move every
time. 0-2: as White lost in 27 (knight shuffles in the opening, a slide to -6 by move 14, then 22.Ne4 into the fork 23...Nc2+ winning the
queen); as Black lost in 72 (the queen out alone by 8...Qa3, 9.Nb5 attacking it with the Nxc7+ fork behind, 9...Kd8 a commitment's step
leaving it to 10.Nxa3: its felt sum counted the queen at 22 against 30 for parrying the fork, and every retreat carried the landing-square
plan at weight 1 and a told loss of 11 from the challenge). Judge (depth 14): mind 16/27 and 46/71 in the top five, Rebel 26/27 and 45/72;
the long Black game's blunder counts inflated on both sides by mate scores. The same readings as the series' losses, against an outside
engine. Out: vs_rebel/white_d4, vs_rebel/black_d4 (game.pgn, moves.jsonl with explanations, judge.json).
