"""The opponent's plans, and which the mind can thwart (PLAN.md step 2; the user, 2026-11-13: territory is "being able to 'thwart' the
hypothetical plans of the opponent"; "a plan is a gain of a piece, a square, or an outpost").

Read by the board's own physics, the Warp world's pressure (warpworld.WarpWorld.pressure: the squares a side's legal moves would press,
flips included). `me` is the mind's colour, `them` the opponent's. A gain, named by kind and square:
  ("piece", t)    one of my pieces, on t, taken
  ("square", s)   a safe landing on s (one of theirs lands there and I couldn't take it at once), or more pressure than mine on s, newly
                  (the user: "a safe landing or more pressure than the opponent has on it")
  ("outpost", s)  a safe landing on s that is also defended by another of theirs, or that no move of mine could press (the user: both)
Plans (the user: "one or two"; and "read it", the mind's reply between):
  one-move   a gain one of their moves makes now
  two-move   a gain they can make in two moves whatever I reply between: some first move of theirs such that after every reply of mine,
             some second move of theirs makes it (and not already a one-move plan)
Thwartable: I have a move now after which it is no longer a plan of either kind. The mind holds the thwartable plans (the user).

Relevance (the user: "two-move plans shouldn't be that costly if it uses only relevant moves"): a single gain is checked directly
(`there`: only their moves that land on its square, or for a lead, the pressure on it); replies are searched until one refutes it; my
moves until one thwarts it, moves touching its square first. What my pieces could press after one move is read once per position for
every square. Positions are memoized by the engine's hash. A two-move plan's candidates are what their second move would gain if I
passed; a gain my every move would create for them and a pass wouldn't isn't seen (my reading; check_plans.py measures it).
(First version, plans.py.v1: every reply recomputed every gain, and the check never finished its first position.)
"""
from rustboard import KING, WarpMove, flip_square, square_file, square_rank  # noqa: F401
from warpworld import rehash

BLACK, WHITE = False, True


def legal(b):
    """b's legal moves (the Rust board's, rustboard.py; check_rust_board.py: the same moves as the Python board's, in another order:
    every reading here is a set or a search for any one, so which move is named first can differ)."""
    return list(b.legal_moves)


def turned(board, colour):
    """The board with `colour` to move. The en passant square goes only when the turn changes (it belongs to the side to move; first it
    always went, and a move read off the real board's legal moves, an en passant capture, was played on the turned board as a plain
    pawn move with the captured pawn left standing: cognitivechess_v2's league, exf6 e.p. read in White's move predictions, the board
    handed to Stockfish illegal, Black's f5 pawn checking White's king with Black to move, and Stockfish crashed;
    trace_stockfish_crash2.py, 2026-11-17)."""
    b = board.copy()
    changed = False
    if b.turn != colour:
        b.turn = colour
        changed = True
        if b.en_passant != -1:
            b.en_passant = -1
    if changed:
        rehash(b)
    return b


def _after(board, move):
    c = board.copy()
    c.push(move)
    return c


def moves(board, colour, memo):
    """(the board with colour to move, its legal moves), memoized."""
    key = ("moves", board.zobrist_hash(), board.turn, colour)
    if key not in memo:
        b = turned(board, colour)
        kings = {board.colors[sq] for sq in range(len(board.pieces)) if board.pieces[sq] == KING}   # (read off the pieces: the Python
        if len(kings) < 2:        # board's own _king_sq can be stale after a king is taken; one search saw White's at 82 with none there)
            memo[key] = (b, [])   # a king taken: the game is over, so a line stops there (the user, 2026-11-13, "Stop at a king capture");
            return memo[key]      # the capture is read as a gain, nothing after it. First the search went on, and the Python board read a
            # kingless side's legality off wrapped-around squares
        memo[key] = (b, legal(b))
    return memo[key]


def mate_in(board, me, n, memo):
    """The tool's mate search (the user, 2026-11-24: "I thought it was supposed to use minimax"): an AND-OR search over the real rules
    for a forced mate within n of my moves — some move of mine after which they have no move and are in check (a mate; no move and not in
    check is stalemate, no mate), or, n > 1, after which every reply of theirs leaves a mate within n - 1. Checks first (heuristic inside
    the tool); each branch stops as soon as its answer is known; positions kept in the memo (the tool's table). -> my first move, or None."""
    them = not me
    key = ("mate", board.zobrist_hash(), board.turn, me, n)
    if key in memo:
        return memo[key]
    b, ms = moves(board, me, memo)
    afters = [(m, _after(b, m)) for m in ms]
    afters.sort(key=lambda x: (not x[1].is_in_check(them), x[0].uci()))   # (checks first, then the board's order by name: deterministic)
    found = None
    for m, c in afters:
        rb, rs = moves(c, them, memo)
        if not rs:
            if c.is_in_check(them):
                found = m
                break
            continue   # (stalemate: a draw, no mate)
        if n > 1 and all(mate_in(_after(rb, r), me, n - 1, memo) is not None for r in rs):
            found = m
            break
    memo[key] = found
    return found


def mate_tree(board, me, n, memo, out=None):
    """The whole mating line as the tool holds it (the user, 2026-11-24: "it shouldn't have to keep asking"): for every position on the
    way to the mate — my move there, after each reply of theirs — the move mate_in finds, shortest first. -> {board hash (me to move):
    my move's uci}, empty if no mate within n."""
    out = {} if out is None else out
    b = turned(board, me)
    found = mate_first(b, me, n, memo)
    if found is None:
        return out
    m, k = found
    out[b.zobrist_hash()] = m.uci()
    rb, rs = moves(_after(b, m), not me, memo)
    for r in rs:
        mate_tree(_after(rb, r), me, k - 1, memo, out)
    return out


def mate_first(board, me, n, memo):
    """The shortest forced mate within n of my moves (mate_in, deepening 1..n). -> (my first move, in how many) or None."""
    for k in range(1, n + 1):
        m = mate_in(board, me, k, memo)
        if m is not None:
            return m, k
    return None


def press(board, colour, memo):
    """square -> the squares a colour's pieces press it from (warpworld.WarpWorld.pressure, on any board). Read by the Rust board
    (press_map, 2026-11-14: press_py's reading, which took most of a slice's time; check_rustboard.py checks they agree)."""
    key = ("press", board.zobrist_hash(), colour)
    if key not in memo:
        memo[key] = board.press_map(colour)
    return memo[key]


def press_py(board, colour, memo):
    """press, read in Python (as before the Rust board's press_map)."""
    key = ("press_py", board.zobrist_hash(), colour)
    if key in memo:
        return memo[key]
    b, ms = moves(board, colour, memo)
    out = {}
    for m in ms:
        kind = b.pieces[m.from_square]
        d_file, d_rank = abs(square_file(m.from_square) - square_file(m.to_square)), abs(square_rank(m.from_square) - square_rank(m.to_square))
        if kind == 1 and d_file == 0:
            continue
        if kind in (6, 7) and (d_file == 2 or d_rank == 2) and (d_file == 0 or d_rank == 0):
            continue
        out.setdefault(m.final_square, set()).add(m.from_square)
    memo[key] = out
    return out


def reach(board, me, memo):
    """Every square some move of mine (me to move) would leave pressed by me: what 'could press' reads, once per position. Read by
    the Rust board (reach, 2026-11-14; reach_py is the Python reading, check_rustboard.py checks they agree)."""
    key = ("reach", board.zobrist_hash(), me)
    if key not in memo:
        memo[key] = board.reach(me)
    return memo[key]


def reach_py(board, me, memo):
    """reach, read in Python (as before the Rust board's reach)."""
    key = ("reach_py", board.zobrist_hash(), me)
    if key not in memo:
        b, ms = moves(board, me, memo)
        out = set()
        for x in ms:
            out |= set(press_py(_after(b, x), me, memo))
        memo[key] = out
    return memo[key]


def pieces_of(board, colour):
    if hasattr(board, "squares_of"):   # (the Rust board's own count: the same squares, without the arrays fetched; 2026-11-25)
        return board.squares_of(colour)
    return {sq for sq in range(len(board.pieces)) if board.pieces[sq] and board.colors[sq] == colour}


def landed(before, after, colour):
    return {sq for sq in range(len(after.pieces)) if after.pieces[sq] and after.colors[sq] == colour
            and (before.pieces[sq], before.colors[sq]) != (after.pieces[sq], after.colors[sq])}


def _winners(board, pressers):
    """The pressers that can win a square: all of them, or with KING_NO_SQUARE all but the king (the user, 2026-11-24: "the king can't
    win a square, isn't that obvious???")."""
    if not KING_NO_SQUARE:
        return len(pressers)
    return sum(1 for q in pressers if board.pieces[q] != 6)


def leads(board, them, me, sq, memo):
    h = board.zobrist_hash()
    if hasattr(board, "leads_on") and (("press", h, them) not in memo or ("press", h, me) not in memo):
        return board.leads_on(sq, them, me, KING_NO_SQUARE)   # (the Rust board's count on the one square: a board not read whole
        #   yet, as there's after each move; the same answer, check_leads_on in traces; 2026-11-24, 60,000 calls a decision)
    pt, pm = press(board, them, memo), press(board, me, memo)
    return _winners(board, pt.get(sq, ())) > len(pm.get(sq, ()))


def gains(before, after, them, me, memo):
    """What their move from `before` to `after` gained."""
    out = set()
    chk_ = after.is_in_check(me) and not (OWN_CHECK_ONLY and before.is_in_check(me))   # (a check standing before their move isn't
    #   theirs to give: OWN_CHECK_ONLY; the user, 2026-11-25 — at 23..., in check from Nxf6+, every White move read as a check: 24 "line"
    #   plans on a1, b1, h2..., tempo and via plans with them)
    for t in pieces_of(before, me) - pieces_of(after, me):
        if PLANS_THAT_WIN and after.pieces[t] and after.is_attacked_by(t, me) and weigh(after, t) >= weigh(before, t):
            continue   # (a defended piece taken by one worth as much or more: I take back, no win — PLANS_THAT_WIN; 2026-11-25, Qxf6
            #            read as a plan to win the f6 knight, g7 and the queen defending it)
        out.add(("piece", t))
    pm, pt = press(after, me, memo), press(after, them, memo)
    for s in landed(before, after, them):
        if KING_NO_SQUARE and after.pieces[s] == 6:
            continue   # (their king landing safely wins no square, nor an outpost: KING_NO_SQUARE)
        if s not in pm:
            out.add(("square", s))
            if s in pt or s not in reach(after, me, memo):
                out.add(("outpost", s))
    for s in pt:
        if _winners(after, pt[s]) > len(pm.get(s, ())) and not leads(before, them, me, s, memo):
            out.add(("square", s))
    if PIN_READ:   # their promotion is theirs too (the rules' conditions are territory): a pawn of theirs reaching the last rank
        for s in landed(before, after, them):   # (2026-11-21: 53. Rxb1?? axb1=Q+ read as a rook for a rook, the new queen nowhere)
            if before.pieces[s] != after.pieces[s] and after.pieces[s] not in (0, 1) and square_rank(s) in (0, 7) and                     any(before.pieces[q] == 1 and before.colors[q] == them and after.pieces[q] == 0 for q in range(len(before.pieces))):
                out.add(("promote", s))
    if PROMOTE_TWO:   # their pawn brought to where it promotes on their next move: their promotion plan, two moves out (2026-11-23,
        for s in landed(before, after, them):   # 19...c5 with White's pawn on f6, f7 and f8=Q next, read as nothing)
            if after.pieces[s] == 1:
                for q in promotions(after, them, memo, frm=s):
                    out.add(("promote", q))
    if ENABLE_PROMOTE:   # their forcing move after which a promotion is on offer whatever I answer
        took_ = pieces_of(before, me) - pieces_of(after, me)
        cap_ = next(iter(took_)) if took_ else None
        if chk_ or cap_ is not None:
            had = promotions(before, them, memo)   # (not one on offer already: that one is read as it is)
            for q in enabled_promotions(after, them, me, memo, None if chk_ else cap_) - had:
                out.add(("promote", q))
    if PIN_READ:   # their move pins a piece of mine (a force through it to more behind): named by the pinned piece's square
        had = pinned(before, them, me)
        had_x = xrayed(before, them, me)
        for s in landed(before, after, them):
            if PLANS_THAT_WIN and _lost_on(after, s, me, memo):
                continue   # (a pinning piece I simply take: no pin — PLANS_THAT_WIN; 2026-11-25, Qg5 "pinning" f6, the h6 bishop on g5)
            for q in pins_from(after, s, me) - had:
                if PIN_THAT_WINS:
                    bk = _behind(after, s, q)
                    if bk is not None and after.pieces[bk] != 6 and after.is_attacked_by(bk, me) and weigh(after, bk) <= weigh(after, s):
                        continue   # (the piece behind defended and worth no more than the pinner: the front piece moves and they only
                        #            trade — PIN_THAT_WINS; the user, 2026-11-25: at 18..., Rd1 "pinning" the d7 bishop to the d8 rook,
                        #            the king defending it, felt 10 to 34 for every bishop move ending it)
                out.add(("pin", q))
            for q in xrays_from(after, s, me, them) - had_x:   # a discovered attack set up: a line piece of theirs lands behind one of
                if DISCOVER_THAT_WINS and after.pieces[q] != 6 and after.is_attacked_by(q, me) and weigh(after, q) <= weigh(after, s):
                    continue   # (a defended piece of mine worth no more than the line piece: the attack it uncovers is a trade, not a
                    #            win — DISCOVER_THAT_WINS; the user, 2026-11-25: at 16..., Rd1 behind the d4 bishop onto the d8 rook, the
                    #            king defending, read as a plan to win the rook, 15, and every rook move felt as ending it)
                out.add(("discover", q))                       # their own, aimed at mine (…Re8 behind the e5 knight onto the queen)
    if ENABLE_READ:   # their forcing move enables a plan: a piece of mine they can take after every answer, which they could not take
        took = pieces_of(before, me) - pieces_of(after, me)   # before it (2026-11-22: 19. Qc2 allowed ...Nf3+, the g1 rook); forcing: a
        cap = next(iter(took)) if took else None               # check, or a capture I answer by recapturing
        if chk_ or cap is not None:
            before_takes = {t for t in pieces_of(before, me)
                            if press(before, them, memo).get(t) and not press(before, me, memo).get(t)}
            for t in enabled(after, them, me, memo, None if chk_ else cap) - before_takes:
                out.add(("via", t))
    if LINE_READ and chk_:   # their check after which every answer loses something (line_loss)
        loss = line_loss(after, them, me, memo)
        if loss is not None:
            for s in landed(before, after, them):
                out.add(("line", s))
                memo[("line_loss", s)] = loss
    if TEMPO_READ:   # their move gains a tempo on a piece of mine: not a capture, it attacks one undefended or worth more than the
        mover_sq = [s for s in landed(before, after, them) if after.pieces[s] and after.pieces[s] != 6]   # attacker, or it gives check.
        if not (pieces_of(before, me) - pieces_of(after, me)):   # Named by the square their move lands on: each way to gain the tempo its
            tempo_ = chk_                         # own plan, so the free moves are counted, not only the piece they hit
            hit_ = set()   # (TEMPO_BY_PIECE: the pieces of mine their move hits, the plan named by each — one plan a piece)
            if tempo_:
                k_ = next((q for q in range(64) if after.pieces[q] == 6 and after.colors[q] == me), None)
                if k_ is not None:
                    hit_.add(k_)
            if not tempo_ or TEMPO_BY_PIECE:                       # (the user, 2026-11-25, "fix the tempo slider": after 14...Qa4, five)
                pt_ = press(after, them, memo)
                pb_ = press(before, them, memo)
                for s in mover_sq:
                    if TEMPO_SAFE and _lost_on(after, s, me, memo):
                        continue   # (a piece of theirs I simply take where it lands gains no tempo: I take it first — TEMPO_SAFE; the
                        #            user, 2026-11-25: after 15...f6, Ne5 read as still hitting the g4 bishop, the knight lost to fxe5)
                    for t in pieces_of(after, me):
                        if after.pieces[t] == 6 or s not in pt_.get(t, ()):
                            continue
                        if pb_.get(t):
                            continue   # (a piece they could already take: that is a capture of theirs, not a free move — after 14...Qxe3,
                            #            fxe3 takes the queen; no tempo on it)
                        if not after.is_attacked_by(t, me) or weigh(after, t) > weigh(after, s):
                            tempo_ = True
                            hit_.add(t)
                            if not TEMPO_BY_PIECE:
                                break
                    if tempo_ and not TEMPO_BY_PIECE:
                        break
            if tempo_ and TEMPO_BY_PIECE:
                for t in hit_:   # (named by the piece it hits: Nc3, Bd3, Be2 and Qg4 all hitting the e4 knight are one plan, not four —
                    out.add(("tempo", t))   #  TEMPO_BY_PIECE; the user, 2026-11-26: g3 3...d5 "ended" four, +42, the knight still trapped)
            elif tempo_:
                for s in mover_sq:
                    out.add(("tempo", s))
    if FORK_READ:   # their move forks pieces of mine: named by the square the forking piece lands on (2026-11-22: 19. Qc2 allowed ...Nf3+,
        for s in landed(before, after, them):   # king e1 and rook g1, and no plan of theirs named it)
            if fork_targets(after, s, them, me, memo):
                out.add(("fork", s))
    return out


PIN_READ = False   # (the user, 2026-11-21: pins "from the force structure"; an arm's "plans.PIN_READ")
FORK_READ = False   # (their forks, from the force structure: the user, 2026-11-22, "yes, build it"; an arm's "plans.FORK_READ";
#                       replaced by ENABLE_READ the same day, the fork named by hand)
ENABLE_READ = False   # (plans their move enables, from the force structure: the user, 2026-11-22; an arm's "plans.ENABLE_READ")


KING_NO_SQUARE = False   # (the king's landing or pressure wins no square or outpost: the user, 2026-11-24, "the king can't win a square,
#   isn't that obvious???" — a lone king's walk read as plans to win squares; Be4 felt +5 for taking five of them)
PROMOTE_TWO = False   # (their promotion two moves out: a pawn their move brings to where it promotes next; the user, 2026-11-23, "both")
ENABLE_PROMOTE = False   # (their forcing move after which a promotion is on offer whatever I answer; the user, 2026-11-23, "both")


def promotions(board, them, memo, frm=None):
    """The squares their pawns can promote on in one move (them to move on `board`), from `frm` only if given."""
    b, ms = moves(board, them, memo)
    return {m.final_square for m in ms if b.pieces[m.from_square] == 1 and square_rank(m.final_square) in (0, 7)
            and (frm is None or m.from_square == frm)}


def enabled_promotions(after, them, me, memo, cap_sq=None):
    """With their forcing move just made (me in check on `after`, or a capture of theirs), the promotion squares on offer to them after
    every answer I have (ENABLE_PROMOTE; 2026-11-23, 26...Nxc1 allowed 27. Nxe6+ dxe6 28. f8=Q+, the knight on f8 stepping off the
    promotion square with check)."""
    key = ("enabled_promo", after.zobrist_hash(), them, cap_sq)
    if key in memo:
        return memo[key]
    b, ms_ = moves(after, me, memo)
    if after.is_in_check(me):
        replies = ms_
    elif cap_sq is not None:
        replies = ms_ if ENABLE_DECLINE else [r for r in ms_ if r.final_square == cap_sq]
    else:
        replies = []
    out = None
    for r in replies:
        p_ = promotions(_after(b, r), them, memo)
        out = p_ if out is None else out & p_
        if not out:
            break
    memo[key] = out or set()
    return memo[key]


OWN_CHECK_ONLY = False   # (their check: one their move gives, not one standing before it; 2026-11-25)
ENABLE_NET = False   # (a reply to their forcing move that takes a piece worth as much as the target keeps it: a trade; 2026-11-25)
ENABLE_DECLINE = False   # (a capture of theirs is answered by any move, not only recaptures; 2026-11-23)
ENABLE_DEFENDED = False   # (a chain's capture counts only if it wins: the piece undefended or taken by a cheaper one; 2026-11-23)
PLANS_THAT_WIN = False   # (their plans only where they win: a piece plan only if the capture wins — undefended, or taken by a cheaper
#   piece — and a pin only if the pinning piece isn't simply lost on its square; the user, 2026-11-25, "yes": the f6 knight's plans at
#   31..., Qxf6 into gxf6 and Qg5 into Bxg5, moved it back twice)


def _lost_on(board, sq, me, memo):
    """Whether their piece on sq is simply mine to take: pressed by a piece of mine, and undefended or worth more than my cheapest taker."""
    mine = press(board, me, memo).get(sq)
    if not mine:
        return False
    if not board.is_attacked_by(sq, not me):
        return True
    return min(weigh(board, q) for q in mine) < weigh(board, sq)


TEMPO_READ = False   # (their plan to gain a tempo on a piece of mine: a move, not a capture, attacking it undefended or by a cheaper
#   piece, or giving check — a free move for them; the user, 2026-11-25: after 14...Qa4, five of White's moves hit the queen)
PIN_THAT_WINS = False   # (their pin only where it wins: the piece behind undefended, worth more than the pinner, or my king)
TEMPO_BY_PIECE = False   # (their tempo plans named by the piece of mine they hit, one plan a piece; 2026-11-26)
DISCOVER_THAT_WINS = False   # (their discovered attack only where it wins: the target undefended or worth more than the line piece)
TEMPO_SAFE = False   # (their tempo plan only where the piece that gains it isn't simply mine to take where it lands; 2026-11-25)
LINE_READ = False   # (their forcing line: a check after which every answer I have loses something, not necessarily the same thing — a
#   fork spread over a sequence; weighed by the least an answer loses, a shelter pawn with the king-zone squares its loss exposes. The
#   user, 2026-11-25, "YES": 25...Rxh4 let 26. Bd3+, g6 forced — Kh8 and Kg8 lose the rook — then 27. Bxg6+, read as nothing)
ENABLE_SHELTER = False   # (their forcing moves enable taking the pawns of my king's shelter too: the user, 2026-11-25, "king safety
#   is worth more than a pawn"; 25...Rxh4 let 26. Bd3+ g6 27. Bxg6+, read as nothing)
ENABLE_DEPTH = 2   # (how many of their forcing moves a chain may run through: 2 reaches 19. e4 ...Ne3+ 20. Bxe3 ...Nxe3+, the queen on
#                    g2 taken through two knight checks; my choice)


def enabled(after, them, me, memo, cap_sq=None, depth=None):
    """With me in check on `after` (their forcing move just made), the pieces of mine worth more than a pawn that they can take after
    every answer I have: what the check enables (the user, 2026-11-22: plans "via the enables relation and the force structure"). The
    answers' own captures are mine to make (a check answered by taking the checker ends it). -> set of squares (the pieces, where they
    stand now; a piece that answers by moving is followed to its square)."""
    depth = ENABLE_DEPTH if depth is None else depth
    key = ("enabled", after.zobrist_hash(), them, cap_sq, depth, ENABLE_NET)
    if key in memo:
        return memo[key]
    out = set()

    def again(c, at):   # a forcing move of theirs on c (a check, or a capture I'd answer by recapturing) that enables taking `at`
        cb, theirs = moves(c, them, memo)
        for m2 in theirs:
            took2 = c.pieces[m2.final_square] and c.colors[m2.final_square] == me
            d = _after(cb, m2)
            if d.is_in_check(me):
                if at in enabled(d, them, me, memo, None, depth - 1):
                    return True
            elif took2 and m2.final_square != at:
                if at in enabled(d, them, me, memo, m2.final_square, depth - 1):
                    return True
        return False
    forced = None
    if after.is_in_check(me):
        b, forced = moves(after, me, memo)
    elif cap_sq is not None:   # (a capture of theirs: my answers that matter are the recaptures; none, and the capture just wins — a
        b, ms_ = moves(after, me, memo)   # plan to win a piece, read already; 2026-11-22)
        forced = [r for r in ms_ if r.final_square == cap_sq]
        if ENABLE_DECLINE and forced:   # (every answer, not only the recaptures: a chain wins a piece only if no answer saves it;
            forced = list(ms_)           #  2026-11-23, 37...Bxh3 read as losing the queen to Rxc7 Qxc7 Qxc7+, where the queen just steps away)
    if forced:
        replies = forced
        if replies:
            cands = {t for t in pieces_of(after, me) if after.pieces[t] not in (1, 6)}
            if ENABLE_SHELTER:   # (the king's shelter: its own pawns in its king's zone, king safety being worth more than a pawn —
                k_ = next((q for q in range(64) if after.pieces[q] == 6 and after.colors[q] == me), None)   # the user, 2026-11-25)
                if k_ is not None:
                    cands |= {t for t in pieces_of(after, me) if after.pieces[t] == 1
                              and max(abs(square_rank(t) - square_rank(k_)), abs((t & 7) - (k_ & 7))) == 1}
            for t in cands:
                ok = True
                for r in replies:
                    if ENABLE_NET and b.pieces[r.final_square] and b.colors[r.final_square] == them                             and weigh(b, r.final_square) >= weigh(b, t):
                        ok = False   # (a reply taking a piece of theirs worth as much as mine: what follows is a trade, not a win —
                        break        #  ENABLE_NET; the user, 2026-11-25: 23...Ke7 read "via d8", Rxd7+ Rxd7 Nxd7, the rook ...Rxd7 took uncounted)
                    at = r.final_square if r.from_square == t else t
                    c = _after(b, r)
                    if not c.pieces[at] or c.colors[at] != me:
                        ok = False
                        break
                    takers = [m.from_square for m in moves(c, them, memo)[1] if m.final_square == at]
                    if takers and press(c, them, memo).get(at) and (
                            not ENABLE_DEFENDED or not c.is_attacked_by(at, me)   # (defended: press reads moves, never onto its own pieces)
                            or min(weigh(c, q_) for q_ in takers) < weigh(c, at)):
                        continue   # theirs to take now (with ENABLE_DEFENDED: and it wins — the piece undefended, or taken by a cheaper
                        #            one; 2026-11-23: 6...d5 read as letting Qa4+ win the bishop on a5, "via a5 unstoppable", -8,
                        #            where 7. Qa4+ Nc6 blocks and defends it: Qxa5 Nxa5)
                    if depth > 1 and again(c, at):   # or another forcing move of theirs enables it (the chain runs on: 2026-11-22, the
                        continue                      # answer Bxe3 to ...Ne3+ met by ...Nxe3+, the second fork)
                    ok = False
                    break
                if ok:
                    out.add(t)
    memo[key] = out
    return out


def _exposed(board, me, memo):
    """How many squares around my king their pieces press and no piece of mine but the king guards."""
    k = next((q for q in range(64) if board.pieces[q] == 6 and board.colors[q] == me), None)
    if k is None:
        return 0
    pt, pm = press(board, not me, memo), press(board, me, memo)
    n = 0
    for q in range(64):
        if q != k and max(abs(square_rank(q) - square_rank(k)), abs((q & 7) - (k & 7))) == 1 and pt.get(q):
            if not [x for x in pm.get(q, ()) if x != k]:
                n += 1
    return n


def line_loss(after, them, me, memo):
    """With me in check on `after` (their forcing move just made): if every answer I have loses something — a piece of mine worth more
    than a pawn, or a pawn of my king's shelter, that they then win (taken undefended or by a cheaper piece), or win through another
    forcing move of theirs (enabled) — the least of those losses, as (its value: weigh, the king-zone squares its loss newly exposes),
    the answers' best for me; else None (LINE_READ)."""
    key = ("line_loss_of", after.zobrist_hash(), them)
    if key in memo:
        return memo[key]
    b, replies = moves(after, me, memo)
    out = None
    if replies:
        worst_best = None
        for r in replies:
            c = _after(b, r)
            k = next((q for q in range(64) if c.pieces[q] == 6 and c.colors[q] == me), None)
            cands = {t for t in pieces_of(c, me) if c.pieces[t] not in (1, 6)}
            if k is not None:
                cands |= {t for t in pieces_of(c, me) if c.pieces[t] == 1
                          and max(abs(square_rank(t) - square_rank(k)), abs((t & 7) - (k & 7))) == 1}
            cb, theirs = moves(c, them, memo)
            losses = []
            for at in cands:
                takers = [m for m in theirs if m.final_square == at]
                wins = bool(takers) and bool(press(c, them, memo).get(at)) and (
                    not c.is_attacked_by(at, me) or min(weigh(c, m.from_square) for m in takers) < weigh(c, at))
                if not wins and ENABLE_DEPTH > 1:   # (or another forcing move of theirs wins it whatever I answer: enabled)
                    for m2 in theirs:
                        d = _after(cb, m2)
                        if d.is_in_check(me) and at in enabled(d, them, me, memo, None, ENABLE_DEPTH - 1):
                            wins = True
                            break
                if wins:
                    exposed = 0
                    if c.pieces[at] == 1 and takers:
                        exposed = max(0, _exposed(_after(cb, takers[0]), me, memo) - _exposed(c, me, memo))
                    losses.append((weigh(c, at), exposed))
            if not losses:   # (an answer that loses nothing: no line)
                memo[key] = None
                return None
            best = min(losses, key=lambda x: x[0] + x[1])   # (the answer's least loss: what I'd give up on it)
            worst_best = best if worst_best is None or best[0] + best[1] < worst_best[0] + worst_best[1] else worst_best
        out = worst_best
    memo[key] = out
    return out


TAKE_VALUE = {1: 1, 2: 3, 3: 3, 4: 5, 5: 9}   # (material, for "the same material or more": the user, 2026-11-22)
FORCE_VALUES = False   # (what a piece is worth read from the force structure, not a material table: its reach where it stands, as the
#                        world's bearings weigh it; the user, 2026-11-23: "distances and positions and materials are inferred, never used")
_REACH = {}


def weigh(board, sq):
    """What the piece on `sq` is worth to a reading of captures: with FORCE_VALUES, 1 and its open-board reach where it stands
    (PlansWorld.piece_weight's reading); else the material table. A king, and an empty square: 0."""
    kind = board.pieces[sq]
    if not kind or kind == 6:
        return 0
    if not FORCE_VALUES:
        return TAKE_VALUE.get(kind, 0)
    key = (kind, bool(board.colors[sq]), sq)
    if key not in _REACH:
        import chess as _c
        ob = _c.BaseBoard.empty()
        ob.set_piece_at(sq, _c.Piece(kind, bool(board.colors[sq])))
        _REACH[key] = 1 + len(ob.attacks(sq)) + (1 if kind == 1 else 0)
    return _REACH[key]


def win_back(after, them, me, memo):
    """After a capture of mine (board `after`, them to move): the most material they win back on their move — what a move of theirs
    takes, or, for a forcing move of theirs (a check, or a capture I answer by recapturing), the most a chain it enables takes (enabled).
    A mate of theirs: everything. -> material."""
    key = ("winback", after.zobrist_hash(), them)
    if key in memo:
        return memo[key]
    b, ms = moves(after, them, memo)
    best = 0
    for r in ms:
        took = after.pieces[r.final_square] if after.pieces[r.final_square] and after.colors[r.final_square] == me else 0
        v = weigh(after, r.final_square) if took else 0
        c = _after(b, r)
        if v and press(c, me, memo).get(r.final_square):   # net of my recapture: what it took less the piece it took with, if I take it
            v = max(0, v - weigh(c, r.final_square))   # back (2026-11-22: after 4. Qxe4, ...Qxd2+ Kxd2 read as winning
            #                                                               a pawn back, and the free pawn was never taken)
        if c.is_in_check(me):
            _, replies = moves(c, me, memo)
            if not replies:
                memo[key] = 100
                return 100
            ts = enabled(c, them, me, memo)
            if ts:
                v = max(v, max(weigh(c, t) for t in ts))
        elif took and ENABLE_READ:
            ts = enabled(c, them, me, memo, r.final_square)
            if ts:
                v = max(v, max(weigh(c, t) for t in ts))
        best = max(best, v)
    memo[key] = best
    return best


def no_takebacks(board, me, them, memo):
    """Their pieces with no take-back plan (the user, 2026-11-22, "no take backs"): for some capture of mine (me to move), what they
    win back (win_back) is less than what I take. -> {my capture's uci: (their piece's square, taken, won back)} — the captures free of
    any take-back (Rxh8 can be, where Qxh8 isn't)."""
    key = ("notake", board.zobrist_hash(), me)
    if key in memo:
        return memo[key]
    from rustboard import square_name as _sqn
    b, ms = moves(board, me, memo)
    out = {}
    for m in ms:
        t = m.final_square
        if not (board.pieces[t] and board.colors[t] == them) or board.pieces[t] == 6:
            continue
        v = weigh(board, t)
        wb = win_back(_after(b, m), them, me, memo)
        if wb < v:
            out[_sqn(m.from_square) + _sqn(t)] = (t, v, wb)
    memo[key] = out
    return out


def fork_targets(board, s, them, me, memo):
    """What a piece of theirs on `s` forks: the pieces of mine it presses that it would win — more than a pawn, and worth more than it
    or pressed by nothing of mine — and whether it presses my king (a check: the answer is forced, so the other target goes). A fork: two such, or one and
    the king. -> (the winnable squares, checks) or None if it isn't a fork."""
    if not board.pieces[s] or board.colors[s] != them:
        return None
    pt, pm = press(board, them, memo), press(board, me, memo)
    forker = PIN_VALUE.get(board.pieces[s], 0)
    hit = [t for t, by in pt.items() if s in by and board.pieces[t] and board.colors[t] == me]
    king = any(board.pieces[t] == 6 for t in hit)
    win = [t for t in hit if board.pieces[t] != 6 and PIN_VALUE.get(board.pieces[t], 0) > 1   # (worth more than a pawn, as an x-ray's
           and (PIN_VALUE.get(board.pieces[t], 0) > forker or not pm.get(t))]                     #  target: first two loose pawns made a
    #                                                                                               "fork" on 13-17 squares after every move)
    if win and len(win) + (1 if king else 0) >= 2:
        return win, king
    return None
PIN_VALUE = {1: 1, 2: 3, 3: 3, 4: 5, 5: 9, 6: 100}   # (a piece's worth for "more behind": pawn .. queen, the king above all)
_LINES = {3: ((1, 1), (1, -1), (-1, 1), (-1, -1)), 4: ((1, 0), (-1, 0), (0, 1), (0, -1)),
          5: ((1, 1), (1, -1), (-1, 1), (-1, -1), (1, 0), (-1, 0), (0, 1), (0, -1))}


def pins_from(board, at, me):
    """The pieces of mine a line piece of theirs on `at` pins: along each of its lines, the first piece it meets is mine and the next
    is mine and worth more (or my king). -> set of squares (the front pieces)."""
    kind = board.pieces[at]
    out = set()
    for df, dr in _LINES.get(kind, ()):
        f, r = square_file(at) + df, square_rank(at) + dr
        front = None
        while 0 <= f < 8 and 0 <= r < 8:
            sq = r * 8 + f
            if board.pieces[sq]:
                if board.colors[sq] != me:
                    break
                if front is None:
                    front = sq
                else:
                    if PIN_VALUE.get(board.pieces[sq], 0) > PIN_VALUE.get(board.pieces[front], 0):
                        out.add(front)
                    break
            f, r = f + df, r + dr
    return out


def _behind(board, at, front):
    """The square of the first piece behind `front` on the line from `at` through it, or None."""
    df = (square_file(front) > square_file(at)) - (square_file(front) < square_file(at))
    dr = (square_rank(front) > square_rank(at)) - (square_rank(front) < square_rank(at))
    f, r = square_file(front) + df, square_rank(front) + dr
    while 0 <= f < 8 and 0 <= r < 8:
        if board.pieces[r * 8 + f]:
            return r * 8 + f
        f, r = f + df, r + dr
    return None


def xrays_from(board, at, me, them):
    """The pieces of mine a line piece of theirs on `at` aims at through one of THEIR pieces (a discovered attack set up: the front
    piece moves and the force lands): along each line, the first piece met is theirs (not a line piece's own target), the next is mine and
    worth more than a pawn. -> set of squares (my pieces x-rayed)."""
    kind = board.pieces[at]
    out = set()
    for df, dr in _LINES.get(kind, ()):
        f, r = square_file(at) + df, square_rank(at) + dr
        front = None
        while 0 <= f < 8 and 0 <= r < 8:
            sq = r * 8 + f
            if board.pieces[sq]:
                if front is None:
                    if board.colors[sq] != them:
                        break
                    front = sq
                else:
                    if board.colors[sq] == me and PIN_VALUE.get(board.pieces[sq], 0) > 1 and forcing_off(board, front, (df, dr), them, me):
                        out.add(sq)
                    break
            f, r = f + df, r + dr
    return out


def forcing_off(board, front, line, them, me):
    """Whether their piece on `front` can step off the line `line` (a direction) with force of its own — a move that checks my king or
    takes a piece of mine — so the force behind it lands while I answer that (2026-11-21: every line of theirs through a piece of theirs
    read as a discovered attack, the queen fled on 10 of 11 moves and the game was lost in 18; the real one, 10...Nf3+, checks)."""
    b, ms = board, None
    try:
        b = turned(board, them)
        ms = [m for m in b.legal_moves if m.from_square == front]
    except Exception:
        return False
    fx, fy = square_file(front), square_rank(front)
    for m in ms:
        tx, ty = square_file(m.final_square) - fx, square_rank(m.final_square) - fy
        if tx * line[1] == ty * line[0]:   # (still on the line: no discovery)
            continue
        if b.pieces[m.final_square] and b.colors[m.final_square] == me:
            return True
        if _after(b, m).is_in_check(me):
            return True
    return False


def xrayed(board, them, me):
    """Every piece of mine a line piece of theirs aims at through one of their own pieces. -> set of squares."""
    out = set()
    for sq in range(len(board.pieces)):
        if board.pieces[sq] in _LINES and board.colors[sq] == them:
            out |= xrays_from(board, sq, me, them)
    return out


def pinned(board, them, me):
    """Every piece of mine a line piece of theirs pins on this board. -> set of squares."""
    out = set()
    for sq in range(len(board.pieces)):
        if board.pieces[sq] in _LINES and board.colors[sq] == them:
            out |= pins_from(board, sq, me)
    return out


THROUGH_CHECK = False   # (the user, 2026-11-21, "fix the check reading too"; an arm's "plans.THROUGH_CHECK", evidence_vs_random)


def one_move(board, them, me, memo):
    """{gain: [their moves that make it]} with them to move: every gain, memoized.
    THROUGH_CHECK: a check delays their plans a move, it doesn't end them (the user, 2026-11-21, "fix the check reading too"; first,
    in check, only the answers to it were their moves, nearly every plan read as ended, and a check felt like regaining dozens of
    regions: Qe5+ +40 while it lost the queen, trace_queen_rescue2.py). In check, their plans are read after each answer to it (them
    to move again: the move between is the mind's, not read): their plans after the answer they would choose, the one leaving them
    the most (they choose the answer). First "any answer": the plans of answers that can't all be made were added up, 102 against 65
    before the move; then "every answer": a plan any answer ended read as ended, 13 at Qe5+ and 11 at Qd7+, where the answer they'd
    play ends 4 (2026-11-21: Qd7+ lost the queen, lived_all seed 1 game 2)."""
    b, ms = moves(board, them, memo)
    key = ("one", b.zobrist_hash(), them, THROUGH_CHECK, KING_NO_SQUARE, PLANS_THAT_WIN, TEMPO_SAFE, DISCOVER_THAT_WINS, PIN_THAT_WINS, OWN_CHECK_ONLY, TEMPO_BY_PIECE)
    if key in memo:
        return memo[key]
    out = {}
    if THROUGH_CHECK and ms and b.is_in_check(them):
        best, kept = None, None
        for r in ms:   # (in the board's move order: the first of equal answers stands, deterministic)
            after = turned(_after(b, r), them)
            here = {}
            if THROUGH_CHECK == "best":   # what the answer itself wins is theirs, made now (2026-11-21: 15. Qxg7+, Kxg7 forced; the
                for g in gains(b, _after(b, r), them, me, memo):   # queen taken and ~30 squares it held were read nowhere, and the
                    here.setdefault(g, []).append(r)               # check out-scored saving the queen; lived_q seed 0 game 3)
            for m in moves(after, them, memo)[1]:
                for g in gains(after, _after(after, m), them, me, memo):
                    here.setdefault(g, []).append(r)
            if best is None or len(here) > len(best):
                best = here
            kept = set(here) if kept is None else kept & set(here)
        if THROUGH_CHECK == "best":   # their plans after the answer they'd choose: the one leaving them the most
            out = best or {}
        else:                         # (True, the first version, kept for exact replays of the runs made with it: every answer)
            out = {g: list(ms) for g in (kept or ())}
        memo[key] = out
        return out
    for m in ms:
        for g in gains(b, _after(b, m), them, me, memo):
            out.setdefault(g, []).append(m)
    memo[key] = out
    return out


def there(g, board, them, me, memo):
    """Whether gain g is there for them to make in one move (them to move): only the moves that could make it."""
    key = ("there", g, board.zobrist_hash(), them, KING_NO_SQUARE, PLANS_THAT_WIN, TEMPO_SAFE, DISCOVER_THAT_WINS, PIN_THAT_WINS, OWN_CHECK_ONLY, TEMPO_BY_PIECE)   # (the switch too: a saved world's memo read without it)
    if key in memo:
        return memo[key]
    kind, s = g
    b, ms = moves(board, them, memo)
    found = False
    if kind in ("pin", "discover", "promote", "fork", "via", "line", "tempo"):   # (a pin, a discovered attack or a fork set up: any move of theirs after which it
        #                                                  newly stands)
        found = any((kind, s) in gains(b, _after(b, m), them, me, memo) for m in ms)
    elif kind == "piece":
        if s in pieces_of(b, me):
            found = any(s in pieces_of(b, me) - pieces_of(_after(b, m), me) for m in ms if m.final_square in (s, flip_square(s))
                        or s in press(b, them, memo))
    else:
        for m in ms:
            if m.final_square not in (s, flip_square(s)):
                continue
            c = _after(b, m)
            if KING_NO_SQUARE and c.pieces[s] == 6:
                continue   # (their king landing wins no square or outpost: KING_NO_SQUARE)
            if s in landed(b, c, them) and s not in press(c, me, memo):
                if kind == "square" or s in press(c, them, memo) or s not in reach(c, me, memo):
                    found = True
                    break
        if not found and kind == "square" and not leads(b, them, me, s, memo):
            for m in ms:   # (a lead on s: only a move that changes the pressure on s can make one; read after each, memoized)
                if leads(_after(b, m), them, me, s, memo):
                    found = True
                    break
    memo[key] = found
    return found


def touches(x, squares):
    return int(x.from_square in squares or x.final_square in squares or flip_square(x.final_square) in squares)


def no_reply(r_board, replies, me):
    """Chess (cognitivechess_v2/PLAN.md): with no legal reply of mine the game is over. Mated: their only gain is my king (the plan to
    checkmate, read as the king's capture, as a turned board allows). Stalemated: a draw, nothing gained. -> None while I have replies,
    else the gains still standing: {("piece", my king's square)} or set(). (In warpchess an empty reply list meant a king already taken.)"""
    if replies:
        return None
    king = next((sq for sq in range(len(r_board.pieces)) if r_board.pieces[sq] == KING and r_board.colors[sq] == me), None)
    if king is None or not r_board.is_in_check(me):
        return set()
    return {("piece", king)}


def two_move(board, them, me, memo, one):
    """{gain: a first move of theirs that forces it}: gains they make in two moves whatever I reply, not one-move plans."""
    b, firsts = moves(board, them, memo)
    out = {}
    for m1 in firsts:
        b1 = _after(b, m1)
        candidates = set(one_move(b1, them, me, memo)) - set(one) - set(out)   # what their second move would gain if I passed
        if not candidates:
            continue
        r_board, replies = moves(b1, me, memo)
        ended = no_reply(r_board, replies, me)
        if ended is not None:   # (chess: their first move ends the game; mate leaves only my king as their gain)
            candidates &= ended
        squares = {s for _, s in candidates}
        for r in sorted(replies, key=lambda x: -touches(x, squares)):
            if not candidates:
                break
            b2 = _after(r_board, r)
            candidates = {g for g in candidates if there(g, b2, them, me, memo)}
        for g in candidates:
            out[g] = m1
    return out


def plans(board, them, me, memo=None):
    """{gain: 1 or 2}: the opponent's plans now, one or two moves."""
    memo = {} if memo is None else memo
    one = one_move(board, them, me, memo)
    out = {g: 1 for g in one}
    for g in two_move(board, them, me, memo, one):
        out.setdefault(g, 2)
    return out


def still_plan(g, board, them, me, memo):
    """Whether g is a plan of theirs (one or two moves) on this board."""
    if there(g, board, them, me, memo):
        return True
    b, firsts = moves(board, them, memo)
    s = {g[1]}
    for m1 in firsts:
        b1 = _after(b, m1)
        if not there(g, b1, them, me, memo):
            continue
        r_board, replies = moves(b1, me, memo)
        ended = no_reply(r_board, replies, me)
        if ended is not None:   # (chess: mate stands only as the king's plan; stalemate ends it)
            if g in ended:
                return True
            continue
        if all(there(g, _after(r_board, r), them, me, memo) for r in sorted(replies, key=lambda x: -touches(x, s))):
            return True
    return False


def thwartable(g, board, them, me, memo):
    """A move of mine now (me to move) after which g is no plan of theirs; None if there's none."""
    b, mine_moves = moves(board, me, memo)
    for x in sorted(mine_moves, key=lambda x: -touches(x, {g[1]})):
        if not still_plan(g, _after(b, x), them, me, memo):
            return x
    return None


def held(board, them, me, memo=None):
    """{plan: (depth, a thwarting move or None)}: the opponent's plans and whether the mind can thwart each (held: it can)."""
    memo = {} if memo is None else memo
    return {g: (depth, thwartable(g, board, them, me, memo)) for g, depth in plans(board, them, me, memo).items()}


def lines(board, m1, them, me, memo):
    """A line from the board now (me to move), for the tool (PLAN.md step 4; the user, 2026-11-13: "have the mind make the decision" how
    far a line goes and what is forced; tool.py): after my move m1, for each reply of theirs, the moves of mine that would end one of
    their plans standing now. -> (their replies, {(m2, g): the replies after which m2 ends g}).
    The tool's heuristic, inside it (my reading): only plans standing now, and for each, only my second moves that touch its square
    (the order `thwartable` tries first); a line it doesn't find isn't told, and what it tells, play settles."""
    b0, _ = moves(board, me, memo)
    b1 = _after(b0, m1)
    now = set(one_move(board, them, me, memo))
    bt, replies = moves(b1, them, memo)
    out = {}
    for r in replies:
        b2 = _after(bt, r)
        bw, mine = moves(b2, me, memo)
        if not mine:
            continue
        for g in now:
            if not there(g, turned(b2, them), them, me, memo):
                continue   # (not standing after the reply)
            for m2 in mine:
                if touches(m2, {g[1]}) and not there(g, _after(bw, m2), them, me, memo):
                    out.setdefault((m2, g), set()).add(r)
    return len(replies), out


def plan_lines(board, g, them, me, memo):
    """Two-move ways to end one plan of theirs (the user, 2026-11-13: the tool answers the questions about the opponent's plans with
    lines): my move m1, each reply of theirs, my move m2 after which g is no plan. -> {m1: (their replies, {m2: the replies after which m2
    ends g})}. The tool's heuristic, inside it (my reading): first moves and second moves that touch g's square only; what it doesn't
    find isn't told."""
    b0, mine = moves(board, me, memo)
    out = {}
    for m1 in mine:
        if not touches(m1, {g[1]}):
            continue
        b1 = _after(b0, m1)
        bt, replies = moves(b1, them, memo)
        found = {}
        for r in replies:
            b2 = _after(bt, r)
            if not there(g, turned(b2, them), them, me, memo):
                continue   # (gone after the reply: nothing for m2 to end)
            bw, mine2 = moves(b2, me, memo)
            for m2 in mine2:
                if touches(m2, {g[1]}) and not there(g, _after(bw, m2), them, me, memo):
                    found.setdefault(m2, set()).add(r)
        if found:
            out[m1] = (len(replies), found)
    return out
