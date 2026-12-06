"""The quick tournament trace (the user, 2026-11-23: "you just have to re-run the tournament"): has the mind improved on its own mistakes?
For a mistake of the app's mind (argv[2]: its move's number, argv[3]: the uci it played), the mind at the time (A: the saved mind before
that move) and a later mind of the same game (argv[1]: B), put back at that position (rewind's split: position-bound state from before,
everything learned kept), each run one tournament (its anti-wants updated first, as a prior slice leaves them): the mistaken move's best
bid (as a move or a commitment through it) and its rank among the moves. Same switches for both (the app's now)."""
import copy, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rewind, rung4p, play_turn
from sov_agent import inv_id
play_turn.switches()
D, LATER, N, UCI = os.path.dirname(sys.argv[1]), sys.argv[1], int(sys.argv[2]), sys.argv[3]
AT = os.path.join(D, f"g1_m{2 * N:03}.pkl")
SW = dict(felt_znorm=True, threat_funding=True, commit_by_territory=True, territory_outcome=True, anti_own_targets=True)

def load(p):
    a, w, _, _ = rung4p.load_run(p)
    for k, v in SW.items(): setattr(a.mind.p, k, v)
    for k, v in play_turn.APP_WORLD.items(): setattr(w, k, v)
    w.capture_follow_traded = w.capture_follow_every = False   # (the mind as it played: the reading patch off)
    return a, w

def bid(a, w):
    w.shown.update(w.read())
    a.anti_update({inv_id(i): i for i in w.invitations()})
    if os.environ.get("PARTS"):
        import molecules, sov_agent
        M = molecules.Mind; orig = M.support; od = sov_agent.SovAgent.defense_now; got = {}
        def dspy(self, invs):
            od(self, invs); d_ = self.mind.anti_defense or {}
            got["felt"] = {k: v for k, v in d_.items() if UCI in k and "commit" not in k}
            got["parts"] = {k: v for k, v in (self.__dict__.get("_defense_parts") or {}).items() if UCI in k and "commit" not in k}
        def spy(self, res, comps):
            out = orig(self, res, comps)
            if "s" not in got:
                got["s"] = {m.id[:30]: round(out.get(m.id, 0.0), 2) for m in comps if UCI in m.id and "invitation" in m.tags and not m.id.startswith("commit")}
                got["antis"] = [(i[:22], round(m.act, 2)) for i, m in self.pool.items() if "anti" in m.tags]
                got["held"] = self.__dict__.get("anti_held")
            return out
        sov_agent.SovAgent.defense_now = dspy; M.support = spy
        a.tick()
        sov_agent.SovAgent.defense_now = od; M.support = orig
        for k, v in got.get("parts", {}).items():
            print("   parts:", {kk: (dict(list(vv.items())[:8]) if isinstance(vv, dict) else vv) for kk, vv in v.items()})
        print("   raw felt", got.get("felt"), "| support", got.get("s"), "| antis", got.get("antis"), "| held", got.get("held"))
    else:
        a.tick()
    bids = a.last_rec["levels"][0]["bids"]
    per = {}
    for k, v in bids.items():
        import re
        m_ = re.search(r"\d{3} ([a-h][1-8][a-h][1-8][qrbn]?)_push:", k)
        if not m_:
            continue
        mv = m_.group(1)
        per[mv] = max(per.get(mv, -1e9), v)
    import chess
    legal = {m.uci() for m in chess.Board(w.board.to_fen()).legal_moves}
    per = {m: v for m, v in per.items() if m in legal}   # (only moves on offer here: a later mind's pool keeps thoughts of other positions)
    top = sorted(per, key=lambda m: -per[m])
    return round(per.get(UCI, float("nan")), 2), (top.index(UCI) + 1) if UCI in per else None, len(top), top[:3]

aA, wA = load(AT)
A = bid(aA, wA)
a, w = load(LATER)
a0, w0 = load(AT)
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
B = bid(a, w)
print(f"{N}... {UCI}: at the time bid {A[0]} rank {A[1]}/{A[2]} top {A[3]} | end of game bid {B[0]} rank {B[1]}/{B[2]} top {B[3]}", flush=True)
