//! The mind's molecules held by the core (R6, stage 2): each molecules.Molecule's fields in a record of the molecule table, so the
//! core reads them without Python and every write reaches it.
//!
//! The Python objects stay the molecules' identity (the code compares them with `is`, shares them between the pool, the boxes, the
//! stored phases and the splits, copies them by dataclasses.replace and pickles them with the mind); what a molecule holds is
//! the table's. Installed on the class (install): its __init__ fills the record and the instance dict at once (the dataclass's own
//! signature and defaults bound by a Python wrapper; __post_init__'s `frozenset(tags) | {id}` made by Python's own operators, so the
//! frozenset is the same); act / strength / c / last_level / sites are read from the record (MolScalar), id / tags / parts / bond
//! from the instance dict (MolFixed: written through to the record). The instance dict keeps every field as the dataclass would, so
//! pickling, copying, replace and equality are Python's own; a molecule made without __init__ (unpickled, copied) is taken into the
//! table when the core first meets it or a field is written. One table per process (the class is one): a record is found by its
//! object's address and let go at the molecule's death (Molecule.__del__: mol_del), so an address names a live molecule's record or
//! none (first a weak reference checked each record: a tracked object a molecule, which brought a full collection of the 650,000
//! objects into a decision — 0.16 s, gc_r6.py).

use crate::*;
use pyo3::exceptions::{PyAttributeError, PyRuntimeError};
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyFloat, PyFrozenSet, PyInt, PySet};
use std::cell::RefCell;

/// the fields, in the dataclass's order
pub(crate) const FIELDS: [&str; 9] = ["id", "tags", "sites", "bond", "strength", "parts", "act", "c", "last_level"];

/// a number field's value as Python holds it: a float, an int, or (exactly kept) anything else
#[derive(Debug)]
pub(crate) enum Num {
    F(f64),
    I(i64),
    O(Py<PyAny>),
}

impl Num {
    fn of(v: &Bound<'_, PyAny>) -> PyResult<Num> {
        if v.is_exact_instance_of::<PyFloat>() {
            return Ok(Num::F(v.extract()?));
        }
        if v.is_exact_instance_of::<PyInt>() {
            if let Ok(i) = v.extract::<i64>() {
                return Ok(Num::I(i));
            }
        }
        Ok(Num::O(v.clone().unbind()))
    }
    fn py(&self, py: Python<'_>) -> PyObject {
        match self {
            Num::F(x) => x.into_py(py),
            Num::I(i) => i.into_py(py),
            Num::O(o) => o.clone_ref(py),
        }
    }
    /// as a float, as Python's arithmetic would read it
    pub(crate) fn f(&self, py: Python<'_>) -> PyResult<f64> {
        match self {
            Num::F(x) => Ok(*x),
            Num::I(i) => Ok(*i as f64),
            Num::O(o) => o.bind(py).extract(),
        }
    }
}

/// one molecule: its fields (the immutable ones as the Python objects, parsed by the core's own cache, MolLists), and the table's
/// clock at the last write of an immutable field or sites (what the core parsed is current while it is)
pub(crate) struct MolRec {
    pub(crate) id: Py<PyAny>,
    pub(crate) tags: Py<PyAny>,
    pub(crate) sites: Py<PyAny>,
    pub(crate) bond: Py<PyAny>,
    pub(crate) parts: Py<PyAny>,
    pub(crate) strength: Num,
    pub(crate) act: Num,
    pub(crate) c: Num,
    pub(crate) last_level: Num,
    pub(crate) ver: u64,
}

#[pyclass(unsendable)]
#[derive(Default)]
pub(crate) struct MolTable {
    recs: Vec<Option<MolRec>>,
    free: Vec<u32>,
    by_ptr: FxMap<usize, u32>,
    clock: u64,
}

thread_local! {
    /// the process's molecule table (the class is one); set by install_molecules
    static TABLE: RefCell<Option<Py<MolTable>>> = const { RefCell::new(None) };
    /// molecules that died while the table was in use: their records let go at its next mutable use
    static DEAD: RefCell<Vec<usize>> = const { RefCell::new(Vec::new()) };
}

/// the table, if installed
pub(crate) fn table(py: Python<'_>) -> Option<Bound<'_, MolTable>> {
    TABLE.with(|t| t.borrow().as_ref().map(|x| x.bind(py).clone()))
}

fn busy() -> PyErr {
    PyRuntimeError::new_err("the molecule table is in use (a molecule written from inside a reading of the table)")
}

impl MolTable {
    /// the record of this object, if it has one
    pub(crate) fn find(&self, o: &Bound<'_, PyAny>) -> Option<u32> {
        let ptr = o.as_ptr() as usize;
        if DEAD.with(|d| d.borrow().contains(&ptr)) {
            return None;   // (its molecule died while the table was in use: the record is a dead one's)
        }
        self.by_ptr.get(&ptr).copied()
    }
    /// a dead molecule's record let go
    fn forget(&mut self, ptr: usize) {
        if let Some(s) = self.by_ptr.remove(&ptr) {
            self.drop_rec(s);
        }
    }
    /// the deaths queued while the table was in use
    fn drain_dead(&mut self) {
        for p in DEAD.with(|d| std::mem::take(&mut *d.borrow_mut())) {
            self.forget(p);
        }
    }
    pub(crate) fn rec(&self, s: u32) -> &MolRec {
        self.recs[s as usize].as_ref().expect("a live record")
    }
    fn tick(&mut self) -> u64 {
        self.clock += 1;
        self.clock
    }
    /// a record for this object from its fields (an instance dict holding them all, as the dataclass leaves it)
    fn put(&mut self, o: &Bound<'_, PyAny>, d: &Bound<'_, PyDict>) -> PyResult<u32> {
        self.drain_dead();
        let f = |k: &str| -> PyResult<Bound<'_, PyAny>> {
            d.get_item(k)?.ok_or_else(|| PyAttributeError::new_err(format!("a molecule without its field {k}")))
        };
        let ver = self.tick();
        let rec = MolRec {
            id: f("id")?.unbind(),
            tags: f("tags")?.unbind(),
            sites: f("sites")?.unbind(),
            bond: f("bond")?.unbind(),
            parts: f("parts")?.unbind(),
            strength: Num::of(&f("strength")?)?,
            act: Num::of(&f("act")?)?,
            c: Num::of(&f("c")?)?,
            last_level: Num::of(&f("last_level")?)?,
            ver,
        };
        let s = match self.free.pop() {
            Some(s) => {
                self.recs[s as usize] = Some(rec);
                s
            }
            None => {
                self.recs.push(Some(rec));
                (self.recs.len() - 1) as u32
            }
        };
        if let Some(old) = self.by_ptr.insert(o.as_ptr() as usize, s) {
            self.drop_rec(old);   // (an address whose molecule's death wasn't seen: not expected; let go)
        }
        Ok(s)
    }
    fn drop_rec(&mut self, s: u32) {
        if self.recs[s as usize].take().is_some() {
            self.free.push(s);
        }
    }
    /// the record of this object, made from its instance dict if it has none (a molecule unpickled or copied, not made by __init__)
    pub(crate) fn slot(&mut self, o: &Bound<'_, PyAny>) -> PyResult<u32> {
        self.drain_dead();
        if let Some(s) = self.find(o) {
            return Ok(s);
        }
        let d: Bound<'_, PyDict> = o.getattr("__dict__")?.downcast_into()?;
        self.put(o, &d)
    }
    /// a field of a record written (the instance dict written by the caller)
    fn write(&mut self, s: u32, k: usize, v: &Bound<'_, PyAny>) -> PyResult<()> {
        let fixed = !matches!(k, 4 | 6 | 7 | 8);
        let ver = if fixed { self.tick() } else { 0 };
        let r = self.recs[s as usize].as_mut().expect("a live record");
        match k {
            0 => r.id = v.clone().unbind(),
            1 => r.tags = v.clone().unbind(),
            2 => r.sites = v.clone().unbind(),
            3 => r.bond = v.clone().unbind(),
            4 => r.strength = Num::of(v)?,
            5 => r.parts = v.clone().unbind(),
            6 => r.act = Num::of(v)?,
            7 => r.c = Num::of(v)?,
            _ => r.last_level = Num::of(v)?,
        }
        if fixed {
            r.ver = ver;
        }
        Ok(())
    }
    fn read(&self, py: Python<'_>, s: u32, k: usize) -> PyObject {
        let r = self.rec(s);
        match k {
            2 => r.sites.clone_ref(py),
            4 => r.strength.py(py),
            6 => r.act.py(py),
            7 => r.c.py(py),
            _ => r.last_level.py(py),
        }
    }
}

#[pymethods]
impl MolTable {
    /// how many molecules have records (live or not yet swept)
    fn __len__(&self) -> usize {
        self.by_ptr.len()
    }
}

/// a field written: the instance dict as the dataclass would, and the record
fn set_field(o: &Bound<'_, PyAny>, k: usize, v: &Bound<'_, PyAny>) -> PyResult<()> {
    let py = o.py();
    let d: Bound<'_, PyDict> = o.getattr("__dict__")?.downcast_into()?;
    d.set_item(FIELDS[k], v)?;
    if let Some(t) = table(py) {
        let mut t = t.try_borrow_mut().map_err(|_| busy())?;
        if let Some(s) = t.find(o) {
            t.write(s, k, v)?;
        }
    }
    Ok(())
}

/// id / tags / parts / bond: read from the instance dict (a descriptor with no __get__), written through to the record
#[pyclass(unsendable)]
pub(crate) struct MolFixed {
    k: usize,
}

#[pymethods]
impl MolFixed {
    fn __set__(&self, obj: &Bound<'_, PyAny>, value: &Bound<'_, PyAny>) -> PyResult<()> {
        set_field(obj, self.k, value)
    }
}

/// act / strength / c / last_level / sites: read from the record (from the instance dict for a molecule the table hasn't met)
#[pyclass(unsendable)]
pub(crate) struct MolScalar {
    k: usize,
}

#[pymethods]
impl MolScalar {
    fn __get__(slf: &Bound<'_, Self>, obj: Option<&Bound<'_, PyAny>>, _owner: Option<&Bound<'_, PyAny>>) -> PyResult<PyObject> {
        let py = slf.py();
        let Some(o) = obj.filter(|o| !o.is_none()) else { return Ok(slf.clone().into_any().unbind()) };
        let k = slf.borrow().k;
        if let Some(t) = table(py) {
            let t = t.try_borrow().map_err(|_| busy())?;
            if let Some(s) = t.find(o) {
                return Ok(t.read(py, s, k));
            }
        }
        let d: Bound<'_, PyDict> = o.getattr("__dict__")?.downcast_into()?;
        d.get_item(FIELDS[k])?.map(|v| v.unbind()).ok_or_else(|| PyAttributeError::new_err(FIELDS[k]))
    }
    fn __set__(&self, obj: &Bound<'_, PyAny>, value: &Bound<'_, PyAny>) -> PyResult<()> {
        set_field(obj, self.k, value)
    }
}

/// Molecule.__del__: the molecule's record let go (queued if the table is in use)
#[pyfunction]
pub(crate) fn mol_del(o: &Bound<'_, PyAny>) {
    let ptr = o.as_ptr() as usize;
    if let Some(t) = table(o.py()) {
        match t.try_borrow_mut() {
            Ok(mut t) => t.forget(ptr),
            Err(_) => DEAD.with(|d| d.borrow_mut().push(ptr)),
        }
    }
}

/// Molecule.__init__'s work, the arguments bound by the dataclass's own signature (the wrapper install makes): the fields into the
/// instance dict in the dataclass's order, __post_init__'s tags (frozenset(tags) | {id}, by Python's operators), and the record.
#[pyfunction]
#[allow(clippy::too_many_arguments)]
pub(crate) fn mol_init(o: &Bound<'_, PyAny>, id: &Bound<'_, PyAny>, tags: &Bound<'_, PyAny>, sites: &Bound<'_, PyAny>, bond: &Bound<'_, PyAny>,
                       strength: &Bound<'_, PyAny>, parts: &Bound<'_, PyAny>, act: &Bound<'_, PyAny>, c: &Bound<'_, PyAny>,
                       last_level: &Bound<'_, PyAny>) -> PyResult<()> {
    let py = o.py();
    let fs = py.get_type_bound::<PyFrozenSet>().call1((tags,))?;
    let tags = fs.call_method1("__or__", (PySet::new_bound(py, [id])?,))?;
    let d: Bound<'_, PyDict> = o.getattr("__dict__")?.downcast_into()?;
    for (k, v) in FIELDS.iter().zip([id, &tags, sites, bond, strength, parts, act, c, last_level]) {
        d.set_item(*k, v)?;
    }
    if let Some(t) = table(py) {
        t.try_borrow_mut().map_err(|_| busy())?.put(o, &d)?;
    }
    Ok(())
}

/// The molecule table installed on molecules.Molecule (once a process): its descriptors and the table. -> the table
#[pyfunction]
pub(crate) fn install_molecules(py: Python<'_>, cls: &Bound<'_, PyAny>) -> PyResult<Py<MolTable>> {
    if let Some(t) = table(py) {
        return Ok(t.unbind());
    }
    let t = Py::new(py, MolTable::default())?;
    for (k, name) in FIELDS.iter().enumerate() {
        if matches!(k, 2 | 4 | 6 | 7 | 8) {
            cls.setattr(*name, Py::new(py, MolScalar { k })?)?;
        } else {
            cls.setattr(*name, Py::new(py, MolFixed { k })?)?;
        }
    }
    TABLE.with(|x| *x.borrow_mut() = Some(t.clone_ref(py)));
    Ok(t)
}
