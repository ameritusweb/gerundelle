"""Trace (2026-11-23): at a saved decision of the app's mind (argv[1]: the pkl), the first tournament's bids for moves and commitments
through the given moves (argv[2:]: uci), part by part, and the felt values (defense_now: raw, and as the tournament reads them)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rung4p, play_turn, molecules, sov_agent
from chessduel import NAME
from plansworld import give
play_turn.switches()
a, w, _, _ = rung4p.load_run(sys.argv[1])
ucis = sys.argv[2:]
w.actor = NAME[w.board.turn]
if any((w.pend or {}).values()):
    w.act(None); give(a, w)
M = molecules.Mind
orig = M.support
got = {}
od = sov_agent.SovAgent.defense_now
def dspy(self, invs):
    od(self, invs)
    d_ = self.mind.anti_defense or {}
    got["raw"] = {k: v for k, v in d_.items() if any(u in k for u in ucis)}
    if d_:
        vals = list(d_.values()); mu = sum(vals) / len(vals); sd = (sum((v - mu) ** 2 for v in vals) / len(vals)) ** 0.5
        got["z"] = {k: round((v - mu) / sd, 3) for k, v in d_.items() if any(u in k for u in ucis) and "commit" not in k}
        got["dist"] = (round(mu, 2), round(sd, 2), len(vals), sorted(vals)[:3], sorted(vals)[-3:])
    got["parts"] = {k: v for k, v in (self.__dict__.get("_defense_parts") or {}).items() if any(u in k for u in ucis) and "commit" not in k}
sov_agent.SovAgent.defense_now = dspy
def spy(self, res, comps):
    out = orig(self, res, comps)
    if "bids" in got:
        return out
    got["bids"] = {}
    for m in comps:
        if any(u in m.id for u in ucis) and "invitation" in m.tags:
            b = res.get(m.id)
            got["bids"][m.id] = dict(act=round(m.act, 2), tension=round(self.tension(m, b), 2), fwd=round(self.p.w_pred * self.forward(m.id), 2),
                                    support=round(out.get(m.id, 0.0), 2))
    return out
M.support = spy
a.tick()
lv = a.last_rec["levels"][0]
print("z of felt:", {k[:22]: v for k, v in got.get("z", {}).items()}, "| mean, sd, n, lowest, highest:", got.get("dist"))
und = a.mind.understanding; told = a.mind.p.credulity
tg = a.mind.__dict__.get("anti_targets") or set(); kinds = a.mind.__dict__.get("anti_threats") or ()
for k in got.get("bids", {}):
    if "commit" in k: continue
    rel = und.rel.get(k.split("|")[0], {})
    hits = [(o, e) for (kk, o), e in rel.items() if kk in kinds and o in tg and e[0] + e[2] + told * e[1] > 0]
    print("   threatens", k[:20], [(str(o)[:45], e) for o, e in hits][:5])
print("antis:", [(i[:24], round(m.act, 2)) for i, m in a.mind.pool.items() if "anti" in m.tags])
print("znorm", a.mind.p.felt_znorm, "| raw felt:", {k[:22]: v for k, v in sorted(got.get("raw", {}).items()) if "commit" not in k})
for k, v in got.get("parts", {}).items():
    print("   parts", k[:20], {kk: (vv if not isinstance(vv, dict) else {str(x)[:40]: y for x, y in list(vv.items())[:6]}) for kk, vv in v.items()})
rows = sorted(got.get("bids", {}).items(), key=lambda kv: -lv["bids"].get(kv[0], 0))
for k, v in rows[:12]:
    print(f"   bid {lv['bids'].get(k, 0):6.2f} score {lv['scores'].get(k)}  {k[:75]}  {v}")
