"""Play the strongest measured chess mind, on v4's Rust core, in a tkinter window (cognitivechess_v4).

The mind: the play app's build on today's code — match_server.py --code today --app, the build PLAN.md "Strength" measured at
23.6% Stockfish top-1 against the site mind and 4-0 — on v4's core (--core v4: core/mind_core and core/world_core; its state identical
to the pure build's, PLAN.md R2-R4). It is built here, in this process, by the same calls match_server.py makes for that command
line (setup, then new), and played as the page plays it (web_chess.Game: human, think), its explanation (why.explain, as the page
shows it) in the Why panel after each move, newest first.

- Territory assumptions (territory_assumptions.py, the user's design: what the mind counts as territory as SOV molecules, challenged
  through the tool) run on the core too, as the box says (on by default): the kernel core/kernel_build_ta carries the serve_hook
  (territorialchess, 2026-12-03) and the ask-experiment branch of Inquiry.suggest (inquiry.rs, 2026-12-03; Params.ask_experiments), the
  two pieces the core lacked; ta_core_check.py showed the core and the pure mind identical slice by slice with the module on. An ask
  the mind makes during a move is written under that move's explanation.
- Your colour, then New mind: a fresh mind for the other colour (a seed from the clock, or the one in the seed box).
- Click a piece, then where it goes (promotion: the "promote to" box). The mind thinks in a background thread, slice by slice, the
  status line showing each slice; the window never reads the Rust board, only positions the worker thread sends it.
- Blunder check: Stockfish's verdict on each of the mind's moves, for the person watching, never for the mind.
- New game: the same mind, lifelong, the board set back (it sees the end first); the mind is saved first, as the game left it
  (mind_g<game>_m<half-moves>_end.pkl). Save mind: save_mind.save at any moment, to this run's trace folder (play_core_traces/<start>/),
  next to games.pgn and why.txt. Closing the window saves nothing.
Run: cd cognitivechess_v4; set PYTHONHASHSEED=0; python -X utf8 play_core.py"""
import os
import queue
import sys
import threading
import time
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
TRACES = Path(HERE) / "play_core_traces"


def setup():
    """The process as match_server.py --code today --app --core v4 sets it up, in that order: r0.setup (today's code and the site's
    Rust kernels), the page's web_chess from the bundle, the play app's module switches (play_turn.switches), then v4's core: the
    world's readings installed once a process, the mind's core at each new mind (new). -> the mind_core module"""
    os.environ["R0_FAST"] = "1"
    os.environ.pop("PYTHONPATH", None)
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import r0
    r0.setup("today")
    sys.path.insert(0, os.path.join(r0.V2, "traces", "gf_new"))
    sys.path.append(os.path.join(r0.SITE, "app", "cognitivechess_v2"))
    import chess  # noqa: F401
    import web_chess  # noqa: F401
    import play_turn
    play_turn.switches()
    os.environ.setdefault("MIND_TICK_DIR", os.path.join(HERE, "core", "kernel_build_ta"))   # (the kernel with the hook and the ask)
    sys.path.insert(0, os.path.join(HERE, "core"))
    import mind_core
    import world_core
    world_core.install()
    return mind_core


def new(mind_core, seed, human_white, assumptions=True, depth=12):
    """A fresh mind as match_server.py builds one for ("new", seed) with --code today --app --core v4: the page's Game on today's code,
    the play app's switches, the core installed; with assumptions, territory_assumptions installed on the core as
    territorialchess/harness.py wires it (core, _hook): a stub stands as the Python serve the module wraps, and the core's serve_hook
    runs the module's chain on the core's own served. -> web_chess.Game"""
    import match_server
    import r0
    g = r0.build("today", int(seed), {}, human_white=human_white)
    match_server.app_switches(g)
    mind_core.install(g.a)
    if assumptions:
        import territory_assumptions
        terr = g.a.mind.territory
        terr.__dict__["serve"] = lambda: (None if terr.__dict__.get("_core_served") is None else dict(terr.__dict__["_core_served"]))
        g.a.trusted_effects = True
        territory_assumptions.install(g, depth=depth)

        def serve_hook(base):
            terr.__dict__["_core_served"] = base
            return terr.serve()
        terr.__dict__["serve_hook"] = serve_hook
    return g


def asks_text(g, since):
    """The territory assumptions asked since `since` (an index into the module's asked list), as lines for the Why panel."""
    st = g.a.__dict__.get("territory_assumptions")
    if not st:
        return []
    out = []
    for x in st["asked"][since:]:
        verdict = "misled here" if x["sign"] < 0 else "pointed right here" if x["sign"] > 0 else "can't tell here"
        out.append(f"   asked the tool whether counting '{x['kind']}' as territory is right: {verdict}"
                   f" ({x['slices']} slices; trust {x['trust_before']} -> {x.get('trust_after', x['trust_before'])})")
    return out


SQ, MARGIN = 72, 28
GLYPH = {"k": "♚", "q": "♛", "r": "♜", "b": "♝", "n": "♞", "p": "♟"}
OUTLINE = {"k": "♔", "q": "♕", "r": "♖", "b": "♗", "n": "♘", "p": "♙"}
NL = chr(10)
GERUND_COLOURS = {"free": "#7fd18b", "pressed": "#c9d1d9", "traded": "#f0a35e", "pinned": "#c39bff", "xrayed": "#a8a0ff",
                  "hanging": "#ff6b6b", "endangered": "#ff4040", "mated": "#ff2020"}
BG, PANEL, FG, DIM, ACCENT = "#1e1f22", "#2b2d30", "#dcdcdc", "#9aa0a6", "#3d6fb4"
BLUNDER_AT, MISTAKE_AT, INACCURACY_AT, ONLY_BY, JUDGE_DEPTH = 3.0, 1.0, 0.5, 1.0, 14   # (play_mind.py's blunder check)


def main(driver=None):
    """The window. driver: a function of the window, scheduled once it is up (play_core_check.py drives a game through it)."""
    mind_core = setup()
    import tkinter as tk
    from tkinter import ttk

    import chess
    import chess.pgn
    import web_chess
    from chessduel import NAME, WHITE

    class Play(tk.Tk):
        def dark(self):
            self.configure(bg=BG)
            st = ttk.Style(self)
            st.theme_use("clam")
            st.configure(".", background=BG, foreground=FG, fieldbackground=PANEL, bordercolor=PANEL, lightcolor=PANEL, darkcolor=PANEL,
                         troughcolor=PANEL, focuscolor=ACCENT, selectbackground=ACCENT, selectforeground=FG, insertcolor=FG)
            st.configure("TButton", background=PANEL, foreground=FG, padding=(8, 3))
            st.map("TButton", background=[("active", "#3a3d41"), ("pressed", ACCENT)])
            st.configure("TCheckbutton", background=BG, foreground=FG, indicatorbackground=PANEL, indicatorforeground=FG)
            st.map("TCheckbutton", background=[("active", BG)], indicatorbackground=[("selected", ACCENT)])
            st.configure("TCombobox", fieldbackground=PANEL, background=PANEL, foreground=FG, arrowcolor=FG)
            st.map("TCombobox", fieldbackground=[("readonly", PANEL)], foreground=[("readonly", FG)],
                   selectbackground=[("readonly", PANEL)], selectforeground=[("readonly", FG)])
            st.configure("TEntry", fieldbackground=PANEL, foreground=FG)
            st.configure("Vertical.TScrollbar", background=PANEL, troughcolor=BG, arrowcolor=FG)
            self.option_add("*TCombobox*Listbox.background", PANEL)
            self.option_add("*TCombobox*Listbox.foreground", FG)
            self.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
            self.option_add("*TCombobox*Listbox.selectForeground", FG)

        def __init__(self):
            super().__init__()
            self.dark()
            self.title("Play the Gerundelle chess mind (today's build, v4 Rust core, territory assumptions)")
            self.geometry("1700x900")
            self.q = queue.Queue()
            self.jobs = queue.Queue()   # (the mind's work, all of it on one thread: the core's objects are bound to the thread that
            self.busy = False           #  made them — mind_tick's pyclasses are unsendable — so the window never touches the mind)
            threading.Thread(target=self._worker, daemon=True).start()
            self.g = None
            self.me = None   # (the mind's colour)
            self.sel = None
            self.last = None
            self.snap = None   # (what the worker last sent of the position: fen, balance, games, the pieces' gerunds)
            self.explanations = []
            self.ucis = []   # (this game's moves in order, for games.pgn)
            self.marks = {}
            self.trace_dir = None
            self.blunders_on = True
            self.stuck = False

            top = ttk.Frame(self, padding=6)
            top.pack(fill="x")
            ttk.Label(top, text="You play").pack(side="left")
            self.colour = tk.StringVar(value="White")
            ttk.Combobox(top, textvariable=self.colour, values=("White", "Black"), width=6, state="readonly").pack(side="left", padx=4)
            ttk.Label(top, text="seed").pack(side="left", padx=(10, 2))
            self.seed = tk.StringVar(value="")
            ttk.Entry(top, textvariable=self.seed, width=6).pack(side="left")
            ttk.Button(top, text="New mind", command=self.new_mind).pack(side="left", padx=6)
            ttk.Button(top, text="New game", command=self.new_game).pack(side="left", padx=6)
            ttk.Button(top, text="Keep thinking", command=self.keep_thinking).pack(side="left", padx=6)
            ttk.Button(top, text="Save mind", command=self.save_mind).pack(side="left", padx=6)
            self.assumptions = tk.BooleanVar(value=True)   # (off only for a comparison: the mind as played is the one with them)
            ttk.Checkbutton(top, text="territory assumptions", variable=self.assumptions).pack(side="left", padx=6)
            self.blunders = tk.BooleanVar(value=True)
            ttk.Checkbutton(top, text="blunder check", variable=self.blunders,
                            command=lambda: setattr(self, "blunders_on", self.blunders.get())).pack(side="left", padx=6)
            self.show_gerunds = tk.BooleanVar(value=True)
            ttk.Checkbutton(top, text="gerunds", variable=self.show_gerunds, command=self.draw).pack(side="left", padx=6)
            ttk.Label(top, text="promote to").pack(side="left", padx=(16, 2))
            self.promo = tk.StringVar(value="q")
            ttk.Combobox(top, textvariable=self.promo, values=("q", "r", "b", "n"), width=3, state="readonly").pack(side="left")
            self.status = ttk.Label(top, text="Choose your colour and press New mind.", font=("Segoe UI", 10))
            self.status.pack(side="left", padx=16)

            body = ttk.Frame(self, padding=6)
            body.pack(fill="both", expand=True)
            size = 8 * SQ + 2 * MARGIN
            self.canvas = tk.Canvas(body, width=size, height=size, bg=BG, highlightthickness=0)
            self.canvas.pack(side="left", anchor="n")
            self.canvas.bind("<Button-1>", self.click)
            side = ttk.Frame(body, padding=(14, 0))
            side.pack(side="left", fill="both", expand=True)
            self.info = ttk.Label(side, text="", font=("Consolas", 10), justify="left")
            self.info.pack(anchor="nw")
            ttk.Label(side, text="Moves", font=("Segoe UI", 10, "bold")).pack(anchor="nw", pady=(8, 0))
            self.moves = tk.Text(side, width=120, height=4, font=("Consolas", 9), wrap="word", bg=PANEL, fg=FG, insertbackground=FG,
                                 selectbackground=ACCENT, relief="flat", highlightthickness=0)
            self.moves.pack(anchor="nw", fill="x")
            head = ttk.Frame(side)
            head.pack(anchor="nw", pady=(10, 0), fill="x")
            ttk.Label(head, text="Why (the mind's moves, newest first)", font=("Segoe UI", 10, "bold")).pack(side="left")
            ttk.Button(head, text="Copy", command=self.copy_why).pack(side="left", padx=8)
            self.copied = ttk.Label(head, text="")
            self.copied.pack(side="left")
            box = ttk.Frame(side)
            box.pack(anchor="nw", fill="both", expand=True)
            self.why = tk.Text(box, width=120, height=30, font=("Consolas", 9), wrap="word", bg=PANEL, fg=FG, insertbackground=FG,
                               selectbackground=ACCENT, relief="flat", highlightthickness=0)
            sc = ttk.Scrollbar(box, command=self.why.yview)
            self.why.configure(yscrollcommand=sc.set)
            self.why.pack(side="left", fill="both", expand=True)
            sc.pack(side="left", fill="y")
            self.draw()
            self.after(100, self.poll)
            self.protocol("WM_DELETE_WINDOW", self.close)

        # ---- the mind, in a background thread ----------------------------------------------------------------------------
        def run(self, fn, *args):
            if self.busy:
                return
            self.busy = True
            self.jobs.put((fn, args))

        def _worker(self):
            while True:
                fn, args = self.jobs.get()
                try:
                    fn(*args)
                except BaseException as x:   # (shown, not swallowed: the app stays up; BaseException: a core panic is one)
                    import traceback
                    self.q.put(("status", f"error: {type(x).__name__}: {x}"))
                    self.q.put(("why", traceback.format_exc()))
                finally:
                    self.q.put(("done", None))

        def _post_board(self):
            """The position and what the window shows of the world, read here on the mind's thread and sent: the window never reads
            the Rust board or the mind."""
            g = self.g
            w = g.w
            snap = dict(fen=w.board.to_fen(), games=len(w.games), balance="?", gerund_at={}, home_at={}, blocked_at={})
            try:
                snap["balance"] = f"{w.material() - w.start_material:+d}"
            except Exception:
                pass
            try:
                shown, where = dict(w.shown), dict(w.where)
                for o, sq_ in where.items():
                    if sq_ is None:
                        continue
                    if shown.get(f"{o}_bearing"):
                        snap["gerund_at"][sq_] = shown[f"{o}_bearing"]
                    if shown.get(f"{o}_developed"):
                        snap["home_at"][sq_] = shown[f"{o}_developed"]
                    bl = sorted(k.rsplit("_way_", 1)[1] for k, v in shown.items()
                                if k.startswith(f"{o}_way_") and isinstance(v, str) and v.startswith("blocked_by_"))
                    if bl:
                        snap["blocked_at"][sq_] = bl
            except Exception:
                pass
            self.q.put(("board", snap))

        def _build(self, human_white, seed, assumptions):
            self.q.put(("status", "building a fresh mind on the Rust core..."))
            t0 = time.time()
            g = new(mind_core, seed, human_white, assumptions=assumptions)
            self.g, self.me = g, g.me
            self.with_assumptions = assumptions
            self.trace_dir = TRACES / time.strftime("%Y%m%d_%H%M%S")
            self.trace_dir.mkdir(parents=True, exist_ok=True)
            self.explanations, self.ucis, self.marks, self.last, self.stuck = [], [], {}, None, False
            self._post_board()
            self.q.put(("why", None))
            self.q.put(("status", f"a fresh mind (seed {seed}, today's build, v4 core{', territory assumptions' if assumptions else ''}; "
                                  f"{time.time() - t0:.1f}s) plays {NAME[self.me]}." + (" Your move." if g.w.board.turn != self.me else "")))
            if g.w.board.turn == self.me:
                self._mind_turn()

        def _mind_turn(self):
            g = self.g
            w = g.w
            b0 = chess.Board(w.board.to_fen())
            fen0 = b0.fen()
            n_expl = len(g.explanations)
            n_asked = len((g.a.__dict__.get("territory_assumptions") or {}).get("asked", ()))
            for s in range(web_chess.MAX_SLICES):
                g.think()
                self.q.put(("status", g.status))
                if g.over() or chess.Board(w.board.to_fen()).board_fen() != b0.board_fen():
                    break
            moved = len(g.explanations) > n_expl
            if moved:
                text = g.explanations[-1]
                uci = g.last
                if self.blunders_on:
                    verdict, mark = self.judge(fen0, uci)
                    if mark:
                        self.marks[len(self.ucis)] = mark
                    if verdict:
                        head, rest = (text.split(NL, 1) + [""])[:2]
                        text = head + NL + verdict + (NL + rest if rest else "")
                asked = asks_text(g, n_asked)
                if asked:
                    head, rest = (text.split(NL, 1) + [""])[:2]
                    text = head + NL + NL.join(asked) + (NL + rest if rest else "")
                self.explanations.append(text)
                self.ucis.append(uci)
                self.last = uci
                try:
                    with open(self.trace_dir / "why.txt", "a", encoding="utf-8") as fh:
                        fh.write(text + NL + NL)
                except OSError:
                    pass
                self._post_board()
                self.q.put(("why", None))
                self.stuck = False
            elif not g.over():
                self.stuck = True   # (no move in MAX_SLICES: the turn left open, Keep thinking goes on)
                self.q.put(("status", f"the mind made no move in {web_chess.MAX_SLICES} slices; Keep thinking, or New game"))
                return
            self._ended()

        def _ended(self):
            g = self.g
            end = g.end_text()
            if end:
                self.save_game(end)
                self.q.put(("status", end))

        def _human(self, move):
            g = self.g
            g.human(move.uci())
            self.ucis.append(move.uci())
            self.last = move.uci()
            self._post_board()
            if g.over():
                self._ended()
                return
            self._mind_turn()

        def _new_game(self):
            g = self.g
            if self.ucis:
                self.save_game(g.end_text() or "unfinished")
            self._save_mind(suffix="_end")   # (the mind as the game left it, finished or not, before its world is set back)
            self.q.put(("status", "the mind sees the game's end; its world is set back..."))
            g.new_game()
            self.ucis, self.marks, self.last, self.stuck = [], {}, None, False
            if g.last:   # (it moved in the slice that set its world back: White's first move)
                self.ucis.append(g.last)
                self.last = g.last
            self._post_board()
            self.q.put(("status", g.status))
            if g.w.board.turn == self.me and not g.w.moved:
                self._mind_turn()

        def _save_mind(self, suffix=""):
            """The mind saved (save_mind.save) into this run's folder: on Save mind, and at every New game before the world is set back
            (mind_g<game>_m<half-moves>_end.pkl), so an unfinished game's mind is never lost with the window."""
            import save_mind
            path = self.trace_dir / f"mind_g{len(self.g.w.games) + 1}_m{len(self.ucis):03}{suffix}.pkl"
            t0 = time.time()
            terr_ = self.g.a.mind.territory.__dict__   # (the core hook's closures set aside while the mind is pickled: territorialchess/live.py)
            held_t = {k_: terr_.pop(k_) for k_ in ("serve_hook", "_core_served") if k_ in terr_}
            try:
                save_mind.save(self.g, str(path))
            finally:
                terr_.update(held_t)
            self.q.put(("status", f"mind saved: {path.relative_to(Path(HERE)).as_posix()} ({time.time() - t0:.1f}s)"))

        # ---- the window ------------------------------------------------------------------------------------------------------
        def new_mind(self):
            seed_text = self.seed.get().strip()
            seed = int(seed_text) if seed_text.isdigit() else int(time.time()) % 1000
            self.why.delete("1.0", "end")
            self.run(self._build, self.colour.get() == "White", seed, self.assumptions.get())

        def new_game(self):
            if self.g is not None:
                self.run(self._new_game)

        def keep_thinking(self):
            if self.g is not None and self.stuck and self.snap and chess.Board(self.snap["fen"]).turn == self.me:
                self.run(self._mind_turn)

        def save_mind(self):
            if self.g is not None:
                self.run(self._save_mind)

        def poll(self):
            try:
                self._poll_once()
            except Exception as x:   # (one update failing never stops the window's updates)
                try:
                    self.status.config(text=f"(display error: {type(x).__name__}: {x})")
                except Exception:
                    pass
            self.after(100, self.poll)

        def _poll_once(self):
            try:
                while True:
                    kind, x = self.q.get_nowait()
                    if kind == "status":
                        self.status.config(text=x)
                    elif kind == "board":
                        self.snap = x
                        self.draw()
                    elif kind == "why":
                        self.why.delete("1.0", "end")
                        self.why.insert("end", x if x else "\n\n".join(reversed(self.explanations)))
                    elif kind == "done":
                        self.busy = False
            except queue.Empty:
                pass

        def sq_at(self, x, y):
            f, r = int((x - MARGIN) // SQ), 7 - int((y - MARGIN) // SQ)
            if not (0 <= f < 8 and 0 <= r < 8):
                return None
            if self.g is not None and self.me == WHITE:   # (you play Black: the board flipped)
                f, r = 7 - f, 7 - r
            return chess.square(f, r)

        def click(self, ev):
            if self.busy or self.g is None or self.snap is None:
                return
            b = chess.Board(self.snap["fen"])   # (the position the worker sent: the window never reads the Rust board)
            if b.turn == self.me or b.is_game_over():
                return
            sq = self.sq_at(ev.x, ev.y)
            if sq is None:
                return
            if self.sel is None:
                p = b.piece_at(sq)
                if p and p.color == b.turn:
                    self.sel = sq
                    self.draw()
                return
            uci = chess.square_name(self.sel) + chess.square_name(sq)
            cands = [m for m in b.legal_moves if m.uci()[:4] == uci]
            self.sel = None
            if not cands:
                p = b.piece_at(sq)
                if p and p.color == b.turn:
                    self.sel = sq
                self.draw()
                return
            move = next((m for m in cands if m.uci()[4:] == self.promo.get()), cands[0]) if len(cands) > 1 else cands[0]
            self.run(self._human, move)

        def draw(self):
            c = self.canvas
            c.delete("all")
            snap = self.snap or {}
            b = chess.Board(snap.get("fen") or chess.STARTING_FEN)
            flip = self.g is not None and self.me == WHITE
            lm = chess.Move.from_uci(self.last) if self.last else None
            king = b.king(b.turn) if b.is_check() else None
            gerund_at, blocked_at, home_at = {}, {}, {}
            if snap and self.show_gerunds.get():
                gerund_at, blocked_at, home_at = snap["gerund_at"], snap["blocked_at"], snap["home_at"]
            for sq in chess.SQUARES:
                f, r = chess.square_file(sq), chess.square_rank(sq)
                df, dr = (7 - f, 7 - r) if flip else (f, r)
                x, y = MARGIN + df * SQ, MARGIN + (7 - dr) * SQ
                light = (f + r) % 2 == 1
                col = "#9eabb8" if light else "#64748a"
                if lm and sq in (lm.from_square, lm.to_square):
                    col = "#b3b98a" if light else "#848c5c"
                if sq == self.sel:
                    col = "#6f9fd4"
                if sq == king:
                    col = "#c95454"
                c.create_rectangle(x, y, x + SQ, y + SQ, fill=col, outline="")
                p = b.piece_at(sq)
                if p:
                    s = p.symbol().lower()
                    cx, cy = x + SQ / 2, y + SQ / 2 + 2
                    if p.color:
                        c.create_text(cx, cy, text=GLYPH[s], font=("Segoe UI Symbol", 44), fill="white")
                        c.create_text(cx, cy, text=OUTLINE[s], font=("Segoe UI Symbol", 44), fill="black")
                    else:
                        c.create_text(cx, cy, text=GLYPH[s], font=("Segoe UI Symbol", 44), fill="black")
                    gd = gerund_at.get(sq)
                    if gd:
                        col_ = GERUND_COLOURS.get(gd, FG)
                        text_ = gd + (f" · {'dev' if home_at[sq] == 'developed' else home_at[sq]}" if sq in home_at else "")
                        c.create_rectangle(x + 2, y + SQ - 16, x + SQ - 2, y + SQ - 2, fill="#16171a", outline=col_)
                        c.create_text(x + SQ / 2, y + SQ - 9, text=text_, font=("Segoe UI", 7, "bold"), fill=col_)
                    bl = blocked_at.get(sq)
                    if bl:
                        c.create_text(x + SQ - 4, y + 4, text="⊘ " + " ".join(bl), anchor="ne", font=("Segoe UI", 7), fill="#e0c060")
            for i in range(8):
                files = "hgfedcba" if flip else "abcdefgh"
                c.create_text(MARGIN + i * SQ + SQ / 2, MARGIN + 8 * SQ + 14, text=files[i], font=("Segoe UI", 11), fill=DIM)
                c.create_text(MARGIN / 2, MARGIN + i * SQ + SQ / 2, text=str(i + 1 if flip else 8 - i), font=("Segoe UI", 11), fill=DIM)
            if snap:
                self.info.config(text=f"you: {NAME[not self.me]}   mind: {NAME[self.me]}   half-moves {len(self.ucis)}   "
                                      f"White's balance {snap['balance']}   games played {snap['games']}\nFEN {b.fen()}")
                self.moves.delete("1.0", "end")
                self.moves.insert("end", self.annotated())

        def annotated(self):
            b = chess.Board()
            out = []
            for i, u in enumerate(self.ucis):
                m = chess.Move.from_uci(u)
                if m not in b.legal_moves:
                    break
                san = b.san(m) + self.marks.get(i, "")
                out.append((f"{i // 2 + 1}. " if i % 2 == 0 else "") + san)
                b.push(m)
            return " ".join(out)

        def save_game(self, why_):
            try:
                b = chess.Board()
                for u in self.ucis:
                    m = chess.Move.from_uci(u)
                    if m not in b.legal_moves:
                        break
                    b.push(m)
                game = chess.pgn.Game.from_board(b)
                mind = "Gerundelle (today's build, v4 core)"
                game.headers.update(White="you" if self.me != WHITE else mind, Black=mind if self.me != WHITE else "you",
                                    Result=b.result(claim_draw=False), Round=str(len(self.g.w.games) + 1), Event=why_)
                with open(self.trace_dir / "games.pgn", "a", encoding="utf-8") as fh:
                    print(game, file=fh)
                    print(file=fh)
            except Exception as x:
                self.q.put(("status", f"(the game not saved: {type(x).__name__}: {x})"))

        def copy_why(self):
            self.clipboard_clear()
            self.clipboard_append(self.why.get("1.0", "end"))
            self.copied.config(text="copied")
            self.after(1500, lambda: self.copied.config(text=""))

        def judge(self, fen, uci):
            """The blunder check: Stockfish's verdict on the mind's move, its loss against the best move in pawns, for the person
            playing it, never for the mind (its own engine; nothing written to the mind or world). -> (a line for the Why panel, mark)"""
            import chess.engine
            try:
                if self.__dict__.get("_judge_eng") is None:
                    self._judge_eng = chess.engine.SimpleEngine.popen_uci(os.environ["SITE_SF"])
                    self._judge_eng.configure({"Threads": 1})
                eng = self._judge_eng
                b = chess.Board(fen)
                lim = chess.engine.Limit(depth=JUDGE_DEPTH)
                two = eng.analyse(b, lim, multipv=2)
                best = two[0]
                bm = best["pv"][0] if best.get("pv") else None
                second = two[1]["score"].pov(b.turn).score(mate_score=3000) if len(two) > 1 else None
                s_best = best["score"].pov(b.turn).score(mate_score=3000)
                b2 = b.copy()
                b2.push(chess.Move.from_uci(uci))
                s_after = -eng.analyse(b2, lim)["score"].pov(b2.turn).score(mate_score=3000) if not b2.is_game_over() else (
                    3000 if b2.is_checkmate() else 0)
                loss = max(0.0, (s_best - s_after) / 100) if bm is None or bm.uci() != uci else 0.0
                kind = ("BLUNDER" if loss >= BLUNDER_AT else "mistake" if loss >= MISTAKE_AT else
                        "inaccuracy" if loss >= INACCURACY_AT else "ok")
                only = bm is not None and bm.uci() == uci and second is not None and (s_best - second) / 100 >= ONLY_BY
                mark = {"BLUNDER": "??", "mistake": "?", "inaccuracy": "?!"}.get(kind, "!" if only else "")
                if only:
                    kind = "the only good move"
                best_san = b.san(bm) if bm is not None else "?"
                return (f"   {kind} (Stockfish depth {JUDGE_DEPTH}, not seen by the mind): loses {loss:.2f} against {best_san}"
                        f" (eval after, its side: {s_after / 100:+.2f})"), mark
            except Exception as x:
                return f"   (blunder check failed: {type(x).__name__}: {x})", ""

        def close(self):
            try:
                if self.__dict__.get("_judge_eng") is not None:
                    self._judge_eng.quit()
            except Exception:
                pass
            try:
                js = sys.modules.get("js")   # (the world's own engine for forced mates, as match_server.py closes it)
                if js is not None and getattr(js, "_eng", None) is not None:
                    js._eng.quit()
            except Exception:
                pass
            self.destroy()
            os._exit(0)

    app = Play()
    if driver is not None:
        app.after(500, lambda: driver(app))
    app.mainloop()


if __name__ == "__main__":
    main()
