"""What differs structurally between the Leela games' and the manufactured open middlegames, for waking and seizing (the user, 2026-11-23:
"find out what is different structurally": -4.25 / -6.78 in the Leela games, +0.82 / +0.71 manufactured). For each dataset's
middlegame/open positions where some move makes the gerund: how the within-position difference is spread (median, not just the mean),
whether a free capture is on offer (plans.no_takebacks: nothing taken back), what the gerund's moves capture, the material balance, and
how bad the moves not making it are. Run: python -X utf8 structure_diff.py"""
import json
import statistics as st
import sys

import chess

sys.path.insert(0, ".")
import plans
import rustboard
import gerund_moments_report as R  # noqa  (phase / openness)

VAL = {1: 1, 2: 3, 3: 3, 4: 5, 5: 9, 6: 0}
plans.PIN_READ = True
plans.THROUGH_CHECK = "best"


def cell_rows(path):
    rows = [json.loads(x) for x in open(path, encoding="utf-8") if x.strip()]
    return [r for r in rows if R.phase(r) == "middlegame" and R.openness(r) == "open"]


for name, path in (("leela", "traces/gerund_moments.jsonl"), ("synth", "traces/gerund_moments_synth.jsonl")):
    rows = cell_rows(path)
    for g in ("waking", "seizing"):
        diffs, free_any, free_by_g, caps, bal, others, best_loss, mk_loss = [], 0, 0, [], [], [], [], []
        n = 0
        for r in rows:
            mk = {u: v for u, v in r["moves"].items() if v["made"].get(g)}
            nm = [v["loss"] for v in r["moves"].values() if not v["made"].get(g)]
            if not mk or not nm:
                continue
            n += 1
            diffs.append(st.mean(v["loss"] for v in mk.values()) - st.mean(nm))
            others.append(st.mean(nm))
            mk_loss.append(min(v["loss"] for v in mk.values()))
            b = chess.Board(r["fen"])
            me = b.turn
            bal.append(sum((VAL[p.piece_type] if p.color == me else -VAL[p.piece_type]) for p in b.piece_map().values()))
            free = plans.no_takebacks(rustboard.WarpBoard.from_fen(r["fen"]), bool(me), not me, {})
            free_any += bool(free)
            free_by_g += any(u in free for u in mk)
            for u in mk:
                m = chess.Move.from_uci(u)
                caps.append(VAL.get(b.piece_type_at(m.to_square), 0) if b.is_capture(m) else 0)
        if not n:
            continue
        print(f"{name:5} {g:8} positions {n:3} | diff mean {st.mean(diffs):+.2f} median {st.median(diffs):+.2f} | "
              f"free capture on offer {free_any / n:.0%}, made by a {g} move {free_by_g / n:.0%} | {g} moves capture: mean "
              f"{st.mean(caps):.1f} (queen {sum(1 for c in caps if c == 9)}, rook {sum(1 for c in caps if c == 5)}) | mover's balance "
              f"median {st.median(bal):+.1f} | other moves' mean loss {st.mean(others):.1f} | best {g} move's loss median {st.median(mk_loss):.2f}")
