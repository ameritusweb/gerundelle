//! The register's felt valuation of a leaf's reading, as SovAgent.defense_now reads one move's predicted effects against waiting
//! (E:/vscode/analogy/molecules/sov_agent.py defense_now; negamax engine.felt), ported for the binding tournament's corpus reader
//! (2026-12-05, the user: "start the felt valuation port to Rust now"). A pure addition: the Python stays the reference (bt_core
//! BT_FELT=0), check_felt.py compares value and parts on corpus positions.
//!
//! Per position (FeltCtx, built by bt_core.felt_ctx from the agent and its world): the world's objects (owner_of: the longest object an
//! effect starts with), the territory's rows (holder, held states, the region's weight as region_weigher gives it), the world's reading
//! now (contested_losses' now_state), where the pieces stand (unify_stake), the gain effects, and the switches the sum depends on.
//! Per move: the effects (engine.effects_of(shown) | outside_shown) -> (loses, regains, lost parts, back parts).
#![allow(dead_code)]
use std::collections::{HashMap, HashSet};

#[cfg(feature = "python")]
use pyo3::prelude::*;

const HOLDER_NONE: u8 = 0;
const HOLDER_MINE: u8 = 1;
const HOLDER_LOST: u8 = 2;
const HOLDER_CONTESTED: u8 = 3;
const HOLDER_UNKNOWN: u8 = 4;
const HOLDER_NOBODY: u8 = 5;

const STRATEGIC: [&str; 6] = ["center_", "kingzone_", "dev_", "castling", "promo_", "pawns_"];

pub struct Flags {
    pub held_state_no_loss: bool,
    pub held_contested_no_loss: bool,
    pub contested_losses: bool,
    pub defense_gains: bool,
    pub world_gain_regions: bool,
    pub new_region_gains: bool,
    pub stake_once: bool,
    pub held_level_read: bool,
    pub tempo_now_lost: bool,
    pub endangered_now_lost: bool,
    pub traded_now_lost: bool,
    pub win_plans_read: bool,
    pub ratio_plans_read: bool,
    pub mate_plans_gain: bool,
    pub cl_via: bool,          // contested_loss_regions: _ContestedLoss.via
    pub cl_own: Option<String>, // _ContestedLoss.own ("white_" / "black_"), None where not set
}

struct Row {
    holder: u8,
    held: HashSet<String>,
    weight: f64,
}

pub struct FeltCtx {
    objs: HashSet<String>,
    rows: HashMap<String, Row>,
    weights: HashMap<String, f64>, // (regions outside the rows too: region_weigher on them)
    now: HashMap<String, String>,  // the world's reading now: region -> doing ("None" where none)
    at: HashMap<i32, String>,      // square -> piece id (unify_stake)
    gain_effects: HashSet<String>,
    stalemate: String,
    repetition: String,
    flags: Flags,
}

impl FeltCtx {
    fn owner(&self, e: &str) -> String {
        // the longest object e starts with (plus "_"), else e's stem
        let bytes = e.as_bytes();
        let mut i = bytes.len();
        while i > 0 {
            i -= 1;
            if bytes[i] == b'_' {
                let cand = &e[..i];
                if self.objs.contains(cand) {
                    return cand.to_string();
                }
            }
        }
        match e.rfind('_') {
            Some(k) => e[..k].to_string(),
            None => e.to_string(),
        }
    }

    fn weigh(&self, r: &str) -> f64 {
        if let Some(row) = self.rows.get(r) {
            return row.weight;
        }
        *self.weights.get(r).unwrap_or(&1.0)
    }

    fn holder(&self, r: &str) -> u8 {
        self.rows.get(r).map_or(HOLDER_NONE, |x| x.holder)
    }

    fn in_held(&self, r: &str, e: &str) -> bool {
        self.rows.get(r).map_or(false, |x| x.held.contains(e))
    }

    fn strategic_level(obj: &str, doing: &str) -> (bool, bool) {
        if obj.starts_with("pawns_") {
            return (matches!(doing, "chained" | "passed" | "plain" | "backward"), doing == "backward");
        }
        if obj.starts_with("promo_") {
            return (doing == "reached", false);
        }
        if obj.starts_with("center_") {
            return (doing != "theirs", doing == "even");
        }
        if obj.starts_with("kingzone_") {
            return (doing != "exposed", doing == "guarded");
        }
        if obj.starts_with("dev_") {
            return (doing == "developed", false);
        }
        (doing != "lost", doing == "rights")
    }

    fn is_strategic(e: &str) -> bool {
        STRATEGIC.iter().any(|p| e.starts_with(p))
    }

    fn split_last(e: &str) -> (&str, &str) {
        match e.rfind('_') {
            Some(k) => (&e[..k], &e[k + 1..]),
            None => (e, ""),
        }
    }

    fn bearing_doing(e: &str) -> Option<&str> {
        e.rfind("_bearing_").map(|k| &e[k + "_bearing_".len()..])
    }

    /// plansworld.PlansWorld.is_contested_state
    fn is_contested_state(&self, e: &str) -> bool {
        let f = &self.flags;
        if e.starts_with("plan_") {
            if f.tempo_now_lost && e.starts_with("plan_tempo_") {
                return false;
            }
            return e.ends_with("_stoppable");
        }
        if e.starts_with("cover_") {
            return e.ends_with("_covered");
        }
        if let Some(d) = Self::bearing_doing(e) {
            if f.endangered_now_lost && d == "endangered" {
                return false;
            }
            if f.traded_now_lost && d == "traded" {
                return false;
            }
            return matches!(d, "traded" | "trading" | "pinned" | "xrayed" | "endangered" | "checked");
        }
        if Self::is_strategic(e) {
            let (obj, doing) = Self::split_last(e);
            return Self::strategic_level(obj, doing).1;
        }
        false
    }

    /// plansworld.PlansWorld.is_held_state
    fn is_held_state(&self, e: &str) -> bool {
        if !self.flags.held_level_read {
            return false;
        }
        if e.starts_with("plan_") {
            return e.ends_with("_none");
        }
        if let Some(d) = Self::bearing_doing(e) {
            return matches!(d, "free" | "pressed");
        }
        if Self::is_strategic(e) {
            let (obj, doing) = Self::split_last(e);
            let (h, c) = Self::strategic_level(obj, doing);
            return h && !c;
        }
        false
    }

    /// plansworld.PlansWorld.is_gain_effect
    fn is_gain_effect(&self, e: &str) -> bool {
        let f = &self.flags;
        self.gain_effects.contains(e)
            || (f.win_plans_read && e.starts_with("plan_stopwin_") && e.ends_with("_none"))
            || (f.ratio_plans_read && e.starts_with("plan_stopratio_") && e.ends_with("_none"))
            || (f.mate_plans_gain && e.starts_with("plan_stopmate_") && e.ends_with("_none"))
    }

    /// plansworld.PlansWorld.is_gain (Params.new_region_gains)
    fn is_gain(e: &str) -> bool {
        e.starts_with("plan_stop") && e.ends_with("_none")
    }

    /// _ContestedLoss.__contains__
    fn contested_loss_region(&self, r: &str) -> bool {
        let f = &self.flags;
        r == self.stalemate
            || r == self.repetition
            || (f.cl_via && (r.starts_with("plan_via_") || r.starts_with("plan_piece_")))
            || f.cl_own.as_ref().map_or(false, |own| r.starts_with(own.as_str()) && r.ends_with("_bearing"))
    }

    /// plansworld.PlansWorld.unify_stake (stake_once)
    fn unify<'a>(&self, es: &[&'a str]) -> Vec<&'a str> {
        if !self.flags.stake_once {
            return es.to_vec();
        }
        let lost: HashSet<&str> = es
            .iter()
            .filter_map(|e| {
                e.find("_bearing_").and_then(|k| {
                    let d = &e[k + "_bearing_".len()..];
                    if matches!(d, "hanging" | "forkable" | "trapped" | "endangered") {
                        Some(&e[..k])
                    } else {
                        None
                    }
                })
            })
            .collect();
        if lost.is_empty() {
            return es.to_vec();
        }
        es.iter()
            .copied()
            .filter(|e| {
                let parts: Vec<&str> = e.split('_').collect();
                if e.starts_with("plan_") && parts.len() >= 3 && matches!(parts[1], "piece" | "pin" | "discover" | "via") {
                    if let Some(sq) = square_of(parts[2]) {
                        if let Some(id) = self.at.get(&sq) {
                            if lost.contains(id.as_str()) {
                                return false;
                            }
                        }
                    }
                }
                true
            })
            .collect()
    }

    /// defense_now's lose(es): the held regions the effects take out of their held states (held_state_no_loss), not merely contested
    /// (held_contested_no_loss), plus the contested regions taken to a state never held in (contested_losses); after unify_stake
    fn lose(&self, es: &[&str]) -> f64 {
        let f = &self.flags;
        let es = self.unify(es);
        let mut regions: HashSet<String> = HashSet::new();
        for e in es.iter() {
            if f.held_contested_no_loss && self.is_contested_state(e) {
                continue;
            }
            let r = self.owner(e);
            if self.holder(&r) != HOLDER_MINE {
                continue;
            }
            if f.held_state_no_loss && self.in_held(&r, e) {
                continue;
            }
            regions.insert(r);
        }
        let mut total: f64 = regions.iter().map(|r| self.weigh(r)).sum();
        if f.contested_losses {
            let mut more: HashSet<String> = HashSet::new();
            for e in es.iter() {
                let r = self.owner(e);
                if self.holder(&r) != HOLDER_CONTESTED {
                    continue;
                }
                if !self.contested_loss_region(&r) {
                    continue;
                }
                if self.in_held(&r, e) {
                    continue;
                }
                if self.is_held_state(e) {
                    continue;
                }
                if f.held_state_no_loss {
                    let now = format!("{}_{}", r, self.now.get(&r).map_or("None", |s| s.as_str()));
                    if *e == now {
                        continue;
                    }
                }
                more.insert(r);
            }
            total += more.iter().map(|r| self.weigh(r)).sum::<f64>();
        }
        total
    }

    /// defense_now's regain(es): lost or contested regions brought back to a held state (defense_gains), regions the world declares the
    /// mind's to gain (world_gain_regions), and, with new_region_gains, a gain state in a region not held
    fn regain(&self, es: &[&str]) -> f64 {
        let f = &self.flags;
        let mut total = 0.0;
        if f.defense_gains {
            let mut regions: HashSet<String> = HashSet::new();
            for e in es.iter() {
                let r = self.owner(e);
                let h = self.holder(&r);
                if (h == HOLDER_LOST || h == HOLDER_CONTESTED) && (self.in_held(&r, e) || self.is_held_state(e)) {
                    regions.insert(r);
                }
            }
            total += regions.iter().map(|r| self.weigh(r)).sum::<f64>();
        }
        if f.world_gain_regions {
            let set: HashSet<&str> = es.iter().copied().collect();
            for e in set {
                if self.is_gain_effect(e) {
                    let r = self.owner(e);
                    let h = self.holder(&r);
                    if h == HOLDER_NOBODY || h == HOLDER_NONE || h == HOLDER_UNKNOWN {
                        total += self.weigh(&r);
                    }
                }
            }
        }
        if f.new_region_gains {
            let mut regions: HashSet<String> = HashSet::new();
            for e in es.iter() {
                if Self::is_gain(e) {
                    let r = self.owner(e);
                    if self.holder(&r) != HOLDER_MINE {
                        regions.insert(r);
                    }
                }
            }
            total += regions.iter().map(|r| self.weigh(r)).sum::<f64>();
        }
        total
    }

    /// one move's felt reading: (loses, regains, lost parts (effect, value), back parts (effect, value)), as defense_now's parts_
    pub fn felt(&self, effects: &[String]) -> (f64, f64, Vec<(String, f64)>, Vec<(String, f64)>) {
        let es: Vec<&str> = effects.iter().map(|s| s.as_str()).collect();
        let l = self.lose(&es);
        let g = self.regain(&es);
        let mut lost = Vec::new();
        let mut back = Vec::new();
        for e in es.iter() {
            let one = [*e];
            let v = self.lose(&one);
            if v != 0.0 {
                lost.push((e.to_string(), v));
            }
            let v = self.regain(&one);
            if v != 0.0 {
                back.push((e.to_string(), v));
            }
        }
        (l, g, lost, back)
    }

    pub fn owner_of(&self, e: &str) -> String {
        self.owner(e)
    }

    pub fn holder_of(&self, r: &str) -> u8 {
        self.holder(r)
    }
}

fn square_of(name: &str) -> Option<i32> {
    let b = name.as_bytes();
    if b.len() != 2 || !(b'a'..=b'h').contains(&b[0]) || !(b'1'..=b'8').contains(&b[1]) {
        return None;
    }
    Some((b[0] - b'a') as i32 + 8 * (b[1] - b'1') as i32)
}

#[allow(clippy::too_many_arguments)]
pub fn build(
    objs: Vec<String>,
    rows: Vec<(String, u8, Vec<String>, f64)>,
    weights: Vec<(String, f64)>,
    now: Vec<(String, String)>,
    at: Vec<(i32, String)>,
    gain_effects: Vec<String>,
    stalemate: String,
    repetition: String,
    flags: Vec<bool>,
    cl_own: Option<String>,
) -> FeltCtx {
    let f = |i: usize| flags.get(i).copied().unwrap_or(false);
    FeltCtx {
        objs: objs.into_iter().collect(),
        rows: rows
            .into_iter()
            .map(|(r, h, held, w)| (r, Row { holder: h, held: held.into_iter().collect(), weight: w }))
            .collect(),
        weights: weights.into_iter().collect(),
        now: now.into_iter().collect(),
        at: at.into_iter().collect(),
        gain_effects: gain_effects.into_iter().collect(),
        stalemate,
        repetition,
        flags: Flags {
            held_state_no_loss: f(0),
            held_contested_no_loss: f(1),
            contested_losses: f(2),
            defense_gains: f(3),
            world_gain_regions: f(4),
            new_region_gains: f(5),
            stake_once: f(6),
            held_level_read: f(7),
            tempo_now_lost: f(8),
            endangered_now_lost: f(9),
            traded_now_lost: f(10),
            win_plans_read: f(11),
            ratio_plans_read: f(12),
            mate_plans_gain: f(13),
            cl_via: f(14),
            cl_own,
        },
    }
}

/// The felt valuation for one position, called per move (bt_core.leaves_fast with BT_FELT=1).
#[cfg(feature = "python")]
#[pyclass]
pub struct Felt {
    ctx: FeltCtx,
}

#[cfg(feature = "python")]
#[pymethods]
impl Felt {
    #[new]
    #[allow(clippy::too_many_arguments)]
    fn new(
        objs: Vec<String>,
        rows: Vec<(String, u8, Vec<String>, f64)>,
        weights: Vec<(String, f64)>,
        now: Vec<(String, String)>,
        at: Vec<(i32, String)>,
        gain_effects: Vec<String>,
        stalemate: String,
        repetition: String,
        flags: Vec<bool>,
        cl_own: Option<String>,
    ) -> Self {
        Felt { ctx: build(objs, rows, weights, now, at, gain_effects, stalemate, repetition, flags, cl_own) }
    }

    /// (loses, regains, [(effect, value)] lost, [(effect, value)] back)
    fn felt(&self, effects: Vec<String>) -> (f64, f64, Vec<(String, f64)>, Vec<(String, f64)>) {
        self.ctx.felt(&effects)
    }

    fn owner_of(&self, effect: &str) -> String {
        self.ctx.owner_of(effect)
    }

    fn holder_of(&self, region: &str) -> u8 {
        self.ctx.holder_of(region)
    }
}
