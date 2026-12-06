"""One-off patch to calm_sov.py (2026-11-23; the user: "the tool can help to resolve false assumptions"): a composed prevents is worked out,
not seen — an assumption of its kind (the pair of relations that produced it). Trust per kind is its record, (held + 1) / (held + broken
+ 2), kept across positions (TRUST); open-mindedness (OM) sets when a kind is challenged, as for the mind's other assumptions. The tool:
re-reading their plans on the board after the move — the plan gone or not. Held: the record counts it, the relation stands. Broken: the
relation is refuted (Understanding.refuted, not written again), the record counts it, and it is dropped. In the ledger a challenged and
held prevents counts in full, an unchallenged one at its kind's trust. Run once: python -X utf8 calm_sov_patch4.py"""
p = "calm_sov.py"
s = open(p, encoding="utf-8").read()

a = '''    prevented = set()
    for (r, x), e in list(und.rel.get(mv, {}).items()):
        if r not in NEUTRALISES:
            continue
        for (r2, p), e2 in und.rel.get(x, {}).items():
            if r2 in SUPPORTS:
                prevented.add(p)
    for p in prevented:
        und.add(mv, "prevents", p, "worked")
    return prevented'''
b = '''    prevented = {}
    for (r, x), e in list(und.rel.get(mv, {}).items()):
        if r not in NEUTRALISES:
            continue
        for (r2, p), e2 in und.rel.get(x, {}).items():
            if r2 in SUPPORTS and (mv, "prevents", p) not in und.refuted:
                prevented.setdefault(p, set()).add(f"{r}*{r2}")   # (the kind of the assumption: the pair that produced it)
    for p in prevented:
        und.add(mv, "prevents", p, "worked")
    return prevented


TRUST = {}   # composition kind -> [held, broken], across positions: what the mind learns of its own algebra's assumptions
OM = 1.0     # open-mindedness (the mind's temperament: challenged while trust <= OM / (1 + OM), or fewer than round(5 * OM) tries)


def challenge(und, mv, prevented, gone, log):
    """The tool on the composed prevents (the user, 2026-11-23, "the tool can help to resolve false assumptions"). -> {plan: weight
    factor}: 1 for a challenged one that held, its kind's trust for one left unchallenged; broken ones dropped (refuted)."""
    out = {}
    thr = OM / (1.0 + OM)
    for p, kinds in prevented.items():
        recs = [TRUST.setdefault(k, [0, 0]) for k in kinds]
        trust = max((h + 1) / (h + bk + 2) for h, bk in recs)
        if trust <= thr or min(h + bk for h, bk in recs) < round(5 * OM):
            held = p in gone   # the tool: the plan re-read on the board after the move
            for k in kinds:
                TRUST[k][0 if held else 1] += 1
            log.append((mv, p, sorted(kinds), held))
            if held:
                out[p] = 1.0
            else:
                und.refuted.add((mv, "prevents", p))
                e = und.rel.get(mv, {}).get(("prevents", p))
                if e is not None:
                    e[2] = 0.0
        else:
            out[p] = trust
    return out'''
assert s.count(a) == 1
s = s.replace(a, b)

a = '''            prev = compose(und, mv, m, r["fen"])
            caused = {p for (rr, p), e in und.rel.get(mv, {}).items() if rr == "causes"}
            regains, losses = led.get(mv.split(":", 1)[1], (None, 0))
            score[mv] = sum(region_w(wld, p) for p in prev) - losses   # (the mind's ledger: what the SOV says it prevents, weighed as'''
b = '''            prev_k = compose(und, mv, m, r["fen"])
            prev = set(prev_k)
            factor = challenge(und, mv, prev_k, gone, res.setdefault("challenges", []))
            caused = {p for (rr, p), e in und.rel.get(mv, {}).items() if rr == "causes"}
            regains, losses = led.get(mv.split(":", 1)[1], (None, 0))
            score[mv] = sum(region_w(wld, p) * f for p, f in factor.items()) - losses   # (the mind's ledger: what the SOV says it prevents, weighed as'''
assert s.count(a) == 1
s = s.replace(a, b)

a = '''    report_holes(holes)'''
b = '''    report_holes(holes)
    ch = res.get("challenges", [])
    print(f"\\nthe tool on the SOV's own assumptions: {len(ch)} composed prevents challenged, {sum(1 for c in ch if c[3])} held, "
          f"{sum(1 for c in ch if not c[3])} broken (refuted)")
    print("  trust per kind of composition, learned (held / broken):")
    for k, (h, bk) in sorted(TRUST.items(), key=lambda kv: -(kv[1][0] + kv[1][1])):
        print(f"    {k:22} {(h + 1) / (h + bk + 2):.2f}  ({h} / {bk})")'''
assert s.count(a) == 1
s = s.replace(a, b)
open(p, "w", encoding="utf-8").write(s)
print("patched")
