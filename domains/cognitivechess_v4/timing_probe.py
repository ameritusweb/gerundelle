"""Wall-clock seconds spent inside chosen functions of a run (nested calls counted in their callers too): installed by r0.py when
R0_TIMES names them as module:Class.method or module:function. (v4: the speed work — samplers gave shares that didn't hold.)"""
import importlib
import time

TIMES = {}


def install(spec):
    for item in [x for x in spec.split(",") if x]:
        mod_name, attr = item.split(":", 1)
        mod = importlib.import_module(mod_name)
        owner, name = (getattr(mod, attr.split(".")[0]), attr.split(".")[1]) if "." in attr else (mod, attr)
        fn = getattr(owner, name)
        TIMES[item] = [0.0, 0]

        def wrap(*a, _fn=fn, _k=item, **kw):
            t = time.perf_counter()
            try:
                return _fn(*a, **kw)
            finally:
                r = TIMES[_k]
                r[0] += time.perf_counter() - t
                r[1] += 1
        setattr(owner, name, wrap)


def report():
    return "\n".join(f"   {v[0]:6.2f}s {v[1]:8d} calls  {k}" for k, v in sorted(TIMES.items(), key=lambda x: -x[1][0]))
