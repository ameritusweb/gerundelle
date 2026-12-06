"""debugger.py checked without a person: the stepper alone (headless), and the window driven through a few steps.
  python -X utf8 -u debugger_check.py            headless: build, two decisions stepped slice by slice, every pane printed
  python -X utf8 -u debugger_check.py --window   the window: New mind, Step decision, Step slice, the panes read, close
  python -X utf8 -u debugger_check.py --editor   the territory editor: example previewed and applied, a decision stepped, the pane read
Re-launches itself with PYTHONHASHSEED=0 (debugger.py's own guard)."""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import debugger  # noqa: E402  (its import re-launches with PYTHONHASHSEED=0 if unset)


def headless():
    from pathlib import Path
    t = time.time()
    debugger.setup()
    print("setup %.1fs" % (time.time() - t), flush=True)
    import chess
    import chess.engine
    from mate_oracle import ENGINE
    t = time.time()
    g, holder = debugger.new(500)
    print("new %.1fs" % (time.time() - t), flush=True)
    opp = chess.engine.SimpleEngine.popen_uci(ENGINE)
    opp.configure({"Threads": 1, "Hash": 16})
    trace_dir = Path(HERE) / "debugger_traces" / time.strftime("%Y%m%d_%H%M%S_check")
    trace_dir.mkdir(parents=True, exist_ok=True)
    sp = debugger.Stepper(g, holder, opp, trace_dir)
    focus_sample = {}
    for d in range(2):
        t = time.time()
        events = sp.step_decision()
        print(f"decision {d}: {len(events)} events, %.1fs" % (time.time() - t), flush=True)
        for x in events:
            print("   " + x["line"], flush=True)
            if x.get("focus") and x["cat"] not in focus_sample:
                focus_sample[x["cat"]] = x
    for cat, x in list(focus_sample.items())[:4]:
        print(f"\n=== focus of a '{cat}' event ===\n{x['line']}\n{x['focus']}", flush=True)
    seams = []
    sp.micro = True   # a micro-stepped decision, every seam auto-continued: the pauses counted, nothing blocks
    sp.on_pause = lambda name, detail, lines, snap: (seams.append((name, detail[:70])), sp.gate.set())
    t = time.time()
    lines = sp.step_decision()
    sp.micro = False
    print(f"micro decision: {len(lines)} events, {len(seams)} seam pauses, %.1fs" % (time.time() - t), flush=True)
    for s in seams[:12]:
        print("   seam:", s, flush=True)
    rs = sp.st.get("tick_seconds") or []
    print("slice rate after pauses (should be ticks' own time, the pauses taken back out): "
          f"last {rs[-1]:.2f}s, mean {sp.st.get('slice_seconds', 0):.2f}s" if rs else "no tick_seconds", flush=True)
    snap = sp.snapshot()
    print("\nsnapshot:", snap["info"], "| fen", snap["fen"][:40], "| arrows", len(snap["arrows"]), flush=True)
    for name, text in snap["panes"].items():
        head = text.split(chr(10))
        print(f"\n--- {name} ({len(head)} lines) ---", flush=True)
        for x in head[:12]:
            print(x, flush=True)
    print("\nlog file:", sorted(p.name for p in trace_dir.iterdir()), flush=True)
    opp.quit()
    os._exit(0)


def window():
    def when_free(app, fn, timeout=900):
        t0 = time.time()

        def tick():
            if app.busy:
                if time.time() - t0 > timeout:
                    print("TIMEOUT waiting for the mind", flush=True)
                    app.close()
                app.after(200, tick)
            else:
                fn()
        app.after(200, tick)

    def drive(app):
        app.seed.set("500")
        app.new_mind()
        print("New mind pressed", flush=True)

        def s1():
            print("status:", app.status.cget("text"), flush=True)
            app.step("decision")
            print("Step decision pressed", flush=True)
            when_free(app, s2)

        def s2():
            print("status:", app.status.cget("text"), flush=True)
            for name, txt in app.panes.items():
                body = txt.get("1.0", "end").strip()
                print(f"pane {name}: {len(body)} chars | {body.splitlines()[0][:110] if body else '(EMPTY)'}", flush=True)
            print("log tail:", app.log.get("end-3l", "end").strip()[:200], flush=True)
            app.step("slice")   # micro is on by default: this should pause at a seam inside the slice
            wait_pause(app, s3)

        def wait_pause(app_, fn, timeout=600):   # until paused at a seam, or the step finished without one
            t0 = time.time()

            def tick():
                if app_.paused or not app_.busy:
                    fn()
                elif time.time() - t0 > timeout:
                    print("TIMEOUT waiting for a seam", flush=True)
                    app_.close()
                else:
                    app_.after(200, tick)
            app_.after(200, tick)

        seen = []
        stepped = [0]

        def s3():
            if app.paused:
                seen.append(app.status.cget("text"))
                app.step("slice")   # continue to the next seam
                wait_pause(app, s3)
                return
            if not seen and stepped[0] < 2:   # the first step was White's move (no mind tick): step again, into the mind's tick
                stepped[0] += 1
                app.step("slice")
                wait_pause(app, s3)
                return
            print(f"seams seen in the window: {len(seen)}", flush=True)
            for x in seen[:6]:
                print("   " + x[:110], flush=True)
            print("after the slice, status:", app.status.cget("text"), flush=True)
            print("trace folder:", sorted(p.name for p in app.stepper.trace_dir.iterdir()), flush=True)
            app.close()
        when_free(app, s1)

    debugger.main(driver=drive)


def presses():
    """The window driven as a person drives it: Step pressed every 300 ms with micro-stepping on, until the mind has moved
    twice or 150 presses pass. A stall (25 presses with nothing changing) dumps every thread's stack."""
    import faulthandler

    def drive(app):
        app.seed.set("500")
        app.new_mind()
        print("New mind pressed", flush=True)
        state = dict(n=0, same=0, last=None)

        def press():
            if app.stepper is None or app.busy and state["n"] == 0:
                app.after(300, press)
                return
            state["n"] += 1
            app.step("slice")
            sp = app.stepper
            focus_head = app.focus.get("1.0", "2.0").strip()
            new_focus = focus_head and focus_head != state.get("focus")
            if new_focus:
                state["focus"] = focus_head
                state["steps"] = state.get("steps", 0) + 1
            now = (sp.mind.t if sp else -1, len(sp.ucis) if sp else 0, len(app.pending), app.paused, app.busy)
            if state["n"] % 20 == 1:
                print(f"press {state['n']:3}: t={now[0]} moves={now[1]} pending={now[2]} paused={now[3]} "
                      f"steps={state.get('steps', 0)} bid_changes={sp.bid_changes} viz_items={len(app.viz.find_all())} "
                      f"| {focus_head[:90]}", flush=True)
            state["same"] = state["same"] + 1 if now == state["last"] and not new_focus else 0
            state["last"] = now
            if state["same"] >= 25:
                print("STALL: 25 presses changed nothing; every thread's stack:", flush=True)
                faulthandler.dump_traceback()
                app.close()
                return
            if state["n"] >= 120:
                print(f"DONE: {state['n']} presses gave {state.get('steps', 0)} distinct steps "
                      f"({sp.bid_changes} bid changes so far, t={sp.mind.t}); last focus: {focus_head[:100]}", flush=True)
                app.close()
                return
            app.after(250, press)
        press()

    debugger.main(driver=drive)


def editor():
    """The territory and gerund editor driven as a person drives it: New mind; the editor opened; the centre-control example previewed
    (the preview's regions, plan and moves printed); applied; a decision stepped with it; the Territory pane and the territory events
    read; a custom set clicked on the board and previewed; the mapping edited; the set saved; close."""
    def when_free(app, fn, timeout=900):
        t0 = time.time()

        def tick():
            if app.busy:
                if time.time() - t0 > timeout:
                    print("TIMEOUT waiting for the mind", flush=True)
                    app.close()
                app.after(200, tick)
            else:
                fn()
        app.after(200, tick)

    def drive(app):
        app.seed.set("500")
        app.new_mind()
        print("New mind pressed", flush=True)

        def s1():
            app.open_editor()
            ed = app.editor
            print("editor opened:", ed is not None and ed.alive(), flush=True)
            when_free(app, lambda: s2(ed))

        def s2(ed):
            print("library:", ed.library.size(), "| mapping lines:", len(ed.mapping.get("1.0", "end").strip().splitlines()), flush=True)
            ed.load_example("centre control")
            print("sentence:", ed.sentence.cget("text")[:160], flush=True)
            ed.do_preview()
            when_free(app, lambda: s3(ed))

        def s3(ed):
            pv = ed.last_preview or {}
            print("preview: regions", pv.get("regions"), "| plan", {k: v["doing"] for k, v in (pv.get("plan") or {}).items()},
                  "| moves that change it", len(pv.get("moves") or []), "| arrows drawn", len(ed.canvas.find_all()), flush=True)
            print("preview text head:", ed.preview.get("1.0", "4.0").strip()[:300], flush=True)
            ed.do_apply()
            when_free(app, lambda: s4(ed))

        def s4(ed):
            print("after apply: library", [ed.library.get(i) for i in range(ed.library.size())], "| status", ed.status.cget("text")[:100], flush=True)
            print("focus:", app.focus.get("1.0", "3.0").strip()[:200], flush=True)
            print("board tint squares:", len((app.focus_territory or {}).get("tint") or {}), "| arrows", len((app.focus_territory or {}).get("arrows") or []), flush=True)
            app.step("decision")
            when_free(app, lambda: s5(ed))

        def s5(ed):
            body = app.panes["territory"].get("1.0", "end").strip()
            print("Territory pane:", flush=True)
            for line in body.splitlines()[:14]:
                print("   " + line[:150], flush=True)
            log = app.log.get("1.0", "end")
            terr = [l for l in log.splitlines() if "territory" in l or "centercontrol" in l]
            print("territory lines in the log:", len(terr), terr[:4], flush=True)
            # a custom set: click e4 and d5 on the editor's board (a click turns the named set custom, seeded with its squares)
            import tkinter as tk
            for name in ("e4", "d5"):
                f, r = "abcdefgh".index(name[0]), int(name[1]) - 1
                ev = tk.Event()
                ev.x, ev.y = 18 + f * 50 + 25, 18 + (7 - r) * 50 + 25
                ed.on_click(ev)
            ed.v_name.set("mycentre")
            ed.v_title.set("my own centre")
            print("custom set:", sorted(ed.custom), "| set:", ed.v_set.get(), flush=True)
            ed.do_preview()
            when_free(app, lambda: s6(ed))

        def s6(ed):
            pv = ed.last_preview or {}
            print("custom preview:", pv.get("object"), pv.get("regions"), flush=True)
            ed.mapping.insert("end", chr(10) + "king_zone 2.5")
            ed.do_mapping()
            when_free(app, lambda: s7(ed))

        def s7(ed):
            print("mapping status:", ed.status.cget("text")[:120], flush=True)
            print("mapping text has king_zone 2.5:", "king_zone 2.5" in ed.mapping.get("1.0", "end"), flush=True)
            import tempfile
            path = os.path.join(tempfile.gettempdir(), "editor_check_set.json")
            ed.request("save", path)
            when_free(app, lambda: s8(ed, path))

        def s8(ed, path):
            print("saved:", os.path.exists(path), ed.status.cget("text")[:100], flush=True)
            print("trace folder:", sorted(p.name for p in app.stepper.trace_dir.iterdir()), flush=True)
            print("DONE", flush=True)
            app.close()
        when_free(app, s1)

    debugger.main(driver=drive)


if __name__ == "__main__":
    if "--window" in sys.argv:
        window()
    elif "--presses" in sys.argv:
        presses()
    elif "--editor" in sys.argv:
        editor()
    else:
        headless()
