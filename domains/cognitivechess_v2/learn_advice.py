"""The advice per situation, figured out through assumptions that split when conflated (the user, 2026-11-23: "it needs to be able to
figure out phase x openness x sharpness via assumptions"; "is it able to use conflation to split assumptions that break?"; "yes, rebuild
it that way").

No contexts given. Each structure gerund starts as one assumption, "making it is a gain", with no conditions. Trust is its record,
(held + 1) / (held + broken + 2); open-mindedness (--om) sets when it is challenged, as for the mind's other assumptions. The tool
(assume.net_after, the mind's two-ply tool): where the structure is on offer, does the best move that makes it come out at least as well
as the best move that doesn't? Held or broken.

Each test keeps the context the mind perceived, as tags: phase, openness, sharpness, the pressure on each king, in check, captures on
offer, material. When an assumption's record is conflated — the mind's own meta kind: held and broken both twice or more, the minority 25%
or more — the mind's own boundary operator (molecules.Meta.boundary: the tag splitting it into two predictable halves, each 75% one way,
opposite ways) differentiates it: two assumptions, with the tag and without it, the record partitioned between them; and so on down. A
conflation with no boundary is left as it is (as Meta leaves it: "no boundary").

Learned on the positions of gerund_moments not in v3_compare's sample (held out for the test); the leaves written to
traces/learned_advice.json, the advice for a position read from its most specific matching assumption: gain where trust >= GAIN_AT,
prevent where <= PREVENT_AT, off between. Each test and each split printed as it happens (follow the log).
Run (PYTHONHASHSEED=0): python -u -X utf8 learn_advice.py [--om 2]"""
import argparse
import json
import os
import sys

import chess

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chessduel  # noqa: E402,F401  (puts the molecules path on sys.path)
import molecules  # noqa: E402
import assume  # noqa: E402
import sharpness  # noqa: E402
import structures  # noqa: E402
import synth_positions as sp  # noqa: E402

GAIN_AT, PREVENT_AT = 0.6, 0.4   # (where the record says gain / prevent clearly enough; my thresholds)
PER_DATASET = 150                # (v3_compare's sample size: the same rows are held out here)
VAL = {1: 1, 2: 3, 3: 3, 4: 5, 5: 9, 6: 0}


def tags_of(fen, ply):
    """The context the mind perceives at the position, as tags."""
    b = chess.Board(fen)
    lv, c = sharpness.sharpness_fen(fen)
    bal = sum((VAL[p.piece_type] if p.color == b.turn else -VAL[p.piece_type]) for p in b.piece_map().values())
    t = {f"phase:{sp.phase(b, ply)}", f"open:{sp.openness(b)}", f"sharp:{lv}", f"king_mine:{c['king_mine']}",
         f"king_theirs:{c['king_theirs']}", f"material:{'up' if bal >= 2 else 'down' if bal <= -2 else 'even'}"}
    if b.is_check():
        t.add("check")
    if any(b.is_capture(m) for m in b.legal_moves):
        t.add("captures")
    return frozenset(t)


def matches(conds, tags):
    return all((c[4:] not in tags) if c.startswith("not:") else (c in tags) for c in conds)


class Assumption:
    def __init__(self, structure, conds=()):
        self.structure, self.conds = structure, tuple(conds)
        self.hist = []        # (t, tags, outcome +1 held / -1 broken): Meta.boundary's shape
        self.children = None  # after a split: (with the tag, without it)
        self.no_boundary_at = None

    @property
    def held(self):
        return sum(1 for _, _, o in self.hist if o > 0)

    @property
    def broken(self):
        return sum(1 for _, _, o in self.hist if o < 0)

    def trust(self):
        return (self.held + 1) / (self.held + self.broken + 2)

    def leaf(self, tags):
        if self.children:
            for ch in self.children:
                if matches(ch.conds[len(self.conds):], tags):
                    return ch.leaf(tags)
        return self

    assumed = None   # (a starting form, acted on until the record speaks: lived_advice's v3 start)

    def conflated(self):   # (Meta's conflated kind: good and bad both >= 2, the minority >= 25%)
        h, b = self.held, self.broken
        return h >= 2 and b >= 2 and min(h, b) / (h + b) >= 0.25

    def name(self):
        return self.structure + (" | " + ", ".join(self.conds) if self.conds else "")

    def walk(self):
        yield self
        for ch in self.children or ():
            yield from ch.walk()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--om", type=float, default=2.0)
    args = ap.parse_args()
    om = args.om
    thr = om / (1 + om)
    meta = molecules.Meta.__new__(molecules.Meta)   # (only its boundary operator, which reads nothing of the mind)
    roots = {n: Assumption(n) for n in structures.NAMES}
    t = 0
    for ds, path in (("leela", "traces/gerund_moments.jsonl"), ("synth", "traces/gerund_moments_synth.jsonl")):
        rows = [json.loads(x) for x in open(path, encoding="utf-8") if x.strip()]
        step = max(1, len(rows) // PER_DATASET)
        test = {(r["game"], r["ply"]) for r in rows[::step][:PER_DATASET]}
        train = [r for r in rows if (r["game"], r["ply"]) not in test]
        for r in train:
            tags = tags_of(r["fen"], r["ply"])
            b = chess.Board(r["fen"])
            net = {}
            for u in r["moves"]:
                m = chess.Move.from_uci(u)
                if m in b.legal_moves:
                    net[u] = assume.net_after(b, m)
            for n in structures.NAMES:
                mk = [net[u] for u, v in r["moves"].items() if v["made"].get(n) and u in net]
                nm = [net[u] for u, v in r["moves"].items() if not v["made"].get(n) and u in net]
                if not mk or not nm:
                    continue
                a = roots[n].leaf(tags)
                if not (a.trust() <= thr or (a.held + a.broken) < round(5 * om)):
                    continue   # trusted: it stands untested
                t += 1
                held = max(mk) >= max(nm)
                a.hist.append((t, tags, 1 if held else -1))
                print(f"  test {t:5} {ds} game {r['game']} ply {r['ply']:3}  {a.name():62} {'held ' if held else 'BROKE'}  "
                      f"trust {a.trust():.2f} ({a.held}/{a.broken})", flush=True)
                if a.conflated() and (a.no_boundary_at is None or len(a.hist) >= a.no_boundary_at + 4):
                    used = {c for c in a.conds if not c.startswith("not:")}
                    tag = meta.boundary([(tt, set(tg) - used, o) for tt, tg, o in a.hist])
                    if tag is None:
                        a.no_boundary_at = len(a.hist)
                        print(f"  CONFLATED, no boundary: {a.name()} ({a.held}/{a.broken})", flush=True)
                        continue
                    yes = Assumption(n, a.conds + (tag,))
                    no = Assumption(n, a.conds + (f"not:{tag}",))
                    for h in a.hist:
                        (yes if tag in h[1] else no).hist.append(h)
                    a.children = (yes, no)
                    print(f"  SPLIT {a.name()} on {tag}:  with it {yes.held}/{yes.broken} (trust {yes.trust():.2f}),  "
                          f"without it {no.held}/{no.broken} (trust {no.trust():.2f})", flush=True)
    out = []
    for n, root in roots.items():
        for a in root.walk():
            if a.children:
                continue
            tr = a.trust()
            form = "gain_split" if tr >= GAIN_AT else "prevent_split" if tr <= PREVENT_AT else None
            out.append(dict(structure=n, conds=list(a.conds), held=a.held, broken=a.broken, trust=round(tr, 3), form=form))
    json.dump(dict(om=om, leaves=out), open("traces/learned_advice.json", "w"), indent=1)
    print(f"\n{t} tests; the assumptions the mind ended with (leaves of the splits):")
    for x in sorted(out, key=lambda x: (x["structure"], x["conds"])):
        print(f"  {x['structure']:20} {', '.join(x['conds']) or '(any situation)':70} {x['held']:>4}/{x['broken']:<4} trust {x['trust']:.2f}  "
              f"{x['form'] or '-'}")


def advice_for(fen, ply, path="traces/learned_advice.json"):
    """The learned advice for a position: per structure, the most specific assumption whose conditions the position meets."""
    d = json.load(open(path, encoding="utf-8"))
    tags = tags_of(fen, ply)
    best = {}
    for x in d["leaves"]:
        if matches(x["conds"], tags) and x["form"]:
            if x["structure"] not in best or len(x["conds"]) > len(best[x["structure"]]["conds"]):
                best[x["structure"]] = x
    return {n: x["form"] for n, x in best.items()}


if __name__ == "__main__":
    main()
