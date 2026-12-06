"""Play the v3l mind one move at a time from the command line, as the play app does (2026-11-23, the user: "Why can't you try to play
it" — "I said YOU"): the same build and switches as play_mind.py's v3l, the news of the opponent's move delivered and registered before
the mind decides, the mind saved before each of its moves (g1_m<half-move>.pkl), its Why text appended to why.txt, the move marked by the
blunder check. The mind plays Black.

  python -X utf8 play_turn.py --dir play_traces/claude_1 --new         a fresh mind
  python -X utf8 play_turn.py --dir play_traces/claude_1 --move e2e4   White's move; the mind answers
Run with PYTHONHASHSEED=0."""
import argparse
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chess  # noqa: E402

import evidence_vs_random as evr  # noqa: E402
import plans as plans_mod  # noqa: E402
import rung4p  # noqa: E402
import why  # noqa: E402
from chessduel import BLACK, NAME, new_mind  # noqa: E402
from plansworld import give, read_mate_passed  # noqa: E402

APP_MIND = ("felt_znorm", "threat_funding", "commit_by_territory", "territory_outcome", "anti_own_targets", "improvement_territory", "improvement_options", "held_losses_by_state", "plan_step_tries", "relative_wants_met", "yield_by_felt", "plan_step_outcomes", "loop_site_not_blocked", "live_lost_slots", "ask_own_questions", "world_gain_regions", "territory_acts_now", "co_root_wants", "shared_situations", "kind_counts")   # (the mind's switches the app turns on)
APP_PLANS = ("ENABLE_DECLINE", "ENABLE_DEFENDED", "PROMOTE_TWO", "ENABLE_PROMOTE", "FORCE_VALUES", "KING_NO_SQUARE", "PLANS_THAT_WIN", "TEMPO_READ", "TEMPO_SAFE", "DISCOVER_THAT_WINS", "PIN_THAT_WINS", "ENABLE_NET", "OWN_CHECK_ONLY", "TEMPO_BY_PIECE", "LINE_READ")
APP_WORLD = dict(traded_now_lost=True, held_level_read=True, endangered_now_lost=True, check_shield_read=True, chain_sound_read=True, chain_sound_answer=True, chain_enables_read=True, promote_per_pawn=True, potential_net=True, forkable_read=True, mate_plans_gain=True, mate_tool_checks=True, mate_search_read=True, win_always=True, potential_reach=True, dedupe_piece_plans=True, trade_gains=True, tempo_now_lost=True, trading_read=True, trading_my_move=True, forkable_net=True, trapped_any=True, trapped_static=True, trap_save_net=True, trap_check_delays=True, ratio_read=True, ratio_plans_read=True,
                 capture_follow_read=True, ahead_is_hanging=True, exchange_chains=True, block_forces_read=True, develop_read=True, promote_read=True, stopmate_tool=True, endgame_no_ways=True, castling_by_move=True, trapped_read=True, win_plans_read=True, pawn_structure_read=True, lived_weight_read=True, force_names=True, danger_depth=14)


def switches():
    for k, v in evr.ABLATIONS["lived_v3l"].items():
        if k.startswith("plans."):
            setattr(plans_mod, k[len("plans."):], v)
    for k in APP_PLANS:
        setattr(plans_mod, k, True)
    import assume
    assume.NET_SEE_ONCE = True
    assume.NET_NEW_ONLY = True   # (2026-11-25: only captures the move newly allows are blamed on it)   # (2026-11-25: a capture's exchange counted once in the tool's net_after)
    import potential
    potential.FRESH_POTENTIAL = True   # (2026-11-25: a move in the pool re-enters at its force now, not an earlier position's)


def fresh(seed):
    a, w = new_mind(BLACK, None, seed=seed, half_moves=300)
    w.RESIGN_AFTER_NEW_MATES = 0
    for k, v in evr.ABLATIONS["lived_v3l"].items():
        if k.startswith("loop.") or k.startswith("plans."):
            continue
        if k.startswith("world."):
            setattr(w, k[len("world."):], v)
        else:
            setattr(a.mind.p, k, v)
    for k, v in APP_WORLD.items():
        setattr(w, k, v)
    for k in APP_MIND:
        setattr(a.mind.p, k, True)
    w.shown = w.read()
    return a, w


def judge(fen, uci):
    import chess.engine
    from mate_oracle import ENGINE
    eng = chess.engine.SimpleEngine.popen_uci(ENGINE)
    try:
        b = chess.Board(fen)
        lim = chess.engine.Limit(depth=14)
        best = eng.analyse(b, lim)
        s_best = best["score"].pov(b.turn).score(mate_score=3000)
        b2 = b.copy()
        b2.push(chess.Move.from_uci(uci))
        s_after = (-eng.analyse(b2, lim)["score"].pov(b2.turn).score(mate_score=3000) if not b2.is_game_over()
                   else (3000 if b2.is_checkmate() else 0))
        bm = best["pv"][0]
        loss = 0.0 if bm.uci() == uci else max(0.0, (s_best - s_after) / 100)
        mark = "??" if loss >= 3 else "?" if loss >= 1 else "?!" if loss >= 0.5 else ""
        return mark, f"   Stockfish (not seen by the mind): loses {loss:.2f} against {b.san(bm)}"
    finally:
        eng.quit()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--new", action="store_true")
    ap.add_argument("--move")
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()
    d = Path(args.dir)
    d.mkdir(parents=True, exist_ok=True)
    state = d / "state.pkl"
    switches()
    if args.new:
        a, w = fresh(args.seed)
        rung4p.save_run(str(state), a, w, None, {"played": [], "marks": {}})
        print("a fresh v3l mind plays Black; White to move")
        return
    a, w, _, st = rung4p.load_run(str(state))
    played, marks = st.get("played", []), st.get("marks", {})
    b = chess.Board(w.board.to_fen())
    m = chess.Move.from_uci(args.move)
    if m not in b.legal_moves:
        print("not legal:", args.move, "| legal:", " ".join(x.uci() for x in b.legal_moves))
        return
    played.append(b.san(m))
    w.actor = NAME[True]
    w.pend["White"] = {}
    w.act((w.label(m), w.ids_at(m.from_square), "present"))
    w.pend["White"] = {}
    if not w.over():
        w.actor = NAME[False]   # the news of White's move, shown and registered before the mind decides
        w.act(None)
        give(a, w)
        rung4p.save_run(str(d / f"g1_m{w.moved + 1:03}.pkl"), a, w, None, {"played": list(played)})
        n0 = w.moved
        t0 = time.time()
        for s in range(400):
            a._route = None
            fen0 = w.board.to_fen()
            w.actor = NAME[False]
            choice, _ = a.tick()
            read_mate_passed(a, choice)
            give(a, w)
            if w.moved > n0:
                route = a.__dict__.get("_route") or (("commit", None) if a.__dict__.get("committed") else None)
                e = why.explain(a, w, choice, route, fen0, "Black", w.moved, "v3l (played by Claude)")
                mark, verdict = judge(fen0, e["uci"])
                if mark:
                    marks[str(len(played))] = mark
                played.append(e["san"])
                head, rest = (e["text"].split(chr(10), 1) + [""])[:2]
                with open(d / "why.txt", "a", encoding="utf-8") as f:
                    f.write(head + chr(10) + verdict + chr(10) + rest + chr(10) + chr(10))
                print(f"mind: {e['san']}{mark}  ({s + 1} slices, {time.time() - t0:.0f}s){chr(10)}{verdict.strip()}")
                print(chr(10).join(e["text"].split(chr(10))[1:4]))
                break
        else:
            print("the mind made no move in 400 slices")
    rung4p.save_run(str(state), a, w, None, {"played": played, "marks": marks})
    nb = chess.Board(w.board.to_fen())
    print(" ".join((f"{i // 2 + 1}. " if i % 2 == 0 else "") + s_ + marks.get(str(i), "") for i, s_ in enumerate(played)))
    print(nb)
    if nb.is_game_over():
        print("game over:", nb.result())


if __name__ == "__main__":
    main()
