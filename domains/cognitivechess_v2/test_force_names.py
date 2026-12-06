"""Sanity (2026-11-23): a fresh v3l mind with the play app's switches (incl. FORCE_VALUES, force_names), White playing the opening of
the user's game (d4 c3 g3 Bg2 e4 Bg5 Bxf6 Qa4+ Nd2): the mind's moves, the relative names its predictions and lessons carry."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chess
import evidence_vs_random as evr, plans as plans_mod
from chessduel import BLACK, NAME, new_mind
from plansworld import give, read_mate_passed
a, w = new_mind(BLACK, None, seed=3, half_moves=300)
w.RESIGN_AFTER_NEW_MATES = 0
for k, v in evr.ABLATIONS["lived_v3l"].items():
    if k.startswith("loop."): continue
    if k.startswith("plans."): setattr(plans_mod, k[6:], v)
    elif k.startswith("world."): setattr(w, k[6:], v)
    else: setattr(a.mind.p, k, v)
for k in ("ENABLE_DECLINE", "ENABLE_DEFENDED", "PROMOTE_TWO", "ENABLE_PROMOTE", "FORCE_VALUES"): setattr(plans_mod, k, True)
for k in ("traded_now_lost", "held_level_read", "endangered_now_lost", "check_shield_read", "chain_sound_read", "capture_follow_read",
          "lived_weight_read", "force_names"): setattr(w, k, True)
w.danger_depth = 14
w.shown = w.read()
for u in ("d2d4", "c2c3", "g2g3", "f1g2", "e2e4"):
    b = chess.Board(w.board.to_fen()); m = chess.Move.from_uci(u)
    if m not in b.legal_moves:
        print("White's", u, "not legal here; stop"); break
    w.actor = NAME[True]; w.pend["White"] = {}; w.act((w.label(m), w.ids_at(m.from_square), "present")); w.pend["White"] = {}
    w.actor = NAME[False]; w.act(None); give(a, w)
    n0 = w.moved
    for s in range(300):
        ch, _ = a.tick(); read_mate_passed(a, ch); give(a, w)
        if w.moved > n0: break
    rels = sorted({rel for eff, n, rel, pid, cc in a.__dict__.get("push_predicted", [])})
    print("   distance names:", [r for r in rels if "+" in r and "[" not in r and r.startswith(("bearing", "plan_"))][:6]); print(u, "->", ch[0] if ch else None, "| relative names e.g.", [r for r in rels if "[" in r][:4], "| any +distance:", any("+" in r and "[" not in r and r.startswith(("bearing", "plan_")) for r in rels), flush=True)
print("lessons:", [(x["kind"]) for x in a.__dict__.get("lived_lessons", [])][-6:])
