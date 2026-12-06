//! R1: the tournament, Mind.levels_of, over one tournament's view of the mind (Tick): the level index, candidates, force, resolve,
//! tension, support and the tracks.

use crate::*;
use pyo3::prelude::*;
use pyo3::types::PyDict;
use std::cmp::Ordering;

// ---------------------------------------------------------------- params

#[derive(Clone)]
pub(crate) struct P {
    pub(crate) a: Option<usize>,
    pub(crate) t_: f64,
    pub(crate) n: f64,
    pub(crate) w_edge: f64,
    pub(crate) w_pred: f64,
    pub(crate) w_support: f64,
    pub(crate) aversion: f64,
    pub(crate) credulity: f64,
    pub(crate) kappa: f64,
    pub(crate) curiosity: f64,
    pub(crate) sov_m0: f64,
    pub(crate) slots: Vec<usize>,
    pub(crate) meta_slots: Vec<usize>,
    pub(crate) sov_slots: Vec<usize>,
    pub(crate) phase_slots: Vec<usize>,
    pub(crate) exp_slots: Vec<usize>,
    pub(crate) own_slots: Vec<usize>,
    pub(crate) push_slots: Vec<usize>,
    pub(crate) setup_support: bool,
    pub(crate) co_root_wants: bool,
    pub(crate) anti_unbinds: bool,
    pub(crate) loop_unbinds: bool,
    pub(crate) anti_wants: bool,
    pub(crate) counted_pull: bool,
    pub(crate) plan_as_pull: bool,
    pub(crate) defense_still: bool,
    pub(crate) felt_znorm: bool,
    pub(crate) threat_funding: bool,
    pub(crate) commit_by_territory: bool,
    pub(crate) anti_own_targets: bool,   // (v4: off for the site's mind)
    pub(crate) own_wants: bool,
    pub(crate) setup_for_wants: bool,
    pub(crate) stack_supports: bool,
    pub(crate) meta_binds: bool,
    pub(crate) ask_own_questions: bool,
    pub(crate) anti_held_levels: bool,   // (Params.anti_held_levels: an anti-want held stays among the competitors at every level)
    pub(crate) felt_stake_raw: bool,     // (Params.felt_stake_raw: the stake part of the felt value outside the z-score)
    pub(crate) anti_reads_half: bool,    // (Params.anti_reads_half: an anti-want reads a split push's half beside its concept)
    pub(crate) force_support: bool,      // (Params.force_support: a candidate want supported by each fact whose force is on its location)
}


impl P {
    /// a numeric knob of the tournament's by its Params name (the solved setting's variants): its slot in this copy
    pub(crate) fn knob(&mut self, name: &str) -> PyResult<&mut f64> {
        Ok(match name {
            "T" => &mut self.t_,
            "n" => &mut self.n,
            "w_edge" => &mut self.w_edge,
            "w_pred" => &mut self.w_pred,
            "w_support" => &mut self.w_support,
            "aversion" => &mut self.aversion,
            "credulity" => &mut self.credulity,
            "kappa" => &mut self.kappa,
            "curiosity" => &mut self.curiosity,
            "sov_m0" => &mut self.sov_m0,
            _ => return Err(fail(format!("the tournament reads no numeric knob {name:?}"))),
        })
    }

    pub(crate) fn read(p: &Bound<'_, PyAny>) -> PyResult<P> {
        // only the paths port_params_r1.txt records are built; any other value fails loudly (PORT.md rule 3)
        for k in ["support", "dirichlet"] {
            if !p.getattr(k)?.is_none() {
                return Err(fail(format!("R1: Params.{k} must be None (not built)")));
            }
        }
        for k in ["catalyst", "imagined_lane", "slot_superposition", "mute_meta", "dreams", "lived_chain",
                  "stack_pushes", "commit_felt", "felt_robust", "held_evidence"] {
            if flag(p, k)? {
                return Err(fail(format!("R1: Params.{k} must be off (not built)")));
            }
        }
        // (v4: kind_counts and anti_own_targets off built too — the site's mind. kind_counts off: ids.qk is the identity, as
        //  Understanding.qk is, so its path's by_kind and partners are by_base's and the concept's own: Mind.support's off branch)
        for k in ["meta_slots", "sov_slots", "push_slots"] {
            if p.getattr(k)?.is_none() {
                return Err(fail(format!("R1: Params.{k} must be set (only the tracks' branch is built)")));
            }
        }
        Ok(P {
            a: p.getattr("A")?.extract()?,
            t_: get(p, "T")?,
            n: get(p, "n")?,
            w_edge: get(p, "w_edge")?,
            w_pred: get(p, "w_pred")?,
            w_support: get(p, "w_support")?,
            aversion: get(p, "aversion")?,
            credulity: get(p, "credulity")?,
            kappa: get(p, "kappa")?,
            curiosity: get(p, "curiosity")?,
            sov_m0: get(p, "sov_m0")?,
            slots: get(p, "slots")?,
            meta_slots: get(p, "meta_slots")?,
            sov_slots: get(p, "sov_slots")?,
            phase_slots: get(p, "phase_slots")?,
            exp_slots: get(p, "exp_slots")?,
            own_slots: get(p, "own_slots")?,
            push_slots: get(p, "push_slots")?,
            setup_support: flag(p, "setup_support")?,
            co_root_wants: flag(p, "co_root_wants")?,
            anti_unbinds: flag(p, "anti_unbinds")?,
            loop_unbinds: flag(p, "loop_unbinds")?,
            anti_wants: flag(p, "anti_wants")?,
            counted_pull: flag(p, "counted_pull")?,
            plan_as_pull: flag(p, "plan_as_pull")?,
            defense_still: flag(p, "defense_still")?,
            felt_znorm: flag(p, "felt_znorm")?,
            threat_funding: flag(p, "threat_funding")?,
            commit_by_territory: flag(p, "commit_by_territory")?,
            anti_own_targets: flag(p, "anti_own_targets")?,
            own_wants: flag(p, "own_wants")?,
            setup_for_wants: flag(p, "setup_for_wants")?,
            stack_supports: flag(p, "stack_supports")?,
            meta_binds: flag(p, "meta_binds")?,
            ask_own_questions: flag(p, "ask_own_questions")?,
            anti_held_levels: flag(p, "anti_held_levels")?,
            felt_stake_raw: flag(p, "felt_stake_raw")?,
            anti_reads_half: flag(p, "anti_reads_half")?,
            force_support: flag(p, "force_support")?,
        })
    }
}

// ---------------------------------------------------------------- one tournament's view of the mind





#[derive(Clone, Copy, PartialEq, Debug)]
pub(crate) enum Bind {
    None,
    Edge(u32, u32),
    Partner(u32),
}

pub(crate) struct Phase {
    pub(crate) anchor: u32,
    pub(crate) anger: bool,
    pub(crate) born: i64,
}

/// Where a tournament's time goes (counts and seconds), for the optimization's measurements.
#[derive(Default, Clone)]
pub(crate) struct Stats {
    pub(crate) related: u64,
    pub(crate) near: u64,
    pub(crate) cands: u64,
    pub(crate) py: [(u64, f64); 3], // the Python reads left: relations, territory pulls, served
    pub(crate) t_index: f64,
    pub(crate) t_cand: f64,
    pub(crate) t_resolve: f64,
    pub(crate) t_support: f64,
    pub(crate) t_bids: f64,
    pub(crate) t_order: f64,
}
impl Stats {
    pub(crate) fn add(&mut self, o: &Stats) {
        self.related += o.related;
        self.near += o.near;
        self.cands += o.cands;
        for k in 0..3 {
            self.py[k].0 += o.py[k].0;
            self.py[k].1 += o.py[k].1;
        }
        self.t_index += o.t_index;
        self.t_cand += o.t_cand;
        self.t_resolve += o.t_resolve;
        self.t_support += o.t_support;
        self.t_bids += o.t_bids;
        self.t_order += o.t_order;
    }
}
macro_rules!timed {
    ($m:expr, $f:ident, $e:expr) => {{
        let t0 = std::time::Instant::now();
        let r = $e;
        $m.st.$f += t0.elapsed().as_secs_f64();
        r
    }};
}

pub(crate) struct Tick<'a, 'py> {
    pub(crate) st: Stats,
    pub(crate) capture: bool,          // (R7: level 0's support kept for the law: Core.capture_support)
    pub(crate) captured: Option<ODict>,
    /// (the solved setting: the defense the variants are run with, in its dict's order; the support's unit parts, kept while Some;
    /// the last level's terms, kept while terms_on)
    pub(crate) defense_override: Option<Vec<(u32, f64)>>,
    pub(crate) parts: Option<FxMap<u32, [f64; 4]>>,
    pub(crate) terms_on: bool,
    pub(crate) terms: Vec<Terms>,
    pub(crate) terms_scale: f64,
    pub(crate) ids: &'a mut Ids,
    pub(crate) rec: &'a Records,
    pub(crate) reg: &'a Register,
    pub(crate) mols: &'a mut Mols,
    pub(crate) p: P,
    pub(crate) pool: Pool,
    pub(crate) slot: FxMap<u32, u32>,
    pub(crate) t: i64,
    pub(crate) boost: bool,
    pub(crate) exp: Vec<FxMap<u64, [f64; 3]>>,
    pub(crate) about: FxMap<u32, u32>,
    pub(crate) splits: FxMap<u32, (u32, u32)>,
    pub(crate) phases: Vec<(u32, Phase)>, // phases.info in its order
    pub(crate) phase_of: FxMap<u32, usize>,
    pub(crate) acted_on: FxSet<u64>,
    pub(crate) has_meta: bool,
    pub(crate) has_und: bool,
    pub(crate) has_phases: bool,
    pub(crate) has_inquiry: bool,
    pub(crate) no_quick_no: bool,
    pub(crate) perceived: Vec<u32>,
    pub(crate) wants_above: Vec<u32>,
    // the Python objects data is still read from
    pub(crate) o_mind: Bound<'py, PyAny>,
    pub(crate) o_und: Bound<'py, PyAny>,
    pub(crate) o_terr: Bound<'py, PyAny>,
    pub(crate) o_inq: Bound<'py, PyAny>,
    pub(crate) md: Bound<'py, PyDict>,
    pub(crate) served: Option<Bound<'py, PyAny>>,
    // read on first use, kept for the tournament (their writers are ported at R2 / R3)
    pub(crate) sides: FxMap<u32, Side>,
    pub(crate) last_win: FxMap<u32, i64>,
    pub(crate) after_sum: FxMap<u32, i64>,
    pub(crate) history: FxMap<u32, Vec<u32>>,
    pub(crate) ig: FxMap<[u64; 3], f64>,
    pub(crate) terr_base: Option<f64>,
    pub(crate) ig0: f64,
    // well-known ids
    pub(crate) t_invitation: u32,
    pub(crate) t_goal: u32,
    pub(crate) t_anti: u32,
    pub(crate) t_co_root: u32,
    pub(crate) r_causes: u32,
    pub(crate) r_co_occurs: u32,
    pub(crate) r_conditions: u32,
    pub(crate) r_conditioned_by: u32,
}





impl<'a, 'py> Tick<'a, 'py> {
    pub(crate) fn read_mol(pool: &mut Pool, ids: &mut Ids, mols: &mut Mols, o: &Bound<'py, PyAny>) -> PyResult<u32> {
        let (id, act, strength) = mol_read(ids, mols, o)?;
        let k = &mols[&id];
        Ok(pool.push(id, act, strength, k.bond, [&k.tags, &k.sites, &k.parts]))
    }

    pub(crate) fn read(ids: &'a mut Ids, rec: &'a Records, reg: &'a Register, mols: &'a mut Mols,
            mind: &Bound<'py, PyAny>) -> PyResult<Self> {
        let p = P::read(&mind.getattr("p")?)?;
        let und = mind.getattr("understanding")?;
        let meta = mind.getattr("meta")?;
        let terr = mind.getattr("territory")?;
        let phases = mind.getattr("phases")?;
        let inq = mind.getattr("inquiry")?;
        let md: Bound<'py, PyDict> = mind.getattr("__dict__")?.downcast_into()?;
        let t: i64 = get(mind, "t")?;
        let boost_until: i64 = get(mind, "boost_until")?;
        let served = if terr.is_none() { None } else {
            let s = terr.getattr("served")?;
            if s.is_none() { None } else { Some(s) }
        };
        let mut pool = Pool::new();
        let mut slot = FxMap::default();
        let pd = Held::of(mind.getattr("pool")?)?;
        for (_, v) in pd.iter() {
            let i = Self::read_mol(&mut pool, ids, mols, &v)?;
            slot.insert(pool.id[i as usize], i);
        }
        let mut exp = vec![];
        for lv in mind.getattr("exp")?.iter()? {
            exp.push(read_exp(&lv?, ids)?);
        }
        let has_meta = meta.is_truthy()?;
        let mut about = FxMap::default();
        if has_meta {
            let ab: Bound<'py, PyDict> = meta.getattr("about")?.downcast_into()?;
            for (k, v) in ab.iter() {
                let a = ids.id(&k.extract::<String>()?);
                let b = ids.id(&v.extract::<String>()?);
                about.insert(a, b);
            }
        }
        let splits = read_splits(&meta, ids)?;
        let has_phases = phases.is_truthy()?;
        let (mut ph, mut phase_of) = (vec![], FxMap::default());
        if has_phases {
            let info: Bound<'py, PyDict> = phases.getattr("info")?.downcast_into()?;
            for (k, v) in info.iter() {
                let pid = ids.id(&k.extract::<String>()?);
                let a = v.call_method1("get", ("anchor",))?;
                let anchor = if a.is_none() { NONE } else { ids.id(&a.extract::<String>()?) };
                let kind = v.call_method1("get", ("kind",))?;
                let anger = !kind.is_none() && kind.extract::<String>()? == "anger";
                let born = if anger { v.get_item("born")?.extract::<i64>()? } else { 0 };
                phase_of.insert(pid, ph.len());
                ph.push((pid, Phase { anchor, anger, born }));
            }
        }
        let mut acted_on = FxSet::default();
        if let Some(a) = und.getattr("__dict__")?.downcast_into::<PyDict>()?.get_item("acted_on")? {
            for x in a.iter()? {
                let (c, o): (String, String) = x?.extract()?;
                acted_on.insert(((ids.id(&c) as u64) << 32) | ids.id(&o) as u64);
            }
        }
        let no_quick_no = und.getattr("__dict__")?.downcast_into::<PyDict>()?.get_item("_no_quick_no")?.map_or(Ok(false), |x| x.is_truthy())?;
        let perceived = strs(&mind.getattr("perceived")?, ids)?;
        let wants_above = match md.get_item("wants_above")? { Some(w) => strs(&w, ids)?, None => vec![] };
        let wk = |ids: &mut Ids, s: &str| ids.id(s);
        Ok(Tick {
            st: Stats::default(),
            capture: false,
            captured: None,
            defense_override: None,
            parts: None,
            terms_on: false,
            terms: vec![],
            terms_scale: 1.0,
            t_invitation: wk(ids, "invitation"),
            t_goal: wk(ids, "goal"),
            t_anti: wk(ids, "anti"),
            t_co_root: wk(ids, "co_root"),
            r_causes: wk(ids, "causes"),
            r_co_occurs: wk(ids, "co_occurs"),
            r_conditions: wk(ids, "conditions"),
            r_conditioned_by: wk(ids, "conditioned_by"),
            ids,
            rec,
            reg,
            mols,
            p,
            pool,
            slot,
            t,
            boost: t < boost_until,
            exp,
            about,
            splits,
            phases: ph,
            phase_of,
            acted_on,
            has_meta,
            has_und: und.is_truthy()?,
            has_phases,
            has_inquiry: inq.is_truthy()?,
            no_quick_no,
            perceived,
            wants_above,
            o_mind: mind.clone(),
            o_und: und,
            o_terr: terr,
            o_inq: inq,
            md,
            served,
            sides: FxMap::default(),
            last_win: FxMap::default(),
            after_sum: FxMap::default(),
            history: FxMap::default(),
            ig: FxMap::default(),
            terr_base: None,
            ig0: info_gain(&PRIOR),
        })
    }

    #[inline]
    pub(crate) fn id(&self, i: u32) -> u32 {
        self.pool.id[i as usize]
    }
    pub(crate) fn ig(&mut self, a: &[f64; 3]) -> f64 {
        let k = [a[0].to_bits(), a[1].to_bits(), a[2].to_bits()];
        if let Some(&v) = self.ig.get(&k) {
            return v;
        }
        let v = info_gain(a);
        self.ig.insert(k, v);
        v
    }
    /// Python dict reads, on first use (py: the stats' slot)
    pub(crate) fn read_lw(&mut self, id: u32) -> PyResult<()> {
        if !self.last_win.contains_key(&id) {
            let x = self.o_mind.getattr("last_win")?.call_method1("get", (self.ids.s(id),))?;
            self.last_win.insert(id, if x.is_none() { -1_000_000_000 } else { x.extract()? });
        }
        Ok(())
    }
    pub(crate) fn waited(&mut self, id: u32) -> PyResult<i64> {
        self.read_lw(id)?;
        Ok(self.t - self.last_win[&id])
    }
    pub(crate) fn forward(&mut self, id: u32) -> PyResult<f64> {
        if !self.after_sum.contains_key(&id) {
            let d = self.o_mind.getattr("after")?.call_method1("get", (self.ids.s(id),))?;
            let mut n = 0i64;
            if !d.is_none() {
                for v in d.call_method0("values")?.iter()? {
                    n += v?.extract::<i64>()?;
                }
            }
            self.after_sum.insert(id, n);
        }
        let s = self.o_mind.getattr("S")?.call_method1("get", (self.ids.s(id), 0.0))?.extract::<f64>()?;
        Ok(s + 1.0 / (1.0 + self.after_sum[&id] as f64))
    }
    pub(crate) fn surprise(&mut self, l: usize, m: u32, b: Bind) -> f64 {
        match b {
            Bind::Partner(p) => {
                let a = self.exp[l].get(&pair(m, p)).copied().unwrap_or(PRIOR);
                self.ig(&a)
            }
            _ => 0.0,
        }
    }
    pub(crate) fn history_of(&mut self, id: u32) -> PyResult<Vec<u32>> {
        if !self.history.contains_key(&id) {
            let d = self.o_mind.getattr("history")?.call_method1("get", (self.ids.s(id),))?;
            let v = if d.is_none() { vec![] } else { strs(&d, self.ids)? };
            self.history.insert(id, v);
        }
        Ok(self.history[&id].clone())
    }
    pub(crate) fn about_pair(&self, a: u32, b: u32) -> bool {
        self.about.get(&a) == Some(&b) || self.about.get(&b) == Some(&a)
    }
    /// und.rel.get(c, {}).items(), as (relation, other, record)
    pub(crate) fn rel_of(&self, c: u32) -> impl Iterator<Item = (u32, u32, [f64; 3])> + '_ {
        self.reg.rels(c)
    }
    pub(crate) fn side(&mut self, x: u32) -> Side {
        if let Some(&s) = self.sides.get(&x) {
            return s;
        }
        let s = self.rec.side(self.ids, &self.splits, x);
        self.sides.insert(x, s);
        s
    }
    pub(crate) fn related(&mut self, c: u32, k: u32) -> bool {
        self.st.related += 1;
        let (cs, ks) = (self.side(c), self.side(k));
        let (pool, slot) = (&self.pool, &self.slot);
        let has_part = |k: u32, c: u32| slot.get(&k).is_some_and(|&i| pool.has_part(i, c));
        let sit = Situation { exp0: &self.exp[0], has_part: &has_part, no_quick_no: self.no_quick_no };
        self.rec.related_sides(&sit, &cs, &ks)
    }
    /// Understanding.funding(c, rel)
    pub(crate) fn funding(&mut self, c: u32, rel: u32) -> PyResult<f64> {
        let cond = rel == self.r_conditions;
        let alt = if cond { self.r_conditioned_by } else { NONE };
        let told = self.p.credulity;
        let mut s = 0.0f64;
        for (r, o, e) in self.reg.rels(c) {
            // (acted_on is read only for the conditions slot, as Python's)
            if (r == rel || r == alt) && !(cond && self.acted_on.contains(&(((c as u64) << 32) | o as u64))) {
                s += e[0] + e[2] + told * e[1];
            }
        }
        Ok(s)
    }
    pub(crate) fn needed_openness(&mut self, c: u32) -> PyResult<f64> {
        let t0 = std::time::Instant::now();
        let rs: Vec<u32> = match &self.served {
            Some(sv) => {
                let e = sv.call_method1("get", (self.ids.s(c),))?;
                if e.is_none() { vec![] } else { strs(&e.get_item(1)?, self.ids)? }
            }
            None => vec![],
        };
        self.st.py[2].0 += 1;
        self.st.py[2].1 += t0.elapsed().as_secs_f64();
        if rs.is_empty() {
            return Ok(0.0);
        }
        let m0 = self.p.sov_m0;
        let mut s = 0.0f64;
        for &r in &rs {
            let f = self.funding(c, r)? / m0;
            s += 1.0 - if f < 1.0 { f } else { 1.0 };
        }
        Ok(s / rs.len() as f64)
    }
    pub(crate) fn level(&mut self, c: u32) -> PyResult<f64> {
        let m0 = self.p.sov_m0;
        let mut s = 0.0f64;
        let rels = ["causes", "caused_by", "co_occurs", "role", "conditions"];
        for r in rels {
            let ri = self.ids.id(r);
            let f = self.funding(c, ri)? / m0;
            s += if f < 1.0 { f } else { 1.0 };
        }
        Ok(s / rels.len() as f64)
    }

    // ---- the territory (Territory.pull, base, strength, held), read from its rows
    pub(crate) fn claims(&self, row: &Bound<'py, PyAny>) -> PyResult<(i64, i64)> {
        let (mut tried, mut took) = (0i64, 0i64);
        for c in row.get_item("claims")?.call_method0("values")?.iter()? {
            let c = c?;
            tried += c.get_item(0)?.extract::<i64>()?;
            took += c.get_item(1)?.extract::<i64>()?;
        }
        Ok((tried, took))
    }
    pub(crate) fn terr_base(&mut self) -> PyResult<f64> {
        if let Some(b) = self.terr_base {
            return Ok(b);
        }
        let (mut tried, mut took) = (0i64, 0i64);
        for row in self.o_terr.getattr("rows")?.call_method0("values")?.iter()? {
            let (a, b) = self.claims(&row?)?;
            tried += a;
            took += b;
        }
        let b = if tried != 0 { took as f64 / tried as f64 } else { 0.5 };
        self.terr_base = Some(b);
        Ok(b)
    }
    pub(crate) fn pull(&mut self, id: u32) -> PyResult<f64> {
        let t0 = std::time::Instant::now();
        let r = self.pull_(id);
        self.st.py[1].0 += 1;
        self.st.py[1].1 += t0.elapsed().as_secs_f64();
        r
    }
    pub(crate) fn pull_(&mut self, id: u32) -> PyResult<f64> {
        let s = self.ids.s(id).to_string();
        let mut it = s.rsplitn(3, ':');
        let r = it.next().unwrap_or("").to_string();
        let kind = it.next().unwrap_or("").to_string();
        let provided = self.o_terr.getattr("provided")?;
        if !provided.is_none() {
            return provided.call_method1("get", ((kind.as_str(), r.as_str()), 0.0))?.extract();
        }
        let row = self.o_terr.getattr("rows")?.call_method1("get", (r.as_str(),))?;
        if row.is_none() {
            return Ok(0.0);
        }
        let k = self.p.kappa;
        let (tried, took) = self.claims(&row)?;
        let other = || -> PyResult<f64> { row.get_item("other")?.extract::<f64>() };
        Ok(match kind.as_str() {
            "unclaimed" | "unknown" => self.p.curiosity * k / (k + other()?),
            "control" => 1.0 + tried as f64 / (tried as f64 + k),
            "contested" => {
                let b = self.terr_base()?;
                let st = if tried != 0 { (took as f64 + k * b) / (tried as f64 + k) } else { 0.0 };
                1.0 + st * k / (k + other()?)
            }
            "lost" => 1.0 + took as f64,
            "relation" => self.o_terr.call_method1("pull", (s.as_str(),))?.extract()?,   // (R4: relation_of reads the meta layer)
            "uniqueness" => k / (k + tried as f64),
            _ => 0.0,
        })
    }
}

// ---------------------------------------------------------------- per level

/// A level's index over its competitors (Mind.level_index), read only once made.
pub(crate) struct Ix {
    pub(crate) by_tag: FxMap<u32, Vec<u32>>,
    pub(crate) by_site: FxMap<u32, Vec<u32>>,
    pub(crate) active: Vec<u32>,
    pub(crate) by_base: FxMap<u32, Vec<u32>>,
    pub(crate) by_kind: FxMap<u32, Vec<u32>>, // by_base regrouped by record key (Params.kind_counts), for the SOV molecules' near lists
    pub(crate) by_part: FxMap<u32, Vec<u32>>,
    pub(crate) pos: Option<FxMap<u32, u32>>, // id -> place in comps (None: an id twice)
    pub(crate) bonds: Vec<u32>,
}

/// What a level writes as it resolves: the edges acting (ix["edge_pairs"]), the tops it has read, candidates' keep marks.
pub(crate) struct LvState {
    pub(crate) edge_pairs: FxMap<u64, Vec<u32>>,
    pub(crate) tops: FxMap<u32, Vec<u32>>,
    pub(crate) mark: Vec<u32>,
    pub(crate) stamp: u32,
    pub(crate) kept: Vec<u32>, // the places marked with this stamp, in marking order
    pub(crate) extra: IdBits,
}

impl LvState {
    pub(crate) fn new(n: usize) -> Self {
        LvState { edge_pairs: FxMap::default(), tops: FxMap::default(), mark: vec![0; n], stamp: 0, kept: vec![], extra: IdBits::default() }
    }
    #[inline]
    pub(crate) fn keep(&mut self, ix: &Ix, id: u32) {
        match ix.pos.as_ref().and_then(|p| p.get(&id)) {
            Some(&k) => {
                if self.mark[k as usize] != self.stamp {
                    self.mark[k as usize] = self.stamp;
                    self.kept.push(k);
                }
            }
            None => {
                self.extra.insert(id);
            }
        }
    }
}

pub(crate) fn by_act_id(m: &Tick, xs: &mut [u32]) {
    xs.sort_by(|&x, &y| cmpf(-m.pool.act[x as usize], -m.pool.act[y as usize]).then_with(|| m.ids.s(m.id(x)).cmp(m.ids.s(m.id(y)))));
}

pub(crate) fn level_index(m: &mut Tick, comps: &[u32]) -> PyResult<Ix> {
    let (mut by_tag, mut by_site): (FxMap<u32, Vec<u32>>, FxMap<u32, Vec<u32>>) = Default::default();
    let (mut by_base, mut by_part): (FxMap<u32, Vec<u32>>, FxMap<u32, Vec<u32>>) = Default::default();
    let mut pos = FxMap::default();
    for (k, &x) in comps.iter().enumerate() {
        for &t in m.pool.tags(x) {
            by_tag.entry(t).or_default().push(x);
        }
        for &s in m.pool.sites(x) {
            by_site.entry(s).or_default().push(x);
        }
        by_base.entry(m.ids.co_or_base(m.id(x))).or_default().push(x);
        for &q in m.pool.parts(x) {
            by_part.entry(q).or_default().push(x);
        }
        pos.insert(m.id(x), k as u32);
    }
    let mut active = vec![];
    if let Some(a) = m.p.a {
        let mut base: Vec<u32> = comps.iter().copied().filter(|&x| {
            let k = m.ids.k(m.id(x));
            !(k.meta || k.sov || k.exp || k.own)
        }).collect();
        by_act_id(m, &mut base);
        active.extend(base.iter().take(a).map(|&x| m.id(x)));
        let mut w: Vec<(u32, i64)> = Vec::with_capacity(base.len());
        for &x in &base {
            w.push((x, m.waited(m.id(x))?));
        }
        w.sort_by(|p, q| q.1.cmp(&p.1).then_with(|| m.ids.s(m.id(p.0)).cmp(m.ids.s(m.id(q.0)))));
        active.extend(w.iter().take(a).map(|&(x, _)| m.id(x)));
    }
    let pos = if pos.len() == comps.len() { Some(pos) } else { None };
    let bonds = comps.iter().copied().filter(|&x| m.pool.bond_of(x).is_some()).collect();
    let mut by_kind: FxMap<u32, Vec<u32>> = FxMap::default();
    if comps.iter().any(|&x| m.ids.k(m.id(x)).sov) {
        for (&b, ms) in by_base.iter() {   // (the lists' order only feeds a set)
            by_kind.entry(m.ids.qk(b)).or_default().extend_from_slice(ms);
        }
    }
    Ok(Ix { by_tag, by_site, active, by_base, by_kind, by_part, pos, bonds })
}

pub(crate) fn top(m: &Tick, ix: &Ix, ls: &mut LvState, t: u32) -> Vec<u32> {
    if let Some(v) = ls.tops.get(&t) {
        return v.clone();
    }
    let mut xs: Vec<u32> = ix.by_tag.get(&t).map(|v| v.iter().copied().filter(|&x| !m.ids.k(m.id(x)).meta).collect()).unwrap_or_default();
    by_act_id(m, &mut xs);
    if let Some(a) = m.p.a {
        if xs.len() > a {
            let cut = m.pool.act[xs[a - 1] as usize];
            xs.retain(|&x| m.pool.act[x as usize] >= cut);
        }
    }
    ls.tops.insert(t, xs.clone());
    xs
}

// ---------------------------------------------------------------- candidates, force, resolve

/// Mind.candidates: the partners m considers, in comps' order.
pub(crate) fn candidates(m: &mut Tick, mi: u32, comps: &[u32], ix: &Ix, ls: &mut LvState) -> PyResult<Vec<u32>> {
    let mid = m.id(mi);
    ls.stamp += 1;
    ls.kept.clear();
    ls.extra.clear();
    for h in m.history_of(mid)? {
        ls.keep(ix, h);
    }
    for &a in &ix.active {
        ls.keep(ix, a);
    }
    if m.has_meta {
        if let Some(&a) = m.about.get(&mid) {
            ls.keep(ix, a);
        }
    }
    if m.ids.k(mid).sov && m.has_und {
        let c = m.ids.sov_concept(mid);
        let cb = m.ids.co_or_base(c);
        let qcb = m.ids.qk(cb);
        let near: Vec<&[u32]> = if m.no_quick_no {
            vec![comps]
        } else {
            let mut v: Vec<&[u32]> = vec![];
            v.extend(ix.by_base.get(&cb).map(|x| x.as_slice()));
            v.extend(m.rec.partners(qcb).iter().filter_map(|p| ix.by_kind.get(p).map(|x| x.as_slice())));
            v.extend(ix.by_part.get(&c).map(|x| x.as_slice()));
            v
        };
        for part in near {
            m.st.near += part.len() as u64;
            for &x in part {
                let xid = m.id(x);
                if !m.ids.k(xid).sov && m.related(c, xid) {
                    ls.keep(ix, xid);
                }
            }
        }
    }
    for &s in m.pool.sites(mi) {
        for &x in ix.by_tag.get(&s).map_or(&[][..], |v| v.as_slice()) {
            ls.keep(ix, m.id(x));
        }
    }
    for &t in m.pool.tags(mi) {
        for &x in ix.by_site.get(&t).map_or(&[][..], |v| v.as_slice()) {
            ls.keep(ix, m.id(x));
        }
    }
    for &x in &ix.bonds {
        let (ta, tb) = m.pool.bond_of(x).unwrap();
        for (have, other) in [(ta, tb), (tb, ta)] {
            if m.pool.has_tag(mi, have) {
                for &y in ix.by_tag.get(&other).map_or(&[][..], |v| v.as_slice()) {
                    ls.keep(ix, m.id(y));
                }
            }
        }
    }
    Ok(match &ix.pos {
        Some(_) => {
            ls.kept.sort_unstable();
            ls.kept.iter().map(|&k| comps[k as usize]).filter(|&x| m.id(x) != mid).collect()
        }
        // an id twice in comps: every competitor kept by id
        None => comps.iter().copied().filter(|&x| m.id(x) != mid && ls.extra.contains(m.id(x))).collect(),
    })
}

pub(crate) fn force(m: &mut Tick, l: usize, a_: u32, b_: u32) -> f64 {
    let (ia, ib) = (m.id(a_), m.id(b_));
    let n = m.p.n * if m.boost { 2.0 } else { 1.0 };
    let mut f = match m.exp[l].get(&pair(ia, ib)).copied() {
        None => n,
        Some(a) => (a[0] - a[2]) / (a[0] + a[1] + a[2]) + n * m.ig(&a) / m.ig0,
    };
    if m.pool.fills(a_, b_) || m.pool.fills(b_, a_) {
        f += m.p.t_;
    }
    if m.has_meta && m.about_pair(ia, ib) {
        f += 0.5 * m.p.t_;
    }
    f
}

/// Python's tuple order of bindings: ("edge", a, c) < ("none",) < ("partner", p)
pub(crate) fn bind_cmp(m: &Tick, a: Bind, b: Bind) -> Ordering {
    let rank = |x: Bind| match x { Bind::Edge(..) => 0, Bind::None => 1, Bind::Partner(_) => 2 };
    match (a, b) {
        (Bind::Edge(a1, c1), Bind::Edge(a2, c2)) => m.ids.s(a1).cmp(m.ids.s(a2)).then_with(|| m.ids.s(c1).cmp(m.ids.s(c2))),
        (Bind::Partner(p1), Bind::Partner(p2)) => m.ids.s(p1).cmp(m.ids.s(p2)),
        _ => rank(a).cmp(&rank(b)),
    }
}

/// Mind.resolve: every candidate binding of m among this level's competitors; the argmax.
pub(crate) fn resolve(m: &mut Tick, mi: u32, comps: &[u32], l: usize, ix: &Ix, ls: &mut LvState) -> PyResult<(Bind, f64)> {
    let mut options: Vec<(f64, Bind)> = vec![(0.0, Bind::None)];
    let mid = m.id(mi);
    if let Some((ta, tb)) = m.pool.bond_of(mi) {
        let (xa, xc) = (top(m, ix, ls, ta), top(m, ix, ls, tb));
        for &a in &xa {
            for &c in &xc {
                let (ai, ci) = (m.id(a), m.id(c));
                if ai != ci && mid != ai && mid != ci {
                    options.push((m.p.w_edge * m.pool.act[a as usize] * m.pool.act[c as usize], Bind::Edge(ai, ci)));
                }
            }
        }
    }
    let km = m.ids.k(mid);
    let m_ask = m.ids.s(mid).starts_with("ask_push:");
    let m_ownq = m.ids.s(mid).starts_with("own:q:");
    let sov_c = if km.sov { m.ids.sov_concept(mid) } else { NONE };
    let inq_c: Option<Option<u32>> = if km.exp && m.has_inquiry {
        // Inquiry.concept(eid) = plans[eid][1] if eid in plans else eid.split(":", 3)[2]
        let pl = m.o_inq.getattr("plans")?.call_method1("get", (m.ids.s(mid),))?;
        let c: Option<String> = if pl.is_none() { Some(m.ids.s(mid).split(':').nth(2).unwrap_or("").to_string()) } else { pl.get_item(1)?.extract()? };
        Some(c.map(|s| m.ids.id(&s)))
    } else {
        None
    };
    let anchor = if km.phase && m.has_phases { Some(m.phase_of.get(&mid).map_or(NONE, |&i| m.phases[i].1.anchor)) } else { None };
    let cs = timed!(m, t_cand, candidates(m, mi, comps, ix, ls)?);
    m.st.cands += cs.len() as u64;
    for p in cs {
        let pid = m.id(p);
        let kp = m.ids.k(pid);
        if kp.meta && !km.meta {
            let loop_site = m.p.meta_binds && m.pool.tags(p).iter().any(|&t| m.ids.s(t).starts_with("loop:") && m.pool.sites(mi).contains(&t));
            if !loop_site {
                continue;
            }
        }
        if km.meta && m.has_meta && m.about.get(&mid) != Some(&pid) {
            continue;
        }
        if (kp.sov && !km.sov) || (kp.phase && !km.phase) {
            continue;
        }
        if km.own || kp.own {
            let p_ask = m.ids.s(pid).starts_with("ask_push:");
            let p_ownq = m.ids.s(pid).starts_with("own:q:");
            let answers = m.p.ask_own_questions
                && ((m_ask && p_ownq && m.pool.fills(mi, p)) || (p_ask && m_ownq && m.pool.fills(p, mi)));
            if !answers {
                continue;
            }
        }
        if kp.exp {
            continue;
        }
        if let Some(c) = inq_c {
            let pc = m.ids.concept(pid);
            if c != if pc == NONE { None } else { Some(pc) } {
                continue;
            }
        }
        if let Some(a) = anchor {
            if a != pid {
                continue;
            }
        }
        if km.sov && m.has_und && (kp.sov || !m.related(sov_c, pid)) {
            continue;
        }
        let mut s = m.pool.act[p as usize] * force(m, l, mi, p);
        if let Some(bs) = ls.edge_pairs.get(&pair(mid, pid)) {
            for &b in bs {
                let bi = *m.slot.get(&b).ok_or_else(|| fail("an edge not in the pool".into()))? as usize;
                s += m.p.w_edge * m.pool.act[bi] * m.pool.strength[bi];
            }
        }
        options.push((s, Bind::Partner(pid)));
    }
    // max(round(o, 9)) and the options at it: round is monotone, so the best is the top score's rounding, and only scores within
    // 1e-8 of the top can round to it (each of those rounded exactly, as Python does)
    let top_raw = options.iter().map(|o| o.0).fold(f64::NEG_INFINITY, f64::max);
    let best = r9(top_raw);
    let mut tied: Vec<(f64, Bind)> = options.into_iter().filter(|o| o.0 >= top_raw - 1e-8 && r9(o.0) == best).collect();
    if tied.len() > 1 {
        let mut keyed = Vec::with_capacity(tied.len());
        for (s, b) in tied.drain(..) {
            let su = -r9(m.surprise(l, mid, b));
            let w = match b { Bind::Partner(p) => -m.waited(p)?, _ => 0 };
            keyed.push((su, w, s, b));
        }
        keyed.sort_by(|a, b| cmpf(a.0, b.0).then_with(|| a.1.cmp(&b.1)).then_with(|| bind_cmp(m, a.3, b.3)));
        tied = keyed.into_iter().map(|x| (x.2, x.3)).collect();
    }
    let (s, b) = tied[0];
    Ok((b, s))
}

// ---------------------------------------------------------------- tension, support

pub(crate) fn tension(m: &mut Tick, mi: u32, b: Bind) -> PyResult<f64> {
    if m.pool.sites(mi).is_empty() {
        return Ok(0.0);
    }
    let id = m.id(mi);
    let k = m.ids.k(id);
    if m.ids.s(id).starts_with("sov:") && m.has_und {
        let cs = m.ids.s(id)[4..].to_string();
        let c = m.ids.id(&cs);
        if let Some(sv) = m.served.clone() {
            let e = sv.call_method1("get", (m.ids.s(c),))?;
            let pay: f64 = if e.is_none() { 0.0 } else { e.get_item(0)?.extract()? };
            let no = m.needed_openness(c)?;
            return Ok(m.p.t_ * no * pay);
        }
        let lv = m.level(c)?;
        let pr: f64 = m.o_und.getattr("progress")?.call_method1("get", (m.ids.s(c), 0.0))?.extract()?;
        return Ok(m.p.t_ * (1.0 - lv + pr));
    }
    if k.own {
        return Ok(m.p.t_ * m.pull(id)?);
    }
    if k.exp {
        return Ok(m.p.t_ * m.pool.act[mi as usize]);
    }
    let filler = match b { Bind::Partner(p) => m.slot.get(&p).copied(), _ => None };
    let unfilled = m.pool.sites(mi).iter().filter(|&&s| filler.is_none_or(|f| !m.pool.has_tag(f, s))).count();
    Ok(m.p.t_ * unfilled as f64)
}

/// an insertion-ordered dict id -> value, as Python's
#[derive(Default, Clone)]
pub(crate) struct ODict {
    pub(crate) keys: Vec<u32>,
    pub(crate) vals: FxMap<u32, f64>,
}
impl ODict {
    pub(crate) fn get(&self, k: u32) -> Option<f64> {
        self.vals.get(&k).copied()
    }
    pub(crate) fn set(&mut self, k: u32, v: f64) {
        if self.vals.insert(k, v).is_none() {
            self.keys.push(k);
        }
    }
    pub(crate) fn add(&mut self, k: u32, v: f64) {
        let x = self.get(k).unwrap_or(0.0);
        self.set(k, x + v);
    }
}

pub(crate) fn offered(m: &Tick) -> IdBits {
    m.perceived.iter().map(|&i| m.ids.co_or_self(i)).collect()
}

/// Mind.support_unsetup: a move not on offer, with open sites (and with Params.setup_for_wants, bringing a want held), lends its
/// activation to every competitor filling one of them.
pub(crate) fn support_unsetup(m: &mut Tick, comps: &[u32], mut out: ODict) -> PyResult<ODict> {
    let off = offered(m);
    let mut waiting: Vec<u32> = comps.iter().copied().filter(|&x| {
        m.pool.has_tag(x, m.t_invitation) && !m.pool.sites(x).is_empty() && !off.contains(m.ids.co_or_self(m.id(x)))
    }).collect();
    if m.p.setup_for_wants && m.has_und {
        let mut held: IdBits = comps.iter().copied().filter(|&x| m.pool.has_tag(x, m.t_goal)).map(|x| m.id(x)).collect();
        held.extend(m.wants_above.iter().copied());
        let mut kept = vec![];
        for x in waiting {
            let c = m.ids.co_or_self(m.id(x));
            let rc = m.r_causes;
            let told = m.p.credulity;
            let serves = m.rel_of(c).any(|(r, o, e)| r == rc && held.contains(o) && e[0] + e[2] + told * e[1] > 0.0);
            if serves {
                kept.push(x);
            }
        }
        waiting = kept;
    }
    for &x in comps {
        let mut n = 0.0f64;
        for &w in &waiting {
            if m.id(w) != m.id(x) && m.pool.fills(x, w) {
                n += m.pool.act[w as usize];
            }
        }
        if n != 0.0 {
            out.add(m.id(x), n);
        }
    }
    Ok(out)
}

/// Mind.support_subwants: a candidate sub-want is supported by each want held that its state causes, and by the situation it
/// co-occurred with (+) or was dropped with (-).
pub(crate) fn support_subwants(m: &mut Tick, comps: &[u32], mut out: ODict) -> PyResult<ODict> {
    if !m.has_und {
        return Ok(out);
    }
    let mut wants: Vec<(u32, f64)> = comps.iter().copied().filter(|&x| m.pool.has_tag(x, m.t_goal)).map(|x| (m.id(x), m.pool.act[x as usize])).collect();
    if m.p.stack_supports {
        let have: IdBits = wants.iter().map(|w| w.0).collect();
        for g in m.wants_above.clone() {
            if !have.contains(g) {
                wants.push((g, 1.0)); // clause(g, tags=("goal",)): activation 1.0
            }
        }
    }
    let (rc, ro) = (m.r_causes, m.r_co_occurs);
    let situation: Vec<(u32, u32, f64)> = comps.iter().map(|&y| {
        let yid = m.id(y);
        let not_y = format!("not:{}", m.ids.s(yid));
        (yid, m.ids.id(&not_y), m.pool.act[y as usize])
    }).collect();
    for &x in comps {
        let xs = m.ids.s(m.id(x)).to_string();
        let Some(f) = xs.strip_prefix("subwant:") else { continue };
        let fi = m.ids.id(f);
        let told = m.p.credulity;
        let rel: FxMap<(u32, u32), [f64; 3]> = m.rel_of(fi).map(|(r, o, e)| ((r, o), e)).collect();
        let ok = |r: u32, o: u32| rel.get(&(r, o)).is_some_and(|e| e[0] + e[2] + told * e[1] > 0.0);
        let mut n = 0.0f64;
        for &(g, act) in &wants {
            if ok(rc, g) {
                n += act;
            }
        }
        if m.p.force_support {   // (each fact perceived now whose force is on the wanted state's location — the Python's)
            let loc = f.rsplit_once('_').map(|(a, _)| a).unwrap_or(f).to_string();
            let (rf, li) = (m.ids.id("forces"), m.ids.id(&loc));
            if let Some(facts) = m.md.get_item("facts")? {
                let fd: Bound<'_, PyDict> = facts.downcast_into()?;
                for (d, y) in fd.iter() {
                    let di = m.ids.id(&d.extract::<String>()?);
                    if m.rel_of(di).any(|(r, o, _)| r == rf && o == li) {
                        n += y.getattr("act")?.extract::<f64>()?;
                    }
                }
            }
        }
        for &(y, not_y, act) in &situation {
            if ok(ro, y) {
                n += 1.0 * act;
            }
            if ok(ro, not_y) {
                n += -act;
            }
        }
        if n != 0.0 {
            out.add(m.id(x), n);
        }
    }
    Ok(out)
}

/// Mind.support_all (support None): sub-wants over unsetup, scaled by w_support x T.
pub(crate) fn support_all(m: &mut Tick, comps: &[u32]) -> PyResult<ODict> {
    let raw = if m.p.own_wants {
        let base = if m.p.setup_support { support_unsetup(m, comps, ODict::default())? } else { ODict::default() };
        support_subwants(m, comps, base)?
    } else if m.p.setup_support {
        support_unsetup(m, comps, ODict::default())?
    } else {
        return Ok(ODict::default());
    };
    let mut out = ODict::default();
    for &k in &raw.keys {
        out.set(k, m.p.w_support * m.p.t_ * raw.vals[&k]);
    }
    Ok(out)
}

/// molecules._COUNTED, ^causes:.*_(closing|widening)_(\d+)$ -> (closing, n)
pub(crate) fn counted(tag: &str) -> Option<(bool, f64)> {
    let body = tag.strip_prefix("causes:")?;
    let j = body.rfind('_')?;
    let digits = &body[j + 1..];
    if digits.is_empty() || !digits.bytes().all(|b| b.is_ascii_digit()) {
        return None;
    }
    let head = &body[..j];
    let closing = if head.ends_with("_closing") { true } else if head.ends_with("_widening") { false } else { return None };
    Some((closing, digits.parse().ok()?))
}

/// re.search(r"(\d{3} \S+_push:\S+)$", base): after the last space a token holding "_push:" not at its ends, three digits before it
pub(crate) fn commit_move(base: &str) -> Option<&str> {
    let sp = base.rfind(' ')?;
    if sp < 3 || !base.as_bytes()[sp - 3..sp].iter().all(|b| b.is_ascii_digit()) {
        return None;
    }
    let tail = &base[sp + 1..];
    let ok = tail.match_indices("_push:").any(|(i, _)| i >= 1 && i + 6 < tail.len());
    if ok { Some(&base[sp - 3..]) } else { None }
}

/// Mind.support: support_all, then (Params.anti_wants) the counted pull, the plan's pull, the forces' defense reading and each held
/// anti-want's push down on what threatens its targets.
/// a competitor's bid at the last level, in terms (the solved setting): its id, act, the binding's score (max(s, 0)), tension,
/// forward (before w_pred), and support's unit parts — support_all's count (before w_support x T), the pulls (before w_support x T),
/// the defense (z x scale, before aversion x w_support x T), the threats (-fund x the anti-want's act, the same) — and the bid
#[derive(Clone)]
pub(crate) struct Terms {
    pub(crate) level: usize,
    pub(crate) id: u32,
    pub(crate) act: f64,
    pub(crate) smax: f64,
    pub(crate) tension: f64,
    pub(crate) forward: f64,
    pub(crate) after: i64,   // (its follow count: forward = S + 1 / (1 + after))
    pub(crate) parts: [f64; 4],
    pub(crate) bid: f64,
}

/// a unit part of a competitor's support recorded (while the parts are kept)
fn part(m: &mut Tick, id: u32, k: usize, v: f64) {
    if let Some(p) = m.parts.as_mut() {
        p.entry(id).or_insert([0.0; 4])[k] += v;
    }
}

pub(crate) fn support(m: &mut Tick, comps: &[u32]) -> PyResult<ODict> {
    let mut out = support_all(m, comps)?;
    if m.parts.is_some() {
        let k = m.p.w_support * m.p.t_;
        let all: Vec<(u32, f64)> = out.keys.iter().map(|&i| (i, out.vals[&i])).collect();
        for (i, v) in all {
            part(m, i, 0, if k != 0.0 { v / k } else { 0.0 });
        }
    }
    if !m.p.anti_wants || !m.has_und {
        return Ok(out);
    }
    let (inv, anti) = (m.t_invitation, m.t_anti);
    let invs: Vec<u32> = comps.iter().copied().filter(|&x| m.pool.has_tag(x, inv)).collect();
    if m.p.counted_pull {
        for &x in &invs {
            let mut units = 0.0f64;
            for &t in m.pool.tags(x) {
                if let Some((closing, n)) = counted(m.ids.s(t)) {
                    units += (if closing { 1.0 } else { -1.0 }) * n / (n + m.p.kappa);
                }
            }
            if units != 0.0 {
                out.add(m.id(x), units * m.p.w_support * m.p.t_);
                let id = m.id(x);
                part(m, id, 1, units);
            }
        }
    }
    if let Some(pull) = m.md.get_item("plan_pull")? {
        if pull.is_truthy()? && m.p.plan_as_pull {
            for &x in &invs {
                let k = m.ids.co_or_base(m.id(x));
                let v = pull.call_method1("get", (m.ids.s(k),))?;
                if v.is_truthy()? {
                    let v: f64 = v.extract()?;
                    out.add(m.id(x), v * m.p.w_support * m.p.t_);
                    let id = m.id(x);
                    part(m, id, 1, v);
                }
            }
        }
    }
    let mut defense = m.md.get_item("anti_defense")?.filter(|d| d.is_truthy().unwrap_or(false));
    if m.defense_override.is_some() {
        if !m.p.defense_still {
            return Err(fail("the solved setting: a defense given without Params.defense_still is not built".into()));
        }
        defense = Some(m.md.as_any().clone());   // (a stand-in: the items below are the override's)
    }
    if let (Some(d), true) = (defense.clone(), m.p.defense_still) {
        let acts: Vec<f64> = comps.iter().copied().filter(|&a| m.pool.has_tag(a, anti)).map(|a| m.pool.act[a as usize]).collect();
        let scale = acts.iter().copied().reduce(|x, y| if y > x { y } else { x }).unwrap_or(1.0);
        m.terms_scale = scale;
        let mut items: Vec<(u32, f64)> = vec![];
        if let Some(ov) = &m.defense_override {
            items = ov.clone();
        } else {
            let dd: Bound<'_, PyDict> = d.downcast_into()?;
            for (k, v) in dd.iter() {
                items.push((m.ids.id(&k.extract::<String>()?), v.extract()?));
            }
        }
        let mut stake_: FxMap<u32, f64> = FxMap::default();
        if m.p.felt_znorm && m.p.felt_stake_raw {   // (the stake part set aside before the z-score, added back after; a commitment's
            if let Some(st) = m.md.get_item("felt_stake")? {   //  is its first step's, as its felt is — the Python's)
                if st.is_truthy()? {
                    let sd_: Bound<'_, PyDict> = st.downcast_into()?;
                    let mut raw_: FxMap<u32, f64> = FxMap::default();
                    for (k, v) in sd_.iter() {
                        raw_.insert(m.ids.id(&k.extract::<String>()?), v.extract()?);
                    }
                    for it in items.iter() {
                        let mut v_ = raw_.get(&it.0).copied();
                        if v_.is_none() {
                            let ks = m.ids.s(it.0).to_string();
                            if ks.starts_with("commit_push:") {
                                if let Some(mv) = commit_move(&ks) {
                                    v_ = raw_.get(&m.ids.id(mv)).copied();
                                }
                            }
                        }
                        if let Some(v_) = v_ {
                            if v_ != 0.0 {
                                stake_.insert(it.0, v_);
                            }
                        }
                    }
                    for it in items.iter_mut() {
                        it.1 -= stake_.get(&it.0).copied().unwrap_or(0.0);
                    }
                }
            }
        }
        if m.p.felt_znorm {
            let nv = items.len() as f64;
            let mut s = 0.0f64;
            for (_, v) in &items {
                s += v;
            }
            let mu = s / nv;
            let mut s2 = 0.0f64;
            for (_, v) in &items {
                s2 += pypow(v - mu, 2.0);
            }
            let sd = pypow(s2 / nv, 0.5);
            for it in items.iter_mut() {
                it.1 = if sd > 1e-9 { (it.1 - mu) / sd } else { 0.0 };
            }
            if !stake_.is_empty() {
                for it in items.iter_mut() {
                    it.1 += stake_.get(&it.0).copied().unwrap_or(0.0);
                }
            }
        }
        let dmap: FxMap<u32, f64> = items.into_iter().collect();
        for &x in &invs {
            if let Some(&dv) = dmap.get(&m.ids.co_or_base(m.id(x))) {
                if dv != 0.0 {
                    out.add(m.id(x), dv * m.p.aversion * scale * m.p.w_support * m.p.t_);
                    let id = m.id(x);
                    part(m, id, 2, dv * scale);
                }
            }
        }
        defense = None;
    }
    let told = m.p.credulity;
    let antis: Vec<u32> = comps.iter().copied().filter(|&a| m.pool.has_tag(a, anti)).collect();
    for a in antis {
        let aact = m.pool.act[a as usize];
        if let Some(d) = &defense {
            for &x in &invs {
                let v = d.call_method1("get", (m.ids.s(m.ids.co_or_base(m.id(x))),))?;
                if v.is_truthy()? {
                    out.add(m.id(x), v.extract::<f64>()? * m.p.aversion * aact * m.p.w_support * m.p.t_);
                }
            }
            continue;
        }
        let (owned, kinds): (IdBits, IdBits) = if m.p.anti_own_targets {
            // Params.anti_own_targets: each anti-want presses for its own targets, or not at all
            let key = m.ids.base(m.id(a));
            let own_ = match m.md.get_item("anti_targets_by")? {
                Some(b) if b.is_truthy()? => {
                    let v = b.call_method1("get", (m.ids.s(key),))?;
                    if v.is_none() { None } else { Some(v) }
                }
                _ => None,
            };
            let Some(own_) = own_ else { continue };
            (strs(&own_.get_item(0)?, m.ids)?.into_iter().collect(), strs(&own_.get_item(1)?, m.ids)?.into_iter().collect())
        } else {
            // (v4: Params.anti_own_targets off, the site's mind — Mind.support's own:) owned = self.anti_targets or ({c for c, o in
            // und.owners.items() if o == r} | {r}), r the anti-want's id less "anti:"; kinds = self.anti_threats or ("prevents",)
            let r = m.ids.s(m.id(a)).strip_prefix("anti:").unwrap_or("").to_string();
            let owned: IdBits = match m.md.get_item("anti_targets")? {
                Some(t) if t.is_truthy()? => strs(&t, m.ids)?.into_iter().collect(),
                _ => {
                    let mut v: Vec<u32> = vec![];
                    for (c, o) in m.o_und.getattr("owners")?.downcast_into::<PyDict>()?.iter() {
                        if o.extract::<String>().map_or(false, |o| o == r) {
                            v.push(m.ids.id(&c.extract::<String>()?));
                        }
                    }
                    v.push(m.ids.id(&r));
                    v.into_iter().collect()
                }
            };
            let kinds: IdBits = match m.md.get_item("anti_threats")? {
                Some(t) if t.is_truthy()? => strs(&t, m.ids)?.into_iter().collect(),
                _ => vec![m.ids.id("prevents")].into_iter().collect(),
            };
            (owned, kinds)
        };
        for &x in &invs {
            let xid = m.id(x);
            let mut rel: Rels = m.rel_of(m.ids.co_or_base(xid)).collect();
            if m.p.anti_reads_half && m.ids.s(xid).contains('|') {   // ({**rel, **und.rel[x.id]}: the concept's keys, the half's values
                let half: Rels = m.rel_of(xid).collect();              //  over them, then the half's own — the Python's)
                if !half.is_empty() {
                    let mut at: FxMap<(u32, u32), usize> = rel.iter().enumerate().map(|(i, x)| ((x.0, x.1), i)).collect();
                    for &(r, o, e) in &half {
                        match at.get(&(r, o)) {
                            Some(&i) => rel[i].2 = e,
                            None => {
                                at.insert((r, o), rel.len());
                                rel.push((r, o, e));
                            }
                        }
                    }
                }
            }
            if m.p.commit_by_territory && m.ids.s(xid).starts_with("commit_push:") {
                let b = m.ids.s(m.ids.base(xid)).to_string();
                if let Some(mv) = commit_move(&b) {
                    let mv = m.ids.id(mv);
                    // {**und.rel.get(move, {}), **rel}: the move's keys first, rel's values over them, then rel's own
                    let mut merged: Rels = m.rel_of(mv).collect();
                    let mut at: FxMap<(u32, u32), usize> = merged.iter().enumerate().map(|(i, x)| ((x.0, x.1), i)).collect();
                    for &(r, o, e) in &rel {
                        match at.get(&(r, o)) {
                            Some(&i) => merged[i].2 = e,
                            None => {
                                at.insert((r, o), merged.len());
                                merged.push((r, o, e));
                            }
                        }
                    }
                    rel = merged;
                }
            }
            let mut fund: Option<f64> = None;
            let mut hit = false;
            for &(r, o, e) in &rel {
                if kinds.contains(r) && owned.contains(o) {
                    let v = e[0] + e[2] + told * e[1];
                    hit |= v > 0.0;
                    fund = Some(match fund { None => v, Some(b) => if v > b { v } else { b } });
                }
            }
            if hit {
                let f = if m.p.threat_funding { fund.unwrap() } else { 1.0 };
                out.add(xid, -(f * m.p.aversion * aact * m.p.w_support * m.p.t_));
                part(m, xid, 3, -(f * aact));
            }
        }
    }
    Ok(out)
}

/// Mind.anti_threatened (where the forces' defense reading stands): the pushes it says lose more than waiting.
pub(crate) fn anti_threatened(m: &mut Tick, comps: &[u32]) -> PyResult<IdBits> {
    let mut out = IdBits::default();
    if !m.p.anti_wants || !m.has_und {
        return Ok(out);
    }
    if !comps.iter().any(|&a| m.pool.has_tag(a, m.t_anti)) {
        return Ok(out);
    }
    if let Some(ov) = m.defense_override.clone() {   // (the solved setting's variant: its defense)
        let dmap: FxMap<u32, f64> = ov.into_iter().collect();
        for &x in comps {
            if m.pool.has_tag(x, m.t_invitation) && dmap.get(&m.ids.co_or_base(m.id(x))).is_some_and(|&v| v < 0.0) {
                out.insert(m.id(x));
            }
        }
        return Ok(out);
    }
    let Some(d) = m.md.get_item("anti_defense")?.filter(|d| d.is_truthy().unwrap_or(false)) else {
        // no defense reading: each held anti-want threatens the pushes the register links, by a threatening relation (anti_threats, or
        // "prevents"), to what it owns or fears (anti_targets, or the concepts its region owns and the region), funded above 0
        let told = m.p.credulity;
        let antis: Vec<u32> = comps.iter().copied().filter(|&a| m.pool.has_tag(a, m.t_anti)).collect();
        let kinds: IdBits = match m.md.get_item("anti_threats")?.filter(|k| k.is_truthy().unwrap_or(false)) {
            Some(k) => strs(&k, m.ids)?.into_iter().collect(),
            None => [m.ids.id("prevents")].into_iter().collect(),
        };
        let targets = m.md.get_item("anti_targets")?.filter(|t| t.is_truthy().unwrap_or(false));
        for a in antis {
            let owned: IdBits = match &targets {
                Some(t) => strs(t, m.ids)?.into_iter().collect(),
                None => {
                    let r = m.ids.s(m.id(a)).strip_prefix("anti:").unwrap_or("").to_string();
                    let mut o: IdBits = IdBits::default();
                    for (c, w) in m.o_und.getattr("owners")?.downcast_into::<PyDict>()?.iter() {
                        if w.extract::<String>().is_ok_and(|w| w == r) {
                            o.insert(m.ids.id(&c.extract::<String>()?));
                        }
                    }
                    o.insert(m.ids.id(&r));
                    o
                }
            };
            for &x in comps {
                if !m.pool.has_tag(x, m.t_invitation) {
                    continue;
                }
                let c = m.ids.co_or_base(m.id(x));
                if m.rel_of(c).any(|(k, o, e)| kinds.contains(k) && owned.contains(o) && e[0] + e[2] + told * e[1] > 0.0) {
                    out.insert(m.id(x));
                }
            }
        }
        return Ok(out);
    };
    for &x in comps {
        if m.pool.has_tag(x, m.t_invitation) {
            let v = d.call_method1("get", (m.ids.s(m.ids.co_or_base(m.id(x))),))?;
            let v: f64 = if v.is_truthy()? { v.extract()? } else { 0.0 };
            if v < 0.0 {
                out.insert(m.id(x));
            }
        }
    }
    Ok(out)
}

// ---------------------------------------------------------------- the tournament

pub(crate) struct Level {
    pub(crate) res: Vec<(u32, Bind)>,
    pub(crate) res_at: FxMap<u32, usize>,
    pub(crate) edges: Vec<(u32, (u32, u32))>,
    pub(crate) bids: ODict,
    pub(crate) scores: ODict,
    pub(crate) winners: Vec<u32>,
    pub(crate) flood: usize,
}

pub(crate) const OPERATES: [&str; 6] = ["stuck", "looping", "bored", "conflated", "distinction", "same"];

/// Mind.levels_of: the tournament's levels over the competitors.
pub(crate) fn levels_of(m: &mut Tick, mut comps: Vec<u32>) -> PyResult<Vec<Level>> {
    let mut levels = vec![];
    let off = offered(m);
    let mut waiting: Vec<u32> = if m.p.setup_support {
        comps.iter().copied().filter(|&x| m.pool.has_tag(x, m.t_invitation) && !off.contains(m.ids.co_or_self(m.id(x)))).collect()
    } else {
        vec![]
    };
    if m.p.co_root_wants {
        waiting.extend(comps.iter().copied().filter(|&x| m.pool.has_tag(x, m.t_co_root)));
    }
    if m.p.anti_held_levels {   // (an anti-want held stays among the competitors at every level, taking no slot — the Python's)
        let have: IdBits = waiting.iter().map(|&x| m.id(x)).collect();
        let more: Vec<u32> = comps.iter().copied().filter(|&x| m.pool.has_tag(x, m.t_anti) && !have.contains(m.id(x))).collect();
        waiting.extend(more);
    }
    let waiting_ids: IdBits = waiting.iter().map(|&x| m.id(x)).collect();
    // Phases.primaries: the live phases but anger's copies (beyond its first-formed)
    let primary: IdBits = if m.has_phases {
        let live: Vec<usize> = (0..m.phases.len()).filter(|&i| m.slot.contains_key(&m.phases[i].0)).collect();
        let mut angers: Vec<(i64, &str, u32)> = live.iter().filter(|&&i| m.phases[i].1.anger)
            .map(|&i| (m.phases[i].1.born, m.ids.s(m.phases[i].0), m.phases[i].0)).collect();
        angers.sort();
        let copies: IdBits = angers.iter().skip(1).map(|x| x.2).collect();
        live.iter().map(|&i| m.phases[i].0).filter(|&p| !copies.contains(p)).collect()
    } else {
        IdBits::default()
    };
    for (l, &k) in m.p.slots.clone().iter().enumerate() {
        let mut lv = Level { res: vec![], res_at: FxMap::default(), edges: vec![], bids: ODict::default(), scores: ODict::default(),
                             winners: vec![], flood: 0 };
        let ix = timed!(m, t_index, level_index(m, &comps)?);
        let mut ls = LvState::new(comps.len());
        for &mi in &comps {
            let (b, s) = timed!(m, t_resolve, resolve(m, mi, &comps, l, &ix, &mut ls)?);
            let id = m.id(mi);
            match lv.res_at.get(&id) {
                Some(&i) => lv.res[i].1 = b,
                None => {
                    lv.res_at.insert(id, lv.res.len());
                    lv.res.push((id, b));
                }
            }
            lv.scores.set(id, s);
            if let Bind::Edge(a, c) = b {
                match lv.edges.iter().position(|e| e.0 == id) {
                    Some(i) => lv.edges[i].1 = (a, c),
                    None => lv.edges.push((id, (a, c))),
                }
                ls.edge_pairs.entry(pair(a, c)).or_default().push(id);
            }
        }
        let unbind = |lv: &mut Level, i: u32| {
            if let Some(&r) = lv.res_at.get(&i) {
                if matches!(lv.res[r].1, Bind::Partner(_)) {
                    lv.res[r].1 = Bind::None;
                    lv.scores.set(i, 0.0);
                }
            }
        };
        if l == 0 && m.p.anti_unbinds {
            for i in anti_threatened(m, &comps)?.iter() {
                unbind(&mut lv, i);
            }
        }
        if l == 0 && m.p.loop_unbinds {
            // Python: looped = {i.split("|")[0] for i in pool if i.startswith("meta:looping:")}
            let looped: IdBits = m.pool.id.iter().filter(|&&i| m.ids.s(i).starts_with("meta:looping:")).map(|&i| m.ids.base(i)).collect();
            for &mi in &comps {
                let id = m.id(mi);
                let base = m.ids.base(id);
                let lk = m.ids.get(&format!("meta:looping:{}", m.ids.s(base)));
                if looped.contains(base) || lk.is_some_and(|x| m.slot.contains_key(&x)) {
                    unbind(&mut lv, id);
                }
            }
        }
        if m.terms_on {
            m.parts = Some(FxMap::default());   // (each level's own: the last level's are the ones kept)
        }
        let sup = timed!(m, t_support, support(m, &comps)?);
        if l == 0 && m.capture && m.captured.is_none() {
            m.captured = Some(sup.clone());
        }
        let tb = std::time::Instant::now();
        for &mi in &comps {
            let id = m.id(mi);
            let b = lv.res[lv.res_at[&id]].1;
            if matches!(b, Bind::Edge(..)) || waiting_ids.contains(id) {
                continue;
            }
            let s = lv.scores.get(id).unwrap();
            let smax = if s >= 0.0 { s } else { 0.0 }; // max(s, 0.0): the first of equals
            let (tn, fw) = (tension(m, mi, b)?, m.forward(id)?);
            let bid = m.pool.act[mi as usize] * (1.0 + smax) + tn + m.p.w_pred * fw + sup.get(id).unwrap_or(0.0);
            lv.bids.set(id, bid);
            if m.terms_on {   // (the solved setting: every level's terms)
                let parts = m.parts.as_ref().and_then(|p| p.get(&id)).copied().unwrap_or([0.0; 4]);
                let after = m.after_sum.get(&id).copied().unwrap_or(0);
                m.terms.push(Terms { level: l, id, act: m.pool.act[mi as usize], smax, tension: tn, forward: fw, after, parts, bid });
            }
        }
        m.st.t_bids += tb.elapsed().as_secs_f64();
        let to = std::time::Instant::now();
        // order: (-round(bid, 9), -round(surprise, 9), -waited, id)
        let mut key: FxMap<u32, (f64, f64, i64)> = FxMap::default();
        for &i in &lv.bids.keys.clone() {
            let b = lv.res[lv.res_at[&i]].1;
            key.insert(i, (-r9(lv.bids.vals[&i]), -r9(m.surprise(l, i, b)), -m.waited(i)?));
        }
        let order = |m: &Tick, mut v: Vec<u32>| -> Vec<u32> {
            v.sort_by(|a, b| {
                let (x, y) = (key[a], key[b]);
                cmpf(x.0, y.0).then_with(|| cmpf(x.1, y.1)).then_with(|| x.2.cmp(&y.2)).then_with(|| m.ids.s(*a).cmp(m.ids.s(*b)))
            });
            v
        };
        let cut = |mut v: Vec<u32>, n: usize| { v.truncate(n); v };
        let ids_ = lv.bids.keys.clone();
        let pushes: IdBits = ids_.iter().copied().filter(|&i| {
            let s = m.ids.s(i);
            m.slot.get(&i).is_some_and(|&x| m.pool.has_tag(x, m.t_invitation)) && !s.starts_with("commit_push") && !s.starts_with("ask_push")
        }).collect();
        let kd = |i: u32| m.ids.k(i);
        let base = ids_.iter().copied().filter(|&i| {
            let q = kd(i);
            !q.meta && !q.sov && !primary.contains(i) && !q.exp && !q.own && !pushes.contains(i)
        }).collect();
        let base = cut(order(m, base), k);
        lv.flood = base.iter().filter(|&&i| kd(i).phase).count();
        let operable = |i: u32| m.has_inquiry && OPERATES.contains(&m.ids.s(i).split(':').nth(1).unwrap_or(""));
        let mut metas = order(m, ids_.iter().copied().filter(|&i| kd(i).meta && operable(i)).collect());
        metas.extend(order(m, ids_.iter().copied().filter(|&i| kd(i).meta && !operable(i)).collect()));
        let mut winners = base;
        winners.extend(cut(metas, m.p.meta_slots[l]));
        winners.extend(cut(order(m, ids_.iter().copied().filter(|&i| kd(i).sov).collect()), m.p.sov_slots[l]));
        if !primary.is_empty() {
            winners.extend(cut(order(m, ids_.iter().copied().filter(|&i| primary.contains(i)).collect()), m.p.phase_slots[l]));
        }
        if m.has_inquiry {
            winners.extend(cut(order(m, ids_.iter().copied().filter(|&i| kd(i).exp).collect()), m.p.exp_slots[l]));
        }
        winners.extend(cut(order(m, ids_.iter().copied().filter(|&i| kd(i).own).collect()), m.p.own_slots[l]));
        if !pushes.is_empty() {
            winners.extend(cut(order(m, pushes.iter().collect()), m.p.push_slots[l]));
        }
        let wset: IdBits = winners.iter().copied().collect();
        let mut next = Vec::with_capacity(winners.len() + waiting.len());
        for &i in &winners {
            next.push(*m.slot.get(&i).ok_or_else(|| fail("a winner not in the pool".into()))?);
        }
        next.extend(waiting.iter().copied().filter(|&x| !wset.contains(m.id(x))));
        next.sort_by(|&a, &b| m.pool.bond_of(a).is_none().cmp(&m.pool.bond_of(b).is_none()).then_with(|| m.ids.s(m.id(a)).cmp(m.ids.s(m.id(b)))));
        lv.winners = winners;
        m.st.t_order += to.elapsed().as_secs_f64();
        comps = next;
        levels.push(lv);
    }
    Ok(levels)
}

