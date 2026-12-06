"""The profiles, converted keeping each expert's own proportions (v2; the user, 2026-11-19: "why not fix them, but keep nepo's original
as an additional person"). v1 (make_profiles.py) gave each significant center region 1 + 3 x its weight relative to the strongest, a
floor of 1 per region, in a unit (their piece left hanging = 1) with no footing in the mind: a five-region center outweighed piece safety
far more than in the expert's own moves (the league's first 80 games: the profiles chasing the center most gave the most material).

v2, my readings, for the user to change:
  - one unit per expert: their own minor piece left hanging (the mean of the knight's and bishop's "hanging, mine" weights, per piece),
    from the same fit as the weight being converted (the region fit for the center, the coarse fit for the king zone and development)
  - that unit is the mind's weight for a minor piece's bearing: MINOR = 6 (1 + a knight's mean open-board reach, about 5)
  - a center region weighs its per-square weight x FLIP (one square: a region flips by a square near parity) / the unit x MINOR; only
    the regions significant in check3.py, positive; no floor
  - the king zone, per square: the coarse fit's safe and guarded king-zone weights, averaged, / the unit x MINOR; development, per minor
    piece: "developed"; castling: "castled"; each / the unit x MINOR
  - the foundations as in v1 (check3.py's held-out test)
Plus nepomniachtchi_original: v1's Nepomniachtchi profile, as it was (profiles_v1.json).
python -X utf8 make_profiles2.py  -> profiles.json, PROFILES.md"""
import json
from pathlib import Path

HERE = Path(__file__).parent
MINOR = 6.0
FLIP = 1   # squares a region's flip is worth: a region turns mine / even / theirs when its net count of squares controlled outright
#   crosses zero, which happens by a square or two near parity (first half the region's squares: Khalifman's center summed to ~21, more
#   than v1's inflated ~11)
SIZE = {"core": 4, "ring": 12, "queen_flank_own": 8, "queen_flank_theirs": 8, "king_flank_own": 8, "king_flank_theirs": 8,
        "middle_own": 8, "middle_theirs": 8}
c3 = json.loads((HERE / "check3.json").read_text())
rw = json.loads((HERE / "region_weights.json").read_text())
fr = json.loads((HERE / "fit_results.json").read_text())
v1 = json.loads((HERE / "profiles_v1.json").read_text())
FE, SD = fr["features"], fr["sd"]
profiles = {}
for name, p1 in v1.items():
    r = rw[name]
    raw = {n: w / s for n, w, s in zip(r["names"], r["w"], r["scale"])}
    unit_r = abs((raw["hang_N_mine"] + raw["hang_B_mine"]) / 2)
    center = {}
    for reg in SIZE:
        v, lo, hi = c3["res"][name]["regions"][f"ctl_mine@{reg}"]
        if lo > 0 and raw[f"ctl_mine@{reg}"] > 0:
            center[reg] = round(raw[f"ctl_mine@{reg}"] * FLIP / unit_r * MINOR, 3)
    cw = {f: fr["results"][name]["full"][FE.index(f)] / SD[FE.index(f)] for f in FE}
    unit_c = abs(cw["hanging_mine"])
    weights = dict(king_zone=round((cw["kingzone_safe"] + cw["kingzone_guarded"]) / 2 / unit_c * MINOR, 3),
                   development=round(cw["developed"] / unit_c * MINOR, 3), castling=round(cw["castled"] / unit_c * MINOR, 3))
    profiles[name] = dict(p1, center=center, weights=weights, conversion="v2")
orig = dict(v1["nepomniachtchi"], name="nepomniachtchi_original", expert="Ian Nepomniachtchi (v1 conversion)", conversion="v1")
profiles["nepomniachtchi_original"] = orig
(HERE / "profiles.json").write_text(json.dumps(profiles, indent=1))
lines = ["# The territory profiles (v2: each expert's own proportions)", "",
         "Converted by make_profiles2.py (its readings there): every weight in the expert's own unit, their minor piece left hanging, "
         "mapped to the mind's minor-piece bearing weight (6). Plus nepomniachtchi_original, v1's conversion (PROFILES_v1.md).", "",
         "| Profile | Foundations | Center (mind weight per region) | King zone (per square) | Development (per minor) | Castling |",
         "|---|---|---|---|---|---|"]
for n, p in profiles.items():
    w = p["weights"]
    lines.append(f"| {p['expert']} | {', '.join(p['foundations']) or '—'} | {', '.join(f'{k} {v}' for k, v in p['center'].items()) or '—'} | "
                 f"{w.get('king_zone')} | {w.get('development')} | {w.get('castling', '(half of development)')} |")
(HERE / "PROFILES.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
