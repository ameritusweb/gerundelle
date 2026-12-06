"""v3 against v2, by Stockfish's evaluation of what each decides (the user, 2026-11-23: "wire the new gerunds in as 'v3' and compare it via
stockfish evaluation diffs").

  v2: today's mind — evidence_vs_random's lived_r0 switches (the game loop's own, loop.*, left out: one decision, no game).
  v3: v2, and the new gerunds — the seven structure gerunds as territory (world.structures_read; plansworld's advice_territory),
      the advice keyed on the mind's sharpness reading (sharpness.py) at the position, from the gerund analysis's findings that the
      Leela games and the manufactured positions agree on (gerund_moments_report.py; the forms per level are mine, from those results).

For each position of gerund_moments (the Leela games and the manufactured positions, every legal move already judged by Stockfish), a
fresh mind of the arm is seated at the position (its colour, the side to move) and decides once through its own tournament
(experience_vs_fresh.choose); the chosen move's loss against Stockfish's best is read from the record. One JSON line per decision.
Run (PYTHONHASHSEED=0), one process per arm: python -u -X utf8 v3_compare.py --arm v2 [--per-dataset 100]
Compare: python -X utf8 v3_compare.py --report"""
import argparse
import json
import os
import statistics as st
import sys

import chess

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ADVICE = {   # (mine, from the gerund analysis: both datasets agreeing on the sign; seizing, and inviting_by_capture when critical, off)
    "calm": {"quiet_growth": "gain_split", "swinging": "gain_split", "waking": "prevent_split", "spending": "prevent_split",
             "inviting_by_capture": "prevent_split", "inviting": "prevent_split"},
    "tense": {"quiet_growth": "gain_split", "swinging": "gain_split", "waking": "prevent_split", "inviting_by_capture": "prevent_split",
              "inviting": "prevent_split"},
    "sharp": {"spending": "gain_split", "swinging": "gain_split", "quiet_growth": "gain_split", "inviting": "prevent_split"},
    "critical": {"waking": "gain_split", "spending": "gain_split", "swinging": "gain_split", "inviting": "prevent_split"},
}


def seat(fen, arm, seed=0, ply=0):
    import rung4p
    import evidence_vs_random as evr
    import plans as plans_mod
    from chessduel import configure
    from league import PROFILES
    me = chess.Board(fen).turn == chess.WHITE
    w, a = rung4p.build(seed, fen, dreams=True, half_moves=300, me=me)
    configure(a, PROFILES["accepting_patient"], None)
    for k, v in evr.ABLATIONS["lived_r0"].items():
        if k.startswith("loop."):
            continue
        if k.startswith("plans."):
            setattr(plans_mod, k[len("plans."):], v)
        elif k.startswith("world."):
            setattr(w, k[len("world."):], v)
        else:
            setattr(a.mind.p, k, v)
    level = None
    if arm == "v3a":   # the advice the mind learned through assumptions split when conflated (learn_advice.py), for this position
        import learn_advice
        w.structures_read = True
        w.advice_territory = learn_advice.advice_for(fen, ply)
        level = ",".join(sorted(w.advice_territory))
    if arm == "v3":
        import sharpness
        level = sharpness.sharpness_fen(fen)[0]
        w.structures_read = True
        w.advice_territory = dict(ADVICE[level])
    w.shown = w.read()
    return a, w, level


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", choices=("v2", "v3", "v3a"))
    ap.add_argument("--per-dataset", type=int, default=100)
    ap.add_argument("--report", action="store_true")
    args = ap.parse_args()
    if args.report:
        return report()
    from experience_vs_fresh import choose
    out = f"traces/v3_compare_{args.arm}.jsonl"
    done = set()
    if os.path.exists(out):
        done = {(json.loads(x)["dataset"], json.loads(x)["game"], json.loads(x)["ply"]) for x in open(out, encoding="utf-8") if x.strip()}
    for ds, path in (("leela", "traces/gerund_moments.jsonl"), ("synth", "traces/gerund_moments_synth.jsonl")):
        rows = [json.loads(x) for x in open(path, encoding="utf-8") if x.strip()]
        step = max(1, len(rows) // args.per_dataset)
        for i, r in enumerate(rows[::step][: args.per_dataset]):
            if (ds, r["game"], r["ply"]) in done:
                continue
            try:
                a, w, level = seat(r["fen"], args.arm, ply=r["ply"])
                uci, route, slices = choose(a, w)
            except Exception as ex:
                uci, route, slices, level = None, f"error {ex}", 0, None
            loss = r["moves"].get(uci, {}).get("loss") if uci else None
            with open(out, "a", encoding="utf-8") as f:
                f.write(json.dumps(dict(dataset=ds, game=r["game"], ply=r["ply"], fen=r["fen"], arm=args.arm, move=uci, loss=loss,
                                        route=str(route), slices=slices, level=level)) + "\n")
            if i % 10 == 0:
                print(f"{args.arm} {ds} {i}/{args.per_dataset}: {uci} loss {loss}", flush=True)


def report():
    import sharpness
    a = {(r["dataset"], r["game"], r["ply"]): r for r in map(json.loads, open("traces/v3_compare_v2.jsonl", encoding="utf-8"))}
    b = {(r["dataset"], r["game"], r["ply"]): r for r in map(json.loads, open("traces/v3_compare_v3.jsonl", encoding="utf-8"))}
    keys = [k for k in a if k in b and a[k]["loss"] is not None and b[k]["loss"] is not None]
    print(f"{len(keys)} positions decided by both (losses in pawns against Stockfish's best)")

    def line(name, ks):
        if not ks:
            return
        la, lb = [a[k]["loss"] for k in ks], [b[k]["loss"] for k in ks]
        better = sum(1 for x, y in zip(la, lb) if y < x - 0.05)
        worse = sum(1 for x, y in zip(la, lb) if y > x + 0.05)
        print(f"  {name:22} {len(ks):>4}  v2 mean {st.mean(la):5.2f} median {st.median(la):4.2f} good {sum(1 for x in la if x <= 0.3) / len(ks):4.0%}"
              f" | v3 mean {st.mean(lb):5.2f} median {st.median(lb):4.2f} good {sum(1 for x in lb if x <= 0.3) / len(ks):4.0%}"
              f" | v3 better {better}, worse {worse}, same {len(ks) - better - worse}")
    line("all", keys)
    for ds in ("leela", "synth"):
        line(ds, [k for k in keys if k[0] == ds])
    for lv in sharpness.LEVELS:
        line(f"sharpness {lv}", [k for k in keys if b[k].get("level") == lv])


if __name__ == "__main__":
    main()
