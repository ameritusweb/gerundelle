//! R2: Mind.think's own body, after the tournament (R1) and up to the observers (Meta / Understanding / Phases / Inquiry / Territory
//! .observe, which stay Python until R3 / R4): what reached a slot, the pairs, composites and filled sites, the readouts, streaks and
//! flatness, the filled sites closed, the composites formed, blocked momentum, closing and settling, decay (half_life x novelty), the
//! surprise decay, re-opening, the sweep and what feeds the next tick.
//!
//! The mind's state is still the Python objects (later rungs read and write it): this reads and writes them in place, in Python's
//! order wherever order is kept. Sets whose iteration order is part of the state (a level's winners, prev_tags, a box's keys) are
//! built with Python's own set operations, in Python's sequence. Python is still called for: Mind.new_box (the boxes' storage, read by
//! later rungs), ForceMind.present, Meta.split_record, Understanding.level.

use crate::*;
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyFrozenSet, PyList, PySet, PyTuple};

struct P2 {
    t_: f64,
    n: f64,
    flat: f64,
    s_keep: f64,
    h0: f64,
    floor: f64,
    a_success: f64,
    a_surprise: f64,
    a_novelty: f64,
    a_blocked: f64,
    resonance: f64,
    h_site: f64,
    cold: f64,
    rationalize: Option<f64>,
    dwell: i64,
    loop_site_not_blocked: bool,
    want_site: bool,
    want_holds_pushes: bool,
    surprise_gated: bool,
    self_feed: bool,
}

impl P2 {
    fn read(p: &Bound<'_, PyAny>) -> PyResult<P2> {
        if !flag(p, "closure")? || p.getattr("dwell")?.is_none() {
            return Err(fail("R2: Params.closure and Params.dwell must be set (only that path is built)".into()));
        }
        if !p.getattr("park_after")?.is_none() {
            return Err(fail("R2: Params.park_after must be None (parking is not built)".into()));
        }
        Ok(P2 {
            t_: get(p, "T")?,
            n: get(p, "n")?,
            flat: get(p, "flat")?,
            s_keep: get(p, "s_keep")?,
            h0: get(p, "h0")?,
            floor: get(p, "floor")?,
            a_success: get(p, "a_success")?,
            a_surprise: get(p, "a_surprise")?,
            a_novelty: get(p, "a_novelty")?,
            a_blocked: get(p, "a_blocked")?,
            resonance: get(p, "resonance")?,
            h_site: get(p, "h_site")?,
            cold: get(p, "cold")?,
            rationalize: p.getattr("rationalize")?.extract()?,
            dwell: get(p, "dwell")?,
            loop_site_not_blocked: flag(p, "loop_site_not_blocked")?,
            want_site: flag(p, "want_site")?,
            want_holds_pushes: flag(p, "want_holds_pushes")?,
            surprise_gated: flag(p, "surprise_gated")?,
            self_feed: flag(p, "self_feed")?,
        })
    }
}

/// an insertion-ordered map id -> value, as a Python dict
struct OMap<V> {
    keys: Vec<u32>,
    at: FxMap<u32, V>,
}
impl<V: Copy> OMap<V> {
    fn new() -> Self {
        OMap { keys: vec![], at: FxMap::default() }
    }
    fn set(&mut self, k: u32, v: V) {
        if self.at.insert(k, v).is_none() {
            self.keys.push(k);
        }
    }
    fn get(&self, k: u32) -> Option<V> {
        self.at.get(&k).copied()
    }
}

#[derive(Clone, Copy)]
enum Hole {
    Site(u32),
    Partner(u32),
}

/// The Python handles the body works on, and its params.
struct Ctx<'a, 'py> {
    py: Python<'py>,
    mind: &'a Bound<'py, PyAny>,
    pool: &'a Held<'py>,
    p: &'a P2,
}

/// What this tick has made so far (rec's contents, in Rust).
struct TickRec<'a> {
    lv0: &'a Level,
    reached: &'a OMap<usize>,
    pairs: &'a [(usize, u32, u32)],
    bonded: &'a FxSet<u64>,
    filled: &'a [(u32, u32)],
    blocked: &'a OMap<f64>,
    holes: &'a OMap<Hole>,
}

/// A composite formed this tick, put in the pool after the decay.
struct Formed {
    cid: String,
    parts: (u32, u32, u32),
    act: f64,
    c: i64,
    level: usize,
}

/// Where a box brought back is written: rec["reopened"], and the new holes.
struct Back<'a, 'py> {
    reopened: &'a Bound<'py, PyList>,
    hole_d: &'a Bound<'py, PyDict>,
}

fn hole_py<'py>(py: Python<'py>, core: &Core, h: Hole) -> Bound<'py, PyTuple> {
    match h {
        Hole::Site(s) => PyTuple::new_bound(py, ["site", core.ids.s(s)]),
        Hole::Partner(q) => PyTuple::new_bound(py, ["partner", core.ids.s(q)]),
    }
}

/// a molecule of the pool by id, or None
fn pool_get<'py>(pool: &Held<'py>, core: &Core, id: u32) -> PyResult<Option<Bound<'py, PyAny>>> {
    pool.get_item(core.ids.s(id))
}

/// Mind.think up to the observers. -> rec (the tail adds the observers' entries)
pub fn body<'py>(core: &mut Core, py: Python<'py>, mind: &Bound<'py, PyAny>) -> PyResult<Bound<'py, PyDict>> {
    let pp = mind.getattr("p")?;
    let p = P2::read(&pp)?;
    let meta = mind.getattr("meta")?;
    let und = mind.getattr("understanding")?;
    let has_meta = meta.is_truthy()?;
    let mut clock = std::time::Instant::now();
    let mut lap = |core: &mut Core, k: usize| {
        core.time.body[k] += clock.elapsed().as_secs_f64();
        clock = std::time::Instant::now();
    };
    if has_meta {
        core.reread(py, mind)?;
    }
    lap(core, 0);
    let pool = Held::of(mind.getattr("pool")?)?;
    let cx = Ctx { py, mind, pool: &pool, p: &p };
    // comps = sorted(pool.values(), key=lambda m: (m.bond is None, m.id))
    let mut comps: Vec<(bool, String, Bound<'py, PyAny>)> = vec![];
    for (k, v) in pool.iter() {
        comps.push((v.getattr("bond")?.is_none(), k.extract()?, v));
    }
    comps.sort_by(|a, b| a.0.cmp(&b.0).then_with(|| a.1.cmp(&b.1)));
    let comps_py = PyList::new_bound(py, comps.iter().map(|c| c.2.clone()));
    // the tournament's bookkeeping, as think does it (Params.dirichlet is None: R1 asserts it)
    mind.setattr("_eta", py.None())?;
    let t0: i64 = get(mind, "t")?;
    let stamp = (t0, und.getattr("log")?.len()?, if has_meta { get::<i64>(&meta, "version")? } else { 0 });
    let md: Bound<'py, PyDict> = mind.getattr("__dict__")?.downcast_into()?;
    let same = match md.get_item("_related_stamp")? {
        Some(s) => s.eq(stamp)?,
        None => false,
    };
    if !same {
        mind.setattr("_related_stamp", stamp)?;
        mind.setattr("_related_kept", PyDict::new_bound(py))?;
    }
    let (levels, levels_py) = core.run_levels_think(py, mind, &comps_py, true)?;
    mind.setattr("_eta", py.None())?;
    mind.setattr("_related_memo", py.None())?;
    lap(core, 1);

    let rec = PyDict::new_bound(py);
    rec.set_item("levels", &levels_py)?;
    let (pairs_py, formed_py, filled_py, removed_py) = (PyList::empty_bound(py), PyList::empty_bound(py), PyList::empty_bound(py), PyList::empty_bound(py));
    rec.set_item("pairs", &pairs_py)?;
    rec.set_item("formed", &formed_py)?;
    rec.set_item("filled", &filled_py)?;
    rec.set_item("removed", &removed_py)?;
    let ids_of = |core: &mut Core, x: &Bound<'_, PyAny>| -> PyResult<u32> { Ok(core.ids.id(&x.extract::<String>()?)) };

    // what reached a slot (in Python's own order: each level's winners as a Python set), the pairs, the composites, the filled sites
    let mut reached: OMap<usize> = OMap::new();
    let mut pairs: Vec<(usize, u32, u32)> = vec![];
    let mut bonded: FxSet<u64> = FxSet::default();
    let mut formed: Vec<(usize, u32, u32, u32)> = vec![];
    let mut filled: Vec<(u32, u32)> = vec![];
    for (l, lv) in levels.iter().enumerate() {
        let win_py = PySet::new_bound(py, lv.winners.iter().map(|&i| core.ids.s(i)).collect::<Vec<_>>().iter())?;
        let mut win = IdBits::default();
        for x in win_py.iter() {
            let i = ids_of(core, &x)?;
            win.insert(i);
            reached.set(i, l);
        }
        let mut seen: FxSet<u64> = FxSet::default();
        for &i in &lv.winners {
            if let Bind::Partner(q) = lv.res[lv.res_at[&i]].1 {
                if win.contains(q) && seen.insert(pair(i, q)) {
                    pairs.push((l, i, q));
                    bonded.insert(pair(i, q));
                    let fs = PyFrozenSet::new_bound(py, [core.ids.s(i), core.ids.s(q)].iter())?;
                    pairs_py.append((l, fs))?;
                }
            }
        }
        for &(b, (x, y)) in &lv.edges {
            let rx = lv.res[lv.res_at[&x]].1;
            let ry = lv.res[lv.res_at[&y]].1;
            if win.contains(x) && win.contains(y) && (rx == Bind::Partner(y) || ry == Bind::Partner(x)) {
                formed.push((l, x, y, b));
                formed_py.append((l, core.ids.s(x), core.ids.s(y), core.ids.s(b)))?;
            }
        }
        for &i in &lv.winners {
            let m = pool_get(&pool, core, i)?.ok_or_else(|| fail("a winner not in the pool".into()))?;
            let mi = mol_lists(&mut core.ids, &mut core.mols, &m)?;
            if core.mols[&mi].sites.is_empty() {
                continue;
            }
            if let Bind::Partner(q) = lv.res[lv.res_at[&i]].1 {
                if win.contains(q) {
                    let f = pool_get(&pool, core, q)?.ok_or_else(|| fail("a filler not in the pool".into()))?;
                    let fi = mol_lists(&mut core.ids, &mut core.mols, &f)?;
                    if core.mols[&mi].sites.iter().any(|&s| core.mols[&fi].has_tag(s)) {
                        filled.push((i, q));
                        filled_py.append((core.ids.s(i), core.ids.s(q)))?;
                    }
                }
            }
        }
    }
    let reached_py = PyDict::new_bound(py);
    for &i in &reached.keys {
        reached_py.set_item(core.ids.s(i), reached.at[&i])?;
    }
    rec.set_item("reached", &reached_py)?;
    let (boredom, share) = readouts(core, &cx, &levels[0])?;
    rec.set_item("boredom", boredom)?;
    rec.set_item("novelty_share", share)?;
    lap(core, 2);
    // set(reached): from the dict itself (CPython presizes a set made from a dict, so its order is that set's, not one grown by adds)
    mind.setattr("prev", py.get_type_bound::<PySet>().call1((&reached_py,))?)?;
    // prev_tags = frozenset().union(*(pool[i].tags for i in reached), *(m.tags for m in facts.values())): Python's own union
    let mut tag_sets: Vec<Bound<'py, PyAny>> = vec![];
    for &i in &reached.keys {
        tag_sets.push(pool_get(&pool, core, i)?.ok_or_else(|| fail("reached, not in the pool".into()))?.getattr("tags")?);
    }
    for (_, f) in mind.getattr("facts")?.downcast_into::<PyDict>()?.iter() {
        tag_sets.push(f.getattr("tags")?);
    }
    let empty = PyFrozenSet::empty_bound(py)?;
    mind.setattr("prev_tags", empty.call_method1("union", PyTuple::new_bound(py, tag_sets))?)?;
    let last_win: Bound<'py, PyDict> = mind.getattr("last_win")?.downcast_into()?;
    for &i in &reached.keys {
        last_win.set_item(core.ids.s(i), t0)?;
    }
    let (streak, flat_for, s_prev, s_d): (Bound<'py, PyDict>, Bound<'py, PyDict>, Bound<'py, PyDict>, Bound<'py, PyDict>) =
        (mind.getattr("streak")?.downcast_into()?, mind.getattr("flat_for")?.downcast_into()?, mind.getattr("S_prev")?.downcast_into()?,
         mind.getattr("S")?.downcast_into()?);
    for (k, _) in pool.iter() {
        let i = ids_of(core, &k)?;
        let st: i64 = if reached.get(i).is_some() { streak.get_item(&k)?.map_or(Ok(0), |x| x.extract::<i64>())? + 1 } else { 0 };
        streak.set_item(&k, st)?;
        let s: f64 = s_d.get_item(&k)?.map_or(Ok(0.0), |x| x.extract())?;
        let sp: f64 = s_prev.get_item(&k)?.map_or(Ok(s), |x| x.extract())?;
        let ff: i64 = if (s - sp).abs() < p.flat { flat_for.get_item(&k)?.map_or(Ok(0), |x| x.extract::<i64>())? + 1 } else { 0 };
        flat_for.set_item(&k, ff)?;
        s_prev.set_item(&k, s)?;
    }
    let t = t0 + 1;
    mind.setattr("t", t)?;
    lap(core, 3);
    for &i in &reached.keys {
        pool_get(&pool, core, i)?.unwrap().setattr("last_level", reached.at[&i])?;
    }
    let top_wins: Bound<'py, PyDict> = mind.getattr("top_wins")?.downcast_into()?;
    if !p.surprise_gated {
        for &i in &levels.last().unwrap().winners {
            let k = core.ids.s(i);
            let v: f64 = top_wins.get_item(k)?.map_or(Ok(0.0), |x| x.extract())?;
            top_wins.set_item(k, v + 1.0)?;
        }
    }
    // the sites filled close (but a constraint's: it stands)
    let fillers: Bound<'py, PyDict> = mind.getattr("fillers")?.downcast_into()?;
    let constraint = core.ids.id("constraint");
    for &(i, f) in &filled {
        let m = pool_get(&pool, core, i)?.unwrap();
        let mi = mol_lists(&mut core.ids, &mut core.mols, &m)?;
        if core.mols[&mi].has_tag(constraint) {
            continue;
        }
        let fm = pool_get(&pool, core, f)?.unwrap();
        let fi = mol_lists(&mut core.ids, &mut core.mols, &fm)?;
        let left: Vec<&str> = core.mols[&mi].sites.iter().filter(|&&s| !core.mols[&fi].has_tag(s)).map(|&s| core.ids.s(s)).collect();
        m.setattr("sites", PyTuple::new_bound(py, left))?;
        let fs = match fillers.get_item(core.ids.s(i))? {
            Some(x) => x,
            None => {
                let x = PySet::empty_bound(py)?.into_any();
                fillers.set_item(core.ids.s(i), &x)?;
                x
            }
        };
        fs.call_method1("add", (core.ids.s(f),))?;
    }
    // the composites formed this tick (put in the pool after the decay)
    let names = mind.getattr("names")?;
    let mut new: Vec<Formed> = vec![];
    for &(l, x, y, b) in &formed {
        let (xs, ys) = (core.ids.s(x).to_string(), core.ids.s(y).to_string());
        let (k0, k1) = if xs <= ys { (xs, ys) } else { (ys, xs) };
        let bs = core.ids.s(b).to_string();
        let cid: String = match names.call_method1("get", ((k0.as_str(), k1.as_str(), bs.as_str()),))? {
            v if v.is_none() => format!("[{k0}+{k1}|{bs}]"),
            v => v.extract()?,
        };
        let (mx, my) = (pool_get(&pool, core, x)?.unwrap(), pool_get(&pool, core, y)?.unwrap());
        let (ax, ay): (f64, f64) = (get(&mx, "act")?, get(&my, "act")?);
        let act = if ay > ax { ay } else { ax };
        let mut c = i64::MIN;
        for j in [x, y, b] {
            c = c.max(get::<i64>(&pool_get(&pool, core, j)?.unwrap(), "c")?);
        }
        new.push(Formed { cid, parts: (x, y, b), act, c: 1 + c, level: l });
    }
    lap(core, 4);
    let (blocked, holes) = blocked_of(core, &cx, &levels[0], &bonded)?;
    let tr = TickRec { lv0: &levels[0], reached: &reached, pairs: &pairs, bonded: &bonded, filled: &filled, blocked: &blocked, holes: &holes };
    lap(core, 5);
    let (closed_py, reopened_py, parked_py, settled_py) = (PyList::empty_bound(py), PyList::empty_bound(py), PyList::empty_bound(py), PyList::empty_bound(py));
    rec.set_item("closed", &closed_py)?;
    rec.set_item("reopened", &reopened_py)?;
    rec.set_item("parked", &parked_py)?;
    rec.set_item("settled", &settled_py)?;
    close(core, &cx, &tr, &closed_py)?;
    settled(core, &cx, &tr, &settled_py)?;
    lap(core, 6);
    // decay: what won no slot fades by its half-life
    for (k, m) in pool.iter() {
        let i = ids_of(core, &k)?;
        if reached.get(i).is_some() {
            continue;
        }
        let h = half_life(core, &cx, &m, i, blocked.get(i).unwrap_or(0.0), &top_wins, &s_d)?;
        let a: f64 = get(&m, "act")?;
        m.setattr("act", a * pypow(0.5, 1.0 / h))?;
    }
    lap(core, 7);
    for (k, v) in s_d.iter() {
        s_d.set_item(k, v.extract::<f64>()? * p.s_keep)?;
    }
    let molecule = py.import_bound("molecules")?.getattr("Molecule")?;
    for Formed { cid, parts: (x, y, b), act, c, level: l } in new {
        match pool.get_item(&cid)? {
            Some(old) => {
                let oa: f64 = get(&old, "act")?;
                old.setattr("act", if act > oa { act } else { oa })?;
                let ol: i64 = get(&old, "last_level")?;
                old.setattr("last_level", ol.max(l as i64))?;
            }
            None => {
                let mut all = true;
                for j in [x, y, b] {
                    all &= pool.contains(core.ids.s(j))?;
                }
                if all {
                    let kw = PyDict::new_bound(py);
                    kw.set_item("parts", (core.ids.s(x), core.ids.s(y), core.ids.s(b)))?;
                    kw.set_item("act", act)?;
                    kw.set_item("c", c)?;
                    kw.set_item("last_level", l)?;
                    let m = molecule.call((cid.as_str(), PyFrozenSet::empty_bound(py)?), Some(&kw))?;
                    pool.set_item(&cid, m)?;
                }
            }
        }
    }
    let hole_d = PyDict::new_bound(py);
    for &i in &holes.keys {
        if pool.contains(core.ids.s(i))? {
            hole_d.set_item(core.ids.s(i), hole_py(py, core, holes.at[&i]))?;
        }
    }
    mind.setattr("hole", &hole_d)?;
    lap(core, 8);
    reopen(core, &cx, &tr, &Back { reopened: &reopened_py, hole_d: &hole_d }, t)?;
    lap(core, 9);
    let blocked_py = PyDict::new_bound(py);
    for &i in &blocked.keys {
        blocked_py.set_item(core.ids.s(i), blocked.at[&i])?;
    }
    rec.set_item("blocked", &blocked_py)?;
    sweep(core, &cx, &removed_py)?;
    let replace = py.import_bound("dataclasses")?.getattr("replace")?;
    if p.self_feed {
        let mut gen: Vec<String> = vec![];
        for &i in &levels.last().unwrap().winners {
            if let Some(m) = pool_get(&pool, core, i)? {
                if m.getattr("parts")?.is_truthy()? {
                    gen.push(core.ids.s(i).to_string());
                }
            }
        }
        for x in reopened_py.iter() {
            let (i, why): (String, String) = x.extract()?;
            if why == "parked" && pool.contains(&i)? {
                gen.push(i);
            }
        }
        let mut seen = FxSet::default();
        let pending = PyList::empty_bound(py);
        for g in gen {
            if seen.insert(g.clone()) {
                pending.append(replace.call1((pool.get_item(&g)?.unwrap(),))?)?;
            }
        }
        mind.setattr("pending", &pending)?;
    }
    let generated = PyList::empty_bound(py);
    for m in mind.getattr("pending")?.iter()? {
        generated.append(m?.getattr("id")?)?;
    }
    rec.set_item("generated", generated)?;
    lap(core, 10);
    Ok(rec)
}

/// Mind.readouts: boredom (the winners' mean surprise) and the novelty share of their chosen bindings.
fn readouts(core: &mut Core, cx: &Ctx, lv0: &Level) -> PyResult<(f64, f64)> {
    let (py, mind, pool, p) = (cx.py, cx.mind, cx.pool, cx.p);
    let s_d = mind.getattr("S")?;
    let exp0 = mind.getattr("exp")?.get_item(0)?;
    let win: Vec<u32> = lv0.winners.iter().copied().filter(|&i| !core.ids.k(i).own).collect();
    let mut tot = 0.0f64;
    for &i in &win {
        tot += s_d.call_method1("get", (core.ids.s(i), 0.0))?.extract::<f64>()?;
    }
    let boredom = if win.is_empty() { 0.0 } else { tot / win.len() as f64 };
    let mut shares: Vec<f64> = vec![];
    for &i in &win {
        let Bind::Partner(q) = lv0.res[lv0.res_at[&i]].1 else { continue };
        let Some(qm) = pool_get(pool, core, q)? else { continue };
        let m = pool_get(pool, core, i)?.unwrap();
        let key = PyFrozenSet::new_bound(py, [core.ids.s(i), core.ids.s(q)].iter())?;
        let a = match exp0.call_method1("get", (key,))? {
            x if x.is_none() => PRIOR,
            x => { let v: Vec<f64> = x.extract()?; [v[0], v[1], v[2]] }
        };
        let nov = p.n * info_gain(&a) / info_gain(&PRIOR);
        let mu = (a[0] - a[2]) / (a[0] + a[1] + a[2]);
        let (mi, qi) = (mol_lists(&mut core.ids, &mut core.mols, &m)?, mol_lists(&mut core.ids, &mut core.mols, &qm)?);
        let fit = fills(core, qi, mi) || fills(core, mi, qi);
        let rest = (if 0.0 > mu { 0.0 } else { mu }) + if fit { p.t_ } else { 0.0 };
        if nov + rest > 0.0 {
            shares.push(nov / (nov + rest));
        }
    }
    let mut s = 0.0f64;
    for x in &shares {
        s += x;
    }
    Ok((boredom, if shares.is_empty() { 0.0 } else { s / shares.len() as f64 }))
}

/// molecules.fills(x, y) on the kept lists: x fills one of y's open sites
fn fills(core: &Core, x: u32, y: u32) -> bool {
    core.mols[&y].sites.iter().any(|&s| core.mols[&x].has_tag(s))
}

/// Mind.half_life, with the core's novelty
fn half_life(core: &mut Core, cx: &Ctx, m: &Bound<'_, PyAny>, i: u32, blocked: f64, top_wins: &Bound<'_, PyDict>,
             s_d: &Bound<'_, PyDict>) -> PyResult<f64> {
    let (mind, p) = (cx.mind, cx.p);
    let ll: i64 = get(m, "last_level")?;
    let c: i64 = get(m, "c")?;
    let k = core.ids.s(i).to_string();
    let mut h = p.h0 * (1.0 + 0.5 * ll.max(0) as f64) * (1.0 + 0.5 * c as f64);
    let tw: f64 = top_wins.get_item(&k)?.map_or(Ok(0.0), |x| x.extract())?;
    h *= 1.0 + p.a_success * tw.ln_1p();
    let s: f64 = s_d.get_item(&k)?.map_or(Ok(0.0), |x| x.extract())?;
    h *= 1.0 + p.a_surprise * s;
    let nov = core.novelty(mind, m)?;
    h *= 1.0 + p.a_novelty * nov;
    h *= 1.0 + p.a_blocked * blocked;
    if std::env::var("V4_TRACE_ID").map_or(false, |t| t == k) {   // (v4: one molecule's half-life, term by term, to stderr)
        eprintln!("V4HL core ll={} c={} tw={:?} s={:?} nov={:?} blocked={:?} h={:?}", ll, c, tw, s, nov, blocked, h);
    }
    Ok(h)
}

/// Mind.blocked: directional energy that hits resistance (an unfilled site, or a learned pull toward a partner that could not bind),
/// and the hole it points at.
fn blocked_of(core: &mut Core, cx: &Ctx, lv0: &Level, bonded: &FxSet<u64>) -> PyResult<(OMap<f64>, OMap<Hole>)> {
    let (mind, pool, p) = (cx.mind, cx.pool, cx.p);
    let boxes = Held::of(mind.getattr("boxes")?)?;
    let mut by_mol: FxMap<u32, Vec<(f64, u32)>> = FxMap::default();
    for recs in mind.getattr("exp")?.iter()? {
        let recs: Bound<'_, PyDict> = recs?.downcast_into()?;
        for (pr, a) in recs.iter() {
            let a: Vec<f64> = a.extract()?;
            let mu = (a[0] - a[2]) / (((0.0 + a[0]) + a[1]) + a[2]);
            if mu.partial_cmp(&0.0) != Some(std::cmp::Ordering::Greater) {   // (Python's `if mu > 0`: a NaN is not above)
                continue;
            }
            let xs = strs(&pr, &mut core.ids)?;
            if xs.len() != 2 {
                return Err(fail("blocked: a pair record of one (Python: next(iter(pair - {i})) fails)".into()));
            }
            for (i, q) in [(xs[0], xs[1]), (xs[1], xs[0])] {
                if let Some(qm) = pool_get(pool, core, q)? {
                    if !qm.getattr("bond")?.is_none() {
                        continue;   // a pull toward a recognition is not a thought reaching for a partner
                    }
                }
                by_mol.entry(i).or_default().push((mu, q));
            }
        }
    }
    let (mut blocked, mut holes) = (OMap::new(), OMap::new());
    for (k, m) in pool.iter() {
        let i = core.ids.id(&k.extract::<String>()?);
        let kind = core.ids.k(i);
        if kind.meta || kind.own {
            continue;
        }
        let mi = mol_lists(&mut core.ids, &mut core.mols, &m)?;
        let sites: Vec<u32> = core.mols[&mi].sites.iter().copied()
            .filter(|&s| !(p.loop_site_not_blocked && core.ids.s(s).starts_with("loop:"))).collect();
        let (mut b, mut hole) = (0.0f64, None);
        if !sites.is_empty() {
            b = p.t_ * sites.len() as f64;
            hole = Some(Hole::Site(sites[0]));
        }
        let tags = core.mols[&mi].tags_sorted.clone();
        for &(mu, q) in by_mol.get(&i).map_or(&[][..], |v| v.as_slice()) {
            if core.ids.k(q).meta {
                continue;
            }
            let qs = core.ids.s(q).to_string();
            let in_pool = pool.contains(&qs)?;
            let resolved = !in_pool && match boxes.get_item(&qs)? {
                Some(bx) => {
                    let mut any = false;
                    for key in bx.get_item("keys")?.iter()? {
                        let ks = strs(&key?, &mut core.ids)?;
                        if ks.iter().all(|t| tags.binary_search(t).is_ok()) {
                            any = true;
                            break;
                        }
                    }
                    any
                }
                None => false,
            };
            let resisted = (!in_pool && !resolved)
                || (lv0.res_at.get(&i).is_some_and(|&r| lv0.res[r].1 == Bind::Partner(q)) && !bonded.contains(&pair(i, q)));
            if mu > b && resisted {
                b = mu;
                hole = Some(Hole::Partner(q));
            }
        }
        if b > 0.0 {
            blocked.set(i, b);
            holes.set(i, hole.unwrap());
        }
    }
    Ok((blocked, holes))
}

/// {q for _, pair in rec["pairs"] if i in pair for q in pair - {i} if q is not meta / SOV / phase}, built as Python builds it
fn pair_keys<'py>(core: &Core, py: Python<'py>, pairs: &[(usize, u32, u32)], i: u32) -> PyResult<Bound<'py, PySet>> {
    let mut qs = vec![];
    for &(_, a, b) in pairs {
        let q = if a == i { b } else if b == i { a } else { continue };
        let k = core.ids.k(q);
        if !(k.meta || k.sov || k.phase) {
            qs.push(core.ids.s(q));
        }
    }
    PySet::new_bound(py, qs.iter())
}

/// Mind.close: a thought whose hole (last tick's) is resolved while it holds a slot boxes on what resolved it; rationalization closes
/// an open thought on a co-winning partner that doesn't fit.
fn close<'py>(core: &mut Core, cx: &Ctx<'_, 'py>, tr: &TickRec, closed: &Bound<'py, PyList>) -> PyResult<()> {
    let (py, mind, pool, p) = (cx.py, cx.mind, cx.pool, cx.p);
    let (lv0, pairs, filled, bonded, blocked, reached) = (tr.lv0, tr.pairs, tr.filled, tr.bonded, tr.blocked, tr.reached);
    let und = mind.getattr("understanding")?;
    let boxes = Held::of(mind.getattr("boxes")?)?;
    let fillers: Bound<'py, PyDict> = mind.getattr("fillers")?.downcast_into()?;
    let holes: Vec<(String, Bound<'py, PyAny>)> = mind.getattr("hole")?.downcast_into::<PyDict>()?.iter()
        .map(|(k, v)| Ok((k.extract::<String>()?, v))).collect::<PyResult<_>>()?;
    for (is, hole) in holes {
        let i = core.ids.id(&is);
        if !pool.contains(&is)? || reached.get(i).is_none() {
            continue;
        }
        let m = pool.get_item(&is)?.unwrap();
        let mi = mol_lists(&mut core.ids, &mut core.mols, &m)?;
        let mut rational = false;
        if blocked.get(i).unwrap_or(0.0) > 0.0 {
            let b = lv0.res_at.get(&i).map_or(Bind::None, |&r| lv0.res[r].1);
            let partner = if let Bind::Partner(q) = b { Some(q) } else { None };
            let q_in = match partner { Some(q) => pool.contains(core.ids.s(q))?, None => false };
            let fit = q_in && {
                let q = partner.unwrap();
                filled.iter().any(|&(j, f)| j == i && f == q) || {
                    let qm = pool_get(pool, core, q)?.unwrap();
                    let qi = mol_lists(&mut core.ids, &mut core.mols, &qm)?;
                    fills(core, qi, mi)
                }
            };
            let mut rationalizes = p.rationalize.is_some() && !core.mols[&mi].sites.is_empty() && partner.is_some() && q_in;
            if rationalizes {
                let q = partner.unwrap();
                let (ki, kq) = (core.ids.k(i), core.ids.k(q));
                rationalizes = !kq.meta && !ki.sov && !kq.sov && !ki.phase && !kq.phase;
                if rationalizes && !und.is_none() {
                    let c = core.ids.co_or_self(q);
                    rationalizes = core.level_native(&und, core.ids.s(c))? >= 0.5;
                }
                rationalizes = rationalizes && bonded.contains(&pair(i, q)) && !fit
                    && lv0.scores.get(i).unwrap_or(0.0) >= p.rationalize.unwrap();
            }
            if !rationalizes {
                continue;
            }
            rational = true;
        }
        // keys = {q from the pairs} | {f for the sites it filled} | fillers.pop(i, set()); a partner's hole adds it — Python's sets
        let keys = pair_keys(core, py, pairs, i)?;
        let fs: Vec<&str> = filled.iter().filter(|&&(j, _)| j == i).map(|&(_, f)| core.ids.s(f)).collect();
        let keys = keys.call_method1("__or__", (PySet::new_bound(py, fs.iter())?,))?;
        let popped = fillers.call_method1("pop", (&is, PySet::empty_bound(py)?))?;
        let keys = keys.call_method1("__or__", (popped,))?;
        if let Ok((kind, target)) = hole.extract::<(String, String)>() {
            if kind == "partner" {
                keys.call_method1("add", (target,))?;
            }
        }
        let keys = if keys.is_truthy()? { keys } else { PySet::new_bound(py, [is.as_str()].iter())?.into_any() };
        let old = boxes.get_item(&is)?.unwrap_or_else(|| PyDict::new_bound(py).into_any());
        let kw = PyDict::new_bound(py);
        kw.set_item("sites", if rational { m.getattr("sites")? } else { PyTuple::empty_bound(py).into_any() })?;
        kw.set_item("rationalized", rational)?;
        kw.set_item("predicts", old.call_method1("get", ("predicts",))?)?;
        kw.set_item("needs", old.call_method1("get", ("needs", PyTuple::empty_bound(py)))?)?;
        mind.call_method("new_box", (&m, keys), Some(&kw))?;
        pool.del_item(&is)?;
        if rational {
            closed.append((is.as_str(), "rationalized"))?;
        } else {
            closed.append(is.as_str())?;
        }
    }
    Ok(())
}

/// Mind.settled: a thought with no hole that keeps winning with its precision flat is finished: it boxes and leaves the pool.
fn settled<'py>(core: &mut Core, cx: &Ctx<'_, 'py>, tr: &TickRec, out: &Bound<'py, PyList>) -> PyResult<()> {
    let (py, mind, pool, p) = (cx.py, cx.mind, cx.pool, cx.p);
    let (pairs, blocked, reached) = (tr.pairs, tr.blocked, tr.reached);
    let meta = mind.getattr("meta")?;
    let und = mind.getattr("understanding")?;
    let streak = mind.getattr("streak")?;
    let pi_delta = mind.getattr("pi_delta")?;
    let (goal, inv) = (core.ids.id("goal"), core.ids.id("invitation"));
    let ids: Vec<String> = pool.keys().iter().map(|k| k.extract()).collect::<PyResult<_>>()?;
    for is in ids {
        let i = core.ids.id(&is);
        let m = pool.get_item(&is)?.unwrap();
        let mi = mol_lists(&mut core.ids, &mut core.mols, &m)?;
        let st: i64 = streak.call_method1("get", (&is, 0))?.extract()?;
        if !core.mols[&mi].sites.is_empty() || blocked.get(i).is_some() || reached.get(i).is_none() || st < p.dwell {
            continue;
        }
        let k = core.ids.k(i);
        if k.meta || k.phase || (meta.is_truthy()? && meta.call_method1("split_record", (&is,))?.is_truthy()?) {
            continue;
        }
        if p.want_site && core.mols[&mi].has_tag(goal) {
            continue;
        }
        if p.want_holds_pushes && core.mols[&mi].has_tag(inv) {
            let mut any_goal = false;
            for (_, x) in pool.iter() {
                let xi = mol_lists(&mut core.ids, &mut core.mols, &x)?;
                if core.mols[&xi].has_tag(goal) {
                    any_goal = true;
                    break;
                }
            }
            if any_goal {
                continue;
            }
        }
        if p.want_site && core.mols[&mi].has_tag(inv) && !und.is_none() {
            let c = core.ids.co_or_self(i);
            let r_causes = core.ids.id("causes");
            let lived = core.reg.rels(c).any(|(r, _, f)| r == r_causes && f[0] > 0.0);
            if !lived {
                continue;
            }
        }
        let pd: f64 = pi_delta.call_method1("get", (&is, f64::INFINITY))?.extract()?;
        if pd >= p.flat {
            continue;
        }
        let keys = pair_keys(core, py, pairs, i)?;
        let keys = if keys.is_truthy()? { keys.into_any() } else { PySet::new_bound(py, [is.as_str()].iter())?.into_any() };
        mind.call_method1("new_box", (&m, keys))?.set_item("settled", true)?;
        pool.del_item(&is)?;
        out.append(is.as_str())?;
    }
    Ok(())
}

/// Mind.reopen: boxes come back through recognition (keys filled by this tick's winners), and through a blocked thought's hole.
fn reopen<'py>(core: &mut Core, cx: &Ctx<'_, 'py>, tr: &TickRec, back: &Back<'_, 'py>, t: i64) -> PyResult<()> {
    let (py, mind, pool, p) = (cx.py, cx.mind, cx.pool, cx.p);
    let (pairs, reached, holes) = (tr.pairs, tr.reached, tr.holes);
    let boxes = Held::of(mind.getattr("boxes")?)?;
    let index = mind.getattr("index")?;
    let mol_index = mind.getattr("mol_index")?;
    let replace = py.import_bound("dataclasses")?.getattr("replace")?;
    // what fills keys: each winner still in the pool; a settled thought perceived again; each pair of winners together
    let mut fills_: Vec<(Vec<u32>, Vec<u32>)> = vec![]; // (the tags, sorted; who)
    for &i in &reached.keys {
        if let Some(m) = pool_get(pool, core, i)? {
            let mi = mol_lists(&mut core.ids, &mut core.mols, &m)?;
            fills_.push((core.mols[&mi].tags_sorted.clone(), vec![i]));
        }
    }
    for j in strs(&mind.getattr("perceived")?, &mut core.ids)? {
        let js = core.ids.s(j).to_string();
        if let Some(b) = boxes.get_item(&js)? {
            if b.call_method1("get", ("settled",))?.is_truthy()? && !pool.contains(&js)? {
                let mi = mol_lists(&mut core.ids, &mut core.mols, &b.get_item("mol")?)?;
                fills_.push((core.mols[&mi].tags_sorted.clone(), vec![j]));
            }
        }
    }
    for &(_, a, b) in pairs {
        if let (Some(ma), Some(mb)) = (pool_get(pool, core, a)?, pool_get(pool, core, b)?) {
            let (ai, bi) = (mol_lists(&mut core.ids, &mut core.mols, &ma)?, mol_lists(&mut core.ids, &mut core.mols, &mb)?);
            let mut u: Vec<u32> = core.mols[&ai].tags_sorted.iter().chain(&core.mols[&bi].tags_sorted).copied().collect();
            u.sort_unstable();
            u.dedup();
            fills_.push((u, vec![a, b]));
        }
    }
    let mut cand: Vec<String> = vec![];
    let mut seen = IdBits::default();
    for (tags, _) in &fills_ {
        for &tg in tags {
            if let Some(s) = index.call_method1("get", (core.ids.s(tg),))?.extract::<Option<Bound<'_, PyAny>>>()? {
                for x in s.iter()? {
                    let xs: String = x?.extract()?;
                    if seen.insert(core.ids.id(&xs)) {
                        cand.push(xs);
                    }
                }
            }
        }
    }
    cand.sort();
    let warm = |last: f64| pypow(0.5, (t as f64 - last) / p.h_site) >= p.cold;
    for is in cand {
        let Some(b) = boxes.get_item(&is)? else { continue };
        let keys: Bound<'py, PyDict> = b.get_item("keys")?.downcast_into()?;
        if pool.contains(&is)? || keys.is_empty() {
            continue;
        }
        let mut hit: Vec<(Bound<'py, PyAny>, Vec<u32>)> = vec![];
        for (k, last) in keys.iter() {
            if !warm(last.extract()?) {
                continue;
            }
            let ks = strs(&k, &mut core.ids)?;
            if let Some((_, who)) = fills_.iter().find(|(tags, _)| ks.iter().all(|x| tags.binary_search(x).is_ok())) {
                hit.push((k, who.clone()));
            }
        }
        for (k, _) in &hit {
            keys.set_item(k, t)?;
        }
        if b.get_item("parked")?.is_truthy()? {
            let seen_d: Bound<'py, PyDict> = b.get_item("seen")?.downcast_into()?;
            for (k, who) in &hit {
                let ms = PyList::empty_bound(py);
                for &w in who {
                    let src = match pool_get(pool, core, w)? { Some(m) => m, None => boxes.get_item(core.ids.s(w))?.unwrap().get_item("mol")? };
                    ms.append(replace.call1((src,))?)?;
                }
                seen_d.set_item(k, ms)?;
            }
            if seen_d.len() as f64 / keys.len() as f64 >= p.resonance {
                bring_back(cx, back, &b, &is, 1.0, "parked", Some(b.get_item("sites")?))?;
                for (_, ms) in seen_d.iter() {
                    for f in ms.iter()? {
                        mind.call_method1("present", (f?,))?;
                    }
                }
                b.set_item("seen", PyDict::new_bound(py))?;
            }
            continue;
        }
        let r = hit.len() as f64 / keys.len() as f64;
        if r >= p.resonance {
            if b.get_item("last_resonant")?.extract::<f64>()? < (t - 1) as f64 {
                bring_back(cx, back, &b, &is, r, "resonance", None)?;
            }
            b.set_item("last_resonant", t)?;
        }
    }
    for &i in &holes.keys {
        let found: Vec<String> = match holes.at[&i] {
            Hole::Partner(q) => {
                let qs = core.ids.s(q).to_string();
                if boxes.contains(&qs)? { vec![qs] } else { vec![] }
            }
            Hole::Site(s) => {
                let mut v: Vec<String> = match mol_index.call_method1("get", (core.ids.s(s),))?.extract::<Option<Bound<'_, PyAny>>>()? {
                    Some(x) => x.iter()?.map(|y| y?.extract()).collect::<PyResult<_>>()?,
                    None => vec![],
                };
                v.sort();
                v
            }
        };
        for js in found {
            let b = boxes.get_item(&js)?.unwrap();
            if pool.contains(&js)? || b.get_item("told")?.is_truthy()? {
                continue;
            }
            let keys: Bound<'py, PyDict> = b.get_item("keys")?.downcast_into()?;
            let mut any = false;
            for (_, last) in keys.iter() {
                if warm(last.extract()?) {
                    any = true;
                    break;
                }
            }
            if !any {
                continue;
            }
            let why = format!("hole of {}", core.ids.s(i));
            bring_back(cx, back, &b, &js, 1.0, &why, None)?;
        }
    }
    Ok(())
}

/// Mind.bring_back: a box's molecule back in the pool (with its holes open, when it has sites)
fn bring_back<'py>(cx: &Ctx<'_, 'py>, back: &Back<'_, 'py>, b: &Bound<'py, PyAny>, i: &str, act: f64, why: &str,
                   sites: Option<Bound<'py, PyAny>>) -> PyResult<()> {
    let (py, pool, reopened, hole_d) = (cx.py, cx.pool, back.reopened, back.hole_d);
    let replace = py.import_bound("dataclasses")?.getattr("replace")?;
    let sites = match sites { Some(s) => s, None => PyTuple::empty_bound(py).into_any() };
    let kw = PyDict::new_bound(py);
    kw.set_item("act", act)?;
    kw.set_item("sites", &sites)?;
    pool.set_item(i, replace.call((b.get_item("mol")?,), Some(&kw))?)?;
    if sites.is_truthy()? {
        hole_d.set_item(i, ("site", sites.get_item(0)?))?;
    }
    reopened.append((i, why))?;
    Ok(())
}

/// Mind._sweep: below the floor is gone; composites come apart when a part is gone (in storage or the facts register is not gone).
fn sweep(core: &mut Core, cx: &Ctx, removed: &Bound<'_, PyList>) -> PyResult<()> {
    let (mind, pool, floor) = (cx.mind, cx.pool, cx.p.floor);
    let low: Vec<String> = pool.iter().filter_map(|(k, m)| match get::<f64>(&m, "act") {
        Ok(a) if a < floor => Some(k.extract::<String>()),
        Ok(_) => None,
        Err(e) => Some(Err(e)),
    }).collect::<PyResult<_>>()?;
    for k in low {
        removed.append(&k)?;
        pool.del_item(&k)?;
    }
    let boxes = Held::of(mind.getattr("boxes")?)?;
    let mut held = IdBits::default();
    for (_, f) in mind.getattr("facts")?.downcast_into::<PyDict>()?.iter() {
        held.insert(core.ids.id(&f.getattr("id")?.extract::<String>()?));
    }
    loop {
        let mut gone = vec![];
        for (k, m) in pool.iter() {
            let mi = mol_lists(&mut core.ids, &mut core.mols, &m)?;
            let parts = core.mols[&mi].parts.clone();
            let mut broken = false;
            for j in parts {
                let js = core.ids.s(j);
                if !pool.contains(js)? && !boxes.contains(js)? && !held.contains(j) {
                    broken = true;
                    break;
                }
            }
            if broken {
                gone.push(k.extract::<String>()?);
            }
        }
        if gone.is_empty() {
            return Ok(());
        }
        for k in gone {
            removed.append(&k)?;
            pool.del_item(&k)?;
        }
    }
}
