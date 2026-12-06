"""The site mind's world readings in Rust (cognitivechess_v4/PLAN.md, R3): the site's plans.py functions routed to v4's board (board/: the chess_board crate, its plans.rs the readings ported for
today's world, "the same answer as plans.py's under the same switches"). The site's plans.py predates every switch plans.rs reads,
so they are all off for it: bits 0. As cognitivechess_v3/world_core.install_gains, with a check mode — both run, every disagreement
in contents or in order counted, the Python's answer returned.
  install(check=False)  -> CHECK (counts, when checking)"""
CHECK = {"gains": [0, 0], "gains_order": [0, 0], "there": [0, 0]}


def install(check=False):
    import plans
    import rustboard
    o_gains = plans.gains

    def gains(before, after, them, me, memo):
        if not (isinstance(after, rustboard.WarpBoard) and isinstance(before, rustboard.WarpBoard)):
            return o_gains(before, after, them, me, memo)
        adds, losses = after._rb.gains(before._rb, bool(them), bool(me), 0, 0)   # (no switch of plans.rs's at the site: bits 0)
        out = set(adds)   # (added one by one in adds' order, as plans.gains adds them)
        if check:
            py = o_gains(before, after, them, me, memo)
            CHECK["gains"][0 if out == py and not losses else 1] += 1
            CHECK["gains_order"][0 if list(out) == list(py) else 1] += 1
            if out != py and CHECK["gains"][1] <= 3:
                print(f"   V4 CHECK gains {before.to_fen()} -> {after.to_fen()} them={them}: Rust {sorted(out)}, Python {sorted(py)}",
                      flush=True)
            return py
        return out
    plans.gains = gains
    o_there = plans.there

    def there(g, board, them, me, memo):   # (plans.there: its memo kept as the site's, the reading in Rust: board.there_site)
        key = ("there", g, board.zobrist_hash(), them)
        if key in memo:
            return memo[key]
        if not isinstance(board, rustboard.WarpBoard):
            return o_there(g, board, them, me, memo)
        found = board._rb.there_site(g[0], g[1], bool(them), bool(me))
        if check:
            py = o_there(g, board, them, me, memo)   # (writes memo[key] itself)
            CHECK["there"][0 if py == found else 1] += 1
            if py != found and CHECK["there"][1] <= 3:
                print(f"   V4 CHECK there {g} {board.to_fen()} them={them}: Rust {found}, Python {py}", flush=True)
            return py
        memo[key] = found
        return found
    plans.there = there
    o_one = plans.one_move
    CHECK.setdefault("one_move", [0, 0])
    CHECK.setdefault("one_move_order", [0, 0])

    def one_move(board, them, me, memo):   # (plans.one_move: the moves and their gains read in Rust, the dict built here as the Python
        b, ms = plans.moves(board, them, memo)   # builds it — each move's gains iterated as the set plans.gains returns)
        key = ("one", b.zobrist_hash(), them, plans.THROUGH_CHECK)
        if key in memo:
            return memo[key]
        if not isinstance(board, rustboard.WarpBoard):
            return o_one(board, them, me, memo)
        tc = plans.THROUGH_CHECK
        in_check, rows = board._rb.one_move_site(bool(them), bool(me), bool(tc), tc == "best")
        out = {}
        if in_check:
            best, kept = None, None
            for i, own, subs in rows:
                r, here = ms[i], {}
                for g in set(own):
                    here.setdefault(g, []).append(r)
                for adds in subs:
                    for g in set(adds):
                        here.setdefault(g, []).append(r)
                if best is None or len(here) > len(best):
                    best = here
                kept = set(here) if kept is None else kept & set(here)
            out = (best or {}) if tc == "best" else {g: list(ms) for g in (kept or ())}
        else:
            for i, adds, _ in rows:
                m = ms[i]
                for g in set(adds):
                    out.setdefault(g, []).append(m)
        if check:
            memo_py = {}
            py = o_one(board, them, me, memo_py)
            CHECK["one_move"][0 if py == out else 1] += 1
            CHECK["one_move_order"][0 if list(py) == list(out) and all(py[k] == out[k] for k in py) else 1] += 1
            if py != out and CHECK["one_move"][1] <= 3:
                print(f"   V4 CHECK one_move {board.to_fen()} them={them}: Rust {sorted(out)[:6]}, Python {sorted(py)[:6]}", flush=True)
        memo[key] = out
        return out
    plans.one_move = one_move
    import warpworld   # (WarpWorld.label: a pure function of the world's seed and the move — each answer remembered, the same labels;
    o_label = warpworld.WarpWorld.label   # 131,813 calls in 60 thinks each seeding a fresh Random)
    labels = {}

    def label(self, move):
        k = (self.seed, move.uci())
        v = labels.get(k)
        if v is None:
            v = labels[k] = o_label(self, move)
        return v
    warpworld.WarpWorld.label = label
    install_prefetch(check)
    install_read_plans(check)
    install_read_forces(check)
    return CHECK


def install_read_forces(check):
    """WarpWorld.read_forces whole in Rust (board.read_forces_site): every piece's presence, bearing, exerting and uniqueness, the files
    and the material, from both sides' presses as bitsets — the dict built in the Python's order"""
    import rustboard
    import warpworld
    CHECK.setdefault("read_forces", [0, 0])
    o_rf = warpworld.WarpWorld.read_forces

    def read_forces(self):
        if not isinstance(self.board, rustboard.WarpBoard):
            return o_rf(self)
        names = list(self.where)
        squares = [(-1 if sq is None else sq) for sq in self.where.values()]
        owns = [bool(self.captured_by.get(o)) for o in names]
        out = dict(self.board._rb.read_forces_site(names, squares, owns, self.start_material))
        if check:
            py = o_rf(self)
            CHECK["read_forces"][0 if list(py.items()) == list(out.items()) else 1] += 1
            if py != out and CHECK["read_forces"][1] <= 3:
                print(f"   V4 CHECK read_forces {self.board.to_fen()}: {[(k, py.get(k), out.get(k)) for k in py if py.get(k) != out.get(k)][:5]}", flush=True)
            return py
        return out
    warpworld.WarpWorld.read_forces = read_forces


def install_read_plans(check):
    """PlansWorld.read_plans from its own source, its scan — whether each plan is stoppable: some move of mine after which it isn't
    there — one Rust call a plan (board.stoppable_site); the rest of it the site's own."""
    import inspect
    import textwrap
    import plans
    import plansworld
    import rustboard
    CHECK.setdefault("stoppable", [0, 0])
    src = textwrap.dedent(inspect.getsource(plansworld.PlansWorld.read_plans))
    import re
    pat = re.compile(r"\n( *)for g in one:\n *squares = \{g\[1\]\}\n *stop = any\(not plans\.there\(g, plans\._after\(b, x\), them, me, memo\)\n"
                     r" *for x in sorted\(mine_moves, key=lambda x: -plans\.touches\(x, squares\)\)\)\n *out\[plan_obj\(\*g\)\] = "
                     r"\"stoppable\" if stop else \"unstoppable\"\n")
    assert len(pat.findall(src)) == 1, "read_plans' loop"
    src = pat.sub(lambda m_: (f"\n{m_.group(1)}for g, stop in zip(one, _stoppable(self, b, mine_moves, one, them, me, memo)):\n"
                              f"{m_.group(1)}    out[plan_obj(*g)] = \"stoppable\" if stop else \"unstoppable\"\n"), src)

    def _stoppable(self, b, mine_moves, one, them, me, memo):   # (every plan's scan in one Rust call: board.stoppable_many)
        gs = list(one)
        py_ = lambda g: any(not plans.there(g, plans._after(b, x), them, me, memo)   # noqa: E731
                            for x in sorted(mine_moves, key=lambda x: -plans.touches(x, {g[1]})))
        if not isinstance(self.board, rustboard.WarpBoard):
            return [py_(g) for g in gs]
        got = self.board._rb.stoppable_many([(k, s_) for k, s_ in gs], bool(them), bool(me))
        if check:
            py = [py_(g) for g in gs]
            for a_, b_ in zip(py, got):
                CHECK["stoppable"][0 if a_ == b_ else 1] += 1
            return py
        return got
    ns = dict(plansworld.__dict__, _stoppable=_stoppable)
    if __import__("os").environ.get("V4_RP_TIMES"):   # (read_plans' own parts timed: where its time goes)
        import time as _t
        RP = PREFETCH.setdefault("rp_times", {})

        def timed(name, fn):
            def w(*a, **kw):
                t0 = _t.perf_counter()
                try:
                    return fn(*a, **kw)
                finally:
                    r = RP.setdefault(name, [0.0, 0])
                    r[0] += _t.perf_counter() - t0
                    r[1] += 1
            return w
        for name in ("stalemate_doing", "repetition_doing", "_stoppable"):
            ns[name] = timed(name, ns[name])

        class _P:   # (plans as read_plans sees it, its one_move and moves timed)
            def __getattr__(self, k):
                v = getattr(plans, k)
                return timed(f"plans.{k}", v) if k in ("one_move", "moves") else v
        ns["plans"] = _P()
    exec(compile(src, plansworld.__file__ + " (read_plans, the scan in Rust: site_world)", "exec"), ns)
    plansworld.PlansWorld.read_plans = ns["read_plans"]


ENGINES = 8   # (the prefetch's Stockfish processes: cognitivechess_v3/world_core.install_prefetch's)


def install_prefetch(check):
    """plansworld.PlansWorld.push_predictions: its mate readings — endangered (their forced mate on the board after each move on offer,
    DANGER_DEPTH) and read_mate (the mind's own, the oracle's DEPTH) — made first, at once, on a pool of engines, into the site's
    mate_oracle cache under its own key, so the reading finds them there (v3's world_core.install_prefetch). Each engine reads as the page's does (one thread, a new game each search:
    sf_bridge.js's ucinewgame), so each answer is the position's alone. check: each prefetched answer read again on the stand-in's engine
    (js.sfMate) and compared."""
    import queue
    import threading
    from concurrent.futures import ThreadPoolExecutor
    import chess
    import chess.engine
    import mate_oracle
    import plans
    import plansworld
    CHECK.setdefault("prefetch", [0, 0])
    pool = queue.Queue()

    def start():   # (each engine the stand-in's own reader, js.Engine: sf_bridge.js's reading, a new game each search)
        import js
        for _ in range(ENGINES):
            pool.put(js.Engine())
    starter = threading.Thread(target=start, daemon=True)
    starter.start()
    ex = ThreadPoolExecutor(ENGINES)
    PREFETCH["pool"], PREFETCH["ex"] = pool, ex

    def read(job):
        key, fen, depth = job
        starter.join()
        e = pool.get()
        try:
            m = e.mate(fen, depth)
        except Exception:   # noqa: BLE001  (an engine that fails: the position left to the oracle's own path)
            return key, False, None
        finally:
            pool.put(e)
        return key, True, (int(m), chess.Board(fen).turn) if m else None   # (mate_oracle's own form: (N, side to move), or None)

    pending = PREFETCH.setdefault("pending", {})   # (mate_oracle key -> the search running for it)

    def asks_of(self):
        """the mate readings this position's slice will make: endangered on the board after each move on offer (and on the board
        itself, read_forces), read_mate where the site asks it -> [(key, fen, depth)]"""
        out = []
        if not (self.danger_read or getattr(self, "mates_read", False)):
            return out
        me, them = plansworld.seat(self)

        def danger(b, me_):
            f2 = b.to_fen()
            if b.turn == me_:
                p_ = f2.split()
                p_[1], p_[3] = ("b" if me_ else "w"), "-"
                f2 = " ".join(p_)
            return ((f2, plansworld.DANGER_DEPTH), f2, plansworld.DANGER_DEPTH)
        if self.danger_read:
            out.append(danger(self.board, me))   # (read_forces: the king's danger now)
        for inv in self.invitations():
            move = self.offers().get(inv[0])
            if move is None:
                continue
            b = plans._after(plans.turned(self.board, me), move)
            if self.danger_read:
                out.append(danger(b, me))
            if getattr(self, "mates_read", False) and self.qualifies(self.board, move, b):
                out.append((b.to_fen(), b.to_fen(), mate_oracle.DEPTH))
        return out

    def submit(self):
        for key, f_, d_ in asks_of(self):
            if key in mate_oracle._cache or key in pending:
                continue
            bb = chess.Board(f_)
            if not bb.is_valid() or bb.is_game_over():
                continue   # (left to the oracle's own path)
            pending[key] = ex.submit(read, (key, f_, d_))
            PREFETCH["jobs"] = PREFETCH.get("jobs", 0) + 1

    o_fm = mate_oracle.forced_mate

    def forced_mate(fen, colour=chess.WHITE, depth=None):   # (a search begun for its key: waited for here, only when it's needed)
        key = fen if depth is None else (fen, depth)
        fut = pending.pop(key, None)
        if fut is not None and key not in mate_oracle._cache:
            import time as _t
            t0_ = _t.perf_counter()
            k_, ok, score = fut.result()
            PREFETCH["wait_s"] = PREFETCH.get("wait_s", 0.0) + _t.perf_counter() - t0_
            if ok:
                if check:
                    import js
                    m2 = js.sfMate(fen, mate_oracle.DEPTH if depth is None else depth)
                    again = (int(m2), chess.Board(fen).turn) if isinstance(m2, (int, float)) and m2 else None
                    CHECK["prefetch"][0 if again == score else 1] += 1
                mate_oracle._cache[key] = score
        return o_fm(fen, colour, depth)
    mate_oracle.forced_mate = forced_mate

    o_pp = plansworld.PlansWorld.push_predictions

    def push_predictions(self):
        if self.invitations():
            submit(self)
        return o_pp(self)
    plansworld.PlansWorld.push_predictions = push_predictions

    import gameworld
    o_act = gameworld.GameWorld.act

    def act(self, inv=None, hold=False):   # (the searches for the position a move leaves begun at once, in the background)
        out = o_act(self, inv, hold)
        if inv is not None and not self.__dict__.get("dreaming") and not self.__dict__.get("imagining"):
            from chessduel import NAME
            me_ = plansworld.seat(self)[0]
            if self.board.turn == me_:   # (the mind's to move now: its moves on offer read from its side, the actor put back after)
                actor_ = self.actor
                self.actor = NAME[me_]
                try:
                    submit(self)
                finally:
                    self.actor = actor_
        return out
    gameworld.GameWorld.act = act


PREFETCH = {}
