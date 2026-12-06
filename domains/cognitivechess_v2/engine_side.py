"""Black as a Stockfish opponent of a set strength (the user, 2026-11-21: "then maybe it should play stockfish instead? Like a stockfish
top-3 move or something"; random Black can't punish a bad setup, so the mind gets no lesson; "start the calibration now").
A spec "sf:K:D:P": each Black move, with probability P one of Stockfish's top K moves at depth D, chosen uniformly; otherwise a random
legal move (as RandomSide). Deterministic: one thread, the hash cleared before every search (a new game each time), fixed depth, and
the choice from a seeded RNG — no Skill Level (Stockfish seeds that from the clock). Its own engine, apart from mate_oracle's.
The world's physics are untouched: Black acts through w.act as RandomSide does.
Rebel 14.2 as well (the user, 2026-11-21: "yes, add rebel after calibration"): "rebel:D:P:STYLE", its best move at depth D with
probability P, else random; STYLE "plain" (no personality: see STYLES). Its
book off (the book's picks aren't seeded), its hash cleared before every search, as Stockfish's. Rebel has no MultiPV: K is 1."""
import random

import chess
import chess.engine

from mate_oracle import ENGINE

REBEL = __import__("paths").REBEL
LC0_DIR = __import__("paths").LC0_DIR   # (the user, 2026-11-21: "and this: E:scodeitchess\leela")
LC0_NETS = {"small": f"{LC0_DIR}/791556.pb.gz", "t3": os.path.join(__import__("paths").LC0_NETS_DIR, ""),
            "bt3": os.path.join(__import__("paths").LC0_NETS_DIR, ""),
            "t3d2": os.path.join(__import__("paths").LC0_NETS_DIR, "")}   # (t3's newer distillation, lczero.org's best
#   nets page 2026-10-09; the user, 2026-11-24: "just distill2 for now")   # "lc0:N:P:NET": Leela's move after N nodes (N 1: the
#   network's first instinct, no search) with probability P, else random; one node is deterministic (checked 2026-11-21)
STYLES = {   # (2026-11-21: Rebel 14.2's classical weights — Material, King Tropism, Piece Activity... — change nothing, even at 0 or
    "plain": {},   # 400: its NNUE evaluates. Only "NNUE Tuner" (the network's scale) changes its scores. So no personality: one style)
}


def parse(spec):
    """'random' -> None; 'sf:K:D:P' -> (K, D, P); 'rebel:D:P:STYLE' -> (1, D, P)."""
    if spec in (None, "", "random"):
        return None
    parts = spec.split(":")
    if parts[0] in ("rebel", "lc0"):
        return 1, int(parts[1]), float(parts[2])
    if parts[0] == "lc0t":   # "lc0t:T:NET": Leela's policy (one node) sampled at temperature T, every move (the user, 2026-11-21: "why not
        return 1, 1, 1.0     #  use a different temperature on leela?")
    _, k, d, p = parts
    return int(k), int(d), float(p)


class EngineSide:
    def __init__(self, world, seed=0, spec="sf:3:1:1"):
        self.world, self.rng, self.spec = world, random.Random(9000 + seed), spec
        self.k, self.depth, self.p = parse(spec)
        self.reached = []
        self._engine = None
        self.engine_moves = self.random_moves = 0

    def __getstate__(self):   # (checkpoints: the engine process isn't kept)
        d = dict(self.__dict__)
        d["_engine"] = None
        return d

    def engine(self):
        if self._engine is None:
            parts = self.spec.split(":")
            if parts[0] in ("lc0", "lc0t"):
                self._engine = chess.engine.SimpleEngine.popen_uci(f"{LC0_DIR}/lc0.exe", cwd=LC0_DIR, stderr=-3, timeout=60)
                # (timeout: a Leela that stops answering raises, the engine is closed and opened again next move, that move random;
                #  2026-11-21: every Leela run stalled for hours on one analyse that never returned)
                net = (parts[2] if len(parts) > 2 else "small") if parts[0] == "lc0t" else (parts[3] if len(parts) > 3 else "small")
                self._engine.configure({"WeightsFile": LC0_NETS[net], "Threads": 1, **({"VerboseMoveStats": True} if parts[0] == "lc0t" else {})})
            elif parts[0] == "rebel":
                self._engine = chess.engine.SimpleEngine.popen_uci(REBEL)
                self._engine.configure({"Hash": 16, "OwnBook": False, **STYLES[parts[3] if len(parts) > 3 else "plain"]})
            else:
                self._engine = chess.engine.SimpleEngine.popen_uci(ENGINE)
                self._engine.configure({"Threads": 1, "Hash": 16})
        return self._engine

    def policy_pick(self, w, offers, labels):
        """Leela's policy at one node (VerboseMoveStats: each move's P), sampled with weights P^(1/T); T 0: its top move. None on failure."""
        import re
        T = float(self.spec.split(":")[1])
        by_uci = {offers[x].uci(): x for x in labels}
        board = chess.Board(w.board.to_fen())
        pol = {}
        try:
            eng = self.engine()
            eng.timeout = 60
            with eng.analysis(board, chess.engine.Limit(nodes=1), game=object()) as an:
                for info in an:
                    st = info.get("string")
                    if st:
                        m = re.match(r"(\S+)\s+\(\s*\d+\s*\).*?\(P:\s*([\d.]+)%\)", st)
                        if m and m.group(1) in by_uci:
                            pol[m.group(1)] = float(m.group(2))
        except Exception:
            self.close()
            return None
        if not pol:
            return None
        if T <= 0:
            return by_uci[max(sorted(pol), key=lambda u: pol[u])]
        moves = sorted(pol)
        weights = [max(pol[u], 1e-6) ** (1.0 / T) for u in moves]
        return by_uci[self.rng.choices(moves, weights=weights)[0]]

    def close(self):
        if self._engine is not None:
            try:
                self._engine.quit()
            except Exception:
                pass
            self._engine = None

    def tick(self):
        w = self.world
        w.actor = "Black"
        w.pend["Black"] = {}
        offers = w.offers()
        if not offers:
            return
        labels = sorted(offers)
        label = None
        if self.spec.startswith("lc0t"):   # the policy at temperature T, sampled from the seeded RNG (reproducible, unlike lc0's own Temperature)
            label = self.policy_pick(w, offers, labels)
            if label is not None:
                self.engine_moves += 1
                w.act((label, w.ids_at(offers[label].from_square), "present"))
                w.pend["Black"] = {}
                return
        if self.rng.random() < self.p:
            by_uci = {offers[x].uci(): x for x in labels}
            board = chess.Board(w.board.to_fen())
            try:
                limit = chess.engine.Limit(nodes=self.depth) if self.spec.startswith("lc0") else chess.engine.Limit(depth=self.depth)
                eng = self.engine()
                eng.timeout = 60   # (every engine's calls bounded: python-chess's SimpleEngine timeout, seconds)
                infos = eng.analyse(board, limit, game=object(),
                                              **({"multipv": self.k} if self.k > 1 else {}))
                infos = infos if isinstance(infos, list) else [infos]
                top = [i["pv"][0].uci() for i in infos if i.get("pv")]
                top = [u for u in top if u in by_uci]
                if top:
                    label = by_uci[self.rng.choice(top)]
                    self.engine_moves += 1
            except Exception:
                self.close()
        if label is None:
            label = self.rng.choice(labels)
            self.random_moves += 1
        w.act((label, w.ids_at(offers[label].from_square), "present"))
        w.pend["Black"] = {}
