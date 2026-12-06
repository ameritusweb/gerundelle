"""The mind's tool for Sprouts (PLAN.md, decided from the theory 2026-12-05: chess's forced mates are read by a tool the mind asks, told,
and stand as its predictions; here the tool is the solver, exact). cognitivechess_v2/tool.py's and warpchess/tool.py's MindTool ported:
SovAgent reads `can_answer`, `ask` and `predictions` (Params.tool_use).

What it answers (my readings, named): asked about a push on offer (its id), whether that push wins the game with correct play after it
(the position it leaves has nim-sum 0): told as "<push> causes potential:game_won", and stood as a prediction of the win due by the end
of the game (the forces of the structure: p0 and the tool's word), for as long as the position is the one asked on; a push that does
not win gets nothing told (chess's reading: when nothing stops a plan, nothing is told). Asked about the win's region
(potential_game_won, the ownership question "how is this made mine?"), the same for every winning push on offer. Never a value, never a
recommendation among pushes (DRIFT.md rule 10): the tournament decides, and the mind's trust in told answers is its own record's.

Cost: the lands the solver had to solve for the answer, SLICE_LANDS of them a slice of the mind's waiting (my number); an answer from
the table costs one slice (the asking), as chess's does."""
from game import Solver

SLICE_LANDS = 50   # lands solved per slice the mind waits (my number)
WIN = "potential:game_won"


class SproutsTool:
    def __init__(self, world, solver=None):
        self.world = world
        self.solver = solver or Solver()
        self.predicted = []   # (position key, prediction item)
        self.calls = []       # (concept, answer, slices)

    def move_of(self, concept):
        """The move a push on offer now stands for (its id), or None."""
        for inv, mv in self.world.offered().items():
            if concept == f"{inv[0]}_push:{inv[1]}_{inv[2]}":
                return inv, mv
        return None

    def can_answer(self, concept):
        if self.world.over is not None:
            return False
        if concept in ("potential_game_won", WIN):
            return bool(self.world.offered())
        return self.move_of(concept) is not None

    def wins(self, mv):
        """Whether the move leaves the opponent a position of nim-sum 0 (the solver's ground truth)."""
        before = self.solver.nodes
        v = self.solver.nimber(self.world.pos.after(mv)) == 0
        return v, self.solver.nodes - before

    def stand(self, cid):
        """The win stood as a prediction the game will answer: due by the last slice the game can take (two a move, one spare)."""
        pos = self.world.pos
        left = 3 * pos.n - pos.moves_made   # moves the game can still take at most (lives left)
        key = self.world.position_key()
        for chain in ((cid,), ()):   # as the push's (a want's lead) and as the line itself, no pushes (it stands while the position stays a win)
            item = ("game_won", 2 * left + 1, frozenset({("p0", "tool")}), "game_won", chain)
            if (key, item) not in self.predicted:
                self.predicted.append((key, item))

    def ask(self, concept):
        """-> (told relations, slices the answer took)."""
        solved = 0
        told = []
        if concept in ("potential_game_won", WIN):
            for inv, mv in sorted(self.world.offered().items()):
                v, n = self.wins(mv)
                solved += n
                if v:
                    cid = f"{inv[0]}_push:{inv[1]}_{inv[2]}"
                    told.append((cid, "causes", WIN))
                    self.stand(cid)
        else:
            found = self.move_of(concept)
            if found is not None:
                inv, mv = found
                v, n = self.wins(mv)
                solved += n
                if v:
                    told.append((concept, "causes", WIN))
                    self.stand(concept)
        slices = max(1, -(-solved // SLICE_LANDS))
        self.calls.append((concept, list(told), slices))
        # nothing told beyond the predictions (warpchess's ask_line: "Nothing is told beyond the predictions; force_predict tells m1's push
        # it causes each"): a bare told relation "<push> causes potential:game_won" would stand on the push's structural id in every later
        # position, where the same structure may lose; the standing prediction is told through force_predict and taken back when the
        # position no longer predicts it (situational_told, the user's ruling that told links are situational). Found 2026-12-05: the
        # share fell from 0.78 to 0.69 at three spots as asks rose from 6 to 25-31 a run (runs/cm, runs/sep)
        return [], slices

    def predictions(self):
        """The tool's answers standing as predictions (force_predict reads them with the world's push_predictions): those given on the
        position as it stands now, and those given earlier that are still on their line (chess's mating line stays on track while the board
        is on the tool's tree, commit_on_track): a win told from an earlier position stands here, on the mind's turn, while the position
        is still a win with correct play (the solver's reading, from its table), carried by a push on offer now that keeps it. Dropped once
        the line is left. First a told win stood on the one position only, so every commitment to it dissolved after the first reply (the
        forces' one-ply reading never predicts a win two moves off): 10-12 commitments a run made, most dissolved (runs/e8)."""
        w = self.world
        now = w.position_key()
        out, kept = [], []
        carry = None
        for k, item in self.predicted:
            if k == now:
                kept.append((k, item))
                out.append(item)
            elif item[0] == "game_won":
                if carry is None:   # is the line still on? on the mind's turn, a win with correct play (nim-sum not 0); on the
                    carry = False   # opponent's, the position left to it a loss (nim-sum 0). First the line was read on the mind's turn
                    if w.over is None or w.over == w.me:   # only, so on every reply slice it was absent, the forces' reading had no win,
                        if w.pos.player != w.me:          # and the mind's own winning push was marked as breaking it (runs/e10)
                            if w.over == w.me or self.solver.nimber(w.pos) == 0:
                                carry = ("theirs", None)
                        elif w.offered() and self.solver.nimber(w.pos) != 0:
                            for inv, mv in sorted(w.offered().items()):
                                if self.solver.nimber(w.pos.after(mv)) == 0:
                                    carry = (inv, mv)
                                    break
                if carry:
                    inv, mv = carry
                    items2 = [(item[0], item[1], item[2], item[3], ())]   # the line itself, standing (Params.tool_lines_stand)
                    if inv != "theirs":   # and, on the mind's turn, the winning push on offer (a want's lead)
                        cid = f"{inv[0]}_push:{inv[1]}_{inv[2]}"
                        items2.append((item[0], item[1], item[2], item[3], (cid,)))
                    for item2 in items2:
                        if (now, item2) not in kept:
                            kept.append((now, item2))
                            out.append(item2)
        self.predicted = kept
        return out
