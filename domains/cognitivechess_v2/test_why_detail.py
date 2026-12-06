"""Check (2026-11-23): the detailed Why panel (why.every_move_lines) on a v3l mind seated after 22.Nc3 (chess111l)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rung4p, evidence_vs_random as evr, plans as plans_mod, why
from chessduel import configure
from league import PROFILES
from plansworld import give, read_mate_passed
FEN = "r3k2r/1b3ppp/2p1p3/1pPpP3/pP1P1b1P/P1Nq1BP1/R4P2/4QRK1 b kq - 2 22"
w, a = rung4p.build(0, FEN, dreams=True, half_moves=300, me=False)
configure(a, PROFILES["accepting_patient"], None)
for k, v in evr.ABLATIONS["lived_v3l"].items():
    if k.startswith("loop."): continue
    if k.startswith("plans."): setattr(plans_mod, k[8:], v)
    elif k.startswith("world."): setattr(w, k[6:], v)
    else: setattr(a.mind.p, k, v)
w.traded_now_lost = True; w.held_level_read = True
w.shown = w.read(); give(a, w)
n0 = w.moved
for s in range(60):
    a._route = None
    fen0 = w.board.to_fen()
    choice, _ = a.tick(); read_mate_passed(a, choice); give(a, w)
    if w.moved > n0:
        print(why.explain(a, w, choice, a.__dict__.get("_route"), fen0, "Black", 44, "test")["text"])
        break
