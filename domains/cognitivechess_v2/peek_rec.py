"""Peek (2026-11-23): what the tournament record (agent.last_rec) holds after a decision, for a more detailed Why panel."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rung4p, evidence_vs_random as evr, plans as plans_mod
from chessduel import configure
from league import PROFILES
from plansworld import give
FEN = "r3k2r/1b3ppp/2p1p3/1pPpP3/pP1P1b1P/P1Nq1BP1/R4P2/4QRK1 b kq - 2 22"
w, a = rung4p.build(0, FEN, dreams=True, half_moves=300, me=False)
configure(a, PROFILES["accepting_patient"], None)
for k, v in evr.ABLATIONS["lived_v3l"].items():
    if k.startswith("loop."): continue
    if k.startswith("plans."): setattr(plans_mod, k[8:], v)
    elif k.startswith("world."): setattr(w, k[6:], v)
    else: setattr(a.mind.p, k, v)
w.shown = w.read(); give(a, w)
for i in range(3):
    choice, _ = a.tick(); give(a, w)
    rec = a.__dict__.get("last_rec") or {}
    print("tick", i, "choice", str(choice)[:60], "rec keys", list(rec))
    for j, L in enumerate(rec.get("levels") or []):
        print("  level", j, {k: (type(v).__name__, len(v) if hasattr(v, "__len__") else v) for k, v in L.items()})
    lv = (rec.get("levels") or [{}])[-1]
    for k in list(lv.get("bids", {}))[:6]: print("    bid", k[:90], lv["bids"][k])
    for k in ("support", "act", "acts", "parts"):
        if k in lv: print("   ", k, list(lv[k].items())[:3])
    print("  anti_defense sample", list((a.mind.__dict__.get("anti_defense") or {}).items())[:3])
    if w.moved: break
