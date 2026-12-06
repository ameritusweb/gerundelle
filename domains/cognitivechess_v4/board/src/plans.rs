//! The opponent's plans read on the board (rung W2, cognitivechess_v3/PORT.md): plans.gains — what their move from `before` to
//! `after` gained — with everything it reaches (press, reach, leads, landed, weigh, _lost_on, promotions, enabled_promotions, pins and
//! x-rays, forcing_off, enabled and its chains, line_loss and _exposed), each the same answer as plans.py's under the same switches.
//!
//! Squares are u64 bitsets, read lowest square first: the order plans.py's sets of squares iterate in (small ints in a table of their
//! own size), so the gains are added in plans.py's sequence. The readings plans.py memoizes by position are kept in tables keyed as its
//! memo is (an answer depends only on its key), let go past TABLE_MAX entries.

use crate::{bb_ix, file, rank, tables, Inner, Mv, BISHOP, KING, KNIGHT, PAWN, QUEEN, ROOK};
use std::cell::RefCell;
use std::collections::HashMap;

/// plans.py's switches, as the world sets them
#[derive(Clone, Copy, Default)]
pub(crate) struct Flags {
    pub(crate) king_no_square: bool,
    pub(crate) plans_that_win: bool,
    pub(crate) own_check_only: bool,
    pub(crate) pin_read: bool,
    pub(crate) promote_two: bool,
    pub(crate) enable_promote: bool,
    pub(crate) enable_read: bool,
    pub(crate) enable_decline: bool,
    pub(crate) enable_defended: bool,
    pub(crate) enable_net: bool,
    pub(crate) enable_shelter: bool,
    pub(crate) enable_depth: u32,
    pub(crate) line_read: bool,
    pub(crate) tempo_read: bool,
    pub(crate) tempo_by_piece: bool,
    pub(crate) tempo_safe: bool,
    pub(crate) pin_that_wins: bool,
    pub(crate) discover_that_wins: bool,
    pub(crate) force_values: bool,
}

impl Flags {
    /// the switches packed by world_core.py (FLAG_NAMES): bit i is the i-th of these, as plans.py names them (bit 17, FORK_READ, is
    /// not read here: world_core leaves gains to plans.py when it is on)
    pub(crate) fn from_bits(b: u32, enable_depth: u32) -> Flags {
        let on = |i: u32| b & (1 << i) != 0;
        Flags {
            king_no_square: on(0),
            plans_that_win: on(1),
            own_check_only: on(2),
            pin_read: on(3),
            promote_two: on(4),
            enable_promote: on(5),
            enable_read: on(6),
            enable_decline: on(7),
            enable_defended: on(8),
            enable_net: on(9),
            enable_shelter: on(10),
            line_read: on(11),
            tempo_read: on(12),
            tempo_by_piece: on(13),
            tempo_safe: on(14),
            pin_that_wins: on(15),
            discover_that_wins: on(16),
            force_values: on(18),
            enable_depth,
        }
    }
}

/// A gain's kind, plans.py's names.
#[derive(Clone, Copy, PartialEq, Eq, Debug)]
pub(crate) enum Kind {
    Piece,
    Square,
    Outpost,
    Promote,
    Pin,
    Discover,
    Via,
    Line,
    Tempo,
}

impl Kind {
    pub(crate) fn name(self) -> &'static str {
        match self {
            Kind::Piece => "piece",
            Kind::Square => "square",
            Kind::Outpost => "outpost",
            Kind::Promote => "promote",
            Kind::Pin => "pin",
            Kind::Discover => "discover",
            Kind::Via => "via",
            Kind::Line => "line",
            Kind::Tempo => "tempo",
        }
    }
}

const TABLE_MAX: usize = 2_000_000;

/// what plans.py memoizes by position, keyed as its memo is
#[derive(Default)]
struct Memo {
    press: HashMap<(u64, bool), [u64; 64]>,
    reach: HashMap<(u64, bool), u64>,
    enabled: HashMap<(u64, bool, i16, u32, bool), u64>,
    enabled_promo: HashMap<(u64, bool, i16), u64>,
    line_loss: HashMap<(u64, bool), Option<(i64, i64)>>,
    there: HashMap<(u64, u8, u8, bool, bool), bool>,   // (v4: the site's there and its stoppable scan, by position, plan and sides — an
    stoppable: HashMap<(u64, u8, u8, bool, bool), bool>,   //  answer depends only on its key, as the site's memo keeps them)
    switches: Option<(u32, u32)>,   // (the switches the switch-dependent tables were read under: changed, they go)
}

/// what gains reads: the gains in plans.py's order of adding, and the (square, loss) pairs it writes to plans' memo
pub(crate) type Gains = (Vec<(Kind, usize)>, Vec<(usize, (i64, i64))>);

/// plans.gains under the switches packed as Flags::from_bits reads them; the readings that depend on a switch let go if the switches
/// changed since the last call (plans.py's memo is the world's, its keys without most switches: a world runs under one set)
pub(crate) fn gains(after: &Inner, before: &Inner, them: bool, me: bool, bits: u32, depth: u32) -> Gains {
    MEMO.with(|m| {
        let mut m = m.borrow_mut();
        if m.switches != Some((bits, depth)) {
            m.enabled.clear();
            m.enabled_promo.clear();
            m.line_loss.clear();
            m.switches = Some((bits, depth));
        }
    });
    after.gains(before, them, me, &Flags::from_bits(bits, depth))
}

thread_local! {
    static MEMO: RefCell<Memo> = RefCell::new(Memo::default());
}

fn bits(mut x: u64) -> impl Iterator<Item = usize> {
    std::iter::from_fn(move || {
        if x == 0 {
            return None;
        }
        let b = x.trailing_zeros() as usize;
        x &= x - 1;
        Some(b)
    })
}

const TAKE_VALUE: [i64; 7] = [0, 1, 3, 3, 5, 9, 0];
const PIN_VALUE: [i64; 7] = [0, 1, 3, 3, 5, 9, 100];

/// plans._LINES: a line piece's directions (bishop: diagonals; rook: files and ranks; queen: both), as (df, dr)
fn lines(kind: u8) -> &'static [(i8, i8)] {
    const DIAG: [(i8, i8); 4] = [(1, 1), (1, -1), (-1, 1), (-1, -1)];
    const ORTH: [(i8, i8); 4] = [(1, 0), (-1, 0), (0, 1), (0, -1)];
    const BOTH: [(i8, i8); 8] = [(1, 1), (1, -1), (-1, 1), (-1, -1), (1, 0), (-1, 0), (0, 1), (0, -1)];
    match kind {
        BISHOP => &DIAG,
        ROOK => &ORTH,
        QUEEN => &BOTH,
        _ => &[],
    }
}

/// a walk from sq along (df, dr), each square in turn
fn walk(sq: usize, df: i8, dr: i8) -> impl Iterator<Item = usize> {
    let (mut f, mut r) = (file(sq) + df, rank(sq) + dr);
    std::iter::from_fn(move || {
        if !(0..8).contains(&f) || !(0..8).contains(&r) {
            return None;
        }
        let s = (r * 8 + f) as usize;
        f += df;
        r += dr;
        Some(s)
    })
}

impl Inner {
    fn is(&self, sq: usize, colour: bool) -> bool {
        self.pieces[sq] != 0 && self.colors[sq] == colour
    }
    /// plans.pieces_of
    fn pieces_bb(&self, colour: bool) -> u64 {
        self.occ[colour as usize]
    }
    /// plans.landed: the squares `colour` stands on in self (after) that held something else in `before`
    fn landed_since(&self, before: &Inner, colour: bool) -> u64 {
        (1..=6u8).fold(0, |acc, k| acc | (self.bb[bb_ix(k, colour)] & !before.bb[bb_ix(k, colour)]))
    }
    fn king_of(&self, colour: bool) -> Option<usize> {
        self.king_sq(colour)
    }
    fn moves_as(&self, colour: bool) -> (Inner, Vec<Mv>) {
        let b = self.to_move(colour);
        let ms = b.moves();
        (b, ms)
    }
    fn after_move(&self, m: Mv) -> Inner {
        let mut c = self.clone();
        c.apply(m);
        c
    }

    /// plans.press (the board's press_map, need_kings): square -> the squares a colour's pieces press it from
    fn press(&self, colour: bool) -> [u64; 64] {
        let key = (self.hash, colour);
        if let Some(p) = MEMO.with(|m| m.borrow().press.get(&key).copied()) {
            return p;
        }
        let mut out = [0u64; 64];
        if self.king_sq(true).is_some() && self.king_sq(false).is_some() {
            let t = self.turned(colour);
            for m in t.moves() {
                let (from, to) = (m.from as usize, m.to as usize);
                let p = t.pieces[from];
                if (p == PAWN && file(from) == file(to)) || (p == KING && (file(from) - file(to)).abs() == 2) {
                    continue;
                }
                out[to] |= 1 << from;
            }
        }
        MEMO.with(|m| {
            let mut m = m.borrow_mut();
            if m.press.len() > TABLE_MAX {
                m.press.clear();
            }
            m.press.insert(key, out);
        });
        out
    }

    /// plans.reach (the board's reach): every square some move of `me` would leave pressed by me
    fn reach_bb(&self, me: bool) -> u64 {
        let key = (self.hash, me);
        if let Some(r) = MEMO.with(|m| m.borrow().reach.get(&key).copied()) {
            return r;
        }
        let mut out = 0u64;
        if self.king_sq(true).is_some() && self.king_sq(false).is_some() {
            let t = self.turned(me);
            for m in t.moves() {
                let c = t.after_move(m);
                let p = c.press(me);
                for (sq, x) in p.iter().enumerate() {
                    if *x != 0 {
                        out |= 1 << sq;
                    }
                }
            }
        }
        MEMO.with(|m| {
            let mut m = m.borrow_mut();
            if m.reach.len() > TABLE_MAX {
                m.reach.clear();
            }
            m.reach.insert(key, out);
        });
        out
    }

    /// plans._winners: the pressers that can win a square (with KING_NO_SQUARE all but the king)
    fn winners(&self, pressers: u64, f: &Flags) -> u32 {
        if !f.king_no_square {
            return pressers.count_ones();
        }
        bits(pressers).filter(|&q| self.pieces[q] != KING).count() as u32
    }

    /// plans.weigh: what the piece on sq is worth to a reading of captures (FORCE_VALUES: 1, its reach on an empty board where it
    /// stands, 1 more for a pawn — python-chess's attacks there; else the material table); a king or an empty square 0
    fn weigh(&self, sq: usize, f: &Flags) -> i64 {
        let kind = self.pieces[sq];
        if kind == 0 || kind == KING {
            return 0;
        }
        if !f.force_values {
            return TAKE_VALUE[kind as usize];
        }
        let t = tables();
        let reach = match kind {
            PAWN => t.pawn_from[!self.colors[sq] as usize][sq].count_ones(),   // (a pawn's captures from sq: where the other colour's pawn stands to attack sq)
            KNIGHT => t.knight[sq].count_ones(),
            BISHOP => (2..4).chain(6..8).map(|d| t.rays[d][sq].count_ones()).sum(),
            ROOK => (0..2).chain(4..6).map(|d| t.rays[d][sq].count_ones()).sum(),
            _ => (0..8).map(|d| t.rays[d][sq].count_ones()).sum(),
        };
        1 + reach as i64 + if kind == PAWN { 1 } else { 0 }
    }

    /// plans._lost_on: their piece on sq is simply mine to take — pressed by a piece of mine, and undefended or worth more than my
    /// cheapest taker
    fn lost_on(&self, sq: usize, me: bool, f: &Flags) -> bool {
        let mine = self.press(me)[sq];
        if mine == 0 {
            return false;
        }
        if !self.attacked_by(sq, !me) {
            return true;
        }
        bits(mine).map(|q| self.weigh(q, f)).min().unwrap() < self.weigh(sq, f)
    }

    /// plans.promotions: the squares their pawns promote on in one move (from `frm` only, if given)
    fn promotions(&self, them: bool, frm: Option<usize>) -> u64 {
        let (b, ms) = self.moves_as(them);
        ms.iter().filter(|m| b.pieces[m.from as usize] == PAWN && (rank(m.to as usize) == 0 || rank(m.to as usize) == 7)
                         && frm.is_none_or(|x| m.from as usize == x))
            .fold(0, |acc, m| acc | (1 << m.to))
    }

    /// plans.enabled_promotions: with their forcing move just made, the promotion squares on offer after every answer I have
    fn enabled_promotions(&self, them: bool, me: bool, cap_sq: Option<usize>, f: &Flags) -> u64 {
        let key = (self.hash, them, cap_sq.map_or(-1, |x| x as i16));
        if let Some(v) = MEMO.with(|m| m.borrow().enabled_promo.get(&key).copied()) {
            return v;
        }
        let (b, ms_) = self.moves_as(me);
        let replies: Vec<Mv> = if self.in_check(me) {
            ms_
        } else if let Some(cs) = cap_sq {
            if f.enable_decline { ms_ } else { ms_.into_iter().filter(|r| r.to as usize == cs).collect() }
        } else {
            vec![]
        };
        let mut out: Option<u64> = None;
        for r in replies {
            let p_ = b.after_move(r).promotions(them, None);
            out = Some(match out { None => p_, Some(o) => o & p_ });
            if out == Some(0) {
                break;
            }
        }
        let v = out.unwrap_or(0);
        MEMO.with(|m| {
            let mut m = m.borrow_mut();
            if m.enabled_promo.len() > TABLE_MAX {
                m.enabled_promo.clear();
            }
            m.enabled_promo.insert(key, v);
        });
        v
    }

    /// plans.pins_from: the pieces of mine a line piece of theirs on `at` pins (the first piece on a line mine, the next mine and worth
    /// more)
    fn pins_from(&self, at: usize, me: bool) -> u64 {
        let mut out = 0u64;
        for &(df, dr) in lines(self.pieces[at]) {
            let mut front: Option<usize> = None;
            for sq in walk(at, df, dr) {
                if self.pieces[sq] == 0 {
                    continue;
                }
                if self.colors[sq] != me {
                    break;
                }
                match front {
                    None => front = Some(sq),
                    Some(fr) => {
                        if PIN_VALUE[self.pieces[sq] as usize] > PIN_VALUE[self.pieces[fr] as usize] {
                            out |= 1 << fr;
                        }
                        break;
                    }
                }
            }
        }
        out
    }

    /// plans._behind: the first piece behind `front` on the line from `at` through it
    fn behind(&self, at: usize, front: usize) -> Option<usize> {
        let df = (file(front) > file(at)) as i8 - (file(front) < file(at)) as i8;
        let dr = (rank(front) > rank(at)) as i8 - (rank(front) < rank(at)) as i8;
        walk(front, df, dr).find(|&sq| self.pieces[sq] != 0)
    }

    /// plans.forcing_off: their piece on `front` can step off the line with force of its own (a move that takes a piece of mine or
    /// checks my king)
    fn forcing_off(&self, front: usize, line: (i8, i8), them: bool, me: bool) -> bool {
        let b = self.to_move(them);
        let (fx, fy) = (file(front), rank(front));
        for m in b.moves().into_iter().filter(|m| m.from as usize == front) {
            let to = m.to as usize;
            let (tx, ty) = (file(to) - fx, rank(to) - fy);
            if tx * line.1 == ty * line.0 {
                continue;   // (still on the line: no discovery)
            }
            if b.is(to, me) || b.after_move(m).in_check(me) {
                return true;
            }
        }
        false
    }

    /// plans.xrays_from: the pieces of mine a line piece of theirs on `at` aims at through one of their own pieces (worth more than a
    /// pawn, the front piece able to step off with force)
    fn xrays_from(&self, at: usize, me: bool, them: bool) -> u64 {
        let mut out = 0u64;
        for &(df, dr) in lines(self.pieces[at]) {
            let mut front: Option<usize> = None;
            for sq in walk(at, df, dr) {
                if self.pieces[sq] == 0 {
                    continue;
                }
                match front {
                    None => {
                        if self.colors[sq] != them {
                            break;
                        }
                        front = Some(sq);
                    }
                    Some(fr) => {
                        if self.colors[sq] == me && PIN_VALUE[self.pieces[sq] as usize] > 1 && self.forcing_off(fr, (df, dr), them, me) {
                            out |= 1 << sq;
                        }
                        break;
                    }
                }
            }
        }
        out
    }

    /// plans.pinned / xrayed: every piece of mine their line pieces pin / x-ray
    fn line_pieces(&self, them: bool) -> u64 {
        self.bb[bb_ix(BISHOP, them)] | self.bb[bb_ix(ROOK, them)] | self.bb[bb_ix(QUEEN, them)]
    }
    fn pinned(&self, them: bool, me: bool) -> u64 {
        bits(self.line_pieces(them)).fold(0, |acc, sq| acc | self.pins_from(sq, me))
    }
    fn xrayed(&self, them: bool, me: bool) -> u64 {
        bits(self.line_pieces(them)).fold(0, |acc, sq| acc | self.xrays_from(sq, me, them))
    }

    /// plans.enabled: with their forcing move just made (me in check, or a capture of theirs at cap_sq), the pieces of mine worth more
    /// than a pawn they can take after every answer I have (through further forcing moves of theirs, depth deep)
    fn enabled(&self, them: bool, me: bool, cap_sq: Option<usize>, depth: u32, f: &Flags) -> u64 {
        let key = (self.hash, them, cap_sq.map_or(-1, |x| x as i16), depth, f.enable_net);
        if let Some(v) = MEMO.with(|m| m.borrow().enabled.get(&key).copied()) {
            return v;
        }
        let mut out = 0u64;
        let (b, forced): (Inner, Vec<Mv>) = if self.in_check(me) {
            self.moves_as(me)
        } else if let Some(cs) = cap_sq {
            let (b, ms_) = self.moves_as(me);
            let mut forced: Vec<Mv> = ms_.iter().copied().filter(|r| r.to as usize == cs).collect();
            if f.enable_decline && !forced.is_empty() {
                forced = ms_;
            }
            (b, forced)
        } else {
            (self.clone(), vec![])
        };
        if !forced.is_empty() {
            let mut cands = self.pieces_bb(me) & !(self.bb[bb_ix(PAWN, me)] | self.bb[bb_ix(KING, me)]);
            if f.enable_shelter {
                if let Some(k) = self.king_of(me) {
                    cands |= self.bb[bb_ix(PAWN, me)] & tables().king[k];
                }
            }
            for t in bits(cands) {
                let mut ok = true;
                for &r in &forced {
                    let rt = r.to as usize;
                    if f.enable_net && b.is(rt, them) && b.weigh(rt, f) >= b.weigh(t, f) {
                        ok = false;
                        break;
                    }
                    let at = if r.from as usize == t { rt } else { t };
                    let c = b.after_move(r);
                    if !c.is(at, me) {
                        ok = false;
                        break;
                    }
                    let (_, theirs) = c.moves_as(them);
                    let takers: Vec<usize> = theirs.iter().filter(|m| m.to as usize == at).map(|m| m.from as usize).collect();
                    if !takers.is_empty() && c.press(them)[at] != 0
                        && (!f.enable_defended || !c.attacked_by(at, me) || takers.iter().map(|&q| c.weigh(q, f)).min().unwrap() < c.weigh(at, f))
                    {
                        continue;
                    }
                    if depth > 1 && c.again(at, them, me, depth, f) {
                        continue;
                    }
                    ok = false;
                    break;
                }
                if ok {
                    out |= 1 << t;
                }
            }
        }
        MEMO.with(|m| {
            let mut m = m.borrow_mut();
            if m.enabled.len() > TABLE_MAX {
                m.enabled.clear();
            }
            m.enabled.insert(key, out);
        });
        out
    }

    /// enabled's again: a forcing move of theirs on self (a check, or a capture I'd answer) that enables taking `at`
    fn again(&self, at: usize, them: bool, me: bool, depth: u32, f: &Flags) -> bool {
        let (cb, theirs) = self.moves_as(them);
        for m2 in theirs {
            let to = m2.to as usize;
            let took2 = self.is(to, me);
            let d = cb.after_move(m2);
            if d.in_check(me) {
                if d.enabled(them, me, None, depth - 1, f) & (1 << at) != 0 {
                    return true;
                }
            } else if took2 && to != at && d.enabled(them, me, Some(to), depth - 1, f) & (1 << at) != 0 {
                return true;
            }
        }
        false
    }

    /// plans._exposed: the squares around my king their pieces press and nothing of mine but the king guards
    fn exposed(&self, me: bool) -> i64 {
        let Some(k) = self.king_of(me) else { return 0 };
        let (pt, pm) = (self.press(!me), self.press(me));
        bits(tables().king[k]).filter(|&q| pt[q] != 0 && pm[q] & !(1u64 << k) == 0).count() as i64
    }

    /// plans.line_loss: with me in check, if every answer loses something, the least of those losses as (its weight, the king-zone
    /// squares it newly exposes), the answers' best for me
    fn line_loss(&self, them: bool, me: bool, f: &Flags) -> Option<(i64, i64)> {
        let key = (self.hash, them);
        if let Some(v) = MEMO.with(|m| m.borrow().line_loss.get(&key).copied()) {
            return v;
        }
        let (b, replies) = self.moves_as(me);
        let mut out = None;
        let mut done = false;
        if !replies.is_empty() {
            let mut worst_best: Option<(i64, i64)> = None;
            for r in replies {
                let c = b.after_move(r);
                let mut cands = c.pieces_bb(me) & !(c.bb[bb_ix(PAWN, me)] | c.bb[bb_ix(KING, me)]);
                if let Some(k) = c.king_of(me) {
                    cands |= c.bb[bb_ix(PAWN, me)] & tables().king[k];
                }
                let (cb, theirs) = c.moves_as(them);
                let mut losses: Vec<(i64, i64)> = vec![];
                for at in bits(cands) {
                    let takers: Vec<Mv> = theirs.iter().copied().filter(|m| m.to as usize == at).collect();
                    let mut wins = !takers.is_empty() && c.press(them)[at] != 0
                        && (!c.attacked_by(at, me) || takers.iter().map(|m| c.weigh(m.from as usize, f)).min().unwrap() < c.weigh(at, f));
                    if !wins && f.enable_depth > 1 {
                        for &m2 in &theirs {
                            let d = cb.after_move(m2);
                            if d.in_check(me) && d.enabled(them, me, None, f.enable_depth - 1, f) & (1 << at) != 0 {
                                wins = true;
                                break;
                            }
                        }
                    }
                    if wins {
                        let mut exposed = 0;
                        if c.pieces[at] == PAWN && !takers.is_empty() {
                            exposed = (cb.after_move(takers[0]).exposed(me) - c.exposed(me)).max(0);
                        }
                        losses.push((c.weigh(at, f), exposed));
                    }
                }
                if losses.is_empty() {
                    done = true;   // (an answer that loses nothing: no line)
                    break;
                }
                let best = *losses.iter().min_by_key(|x| x.0 + x.1).unwrap();   // (the first of equals, as Python's min)
                worst_best = match worst_best {
                    Some(w) if best.0 + best.1 >= w.0 + w.1 => Some(w),
                    _ => Some(best),
                };
            }
            if !done {
                out = worst_best;
            }
        }
        MEMO.with(|m| {
            let mut m = m.borrow_mut();
            if m.line_loss.len() > TABLE_MAX {
                m.line_loss.clear();
            }
            m.line_loss.insert(key, out);
        });
        out
    }

    /// plans.gains: what their move from `before` to self (after) gained, in the order plans.py adds them; and the line losses it
    /// writes to plans' memo (memo[("line_loss", s)] = loss)
    fn gains(&self, before: &Inner, them: bool, me: bool, f: &Flags) -> Gains {
        let after = self;
        let mut out: Vec<(Kind, usize)> = vec![];
        let mut line_losses = vec![];
        let chk_ = after.in_check(me) && !(f.own_check_only && before.in_check(me));
        let taken = before.pieces_bb(me) & !after.pieces_bb(me);
        for t in bits(taken) {
            if f.plans_that_win && after.pieces[t] != 0 && after.attacked_by(t, me) && after.weigh(t, f) >= before.weigh(t, f) {
                continue;
            }
            out.push((Kind::Piece, t));
        }
        let (pm, pt) = (after.press(me), after.press(them));
        let landed = after.landed_since(before, them);
        for s in bits(landed) {
            if f.king_no_square && after.pieces[s] == KING {
                continue;
            }
            if pm[s] == 0 {
                out.push((Kind::Square, s));
                if pt[s] != 0 || after.reach_bb(me) & (1 << s) == 0 {
                    out.push((Kind::Outpost, s));
                }
            }
        }
        for (s, &x) in pt.iter().enumerate() {
            if x != 0 && after.winners(x, f) > pm[s].count_ones() && !before.leads_on(s as u8, them, me, f.king_no_square) {
                out.push((Kind::Square, s));
            }
        }
        if f.pin_read {
            let their_pawns_gone = before.bb[bb_ix(PAWN, them)] & !after.occ[0] & !after.occ[1] != 0;
            for s in bits(landed) {
                let p = after.pieces[s];
                if before.pieces[s] != p && p != 0 && p != PAWN && (rank(s) == 0 || rank(s) == 7) && their_pawns_gone {
                    out.push((Kind::Promote, s));
                }
            }
        }
        if f.promote_two {
            for s in bits(landed) {
                if after.pieces[s] == PAWN {
                    for q in bits(after.promotions(them, Some(s))) {
                        out.push((Kind::Promote, q));
                    }
                }
            }
        }
        let cap = bits(taken).next();
        if f.enable_promote && (chk_ || cap.is_some()) {
            let had = before.promotions(them, None);
            for q in bits(after.enabled_promotions(them, me, if chk_ { None } else { cap }, f) & !had) {
                out.push((Kind::Promote, q));
            }
        }
        if f.pin_read {
            let (had, had_x) = (before.pinned(them, me), before.xrayed(them, me));
            for s in bits(landed) {
                if f.plans_that_win && after.lost_on(s, me, f) {
                    continue;
                }
                for q in bits(after.pins_from(s, me) & !had) {
                    if f.pin_that_wins {
                        if let Some(bk) = after.behind(s, q) {
                            if after.pieces[bk] != KING && after.attacked_by(bk, me) && after.weigh(bk, f) <= after.weigh(s, f) {
                                continue;
                            }
                        }
                    }
                    out.push((Kind::Pin, q));
                }
                for q in bits(after.xrays_from(s, me, them) & !had_x) {
                    if f.discover_that_wins && after.pieces[q] != KING && after.attacked_by(q, me) && after.weigh(q, f) <= after.weigh(s, f) {
                        continue;
                    }
                    out.push((Kind::Discover, q));
                }
            }
        }
        if f.enable_read && (chk_ || cap.is_some()) {
            let (pbt, pbm) = (before.press(them), before.press(me));
            let before_takes = bits(before.pieces_bb(me)).filter(|&t| pbt[t] != 0 && pbm[t] == 0).fold(0u64, |a, t| a | (1 << t));
            for t in bits(after.enabled(them, me, if chk_ { None } else { cap }, f.enable_depth, f) & !before_takes) {
                out.push((Kind::Via, t));
            }
        }
        if f.line_read && chk_ {
            if let Some(loss) = after.line_loss(them, me, f) {
                for s in bits(landed) {
                    out.push((Kind::Line, s));
                    line_losses.push((s, loss));
                }
            }
        }
        if f.tempo_read && taken == 0 {
            let mover_sq: Vec<usize> = bits(landed).filter(|&s| after.pieces[s] != 0 && after.pieces[s] != KING).collect();
            let mut tempo_ = chk_;
            let mut hit_ = 0u64;
            if tempo_ {
                if let Some(k) = after.king_of(me) {
                    hit_ |= 1 << k;
                }
            }
            if !tempo_ || f.tempo_by_piece {
                let (pt_, pb_) = (after.press(them), before.press(them));
                'movers: for &s in &mover_sq {
                    if f.tempo_safe && after.lost_on(s, me, f) {
                        continue;
                    }
                    for t in bits(after.pieces_bb(me)) {
                        if after.pieces[t] == KING || pt_[t] & (1 << s) == 0 || pb_[t] != 0 {
                            continue;
                        }
                        if !after.attacked_by(t, me) || after.weigh(t, f) > after.weigh(s, f) {
                            tempo_ = true;
                            hit_ |= 1 << t;
                            if !f.tempo_by_piece {
                                break 'movers;
                            }
                        }
                    }
                }
            }
            if tempo_ && f.tempo_by_piece {
                for t in bits(hit_) {
                    out.push((Kind::Tempo, t));
                }
            } else if tempo_ {
                for &s in &mover_sq {
                    out.push((Kind::Tempo, s));
                }
            }
        }
        (out, line_losses)
    }
}

/// The site mind's plans.there (cognitivechess_v4, 2026-11-29: "the speed should be at least 5x faster"; the site's plans.py, 2026-11-21):
/// whether gain (kind, s) is there for them to make in one move, them to move — the same reading, line for line. `piece`: kind "piece";
/// `square`: kind "square" (else "outpost"). plans.moves: no moves with a king missing. flip_square is the identity on a chess board.
pub(crate) fn there_site(board: &Inner, piece: bool, square: bool, s: usize, them: bool, me: bool) -> bool {
    let key = (board.hash, if piece { 0 } else if square { 1 } else { 2 }, s as u8, them, me);
    if let Some(v) = MEMO.with(|m| m.borrow().there.get(&key).copied()) {
        return v;
    }
    let v = there_site_read(board, piece, square, s, them, me);
    MEMO.with(|m| {
        let mut m = m.borrow_mut();
        if m.there.len() > TABLE_MAX {
            m.there.clear();
        }
        m.there.insert(key, v);
    });
    v
}

fn there_site_read(board: &Inner, piece: bool, square: bool, s: usize, them: bool, me: bool) -> bool {
    let bit = 1u64 << s;
    let kings = board.king_sq(true).is_some() && board.king_sq(false).is_some();
    let (b, ms) = if kings { board.moves_as(them) } else { (board.to_move(them), vec![]) };
    if piece {
        if b.pieces_bb(me) & bit == 0 {
            return false;
        }
        let pressed = b.press(them)[s] != 0;   // (s in press(b, them): any presser)
        for &m in &ms {
            if m.to as usize == s || pressed {
                if b.after_move(m).pieces_bb(me) & bit == 0 {
                    return true;
                }
            }
        }
        return false;
    }
    for &m in &ms {
        if m.to as usize != s {
            continue;
        }
        let c = b.after_move(m);
        if c.landed_since(&b, them) & bit != 0 && c.press(me)[s] == 0 {
            if square || c.press(them)[s] != 0 || c.reach_bb(me) & bit == 0 {
                return true;
            }
        }
    }
    let leads = |x: &Inner| x.press(them)[s].count_ones() > x.press(me)[s].count_ones();   // (plans.leads: len(pt[s]) > len(pm[s]))
    if square && !leads(&b) {
        for &m in &ms {
            if leads(&b.after_move(m)) {
                return true;
            }
        }
    }
    false
}

/// The site mind's plans.one_move, its readings in Rust (v4): with them to move, each of their legal moves (in the board's move order,
/// as plans.moves lists them) and the gains it makes, as gains adds them — the caller builds one_move's dict from these, iterating each
/// move's gains as the set plans.gains returns (so the dict's order is the Python's). `check`: plans.THROUGH_CHECK is set (True or
/// "best") and they are in check: each answer r, then the gains of r itself (only with `best`) and, for each of their moves after r,
/// that move's gains. -> (in the check reading, rows: (the move's index, its gains, [each move after it: its gains]))
pub(crate) fn one_move_site(board: &Inner, them: bool, me: bool, through_check: bool, best: bool)
                            -> (bool, Vec<(usize, Vec<(Kind, usize)>, Vec<Vec<(Kind, usize)>>)>) {
    let kings = board.king_sq(true).is_some() && board.king_sq(false).is_some();
    let (b, ms) = if kings { board.moves_as(them) } else { (board.to_move(them), vec![]) };
    let adds = |before: &Inner, after: &Inner| gains(after, before, them, me, 0, 0).0;
    let mut rows = vec![];
    if through_check && !ms.is_empty() && b.in_check(them) {
        for (i, &r) in ms.iter().enumerate() {
            let ar = b.after_move(r);
            let after = ar.to_move(them);
            let own = if best { adds(&b, &ar) } else { vec![] };
            let akings = after.king_sq(true).is_some() && after.king_sq(false).is_some();
            let next: Vec<Mv> = if akings { after.moves_as(them).1 } else { vec![] };
            let subs = next.iter().map(|&m| adds(&after, &after.after_move(m))).collect();
            rows.push((i, own, subs));
        }
        return (true, rows);
    }
    for (i, &m) in ms.iter().enumerate() {
        rows.push((i, adds(&b, &b.after_move(m)), vec![]));
    }
    (false, rows)
}

/// The site mind's read_plans scan (v4): whether gain (kind, s) is stoppable — some move of mine (with me to move: plans.moves(board, me),
/// tried first if it touches s, then in the board's order, as sorted(mine_moves, key=-touches) orders them: a stable sort) after which
/// it is no longer there for them (there_site). The answer doesn't depend on the order (any), the order only on where it stops.
pub(crate) fn stoppable_site(board: &Inner, piece: bool, square: bool, s: usize, them: bool, me: bool) -> bool {
    let key = (board.hash, if piece { 0 } else if square { 1 } else { 2 }, s as u8, them, me);
    if let Some(v) = MEMO.with(|m| m.borrow().stoppable.get(&key).copied()) {
        return v;
    }
    let v = stoppable_site_read(board, piece, square, s, them, me);
    MEMO.with(|m| {
        let mut m = m.borrow_mut();
        if m.stoppable.len() > TABLE_MAX {
            m.stoppable.clear();
        }
        m.stoppable.insert(key, v);
    });
    v
}

fn stoppable_site_read(board: &Inner, piece: bool, square: bool, s: usize, them: bool, me: bool) -> bool {
    let kings = board.king_sq(true).is_some() && board.king_sq(false).is_some();
    let (b, mine) = if kings { board.moves_as(me) } else { (board.to_move(me), vec![]) };
    let touches = |m: &Mv| m.from as usize == s || m.to as usize == s;
    for m in mine.iter().filter(|m| touches(m)).chain(mine.iter().filter(|m| !touches(m))) {
        if !there_site(&b.after_move(*m), piece, square, s, them, me) {
            return true;
        }
    }
    false
}

/// The site mind's read_plans scan for every plan at once, each board built once (v4, 2026-11-29: first a plan at a time, the boards
/// after each move of mine and each of theirs rebuilt for every plan — 0.54 s of read_plans' 0.63 s): for each move of mine (in any
/// order: stoppable is "some move of mine after which it isn't there", whichever it is), the board after it, their moves there and the
/// boards after those made once, and every plan still open read against them as there_site reads one. -> stoppable, each plan
pub(crate) fn stoppable_all(board: &Inner, gs: &[(u8, usize)], them: bool, me: bool) -> Vec<bool> {
    // gs: (0 piece, 1 square, 2 outpost; the square). The pressure on one square read as press(...)[s] counts it — pressers_on, from the
    // square outward, legality checked (the board's leads_on reading) — and none while a king is missing (press reads all zero then).
    let cnt = |c: &Inner, s: usize, colour: bool| -> u32 {
        if c.king_sq(true).is_some() && c.king_sq(false).is_some() { c.pressers_on(s, colour, false) as u32 } else { 0 }
    };
    let mut out = vec![false; gs.len()];
    let kings = board.king_sq(true).is_some() && board.king_sq(false).is_some();
    let (b, mine) = if kings { board.moves_as(me) } else { (board.to_move(me), vec![]) };
    let mut open: Vec<usize> = (0..gs.len()).collect();
    for &x in &mine {
        if open.is_empty() {
            break;
        }
        let bx = b.after_move(x);
        let kx = bx.king_sq(true).is_some() && bx.king_sq(false).is_some();
        let (t, ms) = if kx { bx.moves_as(them) } else { (bx.to_move(them), vec![]) };
        let mut afters: Vec<Option<Inner>> = vec![None; ms.len()];
        let mut after = |k: usize, afters: &mut Vec<Option<Inner>>| -> Inner {
            if afters[k].is_none() {
                afters[k] = Some(t.after_move(ms[k]));
            }
            afters[k].clone().unwrap()
        };
        let still: Vec<usize> = open.iter().copied().filter(|&i| {
            let (kind, s) = gs[i];
            let bit = 1u64 << s;
            let there = if kind == 0 {
                t.pieces_bb(me) & bit != 0 && {
                    let pressed = cnt(&t, s, them) > 0;
                    (0..ms.len()).any(|k| (ms[k].to as usize == s || pressed) && after(k, &mut afters).pieces_bb(me) & bit == 0)
                }
            } else {
                let square = kind == 1;
                let lands = (0..ms.len()).any(|k| {
                    ms[k].to as usize == s && {
                        let c = after(k, &mut afters);
                        c.landed_since(&t, them) & bit != 0 && cnt(&c, s, me) == 0
                            && (square || cnt(&c, s, them) > 0 || c.reach_bb(me) & bit == 0)
                    }
                });
                lands || (square && cnt(&t, s, them) <= cnt(&t, s, me)
                          && (0..ms.len()).any(|k| { let c = after(k, &mut afters); cnt(&c, s, them) > cnt(&c, s, me) }))
            };
            if !there {
                out[i] = true;
            }
            there
        }).collect();
        open = still;
    }
    out
}
