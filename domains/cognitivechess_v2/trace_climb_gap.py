"""What keeps strong Leela's move behind after the climb's best advice (the user, 2026-11-22, "FIX IT"): game 0 of the Leela games at a
given half-move, the mind seated as the mover, replayed as leela_positions.py does; the advice the climb kept there applied (default
c1g5 at 20: quiet_growth gain_split, plan_square pushed down). One decision on a dill copy; at the slice it moves, for strong's move and
the top rivals at level 0: the bid, the felt defense (anti_defense) and its share of the bid (x aversion x heat x w_support x T), the
plan pull, and the regions behind the defense, each a loss or a regain at its weight. python -u -X utf8 trace_climb_gap.py [ply] [cfg json]"""
import json
import sys

sys.setrecursionlimit(100000)
import dill  # noqa: E402

import leela_climb as lc  # noqa: E402
import leela_positions as lp  # noqa: E402
from plansworld import family_of, give, read_capture_passed, read_mate_passed  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8")
PLY = int(sys.argv[1]) if len(sys.argv) > 1 else 20
CFG = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {"quiet_growth": "gain_split", "plan_square": "off"}
rows = sorted((json.loads(l) for l in open(f"{lc.LF}/data/b50.jsonl", encoding="utf-8") if json.loads(l)["game"] == 0),
              key=lambda r: r["ply"])
minds = {True: lp.seat_mind(True, 0), False: lp.seat_mind(False, 0)}
for r in rows:
    white = r["fen"].split()[1] == "w"
    if r["ply"] == PLY:
        break
    for x, y in minds.values():
        y.play(next(m for m in y.board.legal_moves if m.uci() == r["move"]))
        y.shown = y.read()
        give(x, y)
a0, w0 = minds[white]
strong = max(sorted(r["strong"]), key=lambda u: r["strong"][u])
cfg = {**lc.DEFAULT, **lc.DEFAULT_FAMILIES, **CFG}
a, w = dill.loads(dill.dumps((a0, w0), recurse=True))
w.advice_territory = lc.advice_of({n: f for n, f in cfg.items() if n in lc.structures.NAMES})
w.territory_off = {f for f in lc.FAMILIES if cfg.get(f) == "off"} or None
w.shown = w.read()
give(a, w)
w.actor = w.me_name
labels = {lab.split(" ", 1)[0]: m.uci() for lab, m in w.offers().items() if " " in lab}
invs = {str(i[0]).split(" ", 1)[1]: i for i in w.invitations() if " " in str(i[0])}
n = w.moved
p = a.mind.p
pre = {u: w.effects_after(i) for u, i in invs.items()}   # (each move's predicted effects, on the board before the decision: read after
pre_wait = w.effects_after(None)                          #  it, the board had moved and every list came out empty)
for s in range(lc.DECIDE_CAP):
    choice, rec = a.tick()
    read_mate_passed(a, choice)
    read_capture_passed(a, choice)
    give(a, w)
    if w.moved > n or s == lc.DECIDE_CAP - 1:
        break
print(f"ply {PLY}: strong {strong}; the mind chose {choice and choice[0]} at slice {s}; route {a.__dict__.get('_route')}; "
      f"running {str(a.__dict__.get('running'))[:60]}; goal {a.goal}")
lv0 = (rec.get("levels") or [{}])[0]
bids = lv0.get("bids", {})
by = {}
for k, v in bids.items():
    u = lc.move_of(k, labels)
    if u is not None and v > by.get(u, (None, -1e9))[1]:
        by[u] = (k, v)
defense = a.mind.__dict__.get("anti_defense") or {}
pull = a.mind.__dict__.get("plan_pull") or {}
scale = p.aversion * p.w_support * p.T
print(f"(defense enters a bid as d x aversion {p.aversion} x heat x w_support {p.w_support} x T {p.T}; heat = the anti-wants' top activation)")
print(f"waiting's predicted effects (the defense's baseline): {sorted(pre_wait)[:12]}")
order = sorted(by.items(), key=lambda kv: -kv[1][1])
show = [u for u, _ in order[:4]] + ([strong] if strong not in [u for u, _ in order[:4]] else [])
rows_ = a.mind.territory.rows
weigh = a.region_weigher()
for u in show:
    k, v = by.get(u, ("(not bid)", None))
    inv = invs.get(u)
    c = f"{inv[0]}_push:{inv[1]}_{inv[2]}" if inv else None
    d = defense.get(c)
    print(f"\n{'STRONG ' if u == strong else ''}{u}: level-0 bid {v} by {k[:50]}; defense {d}; plan pull {pull.get(c)}")
    if inv:
        eff = pre.get(u, set())
        regs = {}
        for e in eff:
            regs.setdefault(a.owner_of(e), []).append(e)
        loss = sorted((r_, weigh(r_)) for r_ in regs if rows_.get(r_, {}).get("holder") == "mine")
        regain = sorted((r_, weigh(r_)) for r_, es in regs.items() if rows_.get(r_, {}).get("holder") in ("lost", "contested")
                        and any(e in (rows_[r_].get("held_states") or ()) for e in es))
        fams = {}
        for r_, wt in loss:
            fams[family_of(r_) or r_.split("_")[0]] = fams.get(family_of(r_) or r_.split("_")[0], 0) - wt
        for r_, wt in regain:
            fams[family_of(r_) or r_.split("_")[0]] = fams.get(family_of(r_) or r_.split("_")[0], 0) + wt
        print(f"   felt by family (losses -, regains +): {fams}")
        print(f"   losses: {[(r_, round(wt, 2)) for r_, wt in loss][:10]}")
        print(f"   regains: {[(r_, round(wt, 2)) for r_, wt in regain][:10]}")
