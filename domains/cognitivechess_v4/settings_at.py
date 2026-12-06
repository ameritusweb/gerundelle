"""The 16 settings at each of the site mind's decisions. The site mind replayed exactly through its match game (match.py, the site mind on both
sides; the other side's moves given, its own made by it and checked against the game's), and at each of its decisions, the mind
copied once per setting (copy.deepcopy of the page's Game: the pure mind, no v4 core — the core is bound to the original's objects) and
the copy's one decision made under that setting; the copies dropped, the original goes on. Settings: MultiMind's 16
(settings16.json, exported from multimind.DEFAULT / opening_variety.settings), applied as opening_variety.apply does; a knob or world
switch the site's code hasn't is listed as not applied. A copy under "as is" checks the copy: its move must be the game's.
Stockfish isn't read here (eval later, ground truth only). Out: one json line per decision to --out.
  python -X utf8 settings_at.py --pgn match_s200/game_3.pgn --color black --seed 203 --out s16_g3b.jsonl [--from-ply P] [--to-ply Q]"""
import argparse
import copy
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def apply(g, s, knobs, sliders):
    """opening_variety.apply on the page's mind -> the parts of the setting the site's code hasn't"""
    a, w = g.a, g.w
    p = a.mind.p
    missing = []
    for k in knobs:
        if k in s:
            if hasattr(p, k):
                setattr(p, k, getattr(p, k) * s[k])
            else:
                missing.append(k)
    if "patience" in s:
        if hasattr(p, "patience"):
            p.patience = s["patience"]
        else:
            missing.append("patience")
    for k, v in s.items():
        if k.startswith("world_"):
            if hasattr(w, k[len("world_"):]):
                setattr(w, k[len("world_"):], v)
            else:
                missing.append(k)
    if any(k.startswith("slider_") for k in s):
        prof = copy.deepcopy(w.territory_profile or {})
        prof["name"] = f"{prof.get('name', 'profile')} ({s['name']})"   # (readings are memoized per profile name)
        for k in list(sliders) + ["tension", "tempo", "square_plans"]:
            v = s.get("slider_" + k)
            if v is None:
                continue
            if k in ("core", "ring"):
                prof.setdefault("center", {})[k] = v
            else:
                prof.setdefault("weights", {})[k] = v
        w.territory_profile = prof
    return missing


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pgn", required=True)
    ap.add_argument("--color", choices=("white", "black"), required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--from-ply", type=int, default=0)
    ap.add_argument("--to-ply", type=int, default=10 ** 6)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    os.environ["R0_FAST"] = "1"
    import r0
    r0.setup("site")
    import chess
    import chess.pgn
    import web_chess
    import site_world
    site_world.install(check=False)
    S = json.load(open(os.path.join(HERE, "settings16.json"), encoding="utf-8"))
    moves = [m.uci() for m in chess.pgn.read_game(open(args.pgn, encoding="utf-8")).mainline_moves()]
    g = r0.build("site", args.seed, {}, human_white=(args.color == "black"))
    me = chess.WHITE if args.color == "white" else chess.BLACK
    out = open(args.out, "a", encoding="utf-8")

    def decide(g_):
        b0 = chess.Board(g_.w.board.to_fen())
        for _ in range(web_chess.MAX_SLICES + 5):
            g_.think()
            if g_.over() or chess.Board(g_.w.board.to_fen()).board_fen() != b0.board_fen():
                break
        b1 = chess.Board(g_.w.board.to_fen())
        return next((m.uci() for m in b0.legal_moves if (lambda c: (c.push(m), c.board_fen() == b1.board_fen())[1])(b0.copy())), None)

    b = chess.Board()
    for ply in range(min(len(moves), args.to_ply + 1)):
        if b.turn != me:
            if g.over():
                break
            g.human(moves[ply])
        else:
            if ply >= args.from_ply:
                rows = {}
                for s in S["settings"]:
                    h = copy.deepcopy(g)
                    missing = apply(h, s, S["bid_knobs"], S["sliders"])
                    rows[s["name"]] = dict(move=decide(h), missing=missing)
                    del h
                assert rows["as is"]["move"] == moves[ply], f"the copy parted from the game at ply {ply}: {rows['as is']['move']}"
                out.write(json.dumps(dict(pgn=args.pgn, color=args.color, ply=ply, fen=b.fen(), game_move=moves[ply], settings=rows)) + "\n")
                out.flush()
                print(f"ply {ply}: " + " ".join(f"{k}={v['move']}" for k, v in rows.items()), flush=True)
            made = decide(g)
            assert made == moves[ply], f"the original parted from the game at ply {ply}: {made}, the game's {moves[ply]}"
        b.push(chess.Move.from_uci(moves[ply]))
    print("done", flush=True)
    os._exit(0)


if __name__ == "__main__":
    main()
