"""The plain build on the core against Rebel 14.2 (UCI), one game (cognitivechess_v4, 2026-12-04).

The mind: play_core.new with assumptions off (the measured build on the Rust core), fresh, playing --color. Rebel: engine_side.py's
settings (Hash 16, book off, its hash cleared before every search by a new game context, one best move at --depth, no randomness: its
best move every time; my choice of depth, stated in the output). The board is kept here for the rules as match.py's play_one does
(mate, stalemate, the draws by repetition, fifty moves and material, 300 half-moves). Out: <out>/game.pgn, moves.jsonl (each move, its
side, seconds, the mind's explanation), why.txt, judge.json (Stockfish depth 14 on every move after the game, ta_vs_plain.judge: read only
here, never by the mind).
  python -X utf8 -u vs_rebel.py --color black --depth 4 --out vs_rebel/black_d4"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import play_core  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--color", choices=("white", "black"), default="black", help="the mind's colour")
    ap.add_argument("--depth", type=int, default=4, help="Rebel's fixed search depth")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    out = args.out or os.path.join(HERE, "vs_rebel", time.strftime("%Y%m%d_%H%M%S"))
    os.makedirs(out, exist_ok=True)
    mc = play_core.setup()
    import chess
    import chess.engine
    import chess.pgn
    import web_chess
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "cognitivechess_v2"))
    from engine_side import REBEL
    from ta_vs_plain import judge
    g = play_core.new(mc, args.seed, human_white=(args.color == "black"), assumptions=False)
    eng = chess.engine.SimpleEngine.popen_uci(REBEL)
    eng.configure({"Hash": 16, "OwnBook": False})
    eng.timeout = 120
    board = chess.Board()
    mine = chess.WHITE if args.color == "white" else chess.BLACK
    moves, why = [], []
    last = None
    t0 = time.time()
    print(f"the plain build ({args.color}, seed {args.seed}) vs Rebel 14.2 at depth {args.depth} (book off, best move every time)", flush=True)
    try:
        if g.w.moved:   # (the mind as White moved in the slice its world was set up: new_mind's first slice)
            first = g.last
            board.push(chess.Move.from_uci(first))
            moves.append(dict(ply=1, side="mind", uci=first, san=chess.Board().san(chess.Move.from_uci(first)), secs=0.0))
            last = first
        while True:
            if board.is_game_over(claim_draw=False):
                result, reason = board.result(claim_draw=False), "the rules"
                break
            if board.is_repetition(3) or board.halfmove_clock >= 100:
                result, reason = "1/2-1/2", "repetition or the fifty-move rule"
                break
            if board.ply() >= 300:
                result, reason = "1/2-1/2", "the 300 half-move cap"
                break
            t1 = time.time()
            if board.turn == mine:
                if last:
                    g.human(last)
                if g.over():
                    result, reason = "*", f"the mind's world says over: {g.end_text()}"
                    break
                b = chess.Board(g.w.board.to_fen())
                n_e = len(g.explanations)
                for _ in range(web_chess.MAX_SLICES + 5):
                    g.think()
                    if g.over() or chess.Board(g.w.board.to_fen()).board_fen() != b.board_fen():
                        break
                b1 = chess.Board(g.w.board.to_fen())
                uci = next((m.uci() for m in b.legal_moves if (lambda c: (c.push(m), c.board_fen() == b1.board_fen())[1])(b.copy())), None)
                if uci is None:
                    result, reason = "*", "the mind made no move"
                    break
                side, text = "mind", (g.explanations[-1] if len(g.explanations) > n_e else "")
                why.append(text)
            else:
                res = eng.play(board, chess.engine.Limit(depth=args.depth), game=object())
                uci, side, text = res.move.uci(), "rebel", ""
            mv = chess.Move.from_uci(uci)
            if mv not in board.legal_moves:
                result, reason = "*", f"{side} played an illegal move {uci}"
                break
            san = board.san(mv)
            moves.append(dict(ply=board.ply() + 1, side=side, uci=uci, san=san, secs=round(time.time() - t1, 1)))
            with open(os.path.join(out, "moves.jsonl"), "a", encoding="utf-8") as f:
                f.write(json.dumps(dict(moves[-1], why=text)) + "\n")
            board.push(mv)
            last = uci
            n = board.ply()
            print(f"{(n + 1) // 2}{'.' if n % 2 else '...'} {san}  ({side}, {moves[-1]['secs']} s; {time.time() - t0:.0f} s)", flush=True)
        if board.is_game_over(claim_draw=False) and last and board.turn == mine:   # (the mind sees the move that ended it)
            g.human(last)
    finally:
        eng.quit()
    game = chess.pgn.Game.from_board(board)
    names = {"mind": "plain build (v4 core)", "rebel": f"Rebel 14.2 depth {args.depth}"}
    game.headers.update(White=names["mind" if mine == chess.WHITE else "rebel"], Black=names["rebel" if mine == chess.WHITE else "mind"],
                        Result=result, Event=f"vs_rebel: {reason}")
    with open(os.path.join(out, "game.pgn"), "w", encoding="utf-8") as f:
        print(game, file=f)
    with open(os.path.join(out, "why.txt"), "w", encoding="utf-8") as f:
        f.write("\n\n".join(why))
    print(f"\nresult {result} ({reason}), {board.ply()} half-moves, {time.time() - t0:.0f} s", flush=True)
    print("judging with Stockfish (depth 14)...", flush=True)
    for m in moves:   # (judge reads sides as white / black)
        m["side"] = "white" if m["ply"] % 2 == 1 else "black"
    summary = judge(moves, os.path.join(out, "judge.json"))
    for side in ("white", "black"):
        who = "mind" if (side == "white") == (mine == chess.WHITE) else "rebel"
        print(f"  {side} ({who}): {summary[side]}", flush=True)
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
