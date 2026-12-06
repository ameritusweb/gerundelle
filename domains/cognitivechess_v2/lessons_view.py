"""Lessons learned, as the play app shows them (the user, 2026-11-23: "Why doesn't the tkinter app display lessons learned via moves that
it used to prefer but doesn't anymore"): the mind as it is now is put back at each of its earlier decisions in this game (rewind's split:
the position-bound state of the mind saved before that move, everything learned kept from now) and runs that tournament once (its
anti-wants updated first, as a prior slice leaves them). A move it played that it no longer ranks first is a lesson: shown with its rank
now among the moves on offer there and what it would play instead. Works on copies (the saved minds); the playing mind is untouched."""
import copy
import os
import re

import chess

import rewind
import rung4p
from sov_agent import inv_id


def _restore(now_pkl, past_pkl):
    a, w, _, _ = rung4p.load_run(now_pkl)
    a0, w0, _, _ = rung4p.load_run(past_pkl)
    memo = {id(a0): a, id(a0.mind): a.mind, id(a0.mind.territory): a.mind.territory}
    w.__dict__.clear()
    w.__dict__.update(copy.deepcopy(w0.__dict__, memo))
    terr = a.mind.territory
    for k in [k for k in terr.__dict__ if k != "mind"]:
        del terr.__dict__[k]
    terr.__dict__.update(copy.deepcopy({k: v for k, v in a0.mind.territory.__dict__.items() if k != "mind"}, memo))
    for k in rewind.AGENT_KEYS:
        if k in a0.__dict__:
            a.__dict__[k] = copy.deepcopy(a0.__dict__[k], memo)
        else:
            a.__dict__.pop(k, None)
    for k in rewind.MIND_KEYS:
        if k in a0.mind.__dict__:
            a.mind.__dict__[k] = copy.deepcopy(a0.mind.__dict__[k], memo)
        else:
            a.mind.__dict__.pop(k, None)
    a.world = w
    return a, w


def ranks_now(a, w):
    """One tournament at the position: each legal move's best bid (as a move or a commitment through it), best first."""
    w.shown.update(w.read())
    a.anti_update({inv_id(i): i for i in w.invitations()})
    a.tick()
    per = {}
    for k, v in a.last_rec["levels"][0]["bids"].items():
        m = re.search(r"\d{3} ([a-h][1-8][a-h][1-8][qrbn]?)_push:", k)
        if m:
            per[m.group(1)] = max(per.get(m.group(1), -1e9), v)
    legal = {m.uci() for m in chess.Board(w.board.to_fen()).legal_moves}
    per = {m: v for m, v in per.items() if m in legal}
    return sorted(per, key=lambda m: -per[m])


def lessons(trace_dir, game, played, now_pkl, report=print, stop=lambda: False, skip=()):
    """For each saved decision of the mind in game `game` (trace_dir/g<game>_m<NNN>.pkl), the move it played there (from `played`, the
    game's moves in SAN) and where the mind now (now_pkl) ranks it. -> [(move number text, san played, rank now, moves on offer, top 3 now)]
    for the moves it no longer ranks first; each reported as it is found."""
    out = []
    files = sorted(f for f in os.listdir(trace_dir) if re.fullmatch(rf"g{game}_m\d{{3}}\.pkl", f))
    for f in files:
        if stop():
            break
        half = int(f[-7:-4]) - 1   # (saved before its move: w.moved + 1)
        if half >= len(played) or half in skip:   # (a decision already learned from is a lesson kept: not checked again)
            continue
        a, w = _restore(now_pkl, os.path.join(trace_dir, f))
        b = chess.Board(w.board.to_fen())
        try:
            mv = b.parse_san(played[half])
        except ValueError:
            continue
        top = ranks_now(a, w)
        if mv.uci() not in top:
            continue
        r = top.index(mv.uci()) + 1
        num = f"{b.fullmove_number}{'.' if b.turn == chess.WHITE else '...'}"
        if r > 1:
            sans = [b.san(chess.Move.from_uci(u)) for u in top[:3]]
            out.append((num, played[half], r, len(top), sans))
            report(f"  {num} {played[half]}: it played this then; now {r} of {len(top)} — it would now play {', '.join(sans)}", half)
    return out


def main():
    """Run as its own process by the play app after each of the mind's moves (so play doesn't wait and the mind's engine isn't shared):
    python lessons_view.py <trace_dir> <game> <now.pkl> <played.json> <out.jsonl> — one JSON line per lesson as found, then
    {"done": n_changed, "of": n_decisions}."""
    import json
    import sys
    import play_turn
    play_turn.switches()
    trace_dir, game, now, played_f, out_f = sys.argv[1:6]
    skip = set(json.load(open(sys.argv[6], encoding="utf-8"))) if len(sys.argv) > 6 else set()   # (lessons kept: not checked again)
    played = json.load(open(played_f, encoding="utf-8"))
    n = sum(1 for f in os.listdir(trace_dir) if re.fullmatch(rf"g{game}_m\d{{3}}\.pkl", f))
    with open(out_f, "w", encoding="utf-8") as f:
        def report(line, half=None):
            f.write(json.dumps({"line": line, "half": half}) + "\n")
            f.flush()
        out = lessons(trace_dir, int(game), played, now, report=report, skip=skip)
        f.write(json.dumps({"done": len(out), "of": n}) + "\n")


if __name__ == "__main__":
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    main()
