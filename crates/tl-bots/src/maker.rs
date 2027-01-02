//! Works at a bench, or builds a base, deciding only from what the server last said. Uses only `tl_core::msg`.
//! A line that drops may or may not have carried the last request, so after each cut it looks again first.

use crate::link::{Incoming, Link};
use tl_core::{make::*, msg::*, TICK_HZ};

const SCRAP: &str = "scrap";
pub const WIRE: &str = "copper_wire";
/// Kilograms in one order of six batches, and in a crate of wire.
const ORDER: i64 = 300;
const CRATE: i64 = 120;
/// What gets built, and where on the plot.
pub const PLAN: [(&str, i32, i32); 2] = [("tent", 8, 8), ("wind_tower", 5, 8)];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Trade {
    /// Draws all its scrap into wire, and packs that into its ship.
    Bench,
    /// Claims the ground it stands on and builds [`PLAN`].
    Base,
}

pub struct Maker {
    pub trade: Trade,
    pub done: bool,
    pub faults: Vec<String>,
    open: bool,
    bases: Option<usize>,
    base: Option<BaseView>,
    bench: Option<BenchView>,
    /// The request on its way, when it was sent, and whether news answers it rather than the reply.
    pending: Option<(u32, u64, bool)>,
    /// Nothing to do before this tick.
    rest: u64,
}

impl Maker {
    pub fn new(trade: Trade) -> Self {
        Self { trade, done: false, faults: vec![], open: false, bases: None, base: None, bench: None, pending: None, rest: 0 }
    }

    fn forget(&mut self) {
        (self.bases, self.base, self.bench) = (None, None, None);
    }

    pub fn step(&mut self, now: u64, link: &mut impl Link) {
        if !link.connected() {
            self.forget();
            (self.open, self.pending) = (false, None);
            link.connect();
            return;
        }
        for m in link.poll() {
            self.learn(now, m);
        }
        if self.pending.is_some_and(|(_, since, _)| now > since + 20 * u64::from(TICK_HZ)) {
            self.faults.push("no answer in 20 s".into());
            self.pending = None;
        }
        if !self.open || self.done || self.pending.is_some() || now < self.rest {
            return;
        }
        let ask = match self.trade {
            Trade::Bench => self.at_bench(now),
            Trade::Base => self.at_base(now),
        };
        if let Some(ask) = ask {
            let looks = matches!(ask, MakeAsk::Bench | MakeAsk::Base | MakeAsk::Mine);
            self.forget_if(!looks);
            self.pending = Some((link.request(Action::Make(ask)), now, looks));
        }
    }

    fn forget_if(&mut self, changes: bool) {
        if changes {
            self.forget();
        }
    }

    /// Looks again in ten seconds.
    fn wait(&mut self, now: u64) -> Option<MakeAsk> {
        self.rest = now + 10 * u64::from(TICK_HZ);
        self.forget();
        None
    }

    fn at_bench(&mut self, now: u64) -> Option<MakeAsk> {
        let Some(b) = &self.bench else { return Some(MakeAsk::Bench) };
        let kg = |good: &str| b.goods.iter().find(|h| h.good == good).map_or(0, |h| h.kg);
        let scrap: Vec<_> = b.crates.iter().filter(|c| c.good == SCRAP).map(|c| c.item).collect();
        if !scrap.is_empty() {
            return Some(MakeAsk::Bring { items: scrap });
        }
        if let Some(o) = b.orders.iter().find(|o| o.left == 0 && o.waits == 0) {
            return Some(MakeAsk::Collect { order: o.id });
        }
        if kg(WIRE) >= CRATE {
            return Some(MakeAsk::Pack { crate_of: WIRE.into(), aboard: true });
        }
        if !b.orders.is_empty() {
            return self.wait(now);
        }
        if kg(SCRAP) >= ORDER {
            return Some(MakeAsk::Refine { process: WIRE.into(), batches: 6 });
        }
        self.done = true;
        None
    }

    fn at_base(&mut self, now: u64) -> Option<MakeAsk> {
        match self.bases {
            None => return Some(MakeAsk::Mine),
            Some(0) => return Some(MakeAsk::Claim { name: "Two Lamps".into(), heading: 0.0, company: false }),
            Some(_) => {}
        }
        let Some(b) = &self.base else { return Some(MakeAsk::Base) };
        if !b.crates.is_empty() {
            return Some(MakeAsk::Bring { items: b.crates.iter().map(|c| c.item).collect() });
        }
        if let Some((module, x, z)) = PLAN.into_iter().find(|p| !b.modules.iter().any(|m| m.kind == p.0)) {
            return Some(MakeAsk::Place { module: module.into(), x, z, turn: 0 });
        }
        if !b.queue.is_empty() {
            return self.wait(now);
        }
        self.done = true;
        None
    }

    fn learn(&mut self, now: u64, m: Incoming) {
        match m {
            Incoming::Msg(ToClient::Event(GameEvent::Make(news))) => {
                match news {
                    MakeNews::Open { .. } => self.open = true,
                    MakeNews::Bench(b) => self.bench = Some(b),
                    MakeNews::Bases(b) => self.bases = Some(b.len()),
                    MakeNews::Base(b) => self.base = Some(*b),
                    _ => return,
                }
                self.pending = self.pending.filter(|p| !p.2);
            }
            Incoming::Msg(ToClient::Reply { seq, result }) => {
                let Some((of, _, looks)) = self.pending else { return };
                if of != seq {
                    return;
                }
                match result {
                    Ok(()) if looks => return,
                    // What came before the answer may be from before the change.
                    Ok(()) => self.forget(),
                    Err(Refusal::Busy) => drop(self.wait(now)),
                    Err(e) => {
                        self.faults.push(format!("refused: {e:?}"));
                        self.wait(now);
                    }
                }
                self.pending = None;
            }
            _ => {}
        }
    }
}
