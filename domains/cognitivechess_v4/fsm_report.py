"""The FSM games read together (cognitivechess_v4, 2026-12-04): for each game folder under fsm/ (team_*), the result, the judge's reading of
both sides, how often the team's move was a world's and whose proposal was played, the states' sizes, and the FSM's proposals by order
against Stockfish's choice; then the transitions as they stand: how many states recurred, and for each recurring state how consistent the
chosen world was (the share of its most-chosen world), which is what a proposal can at best achieve.
  python -X utf8 fsm_report.py [--fsm fsm/transitions.json] [--dirs fsm/team_*]"""
import argparse
import collections
import glob
import json
import os

import chess.pgn

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fsm", default=os.path.join(HERE, "fsm", "transitions.json"))
    ap.add_argument("--dirs", nargs="*", default=None)
    args = ap.parse_args()
    dirs = args.dirs or sorted(glob.glob(os.path.join(HERE, "fsm", "team_*")), key=os.path.getmtime)
    tot = collections.Counter()
    agree = {o: [0, 0] for o in ("1", "2", "3")}
    print(f"{'game':16} {'result':8} {'ours top1/top5':15} {'team top1/top5':15} {'read as world':14} {'gaps':5} {'FSM o1 o2 o3 (agree/proposals)'}")
    for d in dirs:
        pgn = os.path.join(d, "game.pgn")
        if not os.path.exists(pgn):
            continue
        game = chess.pgn.read_game(open(pgn, encoding="utf-8"))
        res = game.headers.get("Result", "*")
        ours_white = game.headers.get("White", "").startswith("MultiMind")
        rows = [json.loads(l) for l in open(os.path.join(d, "fsm.jsonl"), encoding="utf-8")] if os.path.exists(os.path.join(d, "fsm.jsonl")) else []
        eng = [r for r in rows if r.get("engine")]
        jd = json.load(open(os.path.join(d, "judge.json"), encoding="utf-8")) if os.path.exists(os.path.join(d, "judge.json")) else None
        js = jd["summary"] if jd else {}
        us, them = ("white", "black") if ours_white else ("black", "white")
        o = js.get(us, {})
        t = js.get(them, {})
        parts = []
        for order in ("1", "2", "3"):
            made = [r for r in rows if r["fsm"]["orders"][order]["proposal"]]
            ok = sum(1 for r in made if r["fsm"]["orders"][order]["proposal"] == r["ours"]["world"])
            agree[order][0] += ok
            agree[order][1] += len(made)
            parts.append(f"{ok}/{len(made)}")
        read = sum(1 for r in eng if r["engine"]["matched"] != "none")
        tot["games"] += 1
        tot[res] += 1
        print(f"{os.path.basename(d):16} {res:8} {o.get('top1', '?')}/{o.get('top5', '?')} of {o.get('moves', '?'):<6} {t.get('top1', '?')}/{t.get('top5', '?')} of {t.get('moves', '?'):<6} "
              f"{read}/{len(eng):<12} {len(eng) - read:<5} {' '.join(parts)}")
    print(f"\n{tot['games']} games: " + ", ".join(f"{k} {v}" for k, v in tot.items() if k != "games"))
    print("FSM agreement over all games: " + ", ".join(f"order {o}: {a}/{n}" for o, (a, n) in agree.items()))
    if os.path.exists(args.fsm):
        fsm = json.load(open(args.fsm, encoding="utf-8"))
        for order in ("1", "2", "3"):
            tr = fsm["transitions"].get(order, {})
            visits = {k: sum(v.values()) for k, v in tr.items()}
            rec = {k: n for k, n in visits.items() if n >= 2}
            cons = [max(tr[k].values()) / n for k, n in rec.items()]
            print(f"order {order}: {len(tr)} states, {len(rec)} recurring (visited twice or more), "
                  + (f"mean share of the most-chosen world in a recurring state {sum(cons) / len(cons):.2f}" if cons else "none recurring yet"))
            if order == "1" and rec:
                top = sorted(rec.items(), key=lambda kv: -kv[1])[:8]
                print("   most visited states (their worlds -> our chosen worlds):")
                for k, n in top:
                    print(f"      {k!s:28} {n:3} visits -> {dict(tr[k])}")


if __name__ == "__main__":
    main()
