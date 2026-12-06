"""Positions and their moves' reading changes for one player (STYLE.md): from the PGN library, the player's games (name variants
merged), every position from ply 16 on where the player was to move, and, from the same games, every one where the opponent was. Per
position: each legal move's change in the readings (readings.move_features) and which move was played. -> style/data/<player>.npz
python -X utf8 extract.py <player> [--games 400] [--seed 0] [--workers 20]"""
import argparse
import io
import multiprocessing as mp
import random
import sys
from pathlib import Path

LIB = Path("E:/parallel/ParallelReverseAutoDiff/ParallelReverseAutoDiff/examples/gnn/ParallelReverseAutoDiff.GnnExample/PGNLibrary")
PLAYERS = ("carlsen", "kasparov", "anand", "karpov", "kramnik", "nepomniachtchi", "khalifman", "seirawan", "fischer", "nakamura",
           "aronian", "ivanchuk", "topalov", "vachier", "grischuk", "gelfand")   # the 16 with the most games (surname, merged)
MIN_PLY = 16
HERE = Path(__file__).parent


def parse(name):
    """'White vs Black, result, uuid.pgn' -> (white, black, result) or None."""
    try:
        players, result, _ = name.rsplit(", ", 2)
        white, black = players.split(" vs ", 1)
        return white.strip(), black.strip(), result.strip()
    except ValueError:
        return None


def surname(name):
    """The name's first word, lowercased: 'Kasparov, Gary', 'Kasparov,G', 'Kasparov' -> 'kasparov' (first a substring match, which
    would have taken 'so' inside hundreds of names)."""
    import re
    parts = re.split(r"[,\s]+", name.strip().lower())
    return parts[0] if parts else ""


def is_player(name, keys):
    return surname(name) in keys


def one_game(job):
    path, colour = job   # colour: the player's colour in this game
    import chess
    import chess.pgn
    sys.path.insert(0, str(HERE))
    from readings import move_features
    text = Path(path).read_text(encoding="utf-8", errors="ignore")
    game = chess.pgn.read_game(io.StringIO(text))
    if game is None:
        return None
    board = game.board()
    out = []   # (whose: 1 the player, 0 the opponent; rows; chosen index)
    for ply, move in enumerate(game.mainline_moves()):
        if ply >= MIN_PLY and board.legal_moves.count() > 1:
            moves, rows = move_features(board)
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
    ap.add_argument("--games", type=int, default=400)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--workers", type=int, default=20)
    args = ap.parse_args()
    import numpy as np
    import chess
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
    print(f"{args.player}: {len(jobs)} games", flush=True)
    with mp.get_context("spawn").Pool(args.workers) as pool:
        results = pool.map(one_game, jobs, chunksize=4)
    X, chosen, start, whose, game_id = [], [], [], [], []
    for g, res in enumerate(results):
        for w_, rows, c in res or []:
            start.append(len(X))
            X.extend(rows)
            chosen.append(c)
            whose.append(w_)
            game_id.append(g)
    start.append(len(X))
    out = HERE / "data" / f"{args.player}.npz"
    out.parent.mkdir(exist_ok=True)
    np.savez_compressed(out, X=np.array(X, dtype=np.float32), chosen=np.array(chosen), start=np.array(start), whose=np.array(whose),
                        game=np.array(game_id))
    print(f"{args.player}: {len(chosen)} positions ({sum(whose)} the player's), {len(X)} moves -> {out}", flush=True)


if __name__ == "__main__":
    main()
