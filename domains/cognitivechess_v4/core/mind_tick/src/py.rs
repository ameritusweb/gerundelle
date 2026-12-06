//! Reading the Python mind: attributes, flags, id lists, a molecule's lists (kept by the identity of the objects they were read
//! from), a concept's relations.

use crate::*;
use pyo3::prelude::*;
use pyo3::exceptions::PyValueError;

pub(crate) fn get<'py, T: FromPyObject<'py>>(o: &Bound<'py, PyAny>, k: &str) -> PyResult<T> {
    o.getattr(k)?.extract::<T>()
}

pub(crate) fn flag(o: &Bound<'_, PyAny>, k: &str) -> PyResult<bool> {
    o.getattr(k)?.is_truthy()
}

pub(crate) fn fail(msg: String) -> PyErr {
    PyValueError::new_err(msg)
}

/// A molecule's lists as last read, with the objects they were read from (held, so identity means unchanged: tags, sites and parts
/// are immutable tuples / frozensets that the Python replaces, never edits; a copy by replace shares them, and so the lists).
pub(crate) struct MolLists {
    pub(crate) tags_o: Py<PyAny>,
    pub(crate) sites_o: Py<PyAny>,
    pub(crate) parts_o: Py<PyAny>,
    pub(crate) bond_o: Py<PyAny>,
    pub(crate) tags: Vec<u32>,
    pub(crate) tags_sorted: Vec<u32>,
    pub(crate) sites: Vec<u32>,
    pub(crate) parts: Vec<u32>,
    pub(crate) bond: Option<(u32, u32)>,
}

impl MolLists {
    #[inline]
    pub(crate) fn has_tag(&self, t: u32) -> bool {
        self.tags_sorted.binary_search(&t).is_ok()
    }
}

pub(crate) type Rels = Vec<(u32, u32, [f64; 3])>; // und.rel[c] in its order: (relation, other, [lived, told, worked])

pub(crate) fn tri(v: &Bound<'_, PyAny>) -> PyResult<[f64; 3]> {
    let l: Vec<f64> = v.extract()?;
    if l.len() != 3 {
        return Err(fail("a record of 3 counts expected".into()));
    }
    Ok([l[0], l[1], l[2]])
}

/// The core's molecule cache: each molecule id's lists (MolLists), and the molecule table's slot -> (its record's version, the id)
#[derive(Default)]
pub(crate) struct Mols {
    by_id: FxMap<u32, MolLists>,
    by_slot: FxMap<u32, (u64, u32)>,
}

impl std::ops::Index<&u32> for Mols {
    type Output = MolLists;
    fn index(&self, id: &u32) -> &MolLists {
        &self.by_id[id]
    }
}

/// A molecule's id, its lists kept current in `mols` (re-read only when one of its list objects is not the one read before), from
/// its record in the molecule table (mols.rs): no attribute of the molecule read.
pub(crate) fn mol_lists(ids: &mut Ids, mols: &mut Mols, o: &Bound<'_, PyAny>) -> PyResult<u32> {
    Ok(mol_read(ids, mols, o)?.0)
}

/// mol_lists, with the molecule's act and strength (the record's)
pub(crate) fn mol_read(ids: &mut Ids, mols: &mut Mols, o: &Bound<'_, PyAny>) -> PyResult<(u32, f64, f64)> {
    let py = o.py();
    let t = mols::table(py).ok_or_else(|| fail("the molecule table is not installed (mind_core.install)".into()))?;
    let (s, ver, id_o, to, so, po, bo, act, strength) = {
        let mut t = t.try_borrow_mut().map_err(|_| fail("the molecule table is in use".into()))?;
        let s = t.slot(o)?;
        let r = t.rec(s);
        (s, r.ver, r.id.clone_ref(py), r.tags.clone_ref(py), r.sites.clone_ref(py), r.parts.clone_ref(py), r.bond.clone_ref(py),
         r.act.f(py)?, r.strength.f(py)?)
    };
    let id = match mols.by_slot.get(&s) {
        Some(&(v, id)) if v == ver => id,
        _ => {
            let id = ids.id(id_o.bind(py).extract::<&str>()?);
            mols.by_slot.insert(s, (ver, id));
            id
        }
    };
    let (to, so, po, bo) = (to.into_bound(py), so.into_bound(py), po.into_bound(py), bo.into_bound(py));
    let fresh = match mols.by_id.get(&id) {
        Some(k) => !(to.is(&k.tags_o) && so.is(&k.sites_o) && po.is(&k.parts_o) && bo.is(&k.bond_o)),
        None => true,
    };
    if fresh {
        let bond = if bo.is_none() { None } else {
            let (x, y): (String, String) = bo.extract()?;
            Some((ids.id(&x), ids.id(&y)))
        };
        let tags = strs(&to, ids)?;
        let mut tags_sorted = tags.clone();
        tags_sorted.sort_unstable();
        let k = MolLists { tags, tags_sorted, sites: strs(&so, ids)?, parts: strs(&po, ids)?, bond,
                           tags_o: to.unbind(), sites_o: so.unbind(), parts_o: po.unbind(), bond_o: bo.unbind() };
        mols.by_id.insert(id, k);
    }
    Ok((id, act, strength))
}

/// mind.exp[L]: frozenset pair -> [good, neutral, bad]
pub(crate) fn read_exp(d: &Bound<'_, PyAny>, ids: &mut Ids) -> PyResult<FxMap<u64, [f64; 3]>> {
    let d: Bound<'_, pyo3::types::PyDict> = d.clone().downcast_into()?;
    let mut h = FxMap::default();
    for (k, v) in d.iter() {
        let xs = strs(&k, ids)?;
        let key = if xs.len() == 1 { pair(xs[0], xs[0]) } else { pair(xs[0], xs[1]) };
        h.insert(key, tri(&v)?);
    }
    Ok(h)
}

/// the meta layer's splits: concept -> (its yes half, its no half); none without a meta layer
pub(crate) fn read_splits(meta: &Bound<'_, PyAny>, ids: &mut Ids) -> PyResult<FxMap<u32, (u32, u32)>> {
    let mut out = FxMap::default();
    if meta.is_truthy()? {
        let sp: Bound<'_, pyo3::types::PyDict> = meta.getattr("splits")?.downcast_into()?;
        for (k, v) in sp.iter() {
            let c = ids.id(&k.extract::<String>()?);
            let y = ids.id(&v.get_item("yes")?.extract::<String>()?);
            let n = ids.id(&v.get_item("no")?.extract::<String>()?);
            out.insert(c, (y, n));
        }
    }
    Ok(out)
}

pub(crate) fn strs(o: &Bound<'_, PyAny>, ids: &mut Ids) -> PyResult<Vec<u32>> {
    let mut v = vec![];
    for x in o.iter()? {
        v.push(ids.id(&x?.extract::<String>()?));
    }
    Ok(v)
}


extern "C" {
    #[link_name = "pow"]
    fn c_pow(x: f64, y: f64) -> f64;
}

/// Python's float `x ** y`: the C runtime's pow, the function CPython's float_pow calls (v4, 2026-11-29: Rust's powf, lowered by LLVM,
/// gave a decay one ulp from Python's once in a game — anti:held_unstoppable at think 214 of seed 11 — the inputs all the same)
pub(crate) fn pypow(x: f64, y: f64) -> f64 {
    // (the base hidden from the optimizer: with a constant power of two, LLVM rewrites pow(0.5, y) as exp2(-y) — traced: exp2(-1/h) is
    //  0.8914445000173605, the core's value, Python's pow 0.8914445000173606)
    unsafe { c_pow(std::hint::black_box(x), y) }
}
