//! R5: the agent's mind side.
//!
//!   Owners          SovAgent.owner_of: the object a fact is about — the longest of the world's object names it starts with (then
//!                   "_"), else its stem — over a prefix index of the objects, memoized under Python's own stamp (the world's slice,
//!                   the objects' identity and size). Its own class, holding no core: Python code the core calls back may ask it.
//!   defense_block   SovAgent.defense_now's computing block: what waiting loses, and each push's loss, regain, the regions it would
//!                   bring back and those each effect alone would lose or bring back (the felt parts). The world's readings
//!                   (effects_after, its state predicates, the stopper factor) are asked once per distinct effect. Its sums over
//!                   regions are Python's over sets, and the weights are floats (a player profile's sliders): the order changes the
//!                   bits. So each set summed is made as Python makes it — a Python set, the same adds in the same sequence, its
//!                   intersection by Python's `&` — and summed in its iteration order; a single effect's sums have one term a part.
//!                   Python's int / float types are kept (the digest sees them: sum() of ints is an int).
//!   setup_sites     SovAgent.perceive's setup_support pass: what each move not on offer is open on (its unmet conditions).

use crate::*;
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyFrozenSet, PySet, PyTuple};

#[pyclass(unsendable)]
pub(crate) struct Owners {
    stamp: Option<(i64, usize, usize)>,
    objs: FxSet<String>,
    memo: FxMap<String, String>,
}

impl Owners {
    fn compute(&self, fact: &str) -> String {
        for (i, _) in fact.rmatch_indices('_') {
            if self.objs.contains(&fact[..i]) {
                return fact[..i].to_string();
            }
        }
        fact.rsplit_once('_').map_or(fact, |x| x.0).to_string()
    }
    fn load(&mut self, objs: &Bound<'_, PyAny>) -> PyResult<()> {
        self.objs.clear();
        for o in objs.iter()? {
            self.objs.insert(o?.extract()?);
        }
        Ok(())
    }
    /// owner_of, with the world's objects current
    pub(crate) fn of(&mut self, world: &Bound<'_, PyAny>, fact: &str) -> PyResult<String> {
        let objs = match world.getattr("objs") {
            Ok(o) if o.is_truthy()? => o,
            _ => PyDict::new_bound(world.py()).into_any(),
        };
        let t = world.getattr("t").ok().filter(|t| !t.is_none());
        let Some(t) = t else {   // a world with no slice count: nothing tells when its objects change
            self.load(&objs)?;
            self.stamp = None;
            return Ok(self.compute(fact));
        };
        let stamp = (t.extract::<i64>()?, objs.as_ptr() as usize, objs.len()?);
        if self.stamp != Some(stamp) {
            self.load(&objs)?;
            self.memo.clear();
            self.stamp = Some(stamp);
        }
        if let Some(o) = self.memo.get(fact) {
            return Ok(o.clone());
        }
        let o = self.compute(fact);
        self.memo.insert(fact.to_string(), o.clone());
        Ok(o)
    }
}

#[pymethods]
impl Owners {
    #[new]
    fn new() -> Self {
        Owners { stamp: None, objs: FxSet::default(), memo: FxMap::default() }
    }

    /// SovAgent.owner_of(fact), the world's objects read as it reads them
    fn owner_of(&mut self, world: &Bound<'_, PyAny>, fact: &str) -> PyResult<String> {
        self.of(world, fact)
    }

    /// perceive's affords_chain key: frozenset(f for f in facts if self.owner_of(f) in objs) — the facts in their own iteration order,
    /// the frozenset made by adds in that order as Python's frozenset(generator) makes it (R6 stage 4: 135k owner_of calls a decision)
    fn facts_of<'py>(&mut self, world: &Bound<'py, PyAny>, facts: &Bound<'py, PyAny>, objs: &Bound<'py, PyAny>) -> PyResult<Bound<'py, PyFrozenSet>> {
        let mut inside: FxSet<String> = FxSet::default();
        for o in objs.iter()? {
            inside.insert(o?.extract()?);
        }
        let mut kept: Vec<Bound<'py, PyAny>> = vec![];
        for f in facts.iter()? {
            let f = f?;
            if inside.contains(&self.of(world, f.extract::<&str>()?)?) {
                kept.push(f);
            }
        }
        PyFrozenSet::new_bound(world.py(), kept.iter())
    }
}

/// A Python number as arithmetic keeps it: an int stays an int until a float enters.
#[derive(Clone, Copy, Debug)]
struct Num {
    v: f64,
    float: bool,
}
impl Num {
    const ZERO: Num = Num { v: 0.0, float: false };
    fn of(o: &Bound<'_, PyAny>) -> PyResult<Num> {
        let float = o.is_instance_of::<pyo3::types::PyFloat>();
        Ok(Num { v: o.extract::<f64>()?, float })
    }
    fn add(self, o: Num) -> Num {
        Num { v: self.v + o.v, float: self.float || o.float }
    }
    fn sub(self, o: Num) -> Num {
        Num { v: self.v - o.v, float: self.float || o.float }
    }
    fn mul(self, o: Num) -> Num {
        Num { v: self.v * o.v, float: self.float || o.float }
    }
    fn truthy(self) -> bool {
        self.v != 0.0
    }
    fn py(self, py: Python<'_>) -> PyObject {
        if self.float { self.v.into_py(py) } else { (self.v as i64).into_py(py) }
    }
}

/// what the register says of a region, as defense_now reads it
struct Region {
    holder: Option<String>,
    held_states: FxSet<String>,
    weight: Num,
}

/// the world's predicates on an effect, asked once each
#[derive(Default, Clone, Copy)]
struct Eff {
    contested: bool,
    held_level: bool,
    gain_effect: bool,
    gain: bool,
}

struct Cx<'py> {
    py: Python<'py>,
    world: Bound<'py, PyAny>,
    held_py: Bound<'py, PySet>,
    rows: Bound<'py, PyDict>,
    weigh: Option<Bound<'py, PyAny>>,
    shown: Option<Bound<'py, PyAny>>,
    only: Option<Bound<'py, PyAny>>,
    contested_: Option<Bound<'py, PyAny>>,
    held_lv: Option<Bound<'py, PyAny>>,
    is_gain_e: Option<Bound<'py, PyAny>>,
    to_gain: FxSet<String>,
    gain_: Option<Bound<'py, PyAny>>,
    held: FxSet<String>,
    hsnl: bool,
    contested_losses: bool,
    defense_gains: bool,
    world_gain: bool,
    regions: FxMap<String, Region>,
    effs: FxMap<String, Eff>,
}

fn opt_attr<'py>(o: &Bound<'py, PyAny>, k: &str) -> Option<Bound<'py, PyAny>> {
    o.getattr(k).ok().filter(|x| !x.is_none())
}

impl<'py> Cx<'py> {
    fn owner(&self, owners: &mut Owners, e: &str) -> PyResult<String> {
        owners.of(&self.world, e)
    }
    fn region(&mut self, r: &str) -> PyResult<&Region> {
        if !self.regions.contains_key(r) {
            let row = self.rows.get_item(r)?;
            let (holder, held_states) = match &row {
                Some(row) => {
                    let h = row.call_method1("get", ("holder",))?;
                    let hs = row.call_method1("get", ("held_states",))?;
                    let mut set = FxSet::default();
                    if hs.is_truthy()? {
                        for x in hs.iter()? {
                            set.insert(x?.extract::<String>()?);
                        }
                    }
                    (if h.is_none() { None } else { Some(h.extract::<String>()?) }, set)
                }
                None => (None, FxSet::default()),
            };
            let weight = match &self.weigh {
                Some(w) => Num::of(&w.call1((r,))?)?,
                None => Num { v: 1.0, float: false },
            };
            self.regions.insert(r.to_string(), Region { holder, held_states, weight });
        }
        Ok(&self.regions[r])
    }
    fn eff(&mut self, e: &str) -> PyResult<Eff> {
        if let Some(&x) = self.effs.get(e) {
            return Ok(x);
        }
        let ask = |f: &Option<Bound<'py, PyAny>>| -> PyResult<bool> { match f { Some(f) => f.call1((e,))?.is_truthy(), None => Ok(false) } };
        let x = Eff {
            contested: ask(&self.contested_)?,
            held_level: ask(&self.held_lv)?,
            gain_effect: match &self.is_gain_e { Some(f) => f.call1((e,))?.is_truthy()?, None => self.to_gain.contains(e) },
            gain: ask(&self.gain_)?,
        };
        self.effs.insert(e.to_string(), x);
        Ok(x)
    }
    fn holder_is(&mut self, r: &str, hs: &[&str]) -> PyResult<bool> {
        Ok(self.region(r)?.holder.as_deref().is_some_and(|h| hs.contains(&h)))
    }
    fn holds_state(&mut self, r: &str, e: &str) -> PyResult<bool> {
        Ok(self.region(r)?.held_states.contains(e))
    }
    fn weight(&mut self, r: &str) -> PyResult<Num> {
        Ok(self.region(r)?.weight)
    }

    /// the weights of a Python set's regions, summed in its iteration order (Python's sum: 0 + w + w ...)
    fn sum_over(&mut self, regions: &Bound<'py, PyAny>) -> PyResult<Num> {
        let mut s = Num::ZERO;
        for r in regions.iter()? {
            s = s.add(self.weight(&r?.extract::<String>()?)?);
        }
        Ok(s)
    }
    fn not_contested(&self, e: &str) -> bool {
        self.contested_.is_none() || !self.effs.get(e).is_some_and(|x| x.contested)
    }
    /// contested_losses' condition on one effect: a contested region (one the world names, if it names any) taken to a state it was
    /// never held in, that the world doesn't level held, nor (held_state_no_loss) the state it shows now
    fn contested_lost(&mut self, r: &str, e: &str) -> PyResult<bool> {
        if !self.holder_is(r, &["contested"])? {
            return Ok(false);
        }
        if let Some(only) = &self.only {
            if !only.contains(r)? {
                return Ok(false);
            }
        }
        if self.holds_state(r, e)? || self.eff(e)?.held_level {
            return Ok(false);
        }
        if self.hsnl {
            let shown = match &self.shown { Some(s) => s.call_method1("get", (r,))?, None => self.py.None().into_bound(self.py) };
            if e == format!("{r}_{}", shown.str()?) {
                return Ok(false);
            }
        }
        Ok(true)
    }
    fn regained(&mut self, r: &str, e: &str) -> PyResult<bool> {
        Ok(self.holder_is(r, &["lost", "contested"])? && (self.holds_state(r, e)? || self.eff(e)?.held_level))
    }
    fn gain_in_nobodys(&mut self, r: &str, e: &str) -> PyResult<bool> {
        let h = self.region(r)?.holder.clone();
        Ok(self.eff(e)?.gain_effect && matches!(h.as_deref(), None | Some("nobody") | Some("unknown")))
    }

    /// defense_now's lose(es), as its lambdas compose it — over es as Python iterates it, each set it sums made as Python makes it
    fn lose(&mut self, owners: &mut Owners, es: &Bound<'py, PyAny>) -> PyResult<Num> {
        let py = self.py;
        // held_contested_no_loss: lose1({e for e in es if not contested_(e)}) — the new set's order, not es's
        let es1: Bound<'py, PyAny> = if self.contested_.is_some() {
            let f = PySet::empty_bound(py)?;
            for e in es.iter()? {
                let e = e?;
                if self.not_contested(&e.extract::<String>()?) {
                    f.add(e)?;
                }
            }
            f.into_any()
        } else {
            es.clone()
        };
        let regs = PySet::empty_bound(py)?;
        for e in es1.iter()? {
            let e: String = e?.extract()?;
            let r = self.owner(owners, &e)?;
            if self.hsnl && self.holds_state(&r, &e)? {
                continue;
            }
            regs.add(&r)?;
        }
        let mut s = self.sum_over(&regs.call_method1("__and__", (&self.held_py,))?)?;
        if self.contested_losses {
            let extra = PySet::empty_bound(py)?;
            for e in es.iter()? {
                let e: String = e?.extract()?;
                let r = self.owner(owners, &e)?;
                if self.contested_lost(&r, &e)? {
                    extra.add(&r)?;
                }
            }
            s = s.add(self.sum_over(extra.as_any())?);
        }
        Ok(s)
    }

    /// defense_now's regain(es), as its lambdas compose it
    fn regain(&mut self, owners: &mut Owners, es: &Bound<'py, PyAny>) -> PyResult<Num> {
        let py = self.py;
        let mut s = Num::ZERO;
        if self.defense_gains {
            let regs = PySet::empty_bound(py)?;
            for e in es.iter()? {
                let e: String = e?.extract()?;
                let r = self.owner(owners, &e)?;
                if self.regained(&r, &e)? {
                    regs.add(&r)?;
                }
            }
            s = self.sum_over(regs.as_any())?;
        }
        if self.world_gain {   // sum(weigh(owner(e)) for e in set(es) if ...): per effect, in set(es)'s order
            let mut part = Num::ZERO;
            for e in py.get_type_bound::<PySet>().call1((es,))?.iter()? {
                let e: String = e?.extract()?;
                let r = self.owner(owners, &e)?;
                if self.gain_in_nobodys(&r, &e)? {
                    part = part.add(self.weight(&r)?);
                }
            }
            s = s.add(part);
        }
        if self.gain_.is_some() {
            let regs = PySet::empty_bound(py)?;
            for e in es.iter()? {
                let e: String = e?.extract()?;
                if self.eff(&e)?.gain {
                    regs.add(self.owner(owners, &e)?)?;
                }
            }
            let mut part = Num::ZERO;
            for r in regs.iter() {
                let r: String = r.extract()?;
                if !self.holder_is(&r, &["mine"])? {
                    part = part.add(self.weight(&r)?);
                }
            }
            s = s.add(part);
        }
        Ok(s)
    }

    /// lose({e}): at most one term a part, so no set's order to keep
    fn lose_one(&mut self, owners: &mut Owners, e: &str) -> PyResult<Num> {
        let r = self.owner(owners, e)?;
        let mut s = Num::ZERO;
        if self.not_contested(e) && !(self.hsnl && self.holds_state(&r, e)?) && self.held.contains(&r) {
            s = s.add(self.weight(&r)?);
        }
        if self.contested_losses {
            let x = if self.contested_lost(&r, e)? { self.weight(&r)? } else { Num::ZERO };
            s = s.add(x);
        }
        Ok(s)
    }

    /// regain({e})
    fn regain_one(&mut self, owners: &mut Owners, e: &str) -> PyResult<Num> {
        let r = self.owner(owners, e)?;
        let mut s = Num::ZERO;
        if self.defense_gains && self.regained(&r, e)? {
            s = self.weight(&r)?;
        }
        if self.world_gain {
            let x = if self.gain_in_nobodys(&r, e)? { self.weight(&r)? } else { Num::ZERO };
            s = s.add(x);
        }
        if self.gain_.is_some() {
            let x = if self.eff(e)?.gain && !self.holder_is(&r, &["mine"])? { self.weight(&r)? } else { Num::ZERO };
            s = s.add(x);
        }
        Ok(s)
    }
}

/// SovAgent.defense_now's computing block (from `w_ = effects_after(None)` to `self._decision_regains = regains_`).
/// -> (defense, parts), with the agent's _defense_parts / _defense_waiting / _decision_regions / _decision_regains set.
#[pyfunction]
pub(crate) fn defense_block<'py>(py: Python<'py>, agent: &Bound<'py, PyAny>, invs: &Bound<'py, PyDict>, owners: &Bound<'py, Owners>)
                                 -> PyResult<(Bound<'py, PyDict>, Bound<'py, PyDict>)> {
    let mind = agent.getattr("mind")?;
    let p = mind.getattr("p")?;
    let world = agent.getattr("world")?;
    let terr = mind.getattr("territory")?;
    let rows: Bound<'py, PyDict> = terr.getattr("rows")?.downcast_into()?;
    let effects_after = world.getattr("effects_after")?;
    let mut held = FxSet::default();
    let held_py = PySet::empty_bound(py)?;   // {r for r, row in terr.rows.items() if row.get("holder") == "mine"}
    for (r, row) in rows.iter() {
        if row.call_method1("get", ("holder",))?.extract::<Option<String>>()?.as_deref() == Some("mine") {
            held_py.add(&r)?;
            held.insert(r.extract::<String>()?);
        }
    }
    let world_gain = flag(&p, "world_gain_regions")?;
    let mut to_gain = FxSet::default();
    if world_gain {
        if let Some(ge) = opt_attr(&world, "gain_effects") {
            for x in ge.call0()?.iter()? {
                to_gain.insert(x?.extract::<String>()?);
            }
        }
    }
    let mut cx = Cx {
        py,
        held_py,
        rows,
        weigh: if flag(&p, "region_weights")? { opt_attr(&world, "region_weight") } else { None },
        shown: opt_attr(&world, "shown").filter(|s| s.is_truthy().unwrap_or(false)),
        only: opt_attr(&world, "contested_loss_regions"),
        contested_: if flag(&p, "held_contested_no_loss")? { opt_attr(&world, "is_contested_state") } else { None },
        held_lv: opt_attr(&world, "is_held_state"),
        is_gain_e: if world_gain { opt_attr(&world, "is_gain_effect") } else { None },
        to_gain,
        gain_: if flag(&p, "new_region_gains")? { opt_attr(&world, "is_gain") } else { None },
        held,
        hsnl: flag(&p, "held_state_no_loss")?,
        contested_losses: flag(&p, "contested_losses")?,
        defense_gains: flag(&p, "defense_gains")?,
        world_gain,
        regions: FxMap::default(),
        effs: FxMap::default(),
        world,
    };
    let mut ow = owners.borrow_mut();
    // each push's effects as the world gives them (the Python object: the sets are made in its order), and their predicates asked
    let effects = |cx: &mut Cx<'py>, inv: &Bound<'py, PyAny>| -> PyResult<(Bound<'py, PyAny>, Vec<String>)> {
        let es = effects_after.call1((inv,))?;
        let v: Vec<String> = es.iter()?.map(|x| x?.extract::<String>()).collect::<PyResult<_>>()?;
        for e in &v {
            cx.eff(e)?;
        }
        Ok((es, v))
    };
    let (w_py, _) = effects(&mut cx, &py.None().into_bound(py))?;
    let waiting = {
        let l = cx.lose(&mut ow, &w_py)?;
        l.sub(cx.regain(&mut ow, &w_py)?)
    };
    let factor_ = opt_attr(&cx.world, "stopper_factor");
    let (defense, parts, regions_, regains_) = (PyDict::new_bound(py), PyDict::new_bound(py), PyDict::new_bound(py), PyDict::new_bound(py));
    for (c, inv) in invs.iter() {
        let (e_py, e_) = effects(&mut cx, &inv)?;
        let l_ = cx.lose(&mut ow, &e_py)?;
        let mut g_ = cx.regain(&mut ow, &e_py)?;
        let mut back: Vec<(String, Num)> = vec![];
        for e in &e_ {
            let g = cx.regain_one(&mut ow, e)?;
            if g.truthy() && !back.iter().any(|x| x.0 == *e) {
                back.push((e.clone(), g));
            }
        }
        if let Some(f) = &factor_ {
            for b in back.iter_mut() {
                let f_ = Num::of(&f.call1((&inv, b.0.as_str()))?)?;
                if f_.v != 1.0 {
                    g_ = g_.add(b.1.mul(f_.sub(Num { v: 1.0, float: false })));
                    b.1 = b.1.mul(f_);
                }
            }
        }
        defense.set_item(&c, waiting.sub(l_.sub(g_)).py(py))?;
        let lost = PyDict::new_bound(py);
        for e in &e_ {
            let l = cx.lose_one(&mut ow, e)?;
            if l.truthy() {
                lost.set_item(e, l.py(py))?;
            }
        }
        let backd = PyDict::new_bound(py);
        for (e, v) in &back {
            backd.set_item(e, v.py(py))?;
        }
        let part = PyDict::new_bound(py);
        part.set_item("loses", l_.py(py))?;
        part.set_item("regains", g_.py(py))?;
        part.set_item("lost", lost)?;
        part.set_item("back", backd)?;
        parts.set_item(&c, part)?;
        let kind: String = inv.get_item(0)?.extract()?;
        if kind != "commit" && kind != "ask" {
            let mut owners_e: Vec<String> = vec![];
            let mut back_e: Vec<String> = vec![];
            for x in &e_ {
                let r = cx.owner(&mut ow, x)?;
                if cx.holder_is(&r, &["lost", "contested"])? && cx.holds_state(&r, x)? {
                    back_e.push(r.clone());
                }
                owners_e.push(r);
            }
            regions_.set_item(&c, PyFrozenSet::new_bound(py, owners_e.iter())?)?;
            regains_.set_item(&c, PyFrozenSet::new_bound(py, back_e.iter())?)?;
        }
    }
    agent.setattr("_defense_parts", &parts)?;
    agent.setattr("_defense_waiting", waiting.py(py))?;
    agent.setattr("_decision_regions", regions_)?;
    agent.setattr("_decision_regains", regains_)?;
    Ok((defense, parts))
}

/// molecules.concept_of: the clause itself, or the parent of a split half; None for SOV molecules, questions, meta molecules, phases,
/// experiments, ownership instances, bonds and composites (and "" — falsy, as Python's `or` reads it)
fn concept_of(id: &str) -> Option<&str> {
    let skip = ["meta:", "sov:", "q:", "phase:", "exp:", "own:", "["].iter().any(|p| id.starts_with(p)) || id.contains('~');
    let c = id.split('|').next().unwrap_or("");
    if skip || c.is_empty() { None } else { Some(c) }
}

/// SovAgent.perceive's Params.setup_support pass: a move on offer is open on nothing; one not on offer is open on its conditions —
/// "causes:<t>" for each funded conditioned_by t that doesn't hold now (Params.setup_unmet). The facts read once: nothing in the pass
/// changes what facts_now reads (the world's states, the tick, the mind's own doings); Python read them again for each move.
#[pyfunction]
pub(crate) fn setup_sites(py: Python<'_>, agent: &Bound<'_, PyAny>, invs: &Bound<'_, PyDict>, core: &Bound<'_, Core>) -> PyResult<()> {
    let mind = agent.getattr("mind")?;
    let p = mind.getattr("p")?;
    let told: f64 = get(&p, "credulity")?;
    let pool = Held::of(mind.getattr("pool")?)?;
    let replace = py.import_bound("dataclasses")?.getattr("replace")?;
    let held: Option<FxSet<String>> = if flag(&p, "setup_unmet")? {
        let f = agent.call_method0("facts_now")?;
        Some(f.iter()?.map(|x| x?.extract::<String>()).collect::<PyResult<_>>()?)
    } else {
        None
    };
    let with_sites = |mol: &Bound<'_, PyAny>, sites: Bound<'_, PyTuple>| -> PyResult<Bound<'_, PyAny>> {
        let kw = PyDict::new_bound(py);
        kw.set_item("sites", sites)?;
        replace.call((mol,), Some(&kw))
    };
    let items: Vec<(String, Bound<'_, PyAny>)> = pool.iter().map(|(k, v)| Ok((k.extract()?, v))).collect::<PyResult<_>>()?;
    for (i, mol) in items {
        if !mol.getattr("tags")?.contains("invitation")? {
            continue;
        }
        let c = concept_of(&i).unwrap_or(&i);
        let sites = mol.getattr("sites")?;
        if invs.contains(c)? {
            if sites.is_truthy()? {
                pool.set_item(&i, with_sites(&mol, PyTuple::empty_bound(py))?)?;
            }
            continue;
        }
        let mut conds: Vec<String> = vec![];
        {   // und.rel.get(c): the core's register (R6), read while nothing else runs
            let k = core.borrow();
            if let (Some(ci), Some(cb)) = (k.ids.get(c), k.ids.get("conditioned_by")) {
                for (r, t, f) in k.reg.rels(ci) {
                    let t = k.ids.s(t);
                    if r != cb || held.as_ref().is_some_and(|h| h.contains(t)) {
                        continue;
                    }
                    if f[0] + f[2] + told * f[1] > 0.0 {
                        conds.push(format!("causes:{t}"));
                    }
                }
            }
        }
        conds.sort();
        let conds = PyTuple::new_bound(py, conds);
        if !conds.eq(&sites)? {
            pool.set_item(&i, with_sites(&mol, conds)?)?;
        }
    }
    Ok(())
}
