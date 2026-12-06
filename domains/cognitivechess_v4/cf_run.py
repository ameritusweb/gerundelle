"""Every decision of both minds in a match between two site minds (match.py, no switches), each with the switch given turned on for that
decision alone (cf_switch.py, one process a decision, --workers at once), then Stockfish's evaluation of the game's move and the
switch's move, each from the mover's view (ground truth only: nothing here decides a move). Resumable (done decisions skipped).
  python -X utf8 cf_run.py --match match_s200 --switch ahead_is_hanging=1 --out cf_s200_aih"""
import argparse
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--match", required=True)
    ap.add_argument("--switch", action="append", default=[])
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--depth", type=int, default=18)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    import chess
    import chess.engine
    import chess.pgn
    os.makedirs(args.out, exist_ok=True)
    decisions_f = os.path.join(args.out, "decisions.jsonl")
    done = set()
    if os.path.exists(decisions_f):
        for l in open(decisions_f, encoding="utf-8"):
            r = json.loads(l)
            done.add((r["pgn"], r["ply"]))
    jobs = []
    for l in open(os.path.join(args.match, "results.jsonl"), encoding="utf-8"):
        r = json.loads(l)
        pgn = os.path.join(args.match, f"game_{r['game']}.pgn").replace("\\", "/")
        n = sum(1 for _ in chess.pgn.read_game(open(pgn, encoding="utf-8")).mainline_moves())
        for ply in range(n):
            if (pgn, ply) not in done:
                jobs.append((pgn, "white" if ply % 2 == 0 else "black", r["seed"], ply))
    jobs.sort(key=lambda j: -j[3])   # (the longest replays first)
    print(f"{len(jobs)} decisions to try", flush=True)
    env = dict(os.environ, PYTHONHASHSEED="0")
    env.pop("PYTHONPATH", None)

    def one(j):
        pgn, color, seed, ply = j
        cmd = [sys.executable, "-X", "utf8", os.path.join(HERE, "cf_switch.py"), "--pgn", pgn, "--color", color, "--seed", str(seed),
               "--ply", str(ply), "--out", decisions_f]
        for s in args.switch:
            cmd += ["--switch", s]
        p = subprocess.run(cmd, env=env, capture_output=True, text=True)
        if p.returncode != 0:
            print(f"FAILED {pgn} ply {ply}: {p.stdout[-400:]} {p.stderr[-800:]}", flush=True)
        return j

    with ThreadPoolExecutor(args.workers) as ex:
        for i, j in enumerate(ex.map(one, jobs)):
            if (i + 1) % 20 == 0:
                print(f"{i + 1}/{len(jobs)}", flush=True)
    # ground truth: Stockfish on the game's move and the switch's move, from the mover's view
    sys.path.insert(0, os.path.join(HERE, "..", "cognitivechess_v2"))   # (the engine r0.setup gives the site mind)
    from mate_oracle import ENGINE
    eng = chess.engine.SimpleEngine.popen_uci(ENGINE)
    eng.configure({"Threads": 8, "Hash": 256})
    cache = {}

    def after(fen, uci):
        if (fen, uci) not in cache:
            b = chess.Board(fen)
            b.push(chess.Move.from_uci(uci))
            if b.is_game_over(claim_draw=False):   # (the mover mated them: won; otherwise drawn)
                cache[(fen, uci)] = 100000 if b.is_checkmate() else 0
            else:
                info = eng.analyse(b, chess.engine.Limit(depth=args.depth))
                cache[(fen, uci)] = -info["score"].pov(b.turn).score(mate_score=100000)
        return cache[(fen, uci)]

    recs = [json.loads(l) for l in open(decisions_f, encoding="utf-8")]
    recs.sort(key=lambda r: (r["pgn"], r["ply"]))
    out = open(os.path.join(args.out, "evaluated.jsonl"), "w", encoding="utf-8")
    for r in recs:
        b = chess.Board(r["fen"])
        best = eng.analyse(b, chess.engine.Limit(depth=args.depth))
        r["best_move"] = best["pv"][0].uci() if best.get("pv") else None
        r["best_cp"] = best["score"].pov(b.turn).score(mate_score=100000)
        r["game_cp"] = after(r["fen"], r["game_move"])
        r["switch_cp"] = after(r["fen"], r["switch_move"]) if r["switch_move"] else None
        out.write(json.dumps(r) + "\n")
        out.flush()
    eng.quit()
    ch = [r for r in recs if r["switch_move"] != r["game_move"]]
    print(f"{len(recs)} decisions; the switch changed {len(ch)}:", flush=True)
    for r in ch:
        d = (r["switch_cp"] - r["game_cp"]) if r["switch_cp"] is not None else None
        print(f"  {r['pgn']} ply {r['ply']} ({r['color']}): game {r['game_move']} {r['game_cp']}, switch {r['switch_move']} "
              f"{r['switch_cp']} ({'+' if d and d > 0 else ''}{d}), best {r['best_move']} {r['best_cp']}", flush=True)


if __name__ == "__main__":
    main()
