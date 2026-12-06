"""Do imagined options add anything? (2026-11-20: with improvement_options on, the smoke games were identical to those without.) Same
two games; SovAgent.improvement_gains wrapped: each slice, the gains with the imagined options and without them, compared. Counted:
slices where an imagined option gave a move a gain it lacked, or a larger one; the lines that were options, by source (recalled two-move,
or one move); and whether the move with the largest gain was the one played.
Run: set PYTHONHASHSEED=0; python -u -X utf8 trace_options.py"""
import collections
import sys

sys.path.insert(0, ".")
import dream  # noqa: E402
from chessduel import WHITE, new_mind  # noqa: E402
from gameworld import RandomSide  # noqa: E402
from league import PROFILES  # noqa: E402
from plansworld import give, read_mate_passed  # noqa: E402
from rung4 import TURN_STEPS  # noqa: E402
from sov_agent import SovAgent  # noqa: E402

real = SovAgent.improvement_gains
tally = collections.Counter()


def gains(self, invs):
    with_ = real(self, invs)
    saved = self.__dict__.get("imagined_options")
    self.__dict__["imagined_options"] = {}
    without = real(self, invs)
    self.__dict__["imagined_options"] = saved
    tally["slices weighed"] += 1
    if with_ != without:
        tally["slices where imagined options changed a gain"] += 1
        tally["moves given a gain they lacked"] += sum(1 for c in with_ if c not in without)
        tally["moves given a larger gain"] += sum(1 for c in with_ if c in without and with_[c] > without[c])
    if saved:
        tally["slices with imagined options"] += 1
        tally["imagined options (first moves)"] += len(saved)
        tally["imagined options that beat the best"] += sum(1 for c in saved if with_.get(c, 0) > without.get(c, 0))
    return with_


SovAgent.improvement_gains = gains
a, w = new_mind(WHITE, PROFILES["accepting_patient"], seed=0, half_moves=40)
for k in ("improvement_territory", "improvement_options", "held_losses_by_state"):
    setattr(a.mind.p, k, True)
if len(sys.argv) > 1:   # (2026-11-20: Params.anneal_rate, the old best way's funding discounted)
    a.mind.p.anneal_rate = float(sys.argv[1])
black = RandomSide(w, 0)


def step():
    c, _ = a.tick()
    read_mate_passed(a, c)
    give(a, w)


while len(w.games) < 2:
    if w.board.turn == 1 and not w.over():
        w.actor = "White"
        m0 = w.moved
        for _ in range(TURN_STEPS):
            step()
            if w.moved > m0:
                break
    elif not w.over():
        black.tick()
        w.actor = "White"
        step()
    else:
        w.actor = "White"
        w.pend["Black"] = {}
        step()
st = a._improve
print(dict(tally))
print("games:", w.games, "| anneal events:", len(st.get("anneal_log", [])))
print("best chains kept:", {k: (v[0], len(v[1])) for k, v in list(st.get("best_chain", {}).items())[:8]})
print("bests (measure|kind: value), smallest first:", sorted(((v, f"{m}|{k}") for (m, k), v in st["best"].items()))[:10])
