"""Analysis of the evidence runs (evidence_vs_random.py; PLAN.md, "Evidence: games against random Black", expectations V1-V6).

Every measure is read from the recorded moves with python-chess, independent of the mind's own readings:
- results: wins by checkmate, wins by resignation (seventh-heaven), losses, draws by kind; White's final material balance.
- en prise: after each White move, White's pieces that Black can capture winning material by static exchange (SEE, legal captures only,
  least valuable attacker first); per White move, and the material at stake (the best such capture's SEE).
- free captures taken: of White's turns where some capture wins material by SEE, how often White made such a capture.
Seeds are the unit: each arm's mean per seed over its games; arms compared seed by seed (sign test, exact, two-sided).
Run: python -X utf8 analyze_vs_random.py [--dir evidence]"""
import argparse
import glob
import json
import math
import os
import statistics as st
from collections import Counter, defaultdict

import chess

VAL = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 100}


def see(board, move):
    """Static exchange evaluation of a capture: material won by the side making it, both sides recapturing on the square with their least
    valuable legal attacker, each free to stop."""
    sq = move.to_square
    b = board.copy(stack=False)
    captured = chess.PAWN if b.is_en_passant(move) else b.piece_type_at(sq)
    gain = [VAL[captured] if captured else 0]
    on_square = VAL[move.promotion] if move.promotion else VAL[b.piece_type_at(move.from_square)]
    if move.promotion:
        gain[0] += VAL[move.promotion] - 1
    b.push(move)
    while True:
        caps = [m for m in b.legal_moves if m.to_square == sq]
        if not caps:
            break
        m = min(caps, key=lambda m: VAL[b.piece_type_at(m.from_square)])
        gain.append(on_square - gain[-1])
        on_square = VAL[m.promotion] if m.promotion else VAL[b.piece_type_at(m.from_square)]
        b.push(m)
    for d in range(len(gain) - 1, 0, -1):
        gain[d - 1] = -max(-gain[d - 1], gain[d])
    return gain[0]


def winning_captures(board):
    """-> {square: best SEE} for the side to move's captures that win material."""
    out = {}
    for m in board.legal_moves:
        if board.is_capture(m):
            s = see(board, m)
            if s > 0:
                out[m.to_square] = max(out.get(m.to_square, 0), s)
    return out


def game_measures(moves):
    b = chess.Board()
    white_moves = en_prise_pieces = en_prise_value = 0
    offered = taken = 0
    for uci in moves:
        m = chess.Move.from_uci(uci)
        if b.turn == chess.WHITE:
            wins = winning_captures(b)
            if wins:
                offered += 1
                if b.is_capture(m) and see(b, m) > 0:
                    taken += 1
            b.push(m)
            white_moves += 1
            theirs = winning_captures(b)   # Black to move: White's pieces it can win
            en_prise_pieces += len(theirs)
            en_prise_value += max(theirs.values(), default=0)
        else:
            b.push(m)
    return dict(white_moves=white_moves, en_prise_per_move=en_prise_pieces / max(1, white_moves),
                at_stake_per_move=en_prise_value / max(1, white_moves), captures_offered=offered, captures_taken=taken)


def kind(result):
    if result.startswith("1-0"):
        return "win_resign" if "resigned" in result else "win_mate"
    if result.startswith("0-1"):
        return "loss"
    if result.startswith("1/2"):
        r = result.split("(", 1)[-1].rstrip(")")
        return "draw_cap" if "cap" in r else f"draw_{r.replace(' ', '_')}"
    return "other"


def sign_test(diffs):
    """Exact two-sided sign test on paired differences (ties dropped): -> (positive, negative, p)."""
    pos, neg = sum(d > 0 for d in diffs), sum(d < 0 for d in diffs)
    n = pos + neg
    if n == 0:
        return pos, neg, 1.0
    k = min(pos, neg)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n * 2
    return pos, neg, min(1.0, p)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "evidence"))
    args = ap.parse_args()
    rows = []
    for p in sorted(glob.glob(f"{args.dir}/*_s*.jsonl")):
        with open(p, encoding="utf-8") as f:
            rows += [json.loads(line) for line in f if line.strip()]
    for r in rows:
        r.update(game_measures(r["moves"]))
        r["kind"] = kind(r["result"])
        if "slices" in r:   # (mind arms: the mind's slices per White move, its time to act; PLAN.md's ablation measure (c))
            r["slices_per_move"] = r["slices"] / max(1, r["white_moves"])
    arms = sorted({r["arm"] for r in rows})
    by = defaultdict(list)
    for r in rows:
        by[(r["arm"], r["seed"])].append(r)

    print("== Results by arm (all games)")
    for arm in arms:
        rs = [r for r in rows if r["arm"] == arm]
        c = Counter(r["kind"] for r in rs)
        seeds = sorted({r["seed"] for r in rs})
        print(f"{arm:10s} games {len(rs):3d} (seeds {len(seeds)}): " + ", ".join(f"{k} {v}" for k, v in sorted(c.items())))
        print(f"{'':10s} balance mean {st.mean(r['balance'] for r in rs):+.2f}, median {st.median(r['balance'] for r in rs):+.1f}; "
              f"half-moves mean {st.mean(r['half_moves'] for r in rs):.0f}; en prise per White move {st.mean(r['en_prise_per_move'] for r in rs):.3f}; "
              f"material at stake per move {st.mean(r['at_stake_per_move'] for r in rs):.3f}; winning captures taken "
              f"{sum(r['captures_taken'] for r in rs)}/{sum(r['captures_offered'] for r in rs)} "
              f"({sum(r['captures_taken'] for r in rs) / max(1, sum(r['captures_offered'] for r in rs)):.0%}); "
              f"new forced mates per game {st.mean(r.get('new_mates', 0) for r in rs):.2f}")

    def seed_mean(arm, seed, key, games=None):
        rs = [r[key] for r in by[(arm, seed)] if (games is None or r["game"] in games) and r.get(key) is not None]
        return st.mean(rs) if rs else None

    abl = [a for a in arms if a.startswith("abl_")]
    if abl and "mind" in arms:
        print("\n== Operator ablations against mind, seed by seed (PLAN.md: 'makes a difference' = mind better in >= 10 of 12 on balance or en prise)")
        for a in abl:
            for games, label in ((None, "all games"), (range(6, 11), "games 6-10")):
                seeds = sorted({s for (x, s) in by if x == a} & {s for (x, s) in by if x == "mind"})
                for key, better in (("balance", 1), ("en_prise_per_move", -1), ("slices_per_move", -1)):
                    pairs = [(seed_mean("mind", s, key, games), seed_mean(a, s, key, games)) for s in seeds]
                    pairs = [(m, x) for m, x in pairs if m is not None and x is not None]
                    if not pairs:
                        continue
                    pos, neg, p = sign_test([(m - x) * better for m, x in pairs])
                    print(f"{a}, {label}, {key}: mind better in {pos} of {len(pairs)} seeds, worse in {neg} (p = {p:.4f}); "
                          f"means mind {st.mean(m for m, _ in pairs):+.3f}, {a} {st.mean(x for _, x in pairs):+.3f}")

    print("\n== Seed by seed (each seed's mean over its games): mind arms against random")
    for arm in [a for a in arms if a != "random"] + (["mind_nepo vs mind"] if {"mind", "mind_nepo"} <= set(arms) else []):
        a, b = (arm, "random") if " vs " not in arm else ("mind_nepo", "mind")
        seeds = sorted({s for (x, s) in by if x == a} & {s for (x, s) in by if x == b})
        for key, better in (("balance", 1), ("en_prise_per_move", -1), ("at_stake_per_move", -1)):
            diffs = [(seed_mean(a, s, key) - seed_mean(b, s, key)) * better for s in seeds]
            pos, neg, p = sign_test(diffs)
            print(f"{a} vs {b}, {key}: {a} better in {pos} of {len(seeds)} seeds, worse in {neg} (sign test p = {p:.4f}); "
                  f"means {st.mean(seed_mean(a, s, key) for s in seeds):+.3f} vs {st.mean(seed_mean(b, s, key) for s in seeds):+.3f}")

    print("\n== Learning (mind arms): games 6-10 against games 1-5, seed by seed")
    for arm in [a for a in arms if a != "random"]:
        seeds = sorted({s for (x, s) in by if x == arm})
        for key, better in (("balance", 1), ("en_prise_per_move", -1)):
            pairs = [(seed_mean(arm, s, key, range(1, 6)), seed_mean(arm, s, key, range(6, 11))) for s in seeds]
            pairs = [(x, y) for x, y in pairs if x is not None and y is not None]
            if not pairs:   # (no seed has reached game 6 yet)
                continue
            pos, neg, p = sign_test([(y - x) * better for x, y in pairs])
            print(f"{arm}, {key}: later games better in {pos} of {len(pairs)} seeds, worse in {neg} (p = {p:.4f}); "
                  f"means {st.mean(x for x, _ in pairs):+.3f} -> {st.mean(y for _, y in pairs):+.3f}")

    print("\n== Per game number (mean balance across seeds)")
    for arm in arms:
        line = []
        for g in range(1, 1 + max(r["game"] for r in rows)):
            rs = [r["balance"] for r in rows if r["arm"] == arm and r["game"] == g]
            line.append(f"g{g} {st.mean(rs):+.1f}" if rs else f"g{g} -")
        print(f"{arm:10s} " + "  ".join(line))


if __name__ == "__main__":
    main()
