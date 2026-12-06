"""Trace (2026-11-23): the user's game through the play app's own path (play_mind's _build / _human / _mind_turn, headless):
1.e4 (mind) 2.e5 (mind) 3.d4 (mind), v3l; seeds tried until the mind's first two moves are the game's (Nf6, Ne4); then move 3 with
traded_now_lost off and on, from the same mind (pickled at move 3)."""
import sys, os, copy, pickle
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chess
import play_mind as pm
from chessduel import BLACK, NAME, new_mind
from plansworld import give, read_mate_passed
import evidence_vs_random as evr, plans as plans_mod

def build(seed, fix):
    a, w = new_mind(BLACK, None, seed=seed, half_moves=300)
    w.RESIGN_AFTER_NEW_MATES = 0
    for k, v in evr.ABLATIONS["lived_v3l"].items():
        if k.startswith("loop."): continue
        if k.startswith("plans."): setattr(plans_mod, k[8:], v)
        elif k.startswith("world."): setattr(w, k[6:], v)
        else: setattr(a.mind.p, k, v)
    w.traded_now_lost = fix
    w.shown = w.read()
    return a, w

def human(a, w, u):
    m = chess.Move.from_uci(u)
    them = NAME[True]
    w.actor = them; w.pend[them] = {}
    w.act((w.label(m), w.ids_at(m.from_square), "present"))
    w.pend[them] = {}; w.actor = NAME[False]

def mind(a, w):
    n0 = w.moved
    for s in range(pm.MAX_SLICES):
        a._route = None
        w.actor = NAME[False]
        choice, _ = a.tick()
        read_mate_passed(a, choice)
        give(a, w)
        if w.moved > n0:
            return chess.Board(w.board.to_fen()).peek().uci() if False else w.last_uci if hasattr(w, "last_uci") else w.board.to_fen()
    return None

if __name__ == "__main__":
  for seed in [int(x) for x in sys.argv[1:]] or range(8):
      for fix in (False, True):
          a, w = build(seed, fix)
          got = []
          for u in ("e2e4", "e4e5", "d2d4"):
              human(a, w, u)
              fen = mind(a, w)
              got.append(fen.split()[0] if fen else None)
          print("seed", seed, "fix", fix, got, flush=True)
