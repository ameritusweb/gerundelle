"""Trace (2026-11-23): the b5 commitment's bid ("commit to b5: their pin made stoppable"), part by part — act x (1 + binding score),
tension, w_pred x forward, support — for the mind before 9...b5 (A) and the mind after its commitment came at a loss (B, rewind's split)."""
import copy, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rewind, rung4p, play_turn, molecules
from sov_agent import inv_id
import test_commit_territory as T   # (runs the commitment to its answer at import: B's mind)
play_turn.switches()

def parts(a, w, label):
    a.anti_update({inv_id(i): i for i in w.invitations()})
    M = molecules.Mind
    orig = M.support
    got = {}
    def spy(self, res, comps):
        out = orig(self, res, comps)
        if got:
            return out
        for m in comps:
            if "b7b5" in m.id and "plan_pin+1_stoppable" in m.id:
                b = res.get(m.id)
                got[m.id] = dict(act=round(m.act, 3), res=str(b)[:60], tension=round(self.tension(m, b), 3),
                                 forward=round(self.p.w_pred * self.forward(m.id), 3), support=round(out.get(m.id, 0.0), 3),
                                 tags=sorted(t for t in m.tags if not t.startswith("causes:"))[:6], sites=m.sites[:4])
        return out
    M.support = spy
    a.tick()
    M.support = orig
    lv = a.last_rec["levels"][0]
    for k, v in got.items():
        print(label, k[:70], v, "| score", lv["scores"].get(k), "| bid", round(lv["bids"].get(k, 0), 3), flush=True)
    top = sorted(lv["bids"], key=lambda k: -lv["bids"][k])[:4]
    print(label, "top:", [(k[:50], round(lv["bids"][k], 2)) for k in top], flush=True)

a, w, _, _ = rung4p.load_run(T.P)
a.mind.p.commit_by_territory = True
a.mind.p.threat_funding = True
a.mind.p.felt_znorm = True
parts(a, w, "A")
parts(T.a, T.w, "B")
