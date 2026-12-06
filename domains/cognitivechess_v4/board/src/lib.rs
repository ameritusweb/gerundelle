//! Standard chess for Gerundelle's cognitivechess_v2: the interface of warp_board (Warp 1 Chess's Rust board) on one 8x8 board.
//!
//! Squares 0..63, a1 = 0, rank * 8 + file (python-chess's numbering). Pieces 1..6: pawn, knight, bishop, rook, queen, king (warp's
//! codes); colour true is White. Castling rights as warp's mask: WK 1, WQ 2, BK 4, BQ 8.
//!
//! The moves are every move that doesn't leave the mover's own king attacked. In any legal chess position these are exactly the legal
//! moves. On a position chess calls invalid (the side not to move in check, as on a board whose turn was handed over: PLAN.md), they
//! include taking that king, so a plan search reads "your king taken" as a gain, and checkmate as a king gain that can't be thwarted.
//! A board missing either king has no moves (the game is over): a line in a plan search stops there.

// (pyo3 0.22's #[pymethods] expansion converts each method's PyErr into itself: clippy's useless_conversion, a false positive)
#![cfg_attr(feature = "python", allow(clippy::useless_conversion))]

#[cfg(feature = "python")]
use pyo3::exceptions::PyValueError;
#[cfg(feature = "python")]
use pyo3::prelude::*;
use std::collections::{HashMap, HashSet};
#[cfg(feature = "wasm")]
use wasm_bindgen::prelude::*;

#[cfg(feature = "python")]
mod mate;
#[cfg(feature = "python")]
mod plans;
mod readings;

const PAWN: u8 = 1;
const KNIGHT: u8 = 2;
const BISHOP: u8 = 3;
const ROOK: u8 = 4;
const QUEEN: u8 = 5;
const KING: u8 = 6;
const WK: u8 = 1;
const WQ: u8 = 2;
const BK: u8 = 4;
const BQ: u8 = 8;

const KNIGHT_D: [(i8, i8); 8] = [(1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2)];
const KING_D: [(i8, i8); 8] = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)];
const ROOK_D: [(i8, i8); 4] = [(1, 0), (0, 1), (-1, 0), (0, -1)];
const BISHOP_D: [(i8, i8); 4] = [(1, 1), (-1, 1), (-1, -1), (1, -1)];

fn file(sq: usize) -> i8 {
    (sq & 7) as i8
}
fn rank(sq: usize) -> i8 {
    (sq >> 3) as i8
}
fn at(f: i8, r: i8) -> Option<usize> {
    if (0..8).contains(&f) && (0..8).contains(&r) {
        Some((r * 8 + f) as usize)
    } else {
        None
    }
}

fn splitmix(state: &mut u64) -> u64 {
    *state = state.wrapping_add(0x9E3779B97F4A7C15);
    let mut z = *state;
    z = (z ^ (z >> 30)).wrapping_mul(0xBF58476D1CE4E5B9);
    z = (z ^ (z >> 27)).wrapping_mul(0x94D049BB133111EB);
    z ^ (z >> 31)
}

struct Zobrist {
    piece: [[u64; 64]; 12],
    turn: u64,
    castling: [u64; 16],
    ep: [u64; 8],
}

fn zobrist() -> &'static Zobrist {
    use std::sync::OnceLock;
    static Z: OnceLock<Zobrist> = OnceLock::new();
    Z.get_or_init(|| {
        let mut s = 0x0005_EEDC_4E55_u64;   // (0x5EED_C4E5_5, its digits grouped by four: the same seed)
        let mut piece = [[0u64; 64]; 12];
        for p in piece.iter_mut() {
            for q in p.iter_mut() {
                *q = splitmix(&mut s);
            }
        }
        let turn = splitmix(&mut s);
        let mut castling = [0u64; 16];
        for c in castling.iter_mut() {
            *c = splitmix(&mut s);
        }
        let mut ep = [0u64; 8];
        for e in ep.iter_mut() {
            *e = splitmix(&mut s);
        }
        Zobrist { piece, turn, castling, ep }
    })
}

/// The attack tables: a knight's or king's squares from each square; the squares a pawn of each colour attacks a square from; the
/// rays in the eight directions (N E NE NW, increasing index; S W SW SE, decreasing).
struct Tables {
    knight: [u64; 64],
    king: [u64; 64],
    pawn_from: [[u64; 64]; 2], // [colour as usize][sq]: where a pawn of that colour stands to attack sq
    rays: [[u64; 64]; 8],
}

const DIRS: [(i8, i8); 8] = [(0, 1), (1, 0), (1, 1), (-1, 1), (0, -1), (-1, 0), (-1, -1), (1, -1)];

fn tables() -> &'static Tables {
    use std::sync::OnceLock;
    static T: OnceLock<Tables> = OnceLock::new();
    T.get_or_init(|| {
        let mut t = Tables { knight: [0; 64], king: [0; 64], pawn_from: [[0; 64]; 2], rays: [[0; 64]; 8] };
        for sq in 0..64 {
            let (f, r) = (file(sq), rank(sq));
            for &(df, dr) in KNIGHT_D.iter() {
                if let Some(s) = at(f + df, r + dr) {
                    t.knight[sq] |= 1 << s;
                }
            }
            for &(df, dr) in KING_D.iter() {
                if let Some(s) = at(f + df, r + dr) {
                    t.king[sq] |= 1 << s;
                }
            }
            for c in [false, true] {   // a pawn of c attacking sq stands one rank behind it (attacked_by's pr)
                let pr = if c { r - 1 } else { r + 1 };
                for df in [-1i8, 1] {
                    if let Some(s) = at(f + df, pr) {
                        t.pawn_from[c as usize][sq] |= 1 << s;
                    }
                }
            }
            for (d, &(df, dr)) in DIRS.iter().enumerate() {
                let (mut x, mut y) = (f + df, r + dr);
                while let Some(s) = at(x, y) {
                    t.rays[d][sq] |= 1 << s;
                    x += df;
                    y += dr;
                }
            }
        }
        t
    })
}

/// a piece's bitboard index: the zobrist table's (kind - 1, black + 6)
#[inline]
fn bb_ix(p: u8, colour: bool) -> usize {
    (p as usize - 1) + if colour { 0 } else { 6 }
}

#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug)]
struct Mv {
    from: u8,
    to: u8,
    promo: u8,
}

#[derive(Clone)]
struct Inner {
    pieces: [u8; 64],
    colors: [bool; 64],
    turn: bool,
    castling: u8,
    ep: i16,
    halfmove: u16,
    fullmove: u16,
    hash: u64,
    bb: [u64; 12],  // per piece kind and colour (bb_ix), kept with the arrays
    occ: [u64; 2],  // per colour (colour as usize)
}

impl Inner {
    fn empty() -> Self {
        Inner { pieces: [0; 64], colors: [false; 64], turn: true, castling: 0, ep: -1, halfmove: 0, fullmove: 1, hash: 0, bb: [0; 12], occ: [0; 2] }
    }

    /// the bitboards read again from the arrays (after a write the arrays had alone: a FEN, a square set outright)
    fn sync(&mut self) {
        self.bb = [0; 12];
        self.occ = [0; 2];
        for sq in 0..64 {
            let p = self.pieces[sq];
            if p != 0 {
                self.bb[bb_ix(p, self.colors[sq])] |= 1 << sq;
                self.occ[self.colors[sq] as usize] |= 1 << sq;
            }
        }
    }

    /// the piece on sq taken off: arrays, bitboards and hash
    #[inline]
    fn lift(&mut self, sq: usize) {
        let p = self.pieces[sq];
        if p != 0 {
            let c = self.colors[sq];
            self.bb[bb_ix(p, c)] &= !(1 << sq);
            self.occ[c as usize] &= !(1 << sq);
            self.hash ^= zobrist().piece[bb_ix(p, c)][sq];
        }
        self.pieces[sq] = 0;
        self.colors[sq] = false;
    }

    /// a piece put on an empty sq: arrays, bitboards and hash
    #[inline]
    fn place(&mut self, sq: usize, p: u8, c: bool) {
        self.pieces[sq] = p;
        self.colors[sq] = c;
        self.bb[bb_ix(p, c)] |= 1 << sq;
        self.occ[c as usize] |= 1 << sq;
        self.hash ^= zobrist().piece[bb_ix(p, c)][sq];
    }

    fn compute_hash(&self) -> u64 {
        let z = zobrist();
        let mut h = 0u64;
        for sq in 0..64 {
            let p = self.pieces[sq];
            if p != 0 {
                let idx = (p as usize - 1) + if self.colors[sq] { 0 } else { 6 };
                h ^= z.piece[idx][sq];
            }
        }
        if self.turn {
            h ^= z.turn;
        }
        h ^= z.castling[(self.castling & 15) as usize];
        if self.ep >= 0 {
            h ^= z.ep[(self.ep & 7) as usize];
        }
        h
    }

    fn rehash(&mut self) {
        self.hash = self.compute_hash();
    }

    fn king_sq(&self, colour: bool) -> Option<usize> {
        let k = self.bb[bb_ix(KING, colour)];
        if k == 0 { None } else { Some(k.trailing_zeros() as usize) }   // (the lowest: the square (0..64).find gives)
    }

    fn mine(&self, sq: usize, colour: bool) -> bool {
        self.pieces[sq] != 0 && self.colors[sq] == colour
    }

    fn theirs(&self, sq: usize, colour: bool) -> bool {
        self.pieces[sq] != 0 && self.colors[sq] != colour
    }

    /// Whether `sq` is attacked by a piece of `by` (pseudo-legal: pins don't matter, as in chess's check rule): the knights, king
    /// and pawns by table, the sliders by each ray's first piece.
    fn attacked_by(&self, sq: usize, by: bool) -> bool {
        let t = tables();
        let bb = &self.bb;
        if t.knight[sq] & bb[bb_ix(KNIGHT, by)] != 0 || t.king[sq] & bb[bb_ix(KING, by)] != 0
            || t.pawn_from[by as usize][sq] & bb[bb_ix(PAWN, by)] != 0
        {
            return true;
        }
        let occ = self.occ[0] | self.occ[1];
        let (orth, diag) = (bb[bb_ix(ROOK, by)] | bb[bb_ix(QUEEN, by)], bb[bb_ix(BISHOP, by)] | bb[bb_ix(QUEEN, by)]);
        for (d, ray) in t.rays.iter().enumerate() {
            let hit = ray[sq] & occ;
            if hit == 0 {
                continue;
            }
            let first = if d < 4 { hit.trailing_zeros() } else { 63 - hit.leading_zeros() };
            let sliders = if d % 4 == 0 || d % 4 == 1 { orth } else { diag };
            if sliders & (1 << first) != 0 {
                return true;
            }
        }
        false
    }

    fn in_check(&self, colour: bool) -> bool {
        match self.king_sq(colour) {
            Some(k) => self.attacked_by(k, !colour),
            None => false,
        }
    }

    /// Pseudo-legal moves of the side to move (castling checked for empty and unattacked squares here).
    fn pseudo(&self) -> Vec<Mv> {
        let c = self.turn;
        let mut out = Vec::with_capacity(48);
        for sq in 0..64 {
            if !self.mine(sq, c) {
                continue;
            }
            let (f, r) = (file(sq), rank(sq));
            match self.pieces[sq] {
                PAWN => {
                    let dir: i8 = if c { 1 } else { -1 };
                    let last: i8 = if c { 7 } else { 0 };
                    let start: i8 = if c { 1 } else { 6 };
                    let add = |to: usize, out: &mut Vec<Mv>| {
                        if rank(to) == last {
                            for p in [QUEEN, ROOK, BISHOP, KNIGHT] {
                                out.push(Mv { from: sq as u8, to: to as u8, promo: p });
                            }
                        } else {
                            out.push(Mv { from: sq as u8, to: to as u8, promo: 0 });
                        }
                    };
                    if let Some(t) = at(f, r + dir) {
                        if self.pieces[t] == 0 {
                            add(t, &mut out);
                            if r == start {
                                if let Some(t2) = at(f, r + 2 * dir) {
                                    if self.pieces[t2] == 0 {
                                        add(t2, &mut out);
                                    }
                                }
                            }
                        }
                    }
                    for df in [-1i8, 1] {
                        if let Some(t) = at(f + df, r + dir) {
                            if self.theirs(t, c) || (self.ep == t as i16 && self.pieces[t] == 0) {
                                add(t, &mut out);
                            }
                        }
                    }
                }
                KNIGHT | KING => {
                    let ds: &[(i8, i8); 8] = if self.pieces[sq] == KNIGHT { &KNIGHT_D } else { &KING_D };
                    for &(df, dr) in ds.iter() {
                        if let Some(t) = at(f + df, r + dr) {
                            if !self.mine(t, c) {
                                out.push(Mv { from: sq as u8, to: t as u8, promo: 0 });
                            }
                        }
                    }
                }
                p => {
                    let dirs: Vec<(i8, i8)> = match p {
                        BISHOP => BISHOP_D.to_vec(),
                        ROOK => ROOK_D.to_vec(),
                        _ => ROOK_D.iter().chain(BISHOP_D.iter()).copied().collect(),
                    };
                    for (df, dr) in dirs {
                        let (mut x, mut y) = (f + df, r + dr);
                        while let Some(t) = at(x, y) {
                            if self.mine(t, c) {
                                break;
                            }
                            out.push(Mv { from: sq as u8, to: t as u8, promo: 0 });
                            if self.pieces[t] != 0 {
                                break;
                            }
                            x += df;
                            y += dr;
                        }
                    }
                }
            }
        }
        // castling: the king on its home square, the rook on its corner, the squares between empty, the king not in check and not
        // passing or landing on an attacked square
        let (home, kr, qr, kf, qf) = if c { (4usize, WK, WQ, 7usize, 0usize) } else { (60usize, BK, BQ, 63usize, 56usize) };
        if self.pieces[home] == KING && self.colors[home] == c && !self.attacked_by(home, !c) {
            if self.castling & kr != 0 && self.pieces[kf] == ROOK && self.colors[kf] == c
                && self.pieces[home + 1] == 0 && self.pieces[home + 2] == 0
                && !self.attacked_by(home + 1, !c) && !self.attacked_by(home + 2, !c)
            {
                out.push(Mv { from: home as u8, to: (home + 2) as u8, promo: 0 });
            }
            if self.castling & qr != 0 && self.pieces[qf] == ROOK && self.colors[qf] == c
                && self.pieces[home - 1] == 0 && self.pieces[home - 2] == 0 && self.pieces[home - 3] == 0
                && !self.attacked_by(home - 1, !c) && !self.attacked_by(home - 2, !c)
            {
                out.push(Mv { from: home as u8, to: (home - 2) as u8, promo: 0 });
            }
        }
        out
    }

    /// Every move that doesn't leave the mover's own king attacked (PLAN.md: exactly chess's legal moves in a legal position; on a
    /// turned board they include taking the opponent's king). A side without a king has no moves, and none are made against a board
    /// missing either king: the game is over.
    fn moves(&self) -> Vec<Mv> {
        if self.king_sq(true).is_none() || self.king_sq(false).is_none() {
            return Vec::new();
        }
        let c = self.turn;
        self.pseudo()
            .into_iter()
            .filter(|m| {
                let mut b = self.clone();
                b.apply(*m);
                match b.king_sq(c) {
                    Some(k) => !b.attacked_by(k, !c),
                    None => false,
                }
            })
            .collect()
    }

    /// A move made (no legality check), the clocks, rights, en passant square, turn and hash updated (the hash kept as it goes: the
    /// squares lifted and placed, then the castling, en passant and turn keys swapped — compute_hash's sum, unchanged).
    fn apply(&mut self, m: Mv) {
        let z = zobrist();
        let (from, to) = (m.from as usize, m.to as usize);
        let p = self.pieces[from];
        let c = self.colors[from];
        let mut capture = self.pieces[to] != 0;
        if p == PAWN && to as i16 == self.ep && self.pieces[to] == 0 && file(from) != file(to) {
            self.lift(if c { to - 8 } else { to + 8 });
            capture = true;
        }
        self.lift(to);
        self.lift(from);
        if p != 0 {
            self.place(to, if m.promo != 0 { m.promo } else { p }, c);
        } else if m.promo != 0 {
            self.place(to, m.promo, c);
        }
        if p == KING && (file(from) - file(to)).abs() == 2 {
            let (rf, rt) = if file(to) == 6 { (to + 1, to - 1) } else { (to - 2, to + 1) };
            let (rp, rc) = (self.pieces[rf], self.colors[rf]);   // (the rook to rt; rt left empty if rf was)
            self.lift(rt);
            self.lift(rf);
            if rp != 0 {
                self.place(rt, rp, rc);
            }
        }
        let (castling0, ep0) = (self.castling, self.ep);
        for sq in [from, to] {
            match sq {
                4 => self.castling &= !(WK | WQ),
                60 => self.castling &= !(BK | BQ),
                0 => self.castling &= !WQ,
                7 => self.castling &= !WK,
                56 => self.castling &= !BQ,
                63 => self.castling &= !BK,
                _ => {}
            }
        }
        self.ep = if p == PAWN && (rank(from) - rank(to)).abs() == 2 { ((from + to) / 2) as i16 } else { -1 };
        self.halfmove = if p == PAWN || capture { 0 } else { self.halfmove + 1 };
        if !self.turn {
            self.fullmove += 1;
        }
        self.turn = !self.turn;
        self.hash ^= z.castling[(castling0 & 15) as usize] ^ z.castling[(self.castling & 15) as usize] ^ z.turn;
        if ep0 >= 0 {
            self.hash ^= z.ep[(ep0 & 7) as usize];
        }
        if self.ep >= 0 {
            self.hash ^= z.ep[(self.ep & 7) as usize];
        }
        debug_assert_eq!(self.hash, self.compute_hash());
    }

    fn game_over(&self) -> bool {
        self.moves().is_empty()
    }

    fn result(&self) -> String {
        let (wk, bk) = (self.king_sq(true).is_some(), self.king_sq(false).is_some());
        if !wk || !bk {
            return if wk { "1-0".into() } else if bk { "0-1".into() } else { "*".into() };
        }
        if !self.moves().is_empty() {
            return "*".into();
        }
        if self.in_check(self.turn) {
            if self.turn { "0-1".into() } else { "1-0".into() }
        } else {
            "1/2-1/2".into()
        }
    }

    fn turned(&self, colour: bool) -> Inner {
        let mut t = self.clone();
        t.turn = colour;
        t.ep = -1;
        t.rehash();
        t
    }

    /// warp_board's press_map: a colour's moves with the turn set to it and no en passant square, by landing square; a pawn's push and
    /// a castling king's two-square move press nothing (they can't capture).
    fn press_map(&self, colour: bool, need_kings: bool) -> HashMap<u8, HashSet<u8>> {
        let mut out: HashMap<u8, HashSet<u8>> = HashMap::new();
        if need_kings && (self.king_sq(true).is_none() || self.king_sq(false).is_none()) {
            return out;
        }
        let t = self.turned(colour);
        for m in t.moves() {
            let (from, to) = (m.from as usize, m.to as usize);
            let p = t.pieces[from];
            if p == PAWN && file(from) == file(to) {
                continue;
            }
            if p == KING && (file(from) - file(to)).abs() == 2 {
                continue;
            }
            out.entry(m.to).or_default().insert(m.from);
        }
        out
    }

    /// The pressure on one square as press_map reads it (the same moves, the same exclusions), counted for both sides: whether `them`
    /// press `sq` with more pieces than `me` (plans.leads; `no_king`: their king's pressure doesn't count, plans.KING_NO_SQUARE). Both
    /// sides' kings needed, as press_map's need_kings: with one missing neither side presses anything. (2026-11-24: plans.leads built
    /// both whole maps and converted them to Python to read one square, 60,000 times a decision)
    #[cfg(feature = "python")]
    fn leads_on(&self, sq: u8, them: bool, me: bool, no_king: bool) -> bool {
        if self.king_sq(true).is_none() || self.king_sq(false).is_none() {
            return false;
        }
        self.pressers_on(sq as usize, them, no_king) > self.pressers_on(sq as usize, me, false)
    }

    /// How many pieces of `colour` press `sq` as press_map counts them (its moves with the turn set to it and no en passant square,
    /// landing on sq; a pawn's push and castling excluded), found from the square outward and each move checked for legality, so
    /// no move list is built (2026-11-25, the user: "finish the Rust port"; the whole-board version gave no speedup).
    #[cfg(feature = "python")]
    fn pressers_on(&self, sq: usize, colour: bool, skip_king: bool) -> usize {
        if self.mine(sq, colour) {
            return 0;   // (no move of its own lands on its own piece)
        }
        let (f, r) = (file(sq), rank(sq));
        let mut froms: Vec<usize> = Vec::with_capacity(8);
        for &(df, dr) in KNIGHT_D.iter() {
            if let Some(s) = at(f + df, r + dr) {
                if self.pieces[s] == KNIGHT && self.colors[s] == colour {
                    froms.push(s);
                }
            }
        }
        if !skip_king {
            for &(df, dr) in KING_D.iter() {
                if let Some(s) = at(f + df, r + dr) {
                    if self.pieces[s] == KING && self.colors[s] == colour {
                        froms.push(s);
                    }
                }
            }
        }
        if self.theirs(sq, colour) {   // (a pawn presses only by capturing: with no en passant square, an enemy piece on sq)
            let pr = if colour { r - 1 } else { r + 1 };
            for df in [-1i8, 1] {
                if let Some(s) = at(f + df, pr) {
                    if self.pieces[s] == PAWN && self.colors[s] == colour {
                        froms.push(s);
                    }
                }
            }
        }
        for (dirs, a, b) in [(&ROOK_D, ROOK, QUEEN), (&BISHOP_D, BISHOP, QUEEN)] {
            for &(df, dr) in dirs.iter() {
                let (mut x, mut y) = (f + df, r + dr);
                while let Some(s) = at(x, y) {
                    let p = self.pieces[s];
                    if p != 0 {
                        if self.colors[s] == colour && (p == a || p == b) {
                            froms.push(s);
                        }
                        break;
                    }
                    x += df;
                    y += dr;
                }
            }
        }
        let mut t = self.clone();
        t.turn = colour;
        t.ep = -1;
        froms
            .into_iter()
            .filter(|&from| {
                let mut b = t.clone();
                let promo = if self.pieces[from] == PAWN && (rank(sq) == 7 || rank(sq) == 0) { QUEEN } else { 0 };
                b.apply(Mv { from: from as u8, to: sq as u8, promo });
                match b.king_sq(colour) {
                    Some(k) => !b.attacked_by(k, !colour),
                    None => false,
                }
            })
            .count()
    }

    fn to_fen(&self) -> String {
        let mut s = String::new();
        for r in (0..8).rev() {
            let mut empty = 0;
            for f in 0..8 {
                let sq = r * 8 + f;
                let p = self.pieces[sq];
                if p == 0 {
                    empty += 1;
                    continue;
                }
                if empty > 0 {
                    s.push_str(&empty.to_string());
                    empty = 0;
                }
                let ch = b"?pnbrqk"[p as usize] as char;
                s.push(if self.colors[sq] { ch.to_ascii_uppercase() } else { ch });
            }
            if empty > 0 {
                s.push_str(&empty.to_string());
            }
            if r > 0 {
                s.push('/');
            }
        }
        s.push(' ');
        s.push(if self.turn { 'w' } else { 'b' });
        s.push(' ');
        let mut cr = String::new();
        for (bit, ch) in [(WK, 'K'), (WQ, 'Q'), (BK, 'k'), (BQ, 'q')] {
            if self.castling & bit != 0 {
                cr.push(ch);
            }
        }
        s.push_str(if cr.is_empty() { "-" } else { &cr });
        s.push(' ');
        if self.ep >= 0 {
            let e = self.ep as usize;
            s.push((b'a' + (e & 7) as u8) as char);
            s.push((b'1' + (e >> 3) as u8) as char);
        } else {
            s.push('-');
        }
        s.push_str(&format!(" {} {}", self.halfmove, self.fullmove));
        s
    }

    fn from_fen(fen: &str) -> Result<Inner, String> {
        let parts: Vec<&str> = fen.split_whitespace().collect();
        if parts.is_empty() {
            return Err("empty FEN".into());
        }
        let mut b = Inner::empty();
        let rows: Vec<&str> = parts[0].split('/').collect();
        if rows.len() != 8 {
            return Err(format!("FEN needs 8 ranks: {fen}"));
        }
        for (i, row) in rows.iter().enumerate() {
            let r = 7 - i;
            let mut f = 0usize;
            for ch in row.chars() {
                if let Some(d) = ch.to_digit(10) {
                    f += d as usize;
                    continue;
                }
                let p = match ch.to_ascii_lowercase() {
                    'p' => PAWN,
                    'n' => KNIGHT,
                    'b' => BISHOP,
                    'r' => ROOK,
                    'q' => QUEEN,
                    'k' => KING,
                    _ => return Err(format!("bad piece {ch} in {fen}")),
                };
                if f > 7 {
                    return Err(format!("rank too long in {fen}"));
                }
                b.pieces[r * 8 + f] = p;
                b.colors[r * 8 + f] = ch.is_ascii_uppercase();
                f += 1;
            }
        }
        b.turn = parts.get(1).map(|t| *t != "b").unwrap_or(true);
        if let Some(cs) = parts.get(2) {
            for ch in cs.chars() {
                b.castling |= match ch {
                    'K' => WK,
                    'Q' => WQ,
                    'k' => BK,
                    'q' => BQ,
                    _ => 0,
                };
            }
        }
        if let Some(e) = parts.get(3) {
            let e = e.as_bytes();
            if e.len() == 2 {
                b.ep = ((e[1] - b'1') as i16) * 8 + (e[0] - b'a') as i16;
            }
        }
        b.halfmove = parts.get(4).and_then(|x| x.parse().ok()).unwrap_or(0);
        b.fullmove = parts.get(5).and_then(|x| x.parse().ok()).unwrap_or(1);
        b.sync();
        b.rehash();
        Ok(b)
    }
}

/// ChessBoard.gains' answer: (kind, square) pairs, (square, loss) pairs
#[cfg(feature = "python")]
type PyGains = (Vec<(&'static str, u8)>, Vec<(u8, (i64, i64))>);

#[cfg(feature = "python")]
#[pyclass]
#[derive(Clone)]
pub struct ChessBoard {
    inner: Inner,
}

#[cfg(feature = "python")]
#[pymethods]
impl ChessBoard {
    #[new]
    fn new() -> Self {
        Self::starting_position()
    }

    #[staticmethod]
    fn starting_position() -> Self {
        ChessBoard { inner: Inner::from_fen("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1").unwrap() }
    }

    #[staticmethod]
    fn from_fen(fen: &str) -> PyResult<Self> {
        Inner::from_fen(fen).map(|inner| ChessBoard { inner }).map_err(PyValueError::new_err)
    }

    fn to_fen(&self) -> String {
        self.inner.to_fen()
    }

    fn copy(&self) -> Self {
        self.clone()
    }

    #[getter]
    fn turn(&self) -> bool {
        self.inner.turn
    }

    #[setter]
    fn set_turn(&mut self, v: bool) {
        self.inner.turn = v;
        self.inner.rehash();
    }

    #[getter]
    fn castling(&self) -> u8 {
        self.inner.castling
    }

    #[setter]
    fn set_castling(&mut self, v: u8) {
        self.inner.castling = v;
        self.inner.rehash();
    }

    #[getter]
    fn en_passant(&self) -> i16 {
        self.inner.ep
    }

    #[setter]
    fn set_en_passant(&mut self, v: i16) {
        self.inner.ep = v;
        self.inner.rehash();
    }

    #[getter]
    fn halfmove_clock(&self) -> u16 {
        self.inner.halfmove
    }

    #[getter]
    fn fullmove_number(&self) -> u16 {
        self.inner.fullmove
    }

    /// (pieces, colors, origins), 64 each; an empty square has piece 0 and origin 255; an occupied one origin 0 (one board).
    fn arrays(&self) -> (Vec<u8>, Vec<bool>, Vec<u8>) {
        let origins = self.inner.pieces.iter().map(|&p| if p == 0 { 255 } else { 0 }).collect();
        (self.inner.pieces.to_vec(), self.inner.colors.to_vec(), origins)
    }

    /// A square set outright: piece 0 empties it.
    #[pyo3(signature = (sq, piece_type, color, orig_side=0))]
    fn set_square(&mut self, sq: u8, piece_type: u8, color: bool, orig_side: u8) {
        let _ = orig_side;
        let s = sq as usize;
        self.inner.pieces[s] = piece_type;
        self.inner.colors[s] = piece_type != 0 && color;
        self.inner.sync();
        self.inner.rehash();
    }

    /// The moves as (from, to, promotion or 0, 0, -1, -1): warp_board's tuple shape, with no flips.
    fn legal_move_tuples(&self) -> Vec<(u8, u8, u8, u8, i16, i16)> {
        self.inner.moves().into_iter().map(|m| (m.from, m.to, m.promo, 0, -1, -1)).collect()
    }

    #[pyo3(signature = (from_square, to_square, promotion=0))]
    fn push_move(&mut self, from_square: u8, to_square: u8, promotion: u8) {
        self.inner.apply(Mv { from: from_square, to: to_square, promo: promotion });
    }

    #[pyo3(signature = (colour, need_kings=true))]
    fn press_map(&self, colour: bool, need_kings: bool) -> std::collections::BTreeMap<u8, std::collections::BTreeSet<u8>> {
        // (v4, 2026-11-29: in square order, each set's squares too — the HashMap's order was seeded at random each process, and the site
        //  mind's plans came in another order every run; the Python dict and sets are built in this order)
        self.inner.press_map(colour, need_kings).into_iter().map(|(k, v)| (k, v.into_iter().collect())).collect()
    }

    /// plans.leads on one square: whether `them` press `sq` with more pieces than `me` (no_king: their king not counted).
    #[pyo3(signature = (sq, them, me, no_king=false))]
    fn leads_on(&self, sq: u8, them: bool, me: bool, no_king: bool) -> bool {
        self.inner.leads_on(sq, them, me, no_king)
    }

    /// The squares `colour`'s pieces stand on (plans.pieces_of; 2026-11-25: its Python loop over the 64 squares was 11% of a decision,
    /// each fresh board fetching its whole arrays first).
    fn squares_of(&self, colour: bool) -> HashSet<u8> {
        (0..64u8).filter(|&sq| self.inner.pieces[sq as usize] != 0 && self.inner.colors[sq as usize] == colour).collect()
    }

    /// Every square some move of `me`'s (turn set to me) would leave pressed by me, as press_map reads it after the move.
    fn reach(&self, me: bool) -> std::collections::BTreeSet<u8> {   // (v4: in square order, as press_map)
        let mut out = std::collections::BTreeSet::new();
        if self.inner.king_sq(true).is_none() || self.inner.king_sq(false).is_none() {
            return out;
        }
        let t = self.inner.turned(me);
        for m in t.moves() {
            let mut c = t.clone();
            c.apply(m);
            out.extend(c.press_map(me, true).into_keys());
        }
        out
    }

    fn zobrist_hash(&self) -> u64 {
        self.inner.hash
    }

    fn is_attacked_by(&self, sq: u8, attacker_color: bool) -> bool {
        self.inner.attacked_by(sq as usize, attacker_color)
    }

    fn is_in_check(&self, color: bool) -> bool {
        self.inner.in_check(color)
    }

    fn is_game_over(&self) -> bool {
        self.inner.game_over()
    }

    fn is_checkmate(&self) -> bool {
        self.inner.moves().is_empty() && self.inner.in_check(self.inner.turn)
    }

    fn is_stalemate(&self) -> bool {
        self.inner.king_sq(true).is_some() && self.inner.king_sq(false).is_some()
            && self.inner.moves().is_empty() && !self.inner.in_check(self.inner.turn)
    }

    fn result(&self) -> String {
        self.inner.result()
    }

    fn __repr__(&self) -> String {
        format!("ChessBoard({})", self.inner.to_fen())
    }

    /// plans.mate_first on this board (the tool's AND-OR search, rung W): ((from, to, promotion or 0), in how many of me's moves), or
    /// None if no forced mate within n
    fn mate_first(&self, me: bool, n: u32) -> Option<((u8, u8, u8), u32)> {
        mate::with_table(|t| self.inner.mate_first(me, n, t)).map(|(m, k)| ((m.from, m.to, m.promo), k))
    }

    /// gameworld.searched_mate's search, this board the opponent to move: a forced mate after every reply, within n more of me's
    /// moves -> in how many of me's moves counting the one just made, or None
    fn mate_after_every_reply(&self, me: bool, n: u32) -> Option<u32> {
        mate::with_table(|t| self.inner.mate_after_every_reply(me, n, t))
    }

    /// plans.gains(before, self, them, me, memo) under plans.py's switches (packed: plans::Flags::from_bits) -> (the gains as
    /// (kind, square) in the order plans.py adds them, the (square, loss) pairs it writes to its memo as ("line_loss", square))
    /// the site mind's plans.one_move readings (v4: plans::one_move_site) -> (the check reading, [(move index, its gains as (kind, square),
    /// [each move after it: its gains])])
    fn one_move_site(&self, them: bool, me: bool, through_check: bool, best: bool)
                     -> (bool, Vec<(usize, Vec<(&'static str, u8)>, Vec<Vec<(&'static str, u8)>>)>) {
        let (c, rows) = plans::one_move_site(&self.inner, them, me, through_check, best);
        let conv = |v: Vec<(plans::Kind, usize)>| v.into_iter().map(|(k, s)| (k.name(), s as u8)).collect::<Vec<_>>();
        (c, rows.into_iter().map(|(i, own, subs)| (i, conv(own), subs.into_iter().map(conv).collect())).collect())
    }

    /// the site mind's WarpWorld.read_forces (v4: the world's reading whole, as bitsets — the user, 2026-11-29): `names` and `squares`
    /// the world's `where` in its order (-1 captured), `owns` captured_by's truth for each -> the readings in the order the Python
    /// inserts them: each piece's presence, bearing and exerting; each piece's uniqueness; the files; the material
    fn read_forces_site(&self, names: Vec<String>, squares: Vec<i32>, owns: Vec<bool>, start_material: i64) -> Vec<(String, &'static str)> {
        let b = &self.inner;
        let mut press = [[0u64; 64]; 2];   // [colour][target]: the squares its pieces press the target from (press_map(colour, False))
        let mut keys = [0u64; 2];          // [colour]: the targets pressed
        for colour in [false, true] {
            for (t, srcs) in b.press_map(colour, false) {
                let c = colour as usize;
                keys[c] |= 1u64 << t;
                for f in srcs {
                    press[c][t as usize] |= 1u64 << f;
                }
            }
        }
        let enemy_at = |t: usize, mine: bool| b.pieces[t] != 0 && b.colors[t] != mine;
        let mut out: Vec<(String, &'static str)> = Vec::with_capacity(names.len() * 4 + 9);
        for (o, &sq) in names.iter().zip(&squares) {
            out.push((o.clone(), if sq >= 0 { "present" } else { "captured" }));
            if sq < 0 {
                continue;
            }
            let sq = sq as usize;
            let mine = b.colors[sq];
            let on_it = keys[(!mine) as usize] & (1u64 << sq) != 0;
            let bearing = if !on_it { "free" } else if b.attacked_by(sq, mine) { "pressed" } else { "hanging" };
            out.push((format!("{o}_bearing"), bearing));
            let side = &press[mine as usize];
            let hits = (0..64).any(|t| side[t] & (1u64 << sq) != 0 && enemy_at(t, mine));
            out.push((format!("{o}_exerting"), if hits { "pressing" } else { "idle" }));
        }
        for ((o, &sq), &own) in names.iter().zip(&squares).zip(&owns) {
            if sq < 0 {
                continue;
            }
            let sq = sq as usize;
            let colour = b.colors[sq];
            let side = &press[colour as usize];
            let mine: Vec<usize> = (0..64).filter(|&t| side[t] & (1u64 << sq) != 0 && enemy_at(t, colour)).collect();
            let v = if own { "owns" } else if mine.is_empty() { "none" }
                    else if mine.iter().any(|&t| side[t].count_ones() == 1) { "alone" } else { "shared" };
            out.push((format!("{o}_unique"), v));
        }
        const FILE_PRESSED: u32 = 3;   // (warpworld.FILE_PRESSED)
        for (f, name) in "abcdefgh".chars().enumerate() {
            let file_bb: u64 = (0..8).fold(0u64, |acc, r| acc | (1u64 << (r * 8 + f)));
            let w = (keys[1] & file_bb).count_ones() >= FILE_PRESSED;
            let k = (keys[0] & file_bb).count_ones() >= FILE_PRESSED;
            out.push((format!("file_{name}"), if w && k { "contested" } else if w { "white" } else if k { "black" } else { "open" }));
        }
        const VALUES: [i64; 8] = [0, 1, 3, 3, 5, 9, 0, 3];   // (rustboard.PIECE_VALUES by piece code: pawn .. king, crab)
        let m: i64 = (0..64).filter(|&sq| b.pieces[sq] != 0)
            .map(|sq| VALUES[b.pieces[sq] as usize] * if b.colors[sq] { 1 } else { -1 }).sum::<i64>() - start_material;
        out.push(("material".to_string(), if m > 0 { "up" } else if m < 0 { "down" } else { "even" }));
        out
    }

    /// the site mind's read_plans scan for every plan at once (v4): [(kind, square)] in one_move's order -> stoppable, each
    fn stoppable_many(&self, plans_: Vec<(String, u8)>, them: bool, me: bool) -> Vec<bool> {
        let gs: Vec<(u8, usize)> = plans_.iter().map(|(k, s)| (if k == "piece" { 0 } else if k == "square" { 1 } else { 2 }, *s as usize)).collect();
        plans::stoppable_all(&self.inner, &gs, them, me)
    }

    /// the site mind's read_plans scan for one plan (v4): stoppable by some move of mine
    fn stoppable_site(&self, kind: &str, s: u8, them: bool, me: bool) -> bool {
        plans::stoppable_site(&self.inner, kind == "piece", kind == "square", s as usize, them, me)
    }

    /// the site mind's plans.there(g, self, them, me, memo) (v4): kind "piece", "square" or "outpost"; the memo stays the caller's
    fn there_site(&self, kind: &str, s: u8, them: bool, me: bool) -> bool {
        plans::there_site(&self.inner, kind == "piece", kind == "square", s as usize, them, me)
    }

    fn gains(&self, before: &ChessBoard, them: bool, me: bool, switches: u32, enable_depth: u32) -> PyGains {
        let (g, l) = plans::gains(&self.inner, &before.inner, them, me, switches, enable_depth);
        (g.into_iter().map(|(k, s)| (k.name(), s as u8)).collect(), l.into_iter().map(|(s, x)| (s as u8, x)).collect())
    }
}

/// gameworld.searched_mate's search over many boards at once (cognitivechess_v3, R7: the world's readings made first, in parallel): each
/// board's answer as mate_after_every_reply gives it, the boards split over `threads` threads with the GIL let go, each thread its own
/// table (an answer depends only on its position: a table only keeps what was found)
#[cfg(feature = "python")]
#[pyfunction]
fn mate_after_every_reply_many(py: Python<'_>, boards: Vec<PyRef<'_, ChessBoard>>, me: bool, n: u32, threads: usize) -> Vec<Option<u32>> {
    let inners: Vec<Inner> = boards.iter().map(|b| b.inner.clone()).collect();
    py.allow_threads(|| {
        let k = threads.max(1).min(inners.len().max(1));
        let chunk = inners.len().div_ceil(k).max(1);
        std::thread::scope(|sc| {
            let hs: Vec<_> = inners.chunks(chunk).map(|part| sc.spawn(move || {
                let mut t = mate::Table::new();
                part.iter().map(|b| b.mate_after_every_reply(me, n, &mut t)).collect::<Vec<_>>()
            })).collect();
            hs.into_iter().flat_map(|h| h.join().expect("a search thread")).collect()
        })
    })
}

#[cfg(feature = "python")]
#[pymodule]
fn chess_board(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<ChessBoard>()?;
    m.add_function(wrap_pyfunction!(mate_after_every_reply_many, m)?)?;
    m.add_function(wrap_pyfunction!(readings::shown_key, m)?)?;
    Ok(())
}

/// The same board for the browser (site/chess): wasm-bindgen bindings, each method the pyo3 class's, with flat returns a JS bridge
/// carries cheaply. Read by site/chess's Python shim (chess_board.py in the bundle), which gives rustboard.py the pyo3 interface.
#[cfg(feature = "wasm")]
#[wasm_bindgen]
#[derive(Clone)]
pub struct WasmBoard {
    inner: Inner,
}

#[cfg(feature = "wasm")]
#[wasm_bindgen]
impl WasmBoard {
    pub fn starting_position() -> WasmBoard {
        WasmBoard { inner: Inner::from_fen("rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1").unwrap() }
    }

    pub fn from_fen(fen: &str) -> Result<WasmBoard, JsValue> {
        Inner::from_fen(fen).map(|inner| WasmBoard { inner }).map_err(|e| JsValue::from_str(&e))
    }

    pub fn to_fen(&self) -> String {
        self.inner.to_fen()
    }

    pub fn copy(&self) -> WasmBoard {
        self.clone()
    }

    pub fn turn(&self) -> bool {
        self.inner.turn
    }

    pub fn set_turn(&mut self, v: bool) {
        self.inner.turn = v;
        self.inner.rehash();
    }

    pub fn castling(&self) -> u8 {
        self.inner.castling
    }

    pub fn set_castling(&mut self, v: u8) {
        self.inner.castling = v;
        self.inner.rehash();
    }

    pub fn en_passant(&self) -> i16 {
        self.inner.ep
    }

    pub fn set_en_passant(&mut self, v: i16) {
        self.inner.ep = v;
        self.inner.rehash();
    }

    pub fn halfmove_clock(&self) -> u16 {
        self.inner.halfmove
    }

    pub fn fullmove_number(&self) -> u16 {
        self.inner.fullmove
    }

    /// pieces then colours, 128 bytes: 64 piece codes (0 empty), 64 colours (1 White)
    pub fn arrays(&self) -> Vec<u8> {
        let mut out = self.inner.pieces.to_vec();
        out.extend(self.inner.colors.iter().map(|&c| c as u8));
        out
    }

    pub fn set_square(&mut self, sq: u8, piece_type: u8, color: bool) {
        let s = sq as usize;
        self.inner.pieces[s] = piece_type;
        self.inner.colors[s] = piece_type != 0 && color;
        self.inner.sync();
        self.inner.rehash();
    }

    /// the moves, flat: from, to, promotion (0 none), three bytes each
    pub fn legal_moves(&self) -> Vec<u8> {
        self.inner.moves().into_iter().flat_map(|m| [m.from, m.to, m.promo]).collect()
    }

    pub fn push_move(&mut self, from_square: u8, to_square: u8, promotion: u8) {
        self.inner.apply(Mv { from: from_square, to: to_square, promo: promotion });
    }

    /// press_map, flat: for each pressed square, the square, the number of its sources, the sources
    pub fn press_map(&self, colour: bool, need_kings: bool) -> Vec<u8> {
        let mut out = Vec::new();
        for (t, srcs) in self.inner.press_map(colour, need_kings) {
            out.push(t);
            out.push(srcs.len() as u8);
            out.extend(srcs);
        }
        out
    }

    pub fn reach(&self, me: bool) -> Vec<u8> {
        let mut out = HashSet::new();
        if self.inner.king_sq(true).is_none() || self.inner.king_sq(false).is_none() {
            return Vec::new();
        }
        let t = self.inner.turned(me);
        for m in t.moves() {
            let mut c = t.clone();
            c.apply(m);
            out.extend(c.press_map(me, true).into_keys());
        }
        out.into_iter().collect()
    }

    /// the position's hash as a decimal string (a u64 is past what a JS number holds exactly)
    pub fn zobrist_hash(&self) -> String {
        self.inner.hash.to_string()
    }

    pub fn is_attacked_by(&self, sq: u8, attacker_color: bool) -> bool {
        self.inner.attacked_by(sq as usize, attacker_color)
    }

    pub fn is_in_check(&self, color: bool) -> bool {
        self.inner.in_check(color)
    }

    pub fn is_game_over(&self) -> bool {
        self.inner.game_over()
    }

    pub fn is_checkmate(&self) -> bool {
        self.inner.moves().is_empty() && self.inner.in_check(self.inner.turn)
    }

    pub fn is_stalemate(&self) -> bool {
        self.inner.king_sq(true).is_some() && self.inner.king_sq(false).is_some()
            && self.inner.moves().is_empty() && !self.inner.in_check(self.inner.turn)
    }

    pub fn result(&self) -> String {
        self.inner.result()
    }
}
