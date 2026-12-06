//! R3: the meta layer's work each tick — Meta.observe (the operations its winners fire, its predictions scored, new meta molecules
//! from this tick's events), Meta.boundary (the context tag that splits a conflated thought's outcomes) and Meta.target_unknowns.
//! The meta layer's state is Python's: its writers (operate, check, emit) are called as Python's, at the same points; so are
//! Mind.runner_up and Meta.answerable (Inquiry.suggest: R4).

use crate::ids::Kind;
use crate::understanding::Reg;
use crate::*;
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList, PySet, PyString};
use std::rc::Rc;

/// An outcome's situation, as membership: a frozenset, or a Situation (its base, shared by the slice, less the concept's own tags).
struct Ctx {
    base: Rc<IdBits>,
    base_ids: Rc<Vec<u32>>,
    minus: IdBits,
}

impl Ctx {
    fn contains(&self, c: u32) -> bool {
        self.base.contains(c) && !self.minus.contains(c)
    }
}

/// Meta.boundary(hist): the context tag that best separates good from bad outcomes into two predictable halves (each at least 75%
/// one way, opposite ways, at least two outcomes each), or None. The tags tried in sorted order; the first of the purest kept.
/// (A module function holding no core: Python's differentiate calls it while the core may be running Meta.observe.)
#[pyfunction]
pub(crate) fn boundary(hist: &Bound<'_, PyAny>) -> PyResult<Option<String>> {
    let mut ids = Ids::new(false);
    // (v4: the site's molecules predates Situation, Params.shared_situations' context; without it every context is a plain set)
    let situation = hist.py().import_bound("molecules")?.getattr("Situation").ok();
    let mut bases: FxMap<usize, (Rc<IdBits>, Rc<Vec<u32>>)> = FxMap::default();
    let mut rows: Vec<(Ctx, bool)> = vec![];
    for h in hist.iter()? {
        let h = h?;
        let (ctx, o) = (h.get_item(1)?, h.get_item(2)?);
        let good = o.gt(0)?;
        let (base_o, minus) = if situation.as_ref().map_or(Ok(false), |s| ctx.is_instance(s))? {
            (ctx.getattr("base")?, strs(&ctx.getattr("minus")?, &mut ids)?.into_iter().collect())
        } else {
            (ctx.clone(), IdBits::default())
        };
        let key = base_o.as_ptr() as usize;   // (a slice's facts, shared by every outcome of the slice: read once)
        let (b, ids) = match bases.get(&key) {
            Some(x) => x.clone(),
            None => {
                let xs = strs(&base_o, &mut ids)?;
                let x = (Rc::new(xs.iter().copied().collect::<IdBits>()), Rc::new(xs));
                bases.insert(key, x.clone());
                x
            }
        };
        rows.push((Ctx { base: b, base_ids: ids, minus }, good));
    }
    let mut tags: Vec<u32> = vec![];
    let mut seen = IdBits::default();
    for (ctx, _) in &rows {
        for &t in ctx.base_ids.iter() {
            if !ctx.minus.contains(t) && seen.insert(t) {
                tags.push(t);
            }
        }
    }
    tags.sort_by(|a, b| ids.s(*a).cmp(ids.s(*b)));
    let mut best: Option<(f64, u32)> = None;
    for c in tags {
        let (mut ny, mut gy, mut nn, mut gn) = (0usize, 0usize, 0usize, 0usize);
        for (ctx, good) in &rows {
            if ctx.contains(c) {
                ny += 1;
                gy += *good as usize;
            } else {
                nn += 1;
                gn += *good as usize;
            }
        }
        if ny < 2 || nn < 2 {
            continue;
        }
        let (py_, pn) = (gy as f64 / ny as f64, gn as f64 / nn as f64);
        let my = if 1.0 - py_ > py_ { 1.0 - py_ } else { py_ };   // max(py, 1 - py): the first of equals
        let mn = if 1.0 - pn > pn { 1.0 - pn } else { pn };
        let purity = my + mn;
        if my >= 0.75 && mn >= 0.75 && (py_ > 0.5) != (pn > 0.5) && best.is_none_or(|b| purity > b.0) {
            best = Some((purity, c));
        }
    }
    Ok(best.map(|b| ids.s(b.1).to_string()))
}

/// Meta.target_unknowns (Params.meta_targets): from the decision tree, the concept with open slots most decisions pass through, and
/// the one most failed decisions pass through; each forms meta:relevant:<concept> if none stands for it.
fn target_unknowns(slf: &Bound<'_, Core>, mind: &Bound<'_, PyAny>, meta: &Bound<'_, PyAny>, rec: &Bound<'_, PyAny>) -> PyResult<()> {
    let py = mind.py();
    let und = mind.getattr("understanding")?;
    let Some(tree) = mind.getattr("__dict__")?.downcast_into::<PyDict>()?.get_item("decision_tree")? else { return Ok(()) };
    if !tree.is_truthy()? || und.is_none() {
        return Ok(());
    }
    let watch = meta.getattr("watch")?;
    let own = ["meta:", "own:", "phase:", "exp:", "q:", "sov:"];
    for counts in [tree.get_item("nodes")?, tree.call_method1("get", ("failed", PyDict::new_bound(py)))?] {
        // the first node, by sorted(((n, c) for n, c in counts.items() if concept(n)), key=lambda x: (-x[1], x[0])), whose concept
        // has open slots (the core's work: no Python is called in it)
        let pick: Option<String> = {
            let mut core = slf.borrow_mut();
            let core = &mut *core;
            let reg = Reg::new(core, mind)?;
            let mut ranked: Vec<(f64, String, String, u32)> = vec![];
            for (node, n) in counts.downcast_into::<PyDict>()?.iter() {
                let (kind, s): (String, String) = node.extract()?;
                let c = match kind.as_str() {
                    "thought" => s.clone(),
                    "bond" => s.split_once(':').map_or("", |x| x.1).split('>').next().unwrap_or("").to_string(),
                    _ => continue,
                };
                let ci = core.ids.id(&c);
                let cc = core.ids.co_or_base(ci);   // concept_of(n) or n.split("|")[0]
                if core.ids.s(cc).is_empty() {
                    continue;
                }
                ranked.push((-n.extract::<f64>()?, kind, s, cc));
            }
            ranked.sort_by(|a, b| cmpf(a.0, b.0).then_with(|| a.1.cmp(&b.1)).then_with(|| a.2.cmp(&b.2)));
            ranked.into_iter().map(|x| x.3).find(|&c| {
                let cs = core.ids.s(c);
                !own.iter().any(|p| cs.starts_with(p)) && !reg.open_slots(core, c).is_empty()
            }).map(|c| core.ids.s(c).to_string())
        };
        if let Some(cs) = pick {
            if !watch.contains(format!("meta:relevant:{cs}"))? {
                let kw = PyDict::new_bound(py);
                kw.set_item("state", und.call_method1("level", (cs.as_str(),))?)?;
                meta.call_method("emit", ("relevant", cs.as_str(), rec), Some(&kw))?;
            }
        }
    }
    Ok(())
}

/// a closed entry's id: the id itself, or (id, why)'s
fn first_of<'py>(c: Bound<'py, PyAny>) -> PyResult<Bound<'py, PyAny>> {
    if c.is_instance_of::<PyString>() { Ok(c) } else { c.get_item(0) }
}

/// Meta.observe(rec). The core is borrowed only for its own work, never across a call to Python (which may reach the core again).
pub(crate) fn observe<'py>(slf: &Bound<'py, Core>, py: Python<'py>, mind: &Bound<'py, PyAny>, rec: &Bound<'py, PyAny>) -> PyResult<()> {
    let meta = mind.getattr("meta")?;
    let p = mind.getattr("p")?;
    let pool = Held::of(mind.getattr("pool")?)?;
    let watch = meta.getattr("watch")?;
    let t: i64 = get(mind, "t")?;
    let levels = rec.get_item("levels")?;
    let top: Vec<String> = levels.get_item(-1)?.get_item("winners")?.extract()?;
    // the operations its winners fire (the list made before any fires)
    let mut fire = vec![];
    for i in top.iter().filter(|i| i.starts_with("meta:")) {
        if watch.contains(i.as_str())? {
            fire.push(i.clone());
        }
    }
    for mid in fire {
        meta.call_method1("operate", (mid.as_str(), rec))?;
    }
    // events: {closed} | {reopened} | {filled}, Python's own sets, iterated as Python iterates them
    let closed: Vec<Bound<'py, PyAny>> = rec.get_item("closed")?.iter()?.map(|c| first_of(c?)).collect::<PyResult<_>>()?;
    let firsts = |k: &str| -> PyResult<Vec<Bound<'py, PyAny>>> { rec.get_item(k)?.iter()?.map(|x| x?.get_item(0)).collect() };
    let set_of = |xs: &[Bound<'py, PyAny>]| PySet::new_bound(py, xs.iter());
    let u = set_of(&closed)?.call_method1("__or__", (set_of(&firsts("reopened")?)?,))?.call_method1("__or__", (set_of(&firsts("filled")?)?,))?;
    let events = meta.getattr("events")?;
    for i in u.iter()? {
        events.call_method1("append", ((t, i?),))?;
    }
    meta.call_method1("check", (rec,))?;
    // the last five tops (and, with Params.loops_when_free, the last five in slices the mind could act in)
    let blocked = rec.get_item("blocked")?;
    let last5 = |prev: Vec<Bound<'py, PyAny>>| -> PyResult<Bound<'py, PyList>> {
        let l = PyList::new_bound(py, prev);
        l.append(PySet::new_bound(py, top.iter())?)?;
        let n = l.len();
        Ok(l.get_slice(n.saturating_sub(5), n))
    };
    meta.setattr("tops", last5(meta.getattr("tops")?.iter()?.collect::<PyResult<_>>()?)?)?;
    let loops_when_free = flag(&p, "loops_when_free")?;
    let md: Bound<'py, PyDict> = mind.getattr("__dict__")?.downcast_into()?;
    let free_ = if loops_when_free { md.get_item("free_to_act")?.map_or(Ok(true), |x| x.is_truthy())? } else { true };
    let mtd: Bound<'py, PyDict> = meta.getattr("__dict__")?.downcast_into()?;
    if loops_when_free && free_ {
        let prev = mtd.get_item("tops_free")?.map_or(Ok(vec![]), |x| x.iter()?.collect::<PyResult<Vec<_>>>())?;
        meta.setattr("tops_free", last5(prev)?)?;
    }
    // what each pool id is, read by the core in one stretch: (id, its kind, whether it is a push)
    let inv_ids: Vec<(String, u32, Kind, bool)>;
    let (tops_b, tops_free_b): (Vec<IdBits>, Vec<IdBits>);
    {
        let mut core = slf.borrow_mut();
        let core = &mut *core;
        let mut as_bits = |l: &Bound<'py, PyAny>| -> PyResult<Vec<IdBits>> {
            l.iter()?.map(|s| Ok(strs(&s?, &mut core.ids)?.into_iter().collect())).collect()
        };
        tops_b = as_bits(&meta.getattr("tops")?)?;
        tops_free_b = match mtd.get_item("tops_free")? { Some(x) => as_bits(&x)?, None => vec![] };
        let inv = core.ids.id("invitation");
        let mut v = vec![];
        for (k, m) in pool.iter() {
            let i: String = k.extract()?;
            let id = core.ids.id(&i);
            let push = loops_when_free && {
                let mi = mol_lists(&mut core.ids, &mut core.mols, &m)?;
                core.mols[&mi].has_tag(inv)
            };
            v.push((i, id, core.ids.k(id), push));
        }
        inv_ids = v;
    }
    // stuck and looping (but what lives by its own register: SOV molecules, phases, experiments, ownership, an answerable question)
    let stuck = meta.getattr("stuck")?;
    for (i, id, k, push_) in inv_ids {
        if i.starts_with("sov:") || k.phase || k.exp || k.own || (k.sov && meta.call_method1("answerable", (i.as_str(),))?.is_truthy()?) {
            continue;
        }
        if push_ && !free_ {
            continue;
        }
        let tops_ = if push_ { &tops_free_b } else { &tops_b };
        let b: f64 = blocked.call_method1("get", (i.as_str(), 0))?.extract()?;
        let s: i64 = if b > 0.0 { stuck.call_method1("get", (i.as_str(), 0))?.extract::<i64>()? + 1 } else { 0 };
        stuck.set_item(i.as_str(), s)?;
        if s == 3 {
            meta.call_method1("emit", ("stuck", i.as_str(), rec))?;
        }
        if b > 0.0 && tops_.iter().filter(|t| t.contains(id)).count() >= 3 && tops_.len() == 5 {
            meta.call_method1("emit", ("looping", i.as_str(), rec))?;
        }
    }
    // a box the world contradicted; a winner torn between two pulls; a surprise; what closed; the targets; boredom
    let contradicted = mind.getattr("contradicted")?;
    let seen: usize = get(&meta, "seen_contra")?;
    let boxes = Held::of(mind.getattr("boxes")?)?;
    let frozenset = py.import_bound("builtins")?.getattr("frozenset")?;
    let nc = contradicted.len()?;
    for k in seen..nc {
        let i = contradicted.get_item(k)?;
        let keys = match boxes.get_item(&i)? { Some(b) => frozenset.call1((b.get_item("keys")?,))?, None => frozenset.call0()? };
        let kw = PyDict::new_bound(py);
        kw.set_item("state", keys)?;
        meta.call_method("emit", ("wrong", i, rec), Some(&kw))?;
    }
    meta.setattr("seen_contra", nc)?;
    let nl = levels.len()?;
    if nl > 1 {
        let comps = PyList::empty_bound(py);
        for w in levels.get_item(nl - 2)?.get_item("winners")?.iter()? {
            if let Some(m) = pool.get_item(w?)? {
                comps.append(m)?;
            }
        }
        let res = levels.get_item(-1)?.get_item("res")?;
        for i in top.iter().filter(|i| !i.starts_with("meta:")) {
            let Some(m) = pool.get_item(i.as_str())? else { continue };
            let (best, second): (f64, f64) = mind.call_method1("runner_up", (m, &comps, nl - 1))?.extract()?;
            if best > 0.0 && second > 0.0 && best - second < 0.05 * best {
                let kw = PyDict::new_bound(py);
                kw.set_item("state", res.call_method1("get", (i.as_str(),))?)?;
                meta.call_method("emit", ("torn", i.as_str(), rec), Some(&kw))?;
            }
        }
    }
    let (s_d, s_prev) = (mind.getattr("S")?, mind.getattr("S_prev")?);
    for i in rec.get_item("reached")?.iter()? {
        let i = i?;
        let (a, b): (f64, f64) = (s_d.call_method1("get", (&i, 0.0))?.extract()?, s_prev.call_method1("get", (&i, 0.0))?.extract()?);
        if (if b > a { b } else { a }) >= 0.8 {
            meta.call_method1("emit", ("surprised", i, rec))?;
        }
    }
    for c in rec.get_item("closed")?.iter()? {
        meta.call_method1("emit", ("resolved", first_of(c?)?, rec))?;
    }
    if flag(&p, "meta_targets")? {
        target_unknowns(slf, mind, &meta, rec)?;
    }
    let boredom: f64 = rec.get_item("boredom")?.extract()?;
    let flat: i64 = if boredom < 0.05 { get::<i64>(&meta, "flat")? + 1 } else { 0 };
    meta.setattr("flat", flat)?;
    if flat == 5 {
        meta.call_method1("emit", ("bored", "pool", rec))?;
    }
    // meta molecules fade by their half-life, winning or not
    let decay = pypow(0.5, 1.0 / get::<f64>(&p, "h0")?);
    let mids: Vec<String> = watch.call_method0("keys")?.iter()?.map(|x| x?.extract()).collect::<PyResult<_>>()?;
    for mid in mids {
        if let Some(m) = pool.get_item(&mid)? {
            let a: f64 = get(&m, "act")?;
            m.setattr("act", a * decay)?;
        }
    }
    Ok(())
}
