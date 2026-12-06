"""Is a seated decision deterministic? (2026-11-20: in the faithfulness smoke an uncited control flipped the move while the cited cause
didn't; resuming from a checkpoint is not exact, so the base decision may vary by itself.) Seats the same checkpoint at the same position
three times, no intervention, for the first positions of evidence/faithfulness_s0.jsonl.
Run (PYTHONHASHSEED=0): python -u -X utf8 check_seat_determinism.py"""
import gc
import json
import sys

sys.path.insert(0, ".")
import rung4p  # noqa: E402
from experience_vs_fresh import choose, seat_at  # noqa: E402

rows = [json.loads(l) for l in open("evidence/faithfulness_s0.jsonl") if l.strip()]
for r in rows[:3]:
    picks = []
    for rep in range(3):
        a, w, _, _ = rung4p.load_run(f"evidence/trace/mind_s0_g{r['game'] - 1}.pkl")
        w = seat_at(a, r["fen"], 0)
        picks.append(choose(a, w))
        del a, w
        gc.collect()
    print(r["white_move"], "recorded", r["chosen"], "| three seatings:", picks, flush=True)
