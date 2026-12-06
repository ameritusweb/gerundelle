//! R4: the territory register's reading each tick — Territory.open_slots / live / pull / serve / unfillable / futile / observe — over
//! one snapshot of its rows per think (Snap: nothing in think's tail writes them), with the agent's base rate computed once (Python
//! recomputes it over every claim of every row at each contested pull). The register itself stays the Python object (the agent writes
//! it, R5): served, serves_of, parked, the instances and their questions are written there, sets in Python's own order (built by the
//! same adds in the same sequence). Territory.relation_of stays Python: it reads the meta layer's opposed / responsive record and
//! resets the territory's _memo as Python does, which the slots' memo semantics follow.

use crate::understanding::Reg;
use crate::*;
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyList, PySet, PyTuple};

/// A row of the register, as the tick reads it.
pub(crate) struct RowS {
    pub(crate) r: u32,
    pub(crate) claims: Vec<(u32, i64, i64)>, // push, tried, took — in the row's order
    pub(crate) tried: i64,
    pub(crate) took: i64,
    pub(crate) other: f64,
    pub(crate) other_since: bool,
    pub(crate) failed: bool,
    pub(crate) fails: i64,
    pub(crate) gone: bool,
    pub(crate) unknown: bool,
    pub(crate) tracked: bool,
    pub(crate) holder: u32,
    pub(crate) taken_by: Option<u32>,
    pub(crate) purpose: Option<u32>, // Territory.purpose: the one state something else keeps it in (two moves or more)
}

/// The register's rows and what the slots read beside them, once per think.
pub(crate) struct Snap {
    pub(crate) rows: Vec<RowS>,
    pub(crate) at: FxMap<u32, usize>,
    pub(crate) base: f64,
    wants: IdBits,
    given_up: IdBits,
    had: IdBits,
    given: IdBits,
    pub(crate) facts: IdBits, // what the agent perceives now (territory.facts)
    futile: FxMap<u32, bool>,
}

fn truthy(d: &Bound<'_, PyDict>, k: &str) -> PyResult<bool> {
    Ok(match d.get_item(k)? { Some(x) => x.is_truthy()?, None => false })
}

fn id_set(core: &mut Core, o: &Bound<'_, PyAny>) -> PyResult<IdBits> {
    Ok(if o.is_none() { IdBits::default() } else { strs(o, &mut core.ids)?.into_iter().collect() })
}

/// The snapshot for this think (made at its first use; Core.think_body lets it go).
pub(crate) fn snap(core: &mut Core, terr: &Bound<'_, PyAny>) -> PyResult<()> {
    if core.terr.is_some() {
        return Ok(());
    }
    let rows_d: Bound<'_, PyDict> = terr.getattr("rows")?.downcast_into()?;
    let (mut rows, mut at) = (Vec::with_capacity(rows_d.len()), FxMap::default());
    let (mut all_tried, mut all_took) = (0i64, 0i64);
    for (r, row) in rows_d.iter() {
        let r = core.ids.id(&r.extract::<String>()?);
        let row: Bound<'_, PyDict> = row.downcast_into()?;
        let mut claims = vec![];
        let (mut tried, mut took) = (0i64, 0i64);
        if let Some(cl) = row.get_item("claims")? {
            for (c, v) in cl.downcast_into::<PyDict>()?.iter() {
                let (a, b): (i64, i64) = (v.get_item(0)?.extract()?, v.get_item(1)?.extract()?);
                claims.push((core.ids.id(&c.extract::<String>()?), a, b));
                tried += a;
                took += b;
            }
        }
        all_tried += tried;
        all_took += took;
        let purpose = match row.get_item("other_to")? {
            Some(to) => {
                let to: Bound<'_, PyDict> = to.downcast_into()?;
                let mut n = 0i64;
                for (_, v) in to.iter() {
                    n += v.extract::<i64>()?;
                }
                if to.len() == 1 && n >= 2 { Some(core.ids.id(&to.keys().get_item(0)?.extract::<String>()?)) } else { None }
            }
            None => None,
        };
        let taken_by = match row.get_item("taken_by")? {
            Some(x) if x.is_truthy()? => Some(core.ids.id(&x.extract::<String>()?)),
            _ => None,
        };
        at.insert(r, rows.len());
        rows.push(RowS {
            r,
            claims,
            tried,
            took,
            other: row.get_item("other")?.map_or(Ok(0.0), |x| x.extract::<f64>())?,
            other_since: truthy(&row, "other_since")?,
            failed: truthy(&row, "failed")?,
            fails: row.get_item("fails")?.map_or(Ok(0), |x| x.extract::<i64>())?,
            gone: truthy(&row, "gone")?,
            unknown: truthy(&row, "unknown")?,
            tracked: truthy(&row, "tracked")?,
            holder: core.ids.id(&row.get_item("holder")?.map_or(Ok(String::new()), |x| x.extract::<String>())?),
            taken_by,
            purpose,
        });
    }
    let wants = {
        let w: Bound<'_, PyDict> = terr.getattr("wants")?.downcast_into()?;
        w.keys().iter().map(|k| k.extract::<String>().map(|s| core.ids.id(&s))).collect::<PyResult<IdBits>>()?
    };
    let snap = Snap {
        rows,
        at,
        base: if all_tried != 0 { all_took as f64 / all_tried as f64 } else { 0.5 },
        wants,
        given_up: id_set(core, &terr.getattr("given_up")?)?,
        had: id_set(core, &terr.getattr("had")?)?,
        given: id_set(core, &terr.getattr("given")?)?,
        facts: id_set(core, &terr.getattr("facts")?)?,
        futile: FxMap::default(),
    };
    core.terr = Some(snap);
    Ok(())
}

/// The handles and params the register's reading uses.
pub(crate) struct Cx<'a, 'py> {
    pub(crate) py: Python<'py>,
    pub(crate) mind: &'a Bound<'py, PyAny>,
    pub(crate) terr: Bound<'py, PyAny>,
    pub(crate) kappa: f64,
    pub(crate) curiosity: f64,
}

impl<'a, 'py> Cx<'a, 'py> {
    pub(crate) fn new(core: &mut Core, py: Python<'py>, mind: &'a Bound<'py, PyAny>) -> PyResult<Self> {
        let p = mind.getattr("p")?;
        let terr = mind.getattr("territory")?;
        if !terr.getattr("provided")?.is_none() {
            return Err(fail("R4: Territory.provided (instances the agent reads off what it holds) is not built".into()));
        }
        snap(core, &terr)?;
        Ok(Cx { py, mind, terr, kappa: get(&p, "kappa")?, curiosity: get(&p, "curiosity")? })
    }
}

fn snap_of(core: &Core) -> &Snap {
    core.terr.as_ref().expect("the territory's snapshot")
}

/// Territory.open_slots: the ownership SOV's open slot instances, a Python set of (kind, region) built as Python builds it — through
/// the territory's _memo while it stands (a copy each call), afresh once relation_of has let it go.
pub(crate) fn open_slots<'py>(core: &mut Core, cx: &Cx<'_, 'py>) -> PyResult<Bound<'py, PySet>> {
    let py = cx.py;
    if !flag(&cx.mind.getattr("p")?, "territory")? {
        return PySet::empty_bound(py);
    }
    let set_of = |s: &Bound<'py, PyAny>| -> PyResult<Bound<'py, PySet>> { Ok(py.get_type_bound::<PySet>().call1((s,))?.downcast_into()?) };
    let memo = cx.terr.getattr("__dict__")?.downcast_into::<PyDict>()?.get_item("_memo")?.filter(|m| !m.is_none());
    match memo {
        Some(memo) => {
            if let Ok(s) = memo.get_item("slots") {
                return set_of(&s);
            }
            let s = build_slots(core, cx)?;
            memo.set_item("slots", &s)?;
            set_of(s.as_any())
        }
        None => build_slots(core, cx),
    }
}

fn build_slots<'py>(core: &mut Core, cx: &Cx<'_, 'py>) -> PyResult<Bound<'py, PySet>> {
    let py = cx.py;
    let out = PySet::empty_bound(py)?;
    for r in cx.terr.call_method0("relation_of")?.iter()? {
        out.add(("relation", r?))?;
    }
    let td: Bound<'py, PyDict> = cx.terr.getattr("__dict__")?.downcast_into()?;
    let released = td.get_item("released")?.filter(|x| x.is_truthy().unwrap_or(false));
    let admitted = td.get_item("admitted")?.filter(|x| !x.is_none());
    let [nobody, another, unknown, mine, contested, lost] = ["nobody", "another", "unknown", "mine", "contested", "lost"].map(|h| core.ids.id(h));
    let s = snap_of(core);
    let mut adds: Vec<(&str, u32)> = vec![];
    for row in &s.rows {
        let r = row.r;
        let rs = core.ids.s(r);
        if let Some(rel) = &released {
            if rel.contains(rs)? {
                continue;
            }
        }
        if let Some(adm) = &admitted {
            if !adm.contains(rs)? && !s.given.contains(r) && !row.tracked && !s.wants.contains(r) {
                continue;
            }
        }
        let h = row.holder;
        if row.unknown {
            adds.push(("unknown", r));
        } else if s.wants.contains(r) {
            adds.push(("control", r));
        } else if s.given_up.contains(r) || (s.had.contains(r) && (h == nobody || h == another || h == unknown)) {
            continue;   // a want given up: parked for good; had: the want's slot closed
        } else if (h == unknown || h == another) && row.tried == 0 && (!row.claims.is_empty() || row.other != 0.0) {
            adds.push(("unclaimed", r));
        } else if h == nobody {
            adds.push(("control", r));
        } else if h == contested {
            adds.push(("contested", r));
        } else if h == lost {
            adds.push(("lost", r));
        } else if h == mine {
            adds.push(("uniqueness", r));
        }
    }
    for (k, r) in adds {
        out.add((k, core.ids.s(r)))?;
    }
    Ok(out)
}

/// a slot set's members: (kind, region)
pub(crate) fn slots_of(s: &Bound<'_, PySet>) -> PyResult<Vec<(String, String)>> {
    s.iter().map(|x| x.extract::<(String, String)>()).collect()
}

/// Territory.live: the open instances with a pull (not parked), in the open slots' order
pub(crate) fn live<'py>(core: &mut Core, cx: &Cx<'_, 'py>) -> PyResult<Bound<'py, PySet>> {
    let parked = cx.terr.getattr("parked")?;
    let out = PySet::empty_bound(cx.py)?;
    let slots = open_slots(core, cx)?;
    for (k, r) in slots_of(&slots)? {
        if !parked.contains(format!("own:{k}:{r}"))? {
            out.add((k, r))?;
        }
    }
    Ok(out)
}

/// Territory.pull: an instance's (or its question's) pull, a multiple of T. (Python reads `kind, r = id.split(":")[-2:]`.)
pub(crate) fn pull(core: &mut Core, cx: &Cx, id: &str) -> PyResult<f64> {
    let mut it = id.rsplitn(3, ':');
    let r = it.next().unwrap_or("").to_string();
    let kind = it.next().unwrap_or("").to_string();
    let ri = core.ids.id(&r);
    let k = cx.kappa;
    let s = snap_of(core);
    let Some(&at) = s.at.get(&ri) else { return Ok(0.0) };
    let row = &s.rows[at];
    let tried = row.tried as f64;
    Ok(match kind.as_str() {
        "unclaimed" | "unknown" => cx.curiosity * k / (k + row.other),
        "control" => 1.0 + tried / (tried + k),
        "contested" => {
            let st = if row.tried != 0 { (row.took as f64 + k * s.base) / (tried + k) } else { 0.0 };
            1.0 + st * k / (k + row.other)
        }
        "lost" => 1.0 + row.took as f64,
        "relation" => {
            let c = cx.terr.call_method0("relation_of")?.call_method1("get", (r.as_str(),))?;
            let c = if c.is_truthy()? { Some(core.ids.id(&c.extract::<String>()?)) } else { None };
            let s = snap_of(core);
            let t = c.and_then(|c| s.rows.iter().find(|rw| rw.claims.iter().any(|x| x.0 == c))).map_or(0, |rw| rw.tried) as f64;
            1.0 + t / (t + k)
        }
        "uniqueness" => k / (k + tried),
        _ => 0.0,
    })
}

/// Meta.side in a context as it is (Meta.reading_in): Some(true) yes, Some(false) no, None where the candidates disagree
fn side_in(core: &mut Core, sp: &Bound<'_, PyAny>, ctx: &IdBits) -> PyResult<Option<bool>> {
    let cands = sp.call_method1("get", ("cands",))?;
    if cands.is_none() || !cands.is_truthy()? {
        return Ok(Some(ctx.contains(core.ids.id(&sp.get_item("tag")?.extract::<String>()?))));
    }
    let (mut y, mut n) = (false, false);
    for kv in cands.call_method0("items")?.iter()? {
        let (c, toward): (String, bool) = kv?.extract()?;
        if ctx.contains(core.ids.id(&c)) == toward { y = true } else { n = true }
    }
    Ok(match (y, n) { (true, false) => Some(true), (false, true) => Some(false), _ => None })
}

/// Meta.reading_in(id, context): the reading of id in a situation, through nested splits (the split itself where candidates disagree)
pub(crate) fn reading_in(core: &mut Core, splits: &Bound<'_, PyDict>, ctx: &IdBits, mut id: String) -> PyResult<String> {
    while let Some(sp) = splits.get_item(&id)? {
        match side_in(core, &sp, ctx)? {
            None => return Ok(id),
            Some(yes) => id = sp.get_item(if yes { "yes" } else { "no" })?.extract()?,
        }
    }
    Ok(id)
}

/// Territory.futile(c): a claim a learned condition says does nothing here (its outcomes in this reading, two or more, mostly none)
pub(crate) fn futile(core: &mut Core, cx: &Cx, c: u32) -> PyResult<bool> {
    if let Some(&v) = snap_of(core).futile.get(&c) {
        return Ok(v);
    }
    let meta = cx.mind.getattr("meta")?;
    let mut v = false;
    if meta.is_truthy()? {
        let splits: Bound<'_, PyDict> = meta.getattr("splits")?.downcast_into()?;
        let cs = core.ids.s(c).to_string();
        if splits.contains(&cs)? {
            let facts = std::mem::take(&mut core.terr.as_mut().unwrap().facts);
            let reading = reading_in(core, &splits, &facts, cs);
            core.terr.as_mut().unwrap().facts = facts;
            let hist = meta.getattr("modes")?.call_method1("get", (reading?, PyList::empty_bound(cx.py)))?;
            let (mut n, mut none) = (0usize, 0usize);
            for h in hist.iter()? {
                let fs = h?.get_item(2)?;
                n += 1;
                if fs.len()? == 1 && fs.contains("no_change")? {
                    none += 1;
                }
            }
            v = n >= 2 && none * 2 > n;
        }
    }
    core.terr.as_mut().unwrap().futile.insert(c, v);
    Ok(v)
}

/// a gauge's reading (register_filling_+2): its tail after the last "_" reads as a number (Python's float())
fn reading_tail(c: &str) -> bool {
    let tail = c.rsplit('_').next().unwrap_or(c).trim();
    tail.parse::<f64>().is_ok()
}

const NEEDS: [(&str, &[&str]); 4] = [("unclaimed", &["causes"]), ("control", &["conditions"]), ("contested", &[]), ("lost", &["conditions"])];
const RELS: [&str; 5] = ["causes", "caused_by", "co_occurs", "role", "conditions"];

/// Territory.serve: what the open instances fund — concept -> (pay, relations needed), and instance -> the concepts it serves.
/// None while no region has claims.
fn serve<'py>(core: &mut Core, cx: &Cx<'_, 'py>) -> PyResult<Option<Bound<'py, PyDict>>> {
    let py = cx.py;
    if !snap_of(core).rows.iter().any(|r| !r.claims.is_empty()) {
        return Ok(None);
    }
    let und = cx.mind.getattr("understanding")?;
    let has_und = !und.is_none();
    let inq = cx.mind.getattr("inquiry")?;
    let inv: Option<IdBits> = if inq.is_truthy()? { Some(id_set(core, &inq.getattr("actions")?)?) } else { None };
    // each region's concepts, in the owner map's order
    let mut by_region: FxMap<u32, Vec<u32>> = FxMap::default();
    if has_und {
        for (c, o) in und.getattr("owners")?.downcast_into::<PyDict>()?.iter() {
            let (c, o) = (core.ids.id(&c.extract::<String>()?), core.ids.id(&o.extract::<String>()?));
            by_region.entry(o).or_default().push(c);
        }
    }
    let momentum = cx.terr.getattr("momentum")?;
    let mut out: Vec<(u32, f64, Vec<String>)> = vec![];
    let mut out_at: FxMap<u32, usize> = FxMap::default();
    let mut serves: Vec<(String, Vec<u32>)> = vec![];
    let mut serves_at: FxMap<String, usize> = FxMap::default();
    let mut fund = |c: u32, pay: f64, needs: &[&str], inst: &str| {
        let i = *out_at.entry(c).or_insert_with(|| {
            out.push((c, 0.0, vec![]));
            out.len() - 1
        });
        let e = &mut out[i];
        if pay > e.1 {
            e.1 = pay;   // max(p, pay): the first of equals
        }
        for n in needs {
            if !e.2.iter().any(|x| x == n) {
                e.2.push(n.to_string());
            }
        }
        e.2.sort();
        let j = *serves_at.entry(inst.to_string()).or_insert_with(|| {
            serves.push((inst.to_string(), vec![]));
            serves.len() - 1
        });
        serves[j].1.push(c);
    };
    let slots = open_slots(core, cx)?;
    for (k, r) in slots_of(&slots)? {
        let inst = format!("own:{k}:{r}");
        let ri = core.ids.id(&r);
        let mut pay = pull(core, cx, &inst)? + momentum.call_method1("get", ((k.as_str(), r.as_str()), 0.0))?.extract::<f64>()?;
        let mut needs: Vec<&str> = NEEDS.iter().find(|x| x.0 == k).map_or(vec![], |x| x.1.to_vec());
        let row_at = snap_of(core).at.get(&ri).copied();
        if k == "uniqueness" {
            let row = &snap_of(core).rows[row_at.ok_or_else(|| fail(format!("serve: no row {r}")))?];
            pay = cx.curiosity * cx.kappa / (cx.kappa + row.other);
            needs = if has_und { RELS.to_vec() } else { vec![] };
            for &c in by_region.get(&ri).map_or(&[][..], |v| v.as_slice()) {
                let cs = core.ids.s(c);
                if core.reg.has(c) && !cs.contains("_push:") && !reading_tail(cs) {
                    fund(c, pay, &needs, &inst);
                }
            }
        }
        if k == "contested" {
            let row = &snap_of(core).rows[row_at.ok_or_else(|| fail(format!("serve: no row {r}")))?];
            if row.failed && !row.other_since {
                needs = vec!["conditions"];
            }
        }
        if !needs.is_empty() {
            let claims: Vec<u32> = snap_of(core).rows[row_at.ok_or_else(|| fail(format!("serve: no row {r}")))?].claims.iter().map(|x| x.0).collect();
            for c in claims {
                if futile(core, cx, c)? {
                    continue;
                }
                if let Some(inv) = &inv {
                    if !inv.contains(c) {
                        continue;
                    }
                }
                fund(c, pay, &needs, &inst);
            }
        }
        if k != "unclaimed" && has_und {
            for &c in by_region.get(&ri).map_or(&[][..], |v| v.as_slice()) {
                let cs = core.ids.s(c);
                if core.reg.has(c) && !cs.contains("_push:") && !reading_tail(cs) {
                    fund(c, pay, &["caused_by"], &inst);
                }
            }
        }
    }
    let served = PyDict::new_bound(py);
    for (c, pay, needs) in &out {
        served.set_item(core.ids.s(*c), (*pay, PyTuple::new_bound(py, needs)))?;
    }
    let serves_of = PyDict::new_bound(py);
    for (inst, cs) in &serves {
        serves_of.set_item(inst, PyList::new_bound(py, cs.iter().map(|&c| core.ids.s(c))))?;
    }
    cx.terr.setattr("serves_of", serves_of)?;
    Ok(Some(served))
}

/// Territory.unfillable: instances nothing could fill now, parked (the parking rule), where the register serves.
fn unfillable<'py>(core: &mut Core, cx: &Cx<'_, 'py>) -> PyResult<Bound<'py, PySet>> {
    let py = cx.py;
    let out = PySet::empty_bound(py)?;
    if cx.terr.getattr("served")?.is_none() {
        return Ok(out);
    }
    let p = cx.mind.getattr("p")?;
    let inq = cx.mind.getattr("inquiry")?;
    let inv = if inq.is_truthy()? { id_set(core, &inq.getattr("actions")?)? } else { IdBits::default() };
    let td: Bound<'py, PyDict> = cx.terr.getattr("__dict__")?.downcast_into()?;
    let askable = if flag(&p, "ask_own_questions")? { td.get_item("askable")?.filter(|x| x.is_truthy().unwrap_or(false)) } else { None };
    let live_lost = if flag(&p, "live_lost_slots")? { td.get_item("live_lost")?.filter(|x| x.is_truthy().unwrap_or(false)) } else { None };
    let serves_of: Bound<'py, PyDict> = cx.terr.getattr("serves_of")?.downcast_into()?;
    let reg = Reg::new(core, cx.mind)?;
    let any_needed = |core: &mut Core, i: &str| -> PyResult<bool> {
        if let Some(cs) = serves_of.get_item(i)? {
            for c in strs(&cs, &mut core.ids)? {
                if reg.needed(core, c)?.is_some_and(|v| !v.is_empty()) {
                    return Ok(true);
                }
            }
        }
        Ok(false)
    };
    let slots = open_slots(core, cx)?;
    for (k, r) in slots_of(&slots)? {
        let i = format!("own:{k}:{r}");
        let ri = core.ids.id(&r);
        if let Some(a) = &askable {
            if a.contains(r.as_str())? && (k == "control" || k == "contested" || k == "lost") {
                continue;
            }
        }
        let row_at = snap_of(core).at.get(&ri).copied();
        if row_at.is_some_and(|at| snap_of(core).rows[at].gone) {
            let keep = match &live_lost { Some(ll) => ll.contains(r.as_str())? && k == "lost", None => false };
            if !keep {
                out.add(&i)?;
                continue;
            }
        }
        if k == "relation" {
            let c = cx.terr.call_method0("relation_of")?.call_method1("get", (r.as_str(),))?;
            let invited = !c.is_none() && inv.contains(core.ids.id(&c.extract::<String>()?));
            if !invited {
                out.add(&i)?;
            }
            continue;
        }
        if k == "unknown" {
            if inv.is_empty() {
                out.add(&i)?;
            }
            continue;
        }
        let claims: Vec<u32> = row_at.map_or(vec![], |at| snap_of(core).rows[at].claims.iter().map(|x| x.0).collect());
        let probes = claims.iter().any(|&c| inv.contains(c));
        if k == "uniqueness" {
            if !probes && !any_needed(core, &i)? {
                out.add(&i)?;
            }
        } else if !(any_needed(core, &i)? || (k == "contested" && probes)) {
            out.add(&i)?;
        }
    }
    Ok(out)
}

/// Territory.observe: momentum fades; served and parked read again; the open instances in the pool (refreshed), the closed ones out
/// with their questions; a live instance at the top poses its question.
pub(crate) fn observe(core: &mut Core, py: Python<'_>, mind: &Bound<'_, PyAny>, rec: &Bound<'_, PyDict>) -> PyResult<()> {
    let cx = Cx::new(core, py, mind)?;
    let p = mind.getattr("p")?;
    let (h0, floor): (f64, f64) = (get(&p, "h0")?, get(&p, "floor")?);
    let t: i64 = get(mind, "t")?;
    let momentum: Bound<'_, PyDict> = cx.terr.getattr("momentum")?.downcast_into()?;
    let keys: Vec<Bound<'_, PyAny>> = momentum.keys().iter().collect();
    for key in keys {
        let v = momentum.get_item(&key)?.unwrap().extract::<f64>()? * pypow(0.5, 1.0 / h0);
        momentum.set_item(&key, v)?;
        if v < floor {
            momentum.del_item(&key)?;
        }
    }
    let mut served = serve(core, &cx)?;
    // territorialchess, 2026-12-03: a Python hook `terr.serve_hook(served)` lets the POC modules (territory assumptions, confliction) add
    // the concepts their payers serve, as their Python wrappers of Territory.serve did on the pure-Python mind; absent or None, unchanged
    if let Ok(hook) = cx.terr.getattr("serve_hook") {
        if !hook.is_none() {
            let base = served.as_ref().map_or_else(|| py.None(), |s| s.clone().into_any().unbind());
            let r = hook.call1((base,))?;
            served = if r.is_none() { None } else { Some(r.downcast_into::<PyDict>()?) };
        }
    }
    cx.terr.setattr("served", served.as_ref().map_or_else(|| py.None(), |s| s.clone().into_any().unbind()))?;
    let parked = unfillable(core, &cx)?;
    cx.terr.setattr("parked", &parked)?;
    let (own_open, own_closed, own_q) = (PyList::empty_bound(py), PyList::empty_bound(py), PyList::empty_bound(py));
    rec.set_item("own_open", &own_open)?;
    rec.set_item("own_closed", &own_closed)?;
    rec.set_item("own_questions", &own_q)?;
    let mut live: Vec<String> = vec![];
    let mut live_set: FxSet<String> = FxSet::default();
    let slots = open_slots(core, &cx)?;
    for (k, r) in slots_of(&slots)? {
        let i = format!("own:{k}:{r}");
        if !parked.contains(&i)? && live_set.insert(i.clone()) {
            live.push(i);
        }
    }
    live.sort();
    let pool = Held::of(mind.getattr("pool")?)?;
    let clause = py.import_bound("molecules")?.getattr("clause")?;
    let new_clause = |id: &str, tags: Vec<String>, site: String| -> PyResult<Bound<'_, PyAny>> {
        let kw = PyDict::new_bound(py);
        kw.set_item("tags", PyTuple::new_bound(py, tags))?;
        kw.set_item("sites", PyTuple::new_bound(py, [site]))?;
        clause.call((id,), Some(&kw))
    };
    for i in &live {
        let mut it = i.splitn(3, ':');
        it.next();
        let (k, r) = (it.next().unwrap_or(""), it.next().unwrap_or(""));
        if !pool.contains(i)? {
            pool.set_item(i, new_clause(i, vec!["ownership".into(), format!("region:{r}")], format!("{k}?{r}"))?)?;
        }
        pool.get_item(i)?.unwrap().setattr("act", 1.0)?;
        own_open.append(i)?;
    }
    let ids_now: Vec<String> = pool.keys().iter().map(|k| k.extract()).collect::<PyResult<_>>()?;
    for i in ids_now.iter().filter(|i| i.starts_with("own:") && !i.starts_with("own:q:") && !live_set.contains(*i)) {
        pool.del_item(i)?;
        own_closed.append(i)?;
    }
    let asked = cx.terr.getattr("asked")?;
    let qs: Vec<String> = pool.keys().iter().map(|k| k.extract::<String>()).collect::<PyResult<Vec<_>>>()?
        .into_iter().filter(|q| q.starts_with("own:q:")).collect();
    for q in qs {
        if !live_set.contains(&format!("own:{}", &q[6..])) {
            pool.del_item(&q)?;
            asked.call_method1("pop", (&q, py.None()))?;
        } else {
            let m = pool.get_item(&q)?.unwrap();
            let a = get::<f64>(&m, "act")? * pypow(0.5, 1.0 / h0);
            m.setattr("act", a)?;
            if a < floor {
                pool.del_item(&q)?;
                asked.call_method1("pop", (&q, py.None()))?;
            }
        }
    }
    let levels = rec.get_item("levels")?;
    if let Some(levels) = levels.filter(|l| l.is_truthy().unwrap_or(false)) {
        let last = levels.get_item(levels.len()? - 1)?;
        for i in last.get_item("winners")?.iter()? {
            let i: String = i?.extract()?;
            if live_set.contains(&i) && pool.contains(&i)? {
                let q = format!("own:q:{}", &i[4..]);
                if !pool.contains(&q)? {
                    let mut it = i.splitn(3, ':');
                    it.next();
                    let (k, r) = (it.next().unwrap_or(""), it.next().unwrap_or(""));
                    pool.set_item(&q, new_clause(&q, vec!["question".into(), "ownership".into(), format!("region:{r}")], format!("{k}?{r}"))?)?;
                    asked.set_item(&q, (k, r, t))?;
                    own_q.append(&q)?;
                }
            }
        }
    }
    Ok(())
}

/// Territory.base: the agent's base rate of claims taking over every region — took / tried over every row's claims ([tried, took],
/// ints: the sums exact in any order, the one division correctly rounded as Python's), 1/2 before any try. A module function
/// (R6 stage 4: Python's callers, 181k claims read a decision).
#[pyfunction]
pub(crate) fn territory_base(py: Python<'_>, terr: &Bound<'_, PyAny>) -> PyResult<PyObject> {
    let rows: Bound<'_, PyDict> = terr.getattr("rows")?.downcast_into()?;
    let (mut tried, mut took) = (0i64, 0i64);
    for (_, row) in rows.iter() {
        let claims: Bound<'_, PyDict> = row.get_item("claims")?.downcast_into()?;
        for (_, c) in claims.iter() {
            let (a, b): (Bound<'_, PyAny>, Bound<'_, PyAny>) = (c.get_item(0)?, c.get_item(1)?);
            if !a.is_exact_instance_of::<pyo3::types::PyInt>() || !b.is_exact_instance_of::<pyo3::types::PyInt>() {
                return Err(fail("Territory.base: a claim's counts that are not ints (the ported path sums ints)".into()));
            }
            tried += a.extract::<i64>()?;
            took += b.extract::<i64>()?;
        }
    }
    Ok(if tried != 0 { (took as f64 / tried as f64).into_py(py) } else { 0.5f64.into_py(py) })
}
