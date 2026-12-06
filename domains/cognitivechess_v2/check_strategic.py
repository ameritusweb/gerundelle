"""Checks the strategic territory (strategic.py) and the profiles: on the start and on a few built positions, the readings, their
levels in the register, a move's predicted strategic effects, the weights by profile, and the center gated by foundations.
python -X utf8 check_strategic.py"""
import sys

sys.stdout.reconfigure(encoding="utf-8")
import chess

import mate_oracle
import rung4p
from chessduel import WHITE, configure, load_territory
from league import PROFILES
from plansworld import give

bad = 0


def check(name, ok, detail):
    global bad
    bad += not ok
    print(f"{'ok ' if ok else 'BAD'} {name}: {detail}")


def mind(fen, territory):
    w, a = rung4p.build(0, fen, dreams=True, half_moves=10)
    configure(a, PROFILES["accepting_patient"], load_territory(territory))
    give(a, w)
    return w, a


w, a = mind(None, "kramnik")
s = {o: d for o, d in w.shown.items() if o.startswith(("center_", "kingzone_", "dev_", "castling"))}
check("start: Kramnik's center regions only (core, king_flank_own)", {o for o in s if o.startswith("center_")} == {"center_core", "center_king_flank_own"},
      f"{sorted(o for o in s if o.startswith('center_'))}")
check("start: minors home, castling rights, king zone safe or none", all(s[f"dev_{h}"] == "home" for h in ("b1", "c1", "f1", "g1"))
      and s["castling"] == "rights" and all(v in ("safe", "none", "guarded") for o, v in s.items() if o.startswith("kingzone_")),
      f"dev {[s[f'dev_{h}'] for h in ('b1','c1','f1','g1')]}, castling {s['castling']}")
rows = a.mind.territory.rows
check("levels: undeveloped minors lost, castling contested", rows["dev_g1"]["holder"] == "lost" and rows["castling"]["holder"] == "contested",
      f"dev_g1 {rows['dev_g1']['holder']}, castling {rows['castling']['holder']}")
preds = [p for p in w.push_predictions() if p[0].startswith("dev_g1")]
check("Nf3 predicted to develop the g1 knight", any(p[0] == "dev_g1_developed" and "g1f3" in p[4][0] for p in preds),
      f"{sorted({p[4][0].split('_push')[0] for p in preds})[:4]}")
kw = load_territory("kramnik")["weights"]
check("weights: development and king zone the profile's", abs(w.region_weight("dev_g1") - (kw["development"] if "castling" in kw else kw["development"] / 2)) < 1e-9
      and abs(w.region_weight("kingzone_n") - load_territory("kramnik")["weights"]["king_zone"]) < 1e-9,
      f"dev {w.region_weight('dev_g1')}, kingzone {w.region_weight('kingzone_n')}")
check("builds on: Kramnik's center weighs 0 before his foundations (king_safe, material_level) are held? at the start both are held",
      w.region_weight("center_core") == load_territory("kramnik")["center"]["core"], f"center_core weight {w.region_weight('center_core')}")
b = chess.Board()
for san in ("e4", "e5", "Qh5", "Nc6", "Bc4", "Nf6"):   # White's queen and bishop out, Black's knights; then a position down material
    b.push_san(san)
b.push_san("Qxf7+")   # White up a pawn; Black to answer, but read for Black's seat: material behind
w2, a2 = rung4p.build(0, b.fen(), dreams=True, half_moves=10, me=False)
configure(a2, PROFILES["accepting_patient"], load_territory("kramnik"))
check("builds on: behind in material, Kramnik's center weighs 0", w2.region_weight("center_core") == 0, f"center_core {w2.region_weight('center_core')}")
w3, a3 = mind(None, "topalov")
check("Topalov: no center regions (none significant)", not any(o.startswith("center_") for o in w3.shown), "")
print("ALL OK" if not bad else f"{bad} BAD")
mate_oracle.close()
