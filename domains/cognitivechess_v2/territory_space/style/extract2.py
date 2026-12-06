"""Granular extraction (readings2.py) for one player: every position from ply 16 on where the player was to move, and where the
opponent was, with each legal move's sparse feature change and which was played. -> style/data2/<player>.npz (CSR parts + meta)
python -X utf8 extract2.py <player> [--games 700] [--seed 0] [--workers 20]"""
import argparse
import io
import multiprocessing as mp
import random
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
from extract import LIB, MIN_PLY, is_player, parse


def one_game(job):
    path, colour = job
    import chess
    import chess.pgn
    sys.path.insert(0, str(HERE))
    from readings2 import move_rows
    game = chess.pgn.read_game(io.StringIO(Path(path).read_text(encoding="utf-8", errors="ignore")))
    if game is None:
        return []
    board = game.board()
    out = []
    for ply, move in enumerate(game.mainline_moves()):
        if ply >= MIN_PLY and board.legal_moves.count() > 1:
            moves, rows = move_rows(board)
            try:
                chosen = moves.index(move)
            except ValueError:
                return out
            out.append((int(board.turn == colour), rows, chosen))
        board.push(move)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("player")
    ap.add_argument("--games", type=int, default=700)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--workers", type=int, default=20)
    args = ap.parse_args()
    import chess
    import numpy as np
    keys = (args.player,)
    jobs = []
    for p in sorted(LIB.rglob("*.pgn")):
        r = parse(p.name)
        if r is None:
            continue
        w, b, _ = r
        if is_player(w, keys) and not is_player(b, keys):
            jobs.append((str(p), chess.WHITE))
        elif is_player(b, keys) and not is_player(w, keys):
            jobs.append((str(p), chess.BLACK))
    random.Random(args.seed).shuffle(jobs)
    jobs = jobs[:args.games]
    with mp.get_context("spawn").Pool(args.workers) as pool:
        results = pool.map(one_game, jobs, chunksize=2)
    indptr, indices, data, chosen, start, whose, game_id = [0], [], [], [], [0], [], []
    nrows = 0
    for g, res in enumerate(results):
        for w_, rows, c in res:
            for row in rows:
                indices.extend(row.keys())
                data.extend(row.values())
                indptr.append(len(indices))
            nrows += len(rows)
            start.append(nrows)
            chosen.append(c)
            whose.append(w_)
            game_id.append(g)
    out = HERE / "data2" / f"{args.player}.npz"
    out.parent.mkdir(exist_ok=True)
    np.savez_compressed(out, indptr=np.array(indptr, dtype=np.int64), indices=np.array(indices, dtype=np.int32),
                        data=np.array(data, dtype=np.float32), chosen=np.array(chosen), start=np.array(start), whose=np.array(whose),
                        game=np.array(game_id))
    print(f"{args.player}: {len(jobs)} games, {len(chosen)} positions ({sum(whose)} the player's), {nrows} moves, "
          f"{len(indices)} nonzeros -> {out}", flush=True)


if __name__ == "__main__":
    main()
