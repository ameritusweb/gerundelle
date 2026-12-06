# Primitives

Every territory concept in chess is built from three kinds of primitive: **objects** (what it is about), **relations** (what forces act
between objects), and **operators** (how the mind owns it). The generated space (COMBINATIONS.md) is object x relation x operator, and
compositions of them.

Grounding: these are the force world's terms (force_world.py / PHYSICS.md: forces with identity on objects). A relation here is a
potential force one object has on another; a territory concept is a pattern of those forces, now, potential, or kept.

## 1. Objects

| Object | Instances | Read by the world today |
|---|---|---|
| **Piece** | each piece by identity (`white_knight_g1`), its kind, its colour | yes: present/captured, bearing, exerting, unique |
| **Square** | each of the 64; groups: the center (d4 d5 e4 e5), the extended center, each side's half, the squares around a king, the promotion squares | yes: as the target of the opponent's plans (`plan_square_<sq>`, `plan_outpost_<sq>`) |
| **Line** | each file, rank, diagonal; groups: open/half-open files, long diagonals, the 7th rank | files only (`file_<f>`: open/white/black/contested; unclaimable) |
| **Pawn formation** | chains, islands, a pawn's file and neighbours, the pawn front | no |
| **King** | each king; its square, its surrounding squares, its escape squares, its shelter | the king as a piece; the king box (stalemate effect) |
| **Set of pieces** | two or three pieces under one answerer (coverage), pieces guarding each other | coverage sets (`cover_...`) |
| **Time** | the move number, the side to move, tempo (a move's worth), the fifty-move clock, repetitions | the clock and repetitions for the rules' draws only |
| **Game** | the game's outcome, the standing (material balance), records across games | yes: outcome, standing, won games, forced mates |

## 2. Relations (potential forces between objects)

| Relation | Meaning | Read today |
|---|---|---|
| **presses** | a piece attacks a square (its force reaches it) | yes: pressure maps (`press_map`) |
| **guards** | a piece presses a square its own side stands on | yes: in bearing (pressed vs hanging) |
| **reaches** | the squares a piece's force covers, on the board as it is or on an open board | yes: reach as weight (open board) |
| **blocks** | a piece stands on a line between two others | implicitly in pressure |
| **pins** | a piece can't move off a line without exposing one behind it | implicitly in legality (the Bb5 pin was read through legal moves) |
| **rests on** | a region holds only because a piece is there (remove it, and the opponent gains) | yes: `resting_on` |
| **answers** | a move ends a plan (the stopper) | yes: in coverage (`coverage`: which move ends which plan) |
| **threatens** | the opponent can gain something in one move (a plan) | yes: the plans |
| **controls** | net pressure on a square: mine only, shared, theirs only | derivable from the pressure maps; not read as such |
| **promotes / advances** | a pawn's path to its promotion square, free or blocked | no |
| **develops** | a piece has left its starting square | no |
| **tempo** | a move that forces an answer (check, threat) gains time | partly: forced mates; checks trigger Stockfish |

## 3. Operators (how the mind owns it)

| Operator | Values | Where it is in Gerundelle |
|---|---|---|
| **Kind of ownership** | held by reading; claimable (taken by an act); potential (owned as a standing prediction); for good; unclaimable | `track_region`, `read_held`, claims, `own_prediction`, `for_good`, `unclaimable` |
| **Level** | held / contested / lost (three levels, the user, 2026-11-13) | `track_region(held, contested)` |
| **Whose** | mine only; mirrored (their loss is my gain); shared | the plans are theirs-to-stop; the bearings mine |
| **Time** | now (read each slice); potential (a move would bring it); kept for good once reached | now: read regions; potential: `potential:`; kept: `for_good` |
| **Weight** | 1; by reach; by what rests on it; by Stockfish (mate distance) | `region_weight`, `resting_on` |
| **Granularity** | per square, per piece, per direction (relative to a piece), per set, one for the board | per square (plans), per piece (bearing), per set (coverage), one (standing) |
| **Felt** | a predicted change is felt against waiting (defense), both sides (gains), weighted | `defense_still`, `defense_gains`, `region_weights` |

## 4. Relations between territories

The relations above are between objects. Territories also stand in relations to each other (the user, 2026-11-18: "some territory is
seen more foundational than others. Meaning, once some territory is acquired, then other territory is built on top"):

| Relation | Meaning | In Gerundelle |
|---|---|---|
| **rests on** | B holds only while a piece stands; B goes when the piece goes | `resting_on` (liens read off the board) |
| **builds on** | B counts (or counts more) only once A is held: A is foundational to B (castled and developed, then a central break; the center, then wing space; my king safe, then an attack on theirs) | not yet: a region's weight given what else is held |

"Builds on" makes the order of acquisition part of a mapping: two players valuing the same territories can build them in a different
order. It is a candidate dimension of style (style/STYLE.md, the gated fit).

## Completeness of the primitives

The primitives are complete when every concept anyone names (COVERAGE.md) is a point or a composition of them. Candidates that are
missing from the tables above, to be tested against COVERAGE.md:
- **Count relations** (more attackers than defenders on a square; the classic "outnumbering"): today only the bearing's present/absent
  reading. Balance's unit potential forces count forces with identity; chess doesn't yet.
- **Sequence relations** (a move, then a reply, then a move: tempo, zwischenzug, zugzwang). The two-move plans and commitments touch it.
- **Symmetry/parity** (opposition in king endgames, colour complexes).
