"""Two Sprouts minds against each other (match.py; go/duel_run.py's form): each the full mind of run.build (the tool, the dream, the
ask lane), on its own seat; the solver judges both sides' decisions (never shown to a mind).

    PYTHONHASHSEED=0 python -u -X utf8 duel_run.py [--seed 0] [--games 40] [--n 3] [--out DIR]"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hashseed  # noqa: E402,F401
import run  # noqa: E402
from game import Solver  # noqa: E402
from match import Match  # noqa: E402


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--games", type=int, default=40)
    ap.add_argument("--n", type=int, default=3)
    ap.add_argument("--max-slices", type=int, default=100000)
    ap.add_argument("--out", default=None)
    ap.add_argument("--profiles", default="steady,steady", help="the two minds' temperament profiles (go/league.py's PROFILES, fiction/"
                    "temperament.py's names; the user's Go league design): a,b for players 0 and 1. Temperament is the match's source of samples")
    args = ap.parse_args()
    # the seed: nothing in a two-mind match is random (no random mover), so seeds 0 and 1 gave one run twice (runs/duel_s0 = duel_s1,
    # 2026-12-05; blockbreaker's lesson). The sample varies by the hash seed, as hashseed.py allows on purpose ("set it to another value
    # for another sample"): the mind's set iterations follow it. Seed k runs under PYTHONHASHSEED=k.
    if os.environ.get("PYTHONHASHSEED") != str(args.seed):
        import subprocess
        os.environ["PYTHONHASHSEED"] = str(args.seed)
        sys.stdout.flush()
        sys.exit(subprocess.call([sys.executable] + sys.orig_argv[1:]))
    if args.out:
        os.makedirs(args.out, exist_ok=False)
    m = Match(n=args.n, seed=args.seed)
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "go"))
    from league import PROFILES  # noqa: E402  (Go's temperament profiles, as they are)
    names = args.profiles.split(",")
    agents = {}
    for player in (0, 1):
        a, _ = run.build(args.seed + 100 * player, args.n)   # (each mind its own; the seat replaced by the match's)
        for k, v in PROFILES[names[player]].items():   # its temperament
            setattr(a.mind.p, k, v)
        a.world = m.seats[player]
        if getattr(a, "tool", None) is not None:
            a.tool.world = m.seats[player]
        agents[player] = a
    solver = Solver() if args.n <= 4 else None
    decisions = {0: [], 1: []}
    dec_out = open(os.path.join(args.out, "decisions.jsonl"), "w", encoding="utf-8") if args.out else None
    t0, shown = time.time(), 0

    def after(player, agent, seat):
        run.give(agent, seat)

    for t in range(args.max_slices):
        if len(m.results) >= args.games:
            break
        # the solver's verdict for the side to move, before the slice
        truths = {}
        for player in (0, 1):
            seat = m.seats[player]
            offered = seat.offered()
            if solver is not None and offered:
                win_moves = solver.winning(seat.pos)
                truths[player] = (win_moves, len(offered), sum(1 for mv in offered.values() if mv in win_moves), seat.pos.moves_made)
        m.step(agents, after)
        for player, (win_moves, avail, winning, moves_made) in truths.items():
            seat = m.seats[player]
            if seat.pos.moves_made > moves_made and seat.last_made is not None and seat.last_made["player"] == player:
                rec = dict(player=player, game=seat.game_no, slice=seat.t - 1, push=seat.last_push[0], available=avail, winning=winning,
                           chosen_winning=(seat.last_made["move"] in win_moves))
                decisions[player].append(rec)
                if dec_out:
                    dec_out.write(json.dumps(rec) + "\n")
        while shown < len(m.results):
            g = m.results[shown]
            shown += 1
            print(f"game {shown} (starter {g['starter']}, {g['moves']} moves): winner {g['winner']}{' by forfeit' if g.get('forfeit') else ''}; "
                  f"slice {m.clock} ({time.time() - t0:.0f} s)", flush=True)
    summary = dict(seed=args.seed, n=args.n, profiles=names, games=len(m.results), seconds=round(time.time() - t0), slices=m.clock,
                   won_by={p: sum(1 for g in m.results if g["winner"] == p) for p in (0, 1)},
                   starter_won=sum(1 for g in m.results if g["winner"] == g["starter"]),
                   forfeits=sum(1 for g in m.results if g.get("forfeit")),
                   winning_taken={p: (sum(1 for d in decisions[p] if d["chosen_winning"] and d["winning"]), sum(1 for d in decisions[p] if d["winning"])) for p in (0, 1)},
                   asks={p: len(agents[p].__dict__.get("tool_log", [])) for p in (0, 1)},
                   splits={p: len(agents[p].mind.meta.splits) if agents[p].mind.meta else None for p in (0, 1)},
                   commits={p: dict(__import__("collections").Counter(k for _, _, k, *_ in agents[p].__dict__.get("commit_log", []))) for p in (0, 1)},
                   dream_cashed={p: len(agents[p].__dict__.get("dream_cashed", [])) for p in (0, 1)},
                   dream_refused={p: len(agents[p].__dict__.get("dream_refused", [])) for p in (0, 1)})
    print("summary:", json.dumps(summary, default=str), flush=True)
    if args.out:
        json.dump(dict(summary, games=m.results), open(os.path.join(args.out, "summary.json"), "w"), default=str, indent=1)


if __name__ == "__main__":
    main()
