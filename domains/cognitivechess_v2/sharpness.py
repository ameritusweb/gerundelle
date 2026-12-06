"""Sharpness, a graded gerund of its own (the user, 2026-11-23: "create levels of sharpness"; "its own"): how much is at stake on the
next moves, read from the force structure the mind perceives — not from an engine. For the side to move ("mine") and the other ("theirs"):

  free        captures on offer that can't be taken back (plans.no_takebacks: the "no take backs" reading)
  chains      their plans the forcing moves enable on my pieces (plans.ENABLE_READ's "via"), and mine on theirs
  checks      checks on offer
  kings       king-zone pressure on each king (structures.pressure_state: quiet / pressed / threatened / besieged)
  mate        a mate in one on offer to either side

Points (my weights): free capture on offer, 2 per side that has one; a chain, 2 per side; a check on offer, 1 per side; a king
threatened 1, besieged 2, per king. Levels (my thresholds): critical — a mate in one on offer to either side, or 8 points or more
(first 6: critical took 230 of 620 Leela positions, the user, 2026-11-23, "yes, go ahead"); sharp — 3 to 7; tense — 1 to 2; calm — 0. -> (level, {component: value}). Perceived, not territory (as pressure_kingzone)."""
import chess

import plans
import rustboard
import structures

LEVELS = ("calm", "tense", "sharp", "critical")


def _side(fen):
    """Free captures, chains and checks for the side to move on this FEN, and whether it has a mate in one."""
    b = chess.Board(fen)
    me = bool(b.turn)
    wb = rustboard.WarpBoard.from_fen(fen)
    memo = {}
    free = plans.no_takebacks(plans.turned(wb, me), me, not me, memo)
    chains = sum(1 for g in plans.one_move(plans.turned(wb, me), me, not me, memo) if g[0] == "via")   # (my chains on their pieces)
    checks = sum(1 for m in b.legal_moves if b.gives_check(m))
    return dict(free=len(free), chains=chains, checks=checks, mate=_mate_in_one(b))


def _mate_in_one(b):
    for m in b.legal_moves:
        b.push(m)
        mate = b.is_checkmate()
        b.pop()
        if mate:
            return True
    return False


def _flip(fen):
    b = chess.Board(fen)
    b.turn = not b.turn
    b.ep_square = None
    if b.is_check():   # (the side not to move in check: an illegal turn to read as theirs — read as is, with no moves of theirs)
        return None
    return b.fen()


def sharpness_fen(fen):
    plans.ENABLE_READ = True
    mine = _side(fen)
    tf = _flip(fen)
    theirs = _side(tf) if tf else dict(free=0, chains=0, checks=0, mate=False)
    km = structures.kingzone_pressure_fen(fen)
    kt = structures.kingzone_pressure_fen(tf) if tf else "quiet"
    kp = {"quiet": 0, "pressed": 0, "threatened": 1, "besieged": 2}
    pts = (2 * (mine["free"] > 0) + 2 * (theirs["free"] > 0) + 2 * (mine["chains"] > 0) + 2 * (theirs["chains"] > 0)
           + (mine["checks"] > 0) + (theirs["checks"] > 0) + kp[km] + kp[kt])
    if mine["mate"] or theirs["mate"] or pts >= 8:
        level = "critical"
    elif pts >= 3:
        level = "sharp"
    elif pts >= 1:
        level = "tense"
    else:
        level = "calm"
    return level, dict(points=pts, mine=mine, theirs=theirs, king_mine=km, king_theirs=kt)
