"""Test (2026-11-23, Params.territory_outcome): does the mind learn from 16...Bd5?? (claude_1, lost to 17. Qxd5) through its bindings?
A: the saved mind before 16... (g1_m032), one tournament at that position (its targets updated first, as a prior slice leaves them).
B: the same mind plays its move with territory_outcome on, White answers Qxd5, its next tick learns the outcome; then it is put back at the
position before 16... (rewind.restore's split: the position-bound state from before, everything learned kept), one tournament.
Bd5's bid and rank in A against B; the outcomes learned."""
import copy, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chess
import rewind, rung4p, play_turn
from chessduel import NAME
from plansworld import give, read_mate_passed
from sov_agent import inv_id
play_turn.switches()
P = "play_traces/claude_1/g1_m032.pkl"

def one_tournament(a, w, label):
    a.anti_update({inv_id(i): i for i in w.invitations()})
    a.tick() if False else None
    rec = a.mind.tick(*([],), seen=())  if False else None
    return None

def bids_at(a, w):
    a.anti_update({inv_id(i): i for i in w.invitations()})
    n0 = w.moved
    a.tick()
    bids = a.last_rec["levels"][0]["bids"]
    moves = {k: v for k, v in bids.items() if "_push:" in k and not k.startswith(("commit", "ask"))}
    top = sorted(moves, key=lambda k: -moves[k])
    k5 = next(k for k in moves if "e6d5" in k)
    lv = a.last_rec["levels"][0]
    print("   Bd5 level 0: res", lv["res"].get(k5), "score", lv["scores"].get(k5), "act", a.mind.pool[k5].act if k5 in a.mind.pool else None)
    return round(moves[k5], 2), top.index(k5) + 1, len(top), [(k.split(" ")[1][:4], round(moves[k], 2)) for k in top[:3]]

a, w, _, _ = rung4p.load_run(P)
a.mind.p.territory_outcome = True
print("A, before the loss: Bd5 bid, rank, of, top:", bids_at(a, w), flush=True)

a, w, _, _ = rung4p.load_run(P)
a0, w0, _, _ = rung4p.load_run(P)
a.mind.p.territory_outcome = True
n0 = w.moved
for s in range(400):
    ch, _ = a.tick(); read_mate_passed(a, ch); give(a, w)
    if w.moved > n0: break
print("it played:", ch[0], flush=True)
m = chess.Move.from_uci("d1d5")
if m in chess.Board(w.board.to_fen()).legal_moves:
    w.actor = NAME[True]; w.pend["White"] = {}; w.act((w.label(m), w.ids_at(m.from_square), "present")); w.pend["White"] = {}
    w.actor = NAME[False]; w.act(None); give(a, w)
    pend = list(a.__dict__.get("_outcome_pending") or [])
    for p in pend:
        print("   pairs in the deciding record:", len(p["rec"]["pairs"]), [(L, sorted(x[:30] for x in pair)) for L, pair in p["rec"]["pairs"]][:6]); print("   winners per level:", [[x[:30] for x in lv["winners"]] for lv in p["rec"]["levels"]])
    a.territory_outcomes()
print("outcomes learned:", a.__dict__.get("outcome_log"), flush=True)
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
print("B, after living the loss: Bd5 bid, rank, of, top:", bids_at(a, w), flush=True)
