//! R4: Inquiry.observe — the experiments the standing questions suggest (Inquiry.suggest, preparations, untried_for, changes), the
//! territory's probes, awaits, unclaimed causes and summons, each paid by what it would close; the inquiry's plans and the pool's
//! experiment molecules are the Python objects, written in Python's sequence. Funding is read from the core's mirror of the
//! relations (valid within a think: every writer is hooked there).

use crate::territory::{futile, pull, Cx};
use crate::understanding::Reg;
use crate::*;
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList, PyTuple};

struct Iq<'a, 'py> {
    py: Python<'py>,
    mind: &'a Bound<'py, PyAny>,
    pool: Held<'py>,
    plans: Bound<'py, PyDict>,
    done: Bound<'py, PyDict>,
    clause: Bound<'py, PyAny>,
    actions: IdBits,
    actions_sorted: Vec<u32>,
    still: bool,
    unexplained: IdBits,
    persistence: f64,
    floor: f64,
    credulity: f64,
    confound: bool,
    ask_exp: bool,   // Params.ask_experiments (2026-12-03): an ask on offer about a concept answers the question, the experiment "ask"
    causes: u32,
    conditioned_by: u32,
    standing: FxSet<String>,
}

impl<'a, 'py> Iq<'a, 'py> {
    fn new(core: &mut Core, py: Python<'py>, mind: &'a Bound<'py, PyAny>) -> PyResult<Self> {
        let p = mind.getattr("p")?;
        if flag(&p, "dreamed_conditions")? {
            return Err(fail("R4: Params.dreamed_conditions is not built".into()));
        }
        let inq = mind.getattr("inquiry")?;
        let meta = mind.getattr("meta")?;
        let actions_v = strs(&inq.getattr("actions")?, &mut core.ids)?;
        let mut actions_sorted = actions_v.clone();
        actions_sorted.sort_by(|&a, &b| core.ids.s(a).cmp(core.ids.s(b)));
        let unexplained = if meta.is_truthy()? { strs(&meta.getattr("unexplained")?, &mut core.ids)?.into_iter().collect() } else { IdBits::default() };
        Ok(Iq {
            py,
            mind,
            pool: Held::of(mind.getattr("pool")?)?,
            plans: inq.getattr("plans")?.downcast_into()?,
            done: inq.getattr("done")?.downcast_into()?,
            clause: py.import_bound("molecules")?.getattr("clause")?,
            actions: actions_v.into_iter().collect(),
            actions_sorted,
            still: inq.getattr("still")?.is_truthy()?,
            unexplained,
            persistence: get(&p, "persistence")?,
            floor: get(&p, "floor")?,
            credulity: get(&p, "credulity")?,
            confound: flag(&p, "confound_experiments")?,
            ask_exp: p.getattr("ask_experiments").map_or(false, |x| x.is_truthy().unwrap_or(false)),   // (the site's Params predate it)
            causes: core.ids.id("causes"),
            conditioned_by: core.ids.id("conditioned_by"),
            standing: FxSet::default(),
        })
    }

    fn rels(&self, core: &Core, c: u32) -> Vec<(u32, u32, [f64; 3])> {
        core.reg.rels(c).collect()
    }
    fn has_rel(&self, core: &Core, c: u32, r: u32, o: u32) -> bool {
        core.reg.get(c, r, o).is_some()
    }
    /// Inquiry.decay: what an experiment is still worth for having been done before
    fn decay(&self, eid: &str) -> PyResult<f64> {
        let n: f64 = self.done.call_method1("get", (eid, 0))?.extract()?;
        Ok(self.persistence / (self.persistence + n))
    }
    /// Inquiry.changes: actions seen to cause something
    fn changes(&self, core: &Core, reg: &Reg) -> Vec<u32> {
        self.actions_sorted.iter().copied().filter(|&a| reg.funding(core, a, self.causes) >= 1.0).collect()
    }
    /// Inquiry.preparations: what could be changed before c — each other action that changes something, and each not yet tried; one
    /// ruled out ("not:a") left out
    fn preparations(&self, core: &mut Core, reg: &Reg, c: u32) -> Vec<u32> {
        let mut out: Vec<u32> = self.changes(core, reg).into_iter().filter(|&a| a != c).collect();
        out.extend(self.actions_sorted.iter().copied().filter(|&a| a != c && reg.funding(core, a, self.causes) <= 0.0));
        let nots: Vec<u32> = out.iter().map(|&a| core.ids.id(&format!("not:{}", core.ids.s(a)))).collect();
        out.into_iter().zip(nots).filter(|&(_, n)| !self.has_rel(core, c, self.conditioned_by, n)).map(|(a, _)| a).collect()
    }
    /// Inquiry.untried_for: the changes the actions cause, seen in fewer than one (still world) / two of the situations recorded for
    /// c's readings
    fn untried_for(&self, core: &mut Core, c: u32) -> PyResult<IdBits> {
        let meta = self.mind.getattr("meta")?;
        if meta.is_none() {
            return Ok(IdBits::default());
        }
        let modes = meta.getattr("modes")?;
        let splits: Bound<'_, PyDict> = meta.getattr("splits")?.downcast_into()?;
        let mut seen: FxMap<u32, i64> = FxMap::default();
        let (mut todo, mut n) = (vec![core.ids.s(c).to_string()], 0);
        while let Some(x) = todo.pop() {
            for h in modes.call_method1("get", (&x, PyList::empty_bound(self.py)))?.iter()? {
                n += 1;
                for f in strs(&h?.get_item(1)?, &mut core.ids)? {
                    *seen.entry(f).or_insert(0) += 1;
                }
            }
            if let Some(sp) = splits.get_item(&x)? {
                todo.push(sp.get_item("yes")?.extract()?);
                todo.push(sp.get_item("no")?.extract()?);
            }
        }
        let mut out = IdBits::default();
        if n == 0 {
            return Ok(out);
        }
        let need = if self.still { 1 } else { 2 };
        for &a in &self.actions_sorted {
            for (r, e, _) in self.rels(core, a) {
                if r == self.causes && seen.get(&e).copied().unwrap_or(0) < need {
                    out.insert(e);
                }
            }
        }
        Ok(out)
    }
    /// Inquiry.suggest: the experiments a question about c's slot r suggests: [(id, steps)]
    fn suggest(&self, core: &mut Core, reg: &Reg, r: &str, c: u32) -> PyResult<Vec<(String, Vec<String>)>> {
        let cs = core.ids.s(c).to_string();
        let act = self.actions.contains(c);
        let mut out: Vec<(String, Vec<String>)> = vec![];
        if self.ask_exp {   // (Params.ask_experiments) an ask on offer about c answers the question: the experiment "ask", its one step
            let suffix = format!("_{cs}");   // the ask push (Inquiry.suggest's first branch; the asks sorted, as Python sorts them)
            for &a in &self.actions_sorted {
                let as_ = core.ids.s(a);
                if as_.starts_with("ask_push:") && as_.ends_with(&suffix) {
                    out.push((format!("exp:ask:{r}:{cs}"), vec![as_.to_string()]));
                }
            }
        }
        if r == "causes" && act {
            out.push((format!("exp:causes:{cs}"), vec![cs.clone()]));
        }
        if (r == "causes" || r == "conditions") && act && self.unexplained.contains(c) && !self.still {
            for k in [1, 2] {
                let mut steps = vec!["wait".to_string(); k];
                steps.push(cs.clone());
                out.push((format!("exp:{r}:{cs}:after_{k}"), steps));
            }
        }
        if r == "conditions" && act {
            let firsts = self.preparations(core, reg, c);
            let new = self.untried_for(core, c)?;
            let leads: Vec<u32> = firsts.iter().copied()
                .filter(|&a| self.rels(core, a).iter().any(|&(rel, e, _)| rel == self.causes && new.contains(e))).collect();
            let told: Vec<u32> = self.rels(core, c).iter()
                .filter(|&&(rel, o, x)| rel == self.conditioned_by && x[1] > 0.0 && !core.ids.s(o).starts_with("not:")).map(|x| x.1).collect();
            let preps = self.preparations(core, reg, c);
            let mut told_leads: Vec<u32> = preps.iter().copied()
                .filter(|&a| told.iter().any(|&o| self.has_rel(core, a, self.causes, o))).collect();
            if !told.is_empty() && told_leads.is_empty() {
                let objs: FxSet<String> = told.iter().map(|&o| { let s = core.ids.s(o); s.rsplit_once('_').map_or(s, |x| x.0).to_string() }).collect();
                let owners = self.mind.getattr("understanding")?.getattr("owners")?;
                let mut tl = vec![];
                for &a in &preps {
                    let ow = owners.call_method1("get", (core.ids.s(a),))?;
                    if !ow.is_none() && objs.contains(&ow.extract::<String>()?) {
                        tl.push(a);
                    }
                }
                told_leads = tl;
            }
            let untried: Vec<u32> = if self.still { firsts.iter().copied().filter(|&a| reg.funding(core, a, self.causes) <= 0.0).collect() } else { vec![] };
            let rest: Vec<u32> = if !leads.is_empty() { leads } else if !untried.is_empty() { untried.into_iter().take(4).collect() } else { firsts.iter().copied().take(4).collect() };
            let chosen: Vec<u32> = if !told_leads.is_empty() && self.credulity < 0.5 {
                let mut v = told_leads.clone();
                v.extend(rest.iter().copied().filter(|a| !told_leads.contains(a)));
                v
            } else if !told_leads.is_empty() {
                told_leads
            } else {
                rest
            };
            for a in chosen {
                let as_ = core.ids.s(a).to_string();
                out.push((format!("exp:conditions:{cs}:{as_}"), vec![as_, cs.clone()]));
            }
        }
        if r == "caused_by" && !act {
            let untried: Vec<u32> = self.actions_sorted.iter().copied().filter(|&a| reg.funding(core, a, self.causes).partial_cmp(&0.0) != Some(std::cmp::Ordering::Greater)).take(2).collect();   // (not tried: not above 0, a NaN too)
            for a in untried {
                let as_ = core.ids.s(a).to_string();
                out.push((format!("exp:caused_by:{cs}:{as_}"), vec![as_]));
            }
            if !self.still {
                out.push((format!("exp:caused_by:{cs}:wait"), vec![]));
            }
        } else if r == "co_occurs" && act {
            out.push((format!("exp:co_occurs:{cs}"), vec![cs.clone()]));
        } else if r == "co_occurs" && !self.still {
            out.push((format!("exp:co_occurs:{cs}:wait"), vec![]));
        }
        if r == "co_occurs" && !act && self.confound {
            let makers: Vec<u32> = self.actions_sorted.iter().copied()
                .filter(|&a| reg.funding(core, a, self.causes) > 0.0 && self.has_rel(core, a, self.causes, c)).collect();
            for push in makers {
                for prep in self.preparations(core, reg, push).into_iter().take(4) {
                    let (ps, us) = (core.ids.s(prep).to_string(), core.ids.s(push).to_string());
                    out.push((format!("exp:co_occurs:{cs}:{ps}:{us}"), vec![ps, us]));
                }
            }
        }
        Ok(out)
    }
    /// an experiment offered at value v: planned, standing, and in the pool at v (at least what it had) unless worth nothing more
    fn offer(&mut self, eid: &str, plan: (&str, &str, Vec<String>), v: f64, about: &str, site: String) -> PyResult<()> {
        let py = self.py;
        self.standing.insert(eid.to_string());
        self.plans.set_item(eid, (plan.0, plan.1, PyList::new_bound(py, plan.2)))?;
        if v < self.floor {
            return Ok(());
        }
        match self.pool.get_item(eid)? {
            Some(m) => {
                let a: f64 = get(&m, "act")?;
                m.setattr("act", if v > a { v } else { a })?;
            }
            None => {
                let kw = PyDict::new_bound(py);
                kw.set_item("tags", PyTuple::new_bound(py, ["experiment", &format!("about:{about}")]))?;
                kw.set_item("sites", PyTuple::new_bound(py, [site]))?;
                let m = self.clause.call((eid,), Some(&kw))?;
                self.pool.set_item(eid, &m)?;
                m.setattr("act", v)?;
            }
        }
        Ok(())
    }
}

/// Inquiry.observe
pub(crate) fn observe(core: &mut Core, py: Python<'_>, mind: &Bound<'_, PyAny>, rec: &Bound<'_, PyDict>) -> PyResult<()> {
    let p = mind.getattr("p")?;
    let inq = mind.getattr("inquiry")?;
    let und = mind.getattr("understanding")?;
    let meta = mind.getattr("meta")?;
    let mut iq = Iq::new(core, py, mind)?;
    let reg = Reg::new(core, mind)?;
    let m0: f64 = get(&p, "sov_m0")?;
    let terr = mind.getattr("territory")?;
    let served = terr.getattr("served")?;
    let released = und.getattr("__dict__")?.downcast_into::<PyDict>()?.get_item("released")?;
    // the standing questions' experiments, paid by how open their slot is (times what its ownership slot pays)
    for (q, cr) in und.getattr("questions")?.downcast_into::<PyDict>()?.iter() {
        let (c, r): (String, String) = cr.extract()?;
        if let Some(rel) = &released {
            if rel.contains((c.as_str(), r.as_str()))? {
                continue;
            }
        }
        if !iq.pool.contains(&q)? {
            continue;
        }
        let (ci, ri) = (core.ids.id(&c), core.ids.id(&r));
        let f = reg.funding(core, ci, ri) / m0;
        let mut value = 1.0 - if f < 1.0 { f } else { 1.0 };
        if !served.is_none() {
            let e = served.call_method1("get", (c.as_str(),))?;
            value *= if e.is_none() { 0.0 } else { e.get_item(0)?.extract::<f64>()? };
        }
        for (eid, steps) in iq.suggest(core, &reg, &r, ci)? {
            let v = value * iq.decay(&eid)?;
            iq.offer(&eid, (&r, &c, steps), v, &c, format!("{r}?{c}"))?;
        }
    }
    let cx = Cx::new(core, py, mind)?;
    // a uniqueness / contested question suggests probes: a claim on the region tried again
    let pool_ids = |iq: &Iq| -> PyResult<Vec<String>> { iq.pool.keys().iter().map(|k| k.extract()).collect() };
    for q in pool_ids(&iq)?.into_iter().filter(|q| q.starts_with("own:q:uniqueness:") || q.starts_with("own:q:contested:")) {
        let parts: Vec<&str> = q.split(':').collect();
        let (r, kind) = (parts[parts.len() - 1].to_string(), parts[2].to_string());
        let Some(row) = core.ids.get(&r).and_then(|ri| core.terr.as_ref().unwrap().at.get(&ri).copied()) else { continue };
        let claims: Vec<u32> = core.terr.as_ref().unwrap().rows[row].claims.iter().map(|x| x.0).collect();
        let mut cs: Vec<u32> = vec![];
        for c in claims {
            if iq.actions.contains(c) && !futile(core, &cx, c)? {
                cs.push(c);
            }
        }
        cs.sort_by(|&a, &b| core.ids.s(a).cmp(core.ids.s(b)));
        for c in cs {
            let cs_ = core.ids.s(c).to_string();
            let eid = format!("exp:probe:{cs_}");
            let v = pull(core, &cx, &format!("own:{kind}:{r}"))? * iq.decay(&eid)?;
            iq.offer(&eid, ("probe", &cs_, vec![cs_.clone()]), v, &cs_, format!("probe?{cs_}"))?;
        }
    }
    // a want whose way is known but whose condition is not met, and not the agent's to make: wait for it, watching
    if meta.is_truthy()? && !iq.still {
        let mut wants: Vec<(String, String)> = terr.getattr("wants")?.downcast_into::<PyDict>()?.iter()
            .map(|(r, g)| Ok((r.extract()?, g.extract()?))).collect::<PyResult<_>>()?;
        wants.sort();
        let splits: Bound<'_, PyDict> = meta.getattr("splits")?.downcast_into()?;
        let modes = meta.getattr("modes")?;
        let leaves = inq.getattr("leaves")?;
        for (r, goal) in wants {
            let mut claims: Vec<String> = core.ids.get(&r).and_then(|ri| core.terr.as_ref().unwrap().at.get(&ri).copied())
                .map_or(vec![], |at| core.terr.as_ref().unwrap().rows[at].claims.iter().map(|x| core.ids.s(x.0).to_string()).collect());
            claims.sort();
            for c in claims {
                let Some(sp) = splits.get_item(&c)? else { continue };
                let tag: String = sp.get_item("tag")?.extract()?;
                if core.terr.as_ref().unwrap().facts.contains(core.ids.id(&tag)) {
                    continue;
                }
                let mut any_goal = false;
                for h in modes.call_method1("get", (sp.get_item("yes")?, PyList::empty_bound(py)))?.iter()? {
                    if h?.get_item(2)?.contains(goal.as_str())? {
                        any_goal = true;
                        break;
                    }
                }
                if !any_goal {
                    continue;
                }
                let ci = core.ids.id(&c);
                let mut own_way = false;
                for &a in &iq.actions_sorted.clone() {
                    let lv = leaves.call_method1("get", (core.ids.s(a), PyTuple::empty_bound(py)))?;
                    if lv.contains(tag.as_str())? {
                        let not_a = core.ids.id(&format!("not:{}", core.ids.s(a)));
                        if !iq.has_rel(core, ci, iq.conditioned_by, not_a) {
                            own_way = true;
                            break;
                        }
                    }
                }
                if own_way {
                    continue;
                }
                let eid = format!("exp:await:{c}");
                let v = pull(core, &cx, &format!("own:control:{r}"))? * iq.decay(&eid)?;
                iq.offer(&eid, ("await", &c, vec!["wait".into()]), v, &c, format!("await?{c}"))?;
            }
        }
    }
    // "what happens if I push here?": its claims' own causes experiments, paid by the instance's pull
    for q in pool_ids(&iq)?.into_iter().filter(|q| q.starts_with("own:q:unclaimed:")) {
        let r = q.rsplit(':').next().unwrap_or("").to_string();
        let Some(row) = core.ids.get(&r).and_then(|ri| core.terr.as_ref().unwrap().at.get(&ri).copied()) else { continue };
        let pay = pull(core, &cx, &format!("own:unclaimed:{r}"))?;
        let claims: Vec<u32> = core.terr.as_ref().unwrap().rows[row].claims.iter().map(|x| x.0).collect();
        let mut cs: Vec<u32> = claims.into_iter().filter(|&c| iq.actions.contains(c) && reg.funding(core, c, iq.causes) <= 0.0).collect();
        cs.sort_by(|&a, &b| core.ids.s(a).cmp(core.ids.s(b)));
        for c in cs {
            let cs_ = core.ids.s(c).to_string();
            let eid = format!("exp:causes:{cs_}");
            let v = pay * iq.decay(&eid)?;
            iq.offer(&eid, ("causes", &cs_, vec![cs_.clone()]), v, &cs_, format!("causes?{cs_}"))?;
        }
    }
    // "will they be there?": the claim tried to signal the need, then again once the watch ends
    for q in pool_ids(&iq)?.into_iter().filter(|q| q.starts_with("own:q:relation:")) {
        let r = q.rsplit(':').next().unwrap_or("").to_string();
        let c = terr.call_method0("relation_of")?.call_method1("get", (r.as_str(),))?;
        if !c.is_truthy()? {
            continue;
        }
        let c: String = c.extract()?;
        if !iq.actions.contains(core.ids.id(&c)) {
            continue;
        }
        let eid = format!("exp:summon:{c}");
        let v = pull(core, &cx, &format!("own:relation:{r}"))? * iq.decay(&eid)?;
        iq.offer(&eid, ("summon", &c, vec![c.clone(), c.clone()]), v, &c, format!("summon?{c}"))?;
    }
    for eid in pool_ids(&iq)?.into_iter().filter(|i| i.starts_with("exp:") && !iq.standing.contains(i)) {
        iq.pool.del_item(&eid)?;   // its question is answered or forgotten
    }
    if !p.getattr("mental_energy")?.is_none() {   // what inquiry offers is worth its value times the energy left
        let e: f64 = match mind.getattr("energy") { Ok(x) => x.extract()?, Err(_) => 1.0 };   // getattr(mind, "energy", 1.0)
        for eid in pool_ids(&iq)?.into_iter().filter(|i| i.starts_with("exp:")) {
            let m = iq.pool.get_item(&eid)?.unwrap();
            let a = get::<f64>(&m, "act")? * e;
            m.setattr("act", a)?;
            if a < iq.floor {
                iq.pool.del_item(&eid)?;
            }
        }
    }
    let levels = rec.get_item("levels")?.unwrap();
    let last = levels.get_item(levels.len()? - 1)?;
    let bids = last.get_item("bids")?;
    let mut top: Vec<(f64, String)> = vec![];
    for w in last.get_item("winners")?.iter()? {
        let w: String = w?.extract()?;
        if w.starts_with("exp:") && iq.pool.contains(&w)? {
            top.push((-bids.call_method1("get", (&w, 0.0))?.extract::<f64>()?, w));
        }
    }
    top.sort_by(|a, b| cmpf(a.0, b.0).then_with(|| a.1.cmp(&b.1)));
    rec.set_item("experiments", PyList::new_bound(py, top.into_iter().map(|x| x.1)))?;
    Ok(())
}

/// Inquiry.suggest for the core's own callers (R3's most_answerable): whether a question about c's slot r suggests any experiment.
/// Made once per caller (the actions, the register's view), asked per slot.
pub(crate) struct Suggester<'a, 'py> {
    iq: Iq<'a, 'py>,
    reg: Reg<'py>,
}

impl<'a, 'py> Suggester<'a, 'py> {
    pub(crate) fn new(core: &mut Core, py: Python<'py>, mind: &'a Bound<'py, PyAny>) -> PyResult<Self> {
        Ok(Suggester { iq: Iq::new(core, py, mind)?, reg: Reg::new(core, mind)? })
    }
    pub(crate) fn any(&self, core: &mut Core, r: &str, c: u32) -> PyResult<bool> {
        Ok(!self.iq.suggest(core, &self.reg, r, c)?.is_empty())
    }
}
