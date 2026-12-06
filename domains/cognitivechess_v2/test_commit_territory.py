"""Test (2026-11-23, Params.commit_by_territory): 9...b5?? (game 3, play_traces/20261123_164621/g1_m018) committed to "their pin made
stoppable", which came, and lost the knight to 10. Qxa5. With the switch on: how the commitment is answered; then the mind, put back at the
position before 9... (rewind's split), decides again — does it commit to b5 again?"""
import copy, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chess
import rewind, rung4p, play_turn
from chessduel import NAME
from plansworld import give, read_mate_passed
play_turn.switches()
P = "play_traces/20261123_164621/g1_m018.pkl"
WHITE_AFTER = ["a4a5", "g1h3", "c3c4", "a5d5"]   # the game: 10. Qxa5 Bf5 11. Nh3 Bh6 12. c4 bxc4 13. Qxd5 — White's moves, as legal

def mind_turn(a, w):
    n0 = w.moved
    for s in range(400):
        ch, _ = a.tick(); read_mate_passed(a, ch); give(a, w)
        if w.moved > n0:
            return ch[0]
    return None

def white(a, w, u):
    m = chess.Move.from_uci(u)
    if m not in chess.Board(w.board.to_fen()).legal_moves:
        return False
    w.actor = NAME[True]; w.pend["White"] = {}; w.act((w.label(m), w.ids_at(m.from_square), "present")); w.pend["White"] = {}
    w.actor = NAME[False]; w.act(None); give(a, w)
    return True

a, w, _, _ = rung4p.load_run(P)
a0, w0, _, _ = rung4p.load_run(P)
a.mind.p.commit_by_territory = True
a.mind.p.threat_funding = True
a.mind.p.felt_znorm = True
print("9...", mind_turn(a, w), flush=True)
for u in WHITE_AFTER:
    if not white(a, w, u):
        print("White's", u, "not legal now; stop"); break
    if not a.__dict__.get("committed"):
        break
    print("  ...", mind_turn(a, w), flush=True)
print("commit log:", [x for x in a.__dict__.get("commit_log", []) if "b7b5" in str(x[1])][-2:], flush=True)
memo = {id(a0): a, id(a0.mind): a.mind, id(a0.mind.territory): a.mind.territory}
w.__dict__.clear(); w.__dict__.update(copy.deepcopy(w0.__dict__, memo))
terr = a.mind.territory
for k in [k for k in terr.__dict__ if k != "mind"]: del terr.__dict__[k]
terr.__dict__.update(copy.deepcopy({k: v for k, v in a0.mind.territory.__dict__.items() if k != "mind"}, memo))
for k in rewind.AGENT_KEYS:
    if k in a0.__dict__: a.__dict__[k] = copy.deepcopy(a0.__dict__[k], memo)
    else: a.__dict__.pop(k, None)
for k in rewind.MIND_KEYS:
    if k in a0.mind.__dict__: a.mind.__dict__[k] = copy.deepcopy(a0.mind.__dict__[k], memo)
    else: a.mind.__dict__.pop(k, None)
a.world = w
if __name__ == "__main__":
    print("back before 9..., it plays:", mind_turn(a, w), "| route", a.__dict__.get("_route"), flush=True)
