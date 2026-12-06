"""C. Does experience change decisions? (2026-11-19; the user: "diagnose reusability of gained knowledge and learning in future slices").
Positions from a --trace run's later games (White to move); in each, the mind as it stood before that game (its checkpoint after the
game before), and a fresh mind built the same way (chessduel.new_mind, accepting_patient, every decided switch), each seated at the
position (as chessduel.fresh_seat seats a mind, at a FEN) and given slices until it moves. Reported: how often they choose the same move;
where they differ, which leaves fewer of White's pieces en prise (SEE, python-chess) and which takes a capture winning material when one
is on offer; and the experienced mind's route (why.py's: tournament, planned, commit, experiment). A seated mind learns while it thinks,
so each position gets a freshly loaded copy. Read-only on the trace.
Run (PYTHONHASHSEED=0, from cognitivechess_v2): python -X utf8 experience_vs_fresh.py --dir evidence/trace --seed 0 --every 6"""
import argparse
import gc
import json
import os
import sys

import chess

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
CAP = 60   # slices a mind gets to move in a position (rung 4's TURN_STEPS per turn, a few turns' worth)


def seat_at(agent, fen, seed, half_moves=300):
    """`agent` on a fresh seat for White at `fen` (chessduel.fresh_seat, with the position given): its lifelong records carried."""
    import rung4p
    from chessduel import CARRIED, LIFELONG
    old = agent.world
    w, _ = rung4p.build(seed, fen, dreams=True, half_moves=half_moves, me=True)
    for k in ("act", "_noticed_by"):
        w.__dict__.pop(k, None)
    for k in LIFELONG + CARRIED:
        if k in old.__dict__:
            w.__dict__[k] = old.__dict__[k]
    w.actor = w.me_name
    agent.world = w
    agent.tool = rung4p.MindTool(w)
    if agent.mind.p.self_noticed:
        agent.noticing()
    if agent.mind.p.dreams:
        w.in_their_shoes = rung4p.shoes.in_their_shoes(agent)
    return w


def choose(agent, w):
    """Slices until the mind moves at its seat: -> (uci, route, slices) or (None, None, CAP)."""
    from plansworld import give, read_mate_passed
    for i in range(CAP):
        moved0 = w.moved
        agent._route = None
        committed = bool(agent.__dict__.get("committed"))
        choice, _ = agent.tick()
        read_mate_passed(agent, choice)
        give(agent, w)
        if w.moved > moved0:
            route = agent.__dict__.get("_route") or (("commit", None) if committed or agent.__dict__.get("committed") else
                                                     ("experiment", None) if agent.__dict__.get("running") or agent.__dict__.get("queue") else None)
            return choice[0].split(" ", 1)[1], (route or (None,))[0], i + 1
    return None, None, CAP


def quality(fen, uci):
    from analyze_vs_random import see, winning_captures
    b = chess.Board(fen)
    offered = bool(winning_captures(b))
    m = chess.Move.from_uci(uci)
    took = b.is_capture(m) and see(b, m) > 0
    b.push(m)
    theirs = winning_captures(b)
    return dict(en_prise=len(theirs), at_stake=max(theirs.values(), default=0), capture_offered=offered, capture_taken=took)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=f"{HERE}/evidence/trace")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--every", type=int, default=6, help="every Nth White position of each later game")
    ap.add_argument("--from-game", type=int, default=2)
    args = ap.parse_args()
    import rung4p
    from chessduel import WHITE, configure, new_mind
    from league import PROFILES
    games = [json.loads(l) for l in open(f"{args.dir}/mind_s{args.seed}.jsonl", encoding="utf-8") if l.strip()]
    out_path = f"{args.dir}/experience_vs_fresh_s{args.seed}.jsonl"
    for g in games[args.from_game - 1:]:
        n = g["game"]
        ckpt = f"{args.dir}/mind_s{args.seed}_g{n - 1}.pkl"
        if not os.path.exists(ckpt):
            continue
        b = chess.Board()
        fens = []
        for uci in g["moves"]:
            if b.turn == chess.WHITE:
                fens.append(b.fen())
            b.push(chess.Move.from_uci(uci))
        for k, fen in enumerate(fens):
            if k == 0 or k % args.every:
                continue
            row = dict(seed=args.seed, game=n, white_move=k + 1, fen=fen)
            a, _, _, _ = rung4p.load_run(ckpt)
            w = seat_at(a, fen, args.seed)
            row["exp_uci"], row["exp_route"], row["exp_slices"] = choose(a, w)
            del a, w
            gc.collect()
            f, fw = new_mind(WHITE, PROFILES["accepting_patient"], seed=args.seed, half_moves=300)
            fw = seat_at(f, fen, args.seed)
            row["fresh_uci"], row["fresh_route"], row["fresh_slices"] = choose(f, fw)
            del f, fw
            gc.collect()
            for who in ("exp", "fresh"):
                if row[f"{who}_uci"]:
                    row.update({f"{who}_{k_}": v for k_, v in quality(fen, row[f"{who}_uci"]).items()})
            row["same"] = row["exp_uci"] == row["fresh_uci"]
            with open(out_path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(row) + "\n")
            print(json.dumps({k: v for k, v in row.items() if k != "fen"}), flush=True)


if __name__ == "__main__":
    main()
