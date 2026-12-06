//! R3: analogy's structures, Understanding.analogize_all's `[(nodes, core(e)) for nodes, e in components(edges) if e]` — rebuilt every
//! tick its edges change (~130 ms of Python a tick). The union-find, the filtering and ranking by funding (Understanding.edge_funding,
//! from the relations' mirror, summed in the register's order as funding_index_full sums it) run here. The sets whose order is part of
//! the result — a structure's links, its core, its nodes: frozensets later used as memo keys and summed over in core's and best_image's
//! keys — are built as Python builds them: Python sets made by the same adds in the same sequence, copied by Python's frozenset().

use crate::*;
use pyo3::prelude::*;
use pyo3::types::{PyFrozenSet, PyList, PySet};
use std::cmp::Ordering;

const CORE: usize = 12;
const ANALOGY_MIN: f64 = 1.0;

/// A link (relation, a, b): its ids, and its Python tuple.
#[derive(Clone)]
struct Link<'py> {
    r: u32,
    a: u32,
    b: u32,
    obj: Bound<'py, PyAny>,
}

/// What core() reads: the funding, the kinds of link it keeps whatever their funding, the regions the register holds.
struct View {
    causes: u32,
    caused_by: u32,
    keep_kinds: [u32; 3], // conditions, enables, prevents
    held: Option<FxSet<String>>,
    held_of: FxMap<u32, bool>, // (a target's answer, once per call: the register's regions are this tick's)
}

impl View {
    /// Understanding.edge_funding((r, a, b)) = max(ix[(a, r, b)], ix[(b, "caused_by", a)] if r == "causes" else 0.0)
    fn funding(&mut self, core: &mut Core, l: &Link) -> f64 {
        let x = self.of(core, l.a, l.r, l.b);
        let y = if l.r == self.causes { self.of(core, l.b, self.caused_by, l.a) } else { 0.0 };
        if y > x { y } else { x }
    }
    /// the funding index's entry (c, r, o): the core's edges cache (edges.rs), the one Python's _funding_ix reads
    fn of(&mut self, core: &mut Core, c: u32, r: u32, o: u32) -> f64 {
        core.edges.fund(c, r, o).unwrap_or(0.0)
    }
    /// core's ish: Params.held_edges — a cause of something the register holds (or of a region under it: _under_any)
    fn held_cause(&mut self, core: &Core, l: &Link) -> bool {
        let Some(held) = &self.held else { return false };
        if l.r != self.causes {
            return false;
        }
        *self.held_of.entry(l.b).or_insert_with(|| {
            let b = core.ids.s(l.b);
            held.contains(b) || b.match_indices('_').any(|(k, _)| held.contains(&b[..k]))
        })
    }
    /// core's isc: a condition (by its making), or a held edge
    fn kept_kind(&mut self, core: &Core, l: &Link) -> bool {
        self.keep_kinds.contains(&l.r) || self.held_cause(core, l)
    }
}

/// a link of a Python set, by the tuple object it is (the sets made here hold the links' own tuples)
fn link_of<'py>(by_ptr: &FxMap<usize, usize>, links: &[Link<'py>], x: &Bound<'py, PyAny>) -> PyResult<Link<'py>> {
    let i = *by_ptr.get(&(x.as_ptr() as usize)).ok_or_else(|| fail("analogy: a link not among the edges".into()))?;
    Ok(links[i].clone())
}

/// Understanding.components over links (in the iteration order of the set they come from): the groups in the order of their least
/// node by name, each group's links as Python's frozenset(set made by adds in that order).
fn components<'py>(py: Python<'py>, core: &Core, links: &[Link<'py>]) -> PyResult<Vec<Bound<'py, PyAny>>> {
    let mut parent: FxMap<u32, u32> = FxMap::default();
    for l in links {
        parent.entry(l.a).or_insert(l.a);
        parent.entry(l.b).or_insert(l.b);
    }
    fn find(parent: &mut FxMap<u32, u32>, n: u32) -> u32 {
        let mut root = n;
        while parent[&root] != root {
            root = parent[&root];
        }
        let mut n = n;
        while parent[&n] != root {
            let next = parent[&n];
            parent.insert(n, root);
            n = next;
        }
        root
    }
    for l in links {
        let rb = find(&mut parent, l.b);   // (Python: parent[find(a)] = find(b), the right side first)
        let ra = find(&mut parent, l.a);
        parent.insert(ra, rb);
    }
    let mut nodes: Vec<u32> = parent.keys().copied().collect();
    nodes.sort_by(|x, y| core.ids.s(*x).cmp(core.ids.s(*y)));
    let mut order: Vec<u32> = vec![];
    let mut seen = IdBits::default();
    for n in nodes {
        let r = find(&mut parent, n);
        if seen.insert(r) {
            order.push(r);
        }
    }
    let mut by_root: FxMap<u32, Bound<'py, PySet>> = FxMap::default();
    for l in links {
        let r = find(&mut parent, l.a);
        let s = match by_root.get(&r) {
            Some(s) => s.clone(),
            None => {
                let s = PySet::empty_bound(py)?;
                by_root.insert(r, s.clone());
                s
            }
        };
        s.add(&l.obj)?;
    }
    let frozenset = py.import_bound("builtins")?.getattr("frozenset")?;
    order.into_iter().map(|r| match by_root.get(&r) {
        Some(s) => frozenset.call1((s,)),
        None => frozenset.call0(),
    }).collect()
}

/// Understanding.core(e): a structure as analogy sees it — its links confirmed (a condition, a held edge, or funded >= ANALOGY_MIN);
/// more than CORE of them, the four best conditions and the best-funded rest, and of those the connected part best funded.
fn core_of<'py>(py: Python<'py>, core: &mut Core, view: &mut View, by_ptr: &FxMap<usize, usize>, links: &[Link<'py>], e: &Bound<'py, PyAny>)
                -> PyResult<Bound<'py, PyAny>> {
    let builtins = py.import_bound("builtins")?;
    let kept = PySet::empty_bound(py)?;
    let mut kl: Vec<Link<'py>> = vec![];
    for x in e.iter()? {
        let l = link_of(by_ptr, links, &x?)?;
        if view.kept_kind(core, &l) || view.funding(core, &l) >= ANALOGY_MIN {
            kept.add(&l.obj)?;
        }
    }
    for x in kept.iter() {
        kl.push(link_of(by_ptr, links, &x)?);
    }
    if kl.len() <= CORE || kl.iter().all(|l| { let a = core.ids.s(l.a); a.starts_with("prediction:") && a.contains('#') }) {
        return builtins.getattr("frozenset")?.call1((kept,));
    }
    // rank = (-funding, the link itself): the best few by that key (heapq.nsmallest's order is sorted's)
    let mut funded: FxMap<(u32, u32, u32), f64> = FxMap::default();   // (each link's funding, read before the names are)
    for l in &kl {
        let f = view.funding(core, l);
        funded.insert((l.r, l.a, l.b), f);
    }
    let mut keyed: Vec<(f64, Link<'py>)> = kl.iter().map(|l| (-funded[&(l.r, l.a, l.b)], l.clone())).collect();
    let core: &Core = core;
    let s = |i: u32| core.ids.s(i);
    let by = |x: &(f64, Link), y: &(f64, Link)| cmpf(x.0, y.0)
        .then_with(|| s(x.1.r).cmp(s(y.1.r))).then_with(|| s(x.1.a).cmp(s(y.1.a))).then_with(|| s(x.1.b).cmp(s(y.1.b)));
    let mut conds: Vec<(f64, Link<'py>)> = keyed.iter().filter(|x| view.kept_kind(core, &x.1)).cloned().collect();
    conds.sort_by(by);
    conds.truncate(4);
    let is_cond = |l: &Link| conds.iter().any(|c| c.1.r == l.r && c.1.a == l.a && c.1.b == l.b);
    keyed.retain(|x| !is_cond(&x.1));
    keyed.sort_by(by);
    keyed.truncate(CORE - conds.len());
    let keep: Vec<Link<'py>> = conds.iter().chain(keyed.iter()).take(CORE).map(|x| x.1.clone()).collect();
    let kset = PySet::empty_bound(py)?;   // set(keep)
    for l in &keep {
        kset.add(&l.obj)?;
    }
    let mut kl2: Vec<Link<'py>> = vec![];
    for x in kset.iter() {
        kl2.push(link_of(by_ptr, links, &x)?);
    }
    // max(comps, key=lambda ed: (sum(edge_funding(x) for x in ed), len(ed), sorted(ed))): the first of the best
    struct Best<'py> {
        sum: f64,
        n: usize,
        sorted: Vec<(String, String, String)>,
        ed: Bound<'py, PyAny>,
    }
    let mut best: Option<Best<'py>> = None;
    for ed in components(py, core, &kl2)? {
        let mut sum = 0.0f64;
        let mut srt: Vec<(String, String, String)> = vec![];
        for x in ed.iter()? {
            let l = link_of(by_ptr, links, &x?)?;
            sum += funded[&(l.r, l.a, l.b)];
            srt.push((s(l.r).to_string(), s(l.a).to_string(), s(l.b).to_string()));
        }
        srt.sort();
        let n = srt.len();
        let better = match &best {
            None => true,
            Some(b) => matches!(cmpf(sum, b.sum).then(n.cmp(&b.n)).then_with(|| srt.cmp(&b.sorted)), Ordering::Greater),
        };
        if better {
            best = Some(Best { sum, n, sorted: srt, ed });
        }
    }
    Ok(best.map(|b| b.ed).unwrap_or_else(|| PyFrozenSet::empty_bound(py).unwrap().into_any()))
}

/// analogize_all's structures: [(frozenset of its nodes, core(e)) for each connected structure of the edges].
pub(crate) fn structures<'py>(core: &mut Core, py: Python<'py>, mind: &Bound<'py, PyAny>, edges: &Bound<'py, PyAny>) -> PyResult<Bound<'py, PyList>> {
    let t0 = std::time::Instant::now();
    let t1 = t0;   // (the relations' sync: gone, the register is the core's)
    let mut links: Vec<Link<'py>> = vec![];
    let mut by_ptr: FxMap<usize, usize> = FxMap::default();
    if let Some(ls) = core.edges.links_of(py, &core.etab, edges) {   // (the set the core's edges() made: its links as it made them, R6 stage 3)
        for (r, a, b, obj) in ls {
            by_ptr.insert(obj.as_ptr() as usize, links.len());
            links.push(Link { r, a, b, obj });
        }
    } else {
        let mut kept: FxMap<usize, (Py<PyAny>, [u32; 3])> = FxMap::default();
        for x in edges.iter()? {
            let x = x?;
            let key = x.as_ptr() as usize;
            let ids3 = match core.links.remove(&key) {
                Some((o, v)) => {
                    kept.insert(key, (o, v));
                    v
                }
                None => {
                    let (r, a, b): (String, String, String) = x.extract()?;
                    let v = [core.ids.id(&r), core.ids.id(&a), core.ids.id(&b)];
                    kept.insert(key, (x.clone().unbind(), v));
                    v
                }
            };
            by_ptr.insert(key, links.len());
            links.push(Link { r: ids3[0], a: ids3[1], b: ids3[2], obj: x });
        }
        core.links = kept;   // (the tuples not among the edges now let go)
    }
    let p = mind.getattr("p")?;
    let held = if flag(&p, "held_edges")? {
        let terr = mind.getattr("territory")?;
        if terr.is_none() { None } else {
            let rows = terr.getattr("rows")?;
            if rows.is_truthy()? { Some(strs(&rows, &mut core.ids)?.into_iter().map(|i| core.ids.s(i).to_string()).collect()) } else { None }
        }
    } else {
        None
    };
    let mut view = View {
        causes: core.ids.id("causes"),
        caused_by: core.ids.id("caused_by"),
        keep_kinds: [core.ids.id("conditions"), core.ids.id("enables"), core.ids.id("prevents")],
        held,
        held_of: FxMap::default(),
    };
    let out = PyList::empty_bound(py);
    let t2 = std::time::Instant::now();
    let groups = components(py, core, &links)?;
    let t3 = std::time::Instant::now();
    for e in groups {
        if !e.is_truthy()? {
            continue;
        }
        let c = core_of(py, core, &mut view, &by_ptr, &links, &e)?;
        let mut names: Vec<Bound<'py, PyAny>> = vec![];
        for x in c.iter()? {
            let x = x?;
            names.push(x.get_item(1)?);
            names.push(x.get_item(2)?);
        }
        let nodes = PyFrozenSet::new_bound(py, names.iter())?;   // frozenset(x for _, p, q in e for x in (p, q))
        out.append((nodes, c))?;
    }
    let st = &mut core.time.structs;
    st[0] += (t1 - t0).as_secs_f64();
    st[1] += (t2 - t1).as_secs_f64();
    st[2] += (t3 - t2).as_secs_f64();
    st[3] += t3.elapsed().as_secs_f64();
    Ok(out)
}
