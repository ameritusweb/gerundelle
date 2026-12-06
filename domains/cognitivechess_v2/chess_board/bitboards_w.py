"""Rung W (cognitivechess_v3/PORT.md), the board: bitboards beside the arrays (the arrays stay what the board is; the move generation
order is theirs, unchanged): one per piece kind and colour and one per colour's occupancy, kept by every write; attacked_by from
precomputed knight / king / pawn tables and rays to the first blocker; king_sq the king's lowest bit (the square (0..64).find gave);
apply's hash kept incrementally (each square lifted or placed, the castling, en passant and turn keys swapped) instead of recomputed
over 64 squares at every move."""
import os

p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "src", "lib.rs")
s = open(p, encoding="utf-8").read()


def rep(a, b):
    global s
    assert s.count(a) == 1, (a[:80], s.count(a))
    s = s.replace(a, b)


rep("""#[derive(Clone, Copy, PartialEq, Eq, Hash, Debug)]
struct Mv {""", """/// The attack tables: a knight's or king's squares from each square; the squares a pawn of each colour attacks a square from; the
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
struct Mv {""")
rep("""    halfmove: u16,
    fullmove: u16,
    hash: u64,
}""", """    halfmove: u16,
    fullmove: u16,
    hash: u64,
    bb: [u64; 12],  // per piece kind and colour (bb_ix), kept with the arrays
    occ: [u64; 2],  // per colour (colour as usize)
}""")
rep("""        Inner { pieces: [0; 64], colors: [false; 64], turn: true, castling: 0, ep: -1, halfmove: 0, fullmove: 1, hash: 0 }
    }""", """        Inner { pieces: [0; 64], colors: [false; 64], turn: true, castling: 0, ep: -1, halfmove: 0, fullmove: 1, hash: 0, bb: [0; 12], occ: [0; 2] }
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
    }""")
rep("""    fn king_sq(&self, colour: bool) -> Option<usize> {
        (0..64).find(|&sq| self.pieces[sq] == KING && self.colors[sq] == colour)
    }""", """    fn king_sq(&self, colour: bool) -> Option<usize> {
        let k = self.bb[bb_ix(KING, colour)];
        if k == 0 { None } else { Some(k.trailing_zeros() as usize) }   // (the lowest: the square (0..64).find gives)
    }""")
i = s.index("    /// Whether `sq` is attacked by a piece of `by` (pseudo-legal: pins don't matter, as in chess's check rule).")
j = s.index("    fn in_check(&self, colour: bool) -> bool {")
s = s[:i] + """    /// Whether `sq` is attacked by a piece of `by` (pseudo-legal: pins don't matter, as in chess's check rule): the knights, king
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

""" + s[j:]
i = s.index("    /// A move made (no legality check), the clocks, rights, en passant square, turn and hash updated.")
j = s.index("    fn game_over(&self) -> bool {")
s = s[:i] + """    /// A move made (no legality check), the clocks, rights, en passant square, turn and hash updated (the hash kept as it goes: the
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

""" + s[j:]
rep("""        b.fullmove = parts.get(5).and_then(|x| x.parse().ok()).unwrap_or(1);
        b.rehash();
        Ok(b)""", """        b.fullmove = parts.get(5).and_then(|x| x.parse().ok()).unwrap_or(1);
        b.sync();
        b.rehash();
        Ok(b)""")
s = s.replace("""        let s = sq as usize;
        self.inner.pieces[s] = piece_type;
        self.inner.colors[s] = piece_type != 0 && color;
        self.inner.rehash();
    }""", """        let s = sq as usize;
        self.inner.pieces[s] = piece_type;
        self.inner.colors[s] = piece_type != 0 && color;
        self.inner.sync();
        self.inner.rehash();
    }""")   # (both set_squares: the pyo3 class's and the browser's)
open(p, "w", encoding="utf-8").write(s)
print("ok")
