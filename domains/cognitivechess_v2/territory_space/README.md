# The space of territory (cognitivechess_v2)

What can count as territory for a chess mind, and how would we know we have explored that space well enough? (The user, 2026-11-18:
"exploring the space of what counts as territory, potential territory, claimable and unclaimable territory, etc"; "what about space
and time and king safety and center control etc???"; "how do you know you've sufficiently explored the space? conceptually"; "write
out everything as local MDs".)

Rulings that frame it:
- Choosing what counts as territory is the design of a domain mind. Strategic territory (center, space, king safety, time) is a design
  choice like the opponent's plans or a piece's bearing ("adding strategic territory is not authoring any more than setting anything
  else is territory", 2026-11-18). Authoring is a concern only in the discovery track (intrinsic-motivation/).
- The rules' conditions are always territory (win, loss, stalemate; 2026-11-17).
- Everything that is territory is simply on; nothing needs a switch ("why does anything need a switch???", 2026-11-18).

## The problem with lists

A list of chess concepts never says what it is missing. The standard vocabulary had no name for one piece facing three irreconcilable
demands (impossible_demands.md) until it was described. So "sufficiently explored" can't mean "the list feels long".

## Three tests

1. **Generative closure** (PRIMITIVES.md, COMBINATIONS.md). Build the space from primitives (objects, relations, operators) instead of
   listing it. The space is explored, in principle, when the combinations have been gone through. Combinations with no chess name are
   candidates for unnamed concepts.
2. **Coverage** (COVERAGE.md). Vocabularies others built (an engine's evaluation terms, the strategy literature) should each land on a
   point of the generated space. A term that can't means a primitive is missing: a test of the primitives, not of the list.
3. **Saturation in play** (SATURATION.md). Explored enough, in practice, when adding a kind of territory stops changing how the mind plays
   or how it does; and each kind passes the polar-opposite test (a mind doing the opposite of it loses fastest).

## Files

| File | What |
|---|---|
| PRIMITIVES.md | objects, relations, territory operators, each defined, with what the world reads today |
| KINDS_AND_AXES.md | the kinds of territory (held by reading, claimable, potential, for good, unclaimable), the axes of a mapping, and the mapping as built today |
| COMBINATIONS.md | the generated space: named concepts placed in it, overlaps, and unnamed combinations |
| COVERAGE.md | Stockfish's classical evaluation, Silman's imbalances, Nimzowitsch's elements, each term placed or flagged |
| SATURATION.md | how play tests whether the space is explored enough |

Nothing here is built yet beyond what KINDS_AND_AXES.md marks as built.
