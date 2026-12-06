"""Replay game 2 of the play app's Leela session (play_traces/20261124_110058) from the mind game 2 started with, with every fix the app
has now (the user, 2026-11-24: "Why don't you replay game 2 from the same mind that game 2 started with. With all the fixes. Via a script
with logging, not the app"). Leela plays White as in the app's Watch (lc0t:0.5:small, policy sampled at temperature 0.5); the game is
played to its end (or the half-move cap). Logged per move: the move, how it was chosen (the Why's first line), the want held, the
tool's asks and mate answers, and Stockfish's eval (depth 12, never shown to the mind). The mind is saved every 10 of its moves; the game
is written as PGN.

  PYTHONHASHSEED=0 python -X utf8 replay_game2.py [--start play_traces/20261124_110058/g2_m002.pkl] [--out traces/replay_game2]"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chess  # noqa: E402
import chess.engine  # noqa: E402

import play_turn  # noqa: E402
import rung4p  # noqa: E402
import why  # noqa: E402
from chessduel import NAME  # noqa: E402
from engine_side import EngineSide  # noqa: E402
from mate_oracle import ENGINE  # noqa: E402
from plansworld import give, read_mate_passed, news_slice  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="play_traces/20261124_110058/g2_m002.pkl")
    ap.add_argument("--out", default="traces/replay_game2")
    ap.add_argument("--net", default="small")
    ap.add_argument("--slices", type=int, default=400)
    ap.add_argument("--games", type=int, default=1)   # (the same mind, game after game: it learns as it plays; the user, 2026-11-24, "DUH")
    ap.add_argument("--leela-draws", type=int, default=45)   # (the app's Leela generator, Random(9000), was 45 draws in when game 2 began:
    #   one per Leela move of game 1; found by matching Leela's game-2 moves, traces/find_leela_draws.py)
    ap.add_argument("--record", default="../Moves c4 Nc6 d4 Nf6 Nc3 Na5 e4 g6 e new77.txt")   # (game 2 as played: Leela plays its
    #   recorded move while the game is still on it, drawing as it did; live after the mind's first different move)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    log = open(os.path.join(args.out, "log.txt"), "a", encoding="utf-8")

    def say(text):
        print(text, flush=True)
        log.write(text + "\n")
        log.flush()

    play_turn.switches()   # (the plans module's switches, the app's)
    a, w, _, st = rung4p.load_run(args.start)
    for k, v in play_turn.APP_WORLD.items():
        setattr(w, k, v)
    for k in play_turn.APP_MIND:
        setattr(a.mind.p, k, True)
    w._plan_memo.clear()
    w.__dict__.pop("_effects_after", None)
    w.shown.update(w.read())
    from plansworld import seat
    me = bool(seat(w)[0])   # (its seat's colour: also from a mind saved at a game's end)
    played = list(st.get("played") or [])
    say(f"== start {args.start} at {time.strftime('%H:%M:%S')} | mind plays {'White' if me else 'Black'} | moves so far: {' '.join(played)}")
    lee = EngineSide(w, seed=0, spec=f"lc0t:0.5:{args.net}")
    for _ in range(args.leela_draws):
        lee.rng.random()
    record = open(args.record, encoding="utf-8").readline().split(":", 1)[1].split() if args.record and os.path.exists(args.record) else []
    on_record = played == record[:len(played)]
    say(f"   (Leela's generator {args.leela_draws} draws in; the game is on game 2's record: {on_record})")
    sf = chess.engine.SimpleEngine.popen_uci(ENGINE)
    sf.configure({"Threads": 1})
    game_n = 0
    for game_i in range(args.games):
        b_ = chess.Board(w.board.to_fen())
        if b_.is_game_over() or w.over() or w.moved >= w.moves:   # (a game over: the mind sees its end as the app has it, play_mind._new_game,
            g0 = len(w.games)                                    #  and its world is set back for the next)
            w.conclude() if hasattr(w, "conclude") else None
            for s_ in range(60):
                if len(w.games) > g0:
                    break
                w.pend[NAME[not me]] = {}
                w.actor = NAME[me]
                if w.moved < w.moves and not w.over():
                    w.moved = w.moves
                choice, _ = a.tick()
                read_mate_passed(a, choice)
                give(a, w)
            played, record, on_record = [], [], False
            if w.moved:   # (the mind moved in the slice that set its world back: White's first move)
                played.append(chess.Board().san(chess.Move.from_uci(next(x[1] for x in reversed(w.log) if x[2]).split(" ", 1)[1])))
            say(f"== new game ({len(w.games)} games lived) at {time.strftime('%H:%M:%S')}")
        game_n = len(w.games) + 1
        mind_moves = 0
        t_start = time.time()
        result, reason = "*", "half-move cap"
        while True:
            b = chess.Board(w.board.to_fen())
            if b.is_game_over() or w.over():
                result, reason = b.result(claim_draw=False), (w.draw_reason() if hasattr(w, "draw_reason") and b.result() == "1/2-1/2" else "game over")
                break
            if w.moved >= w.moves:
                break
            if b.turn != me:   # Leela's move, as the app's Watch plays it
                lee.world = w
                w.actor = NAME[not me]
                offers = w.offers()
                labels = sorted(offers)
                on_record = on_record and played == record[:len(played)]
                if on_record and len(record) > len(played):   # (still game 2: its recorded move, the generator drawn as it was then)
                    lee.rng.random()
                    want_uci = b.parse_san(record[len(played)]).uci()
                    lab = next(x for x in labels if offers[x].uci() == want_uci)
                else:
                    lab = lee.policy_pick(w, offers, labels) or lee.rng.choice(labels)
                mv = chess.Move.from_uci(offers[lab].uci())
                san = b.san(mv)
                them = NAME[not me]
                w.pend[them] = {}
                w.act((w.label(mv), w.ids_at(mv.from_square), "present"))
                w.pend[them] = {}
                w.actor = NAME[me]
                played.append(san)
                say((f"   {b.fullmove_number}. {san}" if b.turn == chess.WHITE else f"   {b.fullmove_number}... {san}") + ("  (as in game 2)" if on_record else "  (live)"))
                continue
            # the mind's move, as the app decides it (play_mind._mind_turn)
            n0, t0 = w.moved, time.time()
            if any((w.pend or {}).values()):
                w.actor = NAME[w.board.turn]
                news_slice(a, w)
            if mind_moves % 10 == 0:
                rung4p.save_run(os.path.join(args.out, f"g{game_n}_m{w.moved + 1:03}.pkl"), a, w, None, {"fen": w.board.to_fen(), "played": list(played)})
            asks0, answers0 = len(a.__dict__.get("tool_log", [])), len(getattr(a.tool, "mate_answers", []))
            moved = None
            for s in range(args.slices):
                a._route = None
                fen0 = w.board.to_fen()
                w.actor = NAME[me]
                choice, _ = a.tick()
                read_mate_passed(a, choice)
                give(a, w)
                if w.moved > n0:
                    e = why.explain(a, w, choice, a.__dict__.get("_route"), fen0, NAME[me], w.moved, "replay game 2")
                    moved = e
                    break
            if moved is None:
                say(f"   (no move in {args.slices} slices: stopped)")
                reason = "the mind made no move"
                break
            mind_moves += 1
            played.append(moved["san"])
            b1 = chess.Board(w.board.to_fen())
            try:
                sc = sf.analyse(b1, chess.engine.Limit(depth=12))["score"].pov(me)
                ev = f"mate in {sc.mate()}" if sc.is_mate() else f"{sc.score() / 100:+.2f}"
            except Exception:
                ev = "?"
            head = moved["text"].splitlines()[0]
            if on_record and len(record) >= len(played) and record[len(played) - 1] != moved["san"]:
                say(f"   ** the mind leaves game 2 here: it played {moved['san']}, game 2 had {record[len(played) - 1]}")
            want = next((l.strip() for l in moved["text"].splitlines() if l.strip().startswith("wanted:")), "")
            asks = a.__dict__.get("tool_log", [])[asks0:]
            answers = getattr(a.tool, "mate_answers", [])[answers0:]
            say(f"{head} | {want[:90]} | eval after (its side): {ev} | {time.time() - t0:.0f}s"
                + (f" | asked the tool: {[(str(c)[:30]) for _, c, _, _ in asks]}" if asks else "")
                + (f" | tool's mate line: {[(lab, k) for _, _, lab, k, _ in answers]}" if answers else ""))
            with open(os.path.join(args.out, "why.txt"), "a", encoding="utf-8") as f:
                f.write(moved["text"] + "\n\n")
        b = chess.Board(w.board.to_fen())
        if result == "*" and b.is_game_over():
            result = b.result(claim_draw=False)
        say(f"== game {game_n} end at {time.strftime('%H:%M:%S')} ({(time.time() - t_start) / 60:.0f} min): {result} ({reason}) | {len(played)} half-moves")
        pgn_moves = " ".join((f"{i // 2 + 1}. " if i % 2 == 0 else "") + s for i, s in enumerate(played))
        with open(os.path.join(args.out, "games.pgn"), "a", encoding="utf-8") as f:
            f.write(f'[Event "Replay of game 2, all fixes, game {game_n}"]\n[White "Leela lc0t:0.5:{args.net}"]\n[Black "Gerundelle (game 2 start mind)"]\n'
                    f'[Result "{result}"]\n[Termination "{reason}"]\n\n{pgn_moves} {result}\n')
        rung4p.save_run(os.path.join(args.out, "end.pkl"), a, w, None, {"fen": w.board.to_fen(), "played": list(played)})
        json.dump(played, open(os.path.join(args.out, "played.json"), "w"))
    lee.close()
    sf.quit()


if __name__ == "__main__":
    main()
