# Coverage: vocabularies built by others, placed in the space

Each outside term should land on a point (or composition) of the generated space (COMBINATIONS.md). A term that can't means a
primitive is missing (PRIMITIVES.md). Terms are from memory of the sources, summarised; worth checking against the texts before relying
on a particular detail.

## Stockfish's classical evaluation (the hand-crafted evaluation before NNUE, around Stockfish 11)

| Term | Placed as | Primitive gap? |
|---|---|---|
| Material | standing (for good once up); pieces weigh by reach | none |
| Imbalance (piece combinations) | sets of pieces x — ; bishop pair | weak: combinations of pieces as a value is not a force relation |
| Pawns: isolated, backward, doubled, connected, unopposed, blocked | a pawn x guards (pawn to pawn) / advances | none |
| Pieces: outposts, bishop pair, bishop and own pawns on its colour, long diagonal, minor behind a pawn, rook on (semi-)open file, rook on queen file, trapped pieces, king protectors | squares/lines x presses / guards; a piece x reaches (trapped = reach small) | none |
| Mobility | a piece x reaches (on the board as it is) | none (today open-board reach, as weight) |
| King safety: king danger (attackers, attacked king-ring squares, safe checks), pawn shelter, pawn storm, weak squares in the king ring | king zone x presses / guards; shelter | **count**: number of attackers vs defenders |
| Threats: hanging pieces, weak pieces, threat by a safe pawn, threat by a pawn push, threats on the king, restricted pieces, sliders and knights on the queen | a piece x presses (bearing); potential (a pawn push that would threaten) | none |
| Passed pawns: by rank, free path, king proximity, blocked | a pawn x advances; the square of the pawn | none |
| Space: safe squares behind or near the pawn front in the center files, weighted by number of pieces | squares x presses, behind the pawn front | **count** (weighted by piece count) |
| Initiative / winnable (complexity) | time x threatens; asymmetry | weak: "complexity" is a property of the whole position |
| Scale factor (drawish endgames) | the game x — (opposite bishops, insufficient material) | not territory under the rulings ("only stalemate") |

## Silman's imbalances (How to Reassess Your Chess)

| Imbalance | Placed as |
|---|---|
| Superior minor piece | a piece x reaches (a good knight vs a bad bishop) |
| Pawn structure | pawn formation x guards / advances |
| Space | squares x presses |
| Material | standing |
| Control of a key file | a line x presses |
| Control of a hole / weak square | weak square x guards (for good) |
| Lead in development | time x develops |
| Initiative | time x threatens |
| King safety | king zone, shelter |
| Statics vs dynamics | the operator's time axis: kept/for good (static) vs now/potential (dynamic) |

Silman's "statics vs dynamics" lands on an operator, not an object: a sign the time axis is a real dimension of the space.

## Nimzowitsch's elements (My System)

| Element | Placed as | Primitive gap? |
|---|---|---|
| The center | squares x controls | none |
| Open files | a line x presses | none |
| The 7th and 8th ranks | a line x presses | none |
| The passed pawn | a pawn x advances | none |
| The pin | pieces x pins | none (relation listed; not read explicitly) |
| Discovered check | pieces x blocks | none |
| The exchange | a piece x rests on (trading off a defender) | none |
| Blockade | a square in front of a passed pawn x blocks | none |
| The pawn chain | pawn formation x guards; attacking its base | none |
| Overprotection | a square x guards, more than needed | **count** |
| Prophylaxis | their potential (their plans before they stand) x answers in advance | **sequence**: answering a plan one move before it exists |
| Isolated pawn, hanging pawns | a pawn x guards | none |

## What coverage shows

- Most terms land on existing primitives.
- Three primitives recur as gaps: **count** (attackers vs defenders, overprotection, space weighted by pieces), **sequence**
  (prophylaxis, tempo, zwischenzug), and **whole-position properties** (complexity, scale factors). Count and sequence look like real
  missing primitives; whole-position properties may be compositions, or outside territory.
- The operator's **time axis** (now, potential, for good) is confirmed by Silman's statics vs dynamics.
