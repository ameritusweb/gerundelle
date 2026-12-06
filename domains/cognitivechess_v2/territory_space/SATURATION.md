# Saturation: when play says the space is explored enough

Generative closure (COMBINATIONS.md) says the space is complete in principle; coverage (COVERAGE.md) says nothing known is missing.
Play says whether it is complete enough: whether the territory the mind holds is the territory that matters.

## The tests

1. **Diminishing change.** Add a kind of territory to the mind (it is simply on: no switches). Play a fixed set of games and opponents
   before and after. When adding further kinds stops changing how the mind plays (its choices in the same positions) and how it does
   (results, material, blunders), the space is explored enough for this mind.
2. **The polar opposite.** For each kind, a mind that does the opposite of it (wants to lose it, fears to gain it) should lose fastest
   against the mind that holds it. A kind whose opposite doesn't lose carries no weight in play: either it isn't territory that matters,
   or its reading is wrong.
3. **The play app's blunders.** The way the user found what was missing on 2026-11-17: play the mind, ask why of every blunder, trace it
   (why.py). A blunder no reading of the current territory explains points at a missing kind (b4 hanging: bearings; the boxed rook:
   reach; the queen on b7: what rests on a piece). When blunders stop pointing at missing territory, the space is saturated for that
   level of play.
4. **Against stronger play.** The same tests against a stronger opponent (Stockfish at low depth, then higher): new blunders appear at
   each level and point at the next missing kinds (likely: count, sequence, king safety).

## What to record

For each kind added: which blunders it fixed (positions), which tests above it passes, and whether its opposite loses. A table in
this folder, as kinds are added.
