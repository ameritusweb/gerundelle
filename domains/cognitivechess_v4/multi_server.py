"""Six SOVs, one player (POC): the same mind six times over, each under one of six settings and with its own SOV and lived record
(match_server.py --code today --app --core v4 --trusted --setting S, one process each), all living the same game. At each of the
player's decisions every mind reports its evidence about the moves on offer (match_server.evidence: the world's predictions weighed
by its own lived trust and the provenance of its own relations); the best-backed mind decides and moves; the other five make that move
as their own push and watch what follows, so every mind's predictions about the moves played hold or break and its trust grows from
what it lived. Nothing reads Stockfish. To match.py it is one player (the same messages as match_server.py).
  python -X utf8 match.py --a-cmd multi_server.py --a-args "--settings as is|s16|s15|s2|pawns|minor pieces" ..."""
import argparse
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, required=True)
    ap.add_argument("--color", choices=("white", "black"), required=True)
    ap.add_argument("--settings", default="as is|s16|s15|s2|pawns|minor pieces")
    ap.add_argument("--log", default=None)
    args = ap.parse_args()
    from multiprocessing.connection import Client, Listener
    names = [s.strip() for s in args.settings.split("|") if s.strip()]
    env = dict(os.environ, PYTHONHASHSEED="0")
    env.pop("PYTHONPATH", None)
    procs, conns = [], []
    base = args.port + 1000   # (the six minds' ports, apart from the match's)
    for i, n in enumerate(names):
        cmd = [sys.executable, "-X", "utf8", os.path.join(HERE, "match_server.py"), "--port", str(base + i), "--color", args.color,
               "--code", "today", "--app", "--core", "v4", "--trusted"] + ([] if n == "as is" else ["--setting", n])
        if args.log:
            cmd += ["--log", args.log.replace(".jsonl", f"_m{i}.jsonl")]
        out = open(args.log.replace(".jsonl", f"_m{i}.stdout"), "w") if args.log else subprocess.DEVNULL
        procs.append(subprocess.Popen(cmd, env=env, stdout=out, stderr=subprocess.STDOUT))
    for i in range(len(names)):
        for _ in range(600):
            try:
                conns.append(Client(("127.0.0.1", base + i), authkey=b"v4-match"))
                break
            except OSError:
                time.sleep(1)
    log = open(args.log, "a", encoding="utf-8") if args.log else None
    ex = ThreadPoolExecutor(len(names))
    alive = list(range(len(names)))

    def ask(i, msg):
        conns[i].send(msg)
        return conns[i].recv()

    def all_(msg, who=None):
        who = alive if who is None else who
        return dict(zip(who, ex.map(lambda i: ask(i, msg), who)))

    import chess
    board = chess.Board()
    lst = Listener(("127.0.0.1", args.port), authkey=b"v4-match")
    conn = lst.accept()
    try:
        while True:
            msg = conn.recv()
            if msg[0] == "quit":
                all_(("quit",))
                conn.send(("ok",))
                break
            if msg[0] == "new":
                board = chess.Board()
                all_(msg)
                conn.send(("ok",))
                continue
            if msg[0] == "again":
                reps = all_(msg)
                firsts = {r[1] for r in reps.values()}
                first = firsts.pop() if len(firsts) == 1 else None
                board = chess.Board()
                if first:
                    board.push_uci(first)
                conn.send(("ok", first))   # (the six worlds set back alike: their first move, if any)
                continue
            if msg[0] == "move":
                last = msg[1]
                if last:
                    board.push_uci(last)
                fen = board.fen()
                evs = all_(("evidence_after", last))   # each mind sees their move, then reports its evidence about its moves on offer
                ranked = sorted(alive, key=lambda i: (-evs[i][1][0] if evs[i][0] == "evidence" else 1, i))   # (ties: the list's order)
                chosen = ranked[0]
                rep = ask(chosen, ("move", None))
                if rep[0] != "move":
                    conn.send(rep)
                    continue
                uci = rep[1]
                others = [i for i in alive if i != chosen]
                forced = all_(("force", None, uci), others)
                for i, r in forced.items():
                    if r[0] != "ok":   # (a mind that couldn't make the move is out of step: no longer asked)
                        alive.remove(i)
                if log:
                    log.write(json.dumps(dict(fen=fen, uci=uci, chosen=names[chosen], evidence={names[i]: evs[i][1] for i in evs},
                                              dropped=[names[i] for i, r in forced.items() if r[0] != "ok"])) + "\n")
                    log.flush()
                board.push_uci(uci)
                conn.send(("move", uci))
                continue
    finally:
        try:
            conn.close()
            lst.close()
        except Exception:
            pass
        for p in procs:
            try:
                p.wait(timeout=60)
            except Exception:
                p.kill()
        os._exit(0)


if __name__ == "__main__":
    main()
