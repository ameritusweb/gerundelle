"""Test (2026-11-23, the user: "did you test that it learns from its mistakes?"): a saved decision of the app's mind (argv[1]) where it
still errs; it plays its move, White answers with argv[2:] (the refutation), the mind lives the outcome; then it is put back at the
position before its move (rewind's split: the position-bound state from before, everything learned kept) and decides again. Its move,
and its bids for the first move in A (before) and B (after living it). All the app's switches."""
import copy, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chess
import rewind, rung4p, play_turn
from chessduel import NAME
from plansworld import give, read_mate_passed
from sov_agent import inv_id
play_turn.switches()
P, WHITE = sys.argv[1], sys.argv[2:]
SW = dict(felt_znorm=True, threat_funding=True, commit_by_territory=True, territory_outcome=True, anti_own_targets=True, improvement_territory=True, improvement_options=True, held_losses_by_state=True)

def load():
    a, w, _, _ = rung4p.load_run(P)
    for k, v in SW.items(): setattr(a.mind.p, k, v)
    for k, v in play_turn.APP_WORLD.items(): setattr(w, k, v)
    w.shown.update(w.read())
    return a, w

def mind_turn(a, w):
    n0 = w.moved
    for s in range(400):
        ch, _ = a.tick(); read_mate_passed(a, ch); give(a, w)
        if w.moved > n0:
            return ch[0].split(" ", 1)[1]
    return None

def white(a, w, u):
    m = chess.Move.from_uci(u)
    if m not in chess.Board(w.board.to_fen()).legal_moves:
        return False
    w.actor = NAME[True]; w.pend["White"] = {}; w.act((w.label(m), w.ids_at(m.from_square), "present")); w.pend["White"] = {}
    w.actor = NAME[False]; w.act(None); give(a, w)
    return True

def first_bids(a, w, mv):
    a.anti_update({inv_id(i): i for i in w.invitations()})
    a.tick()
    bids = a.last_rec["levels"][0]["bids"]
    moves = {k: v for k, v in bids.items() if "_push:" in k}
    top = sorted(moves, key=lambda k: -moves[k])
    mine = [k for k in top if mv in k]
    return (round(moves[mine[0]], 2) if mine else None, (top.index(mine[0]) + 1) if mine else None, len(top),
            [(k.split(" ")[1][:4] if not k.startswith("commit") else "c:" + k.rsplit(" ", 1)[0][-4:], round(moves[k], 2)) for k in top[:3]])

a, w = load()
fen0 = w.board.to_fen()
mv = mind_turn(a, w)
print("A: it plays", mv, flush=True)
aA, wA = load()
print("A: first tournament, its move's best bid, rank, of, top:", first_bids(aA, wA, mv), flush=True)
for u in WHITE:
    if not white(a, w, u):
        print("White's", u, "not legal; stop"); break
    r = mind_turn(a, w)
    print("   White", u, "-> it", r, flush=True)
print("lived since:", [x[2:] for x in (a.__dict__.get("outcome_log") or [])][-4:], "| commits:", [x[2] for x in (a.__dict__.get("commit_log") or [])][-3:], flush=True)
a0, w0 = load()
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
aB, wB = a, w
print("B: first tournament, the same move's best bid, rank, of, top:", first_bids(aB, wB, mv), flush=True)
print("B: back before its move, it plays", mind_turn(aB, wB), flush=True)
