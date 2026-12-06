//! A growable bitset over ids: the sets of ids the tick asks membership of (what reached a slot, a level's winners, what is offered,
//! waiting, pushed, held ...).

#[derive(Default, Clone)]
pub struct IdBits {
    w: Vec<u64>,
    n: usize,
}

impl IdBits {
    #[inline]
    pub fn insert(&mut self, i: u32) -> bool {
        let k = (i >> 6) as usize;
        if k >= self.w.len() {
            self.w.resize(k + 1, 0);
        }
        let bit = 1u64 << (i & 63);
        let new = self.w[k] & bit == 0;
        self.w[k] |= bit;
        self.n += new as usize;
        new
    }
    #[inline]
    pub fn contains(&self, i: u32) -> bool {
        self.w.get((i >> 6) as usize).is_some_and(|x| (x >> (i & 63)) & 1 == 1)
    }
    pub fn is_empty(&self) -> bool {
        self.n == 0
    }
    pub fn clear(&mut self) {
        if self.n > 0 {
            self.w.iter_mut().for_each(|x| *x = 0);
            self.n = 0;
        }
    }
    /// the ids held, ascending
    pub fn iter(&self) -> impl Iterator<Item = u32> + '_ {
        self.w.iter().enumerate().flat_map(|(k, &x)| {
            let mut x = x;
            std::iter::from_fn(move || {
                if x == 0 {
                    return None;
                }
                let b = x.trailing_zeros();
                x &= x - 1;
                Some((k as u32) << 6 | b)
            })
        })
    }
}

impl FromIterator<u32> for IdBits {
    fn from_iter<I: IntoIterator<Item = u32>>(it: I) -> Self {
        let mut s = IdBits::default();
        s.extend(it);
        s
    }
}

impl Extend<u32> for IdBits {
    fn extend<I: IntoIterator<Item = u32>>(&mut self, it: I) {
        for i in it {
            self.insert(i);
        }
    }
}
