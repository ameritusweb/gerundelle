"""Trace (2026-11-23): a v3l mind seated after 1.e4 Nf6 2.e5 Ne4 3.d4, its choice with traded_now_lost off and on."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chess
import rung4p, evidence_vs_random as evr, plans as plans_mod
from chessduel import configure
from league import PROFILES
from experience_vs_fresh import choose
FEN = "rnbqkb1r/pppppppp/8/4P3/3Pn3/8/PPP2PPP/RNBQKBNR b KQkq - 0 3"
for on in (False, True):
    for seed in (0, 1, 2):
        w, a = rung4p.build(seed, FEN, dreams=True, half_moves=300, me=False)
        configure(a, PROFILES["accepting_patient"], None)
        for k, v in evr.ABLATIONS["lived_v3l"].items():
            if k.startswith("loop."): continue
            if k.startswith("plans."): setattr(plans_mod, k[6+2:], v)
            elif k.startswith("world."): setattr(w, k[6:], v)
            else: setattr(a.mind.p, k, v)
        w.traded_now_lost = on
        w.shown = w.read()
        print("traded_now_lost", on, "seed", seed, "->", choose(a, w)[:2], flush=True)
