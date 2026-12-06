"""The chess one-on-one for the site (site/chess; the user, 2026-11-17: "update this with cognitivechess_v2 one on one"; "rust-wasm"): the
play app's game (play_mind.py), stepped a slice at a time from the page's worker so the page stays live. A fresh mind with every switch
on (chessduel.configure, then best_mind: the evidence's lived_f5), the board the Rust board in WebAssembly (chess_board.py's shim), each of its moves explained (why.py). Every
call returns the view as JSON."""
import json
import time

import chess

import why
from chessduel import BLACK, NAME, WHITE, configure
from plansworld import give, read_mate_passed

PROFILES = {   # (league.py's: league imports multiprocessing, which the browser hasn't)
    "steady": {}, "impatient": dict(patience=2), "patient": dict(patience=6), "restless": dict(persistence=0.25, curiosity=2.0),
    "dogged": dict(persistence=4.0, curiosity=0.5), "trusting": dict(credulity=0.9), "skeptical": dict(credulity=0.1),
    "averse": dict(aversion=2.0), "unflinching": dict(aversion=0.5), "accepting": dict(acceptance=3), "grieving": dict(acceptance=12),
    "accepting_patient": dict(acceptance=3, patience=6), "scientific": dict(experimentation=3),
}
MAX_SLICES = 400


class Game:
    def __init__(self):
        self.a = self.w = None
        self.me = BLACK
        self.played, self.explanations, self.last = [], [], None
        self.mind_snapshot = None
        self.slices, self.status = 0, "Choose your colour and a temperament, then New mind."
        self.mates = False

    # ---- calls from the page ---------------------------------------------------------------------------------------------------
    def new_mind(self, human_white=True, profile="accepting_patient", mates=False):
        import rung4p
        self.me = BLACK if human_white else WHITE
        w, a = rung4p.build(int(time.time()) % 1000, None, dreams=True, half_moves=300, me=self.me)
        from chessduel import load_territory   # the expert's territory mapping (the user, 2026-11-21: "but I thought we set it to use
        configure(a, PROFILES.get(profile, {}), load_territory("nepomniachtchi"))   # the 'nepo' mapping"; play_mind.py's default)
        import best_mind   # the best mind so far, the one the evidence measured (best_mind.SWITCHES, evidence arm lived_f5; the user,
        best_mind.apply(a, w, best_mind.SITE)   # 2026-11-21: "update the site with the latest and best lived_f5 version"; SITE: and
        #                                          the no_loss_wants fix found putting it here)
        w.RESIGN_AFTER_NEW_MATES = 0
        w.mates_read = bool(mates)   # (forced mates: Stockfish in the browser, when the page has it)
        w.danger_read = bool(mates) and w.danger_read   # (the king's danger reads forced mates too: only where Stockfish is there)
        self.mates = bool(mates)
        w.shown = w.read()
        give(a, w)
        self.a, self.w = a, w
        self.played, self.explanations, self.last, self.slices = [], [], None, 0
        self.mind_snapshot = None
        self.profile = profile
        self.status = f"A fresh {profile} mind plays {NAME[self.me]}." + (" Your move." if self.my_turn() is False else "")
        return self.view()

    def human(self, uci):
        w = self.w
        move = next((m for m in w.board.legal_moves if m.uci() == uci), None)
        if move is None or self.my_turn() is not False or self.over():
            return self.view()
        them = NAME[not self.me]
        san = chess.Board(w.board.to_fen()).san(chess.Move.from_uci(uci))
        w.actor = them
        w.pend[them] = {}
        w.act((w.label(move), w.ids_at(move.from_square), "present"))
        w.pend[them] = {}
        w.actor = NAME[self.me]
        self.played.append(san)
        self.last, self.slices = uci, 0
        self.status = self.end_text() or "The mind is thinking."
        return self.view()

    def think(self):
        """One slice of the mind's, when it's its turn. -> the view (thinking, or its move with its explanation)."""
        a, w = self.a, self.w
        if w is None or self.over() or not self.my_turn():
            return self.view()
        if self.slices >= MAX_SLICES:
            self.status = f"The mind made no move in {MAX_SLICES} slices."
            return self.view()
        a._route = None
        committed_before = bool(a.__dict__.get("committed"))
        fen0, n0 = w.board.to_fen(), w.moved
        w.actor = NAME[self.me]
        t0 = time.time()
        choice, _ = a.tick()
        read_mate_passed(a, choice)
        give(a, w)
        self.slices += 1
        did = ("waited" if choice is None else "asked the tool" if choice[0] == "ask" else
               "committed to a sequence" if choice[0] == "commit" else "moved")
        self.status = f"The mind is thinking: slice {self.slices} ({did}, {time.time() - t0:.1f}s)."
        if w.moved > n0:
            route = a.__dict__.get("_route") or (("commit", None) if committed_before or a.__dict__.get("committed") else
                                                 ("experiment", None) if a.__dict__.get("running") or a.__dict__.get("queue") else None)
            e = why.explain(a, w, choice, route, fen0, NAME[self.me], w.moved, self.profile)
            self.explanations.append(e["text"])
            self.played.append(e["san"])
            self.last = e["uci"]
            self.status = self.end_text() or f"It played {e['san']} after {self.slices} slices. Your move."
            try:   # (the mind view's snapshot, after each of its moves: mind.html)
                self.mind_snapshot = self.mind_view()
            except Exception as err:   # (the view is a window on the mind; it never stops the game)
                self.mind_snapshot = dict(error=str(err)[:200])
        return self.view()

    def new_game(self):
        a, w = self.a, self.w
        if w is None:
            return self.view()
        g0 = len(w.games)
        for s in range(60):   # the mind sees the end; its world is set back
            if len(w.games) > g0:
                break
            w.pend[NAME[not self.me]] = {}
            w.actor = NAME[self.me]
            if w.moved < w.moves and not w.over():
                w.moved = w.moves
            choice, _ = a.tick()
            read_mate_passed(a, choice)
            give(a, w)
        self.played, self.last, self.slices = [], None, 0
        if w.moved:   # (it moved in the slice that set its world back)
            uci = next(x[1] for x in reversed(w.log) if x[2]).split(" ", 1)[1]
            self.played.append(chess.Board().san(chess.Move.from_uci(uci)))
            self.last = uci
        self.status = "A new game, the same mind." + (" Your move." if self.my_turn() is False else "")
        return self.view()

    # ---- the view ----------------------------------------------------------------------------------------------------------------
    def my_turn(self):
        return None if self.w is None else self.w.board.turn == self.me

    def over(self):
        w = self.w
        return w is not None and (w.over() or w.moved >= w.moves)

    def end_text(self):
        w = self.w
        if not self.over():
            return None
        b = chess.Board(w.board.to_fen())
        res = b.result(claim_draw=False)
        why_ = w.draw_reason() if hasattr(w, "draw_reason") else None
        return f"Game over: {res}" + (f" ({why_})" if why_ else "") + (" (the 300 half-move cap)" if w.moved >= w.moves else "") + "."

    def mind_view(self):
        """The important parts of the mind, for the page's mind view (mind.html; the user, 2026-11-21: "a graphical view of the
        'important' parts of the SOV that opens in a separate tab"; "make separate graphs per part"): its wants, the latest traceback,
        what it fears, what it trusts, its territory, its strongest relations. Each part small: the page draws it as is."""
        a, w = self.a, self.w
        if a is None:
            return None
        import collections
        import re
        T = lambda f, x, n=90: (f(x) if x else "")[:n]
        und = a.mind.understanding
        # 1. its wants: the root it serves down to the want in hand, and what it is avoiding
        wants = dict(chain=[T(why.region_text, g) for g in list(a.stack)[::-1]] + ([T(why.region_text, a.goal)] if a.goal else []),
                     avoiding=T(why.region_text, a.__dict__.get("anti")) if a.__dict__.get("anti") else "")
        # 2. the latest traceback: a lost piece or coverage first, else the latest loss with an account
        lessons = a.__dict__.get("lived_lessons") or []
        rank = lambda x: (0 if "_bearing_" in str(x.get("effect")) else 1 if str(x.get("effect")).startswith("cover_") else 2)
        with_account = [x for x in lessons[-40:] if x.get("back")]
        last = min(reversed(with_account), key=rank) if with_account else None
        trace = None
        if last:
            trace = dict(loss=T(why.region_text, last["effect"]), feared=T(why.effect_text, last["kind"]),
                         steps=[dict(move=why._uci(mv) or mv[:12], commit=bool(c), want=T(why.region_text, g, 70) if g else "")
                                for t_, mv, c, g in last["back"][:6]])
        # 3. what it fears: the kinds of loss lived most, and the moves its accounts blamed for them
        kinds = collections.Counter(x["kind"] for x in lessons)
        blamed = collections.defaultdict(collections.Counter)
        for x in lessons:
            for t_, mv, c, g in x.get("back", [])[:3]:
                blamed[x["kind"]][why._uci(mv) or mv[:12]] += 1
        fears = [dict(kind=T(why.effect_text, k, 120), lived=n, moves=[dict(move=m, n=c) for m, c in blamed[k].most_common(3)])
                 for k, n in kinds.most_common(8)]
        # 4. what it trusts: each kind of move it has assumed fine, its record
        rec = a.__dict__.get("assumed_record") or {}
        trust = [dict(kind=why.kind_text(k), held=h, broken=b, trust=round((h + 1) / (h + b + 2), 2)) for k, (h, b) in sorted(rec.items())]
        # 5. its territory: held, contested, lost, by kind of region
        def family(r):
            if r.endswith("_bearing"):
                return "its pieces" if r.startswith(("white_" if self.me == WHITE else "black_")) else "your pieces"
            for pre, name in (("plan_stalemate", "draws"), ("plan_repetition", "draws"), ("plan_", "your plans"), ("cover_", "coverage"),
                              ("center_", "centre"), ("kingzone_", "king zones"), ("dev_", "development"), ("castling", "castling"),
                              ("standing_", "its lead"), ("won_game", "games won"), ("forced_mate", "forced mates")):
                if r.startswith(pre):
                    return name
            return None
        terr = collections.defaultdict(lambda: dict(held=0, contested=0, lost=0))
        for r, row in a.mind.territory.rows.items():
            f, h = family(r), row.get("holder")
            if f and h in ("mine", "contested", "lost"):
                terr[f][{"mine": "held"}.get(h, h)] += 1
        territory = [dict(kind=k, **v) for k, v in terr.items() if v["held"] + v["contested"] + v["lost"]]
        # 6. its strongest relations: a move it knows causes an effect, by funding, and where the funding came from
        told = a.mind.p.credulity
        rels = []
        for c, rs in und.rel.items():
            m = why._uci(c)
            if not m:
                continue
            for (k, o), e in rs.items():
                if k == "causes" and str(o).startswith("potential:"):
                    f = e[0] + e[2] + told * e[1]
                    if f > 0:
                        rels.append((f, m, o, e))
        rels.sort(key=lambda x: -x[0])
        relations = [dict(move=m, effect=T(why.effect_text, o, 120), funding=round(f, 2), lived=round(e[0], 2), told=round(e[1], 2),
                          worked=round(e[2], 2)) for f, m, o, e in rels[:12]]
        return dict(move=len(self.played), wants=wants, trace=trace, fears=fears, trust=trust, territory=territory, relations=relations)

    def view(self):
        w = self.w
        fen = w.board.to_fen() if w is not None else chess.STARTING_FEN
        legal = ([m.uci() for m in w.board.legal_moves] if w is not None and self.my_turn() is False and not self.over() else [])
        return json.dumps(dict(fen=fen, human_white=self.me == BLACK, mind_to_move=bool(self.my_turn()), over=self.over(),
                               legal=legal, played=self.played, last=self.last, status=self.status,
                               explanations=list(reversed(self.explanations)), slices=self.slices,
                               profiles=list(PROFILES), mates=self.mates, mind=self.mind_snapshot))


game = Game()
