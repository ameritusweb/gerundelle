//! The chess world's readings helped by the board's crate (rung W2, cognitivechess_v3/PORT.md), each the same value as the Python's.

#[cfg(feature = "python")]
use pyo3::prelude::*;
#[cfg(feature = "python")]
use pyo3::types::{PyDict, PyTuple};

/// plansworld.effects_after's memo key part: tuple(sorted((o, s) for o, s in shown.items() if o.endswith("_bearing") or
/// o.startswith("struct_"))). The names are a dict's keys, so no two are equal and the sort never compares the states: sorting by
/// name gives Python's order.
#[cfg(feature = "python")]
#[pyfunction]
pub fn shown_key<'py>(py: Python<'py>, shown: &Bound<'py, PyDict>) -> PyResult<Bound<'py, PyTuple>> {
    let mut v: Vec<(String, Bound<'py, PyAny>)> = vec![];
    for (o, s) in shown.iter() {
        let name: String = o.extract()?;
        if name.ends_with("_bearing") || name.starts_with("struct_") {
            v.push((name, s));
        }
    }
    v.sort_by(|a, b| a.0.cmp(&b.0));
    Ok(PyTuple::new_bound(py, v.into_iter().map(|(o, s)| PyTuple::new_bound(py, [o.into_py(py), s.unbind()]))))
}
