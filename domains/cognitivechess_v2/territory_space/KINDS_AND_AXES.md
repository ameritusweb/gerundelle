# Kinds of territory, the axes of a mapping, and the mapping as built

## Kinds of territory (how something becomes the mind's)

| Kind | Meaning | Gerundelle mechanism |
|---|---|---|
| **Held by reading** | the world's reading of the board says held, contested or lost; no act claims it | `read_held` prefixes; `track_region` from `give` |
| **Claimable** | the mind makes it its own by an act (a push whose change takes the region), held while its claim stands | the territory register's claims (`Territory.update`); material was claimable at first |
| **Potential** | an effect the mind could bring about, owned as a prediction once one stands; wanted only through an owned prediction | `own_prediction`, `potential:<relative effect>`, `own_candidates` |
| **For good** | once reached, the mind's forever; never given back | `row["for_good"]`; HELD_FOREVER |
| **Unclaimable** | perceived, but no one's territory: no row, no claim, no want | `unclaimable` prefixes |

Two derived notions:
- **Rests on**: a region held only because a piece is there; it goes with the piece (`resting_on`). Not a kind of ownership but a
  dependence between regions (the register's liens, read off the board).
- **Weight**: what a region counts for where the register sums losses and gains (`region_weight`).

## Axes of a mapping

For any candidate concept, a mapping chooses:

1. **Kind**: held by reading / claimable / potential / for good / unclaimable.
2. **Whose**: mine; theirs-to-stop (the opponent's plans: held while they have none); mirrored (their holding it is my loss).
3. **States and levels**: which of its states are held, contested, lost.
4. **Weight**: 1; structural (reach, what rests on it); external (mate distance).
5. **Time**: now; potential; for good.
6. **Granularity**: per square, per piece, per direction relative to a piece, per set, one for the board.
7. **Predicted**: whether moves on offer predict its changes (potential effects), so it is felt and can be wanted.
8. **Foundation**: what it builds on, the territories that must be held before it counts or counts fully (the user, 2026-11-18:
   "once some territory is acquired, then other territory is built on top"). A mapping is then a partial order of territories, not only
   a set.

## The mapping as built (2026-11-18)

| Region | Kind | Whose | Held / contested / lost | Weight | Time | Granularity | Predicted | Ruled |
|---|---|---|---|---|---|---|---|---|
| `plan_piece_<sq>`, `plan_square_<sq>`, `plan_outpost_<sq>` | held by reading | theirs-to-stop | none / stoppable / unstoppable | 1 | now | per square | yes | 2026-11-13 |
| `plan_stalemate` | held by reading | theirs-to-stop | none / stoppable / unstoppable or made | 1 | now | one | yes | 2026-11-17 |
| `cover_<set>` | held by reading | theirs-to-stop | none / covered / uncovered | 1 | now | per set of 2-3 piece plans | yes | 2026-11-17 |
| `<own piece>_bearing` | held by reading | mine | free or pressed / — / hanging | 1 + reach | now | per piece | yes | 2026-11-17 |
| (what rests on a piece) | dependence | mine | goes with the piece when it hangs | its regions' | now | per piece | yes (in effects_after) | 2026-11-17 |
| `standing_<colour>` | for good | mine | up / contested otherwise | 1 | kept once up | one | no | 2026-11-17 |
| `outcome_<colour>` | for good | mine | won / contested otherwise | 1 | kept once won | one | yes (mate) | 2026-11-17 |
| `won_game_<n>` | for good | mine | held | 1 | kept | per game | — | 2026-11-17 |
| `forced_mate_<n>` | for good | mine | held | 1 | kept | per distinct position | yes (new forced mate) | 2026-11-17 |
| `potential:mate+0`, `potential:forced_mate+0_new` | potential, owned from the start | mine | held; lost when a mate in one is passed | 1 | potential | one | — | 2026-11-17 |
| other `potential:<rel>` | potential | mine | owned once a prediction stands | 1 | potential | per relative kind | — | 2026-11-10 |
| pieces (`white_*`, `black_*`) | unclaimable | — | — | — | — | — | — | 2026-11-13 |
| `file_<f>` | unclaimable | — | — | — | — | — | — | (warpchess) |

## Not yet territory (the candidates, COMBINATIONS.md)

center, space, king safety (the king's squares, shelter, escape), development and castling, tempo and the initiative, open files and
diagonals as territory, pawn structure (passed, isolated, doubled, backward, islands, chains), weak squares and holes, piece activity
as territory (not only weight), coordination, the bishop pair, opposition, the square of a pawn, zugzwang, the other draws.
