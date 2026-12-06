"""Thought molecules POC. Design: ../THOUGHT_MOLECULES.md.

Molecules are thought clauses. Each holds all its candidate bindings at once and resolves to the
argmax under the current state at each level. Observation is winning a limited working-memory
slot; each level's winners compete for the next level, under that level's own experience record.
Action is MCTS with rules, guided by the top-level winners. No sampling anywhere.
"""
from functools import lru_cache
import heapq
import re as _re_counted
import weakref
from dataclasses import dataclass, replace
import math
import random

_COUNTED = _re_counted.compile(r"^causes:.*_(closing|widening)_(\d+)$")   # a counted change's tag (Params.counted_pull)

try:   # settled kernels in Rust (gerundelle_fast/): the same results, faster; GERUNDELLE_PURE=1 runs the Python
    import os as _os
    _FAST = None if _os.environ.get("GERUNDELLE_PURE") == "1" else __import__("gerundelle_fast")
except ImportError:
    _FAST = None


def digamma(x):
    r = 0.0
    while x < 6:
        r -= 1 / x
        x += 1
    f = 1 / (x * x)
    return r + math.log(x) - 0.5 / x - f * (1 / 12 - f * (1 / 120 - f / 252))


PRIOR = (1.0, 1.0, 1.0)   # Dirichlet prior over outcomes (good, neutral, bad)


_IG = {}


def info_gain(a):
    """Expected information gain about a Dirichlet's parameters from one more observation.

    Memoized on the counts: most pairs share a handful of count vectors (never-formed pairs all
    sit at the prior), so this is nearly free after the first few calls."""
    key = tuple(a)
    r = _IG.get(key)
    if r is None:
        r = _IG[key] = _info_gain(a)
    return r


def _info_gain(a):
    a0 = sum(a)
    p = [x / a0 for x in a]
    h_pred = -sum(q * math.log(q) for q in p)
    h_exp = sum(q * (digamma(a0 + 1) - digamma(x + 1)) for q, x in zip(p, a))
    return h_pred - h_exp


IG0 = info_gain(PRIOR)


SPEECH_PREFIXES = ("tell_push:", "query_push:", "reply_push:", "mark_push:")   # (Params.speech: the mind's speech pushes)


@dataclass
class Params:
    slots: tuple = (7, 5, 4)   # working-memory slots per level; the last level is conscious (7/4/2 until 2026-10-22: room for the goals and one experience)
    T: float = 1.0             # open-site tension, and the pull between an open site and a filler
    n: float = 0.3             # novelty (expected surprise) at a never-formed pair
    w_edge: float = 0.5        # pull a bond acting as an edge puts between its two ends
    h0: float = 3.0            # base half-life in ticks
    floor: float = 0.05        # activation below which a molecule is gone
    kappa: float = 2.0         # shrinkage of a molecule's percept prediction toward the base rate
    w_pred: float = 0.5        # weight of expected surprise reduction going forward in the bid
    ema: float = 0.3           # running-average rate for precision
    # the five modulators of half-life: four extend it, closure lets a thought finish
    a_success: float = 0.5     # prior top-level wins
    a_surprise: float = 1.0    # surprise of its arrival or of what it generated
    a_novelty: float = 1.0     # structural uniqueness
    a_blocked: float = 1.0     # blocked momentum
    closure: bool = True       # resolved openings crystallize into boxes
    resonance: float = 0.5     # share of a box's keys among the winners that re-opens it
    s_keep: float = 0.7        # surprise remembered per tick
    reentry: float = 0.2       # success: shorter path back (activation on re-entry)
    # storage (the two-phase thread)
    h_site: float = 20.0       # half-life of a parked site: ticks without being filled
    cold: float = 0.1          # warmth below which a site is no longer checked
    rationalize: float = 0.6   # binding score at which an open thought closes on a non-fitting partner (None: off)
    park_after: int = None     # ticks blocked with >= park_holes open sites before parking (None: off)
    park_holes: int = 2
    self_feed: bool = True     # top-winning composites and re-opened parked boxes come back as percepts
    A: int = 8                 # partner search: history, site fit, bond, plus the A most active (None: everyone)
    dwell: int = 3             # a holeless thought that has won this many ticks running with flat surprise closes (None: off)
    flat: float = 0.05         # flat surprise: its precision moved less than this at its last update
    # the meta layer (Meta): processing states as molecules that compete, earn, and gate operations
    meta: bool = True          # on by default (the user, 2026-10-22)
    meta_slots: tuple = (3, 2, 2)  # meta molecules compete only with each other for their own slots per level (the user, 2026-10-22); None: shared
    mute_meta: bool = False    # ablation: meta molecules enter the pool but never bid (silent absence)
    meta_horizon: int = 5      # ticks a meta molecule's prediction has to come true
    meta_depth: int = 2        # deepest meta-about-meta (a safety bound; funding is the real one)
    meta_funding: bool = True  # ablation: predictions are scored but neither refresh nor drop anything
    meta_off: tuple = ()       # knockout: kinds of meta molecule that never form (ABI's knockout design)
    # operator ablations (the user, 2026-11-19: "I need proof or evidence that the operators that 'are' in use are making a difference";
    # "New Params switches"): on by default, so every domain and run is unchanged; an ablation arm sets one off
    differentiate: bool = True   # SOV's Differentiate: Meta.differentiate splits a molecule on a boundary (lived contrast and the meta op)
    retract: bool = True         # SOV's Retract: Understanding.upkeep withdraws a worked relation its evidence no longer supports
    slot_bound_wants: bool = False   # a candidate want leaves the pool when the ownership slot that offered it closes (the user, 2026-11-19,
    #                              "Fix: candidates leave with their slot"; the conflation room: the cable's unclaimed slot closed when the mind
    #                              claimed the cable, its candidate subwant:cable_parting went on bidding, won, and the mind unseated its own
    #                              working cable). Off by default; turned on per run until checked across domains
    control_spares_want: bool = False   # a control slot's probe never works against the want in hand (the user, 2026-11-19: "Never against
    #                              the want in hand"): while a want is held, a control slot doesn't offer a state that would undo a condition the
    #                              mind has learned for a push it knows causes that want (a split's tag, a conditioned_by); the probe is offered
    #                              again once the want is met. (The conflation room: a control slot on the cable offered cable_parting, and the
    #                              mind unseated the cable its lamp needed.) Off by default
    experiment_spares_want: bool = False   # an experiment's step yields when it would push an object whose state is a condition, learned and
    #                              holding now, of the want in hand (the user, 2026-11-19, "do a and b": the force-world counterpart of chess's
    #                              Params.experimentation, which reads stakes from world.effects_after, a reading force worlds don't have).
    #                              The conflation room: 37 of 86 undoes were experiment steps on the connected cable. Off by default
    starved_experiments_go: bool = False   # an experiment whose next step has waited longer than the mind's patience (sub_budget if it has
    #                              none) is let go, as a sub-want not met in time is dropped (the user, 2026-11-19, "Fix in the mind, rerun"):
    #                              in the conflation room a queued step was starved by the planner's steps for another held want, the
    #                              experiment never ended, and the mind was never idle, so the scene was never set back. Off by default
    held_losses_by_state: bool = False   # a predicted effect on a held region is a loss only if it takes the region out of the states it is
    #                              held in, as on a contested region already (the user, 2026-11-19, "Yes, plus forced mates as gains"): no
    #                              effect that leaves the region as it is, or in a state it is held in, is a loss; and an effect the world
    #                              names a gain (world.gain_prefixes: in chess, a forced mate reached) never is. Traced on the chess trace:
    #                              commitments to keep a square free of Black's plan, and to reach a new forced mate, were filed as lived
    #                              losses (loss_rels), and the moves the mind chose carried 'feared' effects five times as often as their
    #                              rivals. Off by default
    improvement_territory: bool = False   # improvement is territory (the user, 2026-11-20: "point territory at the problem"; "gain
    #                              territory more and more, better, faster, and cheaper"): per kind of way (a want set -> met, a threat
    #                              contested -> held again), the best so far on better / faster / cheaper is held as regions; beating it is a
    #                              gain, worse contests, ending badly is a loss; one level up, `pace_improving`. SovAgent.improvement_update.
    #                              Off by default
    open_mindedness: float = None   # temperament (the user, 2026-11-20: "assumed" as a provenance, its weight "dynamic based on
    #                              temperament"): how readily the mind challenges what it assumed. A kind of assumption is challenged while
    #                              its record's trust ((held + 1) / (held + broken + 2)) is at most om / (1 + om): 0 never, 1 at a half, more
    #                              sooner. The world tests it where it can (chess: assume.challenge_safety, a move's safety). None: off
    thoroughness: int = None   # temperament (the user, 2026-11-20, "do both": the search a budget, the budget a temperament): how many
    #                              tool tries a mind spends challenging an assumption before it accepts it. Read by a domain's challenge
    #                              (codecraft/assume_code.py: tries of an edit against the compiler, outward through the tree, nearest
    #                              first). A thorough mind looks far, an impatient one stays near. None: the domain's own default
    challenge_assumptions: bool = False   # a loss the mind's own reading takes as forced is challenged with a tool (the user, 2026-11-20:
    #                              "Do I really 'have' to lose this knight"; POC): where the world can test it (world.challenge_assumption),
    #                              a move that breaks the assumption is a told gain of what would have been lost (discounted by credulity), and
    #                              the mind writes why its reading was wrong (the move prevents that loss; the kind of assumption conditioned by
    #                              the kind of resource it missed). Off by default
    anneal_rate: float = None   # SOV's Anneal (the user, 2026-11-20, on imagined better ways that changed no move: "the solution is to
    #                              discount the funding" of the old best way): when an option on offer would end an open way better than the
    #                              best known for its kind, the lived funding (seen receipts) of that best way's moves' "causes" relations is
    #                              multiplied by 1 - anneal_rate, once a slice a kind, so the established habit fades as better is imagined.
    #                              A temperament (how readily old ways give place). None: off. SovAgent.improvement_gains
    improvement_options: bool = False   # the mind creates options that would improve the meta-territory (the user, 2026-11-20: "the mind
    #                              creates various 'options' that would improve the meta-territory"; "do the real build"): for its open ways
    #                              it recalls the best way's moves for the kind and imagines short lines (the world's imagine_options, where it
    #                              has one), and a line that would end a way better than the best known is a predicted gain on its first move
    #                              (SovAgent.improvement_gains). With improvement_territory. Off by default
    improvement_retested: bool = False   # with improvement_territory: the bug fix alone, without improvement_contests' slower-contests
    #                              reading (the user, 2026-11-21, "sure, do it"): a lost region threatened again (the register's event
    #                              "re-tested", its name for lost -> contested as for lost -> held, the holder now contested) opens a way, as
    #                              "contested" does; first a region once lost never opened one again (zodiac's roads; chess's lost-then-
    #                              contested pieces and king). improvement_contests includes it. Off by default
    imagined_regions: bool = False   # SovAgent.defense_now (with improvement_contests and improvement_options): a region the world's
    #                              producer says an option would keep held or lose, read from the mind's own imagined lines
    #                              (agent.imagined_regions: {option: [(region, held after)]}), felt as any predicted loss or regain of a
    #                              region (the user, 2026-11-21, zodiac's wild's plan: "Chess's three levels": stoppable contested,
    #                              unstoppable lost). Off by default
    watchfulness: int = None   # temperament (the user, 2026-11-21, zodiac battles: "Patience without the watch"): how many quiet ticks a
    #                              mind watches before acting on what won attention (SovAgent.winner), split from patience, which goes on
    #                              deciding when a want out of reach is let go (patience_reach) and a failing claim given up. None: the watch
    #                              reads patience, as before. A patient mind (patience 6) watched 2 slices before each push, and in a battle
    #                              every quiet slice was a free hit for the wild (hits in 48% of rounds)
    improvement_contests: bool = False   # with improvement_territory (the user, 2026-11-21, zodiac battles: "Slower contests"): an option
    #                              whose imagined line would end an open way slower or dearer than the best known for its kind contests
    #                              that pace region, a predicted loss of 1 (SovAgent.improvement_gains), the counterpart of beating it; for
    #                              a kind with no best yet, the fastest line imagined that slice is the bar. Off by default
    no_loss_wants: bool = False   # SovAgent.own_subwant: a winning sub-want that is a state its region was never held in is not set
    #                              (the user's rule, "never want your own loss"; 2026-11-21: the mind as Black wanted their plan
    #                              unstoppable; the condition path had the guard, this gate didn't). Off by default
    new_region_gains: bool = False   # SovAgent.defense_now: a predicted state the world names a gain (world.is_gain) in a region not held
    #                              now is a felt gain of its weight (2026-11-21, the mind's own plans in chess: first only a region held
    #                              before could be regained, so a new plan the opponent can't stop counted for nothing). Off by default
    contested_losses: bool = False   # SovAgent.defense_now: a contested region a push would take to a state it was never held in is a
    #                              felt loss, as a held one's is (2026-11-21: first only held regions counted, so a threat the mind could
    #                              still answer, made unanswerable or made — Black's stalemate plan, stoppable, then made by 61. Nxc7 at
    #                              +17 against Leela — cost nothing). Off by default
    held_contested_no_loss: bool = False   # felt territory (SovAgent.defense_now): a held region a push is predicted to leave only
    #                              contested (world.is_contested_state: a threat it can still answer) loses nothing; only a predicted loss
    #                              counts in full (the user, 2026-11-22, "yes" — chess v2: 4. Qxe4 charged 7 for squares the queen stopped
    #                              covering, each "a plan of theirs it can stop", more than the free pawn). Off by default
    felt_capture_gains: bool = False   # felt territory (SovAgent.defense_now): what a push takes that the other side can't take back is
    #                              territory gained, at what the world says it weighs (world.felt_gains; the user, 2026-11-22, "yes, make it
    #                              a felt gain" — chess v2: a free capture had only a told pull, and 4. Qxe4, a free pawn, lost to a
    #                              commitment every seed-1 game). Off by default
    held_state_no_loss: bool = False   # felt territory (SovAgent.defense_now): a held region a push is predicted to take to a state it
    #                              is held in loses nothing; first any predicted effect on a held region counted as its loss, and where
    #                              the register lagged the world a reading (a plan of theirs held while read stoppable), the push that
    #                              ended it felt as losing it (2026-11-22, chess v2: every queen move -24 for "their plan via g2" ended). Off
    #                              by default
    open_loss_blame: bool = False   # a lived loss its last move made no difference to stays open (the user, 2026-11-21: "when can you
    #                              fix the traceback?"): at each later move of the mind's while the region is still lost, the move made is
    #                              blamed (told) where another move on offer was predicted to bring the region back and it wasn't — the
    #                              same difference rule, one move later. First a piece forked by the opponent's move (9...d3) was a lesson
    #                              blamed on nothing, and 10. c4, which left the bishop to be taken while 10. Bh5+ saved it, was never
    #                              blamed: the region was lost already, and its capture wrote nothing. SovAgent.watch. Off by default
    commit_by_territory: bool = False   # a commitment whose effect came at a net loss of territory took nothing, and what was lost is
    #                              written as what it caused, seen (SovAgent.commit_answered; the user: "but the commitment didn't work")
    threat_funding: bool = False   # an anti-want's push on a move weighed by the threatening relation's funding (seen + worked +
    #                              credulity x told), as provenance grades every relation (Mind.support)
    felt_robust: bool = False   # felt_znorm by the median and the median absolute deviation (Mind.support)
    felt_stake_raw: bool = False   # felt_znorm on the rest only: a push's own pieces' bearings lost or regained, weighed by what rests on
    #                                them (stake, read off the board), enter at their size (Mind.support; SovAgent.defense_now: felt_stake)
    anti_own_targets: bool = False   # only the held anti-want presses on the held anti-want's targets (Mind.support)
    anti_held_levels: bool = False   # an anti-want held stays among the competitors at every level, taking no slot (Mind.levels_of)
    anti_reads_half: bool = False   # an anti-want reads a split push's half (the move read in its situation) beside its concept (Mind.support)
    felt_znorm: bool = False   # the felt territory in support as each option's z-score among the options on offer (Mind.support)
    territory_outcome: bool = False   # its moves' outcomes, read off the territory register, learned by the bindings that chose them
    #                              (SovAgent.territory_outcomes; Mind.learn): first the agent passed no outcome, every record neutral
    lived_loss_lessons: bool = False   # nothing lived is thrown away (the user, 2026-11-21: "that's a bug: the only way a loss becomes a
    #                              lesson is through a prediction"; "that's a bug: they do reach the mind, but they're thrown away before
    #                              they can become lessons"). Each held region going lost in a slice, every one, is a lesson: its kind,
    #                              relative to the mind's last move as the world names a prediction (world.lived_rel), joins the feared
    #                              kinds (loss_rels), and that move has a lived (seen) causes link to it; and an anti-want replaced by a
    #                              newer one is set aside (anti_stored), to come back when threatened, not dropped. SovAgent.anti_update
    territory: bool = True      # ownership (the user, 2026-11-19, leg 3: "No territory at all"): off, the register perceives every region
    #                              but holds none (never mine, contested or lost) and opens no ownership slot, so nothing is wanted for
    #                              being its own, no loss is felt, no owned prediction is offered as a want (SovAgent.own_candidates)
    # SOV molecules and the understanding register (THOUGHT_MOLECULES.md sec. 5g)
    sov: bool = True           # on by default (the user, 2026-10-22, after the three decisions)
    sov_m0: float = 2.0        # funding at which one relation type of a concept counts as understood
    sov_cues: int = 2          # SOV molecules cued per tick at most
    sov_slots: tuple = (3, 2, 2)   # SOV molecules and questions compete only with each other (the user, 2026-10-22)
    # emotional phases (THOUGHT_MOLECULES.md sec. 5h)
    phases: bool = False       # off by default until the user decides
    phase_slots: tuple = (2, 1, 1)   # a phase's first molecule competes here; its copies flood the thoughts' slots
    setting_slots: tuple = None   # (cognitivechess_v4 POC) the setting SOV molecules ("sov:setting:<name>", a knob setting each) compete
    #   only with each other, in a lane of their own; the lane's winner is the setting the mind uses. None: off (no such lane)
    phase_h: float = 4.0       # half-life of a phase molecule not refreshed by what produced it
    # inquiry (DRIFT.md, the user 2026-10-23): an SOV's open slots suggest experiments, molecules of
    # their own that fight for attention; what wins the top is what the agent does
    inquiry: bool = False      # off by default: the thought worlds have their own actions (Agent)
    exp_slots: tuple = (2, 1, 1)   # experiment molecules compete only with each other
    region_weights: bool = False   # what a push loses or brings back is summed by what each region weighs, as the world says
                                   # (world.region_weight), not counted one each (the user, 2026-11-17, "include what it can reach": a
                                   # boxed rook's rescue, one region, lost to a move ending three square plans). Read by defense_now and
                                   # stakes. Off: one each, as before
    defense_gains: bool = False   # defense_still counts both sides (the user's 2026-11-15 balance ruling, "on BOTH sides"; 2026-11-17,
                                  # the play app: 2... Bb7 attacked the rook on h1, already hanging, nothing resting on it; its bearing
                                  # region already lost, nothing more to lose, and its rescue, the region brought back, counted for
                                  # nothing, so 3. d4): a push bringing a lost or contested region back to a state it was held in is +1
                                  # per region against waiting, as a push losing one is -1. Off: losses only, as before
    ask_once_here: bool = False   # a question asked of the tool and answered is not offered again in the same situation (the facts as
                                  # they were): asking again there tells nothing new (the play app's stuck mind, 2026-11-17: the same
                                  # question about h7 asked again each time the mind was ready to act, a tool answer's slices waited out
                                  # between, no move in 400 slices, "meta:looping" on the ask at the top). Off: as before
    push_slots: tuple = None   # the pushes on offer compete only with each other, for these slots per level (the user, 2026-11-17, "do
                               # both"): first they competed with every thought for the shared slots, and in a mature chess mind (315
                               # bids at the first level, 17 slots) no move reached the top for 400 slices while questions, plan
                               # thoughts and "looping" held it; the planner's step and experiments had played moves through side doors,
                               # closed today (plan_as_pull, experimentation). None: as before
    own_slots: tuple = (2, 1, 1)   # the ownership SOV's slot instances and questions, their own track
    # temperament (the user, 2026-10-25: "a mind with a low parking threshold is impatient ... neither is
    # broken. They're different characters"): how many claims running on a wanted region may fail before the
    # want is parked, given up (None: never; a want is otherwise pursued through action, not set aside)
    patience: int = None
    plan_as_pull: bool = False   # a want's planned step is a pull in the tournament, not an override (the user, 2026-11-17, "do it"):
                                 # the planner's step toward the held want is found before the tournament and supported there at a
                                 # want's scale (w_support x T); the felt losses push it down where it costs held territory
                                 # (defense_still), and the tournament's winner is played. First the planned step was played outright,
                                 # the tournament unconsulted: cognitivechess_v2's play app, 4. g5 for an outpost want, the pawn left
                                 # hanging, predicted and unfelt. Off: as before
    conflict_mitigation: float = None   # temperament (the user, 2026-12-02, on the ask experiments yielding to the board every time at
                                        # experimentation 0: "it might need a new temperament; like 'conflict-mitigation'"): how much
                                        # territory at stake the mind will set aside to resolve a conflict in its own understanding — the
                                        # experiment "ask" (Params.ask_experiments) yields to the board's stakes by this margin instead of
                                        # experimentation, which stays the trait for experiments on the world. None: the asks yield by
                                        # experimentation, as before
    experimentation: float = None   # temperament (the user, 2026-11-17: "another temperament similar to experimentation or scientific
                                    # curiosity"; "do it"): how much territory at stake the mind will set aside to go on experimenting.
                                    # Before an experiment starts or takes its next step, what each push on offer would do to the
                                    # register is read (SovAgent.stakes: a held region taken out of its held state -1, a lost or
                                    # contested one brought back to a state it was held in +1, from the world's effects_after); if the
                                    # best push on offer is better than the experiment's step by more than this, the experiment yields
                                    # (not started, or abandoned) and the agent acts as it would with no experiment (the tournament's
                                    # winner). None: as before, an experiment that reaches the top always goes first (cognitivechess_v2:
                                    # a rook left hanging two moves while experiments played b4 and Ra2, the rescues at the top unplayed)
    co_root_wants: bool = False   # the wants the world says are always held beside the agent's own (world.co_root_wants), each a goal in
                                  # the pool with its open site causes:<want> (SovAgent.perceive), so the moves and commitments that cause
                                  # it bind to it as to any held want. Chess: the win, potential:mate+0 (the user, 2026-11-24: "a win
                                  # should always be a co-root want"); off: as before
    territory_acts_now: bool = False   # patience waits only where no territory is involved (SovAgent.winner): a winning push bound to an
                                       # ownership question (an ask for a region), or one whose felt value differs from waiting (it gains
                                       # or loses territory), is acted on at once. First a patient mind watched its quiet slices whatever
                                       # was at stake, and the win's question, bound to the ask that answers it, won the top and faded
                                       # inside the watch (the user, 2026-11-24: "but why should it be patient when territory is
                                       # involved?"); off: as before
    world_gain_regions: bool = False   # regions the world declares the mind's to gain (world.regions_to_gain) are held by nobody until had —
                                       # a control slot, how to make it mine (Territory.update): first the register knew only given
                                       # regions (held, contested, lost) and read-held ones, and a region to gain read "unknown", no slot.
                                       # Chess: the win, in the endgame (the user, 2026-11-24: "it's supposed to ask how it gains the
                                       # territory"); off: as before
    ask_own_questions: bool = False   # an ownership question (own:q:<kind>:<region>: how is it made mine?) can be put to the agent's tool
                                      # when the tool can answer about its region (SovAgent.perceive): first only the understanding's
                                      # questions could, and the win's control slot, asking how to gain it, had no way to the tool (the user,
                                      # 2026-11-24, "it's supposed to ask how it gains the territory"); off: as before
    ask_experiments: bool = False   # the ask of an understanding question is an experiment, not a push (the user, 2026-12-02: "should it
                                    # have its own lane, since all its doing is resolving SOV conflict, rather than directing action"; "yes,
                                    # I say so"): a standing question whose concept the tool can answer suggests the experiment "ask"
                                    # (Inquiry.suggest: exp:ask:<slot>:<concept>, its one step the ask push on offer), competing in the
                                    # experiments' lane as every experiment the SOV suggests does, yielding to the board's stakes by the
                                    # mind's experimentation; the ask push itself is not offered as a push molecule (SovAgent.perceive), so
                                    # it never competes with the moves. Ownership asks (own:q, ask_own_questions) stay pushes: they direct
                                    # action. Made, the experiment is done (Inquiry.result, same = the tool told nothing). Off: as before
    ask_binds_questions: bool = False   # the ask of an understanding question binds to that question as the ask of an ownership question
                                        # does (ask_own_questions, the user 2026-11-24, "yes, bind it": an answer binds to its question):
                                        # the ask push carries the site of each question standing in the pool about its concept
                                        # (q:<rel>:<concept>, site <rel>?<concept>). First only own:q asks bound, and an ask for a
                                        # question the register posed bid bare against the moves (cognitivechess_v4 territory
                                        # assumptions, 2026-12-02: offered 20 ticks, never made). Off: as before
    live_lost_slots: bool = False   # a lost slot on a region the world still shows, and names (world.live_lost_regions), stays live — not
                                    # parked as "its region is not here" (Territory.unfillable): lost there means not held, not gone. In
                                    # chess, in the endgame only (the user, 2026-11-24: "but territory DOES matter to it", "why not just
                                    # for the endgame?"): the mate's region lost never had a slot in the pool, so it never raised a
                                    # question and the tool was never asked; off: as before
    loop_site_not_blocked: bool = False   # an open loop:<want> site (SovAgent.loop_sites, Params.meta_binds: the held want looping, every
                                          # push that changes something offered to the loop's meta molecule) doesn't make the push blocked:
                                          # the loop reaches for the push, the push reaches for nothing. First every push left holding the
                                          # site at the top read blocked, then looping, and was unbound (loop_unbinds): a3 and b4 against a
                                          # lone king, felt +4, while "a new forced mate" looped (the user, 2026-11-24); off: as before
    loops_when_free: bool = False   # a push is read as stuck or looping only over the slices the mind was free to act in (SovAgent sets
                                    # Mind.free_to_act: not watching its last move, pushes on offer): a push can't be frustrated by a turn
                                    # it doesn't have. First the best move on offer, topping the tournament through the slices the mind
                                    # waited (watching its move, the opponent's turn), was read as looping and unbound (loop_unbinds):
                                    # a3 and b4 against a lone king, felt +4, looping from the slices after 77...a4 (the user, 2026-11-24,
                                    # "exactly"); off: as before
    commit_felt: bool = False   # a commitment feels what its first step would (Mind.support). Has no effect: measured 2026-11-24, every
                                # commitment's felt value already equals its first move's (125 of 125 at 80... against a lone king) —
                                # the "support 0.00" that prompted it were SOV questions about commitments, not commitments. Kept off
    plan_step_outcomes: bool = False   # a held want's planned step is judged as a commitment is (Params.commit_by_territory): once the
                                       # world has answered (its prediction timing, two slices), came, came at a loss of territory, or did
                                       # not come — recorded against the want, in the situation the step was made in (Meta.observe_mode),
                                       # so a want whose steps go both ways is read as conflated and split (the user, 2026-11-24, "is it
                                       # conflated somehow?", "yes": "a piece's way blocked by another of its own" lumped a pawn's step
                                       # that gained and a rook's that came at a loss, and its ~35 planned steps left no outcomes); off: as before
    kind_counts: bool = False   # the raw co-occurrence records (follows, together, late, arrivals, the touched pairs) count the mind's
                                # options by kind: a commitment by the effect it commits to ("kind:commit:plan_square[none]_stoppable"),
                                # a move as "kind:move"; everything else as it is (the user, 2026-11-25, "yes, build it": ~150
                                # commitments a slice were 40 effects, 30x fewer pairs; "metaphorically 'quantize' it"). Evidence between
                                # two options reads their kinds' records; two options of one kind have none between them. The relations
                                # themselves, outcomes and lessons stay specific. Old specific records of options are dropped once; off: as before
    shared_situations: bool = False   # an outcome's situation is stored once per slice and shared by the concepts credited in it (Situation),
                                      # not copied for each: the same facts read the same way (Meta.context); off: as before
    yield_by_felt: bool = False   # an experiment's step yields by the felt values the bids read this slice (Mind.anti_defense, from
                                  # SovAgent.defense_now: contested regions lost too, captures, the tool), not by stakes' narrower count
                                  # (held regions only): 2026-11-24, an experiment played 79...Be4, stalemating a lone king — felt -54,
                                  # stakes 0, the stalemate plan being contested (the user, "did you trace it?"); off: as before
    relative_wants_met: bool = False   # a want named by a relative prediction (potential:<rel>) is met when the world shows an effect its
                                       # relation names, relative to the move made (world.lived_rel, as a lived lesson is named): first only
                                       # a want named among the world's facts was met, and "potential:way[mine+p0]_blocked" — never a fact
                                       # name — was held from 35...Bb6 to the end of the play app's game (the user, 2026-11-24, "yes")
    plan_step_tries: bool = False   # a move made as the held want's planned step (Params.plan_as_pull) is a try on the want's region: one
                                    # that doesn't bring the want counts as a failed try, so patience can give it up (the user, 2026-11-24,
                                    # "why doesn't patience drop it?": the play app's mind served "potential:way[mine+p0]_blocked" for 35
                                    # moves, 35...Bb6 to the end; only moves listed as claims on a region counted, and its planned steps
                                    # never were — 1 fail in 35 moves); off: as before
    patience_reach: bool = False   # patience also counts slices a held want is out of reach (the user, 2026-11-17: "let patience also
                                   # count slices where no move on offer leads to the want"): no push on offer leads to it (the forces'
                                   # push_leads for a potential want, as own_candidates reads reach; a known maker on offer, or a push
                                   # predicted to bring it, for the rest); after as many such slices in a row as the mind's patience,
                                   # the want steps aside, a sub-want dropped and its parent taken up, a root want let go; not given up,
                                   # so it is offered again once a push leads to it (cognitivechess_v2's league: a want held from move
                                   # 1 to 20 and into the next game, out of reach; tetris clean5's run+2). Off: as before
    acceptance: int = None   # temperament: how many experiments on a question may bring nothing new before the mind lets it go, released
                             # from attention, not forgotten: it stays open in the SOV, unasked, its experiments not offered, until
                             # something new about it arrives (the user, 2026-11-09: "purposefully mark it as released from attention",
                             # "modulated by temperament"). None: never released, as before
    # want_split (2026-11-06, the warp chess ladder rung 2; off by default): the mind's want judged as a conflation on its own.
    # A push that brought the want in some tries and not in others, twice or more each way, is conflated, however rare
    # the want (Meta.opposed asks the rarer side to be a quarter); and its split separates the want's tries from the
    # rest, not whichever change a tag separates best. Off, a capture that worked 2 times in 16 was never conflated,
    # and one that was split was split on the files, which changed more often (warpchess/LADDER.md, rung 2)
    want_split: bool = False
    # imagined_tournament (2026-11-06, the warp chess ladder rung 4, the user: "it's supposed to be using the thought
    # molecule tournament at each imagined level"; off by default): at each imagined step of a plan, the moves that fit
    # the imagined position enter the mind's pool as it stands (its want, its open questions, what it attends to), in
    # place of the moves on offer now, and only those that win the top level are considered there (Model.actions).
    # The tournament runs on a throwaway pool: nothing formed, learned or funded (the firewall). Off, every move the
    # model allows was searched, each once before any was favoured: up to 2,500 at a step in a full Warp game
    imagined_tournament: bool = False
    # want_site (2026-11-06, the warp chess ladder rung 1g, the user; off by default): a want is an open question, what brings it
    # about, so it is held with an open site (causes:<the want>); a move carries, as tags causes:<change>, the changes its funded
    # relations say it causes (provenance decides: lived and worked at full weight, told at credulity, imagined not at all, so an
    # imagined cause is never a tag); and a settled thought perceived again comes back when it fills an open site in the pool,
    # "until something needs it" (Mind.present). Off, the want had no site, and a move that had brought it, once settled, was
    # perceived and stayed in storage: it could never win the top level (rung 1g, seed 0)
    want_site: bool = False
    # setup_support (2026-11-06, the warp chess ladder rung 1g, the user: "if the capture is not on offer, the thought molecule
    # should 'support' the moves that set it up"; off by default, needs want_site): a move in the pool that isn't on offer now holds
    # an open site for each condition its funded relations say it holds under (conditioned_by: causes:<condition>), and supports
    # the moves that fill one, each by its activation, w_support x T apiece (Mind.support). The moves that fill them are those
    # tagged with what they cause (want_site). Off, a capture not on offer won the top level and was tried (rung 1g, seed 4: 104
    # of 122 first moves), and the moves that set it up never reached the top
    setup_support: bool = False
    # own_wants (2026-11-07, the warp chess ladder rung 4, the user: ownership drives sub-wants; REORG.md step 4, "goals arise
    # from open slot instances", built for the thought world's Agent in own_agent.py, carried to SovAgent here; off by default,
    # needs want_site): an open ownership slot (own:lost, own:control) holds its site (<kind>?<region>), and the states that
    # would close it are presented as candidate sub-wants filling it: a state the region had while it was the mind's (lost and
    # control alike). A candidate that wins the top level becomes a
    # sub-want on the stack (SovAgent.own_subwant). (The worth and prior arithmetic I first added here were rules of mine,
    # taken out: the user, "there are no 'rules'".)
    own_wants: bool = False
    # dreams (2026-11-07, the warp chess ladder rung 4, the user: the dream planner; off by default): the agent keeps an imagination
    # register (SovAgent.dreamed: what it tried in dreams, kept apart from what it lived, SovAgent.pushed). Where nothing was lived, the
    # prediction (SovAgent.predict), the planner's model (believed at credulity, as imagined outcomes are) and the ways known to
    # sub-wants (SovAgent.makers) read it: "before, we didn't have sub-wants because a certain move or position wasn't 'experienced'
    # yet. The dreaming would change that through the imagination." It funds nothing (the firewall); acted on, a way becomes lived
    dreams: bool = False
    # mental energy (the user, 2026-11-07): what one thought spends (an experiment begun, a question posed), None: off. Recovery by
    # time alone, half the deficit every `rest` ticks; physical pushes spend nothing. (The two numbers are mine: DRIFT.md)
    mental_energy: float | None = None
    dirichlet: tuple | None = None   # (eps, alpha): Dirichlet noise over the pushes on offer in the mind's own tournament, as
                                     # AlphaZero's root (the user, 2026-11-07); None: off
    want_holds_pushes: bool = False   # while a want is held and unmet, no push settles: which serve it isn't known yet, so none is a
                                      # finished thought (the user, 2026-11-07); off: as before
    meta_binds: bool = False   # pushes that would change something here have an open site a looping/stuck meta molecule on the
                               # held want fills (the user, 2026-11-07); off: as before
    lived_chain: bool = False   # a want had: the states its lived chain needed co-occur with the situations they were brought about
                                # in; a sub-want's support reads the perceived facts as the situation (the user, 2026-11-08); off: as before
    ways_whole: bool = False   # a way's needs, two or more not holding, are wanted together: one sub-want "all:<a>&<b>", met when every
                               # part holds; the planner finds the order (a line ending with all of them); with no line, a part is wanted,
                               # one no push on offer here makes first (the mystery maze, seed 4: "point east" was set and met 107 times in
                               # one trip, undone each time on the way to the position the walk also needed; the user, 2026-11-09)
    setup_for_wants: bool = False   # Params.setup_support: a move not on offer lends its support only if the register says it causes a want
                                    # held now (the goal or a want above it), as the capture it was made for served the want; one that serves
                                    # nothing waits without pulling (the mystery maze, seed 3: the column's own walks, waiting on "pointing
                                    # north/south", gave the presses 1.83 and kept the mind turning in the column; trace_open03.py); off: as before
    loop_spares_looping: bool = False   # Params.meta_binds: the loop:<want> site goes only to pushes that would change something and are not
                                        # themselves looping (no meta:looping on them): the loop doesn't include them (the user, 2026-11-08;
                                        # first every press in a loop of presses got it alike, and the one press outside the loop lost by 0.001)
    affords_chain: bool = False   # what a push rests on (the state each object it changed was in when it was made) enables it, written as
                                  # lived (form 14, enable/LET; RELATION_TYPES.md), and a push's enablers are among its needs, so sub-wants
                                  # step back along them (the user, 2026-11-08: standing on one position affords walking onto the next,
                                  # which affords the next, which affords snagging the cheese); off: as before
    tool_use: bool = False   # (the user, 2026-11-13: "use 'tool use'") a question standing in the pool about a concept the agent's tool
                             # (SovAgent.tool: can_answer(concept), ask(concept) -> (told relations, slices)) can answer puts an ask push
                             # on offer; made, the mind waits the slices the tool took ("it just costs time"), then the answer is written
                             # as told ("told of course"). The tool and its heuristics are outside the mind. SovAgent.answer_told
    affords_relation: bool = False   # what held every time a push was on offer (affords_chain) is written as "affords", its own
                                     # relation, not "enables" (the user, 2026-11-13, "yes, try it"): Abstract reads "enables" as structure
                                     # and takes conditions first into a structure's core, and in a late go mind 91,593 of the 96,044 links
                                     # it read were these, one connected structure; affords_chain reads its own record (offered_ways), not
                                     # the relation. "enables" stays for learned conditions (polar, Params.polarity). Off: as before
    affords_evidence: bool = False   # the affordance link (affords_chain) held to the register's own standards (sov_capacity/PLAN.md,
                                     # 2026-12-02): a way counts once offered twice or more (the floor every raw record has, evidence / touch);
                                     # a fact held at every offer counts only if it held at most half of all ticks (the base-rate test evidence()
                                     # applies to causes, "at least twice as often as ... at all", with reliability 1; held_evidence's
                                     # held_ticks, "chance alone": in a 12-game chess mind 83% of the 973,499 affordances were facts that
                                     # held more than half the game, a king on its start square affording every move); written as worked
                                     # (worked out from the offer record), not seen (a co-perception is not the mind's push and what
                                     # followed: the repair's rule, DRIFT.md "never written as seen"); retracted when it fails either test.
                                     # SovAgent keeps the holding counts (affords_held_ticks) and what is written per push. Off: as before
    affords_ways: bool = False   # one store (the user, 2026-12-02, "why not do this behind a switch?", on DRIFT rule 1: a private record on
                                 # the agent duplicating what the register should hold is drift): a way in (what the push's force reaches,
                                 # as it stands) is a concept the register holds, `way<k>:<push>`: the way affords the push (funded once per
                                 # offer, so its funding is the offers), and each fact held at every offer this way affords the way. The
                                 # planner's needs (SovAgent.needs) read the ways from the register (SovAgent.ways_from_sov), not from
                                 # offered_ways, which is not kept. The agent keeps two indexes, not knowledge: which way a situation is
                                 # (ways_of) and the raw intersection a way's relations are worked out from (way_held, a raw record as
                                 # follows is). With affords_evidence, its tests apply to the facts' links; the way's own link counts every
                                 # offer. The way is owned by the push's object (understanding.owners). Off: as before
    force_reach_claims: bool = False   # a push tries a region it once changed only where its force reaches that region now (the world says
                                       # what each push reaches: world.reaches); first every region a push was ever followed by a change in
                                       # was tried by every later push of it, and a word said at one wall was a failed claim on every wall
                                       # it had opened, which went contested, then lost (the mystery maze, seeds 2 and 4; the user,
                                       # 2026-11-08: "the potential force decides"); off: as before
    held_wants_only: bool = False   # a want this agent set (a goal or a sub-want) is in the pool only while it is held, the goal or a want
                                    # above it; one met, dropped or given up leaves (the mystery maze, seed 0: three dropped sub-wants
                                    # stayed as wants at activation 0.93-1.0 for 300 slices and held the top level, and no push won;
                                    # trace_stale.py); off: as before
    commit: bool = False   # committing to a sequence (the user, 2026-11-12: "there would be a new action called 'commit'"; then "it commits
                           # to the sequence, which gets saved in the prediction SOV"; needs force_predictions): a prediction comes with
                           # the sequence that leads to its potential effect (the pushes the world's forces were followed after, then
                           # nothing pushed until it is due). A commit push on it is on offer (SovAgent.commit_offers); made, the mind
                           # follows that sequence and nothing else until the world answers, and what it did at every tick is saved in
                           # the prediction SOV with the answer (SovAgent.commit_step, commit_answered). It watched the whole way, so "I
                           # committed and it came" is lived, at full weight: trust in its own prediction earned by seeing it through.
                           # At slice 13,000 of a tetris run with luck gone, the mind lined a piece up, owned the prediction, pushed the
                           # piece off it and lost it: 38 of 44 since tick 12,000 (tetris/spot_predictions.py); off: as before
    dormancy: bool = False   # cleanup by storage, not deletion (the user, 2026-11-11: "build a cleanup routine for it"): a region whose
                             # object isn't in the world now, held by nothing (given, an owned prediction, a want, the goal or its stack, the
                             # anti-want, the last 500 decision paths) and untouched for as long as a molecule takes to fade below the floor
                             # (h0 x log2(1/floor) ticks), is set aside: its territory row, its ownership slots and its concepts' molecules
                             # leave the pool, its concepts' relations leave the register's working set. Anything that touches it again
                             # (perceived, its row read or made, a relation written) wakes it as it was. At slice 9,000 of a tetris run 94% of
                             # the territory's regions were blocks long gone; off: as before
    meta_targets: bool = False   # meta-cognition targets unknowns (the user, 2026-11-11): reading the decision tree (Params.decision_paths),
                                 # the meta layer forms meta:relevant:<concept> for the concept with open slots that most of the mind's
                                 # decisions pass through, and for the one most of its failed decisions pass through (a prediction its own
                                 # push broke); winning, it targets the concept (its SOV cued, its question posed), predicting the concept
                                 # comes to be better understood; off: as before
    decision_paths: bool = False   # meta-cognition, observational (the user, 2026-11-11): each decision (a push, a wait with pushes on offer,
                                   # a want set) is traced back to the winning thought, its bonds at each level, and the SOV relations
                                   # between their concepts; each node and step is counted, a view of what the mind's decisions rest on
                                   # (SovAgent.decision_view). It takes no part in any decision; off: as before
    anti_wants: bool = False   # anti-wants (the user, 2026-11-11): what the mind doesn't want. They arise from loss (an owned region going
                               # lost: its loss, anti:<region>), are held as wants are (one at a time, in the pool, dropped once no push on
                               # offer threatens it), and act as negative support on the pushes the SOV says bring it (prevent or cause what
                               # the region owns). How much they weigh against wants is temperament (Params.aversion); off: as before
    force_predictions: bool = False   # prediction by force (the user, 2026-11-10): the world's forces are the ground truth; the force
                                      # structure that predicts a potential effect with certainty is a prediction SOV (its relations are the
                                      # forces, "has a force on", a relation of its own); the push before it, or none, is linked to the
                                      # potential effect, and the world confirms it or rejects it in the slices it predicted (provenance):
                                      # the potential effect and the push's link to it are told (self-talk); confirmed, they stand (nothing
                                      # lived: the time lapse); rejected, the push's told receipt is taken back (not closed for good), and the pushes in between are
                                      # told to prevent it.
                                      # So the mind knows whether to intervene. Needs world.potential_effects(); off: as before
    # Spatial relations as forces, and unknowns that pull (the user, 2026-11-19, zodiac/PLAN.md "Exploration from unknowns, as
    # forces"; off by default). side_forces: each side of a location in view is a force on the neighbouring location ("just like the
    # tetris blocks"), written seen as it is perceived (world.forces(), as reach_relations writes world.reaches). unknown_slots: a
    # location a seen side's force points at that has never been in view is an unknown, its own kind of ownership slot (Territory:
    # "unknown"), which pulls; having it in view is a gain of territory (it becomes held, tracked: SovAgent.unknowns)
    side_forces: bool = False
    unknown_slots: bool = False
    # (the user, 2026-11-19, "build both", after a trace where the mind wanted unknowns far out of view and shuttled for hundreds of
    # slices.) force_support: a candidate want on a location is supported by each side perceived now whose force is on that location
    # (Mind.support_subwants: attention by structural match, the present's forces reaching it; no nearness rule). force_walks: the
    # planner imagines walks along the side forces of ground seen (SovAgent's Model: a free side's force carries the body to the
    # location it is on), as far ahead as the world's view (world.view)
    force_support: bool = False
    force_walks: bool = False
    # plan_discovery (the user, 2026-11-19, the walking problem: "territory is gained on the better plan discovery", a plan with the
    # fewest gerund changes on the way to the destination; needs force_walks): the changes along an imagined walk are counted (the
    # body's travelling gerund), a plan's total is the changes lived this trip plus the imagined line's, and a plan with fewer than the
    # best known for its destination is a discovery, a gain of territory (each new best its own held region,
    # plan_<destination>_<n>turns); a line's worth at the goal is 1 plus the territory it would gain. SovAgent.trip_turns,
    # route_best, discoveries
    plan_discovery: bool = False
    # stack_pushes (the user, 2026-11-20, "yes, do it"; needs stack_supports): the wants held on the stack, under the want in hand,
    # support a push on offer the mind's relations say brings them, as they support a candidate sub-want that does (lived and worked at
    # full weight, told at credulity). Found by trace (zodiac/trace_commit_offer.py): the commit to the Leo plan won the top but bid below
    # every walk, Leo buried under sub-wants for unknowns lending it nothing. Off by default
    stack_pushes: bool = False
    reach_relations: bool = False   # each push on offer holds a "reaches" relation to what its force reaches (world.reaches), written
                                    # as it is offered, seen, before it is made (the user, 2026-11-12: "Reach as a relation", so Abstract can
                                    # tie a push to what it acts on by structure alone; in go a never-made placement held only "caused_by
                                    # agent" and the same "enables" links every placement got, and nothing tied it to its own point)
    held_state_wants: bool = False   # a lost or contested ownership slot offers as candidate wants the states the register held its
                                     # region in (recorded as it holds it), not every state it was seen in (the user, 2026-11-13, "Held
                                     # states"). SovAgent.own_states, own_candidates
    explained_needs: bool = False   # what held where a push was offered is a conflation, not its needs (the user, 2026-11-17: "it needs
                                    # to break the conflation, and figure out when it's OK to have it captured"): a fact affords_chain
                                    # names becomes a need of a push for a want only once the mind's own record explains it, held every
                                    # time the push brought the want and absent some time it was made and the want didn't come; until
                                    # then it is unexplained and not wanted. So a piece of its own captured is a means only where the mind
                                    # has lived that the capture is part of what brings the want (a sacrifice), never because it happened
                                    # to hold (cognitivechess_v2's league: whole wants of 128 facts, its own pieces captured among them,
                                    # passed no_loss_means, pieces being no one's territory). SovAgent.explained; off: as before
    no_loss_means: bool = False   # a sub-want can't be a loss of what the mind holds: a need whose region the register holds now, in
                                  # another state than its own now, is not made a nearer want (the user, 2026-11-13, "No loss as a means").
                                  # SovAgent.loses, read in subwant
    dream_when_stuck: bool = False   # a "stuck" on a question whose concept isn't on offer sends the mind into its world's dream planner
                                     # at once, about that concept, the world waiting (the user, 2026-11-13). SovAgent.dream_if_stuck
    defense_still: bool = False   # the anti side counts in a still world too (SovAgent.anti_update; the balance principle, the
                                  # user, 2026-11-15: unit forces must add up meaningfully, on BOTH sides): a push losing k held
                                  # regions is pushed down by k, as its flips stack for it, even where waiting loses nothing.
                                  # First anti_defense ran only where waiting itself lost (a moving world, tetris's gravity), and
                                  # in clean code the solved program's most destructive pushes carried the biggest stacked
                                  # potentials with one flat anti-want against them: the mind reached the fully-held setting and
                                  # would not stay (trace_valley.py, the StopIteration at d0)
    loop_unbinds: bool = False   # a push the meta layer sees looping competes unbound at the first level (as
                                 # anti_unbinds for threats; clean code bedrock, 2026-11-16: the standing destroyer at
                                 # the hold was bonded to its own inverse — the loop pair as a bid coalition)
    plan_asks_world: bool = False   # imagined structure never closes the planner's question to the world (2026-11-16:
                                    # Model.step read open_structure, where a dream's cosmetic closure counts, to gate
                                    # world.imagine — 1,600 of 6,587 oracle questions skipped per 60 slices. Reopening
                                    # them was behaviorally NULL in the replay (rewards 264 unchanged, no move moved) —
                                    # the skip is real, the harm unproven; the switch stays as the design-true reading
                                    # (a dream's closure answers the dream's question, never the plan's), flagged
                                    # unproven; warpchess/PLAN.md, "why D beats F", with the retraction)
    dream_for_want: bool = False   # dreams tied to the want in hand (the user, 2026-11-16: "Maybe the dreams need to be
                                   # tied to wants that actually improve the next real move???"): the dream plays the
                                   # moves on offer for the want held NOW and writes what served it TOLD, as self-talk
                                   # (tetris's force-prediction arc: told until the world answers); the next real move is
                                   # the experiment — played, it funds the edge lived or withdraws the told (no
                                   # experiment thought must win the tournament; the domain wires the dreamer,
                                   # warpchess/dream.dream_for_want)
    dream_reach: bool = False   # a way only dreams know, standing with nothing left to need, is tried (SovAgent.subwant
                                # returns it as the push; the user, 2026-11-16: "the dreams should be utilized
                                # effectively, not not at all" — every channel was healthy and their composition
                                # measure-zero: 0 dream-rewarded planner steps of 1,119; dreamt ways fell through
                                # subwant with nothing to want and no funding to bid. Tried, it becomes lived — the
                                # firewall untouched. First cut, a reading-filter drop in dreamed_modes, measured
                                # no-op and reverted the same day; warpchess/PLAN.md, the dream's reach.)
    condition_subwants: bool = False   # the planner's backward step (SovAgent.own_candidates; balance 4t, 2026-11-16):
                                       # a way to the held want whose known condition does not hold offers that condition
                                       # as a sub-want — a means while the root stands, never a standing claim. The
                                       # number line was understood but not wantable; sub_log was empty in two domains
    undo_loops: bool = False   # a loop of successes is perceived (SovAgent, after each push; balance rung 2, 2026-11-16):
                               # a push whose effects restore exactly the facts the last push changed is an undoing; three
                               # undoings of one pair emit meta "looping" on both pushes. The blocked-gated detector saw
                               # only frustrated loops; the attach-detach churn was successful futility, invisible
    abstract_grows: bool = False   # joining a concept abstract does not end a concept's analogizing (analogize_concepts;
                                   # the whole-structure precedent made unconditional long ago, the concept path left
                                   # behind; balance rung 3, 2026-11-16: the first trivial pattern absorbed every push and
                                   # preempted both the richer pattern and every transfer)
    held_edges: bool = False   # an edge about what the register holds enters analogy by what it is about, not how often
                               # (Understanding.core; balance rung 3, 2026-11-16): the danger of a held thing is funded
                               # about once a crossing, as a condition is once a try — success starves exactly the edges
                               # transfer needs, and a trained mind met fresh identities as a naive one
    counted_pull: bool = False   # the want's pull reads the counted structure (Mind.support; the user, 2026-11-15, "do it"):
                                 # a push tagged with counted changes (causes:<E>_closing_<n> / _widening_<n>, the world's own
                                 # reading of which way the units moved) gains support n/(n+kappa) per closing and loses the
                                 # same per widening, at the wants' scale (w_support x T). The mind valuing progress toward
                                 # the crossing — the balance principle arriving at the wants. Without it the mind held
                                 # "this turn closes that gap by eight" and wanted it no more than the turn closing by one
                                 # (clean code rung 2, rung2s: the holding was fact, the gain was not)
    faithful_choice: bool = False   # the hands are faithful to the tournament (SovAgent.choice; the user, 2026-11-15, clean code
                                    # rung 2): the bids decide among the top's winners, ties by the push made least recently. Off,
                                    # choice re-ranked the winners by familiarity (curiosity's second vote: forward already pays it
                                    # in the bid) and by the last-turned connection (persistence's second vote: the sticky wheel),
                                    # and a mind one turn from the only fully-held setting, the closing push WINNING the top, turned
                                    # the last wheel instead, every acting slice (trace_valley.py, s36/s112: won on watching slices,
                                    # overridden on acting ones — the two-setting orbit's engine). Temperament speaks upstream, in
                                    # the bids, once; a tie-break is not a judgment, so the tie may stay flavoured
    dreamed_conditions: bool = False   # a condition the mind dreamed is a hypothesis to test, as a told one is (Inquiry.suggest; the
                                       # user, 2026-11-15, clean code rung 2: the dream found "conn_2_multiplying conditions the push",
                                       # wrote it imagined — the firewall keeps it from funding, rightly — and nothing tested it; the
                                       # waking split then ground through 5 opposed outcomes to find the boundary the dream had named.
                                       # The experiment brings about the condition's other side and retries the push, so the lived
                                       # outcomes fund the split; the firewall stands: the dream proposes, only the world's answers fund
    commit_waits_turn: bool = False   # a commitment whose next step comes when nothing at all is on offer (the other side to move) waits
                                      # for its turn rather than leaving the step out (the user, 2026-11-13, Warp chess step 4). commit_step
    commit_told: bool = False   # each commit on offer is told it causes the potential effect it commits to (the user, 2026-11-13, "Keep,
                                # told on offer"): an anti-want weighs against a commit on a loss from its first offer; one made anyway is
                                # answered lived (SovAgent.commit_answered). SovAgent.perceive
    situational_told: bool = False   # a push's told "causes potential:X" from a push prediction holds only while the forces predict it
                                     # now; offered again without that prediction, it is taken back, and told again when predicted again
                                     # (the user, 2026-11-13). SovAgent.force_predict
    predicted_losses: bool = False   # a prediction whose effect is on a region the register holds now is a predicted loss (the user,
                                     # 2026-11-12, "Yes, as a loss"): kept and answered as any prediction, never owned or wanted; the
                                     # push told it causes it threatens a held_<doing> anti-want of that doing (relative, so one link
                                     # covers every point); a commit on it that came gains nothing. SovAgent.stand_prediction
    reach_claims: bool = False   # a push on offer is a claim on what its force reaches (world.reaches, the claimable part), not only on
                                 # the object it is offered on (the user, 2026-11-12, "yes, build it"): in go a placement is offered on
                                 # its point, which is no one's to claim, so a fill never made was a claim on nothing, no ownership slot
                                 # served it, it never mattered, and its SOV was never attended (go/trace_attention.py: 84 fills won the
                                 # top that way). The stone's force reaches White's opportunity at the point, a region the mind can hold.
                                 # (Params.force_reach_claims is the other half: what a push made is credited with.)
    transfer_tells: bool = False   # Abstract's transfer onto a concept's own structure (analogize_concepts) tells the missing link (self-
                                   # talk, credulity) where the pattern names its target, instead of only weighting a question (expect)
                                   # (the user, 2026-11-12: "Transfer tells a relation"). The target is named through a state-of-object
                                   # reading: see Understanding.transfer_target
    concept_abstracts: bool = False   # Abstract also compares concepts' own structures, each concept with the relations around it (its
                                      # SOV), not only whole disconnected structures (the user, 2026-11-10). In tetris the whole SOV was one
                                      # structure of 731 concepts (the pushes relate to nearly every cell), cut to a core of 7 links, so no
                                      # two rows were ever compared and nothing about rows was generalized; off: as before
    held_evidence: bool = False   # evidence that x causes y spans time: y arriving later while x still holds counts, not only the tick
                                  # after x (the user, 2026-11-09: "why is it only 'next tick'? instead of conditioned on time or gravity");
                                  # what arrived in between every time it happened conditions x (the SOV's conditions relation: the carrier,
                                  # e.g. the piece coming to rest). In tetris "aligning" holds while the piece falls and the row comes
                                  # apart several ticks later, so the next-tick evidence never linked them; off: as before
    self_noticed: bool = False   # the mind notices changes itself: what it perceives now against what it last perceived of each object
                                 # (the last-seen state of an object out of view remembered); the world's report of changes is not read
                                 # (the user, 2026-11-08: "news is sabotage"; first the agent took the world's list of changes as its news,
                                 # and the mystery maze reported things coming into view as changes, so seeing a wall read as the walk
                                 # opening it); off: as before
    unknown_in_view_confirms: bool = False   # with far_ways: a plan commit to an unknown's want (the state the world's unknown_state names)
                                             # is confirmed when the location comes into view, in whatever state. Tried in the maze set
                                             # (panel_b: froze 10 of 15 against 4); kept as a switch for the trace; off: as before
    unknowns_awake: bool = False   # with dormancy and unknown_slots: a territory row with an open unknown slot is never stored (its slot
                                   # is ground not yet known, an open want, not a region gone quiet). First the cleanup stored them
                                   # (mysterymaze_v4, all 15 panel mazes: 315-1208 side slots stored against 33-135 seen); off: as before
    slot_closed_confirms: bool = False   # with far_ways: a plan commit to an unknown slot's want is confirmed by the event that closes
                                         # that slot (its location in view, or its side's link written), the want it stated being met by
                                         # knowing. Narrower than unknown_in_view_confirms (any location in view, any state); off: as before
    conditions_nest: bool = False   # with subwants: only a condition of the held want goes above it on the stack (own_subwant's
                                    # candidate tagged "condition"; subwant() and the bridge are conditions already). A want from a
                                    # slot is a rival: when it wins, the wants above the root yield to it (released, not failed) and
                                    # it is held directly above the root. First every slot candidate nested on whatever was held,
                                    # serving nothing beneath it, and the stack filled and stood still (mysterymaze_v4: 1% of the
                                    # frozen mazes' stack entries served the want beneath, 8.5% of the settled ones'); off: as before
    held_bids: bool = False   # the held want stays in the contest for which want is held: its region's slot is control while it is
                              # wanted, unknown or not (Territory._open_slots read unknown first, and a held want on a location never
                              # seen had no control slot); its own candidate is offered (own_candidates skipped it); a rival is set
                              # over it only if the rival outbids it in the same tournament (own_subwant). First, with
                              # conditions_nest, a rival yielded to the next almost every slice (mysterymaze_v4, seed 3: 1,107 set,
                              # 1,106 yielded in 1,500 slices), the held want absent from the contest it lost; off: as before
    outcome_after_watch: bool = False   # with territory_outcome, in a world with no turn counter (world.moved not an int): each move's
                                        # outcome is read off the territory register once its watch is over (the world's horizon) and
                                        # learned by the bindings that chose it (Mind.learn). First outcomes were queued only when the
                                        # other side had moved (chess), so in the maze, zodiac and tetris no binding ever learned
                                        # (mysterymaze_v4: every bond at its novelty term forever); off: as before
    bond_for_wants: bool = False   # two pushes bound by setup (one fills the other's open condition) count the setup only if the push
                                   # set up brings a want held now (Mind._setup_serves_nothing; setup_for_wants' test applied to the bond).
                                   # First every press set up every other, and press pairs carried each other's activation, a loop citing
                                   # only itself, with no outcome record behind it (the maze has no world.moved) (mysterymaze_v4); off: as before
    far_ways: bool = False   # with heading_view and plan_commit_named: a want on a location far away is in reach while the mind's memory
                             # holds a way to where it is met (recall_way, no horizon: standing on it, or facing it, with the press and a
                             # lived word), and that way is offered as the want's plan commit, confirmed when the want holds. First only
                             # the cheese's plan was recalled, after an arrival, and before it a want could be planned two moves ahead
                             # (mysterymaze_v4, maze 5: 39 wants out of reach, a press loop at the edge); off: as before
    pressed_unknowns: bool = False   # with unknown_slots and heading_view: what presses back on a pressed side perceived now, never
                                     # known (no forces link into the side), is an unknown slot on the side; its want is to face it
                                     # (all:<cell>_bearing&body_travelling_<heading>); known (a wall's or the border's link, written when
                                     # faced), it closes. First a wall never faced pulled nothing, and mazes 1 and 5 never arrived
                                     # (mysterymaze_v4); off: as before
    trip_roots: bool = False   # with plan_discovery: an arrival records the plan for every want held as root during the trip that holds
                               # now (SovAgent.count_turns), not only the latest root. First an unknown's want was root when the cheese was
                               # reached, and no plan to the cheese was ever recorded (mysterymaze_v4, maze 3); off: as before
    plan_commit_named: bool = False   # a commitment to a remembered plan toward a want is one act, named by the want
                                      # (commit_push:potential_<want>_plan); the plan's steps, recalled from wherever the mind stands, are its
                                      # content (sequence_predicted, the prediction SOV's sequences), not its name. First the id carried the
                                      # whole chain, a new id each time the plan was recalled from another cell, so the commit never built up
                                      # its record or its wins: it entered at activation 1 against presses at 5-9 (mysterymaze_v4,
                                      # m2/probe_bid_terms.py), and was made only by experiments on it; off: as before
    relative_filing: bool = False   # where the world names a lived effect in relative form (world.lived_relative, lived_rel), the
                                    # push's receipt is filed in that form only, not also per instance (SovAgent.watch). First both were
                                    # written, and a press's arrivals, filed by cell and true only from where they were lived, supported
                                    # it from everywhere (mysterymaze_v4 m2/probe_press_support.py: bids 31-36 against a commit's 5-7);
                                    # off: as before
    reach_by_plan: bool = False   # within_reach also counts a line the planner can take from here (SovAgent.planner_reaches); a want
                                  # stepped aside as out of reach is remembered as such (out_of_reach), not failed for good, and offered
                                  # again once a line reaches it. First every want on an unknown behind a wall was dropped for good
                                  # (failed_subs) before any means existed, and the frozen mazes never wanted them again (mysterymaze_v4,
                                  # m2/probe_unknowns.py); off: as before
    heading_view: bool = False   # with force_walks, in a world declaring walk_pushes (a turn its own push, the view underfoot and in front):
                                 # the walking planner imagines over (place, heading), presses as turns and the walk forward, and a want on a
                                 # location is met when it is in the imagined view, not beside it (sov_agent Model.force_turn,
                                 # view_reached; mysterymaze_v4 m2/probe_beside.py); off: as before
    commit_answers_due: bool = False   # a commitment whose due slice passed with no answer (a world with no potential_effects, where
                                       # force_predict never answers the instance: zodiac's walking, the maze) is answered: did not come,
                                       # its instance marked rejected. First the instance stayed open, and the mind committed again and again
                                       # to the same past-due prediction as "standing", answered "did not come" each time (mysterymaze_v4,
                                       # m2/probe_commit.py, maze 2: dozens in 150 slices); off: as before
    unseen_changes: bool = False   # with self_noticed: an object back in view in another state than it was last perceived in changed while
                                   # out of view, at a moment the mind didn't see. Its memory is brought up to date, and it is no change of
                                   # this slice, so no push is credited with it (coming into view is not a change, as for a first sighting;
                                   # mysterymaze/LESSONS_LEARNED.md sec. 1). Found in the maze (mysterymaze_v4/m0): a cell left behind
                                   # turned free out of view, and a press that turned back to face it was written as seen causing
                                   # "pos_free"; a want for that cell then pressed the button at the edge for 100 slices; off: as before
    acted_on_conditions: bool = False   # a push that changes an object is conditioned (seen) on the state that object was in when the push
                                        # was made (it acted on the object as it stood), and the planner counts a past success only where
                                        # the conditions it was made under hold (the user, 2026-11-08: "so fix the condition"; sierra opened
                                        # a wall near the cheese once and, its SOV holding no condition, was planned 46 times at another
                                        # wall: trace_sierra.py). These known conditions don't close the conditions question: knowing one
                                        # condition isn't knowing them all, and experiments go on looking (the user: first they closed it,
                                        # and Inquiry stopped looking for more); off: as before
    lines_need_change: bool = False   # imagined_lines: a first push the model expects to change nothing and bring nothing has no line of
                                      # its own (the line's worth is the state's, which it leaves as it found it); first an untried word,
                                      # winning the top facing a wall, was chosen on the worth of the press that would follow it, and the
                                      # mind said 211 words where none could help (the mystery maze, trace_words40.py); off: as before
    stack_supports: bool = False   # the wants a held sub-want serves (the agent's stack) support sub-wants as held wants do, though
                                   # only the current sub-want is presented (the user: a sub-want is supported by the want it serves;
                                   # in the mystery maze the cheese, below a sub-want, gave its imagined causes no support); off: as before
    confound_experiments: bool = False   # a co_occurs question about something that isn't a push suggests bringing it about again by a
                                         # push seen to cause it, after a different preparation: what co-occurs with it only because of
                                         # how it was brought then differs between tries, and the evidence drops it (the user,
                                         # 2026-11-08: "fix it, so the confound breaks"); off: only waiting, as before
    predecessor_evidence: bool = False   # Understanding.evidence also reads a rarer event's company: k came together with c (the same
                                         # slice) or right after it in at least 60% of k's arrivals, at least twice, at least twice c's own
                                         # rate (the mystery maze: every cheese came with "distance decreasing", 3 of 3, while decreasing
                                         # came 99 times; the old test asked 3 of 99; the user, 2026-11-08); off: as before
    wants_not_arrivals: bool = False   # a held want presented each tick is not a percept arriving: the SOV's records (arrivals,
                                       # what follows what) count it only when it arrives as news (in the mystery maze the want
                                       # cheese_had "arrived" every tick, so nothing could be seen to come before the cheese; the
                                       # user, 2026-11-08); off: as before
    setup_unmet: bool = False   # Params.setup_support: a move not on offer is open only on its conditions that don't hold now (one
                                # that holds needs no setting up: in the mystery maze a walk onto the cell the mind stood on was open
                                # on "heading east" while facing east, and pressing east, doing nothing, won the top 110 times;
                                # trace_waiting.py); off: open on every condition, as before
    reread_whole: bool = False   # Meta.reread: a wrong half leaves the pool with its descendants (halves of its halves), the right
                                 # half taking the highest activation among them (the mystery maze, 2026-11-08: four halves of one
                                 # push held the top at once, stale branches of deep splits; trace_press.py); off: as before
    slot_superposition: bool = False   # a slot cut inside a tie takes every tied molecule (tried in the mystery maze, 2026-11-08: the
                                       # top level grew from ~10 winners to 23 on average and 86 at most, every untried word at once;
                                       # no cheese in 2,000 slices). Off: the name breaks the tie, as before
    tie_superposition: bool = False   # a slot cut inside a tie takes every tied molecule; tied sub-want candidates are none set
                                      # until something separates them (the user, 2026-11-08); off: as before (the name breaks ties)
    ask_binds_slots: bool = False   # SovAgent.ask_tags (2026-12-05, sprouts): an ask of the tool about a region fills the open site of that
    #                         region's ownership instance in the pool (own:<kind>:<region>, site <kind>?<region>), as it fills the question's
    #                         (ask_own_questions, the user's "yes, bind it"): the slot is the hole, its question its voice, and the question
    #                         molecule forms only when the slot wins the top and fades by h0, so an ask about a region contested all game bid
    #                         bare on most turns (sprouts: the win's slot; the ask made about once a game of four or five turns)
    tool_leads_only: bool = False   # SovAgent.force_predict (2026-12-05, sprouts): the tool's predictions are leads (the push told to bring
    #                         the potential, situationally, and a sequence to commit to), not instances stood for the world to answer. Off:
    #                         stood as the forces' own are, and one the forces cannot track (a win with correct play, due by the game's end)
    #                         was marked broken the next tick and its push blamed when the game was lost (a false lesson, 5-12 a run)
    tool_lines_stand: bool = False   # SovAgent.force_predict (2026-12-05, sprouts): a prediction the mind's tool gives with no pushes (an
    #                         empty chain: "from here the effect comes with correct play", the tool's line) is read with what the forces
    #                         predict now, so the line counts as predicted while the tool keeps standing it; one open instance an effect.
    #                         Off: only the forces' own predictions count, and a told win two moves off was marked broken the next tick
    #                         (the forces never predict it), the push it was told for blamed when the game was lost (a false lesson)
    needs_claimable: bool = False   # SovAgent.subwant (2026-12-05, sprouts): a fact of an object no one's to claim (world.unclaimable) with no
    #                         row in the register is never a way's need, as the condition guard under no_loss_wants already says for a
    #                         way's conditions (own_candidates): a means is a state the mind's push can make. Off: as before (a whole want,
    #                         ways_whole, of lives_holding3 and regions_opening2, sums of the position no push can aim at)
    stand_made_push: bool = False   # SovAgent.force_predict (2026-12-05, sprouts): the push the mind just made is found in did_log at the
    #                         clock value force_predict reads now (the mind's clock advances inside the tick between force_predict and
    #                         the push's watch, which logs it), so what the forces predicted for it stands. Off: looked for at t - 1,
    #                         where no push is logged, and the predicted list is rebuilt before the next tick could find it: in a still
    #                         world (nothing offered on the landing slice) no push prediction ever stood (sprouts/PLAN.md, M)
    stand_answers_now: bool = False   # SovAgent.force_predict (2026-12-05, creativity): an instance stood for the push just made whose due
    #                         slice is this tick (the effect came in the push's own slice) is checked against this tick's facts at once.
    #                         Off: first examined next tick, when a one-slice doing (a bell swinging, a drawer sliding, a valve opening) has
    #                         settled back, so every such prediction was rejected (creativity/PLAN.md, M: church bell 2 confirmed, 45
    #                         rejected). With stand_made_push
    others_not_caused: bool = False   # SovAgent.watch (2026-11-22, zodiac: the mind's relations checked against ground truth by
    #                         counterfactual): a change the world names another's doing (world.others) is not written as caused by the
    #                         push being watched; the register still has it as another's move. First every change in the watch was the
    #                         push's ("the watch spans the answer", right for a turn-based reply), and where both act in one slice the
    #                         wild's hit read as caused by the mind's strike. Off by default
    commit_facts_now: bool = False   # SovAgent's commitment answer (2026-11-22, zodiac): what came of a commitment is read in the
    #                         situation its last push was made in (as a bare push's outcome is), not the one the commitment was made in,
    #                         slices earlier. First stale facts: the meta layer split conditions on situations that no longer held. Off by
    #                         default
    split_keeps_boundary: bool = False   # Meta, with mode_same (2026-11-22, zodiac: the mind's split conditions checked on all the
    #                         evidence, trace_conditions.py): a split on what changed is held to the test it was formed on (one side 75%
    #                         one way, the sides 0.5 apart: mode_boundary's), on all its cases since it formed (4+ each side); one that no
    #                         longer passes is judged 'same', unified and its boundary sought again. First a split made from two cases each
    #                         side stood unless its halves became alike (within 0.15), and 231 of 234 testable conditions failed the test
    #                         on the rest of the evidence. Off by default
    mode_same: bool = False   # Meta (the user, 2026-11-21, "Yes, as a switch"): a split on what changed (modes) is judged 'same' as an
    #                         outcome split is, its halves showing the change at about the same rate, and unified (its modes pooled, the
    #                         splits under its halves undone), so the boundary is sought again. First a split on modes was never undone:
    #                         zodiac's switch_aries split on did_hit after 7 cases at slice 33, for good. Off by default
    split_superposition: bool = False   # a split holds every condition that separates the outcomes equally well, not the first by
                                        # name; where they disagree the push reads as both halves and the outcome drops the candidates
                                        # it contradicts (the user, 2026-11-08); off: as before
    own_doings: bool = False   # the mind's own recent pushes are part of the situation it perceives (did_<push>), each fading by the
                               # half-life h0 until below the floor, as any molecule does (the user, 2026-11-07); off: as before
    surprise_gated: bool = False   # winning is reinforced only by surprise (the user, 2026-11-07: "if there's no surprise, there
                                   # should be no reinforcement for winning"): a co-winning pair's count grows by the surprise of what it
                                   # generated, not by 1, and a top-level win counts by the most surprise among its pairs; off: as before
    arrival_by_presence: bool = False   # the surprise of a percept's arrival is how unexpected it was, read against the share of ticks it
                                        # has arrived in, not its share of all percepts: one that arrives every tick has none (the user,
                                        # 2026-11-07: words with no surprise were reinforced); off: as before
    catalyst: bool = False   # a push's bid gains T * q / (1 + q), q the open slots of what the SOV says it causes (SovAgent.catalysis): the
                             # catalyst for more questions (the user, 2026-11-07); off: as before
    tie_lru: bool = False      # winner_acts: tied pushes go least recently made first, never made before any (the user, 2026-11-07:
                               # "why can't ties be LRU?"); off: by name, as before
    rest: float = 30.0
    # credulity: the weight a told receipt funds at, against lived and worked-out ones at 1 (molecules'
    # "told at half" was this at 0.5): the trusting take a word nearly as their own experience
    credulity: float = 0.5
    # aversion (the user, 2026-11-11: "the importance of anti-wants vs wants would be modulated by temperament"): an anti-want's negative
    # support as a multiple of a want's support (1: alike); the averse shy from loss more than they reach for gain
    aversion: float = 1.0
    # tenacity (the user, 2026-11-15: "why not use temperament based on 'flickers' vs sustained"): with Params.meta_territory, how many
    # times the meta layer's looping or stuck molecule about a held want must win the top level, while the want is held, before the mind
    # drops it. The impulsive give a want up at a flicker of looping; the tenacious only when the looping is sustained
    tenacity: int = 1
    # reconsider (the user, 2026-11-15: "the dropped want should only come back via meta-cognition based on temperament", then "two 2"):
    # with Params.meta_territory, how many times the meta layer's looping or stuck molecule about a held want must win the top level
    # before the wants meta-cognition set aside under it (the wants it dropped that served it) may be wanted again. The forgiving
    # reconsider soon; the grudging hold what they gave up
    reconsider: int = 10
    # reset_clears_plan (the user, 2026-11-15: "fix it"): when the world is set back (renew changes what is perceived), the sub-wants
    # under the root want are cleared: they were planned from a scene that no longer exists. Found in the mystery maze, v2
    # (mysterymaze_v2/trace_maze5.py, trace_voice.py): the cheese reached, the mind planned the last stretch beside it in that slice,
    # the maze was set back to the start, and it held that plan for the far side for hundreds of slices. Off: as before
    reset_clears_plan: bool = False
    # anti_unbinds (the user, 2026-11-14: "maybe the anti-want should break the binding at the first level?", then "yes, build it"): at
    # the first level, a push a held anti-want threatens (the same test as its negative support, Mind.support) competes unbound, with
    # no partner to lift its bid. Found in cleancode (rung 1, seed 1, problem 6): a turn that broke a solved program filled the open
    # sites of the turn that repairs it (a split half made "when clean is unsettled"), a setup binding worth about 3.6 on its own 3.0,
    # so it won the first level despite the anti-want's -3.8 and bid 14.1 at the top, where the anti-want, not carried up, pushed
    # nothing: the program was broken and repaired for 150 slices. Off: as before
    anti_unbinds: bool = False
    # meta_territory (the user, 2026-11-15: territory "should be dynamic based on meta-cognition"; then "build it, then test it on maze
    # 1"): what the mind owns follows what it learns about its own pursuits. When the meta layer's looping or stuck molecule about a
    # want it holds wins the top level, and that want's region is held by nobody (no claim of the mind's took on it: unknown, nobody,
    # another), the region is let go from its territory (Territory.released): its slots offer no wants, and the want is dropped. Nothing
    # is deleted: the region's row stays, set aside. It comes back when it is perceived changing, or when a way to a want held names it
    # (SovAgent.meta_release). Found in the mystery maze, v2 (mysterymaze_v2/trace_want.py): an unclaimed wall far out of view, its slot
    # offering "blocking", which it already was, became the want under the cheese four times, each held 80 slices with meta:looping on
    # it among the top. Nothing is territory at first (the user: "did you make sure that nothing is territory initially?", then "1"):
    # a region offers no slot until the meta layer admits it, meta:relevant about one of its concepts winning the top level
    # (Params.meta_targets, which reads Params.decision_paths); given, tracked and wanted regions are territory from the start. And a
    # winning looping or stuck molecule drops the want it is about, whoever holds its region (the user: "DUH"), the root want never.
    # Off: as before
    meta_territory: bool = False
    # curiosity: the pull of unknowns no want pays for (an unclaimed region, a held region's uniqueness), as a
    # multiple of the territory's own (1: as REORG has it). The curious wander; the incurious stay on the want
    curiosity: float = 1.0
    # persistence: how slowly an experiment that keeps being done stops being worth doing, value x q / (q +
    # times done) (1: Inquiry's "the same experiment again teaches less", 1 / (1 + done)). Low: a question
    # let go soon; high: one that cannot be let go
    persistence: float = 1.0
    # sub-wants (2026-10-30, the civilization ladder P6; off by default): a want with no way the planner finds sets
    # itself a nearer want (SovAgent.subwant), held on a stack, the parent taken up again when it is met; one not met
    # within sub_budget ticks, or whose claims fail as often as the mind's patience, is dropped (not given up)
    subwants: bool = False
    sub_budget: int = 80
    # keeping (2026-10-30, the civilization ladder P8; off by default, needs subwants): a sub-want met is kept for the
    # want it serves, and restored if something else undoes it before the want's push uses it (SovAgent.keep_watch)
    keep_subs: bool = False
    # grievance (2026-10-30, the civilization ladder P12; off by default, a trait: set per mind): a held region whose
    # holding fades after something else moved it is lost (grieved; anger at the taker, if seen), not another's. Off,
    # a thing taken while still in view becomes the taker's (concession); grief needs it gone (Territory.update)
    grievance: bool = False
    # polarity (2026-10-30, the cognitive chess ladder rung 1; off by default): the first of the relation forms
    # (relations/RELATION_TYPES.md, 14 enable and 15 prevent) in the agent's own reasoning. A split's condition under
    # which the push came out otherwise than where it brought the want prevents it, and a want needs that condition's
    # object back in the state it stood in where the push brought it (SovAgent.needs); one under which it brought the
    # want enables it. Both are written in the register. Off, a condition that must not hold is no want, and a mind
    # that met the failing case second could set no sub-want from it
    polarity: bool = False
    # imagination (2026-10-30, the cognitive chess ladder rung 1b; off by default): the planner's model imagines a push
    # whose conditions question is still open, in a world that can (world.imagine: the rules, and the other side's
    # reply from a source the world names), instead of reading it off the mind's records; depth follows what is not
    # understood. Imagined outcomes only score plans, at the mind's credulity: nothing imagined is written in the
    # register (the firewall). SovAgent's Model.step
    imagine: bool = False
    # constraint convergence (2026-10-30, ported from embodied/gerundelle for the cognitive chess ladder; off by
    # default): support from constraint molecules (tagged "constraint") bound to a molecule at once, added to its bid
    # (Mind.support). None: off; "resolved": the bindings that resolved onto it; "candidates": every constraint it
    # could fill, in superposition (embodied/CONSTRAINT_DISCOVERY.md: the grasp converged only this way)
    support: str = None
    w_support: float = 1.0
    # a means' cost (2026-10-30, the cognitive chess ladder; off by default, needs subwants): while a sub-want is served,
    # a push whose outcome has moved the root want's object away from the root want, or changed something the way the
    # sub-want serves needs and has, is no means to it (SovAgent.costly, SovAgent.undoes, Model.costly).
    # Off, a sub-want is judged only by whether it is met: a mind gave up the exchange 43 times to put its bishop in the
    # state a move it wanted was seen in, each step meeting its sub-want (chess rung 1, seed 6), and nothing failed, so
    # nothing was contradicted
    sub_cost: bool = False
    # convergence in the agent's own choice (2026-10-30, the cognitive chess ladder rung 1e; off by default): a want
    # with no known way, in a world that can say what a push would meet (world.relations_of), notices the untried push
    # the constraints from its failed pushes converge on (embodied/CONSTRAINT_DISCOVERY.md; SovAgent.notice), before
    # sub-wants and experiments
    converge: bool = False
    # a sub-want yields (2026-10-31, the cognitive chess ladder rung 1e; off by default, needs subwants): a sub-want is
    # set because the planner finds no way to the want it serves (P6); when the planner finds one, the sub-wants under
    # the root want are dropped and the way taken (SovAgent.planned); and a sub-want that already holds is had. Off, a
    # sub-want whose means were blocked lingered up to its budget and was served even where the want's own way was on
    # the board
    sub_yield: bool = False
    # a condition never seen absent is not wanted (2026-10-31, the cognitive chess ladder rung 1e; off by default, needs
    # subwants): what a way needs (SovAgent.needs) counts a split's condition only where the split's other half holds
    # records, a contrast. Off, a nested split whose other half was empty (every record of the way with e8 held also had
    # material down, the bishop having reached e8 only by taking a rook the mind gave up) set "material down" as a want
    sub_tested: bool = False
    # a winner acts (2026-11-01, the cognitive chess stress test; off by default): when neither the planner nor an experiment
    # gives a push, the push that won the top level is made (the user, 2026-11-01: "Something has to win, which results in a
    # move"; and 2026-10-24: "experiment suggestions would be their own molecules that fight for attention"). Off, a mind whose
    # planner finds no way (value 0) and has no experiment left makes no push, though a push may hold the top: two chess
    # minds stopped moving within a few full games, every seed
    winner_acts: bool = False
    # an imagination lane (2026-11-01, the cognitive chess stress test; off by default): a push the world does not offer now
    # (a move from another position, still in attention) is imagined, not perceived (SOV: Posit, not Fit). It competes in a
    # lane of its own (imagined_slots), not for the thoughts' slots, and can win there, but nothing imagined is acted on
    # (the firewall): SovAgent.winner acts only on pushes perceived now. Offered again, a push is perceived again and back
    # in the thoughts' lane. Off, pushes from other positions held Black's top level by their past wins (Ng8, Ke8, Ra8 at a
    # starting position where none can be played) and the moves on offer lost to them (the user, 2026-11-01: "if it's
    # thinking about something that can't be played, shouldn't that be closer to imagination or another lane in the
    # tournament?")
    imagined_lane: bool = False
    imagined_slots: tuple = (2, 1, 1)
    # news in the structure, not the tournament (2026-11-01, the cognitive chess stress test; off by default): what the world
    # reports changed is perceived (the facts register, what followed what, surprise, contradiction, the meta layer's
    # situations, receipts) but not presented to the pool as a competitor. Unknowns pull; knowns support, from the SOV
    # structure, and never have to win (the user, 2026-11-01: "A fact gets supported in the SOV structure. It doesn't
    # have to win anything"; cognitivechess/KNOWNS_AND_UNKNOWNS.md). Off, news of past changes took a chess mind's top
    # thought slots with no pull of its own (tension 0, expected surprise 0), much of it no longer true, and the moves
    # on offer lost to it
    news_in_structure: bool = False
    # a stuck molecule earns its keep (2026-11-01, the cognitive chess stress test; off by default): its prediction coming true
    # refreshes it only if it won a slot that tick; otherwise it fades by its half-life, like any meta molecule, and can
    # form again if its subject is still blocked. Off, every long-open question kept a stuck molecule alive for good by its
    # own confirmed prediction, whether or not it ever won the slot its operation needs: 256 of a chess mind's 410
    # molecules after 10 full games, each compared with all the others by novelty, every tick
    stuck_earns: bool = False
    # the bridge from constraints to sub-wants (2026-10-31, the cognitive chess ladder; off by default, needs converge
    # and subwants): a direct way contradicted by a constraint (a relation the push would meet, "a capture landing on a
    # guarded square") sets as a sub-want the fact that, in the mind's own samples of that push, was present every time
    # it would have cleared the constraint and absent every time it ran into it ("the knight hanging"), if a known push
    # makes that fact (SovAgent.clearing). Off, the mind knew that the push failed and not what to change, and went
    # quiet (chess rung 2: a coached mind that never learned the push's own condition)
    bridge: bool = False
    # told effects (2026-10-31, the cognitive chess ladder rung 2b; off by default): a told receipt that a push causes a
    # fact (not only the want) is read by the planner's model for a push never tried in the reading at hand: the push's
    # outcome is what it was told to cause, so told steps chain into a told line (a quiet move told to close the king's
    # flight, then a move told to mate); and a told effect the world does not bring is refuted, as a told way is. A
    # told way may be told to work after another push (`after`): read only along a line where that push was just made,
    # and refuted only if it fails right after it (first unconditional: a book's mate tried before its quiet move
    # failed, and the true line was refuted for good)
    told_effects: bool = False
    # speech (civilization_v2 DESIGN.md D23, 2026-12-01; off by default, on in civilization_v2): in a world with a lexicon and ears,
    # the mind offers pushes that say what is on its mind, its last tick's top-level winners: a tell of each SOV relation it holds
    # on a winning concept (lived or worked, or told with its teller) to each ear in reach, a query on each winning question's
    # concept, a reply to a query pending at it, a mark of such a relation on a blank stone in reach (SovAgent.speech_offers).
    # The world only carries a speech push out. What can be said is the SOV's own typed relations (causes, caused_by, co_occurs,
    # role, conditions, conditioned_by), not the world readings written on offer (affords, reaches, forces)
    speech: bool = False
    # kind_pushes (civilization_v2, 2026-12-01; off by default, on in civilization_v2): kind_counts' quantizing for a world whose options
    # are pushes. kind_counts keys chess's moves as one kind ("kind:move") and nothing else, so in a world of `<verb>_push:` options
    # every option was its own kind and the raw co-occurrence records grew with the square of the options a slice (speech offers made
    # that hundreds: 43,000 touched pairs in 45 rounds of four minds). With it, an option `<verb>_push:...` is counted as
    # `kind:<verb>` (light, hard, tell, query, reply, mark), the push's physical kind, as a move is "kind:move"; split halves and
    # everything else as before. My reading of the kind: the verb, not one kind for every push
    kind_pushes: bool = False
    # reach_effects (civilization_v2, 2026-12-01; off by default, on in civilization_v2): in SovAgent.watch, a change on an object the
    # push's force does not reach (world.reaches(inv), the world's force structure) is another's doing, filed with the moves something
    # else made (Territory.moved, Stage 6's input), not the push's effect and not its claim. The world says where a push's force goes
    # (the maze's lesson), never who moved what (the 2026-12-01 ruling: inferred, as in Stage 6). Before it, in a universe where five
    # other minds act inside every six-slice watch, 73-93% of each mind's lived causes relations on world objects were false by
    # counterfactual (civilization_v2/LADDER.md, A5); v1's fiction arm read its watches the same way for the beats (gerundelle_arm.py
    # flips: a change is the push's if on the object pushed or chained from one of its changes; anything else was something else's)
    reach_effects: bool = False


@dataclass
class Molecule:
    id: str
    tags: frozenset = frozenset()
    sites: tuple = ()          # open sites: each is a tag that would fill it
    bond: tuple = None         # bonds only: (tag of one end, tag of the other end)
    strength: float = 1.0      # bonds only: scales the pull between its ends (a recognition: 1 + the error it accounts for)
    parts: tuple = ()          # composites only: the molecules it was formed from
    act: float = 1.0
    c: int = 0                 # complexity: bonding depth
    last_level: int = -1       # highest level reached at its last win

    def __post_init__(self):
        self.tags = frozenset(self.tags) | {self.id}


def clause(id, tags=(), sites=()):
    return Molecule(id, frozenset(tags), tuple(sites))


def bond(id, a, b, tags=(), strength=1.0):
    return Molecule(id, frozenset(tags), bond=(a, b), strength=strength)


def _under_any(name, names):
    """Whether `name` is `r + "_..."` for some r in the set `names`: its prefixes ending just before an underscore looked up, a few set
    lookups in place of a scan of every r (the same answer: name.startswith(r + "_") holds exactly when name[:len(r)] == r and
    name[len(r)] == "_"). 2026-11-24: the scans were 58 and 43 million iterations a decision in core and _edge_refresh."""
    i = name.find("_")
    while i != -1:
        if name[:i] in names:
            return True
        i = name.find("_", i + 1)
    return False


class Situation:
    """An outcome's situation (Meta.context), the slice's facts held once and shared by every concept credited in the slice, less the
    concept's own tags: the same facts the frozenset held, answered the same way (in, iterate, len, ==, hash), without a copy of ~1,400
    facts per concept (Params.shared_situations; 2026-11-25, the user: "why not do it?" — meta.outcomes was 2.9 GB of a 5.5 GB mind)."""
    __slots__ = ("base", "minus")

    def __init__(self, base, minus):
        self.base, self.minus = base, minus   # (minus: the own tags that are in base, so len is exact)

    def __contains__(self, x):
        return x in self.base and x not in self.minus

    def __iter__(self):
        minus = self.minus
        return (x for x in self.base if x not in minus)

    def __len__(self):
        return len(self.base) - len(self.minus)

    def as_set(self):
        return frozenset(self.base - self.minus)

    def __eq__(self, other):
        if isinstance(other, Situation):
            return self.as_set() == other.as_set()
        if isinstance(other, (set, frozenset)):
            return self.as_set() == other
        return NotImplemented

    def __hash__(self):
        return hash(self.as_set())

    def __or__(self, other):
        return self.as_set() | other

    __ror__ = __or__

    def __getstate__(self):
        return (self.base, self.minus)

    def __setstate__(self, st):
        self.base, self.minus = st

    def __repr__(self):
        return f"Situation({len(self)} facts)"


def fills(x, y):
    """x fills one of y's open sites."""
    return any(s in x.tags for s in y.sites)


class Mind:
    def __init__(self, params=None, names=None):
        self.p = params or Params()
        self.names = names or {}   # (end, end, bond) -> readable composite id
        self.pool = {}
        self.exp = [dict() for _ in self.p.slots]   # per level: pair -> Dirichlet [good, neutral, bad]
        self.history = {}     # molecule -> molecules it has an experience record with, any level
        self.after = {}       # molecule -> {percept: count} on ticks after it won
        self.base = {}        # percept -> count, all ticks
        self.pi = {}          # molecule -> precision (running surprise reduction)
        self.prev = set()     # molecules that won a slot last tick
        self.t = 0
        self.last_win = {}    # molecule -> tick of its last slot win
        self.top_wins = {}    # molecule -> number of top-level wins (success)
        self.S = {}           # molecule -> surprise level, 0..1
        self.boxes = {}       # molecule -> closed thought in storage (see new_box)
        self.index = {}       # tag -> boxes with a key containing it
        self.mol_index = {}   # tag -> boxes whose molecule carries it
        self.hole = {}        # molecule -> what its blocked momentum points at, last tick
        self.fillers = {}     # molecule -> molecules that filled its sites while open
        self.blocked_for = {}  # molecule -> consecutive ticks blocked
        self.prev_tags = frozenset()  # tags of last tick's winners
        self.pending = []     # self-generated molecules to perceive next tick
        self.facts = {}       # facts register: slot -> the clause standing in it (see Agent.episode)
        self.contradicted = []  # boxes the world re-opened since last asked
        self._sig_t, self._sigs, self._by_elem = -1, {}, {}   # novelty index, per tick
        self.perceived = set()   # ids perceived this tick
        self.streak = {}      # molecule -> consecutive ticks it has won a slot
        self.pi_delta = {}    # molecule -> how much its precision moved at its last update
        self.S_prev = {}      # molecule -> its surprise level last tick
        self.flat_for = {}    # molecule -> consecutive ticks its surprise level stayed flat
        self.boost_until = -1  # novelty doubled until this tick (a noticed "nothing's happening")
        self.meta = Meta(self) if self.p.meta else None
        self.understanding = Understanding(self) if self.p.sov else None
        self.territory = Territory(self)   # every mind (REORG.md: no mind runs without it)
        self.phases = Phases(self) if self.p.phases else None
        self.inquiry = Inquiry(self) if self.p.inquiry and self.understanding else None

    # ---- state -------------------------------------------------------------------------------

    def present(self, m, act=1.0):
        """Perceive or re-present a molecule: raises its activation and resets its clock."""
        if self.meta:
            half = self.meta.distinguish(m)
            if self.p.want_site and half is not m:   # a half is the same move read in a situation: it causes what the move does
                half = replace(half, tags=half.tags | {t for t in m.tags if t.startswith("causes:")})
            m = half
        if m.id in self.pool:
            self.pool[m.id].act = max(self.pool[m.id].act, act)
        elif self.boxes.get(m.id, {}).get("settled") and not (self.p.want_site and self.needed_now(m)):
            return   # a finished thought, perceived again: it stays in storage until something needs or questions it
        else:   # success: a thought that has been conscious before comes back stronger
            self.pool[m.id] = replace(m, act=act * (1 + self.p.reentry * math.log1p(self.top_wins.get(m.id, 0))))

    def needed_now(self, m):
        """Params.want_site: m fills an open site of a thought in the pool (a want's, most of all): something needs it."""
        return any(site in m.tags for y in self.pool.values() for site in y.sites)

    def remove(self, id):
        self.pool.pop(id, None)

    def record(self, L, a, b):
        pair = frozenset((a, b))
        if pair not in self.exp[L]:
            self.exp[L][pair] = list(PRIOR)
            self.history.setdefault(a, set()).add(b)
            self.history.setdefault(b, set()).add(a)
        return self.exp[L][pair]

    def seed(self, L, a, b, good=0, neutral=0, bad=0):
        self.record(L, a, b)[:] = [PRIOR[0] + good, PRIOR[1] + neutral, PRIOR[2] + bad]

    def mu(self, L, a, b):
        g, z, d = self.exp[L].get(frozenset((a, b)), PRIOR)
        return (g - d) / (g + z + d)

    # ---- surprise reduction ------------------------------------------------------------------

    def perceive(self, ids):
        """Score last tick's winners on how well they predicted these percepts, then count them."""
        self.perceived = set(ids)
        if ids:
            tot = sum(self.base.values())
            vocab = len(set(self.base) | set(ids))
            base = {j: (self.base.get(j, 0) + 1) / (tot + vocab) for j in ids}
            if self.p.arrival_by_presence:   # surprise of arrival: how unexpected, given the share of ticks it came in
                self.ticks_seen = getattr(self, "ticks_seen", 0) + 1
                came = self.__dict__.setdefault("came", {})
                first = self.__dict__.setdefault("first_came", {})
                for j in ids:   # read since it first came: one that began arriving late isn't rare for arriving now (first read
                    first.setdefault(j, self.ticks_seen)   # against every tick since the mind began, and a maze pair formed at tick 300,
                    span = self.ticks_seen - first[j] + 1   # arriving every tick since, kept a surprise of 0.6-0.7 and won on it)
                    q = (came.get(j, 0) + 1) / (span + 1)
                    self.S[j] = max(self.S.get(j, 0.0), min(1.0, -math.log(q) / math.log(span + 1))) if span > 1 else self.S.get(j, 0.0)
                    came[j] = came.get(j, 0) + 1
            else:
                for j in ids:   # surprise of arrival
                    self.S[j] = max(self.S.get(j, 0.0), min(1.0, -math.log(base[j]) / math.log(tot + vocab + 1)))
            for m in self.prev:
                seen = self.after.get(m, {})
                n = sum(seen.values())
                score = sum(math.log((seen.get(j, 0) + self.p.kappa * base[j]) / (n + self.p.kappa))
                            - math.log(base[j]) for j in ids)
                new = (1 - self.p.ema) * self.pi.get(m, 0.0) + self.p.ema * score
                self.pi_delta[m] = abs(new - self.pi.get(m, 0.0))
                self.pi[m] = new
            for m in self.prev:
                seen = self.after.setdefault(m, {})
                for j in ids:
                    seen[j] = seen.get(j, 0) + 1
            for j in ids:
                self.base[j] = self.base.get(j, 0) + 1

    # ---- forces ------------------------------------------------------------------------------

    def force(self, L, m, p):
        a = self.exp[L].get(frozenset((m.id, p.id)))
        n = self.p.n * (2.0 if self.t < self.boost_until else 1.0)
        if a is None:   # never formed: mu is 0 and the novelty term is at its maximum
            f = n
        else:
            f = (a[0] - a[2]) / (a[0] + a[1] + a[2]) + n * info_gain(a) / IG0
        if fills(m, p) or fills(p, m):
            if not (self.p.bond_for_wants and self._setup_serves_nothing(m, p)):
                f += self.p.T
        if self.meta and self.meta.about_pair(m.id, p.id):   # a thought about a thought is drawn to it
            f += 0.5 * self.p.T
        return f

    def _setup_serves_nothing(self, m, p):
        """Params.bond_for_wants: a binding of two pushes on offer by setup (one's effect fills the other's open condition) counts only if
        the push whose condition is filled brings a want held now (setup_for_wants' test, applied to the bond): first every press set up
        every other (a press of the heading held is not offered, so any press brings the heading another's half is split on), and two
        presses bound to each other carried each other's activation, a loop that cited only itself (mysterymaze_v4, mazes 3 and 5)."""
        if not ("invitation" in m.tags and "invitation" in p.tags) or self.understanding is None:
            return False
        held = {x.id for x in self.pool.values() if "goal" in x.tags} | set(getattr(self, "wants_above", ()))
        told = self.p.credulity
        def serves(x):
            rel = self.understanding.rel.get(concept_of(x.id) or x.id.split("|")[0], {})
            return any((e := rel.get(("causes", g))) and e[0] + e[2] + told * e[1] > 0 for g in held)
        holder = p if fills(m, p) else m
        return not serves(holder)

    def tension(self, m, binding):
        if not m.sites:
            return 0.0
        if m.id.startswith("sov:setting:") and self.understanding:   # (Params.setting_slots) a setting's unknowns pull: the share
            c = m.id[4:]                                              # of it still open plus its progress, as an SOV molecule's where
            return self.p.T * (1 - self.understanding.level(c) + self.understanding.progress.get(c, 0.0))   # no slot pays (no
            #   ownership slot serves a setting, so the served branch below gave it no pull at all: every untried setting bid 1.0)
        if m.id.startswith("sov:") and self.understanding and self.territory.served is not None:
            # paid by the ownership slots it serves (REORG.md step 3): a concept no slot needs pulls
            # nothing, whatever its level
            c = m.id[4:]
            pay = self.territory.served.get(c, (0.0, ()))[0]
            return self.p.T * self.understanding.needed_openness(c) * pay
        if m.id.startswith("sov:") and self.understanding:   # pull = the share of the concept still open,
            c = m.id[4:]                                      # plus its progress momentum (first the share
            return self.p.T * (1 - self.understanding.level(c) + self.understanding.progress.get(c, 0.0))
            # alone: a push 0.6 understood, its last try just contradicting its prediction, lost the top
            # to fresh gust concepts, and its investigation stopped the moment it began to pay)
        if is_own(m.id):   # an ownership slot instance pulls by its kind (REORG.md: lost > control > unclaimed)
            return self.p.T * self.territory.pull(m.id)
        if is_exp(m.id):   # an experiment's pull is its value (how open its slot, less for repeats;
            return self.p.T * m.act   # first the open site's full pull, and one repeated forever)
        filler = self.pool.get(binding[1]) if binding[0] == "partner" else None
        unfilled = [s for s in m.sites if filler is None or s not in filler.tags]
        return self.p.T * len(unfilled)

    def anti_threatened(self, comps):
        """The pushes among comps a held anti-want among comps threatens, by the test support() pushes them down with (Params.anti_wants:
        the SOV links them, by a threatening relation, to what the anti-want owns or fears). Where the forces' defense reading stands
        (anti_defense), the pushes it says lose more than waiting."""
        if not self.p.anti_wants or not self.understanding:
            return set()
        und, told = self.understanding, self.p.credulity
        defense = self.__dict__.get("anti_defense")
        out = set()
        for a in comps:
            if "anti" not in a.tags:
                continue
            if defense:
                out |= {x.id for x in comps if "invitation" in x.tags
                        and (defense.get(concept_of(x.id) or x.id.split("|")[0]) or 0) < 0}
                continue
            r = a.id[len("anti:"):]
            owned = self.__dict__.get("anti_targets") or ({c for c, o in und.owners.items() if o == r} | {r})
            kinds = self.__dict__.get("anti_threats") or ("prevents",)
            for x in comps:
                if "invitation" not in x.tags:
                    continue
                rel = und.rel.get(concept_of(x.id) or x.id.split("|")[0], {})
                if any(k in kinds and o in owned and e[0] + e[2] + told * e[1] > 0 for (k, o), e in rel.items()):
                    out.add(x.id)
        return out

    def support(self, res, comps):
        """Constraint convergence and wants' support (support_all, below), and with Params.anti_wants each held anti-want's negative
        support: on each push the SOV says prevents what the lost region owns, aversion x the anti-want's activation, at the
        scale a want's support has (w_support x T)."""
        out = self.support_all(res, comps)
        log_ = self.__dict__.get("_support_log")   # (a trace's hook, inert unless a trace sets it: each support source, as _bid_log)
        if not self.p.anti_wants or not self.understanding:
            return out
        und, told = self.understanding, self.p.credulity
        if self.p.counted_pull:   # the want's pull reads the counts (Params.counted_pull): closings pull, widenings press
            for x in comps:
                if "invitation" not in x.tags:
                    continue
                units = 0.0
                for t_ in x.tags:
                    m_ = _COUNTED.match(t_)
                    if m_:
                        n = float(m_.group(2))
                        units += (1.0 if m_.group(1) == "closing" else -1.0) * n / (n + self.p.kappa)
                if units:
                    out[x.id] = out.get(x.id, 0.0) + units * self.p.w_support * self.p.T
                    if log_ is not None:
                        log_.append((x.id, "counted_pull", "closings/widenings", units * self.p.w_support * self.p.T))
        pull = self.__dict__.get("plan_pull")   # (Params.plan_as_pull) the held want's planned step, pulled at a want's scale
        if pull and self.p.plan_as_pull:
            for x in comps:
                if "invitation" in x.tags:
                    v = pull.get(concept_of(x.id) or x.id.split("|")[0])
                    if v:
                        out[x.id] = out.get(x.id, 0.0) + v * self.p.w_support * self.p.T
                        if log_ is not None:
                            log_.append((x.id, "plan_step", "the held want's plan", v * self.p.w_support * self.p.T))
        defense = self.__dict__.get("anti_defense")   # what the forces say each push loses against waiting (SovAgent.anti_update)
        if defense and self.p.defense_still and self.p.commit_felt:   # (Params.commit_felt: a commitment feels its first step's value)
            import re as _re
            defense = dict(defense)
            for k_ in list(defense):
                if k_.startswith("commit_push:"):
                    m_ = _re.search(r"(\d{3} \S+_push:\S+)$", k_)
                    if m_ and m_.group(1) in defense:
                        defense[k_] = defense[m_.group(1)]
        if defense and self.p.defense_still:   # the register presses for what it holds, an anti-want held or not (the balance
            scale = max([a.act for a in comps if "anti" in a.tags], default=1.0)   # principle: both sides count; the held
            stake_ = {}
            if self.p.felt_znorm and self.p.felt_stake_raw:   # (Params.felt_stake_raw: the stake part set aside before the z-score, added
                raw_ = self.__dict__.get("felt_stake") or {}   #  back at its size after; a commitment's is its first step's, as its felt is)
                import re as _re2
                for k_ in defense:
                    v_ = raw_.get(k_)
                    if v_ is None and k_.startswith("commit_push:"):
                        m2_ = _re2.search(r"(\d{3} \S+_push:\S+)$", k_)
                        v_ = raw_.get(m2_.group(1)) if m2_ else None
                    if v_:
                        stake_[k_] = v_
                defense = {k_: v_ - stake_.get(k_, 0.0) for k_, v_ in defense.items()}
            if self.p.felt_znorm:   # (Params.felt_znorm: each option's felt value as its z-score among the options on offer, on the scale
                vals_ = list(defense.values())   # of the bid's other terms; the user, 2026-11-23, "why isn't there a cap on felt
                mu_ = sum(vals_) / len(vals_)    # territory?", "why didn't you suggest z-norm?" — raw, +39 against terms of 1-4)
                sd_ = (sum((v - mu_) ** 2 for v in vals_) / len(vals_)) ** 0.5
                if self.p.felt_robust:   # (Params.felt_robust: the median and the median absolute deviation, so a few catastrophic options
                    sv_ = sorted(vals_)  #  don't flatten the differences among the rest; 2026-11-23, 18...Qf6?? over e6, felt 11 against 31,
                    mid_ = len(sv_) // 2  #  z 1.19 against 1.53 with a spread of 59 set by moves losing the king, -148)
                    mu_ = sv_[mid_] if len(sv_) % 2 else (sv_[mid_ - 1] + sv_[mid_]) / 2
                    dv_ = sorted(abs(v - mu_) for v in vals_)
                    mad_ = dv_[mid_] if len(dv_) % 2 else (dv_[mid_ - 1] + dv_[mid_]) / 2
                    sd_ = 1.4826 * mad_ if mad_ > 1e-9 else sd_
                defense = {k: ((v - mu_) / sd_ if sd_ > 1e-9 else 0.0) for k, v in defense.items()}
                if stake_:
                    defense = {k: v + stake_.get(k, 0.0) for k, v in defense.items()}
            for x in comps:                                                        # anti-wants lend their heat when present)
                if "invitation" not in x.tags:
                    continue
                d = defense.get(concept_of(x.id) or x.id.split("|")[0])
                if d:
                    out[x.id] = out.get(x.id, 0.0) + d * self.p.aversion * scale * self.p.w_support * self.p.T
                    if log_ is not None:
                        log_.append((x.id, "felt_press", "the register's press",
                                     d * self.p.aversion * scale * self.p.w_support * self.p.T))
            defense = None   # (pressed once: the per-anti branch below must not press it again)
        for a in comps:
            if "anti" not in a.tags:
                continue
            if defense:   # a push losing fewer held regions than waiting is pulled toward, one losing more pushed down, by the difference
                for x in comps:
                    d = defense.get(concept_of(x.id) or x.id.split("|")[0]) if "invitation" in x.tags else None
                    if d:
                        out[x.id] = out.get(x.id, 0.0) + d * self.p.aversion * a.act * self.p.w_support * self.p.T
                        if log_ is not None:
                            log_.append((x.id, "felt_press", a.id, d * self.p.aversion * a.act * self.p.w_support * self.p.T))
                continue
            r = a.id[len("anti:"):]
            owned = self.__dict__.get("anti_targets") or ({c for c, o in und.owners.items() if o == r} | {r})   # (SovAgent.anti_update)
            kinds = self.__dict__.get("anti_threats") or ("prevents",)   # (SovAgent.anti_update: causes too for "a region I hold, <doing>",
            if self.p.anti_own_targets:   # (Params.anti_own_targets: each anti-want presses for its own lessons, held or set aside, by its
                own_ = (self.__dict__.get("anti_targets_by") or {}).get(a.id.split("|")[0])   # own targets; 2026-11-23: every anti-want
                if own_ is None:                                                              # pressed for the held one's targets, e6 at
                    continue                                                                  # 18... four times, -1.12)
                owned, kinds = own_
            for x in comps:                                               # whose target is the state it was lost in; the user, 2026-11-12)
                if "invitation" not in x.tags:
                    continue
                rel = und.rel.get(concept_of(x.id) or x.id.split("|")[0], {})
                if self.p.anti_reads_half and "|" in x.id and x.id in und.rel:   # (Params.anti_reads_half: what the half, the move in this
                    rel = {**rel, **und.rel[x.id]}                                  #  situation, is known to cause, beside its concept's)
                if self.p.commit_by_territory and x.id.startswith("commit_push:"):   # (a commitment shares what its first step, the move,
                    import re as _re                                                 #  has lived: Params.commit_by_territory)
                    m_ = _re.search(r"(\d{3} \S+_push:\S+)$", x.id.split("|")[0])
                    if m_:
                        rel = {**und.rel.get(m_.group(1), {}), **rel}
                hit_ = [o for (k, o), e in rel.items() if k in kinds and o in owned and e[0] + e[2] + told * e[1] > 0]
                if hit_:
                    # a push the SOV says prevents what was lost threatens it; one that causes it is the way back to it, not a threat (the
                    # user, 2026-11-11, "fix both": first causes counted too, and a lost prediction's anti-want pushed down the very pushes
                    # that clear the run it predicted, so the mind came not to want the clear)
                    fund_ = 1.0
                    if self.p.threat_funding:   # (Params.threat_funding: weighed by how the threatening relation is funded — lived
                        fund_ = max(e[0] + e[2] + told * e[1] for (k, o), e in rel.items()   # in full, told at credulity — not "funded
                                    if k in kinds and o in owned)                            # at all, yes or no"; the user, 2026-11-23)
                    out[x.id] = out.get(x.id, 0.0) - fund_ * self.p.aversion * a.act * self.p.w_support * self.p.T
                    if log_ is not None:
                        log_.append((x.id, "anti_threat", f"{a.id} (on {hit_[0]})",
                                     -fund_ * self.p.aversion * a.act * self.p.w_support * self.p.T))
        return out

    def support_all(self, res, comps):
        """Constraint convergence (ported from embodied/gerundelle, 2026-10-30; the user 2026-10-28: "it's noticing
        when constraints converge to a distinctive solution among the failures"; simultaneous binding). A molecule is
        supported by the constraint molecules (tagged "constraint") bound to it at once, each by its activation,
        w_support x T apiece. Recomputed every tick from the bindings of that tick, never accumulated, so it lasts
        only as long as the constraints do (the chapter 4 lock-in came from attraction that fed on itself).
          resolved    the constraints whose binding resolved onto it (argmax: each constraint picks one)
          candidates  the constraints whose open site it fills among this level's competitors (the bindings in
                      superposition, before each constraint resolves to one of them)
        None: off (Gerundelle as it was)."""
        mode = self.p.support
        if self.p.own_wants:   # a sub-want is supported by the want it serves (the user, 2026-11-07: "that doesn't support a sub-want")
            out = self.support_subwants(comps, base=self.support_unsetup(comps) if self.p.setup_support else
                                        (self._support(mode, res, comps) if mode is not None else {}))
            return {i: self.p.w_support * self.p.T * n for i, n in out.items()}
        if self.p.setup_support:   # a move not on offer supports the moves that set it up: those filling its open sites
            out = self.support_unsetup(comps) if mode is None else self.support_unsetup(comps, base=self._support(mode, res, comps))
            return {i: self.p.w_support * self.p.T * n for i, n in out.items()}
        if mode is None:
            return {}
        out = self._support(mode, res, comps)
        return {i: self.p.w_support * self.p.T * n for i, n in out.items()}

    def support_subwants(self, comps, base=None):
        """Params.own_wants: a candidate sub-want (subwant:<state>) is supported by each want among the competitors (a molecule
        tagged goal) that the mind's funded relations say the state causes: a nearer want serves the want it brings closer. Lived
        and worked out at full weight, told at credulity, imagined not at all (provenance). A state that serves no want held gets
        none. -> molecule -> support (unscaled), added to base."""
        out = dict(base or {})
        if not self.understanding:
            return out
        log_ = self.__dict__.get("_support_log")   # (the trace hook; raw amounts here, scaled w_support x T at support_all's return)
        wants = [m for m in comps if "goal" in m.tags]
        if self.p.stack_supports:   # the wants above the held sub-want: held too (Params.stack_supports)
            have = {m.id for m in wants}
            wants += [clause(g, tags=("goal",)) for g in getattr(self, "wants_above", ()) if g not in have]
        told = self.p.credulity
        for x in comps:
            if not x.id.startswith("subwant:"):
                continue
            f = x.id[len("subwant:"):]
            rel = self.understanding.rel.get(f, {})
            n = 0.0
            imagined = self.understanding.__dict__.get("imagined", {}).get(f, {}) if self.p.dreams else {}
            for g in wants:
                e = rel.get(("causes", g.id))
                if e and e[0] + e[2] + told * e[1] > 0:
                    n += g.act
                    if log_ is not None:
                        log_.append((x.id, "want_raw", g.id, g.act))
                elif ("causes", g.id) in imagined:   # Params.dreams: a cause only dreamed, believed at credulity where nothing was lived
                    n += told * g.act                # (LADDER rung 4, point 6: the sub-wants read the dream where they have no lived record)
                    if log_ is not None:
                        log_.append((x.id, "want_raw", f"{g.id} (dreamed, at credulity)", told * g.act))
            if self.p.force_support:   # each side perceived now whose force is on the wanted state's location (Params.force_support)
                loc = f.rsplit("_", 1)[0]
                for d, y in self.facts.items():
                    if ("forces", loc) in self.understanding.rel.get(d, {}):
                        n += y.act
                        if log_ is not None:
                            log_.append((x.id, "force_raw", d, y.act))
            situation = list(comps) + (list(self.facts.values()) if self.p.lived_chain else [])   # (Params.lived_chain: what is perceived)
            for y in situation:   # the situation now: what it co-occurred with when it was met (+), and when it was dropped (-)
                for sign, key in ((1.0, y.id), (-1.0, f"not:{y.id}")):
                    e = rel.get(("co_occurs", key))
                    if e and e[0] + e[2] + told * e[1] > 0:
                        n += sign * y.act
                        if log_ is not None:
                            log_.append((x.id, "context_raw", key, sign * y.act))
            if n:
                out[x.id] = out.get(x.id, 0.0) + n
        if self.p.stack_pushes and self.p.stack_supports:   # the wants on the stack support a push that brings them (Params.stack_pushes)
            above = [g for g in getattr(self, "wants_above", ())]
            for x in comps:
                if "invitation" not in x.tags:
                    continue
                rel = self.understanding.rel.get(concept_of(x.id) or x.id.split("|")[0], {})
                n = 0.0
                for g in above:
                    e = rel.get(("causes", g))
                    if e and e[0] + e[2] + told * e[1] > 0:
                        n += 1.0   # (a want on the stack is held, not in the pool: its activation is a held want's, 1)
                        if log_ is not None:
                            log_.append((x.id, "want_raw", f"{g} (on the stack)", 1.0))
                if n:
                    out[x.id] = out.get(x.id, 0.0) + n
        return out

    def support_unsetup(self, comps, base=None):
        """Params.setup_support: each move in the pool that isn't perceived as on offer, with open sites (its conditions), lends its
        activation to every competitor that fills one of them. -> molecule -> support (unscaled), added to base."""
        out = dict(base or {})
        offered = {concept_of(i) or i for i in self.perceived}
        waiting = [m for m in comps if "invitation" in m.tags and m.sites and (concept_of(m.id) or m.id) not in offered]
        if self.p.setup_for_wants and self.understanding:   # only a waiting move that brings a want held now (Params.setup_for_wants)
            held = {m.id for m in comps if "goal" in m.tags} | set(getattr(self, "wants_above", ()))
            told = self.p.credulity
            def serves(m):
                rel = self.understanding.rel.get(concept_of(m.id) or m.id, {})
                return any((e := rel.get(("causes", g))) and e[0] + e[2] + told * e[1] > 0 for g in held)
            waiting = [m for m in waiting if serves(m)]
        log_ = self.__dict__.get("_support_log")
        for x in comps:
            n = sum(m.act for m in waiting if m.id != x.id and fills(x, m))
            if n:
                out[x.id] = out.get(x.id, 0.0) + n
                if log_ is not None:
                    for m in waiting:
                        if m.id != x.id and fills(x, m):
                            log_.append((x.id, "setup_raw", m.id, m.act))
        return out

    def _support(self, mode, res, comps):
        cons = [m for m in comps if "constraint" in m.tags]
        log_ = self.__dict__.get("_support_log")
        out = {}
        if mode == "resolved":
            for m in cons:
                b = res.get(m.id)
                if b and b[0] == "partner":
                    out[b[1]] = out.get(b[1], 0.0) + 1.0
                    if log_ is not None:
                        log_.append((b[1], "constraint_raw", m.id, 1.0))
        elif mode == "candidates":
            for x in comps:
                if "constraint" in x.tags:
                    continue
                n = sum(m.act for m in cons if fills(x, m))   # each constraint by its weight (1: all alike)
                if n:
                    out[x.id] = float(n)
                    if log_ is not None:
                        for m in cons:
                            if fills(x, m):
                                log_.append((x.id, "constraint_raw", m.id, m.act))
        return out

    def imagined(self, bids):
        """Params.imagined_lane: the invitations among the competitors whose push the world did not offer this tick (a split
        push is read by its own id); empty when the lane is off."""
        if not self.p.imagined_lane:
            return set()
        return {i for i in bids if i in self.pool and "invitation" in self.pool[i].tags
                and (concept_of(i) or i) not in self.perceived}

    def forward(self, id):
        """Expected surprise reduction going forward (the user's reading, 2026-10-22): the surprise
        still attached to the thought, plus what attending to it would still teach about what
        follows it (large for a new arrival, near zero once its record is long). Replaces the
        running precision, which was credit for the past."""
        return self.S.get(id, 0.0) + 1.0 / (1 + sum(self.after.get(id, {}).values()))

    # ---- ties: expected surprise, then recency ------------------------------------------------

    def surprise(self, L, m, binding):
        """Expected surprise of a binding: what one more observation of the pair would teach."""
        if binding[0] != "partner":
            return 0.0
        return info_gain(self.exp[L].get(frozenset((m, binding[1])), PRIOR))

    def waited(self, id):
        return self.t - self.last_win.get(id, -10 ** 9)

    # ---- argmax superposition ----------------------------------------------------------------

    def level_index(self, comps):
        """Per-level indexes: molecules by tag, molecules by open site, the A most active."""
        by_tag, by_site = {}, {}
        for x in comps:
            for t in x.tags:
                by_tag.setdefault(t, []).append(x)
            for s in x.sites:
                by_site.setdefault(s, []).append(x)
        active = set()
        if self.p.A is not None:   # the A most active, and the A that have waited longest (the tie-break)
            base = [x for x in comps if not is_meta(x.id) and not is_sov(x.id) and not is_exp(x.id) and not is_own(x.id)]   # nobody's partner but their subject's
            active = {x.id for x in sorted(base, key=lambda x: (-x.act, x.id))[:self.p.A]}
            active |= {x.id for x in sorted(base, key=lambda x: (-self.waited(x.id), x.id))[:self.p.A]}
        tops = {}

        def top(t):
            """The most active carriers of a tag (all of them when A is None): the only ones
            that can be the argmax end of an edge."""
            if t not in tops:
                xs = sorted((x for x in by_tag.get(t, ()) if not is_meta(x.id)),   # aboutness is one-way: a
                            key=lambda x: (-x.act, x.id))   # meta molecule is no bond's end (SOV.Competition)
                if self.p.A is not None and len(xs) > self.p.A:   # keep ties at the cut
                    cut = xs[self.p.A - 1].act
                    xs = [x for x in xs if x.act >= cut]
                tops[t] = xs
            return tops[t]
        by_base, by_part = {}, {}   # (for the SOV molecules' candidates: each molecule by its concept, and by what it holds as a part)
        for x in comps:
            by_base.setdefault(concept_of(x.id) or x.id.split("|")[0], []).append(x)
            for q in x.parts:
                by_part.setdefault(q, []).append(x)
        # (an exact speed-up, 2026-11-13: each competitor's place in the list, and the bonds among them, once per level, for candidates();
        # first every molecule's candidates were filtered out of the whole list, and every competitor scanned for bonds, per molecule:
        # in a Warp chess dream's copy tick, ~540 competitors at level 0, candidates() was 22% of the tick, py-spy)
        pos = {x.id: k for k, x in enumerate(comps)}
        return dict(by_tag=by_tag, by_site=by_site, active=active, edge_pairs={}, top=top, by_base=by_base, by_part=by_part,
                    comps=comps, pos=pos if len(pos) == len(comps) else None, bonds=[x for x in comps if x.bond])

    def candidates(self, m, comps, ix):
        """Partners m considers: everyone when A is None; otherwise those it has history with,
        an open-site fit with, a bond to (a bond among the competitors whose other end it could
        be), plus the A most active and the A that have waited longest since a win (exact ties
        in score go to the longest wait, so the full search's choice stays among the candidates)."""
        if self.p.A is None:
            return [p for p in comps if p.id != m.id]
        keep = set(self.history.get(m.id, ())) | ix["active"]
        if self.meta and m.id in self.meta.about:
            keep.add(self.meta.about[m.id])
        if is_sov(m.id) and self.understanding:
            c = m.id[4:] if m.id.startswith("sov:") else m.id.split(":", 2)[2]
            und = self.understanding   # only molecules of its own concept, of a concept it has a touched pair with, or holding it as a part:
            cb = concept_of(c) or c.split("|")[0]   # no other can be related (Understanding.evidence's quick no; first every molecule
            if und.__dict__.get("_no_quick_no"):    # was asked, 15 million times in 80 late tetris slices). With the quick no off (a
                near = comps                        # check of it), every molecule is asked, as evidence then tests every pair
            elif self.p.kind_counts:   # (Params.kind_counts: the partners are kinds; the molecules of those kinds)
                by_kind = ix.get("by_kind")
                if by_kind is None:
                    by_kind = ix["by_kind"] = {}
                    for base, ms in ix["by_base"].items():
                        by_kind.setdefault(und.qk(base), []).extend(ms)
                near = list(ix["by_base"].get(cb, ()))
                for q in und.partners(und.qk(cb)):
                    near += by_kind.get(q, ())
                near += ix["by_part"].get(c, ())
            else:
                near = list(ix["by_base"].get(cb, ()))
                for q in und.partners(cb):
                    near += ix["by_base"].get(q, ())
                near += ix["by_part"].get(c, ())
            keep |= {x.id for x in near if not is_sov(x.id) and und.related(c, x.id)}
        for s in m.sites:                       # p fills m
            keep.update(x.id for x in ix["by_tag"].get(s, ()))
        for t in m.tags:                        # m fills p
            keep.update(x.id for x in ix["by_site"].get(t, ()))
        same = ix.get("comps") is comps   # (the index was built for this very list: its bonds and places hold)
        for x in (ix["bonds"] if same else comps):   # bonds whose ends m could be one of
            if x.bond:
                ta, tb = x.bond
                if ta in m.tags:
                    keep.update(y.id for y in ix["by_tag"].get(tb, ()))
                if tb in m.tags:
                    keep.update(y.id for y in ix["by_tag"].get(ta, ()))
        pos = ix.get("pos") if same else None
        if pos is not None:   # the kept ones in the list's own order (the same list as the filter below gives)
            return [comps[k] for k in sorted(pos[i] for i in keep if i != m.id and i in pos)]
        return [p for p in comps if p.id != m.id and p.id in keep]

    def resolve(self, m, comps, L, ix):
        """All candidate bindings of m among this level's competitors; returns the argmax."""
        options = [(0.0, ("none",))]
        if m.bond:
            ta, tb = m.bond
            for a in ix["top"](ta):
                for c in ix["top"](tb):
                    if a.id != c.id and m.id not in (a.id, c.id):
                        options.append((self.p.w_edge * a.act * c.act, ("edge", a.id, c.id)))
        for p in self.candidates(m, comps, ix):
            if is_meta(p.id) and not is_meta(m.id) and not (
                    self.p.meta_binds and any(t.startswith("loop:") and t in m.sites for t in p.tags)):
                continue   # thoughts about thinking bind to their subjects, not the other way: they do not lift a thought's bid.
                           # One exception (Params.meta_binds; the user, 2026-11-07): a looping or stuck meta molecule on the held want
                           # fills the open loop:<want> site of a push that would change something here
            if is_meta(m.id) and self.meta and self.meta.about.get(m.id) != p.id:
                continue                              # and to nothing but their subjects
            if is_sov(p.id) and not is_sov(m.id):     # SOV molecules and questions, one way too
                continue
            if is_phase(p.id) and not is_phase(m.id):  # phases too: they bind only to their anchor
                continue
            if (is_own(m.id) or is_own(p.id)) and not (   # ownership instances bind to nothing yet: their pull reaches concepts
                    self.p.ask_own_questions and (           # through `serves` (step 3). One exception (Params.ask_own_questions; the
                        (m.id.startswith("ask_push:") and p.id.startswith("own:q:") and fills(m, p))   # user, 2026-11-24, "yes, bind it"):
                        or (p.id.startswith("ask_push:") and m.id.startswith("own:q:") and fills(p, m)))):   # an ask binds to the
                continue                              # ownership question whose open site it fills, as an answer to its question
            if is_exp(p.id):                          # experiments: one way, to an instance of their
                continue                              # concept (an experiment is about it)
            if is_exp(m.id) and self.inquiry and concept_of(p.id) != self.inquiry.concept(m.id):
                continue
            if is_phase(m.id) and self.phases and self.phases.anchor(m.id) != p.id:
                continue
            if is_sov(m.id) and self.understanding and (is_sov(p.id) or not self.understanding.related(
                    m.id[4:] if m.id.startswith("sov:") else m.id.split(":", 2)[2], p.id)):
                continue                              # an SOV or question binds only to knowns its concept has evidence with
            s = p.act * self.force(L, m, p)
            for b in ix["edge_pairs"].get(frozenset((m.id, p.id)), ()):
                s += self.p.w_edge * self.pool[b].act * self.pool[b].strength
            options.append((s, ("partner", p.id)))
        # argmax; exact ties: more expected surprise, then the partner that has waited longest, then key
        best = max(round(o[0], 9) for o in options)
        tied = [o for o in options if round(o[0], 9) == best]
        if len(tied) > 1:
            tied.sort(key=lambda o: (-round(self.surprise(L, m.id, o[1]), 9),
                                     -(self.waited(o[1][1]) if o[1][0] == "partner" else 0), o[1]))
        return tied[0][1], tied[0][0]

    # ---- one tick of thinking ----------------------------------------------------------------

    def levels_of(self, comps):
        """The tournament's levels over the competitors: bindings, bids, and each track's slots, a level's winners competing at
        the next (taken out of think() so Params.imagined_tournament runs the same tournament, not a copy of it)."""
        levels = []
        # Params.setup_support: a move not on offer, open on its conditions, supports the moves that set it up and takes no slot
        # (the user); it stays among the competitors at every level, so its support reaches them at every level
        offered = {concept_of(i) or i for i in self.perceived}
        # (every move not on offer, open sites or not: one with no known conditions supports nothing, and still doesn't compete. First
        # only those with sites gave up their slots, a choice of mine with no reason given, and in rung 1g seed 3 four untried captures
        # not on offer, with no conditions known, held the thoughts' slots and the mind made no move for 900 slices)
        waiting = ([m for m in comps if "invitation" in m.tags and (concept_of(m.id) or m.id) not in offered]
                   if self.p.setup_support else [])
        if self.p.co_root_wants:   # (Params.co_root_wants: a want held always stays among the competitors at every level, taking no slot, as
            waiting += [m for m in comps if "co_root" in m.tags]   # a setup does: what binds to it at the first level binds to it at the last;
            #                                                        first the win's want, out after the first level, left the mating line
            #                                                        unbound there, 3.35 at the first level and 2.35 at the second)
        if getattr(self.p, "anti_held_levels", False):   # (Params.anti_held_levels: an anti-want held stays among the competitors at every
            waiting += [m for m in comps if "anti" in m.tags and m.id not in {w.id for w in waiting}]   # level, taking no slot, as a held want does: first
            #   it competed for a thought's slot and was cut at the first level, so it pushed a move down there and nowhere after — 6...f5,
            #   below 6...Nc6 at the first level, -2.50, won the second without it, +0.46)
        waiting_ids = {m.id for m in waiting}
        for L, k in enumerate(self.p.slots):
            edges, res, bids, scores = {}, {}, {}, {}
            ix = self.level_index(comps)
            for m in comps:
                b, s = self.resolve(m, comps, L, ix)
                res[m.id], scores[m.id] = b, s
                if b[0] == "edge":          # acting as an edge: takes no slot at this level
                    edges[m.id] = (b[1], b[2])
                    ix["edge_pairs"].setdefault(frozenset((b[1], b[2])), []).append(m.id)
            # bids after every binding is resolved (embodied, 2026-10-28: first in the same pass, so a molecule bid
            # before the molecules after it had chosen, and support could not be counted; a bid reads only its own
            # binding, so without constraint molecules nothing changes)
            if L == 0 and self.p.anti_unbinds:   # Params.anti_unbinds: a threatened push competes unbound at the first level
                for i in self.anti_threatened(comps):
                    if res.get(i, ("none",))[0] == "partner":
                        res[i], scores[i] = ("none",), 0.0
            if L == 0 and self.p.loop_unbinds:   # Params.loop_unbinds (clean code bedrock, 2026-11-16): a push the meta
                # layer sees looping competes unbound — a perceived loop forfeits its bond. Found by decomposition: the
                # standing 24.9-bid destroyer at the full hold was act 8.0 bonded to ITS OWN INVERSE (res: partner =
                # the same wheel's other turn); the oscillation pair is a bound coalition, each side inflating the
                # other. The mind already perceives these pairs (undo_loops); this lets the perception reach the bond,
                # as anti_unbinds lets a threat reach it
                looped = {i.split("|")[0] for i in self.pool if i.startswith("meta:looping:")}
                for m in comps:
                    base = m.id.split("|")[0]
                    if base in looped or f"meta:looping:{base}" in self.pool:
                        if res.get(m.id, ("none",))[0] == "partner":
                            res[m.id], scores[m.id] = ("none",), 0.0
            support = self.support(res, comps)
            for m in comps:
                b, s = res[m.id], scores[m.id]
                if b[0] == "edge" or (self.p.mute_meta and is_meta(m.id)) or m.id in waiting_ids:
                    continue
                bids[m.id] = (m.act * (1 + max(s, 0.0)) + self.tension(m, b) + self.p.w_pred * self.forward(m.id)
                              + support.get(m.id, 0.0))
                log_ = self.__dict__.get("_bid_log")   # (a trace's hook, inert unless a trace sets it: each bid's terms, by level)
                if log_ is not None:
                    log_.append((self.t, L, m.id, m.act, max(s, 0.0), self.tension(m, b), self.p.w_pred * self.forward(m.id),
                                 support.get(m.id, 0.0), bids[m.id], b))
                if self.p.catalyst and "invitation" in m.tags:   # the catalyst for more questions (the user): SovAgent.catalysis
                    q = self.__dict__.get("catalysis_now", {}).get(m.id.split("|")[0], 0)
                    bids[m.id] += self.p.T * q / (1 + q)
            eta = getattr(self, "_eta", None)
            if eta:   # Params.dirichlet: each push on offer's share of their total bid mixed with its share of the noise (AlphaZero's root)
                here = [i for i in eta if i in bids]
                tot = sum(bids[i] for i in here)
                z = sum(eta[i] for i in here)
                if tot > 0 and z > 0:
                    e = self.p.dirichlet[0]
                    for i in here:
                        bids[i] = tot * ((1 - e) * bids[i] / tot + e * eta[i] / z)
            order = lambda ids: sorted(ids, key=lambda i: (-round(bids[i], 9), -round(self.surprise(L, i, res[i]), 9),
                                                           -self.waited(i), i))
            rank = lambda i: (-round(bids[i], 9), -round(self.surprise(L, i, res[i]), 9), -self.waited(i))

            def cut(ranked, n):   # the first n; with Params.tie_superposition, and every one tied with the nth (held, not named)
                if not self.p.slot_superposition or n <= 0 or len(ranked) <= n:
                    return ranked[:n]
                last = rank(ranked[n - 1])
                return ranked[:n] + [i for i in ranked[n:] if rank(i) == last]
            imagined = self.imagined(bids)   # Params.imagined_lane: pushes not offered now, in a lane of their own
            pushes = (set() if self.p.push_slots is None else   # Params.push_slots: the pushes on offer, in a lane of their own
                      {i for i in bids if i in self.pool and "invitation" in self.pool[i].tags and i not in imagined
                       and not i.startswith(("commit_push", "ask_push"))})   # (the world's own pushes: a commitment and an ask are the
            #   mind's own acts and compete where they did; first they were in the lane too, 120 of its 150, and held its slots)
            if self.p.meta_slots is None:
                winners = cut(order([i for i in bids if not is_own(i) and i not in imagined and i not in pushes]), k)
                winners += cut(order([i for i in bids if is_own(i)]), self.p.own_slots[L])
            else:   # thoughts, thoughts about thinking, and understanding work compete in separate tracks
                own_sov = self.p.sov_slots is not None
                primary = self.phases.primaries() if self.phases else set()
                base = order([i for i in bids if not is_meta(i) and not (own_sov and is_sov(i))
                              and i not in primary and not is_exp(i) and not is_own(i) and i not in imagined and i not in pushes])
                base = cut(base, k)
                flood = sum(1 for i in base if is_phase(i))   # phase copies holding thoughts' slots
                # meta slots are for operating (the user, 2026-10-24: "capability without receptor is
                # latent"): the kinds with an operation take them first, by bid among themselves; those
                # with none (torn, surprised, wrong, resolved) still live by their predictions and fill
                # what is left, by bid. First by bid alone, and torn molecules held the meta track 276
                # ticks of 300 while a push's conflation, its boundary found, faded unoperated
                # (in acting minds so far, those with inquiry: in the designed worlds' minds it moved
                # T15, T50 and T51; REORG.md step 6, open)
                operable = lambda i: bool(self.inquiry) and i.split(":")[1] in Meta.OPERATES
                metas = (order([i for i in bids if is_meta(i) and operable(i)])
                         + order([i for i in bids if is_meta(i) and not operable(i)]))
                setting_ids = ([i for i in bids if i.startswith("sov:setting:")]
                               if getattr(self.p, "setting_slots", None) is not None else [])   # (Params.setting_slots)
                if setting_ids:
                    base = [i for i in base if i not in setting_ids]
                winners = base + cut(metas, self.p.meta_slots[L])
                if own_sov:
                    winners += cut(order([i for i in bids if is_sov(i) and i not in setting_ids]), self.p.sov_slots[L])
                if setting_ids:   # the setting SOV molecules, in their own lane
                    winners += cut(order(setting_ids), self.p.setting_slots[L])
                if primary:
                    winners += cut(order([i for i in bids if i in primary]), self.p.phase_slots[L])
                if self.inquiry:   # experiments compete for their own slots
                    winners += cut(order([i for i in bids if is_exp(i)]), self.p.exp_slots[L])
                winners += cut(order([i for i in bids if is_own(i)]), self.p.own_slots[L])   # and ownership
            if imagined:   # and what is imagined, in its own slots
                winners += cut(order(sorted(imagined)), self.p.imagined_slots[L])
            if pushes:   # and the pushes on offer, in theirs (Params.push_slots)
                winners += cut(order(sorted(pushes)), self.p.push_slots[L])
            levels.append(dict(res=res, edges=edges, bids=bids, scores=scores, winners=winners,
                               flood=flood if self.p.meta_slots is not None else 0))
            comps = sorted([self.pool[i] for i in winners] + [m for m in waiting if m.id not in winners],
                           key=lambda m: (m.bond is None, m.id))

        return levels

    def imagined_winners(self, pool, perceived):
        """The top-level winners of imagined_levels (below)."""
        levels = self.imagined_levels(pool, perceived)
        return levels[-1]["winners"] if levels else []

    def imagined_levels(self, pool, perceived):
        """Params.imagined_tournament: the top-level winners of this mind's tournament (levels_of, as think() runs it) over an
        imagined pool, with what is perceived there. Nothing is formed, learned or kept (the firewall): the mind's pool and
        what it perceives are put back. The tournament reads two things of the present situation, and both are given here:
        the pool (the imagined position's moves, each read as the half of its splits the imagined facts select, by the
        caller) and the perceived set (which moves are offered there, for Params.imagined_lane). Meta.reread is not run:
        it picks split halves by the present facts, which the caller has already done for the imagined ones."""
        saved = self.pool, self.perceived
        self.pool, self.perceived = pool, perceived
        # what the SOV says relates two molecules (Understanding.related) reads only the mind's records and the molecules'
        # ids and parts, none of which an imagined tournament changes: remembered across this slice's imagined tournaments,
        # and read afresh whenever the slice, the SOV's log or the meta layer has moved on (the same answers, computed once)
        stamp = (self.t, len(self.understanding.log) if self.understanding else 0, self.meta.version if self.meta else 0)
        if getattr(self, "_related_stamp", None) != stamp:
            self._related_stamp, self._related_kept = stamp, {}
        self._related_memo = self._related_kept
        try:
            return self.levels_of(sorted(pool.values(), key=lambda m: (m.bond is None, m.id)))
        finally:
            self.pool, self.perceived = saved
            self._related_memo = None

    def think(self):
        if self.meta:
            self.meta.reread()
        comps = sorted(self.pool.values(), key=lambda m: (m.bond is None, m.id))  # bonds first
        self._eta = None
        if self.p.dirichlet is not None:   # the root's noise, drawn once for this tick over the pushes on offer (Params.dirichlet)
            offered = {concept_of(i) or i for i in self.perceived}
            roots = sorted({m.id for m in comps if "invitation" in m.tags and (concept_of(m.id) or m.id.split("|")[0]) in offered})
            if len(roots) > 1:
                rng = self.__dict__.setdefault("_noise_rng", random.Random(0))
                g = [rng.gammavariate(self.p.dirichlet[1], 1.0) for _ in roots]
                tot = sum(g) or 1.0
                self._eta = {i: x / tot for i, x in zip(roots, g)}
        stamp = (self.t, len(self.understanding.log) if self.understanding else 0, self.meta.version if self.meta else 0)
        if getattr(self, "_related_stamp", None) != stamp:   # what the SOV says relates two molecules, remembered while the tournament runs
            self._related_stamp, self._related_kept = stamp, {}   # (as imagined_levels does: nothing it reads changes meanwhile; first
        self._related_memo = self._related_kept                  # asked afresh each time, 1.9 million times in 400 tetris slices)
        try:
            levels = self.levels_of(comps)
        finally:
            eta, self._eta = self._eta, None
            self._related_memo = None
        rec = dict(levels=levels, pairs=[], formed=[], filled=[], removed=[])
        reached = {}
        for L, lv in enumerate(levels):
            win = set(lv["winners"])
            for i in win:
                reached[i] = L
            seen = set()
            for i in lv["winners"]:
                b = lv["res"][i]
                if b[0] == "partner" and b[1] in win:
                    pair = frozenset((i, b[1]))
                    if pair not in seen:
                        seen.add(pair)
                        rec["pairs"].append((L, pair))
            # composites: a bond acting as an edge between two winners bound to each other
            for bid_, (x, y) in lv["edges"].items():
                if x in win and y in win and (lv["res"][x] == ("partner", y) or lv["res"][y] == ("partner", x)):
                    rec["formed"].append((L, x, y, bid_))
            # open sites filled by a winner the open molecule resolved to
            for i in lv["winners"]:
                m, b = self.pool[i], lv["res"][i]
                if m.sites and b[0] == "partner" and b[1] in win:
                    filler = self.pool[b[1]]
                    done = tuple(s for s in m.sites if s in filler.tags)
                    if done:
                        rec["filled"].append((i, b[1]))
        rec["reached"] = reached
        rec["boredom"], rec["novelty_share"] = self.readouts(levels[0])
        self.prev = set(reached)
        self.prev_tags = frozenset().union(*(self.pool[i].tags for i in reached), *(m.tags for m in self.facts.values()))
        for i in reached:
            self.last_win[i] = self.t
        for i in self.pool:
            self.streak[i] = self.streak.get(i, 0) + 1 if i in reached else 0
            s = self.S.get(i, 0.0)
            self.flat_for[i] = self.flat_for.get(i, 0) + 1 if abs(s - self.S_prev.get(i, s)) < self.p.flat else 0
            self.S_prev[i] = s
        self.t += 1

        for i, L in reached.items():
            self.pool[i].last_level = L
        if not self.p.surprise_gated:   # (gated: counted in learn, by the surprise the win came with)
            for i in levels[-1]["winners"]:
                self.top_wins[i] = self.top_wins.get(i, 0) + 1
        for i, f in rec["filled"]:
            m = self.pool[i]
            if "constraint" in m.tags:   # a constraint stands: every attempt is held against it, so meeting it once
                continue                 # does not close it (embodied; first its site was filled on the first tick
                                         # and it bound to nothing after)
            m.sites = tuple(s for s in m.sites if s not in self.pool[f].tags)
            self.fillers.setdefault(i, set()).add(f)

        new = []
        for L, x, y, b in rec["formed"]:
            key = tuple(sorted((x, y))) + (b,)
            cid = self.names.get(key, f"[{key[0]}+{key[1]}|{b}]")
            parts = (x, y, b)
            act = max(self.pool[x].act, self.pool[y].act)
            c = 1 + max(self.pool[j].c for j in parts)
            new.append(Molecule(cid, frozenset(), parts=parts, act=act, c=c, last_level=L))

        blocked, holes = self.blocked(rec)
        rec["closed"], rec["reopened"], rec["parked"], rec["settled"] = [], [], [], []
        if self.p.closure:
            self.close(rec, blocked)
        if self.p.closure and self.p.dwell:
            self.settled(rec, blocked)
        if self.p.park_after:
            self.park(rec, blocked)

        # half-life: only molecules that won no slot this tick decay
        for m in self.pool.values():
            if m.id not in reached:
                m.act *= 0.5 ** (1 / self.half_life(m, blocked.get(m.id, 0.0)))
        for i in self.S:
            self.S[i] *= self.p.s_keep
        for m in new:
            if m.id in self.pool:
                self.pool[m.id].act = max(self.pool[m.id].act, m.act)
                self.pool[m.id].last_level = max(self.pool[m.id].last_level, m.last_level)
            elif all(j in self.pool for j in m.parts):
                self.pool[m.id] = m
        self.hole = {i: h for i, h in holes.items() if i in self.pool}
        self.reopen(rec, holes)
        rec["blocked"] = blocked
        self._sweep(rec)
        if self.p.self_feed:   # the pool feeds itself: next tick's percepts include its own output
            gen = [i for i in levels[-1]["winners"] if i in self.pool and self.pool[i].parts]
            gen += [i for i, why in rec["reopened"] if why == "parked" and i in self.pool]
            self.pending = [replace(self.pool[i]) for i in dict.fromkeys(gen)]
        rec["generated"] = [m.id for m in self.pending]
        rec["meta"], rec["ops"], rec["questions"] = [], [], []
        if self.meta:
            self.meta.observe(rec)
        if self.understanding:
            self.understanding.observe(rec)
        rec["phases"] = []
        self.territory._memo = {}   # the open slots read once for what follows (phases, inquiry, the territory's own observe): none of
        try:                        # them changes a region (first read afresh at every call: 19% of a late tetris slice)
            if self.phases:
                self.phases.observe(rec)
            rec["experiments"] = []
            if self.inquiry:
                self.inquiry.observe(rec)
            self.territory.observe(rec)
        finally:
            self.territory._memo = None
        return rec

    def runner_up(self, m, comps, L):
        """The two best learned pulls on m among comps at level L (for "torn"): only partners it has an
        experience record with count, so two untried partners tied on novelty are not a dilemma."""
        ix = self.level_index(comps)
        scores = sorted((p.act * self.force(L, m, p) for p in self.candidates(m, comps, ix)
                         if frozenset((m.id, p.id)) in self.exp[L] and not is_meta(p.id)), reverse=True) + [0.0, 0.0]
        return scores[0], scores[1]

    def readouts(self, lv0):
        """Boredom: mean surprise of the winners. Novelty share: how much of the winners' chosen
        bindings comes from novelty rather than experience or fit."""
        win = [i for i in lv0["winners"] if not is_own(i)]   # the ownership instances carry no surprise
        # of their own (first counted: the mean fell, and the pool read bored)
        boredom = sum(self.S.get(i, 0.0) for i in win) / len(win) if win else 0.0
        shares = []
        for i in win:
            b = lv0["res"][i]
            if b[0] != "partner" or b[1] not in self.pool:
                continue
            m, q = self.pool[i], self.pool[b[1]]
            a = self.exp[0].get(frozenset((i, q.id)), PRIOR)
            nov = self.p.n * info_gain(a) / IG0
            rest = max(self.mu(0, i, q.id), 0.0) + (self.p.T if fills(m, q) or fills(q, m) else 0.0)
            if nov + rest > 0:
                shares.append(nov / (nov + rest))
        return boredom, (sum(shares) / len(shares) if shares else 0.0)

    # ---- the five modulators -----------------------------------------------------------------

    def half_life(self, m, blocked):
        p = self.p
        h = p.h0 * (1 + 0.5 * max(m.last_level, 0)) * (1 + 0.5 * m.c)
        h *= 1 + p.a_success * math.log1p(self.top_wins.get(m.id, 0))   # success
        h *= 1 + p.a_surprise * self.S.get(m.id, 0.0)                     # surprise
        h *= 1 + p.a_novelty * self.novelty(m)                            # novelty
        h *= 1 + p.a_blocked * blocked                                    # blocked momentum
        return h

    @staticmethod
    def signature(m):
        return (m.tags - {m.id}) | set(m.sites) | set(m.parts)

    def novelty(self, m):
        """1 minus the highest Jaccard similarity of its structure to any other configuration.
        Only configurations sharing an element can have a similarity above 0, so they are found
        through an index of signatures by element, rebuilt once per tick."""
        if self._sig_t != self.t:
            self._sigs, self._by_elem, self._sig_n = {}, {}, {}
            for x in list(self.pool.values()) + [b["mol"] for i, b in self.boxes.items() if i not in self.pool]:
                self._sigs[x.id] = sig = self.signature(x)
                self._sig_n[sig] = self._sig_n.get(sig, 0) + 1
                for e in sig:
                    self._by_elem.setdefault(e, set()).add(x.id)
            self._sig_t = self.t
        sig = self._sigs.get(m.id)
        if sig is None:
            sig = self.signature(m)
        others = len(self._sigs) - (m.id in self._sigs)
        if others == 0:
            return 1.0
        if not sig:   # an empty signature only ties with another empty one
            return 0.0 if any(not s for i, s in self._sigs.items() if i != m.id) else 1.0
        # another with this very signature: similarity 1, novelty 0, with no scan (pushes on one piece share a signature, and
        # each compared itself with every push in the pool, every tick: a long chess run's cost grew with the pool's square)
        if self._sig_n.get(sig, 0) - (self._sigs.get(m.id) == sig) > 0:
            return 0.0
        near = set().union(*(self._by_elem.get(e, set()) for e in sig)) - {m.id}
        best = 0.0
        for i in near:
            o = self._sigs[i]
            best = max(best, len(sig & o) / len(sig | o))
        return 1.0 - best

    def blocked(self, rec):
        """Directional energy that hits resistance, and the hole it points at.

        Direction comes from an unfilled site (tension T) or from learned attraction (mu > 0)
        toward a partner the bond could not form with this tick: the partner is absent, or the
        molecule resolved to it but they did not win together. Choosing another partner by argmax
        is not resistance.
        """
        bonded = {pair for _, pair in rec["pairs"]}
        res0 = rec["levels"][0]["res"]
        by_mol = {}
        for recs in self.exp:
            for pair, a in recs.items():
                mu = (a[0] - a[2]) / sum(a)
                if mu > 0:
                    for i in pair:
                        q = next(iter(pair - {i}))
                        if q in self.pool and self.pool[q].bond:
                            continue   # a pull toward a recognition is not a thought reaching for a partner
                        by_mol.setdefault(i, []).append((mu, pair))
        blocked, holes = {}, {}
        for m in self.pool.values():
            b, hole = 0.0, None
            if is_meta(m.id) or is_own(m.id):   # a meta molecule lives by its prediction, an ownership
                continue                          # instance by the territory register: not by momentum
            sites_ = [x for x in m.sites if not x.startswith("loop:")] if self.p.loop_site_not_blocked else m.sites
            if sites_:   # (Params.loop_site_not_blocked: a loop's site on a push is the loop reaching for it, not the push reaching)
                b, hole = self.p.T * len(sites_), ("site", sites_[0])
            for mu, pair in by_mol.get(m.id, ()):
                q = next(iter(pair - {m.id}))
                if is_meta(q):   # a thought is not blocked because a thought about it left
                    continue
                resolved = q in self.boxes and q not in self.pool and \
                    any(k <= m.tags for k in self.boxes[q]["keys"])
                resisted = (q not in self.pool and not resolved) or \
                    (res0.get(m.id) == ("partner", q) and pair not in bonded)
                if mu > b and resisted:
                    b, hole = mu, ("partner", q)
            if b > 0:
                blocked[m.id], holes[m.id] = b, hole
        return blocked, holes

    # ---- storage: boxes, keys as sites, warmth ------------------------------------------------
    #
    # A box is a closed thought out of the pool. Its keys are sites: each key is a set of tags, and
    # a winner (or two winners bound together) fills it if it carries all of them. Each key has a
    # warmth that halves every h_site ticks it goes unfilled; below `cold` it is no longer checked.

    @staticmethod
    def as_key(k):
        return frozenset((k,)) if isinstance(k, str) else frozenset(k)

    def new_box(self, m, keys=(), told=False, parked=False, sites=(), needs=(), predicts=None,
                rationalized=False, warmth=None):
        keys = [self.as_key(k) for k in keys]
        last = {}
        for k in keys:
            w = (warmth or {}).get(k, 1.0)
            last[k] = self.t - self.p.h_site * math.log2(1 / w) if w > 0 else -math.inf
        b = dict(mol=replace(m, sites=()), keys=last, told=told, parked=parked, sites=tuple(sites),
                 needs=tuple(needs), predicts=predicts, rationalized=rationalized, seen={},
                 last_resonant=self.t if not parked else -math.inf)
        self.boxes[m.id] = b
        for k in keys:
            self.index.setdefault(min(k), set()).add(m.id)
        for t in m.tags:
            self.mol_index.setdefault(t, set()).add(m.id)
        return b

    def warm(self, b, k):
        return 0.5 ** ((self.t - b["keys"][k]) / self.p.h_site) >= self.p.cold

    def box(self, m, keys, warmth=None, predicts=None):
        """Put a closed thought straight into storage (for scenarios)."""
        b = self.new_box(m, keys, warmth={self.as_key(k): w for k, w in (warmth or {}).items()}, predicts=predicts)
        b["last_resonant"] = -math.inf
        return b

    def tell(self, m, needs=(), predicts=None):
        """A told clause: a box that arrives already closed, with no keys of the person's own."""
        return self.new_box(m, (), told=True, needs=needs, predicts=predicts)

    def experience(self, m, needs):
        """Something happens to the person (sec. 5d). New: it arrives told and is decomposed at once,
        open on its needs. Boxed but rationalized (closed on a bad key, never understood), or its
        needs never filled (no keys of its own, e.g. the pool was cleared while it was open): it
        re-opens on its sites or needs, the question is back. A thought with open needs does not
        settle (the user, 2026-10-22). Understood or settled: perceived as usual."""
        b = self.boxes.get(m.id)
        if m.id in self.pool:
            self.present(m)
        elif b is None:
            self.tell(m, needs=needs)
            self.decompose(m.id)
        elif b.get("rationalized") or (b["needs"] and not b["keys"]):
            self.pool[m.id] = replace(b["mol"], sites=b["sites"] or b["needs"], act=1.0)
            b["rationalized"] = False
        else:
            self.present(m)

    def decompose(self, id):
        """Open a box as a molecule whose open sites are what it would have to be bonded from."""
        b = self.boxes[id]
        self.pool[id] = replace(b["mol"], sites=b["needs"] or b["sites"], act=1.0)
        b["told"] = False

    def park(self, rec, blocked):
        """A thought blocked with too many holes for too long is boxed on its questions: its keys
        are its open sites, and the pool is free again."""
        for i in list(self.pool):
            m = self.pool[i]
            if len(m.sites) >= self.p.park_holes and blocked.get(i, 0.0) > 0:
                self.blocked_for[i] = self.blocked_for.get(i, 0) + 1
            else:
                self.blocked_for[i] = 0
            if self.blocked_for[i] >= self.p.park_after:
                self.new_box(m, m.sites, parked=True, sites=m.sites)
                del self.pool[i]
                self.blocked_for[i] = 0
                rec["parked"].append(i)

    def close(self, rec, blocked):
        """A thought whose opening (last tick's hole) is resolved while it holds a slot
        crystallizes into a box, keyed by what resolved it, and leaves the tournament.

        Rationalization: an open thought bound to a co-winning partner that does not fit, with a
        binding score of at least `rationalize`, closes anyway, keyed by that partner."""
        bonded = {pair for _, pair in rec["pairs"]}
        sc0, res0 = rec["levels"][0]["scores"], rec["levels"][0]["res"]
        filled_by = {}
        for j, f in rec["filled"]:
            filled_by.setdefault(j, set()).add(f)
        for i, hole in list(self.hole.items()):
            if i not in self.pool or i not in rec["reached"]:
                continue
            m = self.pool[i]
            rational = False
            if blocked.get(i, 0.0) > 0:
                b = res0.get(i, ("none",))
                # a partner that filled one of its sites this tick is a fit, not a rationalization
                fit = b[0] == "partner" and b[1] in self.pool and \
                    (b[1] in filled_by.get(i, ()) or fills(self.pool[b[1]], m))
                if not (self.p.rationalize is not None and m.sites and b[0] == "partner"
                        and b[1] in self.pool   # the partner may have closed earlier this tick
                        and not is_meta(b[1])   # a thought about the question is not an answer to it
                        and not is_sov(i) and not is_sov(b[1]) and not is_phase(i) and not is_phase(b[1])
                        and (self.understanding is None or self.understanding.level(concept_of(b[1]) or b[1]) >= 0.5)
                        and frozenset((i, b[1])) in bonded and not fit
                        and sc0.get(i, 0.0) >= self.p.rationalize):
                    continue
                rational = True
            keys = {q for _, pair in rec["pairs"] if i in pair for q in pair - {i} if not is_meta(q) and not is_sov(q) and not is_phase(q)}   # a thought about X is not what resolved X
            keys |= {f for j, f in rec["filled"] if j == i} | self.fillers.pop(i, set())
            if hole[0] == "partner":
                keys.add(hole[1])
            old = self.boxes.get(i, {})
            self.new_box(m, keys or {i}, sites=m.sites if rational else (), rationalized=rational,
                         predicts=old.get("predicts"), needs=old.get("needs", ()))
            del self.pool[i]
            rec["closed"].append((i, "rationalized") if rational else i)

    def settled(self, rec, blocked):
        """A thought with no hole that keeps winning on past precision is finished: once it has won
        `dwell` ticks running with its precision flat (nothing left to learn from what follows
        it), it precipitates into a box keyed by what it was winning with, and leaves the pool.
        Perceived again, it stays there; a hole, recognition or contradiction brings it back."""
        for i in list(self.pool):
            m = self.pool[i]
            if m.sites or i in blocked or i not in rec["reached"] or self.streak.get(i, 0) < self.p.dwell:
                continue
            if is_meta(i) or is_phase(i) or (self.meta and self.meta.split_record(i)):   # metas live by prediction;
                continue                                                   # a split record has more to learn
            if self.p.want_site and "goal" in m.tags:   # a want still held isn't a finished thought (the user, 2026-11-06)
                continue
            if self.p.want_holds_pushes and "invitation" in m.tags and any("goal" in x.tags for x in self.pool.values()):
                continue   # a want held and unmet (its molecule leaves the pool once had): no push settles while it is, as any might
                           # serve it (the user, 2026-11-07; first all 31 of a maze mind's pushes settled, and it walked into a wall
                           # 74 times a run with nothing left to choose)
            if self.p.want_site and "invitation" in m.tags and self.understanding and not any(
                    r == "causes" and f[0] > 0 for (r, _), f in self.understanding.rel.get(concept_of(i) or i, {}).items()):
                continue   # a move never tried: what follows it is what isn't known yet, so it isn't finished (the user, 2026-11-06;
                           # what a move causes is written as lived only when it is tried and watched, SovAgent.watch)
            if self.pi_delta.get(i, math.inf) >= self.p.flat:   # its precision is still moving
                continue
            keys = {q for _, pair in rec["pairs"] if i in pair for q in pair - {i} if not is_meta(q) and not is_sov(q) and not is_phase(q)}   # a thought about X is not what resolved X
            self.new_box(m, keys or {i})["settled"] = True
            del self.pool[i]
            rec["settled"].append(i)

    def bring_back(self, rec, i, act, why, sites=()):
        b = self.boxes[i]
        self.pool[i] = replace(b["mol"], act=act, sites=sites)
        if sites:   # back with its holes open: it has a hole now, so filling them can close it
            self.hole[i] = ("site", sites[0])
        rec["reopened"].append((i, why))

    def reopen(self, rec, holes):
        """Boxes re-open through recognition. Ordinary boxes: at least `resonance` of their keys
        filled by this tick's winners, after having gone out of resonance since closing. Parked
        boxes: keys accumulate over time; when enough have been filled, the box re-opens with its
        sites open and the clauses that filled them come back with it. Told boxes have no keys.
        A blocked thought's hole also searches the boxes (through warm keys only)."""
        reached = [i for i in rec["reached"] if i in self.pool]
        fills_ = [(self.pool[i].tags, (i,)) for i in reached]
        # a settled thought perceived again stays in storage but is recognized: it fills keys too
        fills_ += [(self.boxes[i]["mol"].tags, (i,)) for i in self.perceived
                   if i in self.boxes and self.boxes[i].get("settled") and i not in self.pool]
        fills_ += [(self.pool[a].tags | self.pool[b].tags, (a, b)) for _, pair in rec["pairs"]
                   for a, b in [tuple(pair)] if a in self.pool and b in self.pool]
        cand = set()
        for tags, _ in fills_:
            for t in tags:
                cand |= self.index.get(t, set())
        for i in sorted(cand):
            b = self.boxes.get(i)
            if b is None or i in self.pool or not b["keys"]:
                continue
            hit = {}
            for k in b["keys"]:
                if not self.warm(b, k):
                    continue
                for tags, who in fills_:
                    if k <= tags:
                        hit[k] = who
                        break
            for k in hit:
                b["keys"][k] = self.t
            if b["parked"]:
                for k, who in hit.items():
                    b["seen"][k] = [replace(self.pool[w] if w in self.pool else self.boxes[w]["mol"]) for w in who]
                if len(b["seen"]) / len(b["keys"]) >= self.p.resonance:
                    self.bring_back(rec, i, 1.0, "parked", sites=b["sites"])
                    for ms in b["seen"].values():
                        for f in ms:
                            self.present(f)
                    b["seen"] = {}
                continue
            r = len(hit) / len(b["keys"])
            if r >= self.p.resonance:
                if b["last_resonant"] < self.t - 1:
                    self.bring_back(rec, i, r, "resonance")
                b["last_resonant"] = self.t
        for i, (kind, target) in holes.items():
            if kind == "partner":
                found = {target} if target in self.boxes else set()
            else:
                found = set(self.mol_index.get(target, set()))
            for j in sorted(found):
                b = self.boxes[j]
                if j in self.pool or b["told"] or not any(self.warm(b, k) for k in b["keys"]):
                    continue
                self.bring_back(rec, j, 1.0, f"hole of {i}")

    def contradict(self, ids):
        """The world opening a box from outside: a box predicts `expect` whenever its `when` tags
        were among last tick's winners. If the world answers and `expect` is not in it, the box
        re-opens with its holes (original sites, or what it would need) and full surprise."""
        for i, b in self.boxes.items():
            pr = b["predicts"]
            if not pr or i in self.pool:
                continue
            when, expect = pr
            if frozenset(when) <= self.prev_tags and expect not in ids:
                self.pool[i] = replace(b["mol"], act=1.0, sites=b["sites"] or b["needs"])
                b["told"] = False
                u = self.understanding.level(concept_of(i) or i) if self.understanding else 1.0
                self.S[i] = 0.5 + 0.5 * u
                self.contradicted.append(i)

    # ---- conversation ----------------------------------------------------------------------------

    def say(self, id, show_keys=True):
        """What passes is the clause; showing your work hands over the keys too."""
        b = self.boxes[id]
        keys = sorted(t for k in b["keys"] for t in k) if show_keys and not b["told"] else None
        return replace(b["mol"]), keys

    def hear(self, m, keys=None):
        """With keys visible, the clause enters the pool open on them, to be bonded; without, it is
        stored as a told box."""
        if keys:
            if self.meta:
                m = self.meta.distinguish(m)
            self.pool[m.id] = replace(m, sites=tuple(keys), act=1.0)
            if self.understanding and concept_of(m.id):
                for k in keys:
                    self.understanding.add(concept_of(m.id), "co_occurs", k, "told")
        else:
            self.tell(m)

    def _sweep(self, rec):
        for i in [i for i, m in self.pool.items() if m.act < self.p.floor]:
            rec["removed"].append(i)
            del self.pool[i]
        changed = True
        held = {m.id for m in self.facts.values()}
        while changed:   # composites come apart when a part is gone (in storage or the facts register is not gone)
            changed = False
            for i in [i for i, m in self.pool.items()
                      if m.parts and any(j not in self.pool and j not in self.boxes and j not in held for j in m.parts)]:
                rec["removed"].append(i)
                del self.pool[i]
                changed = True

    def learn(self, rec, outcome):
        """outcome > 0 good, 0 neutral, < 0 bad. Credits every pair bound and co-winning at a level.

        Adding a Dirichlet count moves the pair's predicted outcome by its prediction error / (total + 1).
        """
        k = 0 if outcome > 0 else (2 if outcome < 0 else 1)
        o = (outcome > 0) - (outcome < 0)
        surprised = {}
        for L, pair in rec["pairs"]:
            a, b = tuple(pair)
            err = abs(o - self.mu(L, a, b)) / 2   # surprise of what it generated
            for i in (a, b):
                self.S[i] = max(self.S.get(i, 0.0), err)
                surprised[i] = max(surprised.get(i, 0.0), err)
            r_ = self.record(L, a, b)
            r_[k] += err if self.p.surprise_gated else 1   # gated: no surprise, no reinforcement (the user)
            if L == 0 and self.understanding is not None and sum(r_) - sum(PRIOR) >= 2:
                self.understanding.touch(a, b)
        if self.p.surprise_gated and rec.get("levels"):   # a top-level win counts by the surprise it came with
            for i in rec["levels"][-1]["winners"]:
                self.top_wins[i] = self.top_wins.get(i, 0) + surprised.get(i, 0.0)
        if self.meta:
            self.meta.outcome(rec, outcome)
        if self.phases:
            self.phases.last_outcome = outcome

    def spend(self):
        """A thought spends mental energy (Params.mental_energy; nothing when off)."""
        if self.p.mental_energy is not None:
            self.energy = max(0.0, getattr(self, "energy", 1.0) - self.p.mental_energy)

    def tick(self, inputs=(), outcome=0, seen=()):
        """Mind alone, no world: present inputs (and its own output from last tick), think, learn. seen: molecules
        perceived but not presented (Params.news_in_structure: news reaches the structure, not the tournament)."""
        world = [m.id for m in inputs] + [m.id for m in seen]
        self.held_wants = {m.id for m in inputs if "goal" in m.tags} - {m.id for m in seen}   # (Params.wants_not_arrivals)
        if self.p.mental_energy is not None:   # mental energy recovers by time alone (the user)
            self.energy = 1.0 - (1.0 - getattr(self, "energy", 1.0)) * 0.5 ** (1.0 / self.p.rest)
        inputs = list(inputs) + self.pending
        self.pending = []
        self.perceive([m.id for m in inputs] + [m.id for m in seen])
        if world:
            self.contradict(world)
        for m in inputs:
            self.present(m)
        rec = self.think()
        self.learn(rec, outcome)
        return rec

    def top(self, rec):
        return rec["levels"][-1]["winners"]


def is_meta(id):
    return id.startswith("meta:")


def is_sov(id):
    return id.startswith("sov:") or id.startswith("q:")


def is_phase(id):
    return id.startswith("phase:")


def is_exp(id):
    return id.startswith("exp:")


def is_own(id):
    """The ownership SOV's slot instances and their questions (REORG.md): own:<kind>:<region>,
    own:q:<kind>:<region>."""
    return id.startswith("own:")


def poisson_cdf(k, lam):
    """P(X <= k) for X ~ Poisson(lam), summed in log space (no overflow for large lam or k)."""
    if lam <= 0:
        return 1.0
    logs = [-lam + j * math.log(lam) - math.lgamma(j + 1) for j in range(k + 1)]
    top = max(logs)
    return min(1.0, math.exp(top) * sum(math.exp(x - top) for x in logs))


@lru_cache(maxsize=None)   # a pure function of the id, called tens of millions of times in a long chess run
def concept_of(id):
    """The concept a clause is an instance of: the clause itself, or the parent of a split half.
    SOV molecules, questions, meta molecules, bonds and composites are not instances."""
    if is_meta(id) or is_sov(id) or is_phase(id) or is_exp(id) or is_own(id) or id.startswith("[") or "~" in id:
        return None
    return id.split("|")[0]


class Meta:
    """The meta layer: processing states become molecules (ABI's meta-receptors; SOV's Quote; the
    reflection tower's first rung), coupled to the rest only through the pool (the federation law).

    Each meta molecule is formed from the base event stream, is about one subject (a molecule, or
    the pool), and carries a prediction about the base's dynamics. It earns its existence by that
    prediction (the mirror trap: a meta level funded by copying the base is rent without yield):
    confirmed within `meta_horizon` ticks, it is refreshed and predicts again; refuted, it is
    dropped. An operation on its subject fires only when the meta molecule wins a top slot
    (capability without receptor is latent).

    kind         formed when                                predicts                          operation
    stuck        subject blocked 3 ticks running            still open at the deadline         park it
    looping      blocked and at the top 3 of the last 5     at the top again                   park it
    wrong        a box of the subject was contradicted      not re-closed on the same keys     -
    torn         its top binding nearly tied (within 5%)    its top binding flips              -
    surprised    surprise >= 0.8 while it holds a slot      another event involving it         -
    resolved     it closed                                  not re-opened                      -
    bored        mean surprise of winners < 0.05, 5 ticks   no events                          novelty doubled 5 ticks
    conflated    its outcomes bimodal (good and bad both    a boundary splits it into two      differentiate it
                 >= 2, the minority >= 25%)                  predictable halves
    distinction  both halves of a split unimodal (>= 80%)   they stay unimodal                 the conflation is closed
    same         both halves' good rates within 0.15        they stay matched                  unify the halves
    """
    KINDS = ("stuck", "looping", "wrong", "torn", "surprised", "resolved", "bored",
             "conflated", "distinction", "same")
    OPERATES = ("stuck", "looping", "bored", "conflated", "distinction", "same")   # the kinds with an operation

    def __init__(self, mind):
        self.mind = mind
        self.about = {}       # meta id -> subject id
        self.watch = {}       # meta id -> (kind, subject, deadline, state)
        self.earned = {}      # meta id -> [confirmed, refuted]
        self.stuck = {}       # molecule -> consecutive blocked ticks
        self.tops = []        # top winners of recent ticks
        self.flat = 0         # consecutive ticks with flat surprise
        self.seen_contra = 0  # how much of mind.contradicted has been read
        self.events = []      # (tick, subject) of base events, for the predictions
        self.outcomes = {}    # molecule -> [(tick, context tags, +1/-1)]
        self.splits = {}      # parent -> dict(tag, yes, no, t, parent molecule)
        self.parent = {}      # child -> parent
        self.log = []         # (tick, what, meta id): formed, confirmed, refuted, op
        self.no_boundary = {}  # molecule -> its outcome count when a conflation search last found no boundary
        self.unexplained = set()   # concepts conflated with no boundary in the situation (a hidden cause?)
        self.version = 0      # changes whenever modes or splits do (what reads them may keep its answer until then)
        self.modes = {}       # molecule -> [(tick, context tags, mode)]: outcomes that are not good or bad
        # but one of several kinds (what an action did, 2026-10-23); conflation is two kinds both likely

    # ---- forming ------------------------------------------------------------------------------

    def depth(self, id):
        return id.count("meta:")

    def about_pair(self, a, b):
        return self.about.get(a) == b or self.about.get(b) == a

    def emit(self, kind, subject, rec, state=None):
        if self.depth(subject) >= self.mind.p.meta_depth or kind in self.mind.p.meta_off:
            return
        mid = f"meta:{kind}:{subject}"
        if mid in self.watch:   # already standing: it lives by its prediction, not by being re-seen
            return
        tags = ("meta", kind, f"about:{subject}")
        if self.mind.p.meta_binds and kind in ("looping", "stuck"):   # what the pushes that would change something bind to
            tags += (f"loop:{subject}",)
        self.mind.present(clause(mid, tags=tags))
        self.about[mid] = subject
        self.watch[mid] = (kind, subject, self.mind.t + self.mind.p.meta_horizon, state)
        self.earned.setdefault(mid, [0, 0])
        self.log.append((self.mind.t, "formed", mid))
        rec["meta"].append(mid)

    def observe(self, rec):
        """After a tick: fire the operations whose meta molecules won the top, score predictions,
        then form new meta molecules from this tick's events."""
        mind = self.mind
        top = rec["levels"][-1]["winners"]
        for mid in [i for i in top if is_meta(i) and i in self.watch]:
            self.operate(mid, rec)
        for i in {c if isinstance(c, str) else c[0] for c in rec["closed"]} | {i for i, _ in rec["reopened"]} \
                | {i for i, _ in rec["filled"]}:
            self.events.append((mind.t, i))
        self.check(rec)
        blocked = rec["blocked"]
        self.tops = (self.tops + [set(top)])[-5:]
        free_ = mind.__dict__.get("free_to_act", True) if mind.p.loops_when_free else True   # (Params.loops_when_free)
        if mind.p.loops_when_free and free_:
            self.tops_free = (self.__dict__.get("tops_free", []) + [set(top)])[-5:]
        for i in list(mind.pool):
            # these live by their own registers, not by momentum: SOV molecules and phases; experiments
            # (pursued through action, as a want is); and a question an experiment can answer (the
            # parking rule: park only when nothing could fill the hole). First they were parked as
            # stuck, and a parked question, still standing, was never asked again: inquiry stalled
            if i.startswith("sov:") or is_phase(i) or is_exp(i) or is_own(i) or (is_sov(i) and self.answerable(i)):
                continue
            push_ = mind.p.loops_when_free and "invitation" in mind.pool[i].tags
            if push_ and not free_:   # (a push in a slice it couldn't act in: neither stuck nor looping, its count kept as it was)
                continue
            tops_ = self.__dict__.get("tops_free", []) if push_ else self.tops
            self.stuck[i] = self.stuck.get(i, 0) + 1 if blocked.get(i, 0) > 0 else 0
            if self.stuck[i] == 3:
                self.emit("stuck", i, rec)
            if blocked.get(i, 0) > 0 and sum(i in t for t in tops_) >= 3 and len(tops_) == 5:
                self.emit("looping", i, rec)
        for i in mind.contradicted[self.seen_contra:]:
            keys = frozenset(mind.boxes[i]["keys"]) if i in mind.boxes else frozenset()
            self.emit("wrong", i, rec, state=keys)
        self.seen_contra = len(mind.contradicted)
        if len(rec["levels"]) > 1:
            comps = [mind.pool[i] for i in rec["levels"][-2]["winners"] if i in mind.pool]
            for i in top:
                if i in mind.pool and not is_meta(i):
                    best, second = mind.runner_up(mind.pool[i], comps, len(rec["levels"]) - 1)
                    if best > 0 and second > 0 and best - second < 0.05 * best:
                        self.emit("torn", i, rec, state=rec["levels"][-1]["res"].get(i))
        for i in rec["reached"]:   # the surprise it arrived with (before this tick's decay)
            if max(mind.S.get(i, 0.0), mind.S_prev.get(i, 0.0)) >= 0.8:
                self.emit("surprised", i, rec)
        for c in rec["closed"]:
            self.emit("resolved", c if isinstance(c, str) else c[0], rec)
        if mind.p.meta_targets:   # the unknowns most relevant to how the mind decides (Params.meta_targets)
            self.target_unknowns(rec)
        self.flat = self.flat + 1 if rec["boredom"] < 0.05 else 0
        if self.flat == 5:
            self.emit("bored", "pool", rec)
        # meta molecules fade by their half-life whether or not they win their slots; a confirmed
        # prediction refreshes them (settle). First they did not decay while winning, and old ones
        # held the meta track: a new conflation never won the top.
        for mid in list(self.watch):
            if mid in mind.pool:
                mind.pool[mid].act *= 0.5 ** (1 / mind.p.h0)

    def target_unknowns(self, rec):
        """Params.meta_targets (the user, 2026-11-11: meta-cognition targets "certain unknowns that are most relevant to its
        meta-decision-tree"; both the most used and the failed). From the decision tree (Mind.decision_tree, Params.decision_paths): the
        concept with open slots that most decisions pass through, and the one most failed decisions pass through; each forms
        meta:relevant:<concept> if none stands for it. Its state is the concept's understanding now, which it predicts will rise."""
        mind, und = self.mind, self.mind.understanding
        tree = mind.__dict__.get("decision_tree")
        if not tree or und is None:
            return
        def concept(node):
            kind, n = node
            if kind == "thought":
                return concept_of(n) or n.split("|")[0]
            if kind == "bond":
                q = n.split(":", 1)[1].split(">")[0]
                return concept_of(q) or q.split("|")[0]
            return None
        for counts in (tree["nodes"], tree.get("failed", {})):
            ranked = sorted(((n, c) for n, c in counts.items() if concept(n)), key=lambda x: (-x[1], x[0]))
            for node, n in ranked:
                c = concept(node)
                if c.startswith(("meta:", "own:", "phase:", "exp:", "q:", "sov:")) or not und.open_slots(c):
                    continue
                if f"meta:relevant:{c}" not in self.watch:
                    self.emit("relevant", c, rec, state=und.level(c))
                break

    def answerable(self, q):
        """A question an experiment could answer now (the mind has inquiry, and it suggests one)."""
        inq, und = self.mind.inquiry, self.mind.understanding
        if inq is None or und is None or q not in und.questions:
            return False
        c, r = und.questions[q]
        return bool(inq.suggest(r, c))

    # ---- earning ------------------------------------------------------------------------------

    def holds(self, kind, subject, state, rec, final):
        """True: confirmed now. False: refuted. None: not yet decided."""
        mind, t = self.mind, self.mind.t
        since = [i for (u, i) in self.events if i == subject]
        if kind == "stuck":
            if subject in mind.boxes and subject not in mind.pool and not mind.boxes[subject].get("parked"):
                return False                                   # it closed: not stuck after all
            return True if final else None
        if kind == "looping":
            return True if subject in rec["levels"][-1]["winners"] else (False if final else None)
        if kind == "wrong":
            b = mind.boxes.get(subject)
            if b is not None and subject not in mind.pool and frozenset(b["keys"]) == state:
                return False                                   # closed again on the same keys
            return True if final else None
        if kind == "torn":
            now = rec["levels"][-1]["res"].get(subject)
            return True if now is not None and now != state else (False if final else None)
        if kind == "surprised":
            return True if since else (False if final else None)
        if kind == "resolved":
            return False if subject in mind.pool else (True if final else None)
        if kind == "bored":
            return False if rec["closed"] or rec["reopened"] or rec["filled"] else (True if final else None)
        if kind == "relevant":   # it predicts the targeted concept comes to be better understood
            und = mind.understanding
            return True if und is not None and und.level(subject) > state else (False if final else None)
        return None   # conflated, distinction, same: decided by outcomes (see outcome)

    def check(self, rec):
        self.won_now = set(rec.get("reached", ()))   # (Params.stuck_earns)
        for mid, (kind, subject, deadline, state) in list(self.watch.items()):
            if mid not in self.mind.pool:   # faded out: archived, so it can form again later
                del self.watch[mid]
                continue
            v = self.holds(kind, subject, state, rec, self.mind.t >= deadline)
            if v is not None:
                self.settle(mid, v)
        self.events = [(u, i) for (u, i) in self.events if u > self.mind.t - self.mind.p.meta_horizon]

    def settle(self, mid, ok):
        """A prediction decided: confirmed, the meta molecule is refreshed and predicts again;
        refuted, it is dropped (it earned nothing)."""
        kind, subject, _, state = self.watch[mid]
        self.earned[mid][0 if ok else 1] += 1
        self.log.append((self.mind.t, "confirmed" if ok else "refuted", mid))
        if not self.mind.p.meta_funding:
            self.watch[mid] = (kind, subject, self.mind.t + self.mind.p.meta_horizon, state)
            return
        if ok:
            earned = not (self.mind.p.stuck_earns and kind == "stuck") or mid in getattr(self, "won_now", ())
            if mid in self.mind.pool and earned:
                self.mind.pool[mid].act = 1.0
            self.watch[mid] = (kind, subject, self.mind.t + self.mind.p.meta_horizon, state)
        else:
            self.mind.remove(mid)
            del self.watch[mid]

    # ---- operating ----------------------------------------------------------------------------

    def operate(self, mid, rec):
        kind, subject, _, _ = self.watch[mid]
        mind, done = self.mind, None
        if kind in ("stuck", "looping") and subject in mind.pool:
            m, hole = mind.pool[subject], mind.hole.get(subject)
            keys = m.sites or ((hole[1],) if hole else ())
            und = mind.understanding
            if und and mind.inquiry and subject in und.questions:   # with inquiry, a question is keyed
                keys = (und.questions[subject][0],)   # by its concept: back when an instance of it is
                # attended again, an experiment may answer it then (first by its own site, which nothing
                # else carries: never back; without inquiry, nothing could answer it then either)
            if keys and self.parkable(m, keys):
                mind.new_box(m, keys, parked=True, sites=m.sites)
                del mind.pool[subject]
                rec["parked"].append(subject)
                done = "parked"
        elif kind == "conflated":
            done = "differentiated" if self.differentiate(subject, rec=rec) else "no boundary"
            if done == "no boundary":   # it may form again only after four more outcomes
                self.no_boundary[subject] = len(self.outcomes.get(subject, []) or self.modes.get(subject, []))
                self.unexplained.add(concept_of(subject) or subject)   # nothing in the situation splits it:
                self.settle(mid, False)                                # what is left to vary is the moment
        elif kind == "distinction":
            c = f"meta:conflated:{subject}"
            if c in self.watch:
                self.settle(c, True)
                mind.remove(c)
                del self.watch[c]
            done = "conflation closed"
        elif kind == "same":
            done = "unified" if self.unify(subject) else None
        elif kind == "bored":
            mind.boost_until = mind.t + 5
            done = "novelty doubled"
        elif kind == "relevant":   # target the unknown: its SOV cued, its most answerable question posed (Params.meta_targets)
            und = mind.understanding
            if und is not None and und.open_slots(subject):
                if f"sov:{subject}" not in mind.pool:
                    mind.pool[f"sov:{subject}"] = clause(f"sov:{subject}", tags=("sov", f"about:{subject}"),
                                                         sites=tuple(f"{r}?{subject}" for r in und.open_slots(subject)))
                mind.pool[f"sov:{subject}"].act = 1.0
                und.matters.add(subject)
                q = und.most_answerable(subject)
                if q is not None and q not in und.questions and (subject, q.split(":")[1]) not in und.__dict__.get("released", {}):
                    und.questions[q] = (subject, q.split(":")[1])
                    mind.pool[q] = clause(q, tags=("question", f"about:{subject}"), sites=(f"{q.split(':')[1]}?{subject}",))
                    rec["questions"].append(q)
                done = "targeted"
        if done:
            rec["ops"].append((mid, done))
            self.log.append((mind.t, f"op:{done}", mid))

    def parkable(self, m, keys):
        """Parking is for questions there is nothing to work with right now (the user, 2026-10-22):
        never a want (tagged "goal": pursued through action, not set aside), and never while some
        thought in the pool, the facts register or storage carries what one of its holes needs."""
        if "goal" in m.tags or is_exp(m.id) or is_own(m.id) or (is_sov(m.id) and self.answerable(m.id)):
            return False   # (and never an experiment, or a question an experiment can answer: also
        mind = self.mind   # pursued through action; first only checked when stuck was formed)
        near = [x for x in mind.pool.values() if x.id != m.id and not is_meta(x.id)]
        near += list(mind.facts.values())
        near += [b["mol"] for i, b in mind.boxes.items() if i not in mind.pool and not b.get("told")]
        for k in keys:
            if any(k in x.tags for x in near):
                return False
        return True

    # ---- conflation: differentiate, distinction, unify -------------------------------------------

    def share_situations(self):
        """Params.shared_situations for the records made before it: each slice's situations held once — the facts of all the slice's
        records together, and for each record the few facts it lacked — the same facts in every record, answered the same way. -> how
        many records were converted."""
        by_t = {}
        for hist in self.outcomes.values():
            for h in hist:
                if isinstance(h[1], frozenset):
                    by_t.setdefault(h[0], []).append(h[1])
        bases = {t: frozenset().union(*ctxs) for t, ctxs in by_t.items()}
        n = 0
        for k, hist in self.outcomes.items():
            out = []
            for h in hist:
                if isinstance(h[1], frozenset):
                    base = bases[h[0]]
                    out.append((h[0], Situation(base, base - h[1]), h[2]))
                    n += 1
                else:
                    out.append(h)
            hist[:] = out   # (in place: a journaling list stays one)
        return n

    def context(self, rec, i):
        """The situation an outcome happened in: the facts register and what was perceived this tick
        (first: everything holding a slot, so leftovers from earlier episodes and meta, SOV and
        question molecules were read as the situation)."""
        mind = self.mind
        if mind.p.shared_situations:   # (Params.shared_situations: the slice's facts once; this concept's own tags taken out)
            own = mind.pool[i].tags if i in mind.pool else {i}
            # i's own contribution to the union (when i was perceived) is its pool tags, all in `own`, or {i}: then the union over the
            # others less own is the union over all less own, exactly. A concept perceived only from storage brings its stored tags,
            # which own needn't hold: read the old way
            if not (i in mind.perceived and i not in mind.pool and i in mind.boxes):
                key = (mind.t, id(rec))
                memo = self.__dict__.get("_situation_base")
                if memo is None or memo[0] != key:
                    tags = set().union(*(m.tags for m in mind.facts.values()))
                    for j in mind.perceived:
                        if not is_meta(j) and not is_sov(j):
                            m = mind.pool.get(j) or (mind.boxes[j]["mol"] if j in mind.boxes else None)
                            tags |= m.tags if m is not None else {j}
                    memo = self._situation_base = (key, frozenset(tags))
                base = memo[1]
                return Situation(base, frozenset(own) & base)
        tags = set().union(*(m.tags for m in mind.facts.values()))
        for j in mind.perceived:
            if j != i and not is_meta(j) and not is_sov(j):
                m = mind.pool.get(j) or (mind.boxes[j]["mol"] if j in mind.boxes else None)
                tags |= m.tags if m is not None else {j}
        own = mind.pool[i].tags if i in mind.pool else {i}
        return frozenset(tags - own)

    def split_record(self, i):
        """Its outcomes still go both ways (the minority at least a quarter): not finished."""
        g, b = self.rate(self.outcomes.get(i, []))
        return g >= 1 and b >= 1 and min(g, b) / (g + b) >= 0.25

    @staticmethod
    def rate(hist):
        good = sum(1 for _, _, o in hist if o > 0)
        return good, len(hist) - good

    def outcome(self, rec, outcome):
        """Record a good or bad outcome against every non-meta molecule that held a slot, with what
        else was present (the context); then look for conflation, distinctions and collapses."""
        if outcome == 0:
            return
        if self.mind.p.shared_situations and not self.__dict__.get("_situations_shared"):   # (the records made before the switch: shared
            self.share_situations()                                                          #  once, the same facts; Params.shared_situations)
            self._situations_shared = True
        o = 1 if outcome > 0 else -1
        # an outcome belongs to what arrived with it: what was perceived this tick, read as the half
        # of a split the situation selects (in the pool, or settled in storage); first: every thought
        # holding a slot, so noise and leftovers from earlier episodes looked conflated
        credited = []
        for i in sorted(self.mind.perceived):
            if is_meta(i) or is_sov(i):
                continue
            j = self.reading(i)
            m = self.mind.pool.get(j)
            b = self.mind.boxes.get(j)
            if (m is not None and not m.bond) or (m is None and b is not None and b.get("settled")):
                if j not in credited:
                    credited.append(j)
        for i in credited:
            self.outcomes.setdefault(i, []).append((self.mind.t, self.context(rec, i), o))
        for i, hist in self.outcomes.items():
            if i in self.splits or i not in self.mind.pool:
                continue
            g, b = self.rate(hist)
            if g >= 2 and b >= 2 and min(g, b) / (g + b) >= 0.25 and len(hist) >= self.no_boundary.get(i, -4) + 4:
                self.emit("conflated", i, rec)
        for parent, sp in self.splits.items():
            ys = [h for h in self.outcomes.get(sp["yes"], []) if h[0] >= sp["t"]]
            ns = [h for h in self.outcomes.get(sp["no"], []) if h[0] >= sp["t"]]
            (gy, by), (gn, bn) = self.rate(ys), self.rate(ns)
            uni = lambda g, b: g + b >= 2 and max(g, b) / (g + b) >= 0.8
            if uni(gy, by) and uni(gn, bn) and (gy > by) != (gn > bn):
                self.emit("distinction", parent, rec, state=(self.mind.t, gy > by, gn > bn))
            if gy + by >= 3 and gn + bn >= 3 and abs(gy / (gy + by) - gn / (gn + bn)) < 0.15:
                self.emit("same", parent, rec)

        # a distinction predicts that each half keeps its sign: judged only on outcomes after it formed
        for mid, (kind, subject, _, state) in list(self.watch.items()):
            if kind != "distinction" or subject not in self.splits or mid not in self.mind.pool:
                continue
            t0, yes_good, no_good = state
            sp = self.splits[subject]
            new = [(o > 0) == yes_good for t, _, o in self.outcomes.get(sp["yes"], []) if t > t0]
            new += [(o > 0) == no_good for t, _, o in self.outcomes.get(sp["no"], []) if t > t0]
            if new:
                self.settle(mid, all(new))

    def observe_mode(self, subject, mode, context, rec):
        """An outcome of a kind rather than a sign: what an action did this time (its mode: the changes
        that followed it), in the situation it was done in. Recorded against the reading of the subject
        the situation selects. Two outcomes in opposition, both likely, are a change that came in some
        of its tries and not in others (each way twice or more, the lesser at least a quarter): the
        subject is conflated (DRIFT.md: the meta layer's split; first written outside it as a
        conditions search in the force agent; then judged on whole outcomes, and a gust's flag swing,
        in some outcomes and not others, made every outcome a different one)."""
        if self.mind.p.split_superposition:
            self.collapse(subject, mode, frozenset(context))
        x = self.reading_in(subject, context)

        def judgeable(hist):   # the tags with at least two outcomes on each side (a boundary can be read)
            tags = set().union(*(h[1] for h in hist)) if hist else set()
            return {c for c in tags if sum(c in h[1] for h in hist) >= 2 and sum(c not in h[1] for h in hist) >= 2}
        was = judgeable(self.modes.get(x, []))
        self.modes.setdefault(x, []).append((self.mind.t, frozenset(context), frozenset(mode)))
        self.version += 1
        novel = bool(judgeable(self.modes[x]) - was)   # new evidence: a tag that can now be judged
        if self.mind.understanding:   # an outcome, confirming or not: the investigation has momentum
            self.mind.understanding.progress[subject] = 1.0
        # sought again after a failed search when 4 more outcomes have come, or at once when an outcome
        # makes a tag judgeable (two each side): new evidence (first after 4 only, and a push tried 6
        # times never had its boundary sought again after a search at its 4th, too early to see the arm's
        # part)
        if (self.opposed(self.modes[x]) or self.want_opposed(self.modes[x])) and x not in self.splits                 and (len(self.modes[x]) >= self.no_boundary.get(x, -4) + 4 or (novel and x in self.no_boundary)):
            self.emit("conflated", x, rec)
        if self.mind.p.mode_same and self.mind.p.split_keeps_boundary:   # every split on what changed, judged as below (first only the
            for id2, sp2 in list(self.splits.items()):                     # chain under this record's subject, and a strike made through
                if not sp2.get("change"):                                                               # a commitment is recorded under
                    continue                                                                            # the commitment: the strike's own
                e2 = sp2["change"]                                                                      # splits were never judged)
                under = lambda half: [h for k2, hs2 in self.modes.items() if (k2 == half or k2.startswith(half + "|"))
                                      and k2 not in self.splits for h in hs2]   # (the deepest halves only: a half split again keeps
                # copies of its cases, and counting it with its own halves counted each case twice: 71/62 filed for 24/37 strikes)
                ym2 = [e2 in h[2] for h in under(sp2["yes"]) if h[0] >= sp2["t"]]   # (every case under each half, nested halves too:
                nm2 = [e2 in h[2] for h in under(sp2["no"]) if h[0] >= sp2["t"]]    #  a case is recorded under the deepest half only)
                if len(ym2) >= 4 and len(nm2) >= 4:
                    py2, pn2 = sum(ym2) / len(ym2), sum(nm2) / len(nm2)
                    if abs(py2 - pn2) < 0.15 or not (max(max(py2, 1 - py2), max(pn2, 1 - pn2)) >= 0.75 and abs(py2 - pn2) >= 0.5):
                        self.emit("same", id2, rec)
        if self.mind.p.mode_same:   # (Params.mode_same) each split on what changed along this reading, judged as 'same' judges an
            id_ = subject           # outcome split (Meta.outcome): its halves show its change at about the same rate since it formed
            while id_ in self.splits:   # (3+ cases each, within 0.15): no distinction there, so it is unified. First only outcome
                sp = self.splits[id_]   # splits were judged, in outcome(), which a split on modes never reaches: zodiac's switch_aries
                if sp.get("change") and (sp["yes"] in self.modes or sp["no"] in self.modes):   # split on did_hit after 7 cases at slice
                    # 33, for good (trace_same.py). (Every split on modes that records its change: first only those flagged at forming,
                    # 3 of 60, and superposition splits never reached here; 2026-11-22)
                    e_ = sp["change"]
                    ym = [e_ in h[2] for h in self.modes.get(sp["yes"], []) if h[0] >= sp["t"]]
                    nm = [e_ in h[2] for h in self.modes.get(sp["no"], []) if h[0] >= sp["t"]]
                    if len(ym) >= 3 and len(nm) >= 3 and abs(sum(ym) / len(ym) - sum(nm) / len(nm)) < 0.15:
                        self.emit("same", id_, rec)
                        break
                    if self.mind.p.split_keeps_boundary and len(ym) >= 4 and len(nm) >= 4:   # (Params.split_keeps_boundary) the test
                        py_, pn_ = sum(ym) / len(ym), sum(nm) / len(nm)                       # it was formed on, kept on all its cases:
                        if not (max(max(py_, 1 - py_), max(pn_, 1 - pn_)) >= 0.75 and abs(py_ - pn_) >= 0.5):   # no longer a boundary,
                            self.emit("same", id_, rec)   # unified and sought again (first a split from two cases each side stood for
                            break                         # good unless its halves became alike: 231 of 234 zodiac conditions failed it)
                side = self.side(sp, frozenset(context))
                if side is None:
                    break
                id_ = sp[side]
        return x

    def want_opposed(self, hist):
        """Params.want_split: the wanted changes that came in some outcomes and not in others, twice or more each way."""
        if not self.mind.p.want_split or not hist:
            return []
        wants = set(self.mind.territory.wants.values()) if getattr(self.mind, "territory", None) else set()
        n = len(hist)
        return [e for e in sorted(wants) if 2 <= sum(1 for h in hist if e in h[2]) <= n - 2]

    @staticmethod
    def opposed(hist):
        """The changes that came in some outcomes and not in others, both ways likely."""
        n = len(hist)
        out = []
        for e in sorted(set().union(*(h[2] for h in hist))) if hist else ():
            k = sum(1 for h in hist if e in h[2])
            if k >= 2 and n - k >= 2 and min(k, n - k) / n >= 0.25:
                out.append(e)
        return out

    def mode_boundary(self, hist):
        """The context tag that best separates an opposed change's presence from its absence (at least
        two outcomes each side; one side 75% one way, the two 0.5 apart), over the opposed changes; a
        change no tag separates (a hidden driver's) gives none. None if no change has one."""
        best = None
        for e in self.want_opposed(hist) or self.opposed(hist):   # (Params.want_split: the want's, when it is mixed)
            for c in sorted(set().union(*(ctx for _, ctx, _ in hist))):
                yes = [e in m for _, ctx, m in hist if c in ctx]
                no = [e in m for _, ctx, m in hist if c not in ctx]
                if len(yes) < 2 or len(no) < 2:
                    continue
                py, pn = sum(yes) / len(yes), sum(no) / len(no)
                # one side predictable (75% one way) and the sides clearly apart (rates 0.5 or more
                # apart): the mixed side stays conflated and is split again on its own (first: both
                # sides predictable, and an AND, half lit on either plug alone, had no boundary)
                if max(max(py, 1 - py), max(pn, 1 - pn)) >= 0.75 and abs(py - pn) >= 0.5:
                    purity = max(py, 1 - py) + max(pn, 1 - pn)
                    if best is None or purity > best[0]:
                        best = (purity, c)
                        self._ties = (e, {c: py > pn})   # (Params.split_superposition) the change, and each tie's half:
                    elif purity == best[0] and getattr(self, "_ties", (None,))[0] == e:   # where it is present, the change comes
                        self._ties[1][c] = py > pn
        return best[1] if best else None

    @staticmethod
    def side(sp, context):
        """Which half of a split a situation selects: "yes", "no", or None where a split's candidates in superposition disagree
        (Params.split_superposition)."""
        cands = sp.get("cands")
        if not cands:
            return "yes" if sp["tag"] in context else "no"
        sides = {"yes" if (c in context) == toward_yes else "no" for c, toward_yes in cands.items()}
        return sides.pop() if len(sides) == 1 else None

    def reading_in(self, id, context):
        """The reading of id in a given situation (its context tags), through nested splits; where a split's candidates disagree,
        the split itself (both halves)."""
        while id in self.splits:
            sp = self.splits[id]
            side = self.side(sp, context)
            if side is None:
                return id
            id = sp[side]
        return id

    def collapse(self, subject, mode, context):
        """Params.split_superposition: an outcome in a situation a split's candidates disagree on drops the candidates that would have
        put it in the other half (the half where the split's change is common, or where it is not). One left: an ordinary split on it.
        None left: the split is undone, its boundary sought again."""
        id = subject
        while id in self.splits:
            sp = self.splits[id]
            side = self.side(sp, context)
            if side is not None:
                id = sp[side]
                continue
            e = sp["change"]
            yes_has = [e in h[2] for h in self.modes.get(sp["yes"], [])]
            no_has = [e in h[2] for h in self.modes.get(sp["no"], [])]
            in_yes = (sum(yes_has) / len(yes_has) if yes_has else 0.5) > (sum(no_has) / len(no_has) if no_has else 0.5)
            half = "yes" if (e in mode) == in_yes else "no"
            keep = {c: t for c, t in sp["cands"].items() if ("yes" if (c in context) == t else "no") == half}
            self.version += 1
            if not keep:
                self.unify(id)
                return
            sp["cands"] = keep
            if len(keep) == 1:   # collapsed: an ordinary split on the one left (its halves swapped if its presence is the no half)
                c, toward_yes = next(iter(keep.items()))
                if not toward_yes:
                    sp["yes"], sp["no"], sp["mols"] = sp["no"], sp["yes"], sp["mols"][::-1]
                sp["tag"] = c
                del sp["cands"]
                if self.mind.understanding:
                    self.mind.understanding.add(concept_of(c) or c, "conditions", id, "worked")
                    if self.mind.inquiry:
                        self.mind.understanding.add(concept_of(id) or id, "conditioned_by", c, "worked")
            id = sp[half]

    def boundary(self, hist):
        """The context tag that best separates good from bad outcomes into two predictable halves
        (each at least 75% one way, opposite ways, at least two outcomes each), or None."""
        tags = sorted(set().union(*(ctx for _, ctx, _ in hist)))
        best = None
        for c in tags:
            yes = [o for _, ctx, o in hist if c in ctx]
            no = [o for _, ctx, o in hist if c not in ctx]
            if len(yes) < 2 or len(no) < 2:
                continue
            py, pn = sum(o > 0 for o in yes) / len(yes), sum(o > 0 for o in no) / len(no)
            purity = max(py, 1 - py) + max(pn, 1 - pn)
            if max(py, 1 - py) >= 0.75 and max(pn, 1 - pn) >= 0.75 and (py > 0.5) != (pn > 0.5):
                if best is None or purity > best[0]:
                    best = (purity, c)
        return best[1] if best else None

    def differentiate(self, x, tag=None, rec=None):
        """Split x on the boundary tag: two new molecules, x when the tag is present and x when it is
        not, carrying x's tags (so they fill what x filled) and its sites; x's outcomes are
        partitioned between them. Returns False when no boundary separates the outcomes."""
        mind = self.mind
        if not mind.p.differentiate:   # (ablation, Params.differentiate: no split, as when no boundary separates the outcomes)
            return False
        modes = x in self.modes and not self.outcomes.get(x)
        hist = self.modes[x] if modes else self.outcomes.get(x, [])
        self._ties = (None, {})
        tag = tag or (self.mode_boundary(hist) if modes else self.boundary(hist))
        if tag is None or x in self.splits:
            return False
        e, ties = self._ties
        if e is None and modes and mind.p.mode_same and hist:   # (a tag handed in, by an operation, carries no change: the change it
            def gap_(ch):                                          #  separates best in the cases, so the split can be judged; first
                y_ = [ch in h[2] for h in hist if tag in h[1]]     #  none was recorded and 9 of zodiac's splits could never be judged
                n_ = [ch in h[2] for h in hist if tag not in h[1]]  #  or undone, trace_conditions.py, 2026-11-23)
                return abs(sum(y_) / len(y_) - sum(n_) / len(n_)) if y_ and n_ else 0.0
            opp_ = self.opposed(hist)
            e = max(opp_, key=gap_) if opp_ else None
        cands = None
        if mind.p.split_superposition and modes and tag in ties and len(ties) > 1:   # every tie, each with the half its presence points
            cands = {c: comes == ties[tag] for c, comes in ties.items()}         # to (True: the yes half, as the tag's presence does)
        src = mind.pool.get(x) or (mind.boxes[x]["mol"] if x in mind.boxes else None)
        if src is None:
            return False
        yes = replace(src, id=f"{x}|{tag}", tags=src.tags | {x})
        no = replace(src, id=f"{x}|not_{tag}", tags=src.tags | {x})
        self.splits[x] = dict(tag=tag, yes=yes.id, no=no.id, t=mind.t, parent=replace(src), mols=(yes, no))
        if cands:
            self.splits[x].update(cands=cands, change=e)
        elif modes and mind.p.mode_same:   # (Params.mode_same: the change a split on modes separates, for judging its halves alike)
            self.splits[x].update(change=e, modes=True)
        self.version += 1
        if mind.understanding:   # the boundary conditions x: worked out by the pool; and x's own
            mind.understanding.add(concept_of(tag) or tag, "conditions", x, "worked")   # conditions slot
            if mind.inquiry:   # holds it, in an acting mind (first only under the tag, so the split
                mind.understanding.add(concept_of(x) or x, "conditioned_by", tag, "worked")  # concept's
            # slot stayed empty and its question, which an experiment could answer, never closed)
            und = mind.understanding   # what brings the boundary about has a role in x (the cable's push
            for k, rels in list(und.rel.items()) if mind.inquiry else ():   # in the press; first no role was
                if k != x and und.rel[k].get(("causes", tag)):   # ever written for an action, and its slot
                    und.add(k, "role", x, "worked")              # drew attention forever; an acting mind's)
        self.parent[yes.id] = self.parent[no.id] = x
        (self.modes if modes else self.outcomes)[yes.id] = [h for h in hist if tag in h[1]]
        (self.modes if modes else self.outcomes)[no.id] = [h for h in hist if tag not in h[1]]
        if modes and rec is not None:   # a half still mixed is conflated in turn, now (first only when a
            for half in (yes.id, no.id):   # new outcome came for it, and an AND's half waited forever)
                if self.opposed(self.modes[half]) or self.want_opposed(self.modes[half]):
                    self.emit("conflated", half, rec)
        if x in mind.pool:
            act = mind.pool.pop(x).act
            mind.present(src, act)          # comes back as whichever half the present context selects
        return True

    def here(self):
        """The situation a split thought is read in: the facts register and what is perceived this
        tick (first: everything in the pool, so a condition left over from an earlier episode
        selected the wrong half)."""
        mind = self.mind
        tags = set().union(*(f.tags for f in mind.facts.values()))
        for j in mind.perceived:
            m = mind.pool.get(j) or (mind.boxes[j]["mol"] if j in mind.boxes else None)
            tags |= m.tags if m is not None else {j}
        return tags

    def reread(self):
        """Each tick a distinction reads the present context again: a half in the pool whose
        condition no longer holds is replaced by the other half (keeping its activation)."""
        for parent, sp in self.splits.items():
            yes, no = sp["mols"]
            here = self.here() - yes.tags - no.tags
            side = self.side(sp, here)
            if side is None:   # (Params.split_superposition) the candidates disagree: whichever half is held stays
                continue
            right, wrong = (yes, no) if side == "yes" else (no, yes)
            if self.mind.p.reread_whole:   # the wrong half and every half of its halves leave; the right half comes back
                gone = [i for i in self.mind.pool if i == wrong.id or i.startswith(wrong.id + "|")]
                if gone:
                    olds = [self.mind.pool.pop(i) for i in gone]
                    old = max(olds, key=lambda m: m.act)
                    held = [i for i in self.mind.pool if i == right.id or i.startswith(right.id + "|")]
                    if not held:
                        self.mind.pool[right.id] = replace(right, act=old.act, sites=old.sites)
                continue
            if wrong.id in self.mind.pool:
                old = self.mind.pool.pop(wrong.id)
                if right.id not in self.mind.pool:
                    self.mind.pool[right.id] = replace(right, act=old.act, sites=old.sites)

    def reading(self, id):
        """The id a perceived clause is read as: itself, or the half of its split the context selects
        (and the half of that half's split: a half can be split again)."""
        while id in self.splits:
            sp = self.splits[id]
            yes, no = sp["mols"]
            side = self.side(sp, self.here() - yes.tags - no.tags)
            if side is None:   # (Params.split_superposition) both halves: the split itself
                return id
            id = yes.id if side == "yes" else no.id
        return id

    def distinguish(self, m):
        """A molecule that has been split is perceived as the half the present context selects (through
        nested splits)."""
        out = m
        while out.id in self.splits:
            sp = self.splits[out.id]
            yes, no = sp["mols"]
            side = self.side(sp, self.here() - yes.tags - no.tags)
            if side is None:   # (Params.split_superposition) both halves: as it is
                break
            out = yes if side == "yes" else no
        return m if out is m else replace(out, act=m.act, sites=m.sites)

    def unify(self, x):
        """The halves of a split behave alike: merge them back into x, pooling their outcomes."""
        sp = self.splits.pop(x, None)
        self.version += 1
        if sp is None:
            return False
        act = 0.0
        for c in (sp["yes"], sp["no"]):
            if c in self.mind.pool:
                act = max(act, self.mind.pool.pop(c).act)
            self.mind.boxes.pop(c, None)   # the distinction no longer exists: its halves leave storage too
            self.parent.pop(c, None)
        for ids in getattr(self.mind, "mol_index", {}).values():   # and the index (as the undone distinction below: first the index kept
            ids.difference_update((sp["yes"], sp["no"]))           #  the halves, and a hole's search found a half no longer stored — a
        #                                                            KeyError in reopen; the core's reopen panicked, chess v3's league)
        self.outcomes[x] = self.outcomes.pop(sp["yes"], []) + self.outcomes.pop(sp["no"], [])
        if self.mind.p.mode_same:   # (Params.mode_same) the halves' modes pooled too, and the splits nested under them undone with them,
            halves = (sp["yes"], sp["no"])   # so the boundary is sought again on every case (first the modes were left with the halves)
            for k in [k for k in self.splits if k.startswith(halves)]:
                self.splits.pop(k, None)
            gone = set(halves) | {k for k in list(self.mind.pool) + list(self.mind.boxes) + list(self.parent) if k.startswith(halves)}
            for k in gone:   # every molecule of the undone distinction leaves pool, storage and the index (first the index kept the
                self.mind.pool.pop(k, None)   # halves, and a hole's search found a half no longer stored: a KeyError in reopen)
                self.mind.boxes.pop(k, None)
                self.parent.pop(k, None)
            for ids in getattr(self.mind, "mol_index", {}).values():
                ids.difference_update(gone)
            if self.mind.p.split_keeps_boundary and self.mind.understanding is not None:   # and what its condition's polarity said
                for rel_ in ("enables", "prevents"):                                         # about the push is taken back with it
                    self.mind.understanding.rel.get(sp["tag"], {}).pop((rel_, x.split("|")[0]), None)   # (first it stood with
                    #                                                                                     #  nothing under it)
            if self.mind.p.split_keeps_boundary:   # an undone split is a boundary search that failed: sought again only once 4 more
                self.no_boundary[x] = len(self.modes.get(x, []))   # cases have come (the existing rule for a failed search; first it
                # re-formed at once on the same condition from the early cases that had made it, was judged on its new ones, failed and
                # was undone again: trace_conditions.py, 2026-11-23)
            pooled = [h for k in list(self.modes) if k.startswith(halves) for h in self.modes.pop(k)]
            if pooled or x in self.modes:   # (each case once: the halves hold copies of the parent's cases from before the split, and
                self.modes[x] = sorted(set(self.modes.get(x, [])) | set(pooled), key=lambda h: h[0])   # adding them back doubled them;
                # every split-and-unify cycle multiplied the record: 255 cases filed for 40 strikes, trace_conditions.py, 2026-11-22)
        if act:
            self.mind.pool[x] = replace(sp["parent"], act=act)
        return True



_EDGE_CACHE = weakref.WeakKeyDictionary()   # Understanding -> what Abstract reads, kept per concept and refreshed where it changed:
# {contrib: concept -> its links, fund: concept -> its funding sums, dirty: concepts changed since, snap: (inert, stored), gen: version}
_FULL_EDGES = __import__("os").environ.get("GERUNDELLE_FULL_EDGES") == "1"   # (the full scans every call, as before)
_EDGE_CHECK = __import__("os").environ.get("GERUNDELLE_EDGE_CHECK") == "1"   # (every cached result checked against the full scans)


class _FundingView:
    """The funding index as edge_funding reads it, (concept, relation, other's concept) -> funding, served from the per-concept sums
    (Understanding.funding_index); equal to another view of the same sums at the same version (the core memo compares them)."""

    def __init__(self, fund, gen):
        self.fund, self.gen = fund, gen

    def get(self, key, default=None):
        d = self.fund.get(key[0])
        return default if d is None else d.get(key, default)

    def __eq__(self, other):
        return isinstance(other, _FundingView) and other.fund is self.fund and other.gen == self.gen

    __hash__ = None


_CORE_MEMO = weakref.WeakKeyDictionary()   # Understanding -> (the links, the funding index, the structures and cores built from them):
# Abstract's last structures (Understanding.analogize_all), held outside the register so a saved mind never carries them

class Understanding:
    """The understanding register (THOUGHT_MOLECULES.md sec. 5g): per concept its SOV, the relations
    worked out so far, each with receipts by provenance (seen, told, worked out); the relation types
    with too little funding are its open slots. Read directly, without competing.

    Relations are written in two ways. Directly, from what is already the pool's own work: a split's
    boundary conditions the split thought; a recognition's clause conditions the action's goal; a
    filler has a role in what it filled; a part has a role in its composite; an explanation heard
    with its keys gives told co-occurrences. And by working it out: a concept in play (an instance
    wins the top while the concept is not fully understood) is cued into the pool as an SOV molecule
    whose sites are its open slots; it binds only to knowns it has evidence with in the raw records
    (co-wins, what followed what); when it wins together with one, that relation is written back.
    At the top, an SOV molecule poses a question for each open slot; a question closes when the
    register fills its slot.
    """
    RELS = ("causes", "caused_by", "co_occurs", "role", "conditions")
    HOW = {"seen": 0, "told": 1, "worked": 2}

    def __init__(self, mind):
        self.mind = mind
        self.rel = {}          # concept -> {(relation, other): [seen, told, worked]}
        self.questions = {}    # question id -> (concept, relation)
        self.log = []          # (tick, what, detail)
        self.follows = {}      # perceived id -> {perceived on the next tick: count}
        self.touched = set()   # concept pairs with a raw record that can count as evidence (2 or more): evidence's quick no for the rest
        self.arrivals = {}     # perceived id -> ticks it was perceived
        self.last = set()      # what was perceived last tick
        self.before = set()    # and the tick before
        self.matters = set()   # concepts that took part in an outcome, a surprise, a goal or a conflation
        self.abstracts = []    # analogies: dict(id, pattern, members=[{role: concept}])
        self.expect = {}       # (concept, relation) -> expectation weight, transferred from an abstract
        self.kind = lambda c: None   # a concept's kind for matching; the force agent marks its pushes "act"
        self.owners = {}             # concept -> who it is about (written by the world the mind lives in)
        self.owner = lambda c: (c.split(":", 1)[1].rsplit("_", 1)[0] if "_push:" in c else self.owners.get(c))
        self.refuted = set()   # (concept, relation, other) refuted by intervention; not written again
        self.shared_cache = {}  # (structure, structure) pairs already searched for a shared structure
        self.recast = {}        # (concept, relation, other) -> the relation it is written as instead
        self.inert = set()      # ids that are not concepts (a world's "nothing changed"): no part of structure
        self.tellers = {}       # (concept, relation, other) -> who told it (written by the world the mind lives in)
        self.belied = []        # (tick, teller, concept): told receipts the world contradicted
        self.progress = {}      # concept -> progress momentum (the user, 2026-10-24): an investigation that
                                # just got an outcome keeps its pull to follow it up; fades by half-life

    # ---- reading ------------------------------------------------------------------------------

    def add(self, c, rel, other, how, w=1.0):
        if c is None or other is None or c == other or (c, rel, other) in self.refuted:
            return
        stored = self.__dict__.get("dormant_rel")
        if stored:   # a stored concept written to again is woken as it was (Params.dormancy)
            for x in (c, other):
                if x in stored:
                    self.rel[x] = stored.pop(x)
        rel = self.recast.get((c, rel, other), rel)   # an observed-only link is written as co-occurrence
        e = self.rel.setdefault(c, {}).setdefault((rel, other), [0.0, 0.0, 0.0])
        e[self.HOW[how]] += w
        self.changed(c)
        self.log.append((self.mind.t, f"{how}:{rel}", (c, other)))

    def changed(self, c):
        """A concept's relations were written or changed in place: what Abstract reads of it is refreshed when next read (edges,
        funding_index). Every write goes through add; the few changes made in place call this themselves."""
        cache = _EDGE_CACHE.get(self)
        if cache is not None:
            cache["dirty"].add(c)

    def _edge_refresh(self):
        """The per-concept cache brought up to date: the concepts marked changed are read again; all of them if the inert or stored
        concepts changed (a link to one is left out of what Abstract reads), or on the first read. -> the cache."""
        cache = _EDGE_CACHE.get(self)
        stored = self.__dict__.get("dormant_rel") or {}
        snap = (frozenset(self.inert), frozenset(stored))
        if cache is None or cache["snap"] != snap:
            cache = dict(contrib={}, fund={}, dirty=set(), snap=snap, gen=(cache["gen"] + 1) if cache else 0)
            _EDGE_CACHE[self] = cache
            todo = list(self.rel)
        else:
            todo = cache["dirty"]
            if not todo:
                return cache
        inert, contrib, fund = self.inert, cache["contrib"], cache["fund"]
        held = (self.mind.p.held_edges and getattr(self.mind, "territory", None)
                and tuple(self.mind.territory.rows)) or ()   # (Params.held_edges, as edges_full)
        held_set = set(held)
        for c in todo:
            rels = self.rel.get(c)
            if rels is None:
                contrib.pop(c, None)
                fund.pop(c, None)
                continue
            out, ix = set(), {}
            for (r, o), e in rels.items():
                k = (c, r, concept_of(o) or o)
                ix[k] = ix.get(k, 0) + e[0] + e[2] + 0.5 * e[1]   # (as funding_index_full: summed in the register's own order)
                f = e[0] + e[2] + 0.5 * e[1]
                hx = held and 0 < f and r in ("causes", "caused_by") \
                    and _under_any(c if r == "caused_by" else o, held_set)
                if (f < 1.0 and not hx) or o.startswith("[") or o in inert or c in inert or o in stored:
                    continue
                c_, o_ = concept_of(c) or c, concept_of(o) or o
                if c_ == o_:
                    continue
                if r == "caused_by":
                    out.add(("causes", o_, c_))
                elif r in self.SHAPE or r in ("forces", "reaches"):
                    out.add((r, c_, o_))
            if out:
                contrib[c] = out
            else:
                contrib.pop(c, None)
            fund[c] = ix
        cache["dirty"] = set()
        cache["gen"] += 1
        return cache

    def release(self, c, r):
        """Params.acceptance: the mind lets a question go: slot r of c stays open in the SOV, but it is not asked, its experiments are
        not offered, and a question standing on it leaves the pool; it pulls again when its funding changes (something new)."""
        rel = self.__dict__.setdefault("released", {})
        if (c, r) in rel:
            return
        rel[(c, r)] = self.funding(c, r)
        for q, (c2, r2) in list(self.questions.items()):
            if (c2, r2) == (c, r):
                self.mind.pool.pop(q, None)
                del self.questions[q]
        self.log.append((self.mind.t, "released", (c, r)))

    def add_imagined(self, c, rel, other):
        """Params.dreams: a relation the mind has only dreamed, kept in the SOV as structure marked imagined (SOV's Posit seeds the
        imagination register). It funds nothing: funding() and level() don't read it (the firewall, README: "nothing imagined reaches
        the funded web"); it is there for the next dream and for waking life to fund."""
        if c is None or other is None or c == other:
            return
        imagined = self.__dict__.setdefault("imagined", {})
        imagined.setdefault(c, {})[(rel, other)] = imagined.get(c, {}).get((rel, other), 0) + 1

    def open_structure(self, c):
        """Params.dreams: the slots of c still open counting dreamed structure as well as funding: a slot is filled when it is funded,
        or when a dream has given it structure (imagined relations of that type). What a dream can close, and waking life must fund."""
        imagined = self.__dict__.get("imagined", {}).get(c, {})
        dreamt = {r for r, _ in imagined}
        if "conditioned_by" in dreamt:   # c's conditions slot holds what conditions it, as funding() reads it (first the other way round,
            dreamt.add("conditions")     # and a dream's conditions never closed the slot)
        return tuple(r for r in self.RELS if self.funding(c, r) < 1.0 and r not in dreamt)

    def funding(self, c, rel):
        """Funding of one relation type: lived and worked-out receipts at full weight, told at half. A
        concept's conditions slot holds what conditions it too (conditioned_by, written by a split or by
        experiments that found a change not to matter)."""
        rels = (rel, "conditioned_by") if rel == "conditions" else (rel,)
        told = self.mind.p.credulity   # temperament (Params.credulity; 0.5: "told at half")
        acted = self.__dict__.get("acted_on", set()) if rel == "conditions" else set()   # (Params.acted_on_conditions: not an answer to
        return sum(e[0] + e[2] + told * e[1] for (r, o), e in self.rel.get(c, {}).items()   # "what else conditions it?")
                   if r in rels and (c, o) not in acted)

    def level(self, c):
        """How well the concept is understood: the mean over relation types of their funding, capped
        at sov_m0 each, as a share of sov_m0."""
        m0 = self.mind.p.sov_m0
        return sum(min(1.0, self.funding(c, r) / m0) for r in self.RELS) / len(self.RELS)

    def open_slots(self, c):
        return tuple(r for r in self.RELS if self.funding(c, r) < 1.0)

    def needed(self, c):
        """The open slots a served concept is paid for (step 3: only what its ownership slot needs; first
        any open slot, and a change served for what moves it, already known, held the top asking its
        role, which no experiment answers). None where the mind has no territory: every open slot."""
        served = self.mind.territory.served
        if served is None:
            return None
        return tuple(r for r in served.get(c, (0.0, ()))[1] if self.funding(c, r) < 1.0)

    def needed_openness(self, c):
        """How open the relations a served concept is paid for are, 0..1."""
        rs = self.mind.territory.served.get(c, (0.0, ()))[1]
        m0 = self.mind.p.sov_m0
        return sum(1 - min(1.0, self.funding(c, r) / m0) for r in rs) / len(rs) if rs else 0.0

    def relations(self, c):
        """The filled relations: relation -> [(other, funding, provenance)]."""
        out = {}
        for (r, o), e in self.rel.get(c, {}).items():
            how = max(self.HOW, key=lambda h: e[self.HOW[h]])
            out.setdefault(r, []).append((o, round(e[0] + e[2] + 0.5 * e[1], 2), how))
        return out

    _KIND_COMMIT = _re_counted.compile(r"^commit_push:potential_(.+?)_\d{3} ")
    _KIND_MOVE = _re_counted.compile(r"^\d{3} [a-h][1-8][a-h][1-8][qrbn]?_push:")
    _KIND_PUSH = _re_counted.compile(r"^([a-z]+)_push:")   # (Params.kind_pushes)

    def qk(self, x):
        """Params.kind_counts: the kind a concept's raw records are counted under — a commitment's effect, "kind:move" for a move, any
        other (and a split half) itself."""
        if not self.mind.p.kind_counts or "|" in x:
            return x
        memo = self.__dict__.setdefault("_qk_memo", {})
        k = memo.get(x)
        if k is None:
            m = self._KIND_COMMIT.match(x)
            k = f"kind:commit:{m.group(1)}" if m else ("kind:move" if self._KIND_MOVE.match(x) else x)
            if k == x and self.mind.p.kind_pushes:   # (Params.kind_pushes: a `<verb>_push:` option by its verb)
                mp = self._KIND_PUSH.match(x)
                if mp:
                    k = f"kind:{mp.group(1)}"
            if len(memo) > 200000:
                memo.clear()
            memo[x] = k
        return k

    def drop_option_records(self):
        """Params.kind_counts, once: the options' raw records kept by their own names (never read again: evidence reads kinds) let go."""
        spec = lambda x: isinstance(x, str) and self.qk(x) != x and not x.startswith("kind:")
        for name in ("follows", "together", "late", "late_by"):
            d = self.__dict__.get(name)
            if not d:
                continue
            for a in [a for a in d if spec(a)]:
                del d[a]
            for row in d.values():
                for b in [b for b in row if spec(b)]:
                    del row[b]
        for name in ("arrivals", "held_ticks"):
            d = self.__dict__.get(name)
            if d:
                for a in [a for a in d if spec(a)]:
                    del d[a]
        t = self.__dict__.get("touched")
        if t:
            gone = {pr for pr in t if any(spec(x) for x in pr)}
            t -= gone
            self.touched_by = None   # (rebuilt from the touched pairs)
            self.touched_by_n = None
        self._option_records_dropped = True

    def touch(self, a, b):
        """A pair of concepts now has a raw record that can count as evidence (records only grow, so it stays touched)."""
        ca, cb = concept_of(a) or a.split("|")[0], concept_of(b) or b.split("|")[0]
        if self.mind.p.kind_counts:   # (Params.kind_counts: the pair of kinds)
            ca, cb = self.qk(ca), self.qk(cb)
        if ca != cb:
            pair = frozenset((ca, cb))
            touched = self.__dict__.setdefault("touched", set())
            if pair not in touched:
                by = self.partners_index()   # (read before the pair is added: an index that has fallen behind is rebuilt first)
                touched.add(pair)
                by.setdefault(ca, set()).add(cb)
                by.setdefault(cb, set()).add(ca)
                self.touched_by_n = len(touched)

    def partners_index(self):
        """concept -> the concepts it has a touched pair with (built from the touched pairs if missing: a checkpoint saved before it)."""
        by = self.__dict__.get("touched_by")
        touched = self.__dict__.get("touched", ())
        if by is None or self.__dict__.get("touched_by_n") != len(touched):   # missing, or behind the touched pairs (a register written
            # by code that kept no index, e.g. a checkpoint saved by an older molecules.py): built again
            by = {}
            for pair in self.__dict__.get("touched", ()):
                a, b = tuple(pair)
                by.setdefault(a, set()).add(b)
                by.setdefault(b, set()).add(a)
            self.touched_by, self.touched_by_n = by, len(touched)
        return by

    def partners(self, c):
        return self.partners_index().get(c, ())

    def evidence(self, c, k):
        """What the raw records say relates concept c and known k (not yet worked out)."""
        mind, ev = self.mind, []
        ca, kb = concept_of(c) or c.split("|")[0], concept_of(k) or k.split("|")[0]
        q = self.qk if mind.p.kind_counts else (lambda x: x)   # (Params.kind_counts: the records are the kinds')
        if mind.p.kind_counts:
            if ca != kb and q(ca) == q(kb):   # two options of one kind: no raw record between them (the kind's own isn't theirs)
                a = mind.exp[0].get(frozenset((c, k)))
                return [("co_occurs", sum(a) - sum(PRIOR))] if a is not None and sum(a) - sum(PRIOR) >= 2 else ev
            ca, kb = q(ca), q(kb)
        if ca != kb and not self.__dict__.get("_no_quick_no") and frozenset((ca, kb)) not in self.__dict__.get("touched", ()):
            m = mind.pool.get(k)   # no raw record of 2 or more between them, so no test can pass, however many ticks go by: nothing
            if m is None or c not in m.parts:   # (only a part's role in its composite needs no record; first every test was run
                return ev                       # for every pair: 3 million calls in 400 late tetris slices)
        kc = concept_of(k) or k
        a = mind.exp[0].get(frozenset((c, k)))
        if a is not None and sum(a) - sum(PRIOR) >= 2:
            ev.append(("co_occurs", sum(a) - sum(PRIOR)))
        # causes: k is perceived on the tick after c is perceived (arrivals, not slot wins: a thought
        # that stays in the pool wins every tick), reliably (at least 60% of c's arrivals) and at least
        # twice as often as k at all (first 1.5x with no reliability floor: noise that happened to
        # precede a chain passed)
        ticks = max(1, mind.t)
        for src, dst, rel in ((c, k, "causes"), (k, c, "caused_by")):
            best = 0
            for s_ in self.readings(src):   # a split concept is also judged by each of its halves
                for d_ in self.readings(dst):
                    s_, d_ = q(s_), q(d_)
                    n, m = self.follows.get(s_, {}).get(d_, 0), self.arrivals.get(s_, 0)
                    if n >= 2 and m and n / m >= 0.6 and n / m >= 2 * self.arrivals.get(d_, 0) / ticks:
                        best = max(best, n)
            if best:
                ev.append((rel, best))
        if mind.p.predecessor_evidence:   # read against the rarer event's arrivals: what k comes with, or right after
            together = self.__dict__.get("together", {})
            cq, kq = q(c), q(k)
            for kind, n in (("co_occurs", together.get(cq, {}).get(kq, 0)), ("causes", self.follows.get(cq, {}).get(kq, 0))):
                m_k = self.arrivals.get(kq, 0)
                if n >= 2 and m_k and n / m_k >= 0.6 and n / m_k >= 2 * self.arrivals.get(cq, 0) / ticks                         and not any(r == kind for r, _ in ev):
                    ev.append((kind, n))
        if mind.p.held_evidence and not any(r in ("causes", "caused_by") for r, _ in ev):   # later, while it held (Params.held_evidence)
            late = self.__dict__.get("late", {})
            for src, dst, rel in ((q(c), q(k), "causes"), (q(k), q(c), "caused_by")):
                n = late.get(src, {}).get(dst, 0)
                m_s, m_d = self.arrivals.get(src, 0), self.arrivals.get(dst, 0)
                share = self.__dict__.get("held_ticks", {}).get(src, 0) / ticks   # how much of the time src held: chance alone
                # reliable from either side, as the next-tick evidence is (n / src's arrivals) and predecessor_evidence (n / dst's), and
                # more than chance: dst comes while src holds at least twice as often as src holds at all (as the next-tick test's 2x)
                if n >= 2 and ((m_s and n / m_s >= 0.6 and n / m_s >= 2 * m_d / ticks) or
                               (m_d and n / m_d >= 0.6 and n / m_d >= 2 * share)):
                    ev.append((rel, n))
        m = mind.pool.get(k)
        if m is not None and c in m.parts:
            ev.append(("role", 1.0))
        return ev

    def most_answerable(self, c):
        """The open slot of c with the most evidence already waiting in the records (summed over the
        knowns in the pool and the facts register), as a question id; ties in relation order. None
        when every open slot already has a standing question."""
        mind = self.mind
        knowns = [x.id for x in mind.pool.values() if concept_of(x.id)] + [m.id for m in mind.facts.values()]
        need = self.needed(c)
        waiting = {r: 0.0 for r in (self.open_slots(c) if need is None else need) if f"q:{r}:{c}" not in self.questions}
        for k in knowns:
            for r, strength in self.evidence(c, k):
                if r in waiting:
                    waiting[r] += strength
        for r in waiting:   # what an analogy predicts is also evidence waiting
            waiting[r] += self.expect.get((c, r), 0.0)
        if mind.inquiry:    # and a slot an experiment can answer is answerable (first: questions no
            for r in waiting:   # experiment could answer, role for an action, took the attention)
                if mind.inquiry.suggest(r, c):
                    waiting[r] += 1.0
        served = mind.territory.served
        if served is not None and c in served:   # the slot that pays for it points the question (step 3)
            for r in served[c][1]:
                if r in waiting:
                    waiting[r] += 2.0
        dom = mind.phases.dominant() if mind.phases else None
        if dom:   # the phase points the question (sec. 5h): its slots first
            for r in Phases.STEER.get(dom[0], ()):
                if r in waiting:
                    waiting[r] += 2.0
        if not waiting:
            return None
        best = max(waiting, key=lambda r: (waiting[r], -self.RELS.index(r)))
        return f"q:{best}:{c}"

    def readings(self, c):
        """c, and the halves of c if it has been split."""
        meta = self.mind.meta
        if meta and c in meta.splits:
            return [c, meta.splits[c]["yes"], meta.splits[c]["no"]]
        return [c]

    def hold_evidence(self, now):
        """Params.held_evidence: each arrival that is a fact the mind holds is followed while it holds; what arrives two or more ticks
        later in that time is recorded against it (once per holding), with what arrived in between (the carrier), read from one log of
        arrivals by tick (first a growing set per held fact: a filled cell holds for a whole game, and a slice took 1.2 s). One tick
        later is `follows`' own record."""
        mind = self.mind
        facts = {m.id for m in mind.facts.values()}
        now = {y for y in now if y in facts}   # facts of the world only (first every arrival, and the mind's own candidate wants,
        # subwant:..., were recorded as coming after "aligning" and in between)
        log = self.__dict__.setdefault("arrived_log", {})    # tick -> the facts that arrived then
        held = self.__dict__.setdefault("held_since", {})    # x -> (tick it arrived, what came later while it held)
        late = self.__dict__.setdefault("late", {})          # x -> y -> holdings of x in which y arrived later
        late_by = self.__dict__.setdefault("late_by", {})    # y -> x -> the same, read from y's side
        between = self.__dict__.setdefault("between", {})    # (x, y) -> [what arrived between them, each time]
        ticks_held = self.__dict__.setdefault("held_ticks", {})   # x -> ticks it has held (chance, for the evidence)
        for x in facts:
            ticks_held[x] = ticks_held.get(x, 0) + 1
        for x in list(held):
            if x not in facts:   # no longer holds: what it can be followed by ends here
                del held[x]
                continue
            t0, came = held[x]
            for y in sorted(now):
                if y != x and y not in came and mind.t - t0 >= 2:
                    came.add(y)
                    late.setdefault(x, {})[y] = late.get(x, {}).get(y, 0) + 1
                    if late[x][y] >= 2:
                        self.touch(x, y)
                    late_by.setdefault(y, {})[x] = late_by.get(y, {}).get(x, 0) + 1
                    since = set().union(*(log.get(t, ()) for t in range(t0 + 1, mind.t)))
                    between.setdefault((x, y), []).append(frozenset(since - {x, y}))
        for x in now:
            if x in facts and x not in held:
                held[x] = (mind.t, set())
        log[mind.t] = frozenset(now)
        first = min((t0 for t0, _ in held.values()), default=mind.t)
        for t in [t for t in log if t < first]:   # no holding reaches back past the oldest: forgotten
            del log[t]

    def held_conditions(self, x, y):
        """Params.held_evidence: what arrived between x and y every time y came while x held (needs two such times)."""
        times = self.__dict__.get("between", {}).get((x, y), [])
        return sorted(frozenset.intersection(*times)) if len(times) >= 2 else []

    def related(self, c, k):
        memo = getattr(self.mind, "_related_memo", None)   # set only while imagined tournaments run (Mind.imagined_winners)
        if memo is not None:
            key = (c, k)
            if key not in memo:
                memo[key] = k == c or (concept_of(k) == c) or bool(self.evidence(c, k))
            return memo[key]
        return k == c or (concept_of(k) == c) or bool(self.evidence(c, k))

    # ---- each tick ------------------------------------------------------------------------------

    def observe(self, rec):
        mind = self.mind
        now = {i for i in mind.perceived if concept_of(i)}
        if mind.p.wants_not_arrivals:   # a want held is not perceived arriving (only its news is)
            now -= getattr(mind, "held_wants", set())
        if mind.meta:   # also counted as the half of a split each was read as (per-reading counts)
            now |= {mind.meta.reading(i) for i in now}
        if mind.p.kind_counts:   # (Params.kind_counts: the options counted by kind; their old records by name let go once)
            if not self.__dict__.get("_option_records_dropped"):
                self.drop_option_records()
                self.last = {self.qk(x) for x in self.last}
            now = {self.qk(i) for i in now}
        for i in now:
            self.arrivals[i] = self.arrivals.get(i, 0) + 1
        for a in self.last:
            for b in now:
                self.follows.setdefault(a, {})[b] = self.follows.get(a, {}).get(b, 0) + 1
                if self.follows[a][b] >= 2:
                    self.touch(a, b)
        if mind.p.predecessor_evidence:   # what arrived together in this slice
            together = self.__dict__.setdefault("together", {})
            for a in now:
                row = together.setdefault(a, {})
                for b in now:
                    if b != a:
                        row[b] = row.get(b, 0) + 1
                        if row[b] >= 2:
                            self.touch(a, b)
        if mind.p.held_evidence:
            self.hold_evidence(now)
        self.before, self.last = self.last, now
        for i, f in rec["filled"]:                       # a filler has a role in what it filled
            self.add(concept_of(f), "role", i, "worked")
        for _, x, y, b in rec["formed"]:                 # parts have a role in their composite
            for part in (x, y):
                self.add(concept_of(part), "role", f"[{x}+{y}|{b}]", "worked", 0.5)
        # an SOV molecule that wins a slot works out its concept's relations with what is at hand: the
        # knowns in the pool and what was perceived in the last two ticks (first: only a known it won
        # together with as a bound pair, which a thing that arrived a tick ago rarely is)
        at_hand = {i for i in mind.pool if concept_of(i)} | self.last | self.before
        for sov in [i for i in rec["reached"] if i.startswith("sov:") and i in mind.pool]:
            c = sov[4:]
            here = at_hand
            if mind.p.held_evidence:   # what came while c held, and what held when c came, are at hand in memory (Params.held_evidence)
                here = at_hand | set(self.__dict__.get("late", {}).get(c, {})) | set(self.__dict__.get("late_by", {}).get(c, {}))
            for k in sorted(here - {c}):
                for rel, strength in self.evidence(c, k):
                    if rel in ("causes", "caused_by") and self.kind(c) == "act" and self.kind(concept_of(k) or k) == "act":
                        continue   # a potential force does not cause another: two invitations perceived one
                                   # after the other are not a cause (first worked out, and an untried
                                   # push's causes slot read filled, so its unclaimed slot was parked)
                    if (rel, k) not in self.rel.get(c, {}) or self.rel[c][(rel, k)][2] < 1.0:
                        self.add(c, rel, k, "worked", min(1.0, strength / 2))
                    if mind.p.held_evidence and rel in ("causes", "caused_by"):   # what came in between every time conditions the cause
                        x, y = (c, k) if rel == "causes" else (k, c)
                        for cond in self.held_conditions(x, y):
                            if ("conditioned_by", cond) not in self.rel.get(x, {}):
                                self.add(cond, "conditions", x, "worked", min(1.0, strength / 2))
                                self.add(x, "conditioned_by", cond, "worked", min(1.0, strength / 2))
        # SOV molecules: keep their sites at the open slots; an understood one leaves. SOV molecules and
        # questions fade unless their concept is in play (perceived or holding a slot) and are
        # refreshed while it is: winning their own slots kept them from decaying, so the first
        # concepts worked on held the track forever. A question that fades is forgotten (can be
        # asked again later).
        in_play = {concept_of(i) for i in set(mind.perceived) | set(rec["reached"]) if concept_of(i)}
        for q in [q for q in self.questions if mind.inquiry and q not in mind.pool and q not in mind.boxes]:
            del self.questions[q]   # faded and swept from the pool: forgotten, so it can be asked again
                                    # (first left standing, and a push's conditions question, swept
                                    # out, blocked its SOV from ever asking it again). Only in an acting
                                    # mind so far: in the designed worlds' minds it moved T34, T49-T51
                                    # (REORG.md step 3, open)
        for c in list(self.progress):   # progress momentum fades by its half-life without new outcomes
            self.progress[c] *= 0.5 ** (1 / mind.p.h0)
            if self.progress[c] < mind.p.floor:
                del self.progress[c]
        for i in [i for i in mind.pool if is_sov(i)]:
            c = i[4:] if i.startswith("sov:") else i.split(":", 2)[2]
            # in an acting mind a question is not refreshed: posed, it decays by its half-life (its
            # experiments carry it meanwhile), leaving the top to SOVs with questions to pose (first refreshed
            # while its concept was in play; a potential force is perceived every tick, so standing
            # questions held the SOV track's top 269 ticks of 300 and SOVs reached it 29 times)
            asked = mind.inquiry and i in self.questions   # (any question: one with no experiment, a role
            served = mind.territory.served                  # or a change's cause, held the top just as well)
            alive = (c in served) if served is not None else (c in in_play)   # step 3: refreshed while a slot
            if alive and not asked:                                           # it serves is open
                mind.pool[i].act = 1.0
            else:
                mind.pool[i].act *= 0.5 ** (1 / mind.p.h0)
            if mind.pool[i].act < mind.p.floor:
                del mind.pool[i]
                self.questions.pop(i, None)
                continue
            if i.startswith("sov:"):
                need = self.needed(c)
                open_ = self.open_slots(c) if need is None else need
                if not open_:
                    del mind.pool[i]
                    rec["closed"].append(i)
                else:
                    mind.pool[i].sites = tuple(f"{r}?{c}" for r in open_)
        # at the top, an SOV molecule poses a question per open slot
        for i in rec["levels"][-1]["winners"]:
            if i.startswith("sov:") and i in mind.pool:
                c = i[4:]
                q = self.most_answerable(c)
                if q is not None and (c, q.split(":")[1]) in self.__dict__.get("released", {}):   # let go: not asked (Params.acceptance)
                    q = None
                if q is not None:
                    r = q.split(":")[1]
                    self.questions[q] = (c, r)
                    mind.pool[q] = clause(q, tags=("question", f"about:{c}"), sites=(f"{r}?{c}",))
                    rec["questions"].append(q)
                    mind.spend()   # a question posed is a thought (Params.mental_energy)
        # a question closes when the register fills its slot
        for q, (c, r) in list(self.questions.items()):
            if self.funding(c, r) >= 1.0:
                if q in mind.pool:
                    del mind.pool[q]
                    rec["closed"].append(q)
                b = mind.boxes.get(q)
                if b is not None:
                    b["parked"] = False
                    b["keys"] = {}
                del self.questions[q]
                self.log.append((mind.t, "answered", q))
        for (c_, r_), f0 in list(self.__dict__.get("released", {}).items()):   # something new about a released slot: it pulls again
            if self.funding(c_, r_) > f0:
                del self.released[(c_, r_)]
                self.log.append((mind.t, "unreleased", (c_, r_)))
        self.upkeep()
        self.analogize(rec)
        # concepts that matter (the user, 2026-10-22): in an outcome, a surprise, a goal or a conflation.
        # Step 3 (REORG.md): what an open ownership slot serves, where the mind has a territory; the
        # triggers stand only where its register is empty
        meta = mind.meta
        served = mind.territory.served
        if served is not None:
            self.matters = set(served)
        for i in ([] if served is not None else rec["reached"]):
            c = concept_of(i)
            if c is None or c in self.matters or i not in mind.pool:
                continue
            if max(mind.S.get(i, 0.0), mind.S_prev.get(i, 0.0)) >= 0.8 or "goal" in mind.pool[i].tags \
                    or (meta and (meta.outcomes.get(i) or c in meta.splits or f"meta:conflated:{i}" in meta.watch)):
                self.matters.add(c)
        # what leads to something that matters also matters: mattering spreads backward along
        # worked-out causes and conditions links (my extension of the user's rule)
        for c, rels in list(self.rel.items()):
            for (r, o), e in rels.items():
                if e[0] + e[2] + 0.5 * e[1] < 1.0:
                    continue
                src = o if r == "caused_by" else c if r in ("causes", "conditions") else None
                dst = c if r == "caused_by" else o if r in ("causes", "conditions") else None
                if src and dst and (concept_of(dst) or dst) in self.matters and concept_of(src):
                    self.matters.add(concept_of(src))
        # the dominant phase points attention at its anchor first (sec. 5h)
        dom = mind.phases.dominant() if mind.phases else None
        cued = 0
        if dom and concept_of(dom[1]) and f"sov:{concept_of(dom[1])}" not in mind.pool and self.open_slots(concept_of(dom[1])):
            c = concept_of(dom[1])
            mind.pool[f"sov:{c}"] = clause(f"sov:{c}", tags=("sov", f"about:{c}"), sites=tuple(f"{r}?{c}" for r in self.open_slots(c)))
            self.matters.add(c)
            cued = 1
        # an ownership instance at the top reaches the concepts it serves (step 3, the `serves` link):
        # their SOVs are cued, most paid first (first only a concept's own instance winning the top
        # cued one, and with the invitations no longer winning, the lid's control slot held the top
        # with no SOV to work for it)
        if served is not None:
            for i in rec["levels"][-1]["winners"]:
                for c in sorted(mind.territory.serves_of.get(i, ()), key=lambda c: (-served[c][0], c)):
                    if cued >= mind.p.sov_cues or f"sov:{c}" in mind.pool or not self.needed(c):
                        continue
                    mind.pool[f"sov:{c}"] = clause(f"sov:{c}", tags=("sov", f"about:{c}"),
                                                   sites=tuple(f"{r}?{c}" for r in self.needed(c)))
                    cued += 1
        # a concept in play: an instance that matters won the top while the concept has open slots
        for i in rec["levels"][-1]["winners"]:
            c = concept_of(i)
            if c is None or c not in self.matters or f"sov:{c}" in mind.pool or cued >= mind.p.sov_cues:
                continue
            need = self.needed(c)
            open_ = self.open_slots(c) if need is None else need
            if open_:
                mind.pool[f"sov:{c}"] = clause(f"sov:{c}", tags=("sov", f"about:{c}"),
                                               sites=tuple(f"{r}?{c}" for r in open_))
                cued += 1

    # ---- structure: matching, analogy, transfer -------------------------------------------------
    #
    # A structure is the graph of funded relations (funding >= 1) between concepts: edges typed and
    # directed (causes: a -> b, with caused_by folded in as its inverse; conditions: a -> b; role:
    # part -> whole). Co-occurrence is left out of matching: co-wins are noisy and would make two
    # otherwise identical worlds differ. Matching is content-free: a mapping of nodes that preserves
    # every typed edge, never looking at what a concept is.

    SHAPE = ("causes", "conditions", "role", "enables", "prevents")   # a condition's polarity too (2026-10-23)
    MAX_SHARED = 5   # largest shared sub-structure searched for (patterns so far are 2-3 links)

    def edges(self):
        """What Abstract reads (edges_full): kept per concept and refreshed where it changed (Understanding.changed; first every relation
        was scanned every call, ~120,000 in a late go mind, twice a tick). GERUNDELLE_FULL_EDGES=1: the full scan; GERUNDELLE_EDGE_CHECK=1:
        both, compared."""
        if _FULL_EDGES:
            return self.edges_full()
        cache = self._edge_refresh()
        out = set().union(*cache["contrib"].values()) if cache["contrib"] else set()
        polar = {b for r, _, b in out if r in ("enables", "prevents")}
        result = {e for e in out if not (e[0] == "conditions" and e[2] in polar)}
        if _EDGE_CHECK:
            full = self.edges_full()
            assert result == full, ("edges differ", len(result), len(full), list(result ^ full)[:5])
        return result

    def edges_full(self):
        out = set()
        held = (self.mind.p.held_edges and getattr(self.mind, "territory", None)
                and tuple(self.mind.territory.rows)) or ()   # Params.held_edges: an edge about what the register holds is
        held_set = set(held)
        # in the structure by what it is about, not how often (the floor here was the TRUE gate: the core's exemption sat
        # downstream of it, and a danger edge funded 0.7 never became an edge at all; balance, 2026-11-16)
        for c, rels in self.rel.items():
            stored = self.__dict__.get("dormant_rel") or ()
            for (r, o), e in rels.items():
                f = e[0] + e[2] + 0.5 * e[1]
                hx = held and 0 < f and r in ("causes", "caused_by") \
                    and _under_any(c if r == "caused_by" else o, held_set)
                if (f < 1.0 and not hx) or o.startswith("[") or o in self.inert or c in self.inert or o in stored:
                    continue   # (a link to a stored concept is out of what Abstract sees while it is stored: Params.dormancy)
                c_, o_ = concept_of(c) or c, concept_of(o) or o   # a half counts as its concept
                if c_ == o_:
                    continue
                if r == "caused_by":
                    out.add(("causes", o_, c_))
                elif r in self.SHAPE or r in ("forces", "reaches"):   # (has a force on: Params.force_predictions' prediction SOVs; reaches:
                    # Params.reach_relations, what a push's force reaches; both for Abstract)
                    out.add((r, c_, o_))
        # a condition with a polarity is seen by its polarity (first: both, and analogy kept matching
        # the bare condition, so a latch that prevents still matched a cable that enables)
        polar = {b for r, _, b in out if r in ("enables", "prevents")}
        return {e for e in out if not (e[0] == "conditions" and e[2] in polar)}

    @staticmethod
    def components(edges):
        nodes = sorted({x for _, a, b in edges for x in (a, b)})
        parent = {n: n for n in nodes}

        def find(n):   # (the path walked is shortened as it goes: first it was walked whole every time, and in a tetris mind with
            root = n   # hundreds of concepts the chains grew long, 30 s of 183 in 400 slices; the same groups either way)
            while parent[root] != root:
                root = parent[root]
            while parent[n] != root:
                parent[n], n = root, parent[n]
            return root
        for _, a, b in edges:
            parent[find(a)] = find(b)
        groups = {}
        for n in nodes:
            groups.setdefault(find(n), set()).add(n)
        by_root = {}   # each link to its group in one pass (first every link was scanned for every group)
        for e in edges:
            by_root.setdefault(find(e[1]), set()).add(e)
        return [(frozenset(g), frozenset(by_root.get(r, ()))) for r, g in groups.items()]

    @staticmethod
    def embed(p_nodes, p_edges, g_nodes, g_edges, exact=False, first=False, pk=None, gk=None, limit=None):
        """embed_py (below), run in Rust when gerundelle_fast is installed (gerundelle_fast/src/lib.rs: the same mappings in the same
        order; the user, 2026-11-11: "try moving a settled kernel to Rust"). The Python runs instead when the extension is missing, when
        GERUNDELLE_PURE=1, or for input the Rust doesn't take exactly (a name or kind that isn't a string, a node listed twice)."""
        if _FAST is not None:
            p_list, g_list = list(p_nodes), list(g_nodes)
            if len(set(p_list)) == len(p_list) and len(set(g_list)) == len(g_list):
                try:
                    p_kinds = [pk(n) for n in p_list] if pk is not None else None
                    g_kinds = [gk(n) for n in g_list] if pk is not None else None
                    out = _FAST.embed(p_list, list(p_edges), g_list, list(g_edges), bool(exact), bool(first), p_kinds, g_kinds,
                                      int(limit or 0))
                    return [dict(pairs) for pairs in out]
                except TypeError:   # a name or a kind the Rust can't carry: the Python, exactly as before
                    pass
        return Understanding.embed_py(p_nodes, p_edges, g_nodes, g_edges, exact, first, pk, gk, limit)

    @staticmethod
    def embed_py(p_nodes, p_edges, g_nodes, g_edges, exact=False, first=False, pk=None, gk=None, limit=None):
        """Every injective mapping of pattern nodes to graph nodes that preserves each typed pattern
        edge (exact: same size and no extra graph edges among the image). Deterministic order.
        first: stop at the first (callers that use only it; enumerating all of them on a hub took
        two minutes a tick in the calculator world). pk, gk: the kind of a pattern node and of a
        graph node; a node maps only to one of its kind (an action only to an action)."""
        order = sorted(p_nodes, key=lambda n: (-sum(n in (a, b) for _, a, b in p_edges), n))
        g_sorted = sorted(g_nodes)
        found = []

        def ok(m):
            for r, a, b in p_edges:
                if a in m and b in m and (r, m[a], m[b]) not in g_edges:
                    return False
            return True

        def go(i, m):
            if first and found or limit and len(found) >= limit:
                return
            if i == len(order):
                if exact:
                    image = set(m.values())
                    inv = {v: k for k, v in m.items()}
                    extra = [e for e in g_edges if e[1] in image and e[2] in image and (e[0], inv[e[1]], inv[e[2]]) not in p_edges]
                    if extra or len(g_nodes) != len(p_nodes):
                        return
                found.append(dict(m))
                return
            for g in g_sorted:
                if g in m.values() or (pk is not None and pk(order[i]) != gk(g)):
                    continue
                m[order[i]] = g
                if ok(m):
                    go(i + 1, m)
                del m[order[i]]
        go(0, {})
        return found

    def match(self, target):
        """How much of a target structure (typed edges over abstract role names) the register
        preserves: the best share of target edges kept by any injective mapping of roles to
        concepts, with that mapping."""
        g_edges = self.edges()
        g_nodes = sorted({x for _, a, b in g_edges for x in (a, b)})
        roles = sorted({x for _, a, b in target for x in (a, b)})
        best = (0.0, None)
        if len(g_nodes) < len(roles):
            return best

        def go(i, m):
            nonlocal best
            if i == len(roles):
                kept = sum((r, m[a], m[b]) in g_edges for r, a, b in target) / len(target)
                if kept > best[0]:
                    best = (kept, dict(m))
                return
            for g in g_nodes:
                if g not in m.values():
                    m[roles[i]] = g
                    go(i + 1, m)
                    del m[roles[i]]
        go(0, {})
        return best

    def upkeep(self):
        """The register's own upkeep each tick (like SOV's Anneal and Archaise, applied by the economy,
        not the organism). Retract: a relation worked out from the records that the records no
        longer support is withdrawn, licensed by the failing evidence (first done only when the
        concept's SOV molecule won a slot, so a link written early on tiny counts could outlive its
        evidence). An abstract structure drops a member whose relations no longer all hold, and
        dissolves below two members, so it can re-form."""
        mind = self.mind
        liens = self.__dict__.get("liens", {})   # (c, rel, o) -> the structure it rests on (a transitive accrual, SOV's Constrain)
        holds = self.__dict__.get("lien_holds")   # whether that structure still holds, as the mind's world reads its concepts
        for c, rels in (self.rel.items() if mind.p.retract else ()):   # (ablation, Params.retract: nothing withdrawn; the abstracts' upkeep below stays)
            for (rel, o), e in rels.items():
                if rel in ("causes", "caused_by", "co_occurs") and e[2] > 0:
                    lien = liens.get((c, rel, o))
                    if lien is not None and holds is not None:   # resting on a lien: withdrawn when what it rests on no longer holds
                        if holds(lien):                          # (first it was checked against c's own records, which a relation
                            continue                             # carried by structure has none of, and every one was withdrawn
                        e[2] = 0.0                               # the tick after it was written; warpchess rung 4, the user's pawn)
                        self.changed(c)
                        self.log.append((mind.t, f"retract:{rel}", (c, o)))
                    elif rel not in {r for r, _ in self.evidence(c, o)}:
                        e[2] = 0.0
                        self.changed(c)
                        self.log.append((mind.t, f"retract:{rel}", (c, o)))
        edges = self.edges()
        for a in list(self.abstracts):
            a["members"] = [m for m in a["members"] if all((r, m[x], m[y]) in edges for r, x, y in a["pattern"])]
            if len(a["members"]) < 2:
                self.abstracts.remove(a)
                self.log.append((mind.t, "dissolved", a["id"]))

    @staticmethod
    def connected_subsets(edges, k):
        """Connected subsets of exactly k edges, in a deterministic order. Each partial subset is
        explored once (first: every ordering of the same subset was explored, factorial on a hub;
        one tick in the force world took 332 s at 12 links)."""
        edges = sorted(edges)
        out, seen, visited = [], set(), set()

        def grow(cur, nodes):
            key = frozenset(cur)
            if key in visited:
                return
            visited.add(key)
            if len(cur) == k:
                if key not in seen:
                    seen.add(key)
                    out.append(key)
                return
            for e in edges:
                if e not in cur and (e[1] in nodes or e[2] in nodes):
                    grow(cur | {e}, nodes | {e[1], e[2]})
        for e in edges:
            grow({e}, {e[1], e[2]})
        return out

    def funding_index(self):
        """funding_index_full's index, served from the per-concept sums kept beside edges (Understanding._edge_refresh)."""
        if _FULL_EDGES:
            return self.funding_index_full()
        cache = self._edge_refresh()
        view = _FundingView(cache["fund"], cache["gen"])
        if _EDGE_CHECK:
            full = self.funding_index_full()
            assert sum(len(d) for d in cache["fund"].values()) == len(full), ("funding keys differ",)
            assert all(view.get(k) == v for k, v in full.items()), ("funding values differ",)
        return view

    def funding_index_full(self):
        """Every (concept, relation, other's concept) -> its funding, in one pass over the register: what edge_funding reads
        while nothing writes to the register (first it rescanned a concept's relations per link: a quarter of a long
        chess run's time). Summed in the register's own order, so the values are edge_funding's to the last bit."""
        ix = {}
        for c, rels in self.rel.items():
            for (rr, oo), x in rels.items():
                k = (c, rr, concept_of(oo) or oo)
                ix[k] = ix.get(k, 0) + x[0] + x[2] + 0.5 * x[1]
        return ix

    def edge_funding(self, e):
        """How well a typed edge (relation, a, b) is funded, read from either end."""
        r, a, b = e
        ix = getattr(self, "_funding_ix", None)
        if ix is not None:
            return max(ix.get((a, r, b), 0), ix.get((b, "caused_by", a), 0) if r == "causes" else 0.0)
        f = lambda c, rel, o: sum(x[0] + x[2] + 0.5 * x[1] for (rr, oo), x in self.rel.get(c, {}).items()
                                  if rr == rel and (concept_of(oo) or oo) == o)
        return max(f(a, r, b), f(b, "caused_by", a) if r == "causes" else 0.0)

    def shared(self, e1, e2, least=2, exclude=()):
        """The largest connected sub-structure of e1 (at least `least` edges) that also occurs in e2:
        (pattern edges, mapping into e2), or None. SOV's Abstract holds exactly the shared sub-pattern;
        the two structures need not be identical."""
        n2 = {x for _, a, b in e2 for x in (a, b)}
        def shape(edges):   # what any two structures of one shape share: the links of each relation, and each node's links in and out by
            out, deg = {}, {}   # relation (an exact filter before the embedding: first every candidate was embedded against every pattern
            for r, a, b in edges:   # the two already share, and with 69 prediction SOVs and 84 abstracts one slice ran for many minutes)
                out[r] = out.get(r, 0) + 1
                deg.setdefault(a, []).append(("out", r))
                deg.setdefault(b, []).append(("in", r))
            return (tuple(sorted(out.items())), tuple(sorted(tuple(sorted(v)) for v in deg.values())))
        ex = [(roles, p, shape(p)) for roles, p in exclude]
        memo = self.__dict__.get("_ranked_memo")   # (within one analogize: a structure's candidates ranked once, however many it is compared with)
        for k in range(min(len(e1), self.MAX_SHARED), least - 1, -1):
            if memo is not None:
                if (e1, k) not in memo:
                    memo[(e1, k)] = self.ranked(self.connected_subsets(e1, k))
                subs = memo[(e1, k)]
            else:
                subs = self.ranked(self.connected_subsets(e1, k))
            for sub in subs:
                nodes = {x for _, a, b in sub for x in (a, b)}
                sh = shape(sub) if ex else None
                if any(len(p) == len(sub) and sp == sh and self.embed(nodes, sub, roles, p, exact=True, first=True)
                       for roles, p, sp in ex):
                    continue   # the correspondence these two already share: look for another
                maps = self.embed(nodes, sub, n2, e2, pk=self.kind, gk=self.kind, limit=200)
                if maps:
                    return sub, self.best_image(sub, maps)
        return None

    CORE = 12
    ANALOGY_MIN = 1.0   # a floor on links in an analogy; at 2 or 1.5 the designed worlds' worked-out links (funded 1) fell out (2026-10-23)

    def core(self, e):
        """A structure as analogy sees it: its CORE best-funded links, and of those the connected part
        holding the best-funded one (first: whole structures, and a hub of 30 links, re-searched
        against every other structure each time it grew, took two minutes a tick)."""
        # confirmed links only; a condition is confirmed by its own making (it needs tries that split)
        held = (self.mind.p.held_edges and getattr(self.mind, "territory", None) and self.mind.territory.rows) or ()
        held_set = set(held)   # (the register's regions as a set: the prefix test by lookups, _under_any)
        ish = lambda x: (x[0] == "causes" and held   # Params.held_edges: an edge about what the register holds makes the
                         and (x[2] in held_set or _under_any(x[2], held_set)))   # cut by what it is about, not how
        # often: the danger of a held thing is funded about once a crossing, as a condition is once a try, and the better
        # the mind behaves the less funded its dangers (balance rung 3, 2026-11-16: attach->giving_way at 0.7 fell under
        # the floor, the lifted pattern carried only the mundane shape, transfer_tells had nothing to tell, and a trained
        # mind met fresh identities as a naive one)
        e = {x for x in e if x[0] in ("conditions", "enables", "prevents") or ish(x)
             or self.edge_funding(x) >= self.ANALOGY_MIN}
        if len(e) <= self.CORE:
            return frozenset(e)
        if all(a.startswith("prediction:") and "#" in a for _, a, b in e):   # a prediction SOV goes whole (Params.force_predictions; the
            return frozenset(e)   # user, 2026-11-10): it is small and fixed by its piece and row, and the cut, a compute budget for hubs that
                                  # grow, kept its piece's forces by name and dropped the row it predicts
        # conditions first (funded about once a try, they would never make the cut by funding; first,
        # the button's enabling cable was left out of its core), then the best-funded links
        # (at most four: first any number, and incidental ones crowded a release chain out)
        isc = lambda x: x[0] in ("conditions", "enables", "prevents") or ish(x)   # (held edges rank with conditions:
        # by funding they would fall out of a capped core exactly as they fell under the floor)
        rank = lambda x: (-self.edge_funding(x), x)   # (no two links share a key: the link itself breaks ties)
        # the best few by that key, without sorting them all (the same links in the same order as a full sort cut to size: first
        # every link of the structure was sorted, ~96,000 in a late go mind, to keep 12; 70% of Abstract's time, go/abstract_ref.py)
        conds = heapq.nsmallest(4, (x for x in e if isc(x)), key=rank)
        rest = heapq.nsmallest(self.CORE - len(conds), (x for x in e if x not in conds), key=rank)
        keep = (conds + rest)[:self.CORE]
        comps = self.components(set(keep))
        return max((ed for _, ed in comps), key=lambda ed: (sum(self.edge_funding(x) for x in ed), len(ed), sorted(ed)))

    def ranked(self, subs):
        """Sub-structures in the order a correspondence is sought: one holding an action first (it
        anchors the correspondence; first, the middle of one release was matched onto the push of
        the other), and among those the best-funded, the most-confirmed experience (first, the first
        in plain order, and a gust's coincidences, funded once, were matched onto a lived release)."""
        marks = self.__dict__.get("effect_nodes", ())
        def effect(x):   # a prediction SOV's node on its effect's side, as the world says (SovAgent.force_predict: world.role_of; first
            return x in marks   # tetris's role names were written here)
        # a prediction SOV is anchored on its effect (the user, 2026-11-10), as a push's structure is on the push: the sub-structures holding
        # the most forces into the effect are tried first (first none was anchored, and every pattern found was the piece's own forces)
        return sorted(subs, key=lambda sub: (not any(self.kind(x) == "act" for _, a, b in sub for x in (a, b)),
                                             -sum(1 for _, a, b in sub if effect(a) or effect(b)),
                                             -sum(self.edge_funding(e) for e in sub)))

    def best_image(self, pattern, maps, via=None):
        """Of the mappings of a pattern, the one that keeps owners together (each owner's concepts
        mapped onto one owner's; `owner` is set by the world the mind lives in, none by default), then
        whose image is best funded (first: funding only, and the clamp's launch was mapped onto the
        weight's, though the clamp's release went to the catch's)."""
        return max(maps, key=lambda m: (self.consistency(m, via), sum(self.edge_funding((r, m[a], m[b])) for r, a, b in pattern)))

    def consistency(self, m, via=None):
        """How well a mapping keeps owners together: minus the extra owners any one owner maps onto."""
        pairs = {}
        for c, d in m.items():
            o, p = self.owner(via[c] if via else c), self.owner(d)
            if o is not None and p is not None:
                pairs.setdefault(o, set()).add(p)
        return -sum(len(v) - 1 for v in pairs.values())

    def refine(self, comps, rec):
        """An abstract structure grows with its members: when every member's structure now shares a
        larger connected sub-structure than the pattern, the pattern becomes that (first: a pattern
        stayed at whatever the first two members shared when it formed)."""
        where = {c: (n, e) for n, e in comps for c in n}
        for a in self.abstracts:
            homes = [where.get(next(iter(m.values()))) for m in a["members"]]
            if any(h is None for h in homes):
                continue
            # one member per structure: two members whose structures have since joined into one
            # would be mapped onto themselves (first: the same member three times over)
            keep, seen_homes = [], []
            for m, h in zip(a["members"], homes):
                if h[0] not in seen_homes:
                    keep.append((m, h))
                    seen_homes.append(h[0])
            if len(keep) < 2:
                continue
            a["members"], homes = [m for m, _ in keep], [h for _, h in keep]
            first = homes[0][1]
            # the search is repeated only when a member's structure or the pattern changed (first:
            # every tick, 20 s a tick once the calculator's register was a hub of 30 links)
            key = (a["pattern"], tuple(e for _, e in homes))
            # and at most every 10 ticks while they keep changing (first: every tick, and with one
            # mind across twelve worlds a tick took 11 s)
            if a.get("refined") == key or self.mind.t - a.get("refined_at", -99) < 10:
                continue
            a["refined"], a["refined_at"] = key, self.mind.t
            for k in range(min(len(first), self.MAX_SHARED), len(a["pattern"]), -1):
                found = None
                for sub in self.ranked(self.connected_subsets(first, k)):
                    nodes = {x for _, p, q in sub for x in (p, q)}
                    # whether it fits every other member first (stopping at one mapping), and only
                    # then the best-funded image (first: up to 200 images for every sub-structure tried)
                    if all(self.embed(nodes, sub, n, e, first=True, pk=self.kind, gk=self.kind) for n, e in homes[1:]):
                        maps = [self.embed(nodes, sub, n, e, pk=self.kind, gk=self.kind, limit=200) for n, e in homes[1:]]
                        found = (sub, nodes, [self.best_image(sub, m) for m in maps])
                        break
                if found:
                    sub, nodes, maps = found
                    roles = {c: f"r{i}" for i, c in enumerate(sorted(nodes))}
                    a["pattern"] = frozenset((r, roles[x], roles[y]) for r, x, y in sub)
                    a["roles"] = frozenset(roles.values())
                    a["members"] = [{roles[c]: c for c in nodes}] + [{roles[c]: m[c] for c in nodes} for m in maps]
                    self.log.append((self.mind.t, "refined", (a["id"], len(sub))))
                    break
            else:
                # the pattern did not grow: each later member's image is chosen again, its structure
                # having grown since (first: chosen once, when the consistent image did not exist yet,
                # and the clamp's launch stayed mapped onto the weight's)
                first_m = a["members"][0]
                for j in range(1, len(a["members"])):
                    maps = self.embed(a["roles"], a["pattern"], homes[j][0], homes[j][1],
                                      pk=lambda r: self.kind(first_m[r]), gk=self.kind, limit=200)
                    if maps:
                        new = self.best_image(a["pattern"], maps, via=first_m)
                        if self.consistency(new, first_m) > self.consistency(a["members"][j], first_m):
                            a["members"][j] = new   # only for one that keeps owners together better

    def signatures(self, e):
        """The links of a structure as relation and the kinds of its two ends (what a common pattern's links must match), remembered."""
        memo = self.__dict__.setdefault("sig_memo", {})
        if e not in memo:
            memo[e] = frozenset((r, self.kind(a), self.kind(b)) for r, a, b in e)
        return memo[e]

    def analogize(self, rec):
        """analogize_all (below), with the register's funding index on throughout (nothing in it writes a relation: first on only while the
        cores were read, and every shared search after it summed funding afresh, 700,000 times in one late tetris slice)."""
        self._funding_ix = self.funding_index()
        self._ranked_memo = {}   # (nothing it reads changes within one analogize: the same candidates in the same order, ranked once)
        try:
            return self.analogize_all(rec)
        finally:
            self._funding_ix = None
            self._ranked_memo = None

    def analogize_all(self, rec):
        """Analogy (SOV's Abstract): two separate structures sharing a sub-structure of at least two
        edges become members of one abstract structure whose roles are that shared pattern. A further
        structure containing the whole pattern joins as a member. Transfer: the largest part of an
        abstract pattern found in a structure that lacks the rest expects the missing relations
        (Abstract then Constrain)."""
        self._edges_now = self.edges()   # (once a tick: analogize_concepts reads the same; first built again there)
        if self.mind.p.speech:   # (Params.speech) speech pushes are the mind's own acts on other minds, not concepts of the world: left out of
            sp = SPEECH_PREFIXES   # Abstract as its other own molecules are (first in: every tell reached an ear, so hundreds of them paired
            self._edges_now = {e for e in self._edges_now if not e[1].startswith(sp) and not e[2].startswith(sp)}   # through it, 520,000
            # embeddings in 40 ticks of a four-mind civilization run, 90% of a slice; 2026-12-01)
        memo = _CORE_MEMO.get(self)   # the structures and their cores are what the links and their funding make them: with both as they
        if memo is not None and memo[0] == self._edges_now and memo[1] == self._funding_ix:   # were last tick, last tick's (first rebuilt
            comps = memo[2]                                                                    # every tick, ~0.6 s in a late go mind)
        else:
            comps = [(n, self.core(e)) for n, e in self.components(self._edges_now) if e]   # (the funding index stands: analogize)
            comps = [(frozenset(x for _, p, q in e for x in (p, q)), e) for _, e in comps]
            _CORE_MEMO[self] = (self._edges_now, self._funding_ix, comps)   # (kept beside the register, not in it: never saved)
        self.refine(comps, rec)
        same_memo = self.__dict__.setdefault("same_memo", {})   # (it depends on the two patterns only: first checked afresh for every pair
        def same(a, b):                                         # of abstracts every tick)
            key = (a["roles"], a["pattern"], b["roles"], b["pattern"])
            if key not in same_memo:
                same_memo[key] = len(a["pattern"]) == len(b["pattern"]) and bool(self.embed(
                    a["roles"], a["pattern"], b["roles"], b["pattern"], exact=True, first=True))
            return same_memo[key]
        for j in range(len(self.abstracts) - 1, 0, -1):   # two abstracts refined into one
            if any(same(self.abstracts[j], self.abstracts[i]) for i in range(j)):   # correspondence:
                self.log.append((self.mind.t, "merged", self.abstracts[j]["id"]))   # the later goes,
                del self.abstracts[j]                                                # its members rejoin
        # a structure may take part in several abstracts, one per kind of correspondence (first: in
        # one at most, so the first trivial analogy formed, a press against a flag's push, claimed
        # both worlds, and the enabling structure they shared could never form one)
        gathered = {}   # each abstract's member concepts, gathered once and kept as members join (first rebuilt for every structure)
        def member(n, a):
            g = gathered.get(a["id"])
            if g is None or g[0] != len(a["members"]):
                g = gathered[a["id"]] = (len(a["members"]), set().union(*(m.values() for m in a["members"])))
            return bool(g[1] & n)
        for i, (n1, e1) in enumerate(comps):
            if len(e1) < 2:
                continue
            joined = False
            unfit = self.__dict__.setdefault("unfit", set())   # (structure, pattern) found not to fit: it can't fit until either changes
            for a in self.abstracts:                           # (first sought again every tick, every structure against every pattern)
                if member(n1, a) or (e1, a["pattern"]) in unfit:
                    continue
                rk = lambda r, a=a: self.kind(a["members"][0][r])
                maps = self.embed(a["roles"], a["pattern"], n1, e1, pk=rk, gk=self.kind, limit=200)
                if not maps:
                    unfit.add((e1, a["pattern"]))
                if maps:
                    best = self.best_image(a["pattern"], maps, via=a["members"][0])
                    a["members"].append(best)
                    rec.setdefault("analogies", []).append((a["id"], best))
                    joined = True
                    break
            if joined:
                continue
            for n2, e2 in comps[i + 1:]:
                if len(e2) < 2 or n1 & n2:
                    continue
                # two structures already in one abstract may still share more: the largest shared
                # structure is sought again only when either changed (cached per pair)
                key = (e1, e2)
                if key in self.shared_cache:
                    continue
                self.shared_cache[key] = True
                if not (self.signatures(e1) & self.signatures(e2)):   # no link of the same relation between the same kinds in
                    continue                                         # both: no pattern can be common (first searched anyway)
                both = [(a["roles"], a["pattern"]) for a in self.abstracts if member(n1, a) and member(n2, a)]
                found = self.shared(e1, e2, exclude=both)
                if found and any(len(a["pattern"]) == len(found[0]) and self.embed(
                        {x for _, p, q in found[0] for x in (p, q)}, found[0], a["roles"], a["pattern"],
                        exact=True, first=True) for a in self.abstracts):
                    continue   # that correspondence exists already: the structures join it instead
                if found:
                    sub, m = found
                    nodes = sorted({x for _, a, b in sub for x in (a, b)})
                    roles = {c: f"r{k}" for k, c in enumerate(nodes)}
                    pattern = frozenset((r, roles[a], roles[b]) for r, a, b in sub)
                    self.next_abs = getattr(self, "next_abs", len(self.abstracts)) + 1   # ids never reused
                    aid = f"abs:{self.next_abs - 1}"
                    m1 = {roles[c]: c for c in nodes}
                    m2 = {roles[c]: m[c] for c in nodes}
                    self.abstracts.append(dict(id=aid, roles=frozenset(roles.values()), pattern=pattern, members=[m1, m2]))
                    rec.setdefault("analogies", []).append((aid, m2))
                    self.log.append((self.mind.t, "analogy", (aid, tuple(m1[r] for r in sorted(m1)), tuple(m2[r] for r in sorted(m2)))))
                    break
        if self.mind.p.concept_abstracts:   # concepts' own structures (Params.concept_abstracts)
            self.analogize_concepts(rec)
        # transfer onto structures that hold part of an abstract pattern
        moved = self.__dict__.setdefault("transferred", set())   # (structure, pattern) already read: what it expects is written once, so
        for n, e in comps:                                      # it is read again only when either changes (first every tick)
            for a in self.abstracts:
                if member(n, a) or (e, a["pattern"]) in moved:
                    continue
                moved.add((e, a["pattern"]))
                # every reading of the largest part of the pattern that fits: a single link fits either
                # link of a chain, and both readings are held as expectations (first: only the first
                # reading found)
                found = []
                for k in range(len(a["pattern"]) - 1, 0, -1):
                    for sub in self.connected_subsets(a["pattern"], k):
                        nodes = {x for _, p, q in sub for x in (p, q)}
                        rk = lambda r, a=a: self.kind(a["members"][0][r])
                        found += [(sub, m) for m in self.embed(nodes, sub, n, e, pk=rk, gk=self.kind)]
                    if found:
                        break
                for sub, m in found:
                    for r, x, y in a["pattern"] - sub:
                        if x in m and r in ("causes", "conditions", "role"):
                            key = (m[x], r)
                        elif y in m and r == "causes":
                            key = (m[y], "caused_by")
                        elif y in m and r == "conditions":   # what it turns on is not known yet
                            key = (m[y], "conditioned_by")
                        else:
                            continue
                        if key not in self.expect:
                            self.expect[key] = 1.5
                            self.log.append((self.mind.t, "expect", key))

    def analogize_concepts(self, rec):
        """Params.concept_abstracts: Abstract on concepts' own structures. Each concept attended now (its SOV molecule in the pool) is
        read as its own structure: the relations around it, cut to its core as analogize cuts a structure. Two concepts whose
        structures share a sub-structure of at least two links, the one mapped onto the other, become members of one abstract whose
        roles are that pattern, with a center role (the concept itself); a further concept whose structure holds the whole pattern,
        itself in the center, joins; one holding part of it expects the rest (Abstract, then Constrain: analogize's transfer). Unlike
        whole structures, two concepts' structures may share concepts (two rows both caused by "aligning": the shared cause maps onto
        itself). Pairs compared: those with a partner in common, by the same relation (my compute budget: DRIFT.md)."""
        mind = self.mind
        if mind.t - self.__dict__.get("concepts_analogized_at", -99) < 10:   # at most every 10 ticks, as refine (a compute budget)
            return
        self.concepts_analogized_at = mind.t
        own = ("subwant:", "all:", "own:", "q:", "exp:", "meta:", "phase:", "sov:")   # the mind's own molecules aren't concepts of the world
        if mind.p.speech:
            own = own + SPEECH_PREFIXES   # (Params.speech: its speech pushes too)
        edges = {e for e in (self.__dict__.get("_edges_now") or self.edges()) if not e[1].startswith(own) and not e[2].startswith(own)}   # (first they were: candidate wants
        by = {}                                                                                     # joined abstracts of cells)
        for e in edges:
            by.setdefault(e[1], set()).add(e)
            by.setdefault(e[2], set()).add(e)
        held_ix = self.__dict__.get("_funding_ix")   # (analogize keeps the index on; read here as it stands)
        if held_ix is None:
            self._funding_ix = self.funding_index()
        local = {}
        for c in sorted({i[4:] for i in mind.pool if i.startswith("sov:")}):
            if len(by.get(c, ())) >= 2:
                core = self.core(by[c])
                if len(core) >= 2 and any(c in (a, b) for _, a, b in core):
                    local[c] = core
        if held_ix is None:
            self._funding_ix = None
        nodes = {c: frozenset(x for _, a, b in e for x in (a, b)) for c, e in local.items()}
        partners = {c: {(r, a if b == c else None, b if a == c else None) for r, a, b in e} for c, e in local.items()}
        abstracts = self.__dict__.setdefault("concept_abstracts", [])
        tried = self.__dict__.setdefault("concept_tried", set())   # (a concept's structure, a pattern, join or transfer) already sought
        centers = lambda a: {m[a["center"]] for m in a["members"]}
        for c in sorted(local):
            joined = False
            for a in abstracts:   # a concept whose structure holds the whole pattern, itself in the center, joins
                if c in centers(a):
                    joined = True
                    break
                if (local[c], a["pattern"], "join") in tried:
                    continue
                tried.add((local[c], a["pattern"], "join"))
                rk = lambda r, a=a: self.kind(a["members"][0][r])
                maps = [m for m in self.embed(a["roles"], a["pattern"], nodes[c], local[c], pk=rk, gk=self.kind, limit=200)
                        if m.get(a["center"]) == c]
                if maps:
                    best = self.best_image(a["pattern"], maps, via=a["members"][0])
                    a["members"].append(best)
                    rec.setdefault("analogies", []).append((a["id"], best))
                    self.log.append((mind.t, "joined", (a["id"], c)))
                    joined = True
                    break
            if joined and not mind.p.abstract_grows:   # Params.abstract_grows: joining is membership, not the end of
                continue   # analogizing. The whole-structure path learned this already ("a structure may take part in several
                # abstracts, one per kind of correspondence; first: in one at most, so the first trivial analogy formed...
                # and the enabling structure they shared could never form one") — the concept path never got the fix, and in
                # the balance world the reaches-reaches shape, funded instantly, absorbed every push (10 members) and
                # preempted the danger pattern, so there was never anything to transfer (2026-11-16, the transfer trace)
            for d in sorted(local):
                if d <= c or self.kind(d) != self.kind(c) or not (partners[c] & partners[d]):
                    continue
                key = (local[c], local[d])
                if key in self.shared_cache:
                    continue
                self.shared_cache[key] = True
                found = self.shared(local[c], local[d])
                if not found:
                    continue
                sub, m = found
                held = {x for _, p, q in sub for x in (p, q)}
                if c not in held or m.get(c) != d:   # the two concepts in the same role: a correspondence of the two
                    continue
                names = sorted(held)
                roles = {x: f"r{k}" for k, x in enumerate(names)}
                aid = f"cabs:{len(abstracts)}"
                abstracts.append(dict(id=aid, roles=frozenset(roles.values()), center=roles[c],
                                      pattern=frozenset((r, roles[p], roles[q]) for r, p, q in sub),
                                      members=[{roles[x]: x for x in names}, {roles[x]: m[x] for x in names}]))
                rec.setdefault("analogies", []).append((aid, abstracts[-1]["members"][1]))
                self.log.append((mind.t, "concept analogy", (aid, c, d, len(sub))))
                break
        for c in sorted(local):   # transfer: a concept whose structure holds part of a pattern, itself in the center, expects the rest
            for a in abstracts:
                if c in centers(a) or (local[c], a["pattern"], "transfer") in tried:
                    continue
                tried.add((local[c], a["pattern"], "transfer"))
                found = []
                for k in range(len(a["pattern"]) - 1, 0, -1):
                    for sub in self.connected_subsets(a["pattern"], k):
                        held = {x for _, p, q in sub for x in (p, q)}
                        if a["center"] not in held:
                            continue
                        rk = lambda r, a=a: self.kind(a["members"][0][r])
                        found += [(sub, m) for m in self.embed(held, sub, nodes[c], local[c], pk=rk, gk=self.kind) if m.get(a["center"]) == c]
                    if found:
                        break
                for sub, m in found:
                    for r, x, y in a["pattern"] - sub:
                        if mind.p.transfer_tells and r == "causes" and x in m:   # the missing link told, where its target can be named
                            target = self.transfer_target(a, y, m)
                            if target is not None and (r, target) not in self.rel.get(m[x], {}):
                                self.add(m[x], r, target, "told", 1.0)
                                self.add(target, "caused_by", m[x], "told", 1.0)
                                self.log.append((mind.t, "transfer told", (a["id"], m[x], target)))
                        if x in m and r in ("causes", "conditions", "role"):
                            key = (m[x], r)
                        elif y in m and r == "causes":
                            key = (m[y], "caused_by")
                        elif y in m and r == "conditions":
                            key = (m[y], "conditioned_by")
                        else:
                            continue
                        if key not in self.expect:
                            self.expect[key] = 1.5
                            self.log.append((mind.t, "expect", key))

    def transfer_target(self, a, y, m):
        """Params.transfer_tells: the concept a concept abstract's missing role y stands for in a new structure (mapping m). Mapped, it is
        that. Unmapped, it is named as a state of an object the structure holds: in every member, y's concept is the same state of the
        concept some role z holds (the world's own naming of a state, <object>_<state>, the prefix SovAgent.owner_of reads), and z is
        mapped here, so y is that state of z's concept here. In go: "a placement reaches the opportunity at its point, and causes it
        bearing" names, for a placement never made, the opportunity it reaches, bearing. My reading, for the user to change. -> the
        concept, or None."""
        if y in m:
            return m[y]
        for z in sorted(a["roles"]):
            if z == y or z not in m:
                continue
            suffixes = {mem[y][len(mem[z]):] if mem.get(y, "").startswith(mem.get(z, "\0") + "_") else None for mem in a["members"]}
            if len(suffixes) == 1 and None not in suffixes:
                return m[z] + suffixes.pop()
        return None

    # ---- speech ---------------------------------------------------------------------------------

    def explain(self, c):
        """Speech by understanding: a relation funded to sov_m0 or more is stated, a weaker or only told
        one is hedged, an open slot is asked."""
        m0 = self.mind.p.sov_m0
        state, hedge = [], []
        for r, items in self.relations(c).items():
            for o, f, how in items:
                (state if f >= m0 and how != "told" else hedge).append((r, o))
        return dict(states=sorted(state), hedges=sorted(hedge), asks=list(self.open_slots(c)))


class Phases:
    """Emotional phases (THOUGHT_MOLECULES.md sec. 5h). A phase is collective: formed from the
    configuration, not assigned. Each is a molecule with an anchor (what it is about), a half-life
    (it fades unless what produced it keeps refreshing it, which gives hysteresis), and, for the
    phases that can be resolved, open sites (what would close it): the molecule attracts closure.
    Ending by closure, it is gone; ending by its half-life with its sites open, it goes to storage
    open and re-opens when its anchor comes back (Pandora). A phase's first molecule competes in its
    own slots; anger replicates when blame spreads (each new thing filling the blocked goal's
    "caused by" slot gets a copy anchored to it), and copies compete in the thoughts' slots: the
    cancer that floods the mind. The dominant phase steers the SOV's attention (Understanding).
    How each phase is detected is my choice:

    frustration  a want blocked 4 ticks running           anchor the want    closes when the want is met
    anger        a frustrated want's "caused by" filled    anchor the blamed  a grounded copy closes when the
                 (each blamed thing a copy; a copy whose                        want is met; an ungrounded one
                 blame the records do not support is                           only fades (escapes closure)
                 ungrounded: false closure, cancerous)
    anxiety      a concept that matters, bad outcomes      anchor the concept closes at understanding 0.5
                 the majority, understood below 0.4
    sadness      a concept understood 0.5+ contradicted    anchor the concept closes when understood again
    joy          a good outcome                            anchor what it was about   expires
    curiosity    a question posed                          anchor its concept         expires
    calm         nothing blocked, surprise flat, 5 ticks   anchor the pool            expires
    """
    KINDS = ("frustration", "anger", "anxiety", "sadness", "joy", "curiosity", "calm", "resignation", "gratitude")
    STEER = {"curiosity": (), "frustration": ("caused_by", "conditions"), "anxiety": ("conditions", "causes"),
             "anger": ("caused_by", "conditions"), "sadness": ("conditions", "caused_by"), "joy": ("caused_by",),
             "calm": (), "resignation": (), "gratitude": ()}
    CLOSABLE = ("frustration", "anger", "anxiety", "sadness")

    def __init__(self, mind):
        self.mind = mind
        self.info = {}        # phase id -> dict(kind, anchor, born, grounded, goal)
        self.stored = {}      # phase id -> molecule: expired with its sites open
        self.streak = {}      # want -> consecutive ticks blocked
        self.loss = {}        # concept -> its understanding when it was lost
        self.seen_contra = 0
        self.calm_for = 0
        self.last_outcome = 0
        self.prev_live = set()        # the graph's live instances last tick (to see which closed)
        self.prev_open = set()        # and its open ones, parked or not
        self.closed_by_claim = set()  # instances closed by a claim taking this tick
        self.log = []         # (tick, what, phase id)

    @staticmethod
    def pid(kind, anchor):
        return f"phase:{kind}:{anchor}"

    def anchor(self, pid):
        return self.info.get(pid, {}).get("anchor")

    def live(self):
        return [p for p in self.info if p in self.mind.pool]

    def primaries(self):
        """The phase molecules that compete in the phases' own slots: all but anger's copies (anger
        beyond its first-formed molecule: replication by spreading blame, the cancer that floods the
        thoughts' slots). Several phases of another kind (curiosity about several concepts) are not
        replication. (First: every molecule beyond its kind's first counted as a copy.)"""
        live = self.live()
        angers = sorted((self.info[p]["born"], p) for p in live if self.info[p]["kind"] == "anger")
        copies = {p for _, p in angers[1:]}
        return {p for p in live if p not in copies}

    def dominant(self):
        live = self.live()
        if not live:
            return None
        p = max(live, key=lambda x: (self.mind.pool[x].act, -self.info[x]["born"], x))
        return self.info[p]["kind"], self.info[p]["anchor"]

    def form(self, kind, anchor, rec, sites=(), grounded=True, goal=None):
        """Form or refresh a phase molecule."""
        mind, p = self.mind, self.pid(kind, anchor)
        if p in mind.pool:
            mind.pool[p].act = 1.0
            return p
        old = self.stored.pop(p, None)   # stored open: this is the same phase re-opening (Pandora)
        m = old or clause(p, tags=("phase", kind, f"about:{anchor}"), sites=sites)
        mind.pool[p] = replace(m, act=1.0)
        self.info[p] = dict(kind=kind, anchor=anchor, born=mind.t, grounded=grounded, goal=goal)
        self.log.append((mind.t, "re-opened" if old else "formed", p))
        rec["phases"].append(p)
        return p

    def graph(self, rec):
        """The phases as readings of the ownership graph (REORG.md step 7; OWNERSHIP_SOV.md sec. 7), in
        an acting mind with a territory register. Each phase is anchored on its ownership instance
        (own:<kind>:<region>), so a phase stored open re-opens when its instance opens again.
          anxiety      a held region's claim failed once: contested by its own failure
          frustration  a control or contested-by-failure slot whose claims failed twice running (one
                       failure is not enough: the slot keeps not taking; the user, 2026-10-25)
          sadness      a lost slot
          joy          an instance closed because a claim took on its region (not any good outcome)
          curiosity    an unclaimed slot winning the ownership track
          calm         no open instance with a pull (parked ones have none) for five ticks
        Anger, a control slot with another agent's push behind the prevents, has no world to be read
        in before Stage 6 (left open)."""
        mind, terr = self.mind, self.mind.territory
        refreshed = set()
        live = terr.live()
        top = set(rec["levels"][-1]["winners"]) if rec.get("levels") else set()
        for k, r in sorted(live):
            row, inst = terr.rows.get(r, {}), f"own:{k}:{r}"
            failing = k == "control" or (k == "contested" and row.get("failed") and not row.get("other_since"))
            if failing and row.get("fails", 0) >= 2:
                refreshed.add(self.form("frustration", inst, rec, sites=(f"take?{r}",), goal=inst))
            elif k == "contested" and row.get("failed") and not row.get("other_since") and row.get("fails", 0) == 1:
                refreshed.add(self.form("anxiety", inst, rec, sites=(f"take?{r}",), goal=inst))
            if k == "lost":
                refreshed.add(self.form("sadness", inst, rec, sites=(f"take?{r}",), goal=inst))
                who = row.get("taken_by")   # anger at the one who took it (blame, grounded: it was seen taken)
                if who:
                    refreshed.add(self.form("anger", f"other:{who}", rec, sites=(f"blame?{who}",), grounded=True,
                                            goal=inst))
            if k == "unclaimed" and inst in top:   # only live instances enter the pool, so only here can it win
                refreshed.add(self.form("curiosity", inst, rec))
        for k, r in sorted(terr.open_slots() - live):   # a lost slot opening while parked (nothing could fill
            if k == "lost" and (k, r) not in self.prev_open:   # it now: the thing is gone) still grieves, once
                row, inst = terr.rows.get(r, {}), f"own:lost:{r}"   # (first only live slots formed phases, and a
                refreshed.add(self.form("sadness", inst, rec, sites=(f"take?{r}",), goal=inst))   # toy carried
                if row.get("taken_by"):                                                           # off formed none)
                    refreshed.add(self.form("anger", f"other:{row['taken_by']}", rec,
                                            sites=(f"blame?{row['taken_by']}",), grounded=True, goal=inst))
        # anger: a frustrated slot whose claim is conditioned on a state a purposeful other keeps (S6-W01:
        # another's push behind the prevents, inferred, not seen). First open until Stage 6
        others = terr.others()
        meta, und = mind.meta, mind.understanding
        for p in [p for p in self.live() if self.info[p]["kind"] == "frustration"]:
            inst = self.info[p]["anchor"]
            r = inst.split(":")[-1]
            conds = set()
            for c in terr.rows.get(r, {}).get("claims", {}):
                x, todo = c, [c]
                while todo:
                    x = todo.pop()
                    if meta and x in meta.splits:
                        conds.add(meta.splits[x]["tag"])
                        todo += [meta.splits[x]["yes"], meta.splits[x]["no"]]
                conds |= {o for (rel, o) in (und.rel.get(c, {}) if und else {}) if rel == "conditioned_by"}
            for o, g in others.items():
                if o != r and any(f in conds for f in (f"{o}_{g}", f"not_{o}_{g}")):
                    refreshed.add(self.form("anger", f"other:{o}", rec, sites=(f"blame?{o}",), grounded=True, goal=inst))
        # closed by a claim taking: any open instance, parked or not (a parked one is one nothing could fill
        # then; when a claim fills it anyway, it closed by the claim. First only live ones, and a want parked
        # the tick before the push that met it closed with no joy; fiction ladder, rung 0)
        is_open = terr.open_slots()
        lost_now = {r for k, r in is_open if k == "lost"}   # a slot that closed because its region is now lost did
        closed_by_claim = {(k, r) for k, r in (self.prev_live | self.prev_open) - is_open   # not close by a claim
                           if r in terr.took_now and r not in lost_now}
        for k, r in sorted(closed_by_claim):
            refreshed.add(self.form("joy", f"own:{k}:{r}", rec))
        self.closed_by_claim = {f"own:{k}:{r}" for k, r in closed_by_claim}
        und = mind.understanding   # anger at a teller whose word the world contradicted: blame for a blocked want,
        for t, who, _ in (und.belied if und else []):   # grounded, the word being what failed (Phases' anger,
            if t == mind.t - 1 and who:                  # read off the told receipt refuted; fiction ladder, rung 3)
                refreshed.add(self.form("anger", f"other:{who}", rec, sites=(f"blame?{who}",), grounded=True))
        for r, who in sorted(terr.helped_now.items()):   # a want met by another's act, seen: gratitude toward
            refreshed.add(self.form("gratitude", f"other:{who}", rec))   # them (it closed, not by a claim of one's own)
            self.closed_by_claim.add(f"own:control:{r}")   # its frustration ends with it
        terr.helped_now = {}
        for r in sorted(terr.gave_up_now):   # a want given up: resignation (a threshold crossed in the mind,
            refreshed.add(self.form("resignation", f"own:control:{r}", rec))   # not a slot closed by a claim)
            self.closed_by_claim.add(f"own:control:{r}")   # its frustration ends with it
        terr.gave_up_now = set()
        terr.took_now = set()
        self.prev_live, self.prev_open = live, is_open
        self.calm_for = self.calm_for + 1 if not live else 0
        if self.calm_for >= 5:
            refreshed.add(self.form("calm", "pool", rec))
        return refreshed

    def observe(self, rec):
        mind, und, meta = self.mind, self.mind.understanding, self.mind.meta
        if mind.territory.served is not None:   # an acting mind: the phases read off the ownership graph
            self.finish(rec, self.graph(rec), graph=True)
            return
        refreshed = set()
        blocked = rec["blocked"]
        # frustration: a want blocked 4 ticks running
        for i in [i for i in self.streak if i not in mind.pool]:
            self.streak[i] = 0
        for i, m in list(mind.pool.items()):
            if "goal" not in m.tags or is_phase(i):
                continue
            self.streak[i] = self.streak.get(i, 0) + 1 if blocked.get(i, 0) > 0 else 0
            if self.streak[i] >= 4:
                refreshed.add(self.form("frustration", i, rec, sites=m.sites, goal=i))
        # anger: each thing filling a frustrated want's "caused by" slot gets a copy anchored to it
        if und:
            for p in [p for p in self.live() if self.info[p]["kind"] == "frustration"]:
                g = self.info[p]["anchor"]
                c = concept_of(g) or g
                for (r, o), e in und.rel.get(c, {}).items():
                    if r == "caused_by" and e[0] + e[2] + 0.5 * e[1] > 0:
                        # grounded: the blame is lived or worked out (or the records support it),
                        # not only told; an ungrounded blame is false closure (my definition)
                        grounded = e[0] + e[2] >= 1.0 or "caused_by" in {x for x, _ in und.evidence(c, o)}
                        refreshed.add(self.form("anger", o, rec, sites=(f"blame?{o}",), grounded=grounded, goal=g))
            # anxiety: a concept that matters, its outcomes mostly bad, understood below 0.4
            if meta:
                for c in sorted(und.matters):
                    hist = meta.outcomes.get(c, [])
                    bad = sum(1 for _, _, o in hist if o < 0)
                    if len(hist) >= 2 and bad * 2 > len(hist) and und.level(c) < 0.4:
                        refreshed.add(self.form("anxiety", c, rec, sites=(f"understood?{c}",)))
            # sadness: a well understood concept contradicted
            for i in mind.contradicted[self.seen_contra:]:
                c = concept_of(i) or i
                if und.level(c) >= 0.5:
                    self.loss[c] = und.level(c)
                    refreshed.add(self.form("sadness", c, rec, sites=(f"remade?{c}",)))
            self.seen_contra = len(mind.contradicted)
            # curiosity: a question posed
            for q in rec["questions"]:
                refreshed.add(self.form("curiosity", q.split(":", 2)[2], rec))
        # joy: a good outcome, about a want just met or else what arrived with it
        if self.last_outcome > 0:
            met = [c if isinstance(c, str) else c[0] for c in rec["closed"]]
            met = [c for c in met if c in self.streak] or sorted(i for i in mind.perceived if concept_of(i))
            if met:
                refreshed.add(self.form("joy", met[0], rec))
        self.last_outcome = 0
        # calm: nothing blocked, surprise flat, five ticks running
        self.calm_for = self.calm_for + 1 if not blocked and rec["boredom"] < 0.1 else 0
        if self.calm_for >= 5:
            refreshed.add(self.form("calm", "pool", rec))
        self.finish(rec, refreshed)

    def finish(self, rec, refreshed, graph=False):
        """Closure, half-life and Pandora, the same for the hand-written rules and the graph's."""
        mind = self.mind
        self.close(rec, graph)
        # half-life: a phase not refreshed fades; expired with its sites open, it is stored open
        for p in self.live():
            if p in refreshed:
                continue
            # anger copies are refreshed only while their want is still frustrated
            mind.pool[p].act *= 0.5 ** (1 / mind.p.phase_h)
            if mind.pool[p].act < mind.p.floor:
                m = mind.pool.pop(p)
                if self.info[p]["kind"] in self.CLOSABLE:
                    self.stored[p] = m
                    self.log.append((mind.t, "expired open", p))
                else:
                    self.log.append((mind.t, "expired", p))
        # Pandora: a phase stored open re-opens when its anchor comes back (in the graph: its instance
        # open again)
        back = set(mind.perceived) | set(rec["reached"])
        if graph:
            back |= {f"own:{k}:{r}" for k, r in mind.territory.live()}
        for p, m in list(self.stored.items()):
            if self.info[p]["anchor"] in back:
                mind.pool[p] = replace(self.stored.pop(p), act=1.0)
                self.info[p]["born"] = mind.t
                self.log.append((mind.t, "re-opened", p))
                rec["phases"].append(p)

    def close(self, rec, graph=False):
        """Closure: what would resolve the phase has happened. In the graph: frustration, anxiety and
        sadness close when their instance closes because a claim took on its region."""
        mind, und = self.mind, self.mind.understanding
        if graph:
            for p in list(self.live()) + list(self.stored):
                inf = self.info[p]
                anger_met = inf["kind"] == "anger" and inf.get("grounded") and inf.get("goal") in self.closed_by_claim
                if anger_met:   # a grudge whose goal is met (the thing held again): it closes, stored or active
                    mind.pool.pop(p, None)
                    self.stored.pop(p, None)
                    rec["closed"].append(p)
                    self.log.append((mind.t, "closed", p))
            for p in self.live():
                if self.info[p]["kind"] in ("frustration", "anxiety", "sadness") and self.info[p]["anchor"] in self.closed_by_claim:
                    del mind.pool[p]
                    self.stored.pop(p, None)
                    rec["closed"].append(p)
                    self.log.append((mind.t, "closed", p))
            return
        def met(g):   # fulfilled: its holes filled, or closed into storage (not merely gone)
            if g in mind.pool:
                return not mind.pool[g].sites
            b = mind.boxes.get(g)
            return b is not None and not b.get("parked") and not b.get("told")
        for p in self.live():
            inf = self.info[p]
            k, a = inf["kind"], inf["anchor"]
            done = (k == "frustration" and met(a)) \
                or (k == "anger" and inf["grounded"] and inf["goal"] is not None and met(inf["goal"])) \
                or (k == "anxiety" and und and und.level(a) >= 0.5) \
                or (k == "sadness" and und and und.level(a) >= self.loss.get(a, 1.0))
            if done:
                del mind.pool[p]
                self.stored.pop(p, None)
                rec["closed"].append(p)
                self.log.append((mind.t, "closed", p))


# ---- designed worlds: a target structure made discoverable (THOUGHT_MOLECULES.md sec. 5j) -------

class Territory:
    """The territory register (REORG.md sec. 4, step 1; the user, 2026-10-24: territorial ownership,
    or the perception thereof, is the foundational motivation). One row per region (an object), read
    directly, never competing for a slot. It holds the agent's *perceived* ownership, not the answer
    key: a coincidence counts, and only a failed test corrects it.

    Written by the world the mind lives in, from what the agent perceives:
      claimed(push, pushed, changed)  a push's watch ended: the object pushed, and the objects
                                      changed while it was watched (each change's owner)
      moved(changed)                  objects that changed with no push of the agent's in flight

    A region's claims are the pushes on it and the pushes ever followed by a change in it. Each watch
    of a claim is a try on the region; it took if the region changed. Holding strength is the rate of
    claims taking, shrunk toward the agent's base rate b across all regions (the form blame uses,
    `Memory.error`, with kappa):  (took + kappa*b) / (tried + kappa).

    Holder, as perceived (the reading of strength against b, and of others' moves, is my choice):
      mine       held (strength above b) and nothing else seen moving it since it was claimed
      contested  held, and something else moves it too (a gust, a timer; later another agent)
      lost       was mine, strength fell to b, nothing else seen moving it
      another    strength at or below b (or never claimed) and something else moves it
      nobody     tried and never taking, nothing else moves it
      unknown    never tried, never seen moving
    b before any try is 1/2 (no record either way).

    The ownership SOV (step 2) is read off it: one SOV, its slot instances per region, molecules
    own:<kind>:<region> in their own track (own_slots), alive while the register says the slot is
    open, gone when it closes. Which slots open (REORG.md sec. 5; contested opens one too, the
    user's decision on a change out of the agent's control):
      unclaimed  claims never tried (perceived, or the region moved by something else): "what happens
                 if I push here?"
      control    tried and not taking (nobody): "what blocks it?"
      contested  held, and something else moves it too: "what else moves it?"
      lost       was mine, fell to b: "what took it?"
    another (tried, not taking, something else moves it) is a border: closed. mine opens nothing yet
    (uniqueness, step 6). Pull (times T), my choice within the user's order lost > control >
    unclaimed: unclaimed u = kappa/(kappa + other moves) (uniqueness weighting: a region something
    else also moves pulls less; at most 1); control and contested 1 + tried/(tried + kappa) (a claim
    started, more the more it was tried: in [1, 2)); lost 1 + held (at least 2: the more held, the
    more to lose). At the top an instance poses its question, own:q:<kind>:<region>, which fades by
    the half-life and leaves when its instance closes. Nothing reads the questions yet (step 3).
    """

    # what each kind needs of the claims on its region (contested needs nothing of the claims: its
    # question, "what else moves it?", is the changes' caused_by; first conditions of the claims too,
    # and the gust's flag paid its pushes' SOVs)
    NEEDS = dict(unclaimed=("causes",), control=("conditions",), contested=(), lost=("conditions",))

    QUESTION = dict(unclaimed="what happens if I push here?", control="what blocks it?",
                    contested="what else moves it?", lost="what took it?", uniqueness="is it mine alone?",
                    unknown="what is there?",
                    relation="will they be there?")

    def __init__(self, mind):
        self.mind = mind
        self.asked = {}  # question id -> (kind, region, tick posed)
        self.serves_of = {}    # instance id -> the concepts it serves
        self.parked = set()    # instances nothing could fill now (the parking rule)
        self.took_now = set()  # regions where a claim took since the phases last read the graph
        self.facts = frozenset()   # what the agent perceives now (set by the world the mind lives in)
        self.wants = {}        # region -> the change wanted there: a control slot the agent opens itself
                               # (REORG.md step 4, the force world: a wanted change is a region to hold)
        self.had = set()       # regions whose wanted change came: their control slot stays closed
        self.given_up = set()  # regions whose want was given up (Params.patience)
        self.gave_up_now = set()   # given up since the phases last read the graph
        self.helped_now = {}       # region -> who met the want there by their act, since the phases last read
        self.served = None     # concept -> (pay, relations needed): what the open instances fund (step 3);
                               # None while the register has no regions (the old triggers stand)
        self.momentum = {}     # (kind, region) -> progress momentum: a try on the region gave an outcome
        self.provided = None   # (kind, region) -> pull: the open instances, when the agent reads them off
                               # what it holds now (the thought world's possessions, minds, the body)
        self.rows = {}   # region -> dict(claims={push: [tried, took]}, other=int, other_since=int,
                         #                ever=bool, holder=str, history=[(tick, event)])
        self.given = set()   # given territory (own_agent's body; the cognitive chess ladder rung 3, 2026-10-31): regions the
                             # agent's own from the start, before any claim: held while in view, lost while gone from it.
                             # Held, it asks "is it mine alone?" as any held region does (first it asked nothing, and two
                             # chess minds owning every piece from the start found nothing to try and never moved: the
                             # calm open_slots warns of). Empty unless the world the mind lives in names them (a side's
                             # pieces), so every other mind runs as before

    def row(self, r):
        if r not in self.rows and r in self.__dict__.get("dormant", {}):   # stored (Params.dormancy): woken as it was
            self.rows[r] = self.dormant.pop(r)
        if r not in self.rows:
            self.rows[r] = dict(claims={}, other=0, other_since=0, ever=False, holder="unknown", history=[])
        return self.rows[r]

    def perceived(self, claims):
        """Regions perceived with their claims (region -> pushes on it): rows for them, claims untried."""
        for r, pushes in claims.items():
            row = self.row(r)
            for p in pushes:
                row["claims"].setdefault(p, [0, 0])

    def open_slots(self):
        """The ownership SOV's open slot instances: {(kind, region)}."""
        if not self.mind.p.territory:   # (ablation, Params.territory: no ownership, no slot)
            return set()
        if self.provided is not None:
            return set(self.provided)
        memo = self.__dict__.get("_memo")
        if memo is not None:
            if "slots" not in memo:
                memo["slots"] = self._open_slots()
            return set(memo["slots"])
        return self._open_slots()

    def _open_slots(self):
        out = {("relation", r) for r in self.relation_of()}
        released = self.__dict__.get("released") or {}
        admitted = self.__dict__.get("admitted")   # (Params.meta_territory: None when off; a set when on)
        for r, row in self.rows.items():
            if r in released:   # let go by meta-cognition (Params.meta_territory): no slot, until it comes back
                continue
            if admitted is not None and r not in admitted and r not in self.given and not row.get("tracked") and r not in self.wants:
                continue   # not territory yet: nothing is, at first, until meta-cognition admits it (Params.meta_territory)
            tried = sum(c[0] for c in row["claims"].values())
            h = row["holder"]
            if row.get("unknown") and not (self.mind.p.held_bids and r in self.wants):   # (Params.held_bids: wanted, control)
                # never in view, known only by a seen side's force on it (Params.unknown_slots; the user,
                out.add(("unknown", r))   # 2026-11-19: "an unknown should produce a pull"); closed when it comes into view
            elif r in self.wants:   # wanted, not yet had: a claim to make take, whatever its holder now
                out.add(("control", r))   # (REORG.md step 4)
            elif r in self.given_up:
                continue   # a want given up: its slot parked for good (nothing pays for it now)
            elif r in self.had and h in ("nobody", "another", "unknown"):
                continue   # had: the want's slot closed, however few of its tries took (first it fell back
                           # to "nobody" and reopened "what blocks it?" on a box already open; fiction ladder)
            elif h in ("unknown", "another") and not tried and (row["claims"] or row["other"]):
                out.add(("unclaimed", r))
            elif h == "nobody":
                out.add(("control", r))
            elif h in ("contested", "lost"):
                out.add((h, r))
            elif h == "mine":   # held: "is it mine alone?" stays open, answered by probes (REORG.md
                out.add(("uniqueness", r))   # sec. 5; first mine opened nothing, and an agent that
        return out                           # perceived everything as its own, on coincidences, went calm
                                             # and never tested a holding again)

    def pull(self, id):
        """An instance's (or its question's) pull, a multiple of T."""
        kind, r = id.split(":")[-2:]
        if self.provided is not None:
            return self.provided.get((kind, r), 0.0)
        row = self.rows.get(r)
        if row is None:
            return 0.0
        k = self.mind.p.kappa
        tried = sum(c[0] for c in row["claims"].values())
        if kind in ("unclaimed", "unknown"):   # (an unknown pulls as an unclaimed region does, my choice: curiosity, the pull
            return self.mind.p.curiosity * k / (k + row["other"])   # of unknowns no want pays for) temperament: curiosity
        if kind == "control":
            return 1.0 + tried / (tried + k)
        if kind == "contested":   # what is defended is how reliably it is mine now (the user,
            # 2026-10-24): 1 + holding strength x the uniqueness weight (REORG.md: a region something
            # else keeps moving pulls less). First 1 + held/2: the gust's flag, held on 20
            # coincidences, took the track 98 ticks of 150; a count, where lost's grief is the count
            return 1.0 + self.strength(r) * k / (k + row["other"])
        if kind == "lost":
            return 1.0 + self.held(r)
        if kind == "relation":   # "will they be there?": as hard as the slot it would help close, on the
            c = self.relation_of().get(r)   # region whose claim needs it (first a flat 1, the least of the
            x = next((x for x, rw in self.rows.items() if c in rw["claims"]), None) if c else None   # kinds,
            row = self.rows.get(x, {})   # and it never won the ownership track): the claim's control pull
            tried = sum(cc[0] for cc in row.get("claims", {}).values())
            return 1.0 + tried / (tried + k)
        if kind == "uniqueness":   # how much is still in doubt: how few tries back the holding, strong
            return k / (k + tried)  # on a coincidence, fading as probes confirm it (first 1 - strength:
                                    # with every early claim taking, b = 1, and one coincidence read as
                                    # certain)
        return 0.0

    def serve(self):
        """What the open instances fund (REORG.md step 3, the `serves` link): concept -> (pay, relations
        needed). An instance serves the claims on its region (the pushes, for the relation its kind
        needs: causes for unclaimed, conditions for control, contested and lost) and, but for
        unclaimed, the changes on its region (caused_by: what moves it). Pay is the instance's pull
        plus its momentum; a concept served by several takes the most. None while the register has
        no regions, or the agent provides its instances (the thought world reads them off what it
        holds): the old triggers stand there, until those minds' territory readings are decided."""
        if self.provided is not None or not any(row["claims"] for row in self.rows.values()):
            return None

        def reading(c):   # a gauge's reading (register_filling_+2): a detail of its change, not a concept
            tail = c.rsplit("_", 1)[-1]   # of its own to pay for (first paid one by one, and a contested
            try:                          # register's readings, each seen rarely, kept the calculator
                float(tail)               # agent waiting to watch what moved them)
                return True
            except ValueError:
                return False
        und = self.mind.understanding
        out = {}
        self.serves_of = {}   # instance id -> the concepts it serves (for cueing their SOVs)

        def fund(c, pay, needs):
            p, n = out.get(c, (0.0, ()))
            out[c] = (max(p, pay), tuple(sorted(set(n) | set(needs))))
            self.serves_of.setdefault(f"own:{k}:{r}", []).append(c)

        inv = self.mind.inquiry.actions if self.mind.inquiry else None
        by_region = {}   # each region's concepts, in the owner map's order (first the whole map was scanned for every slot)
        for c, o in (und.owners.items() if und else ()):
            by_region.setdefault(o, []).append(c)
        for k, r in self.open_slots():
            pay = self.pull(f"own:{k}:{r}") + self.momentum.get((k, r), 0.0)
            needs = self.NEEDS.get(k, ())
            if k == "uniqueness":   # "you explore conceptually what's unique to you; which explains why we
                # form our own niches of specialization" (the user, 2026-10-24; REORG.md step 6): a held
                # region pays for every open relation of its concepts, as much as its hold is unique
                # (first it paid for nothing but probes, and lamp A, the agent's alone, stayed as thin
                # as lamp B, a timer's)
                pay = self.mind.p.curiosity * self.mind.p.kappa / (self.mind.p.kappa + self.rows[r]["other"])
                needs = tuple(und.RELS) if und else ()
                for c in by_region.get(r, ()):
                    if c in und.rel and "_push:" not in c and not reading(c):
                        fund(c, pay, needs)
            if k == "contested" and self.rows[r].get("failed") and not self.rows[r]["other_since"]:
                needs = ("conditions",)   # contested by its own claim failing, nothing else seen moving
                                          # it: "what blocks it?" is the claims' conditions
            for c in self.rows[r]["claims"] if needs else ():
                if self.futile(c):   # its learned condition is not met here: nothing could fill it now, so it
                    continue         # is parked (the agent waits; S6-W03)
                if inv is not None and c not in inv:   # not invited now: nothing could fill it now, so
                    continue                           # it is parked, not paid (the parking rule; first
                                                       # paid, and a push invited only while a gust swung
                                                       # the flag held the SOV track 134 ticks of 150)
                fund(c, pay, needs)
            if k != "unclaimed" and und:
                for c in by_region.get(r, ()):
                    if c in und.rel and "_push:" not in c and not reading(c):
                        fund(c, pay, ("caused_by",))
        return out

    def live(self):
        """The open instances with a pull: open and not parked."""
        return {(k, r) for k, r in self.open_slots() if f"own:{k}:{r}" not in self.parked}

    def futile(self, c):
        """A claim predicted to do nothing in the situation now, by a reading the meta layer split from
        it (a learned condition, not yet met): its outcomes in this reading, two or more, mostly none."""
        meta = self.mind.meta
        if not meta or c not in meta.splits:
            return False
        hist = meta.modes.get(meta.reading_in(c, self.facts), [])
        none = sum(1 for h in hist if h[2] == frozenset({"no_change"}))
        return len(hist) >= 2 and none * 2 > len(hist)

    def unfillable(self):
        """Instances nothing could fill now, parked (the parking rule), where the register serves: one
        whose served concepts need nothing open, and a uniqueness instance with no claim invited to
        probe it (first they held the own track with nothing to do: a contested key whose movers were
        known kept the top, and the calculator agent pushed 6 times in 150 ticks)."""
        if self.served is None:
            return set()
        und, inv = self.mind.understanding, (self.mind.inquiry.actions if self.mind.inquiry else set())
        out = set()
        askable_ = self.__dict__.get("askable") or () if self.mind.p.ask_own_questions else ()
        for k, r in self.open_slots():
            i = f"own:{k}:{r}"
            if r in askable_ and k in ("control", "contested", "lost"):   # (Params.ask_own_questions: the agent's tool can answer how to
                continue                                                   #  make it the mind's: something can fill it — the asking)
            if self.rows.get(r, {}).get("gone"):   # its region is not here: nothing could fill it now (first a lost
                live_ = self.__dict__.get("live_lost") if self.mind.p.live_lost_slots else None   # (Params.live_lost_slots:
                if not (live_ and r in live_ and k == "lost"):   # still in the world, a lost slot can be filled)
                    out.add(i)                         # toy's slot stayed live on its old changes' questions, and the
                    continue                           # grief was refreshed forever; fiction ladder, rung 5)
            if k == "relation":   # parked only when its summoning claim is not invited now
                if self.relation_of().get(r) not in inv:
                    out.add(i)
                continue
            if k == "unknown":   # (Params.unknown_slots) filled by bringing it into view: parked only while nothing is on offer
                if not inv:      # to move with (it serves no concept of its own: it has never been perceived)
                    out.add(i)
                continue
            if k == "uniqueness":   # parked with no claim to probe and nothing of its concepts left to study
                if not any(c in inv for c in self.rows[r]["claims"]) and                         not any(und.needed(c) for c in self.serves_of.get(i, ())):
                    out.add(i)
            elif not any(und.needed(c) for c in self.serves_of.get(i, ())) and                     not (k == "contested" and any(c in inv for c in self.rows[r]["claims"])):
                out.add(i)   # (a contested region with an invited claim can still probe it)
        return out

    def observe(self, rec):
        """Each tick: the open instances are in the pool (refreshed: they live by the register, not by
        momentum); a closed one leaves with its question; one at the top poses its question."""
        mind = self.mind
        for key in list(self.momentum):   # momentum fades by the half-life without new tries
            self.momentum[key] *= 0.5 ** (1 / mind.p.h0)
            if self.momentum[key] < mind.p.floor:
                del self.momentum[key]
        self.served = self.serve()
        self.parked = self.unfillable()
        rec["own_open"], rec["own_closed"], rec["own_questions"] = [], [], []
        live = {f"own:{k}:{r}" for k, r in self.open_slots()} - self.parked
        for i in sorted(live):
            k, r = i.split(":", 2)[1:]   # (a region name can hold ":": a whole want's, all:a&b; 2026-11-14, first it crashed here)
            if i not in mind.pool:
                mind.pool[i] = clause(i, tags=("ownership", f"region:{r}"), sites=(f"{k}?{r}",))
            mind.pool[i].act = 1.0
            rec["own_open"].append(i)
        for i in [i for i in mind.pool if is_own(i) and not i.startswith("own:q:") and i not in live]:
            del mind.pool[i]
            rec["own_closed"].append(i)
        for q in [q for q in mind.pool if q.startswith("own:q:")]:
            if "own:" + q[6:] not in live:   # its instance closed: answered
                del mind.pool[q]
                self.asked.pop(q, None)
            else:
                mind.pool[q].act *= 0.5 ** (1 / mind.p.h0)
                if mind.pool[q].act < mind.p.floor:
                    del mind.pool[q]
                    self.asked.pop(q, None)
        for i in rec["levels"][-1]["winners"] if rec.get("levels") else ():
            if i in live and i in mind.pool:
                q = "own:q:" + i[4:]
                if q not in mind.pool:
                    k, r = i.split(":", 2)[1:]   # (a region name can hold ":": a whole want's, all:a&b; 2026-11-14, first it crashed here)
                    mind.pool[q] = clause(q, tags=("question", "ownership", f"region:{r}"), sites=(f"{k}?{r}",))
                    self.asked[q] = (k, r, mind.t)
                    rec["own_questions"].append(q)

    def base(self):
        """The agent's base rate of claims taking, over every region (1/2 before any try)."""
        tried = sum(c[0] for row in self.rows.values() for c in row["claims"].values())
        took = sum(c[1] for row in self.rows.values() for c in row["claims"].values())
        return took / tried if tried else 0.5

    def strength(self, r, b=None):
        row = self.rows.get(r)
        if row is None:
            return 0.0
        b = self.base() if b is None else b
        k = self.mind.p.kappa
        tried = sum(c[0] for c in row["claims"].values())
        took = sum(c[1] for c in row["claims"].values())
        return (took + k * b) / (tried + k) if tried else 0.0

    def held(self, r):
        """What was held: the claims on the region that took."""
        return sum(c[1] for c in self.rows.get(r, {}).get("claims", {}).values())

    def claimed(self, push, pushed, changed, predicted=None, seen=None):
        """A push's watch ended. Its claims: the region pushed, and every region it was ever followed
        by a change in (and those changed now). Each is tried; it took if the region changed and the
        changes predicted there came (the user's knowns: "my push filled the slot and the predicted
        effect came"; first any change, and a braced push that only pressed the block took as well as
        the slide it was predicted to give). With no prediction yet, a change is enough. A gauge's
        number is a detail, not a predicted change."""
        changed = set(changed)
        seen = set(seen or ())

        def gerund(e):
            tail = e.rsplit("_", 1)[-1]
            try:
                float(tail)
                return False
            except ValueError:
                return True

        def came(r):
            want = {e for e in (predicted or ()) if e.startswith(r + "_") and gerund(e)}
            return want <= seen
        reach = getattr(self, "reach", None)   # (Params.force_reach_claims: what the push's force reaches now)
        regions = {pushed} | changed | {r for r, row in self.rows.items() if push in row["claims"] and (reach is None or r in reach)}
        skip = self.__dict__.get("unclaimable")   # what the world says is no one's to claim (SovAgent.perceive: world.unclaimable)
        if skip:
            regions = {r for r in regions if not r.startswith(skip)}
        for k, r in self.open_slots():   # a try on a region with an open slot: its investigation has
            if r in regions:              # momentum (moved here from the concept, REORG.md sec. 3)
                self.momentum[(k, r)] = 1.0
        for r in regions:
            row = self.row(r)
            c = row["claims"].setdefault(push, [0, 0])
            took = r in changed and came(r)
            c[0] += 1
            c[1] += took
            row["fails"] = 0 if took else row.get("fails", 0) + 1   # tries running that did not take
            if not took:
                row.setdefault("fail_times", []).append(self.mind.t)
            if took:
                self.took_now.add(r)
            if row["ever"]:   # a claim on a held region that didn't take: contested until one takes again
                row["failed"] = not took           # (the user, 2026-10-24: "a single failure opens
                                                   # contested, not lost")
        self.update(self.rows)   # b is every region's: each row is read against it again

    def moved(self, changed, effects=(), context=None):
        """Regions that changed with no push of the agent's in flight: something else moved them. The
        state each move left its region in is recorded (`other_to`), for the purpose behind them."""
        skip = self.__dict__.get("unclaimable")   # (no one's to claim: no region, whoever moved it)
        for r in set(changed):
            if skip and r.startswith(skip):
                continue
            row = self.row(r)
            row["other"] += 1
            row["other_last"] = self.mind.t
            if row["ever"]:
                row["other_since"] += 1
        for e in effects:
            r = next((x for x in set(changed) if e.startswith(x + "_")), None)
            g = e[len(r) + 1:] if r else None
            if g and not g.lstrip("+-").replace(".", "").isdigit():
                self.record_other(r, g, context)
        self.update(self.rows)

    def record_other(self, r, g, context):
        """A move by something else left region r in state g, in this context (the facts)."""
        row = self.row(r)
        to = row.setdefault("other_to", {})
        to[g] = to.get(g, 0) + 1
        row.setdefault("other_moves", []).append((g, frozenset(context or ())))
        row.setdefault("other_times", []).append(self.mind.t)

    def unexplained(self, r, e, context=None):
        """A change on a region the agent's push did not act on and did not predict: recorded with the
        moves something else made (inside a watch: first only moves with no push in flight counted, and
        a neighbour whose pushes all fell inside the agent's watches was never seen moving anything)."""
        g = e[len(r) + 1:] if e.startswith(r + "_") else None
        if g and not g.lstrip("+-").replace(".", "").isdigit():
            self.record_other(r, g, context)

    def purpose(self, r):
        """The state something else keeps a region in, if its moves are directed (S6-W01; the user,
        2026-10-25: intentionality before identity): at least two moves by something else, every one
        leaving the region in the same state. A gust that moves it both ways has no single target. The
        agent infers a purposeful other from the pattern alone: nothing tells it a doer exists."""
        to = self.rows.get(r, {}).get("other_to", {})
        return next(iter(to)) if len(to) == 1 and sum(to.values()) >= 2 else None

    def goals(self, r):
        """The purposes behind something else's moves on a region, read by context (S6-W02, same action,
        different goal): {None: state} if every move leaves it in one state; {fact: state, "not " +
        fact: state} if a fact of the context splits the moves into two halves (two or more each), each
        to one state, the states different, as the meta layer splits a conflated push; None when no
        fact tells them apart: uncertain (the curriculum: remain uncertain when behaviour is
        ambiguous)."""
        p = self.purpose(r)
        if p:
            return {None: p}
        moves = self.rows.get(r, {}).get("other_moves", [])
        for tag in sorted(set().union(*(c for _, c in moves)) if moves else ()):
            if tag.startswith(r + "_"):   # the region's own state is where a move starts, not its context
                continue                  # (first counted: any toggle, a gust's too, split on it)
            yes = [g for g, c in moves if tag in c]
            no = [g for g, c in moves if tag not in c]
            if len(yes) < 2 or len(no) < 2:
                continue
            gy, gn = max(set(yes), key=yes.count), max(set(no), key=no.count)
            # each half 75% one state, the meta layer's tolerance for a boundary (first all of each
            # half, and one stray move kept a neighbour's two goals unread)
            if gy != gn and yes.count(gy) >= 0.75 * len(yes) and no.count(gn) >= 0.75 * len(no):
                return {tag: gy, "not " + tag: gn}
        return None

    def responsive(self, r, x, k=6):
        """Whether something else's moves on region r answer the agent's need on region x (S6-W03; the
        user, 2026-10-25: a relation is a purpose conditioned on the agent's own situation): its rate of
        moving r within k ticks after a claim of the agent's on x failed, against its rate at other
        times. The window is 6 ticks: a move seen inside a watch is stamped at the watch's end, up to 3
        ticks after it happened (first 3, and a partner's answers fell just outside). Returns (rate
        inside, rate outside, moves)."""
        self._outside = 1.0   # the share of its moves outside the windows (1 until there are any)
        self._expected_out = 0.0
        row = self.rows.get(r, {})
        need = self.needed_states(r, x)   # moves toward a state the agent's claim on x has taken in; the
        moves = [t for t, (g, _) in zip(row.get("other_times", []), row.get("other_moves", []))
                 if not need or g in need]  # rest (a spring seating it again) is not the other answering
        fails = self.rows.get(x, {}).get("fail_times", [])
        if not moves or not fails:
            return 0.0, 0.0, len(moves)
        window = set()   # the ticks within k after a failure (a move inside the failed push's own watch is recorded
        for f in fails:  # at the same tick as the failure)
            window.update(range(f, f + k + 1))
        span = max(1, self.mind.t)
        covered = {t for t in window if t < span}
        inside = sum(1 for t in moves if t in window)
        # its rate of moving inside those windows against its rate outside them (first the share of its
        # moves inside against the share of time they cover: with the agent trying often the windows
        # covered half the ticks, and a timed partner read as answering)
        rate_in = inside / max(1, len(covered))
        rate_out = (len(moves) - inside) / max(1, span - len(covered))
        self._outside = (len(moves) - inside) / len(moves)   # the share of its moves outside those windows
        # the moves one would expect outside the windows if it moved regardless of the agent: with the windows
        # covering nearly every tick (an agent that tries all the time) none are expected there, and none seen
        # is no evidence of answering (first read as a relation, and the wind, which blows on its own, was
        # summoned forty times; fiction ladder, rung 1)
        self._expected_out = len(moves) * (span - len(covered)) / span
        return round(rate_in, 3), round(rate_out, 3), len(moves)

    def needed_states(self, r, x):
        """The states of region r the agent's claims on region x have taken in (from the meta layer's
        record of their outcomes and the situations they came in)."""
        memo = getattr(self, "_memo", None)   # one relation_of pass reads each pair once (nothing writes during it)
        if memo is not None and ("n", r, x) in memo:
            return memo[("n", r, x)]
        out = self.needed_states_read(r, x)
        if memo is not None:
            memo[("n", r, x)] = out
        return out

    def needed_states_read(self, r, x):
        pre = r + "_"
        return {f[len(pre):] for f in self.took_facts(x) if f.startswith(pre)}

    def took_facts(self, x):
        """The facts of every situation a claim on region x took in (through its splits): what needed_states filters by
        region. Kept until the meta layer's records or x's claims change (first each pair re-walked them, and a long chess
        run spent a third of its time filtering the same situations)."""
        meta = self.mind.meta
        if not meta:
            return frozenset()
        claims = self.rows.get(x, {}).get("claims", {})
        kept = self.__dict__.setdefault("_took", {}).get(x)
        if kept is not None and kept[0] == meta.version and kept[1] == len(claims):
            return kept[2]
        out, pre, none = set(), x + "_", frozenset({"no_change"})
        for c in claims:
            todo = [c]
            while todo:
                y = todo.pop()
                for _, ctx, mode in meta.modes.get(y, []):
                    if mode != none and any(e.startswith(pre) for e in mode):
                        out |= ctx
                if y in meta.splits:
                    todo += [meta.splits[y]["yes"], meta.splits[y]["no"]]
        self._took[x] = (meta.version, len(claims), out)
        return out

    def relation_of(self):
        """relation_of_now (below), read once while Territory._memo stands (Mind.think: the phases, inquiry and the territory's observe)."""
        memo = self.__dict__.get("_memo")
        if memo is not None:
            if "rel" not in memo:
                memo["rel"] = self.relation_of_now()
            return dict(memo["rel"])
        return self.relation_of_now()

    def relation_of_now(self):
        """Relation slots (S6-W03; the user, 2026-10-25: "will they be there?"): region r -> the agent's
        claim on another region x whose outcome on r varies with nothing in the situation to tell when
        (the meta layer: unexplained, a hidden choice), where something else's moves on r answer the
        agent's failed claims on x (responsive: at most one of its moves in ten outside the windows after
        them, five moves or more (three let a timed partner in on chance); first twice its outside rate, and a timed partner, unable to start
        a hold while holding, read as answering). First: a
        claim futile alone, and a partner who always answered read as part of the push's own effect,
        so it never was; that is right, an always-answering partner is a mechanism. A relation is
        another's doing the agent can rely on but cannot be sure of."""
        if getattr(self, "_rel_at", None) == self.mind.t:   # once per tick (it is read by every pull)
            return self._rel
        out = {}
        meta = self.mind.meta
        self._rel_at, self._rel = self.mind.t, out
        if not meta:
            return out
        self._memo = {}
        for x, row in self.rows.items():
            for c in row["claims"]:
                readings, todo = [], [c]
                while todo:
                    y = todo.pop()
                    readings.append(y)
                    if y in meta.splits:
                        todo += [meta.splits[y]["yes"], meta.splits[y]["no"]]
                for y in readings:
                    if y not in meta.unexplained:
                        continue
                    for e in meta.opposed(meta.modes.get(y, [])):
                        r = next((rr for rr in self.rows if e.startswith(rr + "_") and rr != x), None)
                        if not r:
                            continue
                        if not self.needed_states(r, x):   # what the claim needs is not known until it has
                            continue                       # taken once (first counted every move, and the
                                                           # spring, set off by the agent's own preparation,
                                                           # read as answering)
                        if ("r", r, x) in self._memo:   # (with what responsive leaves behind)
                            rate_in, rate_out, n, self._outside, self._expected_out = self._memo[("r", r, x)]
                        else:
                            rate_in, rate_out, n = self.responsive(r, x)
                            self._memo[("r", r, x)] = (rate_in, rate_out, n, self._outside, self._expected_out)
                        if n < 5 or self._outside > 0.1:   # not responsive: the tail is not needed
                            continue
                        seen_out = round(self._outside * n)
                        # P(this few outside | it moves regardless of the agent), in log space (first lam ** j /
                        # j!, which overflowed once another mind moved a region every turn: cognitive chess rung 3,
                        # two Gerundelle minds on one board)
                        p_few = poisson_cdf(seen_out, self._expected_out)
                        if p_few < 0.05:   # it moves almost only when the agent needs it, and that few moves
                            # outside would be unlikely if it did not answer
                            out[r] = c
        self._memo = None
        return out

    def others(self):
        """The purposeful others inferred: region -> the state kept there."""
        return {r: g for r in self.rows if (g := self.purpose(r))}

    def update(self, regions):
        b = self.base()
        t = self.mind.t
        for r in regions:
            row = self.rows[r]
            tried = sum(c[0] for c in row["claims"].values())
            took = sum(c[1] for c in row["claims"].values())
            s = self.strength(r, b)
            if not self.mind.p.territory:   # (ablation, Params.territory: perceived, never held; claims kept as tries)
                h = "nobody" if tried else "unknown"
            elif self.mind.p.world_gain_regions and r in (self.__dict__.get("to_gain") or ()) and not row.get("for_good"):
                h = "nobody"   # (Params.world_gain_regions: the world's to gain, not had yet: a control slot asks how)
            elif r in self.given:   # given territory: held while in view, lost while gone (and held again when back:
                row["ever"] = True   # no claim is needed to make it the agent's, as none made it so)
                h = "lost" if row.get("gone") else "contested" if row.get("threatened") else "mine"   # (SovAgent.track_region's contested)
                if h == "lost" and row.get("lost_at") is None:
                    row["lost_at"] = took
            elif self.__dict__.get("read_held") and r.startswith(self.read_held):
                # held by reading only (the world declares it, world.read_held; the user, 2026-11-13, "Held by reading only"): claims on it
                # are kept, so pushes on it are served and attended, but never make it the agent's; only the agent's own reading does
                # (given, above). First, in go, a placement's claim on the opportunity at its point made it "mine" while White could
                # still live there, and those states became what the mind wanted back
                h = "another" if row["other"] else "nobody" if tried else "unknown"
            elif row["ever"] and (row.get("gone") or row.get("lost_at") == took):
                # a held thing gone from view (taken: the world says who, `gone`) is lost, past any strength, and
                # stays lost until a claim on it takes again (first a region's holding was its claims' rate only,
                # and a toy carried off was still "mine"; fiction ladder, rung 5)
                if row.get("lost_at") is None:
                    row["lost_at"] = took
                h = "lost"
            elif tried and took and (s > b or took == tried):   # every try took: nothing contradicts it
                                                                # (first s > b alone, and with every claim
                                                                # taking, b = 1 and nothing was held)
                if not row["ever"]:
                    row["ever"] = True
                    row["other_since"] = 0
                # contested while the other's last move is still warm (it cools by the half-life, h0, below cold:
                # a contest no one keeps up is over; first contested for good once anyone else had moved it, and
                # Mara probed a latch Leo had long stopped touching; fiction ladder, rung 4)
                warm = 0.5 ** ((t - row.get("other_last", t)) / self.mind.p.h0) >= self.mind.p.cold
                h = "contested" if (row["other_since"] and warm) or row.get("failed") else "mine"
                row["below_since"] = None
            elif row["ever"]:
                # hysteresis (the user, 2026-10-24): a held region whose strength falls to b is contested
                # first; it goes lost (or another's) only if it stays below for the mind's half-life
                # (first lost at once, and the catch's latch and spring flipped mine, lost, mine)
                if row.get("below_since") is None:
                    row["below_since"] = t
                if t - row["below_since"] < self.mind.p.h0:
                    h = "contested"
                else:   # (Params.grievance: a mind that grieves reads its held thing, taken in view, as lost)
                    h = "another" if row["other"] and not self.mind.p.grievance else "lost"
            elif row["other"]:
                h = "another"
            elif tried:
                h = "nobody"
            else:
                h = "unknown"
            if h != "lost":
                row["lost_at"] = None
            if h != row["holder"]:
                was = row["holder"]
                event = ("claimed" if h == "mine" and was in ("unknown", "nobody", "another") else
                         "re-tested" if h in ("mine", "contested") and was == "lost" else
                         "lost" if h == "lost" else h)
                row["history"].append((t, event))
                row["holder"] = h

    def readout(self):
        """The register as rows: region -> holder, strength, held, claims, the understanding of each
        claim's concept (the understanding register), history."""
        und, b = self.mind.understanding, self.base()
        out = {}
        for r, row in sorted(self.rows.items()):
            out[r] = dict(holder=row["holder"], strength=round(self.strength(r, b), 2), held=self.held(r),
                          claims={p: tuple(c) for p, c in sorted(row["claims"].items())},
                          understanding={p: round(und.level(p), 2) for p in row["claims"]} if und else {},
                          history=list(row["history"]))
        return out


class Inquiry:
    """Experiments as molecules (DRIFT.md; the user, 2026-10-23: "based on the structure of the SOV, it
    would suggest experiments that would promote understanding to resolve the hole. Where the
    experiment suggestions would be their own molecules that fight for attention").

    A standing question (an SOV's open slot, posed at the top) suggests experiments by its slot:
      causes?c     c is an action: do c.
      conditions?c c is an action: change something first, then do c (each other action that changes
                   something, and each not yet tried, as the change).
      caused_by?c  c is a change: do an action not yet tried, or wait and watch.
      co_occurs?c  wait and watch.
    And a push conflated with no boundary in the situation (meta: unexplained) is tried after a wait
    of one or two ticks: what is left to vary is the moment.
    An experiment is a molecule `exp:<slot>:<c>[:<first>]` whose activation is how open its slot is;
    it binds only to an instance of c, competes in its own track (exp_slots), and fades with its
    question. The world the mind lives in says which concepts are actions (`actions`); the one that
    wins the top is offered to it (rec["experiments"]), and an experiment done leaves the pool.
    """

    def __init__(self, mind):
        self.mind = mind
        self.actions = set()   # concepts that are actions now (set by the world the mind lives in)
        self.plans = {}        # experiment id -> (slot, concept, steps)
        self.done = {}         # experiment id -> times done
        self.leaves = {}       # action -> the facts its last try left (set by the world the mind lives in)
        self.still = False     # the world changes only when the agent acts (set by the world the mind lives in):
        # then waiting varies nothing, and experiments made only of waiting are not suggested (cognitive code
        # ladder, Gerundelle arm: in a code world the same fill was retried after a tick's wait, again and again)

    def concept(self, eid):
        return self.plans[eid][1] if eid in self.plans else eid.split(":", 3)[2]

    def decay(self, eid):
        """What an experiment is still worth for having been done before: q / (q + times done), q the mind's
        persistence (temperament; 1 is Inquiry's own 1 / (1 + done))."""
        q = self.mind.p.persistence
        return q / (q + self.done.get(eid, 0))

    def changes(self):
        """Actions that change something: seen to cause something (in the register)."""
        und = self.mind.understanding
        return {a for a in self.actions if und.funding(a, "causes") >= 1.0}

    def suggest(self, r, c):
        """The experiments a question about c's slot r suggests: [(id, steps)]."""
        und, out = self.mind.understanding, []
        tried = lambda a: und.funding(a, "causes") > 0
        if self.mind.p.ask_experiments:   # (Params.ask_experiments) an ask on offer about c answers the question: the experiment "ask"
            for a in sorted(x for x in self.actions if isinstance(x, str) and x.startswith("ask_push:") and x.endswith("_" + c)):
                out.append((f"exp:ask:{r}:{c}", [a]))
        if r == "causes" and c in self.actions:
            out.append((f"exp:causes:{c}", [c]))
        if r in ("causes", "conditions") and c in self.actions and self.mind.meta and c in self.mind.meta.unexplained                 and not self.still:   # (in a still world the moment does not vary: nothing is left to vary)
            # its outcomes split and nothing in the situation tells them apart: try it at another moment
            # (DRIFT.md: the earlier agent's rest ticks; their home is a conflation with no boundary)
            for k in (1, 2):
                out.append((f"exp:{r}:{c}:after_{k}", ["wait"] * k + [c]))
        if r == "conditions" and c in self.actions:   # and a situation not yet tried, where a boundary
            firsts = self.preparations(c)              # may yet show (first: elif, and a gust's flag swing
                                                       # that marked the lid unexplained left it timing alone)
            new = self.untried_for(c)   # a change that makes a situation c was never tried in is the one
            leads = [a for a in firsts   # to try first: only it can show a
                     if any(e in new for (rel, e) in und.rel.get(a, {}) if rel == "causes")]   # condition
            # a condition the mind was told is a hypothesis to test: what would bring it about is the
            # preparation to try first (a push known to cause it, else a push on the object it is about). First
            # told receipts reached the register and no experiment, and a mind told "the latch holds it shut"
            # went back to the flag (fiction ladder, rung 2; the finding: Attest reached understanding, not action)
            told = [o for (rel, o), e in und.rel.get(c, {}).items()
                    if rel == "conditioned_by" and e[1] > 0 and not o.startswith("not:")]
            if self.mind.p.dreamed_conditions and self.mind.meta and c in self.mind.meta.unexplained:
                # and a condition the mind dreamed is one too (Params.dreamed_conditions), where the push is conflated and no
                # boundary was found in what was lived (meta: unexplained): the dream names the boundary to try, the world's
                # answers fund. Gated on the standing confusion: ungated, every dreamed edge spawned experiments whose
                # preparations are themselves turns, and seed 0's three transfer-fast problems stopped settling (rung2d,
                # 2026-11-15: the cure worked on the orbiters and taxed the healthy)
                told += [o for (rel, o) in und.__dict__.get("imagined", {}).get(c, {})
                         if rel == "conditioned_by" and not o.startswith("not:") and o not in told]
            told_leads = [a for a in self.preparations(c) if any(("causes", o) in und.rel.get(a, {}) for o in told)]
            if told and not told_leads:
                objs = {o.rsplit("_", 1)[0] for o in told}
                told_leads = [a for a in self.preparations(c) if und.owners.get(a) in objs]
            # no lead, in a still world: a known preparation can only re-make a known situation (nothing else moves
            # between tries), and only one not yet tried can make a situation c was never tried in. First the four
            # first known changes, and in a code world of 159 fills the same four were re-tried before every run,
            # one 29 times, and the answer was never tried (the cognitive code ladder, Gerundelle arm). Not in a
            # moving world: there a known preparation may meet a new moment (applied everywhere, it moved T78's
            # specialization: one seed of five lost)
            untried_preps = [a for a in firsts if und.funding(a, "causes") <= 0] if self.still else []
            rest = leads or untried_preps[:4] or firsts[:4]   # (first: the alphabetically first changes, and the
                                                              # latch was never parted before the lid was pushed)
            if told_leads and self.mind.p.credulity < 0.5:   # a skeptic tests the alternatives beside the word
                firsts = told_leads + [a for a in rest if a not in told_leads]
            else:
                firsts = told_leads or rest
            for a in firsts:
                out.append((f"exp:conditions:{c}:{a}", [a, c]))
        if r == "caused_by" and c not in self.actions:
            for a in sorted(a for a in self.actions if not tried(a))[:2]:
                out.append((f"exp:caused_by:{c}:{a}", [a]))
            if not self.still:   # waiting to watch: nothing comes in a still world but what the agent does
                out.append((f"exp:caused_by:{c}:wait", []))
        elif r == "co_occurs" and c in self.actions:   # what an action comes with: seen by doing it
            out.append((f"exp:co_occurs:{c}", [c]))
        elif r == "co_occurs" and not self.still:
            out.append((f"exp:co_occurs:{c}:wait", []))
        if r == "co_occurs" and c not in self.actions and self.mind.p.confound_experiments:   # brought again another way
            makers = sorted(a for a in self.actions if und.funding(a, "causes") > 0 and ("causes", c) in und.rel.get(a, {}))
            for push in makers:
                for prep in self.preparations(push)[:4]:
                    out.append((f"exp:co_occurs:{c}:{prep}:{push}", [prep, push]))
        return out

    def preparations(self, c):
        """What could be changed before c: each other action that changes something, and each not yet
        tried."""
        und = self.mind.understanding
        out = sorted(self.changes() - {c}) + sorted(a for a in self.actions - {c} if und.funding(a, "causes") <= 0)
        # one ruled out ("not:a", its experiment found the push as usual) is answered: not suggested again
        # (first suggested on, and a gust's coincidence kept the flag pushes ahead of the latch)
        return [a for a in out if ("conditioned_by", f"not:{a}") not in und.rel.get(c, {})]

    def untried_for(self, c):
        """The facts c has been tried with fewer than twice (an outcome that comes in some tries and not
        others counts from twice each way: the meta layer's `opposed`): changes the actions cause,
        seen in under two of the situations recorded for c's readings (the meta register's modes,
        through its splits)."""
        meta = self.mind.meta
        if meta is None:
            return set()
        seen, todo, n = {}, [c], 0
        while todo:
            x = todo.pop()
            for _, ctx, _ in meta.modes.get(x, []):
                n += 1
                for f in ctx:
                    seen[f] = seen.get(f, 0) + 1
            if x in meta.splits:
                todo += [meta.splits[x]["yes"], meta.splits[x]["no"]]
        if not n:
            return set()
        made = {e for a in self.actions for (rel, e) in self.mind.understanding.rel.get(a, {}) if rel == "causes"}
        # in a still world once is enough: a situation gives the outcome it gave (twice is for a moving world, where an
        # outcome can come and go; with twice nearly every fill in a code world was a lead, and the one that made a
        # situation never tried did not stand out; the cognitive code ladder, Gerundelle arm)
        return {e for e in made if seen.get(e, 0) < (1 if self.still else 2)}

    def observe(self, rec):
        mind, und = self.mind, self.mind.understanding
        m0 = mind.p.sov_m0
        standing = set()
        for q, (c, r) in und.questions.items():
            if (c, r) in und.__dict__.get("released", {}):   # let go (Params.acceptance): nothing suggested for it
                continue
            if q not in mind.pool:
                continue
            value = 1.0 - min(1.0, und.funding(c, r) / m0)   # how open the slot is
            if mind.territory.served is not None:   # times what the ownership slot it serves pays (step 3)
                value *= mind.territory.served.get(c, (0.0, ()))[0]
            for eid, steps in self.suggest(r, c):
                standing.add(eid)
                self.plans[eid] = (r, c, steps)
                v = value * self.decay(eid)   # the same experiment again teaches less
                if v < mind.p.floor:   # worth nothing more: not offered
                    continue
                if eid in mind.pool:
                    mind.pool[eid].act = max(mind.pool[eid].act, v)
                else:
                    mind.pool[eid] = clause(eid, tags=("experiment", f"about:{c}"), sites=(f"{r}?{c}",))
                    mind.pool[eid].act = v
        if mind.p.dreamed_conditions and mind.meta:   # a conflation the meta layer could not explain is a standing question of its
            # own, whatever the conditions slot's funding: the slot closed on generic receipts while the outcomes stayed bimodal,
            # and the question died with the confusion still standing (clean code rung 2, 2026-11-15: the gated first cut never
            # fired — by the time a push was unexplained its question was gone, and the gated runs matched the baseline problem for
            # problem). Settled thoughts reopen on contradiction (README, the memory layer): where a dream has named a boundary to
            # try, the confusion itself poses the conditions question and offers its experiments
            for c in sorted(mind.meta.unexplained):
                if c not in self.actions or not any(
                        rel == "conditioned_by" for (rel, o) in und.__dict__.get("imagined", {}).get(c, {})):
                    continue
                value = 1.0   # the confusion stands whole, however funded the slot reads
                if mind.territory.served is not None:
                    value *= mind.territory.served.get(c, (0.0, ()))[0]
                for eid, steps in self.suggest("conditions", c):
                    standing.add(eid)
                    self.plans[eid] = ("conditions", c, steps)
                    v = value * self.decay(eid)
                    if v < mind.p.floor:
                        continue
                    if eid in mind.pool:
                        mind.pool[eid].act = max(mind.pool[eid].act, v)
                    else:
                        mind.pool[eid] = clause(eid, tags=("experiment", f"about:{c}"), sites=(f"conditions?{c}",))
                        mind.pool[eid].act = v
        terr = mind.territory   # a uniqueness question ("is it mine alone?") suggests probes: try a claim
        for q in [q for q in mind.pool if q.startswith(("own:q:uniqueness:", "own:q:contested:"))]:   # on the
            r = q.split(":")[-1]   # region again; its outcome tests the holding. A contested region probes
            kind = q.split(":")[2]   # too: still held, "is the change mine?" stays open beside "what else
            if r not in terr.rows:   # moves it?" (first only uniqueness, and a block contested by a gust
                continue             # kept the effect of one push tried in the gust, never tried again)
            for c in sorted(a for a in terr.rows[r]["claims"] if a in self.actions and not terr.futile(a)):
                eid = f"exp:probe:{c}"   # (a claim predicted to do nothing here is not probed: parked)
                standing.add(eid)
                self.plans[eid] = ("probe", c, [c])
                v = terr.pull(f"own:{kind}:{r}") * self.decay(eid)
                if v < mind.p.floor:
                    continue
                if eid in mind.pool:
                    mind.pool[eid].act = max(mind.pool[eid].act, v)
                else:
                    mind.pool[eid] = clause(eid, tags=("experiment", f"about:{c}"), sites=(f"probe?{c}",))
                    mind.pool[eid].act = v
        meta = mind.meta   # a want whose way is known but whose condition is not met, and not the agent's to
        for r, goal in sorted(terr.wants.items()) if meta and not self.still else ():   # make (its own preparations ruled out, or
            for c in sorted(terr.rows.get(r, {}).get("claims", {})):   # none known to make it): wait for it,
                if c not in meta.splits:                              # watching (S6-W03: the agent waits). An
                    continue                                          # experiment like the others, paid by
                sp = meta.splits[c]                                   # the want's control pull, fading with
                tag = sp["tag"]                                       # repeats: whether a mind waits or
                if tag in terr.facts:                                 # wanders off is its pulls' doing
                    continue
                if not any(goal in h[2] for h in meta.modes.get(sp["yes"], [])):
                    continue
                makers = [a for a in self.actions if tag in self.leaves.get(a, ())]   # pushes seen to leave it
                if any(("conditioned_by", f"not:{a}") not in und.rel.get(c, {}) for a in makers):
                    continue   # the agent can bring it about itself: a preparation, not a wait
                eid = f"exp:await:{c}"
                standing.add(eid)
                self.plans[eid] = ("await", c, ["wait"])
                v = terr.pull(f"own:control:{r}") * self.decay(eid)
                if v < mind.p.floor:
                    continue
                if eid in mind.pool:
                    mind.pool[eid].act = max(mind.pool[eid].act, v)
                else:
                    mind.pool[eid] = clause(eid, tags=("experiment", f"about:{c}"), sites=(f"await?{c}",))
                    mind.pool[eid].act = v
        for q in [q for q in mind.pool if q.startswith("own:q:unclaimed:")]:   # "what happens if I push here?",
            r = q.split(":")[-1]   # posed at the top (curiosity about the region): its claims' own causes
            if r not in terr.rows:   # experiments are what answer it, paid by the instance's pull (REORG step 3:
                continue             # the questions read. First unread, and a mind curious about the latch
            pay = terr.pull(f"own:unclaimed:{r}")   # pushed the flag; fiction ladder, rung 0)
            for c in sorted(a for a in terr.rows[r]["claims"] if a in self.actions and und.funding(a, "causes") <= 0):
                eid = f"exp:causes:{c}"
                standing.add(eid)
                self.plans[eid] = ("causes", c, [c])
                v = pay * self.decay(eid)
                if v < mind.p.floor:
                    continue
                if eid in mind.pool:
                    mind.pool[eid].act = max(mind.pool[eid].act, v)
                else:
                    mind.pool[eid] = clause(eid, tags=("experiment", f"about:{c}"), sites=(f"causes?{c}",))
                    mind.pool[eid].act = v
        for q in [q for q in mind.pool if q.startswith("own:q:relation:")]:   # "will they be there?": try the
            r = q.split(":")[-1]   # claim to signal the need (it won't take alone), then again once the watch
            c = terr.relation_of().get(r)   # ends; whether the other came is the answer (the user, 2026-10-25:
            if not c or c not in self.actions:   # the claim is the probe, not the intended action)
                continue
            eid = f"exp:summon:{c}"
            standing.add(eid)
            self.plans[eid] = ("summon", c, [c, c])
            v = terr.pull(f"own:relation:{r}") * self.decay(eid)
            if v >= mind.p.floor:
                if eid in mind.pool:
                    mind.pool[eid].act = max(mind.pool[eid].act, v)
                else:
                    mind.pool[eid] = clause(eid, tags=("experiment", f"about:{c}"), sites=(f"summon?{c}",))
                    mind.pool[eid].act = v
        for eid in [i for i in mind.pool if is_exp(i) and i not in standing]:
            del mind.pool[eid]   # its question is answered or forgotten
        if mind.p.mental_energy is not None:   # what inquiry offers is worth its value times the energy left; below the floor it is
            e = getattr(mind, "energy", 1.0)    # not offered (the user: mental energy can't be infinite)
            for eid in [i for i in mind.pool if is_exp(i)]:
                mind.pool[eid].act *= e
                if mind.pool[eid].act < mind.p.floor:
                    del mind.pool[eid]
        top = [i for i in rec["levels"][-1]["winners"] if is_exp(i) and i in mind.pool]
        bids = rec["levels"][-1]["bids"]
        rec["experiments"] = sorted(top, key=lambda i: (-bids.get(i, 0.0), i))

    def result(self, eid, same):
        """What an experiment found. A conditions experiment whose push came out as it usually does
        (same) rules its preparation out: "not this", funding the slot by one part in as many
        preparations as were suggested; all ruled out, the question is answered ("it turns on none of
        these"). First a conditions slot with no condition to find stayed open forever, and its
        experiments cycled."""
        if eid not in self.plans:
            return
        r, c, steps = self.plans[eid]
        if r == "conditions" and same and len(steps) == 2:
            und = self.mind.understanding
            ruled = sum(1 for (rel, o) in und.rel.get(c, {}) if rel == "conditioned_by" and o.startswith("not:"))
            # in a still world, every preparation there is, those already ruled out too (preparations() leaves them
            # out: counted among those left, later ones weigh more, and in a code world the run's question closed at
            # about two thirds; 2026-10-28). Not in a moving world: tried there, the null world's agent stopped
            # experimenting before every preparation was ruled out, its slots never closed, and it went quiet with its
            # graph still live, the reverse of T80's collapse. Open: when a question should stop, in a world where the
            # agent can stop asking it
            n = max(1, len(self.preparations(c)) + (ruled if self.still else 0))   # one part in every preparation (first: in
                                                     # those suggested, and with one lead suggested, one
                                                     # ruled out nearly closed the slot)
            # each part a 1/n share of the funding at which a slot stops being open (1.0, Understanding.open_slots),
            # so the question is answered when all are ruled out, as above. First m0/n: a part written in the units of
            # understanding (m0) against a question that closes in the units of answering (1.0), so it closed when half
            # were ruled out, against this docstring and DRIFT.md's fix ("one part in all preparations", against
            # closing early). In a code world of 159 fills the half rule closed the run's question after 64 runs, the
            # want's slot parked, and the agent surveyed fills instead of testing them (the cognitive code ladder,
            # Gerundelle arm). The user, 2026-10-28: the honest repair, everywhere. Three tests had grown around the
            # half rule and were repaired to test what they describe (T79's sadness against a no-push control, T80's
            # null world given the ticks its collapse now takes, T71 rechecked)
            und.add(c, "conditioned_by", f"not:{steps[0]}", "worked", 1.0 / n)
            und.inert.add(f"not:{steps[0]}")

    def carried(self, q):
        """Whether a question has experiments of its own in the pool to carry it."""
        return any(p[1] == self.mind.understanding.questions[q][0] and p[0] == self.mind.understanding.questions[q][1]
                   and eid in self.mind.pool for eid, p in self.plans.items())

    def did(self, eid):
        """The world did the experiment: it leaves the pool (asked again only by its question). With Params.acceptance, a question whose
        experiments keep bringing nothing new (its slot's funding the same at each one) is let go after as many as the mind's
        acceptance: released from attention, not forgotten (Understanding.released)."""
        self.done[eid] = self.done.get(eid, 0) + 1
        k = self.mind.p.acceptance
        und = self.mind.understanding
        if k is not None and und is not None and eid in self.plans:
            r, c, _ = self.plans[eid]
            slot = r
            f = und.funding(c, slot)
            seen = self.__dict__.setdefault("tried_at", {})
            last, n = seen.get((c, slot), (None, 0))
            n = n + 1 if last is not None and f <= last else 0
            seen[(c, slot)] = (f, n)
            if n >= k:
                und.release(c, slot)
        self.mind.pool.pop(eid, None)
        self.mind.spend()   # an experiment begun is a thought (Params.mental_energy)


class DesignedWorld:
    """A world built from a target structure so that experience of it can teach that structure.

    target: typed links over role names, ("causes", X, Y) or ("conditions", C, X). names: role ->
    clause id (the domain). How a link becomes experience:
      causes X Y      Y is perceived on the tick after X.
      conditions C X  X goes well (outcome +1) when C is present and badly (-1) when it is absent;
                      each episode C is present at random with probability p. With gate=True,
                      X's effects (what it causes) also happen only when C holds: C enables X.
    A chain step with nothing conditioning it is good when it is a leaf (it gives the chain stakes).
    Episodes are separated by gaps of random noise. A decoy clause is either absent, present at
    random independently of everything (an honest world), or present exactly when the first
    condition is (a shortcut world: condition and decoy cannot be told apart from experience).
    Deterministic for a seed.
    """

    def __init__(self, target, names, gaps=(1, 3), noise=6, p=0.5, decoy=None, decoy_name="a_blue_light", seed=0,
                 gate=False):
        self.target, self.names, self.gate = list(target), dict(names), gate
        self.gaps, self.noise, self.p, self.decoy, self.decoy_name = gaps, noise, p, decoy, decoy_name
        self.rng = random.Random(seed)
        self.conds = {}
        for r, a, b in self.target:
            if r == "conditions":
                self.conds.setdefault(b, []).append(a)
        caused = {b for r, a, b in self.target if r == "causes"}
        self.steps = {a: [b for r, x, b in self.target if r == "causes" and x == a] for a in self.roles()}
        self.roots = [x for x in self.roles() if x not in caused and x not in {a for r, a, b in self.target if r == "conditions"}]

    def roles(self):
        return sorted({x for _, a, b in self.target for x in (a, b)})

    def episode(self):
        on = {c: self.rng.random() < self.p for cs in self.conds.values() for c in cs}
        first = sorted(on)[0] if on else None
        shortcut = self.decoy == "correlated" and first is not None and on[first]
        ticks, frontier = [], list(self.roots)
        states = [clause(self.names[c]) for c in sorted(on) if on[c]] + ([clause(self.decoy_name)] if shortcut else [])
        while frontier:
            ins, out, nxt = [], 0, []
            for x in frontier:
                ins.append(clause(self.names[x]))
                held = all(on[c] for c in self.conds.get(x, ()))
                if x in self.conds:
                    out = 1 if held else -1
                elif not self.steps[x]:
                    out = out or 1
                if held or not self.gate:   # gate: a conditioned step's effects happen only when its condition holds
                    nxt += self.steps[x]
            ticks.append((states + ins if not ticks else ins, out))
            frontier = nxt
        for _ in range(self.rng.randint(*self.gaps)):
            ticks.append(([clause(f"n{self.rng.randrange(self.noise)}")], 0))
        # an honest decoy varies independently in time too: at a random tick of the episode or its gap
        # (first: on the root step's tick, which put it in exactly the root's place in the structure)
        if self.decoy == "independent" and self.rng.random() < self.p:
            k = self.rng.randrange(len(ticks))
            ticks[k] = (ticks[k][0] + [clause(self.decoy_name)], ticks[k][1])
        return ticks

    def plan(self, ticks):
        out = []
        while len(out) < ticks:
            out += self.episode()
        return out[:ticks]

    def run(self, mind, ticks):
        for ins, outcome in self.plan(ticks):
            mind.tick(ins, outcome=outcome)
        return mind

    def learned(self, mind):
        """(best share of the target any mapping preserves, share the intended mapping preserves).
        The second is what was learned: the first can be reached through a stand-in."""
        score, _ = mind.understanding.match(self.target)
        edges = mind.understanding.edges()
        intended = sum((r, self.names[a], self.names[b]) in edges for r, a, b in self.target) / len(self.target)
        return score, intended


def curriculum(mind, library, ticks_per_world, rounds, seed=0, adaptive=True):
    """Pick the next world from a library of DesignedWorld makers: adaptively the target the mind has
    learned least (a fully learned one is spent and retired), or round robin. Returns the picks."""
    picks = []
    for k in range(rounds):
        if adaptive:
            scored = [(world(seed + k).learned(mind)[1], i) for i, world in enumerate(library)]   # intended, not a stand-in
            live = [x for x in scored if x[0] < 1.0]
            if not live:
                break
            i = min(live)[1]
        else:
            i = k % len(library)
        picks.append(i)
        library[i](seed + k).run(mind, ticks_per_world)
    return picks


# ---- acting: rule-based worlds and MCTS -----------------------------------------------------
#
# A world offers: start(), actions(s), step(s, a) -> (s2, reward, seen), percepts(s) -> clause ids
# the person perceives in s, clause(id) -> the Molecule for a percept id, and own(s, corrections)
# -> the person's model of it (the rules they know, corrected by held recognitions).

ACTIONS = ("wait", "call", "shop")


class World:
    """The step-2 scene. State: (t, called, shopped). Weather is a fixed schedule.

    call_needs_sun: the true rule that she only answers on sunny ticks. The person's own model
    (used inside MCTS) does not know it.
    """
    CLAUSES = {"it_is_raining": ("rain",), "it_is_sunny": (), "she_answered": (), "she_didnt_answer": (),
               "i_have_groceries": (), "i_got_wet": ()}

    def __init__(self, weather, call_needs_sun=True):
        self.weather = weather
        self.call_needs_sun = call_needs_sun

    def sky(self, t):
        return self.weather[min(t, len(self.weather) - 1)]

    def start(self):
        return (0, False, False)

    def actions(self, s):
        return ACTIONS

    def percepts(self, s):
        return ["it_is_raining" if self.sky(s[0]) == "rain" else "it_is_sunny"]

    def clause(self, id):
        return clause(id, tags=self.CLAUSES.get(id, ()))

    def own(self, s, corrections):
        return PersonModel(World([self.sky(s[0])], call_needs_sun=False), corrections)

    def step(self, s, a):
        t, called, shopped = s
        sky = self.sky(t)
        reward, seen = 0.0, []
        if a == "call" and not called:
            if sky == "sun" or not self.call_needs_sun:
                reward, called = 1.0, True
                seen.append("she_answered")
            else:
                reward = -0.3
                seen.append("she_didnt_answer")
        elif a == "shop" and not shopped:
            reward, shopped = 1.0, True
            seen.append("i_have_groceries")
            if sky == "rain":
                reward -= 0.5
                seen.append("i_got_wet")
        return (t + 1, called, shopped), reward, seen


RULES = frozenset(("sun_call", "rain_wets", "store_closes", "friend_sun", "events"))
PLACES = ("home", "store", "park")

# Events (sec. 5d): things that happen to the person. p: probability of arriving on a tick it is
# not already active; life: ticks it lasts; responses: action -> (reward, seen, effect) while it
# lasts; expire: (reward, seen) if it ends unanswered; soak: reward per tick while active for a
# person at the park, with what they see.
# needs: what the event would have to be bonded from, the open sites it gets when the person
# decomposes it on arrival (thread sec. 7): what it means for me, and what I do about it.
EVENTS = {
    "a_storm_rolls_in": dict(p=0.15, life=3, tags=("weather", "storm"), needs=("wet", "indoors"), responses={},
                             expire=(0.0, []), soak=(-0.5, "i_got_soaked")),
    "someone_calls_my_name": dict(p=0.15, life=2, tags=("voice", "person"), needs=("who",),
                                  responses={"answer_voice": (0.5, ["it_was_my_friend"], None)},
                                  expire=(-0.2, ["they_walked_away"]), soak=None),
    "the_phone_rings": dict(p=0.1, life=2, tags=("phone", "call"), needs=("call",),
                            responses={"pick_up": (1.0, ["she_answered"], "called")},
                            expire=(-0.3, ["missed_her_call"]), soak=None),
}
# Goals come in through voices (the user, 2026-10-22): someone says it, and the person hears it
# open on its key, the percept that would fulfil it. The saying lasts a tick; the want lasts until
# it is filled. `goal` links the heard clause to an action, for MCTS guidance.
VOICES = {
    "she_says_call_me": dict(p=0.35, life=1, tags=("voice", "goal"), heard=("she_answered",), goal="call",
                             responses={}, expire=(0.0, []), soak=None),
    "we_need_groceries": dict(p=0.35, life=1, tags=("voice", "goal"), heard=("i_have_groceries",), goal="shop",
                              responses={}, expire=(0.0, []), soak=None),
    "my_friend_asks_me_over": dict(p=0.35, life=1, tags=("voice", "goal"), heard=("greeted_friend",), goal="greet",
                                   responses={}, expire=(0.0, []), soak=None),
}
EVENTS.update(VOICES)
EVENT_CLAUSES = {"it_was_my_friend": ("who", "person", "friend"), "they_walked_away": ("voice", "bad"),
                 "missed_her_call": ("call", "bad"), "i_got_soaked": ("wet", "storm")}


class BigWorld:
    """Step 3b. State: (t, place, umbrella, called, shopped, greeted, events). Weather is a schedule;
    events (sec. 5d) arrive by chance from the world's own seeded random source, and sit in the
    state as (name, ticks left).

    rules: which of the true rules this world applies. The real world applies all of them; the
    person's own model applies only the ones in `known` (none, by default), carries the events
    already present but does not spawn new ones (rng None), and offers their responses without
    knowing what they pay. Everything else (moving, taking the umbrella, shopping, calling,
    greeting) the person knows.
    """
    CLOSES = 5   # the store is closed from this tick on
    CLAUSES = {
        "it_is_raining": ("sky", "rain"), "it_is_sunny": ("sky", "sun"),
        "i_am_home": ("place", "home", "indoors"), "i_am_at_store": ("place", "store", "indoors"),
        "i_am_at_park": ("place", "park", "outdoors"),
        "i_have_umbrella": ("carrying", "umbrella"),
        "it_is_early": ("time", "early"), "it_is_late": ("time", "late"),
        "store_is_open": ("store", "open"), "store_is_closed": ("store", "closed"),
        "friend_is_here": ("friend", "present"), "friend_is_not_here": ("friend", "absent"),
        "she_answered": ("call", "good"), "she_didnt_answer": ("call", "bad"),
        "i_have_groceries": ("groceries",), "i_got_wet": ("wet",), "greeted_friend": ("friend", "good"),
    }
    FACTS = {   # standing conditions: held in the facts register, enter the pool only when they change
        "it_is_raining": "sky", "it_is_sunny": "sky",
        "i_am_home": "place", "i_am_at_store": "place", "i_am_at_park": "place",
        "i_have_umbrella": "carrying", "it_is_early": "time", "it_is_late": "time",
        "store_is_open": "store", "store_is_closed": "store",
        "friend_is_here": "friend", "friend_is_not_here": "friend",
    }

    @property
    def GOALS(self):
        """Heard clause -> the action it is about (the goals that come in through this world's voices)."""
        return {name: e["goal"] for name, e in self.events.items() if e.get("goal")}

    def __init__(self, weather, rules=RULES, known=frozenset(), events=None, seed=0, rng=True):
        self.weather, self.rules, self.known = weather, frozenset(rules), frozenset(known)
        self.events = events if events is not None else dict(VOICES)
        self.rng = random.Random(seed) if rng else None
        self.seed = seed

    def sky(self, t):
        return self.weather[min(t, len(self.weather) - 1)]

    def start(self):
        return (0, "home", False, False, False, False, ())

    def actions(self, s):
        t, place, umbrella, called, shopped, greeted, events = s
        out = ["wait"]
        for name, _ in events:
            out += [a for a in self.events[name]["responses"] if a not in out]
        if not called:
            out.append("call")
        out += ["go_" + p for p in PLACES if p != place]
        if place == "home" and not umbrella:
            out.append("take_umbrella")
        if place == "store" and not shopped:
            out.append("shop")
        if place == "park" and not greeted:
            out.append("greet")
        return tuple(out)

    def responses(self, s):
        """The actions the events happening now offer."""
        return {a for name, _ in s[6] for a in self.events[name]["responses"]}

    def store_open(self, t):
        return not ("store_closes" in self.rules and t >= self.CLOSES)

    def friend_here(self, t):
        return not ("friend_sun" in self.rules and self.sky(t) != "sun")

    def percepts(self, s):
        t, place, umbrella, events = s[0], s[1], s[2], s[6]
        out = ["it_is_raining" if self.sky(t) == "rain" else "it_is_sunny",
               "i_am_home" if place == "home" else "i_am_at_" + place,
               "it_is_late" if t >= self.CLOSES else "it_is_early"]
        if umbrella:
            out.append("i_have_umbrella")
        if place == "store":
            out.append("store_is_open" if self.store_open(t) else "store_is_closed")
        if place == "park":
            out.append("friend_is_here" if self.friend_here(t) else "friend_is_not_here")
        out += [name for name, _ in events]   # what is happening
        return out

    def clause(self, id):
        if id in self.events:
            return clause(id, tags=self.events[id]["tags"] + ((id,) if self.events[id].get("goal") else ()))
        return clause(id, tags=self.CLAUSES.get(id) or EVENT_CLAUSES.get(id, ()))

    def own(self, s, corrections):
        return PersonModel(BigWorld([self.sky(s[0])], rules=self.known, known=self.known,
                                    events=self.events, rng=False), corrections)

    def step(self, s, a):
        t, place, umbrella, called, shopped, greeted, events = s
        sky = self.sky(t)
        reward, seen = 0.0, []
        responded = set()
        for name, _ in events:
            e = self.events[name]
            if a in e["responses"]:
                responded.add(name)
                if "events" in self.rules:
                    r, saw, effect = e["responses"][a]
                    reward += r
                    seen += saw
                    if effect == "called":
                        called = True
        if a == "call" and not called:
            if sky == "sun" or "sun_call" not in self.rules:
                reward, called = 1.0, True
                seen.append("she_answered")
            else:
                reward = -0.3
                seen.append("she_didnt_answer")
        elif a.startswith("go_") and a[3:] != place:
            place = a[3:]
            if sky == "rain" and "rain_wets" in self.rules and not umbrella:
                reward = -0.5
                seen.append("i_got_wet")
        elif a == "take_umbrella" and place == "home" and not umbrella:
            umbrella = True
        elif a == "shop" and place == "store" and not shopped:
            if self.store_open(t):
                reward, shopped = 1.0, True
                seen.append("i_have_groceries")
            else:
                reward = -0.2
        elif a == "greet" and place == "park" and not greeted:
            if self.friend_here(t):
                reward, greeted = 1.0, True
                seen.append("greeted_friend")
            else:
                reward = -0.2
        # events: what is happening acts on the person, then runs down, then new ones arrive
        nxt = []
        for name, left in events:
            e = self.events[name]
            if name in responded:
                continue
            if "events" in self.rules and e["soak"] and place == "park":
                reward += e["soak"][0]
                seen.append(e["soak"][1])
            if left > 1:
                nxt.append((name, left - 1))
            elif "events" in self.rules:
                reward += e["expire"][0]
                seen += e["expire"][1]
        if self.rng is not None:
            active = {name for name, _ in nxt}
            for name, e in self.events.items():
                if name not in active and self.rng.random() < e["p"]:
                    nxt.append((name, e["life"]))
        return (t + 1, place, umbrella, called, shopped, greeted, tuple(nxt)), reward, seen


class PersonModel:
    """The person's own rules, corrected by the recognitions they currently hold.

    A held recognition carries an expected prediction error for one action; simulated rewards for
    that action add the mean over the recognitions held. See Agent.held for what counts as held.
    """

    def __init__(self, rules, corrections):
        self.rules = rules
        self.corrections = corrections   # action -> expected prediction error

    def actions(self, s):
        return self.rules.actions(s)

    def expected(self, s, a):
        return self.rules.step(s, a)[1]

    def step(self, s, a):
        s2, r, seen = self.rules.step(s, a)
        if r != 0.0 or a in self.corrections:
            r += self.corrections.get(a, 0.0)
        return s2, r, seen


def mcts(model, s, prior, budget=6, horizon=3, c=1.0, prefer=(), value=False, gamma=1.0):
    """PUCT over the person's own model; deterministic rollouts, no randomness.

    The model is deterministic, so the chosen action is the one whose best path found is highest
    (ties: more visits, then the model's action order). Choosing by visits alone let a strong
    prior outvote the values. `prior` maps an action to its weight; unlisted actions get 1.
    """
    N, W, B = {}, {}, {}
    z = sum(prior.get(a, 1.0) for a in model.actions(s))

    def pick(path, state):
        acts = model.actions(state)
        if not acts:   # a state the model knows no action in: the rollout's dead end (2026-10-30, the civilization
            return None   # ladder P5: `best[1]` on None, a carried mind on the moon, 800 crashes in one run)
        untried = [a for a in acts if N.get(path + (a,), 0) == 0]
        if untried:   # every action is tried once before any is favoured (an unvisited action
            # scored as 0 lost to the first one tried whenever values were positive)
            return max(untried, key=lambda a: (prior.get(a, 1.0), -acts.index(a)))
        n_tot = sum(N.get(path + (a,), 0) for a in acts)
        best = None
        for a in acts:
            k = path + (a,)
            n = N.get(k, 0)
            q = W.get(k, 0.0) / n if n else 0.0
            u = q + c * (prior.get(a, 1.0) / z) * math.sqrt(n_tot + 1) / (1 + n)
            if best is None or u > best[0]:
                best = (u, a)
        return best[1]

    for _ in range(budget):
        path, state, total, visited = (), s, 0.0, []
        for depth in range(horizon):
            a = pick(path, state)
            if a is None:   # nothing known to do from here: the path ends, with what it gathered
                break
            path = path + (a,)
            state, r, _ = model.step(state, a)
            total += gamma ** depth * r   # imagination's discount (the force world's gamma); 1: none
            visited.append(path)
            if N.get(path, 0) == 0:
                break
        for k in visited:
            N[k] = N.get(k, 0) + 1
            W[k] = W.get(k, 0.0) + total
            B[k] = max(B.get(k, -math.inf), total)
    acts = model.actions(s)
    if not acts:   # nothing known to do at all: no plan
        return (None, -math.inf) if value else None
    # ties in value: a response offered by what is happening now (prefer) wins (the user,
    # 2026-10-22); then more visits; then the model's action order
    best = max(acts, key=lambda a: (round(B.get((a,), -math.inf), 9), a in prefer, N.get((a,), 0), -acts.index(a)))
    if value:   # and the best path's value (2026-10-23: a want's planner tells "no way known" from a plan)
        return best, B.get((best,), -math.inf)
    return best


class Memory:
    """The memory register: the structure of successes and failures, read directly by MCTS.

    Each action's base rate of prediction error over every try (shrunk toward the rules' own
    prediction with `kappa`); each (action, clause) error over the tries with that clause present,
    shrunk toward the base rate; the recognitions formed from the contrasts; how often each action
    was tried in each situation. None of it has to win a slot to act on a decision.
    """

    def __init__(self, kappa, theta, min_count, explore, clause_for):
        self.kappa, self.theta, self.min_count, self.explore = kappa, theta, min_count, explore
        self.clause_for = clause_for
        self.resid = {}   # (action, clause) -> [sum, count] of prediction errors with the clause present
        self.total = {}   # action -> [sum, count] of prediction errors over every try
        self.recog = {}   # recognition id -> (action, clause)
        self.tries = {}   # (action, situation) -> how often the action was tried in that situation
        self.tries_log = {}   # action -> [(clauses present, prediction error)] per try (for explaining away)

    def base(self, a):
        """The action's own lesson: its mean prediction error, shrunk toward the rules' prediction (0)."""
        s, n = self.total.get(a, (0.0, 0))
        return s / (n + self.kappa)

    def error(self, a, m):
        """Contrast: the error with m present, shrunk toward the action's base rate, minus the base rate."""
        s, n = self.resid.get((a, m), (0.0, 0))
        b = self.base(a)
        return (s + self.kappa * b) / (n + self.kappa) - b

    def curiosity(self, a, situation):
        """What trying a here would teach: the novelty of the (action, situation) pair, falling with
        how often a has been tried in this situation (the set of the world's percepts this tick)."""
        return self.explore / (1 + self.tries.get((a, situation), 0))

    def corrections(self, actions, situation, active):
        """What the register says about each action here: own lesson + curiosity + active contrasts."""
        out = {a: self.base(a) + self.curiosity(a, situation) for a in actions}
        for rid in active:
            a, m = self.recog[rid]
            out[a] = out.get(a, self.base(a)) + self.error(a, m)
        return out

    def record(self, a, present, err):
        """Record the error of action a for its base rate and against the clauses present, then re-read
        every record of a. Returns (formed, dropped) recognition ids."""
        tot = self.total.setdefault(a, [0.0, 0])
        tot[0] += err
        tot[1] += 1
        for m in present:
            e = self.resid.setdefault((a, m), [0.0, 0])
            e[0] += err
            e[1] += 1
        self.tries_log.setdefault(a, []).append((frozenset(present), err))
        formed, dropped = [], []
        # every record of this action is re-read: the contrast is over the records, and new
        # evidence from one clause can make another's failures stand out in hindsight
        contrasts = {m: self.error(a, m) for (a2, m) in self.resid if a2 == a}
        for m in sorted(contrasts):
            c = contrasts[m]
            rid = f"{m}~{a}:{'worse' if c < 0 else 'better'}"
            explained = self.explained(a, m, c, contrasts)
            for r in [r for r, am in self.recog.items() if am == (a, m)]:
                if abs(c) < self.theta / 2 or r != rid or explained:   # faded, sign flipped, or explained away
                    del self.recog[r]
                    dropped.append(r)
            if self.resid[(a, m)][1] >= self.min_count and abs(c) >= self.theta and not explained \
                    and a in self.clause_for and m != self.clause_for[a] and rid not in self.recog:
                self.recog[rid] = (a, m)
                formed.append(rid)
        return formed, dropped

    def explained(self, a, m, c, contrasts):
        """Explaining away: m's contrast is explained by a stronger clause r of the same sign if,
        among the tries where r was present, m's presence makes less than half theta of a
        difference (first: no such test, so a clause that happened to be present only on the
        failures a stronger clause explains, like needing groceries on rainy calls, formed its own
        recognition). If r was never present without m, the data cannot tell them apart and m is
        kept."""
        log = self.tries_log.get(a, [])
        for r, cr in contrasts.items():
            if r == m or abs(cr) <= abs(c) or (cr < 0) != (c < 0):
                continue
            with_m = [e for p, e in log if r in p and m in p]
            without = [e for p, e in log if r in p and m not in p]
            if with_m and without and abs(sum(with_m) / len(with_m) - sum(without) / len(without)) < self.theta / 2:
                return True
        return False


class Agent:
    """Mind + world. Top-level winners guide MCTS; what is seen comes back as clauses.

    Recognitions come from surprise. Each action keeps the base rate of its prediction error over
    every try (shrunk toward the rules' own prediction with `kappa`, the percept predictor's
    shrinkage), and each (action, clause) the error over the tries with that clause present,
    shrunk toward the base rate the same way. A clause earns blame
    only by its contrast: the shrunk error with it present minus the base rate. "Present" is what
    the person sees this tick and what they recognize (see blamed). When a clause's contrast
    reaches `theta` after `min_count` presences, a recognition forms: a bond between that clause
    and the clause linked to the action, carrying the contrast. It is dropped when the contrast
    falls below half of `theta` or changes sign. If an action is only ever tried in one situation,
    nothing stands out; exploratory tries are what tell the situations apart. All of this is held
    in the memory register (Memory).

    The simulated reward of an action adds its base rate (the action's own lesson), a curiosity
    bonus (see curiosity: the novelty of trying it in this situation; without it the base rate
    alone taught helplessness), and the contrasts of the recognitions active. A recognition acts on action as an edge: it is active
    whenever its clause is perceived this tick and the action's clause is present. It does not
    have to win a slot for that; it is also cued into the pool, where it competes like any
    molecule, to be examined.
    """

    def __init__(self, mind, world, catalog=None, links=None, guide=3.0, budget=50, min_count=2, theta=0.3,
                 kappa=None, explore=0.5, facts=True):
        self.mind, self.world = mind, world
        self.catalog = catalog or {}                               # hand-written clauses (goals)
        self.links = links if links is not None else getattr(world, "GOALS", {})
        self.guide, self.budget, self.min_count, self.theta = guide, budget, min_count, theta
        self.kappa = mind.p.kappa if kappa is None else kappa
        self.explore = explore   # exploration: a bored pool tries what it has not tried in this situation
        self.clause_for = {a: c for c, a in self.links.items()}
        self.memory = Memory(self.kappa, theta, min_count, explore, self.clause_for)
        # the facts register: standing percepts (the world's FACTS) are held in a slot and enter the
        # pool only when they change; off, every percept is presented every tick
        self.fact_slots = getattr(world, "FACTS", {}) if facts else {}

    # the memory register's contents, under the names the scenarios use
    recog = property(lambda self: self.memory.recog)
    resid = property(lambda self: self.memory.resid)
    total = property(lambda self: self.memory.total)
    tries = property(lambda self: self.memory.tries)

    def linked(self, id, out):
        m = self.mind.pool.get(id)
        meta = self.mind.meta
        root = id
        while meta and root in meta.parent:   # a distinction keeps its parent's link
            root = meta.parent[root]
        if root in self.links:
            out.add(self.links[root])
        if m:
            for j in m.parts:
                self.linked(j, out)
        return out

    def base(self, a):
        return self.memory.base(a)

    def error(self, a, m):
        return self.memory.error(a, m)

    def recognition(self, rid):
        a, m = self.recog[rid]
        return bond(rid, m, self.clause_for[a], tags=(f"reason_{a}",))

    def clause(self, id):
        return self.catalog.get(id) or self.world.clause(id)

    def curiosity(self, a, situation):
        return self.memory.curiosity(a, situation)

    def active(self, inputs):
        """Recognitions acting on action this tick: their clause is perceived and the action's clause is
        present (in the pool or perceived)."""
        seen = set(inputs)
        out = set()
        for rid, (a, m) in self.recog.items():
            if m in seen and (self.clause_for[a] in self.mind.pool or self.clause_for[a] in seen):
                out.add(rid)
        return out

    def blamed(self, rec, seen):
        """Clauses the prediction error is recorded against: what the person sees this tick and what they
        recognize (every base clause that won a slot or is a part of a winning composite). A world
        percept recalled from storage is a memory, not evidence about the world now, so percepts
        count only when seen. Bonds and composites are not blamed themselves."""
        out = set(seen)
        percepts = getattr(self.world, "CLAUSES", {})

        def walk(i):
            m = self.mind.pool.get(i)
            if m is None or m.bond or is_meta(i) or is_sov(i) or is_phase(i):
                return   # thoughts about thinking, understanding work and phases are not blamed (first they were)
            if m.parts:
                for j in m.parts:
                    walk(j)
            elif i not in percepts:   # a world percept counts only when seen now, not when recalled
                out.add(i)
        for i in rec["reached"]:
            walk(i)
        return out

    def notice(self, a, present, err):
        """Record the error in the memory register; a recognition formed while its clause is present is
        cued into the pool to be examined, and a dropped one leaves it. Returns the recognitions formed."""
        formed, dropped = self.memory.record(a, present, err)
        und = self.mind.understanding
        for rid in formed:   # a recognition: its clause conditions the action's goal (worked out)
            if und and self.recog[rid][0] in self.clause_for:
                und.add(concept_of(self.recog[rid][1]), "conditions", self.clause_for[self.recog[rid][0]], "worked")
        for r in dropped:
            self.mind.remove(r)
        for rid in formed:
            if self.recog[rid][1] in present:
                self.mind.present(self.recognition(rid))
        return formed

    def confidence(self, corrections, active, situation):
        """Confidence follows understanding (sec. 5g): a lesson whose clause is poorly understood
        counts for less (down to half); trying an action whose goal is poorly understood is worth
        more (curiosity up to doubled)."""
        und = self.mind.understanding
        if not und:
            return corrections
        out = dict(corrections)
        for rid in active:
            a, m = self.recog[rid]
            if a in out:
                out[a] -= (1 - und.level(concept_of(m) or m)) * 0.5 * self.error(a, m)
        for a in out:
            c = self.clause_for.get(a)
            if c:
                out[a] += (1 - und.level(c)) * self.curiosity(a, situation)
        return out

    def read_facts(self, percepts):
        """Hold standing percepts in the facts register. Returns the percepts that enter the pool: a
        fact whose slot was empty or held another value (a change), and every non-fact percept."""
        news, held = [], {}
        for i in percepts:
            slot = self.fact_slots.get(i)
            if slot is None:
                news.append(i)
                continue
            held[slot] = self.clause(i)
            if slot not in self.mind.facts or self.mind.facts[slot].id != i:
                news.append(i)
        self.mind.facts = held   # a slot no longer perceived is cleared; clearing is not a thought
        return news

    def episode(self, length, start):
        self.mind.pool = {}
        self.mind.prev = set()
        self.mind.pending = []
        self.mind.facts = {}
        s = self.world.start()
        inputs = list(start)
        log = []
        for _ in range(length):
            percepts = self.world.percepts(s)
            situation = frozenset(percepts)
            news = self.read_facts(sorted(situation))
            everything = inputs + sorted(situation)   # all that is readable: pool, register, outcomes
            inputs += news                            # what enters the pool
            gen, self.mind.pending = self.mind.pending, []
            self.mind.perceive(inputs + [m.id for m in gen])
            self.mind.contradict(everything)
            events = getattr(self.world, "events", {})
            for i in inputs:
                if i in events and events[i].get("heard"):   # a voice: heard open on its key, a want
                    if i not in self.mind.pool:
                        self.mind.hear(self.clause(i), events[i]["heard"])
                elif i in events:   # an experience: arrives told and is decomposed (thread sec. 7)
                    self.mind.experience(self.clause(i), events[i]["needs"])
                else:
                    self.mind.present(self.clause(i))
            for m in gen:
                self.mind.present(m)
            for rid, (_, m) in self.recog.items():   # cued recall, to be examined
                if m in inputs:
                    self.mind.present(self.recognition(rid))
            rec = self.mind.think()
            held = {m.id for m in self.mind.facts.values()}
            for i in self.mind.top(rec):   # a fact taken in: it leaves the pool and stays in the register
                if i in held:
                    self.mind.remove(i)
            acts = set()
            for i in self.mind.top(rec):
                self.linked(i, acts)
            prior = {a: 1.0 + self.guide for a in acts}
            active = self.active(everything)
            corrections = self.confidence(self.memory.corrections(self.world.actions(s), situation, active),
                                          active, situation)
            own = self.world.own(s, corrections)
            prefer = self.world.responses(s) if hasattr(self.world, "responses") else ()
            a = mcts(own, s, prior, budget=self.budget, prefer=prefer)
            expected = own.expected(s, a)
            self.tries[(a, situation)] = self.tries.get((a, situation), 0) + 1
            s, reward, seen = self.world.step(s, a)
            formed = self.notice(a, self.blamed(rec, everything), reward - expected)
            outcome = (reward > 0) - (reward < 0)
            self.mind.learn(rec, outcome)
            log.append(dict(rec=rec, action=a, reward=reward, seen=seen, top=self.mind.top(rec),
                            active=sorted(active), formed=formed, state=s, entered=list(inputs)))
            inputs = list(seen)
        return log
