"""POC: calming a position with the SOV's operators (the user, 2026-11-23: "make a POC, where you use the SOV's operators to simplify or
calm a position using the gerunds and force structures and potential force structures with SOV relations to them"; "the full SOV has 15
relation types": identity, part-whole, relation-to, duration, motion, possession transfer, status transfer, transformation, exchange,
communication, opposition, competition, cause, enable, prevent — blanks/chapters/layer06_understanding.md).

The position is written into a real mind's understanding (molecules.Understanding, Understanding.add), seen:
  opposition       their piece presses a piece of mine                          their_piece --opposes--> my_piece
  part-whole       the piece of mine a plan of theirs would win is part of it   my_piece --part_of--> plan
  enable           a piece of theirs the plan rests on: taken off the board, the plan is gone (re-read: plans.one_move)
                                                                                their_piece --enables--> plan
The mind's moves on offer, seen from the force structure:
  motion           the move moves a piece                                       move --moves--> piece
  possession       it takes a piece                                             move --takes--> piece
  exchange         it is taken back at once (a trade)                           move --exchanges--> piece
  cause            a plan of theirs there after it that wasn't before          move --causes--> plan
The operators (worked out, written "worked"):
  composition      move takes E, E enables P             =>  move prevents P
                   move moves T to safety, T part of P   =>  move prevents P
  factoring        the pieces with the most enables edges into live plans: the common factors of the threats
Calming by the algebra: each move's prevented plans (composed) less the plans it causes, each plan once; a move preventing several
plans through one factor counts them all. Checked against what the board shows after the move (the plans really gone: the
composition's precision), the mind's sharpness reading after it, and Stockfish's loss (from sharpness_moves.jsonl).
Run (PYTHONHASHSEED=0): python -u -X utf8 calm_sov.py [--positions 120]"""
import argparse
from collections import Counter
import json
import os
import random
import statistics as st
import sys

import chess

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import chessduel  # noqa: E402,F401
import plans  # noqa: E402
import rustboard  # noqa: E402
from rustboard import square_name  # noqa: E402

VAL_ = {chess.PAWN: 1, chess.KNIGHT: 3, chess.BISHOP: 3, chess.ROOK: 5, chess.QUEEN: 9, chess.KING: 0}
LIVE = ("piece", "via", "pin", "discover", "promote")   # their plans on the mind's pieces: the tension sources read here


def their_plans(fen, me):
    wb = rustboard.WarpBoard.from_fen(fen)
    return {f"plan:{g[0]}:{square_name(g[1])}" for g in plans.one_move(plans.turned(wb, me), not me, me, {}) if g[0] in LIVE}


def without(fen, sq):
    b = chess.Board(fen)
    b.remove_piece_at(sq)
    b.ep_square = None
    return b.fen() if b.is_valid() else None


def write_position(und, fen):
    """The position's seen relations: opposition, part-whole, enable."""
    b = chess.Board(fen)
    me = b.turn
    live = their_plans(fen, me)
    for sq, p in b.piece_map().items():
        if p.color != me and p.piece_type != chess.KING:
            for t in b.attacks(sq):
                q = b.piece_at(t)
                if q and q.color == me:
                    und.add(f"piece:{chess.square_name(sq)}", "opposes", f"piece:{chess.square_name(t)}", "seen")
    for pl in live:
        und.add(f"piece:{pl.rsplit(':', 1)[1]}", "part_of", pl, "seen")   # (the plan's object: the piece on its square)
    tb = b.copy()   # a pin plan is a move of theirs that would make a pin (the user, "both"; first read as a pin standing): its parts
    tb.turn = not me   # are the piece pinned, the piece of mine behind it on the pinner's line, and the square the pinner lands on, which
    tb.ep_square = None   # enables the pin
    pins = [pl for pl in live if pl.split(":")[1] == "pin"]
    if pins and not tb.is_check():
        for c in tb.legal_moves:
            pt = tb.piece_type_at(c.from_square)
            if pt not in (chess.BISHOP, chess.ROOK, chess.QUEEN):
                continue
            b5 = tb.copy()
            b5.push(c)
            s0 = c.to_square
            for pl in pins:
                q = chess.parse_square(pl.rsplit(":", 1)[1])
                if q not in b5.attacks(s0):
                    continue
                ray = [x for x in chess.SquareSet(chess.ray(s0, q)) if chess.square_distance(s0, x) > chess.square_distance(s0, q)
                       and x not in chess.SquareSet(chess.between(s0, q))]
                for x in sorted(ray, key=lambda x: chess.square_distance(q, x)):
                    if b5.piece_at(x):
                        if b5.piece_at(x).color == me:
                            und.add(f"piece:{chess.square_name(x)}", "part_of", pl, "seen")
                            und.add(f"square:{chess.square_name(s0)}", "enables", pl, "seen")
                        break
    them_board = b.copy()   # a chain's checking square: a check of theirs after which they take the chain's object whatever I answer
    them_board.turn = not me
    them_board.ep_square = None
    if not them_board.is_check():
        wb_t = rustboard.WarpBoard.from_fen(them_board.fen())
        for c in them_board.legal_moves:
            if not them_board.gives_check(c):
                continue
            b4 = them_board.copy()
            b4.push(c)
            try:
                got = plans.enabled(rustboard.WarpBoard.from_fen(b4.fen()), not me, me, {})
            except Exception:
                continue
            for t in got:
                pl = f"plan:via:{chess.square_name(t)}"
                if pl in live:
                    und.add(f"square:{chess.square_name(c.to_square)}", "enables", pl, "seen")
    for sq, p in b.piece_map().items():   # enable: the pieces of theirs the plans rest on (removal re-reads them)
        if p.color == me or p.piece_type == chess.KING:
            continue
        f2 = without(fen, sq)
        if f2 is None:
            continue
        try:
            gone = live - their_plans(f2, me)
        except Exception:
            continue
        for pl in gone:
            und.add(f"piece:{chess.square_name(sq)}", "enables", pl, "seen")
    return live


def write_moves(und, fen, live):
    """Each legal move's seen relations: motion, possession transfer, exchange, cause; and the plans really gone after it."""
    b = chess.Board(fen)
    me = b.turn
    actual = {}
    for m in b.legal_moves:
        mv = f"move:{m.uci()}"
        und.add(mv, "moves", f"piece:{chess.square_name(m.from_square)}", "seen")
        if b.is_capture(m) and b.piece_at(m.to_square):
            und.add(mv, "takes", f"piece:{chess.square_name(m.to_square)}", "seen")
        b.push(m)
        recap = [r for r in b.legal_moves if b.is_capture(r) and r.to_square == m.to_square]
        mover_v = VAL_.get(b.piece_type_at(m.to_square), 0)
        took_v = VAL_.get(chess.Board(fen).piece_type_at(m.to_square), 0) if chess.Board(fen).is_capture(m) else 0
        holds = recap and (took_v >= mover_v or (b.attackers(me, m.to_square)
                                                  and min(VAL_.get(b.piece_type_at(r.from_square), 0) for r in recap) >= mover_v))
        if recap:   # (they can take it back at once: no condition of mine — the tool's trust filters it; the user, 2026-11-23, "drop
            #          the conditions and let the tool filter")
            und.add(mv, "exchanges", f"piece:{chess.square_name(m.from_square)}", "seen")   # (the moved piece by its square of
            #   origin, as part_of names it: first its landing square, and an exchange never met the plan it ends — 2026-11-23)
        b.pop()
        b2 = b.copy()
        b2.push(m)
        b2.turn = me
        b2.ep_square = None
        try:
            after = their_plans(b2.fen(), me) if not b2.is_check() else set()
        except Exception:
            after = set()
        # (after its move the plans are re-read as the mind's own reading would, the opponent to move: plans keyed by square;
        #  a piece that moved has its plan under its new square)
        for pl in after - live:
            und.add(mv, "causes", pl, "seen")
        b3 = b.copy()
        b3.push(m)
        if not b3.attackers(not me, m.to_square):   # frees (status transfer): the piece it moves lands where they don't press it
            und.add(mv, "frees", f"piece:{chess.square_name(m.from_square)}", "seen")
        for pl in live:   # secures (status transfer, conditioned): the plan's object defended enough after — as many defenders as
            t = chess.parse_square(pl.rsplit(":", 1)[1])   # attackers, and no attacker cheaper than it
            t1 = m.to_square if t == m.from_square else t
            pc = b3.piece_at(t1)
            if pc and pc.color == me and t1 != m.to_square:
                att, dfn = b3.attackers(not me, t1), b3.attackers(me, t1)
                cheap = any(VAL_.get(b3.piece_type_at(x), 0) < VAL_.get(pc.piece_type, 0) for x in att)
                if dfn and not b.attackers(me, t):   # defends: defended after where it wasn't (no sufficiency condition of mine)
                    und.add(mv, "defends", f"piece:{chess.square_name(t1)}", "seen")
        for c_ in [c for c in und.rel if c.startswith("square:")]:   # guards (relation-to): it covers or occupies a square a chain needs
            sq_ = chess.parse_square(c_.split(":", 1)[1])
            covered = m.to_square == sq_ or (sq_ in b3.attacks(m.to_square) and not b.attackers(me, sq_))
            if covered:
                und.add(mv, "guards", c_, "seen")   # (covered or occupied: no condition of mine, the tool filters)
        for c_, rels_ in list(und.rel.items()):   # blocks (relation-to): it lands between an enabler and its plan's object, on a line
            if not c_.startswith("piece:"):
                continue
            esq = chess.parse_square(c_.split(":", 1)[1])
            for (r_, pl), e_ in rels_.items():
                if r_ != "enables":
                    continue
                t = chess.parse_square(pl.rsplit(":", 1)[1])
                if m.to_square in chess.SquareSet(chess.between(esq, t)):
                    und.add(mv, "blocks", c_, "seen")
        actual[mv] = (live - after, after - live, m)
    return actual


NEUTRALISES = ("takes", "frees", "defends", "blocks", "exchanges", "guards")   # (a move's relations that neutralise what they're about)
SUPPORTS = ("enables", "part_of")                                               # (the relations by which something supports a plan)


def compose(und, mv, m, fen):
    """The composition operator, general (the user, 2026-11-23, "both": first a list of composing pairs, mine): any relation by which
    the move neutralises x, with any relation by which x supports a plan P  =>  the move prevents P (worked)."""
    prevented = {}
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
    return out


def region_w(wld, pl):
    """A plan's weight as its region in the register: plan_<kind>_<square>, by the world's region_weight (felt territory's weights)."""
    k, sq = pl.split(":")[1], pl.rsplit(":", 1)[1]
    try:
        return wld.region_weight(f"plan_{k}_{sq}")
    except Exception:
        return 1


def ledger(wld):
    """What each move loses, by the world's own predictions, weighed as regions: a piece of its own newly hanging (its bearing), a plan
    of theirs it gives (stoppable or not) — the losses side of felt territory. -> {uci: (None, loss)}."""
    out = {}
    effs = wld.push_predictions()
    offers = wld.offers()
    by = {}
    for e in effs:
        by.setdefault(e[4][0].split("_push")[0], []).append(e[0])
    mine = "white_" if wld.me else "black_"
    for label, mv in offers.items():
        loss = 0
        for e in by.get(label, []):
            if e.startswith(mine) and e.endswith("_bearing_hanging"):
                loss += wld.region_weight(e[: -len("_hanging")])
            elif e.startswith("plan_") and (e.endswith("_unstoppable") or e.endswith("_stoppable") or e.endswith("_made")):
                cur = wld.shown.get(e.rsplit("_", 1)[0], "none")
                if cur in ("none", None):
                    loss += wld.region_weight(e.rsplit("_", 1)[0])
        if wld.board.pieces[mv.final_square] and bool(wld.board.colors[mv.final_square]) != bool(wld.me):   # a capture: through "no
            them_ = not bool(wld.me)                                                                          # take backs" (plans.win_back)
            base = plans.turned(wld.board, bool(wld.me))
            after = plans._after(base, mv)
            took = plans.TAKE_VALUE.get(wld.board.pieces[mv.final_square], 0)
            back = plans.win_back(after, them_, bool(wld.me), wld._plan_memo)
            if back < took:   # free: a gain of the piece taken, at its weight
                loss -= wld.piece_weight(wld.board.pieces[mv.final_square], them_, mv.final_square)
            elif back > took:   # won back for more: the moved piece lost, less what it took
                loss += max(0, wld.piece_weight(wld.board.pieces[mv.from_square], bool(wld.me), mv.final_square)
                            - wld.piece_weight(wld.board.pieces[mv.final_square], them_, mv.final_square))
        out[mv.uci()] = (None, loss)
    return out


def plan_weight(fen, pl):
    """What a plan would win: the piece on its square (1 where none)."""
    p_ = chess.Board(fen).piece_at(chess.parse_square(pl.rsplit(":", 1)[1]))
    return VAL_.get(p_.piece_type, 1) if p_ else 1


def hole(und, fen, mv, m, pl):
    """An unfunded slot: plan pl gone after move m with no composition accounting for it — its typed context, for the gap report:
    the plan's kind, the relations the move has, and what it does to the plan's enablers and object."""
    b = chess.Board(fen)
    me = b.turn
    kinds = sorted({r for (r, _), e in und.rel.get(mv, {}).items() if r != "causes"})
    ens = [chess.parse_square(c.split(":", 1)[1]) for c, rels in und.rel.items() if c.startswith("piece:") and ("enables", pl) in rels]
    t = chess.parse_square(pl.rsplit(":", 1)[1])
    b2 = b.copy()
    b2.push(m)
    feats = []
    if b2.is_check():
        feats.append("gives_check")
    if any(e in b2.attacks(m.to_square) for e in ens):
        feats.append("attacks_enabler")
    if any(b2.is_pinned(not me, e) for e in ens):
        feats.append("pins_enabler")
    if not ens:
        feats.append("no_enabler_known")
    if m.from_square == t:
        feats.append("moves_object")
    elif b2.piece_at(t) is None:
        feats.append("object_gone")
    if b.is_capture(m):
        feats.append("capture")
    if b2.attackers(me, m.to_square) and b.attackers(not me, m.to_square):
        feats.append("lands_contested")
    return (pl.split(":")[1], tuple(kinds), tuple(feats))


def factors(und):
    """Factoring: the pieces with the most enables edges into the live plans (2 or more: a common factor)."""
    out = {}
    for c, rels in und.rel.items():
        n = sum(1 for (r, _), e in rels.items() if r == "enables")
        if n >= 2:
            out[c] = n
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--positions", type=int, default=120)
    ap.add_argument("--out", default="traces/calm_sov.jsonl")
    args = ap.parse_args()
    plans.PIN_READ = True
    plans.ENABLE_READ = True
    plans.THROUGH_CHECK = "best"
    from chessduel import WHITE, new_mind
    from league import PROFILES
    rows = [json.loads(x) for x in open("traces/sharpness_moves.jsonl", encoding="utf-8") if x.strip()]
    rows = [r for r in rows if r["before_level"] in ("sharp", "critical")][: args.positions]
    rng = random.Random(0)
    from collections import Counter
    holes = Counter()
    res = dict(sov=[], random_calming=[], all=[], sov_drop=[], all_drop=[], precision=[], factored=0, factored_good=[])
    for i, r in enumerate(rows):
        a, _ = new_mind(WHITE, PROFILES["accepting_patient"], seed=0, half_moves=10)   # (a fresh mind's understanding: only this position)
        und = a.mind.understanding
        from experience_vs_fresh import seat_at
        wld = seat_at(a, r["fen"], 0)   # (the world seated at the position: its own predictions and region weights, the ledger's)
        for k_ in ("danger_read", "traded_read", "via_now", "chain_read", "takeback_read"):
            setattr(wld, k_, True)
        wld.TRADE_DEPTH = 4
        wld.shown = wld.read()
        led = ledger(wld)
        live = write_position(und, r["fen"])
        if not live:
            continue
        actual = write_moves(und, r["fen"], live)
        facs = factors(und)
        score = {}
        for mv, (gone, new, m) in actual.items():
            prev_k = compose(und, mv, m, r["fen"])
            prev = set(prev_k)
            factor = challenge(und, mv, prev_k, gone, res.setdefault("challenges", []))
            caused = {p for (rr, p), e in und.rel.get(mv, {}).items() if rr == "causes"}
            regains, losses = led.get(mv.split(":", 1)[1], (None, 0))
            score[mv] = sum(region_w(wld, p) * f for p, f in factor.items()) - losses   # (the mind's ledger: what the SOV says it prevents, weighed as
            #   regions, less what the world's own predictions say it loses — the user, 2026-11-23: "prevents minus costs is exactly the
            #   structure the mind uses for territory generally")
            if prev:                                                                                              #  each plan would win)
                res["precision"].append(len(prev & gone) / len(prev))
            if factor:   # (what the ledger counts after the tool: precision of the surviving prevents)
                res.setdefault("precision_kept", []).append(len(set(factor) & gone) / len(factor))
            if gone:
                res.setdefault("recall", []).append(len(prev & gone) / len(gone))
            for pl in gone - prev:   # the SOV's unfunded slots: plans gone that no composition accounts for
                holes[hole(und, r["fen"], mv, m, pl)] += 1
        u_of = lambda mv: mv.split(":", 1)[1]
        moves = {u: v for u, v in r["moves"].items()}
        best_mv = max(score, key=lambda mv: (score[mv], mv))   # (ties broken by the move's name: deterministic, no engine)
        bu = u_of(best_mv)
        if bu not in moves:
            continue
        res["sov"].append(moves[bu]["loss"])
        res["sov_drop"].append(moves[bu]["after_pts"] - r["before_pts"])
        res["all"].append(st.mean(v["loss"] for v in moves.values()))
        res["all_drop"].append(st.mean(v["after_pts"] - r["before_pts"] for v in moves.values()))
        calming = [u for u, v in moves.items() if v["after_pts"] - r["before_pts"] <= -2]
        if calming:
            res["random_calming"].append(moves[rng.choice(calming)]["loss"])
        through = [p for (rr, p), e in und.rel.get(best_mv, {}).items() if rr == "prevents"]
        via_factor = [f for f in facs if any(("enables", p) in und.rel.get(f, {}) for p in through)]
        if via_factor and len(through) >= 2:
            res["factored"] += 1
            res["factored_good"].append(moves[bu]["loss"])
        with open(args.out, "a", encoding="utf-8") as f:
            f.write(json.dumps(dict(dataset=r["dataset"], game=r["game"], ply=r["ply"], fen=r["fen"], live=sorted(live),
                                    factors=facs, sov_move=bu, sov_score=score[best_mv], prevents=sorted(through),
                                    loss=moves[bu]["loss"], drop=moves[bu]["after_pts"] - r["before_pts"])) + "\n")
        if i % 10 == 0:
            print(f"{i}/{len(rows)}", flush=True)
    n = len(res["sov"])
    print(f"\n{n} sharp or critical positions with plans of theirs on the mind's pieces")
    print(f"  composition's precision (composed 'prevents' the board then shows gone): {st.mean(res['precision']):.0%}")
    print(f"  composition's recall (plans the board shows gone that a composition accounts for): {st.mean(res['recall']):.0%}")
    if res.get("precision_kept"):
        print(f"  precision after the tool (the prevents the ledger keeps): {st.mean(res['precision_kept']):.0%}")
    print(f"  the SOV's calming move: median Stockfish loss {st.median(res['sov']):.2f}; good (<=0.3) "
          f"{sum(1 for x in res['sov'] if x <= 0.3) / n:.0%}; sharpness change {st.mean(res['sov_drop']):+.2f}")
    print(f"  a random calming move (sharpness down 2+): median loss {st.median(res['random_calming']):.2f}; good "
          f"{sum(1 for x in res['random_calming'] if x <= 0.3) / len(res['random_calming']):.0%}")
    print(f"  the average move: median of mean losses {st.median(res['all']):.2f}; sharpness change {st.mean(res['all_drop']):+.2f}")
    report_holes(holes)
    ch = res.get("challenges", [])
    print(f"\nthe tool on the SOV's own assumptions: {len(ch)} composed prevents challenged, {sum(1 for c in ch if c[3])} held, "
          f"{sum(1 for c in ch if not c[3])} broken (refuted)")
    print("  trust per kind of composition, learned (held / broken):")
    for k, (h, bk) in sorted(TRUST.items(), key=lambda kv: -(kv[1][0] + kv[1][1])):
        print(f"    {k:22} {(h + 1) / (h + bk + 2):.2f}  ({h} / {bk})")
    if res["factored_good"]:
        print(f"  positions where the SOV's move prevents 2+ plans through a common factor: {res['factored']}; median loss "
              f"{st.median(res['factored_good']):.2f}; good {sum(1 for x in res['factored_good'] if x <= 0.3) / len(res['factored_good']):.0%}")


def report_holes(holes, top=15):
    """The SOV's own gaps: the typed shapes of the prevents it can see happen but can't derive."""
    tot = sum(holes.values())
    print(f"\nthe SOV's unfunded slots: {tot} plans gone with no composition accounting for them; the commonest shapes")
    print(f"  {'plan kind':9} {'the move is seen to':38} {'what it does':48} {'count':>6}")
    for (k, rels, feats), n in holes.most_common(top):
        print(f"  {k:9} {', '.join(rels):38} {', '.join(feats):48} {n:>6}")
    by_feat = Counter()
    for (k, rels, feats), n in holes.items():
        for f in feats:
            by_feat[f] += n
    print("  by feature: " + ", ".join(f"{f} {n / tot:.0%}" for f, n in by_feat.most_common()))


if __name__ == "__main__":
    main()
