"""Do the lived lessons change later games (the user, 2026-11-21: "then measure and trace it")? From a traced run's per-game checkpoints
and its games:
1. repeated mistakes: per game, lived losses (lived_lessons) whose kind was already a lesson before the game began, per 100 of the
   mind's moves, against losses of kinds new to it;
2. blamed moves: the moves (as played, uci) a lesson's trace-back blamed in earlier games, and how often they are played again in this
   game, against the moves played in earlier games that no lesson blamed (each per such move known, so the two are comparable).
Learning would show as repeats falling game to game, and blamed moves played again less than unblamed ones.
Run (PYTHONHASHSEED=0): python -X utf8 measure_lessons.py traces/sf311_q3_s0 lived_q_s0 [more dir tag pairs]"""
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chessduel  # noqa: E402,F401
import rung4p  # noqa: E402

args = sys.argv[1:]
for d, tag in zip(args[::2], args[1::2]):
    paths = sorted(glob.glob(f"{d}/{tag}_g*.pkl"), key=lambda p: int(re.search(r"_g(\d+)\.pkl$", p).group(1)))
    if not paths:
        continue
    a, w, b, st = rung4p.load_run(paths[-1])
    lessons = a.__dict__.get("lived_lessons", [])
    ends = []   # the slice each game ended at, from the per-game snapshots
    for line in open(f"{d}/{tag}.games.jsonl", encoding="utf-8"):
        ends.append(json.loads(line)["t"])
    games = [json.loads(x) for x in open(f"{d}/{tag}.jsonl", encoding="utf-8") if x.strip()]
    why = [json.loads(x) for x in open(f"{d}/{tag}.why.jsonl", encoding="utf-8")]
    game_of = lambda t: next((i + 1 for i, e in enumerate(ends) if t <= e), len(ends) + 1)
    uci_of = {}   # a move id's uci, from the trace-back's ids ("667 f3e5_push:...")
    print(f"== {d}: {len(games)} games, {len(lessons)} lived lessons")
    known_kinds, blamed, played = set(), set(), set()
    for g in range(1, len(games) + 1):
        ls = [x for x in lessons if game_of(x["t"]) == g]
        moves = [e for e in why if int(e["game"]) == g]
        n = max(1, len(moves))
        rep = [x for x in ls if x["kind"] in known_kinds]
        rep_piece = [x for x in rep if str(x["effect"]).endswith("_bearing_hanging")]
        new_piece = [x for x in ls if x["kind"] not in known_kinds and str(x["effect"]).endswith("_bearing_hanging")]
        ucis = [e["uci"] for e in moves]
        if g > 1:
            b_known, u_known = blamed, played - blamed
            b_again = sum(1 for u in ucis if u in b_known)
            u_again = sum(1 for u in ucis if u in u_known)
            bl = f"blamed moves known {len(b_known)}, played again {b_again} ({b_again / max(1, len(b_known)):.2f} each); unblamed known " \
                 f"{len(u_known)}, played again {u_again} ({u_again / max(1, len(u_known)):.2f} each)"
        else:
            bl = "(first game: nothing blamed yet)"
        nb = sum(1 for x in ls if x.get("blamed", True))
        print(f"   game {g}: lessons that blamed a move {nb} of {len(ls)}")
        print(f"   game {g}: {len(moves)} moves; lived losses {len(ls)}: of kinds already learned {len(rep)} ({100 * len(rep) / n:.1f} per 100 "
              f"moves; a piece {len(rep_piece)}), new kinds {len(ls) - len(rep)} (a piece {len(new_piece)}) | {bl}")
        known_kinds |= {x["kind"] for x in ls}
        for x in ls:
            if not x.get("blamed", True):
                continue
            for t, mv, c, gl in x["back"]:
                m = re.match(r"\d+ ([a-h][1-8][a-h][1-8][qrbn]?)", mv)
                if m:
                    blamed.add(m.group(1))
        played |= set(ucis)
