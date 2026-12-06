"""The report for gerund_moments.py: for each structure gerund, in each context the mind perceives, whether moves that make it are
better or worse than the moves that don't in the same position (Stockfish's loss against its best move, in pawns; compared within each
position, so a hard position counts against neither), how often a move making it is good (within GOOD of best) or a mistake (MISTAKE or
more worse), and how often Stockfish's best move makes it where some move could. Then example moments: where making it was the best move,
and where every move making it was a mistake.
Run: python -X utf8 gerund_moments_report.py [traces/gerund_moments.jsonl]"""
import json
import sys
from collections import defaultdict

import structures

GOOD, MISTAKE = 0.3, 1.5
path = sys.argv[1] if len(sys.argv) > 1 else "traces/gerund_moments.jsonl"
rows = [json.loads(x) for x in open(path, encoding="utf-8") if x.strip()]
DIMS = ("pressure", "check", "material", "captures")


def phase(r):
    """LEELA_CLIMB.md 6.7's: opening, half-moves 16-39; middlegame, 40+ with more than 6 non-pawn pieces; endgame, 6 or fewer."""
    import chess
    b = chess.Board(r["fen"])
    minors_majors = sum(1 for p in b.piece_map().values() if p.piece_type not in (chess.PAWN, chess.KING))
    if minors_majors <= 6:
        return "endgame"
    return "opening" if r["ply"] < 40 else "middlegame"


def openness(r):
    """LEELA_CLIMB.md 6.7's: closed, 2+ blocked pawn pairs and at most 1 open file; open, 3+ open files; else semi-open."""
    import chess
    b = chess.Board(r["fen"])
    wp, bp = b.pieces(chess.PAWN, chess.WHITE), b.pieces(chess.PAWN, chess.BLACK)
    open_files = sum(1 for f in range(8) if not any(chess.square_file(q) == f for q in wp | bp))
    blocked = sum(1 for q in wp if q + 8 < 64 and (q + 8) in bp)
    if blocked >= 2 and open_files <= 1:
        return "closed"
    return "open" if open_files >= 3 else "semi-open"


import sharpness   # (the mind's own sharpness reading, a split of its own: the user, 2026-11-23)
for r in rows:
    r["context"]["phase"] = phase(r)
    r["context"]["openness"] = openness(r)
    r["context"]["sharpness"] = sharpness.sharpness_fen(r["fen"])[0]


def stats(sel):
    """sel: positions (rows); per structure: positions where some move makes it, the mean within-position difference (making - not
    making), good / mistake rates among making moves, best move makes it."""
    out = {}
    for n in structures.NAMES:
        diffs, k, good, bad, best_makes = [], 0, 0, 0, 0
        for r in sel:
            mk = [v["loss"] for v in r["moves"].values() if v["made"].get(n)]
            nm = [v["loss"] for v in r["moves"].values() if not v["made"].get(n)]
            if not mk:
                continue
            k += 1
            if nm:
                diffs.append(sum(mk) / len(mk) - sum(nm) / len(nm))
            good += sum(1 for x in mk if x <= GOOD) / len(mk)
            bad += sum(1 for x in mk if x >= MISTAKE) / len(mk)
            best = min(r["moves"].values(), key=lambda v: v["loss"])
            best_makes += 1 if best["made"].get(n) else 0
        if k:
            out[n] = dict(positions=k, diff=sum(diffs) / len(diffs) if diffs else None, good=good / k, mistake=bad / k,
                          best=best_makes / k)
    return out


def show(title, sel):
    s = stats(sel)
    print(f"\n{title} ({len(sel)} positions)")
    print(f"  {'gerund':20} {'positions':>9} {'vs others':>10} {'good':>6} {'mistake':>8} {'best makes it':>14}")
    for n in structures.NAMES:
        if n in s:
            x = s[n]
            d = f"{x['diff']:+.2f}" if x["diff"] is not None else "-"
            print(f"  {n:20} {x['positions']:>9} {d:>10} {x['good']:>6.0%} {x['mistake']:>8.0%} {x['best']:>14.0%}")


print(f"{len(rows)} positions; loss in pawns against Stockfish's best; 'vs others' = mean loss of moves making it minus moves not making it "
      f"in the same position (negative: the gerund helps); good <= {GOOD}, mistake >= {MISTAKE}")
show("all positions", rows)
for ph in ("opening", "middlegame", "endgame"):   # the nine categories (the user, 2026-11-23: "opening/middle/end, and semi-open, open,
    for op in ("semi-open", "open", "closed"):    # closed; so 9 different categories")
        show(f"{ph} / {op}", [r for r in rows if r["context"]["phase"] == ph and r["context"]["openness"] == op])
for d in ("sharpness", "phase", "openness") + DIMS:
    vals = sorted({str(r["context"][d]) for r in rows})
    for v in vals:
        show(f"{d} = {v}", [r for r in rows if str(r["context"][d]) == v])

print("\nexample moments")
for n in structures.NAMES:
    helps = [(r, u) for r in rows for u, v in r["moves"].items() if v["made"].get(n) and v["loss"] <= 0.0
             and sum(1 for w in r["moves"].values() if w["loss"] >= MISTAKE) >= len(r["moves"]) // 2]
    hurts = [(r, u, v["loss"]) for r in rows for u, v in r["moves"].items() if v["made"].get(n) and v["loss"] >= 3.0]
    print(f"\n  {n}: best move making it, in a position where half the moves are mistakes ({len(helps)}):")
    for r, u in helps[:3]:
        print(f"     game {r['game']} ply {r['ply']} {u}  {r['context']}  {r['fen']}")
    print(f"  {n}: making it lost 3+ pawns ({len(hurts)}):")
    for r, u, l in sorted(hurts, key=lambda x: -x[2])[:3]:
        print(f"     game {r['game']} ply {r['ply']} {u} -{l}  {r['context']}  {r['fen']}")
