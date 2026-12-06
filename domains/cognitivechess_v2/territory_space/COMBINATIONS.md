# The generated space: object x relation x operator

Each row is a point of the space: an object, a relation that makes it matter, and how it would be owned. Named concepts first (where
chess vocabulary already has them), then overlaps, then combinations with no chess name. "Built" marks what is territory today
(KINDS_AND_AXES.md). The held/contested/lost readings are first cuts, for the user to change.

## Named concepts, placed

### Squares

| Concept | Object | Relation | Operator (kind, whose, levels) | Built |
|---|---|---|---|---|
| Opponent's square/outpost gain | each square | threatens (their one-move gain) | held by reading, theirs-to-stop: none / stoppable / unstoppable | yes |
| Center control | d4 d5 e4 e5 | controls (net pressure) | held by reading, mine: mine only / shared / theirs only | no |
| Extended center | c3-f3 to c6-f6 | controls | as center, lower weight or per-square 1 | no |
| Space | squares in their half (or behind my pawn front) | presses (mine, not theirs) | held by reading, mine: mine / shared / theirs | no |
| Outpost (mine) | a square in their half, guarded by my pawn, no enemy pawn can attack it | guards + can't be pressed by their pawns | held by reading, mine; for good while no enemy pawn can reach | no (theirs only, as a plan kind) |
| Weak square / hole | a square no pawn of a side can guard any more | can't be guarded (pawns' reach) | for good (pawns don't move back): mine if the hole is theirs | no |
| Colour complex | the light or dark squares | controls, summed | held by reading, one per colour | no |

### Lines

| Concept | Object | Relation | Operator | Built |
|---|---|---|---|---|
| Open file | a file with no pawns | presses along it (a rook/queen on it) | held by reading: mine / contested / theirs | read (`file_<f>`), unclaimable |
| Half-open file | a file without my pawns | presses | as above | no |
| Long diagonal | a1-h8, h1-a8 | presses | held by reading | no |
| 7th rank | their second rank | presses (a rook on it) | held by reading | no |

### Pawns

| Concept | Object | Relation | Operator | Built |
|---|---|---|---|---|
| Passed pawn | a pawn | advances (no enemy pawn can stop it) | for good while passed; weight by rank | no |
| Unstoppable passed pawn | a pawn | advances, outside the enemy king's square | for good | no (the king race was read only by Stockfish) |
| Isolated / doubled / backward pawn | a pawn | can't be guarded by a pawn | held by reading, mine: held when not weak | no |
| Pawn islands, chains | pawn formation | guards (pawn to pawn) | one region per formation | no |
| Promotion | the promotion square | promotes | potential (owned from the start, as mate?) | no |

### King

| Concept | Object | Relation | Operator | Built |
|---|---|---|---|---|
| Mate threat | my king | threatens (their mate plan) | theirs-to-stop: plan on the king's square | yes (plan_piece on the king) |
| King zone | the 8 squares around my king, by direction | presses (theirs), guards (mine) | held by reading: unpressed / pressed and guarded / pressed unguarded | no |
| Pawn shelter | the pawns in front of my king | guards the king zone | held while they stand | no |
| Escape squares | squares my king can move to | reaches (king) | held by reading: count | no (the king box, for stalemate only) |
| Castling | the castling rights, the castled king | develops | held while rights remain; for good once castled; lost when rights go without castling | no |

### Time

| Concept | Object | Relation | Operator | Built |
|---|---|---|---|---|
| Development | each minor piece | develops (off its starting square) | held by reading: developed / home | no |
| Tempo | a move | forces an answer (check, threat to a piece) | potential: a move that gains time | partly (checks trigger Stockfish) |
| Initiative | the side to move | threatens, more than the other side | held by reading: my threats outnumber theirs | no |
| Forced line | a position with a forced mate | threatens, all replies answered | for good, per distinct position | yes (forced_mate_<n>) |

### Pieces

| Concept | Object | Relation | Operator | Built |
|---|---|---|---|---|
| Piece safety | each own piece | presses (theirs) vs guards (mine) | held by reading: free or pressed / hanging | yes (bearing) |
| What rests on a piece | regions | rests on | dependence: goes with the piece | yes |
| Activity / mobility | each piece | reaches (on the board as it is) | weight today; as territory: held by reading, per piece | weight only (open-board reach) |
| Coordination | pieces | guards (piece to piece) | held by reading: each piece guarded by another | no |
| Bishop pair | both bishops | — | held while both stand | no |
| Material | all pieces | — | for good once up (standing); claimable once | yes (standing) |

### Tactics

| Concept | Object | Relation | Operator | Built |
|---|---|---|---|---|
| Fork / overload / impossible demands | a set of my pieces | answers (no one move ends all threats) | held by reading: none / covered / uncovered | yes (coverage, piece plans only) |
| Pin | a piece and the piece behind it | pins | held by reading: pinned / not | no (read implicitly through legality) |
| Skewer, discovered attack | as pin, the other way round | pins / blocks | potential | no |

### Endgame

| Concept | Object | Relation | Operator | Built |
|---|---|---|---|---|
| Opposition | the two kings | parity of distance | held by reading | no |
| King activity | my king | reaches (centralised) | weight / held by reading | no |
| Square of the pawn | a passed pawn and the enemy king | reaches (king vs pawn's path) | for good (unstoppable) or contested | no |
| Zugzwang | the side to move | every move loses (all defenses negative) | held by reading: theirs in zugzwang = my gain | no (felt in defense, not named) |

### Rules

| Concept | Operator | Built |
|---|---|---|
| Win (mate) | potential owned from the start; outcome won for good | yes |
| Loss (their mate plan) | theirs-to-stop | yes |
| Stalemate | theirs-to-stop (their plan) | yes |
| Other draws (repetition, fifty-move, insufficient material) | not territory ("only stalemate", 2026-11-17) | read only for the end |

## Overlaps (the same forces, two names)

- **Center control vs the opponent's square plans on d4-e5.** Their plan to gain e4 being none is close to my holding e4. The plans are
  theirs-to-stop (their one-move gains); control is the standing balance of pressure. Different relations (threatens vs controls), so
  not redundant, but correlated.
- **Space vs their square plans in their half.** Same correlation.
- **King zone vs their mate plan.** The mate plan is the end; the king zone is the approach.
- **Pin vs coverage.** A pinned piece can't answer: a pin often makes a set uncovered.
- **Activity (territory) vs reach (weight).** The same relation used two ways.

## Unnamed combinations (no chess word; candidates)

Generated by crossing the tables, kept where the forces make sense:

| Object x relation x operator | What it would mean |
|---|---|
| a set of squares x answers x held | their threats on squares (not pieces) one move can't all answer: square-overload, coverage over squares |
| a piece x rests on x for good | a piece whose loss would hand them something forever (a pawn whose capture opens a file that can't close) |
| a line x blocks x potential | a move that would open or close a line for later: latent lines |
| my king zone x answers | threats on the king's squares no one move answers: an "uncovered king", impossible demands on the king |
| a pawn x advances x theirs-to-stop | their pawn's path to promotion as a plan I must stop, square by square |
| time x threatens x mirrored | their spare tempi (moves that change nothing) as my loss: the zugzwang balance, read before the endgame |
| a piece x reaches x contested | a piece whose reach is shared with an enemy piece of the same kind (a bishop facing a bishop): mutual reach |

## How far this is from "gone through"

The rows above use 8 object kinds, 12 relations and 7 operator axes. The full product is much larger and mostly meaningless (a colour
complex x promotes). Going through it means, for each object, each relation that applies to it, and for that pair the operator choices
that make sense. The unnamed rows show the product does generate things the vocabulary lacks; COVERAGE.md tests it the other way.
