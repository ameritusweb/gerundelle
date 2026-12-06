"""The 16 territory profiles (the user, 2026-11-18: "The goal is to get up to 16 territorial combination profiles to use for a league;
based on the analysis of the experts"; "I would use the accepting_patient temperament for each one"; "yes, continue"). From:
  check2.json   granular distinctness (equal samples, bootstrap over games)
  check3.json   foundations (builds on, held-out) and the center by region
  fit_results.json   the coarse fit's weights (king zone, development, mobility, files, passed pawns, pressure on their king)
-> profiles.json (for the chess mind) and PROFILES.md (to read).

My readings, for the user to change:
  - a foundation is the expert's when its gates improved held-out prediction in more than 97.5% of bootstrap resamples
  - the center is the regions whose "mine only" control weight's 95% interval excludes 0 on the positive side; each region's weight is
    its fitted weight relative to the largest such weight over all experts, times 3, plus 1 (1 to 4)
  - the other concepts' weights: the coarse fit's weight relative to the expert's own weight on a piece of theirs left hanging (the unit
    every expert shares), as the size of the territory to the mind
python -X utf8 make_profiles.py"""
import json
from pathlib import Path

HERE = Path(__file__).parent
c2 = json.loads((HERE / "check2.json").read_text())
c3 = json.loads((HERE / "check3.json").read_text())
fr = json.loads((HERE / "fit_results.json").read_text())
FEATS = fr["features"]
SD = fr["sd"]
REGIONS = c3["regions"]
FULL = {"carlsen": "Magnus Carlsen", "kasparov": "Garry Kasparov", "anand": "Viswanathan Anand", "karpov": "Anatoly Karpov",
        "kramnik": "Vladimir Kramnik", "nepomniachtchi": "Ian Nepomniachtchi", "khalifman": "Alexander Khalifman",
        "seirawan": "Yasser Seirawan", "fischer": "Bobby Fischer", "nakamura": "Hikaru Nakamura", "aronian": "Levon Aronian",
        "ivanchuk": "Vassily Ivanchuk", "topalov": "Veselin Topalov", "vachier": "Maxime Vachier-Lagrave", "grischuk": "Alexander Grischuk",
        "gelfand": "Boris Gelfand"}
CONCEPTS = {   # the mind's territory concepts and the coarse readings that carry them
    "king_zone": ["kingzone_safe", "kingzone_guarded"],
    "development": ["developed", "castled"],
    "mobility": ["mobility_mine"],
    "open_files": ["heavy_open_file"],
    "passed_pawns": ["passed_advance"],
    "king_attack": ["theirking_pressed"],
}

best_ctl = max(v[0] for r in c3["res"].values() for k, v in r["regions"].items() if k.startswith("ctl_mine@") and v[1] > 0)
profiles = {}
for name in c3["res"]:
    r3 = c3["res"][name]
    p_own = c2["scored"][name]["p_own_better"]
    distinct = all(v > 0.975 for v in p_own.values())
    close = sorted(a for a, v in p_own.items() if v <= 0.975)
    foundations = [g for g, f in r3["found"].items() if f["p_better"] > 0.975]
    center = {}
    for reg in REGIONS:
        v, lo, hi = r3["regions"][f"ctl_mine@{reg}"]
        if lo > 0:
            center[reg] = round(1 + 3 * v / best_ctl, 2)
    place_core = r3["regions"]["place@core"][1] > 0
    w = fr["results"][name]["full"]
    unit = abs(w[FEATS.index("hanging_theirs")] / SD[FEATS.index("hanging_theirs")])
    weights = {}
    for c, feats in CONCEPTS.items():
        weights[c] = round(sum(w[FEATS.index(f)] / SD[FEATS.index(f)] for f in feats) / unit, 2)
    profiles[name] = dict(name=name, expert=FULL[name], temperament="accepting_patient", distinct=distinct, not_separable_from=close,
                          foundations=foundations, center=center, place_core=place_core, weights=weights)

(HERE / "profiles.json").write_text(json.dumps(profiles, indent=1))
lines = ["# The 16 territory profiles", "",
         "From the experts' games (STYLE.md): each profile is an expert's territory mapping, for a mind of the accepting_patient "
         "temperament. Built by make_profiles.py from check2.json (distinctness), check3.json (foundations, center by region) and "
         "fit_results.json (the other concepts' weights); its readings are listed there, for the user to change.", "",
         "| Profile | Distinct | Foundations (builds on) | Center (control, weight 1-4) | Stands in the core | King zone | Development | Mobility | Open files | Passed pawns | King attack |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
for n, p in profiles.items():
    w = p["weights"]
    lines.append(f"| {p['expert']} | {'yes' if p['distinct'] else 'no (' + ', '.join(p['not_separable_from']) + ')'} | "
                 f"{', '.join(p['foundations']) or '—'} | {', '.join(f'{k} {v}' for k, v in p['center'].items()) or '—'} | "
                 f"{'yes' if p['place_core'] else 'no'} | {w['king_zone']} | {w['development']} | {w['mobility']} | {w['open_files']} | "
                 f"{w['passed_pawns']} | {w['king_attack']} |")
lines += ["", "Weights of the other concepts are relative to the expert's own weight on a piece of theirs left hanging (1.0)."]
(HERE / "PROFILES.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
