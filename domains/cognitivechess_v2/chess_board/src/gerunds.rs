//! Gerund readings in bitsets (the binding tournament, E:/vscode/binding-tournament, 2026-12-04): what the chess world reads of a
//! position (warpworld.read_forces, and plansworld.read_forces's bearings for the seat's own pieces), computed on the bitboards. Each doing
//! is a u64 of the squares whose piece reads it, per colour and piece kind:
//!   bearing   free / pressed / hanging (the other side's pieces: read_forces's, pressed by the other side, guarded by its own) and, for
//!             the seat's own pieces, plansworld.effective_bearing: the exchange reading (_bearing_core: their best capture, my best line
//!             back, my forcing chain answer; pinned / xrayed through plans.pinned / xrayed), trading (trades_back, SEE), forkable
//!   exerting  pressing / idle;   unique  alone / shared / none   ("owns", a capture of the game, is the world's record: left to the world)
//! trapped (trapped_any, read statically: plansworld.trapped_by_forces), the files each side presses, and the pieces counted per colour
//! and kind. Not here (named for the user): the king's endangered / checked / mated (Stockfish's mate search and the mind's own).
//! The switches the readings depend on are passed in (plans.py's, packed as world_core.FLAG_NAMES; the world's, packed as EX_*).
//! move_gerunds: for every legal move, the position after it read, and every reply of the other side read, OR-ed: what holds in ANY reply.
use super::plans::{Flags, Kind};
use super::{file, tables, Inner, Mv, BISHOP, KING, KNIGHT, PAWN, QUEEN, ROOK};
use std::cell::RefCell;
use std::collections::HashMap;

pub const D_FREE: usize = 0;
pub const D_PRESSED: usize = 1;
pub const D_HANGING: usize = 2;
pub const D_PRESSING: usize = 3;
pub const D_IDLE: usize = 4;
pub const D_ALONE: usize = 5;
pub const D_SHARED: usize = 6;
pub const D_NONE: usize = 7;
pub const D_PINNED: usize = 8;
pub const D_XRAYED: usize = 9;
pub const D_TRADED: usize = 10;
pub const D_TRADING: usize = 11;
pub const D_FORKABLE: usize = 12;
pub const D_TRAPPED: usize = 13;
pub const D_OWNS: usize = 14;       // unique "owns": a piece that has captured this game (the world's captured_by, passed in and carried)
pub const D_HOME: usize = 15;       // developed: home (on its own starting square: its id's), developed
pub const D_DEVELOPED: usize = 16;
pub const D_WAY_OPEN: usize = 17;   // a way of the piece open / blocked (read_blocks; per piece: some way so)
pub const D_WAY_BLOCKED: usize = 18;
pub const N_DOING: usize = 19;
pub const N_KIND: usize = 6;
pub const N_MASK: usize = N_DOING * 2 * N_KIND;   // [doing][colour: 0 white, 1 black][kind - 1: the piece's id's kind]
/// after the masks: the files White presses, the files Black presses, the counts (by id kind), then the strategic words S1..S5:
///   S1 center (region r, doing d: bit r*3+d; regions core ring queen_flank_own/theirs king_flank_own/theirs middle_own/theirs; mine even
///      theirs), castling (bits 24-26: castled rights lost), dev (bit 27 + home*2 + [developed, home]; homes b1 c1 f1 g1), material
///      (bits 35-37: up down even), standing_ratio (bits 38-39: none new)
///   S2 kingzone (dir*4 + [safe guarded exposed none]; dirs n ne e se s sw w nw)
///   S3 pawns (file*6 + [doubled isolated backward passed chained plain])
///   S4 promo reached (file*5 + rank-2), S5 promo ahead
///   P  their plans (plansworld.read_plans): kind k (PLAN_KINDS' order) doing d (none stoppable unstoppable made): bit k*4+d; stalemate
///      bits 36-39; repetition bits 40-43; plan_stop kinds (promote fork mate): bit 44+i, "none"
pub const STRIDE: usize = N_MASK + 3 + 5 + 1;
const FILE_PRESSED: u32 = 3;                     // warpworld.FILE_PRESSED

/// the world's switches the bearings read (plansworld's attributes), packed: bit i the i-th
pub const EX_BEARINGS: u32 = 1 << 0;            // bearings_read
pub const EX_CHAINS: u32 = 1 << 1;              // exchange_chains
pub const EX_CHAIN_SOUND: u32 = 1 << 2;         // chain_sound_answer
pub const EX_TRADED: u32 = 1 << 3;              // traded_read
pub const EX_AHEAD_HANGING: u32 = 1 << 4;       // ahead_is_hanging
pub const EX_TRADING: u32 = 1 << 5;             // trading_read
pub const EX_TRADING_MY_MOVE: u32 = 1 << 6;     // trading_my_move
pub const EX_FORKABLE: u32 = 1 << 7;            // forkable_read
pub const EX_FORKABLE_NET: u32 = 1 << 8;        // forkable_net
pub const EX_TRAPPED_ANY: u32 = 1 << 9;         // trapped_any
pub const EX_TRAPPED_STATIC: u32 = 1 << 10;     // trapped_static (the static reading is the one ported; without it, no trapped here)
pub const EX_PROMO: u32 = 1 << 11;              // promote_read
pub const EX_PAWNS: u32 = 1 << 12;              // pawn_structure_read
pub const EX_CASTLING_BY_MOVE: u32 = 1 << 13;   // castling_by_move
pub const EX_DEVELOP: u32 = 1 << 14;            // develop_read
pub const EX_BLOCKS: u32 = 1 << 15;             // block_forces_read
pub const EX_ENDGAME_NO_WAYS: u32 = 1 << 16;    // endgame_no_ways
pub const EX_COVERS: u32 = 1 << 17;             // covers_read
pub const EX_STRUCTURES: u32 = 1 << 18;         // structures_read

#[derive(Clone, Copy)]
pub struct Params {
    pub flags: Flags,
    pub ex: u32,
    pub trade_depth: u32,
}

impl Params {
    pub fn new(flag_bits: u32, enable_depth: u32, ex: u32, trade_depth: u32) -> Params {
        Params { flags: Flags::from_bits(flag_bits, enable_depth), ex, trade_depth }
    }
    #[inline]
    fn on(&self, bit: u32) -> bool {
        self.ex & bit != 0
    }
}

#[inline]
pub fn ix(doing: usize, white: bool, kind: u8) -> usize {
    (doing * 2 + if white { 0 } else { 1 }) * N_KIND + (kind as usize - 1)
}

fn bits(mut x: u64) -> impl Iterator<Item = usize> {
    std::iter::from_fn(move || {
        if x == 0 {
            return None;
        }
        let s = x.trailing_zeros() as usize;
        x &= x - 1;
        Some(s)
    })
}

// ---- the tables the exchange reading memoizes (plansworld's _plan_memo entries), keyed as its keys are; let go past TABLE_MAX ----

const TABLE_MAX: usize = 1_000_000;

#[derive(Default)]
struct Memo {
    params: Option<(u32, u32, u32, u32)>,
    gains: HashMap<(u64, u64, bool, bool), Vec<(Kind, usize)>>,   // gains_of by (before, after) board hash: the boards after my move,
    there: HashMap<(u64, u8, u8, bool, bool), bool>,              //   their reply and my next move repeat through transpositions (bt, 2026-12-05)
    line: HashMap<(u64, bool, u32), i64>,
    chain: HashMap<(u64, bool), i64>,
    core: HashMap<(u64, usize, bool), (usize, bool)>,
    fork: HashMap<(u64, usize, bool), bool>,
    trap: HashMap<(u64, usize, bool), bool>,
}

thread_local! {
    static MEMO: RefCell<Memo> = RefCell::new(Memo::default());
}

/// the memo let go, its memory freed (corpus_read.py, after each position)
#[allow(dead_code)]

// ---- profiling (bt: where the time goes; on only while profile_on(true)) ----------------------------------------------------------
thread_local! {
    static PROFILE: std::cell::Cell<bool> = const { std::cell::Cell::new(false) };
    static BUCKETS: RefCell<std::collections::HashMap<&'static str, (u64, u64)>> = RefCell::new(std::collections::HashMap::new());
}

pub(crate) fn profile_on(on: bool) {
    PROFILE.with(|p| p.set(on));
    if on {
        BUCKETS.with(|b| b.borrow_mut().clear());
    }
}

pub(crate) fn profile_report() -> Vec<(String, u64, u64)> {
    let mut v: Vec<(String, u64, u64)> = BUCKETS.with(|b| b.borrow().iter().map(|(k, (n, ns))| (k.to_string(), *n, *ns)).collect());
    v.sort_by_key(|x| std::cmp::Reverse(x.2));
    v
}

pub(crate) struct Timed(&'static str, Option<std::time::Instant>);

pub(crate) fn timed(name: &'static str) -> Timed {
    Timed(name, if PROFILE.with(|p| p.get()) { Some(std::time::Instant::now()) } else { None })
}

impl Drop for Timed {
    fn drop(&mut self) {
        if let Some(t0) = self.1 {
            let ns = t0.elapsed().as_nanos() as u64;
            BUCKETS.with(|b| {
                let mut b = b.borrow_mut();
                let e = b.entry(self.0).or_insert((0, 0));
                e.0 += 1;
                e.1 += ns;
            });
        }
    }
}

pub(crate) fn clear_memo() {
    MEMO.with(|m| *m.borrow_mut() = Memo::default());
}

fn memo_for(key: (u32, u32, u32, u32)) {
    MEMO.with(|m| {
        let mut m = m.borrow_mut();
        if m.params != Some(key) || m.line.len() + m.chain.len() + m.core.len() + m.fork.len() + m.trap.len() > TABLE_MAX {
            *m = Memo::default();
            m.params = Some(key);
        }
    });
}

// ---- the exchange reading (plansworld.py, each function the Python's of the same name) ----------------------------------------------

/// plansworld.piece_weight: 1 and the piece's open-board reach where it stands (python-chess's attacks on an empty board; a pawn 1 more)
pub fn piece_weight(kind: u8, colour: bool, sq: usize) -> i64 {
    let t = tables();
    let reach = match kind {
        PAWN => t.pawn_from[!colour as usize][sq].count_ones(),
        KNIGHT => t.knight[sq].count_ones(),
        BISHOP => (2..4).chain(6..8).map(|d| t.rays[d][sq].count_ones()).sum(),
        ROOK => (0..2).chain(4..6).map(|d| t.rays[d][sq].count_ones()).sum(),
        QUEEN => (0..8).map(|d| t.rays[d][sq].count_ones()).sum(),
        KING => t.king[sq].count_ones(),
        _ => 0,
    };
    1 + reach as i64 + if kind == PAWN { 1 } else { 0 }
}

/// plansworld._captures: the captures `side` can make (plans.moves: the board turned to it, its legal moves) -> (move, the captured
/// piece's weight, the board after)
fn captures(b: &Inner, side: bool) -> Vec<(Mv, i64, Inner)> {
    let (tb, ms) = b.moves_as(side);
    ms.into_iter()
        .filter(|m| tb.pieces[m.to as usize] != 0 && tb.colors[m.to as usize] != side)
        .map(|m| {
            let t = m.to as usize;
            (m, piece_weight(tb.pieces[t], tb.colors[t], t), tb.after_move(m))
        })
        .collect()
}

/// plansworld._best_line: what `side` gains by its best capture line from here, each side free to stop
fn best_line(b: &Inner, side: bool, depth: u32) -> i64 {
    let _t = timed("best_line");
    if depth == 0 {
        return 0;
    }
    let key = (b.hash, side, depth);
    if let Some(v) = MEMO.with(|m| m.borrow().line.get(&key).copied()) {
        return v;
    }
    let mut best = 0i64;
    for (_, w, after) in captures(b, side) {
        best = best.max(w - best_line(&after, !side, depth - 1));
    }
    MEMO.with(|m| m.borrow_mut().line.insert(key, best));
    best
}

/// plansworld._chain_answer (exchange_chains): my best forcing answer (me to move): over my checks and captures, the most a piece of
/// theirs I can take after every reply weighs (plans.enabled), plus what the capture took, less the forcing piece where it is simply
/// theirs to take (chain_sound_answer)
fn chain_answer(b: &Inner, me: bool, p: &Params) -> i64 {
    let _t = timed("chain_answer");
    let key = (b.hash, me);
    if let Some(v) = MEMO.with(|m| m.borrow().chain.get(&key).copied()) {
        return v;
    }
    let them = !me;
    let (bb, ms) = b.moves_as(me);
    let mut best = 0i64;
    for m in ms {
        let to = m.to as usize;
        let took = bb.pieces[to] != 0 && bb.colors[to] == them;
        let c = bb.after_move(m);
        let check = c.in_check(them);
        if !check && !took {
            continue;
        }
        let got = if took { piece_weight(bb.pieces[to], bb.colors[to], to) } else { 0 };
        let ts = c.enabled(me, them, if check { None } else { Some(to) }, p.flags.enable_depth, &p.flags);
        if ts != 0 {
            let cost = if p.on(EX_CHAIN_SOUND) && c.lost_on(to, them, &p.flags) { piece_weight(c.pieces[to], c.colors[to], to) } else { 0 };
            let most = bits(ts).map(|t| piece_weight(c.pieces[t], c.colors[t], t)).max().unwrap_or(0);
            best = best.max(got - cost + most);
        }
    }
    MEMO.with(|m| m.borrow_mut().chain.insert(key, best));
    best
}

fn pin_or(b: &Inner, sq: usize, me: bool, p: &Params, otherwise: usize) -> usize {
    let _t = timed("pin_or");
    if !p.flags.pin_read {
        return otherwise;
    }
    let them = !me;
    if b.pinned(them, me) >> sq & 1 != 0 {
        D_PINNED
    } else if b.xrayed(them, me) >> sq & 1 != 0 {
        D_XRAYED
    } else {
        otherwise
    }
}

/// plansworld._bearing_core: a piece of mine's bearing as an exchange -> (doing, whether an enabled reply decided it)
fn bearing_core(b: &Inner, sq: usize, me: bool, p: &Params) -> (usize, bool) {
    let _t = timed("bearing_core");
    let key = (b.hash, sq, me);
    if let Some(v) = MEMO.with(|m| m.borrow().core.get(&key).copied()) {
        return v;
    }
    let them = !me;
    let out = if !b.attacked_by(sq, them) {
        (pin_or(b, sq, me, p, D_FREE), false)
    } else {
        let mine = piece_weight(b.pieces[sq], b.colors[sq], sq);
        let mut best: Option<i64> = None;
        let mut enabled = false;
        for (m, _, after) in captures(b, them) {
            if m.to as usize != sq {
                continue;
            }
            let mut reply = best_line(&after, me, p.trade_depth.saturating_sub(1));
            if p.on(EX_CHAINS) {
                reply = reply.max(chain_answer(&after, me, p));
            }
            let g = mine - reply;
            if best.is_none_or(|x| g > x) {
                best = Some(g);
                enabled = reply > 0;
            }
        }
        match best {
            None => (pin_or(b, sq, me, p, D_PRESSED), enabled),
            Some(x) if x <= 0 => (pin_or(b, sq, me, p, D_PRESSED), enabled),
            _ if enabled && p.on(EX_TRADED) && !p.on(EX_AHEAD_HANGING) => (D_TRADED, enabled),
            _ => (D_HANGING, enabled),
        }
    };
    MEMO.with(|m| m.borrow_mut().core.insert(key, out));
    out
}

const VAL: [i64; 7] = [0, 1, 3, 3, 5, 9, 100];   // analyze_vs_random.VAL (SEE)
const TVAL: [i64; 7] = [0, 1, 3, 3, 5, 9, 0];    // trades_back's val (a king 0)

/// every square holding a piece of `by` that attacks sq (python-chess's attackers: pins ignored)
fn attackers(b: &Inner, sq: usize, by: bool) -> u64 {
    let t = tables();
    let bb = &b.bb;
    let ix = |k: u8| super::bb_ix(k, by);
    let mut out = (t.knight[sq] & bb[ix(KNIGHT)]) | (t.king[sq] & bb[ix(KING)]) | (t.pawn_from[by as usize][sq] & bb[ix(PAWN)]);
    let occ = b.occ[0] | b.occ[1];
    let (orth, diag) = (bb[ix(ROOK)] | bb[ix(QUEEN)], bb[ix(BISHOP)] | bb[ix(QUEEN)]);
    for (d, ray) in t.rays.iter().enumerate() {
        let hit = ray[sq] & occ;
        if hit == 0 {
            continue;
        }
        let first = if d < 4 { hit.trailing_zeros() } else { 63 - hit.leading_zeros() };
        let sliders = if d % 4 == 0 || d % 4 == 1 { orth } else { diag };
        if sliders & (1u64 << first) != 0 {
            out |= 1u64 << first;
        }
    }
    out
}

fn promo_rank(p: u8) -> u8 {
    // python-chess generates promotions queen, rook, bishop, knight: the first of equal attackers min() picks
    match p {
        QUEEN => 0,
        ROOK => 1,
        BISHOP => 2,
        KNIGHT => 3,
        _ => 4,
    }
}

/// analyze_vs_random.see: static exchange of a capture, both sides recapturing with their least valuable legal attacker, each free to stop
fn see(b: &Inner, m: Mv) -> i64 {
    let sq = m.to as usize;
    let ep = b.pieces[m.from as usize] == PAWN && b.pieces[sq] == 0 && file(m.from as usize) != file(sq);
    let captured = if ep { PAWN } else { b.pieces[sq] };
    let mut gain: Vec<i64> = vec![if captured != 0 { VAL[captured as usize] } else { 0 }];
    let mut on_square = if m.promo != 0 { VAL[m.promo as usize] } else { VAL[b.pieces[m.from as usize] as usize] };
    if m.promo != 0 {
        gain[0] += VAL[m.promo as usize] - 1;
    }
    let mut c = b.after_move(m);
    loop {
        let caps: Vec<Mv> = c.moves().into_iter().filter(|x| x.to as usize == sq).collect();
        if caps.is_empty() {
            break;
        }
        let r = *caps.iter().min_by_key(|x| (VAL[c.pieces[x.from as usize] as usize], promo_rank(x.promo))).unwrap();
        let last = *gain.last().unwrap();
        gain.push(on_square - last);
        on_square = if r.promo != 0 { VAL[r.promo as usize] } else { VAL[c.pieces[r.from as usize] as usize] };
        c.apply(r);
    }
    for d in (1..gain.len()).rev() {
        gain[d - 1] = -(-gain[d - 1]).max(gain[d]);
    }
    gain[0]
}

/// plansworld.trades_back: my piece on sq, attacked, can take an attacker of theirs worth at least as much, the exchange even or better
fn trades_back(b: &Inner, sq: usize, me: bool) -> bool {
    let _t = timed("trades_back");
    let tb = b.to_move(me);
    let mine = tb.pieces[sq];
    if mine == 0 || tb.colors[sq] != me {
        return false;
    }
    if bits(attackers(&tb, sq, !me)).any(|q| TVAL[tb.pieces[q] as usize] < TVAL[mine as usize]) {
        return false;
    }
    for m in tb.moves() {
        let to = m.to as usize;
        if m.from as usize != sq {
            continue;
        }
        let taken = tb.pieces[to];
        if taken == 0 {
            continue;   // (an en passant capture: python-chess's piece_at the target is None)
        }
        if TVAL[taken as usize] >= TVAL[mine as usize] && attackers(&tb, sq, !me) >> to & 1 != 0 && see(&tb, m) >= 0 {
            return true;
        }
    }
    false
}

/// plansworld.effective_bearing: the exchange reading, then trading (trading_read) and forkable (forkable_read) -> the doing
fn effective_bearing(b: &Inner, sq: usize, me: bool, p: &Params) -> usize {
    let _t = timed("effective_bearing");
    let (out, _) = bearing_core(b, sq, me, p);
    let kind = b.pieces[sq];
    if p.on(EX_TRADING) && out == D_HANGING && kind != 0 && kind != KING && trades_back(b, sq, me)
        && !(p.on(EX_TRADING_MY_MOVE) && b.turn != me)
    {
        return D_TRADING;
    }
    if !p.on(EX_FORKABLE) || (out != D_FREE && out != D_PRESSED) || kind == 0 || kind == PAWN || kind == KING {
        return out;
    }
    let key = (b.hash, sq, me);
    let found = if let Some(v) = MEMO.with(|m| m.borrow().fork.get(&key).copied()) {
        v
    } else {
        let them = !me;
        let (tb, theirs) = b.moves_as(them);
        let mine_w = piece_weight(b.pieces[sq], b.colors[sq], sq);
        let mut found = false;
        for m in theirs {
            let to = m.to as usize;
            if to == sq {
                continue;
            }
            let c = tb.after_move(m);
            if !c.in_check(me) || c.press(them)[sq] >> to & 1 == 0 {
                continue;   // (a check that attacks the piece: the forking check)
            }
            let (b2, answers) = c.moves_as(me);
            let mut lost = !answers.is_empty();
            for r in answers {
                let rt = r.to as usize;
                if p.on(EX_FORKABLE_NET) && b2.pieces[rt] != 0 && b2.colors[rt] == them && piece_weight(b2.pieces[rt], b2.colors[rt], rt) >= mine_w {
                    lost = false;
                    break;
                }
                let at = if r.from as usize == sq { rt } else { sq };
                if bearing_core(&b2.after_move(r), at, me, p).0 != D_HANGING {
                    lost = false;
                    break;
                }
            }
            if lost {
                found = true;
                break;
            }
        }
        MEMO.with(|m| m.borrow_mut().fork.insert(key, found));
        found
    };
    if found { D_FORKABLE } else { out }
}

const TRAP_VAL: [i64; 7] = [0, 1, 3, 3, 5, 9, 0];   // trapped_by_forces's val

/// trapped_by_forces's lost_at: my piece (worth v) on sq is lost there — attacked by them, and undefended or attacked by a cheaper piece
fn lost_at(b: &Inner, sq: usize, v: i64, me: bool) -> bool {
    let att = attackers(b, sq, !me);
    if att == 0 {
        return false;
    }
    if attackers(b, sq, me) == 0 {
        return true;
    }
    bits(att).map(|q| TRAP_VAL[b.pieces[q] as usize]).min().unwrap() < v
}

/// plansworld.trapped_by_forces (trapped_static): b with them to move; one non-capturing move of theirs leaves my piece on `at` lost where
/// it stands, and none of the piece's own moves takes something worth as much or reaches a square where it isn't lost
fn trapped_by_forces(b: &Inner, at: usize, me: bool) -> bool {
    let _t = timed("trapped_by_forces");
    let key = (b.hash, at, me);
    if let Some(v) = MEMO.with(|m| m.borrow().trap.get(&key).copied()) {
        return v;
    }
    let kind = b.pieces[at];
    let found = if kind == 0 || b.colors[at] != me || kind == PAWN || kind == KING {
        false
    } else {
        let v = TRAP_VAL[kind as usize];
        let mut found = false;
        for m in b.moves() {
            let (from, to) = (m.from as usize, m.to as usize);
            let ep = b.pieces[from] == PAWN && b.pieces[to] == 0 && file(from) != file(to);
            if b.pieces[to] != 0 || ep {
                continue;   // (a capture: python-chess's is_capture)
            }
            let c = b.after_move(m);
            if c.pieces[at] == 0 || !lost_at(&c, at, v, me) {
                continue;
            }
            let mut safe = false;
            for e in c.moves() {
                if e.from as usize != at {
                    continue;
                }
                let et = e.to as usize;
                if c.pieces[et] != 0 && TRAP_VAL[c.pieces[et] as usize] >= v {
                    safe = true;
                    break;
                }
                if !lost_at(&c.after_move(e), et, v, me) {
                    safe = true;
                    break;
                }
            }
            if !safe {
                found = true;
                break;
            }
        }
        found
    };
    MEMO.with(|m| m.borrow_mut().trap.insert(key, found));
    found
}

// ---- the game's memory the world keeps (piece identities, captures, castling, material at the start), passed in and carried ------------

/// what the world remembers that the board doesn't: each square's piece id (its starting square, its kind when it started: the world names
/// a piece by both, plansworld's ids), the pieces that have captured (captured_by: "owns"), whether the seat has castled (castling_by_move's
/// record), the material at the start (warpworld.start_material), the ratio's state (ratio_state), the profile's centre regions
#[derive(Clone)]
pub struct Ctx {
    pub home: [u8; 64],     // 255: no piece
    pub kind: [u8; 64],
    pub owns: u64,          // bit h: the piece whose starting square is h has captured
    pub castled: bool,
    pub start_material: i64,
    pub ratio_new: bool,
    pub center_mask: u32,
    pub plan_bits: u32,                 // through_check (bits 0-1: 0 off, 1 every answer, 2 best), kinds read (bits 2-10, PLAN_KINDS),
    //                                     myplans_read (11), repetition_read (12), plan_stop kinds the world has made (13-15),
    //                                     stalemate read (16). The caller sets only what it needs read (bt_core: what a binding names)
    pub reps: Vec<(u64, u32)>,          // the game's positions (rep keys, hashed: rep_hash) and how often each has stood
    pub captured: Vec<(bool, u8, u8)>,  // the pieces taken (colour, kind, starting square): the world's ids read "captured"
    pub covers: Vec<Vec<usize>>,        // the coverage sets the world has named (_cover_sets): each its plans' squares (piece plans)
    pub structs: u32,                   // the structures the seat's last move made (_struct_last), bit i: structures.NAMES[i]
}

/// ctx packed by the caller: [flag_bits, enable_depth, ex, trade_depth, center_mask, start_material (two's complement), owns, castled,
/// ratio_new, plan_bits, n_reps], then n_reps (rep hash, count) pairs, then n_captured and each (colour << 16 | kind << 8 | starting
/// square), then n_covers and each (n | sq1 << 8 | sq2 << 16 | sq3 << 24), then the structures mask, then 64 starting squares (255
/// none), then 64 kinds
pub fn unpack(ctx: &[u64]) -> (Params, Ctx) {
    let p = Params::new(ctx[0] as u32, ctx[1] as u32, ctx[2] as u32, ctx[3] as u32);
    let n = ctx[10] as usize;
    let reps = (0..n).map(|i| (ctx[11 + 2 * i], ctx[12 + 2 * i] as u32)).collect();
    let nc = ctx[11 + 2 * n] as usize;
    let captured = (0..nc).map(|i| {
        let x = ctx[12 + 2 * n + i];
        (x >> 16 & 1 != 0, (x >> 8 & 255) as u8, (x & 255) as u8)
    }).collect();
    let ov = 12 + 2 * n + nc;
    let nv = ctx[ov] as usize;
    let covers = (0..nv).map(|i| {
        let x = ctx[ov + 1 + i];
        (0..(x & 255) as usize).map(|j| (x >> (8 * (j + 1)) & 255) as usize).collect()
    }).collect();
    let structs = ctx[ov + 1 + nv] as u32;
    let mut c = Ctx { home: [255; 64], kind: [0; 64], owns: ctx[6], castled: ctx[7] != 0, start_material: ctx[5] as i64,
                      ratio_new: ctx[8] != 0, center_mask: ctx[4] as u32, plan_bits: ctx[9] as u32, reps, captured, covers, structs };
    let o = ov + 2 + nv;
    for sq in 0..64 {
        c.home[sq] = ctx[o + sq] as u8;
        c.kind[sq] = ctx[o + 64 + sq] as u8;
    }
    (p, c)
}

/// the identities carried through a move (the world's play: the piece keeps its id where it lands, a captured one leaves, the castling
/// rook moves with the king; a capture makes the capturer one that owns)
fn carry(c: &Ctx, b: &Inner, m: Mv) -> Ctx {
    let mut n = c.clone();
    let (from, to) = (m.from as usize, m.to as usize);
    let p = b.pieces[from];
    let ep = p == PAWN && b.pieces[to] == 0 && file(from) != file(to);
    let captured = b.pieces[to] != 0 || ep;
    if ep {
        let cap = if b.colors[from] { to - 8 } else { to + 8 };
        if c.home[cap] != 255 {
            n.captured.push((b.colors[cap], c.kind[cap], c.home[cap]));
        }
        n.home[cap] = 255;
        n.kind[cap] = 0;
    } else if b.pieces[to] != 0 && c.home[to] != 255 {
        n.captured.push((b.colors[to], c.kind[to], c.home[to]));
    }
    if captured && c.home[from] != 255 {
        n.owns |= 1u64 << c.home[from];
    }
    n.home[to] = c.home[from];
    n.kind[to] = c.kind[from];
    n.home[from] = 255;
    n.kind[from] = 0;
    if p == KING && (file(from) - file(to)).abs() == 2 {
        let (rf, rt) = if file(to) == 6 { (to + 1, to - 1) } else { (to - 2, to + 1) };
        n.home[rt] = c.home[rf];
        n.kind[rt] = c.kind[rf];
        n.home[rf] = 255;
        n.kind[rf] = 0;
    }
    let after = b.after_move(m);   // (GameWorld.play: the position the move leaves stands once more)
    let k = rep_hash(&after);
    match n.reps.iter_mut().find(|x| x.0 == k) {
        Some(x) => x.1 += 1,
        None => n.reps.push((k, 1)),
    }
    n
}

/// gameworld._rep_key, hashed (FNV-1a 64 over "<placement> <turn> <castling> <ep>", the en passant square only if a pawn's capture
/// there is legal): the same hash bt_core.rep_hash makes of the world's own keys
pub fn rep_hash(b: &Inner) -> u64 {
    let fen = b.to_fen();
    let f: Vec<&str> = fen.split(' ').collect();
    let mut ep = f[3].to_string();
    if ep != "-" {
        let bytes = ep.as_bytes();
        let sq = ((bytes[1] - b'1') as usize) * 8 + (bytes[0] - b'a') as usize;
        if !b.moves().iter().any(|m| m.to as usize == sq && b.pieces[m.from as usize] == PAWN) {
            ep = "-".to_string();
        }
    }
    let key = format!("{} {} {} {}", f[0], f[1], f[2], ep);
    let mut h: u64 = 0xcbf29ce484222325;
    for byte in key.as_bytes() {
        h ^= *byte as u64;
        h = h.wrapping_mul(0x100000001b3);
    }
    h
}

fn reps_of(c: &Ctx, k: u64) -> u32 {
    c.reps.iter().find(|x| x.0 == k).map_or(0, |x| x.1)
}

// ---- their plans (plansworld.read_plans; plans.py's one_move, there, stoppable read; stalemate_doing; repetition_doing) ----------------

pub const PLAN_KINDS: [Kind; 9] = [Kind::Piece, Kind::Square, Kind::Outpost, Kind::Pin, Kind::Discover, Kind::Promote, Kind::Via, Kind::Line,
                                   Kind::Tempo];   // (plansworld.kinds()'s order, for the plain build's switches)

fn kind_ix(k: Kind) -> usize {
    PLAN_KINDS.iter().position(|x| *x == k).unwrap_or(0)
}

fn gains_of(before: &Inner, after: &Inner, them: bool, me: bool, f: &Flags) -> Vec<(Kind, usize)> {
    let _t = timed("gains_of");
    let key = (before.hash, after.hash, them, me);   // (the hash covers the pieces, castling, en passant and the turn; the flags are the
    if let Some(v) = MEMO.with(|m| m.borrow().gains.get(&key).cloned()) {   //  memo's: memo_for clears it when they change)
        let _h = timed("gains_of hit");
        return v;
    }
    let v = after.gains(before, them, me, f).0;
    MEMO.with(|m| {
        let mut m = m.borrow_mut();
        if m.gains.len() > 1_000_000 {
            m.gains.clear();
        }
        m.gains.insert(key, v.clone());
    });
    v
}

fn add_unique(v: &mut Vec<(Kind, usize)>, g: (Kind, usize)) {
    if !v.contains(&g) {
        v.push(g);
    }
}

/// plans.one_move: every gain of theirs in one move, them to move (THROUGH_CHECK: in check, after each answer, "best" the answer leaving
/// them the most) -> the gains, in plans.py's order of adding
fn one_move(board: &Inner, them: bool, me: bool, p: &Params, through_check: u32) -> Vec<(Kind, usize)> {
    let _t = timed("one_move");
    let (b, ms) = board.moves_as(them);
    let mut out: Vec<(Kind, usize)> = vec![];
    if through_check != 0 && !ms.is_empty() && b.in_check(them) {
        let mut best: Option<Vec<(Kind, usize)>> = None;
        let mut kept: Option<Vec<(Kind, usize)>> = None;
        for r in ms {
            let ar = b.after_move(r);
            let after = ar.to_move(them);
            let mut here: Vec<(Kind, usize)> = vec![];
            if through_check == 2 {
                for g in gains_of(&b, &ar, them, me, &p.flags) {
                    add_unique(&mut here, g);
                }
            }
            let (ab, ams) = after.moves_as(them);
            for m in ams {
                for g in gains_of(&ab, &ab.after_move(m), them, me, &p.flags) {
                    add_unique(&mut here, g);
                }
            }
            if best.as_ref().is_none_or(|x| here.len() > x.len()) {
                best = Some(here.clone());
            }
            kept = Some(match kept {
                None => here.clone(),
                Some(k) => k.into_iter().filter(|g| here.contains(g)).collect(),
            });
        }
        return if through_check == 2 { best.unwrap_or_default() } else { kept.unwrap_or_default() };
    }
    for m in ms {
        for g in gains_of(&b, &b.after_move(m), them, me, &p.flags) {
            add_unique(&mut out, g);
        }
    }
    out
}

/// a board with them to move, its moves (plans.moves) and, once asked for, the gains of each: shared by every plan read on it
struct Theirs {
    b: Inner,
    ms: Vec<Mv>,
    gains: Vec<Option<Vec<(Kind, usize)>>>,   // (each move's gains once asked for: lazily, move by move, so a plan found there after a
}                                             //  few of their moves costs the gains of those few; bt, 2026-12-05)

impl Theirs {
    fn new(board: &Inner, them: bool) -> Theirs {
        let _t = timed("Theirs::new");
        let (b, ms) = board.moves_as(them);
        let n = ms.len();
        Theirs { b, ms, gains: vec![None; n] }
    }
    fn gain_at(&mut self, i: usize, them: bool, me: bool, f: &Flags) -> &Vec<(Kind, usize)> {
        if self.gains[i].is_none() {
            let b = &self.b;
            self.gains[i] = Some(gains_of(b, &b.after_move(self.ms[i]), them, me, f));
        }
        self.gains[i].as_ref().unwrap()
    }
    /// whether any move of theirs gains g (the same answer as all the gains computed, then searched)
    fn any_gains(&mut self, g: (Kind, usize), them: bool, me: bool, f: &Flags) -> bool {
        for i in 0..self.ms.len() {
            if self.gain_at(i, them, me, f).contains(&g) {
                return true;
            }
        }
        false
    }
}

/// plans.there: whether gain g is there for them to make in one move (them to move), on t (their board and moves)
fn there(g: (Kind, usize), t: &mut Theirs, them: bool, me: bool, p: &Params) -> bool {
    let _t = timed("there");
    let key = (t.b.hash, kind_ix(g.0) as u8, g.1 as u8, them, me);
    if let Some(v) = MEMO.with(|m| m.borrow().there.get(&key).copied()) {
        let _h = timed("there hit");
        return v;
    }
    let v = there_on(g, t, them, me, p);
    MEMO.with(|m| {
        let mut m = m.borrow_mut();
        if m.there.len() > 2_000_000 {
            m.there.clear();
        }
        m.there.insert(key, v);
    });
    v
}

fn there_on(g: (Kind, usize), t: &mut Theirs, them: bool, me: bool, p: &Params) -> bool {
    let (kind, s) = g;
    match kind {
        Kind::Pin | Kind::Discover | Kind::Promote | Kind::Via | Kind::Line | Kind::Tempo => t.any_gains(g, them, me, &p.flags),
        Kind::Piece => {
            let _t2 = timed("there.piece");
            let b = &t.b;
            if !b.is(s, me) {
                return false;
            }
            let pressed = b.press(them)[s] != 0;
            t.ms.iter().any(|&m| (m.to as usize == s || pressed) && !b.after_move(m).is(s, me))
        }
        _ => {
            let _t2 = timed("there.square");
            let b = &t.b;
            let kns = p.flags.king_no_square;
            for &m in &t.ms {
                if m.to as usize != s {
                    continue;
                }
                let c = b.after_move(m);
                if kns && c.pieces[s] == KING {
                    continue;
                }
                if c.landed_since(b, them) >> s & 1 != 0 && c.pressers_on(s, me, false) == 0   // (press_map's count on the one square asked:
                    && (kind == Kind::Square || c.pressers_on(s, them, false) != 0 || !c.reaches(me, s))   //  lib.rs pressers_on; bt, 2026-12-05)
                {
                    return true;
                }
            }
            if kind == Kind::Square && !b.leads_on_memo(s as u8, them, me, kns) {
                return t.ms.iter().any(|&m| b.after_move(m).leads_on(s as u8, them, me, kns));
            }
            false
        }
    }
}

fn touches(m: Mv, s: usize) -> bool {
    m.from as usize == s || m.to as usize == s
}

fn stalemates(b: &Inner, them: bool) -> bool {
    b.moves().is_empty() && !b.in_check(them)
}

/// their plans read square by square (plansworld.read_plans and read's plan section, as the plain build runs them): the plans that stand
/// (kind, square, doing: 1 stoppable, 2 unstoppable, 3 made), stalemate's doing, repetition's (None unread), and the squares of my plans
/// now their plan_stop regions name (myplans_read, my turn: MYPLAN_KINDS, promote)
struct PlanRead {
    plans: Vec<(Kind, usize, usize)>,
    stalemate: Option<usize>,
    repetition: Option<usize>,
    stop_promote: Vec<usize>,
}

fn plan_read(board: &Inner, me: bool, p: &Params, c: &Ctx) -> PlanRead {
    let _t = timed("plan_read");
    let them = !me;
    let through_check = c.plan_bits & 3;
    let kinds_mask = (c.plan_bits >> 2) & 0x1ff;
    let mut out = PlanRead { plans: vec![], stalemate: None, repetition: None, stop_promote: vec![] };
    let one: Vec<(Kind, usize)> = if kinds_mask == 0 {
        vec![]   // (no plan kind asked for: nothing read)
    } else {
        one_move(board, them, me, p, through_check).into_iter().filter(|g| kinds_mask >> kind_ix(g.0) & 1 != 0).collect()
    };
    if !one.is_empty() {
        let (b, mine) = board.moves_as(me);
        let mut afters: Vec<Option<Theirs>> = (0..mine.len()).map(|_| None).collect();   // (each move of mine's board for them, once)
        for &g in &one {
            let mut order: Vec<usize> = (0..mine.len()).collect();
            order.sort_by_key(|&i| if touches(mine[i], g.1) { 0 } else { 1 });
            let mut stop = false;
            for i in order {
                if afters[i].is_none() {
                    afters[i] = Some(Theirs::new(&b.after_move(mine[i]), them));
                }
                if !there(g, afters[i].as_mut().unwrap(), them, me, p) {
                    stop = true;
                    break;
                }
            }
            out.plans.push((g.0, g.1, if stop { 1 } else { 2 }));
        }
    }
    if p.flags.enable_read && board.in_check(me) && kinds_mask >> kind_ix(Kind::Via) & 1 != 0 {
        for t in bits(board.enabled(them, me, None, p.flags.enable_depth, &p.flags)) {
            out.plans.retain(|x| !(x.0 == Kind::Via && x.1 == t));
            out.plans.push((Kind::Via, t, 3));
        }
    }
    if c.plan_bits >> 16 & 1 != 0 {
        out.stalemate = Some(if board.turn == them && stalemates(board, them) {
            3
        } else {
            let (b, mine) = board.moves_as(me);
            if mine.is_empty() {
                0
            } else {
                let n = mine.iter().filter(|&&x| stalemates(&b.after_move(x), them)).count();
                if n == 0 { 0 } else if n == mine.len() { 2 } else { 1 }
            }
        });
    }
    if c.plan_bits >> 12 & 1 != 0 {
        out.repetition = Some(if reps_of(c, rep_hash(board)) >= 3 {
            3
        } else if !c.reps.iter().any(|x| x.1 >= 2) {
            0
        } else {
            let (b, mine) = board.moves_as(me);
            let mut bad = 0;
            for &x in &mine {
                let after = b.after_move(x);
                if reps_of(c, rep_hash(&after)) >= 2 {
                    bad += 1;
                    continue;
                }
                let (a2, theirs) = after.moves_as(them);
                if theirs.iter().any(|&y| reps_of(c, rep_hash(&a2.after_move(y))) >= 2) {
                    bad += 1;
                }
            }
            if bad == 0 { 0 } else if bad == mine.len() { 2 } else { 1 }
        });
    }
    if c.plan_bits >> 11 & 1 != 0 && board.turn == me {
        let tb = board.to_move(me);
        out.stop_promote = one_move(&tb, me, them, p, through_check).iter().filter(|g| g.0 == Kind::Promote).map(|g| g.1).collect();
    }
    out
}

/// the plan word P for the seat `me` (from plan_read)
fn plans_word(board: &Inner, me: bool, p: &Params, c: &Ctx) -> u64 {
    let kinds_mask = (c.plan_bits >> 2) & 0x1ff;
    let r = plan_read(board, me, p, c);
    let mut w = 0u64;
    let mut count = [0u32; 9];
    for &(k, _, d) in &r.plans {
        let i = kind_ix(k);
        w |= 1u64 << (i * 4 + d);
        count[i] += 1;
    }
    for i in 0..9 {
        if kinds_mask >> i & 1 != 0 && count[i] < 64 {
            w |= 1u64 << (i * 4);   // (the squares with no plan of that kind read "none")
        }
    }
    if let Some(d) = r.stalemate {
        w |= 1u64 << (36 + d);
    }
    if let Some(d) = r.repetition {
        w |= 1u64 << (40 + d);
    }
    let mut stops = (c.plan_bits >> 13) & 7;
    if !r.stop_promote.is_empty() {
        stops |= 1;
    }
    (0..3).filter(|i| stops >> i & 1 != 0).fold(w, |w, i| w | 1u64 << (44 + i))
}


// ---- press map, as bitsets (read_forces's pressure: press_map, need_kings false) --------------------------------------------------

fn press_bits(b: &Inner, colour: bool) -> ([u64; 64], u64) {
    let _t = timed("press_bits");
    let mut src = [0u64; 64];
    let mut to = 0u64;
    let t = b.turned(colour);
    for m in t.moves() {
        let (from, dest) = (m.from as usize, m.to as usize);
        let p = t.pieces[from];
        if p == PAWN && file(from) == file(dest) {
            continue;
        }
        if p == KING && (file(from) - file(dest)).abs() == 2 {
            continue;
        }
        src[dest] |= 1u64 << from;
        to |= 1u64 << dest;
    }
    (src, to)
}

fn count_pack(b: &Inner, c: &Ctx) -> u64 {
    let mut out = 0u64;
    for sq in 0..64 {
        let k = if c.kind[sq] != 0 { c.kind[sq] } else { b.pieces[sq] };
        if b.pieces[sq] != 0 && k != 0 && (k as usize) <= N_KIND {
            let slot = (if b.colors[sq] { 0 } else { N_KIND }) + (k as usize - 1);
            out += 1u64 << (slot * 5);
        }
    }
    out
}

fn count_min(a: u64, b: u64) -> u64 {
    let mut out = 0u64;
    for slot in 0..2 * N_KIND {
        let (x, y) = ((a >> (slot * 5)) & 31, (b >> (slot * 5)) & 31);
        out |= x.min(y) << (slot * 5);
    }
    out
}

const PIECE_VALUES: [i64; 7] = [0, 1, 3, 3, 5, 9, 0];   // rustboard.PIECE_VALUES
const DIR8: [(i8, i8); 8] = [(0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1), (-1, 0), (-1, 1)];   // n ne e se s sw w nw
const KNIGHT_J: [(i8, i8); 8] = [(1, 2), (2, 1), (2, -1), (1, -2), (-1, -2), (-2, -1), (-2, 1), (-1, 2)];

#[inline]
fn rel(sq: usize, me: bool) -> usize {
    if me { sq } else { sq ^ 56 }
}

fn at8(f: i8, r: i8) -> Option<usize> {
    if (0..8).contains(&f) && (0..8).contains(&r) { Some((r * 8 + f) as usize) } else { None }
}

/// strategic.endgame_for: the other side has no piece but its king and pawns
fn endgame_for(b: &Inner, me: bool) -> bool {
    !(0..64).any(|q| matches!(b.pieces[q], KNIGHT | BISHOP | ROOK | QUEEN) && b.colors[q] != me)
}

/// strategic.region_of, by index (see STRIDE's S1)
fn region_of(rsq: usize) -> usize {
    let (f, r) = (rsq % 8, rsq / 8);
    let name_core = matches!((f, r), (3, 3) | (3, 4) | (4, 3) | (4, 4));
    if name_core {
        return 0;
    }
    let ring = matches!((f, r), (2, 2) | (3, 2) | (4, 2) | (5, 2) | (2, 5) | (3, 5) | (4, 5) | (5, 5) | (2, 3) | (2, 4) | (5, 3) | (5, 4));
    if ring {
        return 1;
    }
    let own = r <= 3;
    match f {
        0 | 1 => if own { 2 } else { 3 },
        6 | 7 => if own { 4 } else { 5 },
        _ => if own { 6 } else { 7 },
    }
}

/// strategic.readings (+ promo_readings, pawn_readings), material and the ratio, packed into S1..S5
fn strategic(b: &Inner, me: bool, p: &Params, c: &Ctx) -> [u64; 5] {
    let _t = timed("strategic");
    let mut s = [0u64; 5];
    let pm = b.press(me);
    let pt = b.press(!me);
    // centre
    let mut counts = [[0u32; 2]; 8];
    for sq in 0..64 {
        let (m, t) = (pm[sq] != 0, pt[sq] != 0);
        if m == t {
            continue;
        }
        let reg = region_of(rel(sq, me));
        if c.center_mask >> reg & 1 != 0 {
            counts[reg][if m { 0 } else { 1 }] += 1;
        }
    }
    for reg in 0..8 {
        if c.center_mask >> reg & 1 == 0 {
            continue;
        }
        let [mi, th] = counts[reg];
        let d = if mi > th { 0 } else if th > mi { 2 } else { 1 };
        s[0] |= 1u64 << (reg * 3 + d);
    }
    // king zone
    let king = b.king_sq(me);
    for (d, &(df, dr)) in DIR8.iter().enumerate() {
        let mut doing = 3;   // none
        if let Some(k) = king {
            if let Some(sq) = at8(file(k) + df, (k / 8) as i8 + dr * if me { 1 } else { -1 }) {
                doing = if pt[sq] == 0 { 0 } else if pm[sq] & !(1u64 << k) != 0 { 1 } else { 2 };
            }
        }
        s[1] |= 1u64 << (d * 4 + doing);
    }
    // development of the minor pieces' starting squares, castling
    for (h, &home) in [1usize, 2, 5, 6].iter().enumerate() {
        let sq = rel(home, me);
        let minor = (b.pieces[sq] == KNIGHT || b.pieces[sq] == BISHOP) && b.colors[sq] == me;
        s[0] |= 1u64 << (27 + h * 2 + if minor { 1 } else { 0 });
    }
    let castled = if p.on(EX_CASTLING_BY_MOVE) { c.castled } else { king.is_some_and(|k| matches!(rel(k, me), 6 | 2)) };
    let rights = b.castling & if me { 3 } else { 12 } != 0;
    s[0] |= 1u64 << (24 + if castled { 0 } else if rights { 1 } else { 2 });
    // material (warpworld.read: White's less Black's, less the start's) and the ratio's state (the world's record)
    let m: i64 = (0..64).filter(|&q| b.pieces[q] != 0).map(|q| PIECE_VALUES[b.pieces[q] as usize] * if b.colors[q] { 1 } else { -1 }).sum::<i64>()
        - c.start_material;
    s[0] |= 1u64 << (35 + if m > 0 { 0 } else if m < 0 { 1 } else { 2 });
    s[0] |= 1u64 << (38 + if c.ratio_new { 1 } else { 0 });
    // pawn structure
    if p.on(EX_PAWNS) {
        let mine: Vec<(i32, i32)> = (0..64).filter(|&q| b.pieces[q] == PAWN && b.colors[q] == me).map(|q| ((q % 8) as i32, (rel(q, me) / 8) as i32)).collect();
        let theirs: Vec<(i32, i32)> = (0..64).filter(|&q| b.pieces[q] == PAWN && b.colors[q] != me).map(|q| ((q % 8) as i32, (rel(q, me) / 8) as i32)).collect();
        for f in 0..8i32 {
            let ranks: Vec<i32> = mine.iter().filter(|x| x.0 == f).map(|x| x.1).collect();
            if ranks.is_empty() {
                continue;
            }
            let state = if ranks.len() >= 2 {
                0
            } else {
                let r = ranks[0];
                let near: Vec<&(i32, i32)> = mine.iter().filter(|x| (x.0 - f).abs() == 1).collect();
                if near.is_empty() {
                    1
                } else {
                    let ahead_attacked = theirs.iter().any(|x| (x.0 - f).abs() == 1 && x.1 == r + 2);
                    let guard_possible = near.iter().any(|x| x.1 <= r);
                    if ahead_attacked && !guard_possible {
                        2
                    } else if !theirs.iter().any(|x| (x.0 - f).abs() <= 1 && x.1 > r) {
                        3
                    } else if near.iter().any(|x| x.1 == r - 1) {
                        4
                    } else {
                        5
                    }
                }
            };
            s[2] |= 1u64 << (f as usize * 6 + state);
        }
    }
    // the pawns' way to promotion against a lone king
    if p.on(EX_PROMO) && endgame_for(b, me) {
        let mut top = [-1i32; 8];
        for q in 0..64 {
            if b.pieces[q] == PAWN && b.colors[q] == me {
                top[q % 8] = top[q % 8].max((rel(q, me) / 8) as i32);
            }
        }
        for f in 0..8 {
            if top[f] < 0 {
                continue;
            }
            for r in 2..7 {
                let bit = 1u64 << (f * 5 + (r - 2) as usize);
                if top[f] >= r { s[3] |= bit } else { s[4] |= bit }
            }
        }
    }
    s
}

/// One position read for the seat `me` (see STRIDE). The seat's own pieces read their bearing as plansworld does (bearings_read); the
/// other side's as read_forces does; the masks by each piece's id kind.
fn read_for(b: &Inner, me: bool, p: &Params, c: &Ctx) -> [u64; STRIDE] {
    let _t = timed("read_for");
    let mut out = [0u64; STRIDE];
    let (sw, tw) = press_bits(b, true);
    let (sb, tb) = press_bits(b, false);
    let src = [sw, sb];
    let to = [tw, tb];
    let ways_read = p.on(EX_BLOCKS) && !(p.on(EX_ENDGAME_NO_WAYS) && endgame_for(b, me));
    for sq in 0..64usize {
        let pc = b.pieces[sq];
        if pc == 0 || (pc as usize) > N_KIND {
            continue;
        }
        let k = if c.kind[sq] != 0 { c.kind[sq] } else { pc };
        let col = b.colors[sq];
        let side = if col { 0 } else { 1 };
        let bit = 1u64 << sq;
        let bearing = if col == me && p.on(EX_BEARINGS) {
            let e = effective_bearing(b, sq, me, p);
            if p.on(EX_TRAPPED_ANY) && p.on(EX_TRAPPED_STATIC) && b.turn == me && pc != PAWN && pc != KING && (e == D_FREE || e == D_PRESSED)
                && trapped_by_forces(&b.to_move(!me), sq, me)
            {
                D_TRAPPED   // (plansworld.read_forces: a piece they could trap were I to pass)
            } else {
                e
            }
        } else {
            let on_it = to[1 - side] & bit != 0;
            if !on_it { D_FREE } else if b.attacked_by(sq, col) { D_PRESSED } else { D_HANGING }
        };
        out[ix(bearing, col, k)] |= bit;
        let mut presses_enemy = false;
        let mut alone = false;
        for t in bits(to[side]) {
            if src[side][t] & bit != 0 && b.pieces[t] != 0 && b.colors[t] != col {
                presses_enemy = true;
                if src[side][t].count_ones() == 1 {
                    alone = true;
                }
            }
        }
        out[ix(if presses_enemy { D_PRESSING } else { D_IDLE }, col, k)] |= bit;
        let owns = c.home[sq] != 255 && c.owns >> c.home[sq] & 1 != 0;
        out[ix(if owns { D_OWNS } else if !presses_enemy { D_NONE } else if alone { D_ALONE } else { D_SHARED }, col, k)] |= bit;
        if p.on(EX_DEVELOP) && c.home[sq] != 255 {
            out[ix(if c.home[sq] as usize == sq { D_HOME } else { D_DEVELOPED }, col, k)] |= bit;
        }
        if ways_read {
            let (f0, r0) = (file(sq), (sq / 8) as i8);
            let ways: Vec<(i8, i8)> = match pc {
                KNIGHT => KNIGHT_J.to_vec(),
                PAWN => vec![(0, if col { 1 } else { -1 })],
                ROOK => DIR8.iter().copied().filter(|d| d.0 == 0 || d.1 == 0).collect(),
                BISHOP => DIR8.iter().copied().filter(|d| d.0 != 0 && d.1 != 0).collect(),
                _ => DIR8.to_vec(),
            };
            for (dx, dy) in ways {
                if let Some(t) = at8(f0 + dx, r0 + dy) {
                    let blocked = b.pieces[t] != 0 && (b.colors[t] == col || pc == PAWN);
                    out[ix(if blocked { D_WAY_BLOCKED } else { D_WAY_OPEN }, col, k)] |= bit;
                }
            }
        }
    }
    for f in 0..8u64 {
        let file_mask = 0x0101_0101_0101_0101u64 << f;
        if (tw & file_mask).count_ones() >= FILE_PRESSED {
            out[N_MASK] |= 1 << f;
        }
        if (tb & file_mask).count_ones() >= FILE_PRESSED {
            out[N_MASK + 1] |= 1 << f;
        }
    }
    out[N_MASK + 2] = count_pack(b, c);
    let st = strategic(b, me, p, c);
    out[N_MASK + 3..N_MASK + 8].copy_from_slice(&st);
    out[N_MASK + 8] = plans_word(b, me, p, c);
    out
}

/// this position read for the seat `me` (ctx: see unpack)
pub fn read(b: &Inner, me: bool, ctx: &[u64]) -> [u64; STRIDE] {
    memo_for((ctx[0] as u32, ctx[1] as u32, ctx[2] as u32, ctx[3] as u32));
    let (p, c) = unpack(ctx);
    read_for(b, me, &p, &c)
}

/// For every legal move (in moves()'s order), the seat the side to move: the move packed (from | to << 8 | promo << 16), the position
/// after it read, and its every reply read and OR-ed (counts: the least). A move with no reply: zeros for the replies.
/// one move of mine: the leaf's reading and the OR of every reply's (the counts: the least)
fn move_read(b: &Inner, m: Mv, me: bool, p: &Params, c0: &Ctx, ctx: &[u64]) -> ([u64; STRIDE], [u64; STRIDE]) {
    memo_for((ctx[0] as u32, ctx[1] as u32, ctx[2] as u32, ctx[3] as u32));   // (each thread's memo)
    let c1 = carry(c0, b, m);
    let a = b.after_move(m);
    let after = read_for(&a, me, p, &c1);
    let mut any = [0u64; STRIDE];
    let replies = a.moves();
    if !replies.is_empty() {
        any[N_MASK + 2] = u64::MAX;
        for r in replies {
            let c2 = carry(&c1, &a, r);
            let x = read_for(&a.after_move(r), me, p, &c2);
            for i in 0..STRIDE {
                if i == N_MASK + 2 {
                    any[i] = count_min(any[i], x[i]);
                } else {
                    any[i] |= x[i];
                }
            }
        }
    }
    (after, any)
}

/// the threads a reading spreads my moves over: BT_RUST_THREADS (1: as before)
fn threads() -> usize {
    std::env::var("BT_RUST_THREADS").ok().and_then(|v| v.parse::<usize>().ok()).unwrap_or(1).max(1)
}

pub fn move_gerunds(b: &Inner, ctx: &[u64]) -> Vec<u64> {
    memo_for((ctx[0] as u32, ctx[1] as u32, ctx[2] as u32, ctx[3] as u32));
    let (p, c0) = unpack(ctx);
    let me = b.turn;
    let moves = b.moves();
    let n = threads().min(moves.len().max(1));
    let reads: Vec<([u64; STRIDE], [u64; STRIDE])> = if n <= 1 {
        moves.iter().map(|&m| move_read(b, m, me, &p, &c0, ctx)).collect()
    } else {
        let per = moves.len().div_ceil(n);
        std::thread::scope(|s| {
            let handles: Vec<_> = moves
                .chunks(per)
                .map(|chunk| {
                    let (p, c0) = (&p, &c0);
                    s.spawn(move || chunk.iter().map(|&m| move_read(b, m, me, p, c0, ctx)).collect::<Vec<_>>())
                })
                .collect();
            handles.into_iter().flat_map(|h| h.join().expect("a reading thread failed")).collect()
        })
    };
    let mut out = Vec::with_capacity(moves.len() * (1 + 2 * STRIDE));
    for (m, (after, any)) in moves.iter().zip(reads) {
        out.push(m.from as u64 | (m.to as u64) << 8 | (m.promo as u64) << 16);
        out.extend_from_slice(&after);
        out.extend_from_slice(&any);
    }
    out
}

// ---- coverage (plansworld.coverage, uncovered_sets, cover_doing, read_covers) and the structures (structures.made_counts) -------------

/// plansworld.coverage: their stoppable one-move piece plans (COVER_KINDS), and for each move of mine the plans it ends (as squares)
fn coverage(board: &Inner, me: bool, p: &Params, c: &Ctx) -> (Vec<usize>, Vec<u64>) {
    let them = !me;
    let one: Vec<usize> = one_move(board, them, me, p, c.plan_bits & 3).into_iter().filter(|g| g.0 == Kind::Piece).map(|g| g.1).collect();
    if one.len() < 2 {
        let mut v = one;
        v.sort();
        return (v, vec![]);
    }
    let (b, mine) = board.moves_as(me);
    let stops: Vec<u64> = mine.iter().map(|&x| {
        let mut t = Theirs::new(&b.after_move(x), them);
        one.iter().filter(|&&s| !there((Kind::Piece, s), &mut t, them, me, p)).fold(0u64, |m, &s| m | 1u64 << s)
    }).collect();
    let mut stoppable: Vec<usize> = one.into_iter().filter(|&s| stops.iter().any(|m| m >> s & 1 != 0)).collect();
    stoppable.sort();
    (stoppable, stops)
}

/// plansworld.uncovered_sets: the smallest sets (two or three) of stoppable plans no single move ends together
fn uncovered_sets(stoppable: &[usize], stops: &[u64]) -> Vec<Vec<usize>> {
    let covered = |t: u64| stops.iter().any(|s| t & !s == 0);
    let bit = |x: usize| 1u64 << x;
    let mut out = vec![];
    let n = stoppable.len();
    for i in 0..n {
        for j in i + 1..n {
            if !covered(bit(stoppable[i]) | bit(stoppable[j])) {
                out.push(vec![stoppable[i], stoppable[j]]);
            }
        }
    }
    for i in 0..n {
        for j in i + 1..n {
            for k in j + 1..n {
                let (a, b_, d) = (bit(stoppable[i]), bit(stoppable[j]), bit(stoppable[k]));
                if !covered(a | b_ | d) && covered(a | b_) && covered(a | d) && covered(b_ | d) {
                    out.push(vec![stoppable[i], stoppable[j], stoppable[k]]);
                }
            }
        }
    }
    out
}

fn cover_name(members: &[usize]) -> String {
    let mut names: Vec<String> = members.iter().map(|&s| format!("plan_piece_{}", sq_name(s))).collect();
    names.sort();
    format!("cover_{}", names.join("_and_"))
}

/// plansworld.read_covers on a board: every set named (the world's, and the uncovered ones found now: with `my_moves`, my turn, also the
/// sets a move of mine would uncover) -> (name, doing)
fn covers_read(board: &Inner, me: bool, p: &Params, c: &Ctx, my_moves: bool) -> Vec<(String, &'static str)> {
    let _t = timed("covers_read");
    let (stoppable, stops) = coverage(board, me, p, c);
    let mut named: Vec<Vec<usize>> = c.covers.clone();
    let mut add = |t: Vec<usize>, named: &mut Vec<Vec<usize>>| {
        let n = cover_name(&t);
        if !named.iter().any(|x| cover_name(x) == n) {
            named.push(t);
        }
    };
    for t in uncovered_sets(&stoppable, &stops) {
        add(t, &mut named);
    }
    if my_moves && board.turn == me {
        let (b, mine) = board.moves_as(me);
        for x in mine {
            let (st2, sp2) = coverage(&b.after_move(x), me, p, c);
            for t in uncovered_sets(&st2, &sp2) {
                add(t, &mut named);
            }
        }
    }
    let stop_mask: u64 = stoppable.iter().fold(0, |m, &s| m | 1u64 << s);
    named.iter().map(|t| {
        let tm = t.iter().fold(0u64, |m, &s| m | 1u64 << s);
        let doing = if tm & !stop_mask != 0 { "none" } else if stops.iter().any(|s| tm & !s == 0) { "covered" } else { "uncovered" };
        (cover_name(t), doing)
    }).collect()
}

const STRUCT_NAMES: [&str; 7] = ["waking", "spending", "swinging", "seizing", "inviting", "inviting_by_capture", "quiet_growth"];

/// structures.piece_states: square -> (pressing, unique: 0 none 1 alone 2 shared 3 owns) for colour's pieces (plans.press)
fn piece_states(b: &Inner, colour: bool, owns: u64) -> Vec<(usize, bool, u8)> {
    let pr = b.press(colour);
    let mut out = vec![];
    for sq in 0..64 {
        if b.pieces[sq] == 0 || b.colors[sq] != colour {
            continue;
        }
        let targets: Vec<usize> = (0..64).filter(|&t| pr[t] >> sq & 1 != 0 && b.pieces[t] != 0 && b.colors[t] != colour).collect();
        let un = if owns >> sq & 1 != 0 { 3 } else if targets.is_empty() { 0 } else if targets.iter().any(|&t| pr[t].count_ones() == 1) { 1 } else { 2 };
        out.push((sq, !targets.is_empty(), un));
    }
    out
}

/// structures.made_counts: the structures the seat's move made, each its count -> mask of the ones made (count > 0)
fn structs_made(before: &Inner, after: &Inner, m: Mv, me: bool, c: &Ctx, plans_before: &[(usize, usize)], plans_after: &[(usize, usize)]) -> u32 {
    let them = !me;
    let capture = after.occ[them as usize].count_ones() < before.occ[them as usize].count_ones();
    let (from, to) = (m.from as usize, m.to as usize);
    let follow = |sq: usize| if sq == from { to } else { sq };
    let owns_before: u64 = (0..64).filter(|&sq| c.home[sq] != 255 && c.owns >> c.home[sq] & 1 != 0).fold(0, |a, sq| a | 1u64 << sq);
    let mut owns_after: u64 = bits(owns_before).fold(0, |a, sq| a | 1u64 << follow(sq));
    if capture {
        owns_after |= 1u64 << to;
    }
    let m0 = piece_states(before, me, owns_before);
    let m1 = piece_states(after, me, owns_after);
    let t0 = piece_states(before, them, owns_before);
    let t1 = piece_states(after, them, owns_after);
    let find = |v: &Vec<(usize, bool, u8)>, sq: usize| v.iter().find(|x| x.0 == sq).copied();
    let mine: Vec<((usize, bool, u8), (usize, bool, u8))> = m0.iter().filter_map(|a| find(&m1, follow(a.0)).map(|b| (*a, b))).collect();
    let theirs: Vec<((usize, bool, u8), (usize, bool, u8))> = t0.iter().filter_map(|a| find(&t1, a.0).map(|b| (*a, b))).collect();
    let mine_start = mine.iter().filter(|(a, b)| !a.1 && b.1).count();
    let mine_stop = mine.iter().filter(|(a, b)| a.1 && !b.1).count();
    let woke = theirs.iter().filter(|(a, b)| !a.1 && b.1).count();
    let their_stop = theirs.iter().filter(|(a, b)| a.1 && !b.1).count();
    let seize_mine = mine.iter().filter(|(a, b)| (a.2 == 0 || a.2 == 2) && b.2 == 1).count();
    let seize_theirs = theirs.iter().filter(|(a, b)| a.2 == 1 && (b.2 == 0 || b.2 == 2)).count();
    let invite = plans_after.iter().filter(|(sq, d)| (*d == 1 || *d == 2) && plans_before.iter().find(|x| x.0 == *sq).is_none_or(|x| x.1 == 0)).count();
    let counts = [if capture { woke } else { 0 }, if capture { mine_stop } else { 0 },
                  if mine_start > 0 && their_stop > 0 { mine_start + their_stop } else { 0 },
                  if seize_mine > 0 && seize_theirs > 0 { seize_mine + seize_theirs } else { 0 },
                  invite, if capture { invite } else { 0 }, if !capture && invite == 0 { mine_start } else { 0 }];
    counts.iter().enumerate().filter(|(_, n)| **n > 0).fold(0u32, |a, (i, _)| a | 1 << i)
}

fn piece_plans(r: &PlanRead) -> Vec<(usize, usize)> {
    r.plans.iter().filter(|x| x.0 == Kind::Piece).map(|x| (x.1, x.2)).collect()
}

// ---- the world's reading region by region (WarpWorld.read -> plansworld.read_forces's `shown`), named as the world names them ----------
//
// For the register's own reading of a position (the binding tournament's leaves): every region the plain build's world shows, as
// "name=doing" lines, but the ones the board can't give and the caller adds as the world does: the king's danger (Stockfish), forced_mate
// (the world's mate record), coverage and the structures (part 1b), the plan_stop regions the world made earlier.

const KIND_NAMES: [&str; 7] = ["", "pawn", "knight", "bishop", "rook", "queen", "king"];
const DOING_NAMES: [&str; 19] = ["free", "pressed", "hanging", "pressing", "idle", "alone", "shared", "none", "pinned", "xrayed", "traded",
                                 "trading", "forkable", "trapped", "owns", "home", "developed", "open", "blocked"];
const PLAN_NAMES: [&str; 9] = ["piece", "square", "outpost", "pin", "discover", "promote", "via", "line", "tempo"];
const CENTER_NAMES: [&str; 8] = ["core", "ring", "queen_flank_own", "queen_flank_theirs", "king_flank_own", "king_flank_theirs", "middle_own",
                                 "middle_theirs"];
const DIR_NAMES: [&str; 8] = ["n", "ne", "e", "se", "s", "sw", "w", "nw"];
const PAWN_NAMES: [&str; 6] = ["doubled", "isolated", "backward", "passed", "chained", "plain"];
const PLAN_DOINGS: [&str; 4] = ["none", "stoppable", "unstoppable", "made"];

fn sq_name(sq: usize) -> String {
    format!("{}{}", (b'a' + (sq % 8) as u8) as char, sq / 8 + 1)
}

fn id_of(white: bool, kind: u8, home: u8) -> String {
    format!("{}_{}_{}", if white { "white" } else { "black" }, KIND_NAMES[kind as usize], sq_name(home as usize))
}

fn way_name(dx: i8, dy: i8) -> String {
    if dx.abs() == 2 || dy.abs() == 2 {
        format!("{}{}{}{}", if dy > 0 { "n" } else { "s" }, dy.abs(), if dx > 0 { "e" } else { "w" }, dx.abs())
    } else {
        DIR_NAMES[DIR8.iter().position(|d| *d == (dx, dy)).unwrap()].to_string()
    }
}

/// the position's reading for the seat `me`, as "name=doing" lines (see above)
fn shown_for(b: &Inner, me: bool, p: &Params, c: &Ctx) -> String {
    let mut out = String::with_capacity(16384);
    let mut put = |k: &str, v: &str| {
        out.push_str(k);
        out.push('=');
        out.push_str(v);
        out.push('\n');
    };
    let bits = read_for(b, me, p, c);
    // the pieces: present (and the taken ones captured), bearing, exerting, unique, developed, ways
    for &(white, kind, home) in &c.captured {
        put(&id_of(white, kind, home), "captured");
    }
    let ways_read = p.on(EX_BLOCKS) && !(p.on(EX_ENDGAME_NO_WAYS) && endgame_for(b, me));
    for sq in 0..64usize {
        if b.pieces[sq] == 0 || c.home[sq] == 255 {
            continue;
        }
        let (col, k) = (b.colors[sq], c.kind[sq]);
        let id = id_of(col, k, c.home[sq]);
        put(&id, "present");
        let mut slot = |d: usize| bits[ix(d, col, k)] >> sq & 1 != 0;
        let bearing = [D_FREE, D_PRESSED, D_HANGING, D_PINNED, D_XRAYED, D_TRADED, D_TRADING, D_FORKABLE, D_TRAPPED].into_iter().find(|&d| slot(d));
        if let Some(d) = bearing {
            put(&format!("{id}_bearing"), DOING_NAMES[d]);
        }
        put(&format!("{id}_exerting"), if slot(D_PRESSING) { "pressing" } else { "idle" });
        let u = [D_OWNS, D_ALONE, D_SHARED, D_NONE].into_iter().find(|&d| slot(d)).unwrap_or(D_NONE);
        put(&format!("{id}_unique"), DOING_NAMES[u]);
        if p.on(EX_DEVELOP) {
            put(&format!("{id}_developed"), if c.home[sq] as usize == sq { "home" } else { "developed" });
        }
        if ways_read {
            let pc = b.pieces[sq];
            let (f0, r0) = (file(sq), (sq / 8) as i8);
            let ways: Vec<(i8, i8)> = match pc {
                KNIGHT => KNIGHT_J.to_vec(),
                PAWN => vec![(0, if col { 1 } else { -1 })],
                ROOK => DIR8.iter().copied().filter(|d| d.0 == 0 || d.1 == 0).collect(),
                BISHOP => DIR8.iter().copied().filter(|d| d.0 != 0 && d.1 != 0).collect(),
                _ => DIR8.to_vec(),
            };
            for (dx, dy) in ways {
                if let Some(t) = at8(f0 + dx, r0 + dy) {
                    let blocked = b.pieces[t] != 0 && (b.colors[t] == col || pc == PAWN);
                    let v = if !blocked {
                        "open".to_string()
                    } else if c.home[t] != 255 {
                        format!("blocked_by_{}", id_of(b.colors[t], c.kind[t], c.home[t]))
                    } else {
                        "blocked_by_a piece".to_string()
                    };
                    put(&format!("{id}_way_{}", way_name(dx, dy)), &v);
                }
            }
        }
    }
    // the files, material, the ratio
    for f in 0..8 {
        let (w_, k_) = (bits[N_MASK] >> f & 1 != 0, bits[N_MASK + 1] >> f & 1 != 0);
        put(&format!("file_{}", (b'a' + f as u8) as char), if w_ && k_ { "contested" } else if w_ { "white" } else if k_ { "black" } else { "open" });
    }
    let s1 = bits[N_MASK + 3];
    put("material", ["up", "down", "even"][(0..3).find(|d| s1 >> (35 + d) & 1 != 0).unwrap()]);
    // their plans, every kind read on every square
    let r = plan_read(b, me, p, c);
    let kinds_mask = (c.plan_bits >> 2) & 0x1ff;
    for (i, name) in PLAN_NAMES.iter().enumerate() {
        if kinds_mask >> i & 1 == 0 {
            continue;
        }
        for sq in 0..64 {
            let d = r.plans.iter().find(|x| kind_ix(x.0) == i && x.1 == sq).map_or(0, |x| x.2);
            put(&format!("plan_{name}_{}", sq_name(sq)), PLAN_DOINGS[d]);
        }
    }
    put("plan_stalemate", PLAN_DOINGS[r.stalemate.unwrap_or(0)]);
    if let Some(d) = r.repetition {
        put("plan_repetition", PLAN_DOINGS[d]);
    }
    for sq in &r.stop_promote {
        put(&format!("plan_stoppromote_{}", sq_name(*sq)), "none");
    }
    put("standing_ratio", if c.ratio_new { "new" } else { "none" });
    // the strategic regions
    for (i, name) in CENTER_NAMES.iter().enumerate() {
        if let Some(d) = (0..3).find(|d| s1 >> (i * 3 + d) & 1 != 0) {
            put(&format!("center_{name}"), ["mine", "even", "theirs"][d]);
        }
    }
    let s2 = bits[N_MASK + 4];
    let (mut pressed, mut exposed) = (0, 0);
    for (i, name) in DIR_NAMES.iter().enumerate() {
        let d = (0..4).find(|d| s2 >> (i * 4 + d) & 1 != 0).unwrap_or(3);
        put(&format!("kingzone_{name}"), ["safe", "guarded", "exposed", "none"][d]);
        pressed += (d == 1 || d == 2) as u32;
        exposed += (d == 2) as u32;
    }
    for (h, home) in ["b1", "c1", "f1", "g1"].iter().enumerate() {
        put(&format!("dev_{home}"), if s1 >> (27 + h * 2 + 1) & 1 != 0 { "home" } else { "developed" });
    }
    put("castling", ["castled", "rights", "lost"][(0..3).find(|d| s1 >> (24 + d) & 1 != 0).unwrap()]);
    let (s3, s4, s5) = (bits[N_MASK + 5], bits[N_MASK + 6], bits[N_MASK + 7]);
    for f in 0..8 {
        for r_ in 2..7 {
            let i = f * 5 + (r_ - 2);
            if s4 >> i & 1 != 0 || s5 >> i & 1 != 0 {
                put(&format!("promo_{}", sq_name(rel(r_ * 8 + f, me))), if s4 >> i & 1 != 0 { "reached" } else { "ahead" });
            }
        }
        if let Some(d) = (0..6).find(|d| s3 >> (f * 6 + d) & 1 != 0) {
            put(&format!("pawns_{}", (b'a' + f as u8) as char), PAWN_NAMES[d]);
        }
    }
    put("pressure_kingzone", if exposed >= 2 { "besieged" } else if exposed == 1 || pressed >= 3 { "threatened" } else if pressed > 0 { "pressed" } else { "quiet" });
    if p.on(EX_COVERS) {
        for (name, doing) in covers_read(b, me, p, c, true) {
            put(&name, doing);
        }
    }
    if p.on(EX_STRUCTURES) {
        for (i, name) in STRUCT_NAMES.iter().enumerate() {
            put(&format!("struct_{name}"), if c.structs >> i & 1 != 0 { name } else { "none" });
        }
    }
    out
}

/// this position's reading for the seat `me` (ctx: see unpack)
pub fn shown(b: &Inner, me: bool, ctx: &[u64]) -> String {
    memo_for((ctx[0] as u32, ctx[1] as u32, ctx[2] as u32, ctx[3] as u32));
    let (p, c) = unpack(ctx);
    shown_for(b, me, &p, &c)
}

/// every legal move's leaf read for the seat (the side to move), the world as GameWorld.play leaves it (identities, captures, repetitions
/// carried): "move uci\n" then its lines, the leaves separated by "\x1e"
pub fn move_shown(b: &Inner, ctx: &[u64]) -> String {
    memo_for((ctx[0] as u32, ctx[1] as u32, ctx[2] as u32, ctx[3] as u32));
    let (p, c0) = unpack(ctx);
    let me = b.turn;
    let mut out = String::new();
    let before_plans = if p.on(EX_STRUCTURES) { piece_plans(&plan_read(b, me, &p, &c0)) } else { vec![] };
    for m in b.moves() {
        let mut c1 = carry(&c0, b, m);
        let a = b.after_move(m);
        if p.on(EX_STRUCTURES) {   // (PlansWorld.play: the seat's move's structures, from the boards and its piece plans before and after)
            c1.structs = structs_made(b, &a, m, me, &c0, &before_plans, &piece_plans(&plan_read(&a, me, &p, &c1)));
        }
        out.push_str(&sq_name(m.from as usize));
        out.push_str(&sq_name(m.to as usize));
        if m.promo != 0 {
            out.push(['n', 'b', 'r', 'q'][(m.promo - 2) as usize]);
        }
        out.push('\n');
        out.push_str(&shown_for(&a, me, &p, &c1));
        out.push('\x1e');
    }
    out
}
