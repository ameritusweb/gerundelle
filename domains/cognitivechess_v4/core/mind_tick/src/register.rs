//! The register (Understanding.rel) owned by the core (R6, stage 1): concept -> {(relation, other): [lived, told, worked]}.
//!
//! Python's dicts and lists, kept as the core's: the concepts in the register's order, each row's (relation, other) columns in its
//! order (a sparse matrix whose rows and columns keep Python's insertion order: OrdMap), each cell a record of three floats. Rows and
//! cells live in slabs and are never freed, so a row popped from the register (dormancy: it goes to und.dormant_rel) or a cell
//! held by Python after its row let it go is still the same object to whoever holds it, as Python's dict and list would be.
//! Python reads and writes it through views (views.rs).

use crate::*;

/// Python's dict: keys in insertion order, a deleted key's slot left empty (the rest keep their order), a key set again kept where
/// it stands; compacted (order kept) when half its slots are empty.
#[derive(Clone)]
pub(crate) struct OrdMap<K, V> {
    slots: Vec<Option<(K, V)>>,
    index: FxMap<K, u32>,
}

impl<K, V> Default for OrdMap<K, V> {
    fn default() -> Self {
        OrdMap { slots: vec![], index: FxMap::default() }
    }
}

impl<K: Copy + Eq + std::hash::Hash, V> OrdMap<K, V> {
    pub(crate) fn len(&self) -> usize {
        self.index.len()
    }
    pub(crate) fn get(&self, k: &K) -> Option<&V> {
        self.index.get(k).map(|&i| &self.slots[i as usize].as_ref().expect("an indexed slot").1)
    }
    pub(crate) fn contains(&self, k: &K) -> bool {
        self.index.contains_key(k)
    }
    /// d[k] = v: where k stands if it is there, else at the end. -> the value it replaced
    pub(crate) fn insert(&mut self, k: K, v: V) -> Option<V> {
        if let Some(&i) = self.index.get(&k) {
            return Some(std::mem::replace(&mut self.slots[i as usize].as_mut().expect("an indexed slot").1, v));
        }
        self.index.insert(k, self.slots.len() as u32);
        self.slots.push(Some((k, v)));
        None
    }
    /// d.pop(k)
    pub(crate) fn remove(&mut self, k: &K) -> Option<V> {
        let i = self.index.remove(k)?;
        let (_, v) = self.slots[i as usize].take().expect("an indexed slot");
        if self.slots.len() >= 16 && self.index.len() * 2 < self.slots.len() {
            self.slots.retain(Option::is_some);
            for (j, s) in self.slots.iter().enumerate() {
                self.index.insert(s.as_ref().expect("kept").0, j as u32);
            }
        }
        Some(v)
    }
    pub(crate) fn iter(&self) -> impl Iterator<Item = (K, &V)> + '_ {
        self.slots.iter().flatten().map(|(k, v)| (*k, v))
    }
    pub(crate) fn keys(&self) -> impl Iterator<Item = K> + '_ {
        self.slots.iter().flatten().map(|(k, _)| *k)
    }
}

/// a row: (relation, other) -> its cell, in the row's order; the concept it stands under in the register (NONE: popped, held only by
/// Python); its generation, raised by every write to it (what is derived from a row stands while its generation does: R7's seed)
#[derive(Clone)]
pub(crate) struct Row {
    pub(crate) map: OrdMap<(u32, u32), u32>,
    pub(crate) under: u32,
    pub(crate) gen: u32,
}

/// a cell: [lived, told, worked]; the row it stands in (NONE: let go by its row, held only by Python)
#[derive(Clone)]
pub(crate) struct Cell {
    pub(crate) v: [f64; 3],
    pub(crate) row: u32,
}

#[derive(Default, Clone)]
pub(crate) struct Register {
    pub(crate) top: OrdMap<u32, u32>, // concept -> its row
    pub(crate) rows: Vec<Row>,
    pub(crate) cells: Vec<Cell>,
}

impl Register {
    /// und.rel.get(c)'s row
    #[inline]
    pub(crate) fn row_of(&self, c: u32) -> Option<u32> {
        self.top.get(&c).copied()
    }
    #[inline]
    pub(crate) fn has(&self, c: u32) -> bool {
        self.top.contains(&c)
    }
    /// the concepts in the register's order
    pub(crate) fn concepts(&self) -> impl Iterator<Item = u32> + '_ {
        self.top.keys()
    }
    /// a row's cells in its order: (relation, other, [lived, told, worked])
    pub(crate) fn row_rels(&self, row: u32) -> impl Iterator<Item = (u32, u32, [f64; 3])> + '_ {
        self.rows[row as usize].map.iter().map(move |((r, o), &x)| (r, o, self.cells[x as usize].v))
    }
    /// und.rel.get(c, {}).items(), as (relation, other, record)
    pub(crate) fn rels(&self, c: u32) -> impl Iterator<Item = (u32, u32, [f64; 3])> + '_ {
        self.row_of(c).into_iter().flat_map(move |row| self.row_rels(row))
    }
    /// und.rel.get(c, {}).get((r, o))
    pub(crate) fn get(&self, c: u32, r: u32, o: u32) -> Option<[f64; 3]> {
        let row = self.row_of(c)?;
        self.rows[row as usize].map.get(&(r, o)).map(|&x| self.cells[x as usize].v)
    }
    /// a new row, under nothing yet
    pub(crate) fn new_row(&mut self) -> u32 {
        self.rows.push(Row { map: OrdMap::default(), under: NONE, gen: 0 });
        (self.rows.len() - 1) as u32
    }
    /// a new cell, in no row yet
    pub(crate) fn new_cell(&mut self, v: [f64; 3]) -> u32 {
        self.cells.push(Cell { v, row: NONE });
        (self.cells.len() - 1) as u32
    }
    /// und.rel[c] = row. A row standing under another concept would be one dict under two keys: refused (the core's rows have one
    /// place; Python's never share one either — checked at load).
    pub(crate) fn set_row(&mut self, c: u32, row: u32) -> Result<(), String> {
        let under = self.rows[row as usize].under;
        if under != NONE && under != c {
            return Err("a row of the register set under a second concept".into());
        }
        if let Some(old) = self.top.insert(c, row) {
            if old != row {
                self.rows[old as usize].under = NONE;
            }
        }
        self.rows[row as usize].under = c;
        Ok(())
    }
    /// und.rel.pop(c) -> its row (still the same object to whoever holds it)
    pub(crate) fn pop_row(&mut self, c: u32) -> Option<u32> {
        let row = self.top.remove(&c)?;
        self.rows[row as usize].under = NONE;
        Some(row)
    }
    /// row[(r, o)] = cell (one place only, as set_row)
    pub(crate) fn set_cell(&mut self, row: u32, key: (u32, u32), cell: u32) -> Result<(), String> {
        let at = self.cells[cell as usize].row;
        if at != NONE && (at != row || self.rows[row as usize].map.get(&key) != Some(&cell)) {
            return Err("a record of the register set in a second place".into());
        }
        if let Some(old) = self.rows[row as usize].map.insert(key, cell) {
            if old != cell {
                self.cells[old as usize].row = NONE;
            }
        }
        self.cells[cell as usize].row = row;
        self.rows[row as usize].gen += 1;
        Ok(())
    }
    /// row.pop((r, o)) -> its cell
    pub(crate) fn pop_cell(&mut self, row: u32, key: (u32, u32)) -> Option<u32> {
        let cell = self.rows[row as usize].map.remove(&key)?;
        self.cells[cell as usize].row = NONE;
        self.rows[row as usize].gen += 1;
        Some(cell)
    }
    /// record[i] = x
    pub(crate) fn write(&mut self, cell: u32, i: usize, x: f64) {
        self.cells[cell as usize].v[i] = x;
        let row = self.cells[cell as usize].row;
        if row != NONE {
            self.rows[row as usize].gen += 1;
        }
    }
    /// a row's generation
    pub(crate) fn gen(&self, row: u32) -> u32 {
        self.rows[row as usize].gen
    }
}
