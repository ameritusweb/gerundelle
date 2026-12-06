"""Play Wateriolo, or step through the mind's moves, in a tkinter window, the score kept (the user, 2026-12-06).

The grid is drawn in sub-cells: brick dark, a dry pipe grey, water blue where it runs along the tile's grain, orange where it runs
athwart, violet in a tile where the two fronts meet; the tiles' boundaries drawn; a green bar on the tile's edge where the pipe's
entrance opens through it and a red bar at the exit (water running entrance to exit runs along the grain); a white arrow along each wet pipe shows the way its water runs, a faint
arrow along a dry pipe its grain; the hole (the --hole variant) black; the tile
last pushed outlined. The panel keeps the score against the deal's ceiling (1.2 x the pipe cells), the wet cells, the pushes made and how
many were the best on offer by the exact score, and the score's course.

- **You play:** left click turns a tile a quarter turn clockwise, right click flips it left to right, Shift + left click shifts it into
  the hole (where that is on offer). Each of your pushes is a slice, and the water lands the slice after.
- **The mind plays:** Step runs one slice of the newest mind, Step score runs slices until the score changes (at most 60), (shared/newest_mind.py, the build PLAN.md sec. 9 adopted: sequences of up to
  three pushes, `--chain 3`); Run keeps stepping until Pause. The Why panel shows each decision: the push, its work, what the forces
  predicted for it, the defense the mind felt, the want in hand, and the exact gain against the best push on offer (an instrument's
  reading, never shown to the mind); two small views show the pushed tile and its neighbours before the push and after it landed. You and the mind can take turns on one grid: the mind perceives your pushes as changes it did not
  make.
- The mind runs on a worker thread, which alone touches the mind and the world; the window draws snapshots it is sent (play_core.py's
  pattern). Nothing is saved.
Run: cd wateriolo; set PYTHONHASHSEED=0; python -X utf8 play_mind.py [--seed 0] [--hole] [--chain 3] [--names]
     python -X utf8 play_mind.py --smoke 4     build, step the mind 4 slices, make one click-made push, draw, close (a check, no window left)"""
import argparse
import os
import queue
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import hashseed  # noqa: E402,F401  (relaunches with PYTHONHASHSEED=0 unless set: the mind's runs are replayable)
import tkinter as tk  # noqa: E402

import run  # noqa: E402
from world import inv_id  # noqa: E402

CELL = 17
MINI = 13   # the before / after views' sub-cell
SCORE_CAP = 60   # slices Step score runs at most without the score changing
COLOURS = dict(brick="#2b2b30", dry="#9a9aa0", along="#3b7dd8", athwart="#e8902a", meeting="#9b59b6", hole="#000000", bg="#0e0e11",
               grid="#7a7a86", entrance="#2ecc71", exit="#e74c3c")


def snapshot(w, a, decision=None):
    """What the window draws: every tile's cells and water, the hole, the score and the mind's last decision (built on the worker)."""
    tiles = []
    for rc, t in w.board.items():
        wt = w.water["tiles"].get(rc) or dict(wet=False, along=0.0, athwart=0.0)   # (a tile just shifted into the hole: the water shown is the
        # last landing's, which has no entry at its new cell; it reads dry until the landing. Found 2026-12-06 at the mind's first shift)
        colour = "dry" if not wt["wet"] else "along" if wt["athwart"] == 0 else "athwart" if wt["along"] == 0 else "meeting"
        tiles.append((rc, t[0], colour, t[1], t[2], wt["along"], w.pipe_name[rc]))   # (the path, its water, the sides of entrance and
        # exit, the sub-cells the water runs along the grain in counted from the entrance, the tile's name)
    return dict(tiles=tiles, hole=w.hole, n=w.n, score=w.score(), ceiling=w.ceiling, wet=w.wet_cells(), t=w.t, moved=w.moved,
                history=list(w.history), last=w.last_push[0] if w.last_push else None, pending=w.pending, decision=decision,
                goal=a.goal if a else None, stack=list(a.stack) if a else [], pool=len(a.mind.pool) if a else 0)


class Worker(threading.Thread):
    """The mind's thread: builds the world and the mind, runs the window's jobs (step, human push, new game) and posts snapshots."""

    def __init__(self, out, seed, hole, chain, names):
        super().__init__(daemon=True)
        self.out, self.jobs = out, queue.Queue()
        self.seed, self.hole, self.chain, self.names = seed, hole, chain, names
        self.running = False
        self.best_taken = self.pushes = 0

    def build(self):
        self.a, self.w = run.build(self.seed, on=(), chain=self.chain, names=self.names, hole=self.hole)
        self.best_taken = self.pushes = 0
        self.out.put(("snap", snapshot(self.w, self.a)))
        self.out.put(("status", f"seed {self.seed}: {self.w.n} x {self.w.n}, {self.w.total_cells} pipe cells, ceiling {self.w.ceiling:.1f}"
                                f"{', the hole at ' + str(self.w.hole) if self.w.hole else ''}"))

    def step(self):
        """One slice of the mind, as run.py runs it, with the instrument's bar for the decision (never shown to the mind)."""
        a, w = self.a, self.w
        invs = w.invitations()
        bar = {inv_id(i): w.score_after(i) for i in invs} if invs else {}
        preds = {}
        for e, n, f, rel, chain in (w.push_predictions() if invs else []):
            preds.setdefault(chain[0], []).append(rel if len(chain) == 1 else f"{rel} in {len(chain)}")
        before_view = (snapshot(w, a)["tiles"], w.hole)   # (the tiles before the push, for the before / after view)
        run.give(a, w)
        a.mind.potentials = w.potentials()
        before = len(w.log)
        t0 = time.time()
        a.tick()
        dt = time.time() - t0
        decision = None
        if len(w.log) > before and w.log[-1][2]:
            pid = w.log[-1][1]
            self.pushes += 1
            best = max(bar.values()) if bar else None
            if best is not None and abs(bar.get(pid, -1e9) - best) < 1e-9:
                self.best_taken += 1
            anti = (a.mind.__dict__.get("anti_defense") or {}).get(pid)
            decision = dict(push=pid, work=a.mind.potentials.get(pid, 1.0), preds=preds.get(pid, [])[:8],
                            anti=anti, gain=(bar[pid] - w.score()) if pid in bar else None, best=(best - w.score()) if best is not None else None,
                            goal=a.goal, t=w.t - 1, seconds=dt, before=before_view, tile=w.pipe_name[w.last_push[0]])
        elif invs:
            decision = dict(push=None, goal=a.goal, t=w.t - 1, seconds=dt)
        snap = snapshot(w, a, decision)
        snap.update(pushes=self.pushes, best_taken=self.best_taken)
        self.out.put(("snap", snap))

    def human(self, verb, rc):
        """A click-made push: the push on offer for that tile and verb, then the landing (two slices)."""
        w = self.w
        inv = next((i for i, (v, r) in w.offered().items() if v == verb and r == rc), None)
        if inv is None:
            self.out.put(("status", f"{verb} is not on offer for the tile at {rc}" + (" (a landing is pending: step first)" if w.pending else "")))
            snap = snapshot(w, self.a, dict(push=None, human=True, refused=f"{verb} at {rc}", t=w.t))
            snap.update(pushes=self.pushes, best_taken=self.best_taken)
            self.out.put(("snap", snap))
            return
        before_view = (snapshot(w, self.a)["tiles"], w.hole)
        w.act(inv)
        w.act(None)
        snap = snapshot(w, self.a, dict(push=inv_id(inv), human=True, t=w.t - 2, before=before_view, tile=w.pipe_name[w.last_push[0]]))
        snap.update(pushes=self.pushes, best_taken=self.best_taken)
        self.out.put(("snap", snap))

    def run(self):
        try:
            self.loop()
        except Exception:   # (the thread would die silently and the window freeze: say so instead)
            import traceback
            err = traceback.format_exc()
            print(err, file=sys.stderr, flush=True)
            self.out.put(("status", "the mind's thread stopped: " + err.strip().splitlines()[-1]))

    def loop(self):
        self.build()
        while True:
            try:
                job = self.jobs.get(timeout=0.05)
            except queue.Empty:
                if self.running:
                    self.step()
                continue
            kind, *args = job
            if kind == "step":
                self.step()
            elif kind == "step_score":   # slices until the score changes (a landing that fills or dries something), at most SCORE_CAP
                start, n = self.w.score(), 0
                while abs(self.w.score() - start) < 1e-9 and n < SCORE_CAP and self.jobs.empty():
                    self.step()
                    n += 1
                self.out.put(("status", f"step score: {n} slices, {start:.1f} -> {self.w.score():.1f}" + (" (the cap)" if n >= SCORE_CAP and abs(self.w.score() - start) < 1e-9 else "")))
            elif kind == "run":
                self.running = args[0]
            elif kind == "human":
                self.human(*args)
            elif kind == "new":
                self.seed, self.hole = args[0], args[1]
                self.running = False
                self.build()
            elif kind == "quit":
                return


class App(tk.Tk):
    def __init__(self, args):
        super().__init__()
        self.title("Wateriolo: play, or step through the mind")
        self.configure(bg=COLOURS["bg"])
        self.out = queue.Queue()
        self.worker = Worker(self.out, args.seed, args.hole, args.chain, args.names)
        n = args.n
        size = 3 * n * CELL + 2
        self.canvas = tk.Canvas(self, width=size, height=size, bg=COLOURS["bg"], highlightthickness=0)
        self.canvas.grid(row=0, column=0, rowspan=8, padx=6, pady=6)
        self.canvas.bind("<Button-1>", lambda e: self.click(e, "turn"))
        self.canvas.bind("<Shift-Button-1>", lambda e: self.click(e, "shift"))
        self.canvas.bind("<Button-3>", lambda e: self.click(e, "flip"))
        panel = tk.Frame(self, bg=COLOURS["bg"])
        panel.grid(row=0, column=1, sticky="n", padx=6, pady=6)
        fg = "#e6e6e6"
        self.score = tk.Label(panel, text="", font=("Consolas", 14, "bold"), fg=fg, bg=COLOURS["bg"], justify="left", anchor="w")
        self.score.pack(anchor="w")
        self.status = tk.Label(panel, text="building the mind...", font=("Consolas", 10), fg="#b0b0b8", bg=COLOURS["bg"], justify="left",
                               anchor="w", wraplength=420)
        self.status.pack(anchor="w", pady=(4, 8))
        row = tk.Frame(panel, bg=COLOURS["bg"])
        row.pack(anchor="w")
        tk.Button(row, text="Step", width=8, command=self.step).pack(side="left")
        tk.Button(row, text="Step score", width=10, command=lambda: self.worker.jobs.put(("step_score",))).pack(side="left", padx=4)
        self.run_btn = tk.Button(row, text="Run", width=8, command=self.toggle_run)
        self.run_btn.pack(side="left", padx=4)
        tk.Label(row, text="seed", fg=fg, bg=COLOURS["bg"]).pack(side="left", padx=(12, 2))
        self.seed_var = tk.StringVar(value=str(args.seed))
        tk.Entry(row, textvariable=self.seed_var, width=5).pack(side="left")
        self.hole_var = tk.BooleanVar(value=args.hole)
        tk.Checkbutton(row, text="hole", variable=self.hole_var, fg=fg, bg=COLOURS["bg"], selectcolor="#333").pack(side="left", padx=4)
        tk.Button(row, text="New game", command=self.new_game).pack(side="left", padx=4)
        tk.Label(panel, text="left click: turn   right click: flip   shift + left click: shift into the hole", font=("Consolas", 9),
                 fg="#8a8a92", bg=COLOURS["bg"]).pack(anchor="w", pady=(6, 2))
        legend = tk.Frame(panel, bg=COLOURS["bg"])
        legend.pack(anchor="w", pady=(2, 2))
        for colour, text in (("dry", "dry pipe"), ("along", "water along the grain (1.2)"), ("athwart", "athwart (0.8)"),
                             ("meeting", "fronts meeting"), ("entrance", "entrance"), ("exit", "exit"), ("hole", "the hole")):
            tk.Label(legend, text="  ", bg=COLOURS[colour]).pack(side="left", padx=(6, 2))
            tk.Label(legend, text=text, font=("Consolas", 9), fg="#b0b0b8", bg=COLOURS["bg"]).pack(side="left")
        views = tk.Frame(panel, bg=COLOURS["bg"])
        views.pack(anchor="w", pady=(8, 2))
        self.minis = {}
        for i, (key, title) in enumerate((("before", "before the push"), ("after", "after it landed"))):
            tk.Label(views, text=title, font=("Consolas", 9), fg=fg, bg=COLOURS["bg"]).grid(row=0, column=i, padx=8)
            mini = tk.Canvas(views, width=3 * 3 * MINI + 2, height=3 * 3 * MINI + 2, bg=COLOURS["bg"], highlightthickness=0)
            mini.grid(row=1, column=i, padx=8)
            self.minis[key] = mini
        self.view_note = tk.Label(views, text="the pushed tile and its neighbours; the water as it stood, then as it landed", font=("Consolas", 8),
                                  fg="#8a8a92", bg=COLOURS["bg"])
        self.view_note.grid(row=2, column=0, columnspan=2)
        tk.Label(panel, text="Why (the mind's decisions, newest first)", font=("Consolas", 10, "bold"), fg=fg, bg=COLOURS["bg"]).pack(anchor="w", pady=(8, 2))
        self.why = tk.Text(panel, width=62, height=26, font=("Consolas", 9), bg="#17171c", fg=fg, wrap="word", relief="flat")
        self.why.pack(anchor="w")
        self.course = tk.Label(panel, text="", font=("Consolas", 9), fg="#b0b0b8", bg=COLOURS["bg"], justify="left", anchor="w", wraplength=440)
        self.course.pack(anchor="w", pady=(6, 0))
        self.snap = None
        self.running = False
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.worker.start()
        self.after(100, self.poll)

    # ---- the window's side -----------------------------------------------------------------------------------------------------------

    def step(self):
        self.worker.jobs.put(("step",))

    def toggle_run(self):
        self.running = not self.running
        self.run_btn.config(text="Pause" if self.running else "Run")
        self.worker.jobs.put(("run", self.running))

    def new_game(self):
        try:
            seed = int(self.seed_var.get())
        except ValueError:
            seed = 0
        self.running = False
        self.run_btn.config(text="Run")
        self.why.delete("1.0", "end")
        self.worker.jobs.put(("new", seed, bool(self.hole_var.get())))

    def tile_at(self, x, y):
        n = self.snap["n"] if self.snap else 11
        r, c = int((y - 1) // (3 * CELL)), int((x - 1) // (3 * CELL))
        return (r, c) if 0 <= r < n and 0 <= c < n else None

    def click(self, ev, verb):
        rc = self.tile_at(ev.x, ev.y)
        if rc is not None:
            self.worker.jobs.put(("human", verb, rc))

    def poll(self):
        try:
            while True:
                kind, payload = self.out.get_nowait()
                if kind == "snap":
                    self.snap = payload
                    self.draw()
                    self.tell(payload)
                elif kind == "status":
                    self.status.config(text=payload)
        except queue.Empty:
            pass
        self.after(100, self.poll)

    def tell(self, s):
        self.score.config(text=f"score {s['score']:.1f} / {s['ceiling']:.1f}    wet {s['wet']:.0f}    slice {s['t']}    pushes {s.get('pushes', 0)}"
                               f"  (best on offer {s.get('best_taken', 0)})" + (f"    hole at {s['hole']}" if s['hole'] is not None else ""))
        hist = s["history"]
        marks = [f"{t}:{sc:.0f}" for t, sc in hist[-14:]]
        self.course.config(text="the score's course (slice:score): " + "  ".join(marks))
        d = s.get("decision")
        if d is None:
            return
        if d.get("human") and d.get("refused"):
            line = f"slice {d['t']}: you: {d['refused']} is not on offer now\n"
        elif d.get("human"):
            line = f"slice {d['t']}: you: {short(d['push'])} -> score {s['score']:.1f}\n"
        elif d.get("push") is None:
            line = f"slice {d['t']}: the mind waits (goal {d.get('goal')}), {d['seconds']:.1f} s\n"
        else:
            parts = [f"slice {d['t']}: the mind: {short(d['push'])}  (work {d['work']:.1f}, {d['seconds']:.1f} s)"]
            if d.get("preds"):
                parts.append("   the forces predicted: " + ", ".join(d["preds"]))
            if d.get("anti") is not None:
                parts.append(f"   defense felt: {d['anti']:+.2f}")
            if d.get("goal"):
                parts.append(f"   want in hand: {d['goal']}")
            if d.get("gain") is not None:
                parts.append(f"   exact gain {d['gain']:+.1f}; the best on offer {d['best']:+.1f}" + ("  <- the best" if abs(d['gain'] - d['best']) < 1e-9 else ""))
            line = "\n".join(parts) + "\n"
        self.why.insert("1.0", line)

    def draw(self):
        s = self.snap
        self.paint(self.canvas, s["tiles"], s["hole"], (0, 0), s["n"], CELL, s["last"])
        d = s.get("decision") or {}
        if d.get("before") and d.get("tile"):
            before_tiles, before_hole = d["before"]
            at_before = next((rc for rc, *rest in before_tiles if rest[-1] == d["tile"]), None)
            at_after = next((rc for rc, *rest in s["tiles"] if rest[-1] == d["tile"]), None)
            for key, tiles, hole, centre in (("before", before_tiles, before_hole, at_before), ("after", s["tiles"], s["hole"], at_after)):
                if centre is not None:
                    self.paint(self.minis[key], tiles, hole, (centre[0] - 1, centre[1] - 1), 3, MINI, centre)

    def paint(self, c, tiles, hole, origin, span, cell, last):
        """The tiles from `origin` (row, column) over `span` x `span` tiles, each sub-cell `cell` px: the grid, or a view around one tile."""
        c.delete("all")
        r0, c0 = origin
        for (r, cc), path, colour, side_in, side_out, along, name in tiles:
            if not (r0 <= r < r0 + span and c0 <= cc < c0 + span):
                continue
            x0, y0 = 1 + (cc - c0) * 3 * cell, 1 + (r - r0) * 3 * cell
            c.create_rectangle(x0, y0, x0 + 3 * cell, y0 + 3 * cell, fill=COLOURS["brick"], outline="")
            for (pr, pc) in path:
                x, y = x0 + pc * cell, y0 + pr * cell
                c.create_rectangle(x, y, x + cell, y + cell, fill=COLOURS[colour], outline="")
            self.flow_arrows(c, x0, y0, path, colour, along, cell)
            for cell_, side, mark in ((path[0], side_in, COLOURS["entrance"]), (path[-1], side_out, COLOURS["exit"])):
                self.port_mark(c, x0 + cell_[1] * cell, y0 + cell_[0] * cell, side, mark, cell)   # (where the pipe opens through the edge)
            if last == (r, cc):
                c.create_rectangle(x0 + 1, y0 + 1, x0 + 3 * cell - 1, y0 + 3 * cell - 1, outline="#ffe119", width=2)
        for k in range(span + 1):   # the tiles' boundaries
            c.create_line(1, 1 + k * 3 * cell, 1 + span * 3 * cell, 1 + k * 3 * cell, fill=COLOURS["grid"], width=2)
            c.create_line(1 + k * 3 * cell, 1, 1 + k * 3 * cell, 1 + span * 3 * cell, fill=COLOURS["grid"], width=2)
        if hole is not None and r0 <= hole[0] < r0 + span and c0 <= hole[1] < c0 + span:
            x0, y0 = 1 + (hole[1] - c0) * 3 * cell, 1 + (hole[0] - r0) * 3 * cell
            c.create_rectangle(x0, y0, x0 + 3 * cell, y0 + 3 * cell, fill=COLOURS["hole"], outline="#44444c")

    @staticmethod
    def flow_arrows(c, x0, y0, path, colour, along, CELL=CELL):
        """The flow drawn along the pipe: an arrow entrance to exit where the water runs along the grain, exit to entrance where it runs
        athwart, both meeting in a meeting tile (the along part first, from the entrance); a dry tile shows its grain faintly."""
        pts = [(x0 + pc * CELL + CELL // 2, y0 + pr * CELL + CELL // 2) for pr, pc in path]
        shape = (7, 9, 3)
        if colour == "dry":
            c.create_line(*[v for p in pts for v in p], fill="#5a5a64", width=2, arrow=tk.LAST, arrowshape=shape) if len(pts) > 1 else None
            return
        if colour == "along":
            runs = [pts]
        elif colour == "athwart":
            runs = [pts[::-1]]
        else:   # meeting: the along cells from the entrance, the rest from the exit, the fronts meeting between
            k = max(1, min(len(pts) - 1, int(round(along))))
            runs = [pts[:k + 1], pts[k:][::-1]] if len(pts) > 2 else [pts, pts[::-1]]
        for run_ in runs:
            if len(run_) > 1:
                c.create_line(*[v for p in run_ for v in p], fill="#ffffff", width=2, arrow=tk.LAST, arrowshape=shape)

    @staticmethod
    def port_mark(c, x, y, side, colour, CELL=CELL):
        """A bar on the edge of a port's sub-cell, on the side the pipe opens through."""
        w = 4
        if side == "N":
            c.create_rectangle(x + 2, y, x + CELL - 2, y + w, fill=colour, outline="")
        elif side == "S":
            c.create_rectangle(x + 2, y + CELL - w, x + CELL - 2, y + CELL, fill=colour, outline="")
        elif side == "W":
            c.create_rectangle(x, y + 2, x + w, y + CELL - 2, fill=colour, outline="")
        else:
            c.create_rectangle(x + CELL - w, y + 2, x + CELL, y + CELL - 2, fill=colour, outline="")

    def close(self):
        self.worker.jobs.put(("quit",))
        self.destroy()


def short(pid):
    verb, rest = pid.split("_push:", 1)
    return f"{verb} {rest.rsplit('_', 1)[0]}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--n", type=int, default=11)
    ap.add_argument("--hole", action="store_true")
    ap.add_argument("--chain", type=int, default=3)
    ap.add_argument("--names", action="store_true")
    ap.add_argument("--smoke", type=int, default=0, help="build, step the mind this many slices, make one click-made push, draw, close")
    ap.add_argument("--smoke-run", type=float, default=0, help="press Run, wait this many seconds, report the slices run and the thread, close")
    args = ap.parse_args()
    app = App(args)
    if args.smoke_run:
        def go():
            app.toggle_run()
            app.after(int(args.smoke_run * 1000), report)

        def report():
            s = app.snap or {}
            print(f"smoke-run: after {args.smoke_run} s: slice {s.get('t')}, score {s.get('score')}, pushes {s.get('pushes')}, worker alive "
                  f"{app.worker.is_alive()}, running {app.running}, status '{app.status.cget('text')[:80]}'")
            app.toggle_run()
            app.after(500, app.close)
        app.after(500, go)
    if args.smoke:
        def driver():
            for _ in range(args.smoke + args.smoke % 2):   # (an even number of slices: the water landed, pushes on offer for the click)
                app.step()
            app.worker.jobs.put(("human", "turn", (0, 0)))
            app.after(200, finish)

        def finish():
            if app.snap is None or app.snap.get("decision") is None or not app.snap["decision"].get("human"):
                app.after(200, finish)
                return
            if app.snap["decision"].get("refused"):
                print("smoke: the click-made push was refused:", app.snap["decision"]["refused"])
            app.draw()
            app.update()
            s = app.snap
            print(f"smoke: slice {s['t']}, score {s['score']:.1f} / {s['ceiling']:.1f}, wet {s['wet']:.0f}, pushes {s.get('pushes')}, "
                  f"best on offer {s.get('best_taken')}, why lines {int(app.why.index('end-1c').split('.')[0])}, canvas items {len(app.canvas.find_all())}, "
                  f"before / after views {len(app.minis['before'].find_all())} / {len(app.minis['after'].find_all())} items")
            print(app.why.get("1.0", "end")[:600])
            app.close()
        app.after(500, driver)
    app.mainloop()


if __name__ == "__main__":
    main()
