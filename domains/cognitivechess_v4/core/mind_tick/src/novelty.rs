//! Mind.novelty: 1 minus the highest Jaccard similarity of a molecule's signature ((tags - {id}) | sites | parts) to any other
//! configuration's (the pool's and the boxes' out of it), over an index built once per tick at its first use (as Python's _sig_t).
//!
//! The index is the signature x element incidence matrix kept as postings (element -> the entries holding it). A question's
//! intersections with every other entry come out of one pass over its elements' postings (a count per entry touched), so Jaccard is
//! inter / (|a| + |b| - inter) with no set built. Identical signatures are counted by a canonical signature id (Python's _sig_n).

use crate::ids::FxMap;

#[derive(Default)]
pub struct Novelty {
    pub t: i64,
    built: bool,
    entry_of: FxMap<u32, u32>,      // id -> entry (Python's _sigs keys)
    entry_sig: Vec<u32>,            // entry -> its signature id
    sigs: Vec<Vec<u32>>,            // signature id -> its elements, sorted
    sig_id: FxMap<Vec<u32>, u32>,   // canonical
    sig_n: Vec<u32>,                // signature id -> entries holding it
    postings: FxMap<u32, Vec<u32>>, // element -> entries
    n_empty: u32,                   // entries with an empty signature
    count: Vec<u32>,                // per entry: the intersection being counted (kept zero between questions)
    touched: Vec<u32>,
}

/// (tags - {id}) | sites | parts, sorted, without repeats
pub fn signature(id: u32, tags: &[u32], sites: &[u32], parts: &[u32]) -> Vec<u32> {
    let mut v: Vec<u32> = tags.iter().copied().filter(|&t| t != id).chain(sites.iter().copied()).chain(parts.iter().copied()).collect();
    v.sort_unstable();
    v.dedup();
    v
}

impl Novelty {
    pub fn is_built_for(&self, t: i64) -> bool {
        self.built && self.t == t
    }

    /// a new index for tick t; then add() each configuration
    pub fn start(&mut self, t: i64) {
        *self = Novelty { t, built: true, ..Default::default() };
    }

    /// one configuration (Python: _sigs[id] = sig; _sig_n[sig] += 1; _by_elem[e].add(id)). The index is made of the pool and the boxes
    /// out of it, so an id comes once; -> false if it came again.
    pub fn add(&mut self, id: u32, sig: Vec<u32>) -> bool {
        if self.entry_of.contains_key(&id) {
            return false;
        }
        let s = match self.sig_id.get(&sig) {
            Some(&s) => s,
            None => {
                let s = self.sigs.len() as u32;
                self.sig_id.insert(sig.clone(), s);
                self.sigs.push(sig);
                self.sig_n.push(0);
                s
            }
        };
        self.sig_n[s as usize] += 1;
        if self.sigs[s as usize].is_empty() {
            self.n_empty += 1;
        }
        let e = self.entry_sig.len() as u32;
        self.entry_of.insert(id, e);
        self.entry_sig.push(s);
        self.count.push(0);
        for &x in &self.sigs[s as usize] {
            self.postings.entry(x).or_default().push(e);
        }
        true
    }

    /// Mind.novelty(m), m's id and (if it isn't in the index) its signature now
    pub fn novelty(&mut self, id: u32, own: impl FnOnce() -> Vec<u32>) -> f64 {
        let me = self.entry_of.get(&id).copied();
        let stored = me.map(|e| self.entry_sig[e as usize]);
        let sig: Vec<u32> = match stored {
            Some(s) => self.sigs[s as usize].clone(),
            None => own(),
        };
        let others = self.entry_sig.len() as i64 - me.is_some() as i64;
        if others == 0 {
            return 1.0;
        }
        if sig.is_empty() {
            let mine_empty = stored.is_some_and(|s| self.sigs[s as usize].is_empty()) as u32;
            return if self.n_empty - mine_empty > 0 { 0.0 } else { 1.0 };
        }
        let n_same = self.sig_id.get(&sig).map_or(0, |&s| self.sig_n[s as usize]);
        let mine_same = stored.is_some_and(|s| self.sigs[s as usize] == sig) as u32;
        if n_same - mine_same > 0 {
            return 0.0;
        }
        for x in &sig {
            if let Some(p) = self.postings.get(x) {
                for &e in p {
                    if Some(e) == me {
                        continue;
                    }
                    if self.count[e as usize] == 0 {
                        self.touched.push(e);
                    }
                    self.count[e as usize] += 1;
                }
            }
        }
        let a = sig.len();
        let mut best = 0.0f64;
        for &e in &self.touched {
            let inter = self.count[e as usize] as usize;
            let b = self.sigs[self.entry_sig[e as usize] as usize].len();
            let j = inter as f64 / (a + b - inter) as f64;
            if j > best {
                best = j;
            }
            self.count[e as usize] = 0;
        }
        self.touched.clear();
        1.0 - best
    }
}
