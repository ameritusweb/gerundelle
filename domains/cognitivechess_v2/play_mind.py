"""Play chess against a fresh Gerundelle mind, its explanations shown (the user, 2026-11-17: "I want a new tkinter app, where I can play
against a fresh mind, and show the explanations").

- Your colour, then New mind: a fresh mind on its own seat for the other colour (chessduel.new_mind: rung 4p's switches, v2's
  want-dreams), with coverage (plansworld.covers_read) and explained needs (Params.explained_needs) as the checkboxes say.
- Click a piece, then where it goes (promotion: the "promote to" box). Your move is played in the mind's world as the other side's
  move, as the league's duel and random Black play theirs.
- The mind thinks in a background thread, slice by slice until it moves; the status line shows each slice. After its move, its
  explanation (why.py: how it chose, what it wanted and avoided, what the move was predicted to do, the tournament's top) is added
  to the Why panel, newest first.
- Endings: the rules (checkmate, stalemate, insufficient material, threefold repetition, the fifty-move rule) and the 300 half-move
  cap; seventh-heaven resignation is off here. New game: the same mind, lifelong, the board set back (it sees the end first). New
  mind: a fresh one.
Run: set PYTHONHASHSEED=0; python -X utf8 play_mind.py"""
import os
import queue
import sys
import threading
from pathlib import Path
import time
import tkinter as tk
from tkinter import ttk

import chess

import mate_oracle
import rung4p
import why
from chessduel import BLACK, NAME, WHITE, new_mind
from plansworld import give, read_mate_passed, news_slice

SQ, MARGIN = 72, 28
GLYPH = {"k": "♚", "q": "♛", "r": "♜", "b": "♝", "n": "♞", "p": "♟"}
OUTLINE = {"k": "♔", "q": "♕", "r": "♖", "b": "♗", "n": "♘", "p": "♙"}
NL = chr(10)   # (a newline, for the blunder check's lines)
LEELA_NETS = ("small", "t3", "t3d2", "bt3")   # (engine_side.LC0_NETS: small 19 MB, t3 and t3d2 (distill2) 150 MB, bt3 190 MB)
MATE_END_CHOICES = ("off", "1", "2", "3", "4", "5", "6", "8", "10")
MATE_END_DEPTH = 20   # (the auto-end's own reading, apart from the mind's: depth 14 missed mates in 4-8 in the 2026-11-24 endgame, 20 found them)
VERSIONS = {"v3l": "lived_v3l", "v2": "lived_r0", "plain": None}   # (version -> evidence_vs_random arm; plain: the app's own setup)
MAX_SLICES = 400   # (a turn's cap on the mind's slices, so a stuck mind can't hang the app: it then passes the turn back as stuck)


GERUND_COLOURS = {"free": "#7fd18b", "pressed": "#c9d1d9", "traded": "#f0a35e", "pinned": "#c39bff", "xrayed": "#a8a0ff",
                  "hanging": "#ff6b6b", "endangered": "#ff4040", "mated": "#ff2020"}   # (a piece's bearing, by how much of it they'd win)
BG, PANEL, FG, DIM, ACCENT = "#1e1f22", "#2b2d30", "#dcdcdc", "#9aa0a6", "#3d6fb4"   # (dark mode: the user, 2026-11-24)


class Play(tk.Tk):
    def dark(self):
        """Dark mode for the whole window (ttk's clam theme, recoloured; the board keeps its squares)."""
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
        st.map("TCombobox", fieldbackground=[("readonly", PANEL)], foreground=[("readonly", FG)], selectbackground=[("readonly", PANEL)],
               selectforeground=[("readonly", FG)])
        st.configure("Vertical.TScrollbar", background=PANEL, troughcolor=BG, arrowcolor=FG)
        st.configure("Horizontal.TScale", background="#9aa6b3", troughcolor=PANEL, bordercolor="#55595e", lightcolor="#b8c2cc",
                     darkcolor="#6c7682")
        st.map("Horizontal.TScale", background=[("active", ACCENT)])
        self.option_add("*TCombobox*Listbox.background", PANEL)
        self.option_add("*TCombobox*Listbox.foreground", FG)
        self.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
        self.option_add("*TCombobox*Listbox.selectForeground", FG)

    def __init__(self):
        super().__init__()
        self.dark()
        self.title("Play a Gerundelle mind")
        self.geometry("1700x900")
        self.q = queue.Queue()
        self.busy = False
        self.a = self.w = None
        self.sel = None
        self.last = None
        self.explanations = []

        top = ttk.Frame(self, padding=6)
        top.pack(fill="x")
        ttk.Label(top, text="You play").pack(side="left")
        self.colour = tk.StringVar(value="White")
        ttk.Combobox(top, textvariable=self.colour, values=("White", "Black"), width=6, state="readonly").pack(side="left", padx=4)
        # every switch the user has decided on is on (the user, 2026-11-17: "you're supposed to turn on everything!!!"); the boxes
        # are there to turn one off for a comparison
        self.covers = tk.BooleanVar(value=True)
        self.explained = tk.BooleanVar(value=True)
        self.reach = tk.BooleanVar(value=True)
        ttk.Checkbutton(top, text="coverage", variable=self.covers).pack(side="left", padx=6)
        ttk.Checkbutton(top, text="explained needs", variable=self.explained).pack(side="left", padx=6)
        ttk.Checkbutton(top, text="patience counts reach", variable=self.reach).pack(side="left", padx=6)
        self.blunders = tk.BooleanVar(value=True)   # (the user, 2026-11-23: "why don't you have a blunder detector in the tkinter?")
        ttk.Checkbutton(top, text="blunder check", variable=self.blunders,
                        command=lambda: setattr(self, "blunders_on", self.blunders.get())).pack(side="left", padx=6)
        self.show_gerunds = tk.BooleanVar(value=True)   # (each piece's bearing gerund on the board: the user, 2026-11-24)
        ttk.Checkbutton(top, text="gerunds", variable=self.show_gerunds, command=self.draw).pack(side="left", padx=6)
        from league import PROFILES
        self.profiles = PROFILES
        ttk.Label(top, text="temperament").pack(side="left", padx=(10, 2))
        self.profile = tk.StringVar(value="accepting_patient")   # (patience 6: patience counting reach needs a patience to count to)
        ttk.Combobox(top, textvariable=self.profile, values=list(PROFILES), width=17, state="readonly").pack(side="left")
        ttk.Label(top, text="version").pack(side="left", padx=(10, 2))   # (the user, 2026-11-23: "update the tkinter app so that I can
        self.version = tk.StringVar(value="v3l")                         #  play the 'v3l' version": an evidence arm's switches)
        ttk.Combobox(top, textvariable=self.version, values=tuple(VERSIONS), width=6, state="readonly").pack(side="left")
        ttk.Button(top, text="New mind", command=self.new_mind).pack(side="left", padx=6)
        import glob as _glob   # (a league mind, lifelong, as the league saved it: the user, 2026-11-19, "I want to play the latest
        import os as _os       #  'new' nepo one-on-one")
        names = sorted({_os.path.basename(p).rsplit("_", 1)[0] for p in _glob.glob(str(Path(__file__).parent / "league" / "minds" / "*.pkl"))})
        self.league_name = tk.StringVar(value="nepomniachtchi" if "nepomniachtchi" in names else (names[0] if names else ""))
        ttk.Label(top, text="league mind").pack(side="left", padx=(10, 2))
        lb = ttk.Combobox(top, textvariable=self.league_name, values=names, width=22, state="readonly")
        lb.pack(side="left")
        lb.bind("<<ComboboxSelected>>", lambda e: self.profile_to_sliders())
        ttk.Button(top, text="Load league mind", command=self.load_league).pack(side="left", padx=6)
        ttk.Button(top, text="Load saved mind", command=self.load_saved).pack(side="left", padx=6)   # (the user, 2026-11-24)
        top = ttk.Frame(self, padding=(6, 0, 6, 6))   # (a second row: the first was wider than the screen, cutting off New game, Keep
        top.pack(fill="x")                           #  thinking, promote to and the status: the user, 2026-11-24)
        self.watch_btn = ttk.Button(top, text="Watch vs Leela", command=self.watch)   # (the user, 2026-11-24: the mind with these settings
        self.watch_btn.pack(side="left", padx=6)
        self.leela_net = tk.StringVar(value="t3d2")   # (Leela's net for Watch: engine_side.LC0_NETS; the user, 2026-11-24)
        cb_ = ttk.Combobox(top, textvariable=self.leela_net, values=LEELA_NETS, width=5, state="readonly")
        cb_.pack(side="left")
        cb_.bind("<<ComboboxSelected>>", lambda e: self.save_settings())                                      #  against Leela at temperature 0.5, a new game after
        ttk.Button(top, text="New game", command=self.new_game).pack(side="left", padx=6)   # every 7 lessons; watching it learn)
        ttk.Button(top, text="Keep thinking", command=self.keep_thinking).pack(side="left", padx=6)
        ttk.Label(top, text="promote to").pack(side="left", padx=(16, 2))
        self.promo = tk.StringVar(value="q")
        ttk.Combobox(top, textvariable=self.promo, values=("q", "r", "b", "n"), width=3, state="readonly").pack(side="left")
        ttk.Label(top, text="end at mate in").pack(side="left", padx=(16, 2))   # (the user, 2026-11-24: "a forcing mate in X auto-ends the game")
        self.mate_end = tk.StringVar(value="off")
        cb = ttk.Combobox(top, textvariable=self.mate_end, values=MATE_END_CHOICES, width=4, state="readonly")
        cb.pack(side="left")
        cb.bind("<<ComboboxSelected>>", lambda e: self.mate_end_moved())
        self.status = ttk.Label(top, text="Choose your colour and press New mind.", font=("Segoe UI", 10))
        self.status.pack(side="left", padx=16)

        prof = ttk.Frame(self, padding=(6, 0, 6, 4))   # (the territory profile's sliders: the user, 2026-11-24, "Why not have sliders to
        prof.pack(fill="x")                            #  adjust the profile???" — live on the playing mind, and for New mind)
        ttk.Label(prof, text="territory profile:").pack(side="left")
        self.pvars, self.plabels = {}, {}
        for key, text in (("core", "center core"), ("ring", "center ring"), ("king_zone", "king zone"), ("development", "development"),
                          ("castling", "castling"), ("promotion", "promotion step"), ("mate", "mate"), ("pawn_structure", "pawn structure"),
                          ("square_plans", "their square plans"), ("tempo", "tempo"), ("tension", "tension"),
                          ("stop_pawn", "pawn"), ("stop_knight", "knight"), ("stop_bishop", "bishop"), ("stop_rook", "rook"),
                          ("stop_queen", "queen"), ("stop_king", "king")):   # (promotion: each pawn step against a lone king)
            if key == "stop_pawn":   # (a third row: the stoppers, what ending a plan of theirs weighs by the piece that ends it; 2026-11-24)
                prof = ttk.Frame(self, padding=(6, 0, 6, 4))
                prof.pack(fill="x")
                ttk.Label(prof, text="plan ended by a:").pack(side="left")
            if key == "castling":   # (a second row of sliders: one row was wider than the screen with the pawn structure slider; 2026-11-24)
                prof = ttk.Frame(self, padding=(6, 0, 6, 4))
                prof.pack(fill="x")
                ttk.Label(prof, text="                         ").pack(side="left")
            ttk.Label(prof, text=text).pack(side="left", padx=(10, 2))
            v = tk.DoubleVar(value=1.0)
            ttk.Scale(prof, from_=0.0, to=5.0, variable=v, length=110, command=lambda _x, k=key: self.slider_moved(k)).pack(side="left")
            lab = ttk.Label(prof, text="1.00", width=4)
            lab.pack(side="left")
            self.pvars[key], self.plabels[key] = v, lab
        prof = ttk.Frame(self, padding=(6, 0, 6, 4))   # (the foundations on a line of their own: with the promotion slider the row was wider
        prof.pack(fill="x")                            #  than the screen, cutting off "king safe" and "developed"; 2026-11-24)
        ttk.Label(prof, text="center counts when:").pack(side="left")
        self.fvars = {}
        for key, text in (("material_level", "material level"), ("king_safe", "king safe"), ("developed", "developed")):
            v = tk.BooleanVar(value=False)
            ttk.Checkbutton(prof, text=text, variable=v, command=lambda: self.slider_moved(None)).pack(side="left", padx=3)
            self.fvars[key] = v
        self.custom_n = 0
        self.profile_to_sliders()
        self.load_settings()   # (your sliders and expert as you left them: the user, 2026-11-24, "it keeps resetting my territory profile")
        self._loaded_once = True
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
        self.moves = tk.Text(side, width=120, height=4, font=("Consolas", 9), wrap="word", bg=PANEL, fg=FG, insertbackground=FG, selectbackground=ACCENT, relief="flat", highlightthickness=0)
        self.moves.pack(anchor="nw", fill="x")
        self.lessons_head = ttk.Label(side, text="Lessons learned", font=("Segoe UI", 10, "bold"))   # (the user, 2026-11-23: no button;
        self.lessons_head.pack(anchor="nw", pady=(8, 0))                                             #  the count and the list, kept up
        self.lessons_box = tk.Text(side, width=120, height=5, font=("Consolas", 9), wrap="word", bg=PANEL, fg=FG, insertbackground=FG, selectbackground=ACCENT, relief="flat", highlightthickness=0)     #  by the background check)
        self.lessons_box.pack(anchor="nw", fill="x")
        head = ttk.Frame(side)
        head.pack(anchor="nw", pady=(10, 0), fill="x")
        ttk.Label(head, text="Why (the mind's moves, newest first)", font=("Segoe UI", 10, "bold")).pack(side="left")
        ttk.Button(head, text="Copy", command=self.copy_why).pack(side="left", padx=8)
        self.copied = ttk.Label(head, text="")
        self.copied.pack(side="left")
        box = ttk.Frame(side)
        box.pack(anchor="nw", fill="both", expand=True)
        self.why = tk.Text(box, width=120, height=30, font=("Consolas", 9), wrap="word", bg=PANEL, fg=FG, insertbackground=FG, selectbackground=ACCENT, relief="flat", highlightthickness=0)
        sc = ttk.Scrollbar(box, command=self.why.yview)
        self.why.configure(yscrollcommand=sc.set)
        self.why.pack(side="left", fill="both", expand=True)
        sc.pack(side="left", fill="y")
        self.draw()
        self.after(100, self.poll)
        self.protocol("WM_DELETE_WINDOW", self.close)

    # ---- the mind, in a background thread -------------------------------------------------------------------------------
    def run(self, fn, *args):
        if self.busy:
            return
        self.busy = True
        threading.Thread(target=self._wrap, args=(fn,) + args, daemon=True).start()

    def _wrap(self, fn, *args):
        try:
            fn(*args)
        except Exception as x:   # (shown, not swallowed: the app stays up)
            import traceback
            self.q.put(("status", f"error: {type(x).__name__}: {x}"))
            self.q.put(("why", traceback.format_exc()))
        finally:
            self.q.put(("done", None))

    def _build(self, me, covers, explained, reach=True, profile="patient", version="plain", territory=None):
        self.q.put(("status", "building a fresh mind..."))
        a, w = new_mind(me, self.profiles.get(profile), seed=int(time.time()) % 1000, half_moves=300,   # (the sliders' profile, from the
                        territory=territory)                                                             #  league box's expert)
        w.RESIGN_AFTER_NEW_MATES = 0
        w.covers_read = covers
        a.mind.p.explained_needs = explained
        a.mind.p.patience_reach = reach
        self.app_switches(a, w, version)
        w.shown = w.read()
        self.a, self.w, self.me = a, w, me
        self.trace_dir = None   # (a new folder of saved minds per mind)
        self.changed_n = None   # (a new mind: no lessons counted yet)
        self.lessons_list, self.lessons_out, self.lessons_kept = None, None, {}
        self.lessons_total = 0
        self.q.put(("badge", self.badge()))
        self.label = "fresh mind"
        self.explanations, self.played = [], []
        self.auto_over = None   # (a game the dropdown ended: cleared with a new game or mind)
        self.marks = {}   # (half-move index -> ??, ?, ?! or !, the blunder check's)
        self.q.put(("board", self.w.board.to_fen()))   # (the position, read on this thread: the window never reads the Rust board)
        self.label = f"fresh mind ({version})"
        self.q.put(("status", f"a fresh {profile} mind, version {version}, territory profile "
                              f"{(w.__dict__.get('territory_profile') or {}).get('name', 'default')}, plays {NAME[me]}; switches: " +
                    ", ".join(n for n, on in (("coverage", covers), ("explained needs", explained), ("patience counts reach", reach)) if on)))
        if w.board.turn == me:
            self._mind_turn()

    @staticmethod
    def app_switches(a, w, version):
        """The version's switches on a mind and its world (New mind, Load saved mind): the evidence arm's, as evidence_vs_random applies
        them, and the app's own on top (the game loop's, loop.*: not in this app)."""
        arm = VERSIONS.get(version)
        if arm:   # the evidence arm's switches, as evidence_vs_random applies them (the game loop's own, loop.*: not in this app)
            import evidence_vs_random as evr
            import plans as plans_mod
            for k, v in evr.ABLATIONS[arm].items():
                if k.startswith("loop."):
                    continue
                if k.startswith("plans."):
                    setattr(plans_mod, k[len("plans."):], v)
                elif k.startswith("world."):
                    setattr(w, k[len("world."):], v)
                else:
                    setattr(a.mind.p, k, v)
            w.traded_now_lost = True   # (2026-11-23: 3...Nf6?? into exf6 — a piece its move leaves traded is a loss, not contested)
            plans_mod.ENABLE_DECLINE = True   # (2026-11-23: 37...Bxh3 read as losing the queen to Rxc7, a capture it needn't answer)
            plans_mod.KING_NO_SQUARE = True   # (2026-11-24, the user: "the king can't win a square, isn't that obvious???")
            import assume as _assume
            _assume.NET_SEE_ONCE = True
            __import__("potential").FRESH_POTENTIAL = True   # (2026-11-25: a move re-enters at its force now)
            _assume.NET_NEW_ONLY = True   # (2026-11-25: only captures the move newly allows are blamed on it)   # (2026-11-25: a capture's exchange counted once in the tool's net_after; a trade read as a loss)
            plans_mod.PLANS_THAT_WIN = True
            plans_mod.TEMPO_READ = True
            plans_mod.TEMPO_BY_PIECE = True   # (2026-11-26: one tempo plan a piece hit, not one per attacking square)
            plans_mod.OWN_CHECK_ONLY = True   # (2026-11-25: in check, every White move read as giving check)
            plans_mod.ENABLE_NET = True   # (2026-11-25: 23...Ke7 "via d8", the rook ...Rxd7 takes uncounted)
            plans_mod.PIN_THAT_WINS = True   # (2026-11-25: a pin onto a defended piece worth no more than the pinner is a trade)
            plans_mod.DISCOVER_THAT_WINS = True   # (2026-11-25: a discovered attack on a defended piece worth no more than the line piece is a trade)
            plans_mod.TEMPO_SAFE = True   # (2026-11-25: a tempo plan whose piece I simply take where it lands is none; 15...f6 vs Ne5)
            plans_mod.LINE_READ = True   # (2026-11-25: their forcing line, a check after which every answer loses something)   # (2026-11-25, the user: their plan to gain a tempo on my piece, a free move)   # (2026-11-25, the user: their plans only where they win: piece plans by the exchange, pins whose pinner survives)
            plans_mod.PROMOTE_TWO = True   # (2026-11-23, the user, "both": their promotion two moves out, 19...c5 with the pawn on f6)
            plans_mod.ENABLE_PROMOTE = True   # (and through their forcing move: 26...Nxc1, then Nxe6+ and f8=Q+)
            plans_mod.ENABLE_DEFENDED = True   # (2026-11-23: 6...d5 read as losing a5 to Qa4+, which Nc6 blocks and defends)
            w.danger_depth = 14   # (2026-11-23: depth 8 missed the mates 24...Re7 and 27...Kf8 walked into; 10 missed 26...Nxc1's mate in 7; ~1 s a decision)
            w.endangered_now_lost = True   # (2026-11-23: 24...Re7 walked into mate in 4, read endangered, felt as nothing)
            w.check_shield_read = True   # (2026-11-23: 24...Qh1+ Kxh1 read as rescuing four pieces)
            w.chain_sound_answer = True   # (2026-11-25: 16...Bh5, a7 read pressed by ...Rd1+ that loses the rook)
            w.chain_sound_read = True   # (2026-11-23: 37...Qc1+ Kg2 Bxh3+ Kxh3 read as ending their pins)
            w.capture_follow_read = True   # (2026-11-23: 9...b5?? felt +12.5 for blocking a diagonal of the queen that took the knight)
            w.lived_weight_read = True   # (2026-11-23: the knight taken on a5 lived at 1, their plan that took it as a regain)
            plans_mod.FORCE_VALUES = True   # (2026-11-23: pieces worth their force reading, not a material table)
            w.force_names = True   # (2026-11-23: predictions and lessons named by the forces involved, not distances)
            for k_ in ("felt_znorm", "threat_funding", "commit_by_territory", "territory_outcome", "anti_own_targets", "improvement_territory", "improvement_options", "held_losses_by_state", "plan_step_tries", "relative_wants_met", "yield_by_felt", "plan_step_outcomes", "loop_site_not_blocked", "live_lost_slots", "ask_own_questions", "world_gain_regions", "territory_acts_now", "co_root_wants", "shared_situations", "kind_counts"):   # (2026-11-23: felt territory on the
                setattr(a.mind.p, k_, True)   # bid's scale; threats weighed by provenance; commitments judged by the register; outcomes to bindings)
            w.block_forces_read = True   # (2026-11-24: the blocking force, each piece's ways open or blocked by a piece)
            w.develop_read = True   # (2026-11-24: each piece developed or at home, read and predicted)
            w.pawn_structure_read = True   # (2026-11-24, the user: the pawn structure as territory)
            w.win_plans_read = True   # (2026-11-24, the user: a trap, fork or forcing move that wins a piece whatever they answer is territory)
            w.trapped_read = True   # (2026-11-24, the user: a piece walked into a trap reads trapped, a loss)
            w.castling_by_move = True   # (2026-11-24: castled read from a castling made, not from the king's square)
            w.endgame_no_ways = True   # (2026-11-24, the user: the blocking force doesn't matter in the endgame)
            w.stopmate_tool = True   # (2026-11-24, the user: the tool answers questions about their plan to stop its mate, in the endgame)
            w.promote_read = True   # (2026-11-24, the user: against a lone king, each step of a pawn toward promotion is territory gained)
            w.chain_enables_read = True   # (2026-11-25, the user: a chain credits only plans its forcing move enables ending)
            w.promote_per_pawn = True   # (2026-11-25, the user: a pawn's promotion plans share one queen)
            w.potential_net = True   # (2026-11-25, the user: a capture leaving a piece of its own hanging enters with no free force)
            w.forkable_read = True   # (2026-11-25, the user: a piece one of their checks would leave hanging reads "forkable", a loss)
            w.mate_plans_gain = True   # (2026-11-25, the user: a new forced mate they can't stop is a gain, at the game's weight)
            w.mate_tool_checks = True   # (2026-11-25, the user: the tool's mate question whenever the mind can give check)
            w.mate_search_read = True   # (2026-11-25, the user: the world reads forced mates with the mind's own minimax too)
            w.potential_reach = True
            w.dedupe_piece_plans = True   # (2026-11-25: a piece's bearing and their plan to win it counted once)
            w.trade_gains = True
            w.tempo_now_lost = True
            w.ratio_plans_read = True   # (2026-11-25: 43...Rc3+, a check forcing a trade to a new ratio, read as their plan to stop it)
            w.ratio_read = True   # (2026-11-21, the user: the lead's ratio as territory, "territory of course"; missing from the app until 2026-11-25)
            w.trapped_any = w.trap_save_net = w.trap_check_delays = w.trapped_static = True   # (2026-11-26: g3 3..., the e4 knight trapped by f3 read nowhere)
            w.forkable_net = True   # (2026-11-25: 23...Ke7, the d8 rook read forkable though ...Rxd7 takes a rook)
            w.trading_my_move = True   # (2026-11-25: 18...Bb5 read trading with White to take first)
            w.trading_read = True   # (2026-11-25: the gerund "trading", a piece attacked by an equal it can take back evenly)   # (2026-11-25: their tempo plan, playable next, is a loss)   # (2026-11-25: a capture with an even or better exchange takes their piece: a trade)   # (2026-11-25: a move's potential force includes what it attacks from where it lands)
            w.win_always = True   # (2026-11-25, the user: the win is the mind's to gain everywhere, weighed as the game)
            w.ahead_is_hanging = w.exchange_chains = True   # (2026-11-24, the user: a piece they win coming out ahead "should be considered hanging")
            w.held_level_read = True   # (2026-11-23: 22...Qg6 felt ending their plan on f4 as a loss — a held state is no loss)

    def _load_league(self, name, me):
        """A league mind (league/minds/<name>_<colour>.pkl), its colour the one the user isn't playing, on a fresh seat at the start
        (chessduel.fresh_seat: everything it learned kept, its territory profile and switches carried)."""
        import rung4p
        from chessduel import fresh_seat
        colour = "white" if me == WHITE else "black"
        path = Path(__file__).parent / "league" / "minds" / f"{name}_{colour}.pkl"
        self.q.put(("status", f"loading {path.name} ..."))
        a, w0, _, st = rung4p.load_run(str(path))
        w = fresh_seat(a, me, old=w0, half_moves=300)
        w.RESIGN_AFTER_NEW_MATES = 0
        w.shown = w.read()
        self.a, self.w, self.me = a, w, me
        self.trace_dir = None   # (a new folder of saved minds per mind)
        self.changed_n = None   # (a new mind: no lessons counted yet)
        self.lessons_list, self.lessons_out, self.lessons_kept = None, None, {}
        self.lessons_total = 0
        self.q.put(("badge", self.badge()))
        self.label = f"the league's {name}"
        self.explanations, self.played = [], []
        self.auto_over = None   # (a game the dropdown ended: cleared with a new game or mind)
        self.marks = {}   # (half-move index -> ??, ?, ?! or !, the blunder check's)
        self.q.put(("board", self.w.board.to_fen()))   # (the position, read on this thread: the window never reads the Rust board)
        prof = (w.__dict__.get("territory_profile") or {}).get("name")
        self.q.put(("status", f"the league's {name} ({colour}, {len(w.games)} games lived, territory {prof}) plays {NAME[me]}"))
        if w.board.turn == me:
            self._mind_turn()

    def _load_saved(self, path):
        """A mind the app saved (play_traces/<start>/now.pkl after its last move, or g<game>_m<half-move>.pkl before one; the user,
        2026-11-24: "can you let me load the mind from after game 2? rather than a fresh mind"), on a fresh seat at the start in its own
        colour (chessduel.fresh_seat: everything it learned kept), with this version's switches set again on the new world."""
        import rung4p
        from chessduel import fresh_seat
        from plansworld import seat
        self.q.put(("status", f"loading {Path(path).parent.name}/{Path(path).name} ..."))
        a, w0, _, st = rung4p.load_run(str(path))
        me = bool(seat(w0)[0])
        w = fresh_seat(a, me, old=w0, half_moves=300)
        w.RESIGN_AFTER_NEW_MATES = 0
        self.app_switches(a, w, self.__dict__.get("version_now") or "v3l")
        if w0.__dict__.get("territory_profile") is not None:
            w.territory_profile = w0.territory_profile
        w.shown = w.read()
        self.a, self.w, self.me = a, w, me
        self.trace_dir = None   # (a new folder of saved minds per mind)
        self.changed_n = None
        self.lessons_list, self.lessons_out, self.lessons_kept = None, None, {}
        self.lessons_total = 0
        self.q.put(("badge", self.badge()))
        self.label = f"saved mind {Path(path).parent.name}/{Path(path).stem}"
        self.explanations, self.played = [], []
        self.auto_over = None   # (a game the dropdown ended: cleared with a new game or mind)
        self.marks = {}
        self.q.put(("board", self.w.board.to_fen()))   # (the position, read on this thread: the window never reads the Rust board)
        prof = (w.__dict__.get("territory_profile") or {}).get("name")
        self.q.put(("status", f"the saved mind {Path(path).parent.name}/{Path(path).name} ({len(w.games)} games lived, territory {prof}) "
                              f"plays {NAME[me]}"))
        if w.board.turn == me:
            self._mind_turn()

    def load_saved(self):
        """Pick a saved mind (default: the newest saved mind in the newest folder — not now.pkl, which is saved only when no lessons
        check is running and can be many moves old: 2026-11-24, 11:39 against g2_m142.pkl's 11:54)."""
        from tkinter import filedialog
        root = Path(__file__).parent / "play_traces"
        dirs = sorted((d for d in root.iterdir() if d.is_dir() and any(d.glob("*.pkl"))), key=lambda d: max(f.stat().st_mtime for f in d.glob("*.pkl")))
        start = dirs[-1] if dirs else root
        newest = max(start.glob("*.pkl"), key=lambda f: f.stat().st_mtime, default=None) if dirs else None
        path = filedialog.askopenfilename(parent=self, title="Load a saved mind", initialdir=str(start),
                                          initialfile=newest.name if newest else "",
                                          filetypes=[("saved minds", "*.pkl")])
        if not path:
            return
        self.version_now = self.version.get()
        self.why.delete("1.0", "end")
        self.run(self._load_saved, path)

    def load_league(self):
        if not self.league_name.get():
            return
        me = BLACK if self.colour.get() == "White" else WHITE
        self.why.delete("1.0", "end")
        self.run(self._load_league, self.league_name.get(), me)

    def _mind_turn(self):
        a, w = self.a, self.w
        n0, games0 = w.moved, len(w.games)
        if any((w.pend or {}).values()):   # the news of their move shown before it decides (2026-11-23: 27...Qh1+ decided on its first
            w.actor = NAME[w.board.turn]     # slice, the king still shown hanging from the check before, and felt as saved, +104): the
            news_slice(a, w)                  # world's waiting slice, its news in world.diffs for the mind's first perception
                                  # (and the register read on it, as after a waiting slice of its own; plansworld.news_slice: through the
                                  #  mind's watch when it is watching a push, 2026-11-28)
        try:   # the mind as it is before each of its moves, kept for a trace (2026-11-23: 22...Qg6 passed up a free bishop, and the
            import rung4p   # mind that chose it was gone): play_traces/<mind's start>/g<game>_m<half-move>.pkl (rung4p.load_run)
            if not self.__dict__.get("trace_dir"):
                self.trace_dir = Path(__file__).parent / "play_traces" / time.strftime("%Y%m%d_%H%M%S")
                self.trace_dir.mkdir(parents=True, exist_ok=True)
            self.last_pkl = str(self.trace_dir / f"g{len(w.games) + 1}_m{w.moved + 1:03}.pkl")
            rung4p.save_run(self.last_pkl, a, w, None,
                            {"fen": w.board.to_fen(), "played": list(self.played), "label": self.__dict__.get("label")})
        except Exception as x:
            self.q.put(("status", f"(the mind not saved for a trace: {type(x).__name__}: {x})"))
        for s in range(MAX_SLICES):
            if w.over():
                break
            a._route = None
            committed_before = bool(a.__dict__.get("committed"))
            fen0 = w.board.to_fen()
            w.actor = NAME[self.me]
            choice, _ = a.tick()
            read_mate_passed(a, choice)
            give(a, w)
            did = ("waited" if choice is None else "asked the tool" if choice[0] == "ask" else
                   "committed" if choice[0] == "commit" else f"moved {choice[0].split(' ', 1)[1]}")
            self.q.put(("status", f"the mind thinks: slice {s + 1}, {did}"))
            if w.moved > n0 and len(w.games) == games0:
                route = a.__dict__.get("_route") or (("commit", None) if committed_before or a.__dict__.get("committed") else
                                                     ("experiment", None) if a.__dict__.get("running") or a.__dict__.get("queue") else None)
                e = why.explain(a, w, choice, route, fen0, NAME[self.me], w.moved, self.__dict__.get("label", "fresh mind"))
                if self.__dict__.get("blunders_on", True):   # (read from a plain attribute: the worker thread never touches Tk)
                    verdict, mark = self.judge(fen0, e["uci"])
                    if mark:
                        self.marks[len(self.played)] = mark
                    if verdict:
                        head, rest = (e["text"].split(NL, 1) + [""])[:2]
                        e["text"] = head + NL + verdict + (NL + rest if rest else "")
                        if verdict.lstrip().startswith("BLUNDER"):
                            self.q.put(("status", verdict.strip()[:160]))
                self.explanations.append(e["text"])
                self.save_for_lessons()   # (the mind copied here, on the worker thread, before anything else changes it; then the window
                #                            starts the check process: the lessons check after each move, the badge updating itself)
                self.played.append(e["san"])
                self.last = e["uci"]
                self.q.put(("board", self.w.board.to_fen()))   # (the position, read on this thread: the window never reads the Rust board)
                self.q.put(("why", None))
                break
        else:   # no move: the mind kept for a trace, what it was doing shown, the turn left open (Keep thinking)
            self._stuck()
            return
        self._ended()

    def _stuck(self):
        """The mind made no move in MAX_SLICES slices (the user, 2026-11-17: "it made no move in 400 slices, then froze up"): saved
        (rung4p.save_run, play_stuck_<time>.pkl) for a trace, and what it was doing put in the Why panel."""
        import rung4p
        a, w = self.a, self.w
        path = f"play_stuck_{time.strftime('%H%M%S')}.pkl"
        try:
            rung4p.save_run(path, a, w, None, {"fen": w.board.to_fen(), "played": list(self.played)})
        except Exception as x:
            path = f"(not saved: {type(x).__name__}: {x})"
        rec = a.__dict__.get("last_rec") or {}
        top = (rec.get("levels") or [{}])[-1]
        d = a.mind.__dict__.get("anti_defense") or {}
        invs = {f"{i[0]}_push:{i[1]}_{i[2]}": i for i in w.invitations()}
        lines = [f"NO MOVE in {MAX_SLICES} slices. Mind saved: {path}",
                 f"   FEN {w.board.to_fen()}",
                 f"   want {a.goal} (stack {a.stack}); anti {a.__dict__.get('anti')}",
                 f"   committed {bool(a.__dict__.get('committed'))}; watching {bool(a.watching)}; asking {bool(a.__dict__.get('asking'))}; "
                 f"experiment running {a.__dict__.get('running')}; queue {a.queue}; quiet {a.quiet}",
                 "   moves on offer (felt loss against waiting): " + ", ".join(f"{i[0]} {d.get(c, 0)}" for c, i in invs.items()),
                 "   top of its tournament: " + ", ".join(f"{x[:50]} {top.get('bids', {}).get(x, 0):.2f}"
                                                         for x in sorted(top.get("winners", []), key=lambda x: -top.get("bids", {}).get(x, 0))[:6])]
        self.explanations.append("\n".join(lines))
        self.q.put(("why", None))
        self.q.put(("status", f"the mind made no move in {MAX_SLICES} slices (saved for a trace); Keep thinking, or New game"))
        self.q.put(("stuck", None))

    def mate_end_moved(self, save=True):
        """(window thread) The dropdown read into a plain attribute the mind's thread reads."""
        v = self.mate_end.get()
        self.mate_end_n = None if v == "off" else int(v)
        if save:
            self.save_settings()

    def mate_end_now(self):
        """(worker thread) A forced mate within the dropdown's X for either side, as Stockfish reads it (mate_oracle at MATE_END_DEPTH;
        never shown to the mind): -> (colour, X) or None."""
        n = self.__dict__.get("mate_end_n")
        if not n or self.w is None or self.w.over():
            return None
        fen = self.w.board.to_fen()
        for colour in (WHITE, BLACK):
            x = mate_oracle.forced_mate(fen, colour, depth=MATE_END_DEPTH)
            if x and x <= n:
                return colour, x
        return None

    def auto_end(self):
        """(worker thread) The game ended by the dropdown when a side has a forced mate within X. Watching: left to the watch loop (its
        dialog, then a new game). Playing: saved with the mating side as the winner, and the board left as it is. -> whether it ended."""
        if self.__dict__.get("auto_over"):
            return True
        m_ = self.mate_end_now()
        if m_ is None:
            return False
        if self.__dict__.get("watching"):
            return True
        colour, x = m_
        self.auto_over = m_
        res = "1-0" if colour == WHITE else "0-1"
        why_ = f"{NAME[colour]} has a forced mate in {x} (auto-ended at mate in {self.mate_end_n})"
        self.save_game(why_, result=res)
        self.q.put(("status", f"game over: {res} — {why_}. New game to play again."))
        return True

    def keep_thinking(self):
        if self.w is not None and self.w.board.turn == self.me and not self.w.over() and not self.__dict__.get("auto_over"):
            self.run(self._mind_turn)

    def _ended(self):
        w = self.w
        if not (w.over() or w.moved >= w.moves) and self.auto_end():   # (the dropdown: a forced mate within X ends it)
            return
        if w.over() or w.moved >= w.moves:
            b = chess.Board(w.board.to_fen())
            why_ = w.draw_reason() if hasattr(w, "draw_reason") else None
            res = b.result(claim_draw=False)
            self.q.put(("status", f"game over: {res}" + (f" ({why_})" if why_ else "") + (" (the 300 half-move cap)" if w.moved >= w.moves else "")
                        + ". New game to play again (the mind sees the end first)."))
        else:
            self.q.put(("status", "your move"))

    def _human(self, move):
        a, w = self.a, self.w
        them = NAME[not self.me]
        w.actor = them
        w.pend[them] = {}
        san = chess.Board(w.board.to_fen()).san(chess.Move.from_uci(move.uci()))
        w.act((w.label(move), w.ids_at(move.from_square), "present"))
        w.pend[them] = {}
        w.actor = NAME[self.me]
        self.played.append(san)
        self.last = move.uci()
        self.q.put(("board", self.w.board.to_fen()))   # (the position, read on this thread: the window never reads the Rust board)
        if w.over() or w.moved >= w.moves:
            self._ended()
            return
        if self.auto_end():   # (the dropdown: a forced mate within X ends it)
            return
        self._mind_turn()

    def _new_game(self):
        a, w = self.a, self.w
        self.save_game()   # (the game ending here, kept: games.pgn; a watched game already saved with its reason is not saved twice)
        g0 = len(w.games)
        w.conclude() if hasattr(w, "conclude") else None
        for s in range(60):   # the mind sees the end; its world is set back
            if len(w.games) > g0:
                break
            w.pend[NAME[not self.me]] = {}
            w.actor = NAME[self.me]
            if w.moved < w.moves and not w.over():
                w.moved = w.moves   # (a game left unfinished: ended here, as the half-move cap ends one)
            choice, _ = a.tick()
            read_mate_passed(a, choice)
            give(a, w)
            self.q.put(("status", f"the mind sees the game's end: slice {s + 1}"))
        self.played, self.last = [], None
        self.auto_over = None   # (a game the dropdown ended: cleared with a new game or mind)
        self.marks = {}
        if w.moved:   # (it moved in the slice that set its world back: White's first move)
            self.played.append(chess.Board().san(chess.Move.from_uci(next(x[1] for x in reversed(w.log) if x[2]).split(" ", 1)[1])))
        self.q.put(("board", self.w.board.to_fen()))   # (the position, read on this thread: the window never reads the Rust board)
        if w.board.turn == self.me and not w.moved:
            self._mind_turn()
        else:
            self._ended()

    # ---- the window ---------------------------------------------------------------------------------------------------------
    def new_mind(self):
        me = BLACK if self.colour.get() == "White" else WHITE
        self.why.delete("1.0", "end")
        self.version_now = self.version.get()
        self.run(self._build, me, self.covers.get(), self.explained.get(), self.reach.get(), self.profile.get(), self.version.get(),
                 self.profile_from_sliders())   # (the sliders read here, on the window's thread, not in the worker)

    def new_game(self):
        if self.w is not None:
            self.run(self._new_game)

    def poll(self):
        try:
            self._poll_once()
        except Exception as x:   # (one update failing never stops the window's updates: shown, and polling goes on)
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
                    self.fen_shown = x
                    self.draw()
                elif kind == "why":
                    self.why.delete("1.0", "end")
                    self.why.insert("end", x if x else "\n\n".join(reversed(self.explanations)))
                elif kind == "lesson":
                    self.why.insert("1.0", x + NL)
                elif kind == "badge":
                    self.lessons_head.config(text=x)
                    if x == "Lessons learned":   # (a new mind: nothing learned yet)
                        self.lessons_box.delete("1.0", "end")
                elif kind == "lessons_bg":
                    self.start_lessons_bg(x)
                elif kind == "ask_continue":
                    self.ask_continue(*x)
                elif kind == "watch_off":
                    self.watch_btn.config(text="Watch vs Leela")
                elif kind == "done":
                    self.busy = False
        except queue.Empty:
            pass
        self.check_lessons_bg()

    def save_for_lessons(self):
        """(worker thread) The mind as it is after its move, saved for the lessons check, unless a check is still running (it finishes
        first; the next starts after a later move). Then the window is asked to start the process."""
        import json
        p = self.__dict__.get("lessons_proc")
        if p is not None and p.poll() is None:
            return
        if not self.__dict__.get("trace_dir") or self.__dict__.get("version_now") != "v3l":
            return
        now = self.trace_dir / "now.pkl"
        rung4p.save_run(str(now), self.a, self.w, None, {"played": list(self.played)})
        json.dump(list(self.played), open(self.trace_dir / "played.json", "w", encoding="utf-8"))
        json.dump(sorted((self.__dict__.get("lessons_kept") or {}).keys()), open(self.trace_dir / "kept.json", "w", encoding="utf-8"))
        self.q.put(("lessons_bg", (len(self.w.games) + 1)))

    def start_lessons_bg(self, game=None):
        """The lessons check in its own process (lessons_view.main), on the mind as it is after this move; a check still running is dropped."""
        import json
        import subprocess
        p = self.__dict__.get("lessons_proc")
        if p is not None and p.poll() is None:
            return
        if not self.__dict__.get("trace_dir"):
            return
        now, pf, of, kf = (self.trace_dir / "now.pkl", self.trace_dir / "played.json", self.trace_dir / "lessons.jsonl",
                           self.trace_dir / "kept.json")   # (saved by save_for_lessons on the worker thread)
        env = dict(os.environ, PYTHONHASHSEED="0")
        self.lessons_proc = subprocess.Popen([sys.executable, "-X", "utf8", str(Path(__file__).parent / "lessons_view.py"), str(self.trace_dir),
                                              str(game or 1), str(now), str(pf), str(of), str(kf)], env=env,
                                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=str(Path(__file__).parent))
        self.lessons_out = of

    def check_lessons_bg(self):
        """A finished background check: its count on the badge, its list kept for the button."""
        import json
        of = self.__dict__.get("lessons_out")
        if of is None or not Path(of).exists():
            return
        try:
            rows = [json.loads(x) for x in open(of, encoding="utf-8") if x.strip()]
        except (OSError, ValueError):
            return
        kept = self.__dict__.setdefault("lessons_kept", {})   # (half-move -> its line: a lesson, once learned, is kept; the user,
        new = 0                                               #  2026-11-23: "it's supposed to keep its lessons not keep re-evaling them")
        for r in rows:
            if "line" in r and r.get("half") is not None and r["half"] not in kept:
                kept[r["half"]] = r["line"].strip()
                new += 1
        done = bool(rows) and "done" in rows[-1]
        if new or done:
            self.changed_n = len(kept)
            tot_ = self.__dict__.get("lessons_total", 0) + len(kept)
            self.lessons_head.config(text=f"Lessons learned ({len(kept)} this game, {tot_} in all)" + ("" if done else " — checking…"))
            self.lessons_box.delete("1.0", "end")
            self.lessons_box.insert("end", NL.join(kept[h] for h in sorted(kept)))
        if done:
            self.lessons_out = None


    def sq_at(self, x, y):
        f, r = int((x - MARGIN) // SQ), 7 - int((y - MARGIN) // SQ)
        if not (0 <= f < 8 and 0 <= r < 8):
            return None
        if self.w is not None and self.me == WHITE:   # (you play Black: the board flipped)
            f, r = 7 - f, 7 - r
        return chess.square(f, r)

    def click(self, ev):
        if self.busy or self.__dict__.get("watching") or self.__dict__.get("auto_over") or self.w is None or self.w.over() \
                or self.w.board.turn == self.me:
            return
        sq = self.sq_at(ev.x, ev.y)
        if sq is None:
            return
        b = chess.Board(self.w.board.to_fen())
        if self.sel is None:
            p = b.piece_at(sq)
            if p and p.color == b.turn:
                self.sel = sq
                self.draw()
            return
        uci = chess.square_name(self.sel) + chess.square_name(sq)
        cands = [m for m in self.w.board.legal_moves if m.uci()[:4] == uci]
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
        b = chess.Board(self.__dict__.get("fen_shown") or chess.STARTING_FEN) if self.w is not None else chess.Board()
        flip = self.w is not None and self.me == WHITE
        lm = chess.Move.from_uci(self.last) if self.last else None
        king = b.king(b.turn) if b.is_check() else None
        gerund_at, blocked_at, home_at = {}, {}, {}   # (square -> the bearing gerund the mind's world shows for the piece there; its blocked ways)
        if self.w is not None and self.__dict__.get("show_gerunds") is not None and self.show_gerunds.get():
            try:
                shown, where = dict(self.w.shown), dict(self.w.where)
                for o, sq_ in where.items():
                    if sq_ is not None and shown.get(f"{o}_bearing"):
                        gerund_at[sq_] = shown[f"{o}_bearing"]
                    if sq_ is not None and shown.get(f"{o}_developed"):   # (developed or at home: world.develop_read)
                        home_at[sq_] = shown[f"{o}_developed"]
                    if sq_ is not None:   # (its ways blocked, and by what: the blocking force, world.block_forces_read)
                        bl = sorted(k.rsplit("_way_", 1)[1] for k, v in shown.items() if k.startswith(f"{o}_way_") and v.startswith("blocked_by_"))
                        if bl:
                            blocked_at[sq_] = bl
            except RuntimeError:   # (the mind's thread changing them as they're read: drawn without, next time with)
                gerund_at = {}
        for sq in chess.SQUARES:
            f, r = chess.square_file(sq), chess.square_rank(sq)
            df, dr = (7 - f, 7 - r) if flip else (f, r)
            x, y = MARGIN + df * SQ, MARGIN + (7 - dr) * SQ
            light = (f + r) % 2 == 1
            col = "#9eabb8" if light else "#64748a"   # (slate squares: the user, 2026-11-24)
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
                g = gerund_at.get(sq)
                if g:   # (its gerunds: the bearing, and for a piece its development — "free · home", "pressed · developed")
                    col_ = GERUND_COLOURS.get(g, FG)
                    text_ = g + (f" · {'dev' if home_at[sq] == 'developed' else home_at[sq]}" if sq in home_at else "")
                    c.create_rectangle(x + 2, y + SQ - 16, x + SQ - 2, y + SQ - 2, fill="#16171a", outline=col_)
                    c.create_text(x + SQ / 2, y + SQ - 9, text=text_, font=("Segoe UI", 7, "bold"), fill=col_)
                bl = blocked_at.get(sq)
                if bl:   # (top of the square: the ways it can't move, held back by a piece)
                    c.create_text(x + SQ - 4, y + 4, text="⊘ " + " ".join(bl), anchor="ne", font=("Segoe UI", 7), fill="#e0c060")
        for i in range(8):
            files = "hgfedcba" if flip else "abcdefgh"
            c.create_text(MARGIN + i * SQ + SQ / 2, MARGIN + 8 * SQ + 14, text=files[i], font=("Segoe UI", 11), fill=DIM)
            c.create_text(MARGIN / 2, MARGIN + i * SQ + SQ / 2, text=str(i + 1 if flip else 8 - i), font=("Segoe UI", 11), fill=DIM)
        if self.w is not None:
            w = self.w
            self.info.config(text=f"you: {NAME[not self.me]}   mind: {NAME[self.me]}   half-moves {w.moved}   "
                                  f"White's balance {w.material() - w.start_material:+d}   games played {len(w.games)}\n"
                                  f"FEN {b.fen()}")
            self.moves.delete("1.0", "end")
            text = self.annotated()
            self.moves.insert("end", text)

    def profile_to_sliders(self):
        """The league box's expert profile (territory_space/style/profiles.json) set on the sliders."""
        from chessduel import load_territory
        import strategic
        try:
            p = load_territory(self.league_name.get()) or strategic.DEFAULT_PROFILE
        except (KeyError, OSError, ValueError):
            p = strategic.DEFAULT_PROFILE
        self.base_profile = p
        c, wts = p.get("center", {}), p.get("weights", {})
        vals = dict(core=c.get("core", 0.0), ring=c.get("ring", 0.0), king_zone=wts.get("king_zone", 1.0),
                    development=wts.get("development", 2.0), castling=wts.get("castling", wts.get("development", 2.0) / 2),
                    promotion=wts.get("promotion", strategic.PROMOTION_STEP), mate=wts.get("mate", strategic.MATE_WEIGHT),
                    pawn_structure=wts.get("pawn_structure", strategic.PAWN_WEIGHT), square_plans=wts.get("square_plans", 1.0),
                    tempo=wts.get("tempo", strategic.weight("dev_b1", p, set())), tension=wts.get("tension", 0.0),
                    **{k: wts.get(k, 1.0) for k in ("stop_pawn", "stop_knight", "stop_bishop", "stop_rook", "stop_queen", "stop_king")})
        for k, v in vals.items():
            self.pvars[k].set(v)
            self.plabels[k].config(text=f"{v:.2f}")
        for k, v in self.fvars.items():
            v.set(k in p.get("foundations", ()))
        self.slider_moved(None)

    def profile_from_sliders(self):
        """The profile the sliders show: the expert's, with its center core and ring, weights and foundations as set (its other center
        regions kept); named apart for each change (the board's readings are kept per profile name)."""
        base = self.__dict__.get("base_profile") or {}
        center = {k: v for k, v in base.get("center", {}).items() if k not in ("core", "ring")}
        for k in ("core", "ring"):
            if self.pvars[k].get() > 0.005:
                center[k] = round(self.pvars[k].get(), 3)
        return dict(name=f"{base.get('name', 'default')} (custom {self.custom_n})" if self.custom_n else base.get("name", "default"),
                    foundations=[k for k, v in self.fvars.items() if v.get()], center=center,
                    weights=dict(king_zone=round(self.pvars["king_zone"].get(), 3), development=round(self.pvars["development"].get(), 3),
                                 castling=round(self.pvars["castling"].get(), 3), promotion=round(self.pvars["promotion"].get(), 3),
                                 mate=round(self.pvars["mate"].get(), 3), pawn_structure=round(self.pvars["pawn_structure"].get(), 3),
                                 square_plans=round(self.pvars["square_plans"].get(), 3), tempo=round(self.pvars["tempo"].get(), 3), tension=round(self.pvars["tension"].get(), 3),
                                 **{k: round(self.pvars[k].get(), 3) for k in ("stop_pawn", "stop_knight", "stop_bishop", "stop_rook",
                                                                               "stop_queen", "stop_king")}))

    SETTINGS = Path(__file__).parent / "play_settings.json"

    def load_settings(self):
        """The territory profile as you left it (play_settings.json): the expert, the sliders and the foundations."""
        import json
        try:
            st = json.loads(self.SETTINGS.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if st.get("league_name"):
            self.league_name.set(st["league_name"])
            self.profile_to_sliders()
        for k, v in (st.get("sliders") or {}).items():
            if k in self.pvars:
                self.pvars[k].set(v)
                self.plabels[k].config(text=f"{v:.2f}")
        for k, v in (st.get("foundations") or {}).items():
            if k in self.fvars:
                self.fvars[k].set(bool(v))
        self.custom_n = max(self.custom_n, int(st.get("custom_n", 1)))
        if st.get("leela_net") in LEELA_NETS:
            self.leela_net.set(st["leela_net"])
        if st.get("mate_end") in MATE_END_CHOICES:
            self.mate_end.set(st["mate_end"])
        self.mate_end_moved(save=False)
        self._loading = False

    def save_settings(self):
        import json
        if self.__dict__.get("_loading", True) is True and not self.__dict__.get("_loaded_once"):
            return
        st = dict(league_name=self.league_name.get(), sliders={k: round(v.get(), 3) for k, v in self.pvars.items()},
                  foundations={k: v.get() for k, v in self.fvars.items()}, custom_n=self.custom_n, mate_end=self.mate_end.get(),
                  leela_net=self.leela_net.get())
        try:
            self.SETTINGS.write_text(json.dumps(st, indent=1), encoding="utf-8")
        except OSError:
            pass

    def slider_moved(self, key):
        """A slider or a foundation changed: shown, and the playing mind's profile changed at once (read at its next decision)."""
        if key is not None:
            self.plabels[key].config(text=f"{self.pvars[key].get():.2f}")
            self.custom_n += 1
        elif self.__dict__.get("base_profile") is not None and self.__dict__.get("custom_n") is not None:
            self.custom_n += 1
        if self.__dict__.get("w") is not None:
            self.w.territory_profile = self.profile_from_sliders()
        if self.__dict__.get("_loaded_once"):
            self.save_settings()

    def watch(self):
        """Watch vs Leela (the user, 2026-11-24): the mind as it is, with these settings, against Leela's policy at temperature 0.5
        (engine_side.EngineSide, 'lc0t:0.5:small'), Leela playing your colour; a new game (same mind) at each game's end and after every 7
        lessons kept in a game. Pressed again: stops after the move in hand."""
        if self.__dict__.get("watching"):
            self.watching = False
            self.watch_btn.config(text="Watch vs Leela")
            return
        if self.w is None:
            self.status.config(text="press New mind first")
            return
        self.watching = True
        self.watch_net = self.leela_net.get()   # (read on this thread, for the watch loop)
        self.watch_btn.config(text="Stop watching")
        self.run(self._watch)

    def ask_continue(self, why_, ev):
        """(window thread) The modal: continue with a new game, or stop watching. Closing it counts as stop."""
        kept = len(self.__dict__.get("lessons_kept") or {})
        total = self.__dict__.get("lessons_total", 0) + kept
        d = tk.Toplevel(self)
        d.title("Watch vs Leela")
        d.configure(bg=BG)
        d.transient(self)
        d.resizable(False, False)
        ttk.Label(d, text=f"New game? ({why_})", font=("Segoe UI", 11, "bold")).pack(padx=20, pady=(16, 4))
        ttk.Label(d, text=f"Lessons learned: {kept} this game, {total} in all").pack(padx=20, pady=(0, 12))
        row = ttk.Frame(d)
        row.pack(pady=(0, 16))

        def answer(go):
            self.watch_go = go
            d.destroy()
            ev.set()
        ttk.Button(row, text="Continue", command=lambda: answer(True)).pack(side="left", padx=8)
        ttk.Button(row, text="Stop", command=lambda: answer(False)).pack(side="left", padx=8)
        d.protocol("WM_DELETE_WINDOW", lambda: answer(False))
        d.update_idletasks()
        d.geometry(f"+{self.winfo_rootx() + (self.winfo_width() - d.winfo_width()) // 2}+{self.winfo_rooty() + 200}")
        d.grab_set()
        d.focus_set()

    def _watch(self):
        from engine_side import EngineSide
        lee = self.__dict__.get("leela")
        if lee is None:
            lee = self.leela = EngineSide(self.w, seed=0, spec=f"lc0t:0.5:{self.__dict__.get('watch_net') or 'small'}")
        while self.__dict__.get("watching"):
            w = self.w
            lee.world = w
            if w.over() or w.moved >= w.moves:
                self._restart_game("the game ended")
                continue
            m_ = self.mate_end_now()   # (the dropdown: a forced mate within X ends the game, the mating side the winner)
            if m_ is not None:
                self._restart_game(f"{NAME[m_[0]]} has a forced mate in {m_[1]} (auto-ended at mate in {self.mate_end_n})",
                                   result="1-0" if m_[0] == WHITE else "0-1")
                continue
            if len(self.__dict__.get("lessons_kept") or {}) >= 7:   # (the user, 2026-11-24: 7 lessons AND the mind down at least 10 in material)
                b = chess.Board(w.board.to_fen())
                val = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9}
                down = sum(v * (len(b.pieces(p, not self.me)) - len(b.pieces(p, self.me))) for p, v in val.items())
                if down >= 10:
                    self._restart_game(f"7 lessons learned and down {down} in material")
                    continue
            if w.board.turn != self.me:
                w.actor = NAME[not self.me]   # (the world offers moves to whoever acts: Leela's side, as EngineSide.tick sets it)
                offers = w.offers()
                if not offers:
                    self._restart_game("no move on offer")
                    continue
                labels = sorted(offers)
                lab = lee.policy_pick(w, offers, labels) or lee.rng.choice(labels)
                self.q.put(("status", f"Leela plays {offers[lab].uci()}"))
                self._human(chess.Move.from_uci(offers[lab].uci()))   # (its move, then the mind's turn, as yours would be)
            else:
                self._mind_turn()
        lee.close()
        self.leela = None
        self.q.put(("status", "stopped watching"))

    def _restart_game(self, why, result=None):
        """A new game, the same mind: this game's lessons added to the total, the count for the new game from 0. While watching, you're
        asked first (the user, 2026-11-24: "Why not have a modal that lets me continue or not"): No stops watching, the board as it is."""
        if self.__dict__.get("watching"):
            ev = threading.Event()
            self.q.put(("ask_continue", (why, ev)))   # (asked on the window's thread; this thread waits for the answer)
            ev.wait()
            self.save_game(why, result=result)
            if not self.__dict__.get("watch_go"):
                self.watching = False
                self.q.put(("watch_off", None))
                return
        kept = self.__dict__.get("lessons_kept") or {}
        self.lessons_total = self.__dict__.get("lessons_total", 0) + len(kept)
        self.lessons_kept, self.changed_n = {}, 0
        p = self.__dict__.get("lessons_proc")
        if p is not None and p.poll() is None:
            p.kill()
        self.lessons_out, self.lessons_pending = None, False
        self.q.put(("status", f"new game ({why}); lessons so far {self.lessons_total}"))
        self.q.put(("badge", f"Lessons learned (0 this game, {self.lessons_total} in all)"))
        self._new_game()

    def badge(self):
        """The button's badge (the user, 2026-11-23: "I only want the ones that changed"): how many of its decisions the mind would now
        play differently, from the last check; none shown before the first."""
        ch = self.__dict__.get("changed_n")
        return "Lessons learned" + (f" ({ch})" if ch is not None else "")

    def lessons(self):
        """Lessons learned: the latest finished background check's list (start_lessons_bg), shown at the top of the Why panel; with none
        yet, the check run here (lessons_view; play waits)."""
        if not self.w or not self.__dict__.get("trace_dir"):
            return
        if self.__dict__.get("lessons_list"):
            self.why.insert("1.0", NL.join(self.lessons_list) + NL + NL)
            return
        p = self.__dict__.get("lessons_proc")
        if p is not None and p.poll() is None:   # (a background check running, nothing found yet: not a second check on its files)
            self.why.insert("1.0", "Lessons learned: still checking its earlier decisions; nothing changed so far." + NL + NL)
            return
        self.run(self._lessons)

    def _lessons(self):
        import lessons_view
        a, w = self.a, self.w
        now = str(self.trace_dir / "now.pkl")
        rung4p.save_run(now, a, w, None, {"played": list(self.played)})
        game = len(w.games) + 1
        n = sum(1 for f in os.listdir(self.trace_dir) if f.startswith(f"g{game}_m"))
        self.q.put(("lesson", f"Lessons learned in game {game}: its {n} decisions re-run by the mind as it is now; the moves it played "
                              f"and no longer ranks first (about 15 s each):"))
        done = [0]

        def report(line):
            self.q.put(("lesson", line))

        def stop():
            done[0] += 1
            self.q.put(("status", f"lessons learned: re-running decision {done[0]} of {n}"))
            return False
        out = lessons_view.lessons(str(self.trace_dir), game, list(self.played), now, report=report, stop=stop)
        self.q.put(("lesson", f"  ({len(out)} of {n} decisions changed; newest first, below)"))
        self.changed_n = len(out)
        self.q.put(("badge", self.badge()))
        self.q.put(("status", f"lessons learned: {len(out)} of {n} decisions it would now play differently"))

    def save_game(self, why_=None, result=None):
        """(worker thread) The game as played, appended to games.pgn in the mind's play_traces folder (the user, 2026-11-24: yes to
        "save each finished game ... with the blunder marks and the reason the game ended"). Once per game."""
        if self.w is None or not self.played or self.__dict__.get("game_saved") == (id(self.w), len(self.w.games)):
            return
        self.game_saved = (id(self.w), len(self.w.games))
        try:
            if not self.__dict__.get("trace_dir"):
                self.trace_dir = Path(__file__).parent / "play_traces" / time.strftime("%Y%m%d_%H%M%S")
                self.trace_dir.mkdir(parents=True, exist_ok=True)
            b = chess.Board(self.w.board.to_fen())
            res = result or b.result(claim_draw=False)
            if why_ is None:
                why_ = "game over" if res != "*" else ("the 300 half-move cap" if self.w.moved >= self.w.moves else "stopped (New game)")
            mind = f"Gerundelle {self.__dict__.get('label', 'mind')}"
            other = f"Leela lc0t:0.5:{self.__dict__.get('watch_net') or 'small'}" if self.__dict__.get("watching") else "You"
            white, black = (mind, other) if self.me == WHITE else (other, mind)   # (self.me: the mind's colour)
            head = {"Event": "Watch vs Leela" if other.startswith("Leela") else "Play vs mind", "Site": "play_mind.py",
                    "Date": time.strftime("%Y.%m.%d"), "Round": str(len(self.w.games) + 1), "White": white, "Black": black,
                    "Result": res, "Termination": why_, "FEN_end": b.fen()}
            text = "".join(f'[{k} "{v}"]\n' for k, v in head.items()) + "\n" + self.annotated() + f" {res}\n\n"
            with open(self.trace_dir / "games.pgn", "a", encoding="utf-8") as f:
                f.write(text)
            self.q.put(("status", f"game {len(self.w.games) + 1} saved to {self.trace_dir.name}/games.pgn ({why_})"))
        except Exception as x:
            self.q.put(("status", f"(the game not saved: {type(x).__name__}: {x})"))

    def annotated(self):
        """The moves numbered, the mind's marked by the blunder check (??, ?, ?!, !)."""
        marks = self.__dict__.get("marks") or {}
        return " ".join((f"{i // 2 + 1}. " if i % 2 == 0 else "") + s + marks.get(i, "") for i, s in enumerate(self.played))

    def copy_why(self):
        self.clipboard_clear()
        self.clipboard_append(f"Moves: {' '.join(self.played) if self.w else ''}\nAnnotated: {self.annotated() if self.w else ''}\n\n"
                              + self.why.get("1.0", "end").strip() + "\n")
        self.update()
        self.copied.config(text="copied")
        self.after(2000, lambda: self.copied.config(text=""))

    BLUNDER_AT, MISTAKE_AT, INACCURACY_AT, ONLY_BY, JUDGE_DEPTH = 3.0, 1.0, 0.5, 1.0, 14   # (pawns against Stockfish's best; "!" when
    #   it played the best and the next best is ONLY_BY worse; my thresholds)

    def judge(self, fen, uci):
        """The blunder check (the user, 2026-11-23): Stockfish's verdict on the mind's move — its loss against the best move, in pawns —
        for the person playing it, never for the mind (its own engine, nothing written to the mind or world). -> a line for the Why panel."""
        import chess.engine
        try:
            if self.__dict__.get("_judge_eng") is None:
                self._judge_eng = chess.engine.SimpleEngine.popen_uci(mate_oracle.ENGINE)
                self._judge_eng.configure({"Threads": 1})
            eng = self._judge_eng
            b = chess.Board(fen)
            lim = chess.engine.Limit(depth=self.JUDGE_DEPTH)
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
            kind = ("BLUNDER" if loss >= self.BLUNDER_AT else "mistake" if loss >= self.MISTAKE_AT else
                    "inaccuracy" if loss >= self.INACCURACY_AT else "ok")
            only = bm is not None and bm.uci() == uci and second is not None and (s_best - second) / 100 >= self.ONLY_BY
            mark = {"BLUNDER": "??", "mistake": "?", "inaccuracy": "?!"}.get(kind, "!" if only else "")
            if only:
                kind = "the only good move"
            best_san = b.san(bm) if bm is not None else "?"
            line = (f"   {kind} (Stockfish depth {self.JUDGE_DEPTH}, not seen by the mind): loses {loss:.2f} against {best_san}"
                    f" (eval after, its side: {s_after / 100:+.2f})")
            if kind in ("BLUNDER", "mistake", "inaccuracy") and self.__dict__.get("last_pkl"):
                line += NL + f"      trace it: python -X utf8 replay_play.py {Path(self.last_pkl).relative_to(Path(__file__).parent).as_posix()}"
            return line, mark
        except Exception as x:
            return f"   (blunder check failed: {type(x).__name__}: {x})", ""

    def close(self):
        p = self.__dict__.get("lessons_proc")
        if p is not None and p.poll() is None:
            p.kill()
        try:
            if self.__dict__.get("_judge_eng") is not None:
                self._judge_eng.quit()
        except Exception:
            pass
        try:
            mate_oracle.close()
        finally:
            self.destroy()


if __name__ == "__main__":
    Play().mainloop()
