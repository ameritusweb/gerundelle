//! What Abstract reads of the register, the core's (R6 stage 3): Understanding._edge_refresh's per-concept cache — each concept's
//! contributed edges and its funding sums — kept in the core, refreshed exactly when Python's would be (the concepts changed()
//! marked, in the dirty set's own order; all of them when the inert or stored concepts changed, or at the first read), and
//! Understanding.edges / funding_index served from it.
//!
//! The Python cache (_EDGE_CACHE[und]) keeps only what Python writes or compares — dirty (changed() adds to it), snap, gen — so
//! changed() is Python's own. A concept's contribution is the set Python would have made, simulated (pyset.rs: the same adds in the
//! row's order); edges() is set().union(*contributions) in that simulation's order, filtered into a Python set by Python's own adds in
//! that order — the same set, in the same order, as Python's, without the intermediate sets. Each edge interned once: its tuple (the
//! same object every time, as analogy's structures key links by it), its Python hash, its ids.

use crate::pyset::SetSim;
use std::rc::Rc;
use crate::register::OrdMap;
use crate::*;
use pyo3::exceptions::PyRuntimeError;
use pyo3::prelude::*;
use pyo3::types::{PyDict, PySet, PyTuple};

pub(crate) struct Edge {
    t: Py<PyTuple>,
    h: i64,
    r: u32,
    a: u32,
    b: u32,
}

/// an edge as analogy reads it: (relation, a, b, its tuple)
pub(crate) type EdgeLink<'py> = (u32, u32, u32, Bound<'py, PyAny>);

/// every edge met, interned once (shared by the partitions: they only add)
#[derive(Default)]
pub(crate) struct EdgeTable {
    edges: Vec<Edge>,
    index: FxMap<(u32, u32, u32), u32>,
    epochs: u64, // (the full refreshes made, every partition's: an epoch names one cache, never two)
}

/// a mind's (a partition's) edges cache
#[derive(Default, Clone)]
pub(crate) struct EdgeState {
    /// the Python cache this state stands beside (a full refresh makes a new one: the funding views of an older one are another index)
    epoch: u64,
    built: bool,
    contrib: OrdMap<u32, Rc<SetSim>>,              // (shared, not copied: a partition's and the seed's the same object)
    fund: FxMap<u32, Funds>,
    /// the union's order at (epoch, gen): set().union(*contrib.values()) as a list of edge ids
    union: Option<((u64, i64), Vec<u32>)>,
    /// the last set edges() made, held, with its edges in the order they were added: analogy's structures, given that set, read its
    /// links from here, in its own iteration order (pyset.rs: the same adds simulated, when asked; a partition's clone starts without)
    last: Option<(LastSet, Vec<u32>)>,
    /// R7: each concept's contribution and funding sums as the shared mind's rows make them (edges_seed), for a refresh to take where
    /// its row is the same row at the same generation, read in the same context — the same function of the same inputs
    seed: Option<Rc<Seed>>,
    /// (the seed taken, a concept's own read, an unchanged row whose context answers changed)
    pub(crate) seed_counts: [u64; 3],
    /// seconds: (refresh: the context read, refresh: the concepts read, the union, the Python set made)
    pub(crate) secs: [f64; 4],
    pub(crate) read_secs: f64,   // (the concepts read anew: their seconds and cells)
    pub(crate) read_cells: u64,
}

/// what edges_seed computed: each concept's (row, its generation, the context's answers it took, contribution and funding sums)
pub(crate) struct Seed {
    per: FxMap<u32, (u32, u32, Vec<Dep>, Contribution)>,
}

/// a concept's contribution (none: it gives no edge) and its funding sums
type Contribution = (Option<Rc<SetSim>>, Funds);

/// a concept's funding sums: (relation, other's concept) -> funding (shared, not copied)
type Funds = Rc<FxMap<(u32, u32), f64>>;

/// one answer a contribution took from the context, in the order it asked: (0: the held-regions test of a causal cell, of this name;
/// 1: this id inert; 2: this id stored, the answer)
type Dep = (u8, u32, bool);

/// the held-regions test (hx) of a causal cell: the name (the cause's end) under a region held
fn hx_of(core: &Core, ctx: &Ctx, name: u32) -> bool {
    match &ctx.held {
        Some(h) => {
            let n = core.ids.s(name);
            n.match_indices('_').any(|(k, _)| h.contains(&n[..k]))
        }
        None => false,
    }
}

/// whether every answer a seeded contribution took from the context is the same in this one
fn deps_hold(core: &Core, ctx: &Ctx, deps: &[Dep]) -> bool {
    deps.iter().all(|&(k, id, v)| match k {
        0 => hx_of(core, ctx, id) == v,
        1 => ctx.inert.contains(id) == v,
        _ => ctx.stored.contains(id) == v,
    })
}

/// the context a contribution is read in
struct Ctx {
    inert: IdBits,
    stored: IdBits,
    held: Option<FxSet<String>>,
    shape: Vec<u32>,
    causes: u32,
    caused_by: u32,
}

/// a concept's contribution (the edges it gives Abstract, as the set Python makes, simulated) and its funding sums, from its row
fn contribution(core: &mut Core, py: Python<'_>, ctx: &Ctx, c: u32, row: u32, mut deps: Option<&mut Vec<Dep>>)
                -> PyResult<Contribution> {
    let mut out = SetSim::default();
    let mut ix: FxMap<(u32, u32), f64> = FxMap::default();
    let cells: Vec<(u32, u32, [f64; 3])> = core.reg.row_rels(row).collect();
    for (r, o, e) in cells {
        let oc = core.ids.co_or_self(o);
        let v = ix.entry((r, oc)).or_insert(0.0);
        *v = *v + e[0] + e[2] + 0.5 * e[1];   // (ix.get(k, 0) + ...: from Python's int 0, the same float)
        let f = e[0] + e[2] + 0.5 * e[1];
        let hx = if 0.0 < f && (r == ctx.causes || r == ctx.caused_by) {
            let name = if r == ctx.caused_by { c } else { o };
            let v = hx_of(core, ctx, name);
            if let Some(d) = deps.as_deref_mut() {
                d.push((0, name, v));
            }
            v
        } else {
            false
        };
        if (f < 1.0 && !hx) || core.ids.s(o).starts_with('[') {
            continue;
        }
        // (inert(o), inert(c), stored(o): asked in this order, each only if the one before said no — each answer kept, for the seed)
        let mut skip = false;
        for (k, id) in [(1u8, o), (1, c), (2, o)] {
            let v = if k == 1 { ctx.inert.contains(id) } else { ctx.stored.contains(id) };
            if let Some(d) = deps.as_deref_mut() {
                d.push((k, id, v));
            }
            if v {
                skip = true;
                break;
            }
        }
        if skip {
            continue;
        }
        let (c_, o_) = (core.ids.co_or_self(c), oc);
        if c_ == o_ {
            continue;
        }
        let key = if r == ctx.caused_by {
            Some((ctx.causes, o_, c_))
        } else if ctx.shape.contains(&r) {
            Some((r, c_, o_))
        } else {
            None
        };
        if let Some((r_, a_, b_)) = key {
            let Core { etab, ids, .. } = core;
            let i = etab.edge(py, ids, r_, a_, b_)?;
            out.add(etab.edges[i as usize].h, i);
        }
    }
    Ok((if out.len() == 0 { None } else { Some(Rc::new(out)) }, Rc::new(ix)))
}

/// the snapshot (inert, stored) and the context, as _edge_refresh reads them
fn context<'py>(core: &mut Core, py: Python<'py>, und: &Bound<'py, PyAny>) -> PyResult<(Bound<'py, PyAny>, Ctx)> {
    let frozenset = py.import_bound("builtins")?.getattr("frozenset")?;
    let ud: Bound<'py, PyDict> = und.getattr("__dict__")?.downcast_into()?;
    let stored = match ud.get_item("dormant_rel")? { Some(s) if s.is_truthy()? => s, _ => PyDict::new_bound(py).into_any() };
    let inert = und.getattr("inert")?;
    let snap = PyTuple::new_bound(py, [frozenset.call1((&inert,))?, frozenset.call1((&stored,))?]).into_any();
    let mind = und.getattr("mind")?;
    let held: Option<FxSet<String>> = if flag(&mind.getattr("p")?, "held_edges")? {
        let terr = mind.getattr("territory")?;
        if terr.is_none() { None } else {
            let rows: Vec<String> = terr.getattr("rows")?.iter()?.map(|x| x?.extract()).collect::<PyResult<_>>()?;
            if rows.is_empty() { None } else { Some(rows.into_iter().collect()) }
        }
    } else {
        None
    };
    let ctx = Ctx {
        inert: strs(&inert, &mut core.ids)?.into_iter().collect(),
        stored: strs(&stored, &mut core.ids)?.into_iter().collect(),
        held,
        shape: ["causes", "conditions", "role", "enables", "prevents", "forces", "reaches"].map(|r| core.ids.id(r)).to_vec(),
        causes: core.ids.id("causes"),
        caused_by: core.ids.id("caused_by"),
    };
    Ok((snap, ctx))
}

/// R7: the seed — every concept's contribution and funding sums from the rows as they stand (the shared mind's, before the
/// partitions part ways), with the context they were read in. -> the concepts seeded
pub(crate) fn seed<'py>(core: &mut Core, py: Python<'py>, und: &Bound<'py, PyAny>) -> PyResult<usize> {
    let (_, ctx) = context(core, py, und)?;
    let mut per = FxMap::default();
    for c in core.reg.concepts().collect::<Vec<_>>() {
        let row = core.reg.row_of(c).expect("a concept's row");
        let mut deps = vec![];
        let x = contribution(core, py, &ctx, c, row, Some(&mut deps))?;
        per.insert(c, (row, core.reg.gen(row), deps, x));
    }
    let n = per.len();
    core.edges.seed = Some(Rc::new(Seed { per }));
    Ok(n)
}

/// the set edges() last made, held (a clone of the state doesn't carry it)
pub(crate) struct LastSet(Py<PySet>);

impl Clone for LastSet {
    fn clone(&self) -> Self {
        Python::with_gil(|py| LastSet(self.0.clone_ref(py)))
    }
}

impl EdgeTable {
    fn edge(&mut self, py: Python<'_>, core_ids: &Ids, r: u32, a: u32, b: u32) -> PyResult<u32> {
        if let Some(&i) = self.index.get(&(r, a, b)) {
            return Ok(i);
        }
        let t = PyTuple::new_bound(py, [core_ids.s(r), core_ids.s(a), core_ids.s(b)]);
        let h = t.hash()? as i64;
        let i = self.edges.len() as u32;
        self.edges.push(Edge { t: t.unbind(), h, r, a, b });
        self.index.insert((r, a, b), i);
        Ok(i)
    }
}

impl EdgeState {
    /// the links of `edges` if it is the last set edges() made, as it was made: (relation, a, b, its tuple) in its iteration order
    pub(crate) fn links_of<'py>(&self, py: Python<'py>, tab: &EdgeTable, edges: &Bound<'py, PyAny>) -> Option<Vec<EdgeLink<'py>>> {
        let (s, added) = self.last.as_ref()?;
        if !s.0.bind(py).is(edges) || s.0.bind(py).len() != added.len() {
            return None;
        }
        let mut sim = SetSim::default();
        for &i in added {
            sim.add(tab.edges[i as usize].h, i);
        }
        Some(sim.iter().map(|(_, i)| {
            let e = &tab.edges[i as usize];
            (e.r, e.a, e.b, e.t.bind(py).clone().into_any())
        }).collect())
    }
    /// funding_index's view: (concept, relation, other's concept) -> funding
    pub(crate) fn fund(&self, c: u32, r: u32, o: u32) -> Option<f64> {
        self.fund.get(&c)?.get(&(r, o)).copied()
    }
}

/// Understanding._edge_refresh in the core. -> the Python cache (dirty, snap, gen)
pub(crate) fn refresh<'py>(core: &mut Core, py: Python<'py>, und: &Bound<'py, PyAny>) -> PyResult<Bound<'py, PyAny>> {
    let molecules = py.import_bound("molecules")?;
    let ec = molecules.getattr("_EDGE_CACHE")?;
    let cache = ec.call_method1("get", (und,))?;
    let t0 = std::time::Instant::now();
    let (snap, ctx) = context(core, py, und)?;
    core.edges.secs[0] += t0.elapsed().as_secs_f64();
    let t1 = std::time::Instant::now();
    let full = cache.is_none() || !core.edges.built || !cache.get_item("snap")?.eq(&snap)?;
    let (cache, todo): (Bound<'py, PyAny>, Vec<u32>) = if full {
        let gen: i64 = if cache.is_none() { 0 } else { cache.get_item("gen")?.extract::<i64>()? + 1 };
        let c = PyDict::new_bound(py);
        c.set_item("dirty", PySet::empty_bound(py)?)?;
        c.set_item("snap", &snap)?;
        c.set_item("gen", gen)?;
        ec.set_item(und, &c)?;
        core.etab.epochs += 1;
        let e = &mut core.edges;
        e.contrib = OrdMap::default();
        e.fund.clear();
        e.epoch = core.etab.epochs;
        e.built = true;
        e.union = None;
        (c.into_any(), core.reg.concepts().collect())
    } else {
        let todo: Vec<u32> = strs(&cache.get_item("dirty")?, &mut core.ids)?;   // (the dirty set's own order)
        if todo.is_empty() {
            return Ok(cache);
        }
        (cache, todo)
    };
    // R7: the seed, where it was read in this context (the same snapshot, the same regions held)
    let seed = core.edges.seed.clone();
    for c in todo {
        let Some(row) = core.reg.row_of(c) else {
            core.edges.contrib.remove(&c);
            core.edges.fund.remove(&c);
            continue;
        };
        let hit = seed.as_ref().and_then(|sd| sd.per.get(&c))
            .filter(|x| x.0 == row && x.1 == core.reg.gen(row) && deps_hold(core, &ctx, &x.2));
        if seed.is_some() && hit.is_none() && seed.as_ref().is_some_and(|sd| sd.per.get(&c).is_some_and(|x| x.0 == row && x.1 == core.reg.gen(row))) {
            core.edges.seed_counts[2] += 1;   // (the row unchanged, an answer of the context not)
        }
        let tc = std::time::Instant::now();
        let (out, ix) = match hit {
            Some((_, _, _, x)) => {
                core.edges.seed_counts[0] += 1;
                x.clone()   // (the same row at the same generation: the seed's, as computed)
            }
            None => {
                core.edges.seed_counts[1] += 1;
                let x = contribution(core, py, &ctx, c, row, None)?;
                core.edges.read_secs += tc.elapsed().as_secs_f64();
                core.edges.read_cells += core.reg.rows[row as usize].map.len() as u64;
                x
            }
        };
        let e = &mut core.edges;
        match out {
            None => {
                e.contrib.remove(&c);
            }
            Some(out) => {
                e.contrib.insert(c, out);
            }
        }
        e.fund.insert(c, ix);
    }
    cache.set_item("dirty", PySet::empty_bound(py)?)?;
    cache.set_item("gen", cache.get_item("gen")?.extract::<i64>()? + 1)?;
    core.edges.secs[1] += t1.elapsed().as_secs_f64();
    Ok(cache)
}

/// Understanding.edges (not _FULL_EDGES): the contributions' union less the conditions links onto an enabled / prevented end — a new
/// Python set each call, made by Python's adds in the union's own order
pub(crate) fn edges<'py>(core: &mut Core, py: Python<'py>, und: &Bound<'py, PyAny>) -> PyResult<Bound<'py, PySet>> {
    let cache = refresh(core, py, und)?;
    let at = (core.edges.epoch, cache.get_item("gen")?.extract::<i64>()?);
    let t2 = std::time::Instant::now();
    let e = &mut core.edges;
    if e.union.as_ref().is_none_or(|u| u.0 != at) {
        let mut u = SetSim::default();
        for (_, s) in e.contrib.iter() {
            u.merge(s);
        }
        e.union = Some((at, u.iter().map(|x| x.1).collect()));
    }
    let order = &e.union.as_ref().unwrap().1;
    let tab = &core.etab;
    let (enables, prevents, conditions) = (core.ids.get("enables"), core.ids.get("prevents"), core.ids.get("conditions"));
    let polar: FxSet<u32> = order.iter().map(|&i| &tab.edges[i as usize])
        .filter(|x| Some(x.r) == enables || Some(x.r) == prevents).map(|x| x.b).collect();
    e.secs[2] += t2.elapsed().as_secs_f64();
    let t3 = std::time::Instant::now();
    let out = PySet::empty_bound(py)?;
    let mut added = Vec::with_capacity(order.len());
    for &i in order {
        let x = &tab.edges[i as usize];
        if !(Some(x.r) == conditions && polar.contains(&x.b)) {
            out.add(x.t.bind(py))?;
            added.push(i);
        }
    }
    e.last = Some((LastSet(out.clone().unbind()), added));
    e.secs[3] += t3.elapsed().as_secs_f64();
    Ok(out)
}

/// Understanding.funding_index (not _FULL_EDGES): a view of the funding sums, equal to another of the same cache at the same gen
pub(crate) fn funding_index(slf: &Bound<'_, Core>, und: &Bound<'_, PyAny>) -> PyResult<FundView> {
    let py = slf.py();
    let (epoch, gen) = {
        let mut core = slf.borrow_mut();
        let cache = refresh(&mut core, py, und)?;
        (core.edges.epoch, cache.get_item("gen")?.extract::<i64>()?)
    };
    Ok(FundView { core: slf.clone().unbind(), epoch, gen })
}

/// _FundingView, the core's: (concept, relation, other's concept) -> funding, read live from the sums (as Python's view reads its
/// cache's dicts); equal to another view of the same cache (epoch) at the same gen
#[pyclass(unsendable)]
pub(crate) struct FundView {
    core: Py<Core>,
    epoch: u64,
    gen: i64,
}

#[pymethods]
impl FundView {
    #[pyo3(signature = (key, default=None))]
    fn get(&self, py: Python<'_>, key: &Bound<'_, PyAny>, default: Option<PyObject>) -> PyResult<PyObject> {
        let core = self.core.bind(py).try_borrow()
            .map_err(|_| PyRuntimeError::new_err("the funding index read while the core is running"))?;
        let (c, r, o): (String, String, String) = key.extract()?;
        let v = match (core.ids.get(&c), core.ids.get(&r), core.ids.get(&o)) {
            (Some(c), Some(r), Some(o)) => core.edges.fund(c, r, o),
            _ => None,
        };
        Ok(match v {
            Some(x) => x.into_py(py),
            None => default.unwrap_or_else(|| py.None()),
        })
    }
    fn __eq__(&self, other: &Bound<'_, PyAny>) -> bool {
        other.downcast::<FundView>().is_ok_and(|o| {
            let o = o.borrow();
            o.core.as_ptr() == self.core.as_ptr() && o.epoch == self.epoch && o.gen == self.gen
        })
    }
    #[classattr]
    const __hash__: Option<PyObject> = None;
}
