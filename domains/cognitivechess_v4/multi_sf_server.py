"""MultiMind as a match player, Stockfish choosing (cognitivechess_v4, 2026-12-04): chess v2's multimind_proc.py carried onto the v4 core
and match.py's protocol. One mind, the plain build on the core (play_core.new, assumptions off). At each of its decisions the mind as it
stands is saved once; every setting of settings16.json (the 16: MultiMind's) loads it in a process of its own, sets its knobs
(settings_at.apply, as opening_variety.apply), sees the other side's last move, lives the decision and its move, and saves the mind that
lived it. Stockfish (depth --sf-depth, never shown to any mind) evaluates each distinct move the worlds made from the mind's side; the
moves within --margin of the best are picked among by Dirichlet(--alpha) weights from a seeded RNG (multimind.py's choice, the user's
2026-11-24 design); the chosen world's saved mind is the one that carries on, its knobs set back to the mind's own. To match.py it is one
player: ("new", seed), ("move", the other side's move or None) -> ("move", uci), ("again", the ending move if unseen) -> ("ok", first),
("quit",). Log (--log): one json line a decision: fen, each world's move and eval, the near-best, the chosen setting.
  python -X utf8 match.py --a-cmd multi_sf_server.py --a-args "--sf-depth 14" --b-args "--code today --app --core v4" --games 1 --parallel 1 --out <dir>
Worker modes (one process each, spawned by the player): --init (a fresh mind saved), --world (one setting's decision), --again (the
page's new game on the carried mind)."""
import argparse
import copy
import json
import os
import random
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
SETTINGS = json.load(open(os.path.join(HERE, "settings16.json"), encoding="utf-8"))
AUTH = b"v4-match"


def save_core_mind(g, path):
    import save_mind
    terr_ = g.a.mind.territory.__dict__
    held_t = {k_: terr_.pop(k_) for k_ in ("serve_hook", "_core_served") if k_ in terr_}
    try:
        save_mind.save(g, path)
    finally:
        terr_.update(held_t)


def load_core_mind(mc, seed, human_white, path):
    import match_server
    import r0
    import save_mind
    g = r0.build("today", seed, {}, human_white=human_white)
    match_server.app_switches(g)
    save_mind.load(g, path)
    mc.install(g.a)
    return g


def base_knobs(g):
    """the mind's own knobs, patience, world switches and territory profile: what a setting changes (settings_at.apply)"""
    p, w = g.a.mind.p, g.w
    worlds = {k[len("world_"):] for s in SETTINGS["settings"] for k in s if k.startswith("world_")}
    return dict(knobs={k: getattr(p, k) for k in SETTINGS["bid_knobs"] if hasattr(p, k)}, patience=getattr(p, "patience", None),
                world={k: getattr(w, k) for k in worlds if hasattr(w, k)}, profile=copy.deepcopy(w.territory_profile))


def restore_knobs(g, base):
    p, w = g.a.mind.p, g.w
    for k, v in base["knobs"].items():
        setattr(p, k, v)
    if base["patience"] is not None:
        p.patience = base["patience"]
    for k, v in base["world"].items():
        setattr(w, k, v)
    w.territory_profile = copy.deepcopy(base["profile"])


def decide(g):
    """the mind's move from where it stands -> (uci, the explanation's first line)"""
    import chess
    import web_chess
    b = chess.Board(g.w.board.to_fen())
    n_e = len(g.explanations)
    for _ in range(web_chess.MAX_SLICES + 5):
        g.think()
        if g.over() or chess.Board(g.w.board.to_fen()).board_fen() != b.board_fen():
            break
    b1 = chess.Board(g.w.board.to_fen())
    uci = next((m.uci() for m in b.legal_moves if (lambda c: (c.push(m), c.board_fen() == b1.board_fen())[1])(b.copy())), None)
    head = g.explanations[-1].split("\n")[0] if len(g.explanations) > n_e else ""
    return uci, head


def worker(args):
    import play_core
    mc = play_core.setup()
    human_white = args.color == "black"
    out = {}
    if args.init:
        g = play_core.new(mc, args.seed, human_white=human_white, assumptions=False)
        out["moved"] = g.last if g.w.moved else None
        save_core_mind(g, args.save)
    elif args.again is not None:
        g = load_core_mind(mc, args.seed, human_white, args.load)
        if args.again:
            g.human(args.again)
        g.new_game()
        out["first"] = g.last if g.w.moved else None
        save_core_mind(g, args.save)
    else:   # --world: one setting's decision
        g = load_core_mind(mc, args.seed, human_white, args.load)
        base = base_knobs(g)
        s = next(x for x in SETTINGS["settings"] if x["name"] == args.setting)
        import settings_at
        missing = settings_at.apply(g, s, SETTINGS["bid_knobs"], SETTINGS["sliders"])
        if args.last:
            g.human(args.last)
        if g.over():
            out.update(over=g.end_text())
        else:
            t0 = time.time()
            uci, head = decide(g)
            out.update(uci=uci, head=head, secs=round(time.time() - t0, 1), missing=missing)
            restore_knobs(g, base)   # (the mind's own knobs again: a setting is for its world's decision only)
            save_core_mind(g, args.save)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f)
    sys.stdout.flush()
    os._exit(0)


def spawn(mode_args, env):
    return subprocess.Popen([sys.executable, "-X", "utf8", os.path.abspath(__file__)] + mode_args, cwd=HERE, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)


def player(args):
    import chess
    import chess.engine
    from multiprocessing.connection import Listener
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "cognitivechess_v2"))
    from mate_oracle import ENGINE
    names = [n.strip() for n in args.settings.split("|") if n.strip()] if args.settings else [s["name"] for s in SETTINGS["settings"]]
    tmp = args.tmp or os.path.join(HERE, "multi_sf_tmp", f"p{args.port}_{time.strftime('%H%M%S')}")
    os.makedirs(tmp, exist_ok=True)
    env = dict(os.environ, PYTHONHASHSEED="0")
    env.pop("PYTHONPATH", None)
    log = open(args.log, "a", encoding="utf-8") if args.log else None
    sf = chess.engine.SimpleEngine.popen_uci(ENGINE)
    sf.configure({"Threads": 2})
    noise = random.Random(args.seed)
    carry = os.path.join(tmp, "carry.pkl")
    seed = args.seed
    mine = chess.WHITE if args.color == "white" else chess.BLACK
    lst = Listener(("127.0.0.1", args.port), authkey=AUTH)
    conn = lst.accept()
    board = chess.Board()
    try:
        while True:
            msg = conn.recv()
            if msg[0] == "quit":
                conn.send(("ok",))
                break
            if msg[0] == "new":
                seed = int(msg[1]) if len(msg) > 1 else args.seed
                p = spawn(["--init", "--seed", str(seed), "--color", args.color, "--save", carry, "--out", os.path.join(tmp, "init.json")], env)
                p.wait()
                board = chess.Board()
                conn.send(("ok",))
                continue
            if msg[0] == "again":
                p = spawn(["--again", msg[1] or "", "--seed", str(seed), "--color", args.color, "--load", carry, "--save", carry,
                           "--out", os.path.join(tmp, "again.json")], env)
                p.wait()
                first = json.load(open(os.path.join(tmp, "again.json"), encoding="utf-8")).get("first")
                board = chess.Board()
                if first:
                    board.push_uci(first)
                conn.send(("ok", first))
                continue
            if msg[0] == "move":
                last = msg[1]
                if last:
                    board.push_uci(last)
                t0 = time.time()
                procs = {}
                for i, n in enumerate(names):
                    for ext in ("json", "pkl"):   # (no stale result from the last decision: see fsm_match.worlds_decide)
                        f_ = os.path.join(tmp, f"w{i}.{ext}")
                        if os.path.exists(f_):
                            os.remove(f_)
                    procs[n] = spawn(["--world", "--setting", n, "--seed", str(seed), "--color", args.color, "--load", carry,
                                      "--save", os.path.join(tmp, f"w{i}.pkl"), "--out", os.path.join(tmp, f"w{i}.json")]
                                     + (["--last", last] if last else []), env)
                for p in procs.values():
                    p.wait()
                worlds = []
                for i, n in enumerate(names):
                    try:
                        r = json.load(open(os.path.join(tmp, f"w{i}.json"), encoding="utf-8"))
                    except Exception as x:   # noqa: BLE001
                        r = dict(error=str(x))
                    if r.get("over"):
                        conn.send(("over", r["over"]))
                        worlds = None
                        break
                    if not r.get("uci"):
                        continue
                    c = board.copy()
                    c.push(chess.Move.from_uci(r["uci"]))
                    ev = sf.analyse(c, chess.engine.Limit(depth=args.sf_depth))["score"].pov(mine).score(mate_score=10000) / 100
                    worlds.append(dict(setting=n, i=i, uci=r["uci"], san=board.san(chess.Move.from_uci(r["uci"])), eval=ev,
                                       head=r.get("head", ""), secs=r.get("secs")))
                if worlds is None:
                    continue
                if not worlds:
                    conn.send(("over", "no world made a move"))
                    continue
                top = max(x["eval"] for x in worlds)
                near = {}
                for x in sorted(worlds, key=lambda x: -x["eval"]):   # (each distinct move within the margin of the best: its best world)
                    if top - x["eval"] <= args.margin + 1e-9:
                        near.setdefault(x["uci"], x)
                cand = list(near.values())
                gam = [noise.gammavariate(args.alpha, 1.0) for _ in cand]   # (a Dirichlet sample: gammas, normalised)
                tot = sum(gam) or 1.0
                weights = [x / tot for x in gam]
                best = noise.choices(cand, weights=weights)[0] if len(cand) > 1 else cand[0]
                os.replace(os.path.join(tmp, f"w{best['i']}.pkl"), carry)   # (the world that lived the chosen move carries on)
                if log:
                    log.write(json.dumps(dict(fen=board.fen(), uci=best["uci"], chosen=best["setting"], secs=round(time.time() - t0, 1),
                                              worlds=[dict(setting=x["setting"], san=x["san"], eval=x["eval"], secs=x["secs"], head=x["head"][:160])
                                                      for x in worlds],
                                              near=[dict(san=c_["san"], eval=c_["eval"], w=round(w_, 2)) for c_, w_ in zip(cand, weights)])) + "\n")
                    log.flush()
                board.push_uci(best["uci"])
                conn.send(("move", best["uci"]))
                continue
    finally:
        try:
            sf.quit()
        except Exception:
            pass
        try:
            conn.close()
            lst.close()
        except Exception:
            pass
        os._exit(0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int)
    ap.add_argument("--color", choices=("white", "black"), required=True)
    ap.add_argument("--log", default=None)
    ap.add_argument("--settings", default=None, help="'|'-separated names from settings16.json; default: all 16")
    ap.add_argument("--sf-depth", type=int, default=14)
    ap.add_argument("--margin", type=float, default=0.05)
    ap.add_argument("--alpha", type=float, default=0.3)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--tmp", default=None)
    # worker modes
    ap.add_argument("--init", action="store_true")
    ap.add_argument("--world", action="store_true")
    ap.add_argument("--again", default=None)
    ap.add_argument("--setting", default=None)
    ap.add_argument("--load", default=None)
    ap.add_argument("--save", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--last", default=None)
    args = ap.parse_args()
    if args.init or args.world or args.again is not None:
        worker(args)
    else:
        player(args)


if __name__ == "__main__":
    main()
