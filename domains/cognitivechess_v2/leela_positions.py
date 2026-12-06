"""The advice climb on the positions of the 50 Leela games (the user, 2026-11-22: "the positions from the 50 Leela games"; leela_climb.py's
climb, there in the mind's own games). For each game of intrinsic-motivation/leela_fit/data/b50.jsonl (strong Leela, BT3 at 800 nodes,
against weak Leela): two minds, the site's (accepting_patient, best_mind.SITE, the structure gerunds, the advice as territory), one
seated White and one Black, each replaying the game's moves through its own world (its register given each position as it comes: give).
At each position, the mind whose turn it is climbs the advice toward strong Leela's move there (its most visited, from the games' own
record: no engine runs here), on dill copies through its own tournament; then the game's actual move is played in both worlds.
One JSON line per position (traces/climb/positions.jsonl). python -u -X utf8 leela_positions.py [--games 0-0] [--max-steps 3]"""
import argparse
import json
import os
import sys
import time
from collections import defaultdict

sys.setrecursionlimit(100000)
import leela_climb as lc  # noqa: E402


def seat_mind(colour, seed):
    import best_mind
    from chessduel import new_mind
    from league import PROFILES
    from plansworld import give
    a, w = new_mind(colour, PROFILES["accepting_patient"], seed=seed, half_moves=100000)
    best_mind.apply(a, w, best_mind.SITE)
    w.structures_read = True
    w.advice_territory = lc.advice_of(lc.DEFAULT)
    w.mates_read = False   # (the forced-mate reading calls Stockfish on every capture or check; left out here, as in gerund_features)
    w.shown = w.read()
    give(a, w)
    return a, w


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", default="0-0", help="a range of game numbers, e.g. 0-4")
    ap.add_argument("--max-steps", type=int, default=3)
    ap.add_argument("--from-ply", type=int, default=0, help="climb only from this half-move on (earlier ones are replayed)")
    ap.add_argument("--out", default="traces/climb/positions.jsonl")
    ap.add_argument("--blind", action="store_true", help="the first climb (every structure, every form, each step) instead of the guided one")
    ap.add_argument("--early", action="store_true", help="the guided climb with early rejection of trials")
    ap.add_argument("--check-early", action="store_true", help="each position climbed twice, with and without early rejection: do they agree?")
    ap.add_argument("--plan", default="traces/climb/keysearch/plan.json", help="evalplan: key_search.py's plan")
    ap.add_argument("--mode", default="climb", choices=("climb", "random", "transfer", "evalplan"),
                    help="random: the control, the guided climb's trial budget (--budget-from) on random configurations; transfer: "
                         "the configurations learned from other games (--configs, leela_transfer.py), one decision each")
    ap.add_argument("--budget-from", default="traces/climb/full", help="the guided climb's records (their trials per position)")
    ap.add_argument("--configs", default="traces/climb/transfer_configs.json")
    ap.add_argument("--odd-only", action="store_true", help="only odd-numbered games (the transfer test's held-out half)")
    args = ap.parse_args()
    import glob
    import random as _random
    budget = {}
    if args.mode == "random":
        for fn in glob.glob(f"{args.budget_from}/*.jsonl"):
            for line in open(fn, encoding="utf-8"):
                x = json.loads(line)
                budget[(x["game"], x["ply"])] = x["trials"]
    configs = json.load(open(args.configs, encoding="utf-8")) if args.mode == "transfer" else None
    eplan = json.load(open(args.plan, encoding="utf-8")) if args.mode == "evalplan" else {}
    lo, hi = (int(x) for x in args.games.split("-"))
    games = defaultdict(list)
    for line in open(f"{lc.LF}/data/b50.jsonl", encoding="utf-8"):
        r = json.loads(line)
        if lo <= r["game"] <= hi:
            games[r["game"]].append(r)
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    from plansworld import give
    print(f"default advice: {lc.DEFAULT}", flush=True)
    for g, rows in sorted(games.items()):
        if args.odd_only and g % 2 == 0:
            continue
        minds = {True: seat_mind(True, g), False: seat_mind(False, g)}
        for r in sorted(rows, key=lambda r: r["ply"]):
            white = r["fen"].split()[1] == "w"
            a, w = minds[white]
            assert w.board.to_fen().split()[0] == r["fen"].split()[0], (g, r["ply"])
            strong = max(sorted(r["strong"]), key=lambda u: r["strong"][u])
            if r["ply"] >= args.from_ply and args.mode == "random" and (g, r["ply"]) in budget:
                t0 = time.time()
                res = lc.random_search(a, w, None, strong, budget[(g, r["ply"])], _random.Random(f"random:{g}:{r['ply']}"))
                row = dict(game=g, ply=r["ply"], strong=strong, mode="random", found=res["found"], trials=res["trials"],
                           cfg=res["cfg"], moves=res["moves"], seconds=round(time.time() - t0, 1))
                with open(args.out, "a", encoding="utf-8") as f:
                    f.write(json.dumps(row) + "\n")
                print(f"game {g} ply {r['ply']}: random {'FOUND' if res['found'] else 'not found'} in {res['trials']} trials", flush=True)
            elif args.mode == "evalplan" and f"{g}:{r['ply']}" in eplan:   # the key search's decisions (key_search.py): the default once,
                t0 = time.time()                                          # each distinct configuration the keys give the position once
                mv0, _ = lc.trial(a, w, None, {**lc.DEFAULT, **lc.DEFAULT_FAMILIES}, strong)
                with open(args.out, "a", encoding="utf-8") as f:
                    f.write(json.dumps(dict(game=g, ply=r["ply"], cfg=None, found=None, default=mv0 == strong)) + "\n")
                    for it in eplan[f"{g}:{r['ply']}"]:
                        mv, _ = lc.trial(a, w, None, it["cfg"], strong)
                        f.write(json.dumps(dict(game=g, ply=r["ply"], cfg=it["cfg"], found=mv == strong, keys=it["keys"])) + "\n")
                pos_ = f"{g}:{r['ply']}"
                print(f"game {g} ply {r['ply']}: {len(eplan[pos_])} configurations, {round(time.time() - t0, 1)}s", flush=True)
            elif r["ply"] >= args.from_ply and args.mode == "transfer":
                t0 = time.time()
                done_ = {}
                kname = configs.get("key", "AB")
                if kname in ("LK", "ALK"):   # the lean family: the mind's own default move first (its lean), then the key
                    mv0, ln0 = lc.trial(a, w, None, {**lc.DEFAULT, **lc.DEFAULT_FAMILIES}, strong)
                    done_["default"] = dict(move=mv0, found=mv0 == strong, lean=ln0)
                    pkey = lc.lean_key(lc.predicted_structures(w), mv0, r["fen"], with_a=kname == "ALK")
                elif kname != "AB" and "D" not in kname:   # (another key's groups: key_search.py)
                    import key_search as ks
                    pkey = ks.key_of(ks.features(lc.predicted_structures(w), lc.predicted_families(a, w), None), tuple(kname))
                else:
                    pkey = lc.perceived_key(a, w)   # (the position as the mind perceives it: first my phase / piece-count key)
                ccfg, matched, sim = lc.nearest_config(pkey, configs)
                key = "|".join(pkey)
                out_ = dict(game=g, ply=r["ply"], strong=strong, mode="transfer", key=key, matched=matched, similarity=round(sim, 3))
                for tag, cfg in (("cluster", ccfg), ("global", configs["global"]),
                                 ("default", {**lc.DEFAULT, **lc.DEFAULT_FAMILIES})):
                    if tag in done_:
                        out_[tag] = done_[tag]
                        continue
                    mv, ln = lc.trial(a, w, None, cfg, strong)
                    out_[tag] = dict(move=mv, found=mv == strong, lean=ln)
                out_["seconds"] = round(time.time() - t0, 1)
                with open(args.out, "a", encoding="utf-8") as f:
                    f.write(json.dumps(out_) + "\n")
                print(f"game {g} ply {r['ply']} [{key}]: cluster {out_['cluster']['found']}, global {out_['global']['found']}, "
                      f"default {out_['default']['found']}", flush=True)
            elif r["ply"] >= args.from_ply and args.mode == "climb":
                runs = [("early", True), ("full", False)] if args.check_early else [("run", args.early)]
                outs = {}
                for tag, early in runs:
                    t0 = time.time()
                    res = lc.climb(a, w, None, strong, args.max_steps) if args.blind else \
                        lc.guided(a, w, None, strong, args.max_steps, early=early)
                    outs[tag] = (res, round(time.time() - t0, 1))
                res, secs = outs[runs[-1][0]]
                row = dict(game=g, ply=r["ply"], seat="White" if white else "Black", fen=r["fen"], strong=strong,
                           mover=r["mover"], played=r["move"], default_move=res["path"][0]["move"],
                           default_lean=res["path"][0]["lean"], found=res["found"], why=res.get("why"), cfg=res["cfg"],
                           path=res["path"], trials=res["trials"], tried=res["tried"], seconds=secs,
                           strong_structures=res.get("strong_structures"), predicted=res.get("predicted"))
                if args.check_early:
                    e, se = outs["early"]
                    row["early_check"] = dict(agree=(e["found"], e["cfg"]) == (res["found"], res["cfg"]), early_found=e["found"],
                                              early_cfg=e["cfg"], early_trials=e["trials"], early_seconds=se)
                base = dict(lc.DEFAULT, **lc.DEFAULT_FAMILIES)
                changed = {n: f for n, f in res["cfg"].items() if f != base.get(n)}
                row["strong_families"] = res.get("strong_families")
                row["predicted_families"] = res.get("predicted_families")
                with open(args.out, "a", encoding="utf-8") as f:
                    f.write(json.dumps(row) + "\n")
                extra = (f"; early {'agrees' if row['early_check']['agree'] else 'DIFFERS'} ({row['early_check']['early_seconds']}s)"
                         if args.check_early else "")
                print(f"game {g} ply {r['ply']} ({row['seat']}): strong {strong} makes {res.get('strong_structures')}; default "
                      f"{row['default_move']} (lean {row['default_lean']}); {'FOUND' if res['found'] else res.get('why', 'not found')} "
                      f"{changed}; {res['trials']} trials, {secs}s{extra}", flush=True)
            for x, y in minds.values():   # the game's move, in both seats' worlds, and each register given the position
                y.play(next(m for m in y.board.legal_moves if m.uci() == r["move"]))
                y.shown = y.read()
                give(x, y)


if __name__ == "__main__":
    main()
