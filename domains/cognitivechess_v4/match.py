"""A match between two v4 minds: A with the switches given (--switch), B the site mind as served (none); colours alternating game by game (A White in even
games), each game seeded (the minds' worlds: --seed + game). Each mind a match_server.py process; the board kept here (python-chess)
for the rules — mate, stalemate, the draws by repetition, fifty moves and material — and the site's 300 half-move cap as a draw.
Out: --out/results.jsonl (one line a game), --out/game_<n>.pgn, the players' logs.
  python -X utf8 match.py --switch ahead_is_hanging=1 --games 20 --parallel 4 --out <dir>"""
import argparse
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))


def play(args, n):
    import chess
    import chess.pgn
    from multiprocessing.connection import Client
    a_white = n % 2 == 0
    seed = args.seed + n
    port_w, port_b = args.port + 2 * n, args.port + 2 * n + 1
    env = dict(os.environ, PYTHONHASHSEED="0")
    env.pop("PYTHONPATH", None)
    procs, conns = [], {}
    for color, port, sw in (("white", port_w, args.switch if a_white else []), ("black", port_b, [] if a_white else args.switch)):
        script = args.a_cmd if (args.a_cmd and (color == "white") == a_white) else "match_server.py"   # (A's player: e.g. multi_server.py)
        cmd = [sys.executable, "-X", "utf8", os.path.join(HERE, script), "--port", str(port), "--color", color,
               "--log", os.path.join(args.out, f"game_{n}_{color}.jsonl")]
        for s in sw:
            cmd += ["--switch", s]
        if (color == "white") == a_white:   # (A's own build: e.g. --code today --app)
            cmd += args.a_args.split()
        else:   # (B's own build; none: the site mind as served)
            cmd += args.b_args.split()
        if args.save_minds:   # (each mind saved after each game: <out>/minds/game_<n>_<color>_after<k>.pkl)
            os.makedirs(os.path.join(args.out, "minds"), exist_ok=True)
            cmd += ["--save-prefix", os.path.join(args.out, "minds", f"game_{n}_{color}")]
        if args.resume_from is not None:   # (each mind from its save after round --resume-after)
            cmd += ["--resume", os.path.join(args.resume_from, "minds", f"game_{n}_{color}_after{args.resume_after}.pkl")]
        procs.append(subprocess.Popen(cmd, env=env, stdout=open(os.path.join(args.out, f"game_{n}_{color}.stdout"), "w"),
                                      stderr=subprocess.STDOUT))
    try:
        for color, port in (("white", port_w), ("black", port_b)):
            for _ in range(300):
                try:
                    conns[color] = Client(("127.0.0.1", port), authkey=b"v4-match")
                    break
                except OSError:
                    time.sleep(1)
            conns[color].send(("new", seed))
            conns[color].recv()
        out = []
        k0 = 0 if args.resume_from is None else args.resume_after + 1   # (resumed: the series goes on from the round after the save)
        for k in range(k0, args.series):   # (a series: the same two minds game after game, as the page's new game keeps its mind)
            if k > k0:
                firsts = {}
                for side in ("white", "black"):   # the move that ended the last game, to the side that hasn't seen it
                    unseen = last if (side == "white") == (board.turn == chess.WHITE) else None
                    conns[side].send(("again", unseen))
                    firsts[side] = conns[side].recv()[1]
            out.append(play_one(args, n, k, a_white, seed, conns, firsts if k > k0 else {}))
            board, last = out[-1].pop("_board"), out[-1].pop("_last")
        return out
    finally:
        for c in conns.values():
            try:
                c.send(("quit",))
            except Exception:
                pass
        for p in procs:
            try:
                p.wait(timeout=300)   # (a player prunes and saves its mind on quit: time for that)
            except Exception:
                p.kill()


def play_one(args, n, k, a_white, seed, conns, firsts):
    """one game of a series between the connected players -> its record (and the final board and last move, for the next game)"""
    import chess
    import chess.pgn
    if True:
        board = chess.Board()
        last, why, t0 = None, None, time.time()
        if firsts.get("white"):   # (White's first move, made as its world was set back: the page's new game)
            board.push(chess.Move.from_uci(firsts["white"]))
            last = firsts["white"]
        opening = (args.openings.split(";")[(n // 2) % len(args.openings.split(";"))].split()   # (every game of a series: first only the
                   if args.openings and not firsts.get("white") else [])   # first, guarding a clash with a first move the page's new game
        #   makes as the world is set back — which never happened, 23 of 23 null: later games all began from the start, near-duplicates)
        for mv_ in opening:   # (--openings: the game's first moves, each made by its side as its own push — match_server "force")
            side = "white" if board.turn == chess.WHITE else "black"
            conns[side].send(("force", last, mv_))
            rep_ = conns[side].recv()
            if rep_[0] != "ok":
                raise RuntimeError(f"opening move {mv_} not made by {side}: {rep_}")
            board.push(chess.Move.from_uci(mv_))
            last = mv_
        while True:
            if board.is_game_over(claim_draw=False):
                why = board.result(claim_draw=False)
                break
            if board.is_repetition(3) or board.halfmove_clock >= 100:   # (the draws as the site's world applies them, when they
                why = "1/2-1/2"   # happen, nobody claiming: gameworld.draw_reason. 2026-11-29: first claim_draw=True, which ended a game
                break             # where a move *could* make the third repetition — game 3 at +5.5 for Black, the position there twice)
            if board.ply() >= 300:
                why = "1/2-1/2"
                break
            side = "white" if board.turn == chess.WHITE else "black"
            conns[side].send(("move", last))
            rep = conns[side].recv()
            if rep[0] != "move":
                why = f"* ({side}: {rep})"
                break
            mv = chess.Move.from_uci(rep[1])
            if mv not in board.legal_moves:
                why = f"* ({side} played an illegal move {rep[1]})"
                break
            board.push(mv)
            last = rep[1]
        result = why.split(" ")[0]
        a_score = {"1-0": 1.0 if a_white else 0.0, "0-1": 0.0 if a_white else 1.0, "1/2-1/2": 0.5}.get(result)
        game = chess.pgn.Game.from_board(board)
        game.headers.update(White="A (" + ",".join(args.switch) + args.a_args + ")" if a_white else
                            ("B (" + args.b_args + ")" if args.b_args else "B (the site mind)"),
                            Black=("B (" + args.b_args + ")" if args.b_args else "B (the site mind)") if a_white else "A (" + ",".join(args.switch) + args.a_args + ")", Result=result, Round=str(n))
        print(game, file=open(os.path.join(args.out, f"game_{n}.pgn" if args.series == 1 else f"game_{n}_{k}.pgn"), "w"))
        return dict(game=n, series_game=k, seed=seed, a_white=a_white, result=why, a_score=a_score, plies=board.ply(),
                    secs=round(time.time() - t0), _board=board, _last=last)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--switch", action="append", default=[])
    ap.add_argument("--games", type=int, default=20)
    ap.add_argument("--a-cmd", default=None, help="A's player script instead of match_server.py, e.g. multi_server.py")
    ap.add_argument("--save-minds", action="store_true", help="save each mind after each game (players' --save-prefix)")
    ap.add_argument("--resume-from", default=None, help="a run's --out whose minds/ to start from (with --resume-after K)")
    ap.add_argument("--resume-after", type=int, default=0, help="the round (0-based) whose saved minds to start from")
    ap.add_argument("--openings", default=None, help="each game pair's first moves, ';'-separated (game n uses n // 2), e.g. \"e2e4 e7e5;d2d4 d7d5\"")
    ap.add_argument("--b-args", default="", help="more options for B's player; none: the site mind as served")
    ap.add_argument("--a-args", default="", help="more options for A's player (match_server.py), e.g. \"--code today --app\"")
    ap.add_argument("--only", default=None, help="these games only (comma-separated numbers), e.g. replayed after a fix")
    ap.add_argument("--parallel", type=int, default=4)
    ap.add_argument("--series", type=int, default=1, help="games per pairing, the same two minds throughout (the page's new game)")
    ap.add_argument("--seed", type=int, default=100)
    ap.add_argument("--port", type=int, default=6400)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)
    res = open(os.path.join(args.out, "results.jsonl"), "a", encoding="utf-8")
    with ThreadPoolExecutor(args.parallel) as ex:
        for rs_ in ex.map(lambda n: play(args, n), [int(x) for x in args.only.split(",")] if args.only else range(args.games)):
            for r in rs_:
                res.write(json.dumps(r) + "\n")
                res.flush()
                print(f"game {r['game']}.{r['series_game']}: A {'White' if r['a_white'] else 'Black'}, {r['result']}, {r['plies']} plies, "
                      f"{r['secs']}s", flush=True)
    rs = [json.loads(l) for l in open(os.path.join(args.out, "results.jsonl"), encoding="utf-8")]
    sc = [r["a_score"] for r in rs if r["a_score"] is not None]
    print(f"A ({', '.join(args.switch)}) against the site mind: {sum(sc)} / {len(sc)} "
          f"({100 * sum(sc) / max(1, len(sc)):.0f}%); unfinished {sum(1 for r in rs if r['a_score'] is None)}", flush=True)


if __name__ == "__main__":
    main()
