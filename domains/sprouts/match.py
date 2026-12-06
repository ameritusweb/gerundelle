"""Two minds on one game of Sprouts (go/goduel.py's Duel and GoSeat, ported; the user's chess v4 ruling, 2026-11-28: today's minds learn
better against each other, the baseline kept apart; and the dream's reply model, the reply as the mind would make it in their shoes, is
wrong against a random mover and right against a mind).

Each mind has its own seat (world.Seat with opponent=None, match=self): the same position, read from its side (hand, game, plan_stuck,
others). The two seats are one game kept in lockstep: each slice both seats act once, the side to move first; a seat's "the opponent's
push" (Seat.act -> match.reply(seat)) is the move the other mind made in its own seat this slice, or None while it has not chosen, so the
physics runs once per seat on the same position and the seats are checked identical every slice (Match.check). A seat whose mind has
not pushed when its turn is up is the one that forfeits (Seat.IDLE_CAP), both seats together.

Results (never shown to a mind): Match.results, each game's winner and starter, from seat 0's games.

    m = Match(n=3, seed=0); agents = {0: SovAgent on m.seats[0], 1: SovAgent on m.seats[1]}
    m.step(agents, after=give)   # one slice"""
from world import Seat


class Match:
    def __init__(self, n=3, seed=0):
        self.seats = {0: Seat(n=n, seed=seed, me=0, opponent=None, match=self), 1: Seat(n=n, seed=seed, me=1, opponent=None, match=self)}
        self.moves = {}    # (the match's slice, player) -> the move made in that player's own seat this slice
        self.clock = 0
        self.results = []

    def reply(self, seat):
        """The other mind's move this slice in its own seat, else None (not chosen yet: nothing lands in this seat this slice)."""
        return self.moves.get((self.clock, seat.them))

    def forfeited(self, seat):
        """A seat's mind forfeited its turn: the other seat shows the same end in its act this slice (found 2026-12-05: the league pair
        impatient-unflinching parted at a forfeit, one seat over and the other not)."""
        other = self.seats[seat.them]
        other._forfeit_from = seat.over

    def order(self):
        """The side to move acts first in a slice, so the other seat sees its push the same slice."""
        first = self.seats[0].pos.player
        return [first, 1 - first]

    def check(self):
        a, b = self.seats[0], self.seats[1]
        assert a.pos.regions == b.pos.regions and a.pos.degree == b.pos.degree and a.pos.player == b.pos.player, (self.clock, a.pos.regions, b.pos.regions)
        assert a.pending == b.pending and a.over == b.over and a.game_no == b.game_no, (self.clock, a.pending, b.pending, a.over, b.over)

    def step(self, agents, after=None):
        """One slice: each mind's tick, the side to move first; after(player, agent, seat) is the runner's territory (run.give)."""
        for player in self.order():
            agent, seat = agents[player], self.seats[player]
            moved = seat.pos.moves_made
            agent.mind.potentials = seat.potentials()
            agent.tick()
            if seat.pos.moves_made > moved and seat.pos.made["player"] == player:   # its own push this slice: the other seat's reply
                self.moves[(self.clock, player)] = seat.pos.made["move"]
            if after is not None:
                after(player, agent, seat)
        self.check()
        if len(self.seats[0].games) > len(self.results):
            self.results.append(dict(self.seats[0].games[-1]))
        for k in [k for k in self.moves if k[0] < self.clock - 2]:
            del self.moves[k]
        self.clock += 1
