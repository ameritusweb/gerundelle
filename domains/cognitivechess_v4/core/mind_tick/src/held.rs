//! The mind's molecule holders as the core's (R6, stage 2): mind.pool, mind.boxes and phases.stored, each an OrdDict — str ->
//! object in insertion order, Python's dict layout (register.rs's OrdMap) — that Python reads and writes through the dict protocol
//! and the core reads natively (Held). Held by no core (Python the core calls mid-think reads the pool: present, new_box), so a
//! reading is never refused. Keys keep the objects first set (as a dict keeps its first key); keys() is a real dict_keys (set
//! operations work); pickled, copied and deep-copied as the dict it stands for.

use crate::register::OrdMap;
use crate::*;
use pyo3::exceptions::{PyKeyError, PyTypeError};
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList, PyString, PyTuple};

#[pyclass(unsendable)]
#[derive(Default)]
pub(crate) struct OrdDict {
    map: OrdMap<u32, Py<PyAny>>,
    names: Vec<Py<PyString>>,
    index: FxMap<Box<str>, u32>,
}

fn key_str<'a>(k: &'a Bound<'_, PyAny>) -> PyResult<&'a Bound<'a, PyString>> {
    k.downcast::<PyString>().map_err(|_| PyTypeError::new_err("the mind's molecule holders are keyed by str"))
}

impl OrdDict {
    fn find(&self, k: &Bound<'_, PyAny>) -> Option<u32> {
        let s = k.downcast::<PyString>().ok()?.to_str().ok()?;
        self.index.get(s).copied().filter(|i| self.map.contains(i))
    }
    fn intern(&mut self, k: &Bound<'_, PyAny>) -> PyResult<u32> {
        let ks = key_str(k)?;
        let s = ks.to_str()?;
        if let Some(&i) = self.index.get(s) {
            return Ok(i);
        }
        let i = self.names.len() as u32;
        self.names.push(ks.clone().unbind());
        self.index.insert(s.into(), i);
        Ok(i)
    }
    fn set(&mut self, k: &Bound<'_, PyAny>, v: &Bound<'_, PyAny>) -> PyResult<()> {
        let i = self.intern(k)?;
        self.map.insert(i, v.clone().unbind());
        Ok(())
    }
    fn take(&mut self, k: &Bound<'_, PyAny>) -> Option<Py<PyAny>> {
        let i = self.find(k)?;
        self.map.remove(&i)
    }
    pub(crate) fn items_of<'py>(&self, py: Python<'py>) -> Vec<(Bound<'py, PyAny>, Bound<'py, PyAny>)> {
        self.map.iter().map(|(i, v)| (self.names[i as usize].bind(py).clone().into_any(), v.bind(py).clone())).collect()
    }
    fn plain<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let d = PyDict::new_bound(py);
        for (k, v) in self.items_of(py) {
            d.set_item(k, v)?;
        }
        Ok(d)
    }
}

#[pymethods]
impl OrdDict {
    #[new]
    #[pyo3(signature = (d=None))]
    fn new(d: Option<&Bound<'_, PyAny>>) -> PyResult<Self> {
        let mut out = OrdDict::default();
        if let Some(d) = d {
            let d = d.downcast::<PyDict>().map_err(|_| PyTypeError::new_err("OrdDict(d): d is a dict"))?;
            for (k, v) in d.iter() {
                out.set(&k, &v)?;
            }
        }
        Ok(out)
    }
    fn __len__(&self) -> usize {
        self.map.len()
    }
    fn __bool__(&self) -> bool {
        self.map.len() > 0
    }
    fn __contains__(&self, k: &Bound<'_, PyAny>) -> bool {
        self.find(k).is_some()
    }
    fn __getitem__(&self, py: Python<'_>, k: &Bound<'_, PyAny>) -> PyResult<PyObject> {
        self.find(k).and_then(|i| self.map.get(&i)).map(|v| v.clone_ref(py)).ok_or_else(|| PyKeyError::new_err(k.clone().unbind()))
    }
    #[pyo3(signature = (k, d=None))]
    fn get(&self, py: Python<'_>, k: &Bound<'_, PyAny>, d: Option<PyObject>) -> PyObject {
        match self.find(k).and_then(|i| self.map.get(&i)) {
            Some(v) => v.clone_ref(py),
            None => d.unwrap_or_else(|| py.None()),
        }
    }
    fn __setitem__(&mut self, k: &Bound<'_, PyAny>, v: &Bound<'_, PyAny>) -> PyResult<()> {
        self.set(k, v)
    }
    fn __delitem__(&mut self, k: &Bound<'_, PyAny>) -> PyResult<()> {
        self.take(k).map(|_| ()).ok_or_else(|| PyKeyError::new_err(k.clone().unbind()))
    }
    #[pyo3(signature = (k, d=None))]
    fn setdefault(&mut self, py: Python<'_>, k: &Bound<'_, PyAny>, d: Option<PyObject>) -> PyResult<PyObject> {
        if let Some(v) = self.find(k).and_then(|i| self.map.get(&i)) {
            return Ok(v.clone_ref(py));
        }
        let v = d.unwrap_or_else(|| py.None());
        self.set(k, v.bind(py))?;
        Ok(v)
    }
    #[pyo3(signature = (k, *d))]
    fn pop(&mut self, k: &Bound<'_, PyAny>, d: &Bound<'_, PyTuple>) -> PyResult<PyObject> {
        match self.take(k) {
            Some(v) => Ok(v),
            None if !d.is_empty() => Ok(d.get_item(0)?.unbind()),
            None => Err(PyKeyError::new_err(k.clone().unbind())),
        }
    }
    /// a real dict_keys, in order (set operations work as on a dict's)
    fn keys<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        let d = PyDict::new_bound(py);
        for (i, _) in self.map.iter() {
            d.set_item(self.names[i as usize].bind(py), py.None())?;
        }
        d.call_method0("keys")
    }
    fn values<'py>(&self, py: Python<'py>) -> Bound<'py, PyList> {
        PyList::new_bound(py, self.map.iter().map(|(_, v)| v.bind(py).clone()).collect::<Vec<_>>())
    }
    fn items<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyList>> {
        let out = PyList::empty_bound(py);
        for kv in self.items_of(py) {
            out.append(kv)?;
        }
        Ok(out)
    }
    fn __iter__<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        PyList::new_bound(py, self.map.iter().map(|(i, _)| self.names[i as usize].bind(py).clone()).collect::<Vec<_>>()).as_any().iter().map(|i| i.into_any())
    }
    fn clear(&mut self) {
        self.map = OrdMap::default();
    }
    fn update(&mut self, other: &Bound<'_, PyAny>) -> PyResult<()> {
        let d = PyDict::new_bound(other.py());
        d.call_method1("update", (other,))?;
        for (k, v) in d.iter() {
            self.set(&k, &v)?;
        }
        Ok(())
    }
    fn copy<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        self.plain(py)
    }
    fn __copy__<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        self.plain(py)
    }
    fn __deepcopy__<'py>(&self, py: Python<'py>, memo: &Bound<'py, PyAny>) -> PyResult<Bound<'py, PyAny>> {
        py.import_bound("copy")?.getattr("deepcopy")?.call1((self.plain(py)?, memo))
    }
    /// the dict it stands for (a copy, the values shared)
    fn to_py<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        self.plain(py)
    }
    fn __reduce__<'py>(&self, py: Python<'py>) -> PyResult<(Bound<'py, PyAny>, (Bound<'py, PyDict>,))> {
        Ok((py.import_bound("builtins")?.getattr("dict")?, (self.plain(py)?,)))
    }
    fn __eq__(&self, py: Python<'_>, other: &Bound<'_, PyAny>) -> PyResult<bool> {
        self.plain(py)?.eq(other)
    }
    fn __repr__(&self, py: Python<'_>) -> PyResult<String> {
        Ok(format!("OrdDict({})", self.plain(py)?.repr()?))
    }
}

/// A molecule holder as the core reads it: the core's (OrdDict) or a mind's own dict (a mind without the core, or one whose holder
/// Python replaced outright: Agent.episode) — PyDict's method names, so the core's readers read either.
pub(crate) enum Held<'py> {
    Dict(Bound<'py, PyDict>),
    Core(Bound<'py, OrdDict>),
}

fn k_of<'py>(py: Python<'py>, k: impl ToPyObject) -> Bound<'py, PyAny> {
    k.to_object(py).into_bound(py)
}

impl<'py> Held<'py> {
    pub(crate) fn of(o: Bound<'py, PyAny>) -> PyResult<Held<'py>> {
        match o.downcast_into::<OrdDict>() {
            Ok(m) => Ok(Held::Core(m)),
            Err(e) => Ok(Held::Dict(e.into_inner().downcast_into::<PyDict>()?)),
        }
    }
    fn py(&self) -> Python<'py> {
        match self {
            Held::Dict(d) => d.py(),
            Held::Core(m) => m.py(),
        }
    }
    pub(crate) fn get_item(&self, k: impl ToPyObject) -> PyResult<Option<Bound<'py, PyAny>>> {
        let py = self.py();
        match self {
            Held::Dict(d) => d.get_item(k),
            Held::Core(m) => {
                let k = k_of(py, k);
                let m = m.borrow();
                Ok(m.find(&k).and_then(|i| m.map.get(&i)).map(|v| v.bind(py).clone()))
            }
        }
    }
    pub(crate) fn set_item(&self, k: impl ToPyObject, v: impl ToPyObject) -> PyResult<()> {
        let py = self.py();
        match self {
            Held::Dict(d) => d.set_item(k, v),
            Held::Core(m) => m.borrow_mut().set(&k_of(py, k), &k_of(py, v)),
        }
    }
    pub(crate) fn del_item(&self, k: impl ToPyObject) -> PyResult<()> {
        let py = self.py();
        match self {
            Held::Dict(d) => d.del_item(k),
            Held::Core(m) => {
                let k = k_of(py, k);
                m.borrow_mut().take(&k).map(|_| ()).ok_or_else(|| PyKeyError::new_err(k.unbind()))
            }
        }
    }
    /// pop(k, None)
    pub(crate) fn pop(&self, k: impl ToPyObject) -> PyResult<Option<Bound<'py, PyAny>>> {
        let py = self.py();
        match self {
            Held::Dict(d) => {
                let v = d.call_method1("pop", (k_of(py, k), py.None()))?;
                Ok(if v.is_none() { None } else { Some(v) })
            }
            Held::Core(m) => Ok(m.borrow_mut().take(&k_of(py, k)).map(|v| v.into_bound(py))),
        }
    }
    pub(crate) fn contains(&self, k: impl ToPyObject) -> PyResult<bool> {
        let py = self.py();
        match self {
            Held::Dict(d) => d.contains(k),
            Held::Core(m) => Ok(m.borrow().find(&k_of(py, k)).is_some()),
        }
    }
    /// the items, in order (a snapshot: the holder may change while they are read)
    pub(crate) fn iter(&self) -> std::vec::IntoIter<(Bound<'py, PyAny>, Bound<'py, PyAny>)> {
        match self {
            Held::Dict(d) => d.iter().collect::<Vec<_>>().into_iter(),
            Held::Core(m) => m.borrow().items_of(self.py()).into_iter(),
        }
    }
    pub(crate) fn keys(&self) -> Vec<Bound<'py, PyAny>> {
        self.iter().map(|(k, _)| k).collect()
    }
}
