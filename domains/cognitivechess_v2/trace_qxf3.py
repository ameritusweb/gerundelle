"""Trace (2026-11-23, chess111l.png): 22...Qg6 when 22...Qxf3 took a bishop for nothing (Stockfish loss 3.83). Seated after 22.Nc3,
v3l switches + traded_now_lost, position registered: how it reads White's bishop on f3, what Qxf3 and Qg6 are predicted to do, felt."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chess
import rung4p, evidence_vs_random as evr, plans as plans_mod
from chessduel import configure
from league import PROFILES
from rustboard import WarpBoard
import sov_agent
from plansworld import give
SAN = ("e4 Nf6 e5 Ne4 d4 e6 Nf3 Bb4+ Bd2 Be7 Be2 Bg5 Bb4 Bf4 O-O c6 c4 Na6 Qa4 Nxb4 Qxb4 d6 a3 b5 b3 a6 Ra2 d5 c5 Ng5 Nxg5 Qxg5 g3 Qg6 "
       "h4 Bb7 Bf3 a5 Qe1 a4 b4 Qd3 Nc3").split()
b = chess.Board()
for s in SAN: b.push_san(s)
FEN = b.fen(); print(b, FEN)
got = {}
orig = sov_agent.SovAgent.defense_now
def spy(self, invs):
    orig(self, invs)
    if got: return
    d = self.mind.anti_defense or {}
    for c, inv in invs.items():
        k = str(inv[0])
        if any(u in k for u in ("d3f3", "d3g6")):
            got[k] = (d.get(c), sorted(self.world.effects_after(inv)))
    felt = self.world.felt_gains(invs) if self.mind.p.felt_capture_gains else {}
    got["felt"] = {str(invs[c][0]): v for c, v in (felt or {}).items()}
sov_agent.SovAgent.defense_now = spy
w, a = rung4p.build(0, FEN, dreams=True, half_moves=300, me=False)
configure(a, PROFILES["accepting_patient"], None)
for k, v in evr.ABLATIONS["lived_v3l"].items():
    if k.startswith("loop."): continue
    if k.startswith("plans."): setattr(plans_mod, k[8:], v)
    elif k.startswith("world."): setattr(w, k[6:], v)
    else: setattr(a.mind.p, k, v)
w.traded_now_lost = True
w.shown = w.read()
print("bishop f3 bearing (White's):", w.effective_bearing(WarpBoard.from_fen(FEN), chess.F3, True))
print("shown f3:", {k: v for k, v in w.shown.items() if "f3" in k and "bearing" in k})
give(a, w)
a.tick()
for k, v in got.items():
    print(k, v if k == "felt" else v[0]); 
    if k != "felt":
        for e in v[1]: print("     ", e)
from experience_vs_fresh import choose
