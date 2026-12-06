//! R3: Understanding's own work each tick, from the core's own sparse records (the core owns them: the user, 2026-11-26, "drop
//! branchmind") and its mirror of the relations (api.rs: Core.sync_rels; the Python register stays authoritative until its last writer
//! is ported).
//!
//!   EvView      what evidence reads besides the records, made once per use: the pair records exp[0], the splits, the pool's parts,
//!               the cached sides of each id asked about
//!   retract     Understanding.upkeep's sweep: the relations to withdraw, in the register's order (the caller writes them: Python's
//!               hooks run on each write)
//!   observe_a   Understanding.observe up to upkeep: what arrived, the records, roles, the SOVs working out what is at hand, the SOV
//!               molecules and their questions
//!   observe_b   after upkeep and analogize: what matters (spread over the relations' mirror), and the SOVs it cues
//!
//! The register, the pool and the questions are Python's: they are written through Python (Understanding.add, clause, dict writes) in
//! Python's order. Sets whose order is state (und.last, matters) are built with Python's own set operations in Python's sequence.

use crate::*;
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList, PySet, PyTuple};

pub(crate) const RELS: [&str; 5] = ["causes", "caused_by", "co_occurs", "role", "conditions"];

/// What evidence reads besides the records, for one use (a sweep, an observe, a question from Python).
pub(crate) struct EvView {
    exp0: FxMap<u64, [f64; 3]>,
    splits: FxMap<u32, (u32, u32)>,
    parts: FxMap<u32, Vec<u32>>,
    no_quick_no: bool,
    sides: FxMap<u32, Side>,
}

impl EvView {
    pub(crate) fn new(core: &mut Core, mind: &Bound<'_, PyAny>) -> PyResult<EvView> {
        let und = mind.getattr("understanding")?;
        let ud: Bound<'_, PyDict> = und.getattr("__dict__")?.downcast_into()?;
        let t: i64 = get(mind, "t")?;
        core.rec.ensure_pass(t);
        let exp0 = read_exp(&mind.getattr("exp")?.get_item(0)?, &mut core.ids)?;
        let splits = read_splits(&mind.getattr("meta")?, &mut core.ids)?;
        let mut parts: FxMap<u32, Vec<u32>> = FxMap::default();
        for (_, m) in Held::of(mind.getattr("pool")?)?.iter() {
            let i = mol_lists(&mut core.ids, &mut core.mols, &m)?;
            if !core.mols[&i].parts.is_empty() {
                parts.insert(i, core.mols[&i].parts.clone());
            }
        }
        let no_quick_no = ud.get_item("_no_quick_no")?.map_or(Ok(false), |x| x.is_truthy())?;
        Ok(EvView { exp0, splits, parts, no_quick_no, sides: FxMap::default() })
    }
    /// For one question (c, k): only what it reads — the pair's record, the two ids' splits, k's parts.
    pub(crate) fn point(core: &mut Core, mind: &Bound<'_, PyAny>, c: u32, k: u32) -> PyResult<EvView> {
        let py = mind.py();
        let und = mind.getattr("understanding")?;
        let ud: Bound<'_, PyDict> = und.getattr("__dict__")?.downcast_into()?;
        let t: i64 = get(mind, "t")?;
        core.rec.ensure_pass(t);
        let (cs, ks) = (core.ids.s(c).to_string(), core.ids.s(k).to_string());
        let mut exp0 = FxMap::default();
        let key = pyo3::types::PyFrozenSet::new_bound(py, [cs.as_str(), ks.as_str()].iter())?;
        if let Some(a) = mind.getattr("exp")?.get_item(0)?.downcast_into::<PyDict>()?.get_item(key)? {
            exp0.insert(pair(c, k), tri(&a)?);
        }
        let mut splits = FxMap::default();
        let meta = mind.getattr("meta")?;
        if meta.is_truthy()? {
            let sp = meta.getattr("splits")?;
            for (x, xs) in [(c, &cs), (k, &ks)] {
                if let Some(v) = sp.downcast::<PyDict>()?.get_item(xs.as_str())? {
                    let y = core.ids.id(&v.get_item("yes")?.extract::<String>()?);
                    let n = core.ids.id(&v.get_item("no")?.extract::<String>()?);
                    splits.insert(x, (y, n));
                }
            }
        }
        let mut parts = FxMap::default();
        if let Some(m) = Held::of(mind.getattr("pool")?)?.get_item(ks.as_str())? {
            let i = mol_lists(&mut core.ids, &mut core.mols, &m)?;
            parts.insert(i, core.mols[&i].parts.clone());
        }
        let no_quick_no = ud.get_item("_no_quick_no")?.map_or(Ok(false), |x| x.is_truthy())?;
        Ok(EvView { exp0, splits, parts, no_quick_no, sides: FxMap::default() })
    }
    fn side(&mut self, core: &mut Core, x: u32) -> Side {
        let splits = &self.splits;
        *self.sides.entry(x).or_insert_with(|| core.rec.side(&mut core.ids, splits, x))
    }
    fn sides(&mut self, core: &mut Core, c: u32, k: u32) -> (Side, Side) {
        (self.side(core, c), self.side(core, k))
    }
    /// Understanding.evidence(c, k)'s kinds retraction reads: [causes, caused_by, co_occurs]
    pub(crate) fn kinds(&mut self, core: &mut Core, c: u32, k: u32) -> [bool; 3] {
        let (cs, ks) = self.sides(core, c, k);
        let parts = &self.parts;
        let has_part = |k: u32, c: u32| parts.get(&k).is_some_and(|v| v.contains(&c));
        let sit = Situation { exp0: &self.exp0, has_part: &has_part, no_quick_no: self.no_quick_no };
        core.rec.evidence_kinds(&sit, &cs, &ks)
    }
    /// Understanding.evidence(c, k): [(relation, strength)] in its order
    pub(crate) fn full(&mut self, core: &mut Core, c: u32, k: u32) -> Vec<EvItem> {
        let (cs, ks) = self.sides(core, c, k);
        let parts = &self.parts;
        let has_part = |k: u32, c: u32| parts.get(&k).is_some_and(|v| v.contains(&c));
        let sit = Situation { exp0: &self.exp0, has_part: &has_part, no_quick_no: self.no_quick_no };
        core.rec.evidence_full(&sit, &cs, &ks)
    }
}


/// Understanding.upkeep's retraction sweep (Params.retract on; no liens: the lien path is not built). -> (concept, relation, other) to
/// withdraw, in the register's order
pub(crate) fn retract(core: &mut Core, mind: &Bound<'_, PyAny>) -> PyResult<Vec<(String, String, String)>> {
    let und = mind.getattr("understanding")?;
    if und.getattr("__dict__")?.downcast_into::<PyDict>()?.get_item("liens")?.map_or(Ok(false), |x| x.is_truthy())? {
        return Err(fail("R3: relations resting on liens are not built".into()));
    }
    let mut ev = EvView::new(core, mind)?;
    let kinds = [core.ids.id("causes"), core.ids.id("caused_by"), core.ids.id("co_occurs")];   // (evidence_kinds' answer's order)
    let mut cands: Vec<(u32, u32, u32, usize)> = vec![];
    for c in core.reg.concepts() {
        for (r, o, e) in core.reg.rels(c) {
            if e[2] > 0.0 {
                if let Some(ix) = kinds.iter().position(|&k| k == r) {
                    cands.push((c, r, o, ix));
                }
            }
        }
    }
    // a pair's evidence kinds, read once whichever of its relations asks (the records don't change in the sweep: it only decides)
    let mut known: FxMap<u64, [bool; 3]> = FxMap::default();
    let mut out = vec![];
    for (c, r, o, ix) in cands {
        let key = ((c as u64) << 32) | o as u64;
        let k = match known.get(&key) {
            Some(&k) => k,
            None => {
                let k = ev.kinds(core, c, o);
                known.insert(key, k);
                k
            }
        };
        if !k[ix] {
            out.push((core.ids.s(c).to_string(), core.ids.s(r).to_string(), core.ids.s(o).to_string()));
        }
    }
    Ok(out)
}

/// The register's readings observe needs, over the mirror (Understanding.funding / open_slots / needed)
pub(crate) struct Reg<'py> {
    served: Option<Bound<'py, PyDict>>,
    acted_on: FxSet<u64>,
    credulity: f64,
    rels: [u32; 5],
    conditioned_by: u32,
}

impl<'py> Reg<'py> {
    pub(crate) fn new(core: &mut Core, mind: &Bound<'py, PyAny>) -> PyResult<Reg<'py>> {
        let und = mind.getattr("understanding")?;
        let s = mind.getattr("territory")?.getattr("served")?;
        let served = if s.is_none() { None } else { Some(s.downcast_into::<PyDict>()?) };
        let mut acted_on = FxSet::default();
        if let Some(a) = und.getattr("__dict__")?.downcast_into::<PyDict>()?.get_item("acted_on")? {
            for x in a.iter()? {
                let (c, o): (String, String) = x?.extract()?;
                acted_on.insert(((core.ids.id(&c) as u64) << 32) | core.ids.id(&o) as u64);
            }
        }
        let rels = RELS.map(|r| core.ids.id(r));
        Ok(Reg { served, acted_on, credulity: get(&mind.getattr("p")?, "credulity")?, rels, conditioned_by: core.ids.id("conditioned_by") })
    }
    /// Understanding.funding(c, rel)
    pub(crate) fn funding(&self, core: &Core, c: u32, rel: u32) -> f64 {
        let cond = rel == self.rels[4];
        let mut s = 0.0f64;
        for (r, o, x) in core.reg.rels(c) {
            if (r == rel || (cond && r == self.conditioned_by)) && !(cond && self.acted_on.contains(&(((c as u64) << 32) | o as u64))) {
                s += x[0] + x[2] + self.credulity * x[1];
            }
        }
        s
    }
    /// Understanding.open_slots(c)
    pub(crate) fn open_slots(&self, core: &Core, c: u32) -> Vec<u32> {
        self.rels.iter().copied().filter(|&r| self.funding(core, c, r) < 1.0).collect()
    }
    /// Understanding.needed(c): None where the mind has no territory
    pub(crate) fn needed(&self, core: &mut Core, c: u32) -> PyResult<Option<Vec<u32>>> {
        let Some(sv) = &self.served else { return Ok(None) };
        let rs = match sv.get_item(core.ids.s(c))? {
            Some(e) => strs(&e.get_item(1)?, &mut core.ids)?,
            None => vec![],
        };
        Ok(Some(rs.into_iter().filter(|&r| self.funding(core, c, r) < 1.0).collect()))
    }
}

fn sites_for<'py>(py: Python<'py>, core: &Core, rs: &[u32], c: u32) -> Bound<'py, PyTuple> {
    PyTuple::new_bound(py, rs.iter().map(|&r| format!("{}?{}", core.ids.s(r), core.ids.s(c))))
}

/// Understanding.observe up to upkeep
pub(crate) fn observe_a<'py>(core: &mut Core, py: Python<'py>, mind: &Bound<'py, PyAny>, rec: &Bound<'py, PyDict>) -> PyResult<()> {
    let p = mind.getattr("p")?;
    if flag(&p, "held_evidence")? {
        return Err(fail("R3: Params.held_evidence is not built".into()));
    }
    let und = mind.getattr("understanding")?;
    let ud: Bound<'py, PyDict> = und.getattr("__dict__")?.downcast_into()?;
    let meta = mind.getattr("meta")?;
    let pool = Held::of(mind.getattr("pool")?)?;
    let molecules = py.import_bound("molecules")?;
    // what arrived: the perceived concepts (less a want held), each also as the half of its split it is read as, by kind
    let now = PySet::empty_bound(py)?;
    for i in mind.getattr("perceived")?.iter()? {
        let i = i?;
        let id = core.ids.id(&i.extract::<String>()?);
        if core.ids.concept(id) != NONE {
            now.add(i)?;
        }
    }
    if flag(&p, "wants_not_arrivals")? {
        // now -= getattr(mind, "held_wants", set())
        let held = py.import_bound("builtins")?.getattr("getattr")?.call1((mind, "held_wants", PySet::empty_bound(py)?))?;
        now.call_method1("difference_update", (held,))?;
    }
    if meta.is_truthy()? {
        let splits: Bound<'py, PyDict> = meta.getattr("splits")?.downcast_into()?;
        let here = meta::here_bits(core, mind)?;
        let read = PySet::empty_bound(py)?;
        for i in now.iter() {
            let id = core.ids.id(&i.extract::<String>()?);
            let r = meta::reading(core, &splits, &here, id)?;
            read.add(core.ids.s(r))?;
        }
        now.call_method1("update", (read,))?;
    }
    // (v4: with Params.kind_counts off — the site's mind — the options' records are kept by their own names and qk is the identity)
    if flag(&p, "kind_counts")? && !ud.get_item("_option_records_dropped")?.map_or(Ok(false), |x| x.is_truthy())? {
        return Err(fail("R3: Params.kind_counts with the options' old records let go is the only path built".into()));
    }
    let kinds = PySet::empty_bound(py)?;
    for i in now.iter() {
        let id = core.ids.id(&i.extract::<String>()?);
        let q = core.ids.qk(id);
        kinds.add(core.ids.s(q))?;
    }
    let now = kinds;
    // the records (the core's)
    let now_ids = strs(&now, &mut core.ids)?;
    core.rec.observe(&mut core.ids, &now_ids);
    und.setattr("before", und.getattr("last")?)?;
    und.setattr("last", &now)?;
    // a filler has a role in what it filled; parts in their composite
    let concept_py = |core: &Core, s: &str| -> Option<String> {
        core.ids.get(s).map(|i| core.ids.concept(i)).filter(|&c| c != NONE).map(|c| core.ids.s(c).to_string())
    };
    for x in rec.get_item("filled")?.unwrap().iter()? {
        let (i, f): (String, String) = x?.extract()?;
        core.ids.id(&f);
        let c = concept_py(core, &f);
        views::und_add(core, py, &und, c.as_deref(), "role", Some(&i), "worked", 1.0)?;
    }
    for x in rec.get_item("formed")?.unwrap().iter()? {
        let (_, x_, y, b): (usize, String, String, String) = x?.extract()?;
        let comp = format!("[{x_}+{y}|{b}]");
        for part in [&x_, &y] {
            core.ids.id(part);
            let c = concept_py(core, part);
            views::und_add(core, py, &und, c.as_deref(), "role", Some(&comp), "worked", 0.5)?;
        }
    }
    // an SOV molecule that wins a slot works out its concept's relations with what is at hand (the knowns in the pool, the last two
    // ticks' arrivals)
    let mut at_hand = IdBits::default();
    for k in pool.keys().iter() {
        let i = core.ids.id(&k.extract::<String>()?);
        if core.ids.concept(i) != NONE {
            at_hand.insert(i);
        }
    }
    at_hand.extend(strs(&und.getattr("last")?, &mut core.ids)?);
    at_hand.extend(strs(&und.getattr("before")?, &mut core.ids)?);
    let reached = rec.get_item("reached")?.unwrap();
    let sovs: Vec<String> = reached.iter()?.map(|x| x?.extract::<String>()).collect::<PyResult<Vec<_>>>()?
        .into_iter().filter(|i| i.starts_with("sov:")).collect();
    let mut ev = EvView::new(core, mind)?;
    let kind = und.getattr("kind")?;
    let mut kind_of: FxMap<u32, bool> = FxMap::default();
    let mut is_act = |core: &mut Core, x: u32| -> PyResult<bool> {
        if let Some(&v) = kind_of.get(&x) {
            return Ok(v);
        }
        let v = kind.call1((core.ids.s(x),))?.extract::<Option<String>>()?.as_deref() == Some("act");
        kind_of.insert(x, v);
        Ok(v)
    };
    let (r_causes, r_caused_by) = (core.ids.id("causes"), core.ids.id("caused_by"));
    let mut ks_sorted: Vec<u32> = at_hand.iter().collect();
    ks_sorted.sort_by(|a, b| core.ids.s(*a).cmp(core.ids.s(*b)));
    for sov in sovs {
        if !pool.contains(&sov)? {
            continue;
        }
        let c = core.ids.id(&sov[4..]);
        for &k in ks_sorted.iter().filter(|&&k| k != c) {
            for EvItem { rel: e, strength, .. } in ev.full(core, c, k) {
                let r = core.ids.id(e.name());
                if (r == r_causes || r == r_caused_by) && is_act(core, c)? && is_act(core, core.ids.co_or_self(k))? {
                    continue;   // a potential force does not cause another
                }
                let (cs, rs, kss) = (core.ids.s(c).to_string(), core.ids.s(r).to_string(), core.ids.s(k).to_string());
                let weak = core.reg.get(c, r, k).is_none_or(|x| x[2] < 1.0);   // (und.rel.get(c) .get((r, k)) [2] < 1.0)
                if weak {
                    views::und_add(core, py, &und, Some(&cs), &rs, Some(&kss), "worked", (strength / 2.0).min(1.0))?;
                }
            }
        }
    }
    // SOV molecules and questions: a question faded out of the pool is forgotten; progress fades; SOVs refreshed while their concept is
    // served (or in play), else they decay; an understood SOV leaves, the others keep their sites at the open slots
    let reg = Reg::new(core, mind)?;
    let h0: f64 = get(&p, "h0")?;
    let floor: f64 = get(&p, "floor")?;
    let decay = pypow(0.5, 1.0 / h0);
    let inquiry = mind.getattr("inquiry")?;
    let has_inq = inquiry.is_truthy()?;
    let questions: Bound<'py, PyDict> = und.getattr("questions")?.downcast_into()?;
    let boxes = Held::of(mind.getattr("boxes")?)?;
    let mut in_play = IdBits::default();
    for x in mind.getattr("perceived")?.iter()?.chain(reached.iter()?) {
        let i = core.ids.id(&x?.extract::<String>()?);
        let c = core.ids.concept(i);
        if c != NONE {
            in_play.insert(c);
        }
    }
    if has_inq {
        let gone: Vec<String> = questions.keys().iter().map(|q| q.extract::<String>()).collect::<PyResult<Vec<_>>>()?;
        for q in gone {
            if !pool.contains(&q)? && !boxes.contains(&q)? {
                questions.del_item(&q)?;
            }
        }
    }
    let progress: Bound<'py, PyDict> = und.getattr("progress")?.downcast_into()?;
    let pk: Vec<Bound<'py, PyAny>> = progress.keys().iter().collect();
    for c in pk {
        let v: f64 = progress.get_item(&c)?.unwrap().extract::<f64>()? * decay;
        progress.set_item(&c, v)?;
        if v < floor {
            progress.del_item(&c)?;
        }
    }
    let closed: Bound<'py, PyList> = rec.get_item("closed")?.unwrap().downcast_into()?;
    let sov_ids: Vec<String> = pool.keys().iter().map(|k| k.extract::<String>()).collect::<PyResult<Vec<_>>>()?
        .into_iter().filter(|i| i.starts_with("sov:") || i.starts_with("q:")).collect();
    for i in sov_ids {
        let iid = core.ids.id(&i);
        let c = core.ids.sov_concept(iid);
        let asked = has_inq && questions.contains(&i)?;
        let alive = match &reg.served { Some(sv) => sv.contains(core.ids.s(c))?, None => in_play.contains(c) };
        let m = pool.get_item(&i)?.unwrap();
        let act: f64 = if alive && !asked { 1.0 } else { get::<f64>(&m, "act")? * decay };
        m.setattr("act", act)?;
        if act < floor {
            pool.del_item(&i)?;
            questions.call_method1("pop", (&i, py.None()))?;
            continue;
        }
        if i.starts_with("sov:") {
            let open_ = match reg.needed(core, c)? { Some(n) => n, None => reg.open_slots(core, c) };
            if open_.is_empty() {
                pool.del_item(&i)?;
                closed.append(&i)?;
            } else {
                m.setattr("sites", sites_for(py, core, &open_, c))?;
            }
        }
    }
    // at the top, an SOV molecule poses a question per open slot (the most answerable)
    let released = ud.get_item("released")?;
    let clause = molecules.getattr("clause")?;
    let questions_rec: Bound<'py, PyList> = rec.get_item("questions")?.unwrap().downcast_into()?;
    let winners = rec.get_item("levels")?.unwrap().get_item(-1)?.get_item("winners")?;
    for w in winners.iter()? {
        let w: String = w?.extract()?;
        if !(w.starts_with("sov:") && pool.contains(&w)?) {
            continue;
        }
        let c = core.ids.id(&w[4..]);
        let Some(r) = most_answerable(core, py, mind, &reg, &mut ev, c)? else { continue };
        let (cs, rs) = (core.ids.s(c).to_string(), core.ids.s(r).to_string());
        if let Some(rl) = &released {
            if rl.contains((cs.as_str(), rs.as_str()))? {
                continue;   // let go: not asked (Params.acceptance)
            }
        }
        let q = format!("q:{rs}:{cs}");
        questions.set_item(&q, (cs.as_str(), rs.as_str()))?;
        let kw = PyDict::new_bound(py);
        kw.set_item("tags", ("question", format!("about:{cs}")))?;
        kw.set_item("sites", (format!("{rs}?{cs}"),))?;
        pool.set_item(&q, clause.call((q.as_str(),), Some(&kw))?)?;
        questions_rec.append(&q)?;
        mind.call_method0("spend")?;
    }
    // a question closes when the register fills its slot; a released slot pulls again on anything new
    let t: i64 = get(mind, "t")?;
    let log: Bound<'py, PyList> = und.getattr("log")?.downcast_into()?;
    let qs: Vec<(String, (String, String))> = questions.iter().map(|(k, v)| Ok((k.extract()?, v.extract()?))).collect::<PyResult<_>>()?;
    for (q, (c, r)) in qs {
        let (ci, ri) = (core.ids.id(&c), core.ids.id(&r));
        if reg.funding(core, ci, ri) >= 1.0 {
            if pool.contains(&q)? {
                pool.del_item(&q)?;
                closed.append(&q)?;
            }
            if let Some(b) = boxes.get_item(&q)? {
                b.set_item("parked", false)?;
                b.set_item("keys", PyDict::new_bound(py))?;
            }
            questions.del_item(&q)?;
            log.append((t, "answered", q.as_str()))?;
        }
    }
    if let Some(rl) = released {
        let rl: Bound<'py, PyDict> = rl.downcast_into()?;
        let items: Vec<((String, String), f64)> = rl.iter().map(|(k, v)| Ok((k.extract()?, v.extract()?))).collect::<PyResult<_>>()?;
        for ((c, r), f0) in items {
            let (ci, ri) = (core.ids.id(&c), core.ids.id(&r));
            if reg.funding(core, ci, ri) > f0 {
                rl.del_item((c.as_str(), r.as_str()))?;
                log.append((t, "unreleased", (c.as_str(), r.as_str())))?;
            }
        }
    }
    Ok(())
}

/// Understanding.most_answerable(c): the open slot of c with the most evidence already waiting in the records (over the knowns in the
/// pool and the facts register), what analogy expects, what an experiment can answer, what pays for it and what the phase steers to
fn most_answerable<'py>(core: &mut Core, py: Python<'py>, mind: &Bound<'py, PyAny>, reg: &Reg<'py>, ev: &mut EvView, c: u32)
                        -> PyResult<Option<u32>> {
    let und = mind.getattr("understanding")?;
    let questions = und.getattr("questions")?;
    let mut knowns: Vec<u32> = vec![];
    for k in Held::of(mind.getattr("pool")?)?.keys().iter() {
        let i = core.ids.id(&k.extract::<String>()?);
        if core.ids.concept(i) != NONE {
            knowns.push(i);
        }
    }
    for (_, f) in mind.getattr("facts")?.downcast_into::<PyDict>()?.iter() {
        knowns.push(core.ids.id(&f.getattr("id")?.extract::<String>()?));
    }
    let slots = match reg.needed(core, c)? { Some(n) => n, None => reg.open_slots(core, c) };
    let mut waiting: Vec<(u32, f64)> = vec![];
    for r in slots {
        let q = format!("q:{}:{}", core.ids.s(r), core.ids.s(c));
        if !questions.contains(q)? && !waiting.iter().any(|w| w.0 == r) {
            waiting.push((r, 0.0));
        }
    }
    for k in knowns {
        for EvItem { rel: e, strength, .. } in ev.full(core, c, k) {
            let r = core.ids.id(e.name());
            if let Some(w) = waiting.iter_mut().find(|w| w.0 == r) {
                w.1 += strength;
            }
        }
    }
    let expect = und.getattr("expect")?;
    for w in waiting.iter_mut() {
        w.1 += expect.call_method1("get", ((core.ids.s(c), core.ids.s(w.0)), 0.0))?.extract::<f64>()?;
    }
    if mind.getattr("inquiry")?.is_truthy()? {   // (Inquiry.suggest: the core's own, R4)
        let sg = crate::inquiry::Suggester::new(core, py, mind)?;
        for w in waiting.iter_mut() {
            let r = core.ids.s(w.0).to_string();
            if sg.any(core, &r, c)? {
                w.1 += 1.0;
            }
        }
    }
    if let Some(sv) = &reg.served {
        if let Some(e) = sv.get_item(core.ids.s(c))? {
            for r in strs(&e.get_item(1)?, &mut core.ids)? {
                if let Some(w) = waiting.iter_mut().find(|w| w.0 == r) {
                    w.1 += 2.0;
                }
            }
        }
    }
    let phases = mind.getattr("phases")?;
    if phases.is_truthy()? {
        let dom = phases.call_method0("dominant")?;
        if dom.is_truthy()? {
            let steer = phases.getattr("STEER")?.call_method1("get", (dom.get_item(0)?, PyTuple::empty_bound(py)))?;
            for r in strs(&steer, &mut core.ids)? {
                if let Some(w) = waiting.iter_mut().find(|w| w.0 == r) {
                    w.1 += 2.0;
                }
            }
        }
    }
    // max(waiting, key=lambda r: (waiting[r], -RELS.index(r))): the first of the best
    let rank = |core: &Core, r: u32| RELS.iter().position(|&x| x == core.ids.s(r)).map_or(0, |p| p as i64);
    let mut best: Option<(u32, f64, i64)> = None;
    for &(r, v) in &waiting {
        let k = -rank(core, r);
        if best.is_none_or(|b| v > b.1 || (v == b.1 && k > b.2)) {
            best = Some((r, v, k));
        }
    }
    Ok(best.map(|b| b.0))
}

/// Understanding.observe after upkeep and analogize: what matters, and the SOVs it cues
pub(crate) fn observe_b<'py>(core: &mut Core, py: Python<'py>, mind: &Bound<'py, PyAny>, rec: &Bound<'py, PyDict>) -> PyResult<()> {
    let und = mind.getattr("understanding")?;
    let p = mind.getattr("p")?;
    let pool = Held::of(mind.getattr("pool")?)?;
    let meta = mind.getattr("meta")?;
    let reg = Reg::new(core, mind)?;
    let builtins = py.import_bound("builtins")?;
    let matters: Bound<'py, PySet> = match &reg.served {
        Some(sv) => {
            let m = builtins.getattr("set")?.call1((sv,))?.downcast_into()?;   // set(served): from the dict, as Python makes it
            und.setattr("matters", &m)?;
            m
        }
        None => und.getattr("matters")?.downcast_into()?,
    };
    let mut mat: IdBits = strs(&matters, &mut core.ids)?.into_iter().collect();
    let matter = |core: &Core, mat: &mut IdBits, c: u32| -> PyResult<()> {
        if mat.insert(c) {
            matters.add(core.ids.s(c))?;
        }
        Ok(())
    };
    let goal = core.ids.id("goal");
    if reg.served.is_none() {
        let s_d = mind.getattr("S")?;
        let s_prev = mind.getattr("S_prev")?;
        for x in rec.get_item("reached")?.unwrap().iter()? {
            let is: String = x?.extract()?;
            let i = core.ids.id(&is);
            let c = core.ids.concept(i);
            if c == NONE || mat.contains(c) || !pool.contains(&is)? {
                continue;
            }
            let s: f64 = s_d.call_method1("get", (&is, 0.0))?.extract()?;
            let sp: f64 = s_prev.call_method1("get", (&is, 0.0))?.extract()?;
            let m = pool.get_item(&is)?.unwrap();
            let mi = mol_lists(&mut core.ids, &mut core.mols, &m)?;
            let mut hit = (if sp > s { sp } else { s }) >= 0.8 || core.mols[&mi].has_tag(goal);
            if !hit && meta.is_truthy()? {
                hit = meta.getattr("outcomes")?.call_method1("get", (&is,))?.is_truthy()?
                    || meta.getattr("splits")?.contains(core.ids.s(c))?
                    || meta.getattr("watch")?.contains(format!("meta:conflated:{is}"))?;
            }
            if hit {
                matter(core, &mut mat, c)?;
            }
        }
    }
    // what leads to something that matters also matters: along worked-out causes and conditions links, in the register's order
    let (r_causes, r_caused_by, r_conditions) = (core.ids.id("causes"), core.ids.id("caused_by"), core.ids.id("conditions"));
    let order: Vec<u32> = core.reg.concepts().collect();
    for c in order {
        let rels: Rels = core.reg.rels(c).collect();
        for (r, o, e) in rels {
            if e[0] + e[2] + 0.5 * e[1] < 1.0 {
                continue;
            }
            let (src, dst) = if r == r_caused_by { (o, c) } else if r == r_causes || r == r_conditions { (c, o) } else { continue };
            if core.ids.s(src).is_empty() || core.ids.s(dst).is_empty() {
                continue;
            }
            let cs = core.ids.concept(src);
            if mat.contains(core.ids.co_or_self(dst)) && cs != NONE {
                matter(core, &mut mat, cs)?;
            }
        }
    }
    // the dominant phase cues its anchor's SOV; an ownership instance at the top cues what it serves; a concept in play, its own
    let clause = py.import_bound("molecules")?.getattr("clause")?;
    let sov_cues: i64 = get(&p, "sov_cues")?;
    let cue = |core: &Core, c: u32, sites: &[u32]| -> PyResult<()> {
        let cs = core.ids.s(c);
        let kw = PyDict::new_bound(py);
        kw.set_item("tags", ("sov", format!("about:{cs}")))?;
        kw.set_item("sites", sites_for(py, core, sites, c))?;
        pool.set_item(format!("sov:{cs}"), clause.call((format!("sov:{cs}"),), Some(&kw))?)
    };
    let mut cued = 0i64;
    let phases = mind.getattr("phases")?;
    let dom = if phases.is_truthy()? { phases.call_method0("dominant")? } else { py.None().into_bound(py) };
    if dom.is_truthy()? {
        let a = core.ids.id(&dom.get_item(1)?.extract::<String>()?);
        let c = core.ids.concept(a);
        if c != NONE && !pool.contains(format!("sov:{}", core.ids.s(c)))? {
            let open_ = reg.open_slots(core, c);
            if !open_.is_empty() {
                cue(core, c, &open_)?;
                matter(core, &mut mat, c)?;
                cued = 1;
            }
        }
    }
    let winners: Vec<String> = rec.get_item("levels")?.unwrap().get_item(-1)?.get_item("winners")?.extract()?;
    if let Some(sv) = &reg.served {
        let serves_of = mind.getattr("territory")?.getattr("serves_of")?;
        for w in &winners {
            let mut cs: Vec<(f64, String)> = vec![];
            for c in serves_of.call_method1("get", (w, PyTuple::empty_bound(py)))?.iter()? {
                let c: String = c?.extract()?;
                let pay: f64 = sv.get_item(&c)?.unwrap().get_item(0)?.extract()?;
                cs.push((pay, c));
            }
            cs.sort_by(|a, b| cmpf(-a.0, -b.0).then_with(|| a.1.cmp(&b.1)));
            for (_, c) in cs {
                let ci = core.ids.id(&c);
                if cued >= sov_cues || pool.contains(format!("sov:{c}"))? {
                    continue;
                }
                let need = reg.needed(core, ci)?.unwrap_or_default();
                if need.is_empty() {
                    continue;
                }
                cue(core, ci, &need)?;
                cued += 1;
            }
        }
    }
    for w in &winners {
        let wi = core.ids.id(w);
        let c = core.ids.concept(wi);
        if c == NONE || !mat.contains(c) || pool.contains(format!("sov:{}", core.ids.s(c)))? || cued >= sov_cues {
            continue;
        }
        let open_ = match reg.needed(core, c)? { Some(n) => n, None => reg.open_slots(core, c) };
        if !open_.is_empty() {
            cue(core, c, &open_)?;
            cued += 1;
        }
    }
    Ok(())
}
