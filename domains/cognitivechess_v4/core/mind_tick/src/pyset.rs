//! CPython 3.11's set table, simulated (R6 stage 3): which order a Python set built by a sequence of adds, or by set_merge (union /
//! update with another set), iterates in — so the core can give a set the exact order Python's would have without making the
//! intermediate Python sets. Keys are the caller's ids (equal keys equal ids), each with its Python hash. Only adds and merges, no
//! deletions (no dummies: the sets simulated are made and read, never shrunk). Checked against CPython (test_pyset.py).
//!
//! setobject.c: set_add_entry (linear probes, then perturbation), set_table_resize (to the smallest power of two above minused,
//! old entries reinserted in table order by set_insert_clean), set_merge (one resize up front; into an empty table of the same size a
//! straight copy, into an empty table clean inserts in the other's table order, else adds in the other's table order).

const MINSIZE: usize = 8;
const LINEAR_PROBES: usize = 9;
const PERTURB_SHIFT: u32 = 5;

#[derive(Clone)]
pub(crate) struct SetSim {
    table: Vec<(i64, u32)>, // (hash, key + 1); key 0: empty
    fill: usize,
    used: usize,
}

impl Default for SetSim {
    fn default() -> Self {
        SetSim { table: vec![(0, 0); MINSIZE], fill: 0, used: 0 }
    }
}

impl SetSim {
    #[inline]
    fn mask(&self) -> usize {
        self.table.len() - 1
    }
    pub(crate) fn len(&self) -> usize {
        self.used
    }
    /// the keys in iteration order (table order)
    pub(crate) fn iter(&self) -> impl Iterator<Item = (i64, u32)> + '_ {
        self.table.iter().filter(|e| e.1 != 0).map(|&(h, k)| (h, k - 1))
    }

    fn insert_clean(table: &mut [(i64, u32)], hash: i64, key1: u32) {
        let mask = table.len() - 1;
        let mut perturb = hash as u64 as usize;
        let mut i = (hash as u64 as usize) & mask;
        loop {
            if table[i].1 == 0 {
                table[i] = (hash, key1);
                return;
            }
            if i + LINEAR_PROBES <= mask {
                for j in 1..=LINEAR_PROBES {
                    if table[i + j].1 == 0 {
                        table[i + j] = (hash, key1);
                        return;
                    }
                }
            }
            perturb >>= PERTURB_SHIFT;
            i = (i.wrapping_mul(5).wrapping_add(1).wrapping_add(perturb)) & mask;
        }
    }

    fn resize(&mut self, minused: usize) {
        let mut newsize = MINSIZE;
        while newsize <= minused {
            newsize <<= 1;
        }
        let old = std::mem::replace(&mut self.table, vec![(0, 0); newsize]);
        for (h, k) in old {
            if k != 0 {
                Self::insert_clean(&mut self.table, h, k);
            }
        }
        self.fill = self.used;
    }

    /// set.add(key)
    pub(crate) fn add(&mut self, hash: i64, key: u32) {
        let key1 = key + 1;
        let mask = self.mask();
        let mut i = (hash as u64 as usize) & mask;
        let mut perturb = hash as u64 as usize;
        loop {
            let probes = if i + LINEAR_PROBES <= mask { LINEAR_PROBES } else { 0 };
            for j in 0..=probes {
                let e = self.table[i + j];
                if e.1 == 0 {
                    self.table[i + j] = (hash, key1);
                    self.fill += 1;
                    self.used += 1;
                    if self.fill * 5 >= mask * 3 {
                        self.resize(if self.used > 50000 { self.used * 2 } else { self.used * 4 });
                    }
                    return;
                }
                if e.0 == hash && e.1 == key1 {
                    return;   // (found: equal keys are equal ids)
                }
            }
            perturb >>= PERTURB_SHIFT;
            i = (i.wrapping_mul(5).wrapping_add(1).wrapping_add(perturb)) & mask;
        }
    }

    /// self |= other (set_merge)
    pub(crate) fn merge(&mut self, other: &SetSim) {
        if other.used == 0 {
            return;
        }
        if (self.fill + other.used) * 5 >= self.mask() * 3 {
            self.resize((self.used + other.used) * 2);
        }
        if self.fill == 0 && self.mask() == other.mask() && other.fill == other.used {
            self.table.clone_from(&other.table);
            self.fill = other.fill;
            self.used = other.used;
            return;
        }
        if self.fill == 0 {
            self.fill = other.used;
            self.used = other.used;
            for &(h, k) in &other.table {
                if k != 0 {
                    Self::insert_clean(&mut self.table, h, k);
                }
            }
            return;
        }
        for &(h, k) in &other.table {
            if k != 0 {
                self.add(h, k - 1);
            }
        }
    }
}

/// for the check (test_pyset.py): each sequence of (hash, key) added into a set of its own -> each set's keys in iteration order, and
/// the order of set().union(*those sets)
#[cfg(not(test))]
#[pyo3::pyfunction]
pub(crate) fn pyset_sim(seqs: Vec<Vec<(i64, u32)>>) -> (Vec<Vec<u32>>, Vec<u32>) {
    let sets: Vec<SetSim> = seqs.iter().map(|s| {
        let mut x = SetSim::default();
        for &(h, k) in s {
            x.add(h, k);
        }
        x
    }).collect();
    let mut u = SetSim::default();
    for s in &sets {
        u.merge(s);
    }
    (sets.iter().map(|s| s.iter().map(|x| x.1).collect()).collect(), u.iter().map(|x| x.1).collect())
}
