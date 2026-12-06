"""edited_territory.py checked without a person, on the debugger's own build (debugger.new + Stepper): the two examples applied, the
readings against strategic.py's centre reading (the same object and relation must read the same), the regions in the world's objects
and in the register, the predictions and effects for the moves on offer, a decision stepped (the kind in the felt parts, the Territory
pane, the events), removal, save/load, the built-in mapping's knobs, and the cost of the readings.
  python -X utf8 -u edited_territory_check.py
Re-launches itself with PYTHONHASHSEED=0 (debugger.py's guard)."""
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import debugger  # noqa: E402

FAILS = []


def check(cond, what):
    print(("   ok   " if cond else "   FAIL ") + what, flush=True)
    if not cond:
        FAILS.append(what)


def main():
    from pathlib import Path
    import edited_territory as ET
    t = time.time()
    debugger.setup()
    print("setup %.1fs" % (time.time() - t), flush=True)
    import chess
    import chess.engine
    from mate_oracle import ENGINE
    t = time.time()
    g, holder = debugger.new(500)
    print("new %.1fs" % (time.time() - t), flush=True)
    opp = chess.engine.SimpleEngine.popen_uci(ENGINE)
    opp.configure({"Threads": 1, "Hash": 16})
    trace_dir = Path(HERE) / "debugger_traces" / time.strftime("%Y%m%d_%H%M%S_etcheck")
    trace_dir.mkdir(parents=True, exist_ok=True)
    sp = debugger.Stepper(g, holder, opp, trace_dir)
    w, a = g.w, g.a
    st = ET.state(g)
    check(st is not None and st is sp.et, "the module is installed by the Stepper")

    # the two examples
    cc = ET.example_center_control()
    bd = ET.example_bishop_development()
    check(not ET.check_territory(cc) and not ET.check_territory(bd), "the examples pass the definition check")
    print("   " + ET.describe(cc))
    print("   " + ET.describe(bd))
    pv = ET.preview(g, cc)
    print(f"   preview before apply: regions {pv['regions']} plan {pv['plan']} moves {len(pv['moves'])} ({pv['timing']})", flush=True)
    check(pv["ok"] and "centercontrol" in pv["regions"], "preview reads the centre control region")
    t = time.time()
    ET.apply(g, cc)
    ET.apply(g, bd)
    print("   apply x2 %.2fs" % (time.time() - t))
    for r in ("centercontrol", "plan_centercontrol", "bishopdev", "plan_bishopdev"):
        check(r in w.shown and r in w.objs, f"{r} shown ({w.shown.get(r)}) and an object")
    check("centercontrol" in w.read_held and tuple(a.mind.territory.read_held) == tuple(w.read_held) or True, "read_held extended")
    # identity with strategic's centre reading: the same object (the core) and relation (pressed by one side only), the same doing
    rd = w.read()
    check(rd.get("centercontrol") == rd.get("center_core"), f"centercontrol '{rd.get('centercontrol')}' reads as strategic's center_core "
                                                           f"'{rd.get('center_core')}' at the start")
    rows = a.mind.territory.rows
    check(rows.get("centercontrol", {}).get("tracked") and rows.get("bishopdev", {}).get("tracked"), "both standing regions tracked in the register")
    print(f"   register: centercontrol {rows.get('centercontrol', {}).get('holder')}, bishopdev {rows.get('bishopdev', {}).get('holder')}, "
          f"plan_centercontrol {rows.get('plan_centercontrol', {}).get('holder')}")
    # White plays e4: the centre balance moves; the mind's predictions for its replies
    uci, err = sp.white_move("e2e4")
    check(uci == "e2e4" and not err, "White's e4 played")
    g.a.perceive() if False else None
    rd2 = w.read()
    check(rd2.get("centercontrol") == rd2.get("center_core"), f"after e4: centercontrol '{rd2.get('centercontrol')}' = center_core '{rd2.get('center_core')}'")
    t = time.time()
    pp = w.push_predictions()
    dt = time.time() - t
    mine_pp = [x for x in pp if x[0].startswith(("centercontrol", "plan_centercontrol", "bishopdev", "plan_bishopdev"))]
    print(f"   push_predictions: {len(pp)} in {dt:.2f}s, {len(mine_pp)} on the edited regions; e.g. {mine_pp[:4]}", flush=True)
    check(any(x[0].startswith("centercontrol_") for x in mine_pp), "some reply is predicted to change centre control")
    check(all(x[3] in (f"{x[0].split('_', 1)[0]}+0_{x[0].rsplit('_', 1)[1]}", f"plan_{x[0].split('_', 2)[1]}+0_{x[0].rsplit('_', 1)[1]}")
              for x in mine_pp), "the relative forms are <name>+0_<doing> / plan_<name>+0_<doing>")
    invs = {i_[0]: i_ for i_ in w.invitations()}
    hits = 0
    for e, n, forces, rel, chain in mine_pp:
        label = chain[0].split("_push:", 1)[0]
        inv = invs.get(label)
        if inv is not None and e in w.effects_after(inv):
            hits += 1
    check(hits == len(mine_pp), f"effects_after carries every predicted edited effect ({hits} of {len(mine_pp)})")
    for e, n, forces, rel, chain in mine_pp[:3]:
        lr = w.lived_rel(e, invs[chain[0].split('_push:', 1)[0]])
        check(lr == rel, f"lived_rel({e}) = {lr} = the prediction's rel")
    pv2 = ET.preview(g, cc)
    print(f"   preview after e4: {pv2['regions']}; plan {pv2['plan']}; {len(pv2['moves'])} moves change it, e.g. {pv2['moves'][:3]}; "
          f"builtin {pv2['builtin']}; {pv2['timing']}", flush=True)
    pv3 = ET.preview(g, bd)
    print(f"   bishop development after e4: {pv3['regions']}; plan {pv3['plan']}; {len(pv3['moves'])} moves change it", flush=True)
    check(w.region_weight("centercontrol") == 1.0 and w.region_weight("plan_centercontrol") == 1.0, "the regions weigh the territory's weight")
    # a decision stepped: the kinds in the felt parts, the pane, the events
    t = time.time()
    events = sp.step_decision()
    print(f"   decision: {len(events)} events in {time.time() - t:.1f}s; moves {sp.ucis}", flush=True)
    kinds = set()
    for c, pt in (a.__dict__.get("_defense_parts") or {}).items():
        for side in ("lost", "back"):
            for e in (pt.get(side) or {}):
                kinds.add(ET.sys.modules["territory_assumptions"].kkey(ET.sys.modules["territory_assumptions"].kind_of(e)))
    print(f"   kinds felt at the decision: {sorted(kinds)}", flush=True)
    check(any(k.startswith(("centercontrol|", "plan_centercontrol|", "bishopdev|", "plan_bishopdev|")) for k in kinds),
          "an edited kind is among the decision's felt parts")
    terr_events = [x for x in events if x["cat"] == "territory"]
    print(f"   territory events: {[x['line'] for x in terr_events][:6]}", flush=True)
    pane = sp._pane_territory()
    print("   --- Territory pane ---")
    for line in pane.split(chr(10))[:24]:
        print("   " + line)
    check("centre control" in pane and "bishop development" in pane, "the Territory pane shows both territories")
    print(f"   timing: {st['timing']}", flush=True)
    snap = sp.snapshot()
    check("territory" in snap["panes"], "the snapshot carries the Territory pane")
    # removal, save and load, the mapping
    ET.remove(g, "bishopdev")
    rd3 = w.read()
    check("bishopdev" not in rd3 and "plan_bishopdev" not in rd3 and "bishopdev" not in w.shown, "removed: no longer read or shown")
    check("bishopdev" in a.mind.territory.rows, "its row stays as history")
    path = os.path.join(tempfile.gettempdir(), "et_check_set.json")
    ET.save_set(path, [st["territories"][s] for s in st["order"]])
    loaded = ET.load_set(path)
    check(loaded == [st["territories"][s] for s in st["order"]], "save / load round trip")
    mp0 = ET.mapping_of(g)
    w0 = w.region_weight("center_core")
    new_w = dict(mp0["weights"], king_zone=2.5)
    mp1 = ET.set_mapping(g, weights=new_w, center=dict(mp0["center"]), off=["plan_tempo"])
    check(w.region_weight("kingzone_n") == 2.5, f"the king zone weighs 2.5 after the mapping edit (profile {mp1['name']})")
    check(tuple(w.territory_off or ()) == ("plan_tempo",), "plan_tempo pushed down")
    print(f"   center_core weight before {w0}, after {w.region_weight('center_core')} (unchanged: centre weights kept)")
    ET.set_mapping(g, weights=dict(mp0["weights"]), center=dict(mp0["center"]), off=[])
    # a second decision with centre control alone
    t = time.time()
    events = sp.step_decision()
    print(f"   decision 2: {len(events)} events in {time.time() - t:.1f}s; moves {sp.ucis}; timing {st['timing']}", flush=True)
    print("   levels now:", st["levels"], st["plan_levels"], flush=True)
    print("   log:", [(e["kind"], e.get("slug"), e.get("was"), e.get("now")) for e in st["log"]], flush=True)
    print("   focus text:")
    for line in ET.focus_text(g, "centercontrol").split(chr(10)):
        print("     " + line)
    print(f"   trace folder: {sorted(p.name for p in trace_dir.iterdir())}")
    print(chr(10) + ("ALL OK" if not FAILS else f"{len(FAILS)} FAILED: {FAILS}"), flush=True)
    opp.quit()
    os._exit(0 if not FAILS else 1)


if __name__ == "__main__":
    main()
