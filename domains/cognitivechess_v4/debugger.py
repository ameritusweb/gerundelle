"""A step-through debugger for the Gerundelle chess mind (cognitivechess_v4): the mind stepped slice by slice, its territory
assumptions, conflictions, conflations, contradictions and move assumptions read out at each step, in a window. The design and each
decision's source: DEBUGGER.md.

An instrument: it reads the modules' own records (territory_assumptions' st, confliction's cf, the meta layer, assume.py's agent
state) and writes nothing into the mind. The one wrapper is an outermost tick recorder keeping the slice's tournament record
(traces/judge_record.py's form). The mind is check_ta.py's build exactly: today's code, the app switches, trusted_effects, the
world's Rust readings with prefetch, territory_assumptions and confliction installed, the pure-Python mind (confliction is not on
the core). The opponent is Stockfish depth 6, or the move typed in the White-move box; the mind plays Black.

- Step slice: one tick of the mind (when it is White's turn, White's move is played instead).
- Step decision: White's move, then the mind's slices until its move lands.
- Run until: the next cue / lane win / ask / case / settled outcome / conflation / split / contradiction / mind move / game end,
  capped (a breakpoint that never fires stops).
- Panes: the decision's moves on offer (felt value, kind contributions); the territory assumptions (trust, challengeable, cued,
  told factor); the conflictions (pairs, favoured moves, trust per kind in the situation's half); the conflations (splits and
  their boundaries, unexplained records); the contradictions standing (a record both ways in the present reading with no boundary
  yet; lived against told); the move assumptions (assume.challenge_safety's record); the tournament's last slice; the event log,
  appended to this run's trace folder (debugger_traces/<start>/debug_log.txt).
Run: cd cognitivechess_v4; python -X utf8 debugger.py   (re-launches itself with PYTHONHASHSEED=0 unless set)"""
import os
import queue
import sys
import threading
import time
from pathlib import Path

if os.environ.get("PYTHONHASHSEED") != "0":   # (zodiac/hashseed.py's rule: a run's path must not follow the process hash seed)
    os.environ["PYTHONHASHSEED"] = "0"
    os.execv(sys.executable, [sys.executable] + sys.argv)

HERE = os.path.dirname(os.path.abspath(__file__))
TRACES = Path(HERE) / "debugger_traces"
NL = chr(10)
MAX_RUN = 400          # run-until's cap in slices
OPP_DEPTH = 6          # the opponent (s16/check_ta.py's)
FELT_EVENT_AT = 0.5    # a move's felt value moving more than this between slices is an event (DEBUGGER.md, my reading)
BID_EVENT_AT = 0.01    # a bid moving more than this is an event: the display's own resolution (D12, my reading)
KIND_COLOURS = ["#7fd18b", "#f0a35e", "#c39bff", "#6f9fd4", "#ff6b6b", "#e0c060", "#a8a0ff", "#6fd4c8", "#d46fb0", "#b0d46f"]


def setup():
    """The process as s16/check_ta.py sets it up: today's code, the page's modules, the play app's switches, the world's Rust
    readings (with prefetch). The mind stays pure Python: confliction runs there only."""
    os.environ["R0_FAST"] = "1"
    os.environ.pop("PYTHONPATH", None)
    if HERE not in sys.path:
        sys.path.insert(0, HERE)
    import r0
    r0.setup("today")
    sys.path.insert(0, os.path.join(r0.V2, "traces", "gf_new"))
    sys.path.append(os.path.join(r0.SITE, "app", "cognitivechess_v2"))
    sys.path.append(os.path.join(r0.ROOT, "cognitivechess_v3"))
    sys.path.insert(0, os.path.join(HERE, "..", "cognitivechess_v2"))
    import chess  # noqa: F401
    import web_chess  # noqa: F401
    import play_turn
    play_turn.switches()
    if os.environ.get("WORLD_CORE", "1") == "1":
        sys.path.insert(0, os.path.join(HERE, "core"))
        import world_core
        world_core.install(parts=("mate", "keys", "gains", "label", "prefetch"))


def new(seed, depth=12):
    """A fresh mind as check_ta.py builds one: r0.build today, the app switches, trusted_effects, territory_assumptions and
    confliction installed, the yield log (check_ta's wrapper, so the ask experiment's yield test is visible), and the outermost
    tick recorder. -> (web_chess.Game, holder with the last slice's record)"""
    import r0
    import match_server
    import territory_assumptions
    import confliction
    g = r0.build("today", int(seed), {}, human_white=True)
    match_server.app_switches(g)
    g.a.trusted_effects = True
    if os.environ.get("CONFLICT_MITIGATION"):
        g.a.mind.p.conflict_mitigation = None if os.environ["CONFLICT_MITIGATION"] == "None" else float(os.environ["CONFLICT_MITIGATION"])
    st = territory_assumptions.install(g, depth=depth)
    confliction.install(g, compromise=os.environ.get("COMPROMISE") == "1")
    _o_yields = g.a.yields

    def _yields(step, invs, margin=None, _o=_o_yields):   # (s16/check_ta.py's wrapper: what the ask experiment met at the yield test)
        out = _o(step, invs, margin)
        if str(step).startswith(("ask_push:territory:", "ask_push:confliction:")):
            stk = g.a.stakes(invs) or {}
            felt = (g.a.mind.__dict__.get("anti_defense") or {}) if g.a.mind.p.yield_by_felt else {}
            st.setdefault("yield_log", []).append(dict(t=g.a.mind.t, step=str(step)[:70],
                                                       max_stakes=round(max(stk.values(), default=0.0), 3),
                                                       max_felt=round(max(felt.values(), default=0.0), 3) if felt else None,
                                                       mine_felt=round(felt.get(step, 0.0), 3) if felt else None,
                                                       margin=margin if margin is not None else g.a.mind.p.experimentation,
                                                       yielded=bool(out)))
        return out
    g.a.yields = _yields
    holder = {"last": None}   # the slice's (choice, record), kept here and never on the agent (the agent is pickled whole by save_mind)
    o_tick = g.a.tick

    def tick(force=None):
        choice, rec = o_tick(force)
        holder["last"] = (choice, rec)
        return choice, rec
    g.a.tick = tick
    return g, holder


# ---- the modules' forms, mirrored read-only (DEBUGGER.md D5: they are closures in the modules; st is pickled with a saved mind,
# so they are re-stated here, each in its module's exact form, and nothing is added to st) ------------------------------------------

def ta_leaf(st, x, facts):   # territory_assumptions.reading
    sp = st["splits"]
    while x in sp:
        x = sp[x]["yes"] if sp[x]["tag"] in facts else sp[x]["no"]
    return x


def ta_told_counts(st, kk, facts):   # territory_assumptions.told_counts
    hs = st["cases"].get(kk) or []
    if not hs:
        return 0.0, 0.0
    x = ta_leaf(st, kk, facts)
    hx = [h for h in hs if ta_leaf(st, kk, h[1]) == x]
    return sum(h[3] for h in hx if h[2] > 0), sum(h[3] for h in hx if h[2] < 0)


def ta_lived(a):
    import territory_assumptions as TA
    rec = a.__dict__.get("kind_validity" if TA.RECORD == "validity" else "effect_record") or {}
    return {TA.kkey(k): tuple(v) for k, v in rec.items()}


def ta_trust(a, st, kk, facts):   # territory_assumptions.trust
    h, b = ta_lived(a).get(kk, (0, 0))
    v, i = ta_told_counts(st, kk, facts)
    return (h + v + 1.0) / (h + b + v + i + 2.0)


def ta_factor(st, kk, facts):   # territory_assumptions.factor
    v, i = ta_told_counts(st, kk, facts)
    return 1.0 if v + i <= 0 else 2.0 * (v + 1.0) / (v + i + 2.0)


def contributions(a):   # confliction.contributions
    import territory_assumptions as TA
    out = {}
    for c, pt in (a.__dict__.get("_defense_parts") or {}).items():
        d = {}
        for e, v in (pt.get("back") or {}).items():
            d[TA.kind_of(e)] = d.get(TA.kind_of(e), 0.0) + v
        for e, v in (pt.get("lost") or {}).items():
            d[TA.kind_of(e)] = d.get(TA.kind_of(e), 0.0) - v
        out[c] = d
    return out


def tops(contrib):   # confliction.tops
    best = {}
    for c in sorted(contrib):
        for k, v in contrib[c].items():
            if v > 1e-9 and (k not in best or v > best[k][1]):
                best[k] = (c, v)
    return {k: c for k, (c, v) in best.items()}


def pairs_now(a, last_rec, in_play=False):   # confliction.pairs_now
    import confliction as CF
    top = tops(contributions(a))
    ks = sorted(top, key=CF.kid)
    pairs = {CF.pair_id(x, y): (x, y) for i, x in enumerate(ks) for y in ks[i + 1:] if top[x] != top[y]}
    if not in_play:
        return pairs, top
    lv = ((last_rec or {}).get("levels") or [{}])[-1]
    leading = [i for i in lv.get("winners", []) if "_push:" in str(i) and not str(i).startswith(("sov:", "exp:", "meta:", "ask_push:", "commit_push:"))]
    lead = {str(i).split("|")[0] for i in leading}
    if not lead:
        return {}, top
    mine = {k for k, c in top.items() if c in lead}
    return {c: (x, y) for c, (x, y) in pairs.items() if (x in mine) != (y in mine)}, top


def cf_counts(meta, cf, pair, k, facts):   # confliction.counts
    import confliction as CF
    half = meta.reading_in(pair, facts)
    paid = failed = 0.0
    raw_paid = raw_failed = 0
    told_ticks = cf.get("told_ticks") or set()
    for t_, _, mode in meta.modes.get(half, []):
        wgt = meta_credulity(meta) if (pair, t_) in told_ticks else 1.0
        if f"paid:{CF.kid(k)}" in mode:
            paid += wgt
            raw_paid += 1
        if f"failed:{CF.kid(k)}" in mode:
            failed += wgt
            raw_failed += 1
    return paid, failed, raw_paid, raw_failed, half


_P = {"p": None}


def meta_credulity(meta):
    return _P["p"].credulity if _P["p"] is not None else 0.5


def uci_of_pushes(w):
    from sov_agent import inv_id
    return {inv_id(i_): str(i_[0]).split(" ", 1)[1] for i_ in w.invitations() if i_[0] not in ("commit", "ask") and " " in str(i_[0])}


class _BidLog(list):
    """The mind's _bid_log as a live seam: levels_of appends each bid's terms the moment it is computed, and the append hands the
    entry to the stepper, so a changed bid is a step at its own moment inside the tournament (D12; the user, 2026-12-03: it only
    made 7 steps when it should have been 2000 — the changes were being lumped at the slice's end instead of stepped as they happen)."""

    def __init__(self, stepper):
        super().__init__()
        self.stepper = stepper

    def append(self, entry):
        super().append(entry)
        try:
            self.stepper._on_bid(entry)
        except Exception:   # the instrument must never break the mind's tick; its own fault is surfaced as an event, not hidden
            import traceback
            self.stepper._bid_errors.append(traceback.format_exc())


# ---- the stepper (headless: the window and debugger_check.py both drive it) --------------------------------------------------------

class Stepper:
    def __init__(self, g, holder, opp, trace_dir):
        import territory_assumptions as TA
        self.g, self.holder, self.opp = g, holder, opp
        self.a, self.w, self.mind = g.a, g.w, g.a.mind
        _P["p"] = self.mind.p
        self.st = self.a.__dict__["territory_assumptions"]
        self.cf = self.a.__dict__["confliction"]
        import edited_territory as ET   # the territory and gerund editor's world module (DEBUGGER.md, "The territory and gerund editor")
        self.et = ET.install(g)
        self.et["trace_dir"] = str(trace_dir)
        self.meta = self.mind.meta
        self.threshold = self.mind.p.open_mindedness / (1.0 + self.mind.p.open_mindedness)
        self.record_name = TA.RECORD
        self.trace_dir = trace_dir
        self.ucis = []
        self.kind_colour = {}
        self.last_offers = {}   # the last non-empty push -> uci map: after a move lands the offers are empty until the next decision
        self.prev_felt = None   # last slice's felt values and parts, for the why of a felt change (DEBUGGER.md D10)
        self.felt_changes = 0
        self.bid_log = self.mind.__dict__["_bid_log"] = _BidLog(self)   # the mind's own trace hook (molecules.py levels_of): each
        self.prev_bids = {}     # (level, molecule) -> the terms last tick       bid's terms, appended AS the tournament computes it,
        self.cur_bids = {}      # this tick's, built append by append            so each changed bid is a step at its own moment (D12)
        self.sup_log = self.mind.__dict__["_support_log"] = []   # the support sources hook (molecules.py support, 2026-12-03): each
        self.prev_support = {}  # level -> molecule -> {(kind, source): amount}    want, anti-want, felt press and constraint by name (D14)
        self.cur_support = {}
        self._sup_mark = 0
        self._sup_level = None
        self.bid_filter = ""    # substring filter on the molecules whose bid changes become steps ("" = every one)
        self.bid_changes = 0
        self._tick_events = []  # bid events made mid-tick with micro off, returned at the slice's end
        self._bid_errors = []
        self.seen_cues = set()  # subjects already cued this decision: a re-cue of the same subject is not a new event (D11)
        self.seam_sig = {}      # each seam's last content signature: an unchanged seam does not pause again (D11)
        self.micro = False          # pause inside the slice at each seam (DEBUGGER.md D8)
        self.on_pause = None        # called at a seam with (name, detail, lines, snapshot); the gate then waits for the next step
        self.gate = threading.Event()
        self.pause_in_tick = 0.0
        self._install_seams()
        self.marks = self._marks()

    # ---- micro-stepping: the mind's thread pauses at the modules' own seams inside the tick (DEBUGGER.md D8) --------------------
    def _install_seams(self):
        """Pause points at the wrapper seams the modules already use: the serve that pays the concepts, the ask experiment's yield
        test, the tool asked and its told answer, and defense_now's factor adjustments. Each shows the events since the last seam.
        Pass-through when micro is off; nothing is changed in any value. The outermost tick wrapper subtracts the paused time from
        the module's slice-rate record (st tick_seconds), which times the tick by wall clock: without the correction, pausing would
        change what an ask costs the mind."""
        a, terr, tool = self.a, self.mind.territory, self.a.tool
        o_serve = terr.serve

        def serve():
            out = o_serve()
            if out is not None and self.micro:
                mods = {str(c): v[0] for c, v in out.items()
                        if str(c).startswith(("territory:", "confliction:")) and isinstance(v, tuple) and len(v) == 2}
                sig = frozenset((c, round(p, 2)) for c, p in mods.items())
                if sig != self.seam_sig.get("serve"):   # unchanged pay is not a new event (D11)
                    self.seam_sig["serve"] = sig
                    top = (f"; the most paid: {max(mods, key=mods.get)[:52]} {max(mods.values()):.2f}" if mods else "")
                    paid = sorted(mods.items(), key=lambda kv: -kv[1])[:8]
                    focus = NL.join(["what the open ownership slots pay the assumption and pair concepts now",
                                     "(a concept with no pay is dropped by the register; the pay is the regions at stake):"]
                                    + [f"  {c:58} {p:6.2f}" for c, p in paid])
                    self._seam("serve", f"the open slots pay {len(mods)} assumption/pair concepts{top}", focus)
            return out
        terr.serve = serve
        o_yields = a.yields

        def yields(step, invs, margin=None):
            out = o_yields(step, invs, margin)
            if self.micro and str(step).startswith(("ask_push:territory:", "ask_push:confliction:")):
                y = (self.st.get("yield_log") or [{}])[-1]
                focus = NL.join([f"the ask experiment: {str(step)[:80]}",
                                 f"its own felt value: {y.get('mine_felt')}; the board's highest stake: "
                                 f"{y.get('max_felt') if y.get('max_felt') is not None else y.get('max_stakes')}",
                                 f"the margin it yields by: conflict_mitigation {y.get('margin')}",
                                 "yielded: the board's stakes outweigh resolving the conflict this slice" if out
                                 else "goes ahead: the mind sets this much territory aside to resolve its own understanding"])
                self._seam("yield test", f"{str(step)[:60]}: " + ("yielded to the board's stakes" if out else "goes ahead"), focus)
            return out
        a.yields = yields
        o_ask = tool.ask

        def ask(c):
            mine = isinstance(c, str) and c.startswith(("territory:", "confliction:"))
            if self.micro and mine:
                self._seam("ask", f"about to ask the tool about {c}", self._subject_focus(c))
            res = o_ask(c)
            if self.micro and mine:
                told = res[0] if isinstance(res, tuple) else res
                self._seam("told", f"the tool's answer on {c}: {str(told)[:90] or 'nothing (cannot tell)'}",
                           self._subject_focus(c))
            return res
        tool.ask = ask
        o_dn = a.defense_now

        def defense_now(invs):
            out = o_dn(invs)
            if self.micro:
                parts = a.__dict__.get("_defense_parts") or {}
                adj = [(c, pt.get("assumed"), pt.get("conflicted")) for c, pt in parts.items()
                       if pt.get("assumed") or pt.get("conflicted")]
                sig = frozenset((str(c), round(x or 0, 2), round(y or 0, 2)) for c, x, y in adj)
                if adj and sig != self.seam_sig.get("defense_now"):   # the same adjustments again are not a new event (D11)
                    self.seam_sig["defense_now"] = sig
                    uci, _ = self.offers()
                    adj.sort(key=lambda x: -(abs(x[1] or 0) + abs(x[2] or 0)))
                    focus = NL.join(["where the told verdicts act: each kind's felt effects scaled by its told factor,",
                                     "the move's felt value moving with it (assumed: a kind's factor; conflicted: a pair's):"]
                                    + [f"  {uci.get(c, str(c)[:40]):40} assumed {x or 0:+.2f}  conflicted {y or 0:+.2f}"
                                       for c, x, y in adj[:8]])
                    self._seam("defense_now", f"the told factors acted on {len(adj)} pushes "
                               f"(largest {max((abs(x or 0) + abs(y or 0) for _, x, y in adj)):.2f})", focus)
            return out
        a.defense_now = defense_now
        o_tick = a.tick

        def tick(force=None):
            self.pause_in_tick = 0.0
            n0 = len(self.st.get("tick_seconds") or ())
            out = o_tick(force)
            rs = self.st.get("tick_seconds")
            if self.pause_in_tick > 0 and rs and len(rs) > n0:   # the module timed this tick: take the instrument's pauses back out
                rs[-1] = max(1e-6, rs[-1] - self.pause_in_tick)
                self.st["slice_seconds"] = sum(rs) / len(rs)
            if self.cur_bids:   # this tick's bids become the reference for the next (D12)
                self.prev_bids = self.cur_bids
                self.cur_bids = {}
            del self.bid_log[:]
            if self.cur_support:
                self.prev_support = self.cur_support
                self.cur_support = {}
            del self.sup_log[:]
            self._sup_mark, self._sup_level = 0, None
            return out
        a.tick = tick

    def _seam(self, name, detail, focus=""):
        events = self._diff()
        events.append(dict(cat="seam", line=f"t{self.mind.t} · paused at {name}: {detail}", focus=focus))
        self._hold(name, detail, events, self.snapshot(paused=f"{name}: {detail}"))

    def _hold(self, name, detail, events, snap):
        """The pause itself: the mind's thread waits at the gate until the next step; the wait is taken back out of the
        slice-rate record by the tick wrapper."""
        self._log(events)
        t0 = time.time()
        self.gate.clear()   # (before on_pause: a continue arriving at once must not be swallowed by the clear)
        if self.on_pause is not None:
            self.on_pause(name, detail, events, snap)
        self.gate.wait()
        self.pause_in_tick += time.time() - t0

    # ---- the focus of one event: the state that event is about, read as the event happens (the user, 2026-12-03) ----------------
    def _subject_focus(self, c):
        import territory_assumptions as TA
        import confliction as CF
        if str(c).startswith("confliction:"):
            return self._pair_focus(c)
        if str(c).startswith("territory:"):
            return self._kind_focus(TA.kkey(TA.kind_of_concept(c)))
        return ""

    def _kind_focus(self, kk):
        import territory_assumptions as TA
        facts = frozenset(self.a.facts_now())
        h, b = ta_lived(self.a).get(kk, (0, 0))
        v, i = ta_told_counts(self.st, kk, facts)
        tr = (h + v + 1.0) / (h + b + v + i + 2.0)
        f = 1.0 if v + i <= 0 else 2.0 * (v + 1.0) / (v + i + 2.0)
        leaf = ta_leaf(self.st, kk, facts)
        at_stake = set()
        for c_, pt in (self.a.__dict__.get("_defense_parts") or {}).items():
            for side in ("lost", "back"):
                for e in (pt.get(side) or {}):
                    if TA.kkey(TA.kind_of(e)) == kk:
                        at_stake.add(str(self.a.owner_of(e)))
        uci, _ = self.offers()
        top = tops(contributions(self.a))
        fav = next((uci.get(c_) for k_, c_ in top.items() if TA.kkey(k_) == kk), None)
        return NL.join([f"the assumption: counting '{kk}' as territory, at the weight it is felt",
                        f"lived record ({self.record_name}): {h} held / {b} broken",
                        f"told cases read here: {v:.1f} valid / {i:.1f} invalid, at credulity"
                        + (f", through the split '{leaf}'" if leaf != kk else " (no split yet)"),
                        f"trust {tr:.2f} against the threshold {self.threshold:.2f}: "
                        + ("challengeable" if tr <= self.threshold else "not challengeable now"),
                        f"its told factor in defense_now here: x{f:.2f}",
                        f"at stake now in: {', '.join(sorted(at_stake)[:6]) or '(nothing on offer)'}",
                        f"the move it favours most now: {fav or '(none)'}"])

    def _pair_focus(self, pair):
        import confliction as CF
        import territory_assumptions as TA
        try:
            A, B = CF.kinds_of_pair(pair)
        except ValueError:
            return ""
        facts = frozenset(self.a.facts_now())
        uci, _ = self.offers()
        top = tops(contributions(self.a))
        out = [f"the pair in conflict: {pair.split(':', 1)[1]} (their favoured moves differ)"]
        for K in (A, B):
            paid, failed, rp, rf, half = cf_counts(self.meta, self.cf, pair, K, facts)
            tr = (paid + 1.0) / (paid + failed + 2.0)
            out.append(f"  {CF.kid(K):24} favours {uci.get(top.get(K), '?'):6} trust here {tr:.2f} ({rp} paid, {rf} failed)")
        if pair in self.meta.splits:
            out.append(f"  split on '{self.meta.splits[pair]['tag']}' (the situational priority, the mind's own finding)")
        elif pair in self.meta.unexplained:
            out.append("  conflated, no boundary found: it stands unexplained")
        elif f"meta:conflated:{pair}" in self.meta.watch:
            out.append("  conflated: its record goes both ways; the meta lane can split it")
        return NL.join(out)

    def _move_focus(self, uci_s):
        import territory_assumptions as TA
        uci, _ = self.offers()
        inv = next((c for c, u in uci.items() if u == uci_s), None)
        felt = (self.mind.__dict__.get("anti_defense") or {}).get(inv)
        d = contributions(self.a).get(inv) or {}
        parts = sorted(d.items(), key=lambda kv: -abs(kv[1]))[:8]
        top = tops(contributions(self.a))
        mine = sorted(TA.kkey(k) for k, c in top.items() if c == inv)
        others = sorted(TA.kkey(k) for k, c in top.items() if c != inv)
        return NL.join([f"the move made: {uci_s}" + (f", felt value {felt:+.2f}" if felt is not None else ""),
                        "its felt parts by kind: " + (", ".join(f"{TA.kkey(k)} {v:+.2f}" for k, v in parts) or "(none recorded)"),
                        f"kinds that favoured it: {', '.join(mine) or '(none)'}",
                        f"kinds that favoured another move: {', '.join(others) or '(none)'}"
                        + (" — their pairs with the followed kinds settle once the reply has come" if mine and others else "")])

    # ---- stepping ------------------------------------------------------------------------------------------------------------
    def board(self):
        import chess
        return chess.Board(self.w.board.to_fen())

    def offers(self):
        """The push -> uci map of the moves on offer, or the last decision's once a move has landed. -> (map, live)"""
        m = uci_of_pushes(self.w)
        return (m, True) if m else (dict(self.last_offers), False)

    def white_move(self, uci=None):
        import chess
        import chess.engine
        b = self.board()
        if uci:
            try:
                mv = chess.Move.from_uci(uci)
            except ValueError:
                return None, f"'{uci}' is not a move"
            if mv not in b.legal_moves:
                return None, f"{uci} is not legal here"
        else:
            mv = self.opp.play(b, chess.engine.Limit(depth=OPP_DEPTH)).move
        self.g.human(mv.uci())
        self.ucis.append(mv.uci())
        return mv.uci(), None

    def step_slice(self, white_uci=None):
        """One step: White's move when it is White's turn, else one tick of the mind. -> (events, 'white'|'mind'|None)"""
        import chess
        b0 = self.board()
        if b0.is_game_over():
            return [dict(cat="info", line="the game is over (New game, or New mind)", focus="")], None
        if b0.turn != self.g.me:
            uci, err = self.white_move(white_uci)
            if err:
                return [dict(cat="info", line=err, focus="")], None
            events = [dict(cat="white_move", line=f"White plays {uci}" + (" (typed)" if white_uci else f" (Stockfish depth {OPP_DEPTH})"),
                           focus="")]
            self._log(events)
            self.seen_cues.clear()   # a new position: its cues are new events again (D11)
            self.seam_sig.clear()
            return events, "white"
        m_ = uci_of_pushes(self.w)
        if m_:
            self.last_offers = m_
        del self._tick_events[:]
        self.g.think()
        events = self._tick_events + self._diff()   # the bid changes stepped or logged as they happened (D12), then the records' diffs
        self._tick_events = []
        if self._bid_errors:
            events.append(dict(cat="error", line="the bid seam errored (an instrument bug; the mind's tick was unaffected)",
                               focus=self._bid_errors[0]))
            del self._bid_errors[:]
        b1 = self.board()
        moved = b1.board_fen() != b0.board_fen()
        cur = self._felt_state()
        if not moved and self.prev_felt is not None:   # the same position thought on: why each move's felt value moved (D10)
            events += self._felt_events(self.prev_felt, cur)
        self.prev_felt = None if moved else cur   # across a move the offers are new pushes: nothing to compare
        if moved:
            mv = next((m.uci() for m in b0.legal_moves if (lambda c: (c.push(m), c.board_fen() == b1.board_fen())[1])(b0.copy())), "?")
            focus = self._move_focus(mv)
            self.ucis.append(mv)
            events.append(dict(cat="mind_move", line=f"t{self.mind.t}: the mind plays {mv}", focus=focus))
        self._log(events)
        return events, ("mind" if moved else None)

    # ---- every bid change is an event (the user, 2026-12-03: every line of code or SOV change that changes a bid deserves a
    # step; D12). The mind's own _bid_log hook gives each bid's terms per molecule per level; a change against the same molecule's
    # bid last tick, or against the level below this tick, is one step, the term that moved it named. ---------------------------
    BID_TERMS = ("activation (what the SOV and the slots pay it)", "binding score (what it bound to)", "tension",
                 "forward (expected surprise reduction)", "support (wants, anti-wants, the felt press)")

    def _drain_support(self, L):
        """The support entries appended since the last level belong to this level (support runs before the level's bids):
        aggregated per molecule per named source, raw amounts scaled as support_all's return scales them."""
        if L == self._sup_level:
            return
        seg = self.sup_log[self._sup_mark:]
        self._sup_mark = len(self.sup_log)
        self._sup_level = L
        wT = self.mind.p.w_support * self.mind.p.T
        agg = {}
        for mid, kind, src, amt in seg:
            if kind.endswith("_raw"):
                kind, amt = kind[:-4], amt * wT
            d = agg.setdefault(mid, {})
            d[(kind, src)] = d.get((kind, src), 0.0) + amt
        self.cur_support[L] = agg

    SOURCE_NAMES = dict(felt_press="the register's felt press", anti_threat="an anti-want's threat press", want="a want",
                        counted_pull="the counts' pull", plan_step="the held want's plan", setup="a move it sets up",
                        constraint="a constraint bound to it", force="a side's force", context="the situation's co-occurrence")

    def _support_sources(self, L, mid, ref_level=None, prev_tick=False):
        now = (self.cur_support.get(L) or {}).get(mid, {})
        ref = ((self.prev_support.get(L) or {}).get(mid, {}) if prev_tick else
               (self.cur_support.get(ref_level) or {}).get(mid, {}) if ref_level is not None else {})
        lines, arrows = [], []
        felt_short = None
        for key in sorted(set(now) | set(ref), key=lambda k: -abs(now.get(k, 0.0))):
            kind, src = key
            v, r = now.get(key, 0.0), ref.get(key, 0.0)
            if kind == "felt_press" and felt_short is None:
                felt_short = self._felt_account(mid.split("|")[0])[1]   # the regions behind the press, on the arrow itself (D15)
            name = ((f"{str(src)[:30]} ({felt_short[:60]})" if felt_short else str(src)[:52]) if kind == "felt_press"
                    else f"{self.SOURCE_NAMES.get(kind, kind)}: {str(src)[:46]}")
            arrows.append((name, v, v - r))
            if abs(v - r) > 0.005:
                lines.append(f"    {name}  {r:+.2f} -> {v:+.2f}")
            elif abs(v) > 0.005:
                lines.append(f"    {name}  {v:+.2f} (unchanged)")
        return lines, arrows

    def _felt_account(self, c):
        """Why the register's press on this push is what it is, and why it moved: the felt value's named effects (kind and region),
        their change since the last slice, and — when the push's own felt barely moved — the comparison field (the press is the felt
        value z-scored among the moves on offer, so it moves when the other moves' felts move). -> (lines, short)"""
        import territory_assumptions as TA
        prev = self.prev_felt or {}
        pf = (prev.get("felt") or {}).get(c)
        cf_ = (self.mind.__dict__.get("anti_defense") or {}).get(c)
        pt = (self.a.__dict__.get("_defense_parts") or {}).get(c) or {}
        cl, cb = dict(pt.get("lost") or {}), dict(pt.get("back") or {})
        parts_now = sorted([(e, v) for e, v in cb.items()] + [(e, -v) for e, v in cl.items()], key=lambda kv: -abs(kv[1]))
        short = ", ".join(f"{TA.kkey(TA.kind_of(e))[:16]} {('on ' + str(self.a.owner_of(e)))[:22]} {v:+.1f}" for e, v in parts_now[:3])
        lines = []
        if cf_ is None:
            return lines, short
        n_offers = len(self.mind.__dict__.get("anti_defense") or {})
        if pf is None:
            lines.append(f"      its felt value {cf_:+.2f}, z-scored among the {n_offers} options on offer, x aversion "
                         f"{self.mind.p.aversion}: " + (short or "(no felt parts)"))
            return lines, short
        pl, pb = prev.get("parts", {}).get(c, ({}, {}, 0.0, 0.0))[:2]
        contrib = {}
        for e in set(pb) | set(cb):
            v = cb.get(e, 0.0) - pb.get(e, 0.0)
            if abs(v) > 1e-9:
                contrib[e] = contrib.get(e, 0.0) + v
        for e in set(pl) | set(cl):
            v = cl.get(e, 0.0) - pl.get(e, 0.0)
            if abs(v) > 1e-9:
                contrib[e] = contrib.get(e, 0.0) - v
        if abs(cf_ - pf) > 0.2:
            lines.append(f"      because its felt value moved {pf:+.2f} -> {cf_:+.2f}:")
            for e, v in sorted(contrib.items(), key=lambda kv: -abs(kv[1]))[:4]:
                lines.append(f"        {v:+6.2f}  {TA.kkey(TA.kind_of(e))} on {self.a.owner_of(e)}")
        else:
            lines.append(f"      its own felt value barely moved ({pf:+.2f} -> {cf_:+.2f}): the press moved because the other "
                         f"moves' felt values did (the press is the felt value z-scored among the {n_offers} options on offer)")
        lines.append(f"      felt now: {short}" if short else "      (no felt parts now)")
        return lines, short

    def _on_bid(self, entry):
        """One bid, the moment levels_of computed it: changed against last tick or the level below, it is a step here and now."""
        (_t, L, mid, act, s, tens, fwd, sup, bid, b) = entry
        now = (act, s, tens, fwd, sup, bid, str(b)[:70])
        self._drain_support(L)
        was = self.prev_bids.get((L, mid))
        below = self.cur_bids.get((L - 1, mid)) if L > 0 else None
        self.cur_bids[(L, mid)] = now
        changes = ([(was, "since the last slice")] if was is not None and abs(now[5] - was[5]) > BID_EVENT_AT else []) + \
                  ([(below, f"from level {L - 1} to level {L}")] if below is not None and abs(now[5] - below[5]) > BID_EVENT_AT else [])
        if not changes:
            return
        base = mid.split("|")[0]
        label = self.last_offers.get(base) or base[:60]
        if self.bid_filter and self.bid_filter not in label and self.bid_filter not in mid:
            return
        felt = (self.mind.__dict__.get("anti_defense") or {}).get(base)
        events = []
        for ref, when in changes:
            self.bid_changes += 1
            d = now[5] - ref[5]
            prev_tick = when == "since the last slice"
            src_lines, src_arrows = self._support_sources(L, mid, ref_level=None if prev_tick else L - 1, prev_tick=prev_tick)
            lines = [f"{label} (level {L}): bid {ref[5]:+.2f} -> {now[5]:+.2f} ({d:+.2f}) {when}, term by term:"]
            felt_lines, felt_short = ([], "")
            for i, nm in enumerate(self.BID_TERMS):
                if abs(now[i] - ref[i]) > 0.005:
                    lines.append(f"  {nm}: {ref[i]:+.2f} -> {now[i]:+.2f}")
                    if i == 4 and src_lines:   # support, by its named sources (the hook's entries)
                        lines += src_lines
                        if any(k == "felt_press" for k, _ in ((key[0], key[1]) for key in
                                                              (self.cur_support.get(L) or {}).get(mid, {}))):
                            felt_lines, felt_short = self._felt_account(base)   # the press explained by its regions (D15)
                            lines += felt_lines
            if now[6] != ref[6]:
                lines.append(f"  bound: {ref[6]} -> {now[6]}")
            S_ = self.mind.S.get(mid, 0.0)
            n_after = sum((self.mind.after.get(mid) or {}).values())
            lines.append(f"  forward {now[3]:+.2f} = w_pred x (surprise still attached {S_:.2f} + what following it would still "
                         f"teach, 1/(1+{n_after:.0f} observations))")
            if felt is not None:
                lines.append(f"  (its felt value now {felt:+.2f}: the register's press enters through support)")
            lines.append("the bid: activation x (1 + binding score) + tension + forward + support")
            # the explanation drawn (D13/D14): the molecule with the named forces acting on it, each an arrow with its
            # value now and its change; activation x (1 + binding), tension and forward are arrows beside the sources
            actb_ref = ref[5] - ref[2] - ref[3] - ref[4]
            actb_now = now[5] - now[2] - now[3] - now[4]
            arrows = [(f"activation {now[0]:.2f} x (1 + binding {max(now[1], 0.0):.2f})" + (f", bound to {now[6][:36]}" if "partner" in now[6] else ""),
                       actb_now, actb_now - actb_ref),
                      ("tension", now[2], now[2] - ref[2]),
                      (f"forward (surprise {S_:.2f}, {n_after:.0f} seen after)", now[3], now[3] - ref[3])] + src_arrows
            unattr = now[4] - sum(v for _, v, _ in src_arrows)
            if abs(unattr) > 0.05:
                arrows.append(("support not in the named sources", unattr, 0.0))
            viz = dict(mode="forces", title=f"{label} (level {L}) {when}", center=label[:26],
                       bid_was=ref[5], bid_now=now[5], arrows=arrows,
                       uci=(label if len(label) in (4, 5) and label[0] in "abcdefgh" and label[1] in "12345678" else None))
            events.append(dict(cat="bid", line=f"t{self.mind.t}: the bid of {label} (level {L}) moved {d:+.2f} {when}",
                               focus=NL.join(lines), viz=viz))
        if self.micro:   # a step at the bid's own moment: the tournament waits here (no snapshot: the panes keep their state)
            self._hold("bid", events[0]["line"], events, None)
        else:
            self._log(events)
            self._tick_events += events

    # ---- why a felt value moved: the parts diffed between slices (DEBUGGER.md D10) ----------------------------------------------
    def _felt_state(self):
        parts = {}
        for c, pt in (self.a.__dict__.get("_defense_parts") or {}).items():
            parts[c] = (dict(pt.get("lost") or {}), dict(pt.get("back") or {}),
                        float(pt.get("assumed") or 0.0), float(pt.get("conflicted") or 0.0))
        return dict(felt=dict(self.mind.__dict__.get("anti_defense") or {}), parts=parts,
                    breaks=dict(self.a.__dict__.get("assumption_breaks") or {}))

    def _felt_events(self, prev, cur):
        import territory_assumptions as TA
        uci, _ = self.offers()
        out = []
        deltas = sorted(((c, cur["felt"][c] - prev["felt"][c]) for c in cur["felt"]
                         if c in prev["felt"] and abs(cur["felt"][c] - prev["felt"][c]) > FELT_EVENT_AT),
                        key=lambda x: -abs(x[1]))
        for c, d in deltas[:3]:
            self.felt_changes += 1
            pl, pb, pa, pc_ = prev["parts"].get(c, ({}, {}, 0.0, 0.0))
            cl, cb, ca, cc_ = cur["parts"].get(c, ({}, {}, 0.0, 0.0))
            contrib = {}   # effect -> its contribution to the delta: regains up, losses down
            for e in set(pb) | set(cb):
                v = cb.get(e, 0.0) - pb.get(e, 0.0)
                if abs(v) > 1e-9:
                    contrib[e] = contrib.get(e, 0.0) + v
            for e in set(pl) | set(cl):
                v = cl.get(e, 0.0) - pl.get(e, 0.0)
                if abs(v) > 1e-9:
                    contrib[e] = contrib.get(e, 0.0) - v
            lines = []
            for e, v in sorted(contrib.items(), key=lambda kv: -abs(kv[1]))[:8]:
                gone = e not in cb and e not in cl
                new = e not in pb and e not in pl
                what = "a new felt effect" if new else "a felt effect gone" if gone else "its weight moved"
                side = "regain" if (e in cb or e in pb) else "loss"
                lines.append(f"  {v:+6.2f}  {TA.kkey(TA.kind_of(e))} {side} on {self.a.owner_of(e)} ({what})")
            if abs(ca - pa) > 1e-9:   # informational: the parts are stored after the factors act, so this is inside the lines above
                lines.append(f"   (of the above, {ca - pa:+.2f} came from the kinds' told factors: assumed {pa:+.2f} -> {ca:+.2f})")
            if abs(cc_ - pc_) > 1e-9:
                lines.append(f"   (of the above, {cc_ - pc_:+.2f} came from the pairs' trust: conflicted {pc_:+.2f} -> {cc_:+.2f})")
            bk = (cur["breaks"].get(c, 0.0) - prev["breaks"].get(c, 0.0)) * (self.mind.p.credulity or 0.5)
            if abs(bk) > 1e-9:
                lines.append(f"  {bk:+6.2f}  an assumption break " + ("appeared" if cur["breaks"].get(c) else "was removed")
                             + " (assume.challenge_safety's told loss, felt at credulity)")
            explained = sum(contrib.values()) + bk
            rest = d - explained
            if abs(rest) > 0.05:
                lines.append(f"  {rest:+6.2f}  outside the felt parts (the register's trust, support, phases): not attributed")
            u = uci.get(c, str(c)[:24])
            steps = [(f"{TA.kkey(TA.kind_of(e))[:18]}", v) for e, v in sorted(contrib.items(), key=lambda kv: -abs(kv[1]))[:6]]
            left = sum(contrib.values()) - sum(v for _, v in steps)
            if abs(left) > 0.05:
                steps.append(("other effects", left))
            if abs(bk) > 1e-9:
                steps.append(("assumption break", bk))
            if abs(rest) > 0.05:
                steps.append(("unattributed", rest))
            viz = dict(title=f"felt value of {u} since the last slice", start=prev["felt"][c], end=cur["felt"][c], steps=steps,
                       start_label="felt was", end_label="felt now",
                       uci=(u if len(u) in (4, 5) and u[0] in "abcdefgh" else None))
            out.append(dict(cat="felt_change",
                            line=f"t{self.mind.t}: the felt value of {u} moved {d:+.2f} ({prev['felt'][c]:+.2f} -> {cur['felt'][c]:+.2f})",
                            focus=NL.join([f"{u}: felt {prev['felt'][c]:+.2f} -> {cur['felt'][c]:+.2f} ({d:+.2f}) since the last slice,",
                                           "accounted for by (regains raise it, losses lower it):"] + lines), viz=viz))
        return out

    def step_decision(self, white_uci=None, progress=None):
        import web_chess
        all_events = []
        for i in range(web_chess.MAX_SLICES + 6):
            events, who = self.step_slice(white_uci)
            white_uci = None
            all_events += events
            if progress is not None:
                progress(f"stepping the decision: slice {i + 1}, t={self.mind.t}, {len(all_events)} events")
            if who == "mind" or self.board().is_game_over():
                break
        return all_events

    def run_until(self, what, white_uci=None, max_slices=MAX_RUN, progress=None):
        """what: cue | lane_win | ask | case | settled_real | conflation | split | contradiction | felt_change | mind_move | game_over"""
        start = self._counters()
        all_events = []
        for i in range(max_slices):
            events, who = self.step_slice(white_uci if i == 0 else None)
            all_events += events
            if progress is not None:
                progress(f"running until the next {what.replace('_', ' ')}: slice {i + 1} of at most {max_slices}, "
                         f"t={self.mind.t}, {len(all_events)} events so far")
            if self.board().is_game_over():
                all_events.append(dict(cat="info", line="stopped: the game is over", focus=""))
                break
            if what == "mind_move" and who == "mind":
                break
            if what == "game_over":
                continue
            if what not in ("mind_move",) and self._counters().get(what, 0) > start.get(what, 0):
                all_events.append(dict(cat="info", line=f"stopped at the next {what.replace('_', ' ')}", focus=""))
                break
        else:
            all_events.append(dict(cat="info", line=f"no {what.replace('_', ' ')} in {max_slices} slices", focus=""))
        return all_events

    def new_game(self):
        if self.ucis:
            self.g.new_game()
        self.ucis = []
        self.marks = self._marks()

    # ---- events: the modules' records diffed over a slice (DEBUGGER.md D3) ---------------------------------------------------
    def _marks(self):
        st, cf, meta = self.st, self.cf, self.meta
        return dict(cued=len(st["cued"]), won=len(st["won"]), asked=len(st["asked"]), yields=len(st.get("yield_log") or ()),
                    ta_splits=set(st["splits"]), cf_cued=len(cf["cued"]), cf_asked=len(cf["asked"]),
                    settled=len(cf.get("settled") or ()), cases=len(cf.get("case_log") or ()),
                    compromises=len(cf.get("compromises") or ()),
                    meta_splits=set(meta.splits), unexplained=set(meta.unexplained),
                    conflated={k for k in meta.watch if str(k).startswith("meta:conflated:")},
                    safety=len(self.a.__dict__.get("safety_log") or ()),
                    et_log=len(self.et["log"]),
                    contradictions=set(self._contradictions()))

    def _counters(self):
        st, cf, meta = self.st, self.cf, self.meta
        return dict(cue=len(st["cued"]) + len(cf["cued"]), lane_win=len(st["won"]),
                    ask=len(st["asked"]) + len(cf["asked"]), case=len(cf.get("case_log") or ()),
                    settled_real=sum(1 for x in (cf.get("settled") or ()) if x[3] != 0),
                    conflation=len({k for k in meta.watch if str(k).startswith("meta:conflated:")}),
                    split=len(meta.splits) + len(st["splits"]), contradiction=len(self._contradictions()),
                    felt_change=self.felt_changes, bid=self.bid_changes, territory=len(self.et["log"]))

    def _diff(self):
        """The modules' records diffed since the last look: one structured event each, its focus the state it is about,
        read as the event is seen. -> [dict(cat, line, focus)]"""
        import territory_assumptions as TA
        m, st, cf, meta = self.marks, self.st, self.cf, self.meta
        t = self.mind.t
        ev = []

        def E(cat, line, focus=""):
            ev.append(dict(cat=cat, line=line, focus=focus))
        for t_, kk, tr in st["cued"][m["cued"]:]:
            if ("kind", kk) in self.seen_cues:   # a re-cue of the same subject within the decision is not a new event (D11)
                continue
            self.seen_cues.add(("kind", kk))
            E("cue", f"t{t_}: assumption '{kk}' is challengeable (trust {tr} <= {self.threshold:.2f}): cued in the SOV lane",
              self._kind_focus(kk) + NL + f"its molecule sov:territory:... now competes in the SOV lane, paid by the regions' open slots")
        for t_, ks in st["won"][m["won"]:]:
            E("lane_win", f"t{t_}: {', '.join(ks)} won the SOV lane's top; the register poses its question",
              NL.join(self._kind_focus(TA.kkey(TA.kind_of_concept(k))) for k in ks[:2])
              + NL + "at the top, the register poses the concept's most answerable question; the question can suggest the ask experiment")
        for y in (st.get("yield_log") or [])[m["yields"]:]:
            at = y.get("mine_felt") if y.get("mine_felt") is not None else 0.0
            stakes = y.get("max_felt") if y.get("max_felt") is not None else y.get("max_stakes")
            E("yield", f"t{y['t']}: the ask experiment {y['step']} at the yield test: its felt {at} against stakes {stakes}, "
              f"margin {y['margin']}: " + ("yielded to the board" if y["yielded"] else "goes ahead"),
              f"the ask is an experiment in the experiments' lane; it yields to the board's stakes by conflict_mitigation ({y['margin']})")
        for x in st["asked"][m["asked"]:]:
            v = "misled here" if x["sign"] < 0 else "pointed right here" if x["sign"] > 0 else "can't tell here (told nothing)"
            E("ask", f"t{x['t']}: asked the tool whether counting '{x['kind']}' as territory is right: {v} "
              f"(gap {x['gap']}, cost {x['slices']} slices; trust {x['trust_before']} -> {x.get('trust_after', x['trust_before'])})",
              NL.join([f"the gap test: the kind's mean felt contribution over the moves outside Stockfish's five, less its mean over the five",
                       f"gap {x['gap']}: " + ("it favours the moves outside the five: misled here" if x["sign"] < 0 else
                                              "it favours the five: pointed right here" if x["sign"] > 0 else
                                              "it does not separate them: the tool tells nothing"),
                       f"Stockfish's five here: {', '.join(x.get('top') or [])}",
                       f"the ask cost {x['slices']} slices (the engine's wall-clock at the mind's own slice rate)",
                       f"trust {x['trust_before']} -> {x.get('trust_after', x['trust_before'])}; the verdict is a told case in this situation",
                       "", self._kind_focus(x["kind"])]))
        for c in set(st["splits"]) - m["ta_splits"]:
            E("split", f"t{t}: the told record of '{c}' went both ways and split on '{st['splits'][c]['tag']}': a contradiction resolved",
              f"the record's cases separate on the fact '{st['splits'][c]['tag']}' (Meta.boundary's own finding):"
              f" from now the record is read per half ({st['splits'][c]['yes']} / {st['splits'][c]['no']})")
        for t_, c in cf["cued"][m["cf_cued"]:]:
            if ("pair", c) in self.seen_cues:   # (D11)
                continue
            self.seen_cues.add(("pair", c))
            E("cue", f"t{t_}: the pair {c.split(':', 1)[1]} is in conflict over the push in play and challengeable: cued",
              self._pair_focus(c))
        for x in cf["asked"][m["cf_asked"]:]:
            told = ", ".join(x["mode"]) if x["mode"] else "can't tell (told nothing)"
            E("ask", f"t{x['t']}: asked the tool about the pair {x['pair'].split(':', 1)[1]}: {told} (cost {x['slices']} slices)",
              NL.join([f"Stockfish's five here: {', '.join(x.get('five') or [])}",
                       "each kind's favoured move among the five is told paid, outside them failed; a told case at credulity",
                       "", self._pair_focus(x["pair"])]))
        for t_, dec_t, net, o in (cf.get("settled") or [])[m["settled"]:]:
            word = "neutral: no region lost or regained" if o == 0 else f"net {net:+}"
            E("settled", f"t{t_}: the decision at t{dec_t} settled: {word}",
              f"the territory register's net between the move and the reply: {net:+} in region weights (lost -, regained +)."
              + ("" if o == 0 else " Non-neutral: a lived case files for each followed kind against each kind that pointed elsewhere."))
        for e in (cf.get("case_log") or [])[m["cases"]:]:
            if e["told"]:
                E("case", f"t{e['t']}: a told case for {e['pair'].split(':', 1)[1]}: {e['mode']}", self._pair_focus(e["pair"]))
            else:
                E("case", f"t{e['t']}: a lived case: followed '{e['followed']}' ({e['uci_followed']}) over '{e['other']}'"
                  f" ({e['uci_other']}): {e['mode']} (net {e['net']:+})",
                  NL.join([f"the mind followed '{e['followed']}' ({e['uci_followed']}); '{e['other']}' favoured {e['uci_other']}",
                           f"the lived verdict is the net's sign: {e['mode']} (the cost of following this kind; the comparison "
                           "between kinds comes told or from the counterfactual)", "", self._pair_focus(e["pair"])]))
        for t_, aid, targets in (cf.get("compromises") or [])[m["compromises"]:]:
            E("compromise", f"t{t_}: a compromise anti-want formed: {aid} on {', '.join(targets[:4])}",
              "no priority in the pair's record here: an anti-want targets the losses each kind's favoured move inflicts on the "
              "other kind's regions, so a move keeping both above collapse can win on what remains")
        for c in {k for k in meta.watch if str(k).startswith("meta:conflated:")} - m["conflated"]:
            pair = str(c).split("meta:conflated:", 1)[1]
            E("conflation", f"t{t}: conflation: the record of {pair} goes both ways", self._pair_focus(pair))
        for c in set(meta.splits) - m["meta_splits"]:
            if "confliction:" in str(c):
                sp = meta.splits[c]
                tag = sp["tag"] if isinstance(sp, dict) else getattr(sp, "tag", sp)
                E("split", f"t{t}: split: {c} on '{tag}': the contradiction resolved on a board fact of the mind's own finding",
                  self._pair_focus(str(c).split("|")[0] if "|" in str(c) else str(c)))
        for c in set(meta.unexplained) - m["unexplained"]:
            if "confliction:" in str(c):
                E("unexplained", f"t{t}: no boundary found for {c}: it stands unexplained",
                  "the record goes both ways and no fact separates its cases: the pair stays an open contradiction")
        for e in self.et["log"][m["et_log"]:]:   # the edited territories: applied / updated / removed, lived level changes, their plan
            import edited_territory as ET
            k = e["kind"]
            if k == "level":
                line = (f"t{e['t']}: {e['slug']}: {e['region']} went from {e['was']} to {e['now']} (doing '{e['doing']}'): "
                        + ("a lived loss of territory" if e["now"] == "lost" else "a lived regain" if e["was"] == "lost" else
                           "now contested" if e["now"] == "contested" else "held again"))
            elif k == "plan":
                line = (f"t{e['t']}: {e['slug']}: their plan to take it is {e['now']} (was {e['was']})"
                        + (": what needs to be stopped" if e["now"] in ("stoppable", "unstoppable") else ""))
            elif k == "mapping":
                line = f"t{e['t']}: {e['text']}"
            else:
                line = f"t{e['t']}: territory {k}: {e['slug']}. {e.get('text', '')}"
            focus = ET.focus_text(self.g, e["slug"]) if e.get("slug") and e["slug"] in self.et["territories"] else (e.get("text") or "")
            viz = self._territory_viz(e["slug"]) if e.get("slug") and e["slug"] in self.et["territories"] else None
            ev.append(dict(cat="territory", line=line, focus=focus, viz=viz))
        new_safety = (self.a.__dict__.get("safety_log") or [])[m["safety"]:]
        if len(new_safety) > 3:
            kinds = sorted({str(x[1]) for x in new_safety if isinstance(x, tuple) and len(x) > 1})
            E("safety", f"t{t}: {len(new_safety)} move assumptions challenged (assume.safety_log; kinds: {', '.join(kinds)[:140]})",
              "assume.challenge_safety: a move whose one-move reading sees no new hanging piece is assumed safe; a kind with low "
              "trust goes to the tool, a break becomes a told loss")
        else:
            for x in new_safety:
                E("safety", f"t{t}: a move assumption challenged (assume.safety_log): {str(x)[:140]}", "")
        contra = self._contradictions()
        for cid in set(contra) - m["contradictions"]:
            subj = cid.split(":", 1)[1]
            focus = (self._pair_focus(subj.rsplit(":", 1)[0]) if cid.startswith("pair:") else
                     self._kind_focus(subj) if "|" in subj else "")
            E("contradiction", f"t{t}: contradiction standing: {contra[cid]}", focus)
        self.marks = self._marks()
        return ev

    def _log(self, events):
        if not events:
            return
        try:
            with open(self.trace_dir / "debug_log.txt", "a", encoding="utf-8") as fh:
                for x in events:
                    fh.write((x["line"] if isinstance(x, dict) else str(x)) + NL)
        except OSError:
            pass

    # ---- contradictions: a record both ways in the present reading, no boundary yet (DEBUGGER.md D4) --------------------------
    def _contradictions(self):
        import confliction as CF
        import territory_assumptions as TA
        out = {}
        facts = frozenset(self.a.facts_now())
        lived = ta_lived(self.a)
        for kk, (h, b) in sorted(lived.items()):
            if TA.conflated_(h, b):
                out[f"lived:{kk}"] = (f"the lived record of '{kk}' goes both ways ({h} held, {b} broken): "
                                      f"read only as low trust ({(h + 1) / (h + b + 2):.2f})")
        for kk, hs in sorted(self.st["cases"].items()):
            leaf = ta_leaf(self.st, kk, facts)
            hx = [x for x in hs if ta_leaf(self.st, kk, x[1]) == leaf]
            gp, bp = sum(1 for x in hx if x[2] > 0), sum(1 for x in hx if x[2] < 0)
            if TA.conflated_(gp, bp) and leaf not in self.st["splits"]:
                out[f"told:{kk}"] = f"the tool's verdicts on '{kk}' go both ways in this reading ({gp} right, {bp} misled), no boundary yet"
            h, b = lived.get(kk, (0, 0))
            v, i = ta_told_counts(self.st, kk, facts)
            if h + b >= 2 and v + i > 0:
                if b > h and v > i:
                    out[f"lt:{kk}"] = f"lived against told on '{kk}': its lived record is mostly broken ({h}/{b}) while the tool says right here"
                elif h > b and i > v:
                    out[f"lt:{kk}"] = f"lived against told on '{kk}': its lived record is mostly held ({h}/{b}) while the tool says misled here"
        for pair in sorted(self.cf["pairs"]):
            try:
                A, B = CF.kinds_of_pair(pair)
            except ValueError:
                continue
            for K in (A, B):
                paid, failed, rp, rf, half = cf_counts(self.meta, self.cf, pair, K, facts)
                if TA.conflated_(rp, rf) and half not in self.meta.splits:
                    tail = " (the meta layer found no boundary)" if half in self.meta.unexplained else ""
                    out[f"pair:{pair}:{CF.kid(K)}"] = (f"'{CF.kid(K)}' both paid and failed in the pair {pair.split(':', 1)[1]}"
                                                       f" in this reading ({rp} paid, {rf} failed){tail}")
        return out

    # ---- the snapshot: every pane's text, built on the mind's thread and sent as plain data (play_core's discipline) -----------
    def snapshot(self, paused=None):
        import chess
        from chessduel import NAME
        b = self.board()
        arrows = self._arrows()   # (first: it assigns the kinds' colours the panes print)
        snap = dict(fen=b.fen(), panes=self._panes(), last=(self.ucis[-1] if self.ucis else None),
                    arrows=arrows, kind_colour=dict(self.kind_colour), paused=paused,
                    info=f"the mind plays {NAME[self.g.me]}   half-moves {len(self.ucis)}   games {len(self.w.games)}   t={self.mind.t}"
                         + (f"{NL}paused inside the slice at {paused}" if paused else ""),
                    moves=" ".join(self.ucis), over=b.is_game_over(), turn_white=(b.turn != self.g.me))
        snap.update(gerund_at={}, home_at={}, blocked_at={})
        try:
            shown, where = dict(self.w.shown), dict(self.w.where)
            for o, sq_ in where.items():
                if sq_ is None:
                    continue
                if shown.get(f"{o}_bearing"):
                    snap["gerund_at"][sq_] = shown[f"{o}_bearing"]
                if shown.get(f"{o}_developed"):
                    snap["home_at"][sq_] = shown[f"{o}_developed"]
        except Exception:
            pass
        return snap

    def _colour(self, kk):
        if kk not in self.kind_colour:
            self.kind_colour[kk] = KIND_COLOURS[len(self.kind_colour) % len(KIND_COLOURS)]
        return self.kind_colour[kk]

    def _arrows(self):
        """Each kind's favoured move where kinds conflict now, as (uci, colour, kind) (page.py's language: the kinds' moves as arrows)."""
        import territory_assumptions as TA
        pairs, top = pairs_now(self.a, (self.holder["last"] or (None, None))[1], in_play=False)
        in_play, _ = pairs_now(self.a, (self.holder["last"] or (None, None))[1], in_play=True)
        kinds = sorted({k for AB in pairs.values() for k in AB}, key=TA.kkey)
        uci, _live = self.offers()
        out = []
        for k in kinds:
            u = uci.get(top.get(k))
            if u:
                out.append((u, self._colour(TA.kkey(k)), TA.kkey(k), any(k in AB for AB in in_play.values())))
        return out

    def _panes(self):
        return dict(decision=self._pane_decision(), assumptions=self._pane_assumptions(), conflictions=self._pane_conflictions(),
                    conflations=self._pane_conflations(), contradictions=self._pane_contradictions(),
                    move_assumptions=self._pane_moves_assumed(), tournament=self._pane_tournament(), territory=self._pane_territory())

    def _pane_decision(self):
        import territory_assumptions as TA
        uci, live = self.offers()
        felt = self.mind.__dict__.get("anti_defense") or {}
        contrib = contributions(self.a)
        rows = []
        for c, u in uci.items():
            d = contrib.get(c) or {}
            parts = sorted(d.items(), key=lambda kv: -abs(kv[1]))[:6]
            parts_s = ", ".join(f"{TA.kkey(k)} {v:+.2f}" for k, v in parts)
            rows.append((felt.get(c, 0.0), f"  {u:7} felt {felt.get(c, 0.0):+8.2f} | {parts_s}"))
        rows.sort(key=lambda r: -r[0])
        asks = sorted({str(i_[2]) for i_ in self.w.invitations() if i_[0] == "ask"})
        head = f"moves on offer ({len(rows)})" if live else f"the decision just made ({len(rows)} moves were on offer)"
        out = [head + ", by felt value; each kind's regains less losses beside it:"]
        out += [r[1] for r in rows[:30]]
        if len(rows) > 30:
            out.append(f"  ... and {len(rows) - 30} more")
        if asks:
            out.append(f"asks on offer: {', '.join(a_[:60] for a_ in asks)}")
        return NL.join(out)

    def _pane_assumptions(self):
        import territory_assumptions as TA
        facts = frozenset(self.a.facts_now())
        lived = ta_lived(self.a)
        at_stake = {}
        for c, pt in (self.a.__dict__.get("_defense_parts") or {}).items():
            for side in ("lost", "back"):
                for e in (pt.get(side) or {}):
                    at_stake.setdefault(TA.kkey(TA.kind_of(e)), set()).add(self.a.owner_of(e))
        out = [f"threshold {self.threshold:.2f} (open_mindedness {self.mind.p.open_mindedness}); lived record: {self.record_name}; "
               f"conflict_mitigation {self.mind.p.conflict_mitigation}",
               f"{'kind':26} {'lived':>9} {'told here':>10} {'trust':>6} {'chall':>5} {'cued':>4} {'factor':>6}  at stake (regions)"]
        kinds = sorted(set(at_stake) | set(lived) | set(self.st["cases"]))
        for kk in kinds:
            h, b = lived.get(kk, (0, 0))
            v, i = ta_told_counts(self.st, kk, facts)
            tr = (h + v + 1.0) / (h + b + v + i + 2.0)
            f = 1.0 if v + i <= 0 else 2.0 * (v + 1.0) / (v + i + 2.0)
            ch = "yes" if tr <= self.threshold else "no"
            cu = "yes" if f"sov:{TA.concept_of_kind(tuple(kk.split('|', 1)))}" in self.mind.pool else ""
            stake = ", ".join(sorted(x or "?" for x in at_stake.get(kk, ()))[:4])
            star = "*" if kk in at_stake else " "
            told_s = f"{v:.1f}v/{i:.1f}i"
            out.append(f"{star}{kk:25} {h:>4}/{b:<4} {told_s:>10} {tr:6.2f} {ch:>5} {cu:>4} {f:6.2f}  {stake}")
        out.append("(* = at stake in the moves on offer now; cued = its sov: molecule stands in the pool;")
        out.append(" told counts are read in this situation through the record's own splits, at credulity)")
        out.append(f"asks made: {len(self.st['asked'])}; SOV lane wins: {len(self.st['won'])}; told splits: {len(self.st['splits'])}")
        return NL.join(out)

    def _pane_conflictions(self):
        import confliction as CF
        import territory_assumptions as TA
        facts = frozenset(self.a.facts_now())
        rec = (self.holder["last"] or (None, None))[1]
        pairs, top = pairs_now(self.a, rec, in_play=False)
        in_play, _ = pairs_now(self.a, rec, in_play=True)
        uci, live = self.offers()
        out = [f"pairs in conflict {'now' if live else 'at the decision just made'}: {len(pairs)} "
               f"({len(in_play)} over the push in play, askable; * marks them)"]
        for c in sorted(pairs):
            A, B = pairs[c]
            star = "*" if c in in_play else " "
            known = " (has cases)" if c in self.cf["pairs"] else ""
            out.append(f"{star}{c.split(':', 1)[1]}{known}")
            for K in (A, B):
                paid, failed, rp, rf, half = cf_counts(self.meta, self.cf, c, K, facts)
                tr = (paid + 1.0) / (paid + failed + 2.0)
                col = self.kind_colour.get(TA.kkey(K), "")
                out.append(f"    {CF.kid(K):24} favours {uci.get(top.get(K), '?'):6} trust here {tr:.2f} "
                           f"({rp} paid, {rf} failed)  arrow {col}")
            if c in self.meta.splits:
                out.append(f"    split on '{self.meta.splits[c]['tag']}'")
            if c in self.meta.unexplained:
                out.append("    unexplained (no boundary found)")
        settled = self.cf.get("settled") or []
        out.append(f"pending decisions awaiting the reply: {len(self.cf['pending'])}; settled {len(settled)} "
                   f"({sum(1 for x in settled if x[3] == 0)} neutral); cases {self.cf['cases']}; "
                   f"adjustments in defense_now: {self.cf['adjusted']}; compromises held: {self.cf.get('compromise_held', 0)}")
        return NL.join(out)

    def _pane_conflations(self):
        out = ["the meta layer's splits on confliction pairs (each a conflation resolved on a board fact):"]
        n = 0
        for c, sp in sorted(self.meta.splits.items()):
            if "confliction:" not in str(c):
                continue
            tag = sp["tag"] if isinstance(sp, dict) else getattr(sp, "tag", sp)
            out.append(f"  {c}")
            out.append(f"    on '{tag}'")
            n += 1
        if n == 0:
            out.append("  (none yet)")
        out.append("the territory assumptions' told-record splits:")
        if self.st["splits"]:
            for c, sp in sorted(self.st["splits"].items()):
                out.append(f"  {c} on '{sp['tag']}'")
        else:
            out.append("  (none yet)")
        unex = sorted(str(c) for c in self.meta.unexplained if "confliction:" in str(c))
        out.append(f"unexplained (conflated, no boundary found): {len(unex)}")
        out += [f"  {c}" for c in unex[:20]]
        confl = sorted(str(c) for c in self.meta.watch if str(c).startswith("meta:conflated:") and "confliction:" in str(c))
        out.append(f"conflated now (record both ways, boundary not yet sought or found): {len(confl)}")
        out += [f"  {c.split('meta:conflated:', 1)[1]}" for c in confl[:20]]
        return NL.join(out)

    def _pane_contradictions(self):
        contra = self._contradictions()
        out = [f"contradictions standing now: {len(contra)} (a record both ways in the present reading, no boundary yet;",
               " a split resolves one into a conflation: see the Conflations pane)", ""]
        for cid in sorted(contra):
            out.append(f"  {contra[cid]}")
        if not contra:
            out.append("  (none standing)")
        resolved = sum(1 for c in self.meta.splits if "confliction:" in str(c)) + len(self.st["splits"])
        out.append("")
        out.append(f"resolved into conflations so far: {resolved} splits")
        return NL.join(out)

    def _pane_moves_assumed(self):
        a = self.a
        rec = a.__dict__.get("assumed_record") or {}
        out = [f"assume.challenge_safety's record (kind -> held/broken; challenged while trust <= {self.threshold:.2f}):"]
        for k, (h, b) in sorted(rec.items()):
            tr = (h + 1.0) / (h + b + 2.0)
            out.append(f"  {str(k):40} {h:>3}/{b:<3} trust {tr:.2f}" + ("  (challengeable)" if tr <= self.threshold else ""))
        if not rec:
            out.append("  (no record yet)")
        now = a.__dict__.get("_assumed_now") or {}
        out.append(f"moves assumed safe in this position: {len(now)}")
        brk = a.__dict__.get("assumption_breaks") or {}
        if brk:
            out.append("assumption breaks (told losses in region weights, felt at credulity):")
            for c, v in sorted(brk.items(), key=lambda kv: kv[1])[:10]:
                out.append(f"  {str(c)[:60]:60} {v:+.2f}")
        fear = a.__dict__.get("fear_record") or {}
        if fear:
            out.append("fear record (kind -> held/broken):")
            for k, (h, b) in sorted(fear.items())[:10]:
                out.append(f"  {str(k):40} {h}/{b}")
        log = a.__dict__.get("safety_log") or []
        if log:
            out.append("last challenges (safety_log):")
            out += [f"  {str(x)[:120]}" for x in log[-5:]]
        return NL.join(out)

    def _territory_viz(self, slug):
        """the territory on the board: its object squares, who presses each square (mine / theirs / shared), the moves on offer that change
        it coloured by the level they bring, their next move that takes it and the mind's moves that stop it"""
        import edited_territory as ET
        t = self.et["territories"].get(slug)
        if t is None:
            return None
        try:
            pv = ET.preview(self.g, t, with_moves=True)
        except Exception:
            return None
        arrows = []
        for u, ch in pv["moves"][:12]:
            worst = "held"
            for c in ch.values():
                if c["level"] == "lost" or (c["level"] == "contested" and worst == "held"):
                    worst = c["level"]
            arrows.append((u, {"held": "#7fd18b", "contested": "#f0a35e", "lost": "#ff6b6b"}[worst], "solid"))
        for pr, x in pv["plan"].items():
            arrows += [(u, "#ff6b6b", "dash") for u in x["takes"][:6]]
            arrows += [(u, "#7fd18b", "dash") for u in x["stops"][:6]]
        return dict(mode="territory", title=f"{t['title']}: " + "; ".join(f"{r} {x['doing']} ({x['level']})" for r, x in list(pv["regions"].items())[:4]),
                    squares=pv["object"], tint=pv["tint"], arrows=arrows, regions=pv["regions"], plan=pv["plan"])

    def _pane_territory(self):
        import edited_territory as ET
        import territory_assumptions as TA
        st = self.et
        out = []
        if not st["order"]:
            out.append("no edited territory yet: open the Territory editor (top bar), compose one and Apply it.")
        facts = frozenset(self.a.facts_now())
        lived = ta_lived(self.a)
        contrib = contributions(self.a)
        uci, _ = self.offers()
        for slug in st["order"]:
            t = st["territories"][slug]
            out.append(("" if t.get("enabled", True) else "(off) ") + ET.describe(t))
            out.append("  (doing and level read on the board now; the world shows a move's reading a slice after it, and the register follows the shown)")
            try:
                pv = ET.preview(self.g, t, with_moves=True)
            except Exception as x:
                out.append(f"  (preview failed: {x})")
                continue
            for r, x in pv["regions"].items():
                lv_reg = (self.mind.territory.rows.get(r) or {}).get("holder", "?")
                out.append(f"  {r:34} mine {x['mine']:>2} theirs {x['theirs']:>2}  doing '{x['doing']}' = {x['level']:9} weight {x['weight']:g}"
                           f"  register: {lv_reg}")
            for pr, x in pv["plan"].items():
                out.append(f"  {pr:34} {x['doing']:11}"
                           + (f" their {', '.join(x['takes'][:5])} take it; " + (f"the mind's {', '.join(x['stops'][:5])} stop it"
                                                                                  if x["stops"] else "nothing stops it") if x["takes"] else ""))
            ks = sorted(k for k in set(lived) | set(self.st["cases"]) if k.split("|", 1)[0] == slug or k.split("|", 1)[0] == f"plan_{slug}")
            for kk in ks:
                h, b = lived.get(kk, (0, 0))
                v, i = ta_told_counts(self.st, kk, facts)
                tr = (h + v + 1.0) / (h + b + v + i + 2.0)
                cu = "cued" if f"sov:{TA.concept_of_kind(tuple(kk.split('|', 1)))}" in self.mind.pool else ""
                out.append(f"    kind {kk:30} lived {h}/{b}  told {v:.1f}v/{i:.1f}i  trust {tr:.2f} "
                           + ("challengeable " if tr <= self.threshold else "") + cu)
            felt = []
            for c, d in contrib.items():
                for k, v in d.items():
                    if k[0] in (slug, f"plan_{slug}") and abs(v) > 1e-9:
                        felt.append((abs(v), f"{uci.get(c, str(c)[:12])} {TA.kkey(k)} {v:+.2f}"))
            if felt:
                out.append("    felt on the moves now: " + "; ".join(x for _, x in sorted(felt, reverse=True)[:8]))
            if pv["moves"]:
                out.append("    moves on offer that change it: " + "; ".join(
                    f"{u}: " + ", ".join(f"{(r.split('_', 1)[1] if r.startswith('plan_') else r)} {c['doing']}" for r, c in ch.items())
                    for u, ch in pv["moves"][:10]))
            out.append(f"    (reading {pv['timing'].get('read_last')} s a position; predictions {pv['timing'].get('predict_last')} s a decision)")
        mp = ET.mapping_of(self.g)
        out.append("")
        out.append(f"the built-in mapping: profile {mp['name']}; foundations {mp['foundations']}; centre {mp['center']}")
        out.append(f"  weights {mp['weights']}")
        out.append(f"  families pushed down: {mp['off'] or 'none'}")
        out.append(f"events logged: {len(st['log'])}; version {st['version']}")
        return NL.join(out)

    def _pane_tournament(self):
        choice, rec = self.holder["last"] or (None, None)
        out = [f"the last slice's choice: {str(choice)[:90]}"]
        for li, lv in enumerate((rec or {}).get("levels") or []):
            winners = [str(x)[:55] for x in lv.get("winners", [])][:10]
            out.append(f"level {li}: " + "; ".join(winners))
        out.append("")
        out.append("the modules' molecules in the pool now:")
        n = 0
        for i_, mcl in sorted(self.mind.pool.items()):
            s = str(i_)
            if s.startswith(("sov:territory:", "sov:confliction:", "exp:ask:", "anti:compromise:")):
                out.append(f"  {s[:70]:70} act {getattr(mcl, 'act', '?')}")
                n += 1
        if n == 0:
            out.append("  (none this slice)")
        yl = self.st.get("yield_log") or []
        if yl:
            out.append("last yield tests of the ask experiments:")
            for y in yl[-4:]:
                out.append(f"  t{y['t']}: {y['step'][:55]} felt {y.get('mine_felt')} vs {y.get('max_felt') or y.get('max_stakes')} "
                           f"margin {y['margin']}: " + ("yielded" if y["yielded"] else "made"))
        return NL.join(out)


# ---- the window (play_core.py's shell) ---------------------------------------------------------------------------------------------

SQ, MARGIN = 64, 24
GLYPH = {"k": "♚", "q": "♛", "r": "♜", "b": "♝", "n": "♞", "p": "♟"}
OUTLINE = {"k": "♔", "q": "♕", "r": "♖", "b": "♗", "n": "♘", "p": "♙"}
GERUND_COLOURS = {"free": "#7fd18b", "pressed": "#c9d1d9", "traded": "#f0a35e", "pinned": "#c39bff", "xrayed": "#a8a0ff",
                  "hanging": "#ff6b6b", "endangered": "#ff4040", "mated": "#ff2020"}
BG, PANEL, FG, DIM, ACCENT = "#1e1f22", "#2b2d30", "#dcdcdc", "#9aa0a6", "#3d6fb4"
RUN_UNTIL = [("next bid change", "bid"), ("next cue", "cue"), ("next SOV lane win", "lane_win"), ("next ask", "ask"), ("next case", "case"),
             ("next settled outcome", "settled_real"), ("next conflation", "conflation"), ("next split", "split"),
             ("next contradiction", "contradiction"), ("next felt change", "felt_change"), ("next mind move", "mind_move"),
             ("next edited-territory event", "territory"), ("end of game", "game_over")]


def main(driver=None):
    setup()
    import tkinter as tk
    from tkinter import ttk
    import chess
    import chess.engine
    from mate_oracle import ENGINE

    class Debugger(tk.Tk):
        def dark(self):
            self.configure(bg=BG)
            st_ = ttk.Style(self)
            st_.theme_use("clam")
            st_.configure(".", background=BG, foreground=FG, fieldbackground=PANEL, bordercolor=PANEL, lightcolor=PANEL,
                          darkcolor=PANEL, troughcolor=PANEL, focuscolor=ACCENT, selectbackground=ACCENT, selectforeground=FG,
                          insertcolor=FG)
            st_.configure("TButton", background=PANEL, foreground=FG, padding=(8, 3))
            st_.map("TButton", background=[("active", "#3a3d41"), ("pressed", ACCENT)])
            st_.configure("TCombobox", fieldbackground=PANEL, background=PANEL, foreground=FG, arrowcolor=FG)
            st_.map("TCombobox", fieldbackground=[("readonly", PANEL)], foreground=[("readonly", FG)],
                    selectbackground=[("readonly", PANEL)], selectforeground=[("readonly", FG)])
            st_.configure("TEntry", fieldbackground=PANEL, foreground=FG)
            st_.configure("TNotebook", background=BG)
            st_.configure("TNotebook.Tab", background=PANEL, foreground=FG, padding=(10, 4))
            st_.map("TNotebook.Tab", background=[("selected", ACCENT)])
            self.option_add("*TCombobox*Listbox.background", PANEL)
            self.option_add("*TCombobox*Listbox.foreground", FG)

        def __init__(self):
            super().__init__()
            self.dark()
            self.title("Gerundelle step-through debugger (chess v4: territory assumptions, confliction, conflation)")
            self.geometry("1780x960")
            self.q = queue.Queue()
            self.jobs = queue.Queue()
            self.busy = False
            threading.Thread(target=self._worker, daemon=True).start()
            self.stepper = None
            self.opp = None
            self.snap = None
            self.paused = False
            self.pending = []     # events not yet focused: each Step shows one (the user, 2026-12-03: focus on each event)
            self.auto_focus = False
            self.after_job = None       # a Step decision / Run until pressed mid-slice: queued for when the slice has finished
            self._restore_micro = None  # the each-bid box's state, put back once the run-through is done

            top = ttk.Frame(self, padding=6)
            top.pack(fill="x")
            ttk.Label(top, text="seed").pack(side="left")
            self.seed = tk.StringVar(value="500")
            ttk.Entry(top, textvariable=self.seed, width=6).pack(side="left", padx=4)
            ttk.Button(top, text="New mind", command=self.new_mind).pack(side="left", padx=4)
            ttk.Button(top, text="New game", command=self.new_game).pack(side="left", padx=4)
            ttk.Label(top, text="White move (uci, blank = Stockfish)").pack(side="left", padx=(12, 2))
            self.white = tk.StringVar(value="")
            ttk.Entry(top, textvariable=self.white, width=7).pack(side="left")
            ttk.Label(top, text="watch").pack(side="left", padx=(10, 2))
            self.watch = tk.StringVar(value="")   # a substring: only matching molecules' bid changes become steps ("" = every one)
            ttk.Entry(top, textvariable=self.watch, width=12).pack(side="left")
            ttk.Button(top, text="Step", command=lambda: self.step("slice")).pack(side="left", padx=4)
            self.micro = tk.BooleanVar(value=True)
            ttk.Checkbutton(top, text="each bid/event", variable=self.micro, command=self.set_micro).pack(side="left", padx=2)
            ttk.Button(top, text="Step slice", command=lambda: self.step("slice_whole")).pack(side="left", padx=4)
            ttk.Button(top, text="Step decision", command=lambda: self.step("decision")).pack(side="left", padx=4)
            self.until = tk.StringVar(value=RUN_UNTIL[2][0])
            ttk.Combobox(top, textvariable=self.until, values=[x[0] for x in RUN_UNTIL], width=20, state="readonly").pack(side="left", padx=(12, 2))
            ttk.Button(top, text="Run until", command=lambda: self.step("until")).pack(side="left", padx=4)
            ttk.Button(top, text="Territory editor", command=self.open_editor).pack(side="left", padx=(12, 4))
            self.editor = None
            self.status = ttk.Label(top, text="Press New mind (it builds for a while).", font=("Segoe UI", 10))
            self.status.pack(side="left", padx=14)

            body = ttk.Frame(self, padding=6)
            body.pack(fill="both", expand=True)
            size = 8 * SQ + 2 * MARGIN
            left = ttk.Frame(body)
            left.pack(side="left", anchor="n", fill="y")
            self.canvas = tk.Canvas(left, width=size, height=size, bg=BG, highlightthickness=0)
            self.canvas.pack(anchor="n")
            self.info = ttk.Label(left, text="", font=("Consolas", 9), justify="left")
            self.info.pack(anchor="nw", pady=(6, 0))
            ttk.Label(left, text="Event log (newest last)", font=("Segoe UI", 10, "bold")).pack(anchor="nw", pady=(8, 0))
            self.log = tk.Text(left, width=76, height=14, font=("Consolas", 9), wrap="word", bg=PANEL, fg=FG,
                               insertbackground=FG, relief="flat", highlightthickness=0)
            self.log.pack(anchor="nw", fill="both", expand=True)

            right = ttk.Frame(body)
            right.pack(side="left", fill="both", expand=True, padx=(12, 0))
            head = ttk.Frame(right)
            head.pack(fill="x")
            ttk.Label(head, text="Focus (the current event; each Step shows the next)", font=("Segoe UI", 10, "bold")).pack(side="left")
            self.queued = ttk.Label(head, text="", foreground=DIM)
            self.queued.pack(side="left", padx=10)
            self.viz = tk.Canvas(right, height=190, bg="#23262b", highlightthickness=1, highlightbackground=ACCENT)
            self.viz.pack(fill="x", pady=(2, 0))
            self.focus = tk.Text(right, height=9, font=("Consolas", 10), wrap="word", bg="#23262b", fg=FG,
                                 insertbackground=FG, relief="flat", highlightthickness=1, highlightbackground=ACCENT)
            self.focus.pack(fill="x", pady=(2, 8))
            self.focus_move = None   # the focused event's move, drawn bold on the board
            self.focus_territory = None   # a focused territory event: its squares, tints and arrows drawn on the board
            self.nb = ttk.Notebook(right)
            self.nb.pack(fill="both", expand=True)
            self.panes = {}
            for name, label in (("decision", "Decision"), ("assumptions", "Territory assumptions"),
                                ("conflictions", "Conflictions"), ("conflations", "Conflations"),
                                ("contradictions", "Contradictions"), ("move_assumptions", "Move assumptions"),
                                ("tournament", "Tournament"), ("territory", "Territory")):
                fr = ttk.Frame(self.nb)
                self.nb.add(fr, text=label)
                txt = tk.Text(fr, font=("Consolas", 9), wrap="word", bg=PANEL, fg=FG, insertbackground=FG,
                              relief="flat", highlightthickness=0)
                sc = ttk.Scrollbar(fr, command=txt.yview)
                txt.configure(yscrollcommand=sc.set)
                txt.pack(side="left", fill="both", expand=True)
                sc.pack(side="left", fill="y")
                self.panes[name] = txt
            self.draw()
            self.after(100, self.poll)
            self.protocol("WM_DELETE_WINDOW", self.close)

        # ---- the mind's thread (play_core's: the window never touches the mind) ----------------------------------------------
        def run(self, fn, *args):
            if self.busy:
                self.status.config(text="the mind is busy (building or mid-step)" +
                                   (" — paused at a seam: press Step to continue" if self.paused else "; wait for it"))
                return
            self.busy = True
            self.jobs.put((fn, args))

        def _worker(self):
            while True:
                fn, args = self.jobs.get()
                try:
                    fn(*args)
                except BaseException as x:
                    import traceback
                    tb = traceback.format_exc()
                    self.q.put(("status", f"error: {type(x).__name__}: {x}"))
                    self.q.put(("events", [dict(cat="error", line=f"error: {type(x).__name__}: {x}", focus=tb)]))
                    try:   # persisted, so a closed window still leaves the error behind
                        if self.stepper is not None:
                            with open(self.stepper.trace_dir / "errors.txt", "a", encoding="utf-8") as fh:
                                fh.write(tb + NL)
                    except OSError:
                        pass
                finally:
                    self.q.put(("done", None))

        def _build(self, seed):
            self.q.put(("status", f"building a fresh mind (seed {seed}, today's build, the harness's modules)..."))
            t0 = time.time()
            g, holder = new(seed)
            if self.opp is None:
                self.opp = chess.engine.SimpleEngine.popen_uci(ENGINE)
                self.opp.configure({"Threads": 1, "Hash": 16})
            trace_dir = TRACES / time.strftime("%Y%m%d_%H%M%S")
            trace_dir.mkdir(parents=True, exist_ok=True)
            self.stepper = Stepper(g, holder, self.opp, trace_dir)
            self.stepper.micro = self.micro.get()
            self.stepper.on_pause = lambda name, detail, lines, snap: (self.q.put(("events", lines)),
                                                                       snap is not None and self.q.put(("snap", snap)),
                                                                       self.q.put(("paused", f"{name}: {detail}")))
            self.q.put(("events", [f"a fresh mind, seed {seed}, built in {time.time() - t0:.0f} s; "
                                   f"trace folder {trace_dir.name}; White to move"]))
            self.q.put(("snap", self.stepper.snapshot()))
            self.q.put(("status", "ready: Step slice, Step decision, or Run until"))

        def _step(self, kind, white_uci, until_label):
            sp = self.stepper
            t0 = time.time()
            if kind == "slice":
                events, _ = sp.step_slice(white_uci)
                self.q.put(("events", events))
            elif kind == "slice_whole":   # one whole slice, run through without pauses
                was, sp.micro = sp.micro, False
                try:
                    events, _ = sp.step_slice(white_uci)
                finally:
                    sp.micro = was
                self.q.put(("events", events))
                self.q.put(("last_focus", events[-1] if events else None))
            elif kind == "decision":
                was, sp.micro = sp.micro, False   # a decision or a run goes through; the seam pauses are Step's
                try:
                    events = sp.step_decision(white_uci, progress=lambda s: self.q.put(("status", s)))
                finally:
                    sp.micro = was
                self.q.put(("events", events))
                self.q.put(("last_focus", events[-1] if events else None))
            else:
                what = dict(RUN_UNTIL)[until_label]
                self.q.put(("status", f"running until {until_label} (cap {MAX_RUN} slices)..."))
                was, sp.micro = sp.micro, False
                try:
                    events = sp.run_until(what, white_uci, progress=lambda s: self.q.put(("status", s)))
                finally:
                    sp.micro = was
                self.q.put(("events", events))
                stop = next((e for e in reversed(events) if e["cat"] not in ("info",)), events[-1] if events else None)
                self.q.put(("last_focus", stop))
            self.q.put(("snap", sp.snapshot()))
            self.q.put(("status", f"{len(events)} events ({time.time() - t0:.1f} s); t={sp.mind.t}"))

        def _new_game(self):
            self.stepper.new_game()
            self.q.put(("events", ["the world set back: a new game, the same mind"]))
            self.q.put(("snap", self.stepper.snapshot()))
            self.q.put(("status", "a new game; White to move"))

        # ---- buttons ----------------------------------------------------------------------------------------------------------
        def open_editor(self):
            """the territory and gerund editor (territory_editor.py): one window, over this mind"""
            if self.stepper is None:
                self.status.config(text="New mind first: the editor reads the territory off the mind's world")
                return
            if self.editor is not None and self.editor.alive():
                self.editor.lift()
                return
            import territory_editor
            self.editor = territory_editor.EditorWindow(self)

        def new_mind(self):
            seed = self.seed.get().strip()
            self.run(self._build, int(seed) if seed.isdigit() else 500)

        def new_game(self):
            if self.stepper is not None:
                self.run(self._new_game)

        def set_micro(self):
            if self.stepper is not None:
                self.stepper.micro = self.micro.get()

        def step(self, kind):
            if self.stepper is None:
                return
            if kind == "slice" and self.pending:   # events waiting: Step focuses the next one before anything else runs
                self.show_focus(self.pending.pop(0))
                return
            uci = self.white.get().strip() or None
            if self.paused:
                if kind == "slice":   # paused at a bid or seam: Step continues to the next one
                    self.paused = False
                    self.status.config(text="...")
                    self.stepper.gate.set()
                    return
                # Step slice / Step decision / Run until pressed mid-slice: finish this slice without pausing, then do as asked
                if self._restore_micro is None:
                    self._restore_micro = self.stepper.micro
                self.stepper.micro = False
                self.pending = []
                if kind != "slice_whole":
                    self.after_job = (kind, uci, self.until.get())
                self.white.set("")
                self.paused = False
                self.status.config(text="finishing the slice..." + ("" if kind == "slice_whole" else f" then {kind}"))
                self.stepper.gate.set()
                return
            if kind == "slice":
                self.auto_focus = True   # the first event of what this step finds is focused at once
            self.stepper.bid_filter = self.watch.get().strip()
            self.white.set("")
            self.run(self._step, kind, uci, self.until.get())

        def show_focus(self, e):
            self.focus.delete("1.0", "end")
            self.focus.insert("end", e["line"] + (NL + NL + e["focus"] if e.get("focus") else ""))
            self.draw_viz(e.get("viz"))
            fm = (e.get("viz") or {}).get("uci")
            ft = e.get("viz") if (e.get("viz") or {}).get("mode") == "territory" else None
            if fm != self.focus_move or ft is not self.focus_territory:
                self.focus_move = fm
                self.focus_territory = ft
                self.draw()
            n = len(self.pending)
            self.queued.config(text=f"{n} more event{'s' if n != 1 else ''} this step" if n else
                               ("paused — Step continues" if self.paused else ""))

        def draw_viz(self, v):
            """The explanation drawn (D13/D14). A bid event: the molecule with the named forces acting on it — each source an
            arrow, green pulling up, red pressing down, its width the size of its pull, the changed ones bright and the rest dim.
            A felt event: the register's accounting as a waterfall of named effects."""
            c = self.viz
            c.delete("all")
            if not v:
                return
            if v.get("mode") == "territory":   # a territory event: its regions' doings and levels, its plan, in words on the canvas
                c.create_text(10, 10, text=v["title"][:120], anchor="w", fill=FG, font=("Segoe UI", 10, "bold"))
                y = 34
                for r, x in list(v.get("regions", {}).items())[:5]:
                    col = {"held": "#7fd18b", "contested": "#f0a35e", "lost": "#ff6b6b"}[x["level"]]
                    c.create_rectangle(12, y - 7, 26, y + 7, fill=col, outline="")
                    c.create_text(34, y, anchor="w", fill=FG, font=("Consolas", 9),
                                  text=f"{r}: mine {x['mine']} theirs {x['theirs']} -> '{x['doing']}' ({x['level']}), weight {x['weight']:g}")
                    y += 18
                for pr, x in list(v.get("plan", {}).items())[:3]:
                    c.create_text(34, y, anchor="w", fill=FG if x["doing"] != "none" else DIM, font=("Consolas", 9),
                                  text=f"{pr}: {x['doing']}" + (f"; their {', '.join(x['takes'][:4])} take it" if x["takes"] else "")
                                  + (f"; stopped by {', '.join(x['stops'][:4])}" if x["stops"] else ""))
                    y += 18
                c.create_text(10, 180, anchor="w", fill=DIM, font=("Segoe UI", 8),
                              text="board: the object outlined; squares tinted by who presses them; arrows = moves that change it "
                                   "(solid: the mind's, by the level they bring; dashed red: their move that takes it; dashed green: a stop)")
                return
            if v.get("mode") == "forces":
                W = max(c.winfo_width(), 700)
                H = 190
                c.create_text(10, 10, text=v["title"][:110], anchor="w", fill=FG, font=("Segoe UI", 10, "bold"))
                rows = sorted(v["arrows"], key=lambda a: -abs(a[1]))[:8]
                more = len(v["arrows"]) - len(rows)
                cx0, cx1 = W - 240, W - 40
                cy = H / 2
                c.create_rectangle(cx0, cy - 26, cx1, cy + 26, fill="#16171a", outline=ACCENT)
                c.create_text((cx0 + cx1) / 2, cy - 9, text=v["center"], fill=FG, font=("Consolas", 10, "bold"))
                c.create_text((cx0 + cx1) / 2, cy + 9, text=f"bid {v['bid_was']:+.2f} -> {v['bid_now']:+.2f}",
                              fill=ACCENT, font=("Consolas", 10))
                maxv = max((abs(a[1]) for a in rows), default=1.0) or 1.0
                y = 34
                step_y = (H - 44) / max(len(rows), 1)
                for name, val, dv in rows:
                    col = "#7fd18b" if val > 0 else "#ff6b6b" if val < 0 else DIM
                    changed = abs(dv) > 0.005
                    c.create_line(300, y, cx0 - 8, cy + (y - H / 2) * 0.35, fill=col, arrow="last",
                                  width=1 + round(4 * abs(val) / maxv), dash=() if changed else (3, 3))
                    c.create_text(296, y, anchor="e", fill=FG if changed else DIM, font=("Consolas", 9),
                                  text=f"{name[:52]}  {val:+.2f}" + (f"  (Δ{dv:+.2f})" if changed else ""))
                    y += step_y
                if more > 0:
                    c.create_text(10, H - 10, anchor="w", fill=DIM, font=("Segoe UI", 8), text=f"+{more} smaller sources")
                return
            W = max(c.winfo_width(), 700)
            H = 190
            cum = [v["start"]]
            for _, dv in v["steps"]:
                cum.append(cum[-1] + dv)
            lo = min(min(cum), v["end"], 0.0)
            hi = max(max(cum), v["end"], 0.0)
            if hi - lo < 1e-9:
                hi = lo + 1.0
            top, bot = 34, H - 26
            y_of = lambda val: bot - (val - lo) / (hi - lo) * (bot - top)
            cols = len(v["steps"]) + 2
            bw = max(34, min(110, (W - 60) // cols - 14))
            gap = 14
            x = 30
            c.create_text(10, 10, text=v["title"][:110], anchor="w", fill=FG, font=("Segoe UI", 10, "bold"))
            c.create_line(20, y_of(0.0), W - 20, y_of(0.0), fill=DIM, dash=(2, 4))

            def bar(x0, y0, y1, col, label, value):
                c.create_rectangle(x0, min(y0, y1), x0 + bw, max(y0, y1) + 1, fill=col, outline="")
                c.create_text(x0 + bw / 2, min(y0, y1) - 8, text=f"{value:+.2f}", fill=FG, font=("Consolas", 9))
                c.create_text(x0 + bw / 2, bot + 12, text=label[:14], fill=DIM, font=("Segoe UI", 8))
            bar(x, y_of(0.0), y_of(v["start"]), ACCENT, v.get("start_label", "was"), v["start"])
            level = v["start"]
            for name, dv in v["steps"]:
                x += bw + gap
                bar(x, y_of(level), y_of(level + dv), "#7fd18b" if dv >= 0 else "#ff6b6b", name, dv)
                c.create_line(x - gap, y_of(level), x, y_of(level), fill=DIM)
                level += dv
            x += bw + gap
            bar(x, y_of(0.0), y_of(v["end"]), ACCENT, v.get("end_label", "now"), v["end"])
            c.create_line(x - gap, y_of(level), x, y_of(level), fill=DIM)

        def poll(self):
            try:
                while True:
                    kind, x = self.q.get_nowait()
                    if kind == "status":
                        self.status.config(text=x)
                    elif kind == "snap":
                        self.snap = x
                        self.show()
                    elif kind == "events":
                        for e in x:
                            e = e if isinstance(e, dict) else dict(cat="info", line=str(e), focus="")
                            self.log.insert("end", e["line"] + NL)
                            self.pending.append(e)
                        self.log.see("end")
                    elif kind == "last_focus":   # a decision or a run finished: focus its stopping event, drop the rest
                        self.pending = []
                        if x is not None:
                            self.show_focus(x)
                    elif kind == "paused":   # each pause shows its first event at once: one press, one step (D12)
                        self.paused = True
                        self.status.config(text=f"paused inside the slice at {x} — Step continues")
                        if self.pending:
                            self.show_focus(self.pending.pop(0))
                        else:
                            self.queued.config(text="paused — Step continues")
                    elif kind == "editor":   # a result for the territory editor's window
                        if self.editor is not None and self.editor.alive():
                            self.editor.receive(*x)
                    elif kind == "done":
                        self.busy = False
                        if self._restore_micro is not None and self.after_job is None:
                            self.stepper.micro = self._restore_micro   # the each-bid box's state, back after the run-through
                            self._restore_micro = None
                        if self.after_job is not None:   # the decision or run asked for mid-slice, now that the slice is done
                            k_, u_, lbl_ = self.after_job
                            self.after_job = None
                            self.run(self._step, k_, u_, lbl_)
                        elif self.auto_focus and self.pending:   # a step that never paused: its first event focused at once
                            self.auto_focus = False
                            self.show_focus(self.pending.pop(0))
            except queue.Empty:
                pass
            self.after(100, self.poll)

        def show(self):
            snap = self.snap or {}
            for name, txt in self.panes.items():
                txt.delete("1.0", "end")
                txt.insert("end", (snap.get("panes") or {}).get(name, ""))
            self.info.config(text=f"{snap.get('info', '')}{NL}FEN {snap.get('fen', '')}")
            self.draw()

        def draw(self):
            c = self.canvas
            c.delete("all")
            snap = self.snap or {}
            b = chess.Board(snap.get("fen") or chess.STARTING_FEN)
            lm = chess.Move.from_uci(snap["last"]) if snap.get("last") else None
            king = b.king(b.turn) if b.is_check() else None
            gerund_at, home_at = snap.get("gerund_at") or {}, snap.get("home_at") or {}

            def xy(sq):
                f, r = chess.square_file(sq), chess.square_rank(sq)
                return MARGIN + f * SQ, MARGIN + (7 - r) * SQ
            ft = self.focus_territory or {}
            tint = ft.get("tint") or {}
            obj = set(ft.get("squares") or ())
            for sq in chess.SQUARES:
                x, y = xy(sq)
                light = (chess.square_file(sq) + chess.square_rank(sq)) % 2 == 1
                col = "#9eabb8" if light else "#64748a"
                if lm and sq in (lm.from_square, lm.to_square):
                    col = "#b3b98a" if light else "#848c5c"
                if sq == king:
                    col = "#c95454"
                tn = tint.get(chess.square_name(sq))
                if tn and tn != "none":   # who presses the square: mine green, theirs red, shared amber (the control picture)
                    col = {"mine": ("#8fbf96" if light else "#5f8f66"), "theirs": ("#c48a8a" if light else "#945a5a"),
                           "shared": ("#c9b27a" if light else "#99824a")}[tn]
                c.create_rectangle(x, y, x + SQ, y + SQ, fill=col, outline="")
                if chess.square_name(sq) in obj:
                    c.create_rectangle(x + 2, y + 2, x + SQ - 2, y + SQ - 2, outline="#ffffff", width=2)
                p = b.piece_at(sq)
                if p:
                    s = p.symbol().lower()
                    cx, cy = x + SQ / 2, y + SQ / 2 + 2
                    if p.color:
                        c.create_text(cx, cy, text=GLYPH[s], font=("Segoe UI Symbol", 38), fill="white")
                        c.create_text(cx, cy, text=OUTLINE[s], font=("Segoe UI Symbol", 38), fill="black")
                    else:
                        c.create_text(cx, cy, text=GLYPH[s], font=("Segoe UI Symbol", 38), fill="black")
                    gd = gerund_at.get(sq)
                    if gd:
                        col_ = GERUND_COLOURS.get(gd, FG)
                        text_ = gd + (" · dev" if home_at.get(sq) == "developed" else "")
                        c.create_rectangle(x + 2, y + SQ - 14, x + SQ - 2, y + SQ - 2, fill="#16171a", outline=col_)
                        c.create_text(x + SQ / 2, y + SQ - 8, text=text_, font=("Segoe UI", 6, "bold"), fill=col_)
            for i in range(8):
                c.create_text(MARGIN + i * SQ + SQ / 2, MARGIN + 8 * SQ + 12, text="abcdefgh"[i], font=("Segoe UI", 10), fill=DIM)
                c.create_text(MARGIN / 2, MARGIN + i * SQ + SQ / 2, text=str(8 - i), font=("Segoe UI", 10), fill=DIM)
            seen = {}
            for u, col, kk, in_play in snap.get("arrows") or []:
                try:
                    mv = chess.Move.from_uci(u)
                except ValueError:
                    continue
                x0, y0 = xy(mv.from_square)
                x1, y1 = xy(mv.to_square)
                off = seen.get(u, 0) * 5
                seen[u] = seen.get(u, 0) + 1
                c.create_line(x0 + SQ / 2 + off, y0 + SQ / 2 + off, x1 + SQ / 2 + off, y1 + SQ / 2 + off,
                              fill=col, width=4 if in_play else 2, arrow="last",
                              dash=() if in_play else (4, 3))
            for u, col, style in (ft.get("arrows") or [])[:24]:   # the territory's arrows
                try:
                    mv = chess.Move.from_uci(u)
                except ValueError:
                    continue
                x0, y0 = xy(mv.from_square)
                x1, y1 = xy(mv.to_square)
                c.create_line(x0 + SQ / 2, y0 + SQ / 2, x1 + SQ / 2, y1 + SQ / 2, fill=col, width=3, arrow="last",
                              dash=() if style == "solid" else (5, 3))
            if self.focus_move:   # the focused event's move, bold (D13)
                try:
                    mv = chess.Move.from_uci(self.focus_move)
                    x0, y0 = xy(mv.from_square)
                    x1, y1 = xy(mv.to_square)
                    c.create_line(x0 + SQ / 2, y0 + SQ / 2, x1 + SQ / 2, y1 + SQ / 2, fill="#ffffff", width=6, arrow="last")
                except ValueError:
                    pass

        def close(self):
            try:
                if self.stepper is not None:
                    self.stepper.micro = False
                    self.stepper.gate.set()   # (a seam waiting for a step must not outlive the window)
            except Exception:
                pass
            try:
                if self.opp is not None:
                    self.opp.quit()
            except Exception:
                pass
            try:
                js = sys.modules.get("js")
                if js is not None and getattr(js, "_eng", None) is not None:
                    js._eng.quit()
            except Exception:
                pass
            self.destroy()
            os._exit(0)

    app = Debugger()
    if driver is not None:
        app.after(500, lambda: driver(app))
    app.mainloop()


if __name__ == "__main__":
    main()
