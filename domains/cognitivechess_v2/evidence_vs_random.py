"""Evidence: games against random Black, with a baseline (the user, 2026-11-19: "it needs more evidence, especially in the chess v2 area";
chose "Games vs random, baseline", the accepting_patient temperament, and an expert territory profile "Both, as an arm").

Arms, every one against random Black (gameworld.RandomSide, seeded 9000 + seed) under the world's own rules (gameworld.GameWorld: checkmate,
stalemate, insufficient material, threefold repetition, the fifty-move rule, seventh-heaven resignation at the 7th new forced mate, and
the 300 half-move cap as a draw):
- mind:       a fresh lifelong mind as the play app and the league build one (chessduel.new_mind: rung 4p --dreams, every switch the user
              has decided on via chessduel.configure), the accepting_patient temperament, no territory profile.
- mind_nepo:  the same, with nepomniachtchi's territory profile (the expert league's leader; territory_space/style/profiles.json).
- random:     White plays uniformly random legal moves (as RandomSide plays Black's; seeded 8000 + seed) in the same GameWorld.

Each run plays --games games in one world (the mind keeps everything across games). Per game, a JSON line in --out: the result, White's
material balance, half-moves, new forced mates read for White, slices and seconds (mind arms), and every move in UCI, read off the board
(each half-move matched against python-chess's legal moves, so the record is independent of the world's own logs). Only the latest
checkpoint of a run is kept (disk: a mind's checkpoint passes 500 MB by game 12; rung4p keeps one per game).

Run: set PYTHONHASHSEED=0; python -u -X utf8 evidence_vs_random.py --arm mind --seed 0 --games 10
"""
import argparse
import collections
import json
import os
import random
import sys
import time

import chess

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


class MoveTracker:
    """The game's moves, read off the world's board: each new half-move matched against python-chess's legal moves."""

    def __init__(self, world):
        self.w = world
        self.games_seen = len(world.games)
        self.cb = chess.Board()
        self.moves = []
        self.finished = []   # (moves, final FEN) per finished game

    def _catch_up(self):
        fen = self.w.board.to_fen().split()[:2]   # (placement and side to move: the en passant field is written differently by the two boards)
        while len(self.moves) < self.w.moved:
            for m in self.cb.legal_moves:
                self.cb.push(m)
                if self.cb.fen().split()[:2] == fen:
                    self.moves.append(m.uci())
                    break
                self.cb.pop()
            else:
                raise RuntimeError(f"no legal move from {self.cb.fen()} reaches {fen} (half-moves {self.w.moved})")

    def update(self):
        if len(self.w.games) > self.games_seen:   # a game was set back: the one before it is finished
            self.finished.append((self.moves, self.cb.fen()))
            self.games_seen = len(self.w.games)
            self.cb, self.moves = chess.Board(), []
        if self.w.moved > len(self.moves):
            self._catch_up()


class RandomWhite:
    """White, playing a uniformly random legal move when it's its turn (gameworld.RandomSide, for White)."""

    def __init__(self, world, seed=0):
        self.world, self.rng = world, random.Random(8000 + seed)

    def tick(self):
        w = self.world
        w.actor = "White"
        w.pend["White"] = {}
        offers = w.offers()
        if not offers:
            return
        label = self.rng.choice(sorted(offers))
        w.act((label, w.ids_at(offers[label].from_square), "present"))
        w.pend["White"] = {}


def record(out, arm, seed, n, g, moves, fen, extra):
    with open(out, "a", encoding="utf-8") as f:
        f.write(json.dumps(dict(arm=arm, seed=seed, game=n, result=g[0], balance=g[1], half_moves=g[2], final_fen=fen,
                                moves=moves, **extra)) + "\n")


def run_random(args):
    from gameworld import GameWorld, RandomSide
    w = GameWorld(seed=args.seed, half_moves=args.half_moves)
    white, black = RandomWhite(w, args.seed), RandomSide(w, args.seed)
    tr = MoveTracker(w)
    mates0, t0 = 0, time.time()
    while len(w.games) < args.games:
        if w.over() or w.moved >= w.moves:
            w.pend = {"White": {}, "Black": {}}
            w.renew()
        elif w.board.turn:
            white.tick()
        else:
            black.tick()
        tr.update()
        while len(tr.finished) > 0:
            moves, fen = tr.finished.pop(0)
            n = len(w.games)
            mates = len(w.__dict__.get("forced_mate_log", []))
            g = w.games[n - 1]
            if len(moves) != g[2]:
                raise RuntimeError(f"game {n}: {len(moves)} moves tracked, the world says {g[2]}")
            record(args.out, "random", args.seed, n, g, moves, fen, dict(new_mates=mates - mates0, seconds=round(time.time() - t0, 1)))
            print(f"game {n}: {g[0]}, White's balance {g[1]:+d}, {g[2]} half-moves, new forced mates {mates - mates0}", flush=True)
            mates0, t0 = mates, time.time()


META_KINDS = ("stuck", "looping", "wrong", "torn", "surprised", "resolved", "bored", "relevant", "conflated", "distinction", "same")
ABLATIONS = {   # operator ablations (the user, 2026-11-19: "the operators that 'are' in use are making a difference"; chose these four). Each
    #             is the `mind` arm with one operator off, set after configure; paired by seed with `mind`.
    "abl_attest": dict(credulity=0.0),            # Attest: told evidence funds nothing (force predictions, commit_told, tool answers, dreams)
    "abl_retract": dict(retract=False),           # Retract: worked relations kept when their evidence lapses
    "abl_differentiate": dict(differentiate=False),   # Differentiate: no splits (lived contrast and the meta op)
    "abl_meta": dict(meta_off=META_KINDS),        # Quote: no meta molecule of any kind forms (meta=False crashes: SovAgent reads mind.meta)
    "abl_subwants": dict(subwants=False),         # following causes/enables (the user, 2026-11-19, "DO IT"): no nearer want set for what
    #                                               would enable the want held; the planner's known ways stay
    # leg 3, territory (the user, 2026-11-19: "No territory at all", "Opponent's plans off", "Own bearings off", "Felt losses off"; "A
    # filter in give()"). "world." keys are set on the mind's world (kept across games: the world is the run's one seat)
    "terr_off": dict(territory=False),            # no ownership: every region perceived, none ever held, no ownership slot or want
    "terr_no_plans": {"world.territory_kinds": ("covers", "strategic", "bearings", "wins", "standing", "owned", "mates")},
    "terr_no_bearings": {"world.bearings_read": False},   # a piece left hanging is no loss of territory (the existing switch)
    "terr_no_felt": dict(defense_still=False, defense_gains=False),   # territory still wanted, a predicted loss not felt before lived
    "improve": dict(improvement_territory=True, held_losses_by_state=True),   # (the user, 2026-11-20: improvement is territory, with
    "improve_only": dict(improvement_territory=True),                          #  the gains-as-losses fix and without it; "Both arms")
    "improve2": dict(improvement_territory=True, improvement_options=True, held_losses_by_state=True),   # (aimed, 2026-11-20)   # (the user, 2026-11-20, "do the
    #   real build": the mind creates options — recalled and imagined lines — that would improve the meta-territory)
    "lived": dict(lived_loss_lessons=True),
    "lived_check": {"lived_loss_lessons": True, "plans.THROUGH_CHECK": True},
    "lived_open": {"lived_loss_lessons": True, "plans.THROUGH_CHECK": True, "open_mindedness": 1.0, "held_losses_by_state": True},
    "lived_rep": {"lived_loss_lessons": True, "plans.THROUGH_CHECK": True, "open_mindedness": 1.0, "held_losses_by_state": True,
                  "world.repetition_read": True},   # (+ threefold repetition as an opponent plan: the user, 2026-11-21)
    "lived_ratio": {"lived_loss_lessons": True, "plans.THROUGH_CHECK": True, "open_mindedness": 1.0, "held_losses_by_state": True,
                    "world.repetition_read": True, "world.ratio_read": True},   # (+ the lead's ratio as territory: the user, 2026-11-21)
    "lived_all": {"lived_loss_lessons": True, "plans.THROUGH_CHECK": True, "open_mindedness": 1.0, "held_losses_by_state": True,
                  "world.repetition_read": True, "world.ratio_read": True, "world.resting_one_state": True},   # (+ one state per region
    #   for what rests on a piece that will be lost: the user, 2026-11-21, "FIX IT")
    "lived_best": {"lived_loss_lessons": True, "plans.THROUGH_CHECK": "best", "open_mindedness": 1.0, "held_losses_by_state": True,
                   "world.repetition_read": True, "world.ratio_read": True, "world.resting_one_state": True},   # (in check, their plans
    #   after the answer they'd choose, not after every answer: 2026-11-21, Qd7+ traced)
    "lived_q": {"lived_loss_lessons": True, "plans.THROUGH_CHECK": "best", "open_mindedness": 1.0, "held_losses_by_state": True,
                "world.repetition_read": True, "world.ratio_read": True, "world.resting_one_state": True,
                "world.question_sacrifices": True},   # (+ a move that gives up a piece is questioned: assumed worth it; 2026-11-21)
    "lived_t": {"lived_loss_lessons": True, "plans.THROUGH_CHECK": "best", "open_mindedness": 1.0, "held_losses_by_state": True,
                "world.repetition_read": True, "world.ratio_read": True, "world.resting_one_state": True,
                "world.question_sacrifices": True, "world.traded_read": True},   # (+ the "traded" bearing: the user, 2026-11-21, "sure")
    "lived_k": {"lived_loss_lessons": True, "plans.THROUGH_CHECK": "best", "open_mindedness": 1.0, "held_losses_by_state": True,
                "world.repetition_read": True, "world.ratio_read": True, "world.resting_one_state": True,
                "world.question_sacrifices": True, "world.traded_read": True, "world.danger_read": True},   # (+ the king's danger, by
    #   mate finding: the user, 2026-11-21, "why not have a king danger gerund? powered by mate finding")
    "lived_f": {"lived_loss_lessons": True, "plans.THROUGH_CHECK": "best", "open_mindedness": 1.0, "held_losses_by_state": True,
                "world.repetition_read": True, "world.ratio_read": True, "world.resting_one_state": True,
                "world.question_sacrifices": True, "world.traded_read": True, "world.danger_read": True,
                "faithful_choice": True, "counted_pull": True, "anti_unbinds": True},   # (the user's 2026-11-15 switches, never on in
    #   chess v2 (the audit, 2026-11-21); faithful_choice: without it the choice clamped every
    #   negative bid to 1e-9, and in a crisis 43. b6 (-28.6, mate in one) tied 43. Bc2 (-9.65, the escape); trace_support_terms.py)
    "lived_f5": __import__("best_mind").SWITCHES,   # (the best mind so far, one set shared with the site: best_mind.py)
    #   (+ the five clean-code balance fixes of 2026-11-16, general mechanisms: the user, 2026-11-21, "sure, test them")
    "lived_f5c": {"lived_loss_lessons": True, "plans.THROUGH_CHECK": "best", "open_mindedness": 1.0, "held_losses_by_state": True,
                  "world.repetition_read": True, "world.ratio_read": True, "world.resting_one_state": True,
                  "world.question_sacrifices": True, "world.traded_read": True, "world.danger_read": True,
                  "faithful_choice": True, "counted_pull": True, "anti_unbinds": True,
                  "abstract_grows": True, "held_edges": True, "undo_loops": True, "condition_subwants": True, "loop_unbinds": True,
                  "contested_losses": True},   # (+ a contested region lost is felt: 61. Nxc7 stalemated at +17, 2026-11-21)
    "lived_g": {"lived_loss_lessons": True, "plans.THROUGH_CHECK": "best", "open_mindedness": 1.0, "held_losses_by_state": True,
                "world.repetition_read": True, "world.ratio_read": True, "world.resting_one_state": True,
                "world.question_sacrifices": True, "world.traded_read": True, "world.danger_read": True,
                "faithful_choice": True, "counted_pull": True, "anti_unbinds": True,
                "abstract_grows": True, "held_edges": True, "undo_loops": True, "condition_subwants": True, "loop_unbinds": True,
                "contested_losses": True, "world.passed_read": True},   # (+ their hanging pieces as owned gains, and the missed mate
    #   read again: the user, 2026-11-21, "yes")
    "lived_p": {"lived_loss_lessons": True, "plans.THROUGH_CHECK": "best", "open_mindedness": 1.0, "held_losses_by_state": True,
                "world.repetition_read": True, "world.ratio_read": True, "world.resting_one_state": True,
                "world.question_sacrifices": True, "world.traded_read": True, "world.danger_read": True,
                "faithful_choice": True, "counted_pull": True, "anti_unbinds": True,
                "abstract_grows": True, "held_edges": True, "undo_loops": True, "condition_subwants": True, "loop_unbinds": True,
                "contested_losses": True, "world.passed_read": True, "plans.PIN_READ": True},   # (+ pins from the force structure:
    #   the user, 2026-11-21, "build it")
    "lived_m": {"lived_loss_lessons": True, "plans.THROUGH_CHECK": "best", "open_mindedness": 1.0, "held_losses_by_state": True,
                "world.repetition_read": True, "world.ratio_read": True, "world.resting_one_state": True,
                "world.question_sacrifices": True, "world.traded_read": True, "world.danger_read": True,
                "faithful_choice": True, "counted_pull": True, "anti_unbinds": True,
                "abstract_grows": True, "held_edges": True, "undo_loops": True, "condition_subwants": True, "loop_unbinds": True,
                "contested_losses": True, "world.passed_read": True, "plans.PIN_READ": True,
                "world.myplans_read": True},   # (+ their plans to stop the mind's promotion, fork and mate, defended, never sought: the
    #   user, 2026-11-21, "undo it" — new_region_gains off: a stop-plan region held is defended, not wanted)
    "lived_d": {"lived_loss_lessons": True, "plans.THROUGH_CHECK": "best", "open_mindedness": 1.0, "held_losses_by_state": True,
                "world.repetition_read": True, "world.ratio_read": True, "world.resting_one_state": True,
                "world.question_sacrifices": True, "world.traded_read": True, "world.danger_read": True,
                "faithful_choice": True, "counted_pull": True, "anti_unbinds": True,
                "abstract_grows": True, "held_edges": True, "undo_loops": True, "condition_subwants": True, "loop_unbinds": True,
                "contested_losses": True, "world.passed_read": True, "plans.PIN_READ": True, "world.myplans_read": True,
                "world.deep_read": True},   # (+ learned depth: the user, 2026-11-21, "yes")
    "lived_b": {"lived_loss_lessons": True, "plans.THROUGH_CHECK": "best", "open_mindedness": 1.0, "held_losses_by_state": True,
                "world.repetition_read": True, "world.ratio_read": True, "world.resting_one_state": True,
                "world.question_sacrifices": True, "world.traded_read": True, "world.danger_read": True,
                "faithful_choice": True, "counted_pull": True, "anti_unbinds": True,
                "abstract_grows": True, "held_edges": True, "undo_loops": True, "condition_subwants": True, "loop_unbinds": True,
                "contested_losses": True, "world.passed_read": True, "plans.PIN_READ": True, "world.myplans_read": True,
                "world.blame_read": True},   # (+ blame told, and challenged as an assumption: the user, 2026-11-21)
    #   (the user, 2026-11-21, "WORK HARDER": lived losses traced back adjust trust in assumed-safe kinds of move, and an open mind,
    #    open-mindedness 1 as in POC v2, challenges the kinds that keep leading to losses; with the gains-as-losses fix)   # (and the check reading fixed: the user, 2026-11-21,
    #                                                                              "fix the check reading too")   # (the user, 2026-11-21: lived losses "thrown away before they can become lessons" is a bug)
    "lived_n": {"lived_loss_lessons": True, "plans.THROUGH_CHECK": "best", "open_mindedness": 1.0, "held_losses_by_state": True,
                "world.repetition_read": True, "world.ratio_read": True, "world.resting_one_state": True,
                "world.question_sacrifices": True, "world.traded_read": True, "world.danger_read": True,
                "faithful_choice": True, "counted_pull": True, "anti_unbinds": True,
                "abstract_grows": True, "held_edges": True, "undo_loops": True, "condition_subwants": True, "loop_unbinds": True,
                "contested_losses": True, "world.passed_read": True, "plans.PIN_READ": True, "world.myplans_read": True,
                "world.blame_read": True, "world.question_fears": True},   # (+ a predicted loss of its own piece questioned: the user, 2026-11-21, "ok")
    "lived_o": {"lived_loss_lessons": True, "plans.THROUGH_CHECK": "best", "open_mindedness": 1.0, "held_losses_by_state": True,
                "world.repetition_read": True, "world.ratio_read": True, "world.resting_one_state": True,
                "world.question_sacrifices": True, "world.traded_read": True, "world.danger_read": True,
                "faithful_choice": True, "counted_pull": True, "anti_unbinds": True,
                "abstract_grows": True, "held_edges": True, "undo_loops": True, "condition_subwants": True, "loop_unbinds": True,
                "contested_losses": True, "world.passed_read": True, "plans.PIN_READ": True, "world.myplans_read": True,
                "world.blame_read": True, "world.question_fears": True, "open_loss_blame": True},   # (+ the traceback: a loss its last move made no difference to stays open; the user, 2026-11-21)
    "lived_r": {"lived_loss_lessons": True, "plans.THROUGH_CHECK": "best", "open_mindedness": 1.0, "held_losses_by_state": True,
                "world.repetition_read": True, "world.ratio_read": True, "world.resting_one_state": True,
                "world.question_sacrifices": True, "world.traded_read": True, "world.danger_read": True,
                "faithful_choice": True, "counted_pull": True, "anti_unbinds": True,
                "abstract_grows": True, "held_edges": True, "undo_loops": True, "condition_subwants": True, "loop_unbinds": True,
                "contested_losses": True, "world.passed_read": True, "plans.PIN_READ": True, "world.myplans_read": True,
                "world.blame_read": True, "world.question_fears": True, "open_loss_blame": True, "loop.rewind": True, "world.captured_read": True,
                "loop.rewind_assert": True, "plans.ENABLE_READ": True,
                "world.adopt_read": True, "world.chain_read": True,
                "held_state_no_loss": True, "world.pend_fresh": True,
                "world.takeback_read": True, "world.via_now": True, "world.TRADE_DEPTH": 4, "felt_capture_gains": True, "held_contested_no_loss": True,
                "world.persist_read": True},   # (+ the rewind, the real game from the root: the user, 2026-11-22)
    "lived_r0": {"lived_loss_lessons": True, "plans.THROUGH_CHECK": "best", "open_mindedness": 1.0, "held_losses_by_state": True,
                "world.repetition_read": True, "world.ratio_read": True, "world.resting_one_state": True,
                "world.question_sacrifices": True, "world.traded_read": True, "world.danger_read": True,
                "faithful_choice": True, "counted_pull": True, "anti_unbinds": True,
                "abstract_grows": True, "held_edges": True, "undo_loops": True, "condition_subwants": True, "loop_unbinds": True,
                "contested_losses": True, "world.passed_read": True, "plans.PIN_READ": True, "world.myplans_read": True,
                "world.blame_read": True, "world.question_fears": True, "open_loss_blame": True, "loop.rewind": True, "world.captured_read": True,
                "loop.rewind_assert": True, "plans.ENABLE_READ": True,
                "world.adopt_read": True, "world.chain_read": True,
                "held_state_no_loss": True, "world.pend_fresh": True,
                "world.takeback_read": True, "world.via_now": True, "world.TRADE_DEPTH": 4, "felt_capture_gains": True, "held_contested_no_loss": True},   # (lived_r without the structure ledger: the run stopped by mistake, replayed; 2026-11-22)
    "lived_v3l": {"lived_loss_lessons": True, "plans.THROUGH_CHECK": "best", "open_mindedness": 1.0, "held_losses_by_state": True,
                "world.repetition_read": True, "world.ratio_read": True, "world.resting_one_state": True,
                "world.question_sacrifices": True, "world.traded_read": True, "world.danger_read": True,
                "faithful_choice": True, "counted_pull": True, "anti_unbinds": True,
                "abstract_grows": True, "held_edges": True, "undo_loops": True, "condition_subwants": True, "loop_unbinds": True,
                "contested_losses": True, "world.passed_read": True, "plans.PIN_READ": True, "world.myplans_read": True,
                "world.blame_read": True, "world.question_fears": True, "open_loss_blame": True, "loop.rewind": True, "world.captured_read": True,
                "loop.rewind_assert": True, "plans.ENABLE_READ": True,
                "world.adopt_read": True, "world.chain_read": True,
                "held_state_no_loss": True, "world.pend_fresh": True,
                "world.takeback_read": True, "world.via_now": True, "world.TRADE_DEPTH": 4, "felt_capture_gains": True, "held_contested_no_loss": True, "world.structures_read": True, "world.lived_advice": True},   # (v3, the structure advice learned from lived outcomes and split when conflated: the user, 2026-11-23, "DUH")
    "fix_heldloss": dict(held_losses_by_state=True),  # (the user, 2026-11-19, "Yes, plus forced mates as gains": gains no longer filed
    #                                                     as lived losses)
}
ABLATIONS["lived_v3l_app"] = {**ABLATIONS["lived_v3l"],   # (the play app's v3l, 2026-11-23: every switch play_mind turns on, for the check
    **{f"plans.{k}": True for k in ("ENABLE_DECLINE", "ENABLE_DEFENDED", "PROMOTE_TWO", "ENABLE_PROMOTE", "FORCE_VALUES")},   # that one mind
    **{f"world.{k}": True for k in ("traded_now_lost", "held_level_read", "endangered_now_lost", "check_shield_read", "chain_sound_read",
                                    "capture_follow_read", "lived_weight_read", "force_names")},   # improves itself over games in a row)
    "world.danger_depth": 14,
    **{k: True for k in ("felt_znorm", "threat_funding", "commit_by_territory", "territory_outcome", "anti_own_targets")}}


def run_mind(args, territory):
    import rung4p
    from chessduel import WHITE, new_mind
    from gameworld import RandomSide
    from league import PROFILES
    from plansworld import give, read_capture_passed, read_mate_passed
    from rung4 import TURN_STEPS
    base = args.base   # (evidence/, or evidence/opp/<opponent>/ for a Stockfish Black: engine_side.py, 2026-11-21)
    ckpt_dir = args.ckpt_dir or f"{base}/checkpoints"
    os.makedirs(ckpt_dir, exist_ok=True)
    tag = f"{args.arm}_s{args.seed}"
    ckpt = f"{ckpt_dir}/{tag}.pkl"
    if args.resume and os.path.exists(ckpt):   # (2026-11-19: runs paused for memory resume from their latest checkpoint)
        a, w, black, state = rung4p.load_run(ckpt)
        done = state["games"]
        rows = open(args.out, encoding="utf-8").read().splitlines() if os.path.exists(args.out) else []
        rows = [r for r in rows if r.strip()][:done]   # (a game recorded but not yet checkpointed is played again)
        if len(rows) != done:
            raise RuntimeError(f"{args.out} has {len(rows)} games, the checkpoint {done}")
        with open(args.out, "w", encoding="utf-8") as f:
            f.write("".join(r + "\n" for r in rows))
        slices = state["slices"]
        print(f"resumed {ckpt}: {done} games, {slices} slices, half-moves {w.moved}", flush=True)
    else:
        a, w = new_mind(WHITE, PROFILES["accepting_patient"], seed=args.seed, half_moves=args.half_moves, territory=territory)
        for k, v in ABLATIONS.get(args.arm, {}).items():
            if k.startswith("loop."):   # (the game loop's own: loop.rewind, read below)
                pass
            elif k.startswith("plans."):   # (a reading of the world's physics, the plans module's: plans.THROUGH_CHECK, 2026-11-21)
                import plans as plans_mod
                setattr(plans_mod, k[len("plans."):], v)
            elif k.startswith("world."):
                setattr(w, k[len("world."):], v)
                w.shown = w.read()   # (the world's readings again, as configure does after a territory profile)
            elif not hasattr(a.mind.p, k):
                raise AttributeError(f"Params has no {k}")
            else:
                setattr(a.mind.p, k, v)
            print(f"ablation: {k} = {v}", flush=True)
        if args.opponent == "random":
            black = RandomSide(w, args.seed)
        else:
            from engine_side import EngineSide
            black = EngineSide(w, args.seed, args.opponent)
            print(f"opponent: {args.opponent}", flush=True)
        slices = 0
    for k, v in ABLATIONS.get(args.arm, {}).items():   # (a module's reading isn't in the checkpoint: set again on resume too)
        if k.startswith("plans."):
            import plans as plans_mod
            setattr(plans_mod, k[len("plans."):], v)
    tr = MoveTracker(w)
    mark = dict(slices=slices, t=time.time(), mates=len(w.__dict__.get("forced_mate_log", [])))

    def trace_move(choice, fen0, committed_before):
        """--trace: the move's explanation (why.py) and how much of what it predicted rests on losses the mind has lived."""
        import why
        route = a.__dict__.get("_route") or (("commit", None) if committed_before or a.__dict__.get("committed") else
                                             ("experiment", None) if a.__dict__.get("running") or a.__dict__.get("queue") else None)
        e = why.explain(a, w, choice, route, fen0, "White", w.moved)
        feared = a.mind.understanding.__dict__.get("loss_rels", set())
        leads = a.__dict__.get("push_leads", {}) or {}
        top = ((a.__dict__.get("last_rec") or {}).get("levels") or [{}])[-1]
        contenders = sorted({x.split("|")[0] for x in top.get("winners", []) if "_push:" in x})
        meta_ = a.__dict__.get("_trace_meta") or {}   # (2026-11-21 en-prise trace: the meta gain and felt territory of each option)
        d_ = a.mind.__dict__.get("anti_defense") or {}
        cid = inv_id_(choice)
        e.update(offered=list(a.__dict__.get("_offered_before") or []))   # (the moves on offer at the decision: 2026-11-21, blamed-move test)
        e.update(fen=fen0)   # (the board at the decision, so a loss can be rebuilt mid-game: 2026-11-21)
        e.update(meta_chosen=meta_.get(cid, 0), defense_chosen=d_.get(cid), meta_any=sum(1 for v in meta_.values() if v),
                 defense_best_rival=max((v for k, v in d_.items() if k != cid), default=None),
                 defense_best_rival_bare=max((v - meta_.get(k, 0) for k, v in d_.items() if k != cid), default=None))
        e.update(t=a.mind.t, game=len(w.games) + 1, feared_leads=sum(1 for p in leads.get(inv_id_(choice), ()) if p.split(":", 1)[-1] in feared),
                 contender_feared=sum(1 for c in contenders for p in leads.get(c, ()) if p.split(":", 1)[-1] in feared),
                 contenders=len(contenders), contender_leads=sum(len(leads.get(c, ())) for c in contenders))
        with open(f"{ckpt_dir}/{tag}.why.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(e) + "\n")

    def trace_game(n):
        """--trace: what the mind holds after game n."""
        import re
        und, meta = a.mind.understanding, a.mind.meta
        conc = re.compile(r"^\d{3} [a-h][1-8][a-h][1-8]")
        prov = collections.Counter()
        shape = collections.Counter()
        for c, rels in und.rel.items():
            for (rel, o), e in rels.items():
                for k, v in zip(("seen", "told", "worked"), e[:3]):
                    if v > 0:
                        prov[k] += 1
                shape["concrete_push" if conc.match(c) else "relative" if re.search(r"\+\d", c + o) else "other"] += 1
        snap = dict(game=n, t=a.mind.t, concepts=len(und.rel), relations=sum(len(r) for r in und.rel.values()), provenance=dict(prov),
                    shape=dict(shape), loss_rels=len(und.__dict__.get("loss_rels", ())), splits=len(meta.splits),
                    refuted=len(und.refuted), belied=len(und.belied), predictions=len(a.__dict__.get("prediction_log", [])),
                    wants=dict(collections.Counter(k for _, _, k in a.sub_log)),
                    dormant=max(len(a.__dict__.get("dormant_rel", {}) or {}), len(und.__dict__.get("dormant_rel", {}) or {})))
        with open(f"{ckpt_dir}/{tag}.games.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(snap) + "\n")
        rung4p.save_run(f"{ckpt_dir}/{tag}_g{n}.pkl", a, w, black, dict(slices=slices, games=n, arm=args.arm, seed=args.seed))

    from force_world import inv_id as inv_id_
    if args.trace and a.mind.p.improvement_territory:   # (trace only: keep the meta gains the agent computed, unchanged)
        _real_ig = type(a).improvement_gains

        def _ig(self, invs):
            out = _real_ig(self, invs)
            self._trace_meta = dict(out)
            return out
        type(a).improvement_gains = _ig

    def step(note=""):
        nonlocal slices
        ts = time.time()
        if args.trace:   # (trace only: the evidence arms' runs are untouched)
            fen0, moved0, committed_before = w.board.to_fen(), w.moved, bool(a.__dict__.get("committed"))
            a._offered_before = sorted(str(i[0]).split(" ", 1)[1] for i in w.invitations() if " " in str(i[0])) if w.board.turn == 1 else []
            a._route = None
        choice, _ = a.tick()
        if args.trace and choice is not None and choice[0] not in ("commit", "ask") and w.moved > moved0 and w.board.turn == 0:
            trace_move(choice, fen0, committed_before)
        vl = a.__dict__.get("advice_log") or []   # (the structure advice: lived outcomes, splits — lived_advice.py)
        for ev in vl[a.__dict__.get("_advice_printed", 0):]:
            print(f"   ADVICE: {ev}", flush=True)
        a._advice_printed = len(vl)
        pl = a.__dict__.get("persist_log") or []   # (what it takes for granted: losses, gains, unknowns opened, structures changed)
        for ev in pl[a.__dict__.get("_persist_printed", 0):]:
            print(f"   PERSIST: {ev}", flush=True)
        a._persist_printed = len(pl)
        al = a.__dict__.get("adopt_log") or []   # (adopted plans: adopted, tried, held, broken, dropped — adopt.py, 2026-11-22)
        for ev in al[a.__dict__.get("_adopt_printed", 0):]:
            print(f"   ADOPT: {ev}", flush=True)
        a._adopt_printed = len(al)
        read_mate_passed(a, choice)
        read_capture_passed(a, choice)
        give(a, w)
        slices += 1
        did = ("waited" if choice is None else "asked the tool" if choice[0] == "ask" else
               "committed" if choice[0] == "commit" else f"moved {choice[0]}")
        print(f"   s{slices} {time.time() - ts:5.1f}s: {note}{did}; half-moves {w.moved}; material {w.material() - w.start_material:+d}",
              flush=True)

    rewinding = bool(ABLATIONS.get(args.arm, {}).get("loop.rewind"))   # (the rewind: rewind.py, the user, 2026-11-22)
    snaps, rw_state = [], dict(rewound=set(), game_rewinds=0, game=len(w.games))
    asserting = bool(ABLATIONS.get(args.arm, {}).get("loop.rewind_assert"))

    def stop(msg):   # (the first sign of an issue stops the run, its state saved to trace: the user, 2026-11-22)
        import rewind
        print(f"   ASSERT: {msg}", flush=True)
        rung4p.save_run(f"{ckpt_dir}/{tag}_assert.pkl", a, w, black, dict(slices=slices, games=len(w.games), arm=args.arm,
                                                                          seed=args.seed, assert_msg=msg))
        getattr(black, "close", lambda: None)()
        raise rewind.RewindAssert(msg)
    while len(w.games) < args.games:
        if rewinding and rw_state["game"] != len(w.games):
            snaps, rw_state["game"], rw_state["game_rewinds"] = [], len(w.games), 0
        if w.board.turn == 1 and not w.over():
            w.actor = "White"
            n = w.moved
            if rewinding and not (snaps and snaps[-1]["moved"] == n and snaps[-1]["game"] == len(w.games)):
                import rewind
                snaps.append(rewind.snapshot(a, w, black, tr))
                del snaps[:-rewind.SNAP_KEEP]
            for _ in range(TURN_STEPS):
                step()
                tr.update()
                if w.moved > n:
                    break
            if rewinding and w.moved > n and snaps and snaps[-1]["moved"] == n and len(tr.moves) > n:
                snaps[-1]["move"] = tr.moves[n]
                snaps[-1]["at_move"] = a.__dict__.get("_regions_at_move")   # (each move on offer's predicted regions, and those each would
                snaps[-1]["regains_at_move"] = dict(a.__dict__.get("_decision_regains") or {})   # bring back, as the move was made)
                if snaps[-1].get("prev_move") is not None:   # back at a rewound root: the same move again means the lesson didn't reach
                    same = snaps[-1]["prev_move"] == tr.moves[n]   # the decision — a bug to trace (the user, 2026-11-22)
                    a.rewind_log[-1]["replayed"] = tr.moves[n]
                    a.rewind_log[-1]["repeat"] = same
                    print(f"   {'REPEAT' if same else 'CHANGED'} after the rewind: {snaps[-1]['prev_move']} -> {tr.moves[n]}", flush=True)
                    snaps[-1]["prev_move"] = None
                    if same:   # the root was too recent: the look-back widens by four, and the loss, met again, is rewound from further
                        import rewind   # back (the user, 2026-11-22); at the cap, an issue
                        nb = rewind.widen(a)
                        if nb is not None:
                            print(f"   LOOK-BACK widened to {nb} of its decisions", flush=True)
                        else:   # at its cap: the loss stands and the game plays on (the user, 2026-11-22, "they both stopped at
                            print(f"   LOOK-BACK at its cap: the loss stands, play goes on", flush=True)   # asserts instead of continuing")
        elif not w.over():
            black.tick()
            tr.update()
            w.actor = "White"
            step("Black answered; ")
            if rewinding:
                import rewind
                root = rewind.check(a, w, snaps, rw_state)
                for note in rw_state.pop("notes", []):
                    print(f"   {note}", flush=True)
                while root is None and rw_state.get("forced"):   # forced within its look-back: widened by four and searched again, for
                    print(f"   REWIND FORCED: {rw_state['forced']}", flush=True)   # this loss (the user, 2026-11-22, "widen on forced too")
                    rw_state["forced"] = None
                    nb = rewind.widen(a)
                    if nb is None:
                        break
                    print(f"   LOOK-BACK widened to {nb} of its decisions", flush=True)
                    root = rewind.check(a, w, snaps, rw_state)
                if rw_state.get("issue"):
                    print(f"   REWIND ISSUE: {rw_state['issue']}", flush=True)
                    if asserting:
                        stop(rw_state["issue"])
                    rw_state["issue"] = None
                if root is not None:
                    lg = a.rewind_log[-1]
                    print(f"   REWIND: {lg['piece']} taken at half-move {lg['from_moved']}; back to half-move {lg['to_moved']} "
                          f"(its move there {lg['move']}: {lg['why']})", flush=True)
                    print(f"   (at the rewind: anti-want {a.__dict__.get('anti')}; lessons for the piece "
                          f"{[(x['t'], x['effect'], x['kind'], x['blamed']) for x in a.__dict__.get('lived_lessons', []) if str(x['effect']).startswith(lg['piece'])][-3:]}; "
                          f"anti log {a.__dict__.get('anti_log', [])[-4:]})", flush=True)
                    if lg.get("problems") and asserting:
                        stop("at the rewind: " + "; ".join(lg["problems"]))
                    rewind.restore(root, a, w, black, tr)
                    snaps = [s for s in snaps if s["moved"] < root["moved"]] + [root]
                    root["prev_move"], root["move"] = root["move"], None
        else:
            w.actor = "White"
            w.pend["Black"] = {}
            step("game over; ")
        tr.update()
        while tr.finished:
            moves, fen = tr.finished.pop(0)
            n = len(w.games)
            g = w.games[n - 1]
            mates = len(w.__dict__.get("forced_mate_log", []))
            if len(moves) != g[2]:
                raise RuntimeError(f"game {n}: {len(moves)} moves tracked, the world says {g[2]}")
            extra = dict(new_mates=mates - mark["mates"], slices=slices - mark["slices"], seconds=round(time.time() - mark["t"], 1),
                         territory=territory)
            record(args.out, args.arm, args.seed, n, g, moves, fen, extra)
            print(f"game {n}: {g[0]}, White's balance {g[1]:+d}, {g[2]} half-moves; new forced mates {extra['new_mates']}; "
                  f"{extra['slices']} slices, {extra['seconds']:.0f}s", flush=True)
            mark.update(slices=slices, t=time.time(), mates=mates)
            path = ckpt   # the latest only (disk)
            rung4p.save_run(path + ".tmp", a, w, black, dict(slices=slices, games=n, arm=args.arm, seed=args.seed))
            os.replace(path + ".tmp", path)
            if args.trace:
                trace_game(n)
    # the run's competency measures from the live mind (competency.py; 2026-11-19), and, for the ablation arms, the checkpoint then
    # removed (disk: 72 runs' checkpoints need ~30 GB, 23 GB free; mind and mind_nepo keep theirs for the interpretability replays)
    getattr(black, "close", lambda: None)()   # (a Stockfish Black's engine; its thread would keep the run from exiting)
    if hasattr(black, "engine_moves"):
        print(f"opponent moves: engine {black.engine_moves}, random {black.random_moves}", flush=True)
    import competency
    m = competency.measures_of(a, dict(games=len(w.games)), args.arm, args.seed)
    with open(f"{base}/competency_runs.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(m) + "\n")
    print(f"competency: {m}", flush=True)
    if a.__dict__.get("_improve"):   # the ways and bests (Params.improvement_territory), kept before the checkpoint goes (2026-11-20: the
        os.makedirs(f"{base}/improve_ways", exist_ok=True)   # first improve seeds' were deleted with their checkpoints)
        st_ = a._improve
        with open(f"{base}/improve_ways/{args.arm}_s{args.seed}.json", "w", encoding="utf-8") as f:
            json.dump(dict(log=st_["log"], best={f"{m}|{k}": v for (m, k), v in st_["best"].items()}, records=st_["records"],
                           option_gains=st_.get("option_gains", []), games=[list(g) for g in w.games]), f)
    if args.arm in ABLATIONS and not args.ckpt_dir and os.path.exists(ckpt):
        os.remove(ckpt)
        print(f"removed {ckpt} (measures kept)", flush=True)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", choices=("mind", "mind_nepo", "random") + tuple(ABLATIONS), required=True)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--games", type=int, default=10)
    ap.add_argument("--half-moves", type=int, default=300)
    ap.add_argument("--out", default=None)
    ap.add_argument("--ckpt-dir", default=None, help="where the run's latest checkpoint goes (default evidence/checkpoints)")
    ap.add_argument("--resume", action="store_true", help="go on from the run's latest checkpoint, if there is one")
    ap.add_argument("--trace", action="store_true", help="(with --ckpt-dir) every game's checkpoint, every White move's explanation, and a "
                    "snapshot of what the mind holds after each game (2026-11-19: why doesn't it get better?)")
    ap.add_argument("--opponent", default="random", help="Black: random, or sf:K:D:P (engine_side.py: with probability P one of "
                    "Stockfish's top K moves at depth D, else a random move)")
    args = ap.parse_args()
    args.base = f"{HERE}/evidence" if args.opponent == "random" else f"{HERE}/evidence/opp/{args.opponent.replace(':', '_')}"
    os.makedirs(args.base, exist_ok=True)
    args.out = args.out or f"{args.base}/{args.arm}_s{args.seed}.jsonl"
    if args.arm == "random":
        run_random(args)
    else:
        run_mind(args, "nepomniachtchi" if args.arm == "mind_nepo" else None)
    import mate_oracle
    mate_oracle.close()


if __name__ == "__main__":
    main()
