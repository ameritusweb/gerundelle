//! Typed ids. Every string the mind uses is interned once; what the Python parses out of a string on every use (its kind by prefix,
//! concept_of, the base before "|", the record key Understanding.qk gives it) is decided here, once, when the id is made.

use std::collections::HashMap;
use std::hash::{BuildHasherDefault, Hasher};

/// FxHash (rustc's): fast for the small integer keys used everywhere here.
#[derive(Default, Clone, Copy)]
pub struct FxHasher(u64);
impl Hasher for FxHasher {
    #[inline]
    fn write(&mut self, bytes: &[u8]) {
        for &b in bytes {
            self.write_u64(b as u64);
        }
    }
    #[inline]
    fn write_u64(&mut self, i: u64) {
        self.0 = (self.0.rotate_left(5) ^ i).wrapping_mul(0x51_7c_c1_b7_27_22_0a_95);
    }
    #[inline]
    fn write_u32(&mut self, i: u32) {
        self.write_u64(i as u64);
    }
    #[inline]
    fn write_usize(&mut self, i: usize) {
        self.write_u64(i as u64);
    }
    #[inline]
    fn finish(&self) -> u64 {
        self.0
    }
}
pub type FxMap<K, V> = HashMap<K, V, BuildHasherDefault<FxHasher>>;
pub type FxSet<K> = std::collections::HashSet<K, BuildHasherDefault<FxHasher>>;

/// An unordered pair of ids as one key (frozenset((a, b)); a single id when a == b).
#[inline]
pub fn pair(a: u32, b: u32) -> u64 {
    let (x, y) = if a <= b { (a, b) } else { (b, a) };
    ((x as u64) << 32) | y as u64
}

pub const NONE: u32 = u32::MAX;

#[derive(Clone, Copy, Default)]
pub struct Kind {
    pub meta: bool,
    pub sov: bool,
    pub phase: bool,
    pub exp: bool,
    pub own: bool,
}

pub struct Ids {
    map: FxMap<String, u32>,
    names: Vec<String>,
    pub kind: Vec<Kind>,
    concept: Vec<u32>, // concept_of(id), NONE where Python's is None or "" (falsy)
    base: Vec<u32>,    // id.split("|")[0]
    qk: Vec<u32>,      // Understanding.qk(id) (NONE: not yet worked out)
    kind_counts: bool,
}

impl Ids {
    pub fn new(kind_counts: bool) -> Self {
        Ids { map: FxMap::default(), names: vec![], kind: vec![], concept: vec![], base: vec![], qk: vec![], kind_counts }
    }
    pub fn get(&self, s: &str) -> Option<u32> {
        self.map.get(s).copied()
    }
    pub fn id(&mut self, s: &str) -> u32 {
        if let Some(&i) = self.map.get(s) {
            return i;
        }
        let i = self.names.len() as u32;
        self.map.insert(s.to_string(), i);
        self.names.push(s.to_string());
        let k = Kind {
            meta: s.starts_with("meta:"),
            sov: s.starts_with("sov:") || s.starts_with("q:"),
            phase: s.starts_with("phase:"),
            exp: s.starts_with("exp:"),
            own: s.starts_with("own:"),
        };
        self.kind.push(k);
        self.concept.push(NONE);
        self.base.push(i);
        self.qk.push(NONE);
        let b = s.split('|').next().unwrap_or("");
        let bi = if b.len() == s.len() { i } else { self.id(b) };
        self.base[i as usize] = bi;
        let inst = !(k.meta || k.sov || k.phase || k.exp || k.own || s.starts_with('[') || s.contains('~'));
        if inst && !b.is_empty() {
            self.concept[i as usize] = bi;
        }
        i
    }
    #[inline]
    pub fn s(&self, i: u32) -> &str {
        &self.names[i as usize]
    }
    #[inline]
    pub fn k(&self, i: u32) -> Kind {
        self.kind[i as usize]
    }
    /// concept_of(id), or NONE
    #[inline]
    pub fn concept(&self, i: u32) -> u32 {
        self.concept[i as usize]
    }
    /// concept_of(id) or id
    #[inline]
    pub fn co_or_self(&self, i: u32) -> u32 {
        let c = self.concept[i as usize];
        if c == NONE { i } else { c }
    }
    /// concept_of(id) or id.split("|")[0]
    #[inline]
    pub fn co_or_base(&self, i: u32) -> u32 {
        let c = self.concept[i as usize];
        if c == NONE { self.base[i as usize] } else { c }
    }
    #[inline]
    pub fn base(&self, i: u32) -> u32 {
        self.base[i as usize]
    }
    /// Understanding.qk: with Params.kind_counts, a commitment's effect ("kind:commit:<effect>"), "kind:move" for a move, any other
    /// (and a split half) itself.
    pub fn qk(&mut self, i: u32) -> u32 {
        let v = self.qk[i as usize];
        if v != NONE {
            return v;
        }
        let s = self.names[i as usize].clone();
        let v = if !self.kind_counts || s.contains('|') {
            i
        } else if let Some(g) = kind_commit(&s) {
            self.id(&format!("kind:commit:{g}"))
        } else if kind_move(&s) {
            self.id("kind:move")
        } else {
            i
        };
        self.qk[i as usize] = v;
        v
    }
    /// the concept an SOV molecule or question is about: m.id[4:] for "sov:", else m.id.split(":", 2)[2]
    pub fn sov_concept(&mut self, i: u32) -> u32 {
        let s = self.names[i as usize].clone();
        let c = match s.strip_prefix("sov:") {
            Some(r) => r.to_string(),
            None => s.splitn(3, ':').nth(2).unwrap_or("").to_string(),
        };
        self.id(&c)
    }
}

/// Understanding._KIND_COMMIT, ^commit_push:potential_(.+?)_\d{3} — the shortest group followed by "_", three digits and a space.
fn kind_commit(s: &str) -> Option<&str> {
    let r = s.strip_prefix("commit_push:potential_")?;
    let b = r.as_bytes();
    let mut j = 1;
    while j + 5 <= b.len() {
        if b[j] == b'_' && b[j + 1].is_ascii_digit() && b[j + 2].is_ascii_digit() && b[j + 3].is_ascii_digit() && b[j + 4] == b' ' {
            return Some(&r[..j]);
        }
        j += 1;
    }
    None
}

/// Understanding._KIND_MOVE, ^\d{3} [a-h][1-8][a-h][1-8][qrbn]?_push:
fn kind_move(s: &str) -> bool {
    let b = s.as_bytes();
    if b.len() < 9 || !(b[0].is_ascii_digit() && b[1].is_ascii_digit() && b[2].is_ascii_digit() && b[3] == b' ') {
        return false;
    }
    let sq = |x: u8, y: u8| (b'a'..=b'h').contains(&x) && (b'1'..=b'8').contains(&y);
    if !(sq(b[4], b[5]) && sq(b[6], b[7])) {
        return false;
    }
    let rest = &s[8..];
    rest.starts_with("_push:") || (rest.len() > 1 && b"qrbn".contains(&b[8]) && rest[1..].starts_with("_push:"))
}

// ---------------------------------------------------------------- numbers as Python makes them

/// Python's round(x, 9): the exactly rounded decimal with 9 places, read back.
pub fn r9(x: f64) -> f64 {
    if !x.is_finite() {
        return x;
    }
    format!("{:.9}", x).parse::<f64>().unwrap()
}

#[inline]
pub fn cmpf(a: f64, b: f64) -> std::cmp::Ordering {
    a.partial_cmp(&b).unwrap_or(std::cmp::Ordering::Equal)
}

pub fn digamma(mut x: f64) -> f64 {
    let mut r = 0.0f64;
    while x < 6.0 {
        r -= 1.0 / x;
        x += 1.0;
    }
    let f = 1.0 / (x * x);
    r + x.ln() - 0.5 / x - f * (1.0 / 12.0 - f * (1.0 / 120.0 - f / 252.0))
}

/// molecules._info_gain, in its order of operations.
pub fn info_gain(a: &[f64; 3]) -> f64 {
    let a0 = ((0.0 + a[0]) + a[1]) + a[2];
    let p = [a[0] / a0, a[1] / a0, a[2] / a0];
    let mut s = 0.0f64;
    for q in p {
        s += q * q.ln();
    }
    let mut h = 0.0f64;
    for k in 0..3 {
        h += p[k] * (digamma(a0 + 1.0) - digamma(a[k] + 1.0));
    }
    -s - h
}

pub const PRIOR: [f64; 3] = [1.0, 1.0, 1.0];
