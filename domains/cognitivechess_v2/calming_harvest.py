"""The missing calming gerunds (the user, 2026-11-23: "yes, find those missing gerunds please"): no one of the seven structure gerunds
lowers sharpness (sharpness_moves.py). Found as the seven were, from the force structure: the moves that lower the mind's sharpness reading
most (points down CALM_DROP or more) against the moves that leave it as it was, compared on what changes —
  - sharpness's own components, each side: free captures on offer, chains, checks, king pressure;
  - the per-piece readings the seven are built from (structures.piece_states): pieces of mine / theirs starting or stopping pressing;
    pieces of mine / theirs en prise (attacked, not defended) before and after;
  - what the move is: a capture, an even trade (it takes as much as it is worth), the piece moved was attacked, it lands defended,
    it blocks a line onto a piece of mine, a king move.
Each feature's rate among calming moves against unchanged ones, and the conjunctions that most separate them.
Run (PYTHONHASHSEED=0): python -u -X utf8 calming_harvest.py [--max-positions 300]"""
import argparse
import json
import os
import sys
from collections import Counter

import chess

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plans  # noqa: E402
import rustboard  # noqa: E402
import sharpness  # noqa: E402
import structures  # noqa: E402

CALM_DROP = 2
SAME_PER_POSITION = 5   # (unchanged moves compared per position; my choice, for time)
VAL = {1: 1, 2: 3, 3: 3, 4: 5, 5: 9, 6: 0}
KP = {"quiet": 0, "pressed": 1, "threatened": 2, "besieged": 3}


def en_prise(b, colour):
    """Squares of colour's pieces (not the king) attacked by the other side and not defended."""
    return {sq for sq, p in b.piece_map().items() if p.color == colour and p.piece_type != chess.KING
            and b.attackers(not colour, sq) and not b.attackers(colour, sq)}


def blocks(b0, m, me):
    """Whether the move puts a piece between a line piece of theirs and a piece of mine it pressed through that square."""
    b1 = b0.copy()
    b1.push(m)
    for sq, p in b0.piece_map().items():
        if p.color == me and p.piece_type != chess.KING:
            before = {a for a in b0.attackers(not me, sq) if b0.piece_type_at(a) in (chess.BISHOP, chess.ROOK, chess.QUEEN)}
            after = set(b1.attackers(not me, sq if sq != m.from_square else m.to_square))
            if before - after and m.to_square in chess.SquareSet(chess.between(min(before - after), sq)) | set():
                return True
    return False


def features(fen, u, comp0, comp1):
    b0 = chess.Board(fen)
    me = b0.turn
    m = chess.Move.from_uci(u)
    b1 = b0.copy()
    b1.push(m)
    wb0, wb1 = rustboard.WarpBoard.from_fen(fen), rustboard.WarpBoard.from_fen(b1.fen())
    memo = {}
    m0 = structures.piece_states(wb0, me, plans.press(wb0, me, memo), set())
    m1 = structures.piece_states(wb1, me, plans.press(wb1, me, memo), set())
    t0 = structures.piece_states(wb0, not me, plans.press(wb0, not me, memo), set())
    t1 = structures.piece_states(wb1, not me, plans.press(wb1, not me, memo), set())
    follow = lambda sq: m.to_square if sq == m.from_square else sq
    f = {}
    f["capture"] = b0.is_capture(m)
    cap = VAL.get(b0.piece_type_at(m.to_square), 0) if b0.is_capture(m) else 0
    f["even_trade"] = b0.is_capture(m) and cap >= VAL[b0.piece_type_at(m.from_square)] and bool(b1.attackers(not me, m.to_square))
    f["moved_was_attacked"] = bool(b0.attackers(not me, m.from_square))
    f["lands_defended"] = bool(b1.attackers(me, m.to_square))
    f["king_move"] = b0.piece_type_at(m.from_square) == chess.KING
    f["blocks_line"] = blocks(b0, m, me)
    f["their_stop_pressing"] = sum(1 for sq in t0 if sq in t1 and t0[sq][0] == "pressing" and t1[sq][0] == "idle") > 0
    f["took_a_presser"] = b0.is_capture(m) and t0.get(m.to_square, ("idle",))[0] == "pressing"
    f["mine_stop_pressing"] = sum(1 for sq in m0 if follow(sq) in m1 and m0[sq][0] == "pressing" and m1[follow(sq)][0] == "idle") > 0
    f["mine_start_pressing"] = sum(1 for sq in m0 if follow(sq) in m1 and m0[sq][0] == "idle" and m1[follow(sq)][0] == "pressing") > 0
    f["my_en_prise_fewer"] = len(en_prise(b1, me)) < len(en_prise(b0, me))
    f["their_en_prise_fewer"] = len(en_prise(b1, not me)) < len(en_prise(b0, not me))
    f["checks_gone_theirs"] = comp0["theirs"]["checks"] > 0 and comp1["mine"]["checks"] == 0   # (after: the opponent is "mine")
    f["free_gone_theirs"] = comp0["theirs"]["free"] > 0 and comp1["mine"]["free"] == 0
    f["free_gone_mine"] = comp0["mine"]["free"] > 0 and comp1["theirs"]["free"] == 0
    f["chains_gone_theirs"] = comp0["theirs"]["chains"] > 0 and comp1["mine"]["chains"] == 0
    f["my_king_calmer"] = KP[comp1["king_theirs"]] < KP[comp0["king_mine"]]
    f["their_king_calmer"] = KP[comp1["king_mine"]] < KP[comp0["king_theirs"]]
    return f


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-positions", type=int, default=300)
    ap.add_argument("--out", default="traces/calming_harvest.jsonl")
    args = ap.parse_args()
    plans.PIN_READ = True
    plans.THROUGH_CHECK = "best"
    rows = [json.loads(x) for x in open("traces/sharpness_moves.jsonl", encoding="utf-8") if x.strip()][: args.max_positions]
    calm, same = Counter(), Counter()
    n_calm = n_same = 0
    pairs_calm, pairs_same = Counter(), Counter()
    for i, r in enumerate(rows):
        _, c0 = sharpness.sharpness_fen(r["fen"])
        same_here = 0
        for u, v in sorted(r["moves"].items()):
            d = v["after_pts"] - r["before_pts"]
            if d > -CALM_DROP and d != 0:
                continue
            if d == 0:
                if same_here >= SAME_PER_POSITION:   # (unchanged moves sampled, the first few in uci order: the comparison within positions)
                    continue
                same_here += 1
            b = chess.Board(r["fen"])
            b.push(chess.Move.from_uci(u))
            _, c1 = sharpness.sharpness_fen(b.fen())
            f = features(r["fen"], u, c0, c1)
            on = sorted(k for k, x in f.items() if x)
            tgt, tp = (calm, pairs_calm) if d <= -CALM_DROP else (same, pairs_same)
            if d <= -CALM_DROP:
                n_calm += 1
            else:
                n_same += 1
            tgt.update(on)
            tp.update((a, b_) for j, a in enumerate(on) for b_ in on[j + 1:])
            with open(args.out, "a", encoding="utf-8") as fo:
                fo.write(json.dumps(dict(dataset=r["dataset"], game=r["game"], ply=r["ply"], fen=r["fen"], move=u, drop=d, loss=v["loss"],
                                         features=on)) + "\n")
        if i % 20 == 0:
            print(f"{i}/{len(rows)}: calming {n_calm}, unchanged {n_same}", flush=True)
    print(f"\ncalming moves (sharpness points down {CALM_DROP}+): {n_calm}; unchanged: {n_same}")
    print(f"  {'feature':24} {'calming':>8} {'unchanged':>10} {'ratio':>6}")
    for k in sorted(set(calm) | set(same), key=lambda k: -(calm[k] / max(1, n_calm)) / max(0.001, same[k] / max(1, n_same))):
        a, s = calm[k] / max(1, n_calm), same[k] / max(1, n_same)
        print(f"  {k:24} {a:>8.0%} {s:>10.0%} {a / max(0.001, s):>6.1f}")
    print(f"\n  pairs most over-represented among calming moves (at least 5% of them)")
    rows_ = [(p, pairs_calm[p] / max(1, n_calm), pairs_same[p] / max(1, n_same)) for p in pairs_calm if pairs_calm[p] / max(1, n_calm) >= 0.05]
    for p, a, s in sorted(rows_, key=lambda x: -x[1] / max(0.001, x[2]))[:15]:
        print(f"  {p[0]} + {p[1]:24} {a:>6.0%} {s:>6.0%} {a / max(0.001, s):>6.1f}")


if __name__ == "__main__":
    main()
