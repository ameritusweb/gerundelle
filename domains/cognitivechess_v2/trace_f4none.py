"""Trace (2026-11-23): after 22.Nc3 (chess111l), why 22...Qg6 is felt as losing "no plan of theirs to win the piece on f4" (12), and
where "the tool -6" on quiet moves comes from."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rung4p, evidence_vs_random as evr, plans as plans_mod
from chessduel import configure
from league import PROFILES
from plansworld import give
import sov_agent
FEN = "r3k2r/1b3ppp/2p1p3/1pPpP3/pP1P1b1P/P1Nq1BP1/R4P2/4QRK1 b kq - 2 22"
w, a = rung4p.build(0, FEN, dreams=True, half_moves=300, me=False)
configure(a, PROFILES["accepting_patient"], None)
for k, v in evr.ABLATIONS["lived_v3l"].items():
    if k.startswith("loop."): continue
    if k.startswith("plans."): setattr(plans_mod, k[8:], v)
    elif k.startswith("world."): setattr(w, k[6:], v)
    else: setattr(a.mind.p, k, v)
w.traded_now_lost = True
w.shown = w.read(); give(a, w)
r = "plan_piece_f4"
print("shown now:", w.shown.get(r))
row = a.mind.territory.rows.get(r, {})
print("register row:", {k: row.get(k) for k in ("holder", "held_states", "history")})
print("params: held_state_no_loss", a.mind.p.held_state_no_loss, "contested_losses", a.mind.p.contested_losses,
      "held_contested_no_loss", a.mind.p.held_contested_no_loss, "credulity", a.mind.p.credulity)
a.tick()
print("assumption_breaks:", {k[:40]: v for k, v in list((a.__dict__.get("assumption_breaks") or {}).items())[:8]}, "...",
      len(a.__dict__.get("assumption_breaks") or {}))
