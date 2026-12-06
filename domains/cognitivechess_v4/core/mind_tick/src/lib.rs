//! PORT.md option A (the user, 2026-11-26: "A"; "Rust core, new design"): the Gerundelle tick as a new Rust core with an array / sparse
//! structure, checked identical to molecules.py (the reference, untouched). Rung R1: the tournament, Mind.levels_of.
//!
//!   ids.rs    typed ids: kind, concept, base and record key (qk) decided once per id
//!   sov.rs    the SOV's raw records as sparse matrices, owned here and kept by observe(); evidence / related read them
//!   pool.rs   the pool as arrays (tags / sites / parts as CSR)
//!   mols.rs   the molecules' fields held in the core's table (R6 stage 2)
//!   register.rs  the register (und.rel) owned here: ordered sparse rows of records (R6); views.rs: und.rel as Python sees it
//!   here      the tournament over those
//!
//! Still read from the Python mind each tournament (later rungs move them here): the pool, exp, S, last_win, after, history, meta.about
//! and splits, the relations of the concepts asked, territory.served / rows, phases.info, inquiry.plans. One Python call is left:
//! Territory.relation_of for an ownership instance of kind "relation" (R4). Floats are combined in Python's order, term by term.

// (pyo3 0.22's #[pymethods] expansion converts each method's PyErr into itself: clippy's useless_conversion, a false positive)
#![allow(clippy::useless_conversion)]

mod analogy;
mod agent;
mod api;
mod bits;
mod edges;
mod held;
mod ids;
mod inquiry;
mod meta;
mod meta_observe;
mod mols;
mod novelty;
mod phases;
mod pool;
mod pyset;
mod py;
mod register;
mod sov;
mod territory;
mod think;
mod tournament;
mod understanding;
mod views;

pub(crate) use agent::{defense_block, setup_sites, Owners};
pub(crate) use api::*;
pub(crate) use bits::IdBits;
pub(crate) use ids::{cmpf, info_gain, pair, r9, FxMap, FxSet, Ids, NONE, PRIOR};
pub(crate) use novelty::{signature, Novelty};
pub(crate) use held::{Held, OrdDict};
pub(crate) use pool::Pool;
pub(crate) use register::Register;
pub(crate) use views::{EntryView, Names, RelView, RowView};
pub(crate) use py::*;
pub(crate) use sov::{EvItem, Records, Side, Situation};
pub(crate) use tournament::*;
use pyo3::prelude::*;

#[pymodule]
fn mind_tick(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_class::<Core>()?;
    m.add_class::<Owners>()?;
    m.add_class::<RelView>()?;
    m.add_class::<RowView>()?;
    m.add_class::<EntryView>()?;
    m.add_class::<mols::MolTable>()?;
    m.add_class::<OrdDict>()?;
    m.add_class::<edges::FundView>()?;
    m.add_class::<mols::MolFixed>()?;
    m.add_class::<mols::MolScalar>()?;
    m.add_function(wrap_pyfunction!(mols::mol_init, m)?)?;
    m.add_function(wrap_pyfunction!(territory::territory_base, m)?)?;
    m.add_function(wrap_pyfunction!(pyset::pyset_sim, m)?)?;
    m.add_function(wrap_pyfunction!(mols::mol_del, m)?)?;
    m.add_function(wrap_pyfunction!(meta::meta_reading, m)?)?;
    m.add_function(wrap_pyfunction!(meta::meta_distinguish, m)?)?;
    m.add_function(wrap_pyfunction!(mols::install_molecules, m)?)?;
    m.add_function(wrap_pyfunction!(defense_block, m)?)?;
    m.add_function(wrap_pyfunction!(setup_sites, m)?)?;
    m.add_function(wrap_pyfunction!(meta_observe::boundary, m)?)?;
    Ok(())
}
