"""The territory and gerund editor: a window over the debugger's mind in which a person composes a territory from the world's own
primitives — the object (squares picked on the board, or a named set; or a side's pieces), the counted force relation, the measure (mine
against theirs, or a count), the gerund ladder (three doings named and coloured, each at a level held / contested / lost), whose (mine as
a standing balance; theirs to stop), granularity, weight, foundations, for good — sees what it reads on the board now (the object
outlined, every square tinted by who presses it, the counts, the doing and the level), what each move on offer would do to it (arrows by
the level they bring) and their next move that would take it with the mind's moves that stop it (what needs to be stopped), and applies
it: the world reads it from then on and the mind adjusts by itself (edited_territory.py; DEBUGGER.md, "The territory and gerund editor").
Also here: the applied set (enable, update, remove, save, load) and the built-in mapping's own knobs (the profile's weights and centre
regions, the families pushed down).

The window never touches the mind: every read and every change is a job on the debugger's worker thread (play_core's discipline), and the
window draws what comes back. Opened from the debugger's top bar."""
import os
import tkinter as tk
from tkinter import filedialog, ttk

import edited_territory as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SETS_DIR = os.path.join(HERE, "territories")
NL = chr(10)
BG, PANEL, FG, DIM, ACCENT = "#1e1f22", "#2b2d30", "#dcdcdc", "#9aa0a6", "#3d6fb4"
SQ, MARGIN = 50, 18
GLYPH = {"k": "♚", "q": "♛", "r": "♜", "b": "♝", "n": "♞", "p": "♟"}
OUTLINE = {"k": "♔", "q": "♕", "r": "♖", "b": "♗", "n": "♘", "p": "♙"}
PALETTE = ["#7fd18b", "#f0a35e", "#ff6b6b", "#6f9fd4", "#c39bff", "#e0c060", "#6fd4c8", "#d46fb0", "#c9d1d9"]
LEVEL_COLOUR = {"held": "#7fd18b", "contested": "#f0a35e", "lost": "#ff6b6b"}


class EditorWindow(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app)
        self.app = app
        self.title("Territory and gerund editor (chess v4): compose a territory from the world's forces; the mind adjusts by itself")
        self.geometry("1720x940")
        self.configure(bg=BG)
        self.last_preview = None
        self.last_list = None
        self.custom = set()          # the custom square set, clicked on the board (absolute square names)
        self.doing_colours = [LEVEL_COLOUR["held"], LEVEL_COLOUR["contested"], LEVEL_COLOUR["lost"]]
        self.fen = (app.snap or {}).get("fen")
        self._build()
        self.request("list")
        self.protocol("WM_DELETE_WINDOW", self.close)

    # ---- the window's three columns ---------------------------------------------------------------------------------------------
    def _build(self):
        body = ttk.Frame(self, padding=6)
        body.pack(fill="both", expand=True)
        left = ttk.Frame(body)
        left.pack(side="left", anchor="n", fill="y")
        size = 8 * SQ + 2 * MARGIN
        ttk.Label(left, text="The board: click squares for a custom set; tints = who presses each square (green mine, red theirs, amber both)",
                  font=("Segoe UI", 9), wraplength=size).pack(anchor="w")
        self.canvas = tk.Canvas(left, width=size, height=size, bg=BG, highlightthickness=0)
        self.canvas.pack(anchor="n", pady=(2, 4))
        self.canvas.bind("<Button-1>", self.on_click)
        self.legend = ttk.Label(left, text="arrows: solid = a move of the mind's on offer, coloured by the level it brings the territory to;"
                                           " dashed red = their next move that takes it; dashed green = a move of the mind's now that stops it",
                                font=("Segoe UI", 8), wraplength=size, foreground=DIM)
        self.legend.pack(anchor="w")
        ttk.Label(left, text="Applied territories (select to edit)", font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(8, 0))
        self.library = tk.Listbox(left, height=8, font=("Consolas", 9), bg=PANEL, fg=FG, selectbackground=ACCENT, relief="flat",
                                  highlightthickness=0, exportselection=False)
        self.library.pack(fill="x")
        self.library.bind("<<ListboxSelect>>", self.on_select)
        row = ttk.Frame(left)
        row.pack(fill="x", pady=(4, 0))
        ttk.Button(row, text="Enable / disable", command=self.do_toggle).pack(side="left", padx=2)
        ttk.Button(row, text="Remove", command=self.do_remove).pack(side="left", padx=2)
        ttk.Button(row, text="Save set...", command=self.do_save).pack(side="left", padx=2)
        ttk.Button(row, text="Load set...", command=self.do_load).pack(side="left", padx=2)
        self.status = ttk.Label(left, text="", font=("Segoe UI", 9), wraplength=size, foreground=DIM)
        self.status.pack(anchor="w", pady=(6, 0))

        mid = ttk.Frame(body, padding=(12, 0))
        mid.pack(side="left", anchor="n", fill="y")
        self._form(mid)

        right = ttk.Frame(body)
        right.pack(side="left", fill="both", expand=True, padx=(12, 0))
        ttk.Label(right, text="What it reads now, and what the moves would do to it", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        self.preview = tk.Text(right, height=26, font=("Consolas", 9), wrap="word", bg=PANEL, fg=FG, insertbackground=FG, relief="flat",
                               highlightthickness=1, highlightbackground=ACCENT)
        self.preview.pack(fill="both", expand=True)
        ttk.Label(right, text="The built-in mapping (the profile's knobs: `key value` per line; `center.<region> value`; "
                              "`foundations a,b`; `off family,family`)", font=("Segoe UI", 10, "bold"), wraplength=700).pack(anchor="w", pady=(8, 0))
        self.mapping = tk.Text(right, height=9, font=("Consolas", 9), wrap="word", bg=PANEL, fg=FG, insertbackground=FG, relief="flat",
                               highlightthickness=0)
        self.mapping.pack(fill="x")
        row2 = ttk.Frame(right)
        row2.pack(fill="x", pady=(4, 0))
        ttk.Button(row2, text="Apply mapping", command=self.do_mapping).pack(side="left", padx=2)
        ttk.Button(row2, text="Reload mapping", command=lambda: self.request("list")).pack(side="left", padx=2)
        ttk.Label(row2, text="families: " + ", ".join(ET.FAMILIES_OFF), font=("Segoe UI", 8), foreground=DIM, wraplength=560).pack(side="left", padx=8)
        self.draw()

    def _form(self, f):
        r = [0]

        def row(label, widget_fn):
            ttk.Label(f, text=label).grid(row=r[0], column=0, sticky="nw", pady=2)
            w = widget_fn(f)
            w.grid(row=r[0], column=1, sticky="w", pady=2)
            r[0] += 1
            return w
        ttk.Label(f, text="Compose a territory", font=("Segoe UI", 10, "bold")).grid(row=r[0], column=0, columnspan=2, sticky="w")
        r[0] += 1
        ex = ttk.Frame(f)
        ex.grid(row=r[0], column=0, columnspan=2, sticky="w", pady=(0, 6))
        r[0] += 1
        ttk.Label(ex, text="start from").pack(side="left")
        self.example = tk.StringVar(value=list(ET.EXAMPLES)[0])
        ttk.Combobox(ex, textvariable=self.example, values=list(ET.EXAMPLES), width=18, state="readonly").pack(side="left", padx=4)
        ttk.Button(ex, text="Load example", command=lambda: self.load_example(self.example.get())).pack(side="left")
        ttk.Button(ex, text="Blank", command=lambda: self.from_territory(ET.new_territory("mine1", "my territory"))).pack(side="left", padx=4)

        self.v_name = tk.StringVar()
        self.v_title = tk.StringVar()
        row("name (one word: the kind's family)", lambda p: ttk.Entry(p, textvariable=self.v_name, width=24))
        row("title", lambda p: ttk.Entry(p, textvariable=self.v_title, width=34))
        self.v_okind = tk.StringVar(value="squares")

        def okind(p):
            fr = ttk.Frame(p)
            for v in ("squares", "pieces"):
                ttk.Radiobutton(fr, text=v, variable=self.v_okind, value=v, command=self.on_object_kind).pack(side="left", padx=(0, 10))
            return fr
        row("object", okind)
        self.v_set = tk.StringVar(value="core")
        self.cb_set = row("squares: the set", lambda p: ttk.Combobox(p, textvariable=self.v_set, values=list(ET.SQUARE_SETS), width=18, state="readonly"))
        self.cb_set.bind("<<ComboboxSelected>>", lambda e: (self.custom.clear() if self.v_set.get() != "custom" else None, self.draw(), self.update_sentence()))
        self.l_custom = row("custom squares (click the board)", lambda p: ttk.Label(p, text="(none)", wraplength=330, foreground=DIM))
        self.v_side = tk.StringVar(value="mine")
        row("pieces: whose", lambda p: ttk.Combobox(p, textvariable=self.v_side, values=["mine", "theirs"], width=8, state="readonly"))
        self.v_pieces = {}

        def pieces(p):
            fr = ttk.Frame(p)
            for i, k in enumerate(ET.PIECE_KINDS):
                var = tk.BooleanVar(value=(k == "bishop"))
                self.v_pieces[k] = var
                ttk.Checkbutton(fr, text=k, variable=var, command=self.update_sentence).grid(row=i // 5, column=i % 5, sticky="w", padx=(0, 6))
            return fr
        row("pieces: which", pieces)
        self.v_tests = {}

        def tests(p):
            fr = ttk.Frame(p)
            for i, k in enumerate(ET.PIECE_TESTS):
                var = tk.BooleanVar(value=False)
                self.v_tests[k] = var
                ttk.Checkbutton(fr, text=k.replace("_", " "), variable=var, command=self.update_sentence).grid(row=i // 4, column=i % 4, sticky="w", padx=(0, 6))
            return fr
        row("pieces: tests, all at once (relation 'all')", tests)
        self.v_rel = tk.StringVar(value="controls")
        self.cb_rel = row("force relation (counted)", lambda p: ttk.Combobox(p, textvariable=self.v_rel, values=list(ET.RELATIONS["squares"]), width=14, state="readonly"))
        self.cb_rel.bind("<<ComboboxSelected>>", lambda e: self.update_sentence())
        self.l_rel = row("", lambda p: ttk.Label(p, text="", foreground=DIM, wraplength=330))
        self.v_measure = tk.StringVar(value="compare")

        def measure(p):
            fr = ttk.Frame(p)
            for v, txt in (("compare", "mine against theirs"), ("count_mine", "my count"), ("count_theirs", "their count")):
                ttk.Radiobutton(fr, text=txt, variable=self.v_measure, value=v, command=self.update_sentence).pack(side="left", padx=(0, 8))
            return fr
        row("measure", measure)
        self.v_margin = tk.IntVar(value=1)
        self.v_hi = tk.IntVar(value=2)
        self.v_lo = tk.IntVar(value=1)

        def nums(p):
            fr = ttk.Frame(p)
            ttk.Label(fr, text="ahead by at least").pack(side="left")
            ttk.Spinbox(fr, from_=1, to=16, textvariable=self.v_margin, width=4, command=self.update_sentence).pack(side="left", padx=(2, 10))
            ttk.Label(fr, text="count thresholds: high").pack(side="left")
            ttk.Spinbox(fr, from_=0, to=32, textvariable=self.v_hi, width=4, command=self.update_sentence).pack(side="left", padx=2)
            ttk.Label(fr, text="low").pack(side="left")
            ttk.Spinbox(fr, from_=0, to=32, textvariable=self.v_lo, width=4, command=self.update_sentence).pack(side="left", padx=2)
            return fr
        row("", nums)
        self.v_gran = tk.StringVar(value="one")
        row("granularity", lambda p: ttk.Combobox(p, textvariable=self.v_gran, values=["one", "square", "piece"], width=8, state="readonly"))
        ttk.Label(f, text="The gerund ladder: three doings, first matching from the top (ahead / level / behind)", font=("Segoe UI", 9, "bold")).grid(
            row=r[0], column=0, columnspan=2, sticky="w", pady=(8, 2))
        r[0] += 1
        self.v_doing = []
        self.b_colour = []
        for i, (nm, lv) in enumerate((("mine", "held"), ("even", "contested"), ("theirs", "lost"))):
            vn, vl = tk.StringVar(value=nm), tk.StringVar(value=lv)
            self.v_doing.append((vn, vl))

            def ladder(p, i=i, vn=vn, vl=vl):
                fr = ttk.Frame(p)
                ttk.Label(fr, text=("if ahead:" if i == 0 else "if level:" if i == 1 else "if behind:") if True else "").pack(side="left")
                ttk.Entry(fr, textvariable=vn, width=12).pack(side="left", padx=4)
                ttk.Label(fr, text="is").pack(side="left")
                cb = ttk.Combobox(fr, textvariable=vl, values=list(ET.LEVELS), width=10, state="readonly")
                cb.pack(side="left", padx=4)
                cb.bind("<<ComboboxSelected>>", lambda e: self.update_sentence())
                b = tk.Button(fr, text="colour", width=7, bg=self.doing_colours[i], fg="#000", relief="flat", command=lambda i=i: self.cycle_colour(i))
                b.pack(side="left", padx=4)
                self.b_colour.append(b)
                return fr
            row(f"doing {i + 1}", ladder)
        self.v_standing = tk.BooleanVar(value=True)
        self.v_stop = tk.BooleanVar(value=True)

        def whose(p):
            fr = ttk.Frame(p)
            ttk.Checkbutton(fr, text="mine, as a standing balance (held / contested / lost by the doing)", variable=self.v_standing,
                            command=self.update_sentence).pack(anchor="w")
            ttk.Checkbutton(fr, text="theirs to stop: their next move that would take it to a lost doing (none / stoppable / unstoppable)",
                            variable=self.v_stop, command=self.update_sentence).pack(anchor="w")
            return fr
        row("whose", whose)
        self.v_weight = tk.DoubleVar(value=1.0)
        self.l_weight = None

        def weight(p):
            fr = ttk.Frame(p)
            sc = ttk.Scale(fr, from_=0.0, to=10.0, variable=self.v_weight, length=220, command=lambda v: self.l_weight.config(text=f"{float(v):.2f}"))
            sc.pack(side="left")
            self.l_weight = ttk.Label(fr, text="1.00", width=6)
            self.l_weight.pack(side="left", padx=4)
            return fr
        row("weight (what each region weighs)", weight)
        self.v_forgood = tk.BooleanVar(value=False)
        row("for good", lambda p: ttk.Checkbutton(p, text="once held, the mind's for ever (held, contested while not now)", variable=self.v_forgood,
                                                  command=self.update_sentence))
        self.v_found = {k: tk.BooleanVar(value=False) for k in ET.BUILTIN_FOUNDATIONS}

        def found(p):
            fr = ttk.Frame(p)
            for k, var in self.v_found.items():
                ttk.Checkbutton(fr, text=k, variable=var, command=self.update_sentence).pack(side="left", padx=(0, 8))
            return fr
        row("built on (counts once held)", found)
        self.lb_found = row("built on: applied territories", lambda p: tk.Listbox(p, height=3, width=30, selectmode="multiple", font=("Consolas", 9),
                                                                                  bg=PANEL, fg=FG, selectbackground=ACCENT, relief="flat",
                                                                                  highlightthickness=0, exportselection=False))
        self.sentence = ttk.Label(f, text="", wraplength=560, foreground=FG, font=("Segoe UI", 9, "italic"))
        self.sentence.grid(row=r[0], column=0, columnspan=2, sticky="w", pady=(8, 4))
        r[0] += 1
        btns = ttk.Frame(f)
        btns.grid(row=r[0], column=0, columnspan=2, sticky="w", pady=(4, 0))
        ttk.Button(btns, text="Preview", command=self.do_preview).pack(side="left", padx=2)
        ttk.Button(btns, text="Apply (the world reads it from now on)", command=self.do_apply).pack(side="left", padx=2)
        ttk.Button(btns, text="Update the selected", command=self.do_update).pack(side="left", padx=2)
        for var in (self.v_name, self.v_title, self.v_set, self.v_side, self.v_gran):
            var.trace_add("write", lambda *a: self.update_sentence())
        self.load_example(list(ET.EXAMPLES)[0])

    # ---- the form as a territory, and back --------------------------------------------------------------------------------------
    def to_territory(self, enabled=True):
        doings = [[vn.get().strip(), vl.get(), self.doing_colours[i]] for i, (vn, vl) in enumerate(self.v_doing)]
        found = [k for k, v in self.v_found.items() if v.get()]
        found += [self.lb_found.get(i) for i in self.lb_found.curselection()]
        return ET.new_territory(self.v_name.get().strip(), self.v_title.get().strip() or self.v_name.get().strip(), self.v_okind.get(),
                                self.v_set.get(), sorted(self.custom), self.v_side.get(),
                                [k for k, v in self.v_pieces.items() if v.get()], self.v_rel.get(), self.v_measure.get(),
                                self.v_margin.get(), (self.v_hi.get(), self.v_lo.get()), doings, self.v_standing.get(), self.v_stop.get(),
                                self.v_gran.get(), round(self.v_weight.get(), 2), self.v_forgood.get(), found, enabled,
                                [k for k, v in self.v_tests.items() if v.get()])

    def from_territory(self, t):
        o = t["object"]
        self.v_name.set(t["name"])
        self.v_title.set(t["title"])
        self.v_okind.set(o["kind"])
        self.v_set.set(o["set"])
        self.custom = set(o["squares"])
        self.v_side.set(o["side"])
        for k, v in self.v_pieces.items():
            v.set(k in o["pieces"])
        for k, v in self.v_tests.items():
            v.set(k in t.get("tests", ()))
        self.on_object_kind(keep_rel=t["relation"])
        self.v_measure.set(t["measure"])
        self.v_margin.set(t["margin"])
        self.v_hi.set(t["thresholds"][0])
        self.v_lo.set(t["thresholds"][1])
        self.v_gran.set(t["granularity"])
        for i, (nm, lv, col) in enumerate(t["doings"]):
            self.v_doing[i][0].set(nm)
            self.v_doing[i][1].set(lv)
            self.doing_colours[i] = col
            self.b_colour[i].config(bg=col)
        self.v_standing.set(t["whose"]["standing"])
        self.v_stop.set(t["whose"]["stop"])
        self.v_weight.set(t["weight"])
        self.l_weight.config(text=f"{t['weight']:.2f}")
        self.v_forgood.set(t["for_good"])
        for k, v in self.v_found.items():
            v.set(k in t["foundations"])
        self.lb_found.selection_clear(0, "end")
        for i in range(self.lb_found.size()):
            if self.lb_found.get(i) in t["foundations"]:
                self.lb_found.selection_set(i)
        self.update_sentence()
        self.draw()

    def load_example(self, name):
        fn = ET.EXAMPLES.get(name)
        if fn:
            self.from_territory(fn())
            self.status.config(text=f"the example '{name}' loaded into the form: Preview reads it on the board; Apply gives it to the world")

    def on_object_kind(self, keep_rel=None):
        kind = self.v_okind.get()
        vals = list(ET.RELATIONS[kind])
        self.cb_rel.config(values=vals)
        if keep_rel in vals:
            self.v_rel.set(keep_rel)
        elif self.v_rel.get() not in vals:
            self.v_rel.set(vals[0])
        self.update_sentence()

    def cycle_colour(self, i):
        cur = self.doing_colours[i]
        nxt = PALETTE[(PALETTE.index(cur) + 1) % len(PALETTE)] if cur in PALETTE else PALETTE[0]
        self.doing_colours[i] = nxt
        self.b_colour[i].config(bg=nxt)

    def update_sentence(self):
        try:
            t = self.to_territory()
            bad = ET.check_territory(t)
            self.sentence.config(text=(ET.describe(t) if not bad else "not yet applicable: " + "; ".join(bad)),
                                 foreground=FG if not bad else "#ff6b6b")
            self.l_rel.config(text=f"each {'square' if t['object']['kind'] == 'squares' else 'piece'} counted as: {ET.RELATION_WORDS[t['relation']]}")
            self.l_custom.config(text=" ".join(sorted(self.custom)) if self.custom else "(none: click squares; picking any makes the set custom)")
        except Exception as x:   # (a half-typed form)
            self.sentence.config(text=f"({x})", foreground=DIM)

    # ---- the board ---------------------------------------------------------------------------------------------------------------
    def on_click(self, ev):
        f = int((ev.x - MARGIN) // SQ)
        r = 7 - int((ev.y - MARGIN) // SQ)
        if not (0 <= f < 8 and 0 <= r < 8):
            return
        name = "abcdefgh"[f] + str(r + 1)
        if self.v_okind.get() != "squares":
            self.v_okind.set("squares")
            self.on_object_kind()
        if self.v_set.get() != "custom":   # picking a square turns the named set into a custom one seeded with its squares
            pv = self.last_preview or {}
            self.custom = set(pv.get("object") or ()) if pv.get("sentence") else set()
            self.v_set.set("custom")
        if name in self.custom:
            self.custom.discard(name)
        else:
            self.custom.add(name)
        self.update_sentence()
        self.draw()

    def draw(self):
        import chess
        c = self.canvas
        c.delete("all")
        fen = self.fen or (self.app.snap or {}).get("fen") or chess.STARTING_FEN
        b = chess.Board(fen)
        pv = self.last_preview or {}
        tint = pv.get("tint") or {}
        obj = set(pv.get("object") or ()) if (self.v_set.get() != "custom" or self.v_okind.get() != "squares") else set(self.custom)
        if self.v_okind.get() == "squares" and self.v_set.get() == "custom":
            obj = set(self.custom)

        def xy(sq):
            return MARGIN + chess.square_file(sq) * SQ, MARGIN + (7 - chess.square_rank(sq)) * SQ
        for sq in chess.SQUARES:
            x, y = xy(sq)
            light = (chess.square_file(sq) + chess.square_rank(sq)) % 2 == 1
            col = "#9eabb8" if light else "#64748a"
            tn = tint.get(chess.square_name(sq))
            if tn and tn != "none":
                col = {"mine": ("#8fbf96" if light else "#5f8f66"), "theirs": ("#c48a8a" if light else "#945a5a"),
                       "shared": ("#c9b27a" if light else "#99824a")}[tn]
            c.create_rectangle(x, y, x + SQ, y + SQ, fill=col, outline="")
            if chess.square_name(sq) in obj:
                c.create_rectangle(x + 2, y + 2, x + SQ - 2, y + SQ - 2, outline="#ffffff", width=2)
            p = b.piece_at(sq)
            if p:
                s = p.symbol().lower()
                cx, cy = x + SQ / 2, y + SQ / 2 + 1
                if p.color:
                    c.create_text(cx, cy, text=GLYPH[s], font=("Segoe UI Symbol", 28), fill="white")
                    c.create_text(cx, cy, text=OUTLINE[s], font=("Segoe UI Symbol", 28), fill="black")
                else:
                    c.create_text(cx, cy, text=GLYPH[s], font=("Segoe UI Symbol", 28), fill="black")
        for i in range(8):
            c.create_text(MARGIN + i * SQ + SQ / 2, MARGIN + 8 * SQ + 9, text="abcdefgh"[i], font=("Segoe UI", 9), fill=DIM)
            c.create_text(MARGIN / 2, MARGIN + i * SQ + SQ / 2, text=str(8 - i), font=("Segoe UI", 9), fill=DIM)
        arrows = []
        for u, ch in (pv.get("moves") or [])[:14]:
            worst = "held"
            for x in ch.values():
                if x["level"] == "lost" or (x["level"] == "contested" and worst == "held"):
                    worst = x["level"]
            arrows.append((u, LEVEL_COLOUR[worst], ()))
        for pr, x in (pv.get("plan") or {}).items():
            arrows += [(u, LEVEL_COLOUR["lost"], (6, 3)) for u in x["takes"][:8]]
            arrows += [(u, LEVEL_COLOUR["held"], (6, 3)) for u in x["stops"][:8]]
        seen = {}
        for u, col, dash in arrows:
            try:
                mv = chess.Move.from_uci(u)
            except ValueError:
                continue
            off = seen.get(u, 0) * 4
            seen[u] = seen.get(u, 0) + 1
            x0, y0 = xy(mv.from_square)
            x1, y1 = xy(mv.to_square)
            c.create_line(x0 + SQ / 2 + off, y0 + SQ / 2 + off, x1 + SQ / 2 + off, y1 + SQ / 2 + off, fill=col, width=3, arrow="last", dash=dash)

    # ---- jobs on the mind's thread -----------------------------------------------------------------------------------------------
    def request(self, kind, payload=None):
        app = self.app
        if app.stepper is None:
            self.status.config(text="no mind yet: New mind in the debugger first")
            return
        if app.busy:
            self.status.config(text="the mind is busy or paused at a step: finish the step (Step / Step slice) first")
            return
        self.status.config(text=f"{kind}...")
        app.run(self._job, kind, payload)

    def _job(self, kind, payload):
        """on the worker thread: the module's read or change; results back through the debugger's queue"""
        app = self.app
        sp = app.stepper
        g = sp.g
        try:
            if kind == "preview":
                res = ET.preview(g, payload, with_moves=True)
                app.q.put(("editor", ("preview", res)))
            elif kind in ("apply", "update"):
                t = ET.apply(g, payload) if kind == "apply" else ET.update(g, payload)
                ev = dict(cat="territory", line=f"t{sp.mind.t}: territory {kind}: {t['name']}. {ET.describe(t)}",
                          focus=ET.focus_text(g, t["name"]), viz=sp._territory_viz(t["name"]))
                app.q.put(("events", [ev]))
                app.q.put(("last_focus", ev))   # focused at once: the territory on the board (tints, the object, the arrows)
                sp.marks = sp._marks()   # (the change itself is the event above; the diff shouldn't repeat it)
                app.q.put(("editor", ("preview", ET.preview(g, t, with_moves=True))))
                app.q.put(("editor", ("list", self._listing(g))))
                app.q.put(("snap", sp.snapshot()))
            elif kind == "remove":
                t = ET.remove(g, payload)
                if t is not None:
                    ev = dict(cat="territory", line=f"t{sp.mind.t}: territory removed: {payload} (its rows stay as history)", focus=ET.describe(t))
                    app.q.put(("events", [ev]))
                    app.q.put(("last_focus", ev))
                    sp.marks = sp._marks()
                app.q.put(("editor", ("list", self._listing(g))))
                app.q.put(("snap", sp.snapshot()))
            elif kind == "toggle":
                st = ET.state(g)
                t = st["territories"].get(payload)
                if t is not None:
                    ET.enable(g, payload, not t.get("enabled", True))
                    sp.marks = sp._marks()
                app.q.put(("editor", ("list", self._listing(g))))
                app.q.put(("snap", sp.snapshot()))
            elif kind == "mapping":
                mp = ET.set_mapping(g, **payload)
                app.q.put(("events", [dict(cat="territory", line=f"t{sp.mind.t}: the built-in mapping changed: {mp['weights']}; centre {mp['center']};"
                                                                  f" pushed down {mp['off']}", focus="")]))
                sp.marks = sp._marks()
                app.q.put(("editor", ("list", self._listing(g))))
                app.q.put(("snap", sp.snapshot()))
            elif kind == "load":
                ts = ET.load_set(payload)
                for t in ts:
                    ET.apply(g, t)
                sp.marks = sp._marks()
                app.q.put(("events", [dict(cat="territory", line=f"t{sp.mind.t}: {len(ts)} territories loaded from {os.path.basename(payload)} and applied",
                                           focus=NL.join(ET.describe(t) for t in ts))]))
                app.q.put(("editor", ("list", self._listing(g))))
                app.q.put(("snap", sp.snapshot()))
            elif kind == "save":
                st = ET.state(g)
                ET.save_set(payload, [st["territories"][s] for s in st["order"]])
                app.q.put(("editor", ("status", f"saved {len(st['order'])} territories to {payload}")))
            elif kind == "list":
                app.q.put(("editor", ("list", self._listing(g))))
        except Exception as x:
            import traceback
            app.q.put(("editor", ("error", f"{type(x).__name__}: {x}")))
            try:
                with open(sp.trace_dir / "errors.txt", "a", encoding="utf-8") as fh:
                    fh.write(traceback.format_exc() + NL)
            except OSError:
                pass

    def _listing(self, g):
        st = ET.install(g)
        return dict(territories=[st["territories"][s] for s in st["order"]], mapping=ET.mapping_of(g), fen=g.w.board.to_fen())

    # ---- results back on the window's thread ----------------------------------------------------------------------------------------
    def receive(self, kind, payload):
        if kind == "preview":
            self.last_preview = payload
            self.fen = payload.get("fen") or self.fen
            self.render_preview(payload)
            self.draw()
            self.status.config(text="previewed" if payload.get("ok") else "the form has a problem (see the preview)")
        elif kind == "list":
            self.last_list = payload
            self.fen = payload.get("fen") or self.fen
            self.library.delete(0, "end")
            names = []
            for t in payload["territories"]:
                self.library.insert("end", f"{'on ' if t.get('enabled', True) else 'off'} {t['name']:16} {t['title'][:28]:28} w={t['weight']:g}")
                names.append(t["name"])
            cur = {self.lb_found.get(i) for i in self.lb_found.curselection()}
            self.lb_found.delete(0, "end")
            for n in names:
                self.lb_found.insert("end", n)
                if n in cur:
                    self.lb_found.selection_set("end")
            mp = payload["mapping"]
            self.mapping.delete("1.0", "end")
            lines = [f"{k} {v:g}" for k, v in sorted(mp["weights"].items())] + [f"center.{k} {v:g}" for k, v in sorted(mp["center"].items())]
            lines.append("foundations " + ",".join(mp["foundations"]))
            lines.append("off " + ",".join(mp["off"]))
            self.mapping.insert("end", NL.join(lines))
            self.status.config(text=f"{len(names)} applied territories; mapping {mp['name']}")
            self.draw()
        elif kind == "status":
            self.status.config(text=payload)
        elif kind == "error":
            self.status.config(text=payload)
            self.preview.insert("end", NL + payload + NL)
            self.preview.see("end")

    def render_preview(self, pv):
        p = self.preview
        p.delete("1.0", "end")
        if not pv.get("ok"):
            p.insert("end", "not applicable yet:" + NL + NL.join("  " + x for x in pv.get("problems", [])))
            return
        lines = [pv["sentence"], ""]
        lines.append("what it reads on the board now:")
        for r, x in pv["regions"].items():
            lines.append(f"  {r:34} mine {x['mine']:>2}  theirs {x['theirs']:>2}  -> doing '{x['doing']}' = {x['level']}  (weight {x['weight']:g})")
        if pv["plan"]:
            lines.append("theirs to stop (their next move that takes it to a lost doing):")
            for pr, x in pv["plan"].items():
                if x["doing"] == "none":
                    lines.append(f"  {pr:34} none: no move of theirs takes it next")
                else:
                    lines.append(f"  {pr:34} {x['doing']}: their {', '.join(x['takes'][:8])}" + (" ..." if len(x["takes"]) > 8 else "")
                                 + (f"; the mind's {', '.join(x['stops'][:8])} would stop it" if x["stops"] else "; no move of the mind's stops it"))
        lines.append("")
        if pv["moves"]:
            lines.append(f"moves of the mind's on offer that change it ({len(pv['moves'])}), the potential forces it will feel:")
            for u, ch in pv["moves"][:40]:
                lines.append(f"  {u:6} " + "; ".join(f"{(r.split('_', 1)[1] if r.startswith('plan_') else r)}: {c.get('was')} -> {c['doing']} ({c['level']})"
                                                     for r, c in ch.items()))
        else:
            lines.append("no move on offer changes it now (or it is not the mind's turn)")
        if pv["builtin"]:
            lines.append("")
            lines.append("the built-in readings on the same ground: " + ", ".join(f"{k} {v}" for k, v in sorted(pv["builtin"].items())))
        lines.append("")
        lines.append(f"timing: this preview {pv['timing'].get('seconds')} s; the world's last reading {pv['timing'].get('read_last')} s; "
                     f"last predictions {pv['timing'].get('predict_last')} s")
        p.insert("end", NL.join(lines))

    # ---- buttons ----------------------------------------------------------------------------------------------------------------
    def do_preview(self):
        self.request("preview", self.to_territory())

    def do_apply(self):
        t = self.to_territory()
        bad = ET.check_territory(t)
        if bad:
            self.status.config(text="; ".join(bad))
            return
        self.request("apply", t)

    def do_update(self):
        t = self.to_territory()
        bad = ET.check_territory(t)
        if bad:
            self.status.config(text="; ".join(bad))
            return
        self.request("update", t)

    def selected_slug(self):
        sel = self.library.curselection()
        if sel and self.last_list:
            return self.last_list["territories"][sel[0]]["name"]
        return self.v_name.get().strip() or None

    def do_remove(self):
        s = self.selected_slug()
        if s:
            self.request("remove", s)

    def do_toggle(self):
        s = self.selected_slug()
        if s:
            self.request("toggle", s)

    def on_select(self, ev):
        sel = self.library.curselection()
        if sel and self.last_list:
            self.from_territory(self.last_list["territories"][sel[0]])
            self.do_preview()

    def do_save(self):
        os.makedirs(SETS_DIR, exist_ok=True)
        path = filedialog.asksaveasfilename(parent=self, initialdir=SETS_DIR, defaultextension=".json", filetypes=[("territory set", "*.json")])
        if path:
            self.request("save", path)

    def do_load(self):
        os.makedirs(SETS_DIR, exist_ok=True)
        path = filedialog.askopenfilename(parent=self, initialdir=SETS_DIR, filetypes=[("territory set", "*.json")])
        if path:
            self.request("load", path)

    def do_mapping(self):
        weights, center, found, off = {}, {}, None, None
        for line in self.mapping.get("1.0", "end").splitlines():
            line = line.strip()
            if not line:
                continue
            k, _, v = line.partition(" ")
            v = v.strip()
            try:
                if k == "foundations":
                    found = [x.strip() for x in v.split(",") if x.strip()]
                elif k == "off":
                    off = [x.strip() for x in v.split(",") if x.strip()]
                elif k.startswith("center."):
                    center[k[len("center."):]] = float(v)
                else:
                    weights[k] = float(v)
            except ValueError:
                self.status.config(text=f"cannot read the line '{line}'")
                return
        self.request("mapping", dict(weights=weights, center=center, foundations=found, off=off if off is not None else []))

    def alive(self):
        try:
            return bool(self.winfo_exists())
        except tk.TclError:
            return False

    def close(self):
        try:
            self.app.editor = None
        except Exception:
            pass
        self.destroy()
