//! The meta layer's reading of the situation: Meta.here (the facts' tags and each perceived id's) as one bitset, a split's side in it
//! (Meta.side, its context here - yes.tags - no.tags), and the reading of an id through nested splits (Meta.reading).

use crate::*;
use pyo3::prelude::*;
use pyo3::types::PyDict;

/// Meta.here: the facts' tags, and each perceived id's (its pool molecule's, else its box's, else the id itself)
pub(crate) fn here_bits(core: &mut Core, mind: &Bound<'_, PyAny>) -> PyResult<IdBits> {
    let mut here = IdBits::default();
    for (_, f) in mind.getattr("facts")?.downcast_into::<PyDict>()?.iter() {
        let id = mol_lists(&mut core.ids, &mut core.mols, &f)?;
        here.extend(core.mols[&id].tags.iter().copied());
    }
    let pool = Held::of(mind.getattr("pool")?)?;
    let boxes = Held::of(mind.getattr("boxes")?)?;
    for j in strs(&mind.getattr("perceived")?, &mut core.ids)? {
        let js = core.ids.s(j).to_string();
        let m = match pool.get_item(&js)? {
            Some(m) => Some(m),
            None => match boxes.get_item(&js)? {
                Some(b) => Some(b.get_item("mol")?),
                None => None,
            },
        };
        match m {
            Some(m) => {
                let id = mol_lists(&mut core.ids, &mut core.mols, &m)?;
                here.extend(core.mols[&id].tags.iter().copied());
            }
            None => {
                here.insert(j);
            }
        }
    }
    Ok(here)
}

// ---------------------------------------------------------------- Meta.reading / distinguish, for Python's callers (R6 stage 2)
//
// Module functions, holding no core: Python reads a molecule through Meta.distinguish from inside the core's think (present). The
// situation is Meta.here's: the facts' tags (kept between calls while the facts are the same molecules with the same tags objects:
// checked at each call, pointer by pointer) and each perceived id's (its pool molecule's, else its box's, else the id), read anew.

#[derive(Default)]
struct FactTags {
    key: Vec<(usize, usize)>, // (the fact molecule, its tags object), in the facts' order
    dict: usize,
    tags: FxSet<String>,
}

thread_local! {
    static FACTS: std::cell::RefCell<FactTags> = std::cell::RefCell::new(FactTags::default());
}

/// the situation as a membership test: Meta.here's, through the facts' cache
struct Here {
    perceived: FxSet<String>,
}

fn here_of(mind: &Bound<'_, PyAny>) -> PyResult<Here> {
    let facts: Bound<'_, PyDict> = mind.getattr("facts")?.downcast_into()?;
    let mut key = Vec::with_capacity(facts.len());
    let mut tag_objs = Vec::with_capacity(facts.len());
    for (_, f) in facts.iter() {
        let t = f.getattr("tags")?;
        key.push((f.as_ptr() as usize, t.as_ptr() as usize));
        tag_objs.push(t);
    }
    FACTS.with(|c| -> PyResult<()> {
        let mut c = c.borrow_mut();
        if c.dict != facts.as_ptr() as usize || c.key != key {
            c.tags.clear();
            for t in &tag_objs {
                for x in t.iter()? {
                    c.tags.insert(x?.extract::<String>()?);
                }
            }
            c.key = key;
            c.dict = facts.as_ptr() as usize;
        }
        Ok(())
    })?;
    let pool = Held::of(mind.getattr("pool")?)?;
    let boxes = Held::of(mind.getattr("boxes")?)?;
    let mut perceived = FxSet::default();
    for j in mind.getattr("perceived")?.iter()? {
        let j = j?;
        let m = match pool.get_item(&j)? {
            Some(m) => Some(m),
            None => match boxes.get_item(&j)? {
                Some(b) => Some(b.get_item("mol")?),
                None => None,
            },
        };
        match m {
            Some(m) => {
                for x in m.getattr("tags")?.iter()? {
                    perceived.insert(x?.extract::<String>()?);
                }
            }
            None => {
                perceived.insert(j.extract::<String>()?);
            }
        }
    }
    Ok(Here { perceived })
}

impl Here {
    fn has(&self, c: &str) -> bool {
        self.perceived.contains(c) || FACTS.with(|f| f.borrow().tags.contains(c))
    }
    /// Meta.side(sp, here - yes.tags - no.tags): Some(true) yes, Some(false) no, None where candidates disagree
    fn side(&self, sp: &Bound<'_, PyAny>, yes: &Bound<'_, PyAny>, no: &Bound<'_, PyAny>) -> PyResult<Option<bool>> {
        let (yt, nt) = (yes.getattr("tags")?, no.getattr("tags")?);
        let ctx = |c: &Bound<'_, PyAny>| -> PyResult<bool> {
            let s: &str = c.extract()?;
            Ok(self.has(s) && !yt.contains(c)? && !nt.contains(c)?)
        };
        let cands = sp.call_method1("get", ("cands",))?;
        if cands.is_none() || !cands.is_truthy()? {
            return Ok(Some(ctx(&sp.get_item("tag")?)?));
        }
        let (mut y, mut n) = (false, false);
        for kv in cands.call_method0("items")?.iter()? {
            let (c, toward): (Bound<'_, PyAny>, bool) = kv?.extract()?;
            if ctx(&c)? == toward { y = true } else { n = true }
        }
        Ok(match (y, n) { (true, false) => Some(true), (false, true) => Some(false), _ => None })
    }
}

/// Meta.reading(id): the id a perceived clause is read as (through nested splits; where candidates disagree, the split itself)
#[pyfunction]
pub(crate) fn meta_reading<'py>(meta: &Bound<'py, PyAny>, id: Bound<'py, PyAny>) -> PyResult<Bound<'py, PyAny>> {
    let splits: Bound<'py, PyDict> = meta.getattr("splits")?.downcast_into()?;
    let mut id = id;
    let mut here: Option<Here> = None;
    while let Some(sp) = splits.get_item(&id)? {
        let (yes, no): (Bound<'py, PyAny>, Bound<'py, PyAny>) = sp.get_item("mols")?.extract()?;
        if here.is_none() {
            here = Some(here_of(&meta.getattr("mind")?)?);
        }
        match here.as_ref().unwrap().side(&sp, &yes, &no)? {
            None => return Ok(id),
            Some(true) => id = yes.getattr("id")?,
            Some(false) => id = no.getattr("id")?,
        }
    }
    Ok(id)
}

/// Meta.distinguish(m): a split molecule perceived as the half the situation selects (through nested splits), with m's act and sites
#[pyfunction]
pub(crate) fn meta_distinguish<'py>(meta: &Bound<'py, PyAny>, m: Bound<'py, PyAny>) -> PyResult<Bound<'py, PyAny>> {
    let py = meta.py();
    let splits: Bound<'py, PyDict> = meta.getattr("splits")?.downcast_into()?;
    let mut out = m.clone();
    let mut here: Option<Here> = None;
    while let Some(sp) = splits.get_item(out.getattr("id")?)? {
        let (yes, no): (Bound<'py, PyAny>, Bound<'py, PyAny>) = sp.get_item("mols")?.extract()?;
        if here.is_none() {
            here = Some(here_of(&meta.getattr("mind")?)?);
        }
        match here.as_ref().unwrap().side(&sp, &yes, &no)? {
            None => break,
            Some(true) => out = yes,
            Some(false) => out = no,
        }
    }
    if out.is(&m) {
        return Ok(m);
    }
    let kw = PyDict::new_bound(py);
    kw.set_item("act", m.getattr("act")?)?;
    kw.set_item("sites", m.getattr("sites")?)?;
    py.import_bound("dataclasses")?.getattr("replace")?.call((out,), Some(&kw))
}

/// A split as the situation reads it: its halves (molecules and ids) and the side selected.
pub(crate) struct Split<'py> {
    pub(crate) yes: Bound<'py, PyAny>,
    pub(crate) no: Bound<'py, PyAny>,
    pub(crate) yi: u32,
    pub(crate) ni: u32,
    /// Meta.side over here - yes.tags - no.tags: Some(true) yes, Some(false) no, None where the candidates in superposition disagree
    pub(crate) side: Option<bool>,
}

/// A split's halves and the side the situation selects (Meta.side).
pub(crate) fn side_of<'py>(core: &mut Core, sp: &Bound<'py, PyAny>, here: &IdBits) -> PyResult<Split<'py>> {
    let (yes, no): (Bound<'py, PyAny>, Bound<'py, PyAny>) = sp.get_item("mols")?.extract()?;
    let (yi, ni) = (mol_lists(&mut core.ids, &mut core.mols, &yes)?, mol_lists(&mut core.ids, &mut core.mols, &no)?);
    let cands = sp.call_method1("get", ("cands",))?;
    let tag = if cands.is_none() || !cands.is_truthy()? { Some(core.ids.id(&sp.get_item("tag")?.extract::<String>()?)) } else { None };
    let mut cs: Vec<(u32, bool)> = vec![];
    if tag.is_none() {
        for kv in cands.call_method0("items")?.iter()? {
            let (c, toward): (String, bool) = kv?.extract()?;
            cs.push((core.ids.id(&c), toward));
        }
    }
    let (yt, nt) = (&core.mols[&yi], &core.mols[&ni]);
    let ctx = |c: u32| here.contains(c) && !yt.has_tag(c) && !nt.has_tag(c);
    let side = match tag {
        Some(t) => Some(ctx(t)),
        None => {
            let (mut y, mut n) = (false, false);
            for &(c, toward) in &cs {
                if ctx(c) == toward { y = true } else { n = true }
            }
            match (y, n) { (true, false) => Some(true), (false, true) => Some(false), _ => None }
        }
    };
    Ok(Split { yes, no, yi, ni, side })
}

/// Meta.reading(id): the id a perceived clause is read as — itself, or the half its splits select (through nested splits)
pub(crate) fn reading(core: &mut Core, splits: &Bound<'_, PyDict>, here: &IdBits, id: u32) -> PyResult<u32> {
    let mut id = id;
    while let Some(sp) = splits.get_item(core.ids.s(id))? {
        let sp = side_of(core, &sp, here)?;
        match sp.side {
            None => return Ok(id),
            Some(true) => id = sp.yi,
            Some(false) => id = sp.ni,
        }
    }
    Ok(id)
}
