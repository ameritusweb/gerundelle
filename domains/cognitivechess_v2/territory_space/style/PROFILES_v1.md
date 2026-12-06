# The 16 territory profiles

From the experts' games (STYLE.md): each profile is an expert's territory mapping, for a mind of the accepting_patient temperament. Built by make_profiles.py from check2.json (distinctness), check3.json (foundations, center by region) and fit_results.json (the other concepts' weights); its readings are listed there, for the user to change.

| Profile | Distinct | Foundations (builds on) | Center (control, weight 1-4) | Stands in the core | King zone | Development | Mobility | Open files | Passed pawns | King attack |
|---|---|---|---|---|---|---|---|---|---|---|
| Magnus Carlsen | no (fischer, grischuk, kasparov, kramnik, nakamura, nepomniachtchi) | material_level | queen_flank_theirs 1.76, king_flank_own 1.45 | yes | 1.71 | 4.77 | 0.3 | 0.98 | 1.79 | 0.16 |
| Garry Kasparov | yes | king_safe, material_level | core 2.07, ring 1.62, queen_flank_theirs 1.62 | yes | 1.89 | 7.84 | 0.4 | 1.47 | 1.71 | 0.32 |
| Viswanathan Anand | no (carlsen, kramnik, nepomniachtchi, seirawan) | developed, material_level | ring 2.08, queen_flank_theirs 2.18, king_flank_theirs 1.88, middle_theirs 1.89 | yes | 1.0 | 4.11 | 0.29 | 0.89 | 1.14 | 0.17 |
| Anatoly Karpov | no (kramnik) | material_level | ring 1.82, queen_flank_theirs 1.76 | no | 2.1 | 5.33 | 0.33 | 1.09 | 2.25 | 0.12 |
| Vladimir Kramnik | no (aronian, kasparov) | king_safe, material_level | core 2.82, king_flank_own 1.45 | yes | 1.56 | 4.81 | 0.26 | 0.89 | 1.35 | 0.08 |
| Ian Nepomniachtchi | yes | material_level | core 2.71 | yes | 1.54 | 5.18 | 0.33 | 0.98 | 1.57 | 0.15 |
| Alexander Khalifman | no (anand, carlsen, fischer, kasparov, kramnik, nakamura, nepomniachtchi, seirawan) | — | core 2.98, ring 2.14, queen_flank_theirs 2.06, king_flank_theirs 2.19, middle_theirs 2.01 | yes | 1.53 | 6.4 | 0.32 | 1.17 | 1.53 | 0.16 |
| Yasser Seirawan | yes | developed, material_level | queen_flank_theirs 2.45, king_flank_own 1.53, king_flank_theirs 1.72 | yes | 1.69 | 6.96 | 0.36 | 1.43 | 1.86 | 0.13 |
| Bobby Fischer | no (carlsen, kasparov, khalifman, kramnik, nepomniachtchi, seirawan) | developed, material_level | core 2.2, ring 1.44 | yes | 1.68 | 5.75 | 0.31 | 0.83 | 2.01 | 0.12 |
| Hikaru Nakamura | yes | king_safe, material_level | ring 1.48, queen_flank_theirs 2.09, king_flank_own 1.63 | yes | 1.33 | 4.21 | 0.26 | 0.72 | 1.18 | 0.13 |
| Levon Aronian | yes | king_safe, material_level | ring 1.61, queen_flank_theirs 2.15, king_flank_theirs 1.65 | no | 1.41 | 3.5 | 0.21 | 0.93 | 1.4 | 0.13 |
| Vassily Ivanchuk | yes | material_level | core 4.0, ring 1.75, queen_flank_theirs 1.98, king_flank_theirs 1.75 | yes | 1.49 | 5.37 | 0.31 | 1.14 | 1.44 | 0.02 |
| Veselin Topalov | yes | king_safe, material_level | — | yes | 1.95 | 5.16 | 0.39 | 1.0 | 2.03 | 0.17 |
| Maxime Vachier-Lagrave | yes | developed, material_level | core 2.0, ring 1.49, queen_flank_theirs 2.09, king_flank_theirs 2.25 | yes | 1.71 | 4.39 | 0.24 | 1.5 | 0.92 | 0.12 |
| Alexander Grischuk | no (aronian, carlsen, kramnik, nepomniachtchi, seirawan) | material_level | ring 1.62, queen_flank_theirs 2.38, king_flank_theirs 1.94, middle_own 1.42 | yes | 1.3 | 3.97 | 0.28 | 0.75 | 1.53 | 0.04 |
| Boris Gelfand | yes | developed, material_level | ring 1.5, queen_flank_theirs 2.11, king_flank_own 1.56, king_flank_theirs 2.26 | no | 1.67 | 7.48 | 0.47 | 1.77 | 1.95 | 0.02 |

Weights of the other concepts are relative to the expert's own weight on a piece of theirs left hanging (1.0).
