"""Test (2026-11-23): the saved mind before 9...b5 (feared kinds bearing+2_hanging, bearing+x_hanging; b5 predicts bearing+1_hanging);
with every distance of a feared bearing kind feared alike, does the lesson reach the decision?"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rung4p, plans as plans_mod, why
import sov_agent
_src = None
from chessduel import NAME
from plansworld import give, read_mate_passed
for match in (True,):
    a, w, _, _ = rung4p.load_run("play_traces/20261123_164621/g1_m018.pkl")
    for k in ("ENABLE_DECLINE", "ENABLE_DEFENDED", "PROMOTE_TWO", "ENABLE_PROMOTE"): setattr(plans_mod, k, True)
    a.mind.p.anti_returns = match
    a.__dict__["anti"] = None   # (the test: no anti-want held at the decision, so a threatened one set aside returns, as the code allows)
    w.shown.update(w.read()); w.actor = NAME[False]; w.act(None); give(a, w)
    n0 = w.moved
    for s in range(60):
        fen0 = w.board.to_fen()
        ch, _ = a.tick(); read_mate_passed(a, ch); give(a, w)
        if w.moved > n0:
            break
    print(f"anti_returns {match}: played {ch[0]}; anti {a.__dict__.get('anti')}; anti log {a.__dict__.get('anti_log', [])[-3:]}")
