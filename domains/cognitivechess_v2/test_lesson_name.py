"""Check (2026-11-23): the lesson filed when the knight on d7 is taken (claude_1, 21. Bxd7+), named by the forces on it before the capture.
The saved mind before 20... replays its move; White plays Bxd7+; the lessons it files."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chess
import rung4p, play_turn
from chessduel import NAME
from plansworld import give, read_mate_passed
play_turn.switches()
a, w, _, _ = rung4p.load_run("play_traces/claude_1/g1_m040.pkl")
n0 = w.moved
for s in range(400):
    ch, _ = a.tick(); read_mate_passed(a, ch); give(a, w)
    if w.moved > n0: break
print("mind played", ch[0])
n_les = len(a.__dict__.get("lived_lessons", []))
m = chess.Move.from_uci("b5d7")
if m in chess.Board(w.board.to_fen()).legal_moves:
    w.actor = NAME[True]; w.pend["White"] = {}; w.act((w.label(m), w.ids_at(m.from_square), "present")); w.pend["White"] = {}
    w.actor = NAME[False]; w.act(None); give(a, w)
    for s in range(3):
        ch, _ = a.tick(); read_mate_passed(a, ch); give(a, w)
        if w.moved > n0 + 2: break
    for x in a.__dict__.get("lived_lessons", [])[n_les:]:
        if "bearing" in str(x["effect"]):
            print("lesson:", x["effect"], "->", x["kind"])
else:
    print("Bxd7 not legal after", ch[0])
