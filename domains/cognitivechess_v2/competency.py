"""Competency measures from the evidence runs' minds (PLAN.md, "Competencies"; the user, 2026-11-19: "does the mind handle conflations,
handle contradictions, follow causes and enables relations, things that an average human might do"). Read from each run's latest
checkpoint (after its last game) and its jsonl (the game boundaries: a mind's slice count is its clock, mind.t). Read-only.

- Contradictions: the mind's predictions (prediction_log: confirmed / rejected) - the confirmation rate, games 1-5 against 6-10 (does it
  stop predicting what the world contradicts?); contradictions taken (und.belied) per 100 slices; relations refuted (und.refuted).
- Causes and enables: sub-wants set (the nearer want that would enable the one held), the share met, and root wants reached (reached) per
  100 slices.
- Conflations (descriptive here; a designed room is the clean test): splits standing (meta.splits), and conjunction splits.
Arms compared seed by seed with `mind` (sign test), as analyze_vs_random.py.
Run (PYTHONHASHSEED=0, from cognitivechess_v2): python -X utf8 competency.py [--arms mind,abl_attest,...]"""
import argparse
import gc
import json
import math
import os
import statistics as st
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def sign_test(diffs):
    pos, neg = sum(d > 0 for d in diffs), sum(d < 0 for d in diffs)
    n = pos + neg
    if n == 0:
        return pos, neg, 1.0
    return pos, neg, min(1.0, sum(math.comb(n, i) for i in range(min(pos, neg) + 1)) / 2 ** n * 2)


def boundaries(arm, seed):
    """-> [(game, first slice, last slice)] from the run's jsonl."""
    out, t = [], 0
    p = f"{HERE}/evidence/{arm}_s{seed}.jsonl"
    if not os.path.exists(p):   # (a smoke run writing elsewhere: no boundaries)
        return out
    with open(p, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                r = json.loads(line)
                out.append((r["game"], t, t + r["slices"]))
                t += r["slices"]
    return out


def measures(arm, seed):
    """From the run's saved measures (written at its end, evidence/competency_runs.jsonl), else from its latest checkpoint."""
    p = f"{HERE}/evidence/competency_runs.jsonl"
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            saved = [json.loads(line) for line in f if line.strip()]
        saved = [r for r in saved if r["arm"] == arm and r["seed"] == seed]
        if saved:
            return saved[-1]
    import rung4p
    path = f"{HERE}/evidence/checkpoints/{arm}_s{seed}.pkl"
    if not os.path.exists(path):
        return None
    a, w, _, state = rung4p.load_run(path)
    out = measures_of(a, state, arm, seed)
    del a, w
    gc.collect()
    return out


def measures_of(a, state, arm, seed):
    """The competency measures of a mind `a` (live or loaded) whose run has played state["games"] games."""
    und, meta = a.mind.understanding, a.mind.meta
    bounds = boundaries(arm, seed)[: state["games"]]
    early = [(t0, t1) for g, t0, t1 in bounds if g <= 5]
    late = [(t0, t1) for g, t0, t1 in bounds if g >= 6]
    within = lambda t, spans: any(t0 <= t < t1 for t0, t1 in spans)
    span = lambda spans: sum(t1 - t0 for t0, t1 in spans)
    pl = a.__dict__.get("prediction_log", [])
    conf = lambda spans: [x[2] == "confirmed" for x in pl if within(x[0], spans) and x[2] in ("confirmed", "rejected")]
    ce, cl = conf(early), conf(late)
    subs = a.sub_log
    sets = sum(1 for _, _, k in subs if k == "set")
    met = sum(1 for _, _, k in subs if k == "met")
    reached = a.__dict__.get("reached", [])
    slices = a.mind.t
    out = dict(arm=arm, seed=seed, games=state["games"], slices=slices,
               confirm_early=sum(ce) / len(ce) if ce else None, confirm_late=sum(cl) / len(cl) if cl else None,
               predictions=len(pl), belied_per100=100 * len(und.belied) / max(1, slices), refuted=len(und.refuted),
               wants_set=sets, wants_met_share=met / sets if sets else None,   # (sub_log "set": territory wants that won the tournament,
               #   root or stacked, and the planner's nearer wants, Params.subwants; not told apart in the log)
               reached_per100=100 * len(reached) / max(1, slices),
               reached_per100_late=100 * sum(1 for t, _ in reached if within(t, late)) / max(1, span(late)) if late else None,
               splits=len(meta.splits), conjunctions=sum(1 for sp in meta.splits.values() if sp.get("conjunction")))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", default="mind,abl_attest,abl_retract,abl_differentiate,abl_meta,abl_subwants")
    ap.add_argument("--seeds", type=int, default=12)
    args = ap.parse_args()
    rows = []
    for arm in args.arms.split(","):
        for s in range(args.seeds):
            m = measures(arm, s)
            if m:
                rows.append(m)
                print(json.dumps(m), flush=True)
    with open(f"{HERE}/evidence/competency.jsonl", "w", encoding="utf-8") as f:
        f.write("".join(json.dumps(r) + "\n" for r in rows))
    by = {(r["arm"], r["seed"]): r for r in rows}
    keys = (("confirm_late", 1), ("belied_per100", -1), ("wants_met_share", 1), ("reached_per100", 1), ("reached_per100_late", 1))
    print("\n== mind's own learning: prediction confirmation, games 1-5 -> 6-10")
    pairs = [(r["confirm_early"], r["confirm_late"]) for r in rows if r["arm"] == "mind" and r["confirm_early"] is not None
             and r["confirm_late"] is not None]
    if pairs:
        pos, neg, p = sign_test([y - x for x, y in pairs])
        print(f"later better in {pos} of {len(pairs)} seeds, worse in {neg} (p = {p:.4f}); means {st.mean(x for x, _ in pairs):.3f} -> "
              f"{st.mean(y for _, y in pairs):.3f}")
    print("\n== against mind, seed by seed")
    for arm in [a for a in args.arms.split(",") if a != "mind"]:
        for key, better in keys:
            pairs = [(by[("mind", s)][key], by[(arm, s)][key]) for s in range(args.seeds)
                     if ("mind", s) in by and (arm, s) in by and by[("mind", s)][key] is not None and by[(arm, s)][key] is not None]
            if not pairs:
                continue
            pos, neg, p = sign_test([(m - x) * better for m, x in pairs])
            print(f"{arm}, {key}: mind better in {pos} of {len(pairs)}, worse in {neg} (p = {p:.4f}); means mind "
                  f"{st.mean(m for m, _ in pairs):.3f}, {arm} {st.mean(x for _, x in pairs):.3f}")


if __name__ == "__main__":
    main()
