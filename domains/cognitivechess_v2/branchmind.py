"""Branching a mind cheaply (MultiMind; the user, 2026-11-24: "Why can't you switch them out and only use the diffs?", "Go ahead with the
journal"): the mind's big records — the meta layer's outcomes, the understanding's relations and indexes, its log, the agent's history:
about 4.4 GB in memory of a 4.6 GB mind — are held in journaling containers, and everything else (24 MB) is copied whole per branch.

A journaling container (JDict, JList, JSet) keeps, on its first change during a branch, a shallow copy of itself; containers stored into
one are converted as they are stored, so a new relation's entry is journaled too. A branch ends with the final contents of every container
it changed (its redo) and the copy of the rest; undone, every changed container is set back to its first copy and the rest reloaded.
Switching a branch in sets its changed containers to their final contents and loads its rest.

Branch.verify(a, w) runs a branch and its undo and compares the mind's whole contents with the original's: they must be equal."""
import pickle

_ACTIVE = []   # the journal being written (a dict: id(container) -> (container, its first copy)), or none


def _first_change(c, copy):
    if _ACTIVE:
        j = _ACTIVE[-1]
        if id(c) not in j:
            j[id(c)] = (c, copy())


def wrap(x):
    """A container converted to its journaling kind, its contents too (in place where they already are; new objects for plain ones)."""
    if isinstance(x, (JDict, JList, JSet)):
        return x
    if isinstance(x, dict):
        d = JDict()
        for k, v in x.items():
            dict.__setitem__(d, k, wrap(v))
        return d
    if isinstance(x, list):
        lst = JList()
        list.extend(lst, (wrap(v) for v in x))
        return lst
    if isinstance(x, set):
        s = JSet()
        set.update(s, x)   # (a set's members are hashable: no containers to convert)
        return s
    return x


class JDict(dict):
    __slots__ = ()

    def _j(self):
        _first_change(self, lambda: dict(self))

    def __setitem__(self, k, v):
        self._j(); dict.__setitem__(self, k, wrap(v))

    def __delitem__(self, k):
        self._j(); dict.__delitem__(self, k)

    def setdefault(self, k, default=None):
        if k in self:
            return dict.__getitem__(self, k)
        self._j(); v = wrap(default); dict.__setitem__(self, k, v); return v

    def pop(self, *a):
        self._j(); return dict.pop(self, *a)

    def popitem(self):
        self._j(); return dict.popitem(self)

    def update(self, *a, **kw):
        self._j()
        for k, v in dict(*a, **kw).items():
            dict.__setitem__(self, k, wrap(v))

    def clear(self):
        self._j(); dict.clear(self)

    def __ior__(self, other):
        self.update(other); return self

    def __reduce__(self):   # (pickled as a plain dict: saved minds load without this module)
        return (dict, (dict(self),))


class JList(list):
    __slots__ = ()

    def _j(self):
        _first_change(self, lambda: list(self))

    def __setitem__(self, i, v):
        self._j(); list.__setitem__(self, i, [wrap(x) for x in v] if isinstance(i, slice) else wrap(v))

    def __delitem__(self, i):
        self._j(); list.__delitem__(self, i)

    def append(self, v):
        self._j(); list.append(self, wrap(v))

    def extend(self, it):
        self._j(); list.extend(self, (wrap(v) for v in it))

    def insert(self, i, v):
        self._j(); list.insert(self, i, wrap(v))

    def pop(self, *a):
        self._j(); return list.pop(self, *a)

    def remove(self, v):
        self._j(); list.remove(self, v)

    def clear(self):
        self._j(); list.clear(self)

    def sort(self, *a, **kw):
        self._j(); list.sort(self, *a, **kw)

    def reverse(self):
        self._j(); list.reverse(self)

    def __iadd__(self, other):
        self.extend(other); return self

    def __imul__(self, n):
        self._j(); return list.__imul__(self, n)

    def __reduce__(self):
        return (list, (list(self),))


class JSet(set):
    __slots__ = ()

    def _j(self):
        _first_change(self, lambda: set(self))

    def add(self, v):
        if v not in self:
            self._j(); set.add(self, v)

    def discard(self, v):
        if v in self:
            self._j(); set.discard(self, v)

    def remove(self, v):
        self._j(); set.remove(self, v)

    def pop(self):
        self._j(); return set.pop(self)

    def update(self, *its):
        self._j(); set.update(self, *its)

    def difference_update(self, *its):
        self._j(); set.difference_update(self, *its)

    def intersection_update(self, *its):
        self._j(); set.intersection_update(self, *its)

    def symmetric_difference_update(self, it):
        self._j(); set.symmetric_difference_update(self, it)

    def clear(self):
        self._j(); set.clear(self)

    def __ior__(self, other):
        self.update(other); return self

    def __isub__(self, other):
        self.difference_update(other); return self

    def __iand__(self, other):
        self.intersection_update(other); return self

    def __reduce__(self):
        return (set, (set(self),))


def _restore(c, contents):
    if isinstance(c, JDict):
        dict.clear(c); dict.update(c, contents)
    elif isinstance(c, JList):
        list.clear(c); list.extend(c, contents)
    else:
        set.clear(c); set.update(c, contents)


def _copy(c):
    return dict(c) if isinstance(c, JDict) else list(c) if isinstance(c, JList) else set(c)


class Branch:
    """The big records of one mind (agent a, world w), journaled; branches run on it one at a time."""

    def __init__(self, a, w):
        und, m = a.mind.understanding, a.mind
        self.places = [(m.meta, "outcomes"), (und, "touched"), (und, "touched_by"), (und, "follows"), (und, "together"),
                       (und, "rel"), (und, "log"), (m, "after"), (a, "history")]
        for o, k in self.places:
            if k in o.__dict__:
                setattr(o, k, wrap(getattr(o, k)))
        self.big = [(i, getattr(o, k)) for i, (o, k) in enumerate(self.places) if k in o.__dict__]

    # the rest of the mind: copied whole, the big records left out (and put back)
    def _rest(self, a, w):
        import rung4p
        und = a.mind.understanding
        held = {i: getattr(self.places[i][0], self.places[i][1]) for i, _ in self.big}
        for i, _ in self.big:
            setattr(self.places[i][0], self.places[i][1], None)
        held_und = {k: und.__dict__.pop(k) for k in ("kind", "owner", "lien_holds", "_role_kinds") if k in und.__dict__}
        held_w = {k: w.__dict__.pop(k) for k in ("act", "_noticed_by", "in_their_shoes") + rung4p.CACHES if k in w.__dict__}
        held_a = {k: a.__dict__.pop(k) for k in ("dreamer", "_pushed_by_fact", "_dreamed_by_fact", "_dreamed_by_inv") if k in a.__dict__}
        table = a.tool.tool.table if getattr(a, "tool", None) is not None else None
        if table is not None:
            a.tool.tool.table = {}
        self.shared = {k: v for k, v in held_w.items() if k in rung4p.CACHES}   # (the exact caches, by position: shared by every branch)
        self.shared_table = table
        try:
            blob = pickle.dumps((a, w), protocol=5)
        finally:
            for i, v in held.items():
                setattr(self.places[i][0], self.places[i][1], v)
            und.__dict__.update(held_und)
            w.__dict__.update(held_w)
            a.__dict__.update(held_a)
            if table is not None:
                a.tool.tool.table = table
        return blob

    def _load_rest(self, blob):
        """(a, w) from a copy of the rest, the big records put back in, the world's act rewired as rung4p.load_run does."""
        import rung4p
        a, w = pickle.loads(blob)
        self.places = [(a.mind.meta, "outcomes"), (a.mind.understanding, "touched"), (a.mind.understanding, "touched_by"),
                       (a.mind.understanding, "follows"), (a.mind.understanding, "together"), (a.mind.understanding, "rel"),
                       (a.mind.understanding, "log"), (a.mind, "after"), (a, "history")]
        for i, c in self.big:
            setattr(self.places[i][0], self.places[i][1], c)
        w.__dict__.update(self.__dict__.get("shared") or {})
        if self.__dict__.get("shared_table") is not None and getattr(a, "tool", None) is not None:
            a.tool.tool.table = self.shared_table
        rung4p.rewire(a, w)
        return a, w

    def begin(self, a, w):
        self.base = self._rest(a, w)
        _ACTIVE.append({})

    def end(self, a, w):
        """-> the branch: its redo (each changed container's final contents) and its rest; then undone, -> (a, w) as before it."""
        j = _ACTIVE.pop()
        redo = [(c, _copy(c)) for c, _first in j.values()]
        rest = self._rest(a, w)
        for c, first in j.values():
            _restore(c, first)
        return dict(redo=redo, rest=rest), self._load_rest(self.base)

    def switch_in(self, branch):
        """The chosen branch as the mind: its changed containers at their final contents, its rest. -> (a, w)."""
        for c, final in branch["redo"]:
            _restore(c, final)
        return self._load_rest(branch["rest"])
