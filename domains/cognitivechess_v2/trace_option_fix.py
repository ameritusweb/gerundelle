"""Why did no option feel like saving the queen (2026-11-21, Stockfish seed 0 game 2, 26. Qe5+: the queen hanging on e7 before the move
and after; every option's felt territory 0)? A fresh replay (exact: PYTHONHASHSEED=0, evidence_vs_random's own loop) with
SovAgent.defense_now wrapped: at game --game, half-move --half (White to move), it writes the queen's region (shown, holder, held
states), each option's predicted effects on it and its defense, then stops the run.
Run (PYTHONHASHSEED=0): python -u -X utf8 trace_queen_rescue.py [--game 2] [--half 50]"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chessduel  # noqa: E402,F401  (the molecules path)
import sov_agent  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--game", type=int, default=2)
ap.add_argument("--half", type=int, default=50)
ap.add_argument("--arm", default="mind")
ap.add_argument("--opponent", default="sf:3:1:1")
ap.add_argument("--seed", default="0")
ap.add_argument("--piece-at", dest="piece_at", default="g3")
ap.add_argument("--outjson", default="traces/queen_rescue2.json")
args, rest = ap.parse_known_args()
real = sov_agent.SovAgent.defense_now


class Done(Exception):
    pass


def wrapped(self, invs):
    real(self, invs)
    w = self.world
    if len(getattr(w, "games", [])) != args.game - 1 or w.moved != args.half or w.board.turn != 1:
        return
    before = dict(self.mind.__dict__.get("anti_defense") or {})
    w.resting_one_state = True   # (the same slice, scored again with the fix: 2026-11-21)
    w.__dict__.pop("_effects_after", None)
    real(self, invs)
    after = dict(self.mind.__dict__.get("anti_defense") or {})
    w.resting_one_state = False
    w.__dict__.pop("_effects_after", None)
    real(self, invs)
    pull = dict(self.mind.__dict__.get("plan_pull") or {})
    told = dict(self.__dict__.get("assumption_breaks") or {})
    pick = lambda d: sorted(((v, invs[c][0]) for c, v in d.items() if c in invs and invs[c][0] not in ("commit", "ask")), reverse=True)[:6]
    with open(args.outjson + ".fix.json", "w", encoding="utf-8") as f:
        json.dump(dict(before=pick(before), after=pick(after), pull={invs[c][0]: v for c, v in pull.items() if c in invs},
                       told={invs[c][0]: v for c, v in told.items() if c in invs}, want=self.goal, stack=list(self.stack),
                       commit=str((self.__dict__.get("committed") or {}).get("inv")),
                       queen_moves={invs[c][0]: (before.get(c), after.get(c)) for c in invs if str(invs[c][0]).split(" ")[-1][:2] == args.piece_at}), f, indent=1)
    terr = self.mind.territory
    qs = [o for o in w.shown if o.startswith("white_queen") and o.endswith("_bearing")]
    out = dict(fen=w.board.to_fen(), queen={})
    for q in qs:
        row = terr.rows.get(q, {})
        out["queen"][q] = dict(shown=w.shown.get(q), holder=row.get("holder"), held_states=sorted(row.get("held_states") or ()),
                               history=row.get("history", [])[-6:], weight=self.region_weigher()(q))
    d = self.mind.__dict__.get("anti_defense") or {}
    opts = []
    for c, inv in invs.items():
        e = w.effects_after(inv)
        if inv[0] not in ("commit", "ask"):
            opts.append(dict(move=inv[0], defense=d.get(c), queen_effects=sorted(x for x in e if x.startswith(tuple(qs))),
                             effects=sorted(e)))
    out["waiting_effects"] = sorted(w.effects_after(None))
    out["held"] = sorted(r for r, row in terr.rows.items() if row.get("holder") == "mine")
    out["lost_or_contested"] = sorted(r for r, row in terr.rows.items() if row.get("holder") in ("lost", "contested"))
    out["waiting_queen_effects"] = sorted(x for x in w.effects_after(None) if x.startswith(tuple(qs)))
    out["want"], out["stack"] = self.goal, list(self.stack)
    out["meta"] = {k: v for k, v in (self.__dict__.get("assumption_breaks") or {}).items()}
    out["options"] = sorted(opts, key=lambda o: -(o["defense"] or 0))
    with open(args.outjson, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print("written traces/queen_rescue2.json", flush=True)
    raise Done


sov_agent.SovAgent.defense_now = wrapped
import evidence_vs_random  # noqa: E402

sys.argv = ["evidence_vs_random", "--arm", args.arm, "--seed", args.seed, "--games", str(args.game), "--opponent", args.opponent,
            "--out", args.outjson + ".games.jsonl", "--ckpt-dir", args.outjson + ".ckpt"] + rest
try:
    evidence_vs_random.main()
except Done:
    pass
