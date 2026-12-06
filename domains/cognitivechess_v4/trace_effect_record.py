"""Trace: how the lived effect record (SovAgent.trusted_effects: effect_record[kind] = [held, broken]) judges each predicted felt effect of
the mind's moves, over one recorded game replayed on the Black mind (as replay_series.py replays it). At every watch's end: each predicted
effect of the push, held or broken, and why: whether its state was shown in the push's own slice (effects at slice 0), later in the watch,
or stands in the facts now; for a bearing, whether the piece is still on the board; for a plan, the region's doing now. Out: one line
an effect, kinds summarized at the end.
  python -X utf8 -u trace_effect_record.py --series ta_vs_plain/series5 --game 0 --load play_core_traces/<start>/mind_g3_m046_end.pkl"""
import argparse
import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import play_core  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--series", required=True)
    ap.add_argument("--game", type=int, default=0)
    ap.add_argument("--load", required=True)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--decisions", type=int, default=999)
    args = ap.parse_args()
    mc = play_core.setup()
    import chess
    import match_server
    import r0
    import save_mind
    import territory_assumptions
    import web_chess
    from sov_agent import _effect_key, inv_id
    g = r0.build("today", args.seed, {}, human_white=True)
    match_server.app_switches(g)
    save_mind.load(g, args.load)
    mc.install(g.a)
    terr = g.a.mind.territory
    terr.__dict__["serve"] = lambda: (None if terr.__dict__.get("_core_served") is None else dict(terr.__dict__["_core_served"]))
    g.a.trusted_effects = True
    territory_assumptions.install(g, depth=12)

    def serve_hook(base):
        terr.__dict__["_core_served"] = base
        return terr.serve()
    terr.__dict__["serve_hook"] = serve_hook
    g.new_game()
    a, w = g.a, g.w
    o_watch = a.watch
    rows = []

    def watch(diffs, rec):
        inv, facts, k, effects = a.watching
        before = {kk: list(v) for kk, v in (a.__dict__.get("effect_record") or {}).items()}
        pending = a.__dict__.get("_felt_pushed")
        eff0 = dict(effects)
        o_watch(diffs, rec)
        if a.watching is not None or pending is None or pending[0] != inv_id(inv):
            return
        after = a.__dict__.get("effect_record") or {}
        shown_now = set(a.facts_now())
        for e in sorted(pending[1]):
            kk = _effect_key(e)
            hb, ha = before.get(kk, [0, 0]), after.get(kk, [0, 0])
            verdict = "held" if ha[0] > hb[0] else "broken" if ha[1] > hb[1] else "?"
            obj = e.rsplit("_bearing_", 1)[0] if "_bearing_" in e else None
            where = w.where.get(obj) if obj else None
            region = a.owner_of(e)
            doing_now = next((v for kx, v in dict(w.shown).items() if kx == region), None)
            rows.append(dict(t=a.mind.t, push=inv_id(inv)[:36], effect=e, kind=f"{kk[0]}|{kk[1]}", verdict=verdict,
                             in_slice0=e in eff0 and eff0.get(e) == 0, in_watch=e in effects, standing=e in shown_now,
                             piece_gone=(obj is not None and where is None), doing_now=doing_now))
    a.watch = watch
    ms = [json.loads(l) for l in open(os.path.join(args.series, f"moves_{args.game}.jsonl"), encoding="utf-8")]
    dec = 0
    for m in ms:
        if m["side"] == "white":
            g.human(m["uci"])
            continue
        dec += 1
        if dec > args.decisions:
            break
        b0 = chess.Board(w.board.to_fen())
        for s in range(web_chess.MAX_SLICES):
            g.think()
            if g.over() or chess.Board(w.board.to_fen()).board_fen() != b0.board_fen():
                break
        if g.last != m["uci"]:
            print(f"diverged at decision {dec}: {g.last} vs {m['uci']}", flush=True)
            break
        if g.over():
            break
    for s in range(6):   # (the last watch's end)
        g.think()
    out = os.path.join(args.series, f"effect_record_trace_g{args.game}.jsonl")
    with open(out, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print(f"\n{len(rows)} predicted effects judged over {dec} decisions -> {out}")
    by = collections.defaultdict(lambda: collections.Counter())
    for r in rows:
        why = ("held" if r["verdict"] == "held" else
               "broken: shown in the push's slice, gone by the watch's end" if r["in_slice0"] else
               "broken: shown later in the watch, gone by its end" if r["in_watch"] else
               "broken: never shown")
        by[r["kind"]][why] += 1
    for kind in sorted(by, key=lambda kk: -sum(by[kk].values())):
        print(f"   {kind}: {dict(by[kind])}")
    gone = [r for r in rows if r["verdict"] == "broken" and r["piece_gone"]]
    print(f"\nbroken with the piece gone from the board (the loss came): {len(gone)} of {sum(r['verdict'] == 'broken' for r in rows)} broken")
    for r in gone[:8]:
        print("   ", r["t"], r["push"], r["effect"], "| in slice 0:", r["in_slice0"])
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
