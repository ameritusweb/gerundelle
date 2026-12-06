"""Check (2026-11-23, lived_weight_read): the saved mind before 9...b5 (play_traces/20261123_164621/g1_m018.pkl) plays b5, White answers
10. Qxa5 as in the game; what the register lives, with the switch off and on: the knight's region and the plan on a5, each weighed."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chess
import rung4p, plans as plans_mod
from chessduel import NAME
from plansworld import give, read_mate_passed
for on in (False, True):
    a, w, _, _ = rung4p.load_run("play_traces/20261123_164621/g1_m018.pkl")
    for k in ("ENABLE_DECLINE", "ENABLE_DEFENDED", "PROMOTE_TWO", "ENABLE_PROMOTE"): setattr(plans_mod, k, True)
    w.lived_weight_read = on
    w.shown.update(w.read()); w.actor = NAME[False]; w.act(None); give(a, w)
    t0 = a.mind.t
    n0 = w.moved
    while w.moved == n0:
        w.actor = NAME[False]; ch, _ = a.tick(); read_mate_passed(a, ch); give(a, w)
    mv = chess.Move.from_uci("a4a5")
    w.actor = NAME[True]; w.pend["White"] = {}
    w.act((w.label(mv), w.ids_at(mv.from_square), "present")); w.pend["White"] = {}
    w.actor = NAME[False]; w.act(None); give(a, w)
    weigh = a.region_weigher()
    rows = a.mind.territory.rows
    print(f"lived_weight_read {on}: played {ch[0]}")
    for r in ("black_knight_b8_bearing", "plan_piece_a5"):
        print("   ", r, rows[r]["holder"], rows[r]["history"][-2:], "weight", weigh(r))
    lost = sum(weigh(r) for r, row in rows.items() for t_, ev in row.get("history", ()) if t_ > t0 and ev == "lost")
    back = sum(weigh(r) for r, row in rows.items() for t_, ev in row.get("history", ()) if t_ > t0 and ev == "re-tested")
    print(f"    lived since the decision: lost {lost}, brought back {back}, net {back - lost}")
