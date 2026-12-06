"""What decided a move at the support level (2026-11-21: 43. b6 against Leela, mate in one, while felt territory had the escape 43. Bc2
ahead by 27): an exact replay (evidence_vs_random's loop) with Mind.support wrapped; on every slice at game --game, half-move --half,
White to move, it records for the named moves the want in hand, its planned-step pull, the felt territory (anti_defense), the hottest
anti-want's activation (the scale felt territory is pressed at), and each move's final support; then the run stops when the move is made.
Run (PYTHONHASHSEED=0): python -u -X utf8 trace_support_terms.py --arm lived_k --seed 1 --game 1 --half 84 --moves b5b6,d1c2 --opponent lc0:1:0.75:small"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chessduel  # noqa: E402,F401
import molecules  # noqa: E402
from molecules import concept_of  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--arm", required=True)
ap.add_argument("--seed", default="0")
ap.add_argument("--game", type=int, required=True)
ap.add_argument("--half", type=int, required=True)
ap.add_argument("--moves", required=True)
ap.add_argument("--opponent", default="sf:3:1:1")
ap.add_argument("--out", default="traces/support_terms.jsonl")
ap.add_argument("--regions", action="store_true")
ap.add_argument("--at-set", default="")
ap.add_argument("--set-from", type=int, default=None)
ap.add_argument("--show", default="")   # (objects whose world reading and register row to dump at the slice, comma-separated)
args, rest = ap.parse_known_args()
want_moves = args.moves.split(",")
real = molecules.Mind.support
state = {"agent": None, "done": False}


class Done(Exception):
    pass


def support(self, res, comps):
    out = real(self, res, comps)
    ag = state["agent"]
    if ag is None:
        return out
    w = ag.world
    if len(getattr(w, "games", [])) != args.game - 1:
        return out
    if w.moved > args.half:
        raise Done
    if w.moved != args.half or w.board.turn != 1:
        return out
    d = self.__dict__.get("anti_defense") or {}
    pull = self.__dict__.get("plan_pull") or {}
    heat = max([a.act for a in comps if "anti" in a.tags], default=None)
    row = dict(t=self.t, want=ag.goal, stack=list(ag.stack), heat=heat, aversion=self.p.aversion, moves={})
    for x in comps:
        if "invitation" not in x.tags:
            continue
        c = concept_of(x.id) or x.id.split("|")[0]
        if any(c.split("_push")[0].endswith(m) for m in want_moves):
            row["moves"][c.split("_push")[0]] = dict(felt=d.get(c), pull=pull.get(c), support=round(out.get(x.id, 0.0), 3), act=round(x.act, 3))
    if args.show and row["moves"]:   # (the world's readings and the register's rows for the named objects, 2026-11-22)
        row["show"] = {o: dict(shown=w.shown.get(o), read=w.read_plans().get(o), holder=(self.territory.rows.get(o) or {}).get("holder"),
                               history=(self.territory.rows.get(o) or {}).get("history", [])[-4:],
                               tracked=(self.territory.rows.get(o) or {}).get("tracked")) for o in args.show.split(",")}
        row["board"] = w.board.to_fen()
        import plans as plans_
        from rustboard import square_name as sqn_
        me_ = bool(w.me)
        cmp = {}
        for u in want_moves:   # (the chains after each named move, with the live plan cache and with a fresh one: 2026-11-22)
            mv_ = next((m_ for m_ in w.offers().values() if m_.uci() == u), None)
            if mv_ is None:
                continue
            res_ = {}
            for lab, memo_ in (("live", w._plan_memo), ("fresh", {})):
                bb_ = plans_._after(plans_.turned(w.board, me_), mv_)
                res_[lab] = sorted(f"{g[0]}:{sqn_(g[1])}" for g in plans_.one_move(bb_, not me_, me_, memo_) if g[0] in ("via", "discover"))
            eff_ = w.effects_after((f"{next(k for k, v in w.offers().items() if v is mv_)}", w.ids_at(mv_.from_square), "present"))
            res_["effects_g2"] = sorted(e for e in (eff_ or ()) if "g2" in e)
            cmp[u] = res_
        row["chains"] = cmp
    if args.regions and row["moves"] and state.get("regions_done") != self.t:   # (the felt territory's terms, once a slice: each named
        state["regions_done"] = self.t                                           # move's predicted states by region, the region's
        #                                                                          holder and weight; 2026-11-21)
        terr, weigh = self.territory, ag.region_weigher()
        invs = {(concept_of(x.id) or x.id.split("|")[0]): x for x in comps if "invitation" in x.tags}
        row["told"] = {k_: v for k_, v in (ag.__dict__.get("assumption_breaks") or {}).items() if any(m in k_ for m in want_moves)}
        row["regions"] = {}
        for c, x in invs.items():
            if not any(c.split("_push")[0].endswith(m) for m in want_moves):
                continue
            inv = (ag.__dict__.get("_last_invs") or {}).get(c)
            try:
                es = w.effects_after(inv) if inv is not None else None
            except Exception as ex:
                es = [f"error {ex}"]
            row["regions"][c.split("_push")[0]] = sorted(
                (e, ag.owner_of(e), (terr.rows.get(ag.owner_of(e)) or {}).get("holder"), round(weigh(ag.owner_of(e)), 2),
                 e in ((terr.rows.get(ag.owner_of(e)) or {}).get("held_states") or ())) for e in (es or ()))
            row["defense_terms"] = row.get("defense_terms", {})
        es0 = w.effects_after(None)
        row["regions"]["waiting"] = sorted((e, ag.owner_of(e), (terr.rows.get(ag.owner_of(e)) or {}).get("holder"),
                                            round(weigh(ag.owner_of(e)), 2),
                                            e in ((terr.rows.get(ag.owner_of(e)) or {}).get("held_states") or ())) for e in (es0 or ()))
    if row["moves"]:
        with open(args.out, "a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
    return out


molecules.Mind.support = support
import evidence_vs_random  # noqa: E402

real_run = evidence_vs_random.run_mind


def run_mind(a_args, territory):   # (the agent is made inside run_mind: caught from the first tick)
    import sov_agent
    real_tick = sov_agent.SovAgent.tick

    def tick(self, *k, **kw):
        state["agent"] = self
        w = self.world
        at = len(getattr(w, "games", [])) == args.game - 1 and w.moved == args.half and w.board.turn == 1
        if args.set_from is not None and len(getattr(w, "games", [])) == args.game - 1 and w.moved >= args.set_from                 and not state.get("set_done"):   # (switches on from a half-move of the game: the counterfactual from there)
            state["set_done"] = True
            for kv in args.at_set.split(","):
                k_, v_ = kv.split("=")
                tgt = self.mind.p if k_.startswith("p.") else w
                setattr(tgt, k_.split(".", 1)[1], v_ == "True")
        if at and args.at_set and args.set_from is None:   # (a switch turned on at the named position only: the counterfactual decision there, 2026-11-21)
            for kv in args.at_set.split(","):
                k_, v_ = kv.split("=")
                setattr(w, k_.replace("world.", ""), v_ == "True")
        out = real_tick(self, *k, **kw)
        if at:   # the tournament's levels this slice: each level's winners and bids for the named moves (and the top bids overall)
            rec = self.__dict__.get("last_rec") or {}
            lv = []
            for L in rec.get("levels", []) or []:
                bids = L.get("bids", {}) or {}
                top = sorted(bids.items(), key=lambda kv: -kv[1])[:5]
                named = {k_[:40]: round(v, 3) for k_, v in bids.items() if any(m in k_ for m in want_moves)}
                wins = list(L.get("winners", []))
                lv.append(dict(winners=[x[:50] for x in wins][:6], n_winners=len(wins), top=[(k_[:50], round(v, 3)) for k_, v in top],
                               named=named, named_won=[(i, x[:60], round(bids.get(x, 0.0), 3)) for i, x in enumerate(wins)
                                                       if any(m in x for m in want_moves) or "_push:" in x]))
            with open(args.out, "a", encoding="utf-8") as f:
                f.write(json.dumps(dict(t=self.mind.t, chose=str(out[0])[:80] if out else None, route=str(self.__dict__.get("_route"))[:80],
                                        levels=lv)) + "\n")
        return out
    sov_agent.SovAgent.tick = tick
    real_dn = sov_agent.SovAgent.defense_now

    def defense_now(self, invs):
        self._last_invs = invs
        return real_dn(self, invs)
    sov_agent.SovAgent.defense_now = defense_now
    return real_run(a_args, territory)


evidence_vs_random.run_mind = run_mind
if os.path.exists(args.out):
    os.remove(args.out)
sys.argv = ["evidence_vs_random", "--arm", args.arm, "--seed", args.seed, "--games", str(args.game), "--opponent", args.opponent,
            "--out", args.out + ".games.jsonl", "--ckpt-dir", args.out + ".ckpt"] + rest
try:
    evidence_vs_random.main()
except Done:
    print("done", flush=True)
    ag = state["agent"]
    if ag is not None:   # (what the mind filed by the stop: late blames, the blame's challenge, open losses; 2026-11-22)
        print("open losses:", ag.__dict__.get("_open_losses"))
        for x in ag.__dict__.get("lived_lessons", [])[-12:]:
            print("lesson:", {k: v for k, v in x.items() if k != "back"})
        print("blame_log:", ag.__dict__.get("blame_log"))
