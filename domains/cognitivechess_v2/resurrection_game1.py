"""Rebuild the first game of play_traces/20261124_110058 as a move list from the saved positions (g2_m002.pkl's last_game: the board
before each of the mind's moves; g1_m088.pkl: the board after White's 44th), then print it as PGN with the game record."""
from pathlib import Path

import chess

import rung4p

D = Path(__file__).parent / "play_traces" / "20261124_110058"

a, w, _, _ = rung4p.load_run(str(D / "g2_m002.pkl"))
rec = w.games[0]
fens = [b.to_fen() for b, _, _, _ in w.last_game]
a1, w1, _, _ = rung4p.load_run(str(D / "g1_m088.pkl"))
fens.append(w1.board.to_fen())
print("record:", rec, " positions:", len(fens))


def key(b):
    return b.board_fen(), b.turn, b.castling_rights, b.ep_square


def connect(b0, target):
    """The shortest legal sequence (1 or 2 half-moves) from b0 to the target position."""
    t = chess.Board(target)
    for m1 in b0.legal_moves:
        c = b0.copy(); c.push(m1)
        if key(c) == key(t):
            return [m1]
        for m2 in c.legal_moves:
            d = c.copy(); d.push(m2)
            if key(d) == key(t):
                return [m1, m2]
    return None


board = chess.Board()
sans = []
for f in fens:
    seq = connect(board, f)
    if seq is None:
        print("gap before", f); break
    for m in seq:
        sans.append(board.san(m)); board.push(m)
print("half-moves rebuilt:", len(sans), " final fen:", board.fen())
pgn = " ".join((f"{i // 2 + 1}. " if i % 2 == 0 else "") + s for i, s in enumerate(sans))
print(pgn)
# the end: the mind's 44... exf6 and White's mate (from the trace: 44... exf6, record 1-0 at 89 half-moves)
if not board.is_game_over():
    for m in list(board.legal_moves):
        if board.san(m) == "exf6":
            board.push(m); sans.append("exf6")
            mates = [board.san(x) for x in board.legal_moves if board.gives_check(x) and chess.Board(board.fen()).is_checkmate() is False and (lambda bb: (bb.push(x), bb.is_checkmate())[1])(board.copy())]
            print("44... exf6; White's mating moves:", mates)
            break
