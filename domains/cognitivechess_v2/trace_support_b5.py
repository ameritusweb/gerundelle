"""Trace (2026-11-23): why lessons don't reach 9...b5's score. The mind from the end of the game (g1_m092) at the position before b5,
anti_returns on: inside Mind.support at the first level — the anti molecules among the competitors, the targets, b5's relations to them,
and what support gives b5."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ["ANTI_RETURNS"] = "1"
import verify_learned as vl
import molecules
from molecules import concept_of
orig = molecules.Mind.support
seen = []
def spy(self, res, comps):
    out = orig(self, res, comps)
    if seen:
        return out
    seen.append(1)
    antis = [(a.id, round(a.act, 3)) for a in comps if "anti" in a.tags]
    tg = self.__dict__.get("anti_targets") or set()
    print("params: anti_wants", self.p.anti_wants, "defense_still", self.p.defense_still, "aversion", self.p.aversion)
    print("anti molecules among competitors:", antis)
    print("anti_threats:", self.__dict__.get("anti_threats"), "| targets with hanging:", sorted(t for t in tg if "hanging" in str(t))[:12])
    for x in comps:
        if "b7b5" in x.id and "invitation" in x.tags:
            rel = self.understanding.rel.get(concept_of(x.id) or x.id.split("|")[0], {})
            hits = [(k, o, e) for (k, o), e in rel.items() if o in tg]
            print("b5:", x.id[:40], "relations to targets:", hits[:6], "| support:", round(out.get(x.id, 0.0), 3))
    return out
molecules.Mind.support = spy
print(vl.decide_at_b5("g1_m092.pkl"))
