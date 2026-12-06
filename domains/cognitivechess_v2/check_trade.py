"""A piece's bearing as an exchange (PlansWorld.effective_bearing; the user, 2026-11-19: a fair trade isn't hanging; the play app: 4...
Qh6 left the queen to Bxh6, guarded only by the g7 pawn, read "pressed").
  T1  after 1. e4 Nc6 2. Nc3 e6 3. d4 Qh4 4. g3 Qh6, Black's queen reads hanging (Bxh6 enables only gxh6: a bishop for the queen)
  T2  before it (after 4. g3) the queen on h4 already hangs (attacked by the g3 pawn); Qh6 is no rescue (the old reading predicted
      "stops hanging: pressed"), Qd8 and Qe7 are
  T3  queens facing on an open d-file, each guarded by its king: Black's queen reads pressed (Qxd8+ enables Kxd8: a fair trade), the
      verdict from an enabled reply
python -X utf8 check_trade.py"""
import sys

sys.stdout.reconfigure(encoding="utf-8")
import chess

import mate_oracle
import rung4p
from chessduel import configure
from league import PROFILES

bad = 0


def check(name, ok, detail):
    global bad
    bad += not ok
    print(f"{'ok ' if ok else 'BAD'} {name}: {detail}")


def black_world(sans):
    b = chess.Board()
    for s in sans:
        b.push_san(s)
    w, a = rung4p.build(0, b.fen(), dreams=True, half_moves=10, me=False)
    configure(a, PROFILES["accepting_patient"])
    return w, b


w, b = black_world(["e4", "Nc6", "Nc3", "e6", "d4", "Qh4", "g3", "Qh6"])
q = next(o for o in w.where if o.startswith("black_queen"))
check("T1 the queen on h6 reads hanging", w.shown.get(f"{q}_bearing") == "hanging", f"{q}: {w.shown.get(f'{q}_bearing')}")
w2, b2 = black_world(["e4", "Nc6", "Nc3", "e6", "d4", "Qh4", "g3"])
w2.actor = w2.me_name
q2 = next(o for o in w2.where if o.startswith("black_queen"))
allp = w2.push_predictions()
rescue = lambda mv: any(mv in p[4][0] and p[0].startswith(q2) and not p[0].endswith("_hanging") for p in allp)
check("T2 the queen on h4 already hangs (the g3 pawn); Qh6 is no rescue, Qd8 and Qe7 are",
      w2.shown.get(f"{q2}_bearing") == "hanging" and not rescue("h4h6") and rescue("h4d8") and rescue("h4e7"),
      f"h4 {w2.shown.get(f'{q2}_bearing')}; rescue h6 {rescue('h4h6')}, d8 {rescue('h4d8')}, e7 {rescue('h4e7')}")
b3 = chess.Board("rnbqkbnr/ppp2ppp/8/4p3/4P3/8/PPP2PPP/RNBQKBNR w KQkq - 0 4")
w3, a3 = rung4p.build(0, b3.fen(), dreams=True, half_moves=10, me=False)
configure(a3, PROFILES["accepting_patient"])
sq = chess.D8
verdict = w3.effective_bearing(w3.board, sq, False)
check("T3 queens facing, each guarded by its king: a fair trade, pressed", verdict == ("pressed", True), f"{verdict}")
print("ALL OK" if not bad else f"{bad} BAD")
mate_oracle.close()
