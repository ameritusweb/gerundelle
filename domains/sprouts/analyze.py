"""Instrument I.a's reading (PLAN.md): the decisions of each run against the solver's ground truth (decisions.jsonl written by run.py),
and the games. Per run: games won (by starter); of the decisions where a winning move existed, the share that took one, by quarter of
the run; the same for the decisions with the win one move away (nimber of the position != 0 and a move leaves the opponent no move is
among the winning ones: read as 'last' when the game ends with the mind's move).

    python -X utf8 analyze.py runs/m1_s0 [runs/m1_random_s0 ...]"""
import json
import os
import sys


def read(folder):
    s = json.load(open(os.path.join(folder, "summary.json"), encoding="utf-8"))
    d = [json.loads(l) for l in open(os.path.join(folder, "decisions.jsonl"), encoding="utf-8")] if os.path.exists(os.path.join(folder, "decisions.jsonl")) else []
    return s, d


def share(rows):
    rows = [r for r in rows if r["winning"]]
    return (sum(1 for r in rows if r["chosen_winning"]), len(rows))


def main():
    for folder in sys.argv[1:]:
        s, d = read(folder)
        games = len(s["games"]) if isinstance(s["games"], list) else s["games"]
        print(f"{folder}: arm {s['arm']} seed {s['seed']} n {s['n']}: {s['won']}/{games} won; by starter {s['by_starter']}; "
              f"{s['slices']} slices, {s['seconds']} s" + (f"; STALLED" if s.get("stalled") else ""))
        if not d:
            continue
        per_game = {}
        for r in d:
            per_game.setdefault(r["game"], []).append(r)
        gids = sorted(per_game)
        q = max(1, len(gids) // 4)
        parts = [gids[i:i + q] for i in range(0, len(gids), q)]
        out = []
        for part in parts:
            rows = [r for g in part for r in per_game[g]]
            k, n = share(rows)
            out.append(f"games {part[0] + 1}-{part[-1] + 1}: {k}/{n}")
        k, n = share(d)
        print(f"  winning move taken when one existed: {k}/{n} ({k / n:.2f})" if n else "  no decisions with a winning move", "|", "; ".join(out))
        # the win one move away: a decision after which the game ended with the mind's move
        last = [r for g in gids for r in per_game[g][-1:] if any(x["game"] == g and x["mine"] for x in s["games"])]
        print(f"  last decisions of won games: {len(last)}; wins by the mind's own last move where a winning move existed: "
              f"{sum(1 for r in last if r['chosen_winning'])}/{sum(1 for r in last if r['winning'])}")
        if "wants_set" in s:
            print(f"  wants set: {s['wants_set'][:6]}; held {s['held']} of {s['rows']} rows; pool {s['pool']}; relations {s['relations']}")


if __name__ == "__main__":
    main()
