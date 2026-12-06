# Which territory mapping matches a player's style (method 2: choice fit)

The user, 2026-11-18: "is there a way to analyze the PGN library like we did with ... finder and find which combination 'most' matches a
certain person's style of play?"; "do method 2".

## Method

- **Readings** (`readings.py`): concepts from the territory space (COMBINATIONS.md) read off a position for one side, with python-chess
  bitboards: material by kind (mine, theirs), piece safety (mine and theirs hanging, pressed), center (d4 d5 e4 e5: mine only, shared,
  theirs only), space (their half: pressed by me only, shared), my king's eight squares (safe, guarded, exposed), their king's squares I
  press, development (minor pieces off their starting squares, castled, castling rights), mobility (squares my pieces reach, theirs),
  passed pawns (mine, theirs, my advance), structure (isolated, doubled), heavy pieces on open files, check. Approximations, as the
  finder's: pins and x-rays ignored except as python-chess's attacks give them.
- **A mapping** is a weight per reading: a move's value is the weighted change in the readings from the mover's side. Weights are
  learned, not set: piece values too come out of the fit, not a table.
- **Fit** (`fit.py`): a choice model, softmax over the legal moves, fitted to the moves a player chose (L2-regularised); positions from
  ply 16 on (opening theory excluded); games split by game into fit and held-out halves.
- **The combination**: forward selection over concept groups (material, safety, center, space, king safety, king attack, development,
  mobility, passed pawns, structure, files, check), each step adding the group that most improves held-out log-likelihood; the order
  and where it stops name the combination that most matches.
- **Comparisons**: each player against the moves of their own opponents in the same games (era and event held fixed), random play,
  and material alone; and each player's fitted mapping scored on the other players' held-out moves (does a mapping match its own
  player best?).

Players (name variants merged): Carlsen, Kasparov, Karpov, Anand, Kramnik.

## Expectations (written before the run)

- S1: every fitted mapping predicts held-out moves far better than random (top-1 several times the random rate) and better than
  material alone.
- S2: material and safety enter the combination first for every player (they explain recaptures and avoiding blunders, which most moves
  are), so style shows in what comes after them.
- S3: each player's own mapping scores their held-out moves at least as well as the other players' mappings do (a style is visible). If
  the mappings are interchangeable, the readings don't carry style at this resolution, and that is the result.
- S4: differences between players are small next to the difference from random; they are in the later groups and the weights' ratios.

## From fits to a league (the user, 2026-11-18)

"The goal is to get up to 16 territorial combination profiles to use for a league; based on the analysis of the experts"; "I would use
the accepting_patient temperament for each one".

- The 16 experts with the most games (surnames merged): Carlsen, Kasparov, Anand, Karpov, Kramnik, Nepomniachtchi, Khalifman,
  Seirawan (1,500 games each), Fischer, Nakamura, Aronian, Ivanchuk, Topalov, Vachier-Lagrave, Grischuk, Gelfand (all their games).
- A profile per expert: the concept groups forward selection keeps (while held-out fit improves) are its territory, weighted by its
  fitted weights (scaled alike for all). Experts whose mappings can't be told apart (the cross-table) share one: up to 16 profiles.
- The concept groups are built as territory in the chess mind (read, three levels, predicted, weighted by the profile).
- League: the profiles, each with a White and a Black mind, every mind the accepting_patient temperament (acceptance 3, patience 6),
  everything else equal.

## Results

(below, when run)
