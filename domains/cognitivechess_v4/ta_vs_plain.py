"""A series between the plain build on the core and a saved territory-assumptions mind on the core (cognitivechess_v4, 2026-12-03).

One process a mind (the core is installed per process, as match.py runs its players): --serve builds one side and speaks match_server's
protocol over a local connection (("new",), ("move", the other side's move or None) -> ("move", uci, explanation) or ("over", text),
("again", the move that ended the last game if this side hasn't seen it) -> ("ok", its first move if it made one as the world was set
back), ("quit",)). The driver spawns both, keeps the board for the rules as match.py's play_one does (mate, stalemate, the draws by
repetition, fifty moves and material, 300 half-moves), and plays --games games back to back with the same two minds, lifelong (the
page's new game between them: each mind sees the end, its world is set back; nothing is reset). Per game k: <out>/game_<k>.pgn,
moves_<k>.jsonl (each move, its side, seconds, explanation, the asks made in it), why_<k>_<side>.txt, judge_<k>.json (Stockfish depth 14
on every move after the game: top-1 / top-5 share and the loss in pawns, read only here, never by a mind), and each mind saved after
the game in <out>/minds/ (save_mind.save). results.jsonl: one line a game; the summary printed at the end.
  White: the plain build (play_core.new, assumptions off), seed --seed.
  Black: --load <pkl>, a mind play_core.py saved (its agent and world replaced into a fresh build, save_mind.load; the core installed on
         it, the module reinstalled on its saved state, as territorialchess/harness.load does), then the page's new game.
  python -X utf8 -u ta_vs_plain.py --load play_core_traces/<start>/mind_g3_m046_end.pkl --games 5 --out ta_vs_plain/<name>"""
import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
AUTH = b"ta-vs-plain"


def save_core_mind(g, path):
    """save_mind.save with the core hook's closures set aside (territorialchess/live.py)"""
    import save_mind
    terr_ = g.a.mind.territory.__dict__
    held_t = {k_: terr_.pop(k_) for k_ in ("serve_hook", "_core_served") if k_ in terr_}
    try:
        save_mind.save(g, path)
    finally:
        terr_.update(held_t)


def serve(args):
    import play_core
    mc = play_core.setup()
    import chess
    import web_chess
    from multiprocessing.connection import Listener
    if args.load:
        import match_server
        import r0
        import save_mind
        import territory_assumptions
        g = r0.build("today", args.seed, {}, human_white=(args.color == "black"))
        match_server.app_switches(g)
        save_mind.load(g, args.load)   # (the saved agent and world in; the module reinstalled below, on the core)
        mc.install(g.a)
        terr = g.a.mind.territory
        terr.__dict__["serve"] = lambda: (None if terr.__dict__.get("_core_served") is None else dict(terr.__dict__["_core_served"]))
        g.a.trusted_effects = True
        territory_assumptions.install(g, depth=12)

        def serve_hook(base):
            terr.__dict__["_core_served"] = base
            return terr.serve()
        terr.__dict__["serve_hook"] = serve_hook
        g.new_game()   # (the saved game left where it was: the mind sees its end, its world set back)
    else:
        g = play_core.new(mc, args.seed, human_white=(args.color == "black"), assumptions=False)
    lst = Listener(("127.0.0.1", args.port), authkey=AUTH)
    conn = lst.accept()

    def st():
        return g.a.__dict__.get("territory_assumptions")

    try:
        while True:
            msg = conn.recv()
            if msg[0] == "quit":
                conn.send(("ok",))
                break
            if msg[0] == "new":
                conn.send(("ok", dict(loaded=bool(args.load), games=len(g.w.games), asked=len(st()["asked"]) if st() else None,
                                      first=g.last if g.w.moved else None)))
                continue
            if msg[0] == "save":
                t0 = time.time()
                save_core_mind(g, msg[1])
                conn.send(("ok", round(time.time() - t0, 1)))
                continue
            if msg[0] == "again":   # (match_server's: the move that ended the last game, if this side hasn't seen it; then the page's new game)
                if msg[1]:
                    g.human(msg[1])
                g.new_game()
                conn.send(("ok", g.last if g.w.moved else None))
                continue
            if msg[0] == "move":
                if msg[1]:
                    g.human(msg[1])
                if g.over():
                    conn.send(("over", g.end_text()))
                    continue
                b = chess.Board(g.w.board.to_fen())
                n_e = len(g.explanations)
                n_a = len(st()["asked"]) if st() else 0
                for _ in range(web_chess.MAX_SLICES + 5):
                    g.think()
                    if g.over() or chess.Board(g.w.board.to_fen()).board_fen() != b.board_fen():
                        break
                b1 = chess.Board(g.w.board.to_fen())
                uci = next((m.uci() for m in b.legal_moves if (lambda c: (c.push(m), c.board_fen() == b1.board_fen())[1])(b.copy())), None)
                text = g.explanations[-1] if len(g.explanations) > n_e else ""
                asks = play_core.asks_text(g, n_a) if st() else []
                if asks:
                    text = text + "\n" + "\n".join(asks)
                conn.send(("move", uci, text, len(asks)) if uci else ("over", g.end_text() if g.over() else "no move"))
    finally:
        conn.close()
        lst.close()
        sys.stdout.flush()
        os._exit(0)


def judge(moves, path):
    """Stockfish on every move after the game: its loss in pawns against the best move, top-1 / top-5 membership, per side."""
    import chess
    import chess.engine
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "cognitivechess_v2"))
    from mate_oracle import ENGINE
    eng = chess.engine.SimpleEngine.popen_uci(ENGINE)
    eng.configure({"Threads": 2})
    b = chess.Board()
    rows = []
    try:
        for i, m in enumerate(moves):
            infos = eng.analyse(b, chess.engine.Limit(depth=14), multipv=5)
            top = [x["pv"][0].uci() for x in infos if x.get("pv")]
            best = infos[0]["score"].pov(b.turn).score(mate_score=3000)
            mv = chess.Move.from_uci(m["uci"])
            b2 = b.copy()
            b2.push(mv)
            after = (-eng.analyse(b2, chess.engine.Limit(depth=14))["score"].pov(b2.turn).score(mate_score=3000)
                     if not b2.is_game_over() else (3000 if b2.is_checkmate() else 0))
            loss = 0.0 if top and top[0] == m["uci"] else max(0.0, (best - after) / 100)
            rows.append(dict(ply=i + 1, side=m["side"], uci=m["uci"], top1=bool(top) and top[0] == m["uci"], top5=m["uci"] in top,
                             loss=round(loss, 2), eval_after=round(after / 100, 2)))
            b.push(mv)
    finally:
        eng.quit()
    summary = {}
    for side in ("white", "black"):
        rs = [r for r in rows if r["side"] == side]
        summary[side] = dict(moves=len(rs), top1=sum(r["top1"] for r in rs), top5=sum(r["top5"] for r in rs),
                             blunders=sum(r["loss"] >= 3 for r in rs), mistakes=sum(1 <= r["loss"] < 3 for r in rs),
                             mean_loss=round(sum(r["loss"] for r in rs) / len(rs), 2) if rs else None)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(dict(summary=summary, moves=rows), f, indent=1)
    return summary


def play_one(conns, k, out, first):
    """one game of the series -> (board, moves, result, reason); first: White's first move if its new game made one"""
    import chess
    import chess.pgn
    board = chess.Board()
    last, moves = None, []
    why = {"white": [], "black": []}
    asks = {"white": 0, "black": 0}
    if first:
        board.push(chess.Move.from_uci(first))
        last = first
        moves.append(dict(ply=1, side="white", uci=first, san=chess.Board().san(chess.Move.from_uci(first)), secs=0.0))
    t0 = time.time()
    while True:
        if board.is_game_over(claim_draw=False):
            result, reason = board.result(claim_draw=False), "the rules"
            break
        if board.is_repetition(3) or board.halfmove_clock >= 100:
            result, reason = "1/2-1/2", "repetition or the fifty-move rule"
            break
        if board.ply() >= 300:
            result, reason = "1/2-1/2", "the 300 half-move cap"
            break
        side = "white" if board.turn == chess.WHITE else "black"
        t1 = time.time()
        conns[side].send(("move", last))
        rep = conns[side].recv()
        if rep[0] != "move":
            result, reason = "*", f"{side}: {rep}"
            break
        mv = chess.Move.from_uci(rep[1])
        if mv not in board.legal_moves:
            result, reason = "*", f"{side} played an illegal move {rep[1]}"
            break
        san = board.san(mv)
        moves.append(dict(ply=board.ply() + 1, side=side, uci=rep[1], san=san, secs=round(time.time() - t1, 1), asks=rep[3]))
        asks[side] += rep[3]
        why[side].append(rep[2])
        with open(os.path.join(out, f"moves_{k}.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(dict(moves[-1], why=rep[2])) + "\n")
        board.push(mv)
        last = rep[1]
        n = board.ply()
        print(f"g{k} {(n + 1) // 2}{'.' if n % 2 else '...'} {san}  ({side}, {moves[-1]['secs']} s; {time.time() - t0:.0f} s)"
              + ("  [asked the tool]" if rep[3] else ""), flush=True)
    for side in ("white", "black"):
        with open(os.path.join(out, f"why_{k}_{side}.txt"), "w", encoding="utf-8") as f:
            f.write("\n\n".join(why[side]))
    return board, moves, result, reason, asks, last


def drive(args):
    import chess
    import chess.pgn
    from multiprocessing.connection import Client
    os.makedirs(os.path.join(args.out, "minds"), exist_ok=True)
    env = dict(os.environ, PYTHONHASHSEED="0")
    env.pop("PYTHONPATH", None)
    procs, conns = {}, {}
    for color, port, extra in (("white", args.port, []), ("black", args.port + 1, ["--load", args.load])):
        cmd = [sys.executable, "-X", "utf8", "-u", os.path.abspath(__file__), "--serve", "--port", str(port), "--color", color,
               "--seed", str(args.seed)] + extra
        procs[color] = subprocess.Popen(cmd, cwd=HERE, env=env, stdout=open(os.path.join(args.out, f"server_{color}.log"), "w"),
                                        stderr=subprocess.STDOUT)
    results = []
    try:
        for color, port in (("white", args.port), ("black", args.port + 1)):
            for _ in range(600):
                try:
                    conns[color] = Client(("127.0.0.1", port), authkey=AUTH)
                    break
                except OSError:
                    time.sleep(1)
            conns[color].send(("new",))
            rep = conns[color].recv()
            print(f"{color} ready: {rep[1]}", flush=True)
        first = None
        board = last = None
        for k in range(args.games):
            if k > 0:   # (match.py: the move that ended the last game, to the side that hasn't seen it; then each mind's new game)
                firsts = {}
                for side in ("white", "black"):
                    unseen = last if (side == "white") == (board.turn == chess.WHITE) else None
                    conns[side].send(("again", unseen))
                    firsts[side] = conns[side].recv()[1]
                first = firsts["white"]
            t0 = time.time()
            board, moves, result, reason, asks, last = play_one(conns, k, args.out, first)
            game = chess.pgn.Game.from_board(board)
            game.headers.update(White="plain build (v4 core)", Black=f"territory assumptions, saved ({os.path.basename(args.load)})",
                                Result=result, Round=str(k), Event=f"ta_vs_plain: {reason}")
            with open(os.path.join(args.out, f"game_{k}.pgn"), "w", encoding="utf-8") as f:
                print(game, file=f)
            print(f"\n== game {k}: {result} ({reason}), {board.ply()} half-moves, {time.time() - t0:.0f} s; "
                  f"asks: white {asks['white']}, black {asks['black']}", flush=True)
            for side in ("white", "black"):
                conns[side].send(("save", os.path.join(args.out, "minds", f"{side}_after{k}.pkl")))
                conns[side].recv()
            print("judging with Stockfish (depth 14)...", flush=True)
            summary = judge(moves, os.path.join(args.out, f"judge_{k}.json"))
            for side in ("white", "black"):
                print(f"  {side}: {summary[side]}", flush=True)
            row = dict(game=k, result=result, reason=reason, plies=board.ply(), asks=asks, judge=summary)
            results.append(row)
            with open(os.path.join(args.out, "results.jsonl"), "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")
    finally:
        for c in conns.values():
            try:
                c.send(("quit",))
            except Exception:
                pass
        for p in procs.values():
            try:
                p.wait(timeout=120)
            except Exception:
                p.kill()
    score = {"1-0": (1, 0), "0-1": (0, 1), "1/2-1/2": (0.5, 0.5)}
    w = sum(score.get(r["result"], (0, 0))[0] for r in results)
    b = sum(score.get(r["result"], (0, 0))[1] for r in results)
    print(f"\nseries: plain build {w} - {b} territory assumptions over {len(results)} games")
    for r in results:
        print(f"  game {r['game']}: {r['result']} in {r['plies']} half-moves ({r['reason']}); asks black {r['asks']['black']}; "
              f"top-5 white {r['judge']['white']['top5']}/{r['judge']['white']['moves']}, black {r['judge']['black']['top5']}/{r['judge']['black']['moves']}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--serve", action="store_true")
    ap.add_argument("--port", type=int, default=47411)
    ap.add_argument("--color", choices=("white", "black"), default="white")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--games", type=int, default=1)
    ap.add_argument("--load", default=None, help="the saved territory-assumptions mind (Black)")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    if args.serve:
        serve(args)
    else:
        if not args.load:
            ap.error("--load <pkl> is required")
        args.out = args.out or os.path.join(HERE, "ta_vs_plain", time.strftime("%Y%m%d_%H%M%S"))
        drive(args)


if __name__ == "__main__":
    main()
