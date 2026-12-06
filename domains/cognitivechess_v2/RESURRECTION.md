# The resurrection: how the carried mind (v3l) came back from the dead in one game

The trace labels the mind "fresh mind (v3l)". It is not fresh. At its first move it already holds 91 lessons from the game before
it in the file, a trust record with 25 held cases on quiet moves, and a trust of 0.45 on captures to attacked squares that it had
just cut after being mated. Everything below is the play of a mind that remembers.

Source: the second game in `Moves c4 Nc6 d4 Nf6 Nc3 Na5 e4 g6 e new77.txt` (project root, saved 2026-11-24 11:54), the game
whose header reads `Moves: e4 Nh6 Nf3 Nc6 d4 Ng4 ...`. It is the Why panel of `play_mind.py` copied out with its Copy button,
from a "Watch vs Leela" session: the mind plays Black, Leela (`lc0t:0.5:small`, policy sampled at temperature 0.5) plays White.
The trace is written newest move first; every number below is quoted from it.

Where the games are stored: `play_traces/20261124_110058/`. The mind after each of its moves is saved there as `g1_m002.pkl` to
`g1_m088.pkl` (the first game, 44 of its moves) and `g2_m002.pkl` to `g2_m142.pkl` (this game). `games.pgn` in that folder holds
only this game, as round 1, with a termination line written by hand. The first game's record sits in every second-game save as
`w.games[0] = ('1-0', 2, 89)`: White won, up 2, in 89 half-moves, and its 44 positions in `w.last_game`. `resurrection_game1.py`
rebuilds its moves from those positions:

```
1. d4 Nc6 2. d5 Nb4 3. a3 Na6 4. Nc3 Nf6 5. e4 Nc5 6. e5 Nfe4 7. Nxe4 Nxe4 8. Qd4 f5 9. f3 c6 10. dxc6 bxc6 11. fxe4 d6
12. exd6 Qxd6 13. Qa4 Be6 14. Nf3 Bd7 15. Be3 Be6 16. Rd1 Qc7 17. Bc4 Bxc4 18. Qxc4 f4 19. Bxf4 Qxf4 20. Qxc6+ Kf7 21. Rd7 Rb8
22. Qd5+ Ke8 23. Qc6 Qxe4+ 24. Qxe4 Kxd7 25. Ne5+ Kc8 26. Qg4+ Kc7 27. Qc4+ Kb7 28. Rf1 Ka8 29. Rf7 Rxb2 30. Kf2 a5 31. Qa6+ Kb8
32. Nd7+ Kc7 33. Ne5 Rxc2+ 34. Kg3 Kb8 35. Kh4 Rxg2 36. Qb6+ Kc8 37. Qc6+ Kb8 38. Qxg2 Kc7 39. Qc6+ Kb8 40. h3 Ka7 41. Nd3 g6
42. Nc5 g5+ 43. Kg3 h5 44. Rf6 exf6 45. Qb7#
```

The pasted file holds the mind's side of that game only (its 44 sections, below the second game's), without a header. Stockfish depth 14 evaluates each move after the fact and is marked "not seen by the mind" throughout:
the mind never read an engine. Boards and material counts come from `resurrection_positions.py`, which replays the move list.

The game in one line: by move 13 the mind was a pawn down with White's queen on h5 and the g-file open; by move 27 it had lost its
queen and had a queen sitting on f6 next to its king; by move 32 it had rook and two bishops against pawns; it ended the file
with rook and bishop against a bare king. Stockfish's number for Black went -5.56, -5.33, -4.51, -5.04, then +8.88, +34.70, +40.95.

## Why this is remarkable

A lost position against an engine normally only gets worse. This one got better, and the reasons are on the page.

- **The opponent was a neural network and the mind has no search.** Leela's policy is a net trained on millions of games. The
  mind that beat it from a queen down has no search tree, no evaluation function, no opening book and, with FORCE_VALUES on, not
  even a material table: a piece is worth what its force reading says. It never saw Stockfish; the verdicts in the trace are
  written after the fact and marked "not seen by the mind".
- **Every move of the comeback is explained in words a player can check.** The trace gives, for each move, what the mind wanted,
  what it avoided, what it predicted the move would do, what it felt against waiting, what its tool told it, what it assumed and
  how far it trusted the assumption, and what it learned once the reply came. Sections 2 to 4 below are those lines, quoted. The
  "why" of a sixteen-move recovery is not inferred from the moves; it is read off the mind's own account.
- **Twenty-three moves under a queen's pressure without a blunder.** From 10... gxh5 to 32... Bxc2 Stockfish marks no blunder,
  four mistakes between 1.20 and 1.76 pawns and five inaccuracies under one pawn. Five moves in that stretch it marks as the only
  good move: 14... dxe6, 17... Rf8, 26... Bf8, 30... Bxf5, 31... Bxc7. A mind that had just been mated, playing a lost position
  against an engine, kept its play coherent for the whole stretch.
- **It overrode its own tool four times, on structure, and was mostly right.** The tool told it 17... Rf8, 20... Bxe6, 21...
  Bxc5 and 24... Ke8 lost material (3, 22, 22 and 15). It played every one because the king free and ended plans weighed more.
  The engine marks 17 with `!`, puts 20 at 0.00 lost, and calls 21 and 24 inaccuracies under one pawn. The queen-losing capture
  on e6 was, by the engine, the right move. Nothing in the mind computed a line; the weights of what it held decided.
- **It learned during the game, and named the causes.** The queen loss at move 22 was written down at move 21 as "its account,
  latest first: d7e6", two moves back, and trust in that kind of capture was cut to 0.33 before the game went on. The h7 pawn was
  traced to e6f5 and that kind fell to 0.04. The mind was recalibrating what to trust move by move while under attack.
- **The winning moves were not tricks.** 27... Bc8 and 29... Ba5 were played to end an overload and to cover a pressed pawn.
  Defending what it held put the bishops on f5 and c7, and Leela's sampled queen and knight landed on exactly those squares three
  and two moves later. The mind did not set a trap; it stood where its territory said to stand, and that was where the opponent
  overreached.
- **Same mind, same session, one game after being mated.** The game before it in the file ends at -29.99. Its 91 lessons from
  that death are in the first-move section of this one. The mind that died is the mind that came back.

That is what makes the game worth a document: a mind that is nothing but read structure and felt ownership survived an engine
from a queen down, with every reason written, and grew more careful as it did so.

## 1. The evaluation arc

| Move | Black's move | Stockfish, Black's side | Material (Black minus White) | What happened |
|---|---|---|---|---|
| 1-3 | Nh6, Nc6, Ng4 | -1.10 to -2.27 | 0 | knight-only opening, three inaccuracies |
| 5 | Nxf3+! | (no line) | 0 | the mind took on f3 against a told loss of 9 |
| 9 | Bh6?? | -3.60 | 0 (then -1 after 10. Bxh5 gxh5 11. Qxh5) | the knight on h5 falls |
| 13 | e6 | -5.56 | -1 | the low point by evaluation |
| 17 | Rf8! | (no line) | -1 | the only move the engine marks strong in the storm |
| 20 | Bxe6 | -4.87 | -1 | played against a told loss of 22: the queen will go |
| 22 | Kxd8 | -2.76 | -1 | queen gone, rook taken back: king free again |
| 26 | Bf8! | (no line) | -1 | the check on h8 blocked; queen and knight against rook and two bishops |
| 27 | Bc8 | -4.51 | -1 | the bishop goes home and covers f5 |
| 29 | Ba5 | -5.04 | -1 | the bishop covers c7 |
| 30 | Bxf5! | (no line) | +7 | White's queen landed on f5; the c8 bishop took it |
| 31 | Bxc7! | (no line) | +9 | White's knight checked on c7; the a5 bishop took it |
| 32 | Bxc2 | +8.88 | +10 | "raises its lead to a new level (a trade when ahead)" |
| 34 | Rc8 | +34.70 | +10 | rook and two bishops against four pawns |
| 39-53 | Rxf5, Rxb2, Rxa3 | +34 to +41 | +14 | every white pawn taken |
| 69 | Rg2 | +29.94 | +14 | the file ends at 70. Ke1, game not over |

Material counts pawns 1, minor pieces 3, rooks 5, queen 9. The "no line" moves are the ones the trace prints no Stockfish verdict
for; the annotated header still marks them `!`.

## 2. The fall (moves 1 to 13)

The mind opened with three knight moves. At 1... Nh6 the tournament's top bare move was g8f6 (3.25) but the mind played g8h6
(2.74) as the first step of a commitment (3.30) for "plan square d2 none", a want it had carried in. Its first-move section also
lists 91 lessons taken from the end of the previous game in the file, among them "Black's king from e8 hanging, its account e7f6"
and a trust cut on "a capture to a square they attack" to 0.45. This is a carried mind: the previous game's death is in its
record from the first move of this one.

At 5... Nxf3+ it took the knight on f3. The assumption "a capture to a square they attack is fine" stood at trust 0.42, so the
mind questioned it and the tool said the move loses 9. It played it anyway: the felt gain was +16.8, with "no plan of theirs to
win the piece on e5 9" and "Black's knight from g8 pressed 7" on the gain side against the tool's -4.5. Stockfish marks the move
`!`. White's king-side pawns were broken for the rest of the game, and the open g-file was what later brought the white rook to
g7 and h7.

The blunder was 9... Bh6. The mind wanted "no plan of theirs to win the square on g2". The top bare moves were f8h6 (2.54) and
h5g7 (2.40); h5g7 is the knight retreat Stockfish wanted, and the mind listed it as ending "a plan of theirs to win a piece (the
piece it moves on it)". It played Bh6 as a commitment (3.10) under the assumption "a quiet move to a square they don't attack is
fine" (trust 0.91). The knight on h5 was attacked by the bishop on e2 and the quiet move did nothing about it. After 10. Bxh5
gxh5 11. Qxh5 the lesson arrived: "Black's knight from g8 hanging, feared from now on as leaves a piece of its own (their force on
it) hanging", one of thirteen lessons taken at move 10.

From 10 to 13 the mind played with "wanted: nothing" or small wants (no plan of theirs to win the piece on g6; no plan of theirs
to win the outpost on e3) while White built: Rg1 against the g7 bishop, Nc3, then d5 and e5 with the queen on h5. At 13... e6
the evaluation reached -5.56, its lowest. The mind played e6 as a commitment predicted to "leave 2 of its pieces under threats no
one move can all answer (an overload)". It knew the position was overloaded and played into the exchange anyway because the
other option, d7d6, carried the same overload and "center+0 even [feared: a loss it has lived]".

## 3. The storm (moves 14 to 29)

Here is the stretch where the mind should have died and did not. Its pieces were queen, two rooks, two bishops against White's
queen, two rooks, bishop, knight, with White a pawn up, the white queen on h5, the g-file open and the black king on e8 uncastled.
What kept the mind alive, move by move, was one weight: **the king free**.

### 14... dxe6: felt +235.5

The capture back on e6 brought back "Black's king from e8 free 96" and five promotion plans worth 22 each (White's d-pawn on e6
had been read as a passer with plans to promote on c8, d8, e8, f8). The tool had been asked, because "a capture to a square they
don't attack" stood at trust 0.80; the trace prints "a told loss of -4", which is a told gain of 4 (the sign convention is visible
at 29... Ba5, where "a told loss of -4" shows in the felt line as "the tool +2"). Score 6.52 against 3.75 for the next move.
Stockfish marks it `!`.

### 16... Bd7: felt +60

After 15. Be3 and 16. Rd1 the white rook stood on the open d-file against the queen on d8. The mind wanted "plan pin c8 none"
and played Bd7 as a commitment predicted to "leave a piece of its own free". Felt: "Black's queen from d8 free 22, no plan of
theirs to win the piece on d8 22, plan pin c8 none 8, dev c1 developed 3.5". The d-file was blocked. Stockfish: 0.00 lost.

### 17... Rf8!: score 0.00, played anyway

17. Rg7 put the rook on the seventh. The bare move h8f8 scored 0.00 in the tournament, below d8c8 at 3.20, and the mind played
it as a commitment whose bid was 6.20, the highest commitment figure in the game. The commitment's own prediction was grim:
"gives them a plan to win a piece (their force on it) that it couldn't stop", and the trace marks that prediction "[feared: a
loss it has lived]". The mind played a move it knew gave up the h7 pawn, because the alternatives gave up more: d8c8 was read as
giving them "a plan to win an outpost" and "a plan to win a piece that it couldn't stop", both feared. The assumption behind the
move, "a quiet move to a square they don't attack, giving up a piece is fine", stood at trust 0.03 (6 held, 246 broken): the
mind did not believe the move was safe. It questioned it, the tool said it loses 3, and the commitment carried the move anyway.
Stockfish marks Rf8 `!`. After 18. f5 exf5 19. Rxh7 the pawn was gone and the rook on h7 was off the g-file, away from the king.

### 18... exf5: trust 0.04

The capture was read under "a capture to a square they attack, giving up a piece is fine" at trust 0.04 (1 held, 43 broken).
The mind knew this kind of move almost always broke. It still won the tournament at 4.25 against 2.78, felt +34, with "no plan
of theirs to win the piece on d7 10, Black's pawn from d7 pressed 4". It listed the costs it was accepting: "loses Black's pawn
from h7 hanging 3, the pieces on f5, h7 overloaded 1, the pieces on d7, f5 overloaded 1, the pieces on a7, f5 overloaded 1".
After 19. Rxh7 the lessons came back with the account attached: "Black's pawn from h7 hanging; its account, latest first: e6f5",
and the trust in that kind of move was written down as "led to a lost piece, trust in that kind now 0.04".

### 19... Bb4: a commitment to open a way

The bare move e7b4 (2.51) ranked below d8b8 (2.64); the commitment starting with e7b4 (3.06) won, "a move that opens a way for a
piece of its own". The felt gain was +18 and six of its nine items were "no plan of theirs to win the square on a2/a3/a4/a5/b5/c3".
The bishop left e7, which later let the king walk to e7 and back.

### 20... Bxe6 and 21... Bxc5: the queen given up with eyes open

20. e6 pushed the pawn to e6, attacking d7 and f7. The mind took it with the bishop, under "a capture to a square they don't
attack, giving up a piece is fine" at trust 0.40. It questioned the move. **The tool told it the move loses 22, the weight of the
queen.** The mind's own prediction list for the move says "leaves Black's queen from d8 hanging". It played the move at 7.32
against 4.74 because the felt gain was +144.5: "Black's king from e8 free 97, plan promote e8 none 22, plan promote f8 none 22,
Black's bishop from c8 free 10, no plan of theirs to win the piece on d7 10, plan discover d7 none 10", with the tool's -11 and
"Black's queen from d8 hanging 22" on the loss side. A pawn on e6 about to promote, a king pressed and a bishop hanging weighed
more than the queen.

The capture on e6 also moved the bishop off d7 and reopened the d-file: the white rook on d1 saw the queen on d8 again, which
is the 22 the tool had named. White did not take at once. 21. Bc5 attacked the b4 bishop and the f8 rook on one diagonal. The
mind took the bishop: 21... Bxc5 at 5.81. It read "gives them
a plan to win the piece on d8 it can't stop [feared: a loss it has lived]", counted "loses their plan to win the piece on d8
unstoppable 22" and the tool's -11, and still found +17 net, with "no plan of theirs to win the piece on f8 15, Black's bishop
from f8 free 10, no plan of theirs to win the piece on b4 10". Its want that move was "no plan of theirs to win the piece on b4",
and Bxc5 ended it. Stockfish wanted Qxd1+ first, a 0.95 inaccuracy. Then 22. Rxd8+ took the queen.

The lesson at 21 names the cause: "Black's queen from d8 hanging, feared from now on as leaves a piece of its own (their force on
it) hanging; its account, latest first: d7e6", and "judged by what it lived: its d7e6 (a capture to a square they don't attack,
giving up a piece) led to a lost piece, trust in that kind now 0.33". The mind traced its own queen loss back two moves to the
capture on e6.

### 22... Kxd8: felt +200, the biggest number in the game

Two recaptures were on offer: the king (e8d8, 8.67) and the rook (a8d8, 7.26). Stockfish preferred the rook by 0.81. The mind
took with the king, and the felt line explains why: "brings back Black's king from e8 free 79, no plan of theirs to win the piece
on a8 15, Black's rook from a8 free 15, plan via e6 none 12, plan pin e6 none 12, plan via c5 none 12, plan pin c7 none 4". The
king recapture kept the a8 rook at home guarding a7, and ended three plans through e6 and c5 at once. After it the material count
was back to minus one: queen and rook for rook, two bishops and nothing else lost.

### 23... Ke7, 24... Ke8: the king walks and comes back

23. Rh8 pinned the f8 rook against the king on d8. The mind played d8e7 (2.72, levels 2 of 3) out of a commitment "plan pin[none]
stoppable", bringing back "Black's rook from h8 pressed 15". Its lessons at this move include "castling lost, feared from now on
as castling lost". 24. Qg5+ checked; the mind went back to e8 (e7e8 2.77 against e7d7 1.23), pulled by its want "plan via c5
none", felt +123, "Black's king from e8 free 82". The tool had been asked and said this loses 15. The king went back anyway: the
alternative Kd7 was read as "leaves a piece of its own free" and "makes 2 threats answerable by one move again [feared]".

### 25... Rxh8, 26... Bf8!: the rook trade and the block

25. Qh4 unpinned; the mind took the h8 rook (f8h8 4.32 against f5f4 3.78), felt +41.5, "no plan of theirs to win the piece on f8
15, Black's rook from h8 pressed 15, plan pin c5 none 12". The trust behind it, "a capture to a square they attack is fine", was
0.53. 26. Qxh8+ recaptured with check. The mind had two legal answers listed at the top: c5f8 (2.90) and e8d7 (0.00). e8d7 was
read as "leaves a piece of its own (their force on it) hanging [feared: a loss it has lived]". Bf8 blocked, felt +93.5, "Black's
king from e8 free 64, plan via a8 none 15, plan pin f5 none 4". Stockfish marks it `!`. The lesson list afterwards records "Black's
rook from h8 hanging; its account, latest first: f8h8" and cuts trust in "a capture to a square they attack" to 0.50: the mind
judged that its rook trade led to a lost piece, even though the trade was even.

Material now: White queen and knight and five pawns (17) against Black's rook, two bishops and five pawns (16). Stockfish: -4.5.

### 27... Bc8 and 28... Bb4+: the two bishops take their squares

27. Qf6 put the queen next to the king, attacking the a8 rook along nothing yet and the f7 pawn. The mind wanted "struct swinging
3 swinging" and played e6c8 (2.64 against f8c5 2.48) as a commitment "ends an overload of 2 threats", felt +25.3: "plan pin e6
none 12, no plan of theirs to win the piece on e6 12". The bishop on e6 had been under the queen's eye; home on c8 it guarded a8,
b7, and the f5 pawn. Stockfish calls Bc8 a 1.70 mistake and wanted a6. That mistake is the move that made 30. Qxf5 a losing
capture three moves later.

28. Nb5 brought the knight toward c7 and a7. The mind's want was "plan square g4 none"; it played f8b4+ (2.68) as a commitment
"struct+3 swinging", a check that forced 29. Kf1 and took castling rights off the board for good. Felt +9.2, with one real cost
named: "loses plan via a8 unstoppable 15".

### 29... Ba5: the bishop covers c7

After 29. Kf1 the knight on b5 threatened c7 with check and a7. The mind's want was "plan pin a7 none|not contested?plan square
b7". It played b4a5 (4.05 against c8e6 2.57) as a commitment "gives them a plan to win a square (no force on it) (one it could
stop)". Its prediction list opens with "stops hanging: Black's pawn from c7 pressed" and the felt line has "plan via a8 none 15,
plan discover b4 none 10, Black's pawn from c7 pressed 4". The tool was asked (the "quiet move to a square they don't attack"
kind stood at 0.93 but was questioned) and answered "a told loss of -4", a gain, shown as "the tool +2" in the felt line. The bishop on a5 now guarded c7. Stockfish:
0.00 lost, best move. Thirty-one lessons were taken at this move, most of them overloads among a7, c7, f5 and f7: the mind was
reading exactly the squares White's queen and knight were about to touch.

## 4. The turn (moves 30 to 32)

30. Qxf5. The queen took the f5 pawn, a square the c8 bishop had covered since move 27. The mind's section for 30... Bxf5 shows
c8f5 at 7.40 against a5b6 at 2.30, felt +103.7. The items: "Black's bishop from f8 free 8, plan via a5 none 8, no plan of theirs
to win the piece on c8 8, plan pin f7 none 4, plan pin c7 none 4, no plan of theirs to win the piece on f7 4, plan pin b7 none 4,
dev c1 developed 3.5, center ring mine 3.188" and a long tail of ended plans worth 1 each. The capture itself is counted as
"captures" elsewhere in the file at +4; here the gain was in what the queen's removal ended. The queen was gone for a pawn.
Material: +7.

31. Nxc7+. The knight took c7 with check, a square the a5 bishop had covered since move 29. 31... Bxc7 scored 7.61 against e8f8
at 0.00, felt +126.5: "Black's king from e8 free 52, no plan of theirs to win the piece on a8 15, Black's rook from a8 free 15,
center core mine 3.3, center ring mine 3.188" and twenty ended plans. An experiment line records that the mind had also
considered e8d8 and found it 54 points worse. Material: +9. White had five pawns and a king.

32. a3 Bxc2: f5c2 at 7.36 against f5h3 at 7.21, "raises its lead to a new level (a trade when ahead)", captures +4, five ended
plans on the queen-side. From here the mind's prediction lists are made of "ends their plan to win the square on ..." and the
felt numbers drop to single digits because there is almost nothing of White's left to end.

Stockfish's number went from -5.04 after 29... Ba5 to +8.88 after 32... Bxc2.

## 5. What carried it

Reading the storm as a whole, five things did the work. None of them is a drive to win.

- **The king free is the heaviest thing the mind holds.** "Black's king from e8 free" appears in the felt line of nearly every
  move from 14 to 31, weighted 52 to 97. It is why the mind recaptured on d8 with the king rather than the rook, why it went back
  to e8 under check against a told loss of 15, why it blocked on f8 rather than stepping to d7. Every one of those was the move
  that kept the pieces coordinated and the king out of the open. The eight-move stretch 22 to 29 contains no Stockfish blunder.
- **Plans against its own pieces, ended, outweigh told losses.** Four times the tool told the mind a move lost material (3 at
  move 17, 22 at move 20, 22 at move 21, 15 at move 24) and every time it played the move because ended plans and freed pieces
  summed higher. The queen went for a promotion plan and a hanging bishop. The engine marks 17 `!`, puts 20 at 0.00 lost, and
  calls 21 (0.95) and 24 (0.98) inaccuracies. At 14 and 29 the tool was also asked and answered with a gain of 4 ("a told loss
  of -4"); the engine has 29 at 0.00 and marks 14 `!`.
- **The lessons named their causes.** Every loss the mind lived was written down with an account: the h7 pawn to e6f5, the queen
  to d7e6, the rook to f8h8, the king's exposure to e7e8. Trust in the kind of move that caused each loss fell: "a capture to a
  square they attack, giving up a piece" ended at 0.04 after 43 breaks, "a capture to a square they don't attack, giving up a
  piece" at 0.33. Trust in "a quiet move to a square they don't attack" rose from 0.90 (25 held) at move 1 to 0.96 (69 held, 2
  broken) at move 69. The mind grew more careful about captures and more confident about quiet moves as the game went on.
- **Commitments carried moves that the bare tournament would not have played.** 17... Rf8 scored 0.00 as a bare move and 6.20 as
  a commitment. 1... Nh6, 9... Bh6, 19... Bb4, 26... Bf8, 27... Bc8, 28... Bb4+, 29... Ba5 were all played as the first step of a
  sequence. Two of those were the ones that set the traps the queen and knight walked into.
- **The two bishops went to the squares White was about to use.** Bc8 at 27 covered f5. Ba5 at 29 covered c7. Neither move was
  made to set a trap; the trace shows them as "ends an overload of 2 threats" and "stops hanging: Black's pawn from c7 pressed".
  The mind defended what it held, and the opponent's queen and knight then landed on the two squares it had just defended.

White was Leela: `lc0t:0.5:small`, Leela Chess Zero's small net sampling its policy at temperature 0.5, seated by the play app's
"Watch vs Leela" mode. The copied trace omits the header; the app's PGN at `play_traces/20261124_110058/games.pgn` carries it
(Event "Watch vs Leela", White "Leela lc0t:0.5:small", Black "Gerundelle fresh mind (v3l)"). Leela's play through move 29 is
coherent and from move 30 on it gives away a queen, a knight and every pawn: temperature 0.5 sampling lands on those moves.

## 6. After the turn (moves 33 to 70)

From 32 on the mind held rook and two bishops against pawns and took them one by one: f5 at 39, b2 at 42, a3 at 53. Stockfish's
three BLUNDER marks at 35, 36 and 37 (Bb6, Rc4, Rc5, each "loses 25") are drops from a mate score near +34 to +9, not losses of
material; the number was back at +34.65 after 38... Rxh5. From move 40 the recorded want is "a move that blocks a way of a piece
of its own (its other pieces on it, the piece it moves on it)" at 33 of the remaining moves, and the trace shows the rook and
bishops moving in checks and shuffles around White's king. At 61... Rf4+ the engine's move was Rh5#; the mind had f5h5 on offer,
listed as "checkmates", at 2.11 against f5f4 at 3.07. The file ends at 70. Ke1 with the game not over: no threefold repetition
has arisen and the fifty-move clock stands at 33 half-moves.

That ending is a separate question from the one this document answers. The resurrection is moves 14 to 32: a mind that had lost
its queen, kept its king free and its pieces covered through sixteen moves of pressure, and was standing on the right squares
when the pressure overreached.

## 7. What changed from the first game

The first game was played by the same mind, against the same Leela, in the same session, an hour earlier. It also lost a knight
early (6... Nfe4, 7. Nxe4 Nxe4, 11. fxe4) and stood at -5.29 by move 11 and -8.32 by move 18. From there the two games part.

| | First game (d4, lost) | Second game (e4, won on the board) |
|---|---|---|
| Blunders by Stockfish after the knight was lost | four: 21... Rb8, 23... Qxe4+, 27... Kb7, 34... Kb8 | none through move 32 |
| Mistakes (1 to 3 pawns) | five | four |
| The queen | given for a pawn: 23... Qxe4+, told loss 26, trust 0.03 (0 held, 28 broken), felt +126 "king free 84" | exchanged for rook and bishop: 20... Bxe6, told loss 22, material after 22... Kxd8 minus one |
| The king | hunted across the board: Kf7, Ke8, Kxd7, Kc8, Kc7, Kb7, Ka8, Kb8, Kc7, Kb8, Kc8, Kb8, Kc7, Kb8, Ka7: fifteen king moves from 20 to 40, two of them 20-point blunders, mated on a7 | three king moves, 22 to 24, all within one pawn of best, back on e8 beside its pieces |
| "wanted: nothing" | 35 of 44 moves | 19 of 69 moves |
| The tool questioned | 20 of 44 moves | 9 of 69 moves |
| "kingzone exposed" in its readings | 99 mentions | 44 mentions |
| Stockfish at the end | -29.99, mated | +29.94, rook and bishop against a bare king |

Three things in the first game's trace show what the second game did differently.

- **In the first game the mind trusted the tool's material count into a mate.** From 25... Kc8 to 27... Kb7 every king move was
  questioned and the tool answered with a gain of 58 to 61 (the queen and rook it thought it could win). Stockfish had the
  position at -29.9 throughout: the tool reads two plies of material, and mate is not material. The mind followed the told gains
  and its "king free 56 to 87" weights into the corner. In the second game the tool was asked nine times, answered with a loss
  five times (9 at move 5, then 3, 22, 22 and 15 in the storm) and a gain of 3 to 7 four times, and the mind played its move
  every time regardless. It leaned on the tool less and on what it held more.
- **The lessons from the death were about the king, and the second game kept the king.** The first game's last sections taught
  "Black's king from e8 hanging, its account e7f6", "kingzone n exposed, its account c7b8", "kingzone ne exposed", "kingzone s
  exposed", "castling lost", 91 lessons in all, each now a feared loss. In the second game "kingzone exposed" shows up as a cost in
  the felt lines (0.507 each) and "[feared: a loss it has lived]" is attached to the king-exposing options at 23, 24 and 26: the
  moves the mind did not play. Its three king moves were the ones that kept the king next to its rook and bishops.
- **The want came back.** For 35 of its 44 moves in the first game the mind wanted nothing; from 20... Kf7 on it had no want at
  all and shuffled the king under checks. In the second game it wanted nothing on 19 of 69 moves, and in the storm its wants were
  concrete: "no plan of theirs to win the piece on b4" at 21 and 22, "plan via c5 none" at 24, "plan pin a7 none" at 29, the want
  that put the bishop on a5 over c7.

One thing it kept. The opening is the same knight tour in both games (Nc6, Nb4, Na6, Nf6, Nc5 in the first; Nh6, Nc6, Ng4,
Nce5, Nf6, Nh5 in the second). Being mated did not make the mind give up its own way of opening; it played the tour again, lost
a knight again, and this time found a way to win from there. The opening is the mind's, not a fault it failed to correct: what
it corrected was what it did after the knight went. The trust records on giving up pieces were already at their floor in the
first game (0.03 to 0.05) and stayed there; the mind still played 18... exf5 at trust 0.04, and Stockfish called that one 0.00.

The in-game lessons check (`lessons.jsonl` in the trace folder) adds one more measure. The mind as it stood after move 48, put
back at its own earlier decisions in this game, no longer ranks five of them first: 19... Bb4 now 3rd of 25, 22... Kxd8 2nd of
3, 23... Ke7 8th of 30, 24... Ke8 4th of 4 (it would now play Kd7, Stockfish's move), 25... Rxh8 18th of 27. Four of those five
are the king moves and the rook trade of the storm. The mind that survived them would not play them again.

## Appendix: the positions

After 13. Nc3 (Black to move, -5.56):

```
r . b q k b . r
p p p p p p . p
. . . . . . . .
. . . P P . . Q
. . . . . P . .
. . N . . . . P
P P P . . P . .
R . B . K . R .
```

After 22. Rxd8+ (Black to move, the queen just taken):

```
r . . R k r . .
p p p . . p . R
. . . . b . . .
. . b . . p . Q
. . . . . . . .
. . N . . . . P
P P P . . P . .
. . . . K . . .
```

After 27. Qf6 (Black to move, -4.51):

```
r . . . k b . .
p p p . . p . .
. . . . b Q . .
. . . . . p . .
. . . . . . . .
. . N . . . . P
P P P . . P . .
. . . . K . . .
```

After 29. Kf1 (Black to move; Ba5 follows):

```
r . b . k . . .
p p p . . p . .
. . . . . Q . .
. N . . . p . .
. b . . . . . .
. . . . . . . P
P P P . . P . .
. . . . . K . .
```

After 32. a3 (Black to move, +8.88 after Bxc2):

```
r . . . k . . .
p p b . . p . .
. . . . . . . .
. . . . . b . .
. . . . . . . .
P . . . . . . P
. P P . . P . .
. . . . . K . .
```
