"""Does the trace-back find the proper cause (the user, 2026-11-21)? Per finished game: the real mistakes — White moves after which
Stockfish's evaluation (depth --depth) falls by --drop pawns or more against before the move — and the moves the mind's lived lessons
for a lost piece blamed (lived_lessons: effect <piece>_bearing_hanging, blamed, the moves in its trace-back), matched by game and uci.
Recall: real mistakes blamed / real mistakes. Precision: blamed moves that were real mistakes / blamed moves. And the lag: for each
blamed loss, how many moves back the nearest real mistake was.
Run (PYTHONHASHSEED=0): python -X utf8 check_blame.py traces/lct05_h_s0 lived_g_s0 [more dir tag pairs]"""
import glob
import json
import os
import re
import sys

import chess
import chess.engine

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chessduel  # noqa: E402,F401
import rung4p  # noqa: E402
from mate_oracle import ENGINE  # noqa: E402

DEPTH, DROP, LOOK = 12, 2.0, 5
args = sys.argv[1:]
eng = chess.engine.SimpleEngine.popen_uci(ENGINE)
eng.configure({"Threads": 1})
cp = lambda s: s.score(mate_score=3000)
tot = dict(real=0, real_blamed=0, blamed=0, blamed_real=0)
for d, tag in zip(args[::2], args[1::2]):
    paths = sorted(glob.glob(f"{d}/{tag}_g*.pkl"), key=lambda p: int(re.search(r"_g(\d+)\.pkl$", p).group(1)))
    if not paths:
        continue
    a, w, b, st = rung4p.load_run(paths[-1])
    lessons = [x for x in a.__dict__.get("lived_lessons", []) if x.get("blamed") and str(x["effect"]).endswith("_bearing_hanging")]
    why = [json.loads(x) for x in open(f"{d}/{tag}.why.jsonl", encoding="utf-8")]
    t_game = {}   # slice -> game, from the decision records
    for e in why:
        t_game[int(e["t"])] = int(e["game"])
    game_of = lambda t: t_game.get(t) or t_game[min(t_game, key=lambda k: abs(k - t))]
    games = [json.loads(x) for x in open(f"{d}/{tag}.jsonl", encoding="utf-8") if x.strip()]
    for r in games[: len(paths)]:
        g = r["game"]
        # real mistakes by the counterfactual (the user, 2026-11-21: "it has to be based on whether another move prevents the downstream
        # blunder"; no centipawns): a White move after which, within LOOK plies, its material fell by 2 or more, where the minimax tool
        # finds another move that keeps the loss below that
        import assume
        mv = r["moves"]
        real = set()
        boards = [chess.Board()]
        for u in mv:
            nb = boards[-1].copy(stack=False)
            nb.push(chess.Move.from_uci(u))
            boards.append(nb)
        for i in range(0, len(mv), 2):
            base = assume._material(boards[i], chess.WHITE)
            for p_ in range(1, LOOK + 1):   # p_ plies after White's move (Black's reply first)
                if i + 1 + p_ >= len(boards):
                    break
                drop = base - assume._material(boards[i + 1 + p_], chess.WHITE)
                if drop >= 2:
                    if assume.prevents_mm(boards[i].fen(), mv[i], drop, p_ + 1):
                        real.add(mv[i])
                    break
        blamed = set()
        blog = a.__dict__.get("blame_log")
        if blog is not None:   # (with world.blame_read: what the challenge settled on, the move it found made the difference)
            for tt, kind, last, found, k, *_ in blog:
                if found and game_of(tt) == g:
                    mm = re.match(r"\d+ ([a-h][1-8][a-h][1-8][qrbn]?)", found)
                    if mm:
                        blamed.add(mm.group(1))
        else:
            for x in lessons:
                if game_of(x["t"]) != g:
                    continue
                for t, mv, c, gl in x["back"]:
                    mm = re.match(r"\d+ ([a-h][1-8][a-h][1-8][qrbn]?)", mv)
                    if mm:
                        blamed.add(mm.group(1))
        rb = len(real & blamed)
        print(f"{d} game {g}: real mistakes {len(real)}, blamed moves {len(blamed)}, both {rb} | real mistakes blamed {rb}/{len(real)}, "
              f"blamed that were real {rb}/{len(blamed)}")
        tot["real"] += len(real)
        tot["real_blamed"] += rb
        tot["blamed"] += len(blamed)
        tot["blamed_real"] += rb
eng.quit()
print(f"ALL: real mistakes blamed {tot['real_blamed']}/{tot['real']} ({tot['real_blamed'] / max(1, tot['real']):.0%}); "
      f"blamed moves that were real mistakes {tot['blamed_real']}/{tot['blamed']} ({tot['blamed_real'] / max(1, tot['blamed']):.0%})")
