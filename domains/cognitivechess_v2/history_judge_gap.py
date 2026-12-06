"""judge_world.py: each slot's gap — what the forces say its move does, against what the child's SOV holds of it (the user, 2026-11-28:
"did you make sure the judges have enough information to make an informed decision?"). From the moves' felt parts (solved.py writes
felt[u]["gap"] = {family: [gaining | losing, hold, weight]}), a reading a family: slot_<k>_<family>_gap = <gaining|losing>_<hold>
(hold: lived, told, untested, refuted, unknown) — e.g. a move whose centre gain the SOV has no relation for reads
slot_<k>_center_gap = gaining_unknown."""
import os

p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "judge_world.py")
s = open(p, encoding="utf-8").read()


def rep(a, b):
    global s
    assert s.count(a) == 1, a[:80]
    s = s.replace(a, b)


rep('''    info = {u: dict(first=0, second=0, ranks=[], better=0, worse=0, bound=False, committed=False, switch={}, switch_on={})
            for u in cands}''', '''    info = {u: dict(first=0, second=0, ranks=[], better=0, worse=0, bound=False, committed=False, switch={}, switch_on={}, gap={})
            for u in cands}''')
rep('''            for sw, kinds in felt_on(felt[u], sf["fen"], u).items():   # (what each switch's part acts on)
                info[u]["switch_on"].setdefault(sw, set()).update(kinds)''', '''            for sw, kinds in felt_on(felt[u], sf["fen"], u).items():   # (what each switch's part acts on)
                info[u]["switch_on"].setdefault(sw, set()).update(kinds)
            for fam, g in (felt[u].get("gap") or {}).items():   # (the SOV's hold on what the forces say the move does: the gap)
                if fam not in info[u]["gap"] or g[2] > info[u]["gap"][fam][2]:
                    info[u]["gap"][fam] = list(g)''')
rep('''                on = x.get("switch_on", {}).get(sw)
                if on:   # (what that part acts on: a tempo plan on a pawn reads apart from one on a piece)
                    out[f"slot_{k}_{sw}_on"] = "acting_on_" + "+".join(sorted(on))''', '''                on = x.get("switch_on", {}).get(sw)
                if on:   # (what that part acts on: a tempo plan on a pawn reads apart from one on a piece)
                    out[f"slot_{k}_{sw}_on"] = "acting_on_" + "+".join(sorted(on))
            for fam, g in (x.get("gap") or {}).items():   # (what the forces say the move does, against what the child's SOV holds of it)
                out[f"slot_{k}_{fam}_gap"] = f"{g[0]}_{g[1]}"''')
open(p, "w", encoding="utf-8").write(s)
print("ok")
