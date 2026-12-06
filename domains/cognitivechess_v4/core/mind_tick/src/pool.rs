//! The pool as arrays (structure of arrays): one slot per molecule, its tags / sites / parts as CSR lists — each list in Python's
//! iteration order (sums over a molecule's tags follow it) beside a sorted copy for membership.

use crate::ids::NONE;

#[derive(Default)]
pub struct Pool {
    pub id: Vec<u32>,
    pub act: Vec<f64>,
    pub strength: Vec<f64>,
    pub bond: Vec<(u32, u32)>, // (NONE, NONE): no bond
    tag_off: Vec<u32>,
    tags: Vec<u32>,
    tags_sorted: Vec<u32>,
    site_off: Vec<u32>,
    sites: Vec<u32>,
    part_off: Vec<u32>,
    parts: Vec<u32>,
    parts_sorted: Vec<u32>,
}

impl Pool {
    pub fn new() -> Self {
        Pool { tag_off: vec![0], site_off: vec![0], part_off: vec![0], ..Default::default() }
    }
    /// a molecule: its id, act, strength, bond, and its [tags, sites, parts]
    pub fn push(&mut self, id: u32, act: f64, strength: f64, bond: Option<(u32, u32)>, [tags, sites, parts]: [&[u32]; 3]) -> u32 {
        self.id.push(id);
        self.act.push(act);
        self.strength.push(strength);
        self.bond.push(bond.unwrap_or((NONE, NONE)));
        self.tags.extend_from_slice(tags);
        let mut s = tags.to_vec();
        s.sort_unstable();
        self.tags_sorted.extend(s);
        self.tag_off.push(self.tags.len() as u32);
        self.sites.extend_from_slice(sites);
        self.site_off.push(self.sites.len() as u32);
        self.parts.extend_from_slice(parts);
        let mut p = parts.to_vec();
        p.sort_unstable();
        self.parts_sorted.extend(p);
        self.part_off.push(self.parts.len() as u32);
        (self.id.len() - 1) as u32
    }
    #[inline]
    fn span(off: &[u32], i: u32) -> std::ops::Range<usize> {
        off[i as usize] as usize..off[i as usize + 1] as usize
    }
    #[inline]
    pub fn tags(&self, i: u32) -> &[u32] {
        &self.tags[Self::span(&self.tag_off, i)]
    }
    #[inline]
    pub fn has_tag(&self, i: u32, t: u32) -> bool {
        self.tags_sorted[Self::span(&self.tag_off, i)].binary_search(&t).is_ok()
    }
    #[inline]
    pub fn sites(&self, i: u32) -> &[u32] {
        &self.sites[Self::span(&self.site_off, i)]
    }
    #[inline]
    pub fn parts(&self, i: u32) -> &[u32] {
        &self.parts[Self::span(&self.part_off, i)]
    }
    #[inline]
    pub fn has_part(&self, i: u32, c: u32) -> bool {
        self.parts_sorted[Self::span(&self.part_off, i)].binary_search(&c).is_ok()
    }
    #[inline]
    pub fn bond_of(&self, i: u32) -> Option<(u32, u32)> {
        let b = self.bond[i as usize];
        if b.0 == NONE { None } else { Some(b) }
    }
    /// molecules.fills(x, y): x fills one of y's open sites
    #[inline]
    pub fn fills(&self, x: u32, y: u32) -> bool {
        self.sites(y).iter().any(|&s| self.has_tag(x, s))
    }
}
