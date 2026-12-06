"""judge_world.py: settling, as cleancode settled (the user, 2026-11-28: "didn't we already solve it in codecraft and cleancode???" — the
judge never stopped: a lift always won, every episode ran to its cap, its outcome wherever the walk stood). Ported from cleancode/world.py:
  resting      a push too (go's pass; cleancode's ("resting", "hands", "holding")): it moves nothing, reaches only the hands, QUIET
  time         a tick gained each slice in which no lift is made and everything holds — tick_<n> `gained` comes into view, the slice
               after it leaves view, kept for good (give holds it, cleancode's run.give); resting while everything holds is predicted
               to gain the next tick (effects_after), so a lift away from a right order is a predicted loss against a predicted gain
  everything   my reading for a judge (cleancode's was every test passing): the move in slot 1 is Stockfish's best of the candidates,
  holds        every pair_1_<j> agreeing — read by the world only while it learns, as cleancode's world reads the tests
  settling     the decision closes when everything holds and SETTLE slices pass with no lift (in a game, unread: SETTLE slices with no
               lift), a slice after it is done (cleancode: else the last rest is blamed for the tick it never saw), or at the cap — each
               episode recorded settled or not"""
import os

p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "judge_world.py")
s = open(p, encoding="utf-8").read()


def rep(a, b):
    global s
    assert s.count(a) == 1, a[:80]
    s = s.replace(a, b)


rep('''def felt_parts(f):''', '''REST = ("resting", "hands", "holding")   # (cleancode/world.py's: a push too, go's pass)
SETTLE = 3   # (slices with everything held and nothing lifted before a decision is done: cleancode's number)
TIME = "time+0_gained"


def felt_parts(f):''')
# readings: the hands
rep('''        for i, j, o in self.lifts():   # (each lift on offer, pressing; one made shows what followed it, for the episode)
            out[o] = "pressing"
        out.update(self.lift_state)
        return out''', '''        for i, j, o in self.lifts():   # (each lift on offer, pressing; one made shows what followed it, for the episode)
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
        return f"tick_{getattr(self, 'gained', 0)}"''')
# the rest on offer
rep('''        for i, j, o in self.lifts():
            self._ij[(f"lift_over_{i}", o)] = (i, j)
            out.append((f"lift_over_{i}", o, "pressing"))   # (an offer reads pressing: a verdict seen is a change, never in a push's name)
        return out''', '''        for i, j, o in self.lifts():
            self._ij[(f"lift_over_{i}", o)] = (i, j)
            out.append((f"lift_over_{i}", o, "pressing"))   # (an offer reads pressing: a verdict seen is a change, never in a push's name)
        out.append(REST)
        return out''')
rep('''        for inv in self.invitations():
            i, j = self.ij(inv)
            up = self.ep["beats"].get((self.order[j - 1], self.order[i - 1]), 0)''', '''        for inv in self.invitations():
            if inv == REST:
                out[f"{inv[0]}_push:{inv[1]}_{inv[2]}"] = QUIET
                continue
            i, j = self.ij(inv)
            up = self.ep["beats"].get((self.order[j - 1], self.order[i - 1]), 0)''')
rep('''        if inv is None or not str(inv[0]).startswith("lift_over_") or self.ij(inv) is None:
            return set()''', '''        if inv == REST:   # (resting while everything holds: the next tick gained, as the forces say — cleancode's)
            return {f"{self.tick_name()}_gained"} if self.held_all() else set()
        if inv is None or not str(inv[0]).startswith("lift_over_") or self.ij(inv) is None:
            return set()''')
rep('''    def reaches(self, inv):
        i, j = self.ij(inv) or (0, 0)''', '''    def reaches(self, inv):
        if inv == REST:
            return {"hands"}
        i, j = self.ij(inv) or (0, 0)''')
# settling
rep('''        if self.ep is not None and (self.idle >= 2 or self.ep_slices >= 4 * len(self.order)):
            self.next_episode()''', '''        if self.ep is None:
            return
        if getattr(self, "closing", False):   # (a slice after it was done: cleancode's)
            self.closing = False
            self.next_episode()
            return
        settled = self.idle >= SETTLE and (self.held_all() or not self.learning)
        if settled or self.ep_slices >= 4 * len(self.order):
            self.ep_settled = settled
            self.closing = True''')
rep('''            self.episodes.append(dict(name=self.ep["name"], order=list(self.order), first=list(self.first_order),
                                      slices=self.ep_slices, swaps=self.ep_swaps))''', '''            self.episodes.append(dict(name=self.ep["name"], order=list(self.order), first=list(self.first_order),
                                      slices=self.ep_slices, swaps=self.ep_swaps, settled=getattr(self, "ep_settled", False)))
            self.ep_settled = False''')
# act: a rest is no lift; the tick
rep('''        legal = inv is not None and self.ep is not None and inv in offered
        if inv is not None:
            self.log.append((self.t, inv[0], legal))''', '''        legal = inv is not None and self.ep is not None and inv in offered and inv != REST
        if inv is not None:
            self.log.append((self.t, inv[0], inv in offered))''')
rep('''        elif self.ep is not None:
            self.idle += 1
        self.diffs = diffs
        self.t += 1
        return diffs


def give(a, w):''', '''        elif self.ep is not None:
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


def give(a, w):''')
rep('''    for o, st in w.shown.items():
        if w.is_pair(o) and st in ("agreeing", "disagreeing"):''', '''    for o in w.shown:   # time territory (cleancode's run.give): each tick gained the mind's for good
        if o.startswith("tick_"):
            a.track_region(o, True)
    for o, st in w.shown.items():
        if w.is_pair(o) and st in ("agreeing", "disagreeing"):''')
open(p, "w", encoding="utf-8").write(s)
print("ok")
