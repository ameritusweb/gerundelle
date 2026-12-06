"""Leela's advice as territory, hill-climbed per position through the mind's own tournament (the user, 2026-11-22: "it should take the
advice as default, and do hill climbing on the advice for each chess position"; "it should use the thought molecule tournament just
like everything else"; "it should apply the advice directly as territory in the territory register"; listening comes after the optimal
territory is found). intrinsic-motivation/leela_fit/LEELA_FIT.md, "The advice as territory".

The mind: the site's (chessduel.new_mind, accepting_patient, best_mind.SITE), every switch on, with the seven structure gerunds
(world.structures_read) and the advice as territory (world.advice_territory, plansworld.give), playing White against weak Leela
(engine_side lc0t:0.5:small, the current opponent). At each of its turns, strong Leela (BT3, 800 nodes) is asked, and whatever weak
Leela would play (the user, 2026-11-22: "the disagreement was only for gathering the advice ... what matters is what strong Leela would
do"):
  - the mind decides with the default advice, on a copy (mind, world, opponent deep-copied: every trial starts from the same mind);
  - the advice is climbed: each neighbour is one structure set to another form (gain, prevent, off), decided on a fresh copy; the step
    kept is the one that moves the tournament most toward strong's move (its top-level bid for strong's move against the best other's),
    until the mind picks strong's move or no step helps;
  - then the real game: the mind decides with the default advice and plays.
One JSON line per disagreement (out/climb_*.jsonl). python -u -X utf8 leela_climb.py --games 2 --out traces/climb/climb.jsonl"""
import argparse
import copy
import json
import os
import sys
import time

sys.setrecursionlimit(100000)
LF = __import__("paths").domain("intrinsic-motivation", "leela_fit")
sys.path.insert(0, LF)

import structures  # noqa: E402

# the default advice, read off the 50 games (leela_fit/conjunctions.py, at the 1,184 positions where strong's and weak's top moves
# differ: how many of each one's moves made the structure): strong more often, gain; less often, prevent
COUNTS = {"waking": (91, 144), "spending": (76, 97), "swinging": (92, 91), "seizing": (56, 60), "inviting": (417, 441),
          "inviting_by_capture": (112, 185), "quiet_growth": (168, 212)}
DEFAULT = {n: ("gain" if s > w else "prevent") for n, (s, w) in COUNTS.items()}
FORMS = ("gain", "prevent", "off", "gain_split", "prevent_split")   # (split: held as its parts, one region each; the user, 2026-11-22)
# the existing territory the climb may push down, strategically (the user, 2026-11-22: "but it can push down the existing territory,
# right? strategically"): the strategic profile's regions and the opponent's positional plans, and coverage (the user, "FIX IT":
# trace_climb_gap.py, game 0 ply 20, strong's c1g5 felt one region worse than its rivals for uncovering their plans on d4 and e4,
# which c1g5's pin makes empty; first left out with the piece safety). Left out (mine, to the user): the tactical plan kinds (piece,
# fork, pin, via, discover, promote), the draws and the bearings: the mind's piece safety
FAMILIES = ("center", "kingzone", "dev", "castling", "plan_square", "plan_outpost", "cover")
DEFAULT_FAMILIES = {f: "keep" for f in FAMILIES}
DECIDE_CAP = 60   # slices a decision may take (my cap)


def advice_of(cfg):
    return {n: f for n, f in cfg.items() if f != "off"}


def build(seed, half_moves):
    import best_mind
    from chessduel import WHITE, new_mind
    from engine_side import EngineSide
    from league import PROFILES
    from plansworld import give
    a, w = new_mind(WHITE, PROFILES["accepting_patient"], seed=seed, half_moves=half_moves)
    best_mind.apply(a, w, best_mind.SITE)
    w.structures_read = True
    w.advice_territory = advice_of(DEFAULT)
    w.shown = w.read()
    give(a, w)
    black = EngineSide(w, seed, "lc0t:0.5:small")
    return a, w, black


def decide(a, w, stop=None):
    """The mind's own decision, as evidence_vs_random's loop makes it: ticks until it moves (TURN_STEPS at most). -> (the move made as
    uci or None, the tournament's top-level bids at the slice it moved, the moves on offer by label)."""
    from plansworld import give, read_capture_passed, read_mate_passed
    w.actor = w.me_name   # (the seat's: the Leela games' positions seat the mind as either colour)
    n = w.moved
    labels = {lab.split(" ", 1)[0]: m.uci() for lab, m in w.offers().items() if " " in lab}
    for s_ in range(DECIDE_CAP):   # (until it moves: first TURN_STEPS, and the mind, watching longer, hadn't moved in 2 of 3 smoke
        #                            positions; evidence_vs_random's loop just carries the turn on)
        choice, rec = a.tick()
        read_mate_passed(a, choice)
        read_capture_passed(a, choice)
        give(a, w)
        if stop is not None and w.moved <= n and stop(s_, rec, labels):   # (early rejection: the caller's test on this slice)
            a._decided = dict(route=None, running=None, committed=False, winners=[], levels=[
                dict(lv.get("bids", {})) for lv in ((rec or {}).get("levels") or [])], early=s_)
            return None, {}, labels
        if w.moved > n:
            uci = str(choice[0]).split(" ", 1)[1] if choice and " " in str(choice[0]) else None
            levels = (rec or {}).get("levels") or [{}]
            top = levels[-1]
            a._decided = dict(route=a.__dict__.get("_route"), running=str(a.__dict__.get("running"))[:80] if a.__dict__.get("running")
                              else None, committed=bool(a.__dict__.get("committed")), winners=list(top.get("winners", [])),
                              levels=[dict(lv.get("bids", {})) for lv in levels])
            return uci, dict(top.get("bids", {})), labels
    a._decided = dict(route=None, running=None, committed=False, winners=[])
    return None, {}, labels


MOVE = __import__("re").compile(r"\b(\d{3}) ([a-h][1-8][a-h][1-8][qrbn]?)_push")
COMMIT = __import__("re").compile(r"^commit_push:.*_(\d{3})\s*$")


def move_of(key, labels):
    """The move a top-level push stands for: a move push, an experiment or question on one (exp:/q:/sov: ... <label> <uci>_push), or a
    commitment to a sequence beginning with it (commit_push:..._<label>). None for anything else (the trace of the opening: g2g4 won as
    an experiment, exp:causes:commit_push:...g2g4, while its plain move push tied at 1.8 with every other)."""
    m = MOVE.search(key)
    if m:
        return m.group(2)
    m = COMMIT.match(key)
    return labels.get(m.group(1)) if m else None


def kind_of(key):
    """A top-level push's kind (for commanding vs permissive wins, a reviewer's suggestion, 2026-11-22): move (a plain move push),
    commit (a commitment to a sequence beginning with the move), experiment (exp:/q:, an experiment or question on it), sov (the SOV's
    own reading of a push), other."""
    if key.startswith(("exp:", "q:")):
        return "experiment"
    if key.startswith("sov:"):
        return "sov"
    if key.startswith("commit_push:"):
        return "commit"
    if MOVE.match(key) or MOVE.search(key) and "_push:" in key and not key.startswith(("own:", "phase:", "meta:", "anti:")):
        return "move"
    return "other"


def molecules(bids, labels, chosen, strong, winners):
    """What won, per trial: the best push for the chosen move and for strong's, each (key, bid, kind); the top-level winners (first
    8)."""
    best = {}
    for k, v in bids.items():
        u = move_of(k, labels)
        if u in (chosen, strong) and (u not in best or v > best[u][1]):
            best[u] = (k[:80], round(v, 3), kind_of(k))
    return dict(chosen_by=best.get(chosen), strong_by=best.get(strong), winners=[x[:80] for x in winners[:8]])


def lean(bids, strong, labels):
    """How far the tournament leans to strong's move: the best bid of any push that would play it, less the best of any push that would
    play another move. None if nothing bids for it."""
    s, o = [], []
    for k, v in bids.items():
        u = move_of(k, labels)
        if u is not None:
            (s if u == strong else o).append(v)
    if not s:
        return None
    return max(s) - (max(o) if o else 0.0)


def level_lean(levels, strong, labels):
    """The lean at the highest level where strong's move is bid at all, with that level, and the rivals there: the moves bid there
    best, strong's excepted (first the top level only: in the opening strong's move never reached it, the lean was None at every trial,
    and no advice change could register; smoke4). -> (lean or None, [(rival uci, bid)])"""
    for i in range(len(levels) - 1, -1, -1):
        x = lean(levels[i], strong, labels)
        if x is not None:
            by = {}
            for k, v in levels[i].items():
                u = move_of(k, labels)
                if u is not None and u != strong and v > by.get(u, -1e9):
                    by[u] = v
            return (i, x), sorted(by.items(), key=lambda kv: -kv[1])[:RIVALS]
    return None, []


RIVALS = 3   # the rivals the guide reads, nearest first (my choice)
EARLY_AFTER, EARLY_MARGIN = 2, 1.0   # early rejection: from this slice on, a lean this much below the incumbent's ends the trial (mine)


def trial(a, w, black, cfg, strong, early=None):
    """A decision on a copy of the mind and world with the advice cfg. early: the incumbent's lean; with it, a trial whose lean falls
    EARLY_MARGIN below that from slice EARLY_AFTER on is stopped (rejected) before the mind moves. -> (move, lean)."""
    from plansworld import give
    import dill   # (not copy.deepcopy: it shares functions, and the world's act and in_their_shoes are closures over the original mind and
    #              world, so a copy's moves were played on the original — check_climb_copy.py; dill copies closures with what they hold)
    a2, w2, _ = dill.loads(dill.dumps((a, w, black), recurse=True)) if black is not None else (*dill.loads(dill.dumps((a, w), recurse=True)), None)
    w2.advice_territory = advice_of({n: f for n, f in cfg.items() if n in structures.NAMES})
    w2.territory_off = {f for f in FAMILIES if cfg.get(f) == "off"} or None
    w2.shown = w2.read()
    give(a2, w2)
    a2._route = None
    stop = None
    if early is not None:
        def stop(s_, rec, labels):
            if s_ < EARLY_AFTER:
                return False
            ln_, _ = level_lean([dict(lv.get("bids", {})) for lv in ((rec or {}).get("levels") or [])], strong, labels)
            return score(ln_) < (early[0], early[1] - EARLY_MARGIN)
    mv, bids, labels = decide(a2, w2, stop)
    d = a2._decided
    mol = molecules(bids, labels, mv, strong, d["winners"])
    mol.update(route=d["route"], running=d["running"], committed=d["committed"], early=d.get("early"))
    ln, rivals = level_lean(d.get("levels") or [], strong, labels)
    mol.update(lean_level=ln and ln[0], top_levels=len(d.get("levels") or []), rivals=[(u, round(v, 3)) for u, v in rivals])
    trial.last = mol
    return mv, ln


def score(ln):
    """A trial's lean as the climb compares it: the level strong's move reached first, then its margin there; never bid, lowest."""
    return (-1, -1e9) if ln is None else ln


def climb(a, w, black, strong, max_steps):
    cfg = dict(DEFAULT)
    mv, ln = trial(a, w, black, cfg, strong)
    path = [dict(cfg=dict(cfg), move=mv, lean=ln, molecules=trial.last)]
    trials = 1
    tried = []   # (every neighbour decided: its step, move, lean and what won — the raw material for clustering)
    for _ in range(max_steps):
        if mv == strong:
            break
        best = None
        for n in structures.NAMES:
            for f in FORMS:
                if f == cfg[n]:
                    continue
                c2 = dict(cfg, **{n: f})
                m2, l2 = trial(a, w, black, c2, strong)
                trials += 1
                tried.append(dict(step=(n, f), move=m2, lean=l2, molecules=trial.last))
                key = (m2 == strong, score(l2))
                if best is None or key > best[0]:
                    best = (key, c2, m2, l2, (n, f), trial.last)
                if m2 == strong:
                    break
            if best and best[2] == strong:
                break
        cur = (mv == strong, score(ln))
        if best is None or best[0] <= cur:
            break
        _, cfg, mv, ln, step, mol = best
        path.append(dict(cfg=dict(cfg), move=mv, lean=ln, step=step, molecules=mol))
    return dict(found=mv == strong, cfg=cfg, path=path, trials=trials, tried=tried)


def predicted_structures(w):
    """Every structure each move on offer would make, as the world predicts it (structures.predicted keeps them: _struct_pred). Read
    once on the original, which also pre-warms its plan memo, so every copy carries the position's readings instead of recomputing
    them (the readings don't depend on the advice). -> {uci: frozenset of names}"""
    w.actor = w.me_name   # (the moves on offer are the seat's only while it is the actor)
    w.shown = w.read()
    w.push_predictions()
    h = w.board.zobrist_hash()
    return {u: dict(c) for (hh, u), c in (w.__dict__.get("_struct_pred_counts") or {}).items() if hh == h}   # (counts: instances)


def predicted_families(a, w):
    """What each move on offer would do to each existing territory family, as the register feels it (SovAgent.defense_now's own
    reading, broken down by family): over the move's predicted effects (effects_after, every family at stake), a held region it
    changes is a loss of the region's weight; a lost or contested region brought back to a state it was held in, a regain; with
    contested_losses, a contested region (of those the world names) taken to a state it was never held in, a loss. First only whether a
    family was touched: nearly every move touches plan_square, strong's and its rivals' alike, and nothing separated them.
    -> {uci: {family: net felt (regains - losses)}}"""
    from plansworld import family_of
    rows = a.mind.territory.rows
    weigh = a.region_weigher()
    only = getattr(w, "contested_loss_regions", None)
    keep_off, w.territory_off = w.territory_off, None
    out = {}
    try:
        for inv in w.invitations():
            if " " not in str(inv[0]):
                continue
            uci = str(inv[0]).split(" ", 1)[1]
            net = {}
            for r, es in _by_region(a, w.effects_after(inv)).items():
                f = family_of(r)
                if f not in FAMILIES:
                    continue
                row = rows.get(r, {})
                hs = row.get("held_states") or ()
                v = 0.0
                if row.get("holder") == "mine":
                    v -= weigh(r)
                elif row.get("holder") in ("lost", "contested") and any(e in hs for e in es):
                    v += weigh(r)
                if a.mind.p.contested_losses and row.get("holder") == "contested" and (only is None or r in only) \
                        and any(e not in hs for e in es):
                    v -= weigh(r)
                if v:
                    net[f] = net.get(f, 0.0) + v
            out[uci] = net
    finally:
        w.territory_off = keep_off
    return out


def _by_region(a, effects):
    out = {}
    for e in effects:
        out.setdefault(a.owner_of(e), []).append(e)
    return out


def guided(a, w, black, strong, max_rounds=6, early=False):
    """The climb guided by the mind's own predictions (the user, 2026-11-22, "do it all"): an advice change can only shift the
    tournament between strong's move and a rival where the two would make different structures. Each round reads the rivals the last
    trial's tournament bid nearest strong's move (and the move chosen): a structure strong's move would make and a rival's wouldn't
    votes gain, one a rival's would and strong's wouldn't votes prevent. The votes' forms together are tried first; if that doesn't
    move the tournament toward strong's move, each voted change alone; the best that does is kept. It ends when the mind picks strong's
    move, when no structure separates strong's move from its rivals (`unseparated`: the advice can't reach it), when the advice
    already points every voted way (`saturated`), or when no tried change helps (`stuck`). The tournament decides every trial."""
    pred = predicted_structures(w)   # {uci: {structure: instances}}
    fam = predicted_families(a, w)
    CS = pred.get(strong, {})
    S = frozenset(n for n, c in CS.items() if c)
    FS = fam.get(strong, {})
    cfg = dict(DEFAULT, **DEFAULT_FAMILIES)
    mv, ln = trial(a, w, black, cfg, strong)
    path = [dict(cfg=dict(cfg), move=mv, lean=ln, molecules=trial.last)]
    tried, trials, why = [], 1, None
    for _ in range(max_rounds):
        if mv == strong:
            why = "found"
            break
        rivals = [u for u in [mv] + [u for u, _ in path[-1]["molecules"].get("rivals", [])] if u and u != strong]
        rivals = list(dict.fromkeys(rivals))[:RIVALS + 1]
        votes = {}
        for r in rivals:
            CR = pred.get(r, {})
            for n in structures.NAMES:   # by instances (split: the user, 2026-11-22): strong's move making more of it votes it a gain,
                d = CS.get(n, 0) - CR.get(n, 0)   # held split so each part weighs; the rival's making more votes it prevented, split
                if d > 0:                         # once prevent is already held and the gap stays
                    votes.setdefault(n, {})["gain_split"] = votes.setdefault(n, {}).get("gain_split", 0) + 1
                elif d < 0:
                    f_ = "prevent_split" if cfg[n] == "prevent" else "prevent"
                    votes.setdefault(n, {})[f_] = votes.setdefault(n, {}).get(f_, 0) + 1
            FR = fam.get(r, {})   # the existing territory: a family where strong's move is felt worse than the rival's is what holds it
            for f in set(FR) | set(FS):   # back, pushed down; one where it is felt better, kept
                d = FS.get(f, 0.0) - FR.get(f, 0.0)
                if d < 0:
                    votes.setdefault(f, {"off": 0, "keep": 0})["off"] += 1
                elif d > 0:
                    votes.setdefault(f, {"off": 0, "keep": 0})["keep"] += 1
        if not votes:
            why = "unseparated"
            break
        want = {n: max(sorted(v), key=lambda f: v[f]) for n, v in votes.items()}
        changes = {n: f for n, f in want.items() if cfg[n] != f}
        if not changes:
            why = "saturated"
            break
        options = [dict(cfg, **changes)] + ([dict(cfg, **{n: f}) for n, f in changes.items()] if len(changes) > 1 else [])
        best = None
        for c2 in options:
            m2, l2 = trial(a, w, black, c2, strong, early=(ln if early and ln is not None else None))
            trials += 1
            tried.append(dict(step={n: c2[n] for n in c2 if c2[n] != cfg[n]}, move=m2, lean=l2, molecules=trial.last, rivals=rivals))
            key = (m2 == strong, score(l2))
            if best is None or key > best[0]:
                best = (key, c2, m2, l2, trial.last)
            if m2 == strong:
                break
        if best is None or best[0] <= (mv == strong, score(ln)):
            why = "stuck"
            break
        _, c_new, mv, ln, mol = best
        path.append(dict(cfg=dict(c_new), move=mv, lean=ln, step={n: c_new[n] for n in c_new if c_new[n] != cfg[n]}, molecules=mol,
                         rivals=rivals))
        cfg = c_new
    else:
        why = "found" if mv == strong else "rounds"
    if mv == strong:
        why = "found"
    return dict(found=mv == strong, cfg=cfg, path=path, trials=trials, tried=tried, why=why,
                strong_structures={n: c for n, c in CS.items() if c}, strong_families={f: round(v, 3) for f, v in FS.items()},
                predicted={u: {n: c for n, c in s.items() if c} for u, s in pred.items() if any(s.values())},
                predicted_families={u: {f: round(v, 3) for f, v in s.items()} for u, s in fam.items() if s})


def random_search(a, w, black, strong, budget, rng):
    """The random control (the user, 2026-11-22, "yes, set them up"): the guided climb's trial budget spent on configurations drawn at
    random (each structure a random form, each family kept or pushed down at random), the tournament deciding each. -> dict(found,
    trials, cfg of the first trial that found it, moves chosen)"""
    moves = []
    for t in range(max(1, budget)):
        cfg = {n: rng.choice(FORMS) for n in structures.NAMES}
        cfg.update({f: rng.choice(("keep", "off")) for f in FAMILIES})
        mv, ln = trial(a, w, black, cfg, strong)
        moves.append(mv)
        if mv == strong:
            return dict(found=True, trials=t + 1, cfg=cfg, moves=moves)
    return dict(found=False, trials=max(1, budget), cfg=None, moves=moves)


def perceived_key_from(pred, fam):
    """A position as the mind perceives it before choosing (the user, 2026-11-23: "who keyed it to phase and material???" — my key
    first, phase and piece count, commentator categories, replaced): which of the seven structures some move on offer would make
    (predicted_structures), and which territory families some move on offer would change as the register feels it
    (predicted_families). -> a sorted tuple of items"""
    items = {f"struct:{n}" for d in (pred or {}).values() for n, c in d.items() if c}
    items |= {f"family:{f}" for d in (fam or {}).values() for f, v in d.items() if v}
    return tuple(sorted(items))


def perceived_key(a, w):
    return perceived_key_from(predicted_structures(w), predicted_families(a, w))


def nearest_config(key, configs):
    """The configuration learned for this perceived key, or, unseen, for the most similar one (overlap of the perceived items, Jaccard;
    ties to the larger cluster): my choice, named as such (the alternative: the global configuration)."""
    k = "|".join(key)
    if k in configs["clusters"]:
        return configs["clusters"][k], k, 1.0
    s = set(key)
    best = None
    for ck, cfg in configs["clusters"].items():
        cs = set(ck.split("|")) if ck else set()
        j = len(s & cs) / len(s | cs) if s | cs else 1.0
        cand = (j, configs["sizes"][ck])
        if best is None or cand > best[0]:
            best = (cand, cfg, ck)
    return (best[1], best[2], best[0][0]) if best else (configs["global"], None, 0.0)


def lean_key(pred, lean_move, fen, with_a=False):
    """The lean-family key (the user, 2026-11-23, "build ... lean-family keying"; LEELA_CLIMB.md 6.10: where the mind's own move already
    makes a family's structures, strong Leela usually does the other family's): the family the mind's default move makes (building,
    capturing, both, neither) and the king-zone pressure (structures.kingzone_pressure_fen); with_a, also which structures the moves on
    offer could make (key A). -> a tuple of items"""
    items = {f"lean:{structures.family_of_structures((pred or {}).get(lean_move) or {})}",
             f"pressure:{structures.kingzone_pressure_fen(fen)}"}
    if with_a:
        items |= {f"s:{n}" for d in (pred or {}).values() for n, c in d.items() if c}
    return tuple(sorted(items))


def position_key(fen, ply):
    """(SUPERSEDED, not to be used: my own choice of key, phase and piece count, which the user rejected 2026-11-23; perceived_key.)
    A position's situation, read before any move: its phase by half-move, and who has more pieces by count."""
    board, turn = fen.split()[0], fen.split()[1]
    up = sum(1 for c in board if c.isupper())
    lo = sum(1 for c in board if c.islower())
    mine, theirs = (up, lo) if turn == "w" else (lo, up)
    phase = "opening" if ply < 30 else "middle" if ply < 60 else "late"
    bal = "more" if mine > theirs else "fewer" if mine < theirs else "level"
    return f"{phase}|{bal}"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--games", type=int, default=1)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--half-moves", type=int, default=300)
    ap.add_argument("--max-steps", type=int, default=4)
    ap.add_argument("--max-positions", type=int, default=0, help="stop after this many disagreements (0: none)")
    ap.add_argument("--out", default="traces/climb/climb.jsonl")
    args = ap.parse_args()
    from gen import Engine
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    a, w, black = build(args.seed, args.half_moves)
    strong_e = Engine("strong")
    print(f"default advice: {DEFAULT}", flush=True)
    done = 0
    try:
        while len(w.games) < args.games:
            if w.board.turn == 1 and not w.over():
                import chess
                b = chess.Board(w.board.to_fen())
                s = strong_e.stats(b)
                strong = max(sorted(s), key=lambda u: s[u][0]) if s else None
                if strong:   # every turn of the mind's, toward strong Leela's move (the user, 2026-11-22: "the disagreement was only for
                    #          gathering the advice ... what matters is what strong Leela would do")
                    t0 = time.time()
                    res = climb(a, w, black, strong, args.max_steps)
                    row = dict(game=len(w.games) + 1, half_move=w.moved, fen=w.board.to_fen(), strong=strong,
                               default_move=res["path"][0]["move"], default_lean=res["path"][0]["lean"], found=res["found"],
                               cfg=res["cfg"], path=res["path"], trials=res["trials"], tried=res["tried"],
                               seconds=round(time.time() - t0, 1))
                    with open(args.out, "a", encoding="utf-8") as f:
                        f.write(json.dumps(row) + "\n")
                    print(f"g{row['game']} hm{row['half_move']}: strong {strong}; default chose {row['default_move']} "
                          f"(lean {row['default_lean']}); climbed: {'FOUND' if row['found'] else 'not found'} "
                          f"{ {n: f for n, f in row['cfg'].items() if f != DEFAULT[n]} } in {row['trials']} trials, {row['seconds']}s",
                          flush=True)
                    done += 1
                    if args.max_positions and done >= args.max_positions:
                        break
                decide(a, w)   # the real game: the default advice
            elif not w.over():
                black.tick()
                w.actor = "White"
                from plansworld import give
                a.tick()
                give(a, w)
            else:
                w.actor = "White"
                w.pend["Black"] = {}
                a.tick()
    finally:
        strong_e.close()
        black.close()


if __name__ == "__main__":
    main()
