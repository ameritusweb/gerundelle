//! The register as Python sees it (R6, stage 1): und.rel, its rows and its records as views onto the core's (register.rs), each
//! behaving as the dict / dict / list it replaces — the same order, the same objects for whoever holds one (a row popped into
//! dormancy, a record kept after its row let it go), writes through. A view takes the core for each access: Python the core calls
//! while it runs can't read the register (an error says so, naming the access: such a reading belongs in the core).
//! Pickled and deep-copied as plain dicts and lists; copied shallowly as dict.copy does (the records shared).

use crate::*;
use pyo3::exceptions::{PyIndexError, PyKeyError, PyRuntimeError, PyTypeError};
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyFloat, PyList, PySlice, PyString, PyTuple};

/// the Python names the views hand out, each made once: concepts, and (relation, other) keys
#[derive(Default)]
pub(crate) struct Names {
    s: Vec<Option<Py<PyString>>>,
    k: FxMap<(u32, u32), Py<PyTuple>>,
}

impl Core {
    pub(crate) fn py_name<'py>(&mut self, py: Python<'py>, id: u32) -> Bound<'py, PyString> {
        let Core { names, ids, .. } = self;
        let i = id as usize;
        if names.s.len() <= i {
            names.s.resize_with(i + 1, || None);
        }
        names.s[i].get_or_insert_with(|| PyString::new_bound(py, ids.s(id)).unbind()).bind(py).clone()
    }
    pub(crate) fn py_key<'py>(&mut self, py: Python<'py>, r: u32, o: u32) -> Bound<'py, PyTuple> {
        if let Some(k) = self.names.k.get(&(r, o)) {
            return k.bind(py).clone();
        }
        let t = PyTuple::new_bound(py, [self.py_name(py, r), self.py_name(py, o)]);
        self.names.k.insert((r, o), t.clone().unbind());
        t
    }
    /// a row as a plain dict (new lists)
    pub(crate) fn row_dict<'py>(&mut self, py: Python<'py>, row: u32) -> PyResult<Bound<'py, PyDict>> {
        let d = PyDict::new_bound(py);
        let cells: Vec<((u32, u32), [f64; 3])> =
            self.reg.rows[row as usize].map.iter().map(|(k, &x)| (k, self.reg.cells[x as usize].v)).collect();
        for ((r, o), v) in cells {
            d.set_item(self.py_key(py, r, o), PyList::new_bound(py, v))?;
        }
        Ok(d)
    }
}

fn take<'py>(core: &'py Py<Core>, py: Python<'py>, what: &str) -> PyResult<PyRefMut<'py, Core>> {
    core.bind(py).try_borrow_mut().map_err(|_| {
        PyRuntimeError::new_err(format!("und.rel: {what} while the core is running (Python the core called reads the register: \
                                         that reading belongs in the core)"))
    })
}

/// a concept key, if it can name one (a str the core has seen)
fn concept_of(core: &Core, k: &Bound<'_, PyAny>) -> Option<u32> {
    k.downcast::<PyString>().ok().and_then(|s| s.to_str().ok()).and_then(|s| core.ids.get(s))
}

fn concept_new(core: &mut Core, k: &Bound<'_, PyAny>) -> PyResult<u32> {
    let s = k.downcast::<PyString>().map_err(|_| PyTypeError::new_err("und.rel: a concept is a str"))?;
    Ok(core.ids.id(s.to_str()?))
}

/// a (relation, other) key, if it can name one
fn key_of(core: &Core, k: &Bound<'_, PyAny>) -> Option<(u32, u32)> {
    let t = k.downcast::<PyTuple>().ok()?;
    if t.len() != 2 {
        return None;
    }
    let s = |i: usize| t.get_item(i).ok().and_then(|x| x.downcast_into::<PyString>().ok()).and_then(|x| core.ids.get(x.to_str().ok()?));
    Some((s(0)?, s(1)?))
}

fn key_new(core: &mut Core, k: &Bound<'_, PyAny>) -> PyResult<(u32, u32)> {
    let (r, o): (String, String) = k.extract().map_err(|_| PyTypeError::new_err("und.rel: a row's key is (relation, other)"))?;
    Ok((core.ids.id(&r), core.ids.id(&o)))
}

/// a record from Python: three floats (an int would change what Python stores: refused)
fn floats(v: &Bound<'_, PyAny>) -> PyResult<[f64; 3]> {
    let mut out = [0.0; 3];
    let mut n = 0;
    for x in v.iter()? {
        let x = x?;
        if n == 3 || !x.is_instance_of::<PyFloat>() {
            return Err(PyTypeError::new_err("und.rel: a record is a list of three floats"));
        }
        out[n] = x.extract()?;
        n += 1;
    }
    if n != 3 {
        return Err(PyTypeError::new_err("und.rel: a record is a list of three floats"));
    }
    Ok(out)
}

fn same_core(a: &Py<Core>, b: &Py<Core>) -> bool {
    a.as_ptr() == b.as_ptr()
}

/// a cell for a value set into a row: a record view of this core (that record), or a list (a new one)
fn cell_from(me: &Py<Core>, core: &mut Core, v: &Bound<'_, PyAny>) -> PyResult<u32> {
    if let Ok(e) = v.downcast::<EntryView>() {
        let e = e.borrow();
        if same_core(&e.core, me) {
            return Ok(e.cell);
        }
    }
    let x = floats(v)?;
    Ok(core.reg.new_cell(x))
}

/// a row for a value set under a concept: a row view of this core (that row), or a dict (a new row of its items)
fn row_from(me: &Py<Core>, core: &mut Core, v: &Bound<'_, PyAny>) -> PyResult<u32> {
    if let Ok(r) = v.downcast::<RowView>() {
        let r = r.borrow();
        if same_core(&r.core, me) {
            return Ok(r.row);
        }
    }
    let d = v.downcast::<PyDict>().map_err(|_| PyTypeError::new_err("und.rel: a concept's relations are a dict"))?;
    let row = core.reg.new_row();
    for (k, e) in d.iter() {
        let key = key_new(core, &k)?;
        let cell = cell_from(me, core, &e)?;
        core.reg.set_cell(row, key, cell).map_err(PyTypeError::new_err)?;
    }
    Ok(row)
}

/// Understanding.add(c, rel, other, how, w), in the core (its main writer, called by the core's own observe as by Python): nothing for
/// a missing end, a loop or a refuted triple; a stored end woken first (und.dormant_rel, as it was); the relation as recast; the
/// record made if new, its `how` count raised by w; changed(c) (the abstracts' cache, Python's); the log's entry. und.rel must be the
/// core's (adopt_register).
#[allow(clippy::too_many_arguments)]
pub(crate) fn und_add(core: &mut Core, py: Python<'_>, und: &Bound<'_, PyAny>, c: Option<&str>, rel: &str, other: Option<&str>,
                      how: &str, w: f64) -> PyResult<()> {
    let (Some(c), Some(other)) = (c, other) else { return Ok(()) };
    if c == other || und.getattr("refuted")?.contains((c, rel, other))? {
        return Ok(());
    }
    let me = core.me.as_ref().ok_or_else(|| PyRuntimeError::new_err("Understanding.add: the register is not the core's"))?.clone_ref(py);
    let ud: Bound<'_, PyDict> = und.getattr("__dict__")?.downcast_into()?;
    if let Some(stored) = ud.get_item("dormant_rel")?.filter(|s| s.is_truthy().unwrap_or(false)) {
        for x in [c, other] {
            if stored.contains(x)? {   // self.rel[x] = stored.pop(x)
                let v = stored.call_method1("pop", (x,))?;
                let xi = core.ids.id(x);
                let row = row_from(&me, core, &v)?;
                core.reg.set_row(xi, row).map_err(PyTypeError::new_err)?;
            }
        }
    }
    let rel: String = und.getattr("recast")?.call_method1("get", ((c, rel, other), rel))?.extract()?;
    let i: usize = und.getattr("HOW")?.get_item(how)?.extract()?;
    let (ci, key) = (core.ids.id(c), (core.ids.id(&rel), core.ids.id(other)));
    let row = match core.reg.row_of(ci) {
        Some(r) => r,
        None => {
            let r = core.reg.new_row();
            core.reg.set_row(ci, r).map_err(PyTypeError::new_err)?;
            r
        }
    };
    let cell = match core.reg.rows[row as usize].map.get(&key) {
        Some(&x) => x,
        None => {
            let x = core.reg.new_cell([0.0; 3]);
            core.reg.set_cell(row, key, x).map_err(PyTypeError::new_err)?;
            x
        }
    };
    let v = core.reg.cells[cell as usize].v[i] + w;
    core.reg.write(cell, i, v);
    und.call_method1("changed", (c,))?;
    let t = und.getattr("mind")?.getattr("t")?;
    und.getattr("log")?.call_method1("append", ((t, format!("{how}:{rel}"), (c, other)),))?;
    Ok(())
}

fn missing(k: &Bound<'_, PyAny>) -> PyErr {
    PyKeyError::new_err(k.clone().unbind())
}

// ---------------------------------------------------------------- und.rel

/// und.rel: concept -> its row
#[pyclass(unsendable)]
pub(crate) struct RelView {
    pub(crate) core: Py<Core>,
}

impl RelView {
    fn row(&self, py: Python<'_>, row: u32) -> RowView {
        RowView { core: self.core.clone_ref(py), row }
    }
}

#[pymethods]
impl RelView {
    fn __len__(&self, py: Python<'_>) -> PyResult<usize> {
        Ok(take(&self.core, py, "len")?.reg.top.len())
    }
    fn __bool__(&self, py: Python<'_>) -> PyResult<bool> {
        Ok(self.__len__(py)? > 0)
    }
    fn __contains__(&self, py: Python<'_>, k: &Bound<'_, PyAny>) -> PyResult<bool> {
        let core = take(&self.core, py, "in")?;
        Ok(concept_of(&core, k).is_some_and(|c| core.reg.has(c)))
    }
    fn __getitem__(&self, py: Python<'_>, k: &Bound<'_, PyAny>) -> PyResult<RowView> {
        let core = take(&self.core, py, "[]")?;
        let row = concept_of(&core, k).and_then(|c| core.reg.row_of(c)).ok_or_else(|| missing(k))?;
        Ok(self.row(py, row))
    }
    #[pyo3(signature = (k, d=None))]
    fn get(&self, py: Python<'_>, k: &Bound<'_, PyAny>, d: Option<PyObject>) -> PyResult<PyObject> {
        let row = {
            let core = take(&self.core, py, "get")?;
            concept_of(&core, k).and_then(|c| core.reg.row_of(c))
        };
        Ok(match row {
            Some(r) => self.row(py, r).into_py(py),
            None => d.unwrap_or_else(|| py.None()),
        })
    }
    fn __setitem__(&self, py: Python<'_>, k: &Bound<'_, PyAny>, v: &Bound<'_, PyAny>) -> PyResult<()> {
        let mut core = take(&self.core, py, "[] =")?;
        let c = concept_new(&mut core, k)?;
        let row = row_from(&self.core, &mut core, v)?;
        core.reg.set_row(c, row).map_err(PyTypeError::new_err)
    }
    #[pyo3(signature = (k, d=None))]
    fn setdefault(&self, py: Python<'_>, k: &Bound<'_, PyAny>, d: Option<&Bound<'_, PyAny>>) -> PyResult<RowView> {
        let mut core = take(&self.core, py, "setdefault")?;
        let c = concept_new(&mut core, k)?;
        if let Some(r) = core.reg.row_of(c) {
            return Ok(self.row(py, r));
        }
        let d = d.ok_or_else(|| PyTypeError::new_err("und.rel.setdefault: a concept's relations are a dict"))?;
        let row = row_from(&self.core, &mut core, d)?;
        core.reg.set_row(c, row).map_err(PyTypeError::new_err)?;
        Ok(self.row(py, row))
    }
    #[pyo3(signature = (k, *d))]
    fn pop(&self, py: Python<'_>, k: &Bound<'_, PyAny>, d: &Bound<'_, PyTuple>) -> PyResult<PyObject> {
        let row = {
            let mut core = take(&self.core, py, "pop")?;
            concept_of(&core, k).and_then(|c| core.reg.pop_row(c))
        };
        match row {
            Some(r) => Ok(self.row(py, r).into_py(py)),
            None if !d.is_empty() => Ok(d.get_item(0)?.unbind()),
            None => Err(missing(k)),
        }
    }
    fn __delitem__(&self, py: Python<'_>, k: &Bound<'_, PyAny>) -> PyResult<()> {
        let mut core = take(&self.core, py, "del")?;
        concept_of(&core, k).and_then(|c| core.reg.pop_row(c)).map(|_| ()).ok_or_else(|| missing(k))
    }
    fn keys<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyList>> {
        let mut core = take(&self.core, py, "keys")?;
        let cs: Vec<u32> = core.reg.concepts().collect();
        Ok(PyList::new_bound(py, cs.into_iter().map(|c| core.py_name(py, c))))
    }
    fn __iter__<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        self.keys(py)?.as_any().iter().map(|i| i.into_any())
    }
    fn values(&self, py: Python<'_>) -> PyResult<Vec<RowView>> {
        let core = take(&self.core, py, "values")?;
        Ok(core.reg.top.iter().map(|(_, &r)| self.row(py, r)).collect())
    }
    fn items<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyList>> {
        let mut core = take(&self.core, py, "items")?;
        let rows: Vec<(u32, u32)> = core.reg.top.iter().map(|(c, &r)| (c, r)).collect();
        let out = PyList::empty_bound(py);
        for (c, r) in rows {
            out.append((core.py_name(py, c), Py::new(py, self.row(py, r))?))?;
        }
        Ok(out)
    }
    /// dict.copy: a new dict, the rows shared
    fn copy<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let d = PyDict::new_bound(py);
        for kv in self.items(py)?.iter() {
            let (k, v): (Bound<'_, PyAny>, Bound<'_, PyAny>) = kv.extract()?;
            d.set_item(k, v)?;
        }
        Ok(d)
    }
    fn __copy__<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        self.copy(py)
    }
    /// the register as plain dicts and lists (a copy)
    fn to_py<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let mut core = take(&self.core, py, "to_py")?;
        let rows: Vec<(u32, u32)> = core.reg.top.iter().map(|(c, &r)| (c, r)).collect();
        let d = PyDict::new_bound(py);
        for (c, r) in rows {
            let row = core.row_dict(py, r)?;
            d.set_item(core.py_name(py, c), row)?;
        }
        Ok(d)
    }
    fn __deepcopy__<'py>(&self, py: Python<'py>, _memo: &Bound<'py, PyAny>) -> PyResult<Bound<'py, PyDict>> {
        self.to_py(py)
    }
    fn __reduce__<'py>(&self, py: Python<'py>) -> PyResult<(Bound<'py, PyAny>, (Bound<'py, PyDict>,))> {
        Ok((py.import_bound("builtins")?.getattr("dict")?, (self.to_py(py)?,)))
    }
    fn __repr__(&self, py: Python<'_>) -> PyResult<String> {
        Ok(format!("<und.rel: {} concepts, the core's>", self.__len__(py)?))
    }
}

// ---------------------------------------------------------------- a row

/// und.rel[c]: (relation, other) -> its record
#[pyclass(unsendable)]
pub(crate) struct RowView {
    pub(crate) core: Py<Core>,
    pub(crate) row: u32,
}

impl RowView {
    fn cell(&self, py: Python<'_>, cell: u32) -> EntryView {
        EntryView { core: self.core.clone_ref(py), cell }
    }
}

#[pymethods]
impl RowView {
    fn __len__(&self, py: Python<'_>) -> PyResult<usize> {
        Ok(take(&self.core, py, "len(row)")?.reg.rows[self.row as usize].map.len())
    }
    fn __bool__(&self, py: Python<'_>) -> PyResult<bool> {
        Ok(self.__len__(py)? > 0)
    }
    fn __contains__(&self, py: Python<'_>, k: &Bound<'_, PyAny>) -> PyResult<bool> {
        let core = take(&self.core, py, "in row")?;
        Ok(key_of(&core, k).is_some_and(|key| core.reg.rows[self.row as usize].map.contains(&key)))
    }
    fn __getitem__(&self, py: Python<'_>, k: &Bound<'_, PyAny>) -> PyResult<EntryView> {
        let core = take(&self.core, py, "row[]")?;
        let cell = key_of(&core, k).and_then(|key| core.reg.rows[self.row as usize].map.get(&key).copied()).ok_or_else(|| missing(k))?;
        Ok(self.cell(py, cell))
    }
    #[pyo3(signature = (k, d=None))]
    fn get(&self, py: Python<'_>, k: &Bound<'_, PyAny>, d: Option<PyObject>) -> PyResult<PyObject> {
        let cell = {
            let core = take(&self.core, py, "row.get")?;
            key_of(&core, k).and_then(|key| core.reg.rows[self.row as usize].map.get(&key).copied())
        };
        Ok(match cell {
            Some(x) => self.cell(py, x).into_py(py),
            None => d.unwrap_or_else(|| py.None()),
        })
    }
    fn __setitem__(&self, py: Python<'_>, k: &Bound<'_, PyAny>, v: &Bound<'_, PyAny>) -> PyResult<()> {
        let mut core = take(&self.core, py, "row[] =")?;
        let key = key_new(&mut core, k)?;
        let cell = cell_from(&self.core, &mut core, v)?;
        core.reg.set_cell(self.row, key, cell).map_err(PyTypeError::new_err)
    }
    #[pyo3(signature = (k, d=None))]
    fn setdefault(&self, py: Python<'_>, k: &Bound<'_, PyAny>, d: Option<&Bound<'_, PyAny>>) -> PyResult<EntryView> {
        let mut core = take(&self.core, py, "row.setdefault")?;
        let key = key_new(&mut core, k)?;
        if let Some(&x) = core.reg.rows[self.row as usize].map.get(&key) {
            return Ok(self.cell(py, x));
        }
        let d = d.ok_or_else(|| PyTypeError::new_err("und.rel[c].setdefault: a record is a list of three floats"))?;
        let cell = cell_from(&self.core, &mut core, d)?;
        core.reg.set_cell(self.row, key, cell).map_err(PyTypeError::new_err)?;
        Ok(self.cell(py, cell))
    }
    #[pyo3(signature = (k, *d))]
    fn pop(&self, py: Python<'_>, k: &Bound<'_, PyAny>, d: &Bound<'_, PyTuple>) -> PyResult<PyObject> {
        let cell = {
            let mut core = take(&self.core, py, "row.pop")?;
            key_of(&core, k).and_then(|key| core.reg.pop_cell(self.row, key))
        };
        match cell {
            Some(x) => Ok(self.cell(py, x).into_py(py)),
            None if !d.is_empty() => Ok(d.get_item(0)?.unbind()),
            None => Err(missing(k)),
        }
    }
    fn __delitem__(&self, py: Python<'_>, k: &Bound<'_, PyAny>) -> PyResult<()> {
        let mut core = take(&self.core, py, "del row[]")?;
        key_of(&core, k).and_then(|key| core.reg.pop_cell(self.row, key)).map(|_| ()).ok_or_else(|| missing(k))
    }
    fn keys<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyList>> {
        let mut core = take(&self.core, py, "row.keys")?;
        let ks: Vec<(u32, u32)> = core.reg.rows[self.row as usize].map.keys().collect();
        Ok(PyList::new_bound(py, ks.into_iter().map(|(r, o)| core.py_key(py, r, o))))
    }
    fn __iter__<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        self.keys(py)?.as_any().iter().map(|i| i.into_any())
    }
    fn values(&self, py: Python<'_>) -> PyResult<Vec<EntryView>> {
        let core = take(&self.core, py, "row.values")?;
        Ok(core.reg.rows[self.row as usize].map.iter().map(|(_, &x)| self.cell(py, x)).collect())
    }
    fn items<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyList>> {
        let mut core = take(&self.core, py, "row.items")?;
        let cells: Vec<((u32, u32), u32)> = core.reg.rows[self.row as usize].map.iter().map(|(k, &x)| (k, x)).collect();
        let out = PyList::empty_bound(py);
        for ((r, o), x) in cells {
            out.append((core.py_key(py, r, o), Py::new(py, self.cell(py, x))?))?;
        }
        Ok(out)
    }
    /// dict.copy: a new dict, the records shared
    fn copy<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let d = PyDict::new_bound(py);
        for kv in self.items(py)?.iter() {
            let (k, v): (Bound<'_, PyAny>, Bound<'_, PyAny>) = kv.extract()?;
            d.set_item(k, v)?;
        }
        Ok(d)
    }
    fn __copy__<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        self.copy(py)
    }
    fn to_py<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        take(&self.core, py, "row.to_py")?.row_dict(py, self.row)
    }
    fn __deepcopy__<'py>(&self, py: Python<'py>, _memo: &Bound<'py, PyAny>) -> PyResult<Bound<'py, PyDict>> {
        self.to_py(py)
    }
    fn __reduce__<'py>(&self, py: Python<'py>) -> PyResult<(Bound<'py, PyAny>, (Bound<'py, PyDict>,))> {
        Ok((py.import_bound("builtins")?.getattr("dict")?, (self.to_py(py)?,)))
    }
    fn __repr__(&self, py: Python<'_>) -> PyResult<String> {
        Ok(format!("<a row of und.rel: {} records, the core's>", self.__len__(py)?))
    }
}

// ---------------------------------------------------------------- a record

/// und.rel[c][(r, o)]: [lived, told, worked]
#[pyclass(unsendable)]
pub(crate) struct EntryView {
    pub(crate) core: Py<Core>,
    pub(crate) cell: u32,
}

impl EntryView {
    fn vals(&self, py: Python<'_>) -> PyResult<[f64; 3]> {
        Ok(take(&self.core, py, "record")?.reg.cells[self.cell as usize].v)
    }
}

fn index(i: isize) -> PyResult<usize> {
    let j = if i < 0 { i + 3 } else { i };
    if (0..3).contains(&j) { Ok(j as usize) } else { Err(PyIndexError::new_err("list index out of range")) }
}

#[pymethods]
impl EntryView {
    fn __len__(&self) -> usize {
        3
    }
    fn __getitem__(&self, py: Python<'_>, i: &Bound<'_, PyAny>) -> PyResult<PyObject> {
        let v = self.vals(py)?;
        if let Ok(s) = i.downcast::<PySlice>() {
            return Ok(PyList::new_bound(py, v).as_any().get_item(s)?.unbind());   // (a slice: a new list, as a list's)
        }
        Ok(v[index(i.extract()?)?].into_py(py))
    }
    fn __setitem__(&self, py: Python<'_>, i: isize, x: &Bound<'_, PyAny>) -> PyResult<()> {
        if !x.is_instance_of::<PyFloat>() {
            return Err(PyTypeError::new_err("und.rel: a record holds floats"));
        }
        let x: f64 = x.extract()?;
        take(&self.core, py, "record[] =")?.reg.write(self.cell, index(i)?, x);
        Ok(())
    }
    fn __iter__<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        PyList::new_bound(py, self.vals(py)?).as_any().iter().map(|i| i.into_any())
    }
    fn __eq__(&self, py: Python<'_>, other: &Bound<'_, PyAny>) -> PyResult<bool> {
        PyList::new_bound(py, self.vals(py)?).eq(other)
    }
    fn to_py<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyList>> {
        Ok(PyList::new_bound(py, self.vals(py)?))
    }
    fn __copy__<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyList>> {
        self.to_py(py)
    }
    fn __deepcopy__<'py>(&self, py: Python<'py>, _memo: &Bound<'py, PyAny>) -> PyResult<Bound<'py, PyList>> {
        self.to_py(py)
    }
    fn __reduce__<'py>(&self, py: Python<'py>) -> PyResult<(Bound<'py, PyAny>, (Bound<'py, PyList>,))> {
        Ok((py.import_bound("builtins")?.getattr("list")?, (self.to_py(py)?,)))
    }
    fn __repr__(&self, py: Python<'_>) -> PyResult<String> {
        Ok(PyList::new_bound(py, self.vals(py)?).repr()?.to_string())
    }
}
