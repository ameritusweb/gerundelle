"""Trace (2026-11-23): 3...Nf6's predicted effects, each with its region's holder, weight and whether it is read contested."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rung4p, evidence_vs_random as evr, plans as plans_mod
from chessduel import configure
from league import PROFILES
import sov_agent
FEN = "rnbqkb1r/pppppppp/8/4P3/3Pn3/8/PPP2PPP/RNBQKBNR b KQkq - 0 3"
done = []
orig = sov_agent.SovAgent.defense_now
def spy(self, invs):
    orig(self, invs)
    if done: return
    done.append(1)
    terr, weigh = self.mind.territory, self.region_weigher()
    for c, inv in invs.items():
        if "e4f6" in str(inv[0]):
            for e in sorted(self.world.effects_after(inv)):
                r = self.owner_of(e); row = terr.rows.get(r, {})
                print(f"  {e:60} holder {row.get('holder')!s:9} w {weigh(r):5.2f} contested {self.world.is_contested_state(e)} "
                      f"held_states {sorted(row.get('held_states') or ())[:3]}")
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
from plansworld import give
give(a, w)
a.tick()
