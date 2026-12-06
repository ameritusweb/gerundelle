"""R0 / R1 (PLAN.md): the site's mind played deterministically, the whole mind digested after every think (test_r2.digest's form).
  --code site    the bundle as served (site/), pure Python as the page runs it
  --code today   today's code (cognitivechess_v2, analogy/molecules) with the site's configuration (web_chess.new_mind's calls) and the
                 switches added since 2026-11-21 set off (--off: a JSON {target: value} of them, applied after the configuration)
The mind plays Black (the page's default), its world seeded (new_mind's clock seed: --seed); White scripted: the first legal move in UCI
order, from the board (two runs agree as long as their boards do). Out: one JSON line a think: slice, board, digest.
  python -X utf8 r0.py --code site --seed 7 --thinks 300 --out r0_site.jsonl"""
import argparse
import hashlib
import json
import os
import pickle
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
V2 = os.path.join(ROOT, "cognitivechess_v2")
SITE = os.path.join(HERE, "site")
SKIP = {"tool", "act", "_noticed_by", "understanding", "meta", "territory", "mind", "world", "inquiry", "phases"}


# (the state compared as cognitivechess_v3/test_r2.py compares it — copied, not imported: nothing of v3 on the site mind's path)
CORE_CACHES = {"mind": {"_sigs", "_by_elem", "_sig_n", "_sig_t", "_related_kept", "_related_stamp", "_related_memo"},
               "und": {"_qk_memo", "arrivals", "follows", "together", "touched", "touched_by", "touched_by_n"},
               "meta": {"_situation_base"}, "agent": {"_owner_memo"}}
CORE = {"core": None, "owns": False}   # (set by main when the core is installed)


def h(v):
    """content and order, not identity: pickled with no memo (test_r2.h)"""
    import io
    f = io.BytesIO()
    p = pickle.Pickler(f, protocol=5)
    p.fast = True
    try:
        p.dump(v)
    except (ValueError, RecursionError):
        if isinstance(v, dict):
            return "d:" + hashlib.sha256("".join(h(k) + h(x) for k, x in v.items()).encode()).hexdigest()[:16]
        if isinstance(v, (list, tuple, set, frozenset)):
            return "s:" + hashlib.sha256("".join(h(x) for x in v).encode()).hexdigest()[:16]
        f = io.BytesIO()
        pickle.Pickler(f, protocol=5).dump(v)
        return "memo:" + hashlib.sha256(f.getvalue()).hexdigest()[:16]
    except Exception:   # noqa: BLE001
        return "repr:" + hashlib.sha256(repr(v).encode()).hexdigest()[:16]
    return hashlib.sha256(f.getvalue()).hexdigest()[:16]


def plain(v):
    """the core's views as the plain dicts and lists they stand for (test_r2.plain)"""
    if hasattr(v, "to_py"):
        return v.to_py()
    if isinstance(v, dict) and any(hasattr(x, "to_py") for x in v.values()):
        return {k: (x.to_py() if hasattr(x, "to_py") else x) for k, x in v.items()}
    return v


def canon(v, depth=0):
    """contents apart from iteration order: a set as its sorted members (by repr), a dict-like as a plain dict of its items in key
    order, recursively a few levels"""
    if depth > 4:
        return v
    if isinstance(v, (set, frozenset)):
        return ("set", sorted((canon(x, depth + 1) for x in v), key=repr))
    if hasattr(v, "items") and not isinstance(v, (str, bytes)):
        try:
            return ("dict", sorted(((k, canon(x, depth + 1)) for k, x in v.items()), key=lambda kv: repr(kv[0])))
        except Exception:   # noqa: BLE001
            return v
    if isinstance(v, (list, tuple)):
        return type(v)(canon(x, depth + 1) for x in v)
    return v


def records(und):
    """the SOV's records in one canonical form: the core's where it owns them, else the Python's (test_r2.records)"""
    if CORE["owns"]:
        arr, fol, tog, tch = CORE["core"].records_dump()
    else:
        arr = list(und.arrivals.items())
        fol = [(a, b, n) for a, row in und.follows.items() for b, n in row.items()]
        tog = [(a, b, n) for a, row in und.__dict__.get("together", {}).items() for b, n in row.items()]
        tch = [tuple(p) for p in und.__dict__.get("touched", ())]
    canon = (sorted(x for x in arr if x[1] > 0), sorted(fol), sorted(tog), sorted(tuple(sorted(p)) for p in tch))
    return hashlib.sha256(repr(canon).encode()).hexdigest()[:16]


def digest(agent, rec):
    m = agent.mind
    out = {"und.records": records(m.understanding)}
    for label, o in (("mind", m), ("und", m.understanding), ("meta", m.meta), ("terr", m.territory), ("phases", m.phases),
                     ("inquiry", m.inquiry), ("agent", agent)):
        for k in sorted(o.__dict__):
            v = o.__dict__[k]
            if k in SKIP or k in CORE_CACHES.get(label, ()) or callable(v):
                continue
            if label == "agent" and k == "want_dreams_done":   # (each want-dream's seconds, wall-clock, dropped)
                v = [tuple(x[:3]) + tuple(x[4:]) for x in v]
            if label == "mind" and k == "p":   # (the site's own Params fields: the 33 the install adds at their off values aren't its state)
                v = {f: x for f, x in sorted(v.__dict__.items()) if f not in SITE_ADDED}
            try:
                pv = plain(v)
                out[f"{label}.{k}"] = h(canon(pv))   # (contents: sets sorted, dicts as plain dicts in their key order)
                out[f"order.{label}.{k}"] = h(pv)    # (and the order things are iterated in, apart)
            except Exception as e:   # noqa: BLE001
                out[f"{label}.{k}"] = f"<{type(e).__name__}>"
    for k in sorted(rec or {}):
        try:
            out[f"rec.{k}"] = h(plain(rec[k]))
        except Exception as e:   # noqa: BLE001
            out[f"rec.{k}"] = f"<{type(e).__name__}>"
    return out


SITE_ADDED = set()   # (set by main from v4's mind_core.SITE_MISSING_PARAMS when the core is installed)


def setup(code):
    sys.path.insert(0, V2)
    from mate_oracle import ENGINE
    sys.path.remove(V2)
    sys.modules.pop("mate_oracle", None)
    os.environ["SITE_SF"] = ENGINE
    os.environ["GERUNDELLE_PURE"] = "0" if os.environ.get("R0_FAST") == "1" else "1"   # (R0_FAST: the site's own Rust kernels, gerundelle_fast)
    if code == "site":
        os.environ["GERUNDELLE"] = os.path.join(SITE, "g")
        sys.path[:0] = [SITE, os.path.join(HERE, "board", "kernel"), os.path.join(SITE, "app", "cognitivechess_v2"),   # (v4's own board)
                        os.path.join(SITE, "app"), os.path.join(SITE, "g")]
        for m in [k for k in sys.modules if k == "chess" or k.startswith("chess.")]:
            del sys.modules[m]
    else:
        os.environ["GERUNDELLE"] = __import__("paths").GERUNDELLE
        sys.path[:0] = [os.path.join(V2, "traces", "rust_w"), V2, __import__("paths").GERUNDELLE]


def build(code, seed, off, human_white=True):
    """the page's Game, new_mind(human_white=True, mates on), on the code chosen: the bundle's web_chess.py in both (today's code: only
    web_chess from the bundle, every module it imports today's), the later switches then off"""
    import time as _t
    if code == "today":
        sys.path.append(os.path.join(SITE, "app", "cognitivechess_v2"))   # (last: only what today's code hasn't, web_chess, from the bundle)
    import web_chess
    real = _t.time
    _t.time = lambda: float(seed)   # (new_mind seeds its world with int(time.time()) % 1000)
    try:
        g = web_chess.Game()
        g.new_mind(human_white=human_white, mates=True)
    finally:
        _t.time = real
    for k, v in (off or {}).items():   # (the switches added since 2026-11-21, off: R1)
        if k.startswith("world."):
            setattr(g.w, k[6:], v)
        elif not k.startswith("env."):
            setattr(g.a.mind.p, k, v)
    return g


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--code", choices=("site", "today"), required=True)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--thinks", type=int, default=300)
    ap.add_argument("--off", default=None)
    ap.add_argument("--world", default=None, help="v4: the site's plan readings on v4's board (site_world.install)")
    ap.add_argument("--world-check", action="store_true", help="with --world v4: both run, every disagreement counted")
    ap.add_argument("--core", default=None, help="v4: the site mind on cognitivechess_v4/core's Rust core (mind_core.install after new_mind)")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    if os.environ.get("R0_STACK"):   # (every thread's stack after R0_STACK seconds, repeating: where a run waits)
        import faulthandler
        faulthandler.dump_traceback_later(int(os.environ["R0_STACK"]), repeat=True, file=sys.stderr)
    off = json.load(open(args.off, encoding="utf-8")) if args.off else {}
    for k, v in off.items():
        if k.startswith("env."):
            os.environ[k[4:]] = str(v)
    setup(args.code)
    import chess
    g = build(args.code, args.seed, off)
    world_check = None
    if args.world == "v4":   # (the site's plan readings on v4's board: site_world.py)
        sys.path.insert(0, HERE)
        import site_world
        world_check = site_world.install(check=args.world_check)
    if args.core == "v4":   # (v4's own copy of the core, edited to reproduce the site's Python: PLAN.md)
        sys.path.insert(0, os.path.join(HERE, "core"))
        import mind_core
        CORE["core"] = mind_core.install(g.a)
        CORE["owns"] = "observe" in mind_core.PARTS   # (the core owns the SOV's records with "observe": test_r2's owns)
        SITE_ADDED.update(k for k in mind_core.SITE_MISSING_PARAMS if not hasattr(type(g.a.mind.p), "__dataclass_fields__")
                          or k not in type(g.a.mind.p).__dataclass_fields__)
    if os.environ.get("R0_DUMP"):   # (the configuration as built: Params and the world's settings, for R1's off-list)
        wv = {}
        for cls in reversed(type(g.w).__mro__):   # (every class the world inherits from: its readings live up the chain)
            wv.update({k: repr(v)[:200] for k, v in cls.__dict__.items() if not k.startswith("__") and not callable(v)
                       and not isinstance(v, (staticmethod, classmethod, property))})
        wv.update({k: repr(v)[:200] for k, v in sorted(g.w.__dict__.items()) if isinstance(v, (bool, int, float, str, type(None)))})
        json.dump(dict(params={k: repr(v)[:200] for k, v in sorted(g.a.mind.p.__dict__.items())}, world=wv),
                  open(os.environ["R0_DUMP"], "w", encoding="utf-8"), indent=0)
        return
    import web_chess   # (after build: for today's code, build puts the bundle's web_chess on the path)
    a, w = g.a, g.w
    if os.environ.get("R0_PP"):   # (every push_predictions call's output in order: where the world's order parts)
        pp_log = open(f"{args.out}.pp.jsonl", "w", encoding="utf-8")
        W_ = type(w)
        o_pp = W_.push_predictions

        def pp_(self_, *ar, **kw):
            res_ = o_pp(self_, *ar, **kw)
            if self_ is w:
                pp_log.write(json.dumps(dict(t=a.mind.t, memo=len(self_._plan_memo), out=[[str(x[0]), str(x[3]), str(x[4])] for x in res_])) + "\n")
            return res_
        W_.push_predictions = pp_
    if os.environ.get("R0_OM"):   # (each plans.one_move computed, not memo-served: its board and its result's order)
        import plans as _plans
        om_log = open(f"{args.out}.om.jsonl", "w", encoding="utf-8")
        o_om = _plans.one_move

        def om_(board, them, me, memo):
            key_ = ("one", board.zobrist_hash(), them, _plans.THROUGH_CHECK)
            fresh_ = key_ not in memo
            res_ = o_om(board, them, me, memo)
            if fresh_:
                om_log.write(json.dumps(dict(t=a.mind.t, z=str(board.zobrist_hash()), them=bool(them), n=len(memo),
                                             order=[str(g) for g in res_])) + "\n")
            return res_
        _plans.one_move = om_
        import plansworld as _pw
        if getattr(_pw, "plans", None) is _plans:
            pass
    if os.environ.get("R0_TIMES"):   # (wall-clock seconds inside chosen functions: timing_probe.py)
        sys.path.insert(0, HERE)
        import timing_probe
        timing_probe.install(os.environ["R0_TIMES"])
        if getattr(w, "in_their_shoes", None) is not None:   # (the opponent's reply, a closure on the world: timed as "shoes.reply")
            import time as _tt
            o_shoes = w.in_their_shoes
            timing_probe.TIMES["shoes.reply"] = [0.0, 0]

            def shoes_(world_, _o=o_shoes):
                t_ = _tt.perf_counter()
                try:
                    return _o(world_)
                finally:
                    r_ = timing_probe.TIMES["shoes.reply"]
                    r_[0] += _tt.perf_counter() - t_
                    r_[1] += 1
            w.in_their_shoes = shoes_
    M = type(a.mind)
    o_tick = M.tick
    out = open(args.out, "w", encoding="utf-8")
    count = [0]
    act_log_ = []

    if os.environ.get("V4_TRACE_ID") and args.core != "v4":   # (the pure side of the core's V4HL trace: Python's half_life, term by term)
        o_hl = M.half_life
        tid_ = os.environ["V4_TRACE_ID"]

        def hl_(self_, m, blocked):
            h_ = o_hl(self_, m, blocked)
            if m.id == tid_:
                sys.stderr.write(f"V4HL pure ll={max(m.last_level, 0)} c={m.c} tw={float(self_.top_wins.get(m.id, 0))!r} "
                                 f"s={self_.S.get(m.id, 0.0)!r} nov={self_.novelty(m)!r} blocked={float(blocked)!r} h={h_!r}\n")
                sys.stderr.flush()
            return h_
        M.half_life = hl_

    if os.environ.get("V4_TRACE_ACT"):   # (every write of one molecule's act: its value and the Python caller, to stderr)
        import molecules as _mol
        import traceback as _tb
        tid2_ = os.environ["V4_TRACE_ACT"]
        o_set = _mol.Molecule.__setattr__

        def set_(self_m, k, v):
            if k == "act" and getattr(self_m, "id", None) == tid2_:
                fr_ = _tb.extract_stack(limit=3)[0]
                sys.stderr.write(f"V4ACT {v!r} from {fr_.name}:{fr_.lineno}\n")
            o_set(self_m, k, v)
        _mol.Molecule.__setattr__ = set_
        o_init = _mol.Molecule.__init__

        def init_(self_m, *ar_, **kw_):
            o_init(self_m, *ar_, **kw_)
            if getattr(self_m, "id", None) == tid2_:
                sys.stderr.write(f"V4ACT new {getattr(self_m, 'act', None)!r} from {_tb.extract_stack(limit=3)[0].name}\n")
        _mol.Molecule.__init__ = init_

    def tick(self_, *ar, **kw):
        if (os.environ.get("V4_TRACE_ID") or os.environ.get("V4_TRACE_ACT")) and self_ is a.mind:
            sys.stderr.write(f"V4THINK {count[0] + 1}\n")
            sys.stderr.flush()
        watch_ = os.environ.get("R0_ACT")   # (one molecule's act before and after each tick: R0_ACT=<id>, R0_ACT_AT=<thinks>)
        if watch_ and self_ is a.mind and count[0] + 1 in {int(x) for x in os.environ.get("R0_ACT_AT", "").split(",") if x}:
            m0_ = self_.pool.get(watch_)
            act_log_.append(dict(think=count[0] + 1, before=(repr(m0_.act) if m0_ is not None else None),
                                 last_level=getattr(m0_, "last_level", None), c=getattr(m0_, "c", None),
                                 top_wins=repr(self_.top_wins.get(watch_, 0)), S=repr(self_.S.get(watch_, 0.0))))
        rec = o_tick(self_, *ar, **kw)
        if watch_ and self_ is a.mind and act_log_ and act_log_[-1]["think"] == count[0] + 1 and "after" not in act_log_[-1]:
            m1_ = self_.pool.get(watch_)
            act_log_[-1]["after"] = repr(m1_.act) if m1_ is not None else None
            act_log_[-1]["S_after"] = repr(self_.S.get(watch_, 0.0))
            json.dump(act_log_, open(f"{args.out}.act.json", "w", encoding="utf-8"))
        if self_ is a.mind:
            count[0] += 1
            out.write(json.dumps(dict(think=count[0], board=w.board.to_fen(),
                                      digest=({} if os.environ.get("R0_NODIGEST") else digest(a, rec)))) + "\n")
            if os.environ.get("R0_LEVELS") and count[0] in {int(x) for x in os.environ["R0_LEVELS"].split(",")}:   # (a think's levels in full)
                json.dump([dict(bids={str(i): float(v) for i, v in dict(L.get("bids") or {}).items()},
                                winners=[str(x) for x in (L.get("winners") or [])]) for L in rec.get("levels") or []],
                          open(f"{args.out}.levels{count[0]}.json", "w", encoding="utf-8"), indent=0)
            if os.environ.get("R0_SHOW") and count[0] in {int(x) for x in os.environ.get("R0_SHOW_AT", "1").split(",")}:   # (values in full)
                objs_ = {"mind": a.mind, "und": a.mind.understanding, "meta": a.mind.meta, "agent": a}
                with open(f"{args.out}.show{count[0]}.txt", "w", encoding="utf-8") as f_:
                    for name_ in os.environ["R0_SHOW"].split(","):
                        lab_, k_ = name_.split(".", 1)
                        raw_ = objs_[lab_].__dict__.get(k_)
                        f_.write(f"== {name_} {type(raw_).__name__}\n{plain(raw_)!r}\n")
                    if os.environ.get("R0_POOL"):   # (each pool molecule's fields, one a line, in pool order)
                        f_.write("== pool\n")
                        for i_, m_ in list(a.mind.pool.items()):
                            f_.write(f"{i_}\t{m_!r}\n")
                    for name_ in os.environ.get("R0_KEYS", "").split(","):   # (a holder's keys in their order, one a line)
                        if name_:
                            lab_, k_ = name_.split(".", 1)
                            f_.write(f"== keys {name_}\n" + "\n".join(str(x) for x in list(objs_[lab_].__dict__.get(k_) or ())) + "\n")
        return rec
    M.tick = tick
    t0 = time.time()
    while count[0] < args.thinks and not g.over():
        if g.my_turn() is False:   # (White, scripted: the first legal move in UCI order, through the page's human())
            b = chess.Board(w.board.to_fen())
            g.human(sorted(b.legal_moves, key=lambda m: m.uci())[0].uci())
            continue
        if g.slices >= web_chess.MAX_SLICES:
            break
        g.think()
    out.close()
    print(f"{args.code}: {count[0]} thinks, {time.time() - t0:.1f}s; board {w.board.to_fen()}", flush=True)
    if os.environ.get("R0_TIMES"):
        print("times:\n" + timing_probe.report(), flush=True)
        _sw = sys.modules.get("site_world")
        if _sw is not None:
            print(f"   prefetch: {_sw.PREFETCH.get('jobs', 0)} searches begun; waited for {_sw.PREFETCH.get('wait_s', 0):.2f}s", flush=True)
            for k_, (t_, n_) in sorted((_sw.PREFETCH.get("rp_times") or {}).items(), key=lambda x: -x[1][0]):
                print(f"   read_plans' {k_}: {t_:.2f}s, {n_} calls", flush=True)
    if world_check is not None and args.world_check:
        print(f"world check (agree, disagree): {world_check}", flush=True)


if __name__ == "__main__":
    try:
        main()
    finally:   # (the js stand-in's Stockfish closed here: Python waits on its thread before atexit runs, so an error hung the exit)
        _sw = sys.modules.get("site_world")   # (the prefetch's engines closed too)
        if _sw is not None and _sw.PREFETCH.get("pool") is not None:
            _q = _sw.PREFETCH["pool"]
            while not _q.empty():
                try:
                    _q.get_nowait().quit()
                except Exception:
                    pass
            _sw.PREFETCH["ex"].shutdown(wait=False)
        _js = sys.modules.get("js")
        if _js is not None and getattr(_js, "_eng", None) is not None:
            try:
                _js._eng.quit()
            except Exception:
                pass
