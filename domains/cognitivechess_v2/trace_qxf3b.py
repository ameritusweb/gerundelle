"""Trace (2026-11-23): seated after 22.Nc3 (chess111l), v3l, position registered — the move chosen with traded_now_lost off and on."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rung4p, evidence_vs_random as evr, plans as plans_mod
from chessduel import configure
from league import PROFILES
from plansworld import give
from experience_vs_fresh import choose
FEN = "r3k2r/1b3ppp/2p1p3/1pPpP3/pP1P1b1P/P1Nq1BP1/R4P2/4QRK1 b kq - 2 22"
for on in (False, True):
    for seed in (0, 1):
        w, a = rung4p.build(seed, FEN, dreams=True, half_moves=300, me=False)
        configure(a, PROFILES["accepting_patient"], None)
        for k, v in evr.ABLATIONS["lived_v3l"].items():
            if k.startswith("loop."): continue
            if k.startswith("plans."): setattr(plans_mod, k[8:], v)
            elif k.startswith("world."): setattr(w, k[6:], v)
            else: setattr(a.mind.p, k, v)
        w.traded_now_lost = on
        w.shown = w.read()
        give(a, w)
        print("traded_now_lost", on, "seed", seed, "->", choose(a, w)[:2], flush=True)
