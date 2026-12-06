"""play_core.py checked without a person: the mind built as the window builds it, and the window itself driven through a few moves.
  python -X utf8 -u play_core_check.py            the mind alone: three moves, its explanations, the world's readings (no window)
  python -X utf8 -u play_core_check.py --window   the window: New mind, a click-made move, the mind's answer, New game, Save mind, close
Run with PYTHONHASHSEED=0."""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import play_core  # noqa: E402


def headless():
    t = time.time()
    mc = play_core.setup()
    print("setup %.1fs" % (time.time() - t))
    import chess
    import web_chess
    t = time.time()
    g = play_core.new(mc, 7, human_white=True)
    print("new %.1fs" % (time.time() - t), "| register:", type(g.a.mind.understanding.rel).__name__, "(RelView: the core's)")
    for mv in ("e2e4", "g1f3", "f1c4"):
        g.human(mv)
        b0 = chess.Board(g.w.board.to_fen())
        t = time.time()
        n = len(g.explanations)
        for s in range(web_chess.MAX_SLICES):
            g.think()
            if g.over() or chess.Board(g.w.board.to_fen()).board_fen() != b0.board_fen():
                break
        print("after", mv, "->", g.last, "slices", s + 1, "%.1fs" % (time.time() - t), "|", g.status)
        print("   why:", (g.explanations[-1].split(chr(10))[0] if len(g.explanations) > n else "NONE")[:150])
    shown, where = dict(g.w.shown), dict(g.w.where)
    print("shown keys", len(shown), "pieces placed", len(where))
    st = g.a.__dict__.get("territory_assumptions")
    if st:
        import territory_assumptions
        print("territory assumptions:", territory_assumptions.summary(st))
        for line in play_core.asks_text(g, 0):
            print(line)
    sys.stdout.flush()
    os._exit(0)


def window():
    import chess

    def xy(app, sq):   # (a square's centre on the canvas, the board as drawn for the person's colour)
        f, r = chess.square_file(sq), chess.square_rank(sq)
        flip = app.me == play_core_WHITE
        df, dr = (7 - f, 7 - r) if flip else (f, r)
        return play_core.MARGIN + df * play_core.SQ + play_core.SQ // 2, play_core.MARGIN + (7 - dr) * play_core.SQ + play_core.SQ // 2

    class Ev:
        def __init__(self, x, y):
            self.x, self.y = x, y

    steps = []

    def when_free(app, fn, timeout=600):
        t0 = time.time()

        def tick():
            if app.busy:
                if time.time() - t0 > timeout:
                    print("TIMEOUT waiting for the mind")
                    sys.stdout.flush()
                    app.close()
                app.after(200, tick)
            else:
                fn()
        app.after(200, tick)

    def drive(app):
        global play_core_WHITE
        from chessduel import WHITE as play_core_WHITE  # noqa: F811
        app.seed.set("7")
        app.new_mind()
        print("New mind pressed")

        def s1():
            print("status:", app.status.cget("text"))
            app.click(Ev(*xy(app, chess.E2)))
            app.click(Ev(*xy(app, chess.E4)))
            print("clicked e2, e4; busy:", app.busy)
            when_free(app, s2)

        def s2():
            print("status:", app.status.cget("text"))
            print("moves:", app.moves.get("1.0", "end").strip())
            print("why head:", app.why.get("1.0", "2.0").strip()[:150])
            print("why verdict:", app.why.get("2.0", "3.0").strip()[:150])
            app.new_game()
            when_free(app, s3)

        def s3():
            print("after New game, status:", app.status.cget("text"), "| moves:", app.moves.get("1.0", "end").strip() or "(none)")
            app.save_mind()
            when_free(app, s4)

        def s4():
            print("status:", app.status.cget("text"))
            print("trace folder:", sorted(p.name for p in app.trace_dir.iterdir()))
            sys.stdout.flush()
            app.close()
        when_free(app, s1)

    play_core.main(driver=drive)


if __name__ == "__main__":
    if "--window" in sys.argv:
        window()
    else:
        headless()
