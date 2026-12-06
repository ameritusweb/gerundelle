//! The mind's Rust core, kept across ticks (Core): its ids, the SOV's records, what it keeps between tournaments, and the methods
//! the Python mind calls.

use crate::*;
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList, PyTuple};

// ---------------------------------------------------------------- the core

/// What the law's observer reads of tick 1's first support (tick1_law_run.one's sup_): the support (its keys in the dict's order), the
/// competitors and the level's bindings it was given, and the anti-wants' targets and defense as the mind held them then
pub(crate) struct Captured {
    sup: Vec<(u32, f64)>,
    comps: Py<PyAny>,
    res: Option<Py<PyAny>>,
    by: Py<PyAny>,
    defense: Py<PyAny>,
}

/// A partition's own core state (R7): what a setting's tick writes — the records, the register, the edges cache, the novelty index,
/// and the Python edge cache beside them (molecules._EDGE_CACHE[und], changed()'s dirty set; None: none made yet)
pub(crate) struct CoreState {
    rec: Records,
    reg: Register,
    edges: edges::EdgeState,
    nov: Novelty,
    py_cache: Option<Py<PyAny>>,
}

/// The mind's Rust core, kept across ticks: its ids and the SOV's records.
#[pyclass(unsendable)]
pub(crate) struct Core {
    pub(crate) ids: Ids,
    pub(crate) rec: Records,
    pub(crate) reg: Register,       // und.rel, the core's (register.rs); Python's und.rel a view of it (views.rs)
    pub(crate) names: Names,        // the Python strings and keys the views hand out
    pub(crate) edges: edges::EdgeState, // what Abstract reads of the register (R6 stage 3)
    pub(crate) etab: edges::EdgeTable,  // every edge met (shared by the partitions)
    pub(crate) base: Option<CoreState>, // the shared mind's state while a partition is in (R7)
    pub(crate) parts: Vec<(String, CoreState)>, // the partitions' states, in the order they were made
    pub(crate) cur: Option<String>,
    pub(crate) cap_want: bool,          // (R7: the next tournament's first support kept, for the law: capture_support)
    pub(crate) cap: Option<Captured>,
    pub(crate) solver: Option<Py<PyAny>>, // (the solved setting: called at the think's next tournament, in rounds)
    pub(crate) solver_keep: bool,         // (armed for every think's tournament until disarmed)
    pub(crate) solved: Option<Py<PyAny>>,
    pub(crate) me: Option<Py<Core>>, // the core's own handle (adopt_register): the views it makes hold it
    pub(crate) mols: Mols,
    pub(crate) links: FxMap<usize, (Py<PyAny>, [u32; 3])>, // an edge tuple (held) -> its ids, as analogy's structures read it
    pub(crate) nov: Novelty,
    pub(crate) terr: Option<territory::Snap>, // the territory's rows for this think (R4)
    pub(crate) time: Timings,
}

/// Where the core's time goes (seconds), for the measurements each optimization rests on.
#[derive(Default)]
pub(crate) struct Timings {
    pub(crate) read: f64,       // a tournament reading the mind
    pub(crate) run: f64,        // the tournament
    pub(crate) out: f64,        // the levels written back
    pub(crate) split: [f64; 3], // of the reading: the records' pass, the relations' validation, Tick::read
    pub(crate) body: [f64; 11], // think's body, by part (Core.body_split)
    pub(crate) structs: [f64; 4], // analogy's structures: sync, the edges read, components, cores (Core.struct_split)
    pub(crate) st: Stats,       // inside the tournament
}

pub(crate) fn load_rows(rec: &mut Records, together: bool, d: &Bound<'_, PyAny>, ids: &mut Ids) -> PyResult<()> {
    let d: Bound<'_, PyDict> = d.clone().downcast_into()?;
    for (a, row) in d.iter() {
        let ai = ids.id(&a.extract::<String>()?);
        let row: Bound<'_, PyDict> = row.downcast_into()?;
        let mut cols = Vec::with_capacity(row.len());
        for (b, x) in row.iter() {
            cols.push((ids.id(&b.extract::<String>()?), x.extract::<i64>()?));
        }
        rec.load_row(together, ai, &cols);
    }
    Ok(())
}

impl Core {
    /// Mind.levels_of(comps): the levels in Rust, and as Python's.
    pub(crate) fn run_levels<'py>(&mut self, py: Python<'py>, mind: &Bound<'py, PyAny>, comps: &Bound<'py, PyAny>)
                       -> PyResult<(Vec<Level>, Bound<'py, PyList>)> {
        self.run_levels_think(py, mind, comps, false)
    }

    /// run_levels; `think`: the tournament think's body runs (the solver's, if armed)
    pub(crate) fn run_levels_think<'py>(&mut self, py: Python<'py>, mind: &Bound<'py, PyAny>, comps: &Bound<'py, PyAny>, think: bool)
                       -> PyResult<(Vec<Level>, Bound<'py, PyList>)> {
        let t0 = std::time::Instant::now();
        self.rec.ensure_pass(get::<i64>(mind, "t")?);
        let ta = std::time::Instant::now();
        let tb = ta;
        self.time.split[0] += (ta - t0).as_secs_f64();
        let mut m = Tick::read(&mut self.ids, &self.rec, &self.reg, &mut self.mols, mind)?;
        self.time.split[2] += tb.elapsed().as_secs_f64();
        m.capture = self.cap_want;
        let mut cs = vec![];
        for o in comps.iter()? {
            let o = o?;
            let id = m.ids.id(&get::<String>(&o, "id")?);
            cs.push(match m.slot.get(&id) {
                Some(&k) => k,
                None => Tick::read_mol(&mut m.pool, m.ids, m.mols, &o)?,
            });
        }
        let t1 = std::time::Instant::now();
        let solver = if !think { None } else if self.solver_keep { self.solver.as_ref().map(|s| s.clone_ref(py)) } else { self.solver.take() };
        if solver.is_some() {
            m.terms_on = true;
        }
        let mut levels = levels_of(&mut m, cs.clone())?;
        if let Some(solver) = solver {   // (the solved setting: the terms out, each variant's levels run on this same tick's state)
            m.terms_on = false;
            m.parts = None;
            let terms = terms_py(py, &mut m)?;
            let last = levels.last().map(|l| l.winners.iter().map(|&i| m.ids.s(i).to_string()).collect::<Vec<_>>()).unwrap_or_default();
            let info = PyDict::new_bound(py);
            info.set_item("terms", terms)?;
            info.set_item("scale", m.terms_scale)?;
            info.set_item("winners", last)?;
            let base = PyList::empty_bound(py);   // (the tick's own levels: each level's winners and bids)
            for l in &levels {
                let d = PyDict::new_bound(py);
                let b = PyDict::new_bound(py);
                for &i in &l.bids.keys {
                    b.set_item(m.ids.s(i), l.bids.vals[&i])?;
                }
                d.set_item("winners", l.winners.iter().map(|&i| m.ids.s(i).to_string()).collect::<Vec<_>>())?;
                d.set_item("bids", b)?;
                base.append(d)?;
            }
            info.set_item("levels", base)?;
            info.set_item("knobs", (m.p.t_, m.p.w_pred, m.p.aversion, m.p.w_support))?;
            let out = PyList::empty_bound(py);
            info.set_item("results", &out)?;
            let p0 = (m.p.t_, m.p.w_pred, m.p.aversion, m.p.w_support);
            let mut kept: Vec<Option<Vec<Level>>> = vec![];
            let mut chosen: Option<usize> = None;
            loop {
            let resp = solver.bind(py).call1((&info,))?;
            if resp.is_none() {
                break;
            }
            if let Ok(i) = resp.extract::<usize>() {
                chosen = Some(i);
                break;
            }
            for v in resp.iter()? {
                let v = v?;
                let (t_, w_pred, aversion, w_support, dfn): (f64, f64, f64, f64, Bound<'_, PyAny>) =
                    (v.get_item(0)?.extract()?, v.get_item(1)?.extract()?, v.get_item(2)?.extract()?, v.get_item(3)?.extract()?, v.get_item(4)?);
                let knobs: Vec<(String, f64)> = if v.len()? > 5 {   // (any other knob of the tournament's, by name: the sixth element)
                    v.get_item(5)?.call_method0("items")?.iter()?.map(|kv| kv?.extract()).collect::<PyResult<_>>()?
                } else {
                    vec![]
                };
                let p_all = m.p.clone();
                let mut ov = vec![];
                for kv in dfn.call_method0("items")?.iter()? {
                    let (k, x): (String, f64) = kv?.extract()?;
                    ov.push((m.ids.id(&k), x));
                }
                (m.p.t_, m.p.w_pred, m.p.aversion, m.p.w_support) = (t_, w_pred, aversion, w_support);
                for (k, x) in &knobs {
                    *m.p.knob(k)? = *x;
                }
                m.defense_override = Some(ov);
                m.terms_on = true;
                let lv = levels_of(&mut m, cs.clone());
                m.terms_on = false;
                m.parts = None;
                (m.p.t_, m.p.w_pred, m.p.aversion, m.p.w_support) = p0;
                m.p = p_all;   // (every knob back as the tick read it)
                m.defense_override = None;
                let lv = lv?;
                let r = PyDict::new_bound(py);
                let bids_of = |l: &Level| -> PyResult<Bound<'_, PyDict>> {
                    let b = PyDict::new_bound(py);
                    for &i in &l.bids.keys {
                        b.set_item(m.ids.s(i), l.bids.vals[&i])?;
                    }
                    Ok(b)
                };
                if let Some(l) = lv.last() {
                    r.set_item("winners", l.winners.iter().map(|&i| m.ids.s(i).to_string()).collect::<Vec<_>>())?;
                    r.set_item("bids", bids_of(l)?)?;
                }
                let all = PyList::empty_bound(py);   // (every level: its winners and bids)
                for l in &lv {
                    let d = PyDict::new_bound(py);
                    d.set_item("winners", l.winners.iter().map(|&i| m.ids.s(i).to_string()).collect::<Vec<_>>())?;
                    d.set_item("bids", bids_of(l)?)?;
                    all.append(d)?;
                }
                r.set_item("levels", all)?;
                r.set_item("terms", terms_py(py, &mut m)?)?;   // (the variant's own terms: its levels' entrants under its knobs)
                out.append(r)?;
                kept.push(Some(lv));
            }
            }
            if let Some(i) = chosen {   // (that variant's levels: the tick's)
                levels = kept.get_mut(i).and_then(|x| x.take()).ok_or_else(|| fail(format!("the solver chose result {i} of {}", out.len())))?;
                info.set_item("chosen", i)?;
            }
            self.solved = Some(info.clone().into_any().unbind());
        }
        let t2 = std::time::Instant::now();
        let captured = m.captured.take().map(|s| s.keys.iter().map(|&k| (k, s.vals[&k])).collect::<Vec<_>>());
        self.time.st.add(&m.st);
        let s = |i: u32| m.ids.s(i);
        let bind = |b: Bind| match b {
            Bind::None => PyTuple::new_bound(py, ["none"]),
            Bind::Edge(a, c) => PyTuple::new_bound(py, ["edge", s(a), s(c)]),
            Bind::Partner(p) => PyTuple::new_bound(py, ["partner", s(p)]),
        };
        let out = PyList::empty_bound(py);
        for lv in &levels {
            let d = PyDict::new_bound(py);
            let res = PyDict::new_bound(py);
            for &(i, b) in &lv.res {
                res.set_item(s(i), bind(b))?;
            }
            let edges = PyDict::new_bound(py);
            for &(i, (a, c)) in &lv.edges {
                edges.set_item(s(i), (s(a), s(c)))?;
            }
            let (bids, scores) = (PyDict::new_bound(py), PyDict::new_bound(py));
            for &i in &lv.bids.keys {
                bids.set_item(s(i), lv.bids.vals[&i])?;
            }
            for &i in &lv.scores.keys {
                scores.set_item(s(i), lv.scores.vals[&i])?;
            }
            d.set_item("res", res)?;
            d.set_item("edges", edges)?;
            d.set_item("bids", bids)?;
            d.set_item("scores", scores)?;
            d.set_item("winners", PyList::new_bound(py, lv.winners.iter().map(|&i| s(i))))?;
            d.set_item("flood", lv.flood)?;
            out.append(d)?;
        }
        self.time.read += (t1 - t0).as_secs_f64();
        self.time.run += (t2 - t1).as_secs_f64();
        self.time.out += t2.elapsed().as_secs_f64();
        if let Some(sup) = captured {   // (R7: tick 1's first support, for the law)
            let md: Bound<'_, PyDict> = mind.getattr("__dict__")?.downcast_into()?;
            let none = || py.None();
            self.cap = Some(Captured {
                sup,
                comps: PyList::new_bound(py, comps.iter()?.collect::<PyResult<Vec<_>>>()?).into_any().unbind(),
                res: if out.len() > 0 { Some(out.get_item(0)?.get_item("res")?.unbind()) } else { None },
                by: md.get_item("anti_targets_by")?.map_or_else(none, |x| x.unbind()),
                defense: md.get_item("anti_defense")?.map_or_else(none, |x| x.unbind()),
            });
            self.cap_want = false;
        }
        Ok((levels, out))
    }

}

/// the terms the tick kept (taken), as Python dicts
fn terms_py<'py>(py: Python<'py>, m: &mut Tick) -> PyResult<Bound<'py, PyList>> {
    let terms = PyList::empty_bound(py);
    for t in std::mem::take(&mut m.terms) {
        let d = PyDict::new_bound(py);
        d.set_item("level", t.level)?;
        d.set_item("id", m.ids.s(t.id))?;
        d.set_item("key", m.ids.s(m.ids.co_or_base(t.id)))?;
        d.set_item("act", t.act)?;
        d.set_item("smax", t.smax)?;
        d.set_item("tension", t.tension)?;
        d.set_item("forward", t.forward)?;
        d.set_item("after", t.after)?;
        d.set_item("parts", t.parts.to_vec())?;
        d.set_item("bid", t.bid)?;
        terms.append(d)?;
    }
    Ok(terms)
}

impl Core {
    /// Understanding.level(c), read in the core (its callers inside a think hold the core: Python's level calls funding, the core's):
    /// the mean over RELS of min(1, funding(c, r) / sov_m0), summed in RELS' order as Python sums it
    pub(crate) fn level_native(&self, und: &Bound<'_, PyAny>, c: &str) -> PyResult<f64> {
        let p = und.getattr("mind")?.getattr("p")?;
        let (told, m0): (f64, f64) = (get(&p, "credulity")?, get(&p, "sov_m0")?);
        let Some(ci) = self.ids.get(c) else { return Ok(0.0) };
        let mut total = 0.0f64;
        for rel in understanding::RELS {
            let ri = self.ids.get(rel).unwrap_or(NONE);
            let cond = rel == "conditions";
            let alt = if cond { self.ids.get("conditioned_by").unwrap_or(NONE) } else { NONE };
            let acted = if cond {
                und.getattr("__dict__")?.downcast_into::<PyDict>()?.get_item("acted_on")?.filter(|a| a.is_truthy().unwrap_or(true))
            } else {
                None
            };
            let mut s = 0.0f64;
            for (_, o, e) in self.reg.rels(ci).filter(|x| x.0 == ri || x.0 == alt) {
                if let Some(a) = &acted {
                    if a.contains((c, self.ids.s(o)))? {
                        continue;
                    }
                }
                s += e[0] + e[2] + told * e[1];
            }
            total += (s / m0).min(1.0);
        }
        Ok(total / understanding::RELS.len() as f64)
    }

    /// the state the core holds now, moved out (the Python edge cache taken from _EDGE_CACHE)
    fn take_state(&mut self, und: &Bound<'_, PyAny>) -> PyResult<CoreState> {
        let ec = und.py().import_bound("molecules")?.getattr("_EDGE_CACHE")?;
        let c = ec.call_method1("pop", (und, und.py().None()))?;
        Ok(CoreState {
            rec: std::mem::take(&mut self.rec),
            reg: std::mem::take(&mut self.reg),
            edges: std::mem::take(&mut self.edges),
            nov: std::mem::take(&mut self.nov),
            py_cache: if c.is_none() { None } else { Some(c.unbind()) },
        })
    }
    fn put_state(&mut self, und: &Bound<'_, PyAny>, s: CoreState) -> PyResult<()> {
        let ec = und.py().import_bound("molecules")?.getattr("_EDGE_CACHE")?;
        if let Some(c) = s.py_cache {
            ec.set_item(und, c)?;
        }
        self.rec = s.rec;
        self.reg = s.reg;
        self.edges = s.edges;
        self.nov = s.nov;
        Ok(())
    }
    /// a copy of the state the core holds now (a new partition's, from the shared mind's): the Python edge cache copied as a dict
    /// with its own dirty set; the novelty index made again on first use (it is a tick's, from the partition's pool)
    fn clone_state(&self, und: &Bound<'_, PyAny>) -> PyResult<CoreState> {
        let py = und.py();
        let c = py.import_bound("molecules")?.getattr("_EDGE_CACHE")?.call_method1("get", (und,))?;
        let py_cache = if c.is_none() { None } else {
            let d = c.call_method0("copy")?;
            d.set_item("dirty", py.import_bound("builtins")?.getattr("set")?.call1((c.get_item("dirty")?,))?)?;
            Some(d.unbind())
        };
        Ok(CoreState { rec: self.rec.clone(), reg: self.reg.clone(), edges: self.edges.clone(), nov: Novelty::default(), py_cache })
    }
}

#[pymethods]
impl Core {
    /// the solved setting: the solver called at the next tournament (with its last level's terms; it returns the variants to run:
    /// [(T, w_pred, aversion, w_support, defense dict)])
    #[pyo3(signature = (solver, persistent=false))]
    fn arm_solver(&mut self, solver: Py<PyAny>, persistent: bool) {
        self.solver = Some(solver);
        self.solver_keep = persistent;
        self.solved = None;
    }

    /// the solver let go (a persistent one: stage 2 over)
    fn disarm_solver(&mut self) {
        self.solver = None;
        self.solver_keep = false;
    }

    /// what the armed tournament's variants made: [{"winners": [...], "bids": {...}}], or None
    fn solved(&mut self, py: Python<'_>) -> PyObject {
        self.solved.take().unwrap_or_else(|| py.None())
    }

    /// R7: the next tournament's first support kept (the law's observer, tick1_law_run.one's sup_, reads it after the tick)
    fn capture_support(&mut self) {
        self.cap_want = true;
        self.cap = None;
    }

    /// what capture_support kept: (support dict, competitors list, level 0's res, anti_targets_by, anti_defense), or None
    #[allow(clippy::type_complexity)]
    fn captured<'py>(&mut self, py: Python<'py>) -> PyResult<Option<(Bound<'py, PyDict>, PyObject, PyObject, PyObject, PyObject)>> {
        let Some(c) = self.cap.take() else { return Ok(None) };
        let sup = PyDict::new_bound(py);
        for (k, v) in &c.sup {
            sup.set_item(self.ids.s(*k), *v)?;
        }
        Ok(Some((sup, c.comps, c.res.unwrap_or_else(|| py.None()), c.by, c.defense)))
    }

    /// R7: a partition in — its own state (made from the shared mind's at its first switch-in), the shared mind's kept aside
    fn part_in(&mut self, und: &Bound<'_, PyAny>, name: &str) -> PyResult<()> {
        if self.cur.is_some() {
            return Err(fail("part_in: a partition is in already".into()));
        }
        let s = match self.parts.iter().position(|(n, _)| n == name) {
            Some(i) => self.parts.remove(i).1,
            None => self.clone_state(und)?,
        };
        let base = self.take_state(und)?;
        self.base = Some(base);
        self.put_state(und, s)?;
        self.cur = Some(name.to_string());
        Ok(())
    }

    /// R7: the partition out, its state kept; the shared mind's back
    fn part_out(&mut self, und: &Bound<'_, PyAny>) -> PyResult<()> {
        let Some(name) = self.cur.take() else { return Ok(()) };
        let s = self.take_state(und)?;
        self.parts.push((name, s));
        let base = self.base.take().expect("the shared mind's state");
        self.put_state(und, base)
    }

    /// R7: the chosen partition's state made the shared mind's; every other partition's new relations (lived or worked out there, not in
    /// the shared mind: e[0] + e[2] above the shared record's) returned, for Understanding.add_imagined — the partitions in the order
    /// they were made, each register in its order. The partitions are gone after.
    fn part_commit(&mut self, und: &Bound<'_, PyAny>, name: &str) -> PyResult<Vec<(String, String, String)>> {
        if self.cur.is_some() {
            return Err(fail("part_commit: switch the partition out first".into()));
        }
        let i = self.parts.iter().position(|(n, _)| n == name).ok_or_else(|| fail(format!("part_commit: no partition {name}")))?;
        let chosen = self.parts.remove(i).1;
        let mut imagined = vec![];
        for (_, p) in &self.parts {
            for c in p.reg.concepts() {
                for (r, o, e) in p.reg.rels(c) {
                    let be = self.reg.get(c, r, o).unwrap_or([0.0; 3]);
                    if e[0] + e[2] > be[0] + be[2] {
                        imagined.push((self.ids.s(c).to_string(), self.ids.s(r).to_string(), self.ids.s(o).to_string()));
                    }
                }
            }
        }
        self.parts.clear();
        let _ = self.take_state(und)?;
        self.put_state(und, chosen)?;
        Ok(imagined)
    }

    /// R7: the partitions let go, the shared mind's state kept
    fn part_drop(&mut self, und: &Bound<'_, PyAny>) -> PyResult<()> {
        self.part_out(und)?;
        self.parts.clear();
        Ok(())
    }

    /// R7's check: a digest of the state the core holds (the register in its order, every record), to see the shared mind unchanged
    fn state_digest(&self) -> String {
        use std::hash::{Hash, Hasher};
        let mut h = std::collections::hash_map::DefaultHasher::new();
        for c in self.reg.concepts() {
            self.ids.s(c).hash(&mut h);
            for (r, o, e) in self.reg.rels(c) {
                (self.ids.s(r), self.ids.s(o), e.map(f64::to_bits)).hash(&mut h);
            }
        }
        let (a, f, t, p) = self.rec.dump();
        let s = |i: u32| self.ids.s(i).to_string();
        let mut a: Vec<(String, i64)> = a.into_iter().map(|(k, n)| (s(k), n)).collect();
        let mut f: Vec<(String, String, i64)> = f.into_iter().map(|(x, y, n)| (s(x), s(y), n)).collect();
        let mut t: Vec<(String, String, i64)> = t.into_iter().map(|(x, y, n)| (s(x), s(y), n)).collect();
        let mut p: Vec<(String, String)> = p.into_iter().map(|(x, y)| (s(x), s(y))).collect();
        a.sort();
        f.sort();
        t.sort();
        p.sort();
        (a, f, t, p).hash(&mut h);
        format!("{:016x}", h.finish())
    }
    /// Read once from the mind: the SOV's records (with Params.kind_counts its options' old records already let go:
    /// Understanding.drop_option_records, which the caller runs first).
    #[new]
    pub(crate) fn new(mind: &Bound<'_, PyAny>) -> PyResult<Self> {
        let p = mind.getattr("p")?;
        let und = mind.getattr("understanding")?;
        let kind_counts = flag(&p, "kind_counts")?;
        let mut ids = Ids::new(kind_counts);
        let dd: Bound<'_, PyDict> = und.getattr("__dict__")?.downcast_into()?;
        // (v4: only with Params.kind_counts are the options' raw records let go first; the site's mind, without it, keeps them and the
        //  records are read by the options' own names, ids.qk the identity)
        if kind_counts && !dd.get_item("_option_records_dropped")?.map_or(Ok(false), |x| x.is_truthy())? {
            return Err(fail("Core: run Understanding.drop_option_records first".into()));
        }
        let mut rec = Records::new(flag(&p, "predecessor_evidence")?);
        let ar: Bound<'_, PyDict> = und.getattr("arrivals")?.downcast_into()?;
        for (k, v) in ar.iter() {
            rec.load_arrival(ids.id(&k.extract::<String>()?), v.extract()?);
        }
        load_rows(&mut rec, false, &und.getattr("follows")?, &mut ids)?;
        if let Some(t) = dd.get_item("together")? {
            load_rows(&mut rec, true, &t, &mut ids)?;
        }
        if let Some(t) = dd.get_item("touched")? {
            for pr in t.iter()? {
                let xs = strs(&pr?, &mut ids)?;
                if xs.len() == 2 {
                    rec.load_touched(xs[0], xs[1]);
                }
            }
        }
        rec.load_last(&strs(&und.getattr("last")?, &mut ids)?);
        Ok(Core { ids, rec, reg: Register::default(), names: Names::default(), edges: edges::EdgeState::default(), etab: edges::EdgeTable::default(),
                  base: None, parts: vec![], cur: None, cap_want: false, cap: None, solver: None, solver_keep: false, solved: None, me: None, mols: Mols::default(),
                  links: FxMap::default(), nov: Novelty::default(), terr: None, time: Timings::default() })
    }

    /// Understanding.observe's writes to the records: `now` = und.last after it.
    pub(crate) fn observe(&mut self, now: &Bound<'_, PyAny>) -> PyResult<()> {
        let now = strs(now, &mut self.ids)?;
        self.rec.observe(&mut self.ids, &now);
        Ok(())
    }

    /// Mind.novelty(m): the index made at the first question of each tick, from the pool and the boxes out of it.
    pub(crate) fn novelty(&mut self, mind: &Bound<'_, PyAny>, m: &Bound<'_, PyAny>) -> PyResult<f64> {
        let t: i64 = get(mind, "t")?;
        if !self.nov.is_built_for(t) {
            self.nov.start(t);
            let pool = Held::of(mind.getattr("pool")?)?;
            let add = |core: &mut Core, o: &Bound<'_, PyAny>| -> PyResult<()> {
                let id = mol_lists(&mut core.ids, &mut core.mols, o)?;
                let k = &core.mols[&id];
                if !core.nov.add(id, signature(id, &k.tags, &k.sites, &k.parts)) {
                    return Err(fail(format!("novelty: {} twice in the index", core.ids.s(id))));
                }
                Ok(())
            };
            for (_, x) in pool.iter() {
                add(self, &x)?;
            }
            let boxes = Held::of(mind.getattr("boxes")?)?;
            for (i, b) in boxes.iter() {
                if !pool.contains(&i)? {
                    add(self, &b.get_item("mol")?)?;
                }
            }
        }
        let id = self.ids.id(&get::<String>(m, "id")?);
        let (ids, mols) = (&mut self.ids, &mut self.mols);
        let mut own_err = None;
        let v = self.nov.novelty(id, || match mol_lists(ids, mols, m) {
            Ok(i) => {
                let k = &mols[&i];
                signature(i, &k.tags, &k.sites, &k.parts)
            }
            Err(e) => {
                own_err = Some(e);
                vec![]
            }
        });
        match own_err {
            Some(e) => Err(e),
            None => Ok(v),
        }
    }

    /// Meta.reread (Params.reread_whole): each split read in the situation again; a half in the pool whose condition no longer holds
    /// leaves with every half of its halves, and the right half comes back (keeping the strongest one's activation and sites).
    pub(crate) fn reread(&mut self, py: Python<'_>, mind: &Bound<'_, PyAny>) -> PyResult<()> {
        if !flag(&mind.getattr("p")?, "reread_whole")? {
            return Err(fail("R2: Meta.reread without Params.reread_whole is not built".into()));
        }
        let meta = mind.getattr("meta")?;
        let splits: Bound<'_, PyDict> = meta.getattr("splits")?.downcast_into()?;
        if splits.is_empty() {
            return Ok(());
        }
        let pool = Held::of(mind.getattr("pool")?)?;
        let replace = py.import_bound("dataclasses")?.getattr("replace")?;
        // the pool's order, and each id under itself and every "|"-prefix of it (i == w or i.startswith(w + "|"))
        let (mut ord, mut next): (FxMap<u32, u64>, u64) = (FxMap::default(), 0);
        let mut under: FxMap<u32, Vec<u32>> = FxMap::default();
        let index = |ids: &mut Ids, under: &mut FxMap<u32, Vec<u32>>, id: u32| {
            let s = ids.s(id).to_string();
            under.entry(id).or_default().push(id);
            for (k, _) in s.match_indices('|') {
                let p = ids.id(&s[..k]);
                under.entry(p).or_default().push(id);
            }
        };
        for (k, _) in pool.iter() {
            let id = self.ids.id(&k.extract::<String>()?);
            ord.insert(id, next);
            next += 1;
            index(&mut self.ids, &mut under, id);
        }
        // the situation (Meta.here), rebuilt only when a change to the pool touches a perceived id; each split's side in it
        let seen: IdBits = strs(&mind.getattr("perceived")?, &mut self.ids)?.into_iter().collect();
        let mut here_ = IdBits::default();
        let mut stale = true;
        for (_, sp) in splits.iter() {
            if stale {
                here_ = meta::here_bits(self, mind)?;
                stale = false;
            }
            let meta::Split { yes, no, yi, ni, side: side_yes } = meta::side_of(self, &sp, &here_)?;
            let Some(side_yes) = side_yes else { continue };
            let right = if side_yes { &yes } else { &no };
            let (ri, wi) = if side_yes { (yi, ni) } else { (ni, yi) };
            let mut gone: Vec<u32> = under.get(&wi).map_or(vec![], |v| v.iter().copied().filter(|i| ord.contains_key(i)).collect());
            if gone.is_empty() {
                continue;
            }
            gone.sort_by_key(|i| ord[i]);
            gone.dedup();
            // olds = [pool.pop(i) for i in gone]; old = max(olds, key=act): the first of the strongest
            let mut old: Option<(f64, Bound<'_, PyAny>)> = None;
            for &i in &gone {
                let k = self.ids.s(i).to_string();
                let m = pool.get_item(&k)?.ok_or_else(|| fail("reread: a half gone from the pool".into()))?;
                pool.del_item(&k)?;
                ord.remove(&i);
                stale |= seen.contains(i);
                let a: f64 = get(&m, "act")?;
                if old.as_ref().is_none_or(|o| a > o.0) {
                    old = Some((a, m));
                }
            }
            let held = under.get(&ri).is_some_and(|v| v.iter().any(|i| ord.contains_key(i)));
            if !held {
                let (_, o) = old.unwrap();
                let kw = PyDict::new_bound(py);
                kw.set_item("act", o.getattr("act")?)?;
                kw.set_item("sites", o.getattr("sites")?)?;
                let back = replace.call((right,), Some(&kw))?;
                pool.set_item(self.ids.s(ri), back)?;
                ord.insert(ri, next);
                next += 1;
                index(&mut self.ids, &mut under, ri);
                stale |= seen.contains(ri);
            }
        }
        Ok(())
    }

    /// Understanding.upkeep's retraction sweep (R3). -> (concept, relation, other) to withdraw, in the register's order
    fn retract(&mut self, mind: &Bound<'_, PyAny>) -> PyResult<Vec<(String, String, String)>> {
        understanding::retract(self, mind)
    }

    /// und.rel taken into the core (R6): its concepts, rows and records in their order, as Python's; und.rel then a view of it.
    /// Python's own containers are checked to be what the core can stand for: str concepts, (str, str) keys, lists of three floats,
    /// no row or record in two places.
    fn adopt_register(slf: &Bound<'_, Self>, und: &Bound<'_, PyAny>) -> PyResult<()> {
        let py = slf.py();
        let rel: Bound<'_, PyDict> = und.getattr("rel")?.downcast_into()
            .map_err(|_| fail("adopt_register: und.rel is not a dict (adopted already?)".into()))?;
        {
            let mut core = slf.borrow_mut();
            if core.reg.top.len() > 0 {
                return Err(fail("adopt_register: the core holds a register already".into()));
            }
            let (mut rows_seen, mut cells_seen) = (FxSet::default(), FxSet::default());
            for (c, d) in rel.iter() {
                let cs = c.downcast::<pyo3::types::PyString>().map_err(|_| fail("adopt_register: a concept that is not a str".into()))?;
                let ci = core.ids.id(cs.to_str()?);
                let d: Bound<'_, PyDict> = d.downcast_into().map_err(|_| fail("adopt_register: a row that is not a dict".into()))?;
                if !rows_seen.insert(d.as_ptr() as usize) {
                    return Err(fail("adopt_register: one row under two concepts".into()));
                }
                let row = core.reg.new_row();
                for (k, e) in d.iter() {
                    let (r, o): (String, String) = k.extract()?;
                    let e: Bound<'_, PyList> = e.downcast_into().map_err(|_| fail("adopt_register: a record that is not a list".into()))?;
                    if !cells_seen.insert(e.as_ptr() as usize) {
                        return Err(fail("adopt_register: one record in two places".into()));
                    }
                    let mut v = [0.0; 3];
                    if e.len() != 3 {
                        return Err(fail("adopt_register: a record that is not three floats".into()));
                    }
                    for (i, x) in e.iter().enumerate() {
                        if !x.is_instance_of::<pyo3::types::PyFloat>() {
                            return Err(fail("adopt_register: a record that is not three floats".into()));
                        }
                        v[i] = x.extract()?;
                    }
                    let key = (core.ids.id(&r), core.ids.id(&o));
                    let cell = core.reg.new_cell(v);
                    core.reg.set_cell(row, key, cell).map_err(fail)?;
                }
                core.reg.set_row(ci, row).map_err(fail)?;
            }
            core.me = Some(slf.clone().unbind());
        }
        und.setattr("rel", Py::new(py, RelView { core: slf.clone().unbind() })?)?;
        Ok(())
    }

    /// Understanding.add(c, rel, other, how, w=1.0) (views.rs: und_add)
    #[pyo3(signature = (und, c, rel, other, how, w=1.0))]
    #[allow(clippy::too_many_arguments)]
    fn add(&mut self, py: Python<'_>, und: &Bound<'_, PyAny>, c: Option<&str>, rel: &str, other: Option<&str>, how: &str, w: f64) -> PyResult<()> {
        views::und_add(self, py, und, c, rel, other, how, w)
    }

    /// Understanding.funding(c, rel): lived and worked-out receipts at full weight, told at credulity; the conditions slot holds
    /// conditioned_by too, less what was acted on. Python's sum: an int 0 where nothing counts.
    fn funding(&mut self, py: Python<'_>, und: &Bound<'_, PyAny>, c: &str, rel: &str) -> PyResult<PyObject> {
        let told: f64 = get(&und.getattr("mind")?.getattr("p")?, "credulity")?;
        let Some(ci) = self.ids.get(c) else { return Ok(0i64.into_py(py)) };
        let ri = self.ids.get(rel).unwrap_or(NONE);
        let cond = rel == "conditions";
        let alt = if cond { self.ids.get("conditioned_by").unwrap_or(NONE) } else { NONE };
        let acted = if cond {
            und.getattr("__dict__")?.downcast_into::<PyDict>()?.get_item("acted_on")?.filter(|a| a.is_truthy().unwrap_or(true))
        } else {
            None
        };
        let (mut s, mut n) = (0.0f64, 0usize);
        let cells: Vec<(u32, u32, [f64; 3])> = self.reg.rels(ci).filter(|x| x.0 == ri || x.0 == alt).collect();
        for (_, o, e) in cells {
            if let Some(a) = &acted {
                if a.contains((c, self.ids.s(o)))? {
                    continue;
                }
            }
            s += e[0] + e[2] + told * e[1];
            n += 1;
        }
        Ok(if n == 0 { 0i64.into_py(py) } else { s.into_py(py) })
    }

    /// anti_update's threatened: whether any of these concepts relates by one of `kinds` to one of `targets` with funding above 0
    /// (lived + worked + told x told's weight)
    fn threatened(&self, invs: &Bound<'_, PyAny>, kinds: Vec<String>, targets: &Bound<'_, PyAny>, told: f64) -> PyResult<bool> {
        let ks: Vec<u32> = kinds.iter().filter_map(|k| self.ids.get(k)).collect();
        if ks.is_empty() {
            return Ok(false);
        }
        let mut ts = FxSet::default();
        for t in targets.iter()? {
            if let Some(i) = self.ids.get(t?.downcast::<pyo3::types::PyString>()?.to_str()?) {
                ts.insert(i);
            }
        }
        for c in invs.iter()? {
            let Some(ci) = self.ids.get(c?.downcast::<pyo3::types::PyString>()?.to_str()?) else { continue };
            if self.reg.rels(ci).any(|(k, o, e)| ks.contains(&k) && ts.contains(&o) && e[0] + e[2] + told * e[1] > 0.0) {
                return Ok(true);
            }
        }
        Ok(false)
    }

    /// the concepts, in the register's order, whose row holds (r, o), but `skip` (Meta.differentiate's role pass)
    fn concepts_with(&mut self, py: Python<'_>, r: &str, o: &str, skip: &str) -> PyResult<Vec<Py<pyo3::types::PyString>>> {
        let (Some(ri), Some(oi)) = (self.ids.get(r), self.ids.get(o)) else { return Ok(vec![]) };
        let sk = self.ids.get(skip).unwrap_or(NONE);
        let cs: Vec<u32> = self.reg.top.iter()
            .filter(|&(c, &row)| c != sk && self.reg.rows[row as usize].map.contains(&(ri, oi))).map(|(c, _)| c).collect();
        Ok(cs.into_iter().map(|c| self.py_name(py, c).unbind()).collect())
    }

    /// Phases.observe (R4).
    fn phases_observe(&mut self, py: Python<'_>, mind: &Bound<'_, PyAny>, rec: &Bound<'_, PyDict>) -> PyResult<()> {
        phases::observe(self, py, mind, rec)
    }

    /// Inquiry.observe (R4).
    fn inquiry_observe(&mut self, py: Python<'_>, mind: &Bound<'_, PyAny>, rec: &Bound<'_, PyDict>) -> PyResult<()> {
        inquiry::observe(self, py, mind, rec)
    }

    /// Territory.observe (R4).
    fn territory_observe(&mut self, py: Python<'_>, mind: &Bound<'_, PyAny>, rec: &Bound<'_, PyDict>) -> PyResult<()> {
        territory::observe(self, py, mind, rec)
    }

    /// Understanding.observe up to upkeep (R3).
    fn observe_a(&mut self, py: Python<'_>, mind: &Bound<'_, PyAny>, rec: &Bound<'_, PyDict>) -> PyResult<()> {
        understanding::observe_a(self, py, mind, rec)
    }

    /// Understanding.observe after upkeep and analogize (R3).
    fn observe_b(&mut self, py: Python<'_>, mind: &Bound<'_, PyAny>, rec: &Bound<'_, PyDict>) -> PyResult<()> {
        understanding::observe_b(self, py, mind, rec)
    }

    /// Meta.observe(rec) (R3). Takes the core by handle: it calls Python's meta writers, which may reach the core again.
    fn meta_observe(slf: &Bound<'_, Self>, py: Python<'_>, mind: &Bound<'_, PyAny>, rec: &Bound<'_, PyAny>) -> PyResult<()> {
        meta_observe::observe(slf, py, mind, rec)
    }

    /// Understanding._edge_refresh (R6 stage 3: the cache the core's, edges.rs). -> the Python cache (dirty, snap, gen)
    fn edge_refresh<'py>(&mut self, py: Python<'py>, und: &Bound<'py, PyAny>) -> PyResult<Bound<'py, PyAny>> {
        edges::refresh(self, py, und)
    }

    /// Understanding.edges (R6 stage 3): a new set, in Python's order
    fn edges<'py>(&mut self, py: Python<'py>, und: &Bound<'py, PyAny>) -> PyResult<Bound<'py, pyo3::types::PySet>> {
        edges::edges(self, py, und)
    }

    /// R7: (the seed taken, a concept's own read, a refresh whose context the seed wasn't read in), this state's
    fn edges_seed_counts(&self) -> (u64, u64, u64) {
        let c = self.edges.seed_counts;
        (c[0], c[1], c[2])
    }

    /// the edges' seconds, this state's: (the context read, the concepts read, the union, the Python set made)
    fn edges_secs(&self) -> (f64, f64, f64, f64, f64, u64) {
        let s = self.edges.secs;
        (s[0], s[1], s[2], s[3], self.edges.read_secs, self.edges.read_cells)
    }

    /// R7: the edges seed from the rows as they stand (before the partitions part ways). -> the concepts seeded
    fn edges_seed(&mut self, py: Python<'_>, und: &Bound<'_, PyAny>) -> PyResult<usize> {
        edges::seed(self, py, und)
    }

    /// Understanding.funding_index (R6 stage 3): the core's view of the funding sums
    fn funding_index(slf: &Bound<'_, Self>, und: &Bound<'_, PyAny>) -> PyResult<edges::FundView> {
        edges::funding_index(slf, und)
    }

    /// analogize_all's structures over these edges: [(frozenset of its nodes, core(e))] (R3)
    fn structures<'py>(&mut self, py: Python<'py>, mind: &Bound<'py, PyAny>, edges: &Bound<'py, PyAny>) -> PyResult<Bound<'py, PyList>> {
        analogy::structures(self, py, mind, edges)
    }

    /// Understanding.evidence(c, k), from the core's records: [(relation, strength)] (a count as an int, as Python's)
    fn evidence(&mut self, py: Python<'_>, mind: &Bound<'_, PyAny>, c: &str, k: &str) -> PyResult<Vec<(String, PyObject)>> {
        let (c, k) = (self.ids.id(c), self.ids.id(k));
        let mut ev = understanding::EvView::point(self, mind, c, k)?;
        Ok(ev.full(self, c, k).into_iter().map(|x| {
            let s = if x.count { (x.strength as i64).into_py(py) } else { x.strength.into_py(py) };
            (x.rel.name().to_string(), s)
        }).collect())
    }

    /// Understanding.related(c, k), from the core's records
    fn related(&mut self, mind: &Bound<'_, PyAny>, c: &str, k: &str) -> PyResult<bool> {
        let (ci, ki) = (self.ids.id(c), self.ids.id(k));
        if ki == ci || (self.ids.concept(ki) != NONE && self.ids.concept(ki) == ci) {
            return Ok(true);
        }
        let mut ev = understanding::EvView::point(self, mind, ci, ki)?;
        Ok(!ev.full(self, ci, ki).is_empty())
    }

    /// Understanding.touch(a, b), into the core's records
    fn touch(&mut self, a: &str, b: &str) {
        let (a, b) = (self.ids.id(a), self.ids.id(b));
        self.rec.touch(&mut self.ids, a, b);
    }

    /// The records, for the check: (arrivals, follows, together as (a, b, n), touched pairs)
    #[allow(clippy::type_complexity)]
    fn records_dump(&self) -> (Vec<(String, i64)>, Vec<(String, String, i64)>, Vec<(String, String, i64)>, Vec<(String, String)>) {
        let s = |i: u32| self.ids.s(i).to_string();
        let (a, f, t, p) = self.rec.dump();
        (a.into_iter().map(|(k, n)| (s(k), n)).collect(), f.into_iter().map(|(x, y, n)| (s(x), s(y), n)).collect(),
         t.into_iter().map(|(x, y, n)| (s(x), s(y), n)).collect(), p.into_iter().map(|(x, y)| (s(x), s(y))).collect())
    }

    /// Mind.levels_of(comps) for this mind. -> the levels, as Python's (dicts res / edges / bids / scores / winners / flood).
    pub(crate) fn levels_of<'py>(&mut self, py: Python<'py>, mind: &Bound<'py, PyAny>, comps: &Bound<'py, PyAny>) -> PyResult<Bound<'py, PyList>> {
        Ok(self.run_levels(py, mind, comps)?.1)
    }

    /// Mind.think up to its observers (R2: Meta.reread, the tournament, think's own body). -> rec, for think's tail.
    pub(crate) fn think_body<'py>(&mut self, py: Python<'py>, mind: &Bound<'py, PyAny>) -> PyResult<Bound<'py, PyDict>> {
        self.terr = None;   // (the agent writes the territory's rows between thinks: the snapshot is this think's; R6 stage 1 dropped
                            //  begin_think, which let it go, and every think after read the first one's rows)
        think::body(self, py, mind)
    }

    /// seconds: (reading the mind, the tournament, writing the levels back)
    pub(crate) fn timing(&self) -> (f64, f64, f64) {
        (self.time.read, self.time.run, self.time.out)
    }

    /// analogy's structures, seconds by stage: (sync, the edges read, components, cores)
    fn struct_split(&self) -> (f64, f64, f64, f64) {
        let s = self.time.structs;
        (s[0], s[1], s[2], s[3])
    }

    /// think's body, seconds by part
    pub(crate) fn body_split(&self) -> Vec<(&'static str, f64)> {
        const PARTS: [&str; 11] = ["reread", "tournament", "reached / pairs / readouts", "prev / last_win / streaks", "filled / formed", "blocked", "close / settled", "decay", "S decay / new / hole", "reopen", "sweep / feed"];
        PARTS.iter().copied().zip(self.time.body.iter().copied()).collect()
    }

    /// the reading's seconds: (the records' pass, 0 — the relations' validation, gone with the mirror —, Tick::read)
    pub(crate) fn read_split(&self) -> (f64, f64, f64) {
        (self.time.split[0], self.time.split[1], self.time.split[2])
    }

    /// where the tournaments' time went
    pub(crate) fn stats(&self) -> String {
        let a = &self.time.st;
        format!("related {} asked; near {}; candidates {}; index {:.3}s, candidates {:.3}s, resolve {:.3}s (with candidates), \
                 support {:.3}s, bids {:.3}s, tracks {:.3}s; Python reads (count, s): relations {:?}, pulls {:?}, served {:?}",
                a.related, a.near, a.cands, a.t_index, a.t_cand, a.t_resolve, a.t_support, a.t_bids, a.t_order, a.py[0], a.py[1], a.py[2])
    }

    /// The records' sizes: (arrivals with a count, follows entries, together entries, touched pairs)
    pub(crate) fn sizes(&self) -> (usize, usize, usize, usize) {
        self.rec.sizes()
    }
}

