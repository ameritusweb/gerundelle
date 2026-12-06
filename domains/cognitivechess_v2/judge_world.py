"""The judge's world: a group of settings' tournaments at a decision, as a force world (the user, 2026-11-26: "turn the Gerundelle mind's
tournaments of the group into a custom 'force world' and use that. And it gains territory by finding a particular ordering of the moves that
most closely matches Stockfish"; "probably swapping; I don't think it has to be adjacent"; "pairs; only while it learns"; "make sure it
doesn't 'drift' from the standards set by chessv2 and zodiac").

The interface is the walking world's (zodiac/walk_world.py) and the chess world's: every reading a doing; the world never narrates, the mind
notices changes against what it last perceived; only legal pushes are offered; Principle 0 (in a push's slice only the thing pushed changes,
the rest lands the next slice); territory tracked by the world's give (as chess's plansworld.give), never a reward (DRIFT.md rule 10).

An episode is one decision: the candidate moves (each setting's #1 and #2 at its last tick, traces/judge_record.py) in an ordering, slot 1
first. The objects (each a doing):
   slot_<k>_backing   how many settings' last tick put the move in slot k first: chosen_by_<n>; none first, seconded_by_<n> (second);
                      else unbacked
   slot_<k>_trend     its rank from each setting's first lived tick to its last: rising (better in more settings than worse), falling,
                      or steady
   slot_<k>_binding   bound (its best entry at a last tick is a bound molecule, in some setting) or plain
   slot_<k>_commit    committed (its best entry is a commitment's first step, in some setting) or uncommitted
   press_<i>_<j>      the tournament force between slots i < j: pressing_up_<n>, n the settings whose last tick ranks slot j's move above
                      slot i's (a force from slot j onto slot i: forces())
   slot_<k>_<switch>  the switches its bid rested on, over the settings: deciding (without that part of its felt value it would stand
                      on the other side of its neighbour in a setting's ranking), or involved (a part); absent ones aren't shown
                      (SWITCH_OF: the switch behind each region of a felt value; the user, 2026-11-26, "switch effectiveness")
   pair_<i>_<j>       the territory: agreeing (Stockfish orders the two moves as slots i < j do, or ties them) or disagreeing — shown only
                      while it learns; in a game, unread
The pushes: lifts — lift_over_<i> raising a lower slot's move over slot i's, pushing lift_<i>_<k>of<s>_<backing> (named by where it
goes, the force on the two and the lifted move's backing: what recurs from one decision to the next); the object lifting in the push's
slice, then agreeing / disagreeing (Stockfish's verdict on the pair it set) while learning, lifted in a game. Waiting is no push.
What a swap does (effects_after): the pairs it flips — never whether they would then agree (the user, 2026-11-26, "2, flips only").
Objects are named by slot, not by move: a move's name never comes again, a slot's readings do (so what the mind learns carries over).

My choices (stated, to change):
- a rank in a setting's tournament: by the highest level the move's entries reach at that tick, then its best bid there;
- the first ordering: by backing (#1s, then #2s, then the mean rank over the settings): the group's consensus;
- an episode ends when the mind has let two slices pass without a push, or after 4 slices per candidate;
- the potential force of a swap, the chess world's scale (potential.py): 3 if every setting ranks the lower slot's move above, 2 if
  most do, 1 otherwise;
- Stockfish's ties (evals within 0.05) agree either way.
"""
import json
import os
import random

QUIET, PRESSED, HANGING = 1.0, 2.0, 3.0
TIE = 0.05
# The switch behind each part of a move's felt value (the user, 2026-11-26: "determine 'switch effectiveness', as to which switches were
# involved in the decision making"): the reading that names a region, by the region's form (my reading of plansworld.py / plans.py: where
# each region is produced). First match wins.
SWITCH_OF = (
    ("plan_tempo_", "TEMPO_READ"), ("plan_line_", "LINE_READ"), ("plan_via_", "ENABLE_READ"), ("plan_stopratio_", "ratio_plans_read"),
    ("plan_stopwin_", "win_plans_read"), ("plan_stopmate_", "mate_plans_gain"), ("plan_stopfork_", "myplans_read"),
    ("plan_stoppromote_", "myplans_read"), ("plan_pin_", "PIN_READ"), ("plan_discover_", "PIN_READ"), ("plan_promote_", "promote_read"),
    ("plan_fork_", "FORK_READ"), ("plan_square_", "square_plans"), ("plan_outpost_", "square_plans"), ("plan_piece_", "piece_plans"),
    ("_bearing_forkable", "forkable_read"), ("_bearing_trapped", "trapped_static"), ("_bearing_trading", "trading_read"),
    ("_bearing_traded", "traded_read"), ("_bearing_endangered", "endangered_now_lost"), ("_bearing_", "bearings_read"),
    ("center_", "center"), ("kingzone_", "kingzone"), ("dev_", "develop_read"), ("pawns_", "pawn_structure_read"),
    ("struct_", "structure_read"), ("cover_", "covers_read"), ("castling_", "castling_by_move"), ("way_", "block_forces_read"),
    ("standing_ratio", "ratio_read"), ("forced_mate", "mates_read"),
)


def switch_of(effect):
    for pat, sw in SWITCH_OF:
        if (effect.startswith(pat) if pat.endswith("_") and not pat.startswith("_") else pat in effect):
            return sw
    return "other_reading"


_ON_MEMO = {}
_PLAN_SQ = __import__("re").compile(r"^plan_[a-z]+_([a-h][1-8])_")
_BEARING = __import__("re").compile(r"^(white|black)_(pawn|knight|bishop|rook|queen|king)_[a-h][1-8]_bearing_")


def acted_on(fen, u, effect):
    """what an effect behind a candidate's felt value acts on: the piece on a plan's square once the move u is made ("empty" if none),
    a bearing's piece; None for an effect that names neither"""
    m = _BEARING.match(effect)
    if m:
        return m.group(2)
    m = _PLAN_SQ.match(effect)
    if not m:
        return None
    key = (fen, u, m.group(1), effect.startswith("plan_tempo_"))   # (a tempo plan's square reads apart from another plan's on it)
    if key not in _ON_MEMO:
        import chess
        b = chess.Board(fen)
        try:
            mv = chess.Move.from_uci(u)
            if mv in b.legal_moves:
                b.push(mv)
        except ValueError:
            pass
        pc = b.piece_at(chess.parse_square(m.group(1)))
        if pc is None and effect.startswith("plan_tempo_"):   # (plans.py, TEMPO_BY_PIECE on: a tempo plan is named by the piece of mine
            _ON_MEMO[key] = "king"                            #  it hits; one on an empty square is a check's, named by where the
        else:                                                 #  checking move lands — it acts on the king)
            _ON_MEMO[key] = chess.piece_name(pc.piece_type) if pc else "empty"
    return _ON_MEMO[key]


def felt_on(f, fen, u):
    """{switch: the kinds its part of the move's felt value acts on} (acted_on), over the felt value's lost and brought-back parts"""
    out = {}
    for part in ("lost", "back"):
        for e in (f.get(part) or {}):
            k = acted_on(fen, u, e)
            if k is not None:
                out.setdefault(switch_of(e), set()).add(k)
    return out


REST = ("resting", "hands", "holding")   # (cleancode/world.py's: a push too, go's pass)
RELATIVE_PAIRS = __import__("os").environ.get("RELATIVE_PAIRS", "0") == "1"   # (a lift's pairs lived in relative form, read in its
#   defense at its own trust: off — 33 decisions of s45, on its own top-1 13/33 against 15/33 off, pairs 58% against 60%, 2026-11-28)
LIFT_RECURRING = __import__("os").environ.get("LIFT_RECURRING", "0") == "1"   # (lifts named by the force's level and the backing's kind; off: 708 lift
#   concepts became 46, but the wants missed rose 29 -> 45 (38 with LIFT_EVERY_PAIR): the plan still found no way, 2026-11-28; on again
#   with RELATIVE_PAIRS: a lift's lived pair+0_<state> pools only if the lift's own concept recurs)
LIFT_EVERY_PAIR = __import__("os").environ.get("LIFT_EVERY_PAIR", "0") == "1"   # (lifts named by their distance too; off: not the cause — every pair
#   was reachable without it once give let go of the pairs a decision hasn't, 2026-11-28)
CLEAR_AT_EPISODE = __import__("os").environ.get("CLEAR_AT_EPISODE", "1") == "1"   # (a decision's pair wants cleared at the next: give, 2026-11-28)
SETTLE = 3   # (slices with everything held and nothing lifted before a decision is done: cleancode's number)
TIME = "time+0_gained"


def felt_parts(f):
    """{switch: its signed share of the move's felt value} from one tick's parts (lost negative, brought back positive; captures,
    the tool and tension their own switches: trade_gains, tool_use, slider_tension)."""
    out = {}
    for e, v in (f.get("lost") or {}).items():
        out[switch_of(e)] = out.get(switch_of(e), 0.0) - v
    for e, v in (f.get("back") or {}).items():
        out[switch_of(e)] = out.get(switch_of(e), 0.0) + v
    for k, sw in (("captures", "trade_gains"), ("tool", "tool_use"), ("tension", "slider_tension")):
        if f.get(k):
            out[sw] = out.get(sw, 0.0) + f[k]
    return out


def _rank(ticks_lv, move_of):
    """{move: (level reached, best bid there)} for one tick's tournament."""
    out = {}
    for li, lv in enumerate(ticks_lv):
        for i, v in lv["bids"].items():
            u = move_of(i)
            if u is None:
                continue
            cur = out.get(u)
            if cur is None or (li, v) > cur:
                out[u] = (li, v)
    return out


def load_episode(d):
    """One recorded decision (traces/judge/<pos>): the candidates, each one's tournament readings, Stockfish's evals."""
    import sys as _s
    _s.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "traces"))
    import judge_record as jm
    sf = json.load(open(os.path.join(d, "sf.json")))
    cands = list(sf["candidates"])
    per = []
    for f in sorted(os.listdir(d)):
        if f.endswith(".json") and f != "sf.json":
            rec = json.load(open(os.path.join(d, f)))
            ts = [t["levels"] for t in rec["tournaments"] if t["levels"]]
            if ts:
                felt = next((t.get("felt") or {} for t in reversed(rec["tournaments"]) if t["levels"]), {})
                per.append((ts, felt))
    info = {u: dict(first=0, second=0, ranks=[], better=0, worse=0, bound=False, committed=False, switch={}, switch_on={}, gap={})
            for u in cands}
    beats = {}   # (a, b) -> settings whose last tick ranks a above b
    for ts, felt in per:
        last = _rank(ts[-1], jm.move_of)
        firstr = _rank(ts[0], jm.move_of)
        order = sorted(last, key=lambda u: last[u], reverse=True)
        order0 = sorted(firstr, key=lambda u: firstr[u], reverse=True)
        pos = {u: k for k, u in enumerate(order)}
        pos0 = {u: k for k, u in enumerate(order0)}
        for u in cands:
            if u not in pos:
                continue
            x = info[u]
            x["ranks"].append(pos[u])
            if pos[u] == 0:
                x["first"] += 1
            elif pos[u] == 1:
                x["second"] += 1
            if u in pos0 and pos[u] != pos0[u]:
                x["better" if pos[u] < pos0[u] else "worse"] += 1
            best_id = max((i for i in ts[-1][last[u][0]]["bids"] if jm.move_of(i) == u), key=lambda i: ts[-1][last[u][0]]["bids"][i])
            x["bound"] |= "|" in best_id and not best_id.startswith("commit_push:")
            x["committed"] |= best_id.startswith("commit_push:")
        # switch effectiveness at this setting's last tick: involved (a part of the move's felt value), deciding (without that part
        # the move would stand on the other side of its neighbour in this setting's ranking, by felt value — my reading)
        tot = {u: sum(felt_parts(felt.get(u) or {}).values()) for u in order}
        for u in cands:
            if u not in pos or u not in felt:
                continue
            k = pos[u]
            above = order[k - 1] if k > 0 else None
            below = order[k + 1] if k + 1 < len(order) else None
            for sw, x in felt_parts(felt[u]).items():
                if not x:
                    continue
                dec = (below is not None and tot[u] >= tot[below] and tot[u] - x < tot[below]) or                       (above is not None and tot[u] <= tot[above] and tot[u] - x > tot[above])
                cur = info[u]["switch"].get(sw)
                info[u]["switch"][sw] = "deciding" if dec or cur == "deciding" else "involved"
            for sw, kinds in felt_on(felt[u], sf["fen"], u).items():   # (what each switch's part acts on)
                info[u]["switch_on"].setdefault(sw, set()).update(kinds)
            for fam, g in (felt[u].get("gap") or {}).items():   # (the SOV's hold on what the forces say the move does: the gap)
                if fam not in info[u]["gap"] or g[2] > info[u]["gap"][fam][2]:
                    info[u]["gap"][fam] = list(g)
        for a in cands:
            for b in cands:
                if a != b and a in pos and b in pos and pos[a] < pos[b]:
                    beats[(a, b)] = beats.get((a, b), 0) + 1
    return dict(name=os.path.basename(d), fen=sf["fen"], cands=cands, info=info, beats=beats, settings=len(per),
                stockfish=sf["stockfish"])


class Judging:
    """The judge's world over a sequence of episodes (recorded decisions); learning: the pairs' territory shown (Stockfish's order),
    else unread."""
    horizon = 2   # the push's slice, and the slice what follows from it lands in (walk_world's)
    still = True   # nothing moves unless the mind pushes (walk_world's)
    unclaimable = ("slot_", "press_", "lift_")   # (the readings are perceived, no one's to claim: only the pairs are territory — chess's
    #   unclaimable; 2026-11-26, the trace of g4_01: own:lost:slot_2_develop_read and its sadness, the mind holding its own readings)
    read_held = ("pair_",)   # (a pair held only by the world's reading of it, give's: never by claims — chess's read_held)
    gamma = 0.7    # (walk_world's)

    def __init__(self, dirs, learning=True, seed=0, passes=1):
        self.rng = random.Random(seed)
        self.learning = learning
        self.queue = []
        for p in range(passes):
            ds = list(dirs)
            if learning and p > 0:
                self.rng.shuffle(ds)
            self.queue += ds
        self.shown, self.pending, self.diffs, self.seen_only = {}, {}, [], set()
        self.t, self.slices, self.episodes, self.log = 0, 0, [], []
        self.ep = None
        self.next_episode()

    # -- an episode
    def next_episode(self):
        if self.ep is not None:
            self.episodes.append(dict(name=self.ep["name"], order=list(self.order), first=list(self.first_order),
                                      slices=self.ep_slices, swaps=self.ep_swaps, settled=getattr(self, "ep_settled", False)))
            self.ep_settled = False
        for o in list(self.shown):   # (what was there leaves view next slice)
            self.pending[o] = None
        if not self.queue:
            self.ep = None
            return
        self.ep = load_episode(self.queue.pop(0))
        info = self.ep["info"]
        self.order = sorted(self.ep["cands"], key=lambda u: (-info[u]["first"], -info[u]["second"],
                                                             sum(info[u]["ranks"]) / max(1, len(info[u]["ranks"])) if info[u]["ranks"] else 99))
        self.first_order = list(self.order)
        self.ep_slices = self.ep_swaps = self.idle = 0
        self.revealed = set()
        self.lift_state = {}   # (a lift made: lifting in its slice, then agreeing / disagreeing — Stockfish's verdict on the pair it set,
        #                        while learning — or lifted, in a game)
        self.serial = getattr(self, "serial", 0) + 1
        for o, st in self.view().items():
            self.pending[o] = st

    def done(self):
        return self.ep is None

    # -- readings
    def view(self):
        ep, info, n = self.ep, self.ep["info"], len(self.order)
        out = {}
        for k, u in enumerate(self.order, 1):
            x = info[u]
            out[f"slot_{k}_backing"] = (f"chosen_by_{x['first']}" if x["first"] else f"seconded_by_{x['second']}" if x["second"]
                                        else "unbacked")
            out[f"slot_{k}_trend"] = "rising" if x["better"] > x["worse"] else "falling" if x["worse"] > x["better"] else "steady"
            out[f"slot_{k}_binding"] = "bound" if x["bound"] else "plain"
            out[f"slot_{k}_commit"] = "committed" if x["committed"] else "uncommitted"
            for sw, st in x["switch"].items():   # (the switches its bid rested on: involved or deciding; one not shown is absent)
                out[f"slot_{k}_{sw}"] = st
                on = x.get("switch_on", {}).get(sw)
                if on:   # (what that part acts on: a tempo plan on a pawn reads apart from one on a piece)
                    out[f"slot_{k}_{sw}_on"] = "acting_on_" + "+".join(sorted(on))
            for fam, g in (x.get("gap") or {}).items():   # (what the forces say the move does to each family, how much the child feels it,
                w_ = g[2]                                  #  and how the child's SOV holds it: lived, told, untested, refuted, unknown)
                size = "slight" if w_ < 1 else "some" if w_ < 3 else "much" if w_ < 10 else "decisive"   # (my bins)
                out[f"slot_{k}_{fam}_felt"] = f"{g[0]}_{size}"
                out[f"slot_{k}_{fam}_held"] = g[1]
        for i in range(1, n + 1):
            for j in range(i + 1, n + 1):
                a, b = self.order[i - 1], self.order[j - 1]
                out[f"press_{i}_{j}"] = f"pressing_up_{ep['beats'].get((b, a), 0)}"
                if self.learning and f"pair_{i}_{j}" in self.revealed:   # (a pair is seen only once a swap of the mind's has flipped
                    sa, sb = ep["stockfish"][a], ep["stockfish"][b]       #  it, while learning: its state the outcome; never in a game)
                    out[f"pair_{i}_{j}"] = "agreeing" if sa >= sb - TIE else "disagreeing"
        for i, j, o in self.lifts():   # (each lift on offer, pressing; one made shows what followed it, for the episode)
            out[o] = "pressing"
        out.update(self.lift_state)
        out["hands"] = "holding"
        return out

    def held_all(self):
        """everything holds (only while learning: the world reads Stockfish as cleancode's reads the tests): slot 1's move is the best
        of the candidates — every pair_1_<j> agreeing"""
        if not self.learning or self.ep is None or len(self.order) < 2:
            return False
        return all(self.agreeing(1, j) for j in range(2, len(self.order) + 1))

    def tick_name(self):
        return f"tick_{getattr(self, 'gained', 0)}"

    def agreeing(self, i, j, order=None):
        """Stockfish's verdict on slots i < j of an ordering (only while learning: the territory, and the assumption's test)."""
        order = order or self.order
        sa, sb = self.ep["stockfish"][order[i - 1]], self.ep["stockfish"][order[j - 1]]
        return sa >= sb - TIE

    def forces(self):
        """Each tournament force shown: press_<i>_<j> on pair_<i>_<j>, the order of the two slots it presses (Params.force_support: a
        want for the pair supported by the force on it, as zodiac's sides support a want for a location)."""
        return [(o, "pair_" + o[len("press_"):]) for o in self.shown if o.startswith("press_")]

    @staticmethod
    def locations(o):
        """The pairs are what an unknown is (Params.unknown_slots): territory not yet seen."""
        return o.startswith("pair_")

    @staticmethod
    def unknown_state(b, a, st):
        """The state an unknown pair would be wanted in: agreeing (its want; Params.unknown_slots)."""
        return f"{b}_agreeing"

    def pairs(self):
        n = len(self.order) if self.ep is not None else 0
        return [f"pair_{i}_{j}" for i in range(1, n + 1) for j in range(i + 1, n + 1)]

    def states(self, tree=None):
        return dict(self.shown)

    def backing(self, u):
        x = self.ep["info"][u]
        return f"chosen_by_{x['first']}" if x["first"] else f"seconded_by_{x['second']}" if x["second"] else "unbacked"

    def lifts(self):
        """The lifts on offer: (i, j, its object) — slot j's move raised over slot i's, named by where it goes and its readings: the
        force on the two (k of the s settings rank the lower above) and the lifted move's backing (lift_<i>_<k>of<s>_<backing>). Two lifts
        alike in a decision: the nearer one only (my choice)."""
        n, s = len(self.order), self.ep["settings"]
        out, seen = [], set()
        for i in range(1, n + 1):
            for j in range(i + 1, n + 1):
                k = self.ep["beats"].get((self.order[j - 1], self.order[i - 1]), 0)
                force_ = (("hanging" if k == s else "pressed" if k * 2 > s else "quiet") if LIFT_RECURRING else f"{k}of{s}")
                back_ = self.backing(self.order[j - 1])
                if LIFT_RECURRING:   # (the force as potentials() reads it, the backing's kind without its count: names that recur — first
                    back_ = back_.split("_by_")[0]   # k of s, s growing with the child's library, and the backing's count: 708 lift concepts
                    #   in 12 decisions, each met once, so no lift on offer was ever one the judge had lived — no way to a pair, 2026-11-28)
                o = (f"lift_{i}_by{j - i}_{force_}_{back_}" if LIFT_EVERY_PAIR   # (the distance too, which recurs:
                     else f"lift_{i}_{force_}_{back_}")   # every pair a lift of its own name; first two alike kept the
                if o not in seen:                                                   # nearer only, and 28 of 44 wants, 2026-11-28, were on pairs
                    #                                                                 no lift on offer could flip: never shown, never met)
                    seen.add(o)
                    out.append((i, j, o))
        return out

    def invitations(self, tree=None):
        """A lift pushes its own object (lift_over_<i>, lift_<i>_<k>of<s>_<backing>): named by what recurs, so the push and what follows it
        are the same concepts from one decision to the next (the user, 2026-11-26, "both": conflation and contradiction pool across
        decisions; first a swap was named by its slots and its force count, ~250 concepts with a few tries each)."""
        if self.ep is None:
            return []
        self._ij = {}
        out = []
        for i, j, o in self.lifts():
            self._ij[(f"lift_over_{i}", o)] = (i, j)
            out.append((f"lift_over_{i}", o, "pressing"))   # (an offer reads pressing: a verdict seen is a change, never in a push's name)
        out.append(REST)
        return out

    def ij(self, inv):
        """The slots a lift on offer swaps."""
        if (inv[0], inv[1]) not in getattr(self, "_ij", {}):
            self.invitations()
        return self._ij.get((inv[0], inv[1]))

    def potentials(self):
        """push id -> its potential force (potential.py's scale): how many settings rank the lower slot's move above the higher's."""
        if self.ep is None:
            return {}
        out = {}
        s = max(1, self.ep["settings"])
        for inv in self.invitations():
            if inv == REST:
                out[f"{inv[0]}_push:{inv[1]}_{inv[2]}"] = QUIET
                continue
            i, j = self.ij(inv)
            up = self.ep["beats"].get((self.order[j - 1], self.order[i - 1]), 0)
            f = HANGING if up == s else PRESSED if up * 2 > s else QUIET
            out[f"{inv[0]}_push:{inv[1]}_{inv[2]}"] = f
        return out

    def effects_after(self, inv):
        """What a push does, as the forces say (the chess world's effects_after; the user, 2026-11-26, "2, flips only"): a swap of slots
        i < j flips the order of i and j, and of each against every slot between them — pair_<i>_<j>_flipped, pair_<i>_<k>_flipped,
        pair_<k>_<j>_flipped. Never whether a flipped pair would then agree: that is the mind's to learn from its own record. Waiting
        changes nothing."""
        if inv == REST:   # (resting while everything holds: the next tick gained, as the forces say — cleancode's)
            return {f"{self.tick_name()}_gained"} if self.held_all() else set()
        if inv is None or not str(inv[0]).startswith("lift_over_") or self.ij(inv) is None:
            return set()
        i, j = self.ij(inv)
        out = {f"pair_{i}_{j}_flipped"}
        for k in range(i + 1, j):
            out |= {f"pair_{i}_{k}_flipped", f"pair_{k}_{j}_flipped"}
        return out

    def reaches(self, inv):
        if inv == REST:
            return {"hands"}
        i, j = self.ij(inv) or (0, 0)
        return {inv[1], f"pair_{i}_{j}", f"slot_{i}_backing", f"slot_{j}_backing"}

    lived_relative = RELATIVE_PAIRS   # (SovAgent.watch: what followed a push also filed in its relative form, through lived_rel)

    def relative_reach(self, invs):
        """(SovAgent.defense_now) each lift on offer -> the pair it lifts over, by the forces (what it flips: told already), with its
        relative name and the states its lived record names: {push id: [("pair+0", pair_<i>_<j>, (agreeing, disagreeing))]}"""
        if not RELATIVE_PAIRS or self.ep is None:
            return {}
        from force_world import inv_id
        out = {}
        for inv in (invs.values() if isinstance(invs, dict) else invs):
            if not isinstance(inv, tuple) or not str(inv[0]).startswith("lift_over_"):
                continue
            ij = self.ij(inv)
            if ij is not None:
                out[inv_id(inv)] = [("pair+0", f"pair_{ij[0]}_{ij[1]}", ("agreeing", "disagreeing"))]
        return out

    def lived_rel(self, effect, inv):
        """A pair's change named relative to the lift that made it (chess's lived_rel, the user, 2026-11-28, "Why not?"): pair+0_<state>
        the pair it lifted over (slots i and j), pair+in_<state> a pair it flipped between them; None for anything else. So what the
        judge lives of a kind of lift pools across pairs and decisions (first named by slots, pair_1_6, which don't recur)."""
        import re
        m = re.match(r"^pair_(\d+)_(\d+)_(agreeing|disagreeing)$", str(effect))
        ij = (self.__dict__.get("_made_ij") or {}).get((inv[0], inv[1])) if inv is not None and len(inv) > 1 else None
        if not m or ij is None:
            return None
        p, q, state = int(m.group(1)), int(m.group(2)), m.group(3)
        i, j = ij
        if (p, q) == (i, j):
            return f"pair+0_{state}"
        if (p == i and i < q < j) or (q == j and i < p < j):
            return f"pair+in_{state}"
        return None

    # -- territory, as the world gives it (plansworld.give's form)
    @staticmethod
    def is_pair(o):
        return o.startswith("pair_")

    # -- acting
    def renew(self):
        """The episode ends (run before the mind perceives, as walk_world.renew ends a trip): the mind has let two slices pass without a
        push, or 4 slices a candidate have gone by (my choices); the next decision comes into view."""
        if self.ep is None:
            return
        if getattr(self, "closing", False):   # (a slice after it was done: cleancode's)
            self.closing = False
            self.next_episode()
            return
        settled = self.idle >= SETTLE and (self.held_all() or not self.learning)
        if settled or self.ep_slices >= 4 * len(self.order):
            self.ep_settled = settled
            self.closing = True

    def later(self):
        now = self.view()
        for o in list(self.shown):
            if o not in now and o.startswith(("slot_", "lift_")):
                self.pending[o] = None
        for o, st in now.items():
            if self.shown.get(o) != st:
                self.pending[o] = st

    def act(self, inv=None, hold=False):
        offered = self.invitations()   # (legal as offered when the mind chose: what lands now comes after its choice)
        self._ij_offered = dict(getattr(self, "_ij", {}))
        diffs, self.seen_only = [], set()
        for o, to in sorted(self.pending.items(), key=lambda x: x[0]):   # what followed the last slice's push lands now
            frm = self.shown.get(o, "unseen")
            if to is None or frm == "unseen":
                self.seen_only.add(o)
            if to is None:
                self.shown.pop(o, None)
                diffs.append(f"{o}: {frm} -> unseen")
            else:
                self.shown[o] = to
                diffs.append(f"{o}: {frm} -> {to}")
        self.pending = {}
        for o, v in list(self.lift_state.items()):   # (a verdict is seen once, as the change: then the object is pressing again where it
            if self.shown.get(o) == v:              #  is still on offer, else out of view — next slice)
                del self.lift_state[o]
                self.pending[o] = "pressing" if o in {x for _, _, x in self.lifts()} else None
        self.slices += 1
        legal = inv is not None and self.ep is not None and inv in offered and inv != REST
        if inv is not None:
            self.log.append((self.t, inv[0], inv in offered))
        if self.ep is not None:
            self.ep_slices += 1
        if legal:
            i, j = self._ij_offered[(inv[0], inv[1])]
            self.__dict__.setdefault("_made_ij", {})[(inv[0], inv[1])] = (i, j)   # (the slots it swapped, for lived_rel at the watch's end)
            flips = self.effects_after(inv)
            self.order[i - 1], self.order[j - 1] = self.order[j - 1], self.order[i - 1]
            diffs.append(f"{inv[1]}: {self.shown.get(inv[1])} -> lifting")   # (the thing pushed changes in the push's slice)
            self.shown[inv[1]] = "lifting"
            self.lift_state[inv[1]] = (("agreeing" if self.agreeing(i, j) else "disagreeing") if self.learning else "lifted")
            self.ep_swaps += 1
            self.idle = 0
            if self.learning:
                self.revealed |= {e[: -len("_flipped")] for e in flips}
            self.later()
        elif self.ep is not None:
            self.idle += 1
        if not legal and self.ep is not None and not getattr(self, "closing", False) and self.held_all():   # time territory: a tick gained
            tick = self.tick_name()
            self.gained = getattr(self, "gained", 0) + 1
            diffs.append(f"{tick}: unseen -> gained")
            self.shown[tick] = "gained"
            self.pending[tick] = None   # (the slice after, out of view: kept, not gone)
        self.diffs = diffs
        self.t += 1
        return diffs


def give(a, w):
    """The pairs as territory (the user: "it gains territory by finding a particular ordering of the moves that most closely matches
    Stockfish"; "pairs"): each pair shown agreeing is held, disagreeing lost (track_region, as chess's give tracks its regions); unread
    pairs (a game) are left as they were. At an episode's start every pair of it is unknown, wanted agreeing (Params.unknown_slots; the
    user, 2026-11-26, "build all three"): first the rows kept the last episode's states, and a game's swaps were felt against them."""
    terr = a.mind.territory
    if w.ep is not None and a.__dict__.get("_judge_serial") != w.serial:
        a._judge_serial = w.serial
        if CLEAR_AT_EPISODE:   # the wants on the last decision's pairs, for a scene that is gone (Params.reset_clears_plan's "cleared"):
            def stale_(g):     # first they stood into the next decision, and its pair of the same name (pair_3_5: slots 3 and 5 in every
                return isinstance(g, str) and w.is_pair(g.rsplit("_", 1)[0])   # decision) met them — credit crossing by name, 2026-11-28
            plan_ = [g for g in [a.goal, *a.stack] if stale_(g)]
            open_ = [k[1] for k in ((a.__dict__.get("_improve") or {}).get("open") or {}) if k[0] == "want" and stale_(k[1])]
            gone_ = list(dict.fromkeys(plan_ + open_))
            if gone_:
                a.sub_log.extend((a.mind.t, g, "cleared") for g in gone_)
            if plan_:
                a.goal, a.stack, a.sub_since = None, [], a.mind.t
        for o in w.pairs():
            row = terr.row(o)
            row["tracked"], row["gone"], row["threatened"] = False, False, False
            row.pop("held_states", None)
            row["unknown"] = True
            row["unknown_states"] = {f"{o}_agreeing"}
            terr.given.discard(o)
        gone_pairs = []
        if CLEAR_AT_EPISODE:   # the pairs of an earlier, longer decision that this one hasn't (pair_2_10 in a 7-slot decision): let go, no
            now_ = set(w.pairs())   # longer unknown or wanted (first they stood wanted agreeing from the decision they were in, and 29 of 39
            for o, row in terr.rows.items():   # wants were set on pairs no lift could flip — not in the decision, 2026-11-28)
                if w.is_pair(o) and o not in now_ and (row.get("unknown") or row.get("tracked")):
                    row["tracked"], row["gone"], row["threatened"], row["unknown"] = False, False, False, False
                    row.pop("held_states", None)
                    row.pop("unknown_states", None)
                    terr.given.discard(o)
                    gone_pairs.append(o)
        terr.update(list(w.pairs()) + gone_pairs)
    if RELATIVE_PAIRS and "potential_pair+0_agreeing" not in terr.rows:   # a lift that makes its pair agree: owned from the start, so
        a.own_prediction("potential:pair+0_agreeing", True)                   # a lift making it is offered as a want (plansworld.give's
        #   struct+0 gain form; met through relative_wants_met by the lift's lived pair+0_agreeing, lived_rel), 2026-11-28
    for o in w.shown:   # time territory (cleancode's run.give): each tick gained the mind's for good
        if o.startswith("tick_"):
            a.track_region(o, True)
    for o, st in w.shown.items():
        if w.is_pair(o) and st in ("agreeing", "disagreeing"):
            a.track_region(o, st == "agreeing")
            a.mind.territory.rows[o]["held_states"] = {f"{o}_agreeing"}


def challenge_now(a, w, invs):
    """The judge's assumption, challenged while it learns (Params.challenge_assumptions; chess's assume.challenge_now; the user, 2026-11-26:
    "assumptions are about what matters to the decision"). Its reading (effects_after; the pairs it holds): every swap on offer flips a
    pair it holds agreeing — the order taken as settled, any change a loss. Stockfish (the test, only while learning) is asked whether some
    swap comes out at least even over the pairs it flips. Broken: -> {that swap's id: the held pairs the reading said it would lose}, set
    as a.assumption_breaks (SovAgent.defense_now adds it, at credulity, as a told gain), and why is written: the swap causes the pairs it
    would set agreeing (told), and "assumption:settled" is conditioned by each reading that sets the two swapped moves apart (worked): the
    resources the reading missed. Once per order (memo)."""
    a.assumption_breaks = {}
    if not w.learning or w.ep is None:
        return {}
    key = (w.serial, tuple(w.order))
    memo = a.__dict__.setdefault("_judge_assume", {})
    if key in memo:
        a.assumption_breaks = memo[key]
        return memo[key]
    rows = a.mind.territory.rows
    held = {o for o in w.pairs() if rows.get(o, {}).get("tracked") and not rows[o].get("gone")}
    from sov_agent import inv_id
    swaps = {inv_id(inv): inv for inv in invs.values() if str(inv[0]).startswith("lift_over_") and w.ij(inv)}
    loses = {c: {e[: -len("_flipped")] for e in w.effects_after(inv)} & held for c, inv in swaps.items()}
    out = {}
    if swaps and all(loses.values()):   # every swap breaks a pair it holds: the order taken as settled
        best = None
        for c, inv in swaps.items():
            i, j = w.ij(inv)
            after = list(w.order)
            after[i - 1], after[j - 1] = after[j - 1], after[i - 1]
            flipped = [e[: -len("_flipped")] for e in w.effects_after(inv)]
            gain = sum((1 if w.agreeing(*map(int, p.split("_")[1:]), order=after) else 0)
                       - (1 if w.agreeing(*map(int, p.split("_")[1:])) else 0) for p in flipped)
            if gain >= 0 and (best is None or gain > best[0]):
                best = (gain, c, inv, after, flipped)
        if best is not None:   # broken: a swap the reading took as a loss comes out at least even
            gain, c, inv, after, flipped = best
            und = a.mind.understanding
            out[c] = len(loses[c])
            for p in flipped:
                if w.agreeing(*map(int, p.split("_")[1:]), order=after):
                    und.add(c, "causes", f"{p}_agreeing", "told")
            i, j = w.ij(inv)
            for o, st in w.shown.items():   # the readings that set the two moves apart: what the reading missed
                if o.startswith(f"slot_{j}_"):
                    kind = o[len(f"slot_{j}_"):]
                    if w.shown.get(f"slot_{i}_{kind}") != st:
                        und.add("assumption:settled", "conditioned_by", f"resource:{kind}_{st}", "worked")
            a.__dict__.setdefault("assumption_log", []).append((a.mind.t, w.ep["name"], inv[0], gain, sorted(loses[c])))
    memo[key] = out
    a.assumption_breaks = out
    return out
