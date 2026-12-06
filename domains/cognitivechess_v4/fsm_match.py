"""The MultiMind's finite state machine against the A team (the user, 2026-12-04: "Create a finite state machine. Versus
Stockfish/Leela/Rebel (the A team); where, if MultiMind-world-1 is played, then we find which world matches a move from the A team; for
example, it might be world 16; then we figure out the best reply out of the 16, which might be world 8; so the FSM would be 1, 16, 8 as
the path"; "the reason why you have a team is because just one engine might not match one of our 16; and if not, we may have to expand
the 16; and if the one state to one world mapping isn't enough, we could expand it to the past 2 worlds, or past 3 worlds, etc, as it
gets into the middlegame").

Two minds of the plain build on the core (multi_sf_server's workers: a mind saved once a move, each of the 16 settings loading it in a
process of its own): OURS, playing --color, and the OPPONENT MODEL, the same build on the other colour, living the game as the engine's
moves are forced on it (match_server's "force"). Each full move:
  1. our 16 worlds decide; Stockfish (depth --sf-depth, pov ours; never shown to a mind) evaluates each distinct move; the moves within
     --margin of the best are picked among by Dirichlet(--alpha) from a seeded RNG (multimind.py's choice); the chosen world's saved mind
     carries on -> our state i;
  2. the A team (--team, comma-separated) each propose a reply; the opponent model's 16 worlds decide from the same position; the move
     played is the first member's proposal (in the team's order) that a world of ours makes — the team is the opponent, and it plays in
     our vocabulary wherever it can (the user: a team because one engine's move might match none of the 16);
  3. the worlds that made the played move are the engine's state j (a set, labelled "12" or "3,7"), the member whose move it was is
     recorded; no member's move any world's: the first member's move is played, state "none", and the position is written to
     gaps.jsonl (the evidence for expanding the 16). The lowest matching world's saved mind carries the opponent model on, else the base
     mind with the played move forced on it;
  4. the path grows: our i, their j, our k ...
The FSM: transitions at history orders 1..3 — order 1: their state -> our chosen world; order 2: (our previous world, their state);
order 3: (our world two back, their previous state, our previous world, their state) — counted across games (--fsm <json>: read at the
start, written at the end). At each of our decisions every order's proposal (its most-chosen world so far) is logged beside Stockfish's
choice, and the FSM's own proposal is the deepest order's that has data; their agreement with the choice is the measure of what order the
game needs. Out: <out>/game.pgn, fsm.jsonl (one line a full move), path.txt, transitions.json, gaps.jsonl, judge.json (Stockfish depth 14
on every move, after the game).
  python -X utf8 -u fsm_match.py --team rebel:4,sf:6,lc0:1:t3d2 --color white --out fsm/rebel4_w1 --fsm fsm/transitions.json
Engines: rebel:D (Rebel 14.2, depth D, book off), sf:D[:N] (Stockfish, depth D, its top N moves in rank order, 1 thread),
lc0:NODES[:NET[:N]] (Leela, engine_side's nets; N: its N highest-policy moves at one node, in order)."""
import argparse
import collections
import json
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import multi_sf_server as ms  # noqa: E402

SETTINGS = ms.SETTINGS
NAMES = [s["name"] for s in SETTINGS["settings"]]
ORDERS = (1, 2, 3)


def force_worker(args):
    """--force: the opponent model's base mind sees our last move and makes the engine's move as its own push (match_server's "force")"""
    import play_core
    mc = play_core.setup()
    import chess
    import web_chess
    g = ms.load_core_mind(mc, args.seed, args.color == "black", args.load)
    if args.last:
        g.human(args.last)
    w = g.w
    b = chess.Board(w.board.to_fen())
    inv = next((i for i in w.invitations() if str(i[0]).endswith(" " + args.force)), None)
    made = False
    if inv is not None:
        if g.a.__dict__.get("committed"):
            g.a.commit_dissolved()
        for _ in range(web_chess.MAX_SLICES + 5):
            w.actor = web_chess.NAME[g.me]
            choice, _ = g.a.tick(force=inv)
            web_chess.read_mate_passed(g.a, choice)
            web_chess.give(g.a, w)
            if chess.Board(w.board.to_fen()).board_fen() != b.board_fen():
                made = True
                break
    ms.save_core_mind(g, args.save)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(dict(made=made), f)
    sys.stdout.flush()
    os._exit(0)


def engine_open(spec):
    import chess.engine
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "cognitivechess_v2"))
    import engine_side
    from mate_oracle import ENGINE
    parts = spec.split(":")
    if parts[0] == "rebel":
        e = chess.engine.SimpleEngine.popen_uci(engine_side.REBEL)
        e.configure({"Hash": 16, "OwnBook": False})
        return e, dict(depth=int(parts[1])), f"Rebel 14.2 depth {parts[1]}", "rebel"
    if parts[0] == "sf":
        e = chess.engine.SimpleEngine.popen_uci(ENGINE)
        e.configure({"Threads": 1, "Hash": 16})
        n = int(parts[2]) if len(parts) > 2 else 1   # (sf:D:N: its N best moves at depth D, in rank order — the user: "the stockfish top-N")
        return e, dict(depth=int(parts[1]), multipv=n), f"Stockfish depth {parts[1]} top-{n}", "sf"
    if parts[0] == "lc0":
        net = parts[2] if len(parts) > 2 else "t3d2"
        n = int(parts[3]) if len(parts) > 3 else 1   # (lc0:NODES:NET:N: its N highest-policy moves, in order — the user: Leela top-N)
        e = chess.engine.SimpleEngine.popen_uci(f"{engine_side.LC0_DIR}/lc0.exe", cwd=engine_side.LC0_DIR, stderr=-3, timeout=120)
        e.configure({"WeightsFile": engine_side.LC0_NETS[net], "Threads": 1, **({"VerboseMoveStats": True} if n > 1 else {})})
        return e, dict(nodes=int(parts[1]), policy_top=n), f"Leela {net} {parts[1]} nodes" + (f" top-{n}" if n > 1 else ""), "lc0"
    raise SystemExit(f"unknown engine spec {spec}")


def worlds_decide(carry, color, seed, last, tmp, tag, env):
    """all 16 settings decide from the carried mind (each in its own process) -> [(i, name, uci, head, secs, over)]"""
    procs = {}
    for i, n in enumerate(NAMES):
        for ext in ("json", "pkl"):   # (a stale result from the last decision must never pass for this one: 2026-12-04, a worker that
            f_ = os.path.join(tmp, f"{tag}{i}.{ext}")   #  died left its old json, and its old move was read as a world's move here)
            if os.path.exists(f_):
                os.remove(f_)
        procs[i] = ms.spawn(["--world", "--setting", n, "--seed", str(seed), "--color", color, "--load", carry,
                             "--save", os.path.join(tmp, f"{tag}{i}.pkl"), "--out", os.path.join(tmp, f"{tag}{i}.json")]
                            + (["--last", last] if last else []), env)
    for p in procs.values():
        p.wait()
    out, missing = [], []
    for i, n in enumerate(NAMES):
        try:
            r = json.load(open(os.path.join(tmp, f"{tag}{i}.json"), encoding="utf-8"))
        except Exception as x:   # noqa: BLE001
            r = dict(error=str(x))
            missing.append(i + 1)
        if r.get("uci") and not os.path.exists(os.path.join(tmp, f"{tag}{i}.pkl")):
            r["uci"] = None   # (a move without its mind saved can't carry on)
            missing.append(i + 1)
        out.append((i, n, r.get("uci"), r.get("head", ""), r.get("secs"), r.get("over")))
    if missing:
        print(f"   !! worlds without a result this decision ({tag}): {missing}", flush=True)
    return out


class FSM:
    """transitions at orders 1..3 over the path, carried across games"""

    def __init__(self, path=None):
        self.trans = {o: collections.defaultdict(collections.Counter) for o in ORDERS}
        self.worlds = {str(i + 1): n for i, n in enumerate(NAMES)}
        if path and os.path.exists(path):
            old = json.load(open(path, encoding="utf-8"))
            for o in ORDERS:
                for k, v in old.get("transitions", {}).get(str(o), {}).items():
                    self.trans[o][k].update(v)

    @staticmethod
    def keys(hist, their_state):
        """hist: our worlds and their states so far, alternating [..., our_prev2, their_prev, our_prev]; -> {order: key}"""
        ours = [h for h in hist if h[0] == "our"]
        theirs = [h for h in hist if h[0] == "their"]
        k = {1: their_state}
        if ours:
            k[2] = f"{ours[-1][1]}|{their_state}"
        if len(ours) >= 2 and theirs:
            k[3] = f"{ours[-2][1]}|{theirs[-1][1]}|{ours[-1][1]}|{their_state}"
        return k

    def propose(self, keys):
        out = {}
        for o in ORDERS:
            k = keys.get(o)
            c = self.trans[o].get(k) if k else None
            out[o] = dict(key=k, proposal=(int(c.most_common(1)[0][0]) if c else None), seen=(sum(c.values()) if c else 0))
        deepest = next((out[o]["proposal"] for o in reversed(ORDERS) if out[o]["proposal"]), None)
        return out, deepest

    def count(self, keys, world):
        for o, k in keys.items():
            self.trans[o][k][str(world)] += 1

    def dump(self):
        return dict(transitions={str(o): {k: dict(v) for k, v in self.trans[o].items()} for o in ORDERS}, worlds=self.worlds)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--team", default="rebel:4,sf:6,lc0:1:t3d2", help="the A team, comma-separated; the first plays")
    ap.add_argument("--color", choices=("white", "black"), default="white", help="our MultiMind's colour")
    ap.add_argument("--seed", type=int, default=100)
    ap.add_argument("--sf-depth", type=int, default=14)
    ap.add_argument("--margin", type=float, default=0.05)
    ap.add_argument("--alpha", type=float, default=0.3)
    ap.add_argument("--max-moves", type=int, default=1000)
    ap.add_argument("--out", required=False)
    ap.add_argument("--fsm", default=None, help="the transitions file carried across games (read, then written)")
    # the force worker's own arguments
    ap.add_argument("--force", default=None)
    ap.add_argument("--load", default=None)
    ap.add_argument("--save", default=None)
    ap.add_argument("--last", default=None)
    args = ap.parse_args()
    if args.force is not None:
        force_worker(args)
        return
    import chess
    import chess.engine
    import chess.pgn
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "cognitivechess_v2"))
    from mate_oracle import ENGINE
    from ta_vs_plain import judge
    out = args.out or os.path.join(HERE, "fsm", time.strftime("%Y%m%d_%H%M%S"))
    os.makedirs(out, exist_ok=True)
    tmp = os.path.join(out, "tmp")
    os.makedirs(tmp, exist_ok=True)
    env = dict(os.environ, PYTHONHASHSEED="0")
    env.pop("PYTHONPATH", None)
    ours, theirs = args.color, ("black" if args.color == "white" else "white")
    mine = chess.WHITE if ours == "white" else chess.BLACK
    carry_us, carry_them = os.path.join(tmp, "carry_us.pkl"), os.path.join(tmp, "carry_them.pkl")
    for color, carry in ((ours, carry_us), (theirs, carry_them)):
        ms.spawn(["--init", "--seed", str(args.seed), "--color", color, "--save", carry, "--out", os.path.join(tmp, f"init_{color}.json")], env).wait()
    team = []
    for spec in [s.strip() for s in args.team.split(",") if s.strip()]:
        try:
            team.append(engine_open(spec))
        except Exception as x:   # noqa: BLE001
            print(f"(team member {spec} not opened: {type(x).__name__}: {x})", flush=True)
    if not team:
        raise SystemExit("no engine of the team could be opened")
    sf = chess.engine.SimpleEngine.popen_uci(ENGINE)
    sf.configure({"Threads": 2})
    noise = random.Random(args.seed)
    fsm = FSM(args.fsm)
    board = chess.Board()
    path, hist, rows, moves, gaps = [], [], [], [], []
    last_engine = last_ours = None
    their_state = "start"
    t_game = time.time()
    print(f"FSM: our MultiMind ({ours}; 16 worlds, Stockfish depth {args.sf_depth} choosing) vs {team[0][2]}; team: "
          + ", ".join(t[2] for t in team) + "; the opponent model reads the team's moves", flush=True)

    def team_moves():
        """every member's proposals in the team's order: a top-N member's N moves by rank (tagged sf1, sf2, ...), the others' one"""
        out_ = []
        for e, lim, name, tag in team:
            try:
                n = lim.get("multipv", 1)
                lim_ = {k: v for k, v in lim.items() if k not in ("multipv", "policy_top")}
                if lim.get("policy_top", 1) > 1:   # (Leela's policy at one node, its top moves by P: engine_side.policy_pick's reading)
                    import re
                    pol = {}
                    with e.analysis(board, chess.engine.Limit(nodes=1), game=object()) as an:
                        for info in an:
                            st = info.get("string")
                            if st:
                                m = re.match(r"(\S+)\s+\(\s*\d+\s*\).*?\(P:\s*([\d.]+)%\)", st)
                                if m:
                                    pol[m.group(1)] = float(m.group(2))
                    legal = {mv.uci() for mv in board.legal_moves}
                    ranked = [u for u in sorted(pol, key=lambda u: -pol[u]) if u in legal][:lim["policy_top"]]
                    for r, u in enumerate(ranked):
                        out_.append((f"{tag}{r + 1}", u))
                    if not ranked:
                        out_.append((tag, e.play(board, chess.engine.Limit(**lim_), game=object()).move.uci()))
                elif n > 1:
                    infos = e.analyse(board, chess.engine.Limit(**lim_), multipv=n, game=object())
                    for r, info in enumerate(infos):
                        if info.get("pv"):
                            out_.append((f"{tag}{r + 1}", info["pv"][0].uci()))
                else:
                    out_.append((tag, e.play(board, chess.engine.Limit(**lim_), game=object()).move.uci()))
            except Exception as x:   # noqa: BLE001
                out_.append((tag, None))
                print(f"   ({name} failed: {type(x).__name__})", flush=True)
        return out_

    def read_their_move(tmoves):
        """the team's move: the first member's proposal that a world of ours makes (the user: the team is there so that some engine's move
        matches one of the 16); none matching, the first member's move, a gap. -> (played uci, state, source member, the worlds' moves)"""
        w2 = worlds_decide(carry_them, theirs, args.seed, last_ours, tmp, "t", env)
        played, source, matched = tmoves[0][1], None, []
        for tag, u in tmoves:
            if u is None:
                continue
            m_ = [i for i, n, uu, h, s, o in w2 if uu == u]
            if m_:
                played, source, matched = u, tag, m_
                break
        state = (",".join(str(i + 1) for i in matched) or "none")
        if matched:   # (the played move is a world's: that world lived it and carries the opponent model on)
            os.replace(os.path.join(tmp, f"t{matched[0]}.pkl"), carry_them)
        else:   # (no member's move is any world's: the first member's move is played, forced on the model; a gap)
            fj = os.path.join(tmp, "force.json")
            if os.path.exists(fj):
                os.remove(fj)
            import subprocess
            subprocess.Popen([sys.executable, "-X", "utf8", os.path.abspath(__file__), "--force", played, "--seed", str(args.seed), "--color", theirs,
                              "--load", carry_them, "--save", carry_them, "--out", fj] + (["--last", last_ours] if last_ours else []),
                             cwd=HERE, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT).wait()   # (this script's own worker)
            made = json.load(open(fj, encoding="utf-8")).get("made") if os.path.exists(fj) else None
            if not made:   # (the model would fall out of step: said so, loudly)
                print(f"   !! the opponent model could not make {played} (force: {made}); its readings from here are suspect", flush=True)
            if not matched:
                gaps.append(dict(ply=board.ply() + 1, fen=board.fen(), team={t: u for t, u in tmoves},
                                 worlds={n: u for i, n, u, h, s, o in w2}))
                with open(os.path.join(out, "gaps.jsonl"), "a", encoding="utf-8") as f:
                    f.write(json.dumps(gaps[-1]) + "\n")
        return played, state, source, [dict(world=i + 1, setting=n, uci=u) for i, n, u, h, s, o in w2]

    def over():
        return board.is_game_over(claim_draw=False) or board.is_repetition(3) or board.halfmove_clock >= 100 or board.ply() >= 300

    try:
        if board.turn != mine:   # (the engine opens)
            tm = team_moves()
            played, their_state, source, _ = read_their_move(tm)
            mv = chess.Move.from_uci(played)
            moves.append(dict(ply=1, side="engine", uci=mv.uci(), san=board.san(mv)))
            print(f"1. {board.san(mv)}  (the team, {source or 'gap: ' + team[0][3]}; worlds matching: {their_state})", flush=True)
            board.push(mv)
            last_engine = mv.uci()
            hist.append(("their", their_state))
            path.append(f"their {their_state}")
        n_moves = 0
        while n_moves < args.max_moves and not over():
            t0 = time.time()
            w = worlds_decide(carry_us, ours, args.seed, last_engine, tmp, "u", env)
            if any(o for *_, o in w):
                break
            evald = []
            for i, n, u, h, s, o in w:
                if not u:
                    continue
                c = board.copy()
                c.push(chess.Move.from_uci(u))
                ev = sf.analyse(c, chess.engine.Limit(depth=args.sf_depth))["score"].pov(mine).score(mate_score=10000) / 100
                evald.append(dict(i=i, setting=n, uci=u, san=board.san(chess.Move.from_uci(u)), eval=ev, head=h, secs=s))
            if not evald:
                break
            top = max(x["eval"] for x in evald)
            near = {}
            for x in sorted(evald, key=lambda x: -x["eval"]):
                if top - x["eval"] <= args.margin + 1e-9:
                    near.setdefault(x["uci"], x)
            cand = list(near.values())
            gam = [noise.gammavariate(args.alpha, 1.0) for _ in cand]
            tot = sum(gam) or 1.0
            weights = [x / tot for x in gam]
            best = noise.choices(cand, weights=weights)[0] if len(cand) > 1 else cand[0]
            os.replace(os.path.join(tmp, f"u{best['i']}.pkl"), carry_us)
            keys = fsm.keys(hist, their_state)
            props, deepest = fsm.propose(keys)
            ours_world = best["i"] + 1
            fsm.count(keys, ours_world)
            moves.append(dict(ply=board.ply() + 1, side="ours", uci=best["uci"], san=best["san"]))
            san_ours = best["san"]
            board.push(chess.Move.from_uci(best["uci"]))
            last_ours = best["uci"]
            hist.append(("our", ours_world))
            path.append(f"our {ours_world}")
            agree = (deepest == ours_world) if deepest else None
            row = dict(ply=board.ply(), ours=dict(world=ours_world, setting=best["setting"], san=san_ours, eval=best["eval"], secs=round(time.time() - t0, 1)),
                       worlds=[dict(world=x["i"] + 1, setting=x["setting"], san=x["san"], eval=x["eval"]) for x in evald],
                       near=[dict(san=c_["san"], eval=c_["eval"], w=round(w_, 2)) for c_, w_ in zip(cand, weights)],
                       fsm=dict(orders={str(o): props[o] for o in ORDERS}, proposal=deepest, agrees=agree))
            line = (f"{(board.ply() + 1) // 2}. {san_ours}  (our world {ours_world} {best['setting']!r}, {best['eval']:+.2f}; FSM proposed "
                    f"{deepest}{' agrees' if agree else ''}; {row['ours']['secs']} s)")
            if not over():
                t1 = time.time()
                tm = team_moves()
                played, their_state, source, their_worlds = read_their_move(tm)
                mv = chess.Move.from_uci(played)
                moves.append(dict(ply=board.ply() + 1, side="engine", uci=mv.uci(), san=board.san(mv)))
                row["engine"] = dict(san=board.san(mv), team={t: (board.san(chess.Move.from_uci(u)) if u else None) for t, u in tm},
                                     matched=their_state, source=source, secs=round(time.time() - t1, 1),
                                     their_worlds=[dict(x, san=(board.san(chess.Move.from_uci(x["uci"])) if x["uci"] else None)) for x in their_worlds])
                line += f"  ...{board.san(mv)}  (the team, {source or 'gap: ' + team[0][3]}; worlds matching: {their_state})"
                board.push(mv)
                last_engine = mv.uci()
                hist.append(("their", their_state))
                path.append(f"their {their_state}")
            rows.append(row)
            with open(os.path.join(out, "fsm.jsonl"), "a", encoding="utf-8") as f:
                f.write(json.dumps(row) + "\n")
            print(line, flush=True)
            n_moves += 1
        result = board.result(claim_draw=False) if board.is_game_over(claim_draw=False) else "1/2-1/2" if over() else "*"
    finally:
        for e in [t[0] for t in team] + [sf]:
            try:
                e.quit()
            except Exception:
                pass
    game = chess.pgn.Game.from_board(board)
    us_name = "MultiMind FSM (16 worlds, Stockfish choosing)"
    team_name = "A team (" + ", ".join(t[2] for t in team) + ")"
    game.headers.update(White=us_name if mine == chess.WHITE else team_name, Black=team_name if mine == chess.WHITE else us_name, Result=result)
    with open(os.path.join(out, "game.pgn"), "w", encoding="utf-8") as f:
        print(game, file=f)
    with open(os.path.join(out, "path.txt"), "w", encoding="utf-8") as f:
        f.write(" -> ".join(path) + "\n")
    with open(os.path.join(out, "transitions.json"), "w", encoding="utf-8") as f:
        json.dump(fsm.dump(), f, indent=1)
    if args.fsm:
        os.makedirs(os.path.dirname(os.path.abspath(args.fsm)) or ".", exist_ok=True)
        with open(args.fsm, "w", encoding="utf-8") as f:
            json.dump(fsm.dump(), f, indent=1)
    print(f"\nresult {result}, {board.ply()} half-moves, {time.time() - t_game:.0f} s")
    print("path:", " -> ".join(path))
    for o in ORDERS:
        made = [r for r in rows if r["fsm"]["orders"][str(o)]["proposal"]]
        agreed = sum(1 for r in made if r["fsm"]["orders"][str(o)]["proposal"] == r["ours"]["world"])
        print(f"FSM order {o}: {len(made)} proposals, {agreed} agreeing with Stockfish's choice")
    eng_rows = [r for r in rows if r.get("engine")]
    by_member = collections.Counter(r['engine']['source'] or 'gap' for r in eng_rows)
    print(f"the team's moves read as a world: {sum(1 for r in eng_rows if r['engine']['matched'] != 'none')} of {len(eng_rows)}; "
          f"whose move was played: {dict(by_member)}; gaps: {len(gaps)}")
    print("judging with Stockfish (depth 14)...", flush=True)
    for m in moves:
        m["side"] = "white" if m["ply"] % 2 == 1 else "black"
    s = judge(moves, os.path.join(out, "judge.json"))
    for side in ("white", "black"):
        who = "ours" if (side == "white") == (mine == chess.WHITE) else "engine"
        print(f"  {side} ({who}): {s[side]}", flush=True)
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
