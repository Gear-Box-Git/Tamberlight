//! Buys freight at Corrin before a [`Pilot`] leaves, and sells it once the ship stands at Vantry.
//! Shares the pilot's line, and uses only `tl_core::msg`.

use crate::{link::{Incoming, Link}, pilot::{Pilot, Stage}};
use tl_core::{deal::*, msg::*, TICK_HZ};

const GOOD: &str = "tea_and_coffee";
pub const JOB: &str = "trading_tea_for_the_tea_house";
/// What one load is, in crates of a tonne.
const LOAD: usize = 10;

#[derive(Default)]
pub struct Trader {
    /// What the load cost, once it is aboard, and what it brought, once it is sold.
    pub cost: Option<i64>,
    pub brought: Option<i64>,
    pub refusals: Vec<String>,
    pub faults: Vec<String>,
    open: bool,
    offer: Option<JobCard>,
    hired: bool,
    shop: Option<Shop>,
    /// It has asked for the prices where the load is sold.
    there: bool,
    /// The request on its way, and when it was sent.
    pending: Option<(u32, u64)>,
    price: i64,
}

impl Trader {
    /// One tick for both. The pilot does not leave before the load is aboard.
    pub fn step(&mut self, pilot: &mut Pilot, now: u64, link: &mut impl Link) {
        if link.connected() {
            let ask = self.decide(pilot.stage == Stage::Landed).filter(|_| self.pending.is_none());
            if let Some(ask) = ask {
                self.pending = Some((link.request(ask), now));
            }
        } else {
            // Nobody knows whether the last request arrived, so look in the shop again.
            (self.open, self.shop, self.pending) = (false, None, None);
        }
        if self.pending.is_some_and(|(_, since)| now > since + 20 * u64::from(TICK_HZ)) {
            self.faults.push("the shop did not answer in 20 s".into());
            self.pending = None;
        }
        if self.cost.is_none() {
            pilot.wait_until = now + 1;
        }
        pilot.step(now, &mut Shared { link, trader: self });
    }

    fn decide(&mut self, landed: bool) -> Option<Action> {
        if !self.open || self.pending.is_some() || (self.cost.is_some() && !landed) || self.brought.is_some() {
            return None;
        }
        if let (false, Some(offer)) = (self.hired, &self.offer) {
            return Some(Action::AcceptJob { offer: offer.id });
        }
        self.trade().map(|ask| {
            self.shop = None;
            Action::Deal(ask)
        })
    }

    fn trade(&mut self) -> Option<DealAsk> {
        // What the last port told after the load was bought is not what this one pays.
        if self.cost.is_some() && !std::mem::replace(&mut self.there, true) {
            return Some(DealAsk::Shop);
        }
        let Some(shop) = &self.shop else { return Some(DealAsk::Shop) };
        let Some(row) = shop.shelves.iter().find(|r| r.good == GOOD) else {
            self.faults.push(format!("{} does not trade in {GOOD}", shop.place));
            return None;
        };
        let have = shop.crates.iter().filter(|c| c.aboard).count();
        if self.cost.is_none() {
            if have == LOAD {
                self.cost = Some(self.price);
                self.shop = None; // the next one is Vantry's
                return None;
            }
            self.price = row.buy[LOAD - 1];
            return Some(DealAsk::Buy { good: GOOD.into(), crates: LOAD as u32, at_most: self.price, aboard: true });
        }
        if have == 0 {
            self.brought = Some(self.price);
            return None;
        }
        self.price = *row.bring.last()?;
        Some(DealAsk::Sell { items: shop.crates.iter().map(|c| c.item).collect(), at_least: self.price })
    }

    /// False for what only concerns the trader.
    fn learn(&mut self, m: &Incoming) -> bool {
        match m {
            Incoming::Msg(ToClient::Event(GameEvent::Deal(news))) => {
                match news {
                    DealNews::Open => self.open = true,
                    DealNews::Shop(s) => self.shop = Some(s.clone()),
                    _ => {}
                }
                false
            }
            Incoming::Msg(ToClient::Event(e)) => {
                match e {
                    GameEvent::Jobs { offers, active, .. } => {
                        self.hired |= active.iter().any(|j| j.key == JOB);
                        self.offer = offers.iter().find(|j| j.key == JOB).cloned();
                    }
                    GameEvent::JobChanged { job, .. } => self.hired |= self.offer.as_ref().is_some_and(|o| o.id == *job),
                    _ => {}
                }
                true
            }
            Incoming::Msg(ToClient::Reply { seq, result }) if self.pending.is_some_and(|p| p.0 == *seq) => {
                self.pending = None;
                if let Err(e) = result {
                    self.refusals.push(format!("{e:?}"));
                }
                false
            }
            _ => true,
        }
    }
}

/// The pilot's end of the line, without the trader's mail.
struct Shared<'a, L> {
    link: &'a mut L,
    trader: &'a mut Trader,
}

impl<L: Link> Link for Shared<'_, L> {
    fn connected(&self) -> bool {
        self.link.connected()
    }
    fn connect(&mut self) {
        self.link.connect();
    }
    fn send_input(&mut self, input: InputFrame) {
        self.link.send_input(input);
    }
    fn request(&mut self, action: Action) -> u32 {
        self.link.request(action)
    }
    fn poll(&mut self) -> Vec<Incoming> {
        let mut all = self.link.poll();
        all.retain(|m| self.trader.learn(m));
        all
    }
}
