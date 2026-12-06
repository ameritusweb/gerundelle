# Cognitive chess v4

The chess mind people play on the site, on today's code, with its tick in Rust, and the instruments built around it: territory
assumptions, confliction, a step-through debugger with a territory and gerund editor, and a play app. The account is `PLAN.md`,
`TERRITORY_ASSUMPTIONS.md` and `DEBUGGER.md`.

## What is here

- **The mind:** cognitive chess v2's world and mind (`domains/cognitivechess_v2`: plansworld, plans, assume, dream, the Rust chess board)
  on Gerundelle `reference/v6`, configured as the site's page configures it (`r0.py --code today`: `web_chess.new_mind` from the site
  bundle in `site/app`, the play app's switches, `play_turn.switches`).
- **The Rust core** (`core/mind_tick`): the whole Gerundelle tick in Rust, rung by rung (`PLAN.md` R0-R6; the user's choice A, 2026-11-26),
  each rung checked identical to the Python mind slice by slice; `core/mind_core.py` installs it on a built mind, `core/world_core.py`
  the world's readings. The source here carries the serve hook (`territory.rs`) and the ask-experiment branch (`inquiry.rs`) that the
  territory assumptions need; built, it is the kernel `play_core.py` runs on.
- **v4's own board** (`board/`): the site's plan readings on a Rust board (`site_world.py`).
- **Territory assumptions** (`territory_assumptions.py`): what the mind counts as territory as SOV molecules, challenged through the tool
  (Stockfish's told verdict per kind), the mind deciding when to ask through experience (`Params.ask_experiments`, `conflict_mitigation`).
- **Confliction** (`confliction.py`): pairs of kinds in conflict over the push in play as subjects of the meta layer, lived and told
  verdicts, compromise as anti-wants.
- **The debugger** (`debugger.py`, `debugger_check.py`, `DEBUGGER.md`): the mind stepped slice by slice, and inside a slice at every bid
  change (the mind's own `_bid_log` hook), panes for the felt parts, the assumptions, conflictions, conflations and splits; run-until
  breakpoints; an event per step.
- **The territory and gerund editor** (`edited_territory.py`, `territory_editor.py`): a territory composed from the world's primitives and
  given to the world, never told; the mind adjusts through the register alone.
- **The play app** (`play_core.py`, `play_core_check.py`): play the mind on the core in a tkinter window, with its explanation of every move,
  a blunder check (Stockfish, for the person, never the mind), New game lifelong, Save mind.
- Instruments: `ta_core_check.py` (the pure and the core mind in lockstep), `ta_vs_plain.py`, `vs_rebel.py`, `cf_run.py` (the world-level
  counterfactual verdict), `eval_moves.py`, `fsm_match.py`, `timing_probe.py`.

## Build

Rust and `maturin` (`pip install maturin`). Three crates, each built once as a Python module:

```
cd ../cognitivechess_v2/chess_board && maturin build --release
pip install --target ../traces/rust_w target/wheels/chess_board-*.whl        (today's code puts traces/rust_w first on the path)
cd ../../cognitivechess_v4/board && maturin build --release
pip install --target kernel target/wheels/chess_board-*.whl                   (v4's own board, for --code site)
cd ../core/mind_tick && maturin build --release
pip install --target ../kernel_build_ta target/wheels/mind_tick-*.whl         (the kernel play_core.py loads: MIND_TICK_DIR)
```

Stockfish: set `STOCKFISH` to the executable (the blunder check, the mate oracle, the territory assumptions' tool).

## Run

```
cd domains/cognitivechess_v4
set PYTHONHASHSEED=0
python -X utf8 r0.py --code today --seed 7 --thinks 20 --out r0_today.jsonl     the mind played deterministically, digested
python -X utf8 play_core.py                                                      play it
python -X utf8 -u play_core_check.py                                             the play app checked without a person
python -X utf8 ta_core_check.py                                                  the core against the pure mind, slice by slice
```
