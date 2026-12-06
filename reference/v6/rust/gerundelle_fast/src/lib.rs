//! Settled kernels of Gerundelle in Rust. Each gives exactly what the Python it replaces gives, in the same order, so a run with it is
//! the same run, faster (the user, 2026-11-11: "try moving a settled kernel to Rust").
//!
//! embed: Understanding.embed (molecules.py), Abstract's subgraph matching. Every injective mapping of pattern nodes to graph nodes
//! that preserves each typed pattern edge (exact: same size and no extra graph edges among the image), in the same deterministic
//! order: pattern nodes taken most-connected first then by name, graph nodes tried in name order, stopping at the first (first) or at
//! `limit` mappings. Kinds are given precomputed (the Python calls pk/gk once per node, not once per try); a pattern node maps only
//! to a graph node of the same kind. Only the edges touching the node just assigned are checked: every other edge with both ends
//! mapped was checked when its later end was assigned, so the result is the Python's.

use pyo3::prelude::*;
use std::collections::{HashMap, HashSet};

struct Search {
    order: Vec<usize>,                  // pattern node ids, in the order they are assigned
    g_sorted: Vec<usize>,               // graph node ids, in name order (duplicates kept, as Python's sorted keeps them)
    incident: HashMap<usize, Vec<(usize, usize, usize)>>, // pattern node -> pattern edges touching it
    g_edges: HashSet<(usize, usize, usize)>,
    p_edges: HashSet<(usize, usize, usize)>,
    g_edge_list: Vec<(usize, usize, usize)>,
    p_kind: Option<HashMap<usize, Option<String>>>,
    g_kind: Option<HashMap<usize, Option<String>>>,
    exact: bool,
    first: bool,
    limit: usize,
    map: HashMap<usize, usize>,         // pattern node -> graph node (the Python's m)
    used: HashMap<usize, usize>,        // graph node -> times used now (the Python's `g in m.values()`)
    assigned: Vec<usize>,               // pattern nodes in the order assigned (the Python dict's key order)
    found: Vec<Vec<(usize, usize)>>,
}

impl Search {
    fn ok(&self, node: usize) -> bool {
        if let Some(edges) = self.incident.get(&node) {
            for &(r, a, b) in edges {
                if let (Some(&ma), Some(&mb)) = (self.map.get(&a), self.map.get(&b)) {
                    if !self.g_edges.contains(&(r, ma, mb)) {
                        return false;
                    }
                }
            }
        }
        true
    }

    fn go(&mut self, i: usize) {
        if (self.first && !self.found.is_empty()) || (self.limit > 0 && self.found.len() >= self.limit) {
            return;
        }
        if i == self.order.len() {
            if self.exact {
                let inv: HashMap<usize, usize> = self.map.iter().map(|(&k, &v)| (v, k)).collect();
                for &(r, a, b) in &self.g_edge_list {
                    if let (Some(&ia), Some(&ib)) = (inv.get(&a), inv.get(&b)) {
                        if !self.p_edges.contains(&(r, ia, ib)) {
                            return;
                        }
                    }
                }
            }
            self.found.push(self.assigned.iter().map(|&p| (p, self.map[&p])).collect());
            return;
        }
        let node = self.order[i];
        for gi in 0..self.g_sorted.len() {
            let g = self.g_sorted[gi];
            if self.used.get(&g).copied().unwrap_or(0) > 0 {
                continue;
            }
            if let (Some(pk), Some(gk)) = (&self.p_kind, &self.g_kind) {
                if pk.get(&node) != gk.get(&g) {
                    continue;
                }
            }
            self.map.insert(node, g);
            *self.used.entry(g).or_insert(0) += 1;
            self.assigned.push(node);
            if self.ok(node) {
                self.go(i + 1);
            }
            self.assigned.pop();
            *self.used.get_mut(&g).unwrap() -= 1;
            self.map.remove(&node);
        }
    }
}

#[pyfunction]
#[pyo3(signature = (p_nodes, p_edges, g_nodes, g_edges, exact, first, p_kinds, g_kinds, limit))]
#[allow(clippy::too_many_arguments)]
fn embed_v1(
    p_nodes: Vec<String>,
    p_edges: Vec<(String, String, String)>,
    g_nodes: Vec<String>,
    g_edges: Vec<(String, String, String)>,
    exact: bool,
    first: bool,
    p_kinds: Option<Vec<Option<String>>>,
    g_kinds: Option<Vec<Option<String>>>,
    limit: usize,
) -> Vec<Vec<(String, String)>> {
    let mut ids: HashMap<String, usize> = HashMap::new();
    let mut names: Vec<String> = Vec::new();
    let mut id = |s: &String, ids: &mut HashMap<String, usize>, names: &mut Vec<String>| -> usize {
        if let Some(&i) = ids.get(s) {
            return i;
        }
        let i = names.len();
        names.push(s.clone());
        ids.insert(s.clone(), i);
        i
    };
    let p: Vec<usize> = p_nodes.iter().map(|s| id(s, &mut ids, &mut names)).collect();
    let g: Vec<usize> = g_nodes.iter().map(|s| id(s, &mut ids, &mut names)).collect();
    let pe: Vec<(usize, usize, usize)> = p_edges
        .iter()
        .map(|(r, a, b)| (id(r, &mut ids, &mut names), id(a, &mut ids, &mut names), id(b, &mut ids, &mut names)))
        .collect();
    let ge: Vec<(usize, usize, usize)> = g_edges
        .iter()
        .map(|(r, a, b)| (id(r, &mut ids, &mut names), id(a, &mut ids, &mut names), id(b, &mut ids, &mut names)))
        .collect();
    // exact needs as many graph nodes as pattern nodes: otherwise the Python finds nothing at any leaf
    if exact && g_nodes.len() != p_nodes.len() {
        return Vec::new();
    }
    // pattern nodes most-connected first, then by name (the Python: key=(-degree, name))
    let degree = |n: usize| pe.iter().filter(|&&(_, a, b)| a == n || b == n).count();
    let mut order = p.clone();
    order.sort_by(|&x, &y| degree(y).cmp(&degree(x)).then_with(|| names[x].cmp(&names[y])));
    let mut g_sorted = g.clone();
    g_sorted.sort_by(|&x, &y| names[x].cmp(&names[y]));
    let mut incident: HashMap<usize, Vec<(usize, usize, usize)>> = HashMap::new();
    for &(r, a, b) in &pe {
        incident.entry(a).or_default().push((r, a, b));
        if b != a {
            incident.entry(b).or_default().push((r, a, b));
        }
    }
    let p_kind = p_kinds.map(|ks| p.iter().copied().zip(ks).collect::<HashMap<usize, Option<String>>>());
    let g_kind = g_kinds.map(|ks| g.iter().copied().zip(ks).collect::<HashMap<usize, Option<String>>>());
    let mut s = Search {
        order,
        g_sorted,
        incident,
        g_edges: ge.iter().copied().collect(),
        p_edges: pe.iter().copied().collect(),
        g_edge_list: ge,
        p_kind,
        g_kind,
        exact,
        first,
        limit,
        map: HashMap::new(),
        used: HashMap::new(),
        assigned: Vec::new(),
        found: Vec::new(),
    };
    s.go(0);
    s.found
        .into_iter()
        .map(|m| m.into_iter().map(|(a, b)| (names[a].clone(), names[b].clone())).collect())
        .collect()
}


// embed, 2026-11-25 (the user: "yes, do both"): the same mappings in the same order as embed_v1, faster. Graph nodes are numbered by
// their name order (rank), so trying them in rank order is trying them in name order; the state is in vectors, kinds are numbers.
// And a pattern node with a link to one already placed can only go where the graph has that link from (or to) the placed node's
// image: those graph nodes are tried, in rank order, instead of every graph node. Every mapping the full scan finds passes that link's
// test (ok), so it is among them, and in the same order.
struct Fast {
    order: Vec<usize>,                        // pattern nodes (local index) in the order they are assigned
    p_name: Vec<usize>,                       // pattern local index -> name id
    g_name: Vec<usize>,                       // graph rank -> name id
    p_kind: Option<Vec<u32>>,
    g_kind: Option<Vec<u32>>,
    incident: Vec<Vec<(usize, usize, usize)>>, // pattern local index -> its edges (relation id, local a, local b), both ends pattern nodes
    g_edges: HashSet<(usize, usize, usize)>,  // (relation id, rank a, rank b)
    p_edges: HashSet<(usize, usize, usize)>,  // (relation id, local a, local b)
    g_edge_list: Vec<(usize, usize, usize)>,
    srcs: HashMap<(usize, usize), Vec<usize>>, // (relation, rank b) -> ranks a with (relation, a, b), ascending
    tgts: HashMap<(usize, usize), Vec<usize>>, // (relation, rank a) -> ranks b with (relation, a, b), ascending
    exact: bool,
    first: bool,
    limit: usize,
    map: Vec<usize>,                          // pattern local -> rank, or NONE
    used: Vec<bool>,                          // rank -> used now
    assigned: Vec<usize>,
    found: Vec<Vec<(usize, usize)>>,
}

const NONE: usize = usize::MAX;

impl Fast {
    fn ok(&self, node: usize) -> bool {
        for &(r, a, b) in &self.incident[node] {
            let (ma, mb) = (self.map[a], self.map[b]);
            if ma != NONE && mb != NONE && !self.g_edges.contains(&(r, ma, mb)) {
                return false;
            }
        }
        true
    }

    fn go(&mut self, i: usize) {
        if (self.first && !self.found.is_empty()) || (self.limit > 0 && self.found.len() >= self.limit) {
            return;
        }
        if i == self.order.len() {
            if self.exact {
                let mut inv: HashMap<usize, usize> = HashMap::with_capacity(self.map.len());
                for (k, &v) in self.map.iter().enumerate() {
                    if v != NONE {
                        inv.insert(v, k);
                    }
                }
                for &(r, a, b) in &self.g_edge_list {
                    if let (Some(&ia), Some(&ib)) = (inv.get(&a), inv.get(&b)) {
                        if !self.p_edges.contains(&(r, ia, ib)) {
                            return;
                        }
                    }
                }
            }
            self.found.push(self.assigned.iter().map(|&p| (p, self.map[p])).collect());
            return;
        }
        let node = self.order[i];
        // the narrowest list of graph nodes a link to a placed node allows (None: no such link, every graph node)
        let mut cands: Option<&Vec<usize>> = None;
        static EMPTY: Vec<usize> = Vec::new();
        for &(r, a, b) in &self.incident[node] {
            if a == b {
                continue;
            }
            let list = if a == node && self.map[b] != NONE {
                Some(self.srcs.get(&(r, self.map[b])).unwrap_or(&EMPTY))
            } else if b == node && self.map[a] != NONE {
                Some(self.tgts.get(&(r, self.map[a])).unwrap_or(&EMPTY))
            } else {
                None
            };
            if let Some(l) = list {
                if cands.map_or(true, |c| l.len() < c.len()) {
                    cands = Some(l);
                }
            }
        }
        let all: Vec<usize>;
        let list: Vec<usize> = match cands {
            Some(c) => c.clone(),
            None => {
                all = (0..self.g_name.len()).collect();
                all
            }
        };
        for g in list {
            if self.used[g] {
                continue;
            }
            if let (Some(pk), Some(gk)) = (&self.p_kind, &self.g_kind) {
                if pk[node] != gk[g] {
                    continue;
                }
            }
            self.map[node] = g;
            self.used[g] = true;
            self.assigned.push(node);
            if self.ok(node) {
                self.go(i + 1);
            }
            self.assigned.pop();
            self.used[g] = false;
            self.map[node] = NONE;
            if (self.first && !self.found.is_empty()) || (self.limit > 0 && self.found.len() >= self.limit) {
                return;
            }
        }
    }
}

#[pyfunction]
#[pyo3(signature = (p_nodes, p_edges, g_nodes, g_edges, exact, first, p_kinds, g_kinds, limit))]
#[allow(clippy::too_many_arguments)]
fn embed(
    p_nodes: Vec<String>,
    p_edges: Vec<(String, String, String)>,
    g_nodes: Vec<String>,
    g_edges: Vec<(String, String, String)>,
    exact: bool,
    first: bool,
    p_kinds: Option<Vec<Option<String>>>,
    g_kinds: Option<Vec<Option<String>>>,
    limit: usize,
) -> Vec<Vec<(String, String)>> {
    let mut ids: HashMap<String, usize> = HashMap::new();
    let mut names: Vec<String> = Vec::new();
    let mut id = |s: &String, ids: &mut HashMap<String, usize>, names: &mut Vec<String>| -> usize {
        if let Some(&i) = ids.get(s) {
            return i;
        }
        let i = names.len();
        names.push(s.clone());
        ids.insert(s.clone(), i);
        i
    };
    let p: Vec<usize> = p_nodes.iter().map(|s| id(s, &mut ids, &mut names)).collect();
    let g: Vec<usize> = g_nodes.iter().map(|s| id(s, &mut ids, &mut names)).collect();
    let pe: Vec<(usize, usize, usize)> = p_edges
        .iter()
        .map(|(r, a, b)| (id(r, &mut ids, &mut names), id(a, &mut ids, &mut names), id(b, &mut ids, &mut names)))
        .collect();
    let ge: Vec<(usize, usize, usize)> = g_edges
        .iter()
        .map(|(r, a, b)| (id(r, &mut ids, &mut names), id(a, &mut ids, &mut names), id(b, &mut ids, &mut names)))
        .collect();
    if exact && g_nodes.len() != p_nodes.len() {
        return Vec::new();
    }
    // pattern nodes most-connected first, then by name (degree counts every pattern edge touching the node, as the Python does)
    let degree = |n: usize| pe.iter().filter(|&&(_, a, b)| a == n || b == n).count();
    let mut order_names = p.clone();
    order_names.sort_by(|&x, &y| degree(y).cmp(&degree(x)).then_with(|| names[x].cmp(&names[y])));
    let p_local: HashMap<usize, usize> = p.iter().enumerate().map(|(i, &n)| (n, i)).collect();
    let order: Vec<usize> = order_names.iter().map(|n| p_local[n]).collect();
    // graph nodes by name order: rank
    let mut g_sorted = g.clone();
    g_sorted.sort_by(|&x, &y| names[x].cmp(&names[y]));
    let rank: HashMap<usize, usize> = g_sorted.iter().enumerate().map(|(i, &n)| (n, i)).collect();
    // kinds as numbers (None is a kind too: None == None, as in the Python)
    let mut kind_ids: HashMap<Option<String>, u32> = HashMap::new();
    let mut kid = |k: &Option<String>| -> u32 {
        let n = kind_ids.len() as u32;
        *kind_ids.entry(k.clone()).or_insert(n)
    };
    let p_kind = p_kinds.map(|ks| ks.iter().map(|k| kid(k)).collect::<Vec<u32>>());
    let g_kind_by_input = g_kinds.map(|ks| ks.iter().map(|k| kid(k)).collect::<Vec<u32>>());
    let g_kind = g_kind_by_input.map(|ks| {
        let mut v = vec![0u32; g_sorted.len()];
        for (i, &n) in g.iter().enumerate() {
            v[rank[&n]] = ks[i];
        }
        v
    });
    // pattern edges between pattern nodes, by local index (an edge with an end outside the pattern can never be checked: never both mapped)
    let mut incident: Vec<Vec<(usize, usize, usize)>> = vec![Vec::new(); p.len()];
    let mut p_edges_local: HashSet<(usize, usize, usize)> = HashSet::new();
    for &(r, a, b) in &pe {
        if let (Some(&la), Some(&lb)) = (p_local.get(&a), p_local.get(&b)) {
            incident[la].push((r, la, lb));
            if lb != la {
                incident[lb].push((r, la, lb));
            }
            p_edges_local.insert((r, la, lb));
        }
    }
    // graph edges between graph nodes, by rank (an edge with an end outside the graph nodes: no mapping lands there)
    let mut g_edges_r: Vec<(usize, usize, usize)> = Vec::new();
    for &(r, a, b) in &ge {
        if let (Some(&ra), Some(&rb)) = (rank.get(&a), rank.get(&b)) {
            g_edges_r.push((r, ra, rb));
        }
    }
    let mut srcs: HashMap<(usize, usize), Vec<usize>> = HashMap::new();
    let mut tgts: HashMap<(usize, usize), Vec<usize>> = HashMap::new();
    for &(r, a, b) in &g_edges_r {
        srcs.entry((r, b)).or_default().push(a);
        tgts.entry((r, a)).or_default().push(b);
    }
    for v in srcs.values_mut().chain(tgts.values_mut()) {
        v.sort_unstable();
        v.dedup();
    }
    let n_g = g_sorted.len();
    let mut s = Fast {
        order,
        p_name: p.clone(),
        g_name: g_sorted.clone(),
        p_kind,
        g_kind,
        incident,
        g_edges: g_edges_r.iter().copied().collect(),
        p_edges: p_edges_local,
        g_edge_list: g_edges_r,
        srcs,
        tgts,
        exact,
        first,
        limit,
        map: vec![NONE; p.len()],
        used: vec![false; n_g],
        assigned: Vec::new(),
        found: Vec::new(),
    };
    s.go(0);
    let (pn, gn) = (s.p_name.clone(), s.g_name.clone());
    s.found
        .into_iter()
        .map(|m| m.into_iter().map(|(a, b)| (names[pn[a]].clone(), names[gn[b]].clone())).collect())
        .collect()
}

#[pymodule]
fn gerundelle_fast(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add_function(wrap_pyfunction!(embed, m)?)?;
    m.add_function(wrap_pyfunction!(embed_v1, m)?)?;
    Ok(())
}
