"""Run a Gerundelle mind in the Sprouts force world (PLAN.md step M; world.py, game.py).

The mind is the newest (shared/newest_mind.py: the chess v4 app's Params, chess-only parts left out), nothing added (blockbreaker's
run.py). No want is placed: the mind's wants form through ownership (own_wants), its gains through the world's to-gain regions
(world_gain_regions: the open regions, a region settled the gain) and its owned predictions (force_predictions).

Territory given by the runner (PLAN.md sec. 4; decided from the theory 2026-12-05: the rules' conditions alone):
- the win, owned from the start: own_prediction("potential:game_won") (zodiac/battle.py, as chess owns mate+0);
- the opponent's plan to leave the mind without a move, plan_stuck: held at none, contested at stoppable, lost at unstoppable
  (plansworld.give's plan ladder; zodiac's plan_weak).
The first mapping, a region the mind's own move settled as the mind's for good (tetris's own_clears) with open regions to gain, is kept
as the arm --arm settled: a settled region is no one's (the opponent cannot act there, nor can the mind), and its wants drove the
divisions that lost games as starter (PLAN.md, M).

Ground truth for the record (never shown to the mind): game.Solver at n <= 4, every decision marked with whether a winning move
existed and whether the push made was one (instrument I.a).

Arms: --arm mind; --arm noterritory (Params.territory False: tetris's evidence arm); --arm random (a seeded random mover on the
mind's side: the baseline).

Run: PYTHONHASHSEED=0 python -u -X utf8 run.py [--seed 0] [--games 40] [--n 3] [--arm mind] [--out DIR]"""
import argparse
import collections
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hashseed  # noqa: E402,F401  (zodiac's: relaunches with PYTHONHASHSEED=0 unless set)
sys.path.insert(0, __import__("paths").GERUNDELLE)
sys.path.insert(0, __import__("paths").domain('warpchess'))
sys.path.insert(0, __import__("paths").domain('shared'))
from newest_mind import CHESS_ONLY, newest_params, source  # noqa: E402
from sov_agent import SovAgent  # noqa: E402
from potential import ForceMind  # noqa: E402

import dream_sprouts  # noqa: E402
import sprouts_tool  # noqa: E402  (its own name: warpchess/tool.py is on the path first)
from game import Solver  # noqa: E402
from world import PLAN, RandomPlayer, Seat, region  # noqa: E402

WIN = "potential:game_won"


class SproutsAgent(SovAgent):
    """SovAgent with the want-dream on the seat's copies (dream_sprouts.dream_for_want), called in perceive as cognitivechess_v2's
    rung4p.Player and zodiac's BattleAgent call theirs; Params.dream_for_want (the newest mind's, kept: this domain has its own dreamer,
    shared/newest_mind.py's rule)."""

    def perceive(self):
        inputs, invs = super().perceive()
        if self.mind.p.dream_for_want:   # (the dream answers its edges by the position each push was made from: world.push_keys)
            dream_sprouts.dream_for_want(self, invs)
        return inputs, invs

    LINE_DUE = 6   # slices from the line's first push to the win shown: push, landing, reply, landing, push, landing (one spare: zodiac's)

    def force_predict(self):
        """The forces' own predictions (SovAgent), then the dream's lines to the win from this position as sequences the mind can commit
        to (commit_offers reads sequence_predicted; chess v2's dream told edges only, and a told edge competes for nothing)."""
        super().force_predict()
        lines = self.__dict__.get("dream_lines", {}).get(self.world.position_key(), [])
        if not lines or not self.mind.p.commit:
            return
        und = self.mind.understanding
        sovs = und.__dict__.setdefault("prediction_sovs", {})
        pid = "prediction:game_won:line"
        if pid not in sovs:
            sovs[pid] = dict(effect="game_won", forces=frozenset({("p0", "p1")}), instances=[])
            und.add(pid, "causes", "potential:game_won", "told", 1.0)
            und.add("potential:game_won", "caused_by", pid, "told", 1.0)
        seq = self.__dict__.setdefault("sequence_predicted", [])
        for a_, b_ in lines:
            entry = ("game_won", self.LINE_DUE, "game_won", pid, [a_, b_])
            if entry not in seq:
                seq.append(entry)


def build(seed, n=3, dream=False, settled_gains=False, use_tool=True):
    w = Seat(n=n, seed=seed, me=0, opponent=RandomPlayer(seed))
    w.settled_gains = settled_gains   # (the territory arm: PLAN.md sec. 4; False = the rules' conditions alone, the theory's)
    # others_not_caused (the user's switch, zodiac 2026-11-22/23: another's doing, world.others, is not the watched push's effect), on
    # as in every world that says who moved what; the chess app's set lacks it because its world routes the other side's slice through
    # NEWS_IN_WATCH. Measured without it (runs/relations_s0.txt, 20 games): 247 of 620 lived causes relations were the reply's (the
    # opponent's region drawing, written as the mind's push's effect).
    # stand_made_push (2026-12-05, this track; shared switch, off by default): the push just made is found in did_log at this tick's clock,
    # so what the forces predicted for it stands; without it no push prediction ever stood here (PLAN.md, M).
    extra = {"others_not_caused": True, "stand_made_push": True,
             "commit_facts_now": True,   # (the user's zodiac switch, 2026-11-22: a commitment's outcome read in the situation of its last push)
             "needs_claimable": True,   # (2026-12-05, this track; shared switch: a fact of an unclaimable object is never a way's need)
             "ask_binds_slots": True,   # (2026-12-05, this track; shared switch: the ask about the win binds to the win's open slot)
             "affords_evidence": False,   # (the user's requested fix of affords, sov_capacity 2026-12-02. One seed over 80 games read it good
             # (runs/affords_s0); five seeds at three spots read it below the build without it in 5 of 5 on the share (0.70 against 0.77) and 4
             # of 5 on games, relations 10% fewer (runs/e18/n3 against e17). Off here by that measurement; the arm --arm affords keeps it)
             "tool_leads_only": True,   # (2026-12-05, this track; shared switch: the tool's answers are leads and lines to commit to, not stood)
             "tool_lines_stand": False,   # (2026-12-05, this track; shared switch: the tool's standing line counts as predicted while it holds.
    # Measured off: runs/e11 against e8, five seeds at three and four spots: standing the line did not earn its place (four spots: games
    # above random 2 of 5 against 4 of 5; three spots: the share 0.67 against 0.70), rejections still 4-23 a run. The arm --arm standlines)
             "ask_experiments": True, "conflict_mitigation": 10.0}   # (the user's chess v4 rulings, 2026-12-02: the ask of an understanding
    # question is an experiment in its own lane, resolving the SOV's conflict rather than directing action, yielding to the board by a
    # temperament of its own, set at 10; first the ask competed as a push and was made 5-7 times in 40 games, E2)
    if not dream:
        extra["dream_for_want"] = False
    if not use_tool:
        extra["tool_use"] = False
    # tool_use kept from the newest mind (decided from the theory 2026-12-05: chess's forced mates come from a tool the mind asks, told;
    # here the solver, tool.SproutsTool); dream_for_want kept: its own dreamer
    a = SproutsAgent(w, ForceMind(newest_params(extra=extra, drop=())))
    if use_tool:
        a.tool = sprouts_tool.SproutsTool(w)
    return a, w


def give(agent, world):
    """The runner's territory (WORLD_CONTRACT sec. 4, "in every harness"), after each tick."""
    terr = agent.mind.territory
    if "potential_game_won" not in terr.rows:   # the win, owned from the start
        agent.own_prediction(WIN, True)
    # the game lost is the loss of the win (the user: a missed gain is a lived loss of territory; the only gain here is the win): held
    # while the game is playing or won, lost when it is lost, held again when a new game begins. First the win stayed held through every
    # loss, so no slot ever opened on it, no want for the win formed before a win was in the forces' sight, and mid-game the mind wanted
    # nothing (E4, 2026-12-05: at four spots no better than random)
    st_g = world.shown.get("game")   # zodiac's road (battle.py): contested while the fight is on, held when won, lost when lost
    if os.environ.get("SPROUTS_WINCLAIM", "1") != "1":   # (SPROUTS_WINCLAIM=0: the arm with the win held through, E2's form)
        return
    agent.track_region("potential_game_won", st_g in ("playing", "won"), contested=(st_g == "playing"))
    # the game's end is the claim on the win: the mind's last push claimed it and it took (won) or failed (lost), written in the register's
    # own claim record for the region (Territory rows' claims: tried, took), as a push that changes a claimable region is written by
    # Territory.update. Traced 2026-12-05 (E4's null): the win region had no claims, so its contested pull was exactly 1 + 0 all game
    # (Territory.pull: 1 + holding strength x the uniqueness weight), the slot never won the top, no ownership question was posed, the
    # tool was not asked and no want for the win formed mid-game. "Joy is a claim that took" (README_v2): a game won is that claim
    if st_g in ("won", "lost") and world.games and world.games[-1].get("game") == world.game_no and not world.games[-1].get("claimed"):
        row = terr.row("potential_game_won")
        pid = f"{world.last_push[0]}_push:{world.last_push[1]}_{world.last_push[2]}" if world.last_push else "game"
        c = row["claims"].setdefault(pid, [0, 0])
        c[0] += 1
        if st_g == "won":
            c[1] += 1
        world.games[-1]["claimed"] = True
    st = world.shown.get(PLAN)
    if st is not None:   # the opponent's plan: held at none, contested at stoppable, lost at unstoppable
        agent.track_region(PLAN, st != "unstoppable", contested=(st == "stoppable"))
    for r, who in (world.pos.settled_by.items() if world.settled_gains else ()):   # the first mapping's arm: a region the mind's own move
        name = region(r)                                                              # settled, the mind's for good
        if who == world.me and world.shown.get(name) == "settled" and not terr.rows.get(name, {}).get("for_good"):
            agent.track_region(name, True)
            terr.rows[name]["for_good"] = True


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--games", type=int, default=40)
    ap.add_argument("--n", type=int, default=3)
    ap.add_argument("--arm", choices=("mind", "random", "noterritory", "nodream", "dream", "settled", "notool", "askpush", "noneeds", "affords", "standlines", "toolstood"), default="mind",
                    help="settled: the first mapping (settled regions the mind's to gain and hold) as an arm")
    ap.add_argument("--max-slices", type=int, default=100000)
    ap.add_argument("--idle-cap", type=int, default=60, help="slices on offer with no push before the run is ended and reported")
    ap.add_argument("--cm", type=float, default=None, help="conflict_mitigation, the ask lane's temperament (the user's value 10 is the default; arms across its range)")
    ap.add_argument("--out", default=None, help="a fresh folder for the record")
    args = ap.parse_args()
    if args.out:
        os.makedirs(args.out, exist_ok=False)
    solver = Solver() if args.n <= 4 else None
    if args.arm == "random":
        w = Seat(n=args.n, seed=args.seed, me=0, opponent=RandomPlayer(args.seed))
        me_rng = RandomPlayer(1000 + args.seed)
        a = None
    else:
        a, w = build(args.seed, args.n, dream=(args.arm == "dream"), settled_gains=(args.arm == "settled"), use_tool=(args.arm != "notool"))
        # (the dream off by default, by measurement 2026-12-05: with its edges answered by position, runs/e16 against e14/e15, it cost play at
        # both sizes, below in 3-4 of 5 seeds; a lived "this structure causes the win" generalizes to positions where the structure loses, and
        # the register's splits have not sorted that out in 40-60 games. The arm --arm dream keeps it)
        if args.arm == "noterritory":
            a.mind.p.territory = False
        if args.arm == "askpush":   # (E2's form: the ask as a push)
            a.mind.p.ask_experiments, a.mind.p.conflict_mitigation = False, None
        if args.arm == "noneeds":   # (the needs guard off, the ask lane on: the two changes apart)
            a.mind.p.needs_claimable = False
        if args.cm is not None:
            a.mind.p.conflict_mitigation = args.cm
        if args.arm == "standlines":
            a.mind.p.tool_lines_stand = True
        if args.arm == "toolstood":   # (the arm with the tool's items stood as predictions, e8's form)
            a.mind.p.tool_leads_only = False
        if args.arm == "affords":   # (the arm with the affordance fix on)
            a.mind.p.affords_evidence = True
    print(f"hash seed {hashseed.SEED}; arm {args.arm}; mind: {source() if a else 'none'}", flush=True)
    print(f"sprouts n={args.n} seed {args.seed}: {len(w.pos.moves())} moves at the start, {len(w.shown)} objects perceived", flush=True)
    decisions, shown_games, t0, stalled = [], 0, time.time(), False
    dec_out = open(os.path.join(args.out, "decisions.jsonl"), "w", encoding="utf-8") if args.out else None
    for t in range(args.max_slices):
        if len(w.games) >= args.games:
            break
        offered = w.offered()
        truth = None
        if offered and solver is not None:
            pos_before = dict(regions={str(r): [list(b) for b in bs] for r, bs in w.pos.regions.items()}, degree=dict(w.pos.degree),
                              player=w.pos.player, spot0=w.spot0, region0=w.region0, line0=w.line0, lines=[list(x) for x in w.pos.lines],
                              next_spot=w.pos.next_spot, next_region=w.pos.next_region, moves_made=w.pos.moves_made)   # (trace_conditions.py
            win_moves = solver.winning(w.pos)                                                                           #  rebuilds the position)
            wins = {w.inv_of(m) for m in win_moves}   # offers with a winning move behind them
            alike = w.alike()
            offered_winning = [i for i, m in offered.items() if m in win_moves]   # offers whose move made is winning
            ambiguous = [i for i in offered if any(m in win_moves for m in alike[i]) and not all(m in win_moves for m in alike[i])]
            truth = dict(available=len(offered), winning=len(offered_winning), legal=len(w.pos.moves()), legal_winning=len(win_moves),
                         ambiguous=len(ambiguous), nimber=solver.nimber(w.pos))
        before_log = len(w.log)
        if a is not None:
            give(a, w)
            a.mind.potentials = w.potentials()
            a.tick()
        else:
            w.renew()
            mv = me_rng.choose(w.pos) if offered else None
            w.act(w.inv_of(mv) if mv else None)
        pushed = w.log[-1] if len(w.log) > before_log and w.log[-1][2] else None
        if pushed is not None and truth is not None:
            inv = w.last_push
            rec = dict(game=w.game_no, slice=w.t - 1, push=inv[0], object=inv[1], chosen_winning=(w.last_made["move"] in win_moves),
                       chosen_alike_winning=(inv in wins), **truth, goal=a.goal if a else None, position=pos_before,
                       winning_pushes=sorted(set(i[0] for i in wins)))
            decisions.append(rec)
            if dec_out:
                dec_out.write(json.dumps(rec, default=str) + "\n")
        while shown_games < len(w.games):
            g = w.games[shown_games]
            shown_games += 1
            d = [x for x in decisions if x["game"] == g["game"]]
            print(f"game {shown_games} (starter {g['starter']}, {g['moves']} moves): {'WON' if g['mine'] else ('FORFEIT' if g.get('forfeit') else 'lost')}; the mind's decisions: "
                  f"{sum(1 for x in d if x['chosen_winning'])} winning of {sum(1 for x in d if x['winning'])} with a winning move, "
                  f"{len(d)} in all; slice {g['slice']} ({time.time() - t0:.0f} s)", flush=True)
        if w.idle >= args.idle_cap:
            print(f"STALLED: {w.idle} slices on offer with no push at slice {w.t}; ending the run", flush=True)
            stalled = True
            break
    won = sum(1 for g in w.games if g["mine"])
    forfeits = sum(1 for g in w.games if g.get("forfeit"))
    by_start = {s: (sum(1 for g in w.games if g["starter"] == s and g["mine"]), sum(1 for g in w.games if g["starter"] == s)) for s in (0, 1)}
    with_win = [d for d in decisions if d["winning"]]
    summary = dict(seed=args.seed, arm=args.arm, n=args.n, games=len(w.games), won=won, by_starter=by_start, slices=w.t,
                   seconds=round(time.time() - t0), decisions=len(decisions), with_winning_move=len(with_win),
                   winning_taken=sum(1 for d in with_win if d["chosen_winning"]), stalled=stalled, forfeits=forfeits,
                   idle_now=w.idle)
    if a is not None:
        terr = a.mind.territory
        summary.update(wants_set=collections.Counter(g for _, g, k in a.sub_log if k == "set").most_common(10),
                       wants_met=collections.Counter(g for _, g, k in a.sub_log if k == "met").most_common(6),
                       held=sum(1 for row in terr.rows.values() if row.get("holder") == "mine"),
                       rows=len(terr.rows),
                       predictions=collections.Counter(o for _, _, o, _ in a.__dict__.get("prediction_answers", [])),
                       commits=collections.Counter(k for _, _, k, *_ in a.__dict__.get("commit_log", [])),
                       pushes=len(a.pushed), pool=len(a.mind.pool), relations=sum(len(v) for v in a.mind.understanding.rel.values()),
                       dreams=len(a.__dict__.get("dream_log", [])), dreamed_pushes=sum(n for _, _, n in a.__dict__.get("dream_log", [])),
                       dream_cashed=len(a.__dict__.get("dream_cashed", [])), dream_refused=len(a.__dict__.get("dream_refused", [])),
                       splits=len(a.mind.meta.splits) if a.mind.meta else None,
                       dream_lines=sum(len(v) for v in a.__dict__.get("dream_lines", {}).values()),
                       asks=len(a.__dict__.get("tool_log", [])), asks_told=sum(1 for _, _, ans, _ in a.__dict__.get("tool_log", []) if ans),
                       ask_slices=sum(sl for _, _, _, sl in a.__dict__.get("tool_log", [])))
    print("summary:", json.dumps(summary, default=str), flush=True)
    if args.out:
        json.dump(dict(summary, games=w.games), open(os.path.join(args.out, "summary.json"), "w"), default=str, indent=1)
        if a is not None:
            rows = {r: {k: (sorted(v) if isinstance(v, set) else v) for k, v in row.items() if k in ("holder", "gone", "threatened", "for_good", "prediction", "tracked", "cleared")}
                    for r, row in a.mind.territory.rows.items()}
            json.dump(rows, open(os.path.join(args.out, "register_end.json"), "w"), default=str, indent=0)


if __name__ == "__main__":
    main()
