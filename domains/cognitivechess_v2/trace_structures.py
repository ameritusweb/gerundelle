"""Why check_structures.py's S3 missed quiet_growth / inviting_by_capture predictions (game 0, half-move 6, b1c3, read quiet_growth,
predicted none): at that position, the boards, the plans before and after and every component of structures.made, as the prediction
(push_predictions -> structures.predicted) and the reading (PlansWorld.play) each compute them. python -u -X utf8 trace_structures.py"""
import json
import sys

sys.setrecursionlimit(100000)
import plans  # noqa: E402
import structures  # noqa: E402
from check_structures import LF, world  # noqa: E402

TARGET = (0, 6)
rows = sorted((json.loads(l) for l in open(f"{LF}/data/b50.jsonl", encoding="utf-8") if json.loads(l)["game"] == 0), key=lambda r: r["ply"])
ws = {True: world(True), False: world(False)}
for r in rows:
    white = r["fen"].split()[1] == "w"
    w = ws[white]
    if (r["game"], r["ply"]) == TARGET:
        w.shown = w.read()
        me = white
        cap = {}
        orig = structures.made

        def spy(before, after, move, me_, memo, owns, pb, pa):
            out = orig(before, after, move, me_, memo, owns, pb, pa)
            if move.uci() == r["move"]:
                cap.setdefault("calls", []).append(dict(before=before.to_fen(), after=after.to_fen(), pb=pb, pa=pa, out=out))
            return out
        structures.made = spy
        w.push_predictions()
        m = next(m for m in w.board.legal_moves if m.uci() == r["move"])
        w.play(m)
        structures.made = orig
        for i, c in enumerate(cap["calls"]):
            print(f"call {i} ({'prediction' if i == 0 else 'reading'}):")
            print("  before", c["before"], "\n  after ", c["after"])
            print("  plans before", {k: v for k, v in c["pb"].items() if v != "none"})
            print("  plans after ", {k: v for k, v in c["pa"].items() if v != "none"})
            print("  made", {k: v for k, v in c["out"].items() if v})
        break
    for x in ws.values():
        x.play(next(m for m in x.board.legal_moves if m.uci() == r["move"]))
