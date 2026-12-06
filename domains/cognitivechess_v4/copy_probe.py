"""Can a v4 site mind be copied mid-game (copy.deepcopy / pickle), so a switch can be tried at one decision and the copy dropped?"""
import copy
import os
import pickle
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ["R0_FAST"] = "1"
import r0
r0.setup("site")
sys.path.insert(0, os.path.join(HERE, "core"))
import mind_core
import site_world
site_world.install(check=False)
g = r0.build("site", 200, {}, human_white=False)
mind_core.install(g.a)
for _ in range(3):
    g.think()
for name, f in (("deepcopy", copy.deepcopy), ("pickle", lambda x: pickle.loads(pickle.dumps(x)))):
    try:
        h = f(g)
        print(name, "ok", type(h))
    except Exception:
        print(name, "failed:", traceback.format_exc().strip().splitlines()[-1])
os._exit(0)
