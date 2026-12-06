"""Trace (2026-11-23): the felt defense of 3...Nf6 (e4f6, into exf6) against the other pushes, seated after 1.e4 Nf6 2.e5 Ne4 3.d4,
v3l switches, traded_now_lost off and on: SovAgent.defense_now's anti_defense at the first decision."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rung4p, evidence_vs_random as evr, plans as plans_mod
from chessduel import configure
from league import PROFILES
import sov_agent
FEN = "rnbqkb1r/pppppppp/8/4P3/3Pn3/8/PPP2PPP/RNBQKBNR b KQkq - 0 3"
seen = []
orig = sov_agent.SovAgent.defense_now
def spy(self, invs):
    orig(self, invs)
    d = self.mind.anti_defense
    if d and not seen:
        seen.append({str(invs[c][0]) if isinstance(invs[c], tuple) else str(c): v for c, v in d.items()})
sov_agent.SovAgent.defense_now = spy
for on in (False, True):
    seen.clear()
    w, a = rung4p.build(0, FEN, dreams=True, half_moves=300, me=False)
    configure(a, PROFILES["accepting_patient"], None)
    for k, v in evr.ABLATIONS["lived_v3l"].items():
        if k.startswith("loop."): continue
        if k.startswith("plans."): setattr(plans_mod, k[8:], v)
        elif k.startswith("world."): setattr(w, k[6:], v)
        else: setattr(a.mind.p, k, v)
    w.traded_now_lost = on
    w.shown = w.read()
    from plansworld import give
    give(a, w)
    a.tick()
    d = seen[0] if seen else {}
    top = sorted(d.items(), key=lambda kv: -kv[1])
    nf6 = [kv for kv in d.items() if "e4f6" in kv[0]]
    print(f"traded_now_lost {on}: Nf6 {nf6}; best {top[:3]}; rank of Nf6 {[k for k, _ in top].index(nf6[0][0]) + 1 if nf6 else None}/{len(top)}", flush=True)
