"""Where the seven structure gerunds help and where they hurt (the user, 2026-11-23: "look at the new gerunds from the other session, and
find moments or situations in games where they would help versus not, using maybe a stockfish evaluation").

For positions of the 50 Leela games (intrinsic-motivation/leela_fit/data/b50.jsonl), every legal move of the side to move: the
structures it makes (structures.made_counts, as the mind reads them; plans of theirs on its pieces from plans.one_move, present or not;
owns from nothing, the games' capture history not kept), and Stockfish's judgement — how much worse than its best move it is, in pawns
(multi-PV over every legal move, depth --depth). Context, from the mind's own perception, read off the FEN: king-zone pressure (the
pressure_kingzone gerund), in check, material (up / even / down for the mover), captures on offer. One JSON line per position
(--out); summarised by gerund_moments_report.py.
Run (PYTHONHASHSEED=0): python -u -X utf8 gerund_moments.py [--every 4] [--from-ply 16] [--depth 10]"""
import argparse
import json
import os
import sys

import chess
import chess.engine

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chessduel  # noqa: E402,F401
import plans  # noqa: E402
import rustboard  # noqa: E402
import structures  # noqa: E402
from mate_oracle import ENGINE  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "intrinsic-motivation", "leela_fit", "data", "b50.jsonl")
VAL = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}


def piece_plans(board, them, me, memo):
    """{square name: "present"} of their one-move plans to win a piece of mine (made_counts' inviting reads only presence)."""
    from rustboard import square_name
    return {square_name(g[1]): "stoppable" for g in plans.one_move(board, them, me, memo) if g[0] == "piece"}


def context(fen):
    b = chess.Board(fen)
    me = b.turn
    bal = sum(VAL.get(p.piece_type, 0) * (1 if p.color == me else -1) for p in b.piece_map().values())
    return dict(pressure=structures.kingzone_pressure_fen(fen), check=b.is_check(),
                material="up" if bal >= 2 else "down" if bal <= -2 else "even",
                captures=any(b.is_capture(m) for m in b.legal_moves))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--every", type=int, default=4)
    ap.add_argument("--from-ply", type=int, default=16)
    ap.add_argument("--depth", type=int, default=10)
    ap.add_argument("--out", default="traces/gerund_moments.jsonl")
    ap.add_argument("--data", default=DATA, help="positions in b50.jsonl's shape (synth_positions.py's too)")
    args = ap.parse_args()
    plans.PIN_READ = True
    plans.THROUGH_CHECK = "best"
    rows = [json.loads(x) for x in open(args.data, encoding="utf-8")]
    rows = [r for r in rows if r["ply"] >= args.from_ply][:: args.every]
    done = set()
    if os.path.exists(args.out):
        done = {(json.loads(x)["game"], json.loads(x)["ply"]) for x in open(args.out, encoding="utf-8") if x.strip()}
    eng = chess.engine.SimpleEngine.popen_uci(ENGINE)
    eng.configure({"Threads": 1})
    for i, r in enumerate(rows):
        if (r["game"], r["ply"]) in done:
            continue
        fen = r["fen"]
        cb = chess.Board(fen)
        legal = list(cb.legal_moves)
        if len(legal) < 2:
            continue
        info = eng.analyse(cb, chess.engine.Limit(depth=args.depth), multipv=len(legal))
        score = {x["pv"][0].uci(): x["score"].pov(cb.turn).score(mate_score=3000) for x in info if x.get("pv")}
        best = max(score.values())
        wb = rustboard.WarpBoard.from_fen(fen)
        me = bool(cb.turn)
        them = not me
        memo = {}
        base = plans.turned(wb, me)
        pb = piece_plans(base, them, me, memo)
        b_, ms = plans.moves(base, me, memo)
        moves = {}
        for m in ms:
            u = m.uci() if hasattr(m, "uci") else None
            if u is None or u not in score:
                continue
            after = plans._after(b_, m)
            pa = piece_plans(after, them, me, memo)
            cnt = structures.made_counts(base, after, m, me, memo, set(), pb, pa)
            moves[u] = dict(loss=round((best - score[u]) / 100, 2), made={n: c for n, c in cnt.items() if c})
        out = dict(game=r["game"], ply=r["ply"], fen=fen, mover=r["mover"], played=r["move"],
                   strong=max(r["strong"], key=r["strong"].get) if r.get("strong") else None, context=context(fen), moves=moves)
        with open(args.out, "a", encoding="utf-8") as f:
            f.write(json.dumps(out) + "\n")
        if i % 20 == 0:
            print(f"{i}/{len(rows)} game {r['game']} ply {r['ply']}: {len(moves)} moves", flush=True)
    eng.quit()


if __name__ == "__main__":
    main()
