"""Trace (2026-11-23, the user: "it left its knight hanging out to dry"): 1.e4 Nf6 2.e5 Ne4 3.d4 Nf6?? — how the v3l mind read
its knight on e4 before, and on f6 after (effective_bearing), with the lived_v3l switches as the play app applies them."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chess
from chessduel import BLACK, new_mind
import evidence_vs_random as evr
import plans as plans_mod

a, w = new_mind(BLACK, None, seed=1, half_moves=300)
for k, v in evr.ABLATIONS["lived_v3l"].items():
    if k.startswith("loop."):
        continue
    if k.startswith("plans."):
        setattr(plans_mod, k[8:], v)
    elif k.startswith("world."):
        setattr(w, k[6:], v)
    else:
        setattr(a.mind.p, k, v)
print("traded_read", w.traded_read, "TRADE_DEPTH", w.TRADE_DEPTH, "PIN_READ", plans_mod.PIN_READ)
from plansworld import give
for u in ("e2e4", "g8f6", "e7e5" if False else None):
    pass
b = chess.Board()
for u in ("e2e4", "g8f6", "e4e5", "f6e4", "d2d4"):
    b.push_uci(u)
print(b)
# the world's own board, set to the position
import plansworld
w.board = w.board.__class__.from_fen(b.fen()) if hasattr(w.board.__class__, "from_fen") else w.board
print(type(w.board))
from rustboard import WarpBoard
for label, fen, sq in (("before (knight e4, after 3.d4)", b.fen(), chess.E4),):
    wb = WarpBoard.from_fen(fen)
    w._plan_memo = {}
    print(label, "e4:", w.effective_bearing(wb, sq, False))
    b2 = b.copy(); b2.push_uci("e4f6")
    wb2 = WarpBoard.from_fen(b2.fen())
    print("after 3...Nf6, knight f6:", w.effective_bearing(wb2, chess.F6, False))
    # what attacks e4
    print("e4 attacked by white:", wb.is_attacked_by(chess.E4, True))
    for alt in ("e7e6", "d7d5", "d7d6", "e4g5"):
        b3 = b.copy(); b3.push_uci(alt)
        wb3 = WarpBoard.from_fen(b3.fen()); 
        nsq = chess.Move.from_uci(alt).to_square if alt == "e4g5" else chess.E4
        print(alt, "knight:", w.effective_bearing(wb3, nsq, False))
