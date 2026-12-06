//! The tool's mate search (plans.mate_in / mate_first, gameworld.searched_mate) on the board itself (cognitivechess_v3/PORT.md, rung
//! W: the world's readings in Rust, each the same answer as the Python's): an AND-OR search over the board's moves for a forced mate
//! within n of `me`'s moves — a move after which they have no move and are in check, or (n > 1) after which every reply leaves a mate
//! within n - 1. Checks first, then the move's UCI name (plans.mate_in's order); each branch stops as soon as its answer is known;
//! positions kept in a table keyed as plans' memo is (the position's hash, its side to move, me, n). The table outlives a call, as
//! plans' memo does (the world's plan memo, shared by every search of the slice: positions recur across the moves on offer); an
//! answer depends only on its key, so keeping it longer changes no answer. Let go past TABLE_MAX entries.

use crate::{file, rank, Inner, Mv, BISHOP, KNIGHT, QUEEN, ROOK};
use std::collections::HashMap;

/// the search's table: (hash, side to move, me, n) -> my move, or none
pub(crate) type Table = HashMap<(u64, bool, bool, u32), Option<Mv>>;

const TABLE_MAX: usize = 4_000_000;

thread_local! {
    static TABLE: std::cell::RefCell<Table> = std::cell::RefCell::new(Table::new());
}

/// the table let go, its memory freed (corpus_read.py, after each position)
#[allow(dead_code)]
pub(crate) fn clear_table() {
    TABLE.with(|t| *t.borrow_mut() = Table::new());
}

/// the search's table, kept across calls (let go when it grows past TABLE_MAX)
pub(crate) fn with_table<R>(f: impl FnOnce(&mut Table) -> R) -> R {
    TABLE.with(|t| {
        let mut t = t.borrow_mut();
        if t.len() > TABLE_MAX {
            t.clear();
        }
        f(&mut t)
    })
}

/// a move's UCI name as a sort key: from file, from rank, to file, to rank, promotion letter (none first: "e7e8" < "e7e8b")
fn uci_key(m: &Mv) -> [u8; 5] {
    let promo = match m.promo {
        QUEEN => b'q',
        ROOK => b'r',
        BISHOP => b'b',
        KNIGHT => b'n',
        _ => 0,
    };
    let (f, t) = (m.from as usize, m.to as usize);
    [b'a' + file(f) as u8, b'1' + rank(f) as u8, b'a' + file(t) as u8, b'1' + rank(t) as u8, promo]
}

impl Inner {
    /// plans.turned: the board with `colour` to move; the en passant square goes only when the turn changes
    pub(crate) fn to_move(&self, colour: bool) -> Inner {
        let mut b = self.clone();
        if b.turn != colour {
            b.turn = colour;
            b.ep = -1;
            b.rehash();
        }
        b
    }

    fn after(&self, m: Mv) -> Inner {
        let mut c = self.clone();
        c.apply(m);
        c
    }

    /// plans.mate_in: my first move of a forced mate within n of my moves, or None
    pub(crate) fn mate_in(&self, me: bool, n: u32, table: &mut Table) -> Option<Mv> {
        let key = (self.hash, self.turn, me, n);
        if let Some(&found) = table.get(&key) {
            return found;
        }
        let them = !me;
        let b = self.to_move(me);
        let mut afters: Vec<(bool, [u8; 5], Mv, Inner)> = b.moves().into_iter()
            .map(|m| {
                let c = b.after(m);
                (!c.in_check(them), uci_key(&m), m, c)
            })
            .collect();
        afters.sort_by(|x, y| x.0.cmp(&y.0).then_with(|| x.1.cmp(&y.1)));
        let mut found = None;
        for (_, _, m, c) in &afters {
            let rb = c.to_move(them);
            let rs = rb.moves();
            if rs.is_empty() {
                if c.in_check(them) {
                    found = Some(*m);
                    break;
                }
                continue;   // (stalemate: a draw, no mate)
            }
            if n > 1 && rs.iter().all(|&r| rb.after(r).mate_in(me, n - 1, table).is_some()) {
                found = Some(*m);
                break;
            }
        }
        table.insert(key, found);
        found
    }

    /// plans.mate_first: the shortest forced mate within n (mate_in, deepening 1..n): (my first move, in how many), or None
    pub(crate) fn mate_first(&self, me: bool, n: u32, table: &mut Table) -> Option<(Mv, u32)> {
        (1..=n).find_map(|k| self.mate_in(me, k, table).map(|m| (m, k)))
    }

    /// gameworld.searched_mate's search, this board the opponent to move after my move: every reply of theirs leaves a mate within n
    /// of my moves -> in how many of my moves, counting the one just made (the slowest reply's mate, + 1), or None
    pub(crate) fn mate_after_every_reply(&self, me: bool, n: u32, table: &mut Table) -> Option<u32> {
        let rb = self.to_move(!me);
        let replies = rb.moves();
        if replies.is_empty() {
            return None;
        }
        let mut worst = 0;
        for r in replies {
            let (_, k) = rb.after(r).mate_first(me, n, table)?;
            worst = worst.max(k);
        }
        Some(worst + 1)
    }
}
