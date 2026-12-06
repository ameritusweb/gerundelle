"""The world's readings in Rust (PORT.md rung W): the chess world's own code, made faster, each reading the same answer as the Python's.
   install(parts, check=False)   parts: a subset of PARTS
      "mate"   plans.mate_first (the tool's AND-OR mate search) and gameworld.GameWorld.searched_mate's search on the Rust board
               (chess_board, traces/rust_w: ChessBoard.mate_first, mate_after_every_reply)
      "keys"   plansworld's effects_after memo key: the shown bearings' and structures' sorted pairs by chess_board.shown_key
      "prefetch"  the danger read's Stockfish reads made first, on a pool of engines (install_prefetch)
      "label"  warpworld's move labels kept once per (seed, uci): a pure function
      "gains"  plans.gains (what their move gained, everything it reaches) by ChessBoard.gains under plans.py's switches; with
               FORK_READ on (not ported), plans.py's own
   check: each reading computed both ways and compared (counted in CHECK); the Python's answer is the one used, so a checked run is
   the Python's own.
The world's plan memo keeps its own entry for searched_mate (its key and value as before); the search's inner table is the board's own,
keyed as plans' memo is (the position's hash, its side to move, me, n)."""
import gameworld
import plans
import rustboard

PARTS = ("mate", "keys", "gains", "label", "prefetch")
CHECK = {"mate_first": [0, 0], "searched_mate": [0, 0], "shown_key": [0, 0], "gains": [0, 0], "gains_order": [0, 0]}   # (same, different)

# plans.py's switches as ChessBoard.gains reads them: bit i the i-th name (src/plans.rs, Flags::from_bits)
FLAG_NAMES = ("KING_NO_SQUARE", "PLANS_THAT_WIN", "OWN_CHECK_ONLY", "PIN_READ", "PROMOTE_TWO", "ENABLE_PROMOTE", "ENABLE_READ",
              "ENABLE_DECLINE", "ENABLE_DEFENDED", "ENABLE_NET", "ENABLE_SHELTER", "LINE_READ", "TEMPO_READ", "TEMPO_BY_PIECE", "TEMPO_SAFE",
              "PIN_THAT_WINS", "DISCOVER_THAT_WINS", "FORK_READ", "FORCE_VALUES")


def install_gains(check):
    o_gains = plans.gains
    g = vars(plans)

    def gains(before, after, them, me, memo):
        if g["FORK_READ"] or not (isinstance(after, rustboard.WarpBoard) and isinstance(before, rustboard.WarpBoard)):
            return o_gains(before, after, them, me, memo)
        bits = 0
        for i, n in enumerate(FLAG_NAMES):
            if g[n]:
                bits |= 1 << i
        adds, losses = after._rb.gains(before._rb, bool(them), bool(me), bits, g["ENABLE_DEPTH"])
        out = set(adds)   # (added one by one in adds' order, as plans.gains adds them)
        if check:
            py = o_gains(before, after, them, me, memo)   # (writes its own line losses)
            same = out == py and {s_ for s_, _ in losses} == {s_ for k, s_ in py if k == "line"} and all(
                memo.get(("line_loss", s_)) == loss for s_, loss in losses)
            CHECK["gains"][0 if same else 1] += 1
            CHECK["gains_order"][0 if list(out) == list(py) else 1] += 1
            if not same and CHECK["gains"][1] <= 3:
                print(f"   W CHECK gains {before.to_fen()} -> {after.to_fen()} them={them}: Rust {sorted(out)} {losses}, Python "
                      f"{sorted(py)} {[(k, v) for k, v in memo.items() if isinstance(k, tuple) and k[:1] == ('line_loss',)]}", flush=True)
            return py
        for s_, loss in losses:
            memo[("line_loss", s_)] = loss
        return out
    plans.gains = gains

KEY_EXPR = 'tuple(sorted((o, s) for o, s in self.shown.items() if o.endswith("_bearing") or o.startswith("struct_")))'


def install_keys(check):
    """effects_after from its own source, the memo key's shown part read by chess_board.shown_key"""
    import inspect
    import textwrap
    import chess_board
    import plansworld
    cls = next(c for c in plansworld.PlansWorld.__mro__ if "effects_after" in c.__dict__)
    src = inspect.getsource(cls.effects_after)
    assert src.count(KEY_EXPR) == 1
    expr = "_shown_key_checked(self.shown)" if check else "_shown_key(self.shown)"

    def checked(shown):
        k = chess_board.shown_key(shown)
        py = tuple(sorted((o, s) for o, s in shown.items() if o.endswith("_bearing") or o.startswith("struct_")))
        CHECK["shown_key"][0 if k == py else 1] += 1
        return py
    ns = dict(vars(plansworld), _shown_key=chess_board.shown_key, _shown_key_checked=checked)
    exec(compile(textwrap.dedent(src.replace(KEY_EXPR, expr)), plansworld.__file__ + " (effects_after, the board's key)", "exec"), ns)
    cls.effects_after = ns["effects_after"]


def install_label(check):
    """warpworld.WarpWorld.label(move): a move's label, f"{rank:03d} {uci}" with rank = random.Random(f"{seed}:{uci}").randrange(1000) —
    a pure function of (seed, uci) (a str seed is hashed by SHA-512, not by Python's hash), so kept once per (seed, uci) for every world
    and partition (308k calls a 16-setting decision, a Random made at each)"""
    import warpworld
    o_label = warpworld.WarpWorld.label
    memo = {}

    def label(self, move):
        u = move.uci()
        key = (self.seed, u)
        out = memo.get(key)
        if out is None:
            out = memo[key] = o_label(self, move)
        elif check:
            CHECK["label"][0 if out == o_label(self, move) else 1] += 1
        return out
    CHECK.setdefault("label", [0, 0])
    warpworld.WarpWorld.label = label


ENGINES = 8   # (the prefetch's Stockfish processes, and its mate searches' threads)
EXTERNAL = None   # (a callable -> {mate_oracle key: score}: positions read elsewhere, as mate_oracle reads them — run_solved's process)
_pool = []
import threading as _threading  # noqa: E402
_pool_lock = _threading.Lock()


_pools = {}


def engine_pool(name):
    """a pool of its own (ENGINES engines, configured as mate_oracle's): a reading made alongside another doesn't queue behind it"""
    import queue
    import chess.engine
    import mate_oracle
    with _pool_lock:
        if name not in _pools:
            q = queue.Queue()
            for _ in range(ENGINES):
                e = chess.engine.SimpleEngine.popen_uci(mate_oracle.ENGINE, timeout=60)
                e.configure({"Threads": 1, "Hash": 16})
                q.put(e)
            _pools[name] = q
            import threading
            threading._register_atexit(lambda: [q.get().quit() for _ in range(ENGINES)])
        return _pools[name]


def _engines():
    """the prefetch's engines, configured as mate_oracle's own (one thread, 16 MB hash): each answer the one engine's (started once,
    at install, in the background)"""
    import queue
    import chess.engine
    import mate_oracle
    with _pool_lock:
        return _start(queue, chess, mate_oracle)


def _start(queue, chess, mate_oracle):
    if not _pool:
        q = queue.Queue()
        for _ in range(ENGINES):
            e = chess.engine.SimpleEngine.popen_uci(mate_oracle.ENGINE, timeout=60)
            e.configure({"Threads": 1, "Hash": 16})
            q.put(e)
        _pool.append(q)
        import threading
        threading._register_atexit(lambda: [q.get().quit() for _ in range(ENGINES)])
    return _pool[0]


def install_prefetch(check):
    """plansworld.PlansWorld.push_predictions: the danger read's Stockfish reads (myplan_effects: mate_in on the board after each move on
    offer, them to move — 80 single-thread depth-14 reads a decision, one after another, 2.4 s) made first, at once, on a pool of
    engines, into mate_oracle's own cache under its own key ((fen, depth)); the reading then finds them there. Each engine reads as
    mate_oracle's does (one thread, its hash cleared at every position: a new game each), so each answer is the one engine's; a position
    the oracle wouldn't search (not a valid position, or the game over) is left to its own path. check: each prefetched answer read again
    on mate_oracle's own engine, one after another, and compared."""
    import chess
    import chess.engine
    import mate_oracle
    import plansworld
    from concurrent.futures import ThreadPoolExecutor
    o_pp = plansworld.PlansWorld.push_predictions
    ex = ThreadPoolExecutor(ENGINES)
    _threading.Thread(target=_engines, daemon=True).start()   # (their start-up overlapping the load)
    CHECK.setdefault("prefetch", [0, 0])
    CHECK.setdefault("prefetch_mate", [0, 0])

    def read(job):
        key, board, depth = job
        q = _engines()
        e = q.get()
        try:
            return key, e.analyse(board, chess.engine.Limit(depth=depth), game=object())["score"]
        except Exception:   # noqa: BLE001  (an engine that fails: the position left to mate_oracle's own path)
            return key, None
        finally:
            q.put(e)

    def push_predictions(self):
        if getattr(self, "danger_read", False) and self.invitations():
            me, them = plansworld.seat(self)
            d = self.danger_depth
            jobs, seen = [], set()
            for inv in self.invitations():
                move = self.offers().get(inv[0])
                if move is None:
                    continue
                b = plans._after(plans.turned(self.board, me), move)
                fen = b.to_fen()
                key = fen if d is None else (fen, d)   # (mate_oracle.forced_mate's key)
                if key in mate_oracle._cache or key in seen:
                    continue
                seen.add(key)
                board = chess.Board(fen)
                if not board.is_valid() or board.is_game_over():
                    continue
                jobs.append((key, board, mate_oracle.DEPTH if d is None else d))
            if EXTERNAL is not None:   # (read already, in a process of its own: those taken as they came)
                ext = EXTERNAL()
                got, jobs = [(j[0], ext[j[0]]) for j in jobs if ext.get(j[0]) is not None], [j for j in jobs if ext.get(j[0]) is None]
                for key, score in got:
                    mate_oracle._cache[key] = score
            for key, score in ex.map(read, jobs):
                if score is not None:
                    if check:
                        again = mate_oracle.engine().analyse(chess.Board(key[0] if isinstance(key, tuple) else key),
                                                             chess.engine.Limit(depth=key[1] if isinstance(key, tuple) else mate_oracle.DEPTH),
                                                             game=next(mate_oracle._ids))["score"]
                        CHECK["prefetch"][0 if again == score else 1] += 1
                    mate_oracle._cache[key] = score
            if getattr(self, "mate_search_read", False):   # the mind's own minimax on the same boards (myplan_effects' searched_mate,
                import chess_board                          # where Stockfish sees none): searched at once, into the world's memo
                memo, me_ = self._plan_memo, bool(self.me)  # under searched_mate's own key (world_core.searched_mate)
                bs = []
                for inv in self.invitations():
                    move = self.offers().get(inv[0])
                    if move is None:
                        continue
                    b = plans._after(plans.turned(self.board, me), move)
                    if ("searched_mate", b.zobrist_hash(), me_) not in memo and isinstance(b, rustboard.WarpBoard):
                        bs.append(b)
                if bs:
                    got = chess_board.mate_after_every_reply_many([b._rb for b in bs], me_, self.MATE_SEARCH_MOVES, ENGINES)
                    for b, r in zip(bs, got):
                        if check:
                            CHECK["prefetch_mate"][0 if r == b._rb.mate_after_every_reply(me_, self.MATE_SEARCH_MOVES) else 1] += 1
                        memo[("searched_mate", b.zobrist_hash(), me_)] = r
        return o_pp(self)
    plansworld.PlansWorld.push_predictions = push_predictions


def install(parts=PARTS, check=False):
    if "label" in parts:
        install_label(check)
    if "prefetch" in parts:
        install_prefetch(check)
    if "keys" in parts:
        install_keys(check)
    if "gains" in parts:
        install_gains(check)
    if "mate" not in parts:
        return
    o_first, o_searched = plans.mate_first, gameworld.GameWorld.searched_mate

    def mate_first(board, me, n, memo):
        if not isinstance(board, rustboard.WarpBoard):
            return o_first(board, me, n, memo)
        r = board._rb.mate_first(bool(me), n)
        out = None if r is None else (rustboard._move((r[0][0], r[0][1], r[0][2])), r[1])
        if check:
            py = o_first(board, me, n, memo)
            same = (py is None and out is None) or (py is not None and out is not None and py[0].uci() == out[0].uci() and py[1] == out[1])
            CHECK["mate_first"][0 if same else 1] += 1
            if not same and CHECK["mate_first"][1] <= 3:
                print(f"   W CHECK mate_first {board.to_fen()} me={me} n={n}: Rust {out}, Python {py}", flush=True)
            return py
        return out

    def searched_mate(self, board):
        me = bool(self.me)
        memo = self._plan_memo
        key = ("searched_mate", board.zobrist_hash(), me)
        if key in memo:
            return memo[key]
        if check:
            py = o_searched(self, board)   # (fills memo[key] itself)
            out = board._rb.mate_after_every_reply(me, self.MATE_SEARCH_MOVES)
            CHECK["searched_mate"][0 if out == py else 1] += 1
            if out != py and CHECK["searched_mate"][1] <= 3:
                print(f"   W CHECK searched_mate {board.to_fen()} me={me}: Rust {out}, Python {py}", flush=True)
            return py
        out = board._rb.mate_after_every_reply(me, self.MATE_SEARCH_MOVES)
        memo[key] = out
        return out
    plans.mate_first = mate_first
    gameworld.GameWorld.searched_mate = searched_mate
