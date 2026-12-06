"""Which path files a gain as a lived loss? (2026-11-19: loss_rels in the trace minds hold gains, e.g. plan_square+4_none, ending Black's
plan, and forced_mate+0_new; the chosen move carries 'feared' effects 5x as often as its rivals.) Replays one game of a --trace run from
the checkpoint before it (the run is deterministic: the replay plays the same game) with SovAgent.stand_prediction wrapped: every
instance stood as a loss is logged with its effect, relative kind, the region, the register's holder and held states then, and the
world's shown state of the region then. Read-only on the trace.
Run (PYTHONHASHSEED=0): python -X utf8 trace_loss_rels.py evidence/trace/mind_s0_g2.pkl"""
import collections
import sys

import rung4p
from gameworld import RandomSide  # noqa: F401
from plansworld import give, read_mate_passed
from rung4 import TURN_STEPS
from sov_agent import SovAgent

a, w, black, state = rung4p.load_run(sys.argv[1])
real = SovAgent.stand_prediction
logged = []


def stand(self, effect, n0, n, rel, pid, by_):
    ins = real(self, effect, n0, n, rel, pid, by_)
    if ins.get("loss"):
        r = self.owner_of(effect)
        row = self.mind.territory.rows.get(r, {})
        logged.append(dict(rel=rel, effect=effect, region=r, holder=row.get("holder"), held=sorted(row.get("held_states") or ())[:4],
                           shown=self.world.shown.get(r), board_now=self.world.read().get(r), t=self.mind.t))
    return ins


SovAgent.stand_prediction = stand
games0 = len(w.games)
while len(w.games) == games0:
    if w.board.turn == 1 and not w.over():
        w.actor = "White"
        m0 = w.moved
        for _ in range(TURN_STEPS):
            c, _ = a.tick(); read_mate_passed(a, c); give(a, w)
            if w.moved > m0:
                break
    elif not w.over():
        black.tick(); w.actor = "White"
        c, _ = a.tick(); read_mate_passed(a, c); give(a, w)
    else:
        w.actor = "White"; w.pend["Black"] = {}
        c, _ = a.tick(); read_mate_passed(a, c); give(a, w)
print(f"replayed game {games0 + 1}: {w.games[-1]}; losses stood: {len(logged)}")
gains = [x for x in logged if x["rel"].endswith(("_none", "_new")) or x["rel"].startswith("forced_mate")]
print(f"of them ending a plan or reaching a forced mate: {len(gains)}")
print("by (holder, shown, board now) for those:", collections.Counter((x["holder"], x["shown"], x["board_now"]) for x in gains).most_common(6))
for x in gains[:6]:
    print("  ", x)
