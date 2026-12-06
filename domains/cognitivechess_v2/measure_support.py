"""Measure (2026-11-23): Bd5's support at the position before 16... (claude_1 g1_m032), part by part, as Mind.support builds it:
support_all (constraint convergence: conditions satisfied at once), counted pull, plan pull, the felt defense (x aversion x the anti-wants'
heat x w_support x T), and the anti-wants' pushes."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rung4p, play_turn, molecules
from molecules import concept_of
from sov_agent import inv_id
play_turn.switches()
a, w, _, _ = rung4p.load_run("play_traces/claude_1/g1_m032.pkl")
a.mind.p.felt_znorm = os.environ.get("ZNORM") == "1"
a.anti_update({inv_id(i): i for i in w.invitations()})
M = molecules.Mind
orig_all, orig_sup = M.support_all, M.support
seen = {}
def spy_all(self, res, comps):
    out = orig_all(self, res, comps)
    if "all" not in seen:
        seen["all"] = {x.id: out.get(x.id, 0.0) for x in comps if "e6d5" in x.id and "invitation" in x.tags}
    return out
def spy_sup(self, res, comps):
    out = orig_sup(self, res, comps)
    if "sup" not in seen:
        seen["sup"] = {x.id: out.get(x.id, 0.0) for x in comps if "e6d5" in x.id and "invitation" in x.tags}
        p = self.p
        scale = max([c.act for c in comps if "anti" in c.tags], default=1.0)
        d = (self.__dict__.get("anti_defense") or {})
        k = next(iter(seen["sup"]))
        c = concept_of(k) or k.split("|")[0]
        seen["parts"] = dict(felt=d.get(c), aversion=p.aversion, anti_heat=scale, w_support=p.w_support, T=p.T,
                             felt_term=(d.get(c) or 0) * p.aversion * scale * p.w_support * p.T,
                             defense_still=p.defense_still, counted_pull=p.counted_pull, plan_pull=bool(self.__dict__.get("plan_pull")),
                             antis=[(x.id, round(x.act, 3)) for x in comps if "anti" in x.tags])
    return out
M.support_all, M.support = spy_all, spy_sup
a.tick()
print("support_all (constraint convergence):", seen.get("all"))
print("support total:", seen.get("sup"))
print("parts:", seen.get("parts"))
bids = a.last_rec["levels"][0]["bids"]
moves = {k: v for k, v in bids.items() if "_push:" in k and not k.startswith(("commit", "ask"))}
top = sorted(moves, key=lambda k: -moves[k])
print("top 5 bids:", [(k.split(" ")[1][:4], round(moves[k], 2)) for k in top[:5]], "| Bd5 rank", [i for i, k in enumerate(top) if "e6d5" in k][0] + 1, "of", len(top))
