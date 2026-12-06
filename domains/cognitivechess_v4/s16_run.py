"""MultiMind's 16 settings at each of the site mind's decisions in a match game: for every decision of the side given, each setting but
"as is" (whose move is the game's own) tried by an exact replay to the decision with the setting applied there (cf_switch.py --setting,
one process each, --workers at once); then Stockfish's top 3 at each decision (ground truth only). Resumable.
Out: <out>/moves.jsonl (one line a decision and setting), <out>/summary.jsonl (one line a decision: top 3, each setting's move).
  python -X utf8 s16_run.py --pgn match_s200/game_3.pgn --color black --seed 203 --out s16/g3b"""
import argparse
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pgn", required=True)
    ap.add_argument("--color", choices=("white", "black"), required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--depth", type=int, default=16)
    ap.add_argument("--plies", default=None, help="only these decisions (comma-separated plies)")
    ap.add_argument("--today", action="store_true", help="the today's-code mind (cf_switch.py --today)")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    import chess
    import chess.engine
    import chess.pgn
    os.makedirs(args.out, exist_ok=True)
    S = json.load(open(os.path.join(HERE, "settings16.json"), encoding="utf-8"))
    names = [s["name"] for s in S["settings"] if s["name"] != "as is"]
    moves = [m.uci() for m in chess.pgn.read_game(open(args.pgn, encoding="utf-8")).mainline_moves()]
    plies = [p for p in range(len(moves)) if (p % 2 == 0) == (args.color == "white")]
    if args.plies:
        plies = [p for p in plies if p in {int(x) for x in args.plies.split(",")}]
    mf = os.path.join(args.out, "moves.jsonl")
    done = set()
    if os.path.exists(mf):
        for l in open(mf, encoding="utf-8"):
            r = json.loads(l)
            done.add((r["ply"], r["setting"]))
    jobs = [(p, n) for p in sorted(plies, reverse=True) for n in names if (p, n) not in done]   # (the longest replays first)
    print(f"{len(jobs)} replays", flush=True)
    env = dict(os.environ, PYTHONHASHSEED="0")
    env.pop("PYTHONPATH", None)

    def one(j):
        p, n = j
        cmd = [sys.executable, "-X", "utf8", os.path.join(HERE, "cf_switch.py"), "--pgn", args.pgn, "--color", args.color,
               "--seed", str(args.seed), "--ply", str(p), "--setting", n, "--out", mf] + (["--today"] if args.today else [])
        r = subprocess.run(cmd, env=env, capture_output=True, text=True)
        if r.returncode != 0:
            print(f"FAILED ply {p} {n}: {r.stdout[-300:]} {r.stderr[-600:]}", flush=True)
        return j

    with ThreadPoolExecutor(args.workers) as ex:
        for i, _ in enumerate(ex.map(one, jobs)):
            if (i + 1) % 50 == 0:
                print(f"{i + 1}/{len(jobs)}", flush=True)
    sys.path.insert(0, os.path.join(HERE, "..", "cognitivechess_v2"))
    from mate_oracle import ENGINE
    eng = chess.engine.SimpleEngine.popen_uci(ENGINE)
    eng.configure({"Threads": 8, "Hash": 256})
    by = {}
    for l in open(mf, encoding="utf-8"):
        r = json.loads(l)
        by.setdefault(r["ply"], {})[r["setting"]] = r["switch_move"]
    b = chess.Board()
    out = open(os.path.join(args.out, "summary.jsonl"), "w", encoding="utf-8")
    for p, mv in enumerate(moves):
        if p in plies:
            top = [i["pv"][0].uci() for i in eng.analyse(b, chess.engine.Limit(depth=args.depth), multipv=3) if i.get("pv")]
            row = dict(ply=p, fen=b.fen(), top3=top, settings={"as is": mv, **by.get(p, {})})
            out.write(json.dumps(row) + "\n")
        b.push(chess.Move.from_uci(mv))
    eng.quit()
    out.close()
    rows = [json.loads(l) for l in open(os.path.join(args.out, "summary.jsonl"), encoding="utf-8")]
    n = len(rows)
    a1 = sum(r["settings"]["as is"] == r["top3"][0] for r in rows)
    a3 = sum(r["settings"]["as is"] in r["top3"] for r in rows)
    w3 = sum(any(m in r["top3"] for m in r["settings"].values()) for r in rows)
    w1 = sum(r["top3"][0] in r["settings"].values() for r in rows)
    print(f"{n} decisions: as is top-1 {a1}, top-3 {a3}; some setting top-1 {w1}, top-3 {w3}", flush=True)


if __name__ == "__main__":
    main()
