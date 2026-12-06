//! The SOV's raw records as sparse matrices, owned here: record keys (ids after Understanding.qk) get a dense index; arrivals are a
//! vector over it, follows and together sparse rows sorted by column (CSR rows), the touched pairs a set with partner lists. Kept by
//! observe() exactly as Understanding.observe writes them.
//!
//! evidence() asks one thing of a pair of record keys again and again: does the count pass n >= 2, n / m >= 0.6, n / m >= 2 o / ticks
//! for the right m and o. So, for this (records version, tick), a row's passing columns are worked out once, when the row is first
//! asked about (a tournament asks about a few hundred of the thousands of rows), and kept sorted: each question after is a binary
//! search.

use crate::ids::{pair, FxMap, FxSet, Ids, NONE, PRIOR};
use std::cell::RefCell;

/// one sparse row: (column, count), sorted by column
type Row = Vec<(u32, i64)>;

fn bump(row: &mut Row, col: u32) -> i64 {
    match row.binary_search_by_key(&col, |e| e.0) {
        Ok(i) => {
            row[i].1 += 1;
            row[i].1
        }
        Err(i) => {
            row.insert(i, (col, 1));
            1
        }
    }
}

/// which counts pass, for one (records version, tick): per row, the passing columns (sorted), worked out on first ask
#[derive(Default, Clone)]
struct Pass {
    version: u64,
    t: i64,
    fwd: Vec<Option<Vec<u32>>>, // follows[s][d] read against s's arrivals: causes (s, d)
    pf: Vec<Option<Vec<u32>>>,  // follows[c][k] read against k's arrivals (predecessor evidence)
    pt: Vec<Option<Vec<u32>>>,  // together[c][k] read against k's arrivals (predecessor evidence)
}

#[derive(Clone, Copy)]
enum Test {
    Fwd,
    Pf,
    Pt,
}

#[derive(Default, Clone)]
pub struct Records {
    rix: FxMap<u32, u32>, // record key -> index
    keys: Vec<u32>,       // index -> record key
    arrivals: Vec<i64>,
    follows: Vec<Row>,
    together: Vec<Row>,
    touched: FxSet<u64>,
    touched_by: FxMap<u32, Vec<u32>>,
    last: Vec<u32>, // indices of the record keys perceived the tick before
    predecessor: bool,
    version: u64,
    pass: RefCell<Pass>,
}

/// One end of a relatedness question, worked out once per tournament: its concept (concept_of or the base), that concept's record
/// key, the record indices of its readings' keys (itself, then a split's halves; NONE: no record) and of its own key.
#[derive(Clone, Copy)]
pub struct Side {
    id: u32,
    concept: u32, // concept_of(id) (NONE)
    co: u32,      // concept_of(id) or id.split("|")[0]
    qco: u32,     // qk(co)
    rd: [u32; 3], // record index of qk(reading), NONE where none
    q: u32,       // record index of qk(id)
}

/// A relation evidence reports
#[derive(Clone, Copy, PartialEq, Debug)]
pub enum Ev {
    Co,
    Causes,
    CausedBy,
    Role,
}
impl Ev {
    pub fn name(self) -> &'static str {
        match self { Ev::Co => "co_occurs", Ev::Causes => "causes", Ev::CausedBy => "caused_by", Ev::Role => "role" }
    }
}

/// One item of Understanding.evidence: the relation, its strength, and whether Python's strength is a count (an int) or a float
#[derive(Clone, Copy, Debug)]
pub struct EvItem {
    pub rel: Ev,
    pub strength: f64,
    pub count: bool,
}

/// What evidence() reads besides the records, per tick: the pair records exp[0], the meta layer's splits, the pool's parts.
pub struct Situation<'a> {
    pub exp0: &'a FxMap<u64, [f64; 3]>,
    pub has_part: &'a dyn Fn(u32, u32) -> bool, // (k, c): pool[k] holds c as a part
    pub no_quick_no: bool,
}

#[inline]
fn passes(n: i64, m: i64, other: i64, ticks: i64) -> bool {
    // n >= 2 and m and n / m >= 0.6 and n / m >= 2 * other / ticks  (Python's true divisions; exact ints well under 2**53)
    if n < 2 || m == 0 {
        return false;
    }
    let r = n as f64 / m as f64;
    r >= 0.6 && r >= (2 * other) as f64 / ticks as f64
}

impl Records {
    pub fn new(predecessor: bool) -> Self {
        Records { predecessor, ..Default::default() }
    }

    fn ix(&mut self, key: u32) -> u32 {
        if let Some(&i) = self.rix.get(&key) {
            return i;
        }
        let i = self.arrivals.len() as u32;
        self.rix.insert(key, i);
        self.keys.push(key);
        self.arrivals.push(0);
        self.follows.push(vec![]);
        self.together.push(vec![]);
        i
    }

    pub fn load_arrival(&mut self, key: u32, n: i64) {
        let i = self.ix(key);
        self.arrivals[i as usize] = n;
    }
    pub fn load_row(&mut self, together: bool, a: u32, cols: &[(u32, i64)]) {
        let i = self.ix(a) as usize;
        let mut row: Row = cols.iter().map(|&(b, x)| (self.ix(b), x)).collect();
        row.sort_unstable_by_key(|e| e.0);
        if together { self.together[i] = row } else { self.follows[i] = row }
    }
    pub fn load_touched(&mut self, a: u32, b: u32) {
        if self.touched.insert(pair(a, b)) {
            self.touched_by.entry(a).or_default().push(b);
            self.touched_by.entry(b).or_default().push(a);
        }
    }
    pub fn load_last(&mut self, last: &[u32]) {
        self.last = last.iter().map(|&k| self.ix(k)).collect();
    }

    /// Understanding.touch: the pair of concepts (of kinds) now has a record that can count as evidence
    pub fn touch(&mut self, ids: &mut Ids, a: u32, b: u32) {
        let (ca, cb) = (ids.co_or_base(a), ids.co_or_base(b));
        let (ca, cb) = (ids.qk(ca), ids.qk(cb));
        if ca != cb {
            self.load_touched(ca, cb);
        }
    }

    /// Understanding.observe's writes, for what was perceived this tick (`now`: und.last after it, record keys).
    pub fn observe(&mut self, ids: &mut Ids, now: &[u32]) {
        let ni: Vec<u32> = now.iter().map(|&k| self.ix(k)).collect();
        for &i in &ni {
            self.arrivals[i as usize] += 1;
        }
        let mut reach = vec![];
        for &a in &std::mem::take(&mut self.last) {
            for &b in &ni {
                if bump(&mut self.follows[a as usize], b) >= 2 {
                    reach.push((a, b));
                }
            }
        }
        if self.predecessor {
            for &a in &ni {
                for &b in &ni {
                    if b != a && bump(&mut self.together[a as usize], b) >= 2 {
                        reach.push((a, b));
                    }
                }
            }
        }
        for (a, b) in reach {
            self.touch(ids, self.keys[a as usize], self.keys[b as usize]);
        }
        self.last = ni;
        self.version += 1;
    }

    /// what passes is read for these records at tick t: rows worked out for other records or another tick let go
    pub fn ensure_pass(&mut self, t: i64) {
        let n = self.arrivals.len();
        let p = self.pass.get_mut();
        if p.version == self.version && p.t == t && p.fwd.len() == n {
            return;
        }
        *p = Pass { version: self.version, t, fwd: vec![None; n], pf: vec![None; n], pt: vec![None; n] };
    }

    /// does row `r`'s count at column `c` pass `test` (the row worked out on first ask)
    fn passes_at(&self, test: Test, r: u32, c: u32) -> bool {
        let mut p = self.pass.borrow_mut();
        let ticks = p.t.max(1);
        let row = match test { Test::Fwd => &mut p.fwd, Test::Pf => &mut p.pf, Test::Pt => &mut p.pt };
        let cols = row[r as usize].get_or_insert_with(|| {
            let a = &self.arrivals;
            let src = match test { Test::Pt => &self.together[r as usize], _ => &self.follows[r as usize] };
            let s = r as usize;
            src.iter().filter(|&&(d, x)| match test {
                Test::Fwd => passes(x, a[s], a[d as usize], ticks),
                _ => passes(x, a[d as usize], a[s], ticks),
            }).map(|&(d, _)| d).collect()
        });
        cols.binary_search(&c).is_ok()
    }

    pub fn partners(&self, x: u32) -> &[u32] {
        self.touched_by.get(&x).map(|v| v.as_slice()).unwrap_or(&[])
    }

    /// an id's side, for these records and splits
    pub fn side(&self, ids: &mut Ids, splits: &FxMap<u32, (u32, u32)>, x: u32) -> Side {
        let co = ids.co_or_base(x);
        let qco = ids.qk(co);
        let mut rx = |y: u32| { let q = ids.qk(y); self.rix.get(&q).copied().unwrap_or(NONE) };
        let rd = match splits.get(&x) {
            Some(&(y, n)) => [rx(x), rx(y), rx(n)],
            None => [rx(x), NONE, NONE],
        };
        Side { id: x, concept: ids.concept(x), co, qco, rd, q: rd[0] }
    }

    /// Understanding.related(c, k) from the two sides (Understanding.evidence's tests, in its order, as far as any one holds)
    pub fn related_sides(&self, sit: &Situation, c: &Side, k: &Side) -> bool {
        if k.id == c.id || (k.concept != NONE && k.concept == c.id) {
            return true;
        }
        let co_pair = || sit.exp0.get(&pair(c.id, k.id)).is_some_and(|a| ((0.0 + a[0]) + a[1]) + a[2] - ((PRIOR[0] + PRIOR[1]) + PRIOR[2]) >= 2.0);
        if c.co != k.co && c.qco == k.qco {
            return co_pair(); // two options of one kind: no raw record between them
        }
        if c.qco != k.qco && !sit.no_quick_no && !self.touched.contains(&pair(c.qco, k.qco)) {
            return (sit.has_part)(k.id, c.id);
        }
        if co_pair() {
            return true;
        }
        for (s, d) in [(c, k), (k, c)] {
            for &si in s.rd.iter().filter(|&&i| i != NONE) {
                for &di in d.rd.iter().filter(|&&i| i != NONE) {
                    if self.passes_at(Test::Fwd, si, di) {
                        return true;
                    }
                }
            }
        }
        if self.predecessor && c.q != NONE && k.q != NONE && (self.passes_at(Test::Pt, c.q, k.q) || self.passes_at(Test::Pf, c.q, k.q)) {
            return true;
        }
        (sit.has_part)(k.id, c.id)
    }

    /// a row's count at a column (follows, or together)
    fn count(&self, together: bool, r: u32, c: u32) -> i64 {
        let row = if together { &self.together[r as usize] } else { &self.follows[r as usize] };
        row.binary_search_by_key(&c, |e| e.0).map_or(0, |i| row[i].1)
    }

    /// Understanding.evidence(c, k): every relation the records support, with its strength, in evidence's order (Params.kind_counts;
    /// held_evidence off: R3 asserts it)
    pub fn evidence_full(&self, sit: &Situation, c: &Side, k: &Side) -> Vec<EvItem> {
        let co = sit.exp0.get(&pair(c.id, k.id)).map(|a| ((0.0 + a[0]) + a[1]) + a[2] - ((PRIOR[0] + PRIOR[1]) + PRIOR[2])).filter(|&s| s >= 2.0);
        let co_item = |s: f64| EvItem { rel: Ev::Co, strength: s, count: false };
        if c.co != k.co && c.qco == k.qco {
            return co.map(co_item).into_iter().collect(); // two options of one kind: no raw record between them
        }
        if c.qco != k.qco && !sit.no_quick_no && !self.touched.contains(&pair(c.qco, k.qco)) && !(sit.has_part)(k.id, c.id) {
            return vec![];
        }
        let mut ev: Vec<EvItem> = co.map(co_item).into_iter().collect();
        for (rel, s, d) in [(Ev::Causes, c, k), (Ev::CausedBy, k, c)] {
            let mut best = 0i64;
            for &si in s.rd.iter().filter(|&&i| i != NONE) {
                for &di in d.rd.iter().filter(|&&i| i != NONE) {
                    if self.passes_at(Test::Fwd, si, di) {
                        best = best.max(self.count(false, si, di));
                    }
                }
            }
            if best > 0 {
                ev.push(EvItem { rel, strength: best as f64, count: true });
            }
        }
        if self.predecessor && c.q != NONE && k.q != NONE {
            for (rel, test, together) in [(Ev::Co, Test::Pt, true), (Ev::Causes, Test::Pf, false)] {
                if self.passes_at(test, c.q, k.q) && !ev.iter().any(|x| x.rel == rel) {
                    ev.push(EvItem { rel, strength: self.count(together, c.q, k.q) as f64, count: true });
                }
            }
        }
        if (sit.has_part)(k.id, c.id) {
            ev.push(EvItem { rel: Ev::Role, strength: 1.0, count: false });
        }
        ev
    }

    /// The records as Python keeps them, for the check: (arrivals, follows, together as (a, b, n), touched pairs)
    #[allow(clippy::type_complexity)]
    pub fn dump(&self) -> (Vec<(u32, i64)>, Vec<(u32, u32, i64)>, Vec<(u32, u32, i64)>, Vec<(u32, u32)>) {
        let arr = self.keys.iter().enumerate().filter(|&(i, _)| self.arrivals[i] > 0).map(|(i, &k)| (k, self.arrivals[i])).collect();
        let rows = |m: &Vec<Row>| -> Vec<(u32, u32, i64)> {
            m.iter().enumerate().flat_map(|(i, row)| row.iter().map(move |&(d, n)| (self.keys[i], self.keys[d as usize], n))).collect()
        };
        let tch = self.touched.iter().map(|&p| ((p >> 32) as u32, p as u32)).collect();
        (arr, rows(&self.follows), rows(&self.together), tch)
    }

    /// Understanding.evidence(c, k)'s kinds, as far as retraction reads them: [causes, caused_by, co_occurs] (its tests, in its order;
    /// a part's role, which needs no record, only lets the tests run)
    pub fn evidence_kinds(&self, sit: &Situation, c: &Side, k: &Side) -> [bool; 3] {
        let co_pair = || sit.exp0.get(&pair(c.id, k.id)).is_some_and(|a| ((0.0 + a[0]) + a[1]) + a[2] - ((PRIOR[0] + PRIOR[1]) + PRIOR[2]) >= 2.0);
        if c.co != k.co && c.qco == k.qco {
            return [false, false, co_pair()]; // two options of one kind: no raw record between them
        }
        if c.qco != k.qco && !sit.no_quick_no && !self.touched.contains(&pair(c.qco, k.qco)) && !(sit.has_part)(k.id, c.id) {
            return [false; 3];
        }
        let mut out = [false, false, co_pair()];
        for (ix, s, d) in [(0, c, k), (1, k, c)] {
            'found: for &si in s.rd.iter().filter(|&&i| i != NONE) {
                for &di in d.rd.iter().filter(|&&i| i != NONE) {
                    if self.passes_at(Test::Fwd, si, di) {
                        out[ix] = true;
                        break 'found;
                    }
                }
            }
        }
        if self.predecessor && c.q != NONE && k.q != NONE {
            out[2] |= self.passes_at(Test::Pt, c.q, k.q);
            out[0] |= self.passes_at(Test::Pf, c.q, k.q);
        }
        out
    }

    /// (record keys, arrivals with a count, follows entries, together entries, touched pairs)
    pub fn sizes(&self) -> (usize, usize, usize, usize) {
        (self.arrivals.iter().filter(|&&x| x > 0).count(), self.follows.iter().map(|r| r.len()).sum(),
         self.together.iter().map(|r| r.len()).sum(), self.touched.len())
    }
}
