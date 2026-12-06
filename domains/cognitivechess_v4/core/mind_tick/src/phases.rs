//! R4: Phases.observe in an acting mind (the territory serves): the phases read off the ownership graph (Phases.graph), then
//! closure, half-life and Pandora (Phases.finish / close, graph). The phases' state stays the Python objects (info, stored, log,
//! prev_live / prev_open, closed_by_claim), written in Python's sequence; the sets whose order is state are Python's own, made by
//! the same operations.

use crate::territory::{live, open_slots, slots_of, Cx};
use crate::*;
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList, PySet, PyTuple};

struct Ph<'a, 'py> {
    py: Python<'py>,
    mind: &'a Bound<'py, PyAny>,
    phases: Bound<'py, PyAny>,
    pool: Held<'py>,
    info: Bound<'py, PyDict>,
    stored: Held<'py>,
    log: Bound<'py, PyList>,
    rec: &'a Bound<'py, PyDict>,
    clause: Bound<'py, PyAny>,
    replace: Bound<'py, PyAny>,
    t: i64,
    refreshed: FxSet<String>,
}

const CLOSABLE: [&str; 4] = ["frustration", "anger", "anxiety", "sadness"];

impl<'a, 'py> Ph<'a, 'py> {
    /// Phases.form: form or refresh a phase molecule
    fn form(&mut self, kind: &str, anchor: &str, sites: &[String], grounded: bool, goal: Option<&str>) -> PyResult<()> {
        let py = self.py;
        let p = format!("phase:{kind}:{anchor}");
        if let Some(m) = self.pool.get_item(&p)? {
            m.setattr("act", 1.0)?;
            self.refreshed.insert(p);
            return Ok(());
        }
        let old = self.stored.pop(&p)?.unwrap_or_else(|| py.None().into_bound(py));
        let m = if old.is_none() {
            let kw = PyDict::new_bound(py);
            kw.set_item("tags", PyTuple::new_bound(py, ["phase", kind, &format!("about:{anchor}")]))?;
            kw.set_item("sites", PyTuple::new_bound(py, sites))?;
            self.clause.call((&p,), Some(&kw))?
        } else {
            old.clone()
        };
        let kw = PyDict::new_bound(py);
        kw.set_item("act", 1.0)?;
        self.pool.set_item(&p, self.replace.call((m,), Some(&kw))?)?;
        let inf = PyDict::new_bound(py);
        inf.set_item("kind", kind)?;
        inf.set_item("anchor", anchor)?;
        inf.set_item("born", self.t)?;
        inf.set_item("grounded", grounded)?;
        inf.set_item("goal", goal)?;
        self.info.set_item(&p, inf)?;
        self.log.append((self.t, if old.is_none() { "formed" } else { "re-opened" }, &p))?;
        self.rec.get_item("phases")?.unwrap().downcast_into::<PyList>()?.append(&p)?;
        self.refreshed.insert(p);
        Ok(())
    }

    /// Phases.live: the phases in the pool, in info's order
    fn live(&self) -> PyResult<Vec<String>> {
        let mut out = vec![];
        for (p, _) in self.info.iter() {
            let p: String = p.extract()?;
            if self.pool.contains(&p)? {
                out.push(p);
            }
        }
        Ok(out)
    }

    fn info_of(&self, p: &str, k: &str) -> PyResult<Bound<'py, PyAny>> {
        self.info.get_item(p)?.unwrap().call_method1("get", (k,))
    }
}

/// Phases.observe (the graph's reading, then finish with graph=True)
pub(crate) fn observe(core: &mut Core, py: Python<'_>, mind: &Bound<'_, PyAny>, rec: &Bound<'_, PyDict>) -> PyResult<()> {
    let terr = mind.getattr("territory")?;
    if terr.getattr("served")?.is_none() {
        return Err(fail("R4: Phases.observe without a serving territory (the hand-written phases) is not built".into()));
    }
    let phases = mind.getattr("phases")?;
    let mut ph = Ph {
        py,
        mind,
        pool: Held::of(mind.getattr("pool")?)?,
        info: phases.getattr("info")?.downcast_into()?,
        stored: Held::of(phases.getattr("stored")?)?,
        log: phases.getattr("log")?.downcast_into()?,
        phases,
        rec,
        clause: py.import_bound("molecules")?.getattr("clause")?,
        replace: py.import_bound("dataclasses")?.getattr("replace")?,
        t: get(mind, "t")?,
        refreshed: FxSet::default(),
    };
    let cx = Cx::new(core, py, mind)?;
    graph(core, &cx, &mut ph)?;
    finish(core, &cx, &mut ph)
}

fn row_of<'s>(core: &'s Core, r: &str) -> Option<&'s territory::RowS> {
    let s = core.terr.as_ref()?;
    core.ids.get(r).and_then(|ri| s.at.get(&ri)).map(|&at| &s.rows[at])
}

/// Phases.graph: anxiety, frustration, sadness, anger, curiosity, joy, gratitude, resignation, calm, read off the ownership graph
fn graph(core: &mut Core, cx: &Cx, ph: &mut Ph) -> PyResult<()> {
    let py = ph.py;
    let mind = ph.mind;
    let take = |r: &str| vec![format!("take?{r}")];
    let blame = |w: &str| vec![format!("blame?{w}")];
    let live_set = live(core, cx)?;
    let mut live_v = slots_of(&live_set)?;
    live_v.sort();
    let mut top: FxSet<String> = FxSet::default();
    if let Some(levels) = ph.rec.get_item("levels")?.filter(|l| l.is_truthy().unwrap_or(false)) {
        for w in levels.get_item(levels.len()? - 1)?.get_item("winners")?.iter()? {
            top.insert(w?.extract()?);
        }
    }
    for (k, r) in &live_v {
        let inst = format!("own:{k}:{r}");
        let (failed, other_since, fails, taken_by) = match row_of(core, r) {
            Some(row) => (row.failed, row.other_since, row.fails, row.taken_by.map(|w| core.ids.s(w).to_string())),
            None => (false, false, 0, None),
        };
        let failing = k == "control" || (k == "contested" && failed && !other_since);
        if failing && fails >= 2 {
            ph.form("frustration", &inst, &take(r), true, Some(&inst))?;
        } else if k == "contested" && failed && !other_since && fails == 1 {
            ph.form("anxiety", &inst, &take(r), true, Some(&inst))?;
        }
        if k == "lost" {
            ph.form("sadness", &inst, &take(r), true, Some(&inst))?;
            if let Some(w) = &taken_by {
                ph.form("anger", &format!("other:{w}"), &blame(w), true, Some(&inst))?;
            }
        }
        if k == "unclaimed" && top.contains(&inst) {
            ph.form("curiosity", &inst, &[], true, None)?;
        }
    }
    // a lost slot opening while parked still grieves, once
    let prev_open = ph.phases.getattr("prev_open")?;
    let live_keys: FxSet<(String, String)> = live_v.iter().cloned().collect();
    let open_now = open_slots(core, cx)?;
    let mut parked_open: Vec<(String, String)> = slots_of(&open_now)?.into_iter().filter(|x| !live_keys.contains(x)).collect();
    parked_open.sort();
    for (k, r) in &parked_open {
        if k == "lost" && !prev_open.contains((k.as_str(), r.as_str()))? {
            let inst = format!("own:lost:{r}");
            ph.form("sadness", &inst, &take(r), true, Some(&inst))?;
            if let Some(w) = row_of(core, r).and_then(|row| row.taken_by).map(|w| core.ids.s(w).to_string()) {
                ph.form("anger", &format!("other:{w}"), &blame(&w), true, Some(&inst))?;
            }
        }
    }
    // anger: a frustrated slot whose claim is conditioned on a state a purposeful other keeps
    let others: Vec<(String, String)> = core.terr.as_ref().unwrap().rows.iter()
        .filter_map(|row| row.purpose.map(|g| (core.ids.s(row.r).to_string(), core.ids.s(g).to_string()))).collect();
    let meta = mind.getattr("meta")?;
    let splits: Option<Bound<'_, PyDict>> = if meta.is_truthy()? { Some(meta.getattr("splits")?.downcast_into()?) } else { None };
    let conditioned_by = core.ids.id("conditioned_by");
    for p in ph.live()? {
        if ph.info_of(&p, "kind")?.extract::<String>()? != "frustration" {
            continue;
        }
        let inst: String = ph.info_of(&p, "anchor")?.extract()?;
        let r = inst.rsplit(':').next().unwrap_or("").to_string();
        let claims: Vec<u32> = row_of(core, &r).map_or(vec![], |row| row.claims.iter().map(|x| x.0).collect());
        let mut conds: FxSet<String> = FxSet::default();
        for c in claims {
            let mut todo = vec![core.ids.s(c).to_string()];
            while let Some(x) = todo.pop() {
                if let Some(sp) = splits.as_ref().map(|s| s.get_item(&x)).transpose()?.flatten() {
                    conds.insert(sp.get_item("tag")?.extract()?);
                    todo.push(sp.get_item("yes")?.extract()?);
                    todo.push(sp.get_item("no")?.extract()?);
                }
            }
            for (rel, o, _) in core.reg.rels(c) {
                if rel == conditioned_by {
                    conds.insert(core.ids.s(o).to_string());
                }
            }
        }
        for (o, g) in &others {
            if o != &r && (conds.contains(&format!("{o}_{g}")) || conds.contains(&format!("not_{o}_{g}"))) {
                ph.form("anger", &format!("other:{o}"), &blame(o), true, Some(&inst))?;
            }
        }
    }
    // closed by a claim taking: (prev_live | prev_open) - is_open, on a region a claim took on and not lost now
    let is_open = open_slots(core, cx)?;
    let lost_now: FxSet<String> = slots_of(&is_open)?.into_iter().filter(|(k, _)| k == "lost").map(|(_, r)| r).collect();
    let took_now = cx.terr.getattr("took_now")?;
    let gone = ph.phases.getattr("prev_live")?.call_method1("__or__", (&prev_open,))?.call_method1("__sub__", (&is_open,))?;
    let closed = PySet::empty_bound(py)?;
    for x in gone.iter()? {
        let (k, r): (String, String) = x?.extract()?;
        if took_now.contains(r.as_str())? && !lost_now.contains(&r) {
            closed.add((k, r))?;
        }
    }
    let mut cl = slots_of(&closed)?;
    let by_claim = PySet::empty_bound(py)?;
    for (k, r) in &cl {
        by_claim.add(format!("own:{k}:{r}"))?;
    }
    cl.sort();
    for (k, r) in &cl {
        ph.form("joy", &format!("own:{k}:{r}"), &[], true, None)?;
    }
    ph.phases.setattr("closed_by_claim", &by_claim)?;
    let und = mind.getattr("understanding")?;
    let t: i64 = get(mind, "t")?;
    if !und.is_none() {
        for b in und.getattr("belied")?.iter()? {
            let b = b?;
            let (bt, who) = (b.get_item(0)?.extract::<i64>()?, b.get_item(1)?);
            if bt == t - 1 && who.is_truthy()? {
                let w: String = who.extract()?;
                ph.form("anger", &format!("other:{w}"), &blame(&w), true, None)?;
            }
        }
    }
    let mut helped: Vec<(String, String)> = cx.terr.getattr("helped_now")?.downcast_into::<PyDict>()?.iter()
        .map(|(r, w)| Ok((r.extract()?, w.extract()?))).collect::<PyResult<_>>()?;
    helped.sort();
    for (r, w) in helped {
        ph.form("gratitude", &format!("other:{w}"), &[], true, None)?;
        by_claim.add(format!("own:control:{r}"))?;
    }
    cx.terr.setattr("helped_now", PyDict::new_bound(py))?;
    let mut gave: Vec<String> = strs(&cx.terr.getattr("gave_up_now")?, &mut core.ids)?.into_iter().map(|r| core.ids.s(r).to_string()).collect();
    gave.sort();
    for r in gave {
        ph.form("resignation", &format!("own:control:{r}"), &[], true, None)?;
        by_claim.add(format!("own:control:{r}"))?;
    }
    cx.terr.setattr("gave_up_now", PySet::empty_bound(py)?)?;
    cx.terr.setattr("took_now", PySet::empty_bound(py)?)?;
    ph.phases.setattr("prev_live", &live_set)?;
    ph.phases.setattr("prev_open", &is_open)?;
    let calm: i64 = if live_set.is_empty() { get::<i64>(&ph.phases, "calm_for")? + 1 } else { 0 };
    ph.phases.setattr("calm_for", calm)?;
    if calm >= 5 {
        ph.form("calm", "pool", &[], true, None)?;
    }
    Ok(())
}

/// Phases.finish (graph): closure, then half-life (a phase not refreshed fades; expired with its sites open it is stored open), then
/// Pandora (a stored phase re-opens when its anchor comes back: here its instance live again)
fn finish(core: &mut Core, cx: &Cx, ph: &mut Ph) -> PyResult<()> {
    let py = ph.py;
    let mind = ph.mind;
    let p_ = mind.getattr("p")?;
    let (phase_h, floor): (f64, f64) = (get(&p_, "phase_h")?, get(&p_, "floor")?);
    let closed_l: Bound<'_, PyList> = ph.rec.get_item("closed")?.unwrap().downcast_into()?;
    let by_claim = ph.phases.getattr("closed_by_claim")?;
    // Phases.close (graph): a grounded grudge whose goal is met closes, stored or active; a frustration / anxiety / sadness whose
    // instance closed by a claim closes
    let mut first: Vec<String> = ph.live()?;
    for (p, _) in ph.stored.iter() {
        first.push(p.extract()?);
    }
    for p in first {
        let kind: String = ph.info_of(&p, "kind")?.extract()?;
        let met = kind == "anger" && ph.info_of(&p, "grounded")?.is_truthy()? && by_claim.contains(ph.info_of(&p, "goal")?)?;
        if met {
            ph.pool.pop(&p)?;
            ph.stored.pop(&p)?;
            closed_l.append(&p)?;
            ph.log.append((ph.t, "closed", &p))?;
        }
    }
    for p in ph.live()? {
        let kind: String = ph.info_of(&p, "kind")?.extract()?;
        if ["frustration", "anxiety", "sadness"].contains(&kind.as_str()) && by_claim.contains(ph.info_of(&p, "anchor")?)? {
            ph.pool.del_item(&p)?;
            ph.stored.pop(&p)?;
            closed_l.append(&p)?;
            ph.log.append((ph.t, "closed", &p))?;
        }
    }
    for p in ph.live()? {
        if ph.refreshed.contains(&p) {
            continue;
        }
        let m = ph.pool.get_item(&p)?.unwrap();
        let a = get::<f64>(&m, "act")? * pypow(0.5, 1.0 / phase_h);
        m.setattr("act", a)?;
        if a < floor {
            let m = ph.pool.pop(&p)?.ok_or_else(|| fail("a phase gone from the pool".into()))?;
            let kind: String = ph.info_of(&p, "kind")?.extract()?;
            if CLOSABLE.contains(&kind.as_str()) {
                ph.stored.set_item(&p, m)?;
                ph.log.append((ph.t, "expired open", &p))?;
            } else {
                ph.log.append((ph.t, "expired", &p))?;
            }
        }
    }
    let mut back: FxSet<String> = FxSet::default();
    for x in mind.getattr("perceived")?.iter()? {
        back.insert(x?.extract()?);
    }
    for x in ph.rec.get_item("reached")?.unwrap().iter()? {
        back.insert(x?.extract()?);
    }
    let lv = live(core, cx)?;
    for (k, r) in slots_of(&lv)? {
        back.insert(format!("own:{k}:{r}"));
    }
    let stored_now: Vec<String> = ph.stored.keys().iter().map(|k| k.extract()).collect::<PyResult<_>>()?;
    let phases_l: Bound<'_, PyList> = ph.rec.get_item("phases")?.unwrap().downcast_into()?;
    for p in stored_now {
        let anchor: String = ph.info_of(&p, "anchor")?.extract()?;
        if back.contains(&anchor) {
            let m = ph.stored.pop(&p)?.ok_or_else(|| fail("a phase gone from storage".into()))?;
            let kw = PyDict::new_bound(py);
            kw.set_item("act", 1.0)?;
            ph.pool.set_item(&p, ph.replace.call((m,), Some(&kw))?)?;
            ph.info.get_item(&p)?.unwrap().set_item("born", ph.t)?;
            ph.log.append((ph.t, "re-opened", &p))?;
            phases_l.append(&p)?;
        }
    }
    Ok(())
}
