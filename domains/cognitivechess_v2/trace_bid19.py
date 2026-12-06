"""Trace (2026-11-23): 19...Nxf6 over Rf8 (play_traces/20261123_151855/g1_m038.pkl): the tournament record's parts for the two moves —
res, scores, bids at each level — and the mind's support for them, beyond the felt value."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rung4p, plans as plans_mod, evidence_vs_random as evr
from chessduel import NAME
from plansworld import give, read_mate_passed
import molecules
a, w, _, st = rung4p.load_run("play_traces/20261123_151855/g1_m038.pkl")
for k, v in evr.ABLATIONS["lived_v3l"].items():
    if k.startswith("plans."): setattr(plans_mod, k[6:], v)
for k in ("ENABLE_DEFENDED", "ENABLE_DECLINE", "PROMOTE_TWO", "ENABLE_PROMOTE"): setattr(plans_mod, k, True)
w.shown.update(w.read())
w.actor = NAME[w.board.turn]; w.act(None); give(a, w)
sup = {}
orig = molecules.Mind.support
def spy(self, res, comps):
    out = orig(self, res, comps)
    for x in comps:
        if any(u in x.id for u in ("d5f6", "h8f8")) and not x.id.startswith(("commit", "ask")):
            sup.setdefault(x.id[:30], []).append((round(out.get(x.id, 0.0), 2), round(x.act, 3), sorted(x.tags)[:8]))
    return out
molecules.Mind.support = spy
import traceback
orig_p = molecules.Mind.present
def pspy(self, m, act=1.0):
    if "d5f6" in m.id and not m.id.startswith(("commit", "ask", "meta", "sov", "exp")):
        before = self.pool[m.id].act if m.id in self.pool else None
        orig_p(self, m, act)
        print("present", m.id[:30], "act arg", act, "before", before, "after", self.pool.get(m.id).act if m.id in self.pool else None,
              "caller", traceback.extract_stack()[-2].name, traceback.extract_stack()[-2].lineno)
        return
    return orig_p(self, m, act)
molecules.Mind.present = pspy
k_ = [k for k in a.mind.pool if "d5f6" in k and not k.startswith(("commit", "ask", "meta", "sov", "exp"))]
print("in pool at load:", [(k[:30], a.mind.pool[k].act) for k in k_])
n0 = w.moved
for s in range(60):
    sup.clear()
    choice, _ = a.tick(); read_mate_passed(a, choice); give(a, w)
    if w.moved > n0:
        rec = a.last_rec
        for i, lv in enumerate(rec["levels"]):
            for k in lv["bids"]:
                if any(u in k for u in ("d5f6", "h8f8")) and not k.startswith(("commit", "ask")):
                    print(f"level {i}: {k[:30]} res {lv['res'].get(k)} score {lv['scores'].get(k)} bid {lv['bids'][k]:.2f}")
        for k, v in sup.items(): print("support", k, v[-1])
        print("played", choice[0])
        break
