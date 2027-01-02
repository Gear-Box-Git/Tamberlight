use crate::spec::{PlaceSpec, Shelf};
use crate::{carry, freight, pay, till, warehouse, world, MarketError, MarketSpec};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use tl_core::AccountId;
use tl_ledger::{Entry, Holder};

const DAY: i64 = 24 * 60;
const HOUR: i64 = 60;
/// So many hours of prices are kept for each good.
const HOURS_KEPT: usize = 12;

/// Every shop's stock and till. A copy of what the ledger holds, kept here for pricing.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Market {
    spec: MarketSpec,
    places: Vec<PlaceState>,
    shipments: Vec<Shipment>,
    next_shipment: u64,
    minute: i64,
}

/// What a save keeps of a [`Market`]: everything but the spec, so that new prices in `data/market`
/// also reach worlds that are already running.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct MarketState {
    places: BTreeMap<String, PlaceState>,
    shipments: Vec<Shipment>,
    next_shipment: u64,
    minute: i64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
struct PlaceState {
    till: i64,
    stock: BTreeMap<String, i64>,
    /// Fractions of a kilogram or batch left over from the last step.
    carry: BTreeMap<String, i64>,
    /// What a tonne of each good cost at each of the last full hours, oldest first.
    #[serde(default)]
    past: BTreeMap<String, Vec<i64>>,
}

/// A computer-run freighter under way. The server flies a real ship for it, which can be raided.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Shipment {
    pub id: u64,
    pub good: String,
    pub kg: i64,
    pub from: String,
    pub to: String,
    pub arrives: i64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Condition {
    Clean,
    Stolen,
}

/// What a trade comes to. Buyers pay `gross`; sellers get `net`.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Quote {
    pub gross: i64,
    pub tax: i64,
    pub net: i64,
    /// Credits per tonne before and after.
    pub price_before: i64,
    pub price_after: i64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Receipt {
    pub quote: Quote,
    pub entries: Vec<Entry>,
}

/// A place running low. The job board turns these into hauling work.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Shortage {
    pub place: String,
    pub good: String,
    pub short_kg: i64,
    pub price: i64,
    /// 0 is at the line, 100 is bare shelves.
    pub urgency: u8,
}

impl Market {
    pub fn new(spec: MarketSpec) -> Self {
        let places = spec
            .places
            .iter()
            .map(|p| PlaceState {
                till: p.till,
                stock: p.shelves.iter().map(|s| (s.good.clone(), s.stock)).collect(),
                carry: BTreeMap::new(),
                past: BTreeMap::new(),
            })
            .collect();
        Self { spec, places, shipments: vec![], next_shipment: 1, minute: 0 }
    }

    /// The entries that stock a brand-new world. Commit once, when the world is first made.
    pub fn opening(&self) -> Vec<Entry> {
        let mut out = vec![];
        for (spec, st) in self.spec.places.iter().zip(&self.places) {
            pay(&mut out, world(), till(&spec.key), st.till);
            for (good, kg) in &st.stock {
                carry(&mut out, world(), warehouse(&spec.key), good, *kg);
            }
        }
        out
    }

    pub fn state(&self) -> MarketState {
        let places = self.spec.places.iter().map(|p| p.key.clone()).zip(self.places.iter().cloned()).collect();
        MarketState { places, shipments: self.shipments.clone(), next_shipment: self.next_shipment, minute: self.minute }
    }

    /// Opens a saved market with the spec of today. Shops and shelves that are new open stocked, and
    /// what lay on those that are gone is written off. Commit the entries, if any, before trading.
    pub fn resume(spec: MarketSpec, mut saved: MarketState) -> (Self, Vec<Entry>) {
        let mut m = Self::new(spec);
        (m.next_shipment, m.minute) = (saved.next_shipment, saved.minute);
        let mut out = vec![];
        for (p, now) in m.spec.places.iter().zip(&mut m.places) {
            let was = saved.places.remove(&p.key);
            if was.is_none() {
                pay(&mut out, world(), till(&p.key), now.till);
            }
            let mut was = was.unwrap_or_else(|| PlaceState { till: now.till, stock: BTreeMap::new(), carry: BTreeMap::new(), past: BTreeMap::new() });
            for (good, kg) in &mut now.stock {
                match was.stock.remove(good) {
                    Some(old) => {
                        // A shelf may have shrunk, and prices only make sense up to its room.
                        let room = p.shelves.iter().find(|s| s.good == *good).map_or(old, |s| s.room);
                        *kg = old.min(room);
                        carry(&mut out, warehouse(&p.key), world(), good, old - *kg);
                    }
                    None => carry(&mut out, world(), warehouse(&p.key), good, *kg),
                }
            }
            for (good, kg) in was.stock {
                carry(&mut out, warehouse(&p.key), world(), &good, kg);
            }
            (now.till, now.carry, now.past) = (was.till, was.carry, was.past);
            now.past.retain(|good, _| now.stock.contains_key(good));
        }
        for (key, was) in saved.places {
            pay(&mut out, till(&key), world(), was.till);
            for (good, kg) in was.stock {
                carry(&mut out, warehouse(&key), world(), &good, kg);
            }
        }
        for s in saved.shipments {
            if m.index(&s.to).and_then(|i| m.shelf(i, &s.good).map(drop)).is_ok() {
                m.shipments.push(s);
            } else {
                carry(&mut out, freight(), world(), &s.good, s.kg);
            }
        }
        (m, out)
    }

    /// Runs `change` on a copy and keeps the copy only if `commit` accepts its entries.
    pub fn transact<T, E: From<MarketError>>(
        &mut self,
        change: impl FnOnce(&mut Market) -> Result<T, MarketError>,
        commit: impl FnOnce(&T) -> Result<(), E>,
    ) -> Result<T, E> {
        let mut next = self.clone();
        let done = change(&mut next)?;
        commit(&done)?;
        *self = next;
        Ok(done)
    }

    pub fn spec(&self) -> &MarketSpec {
        &self.spec
    }

    pub fn minute(&self) -> i64 {
        self.minute
    }

    pub fn shipments(&self) -> &[Shipment] {
        &self.shipments
    }

    pub fn stock(&self, place: &str, good: &str) -> Option<i64> {
        self.places[self.index(place).ok()?].stock.get(good).copied()
    }

    pub fn till(&self, place: &str) -> Option<i64> {
        Some(self.places[self.index(place).ok()?].till)
    }

    /// Credits per tonne right now.
    pub fn price(&self, place: &str, good: &str) -> Option<i64> {
        let i = self.index(place).ok()?;
        Some(self.shelf(i, good).ok()?.price_at(self.places[i].stock[good]))
    }

    /// Would a patrol here be right to take this? Stolen goods anywhere, and whatever the place bans.
    pub fn is_contraband(&self, place: &str, good: &str, condition: Condition) -> Result<bool, MarketError> {
        let p = &self.spec.places[self.index(place)?];
        Ok(condition == Condition::Stolen || p.banned.iter().any(|b| b == good))
    }

    /// Average price against opening day over every shelf. 1000 means unchanged.
    pub fn price_index(&self) -> i64 {
        let (mut sum, mut n) = (0, 0);
        for (p, st) in self.spec.places.iter().zip(&self.places) {
            for s in &p.shelves {
                sum += s.price_at(st.stock[&s.good]) * 1000 / s.price;
                n += 1;
            }
        }
        sum / n.max(1)
    }

    pub fn quote_buy(&self, place: &str, good: &str, kg: i64) -> Result<Quote, MarketError> {
        let i = self.index(place)?;
        let shelf = self.shelf(i, good)?;
        let stock = self.places[i].stock[good];
        if kg <= 0 {
            return Err(MarketError::BadAmount);
        }
        if kg > stock {
            return Err(MarketError::NotEnoughStock);
        }
        let gross = shelf.worth_up(stock - kg, stock);
        let (price_before, price_after) = (shelf.price_at(stock), shelf.price_at(stock - kg));
        Ok(Quote { gross, tax: 0, net: gross, price_before, price_after })
    }

    /// `tax_bp` is the area's trade tax in hundredths of a percent, from `tl-law`. The seller pays it.
    pub fn quote_sell(&self, place: &str, good: &str, kg: i64, condition: Condition, tax_bp: i64) -> Result<Quote, MarketError> {
        let i = self.index(place)?;
        let shelf = self.shelf(i, good)?;
        let stock = self.places[i].stock[good];
        if kg <= 0 || !(0..=10_000).contains(&tax_bp) {
            return Err(MarketError::BadAmount);
        }
        if kg > shelf.room - stock {
            return Err(MarketError::WarehouseFull);
        }
        let mut gross = shelf.worth_down(stock, stock + kg);
        if condition == Condition::Stolen {
            gross = gross * self.spec.places[i].stolen_percent / 100;
        }
        if gross > self.places[i].till {
            return Err(MarketError::ShopOutOfMoney);
        }
        let tax = (gross * tax_bp + 9_999) / 10_000;
        let (price_before, price_after) = (shelf.price_at(stock), shelf.price_at(stock + kg));
        Ok(Quote { gross, tax, net: gross - tax, price_before, price_after })
    }

    /// Player buys from the shop. Refused if it would cost more than `at_most`.
    ///
    /// `goods` is where the bulk goods go, such as a ship's hold. To hand them over in crates, pass
    /// [`world`] and add the new crates to the same commit.
    pub fn buy(&mut self, who: AccountId, goods: Holder, place: &str, good: &str, kg: i64, at_most: i64) -> Result<Receipt, MarketError> {
        let quote = self.quote_buy(place, good, kg)?;
        if quote.gross > at_most {
            return Err(MarketError::PriceMoved);
        }
        let i = self.index(place)?;
        *self.places[i].stock.get_mut(good).unwrap() -= kg;
        let mut entries = vec![];
        pay(&mut entries, Holder::wallet(who), till(place), quote.gross);
        carry(&mut entries, warehouse(place), goods, good, kg);
        self.places[i].till += quote.gross;
        self.empty_till(i, &mut entries);
        Ok(Receipt { quote, entries })
    }

    /// Player sells to the shop. Refused if it would pay less than `at_least`.
    ///
    /// `goods` is where the bulk goods come from. To sell a crate, pass [`world`] and scrap the
    /// crate in the same commit.
    #[allow(clippy::too_many_arguments)]
    pub fn sell(
        &mut self,
        who: AccountId,
        goods: Holder,
        place: &str,
        good: &str,
        kg: i64,
        condition: Condition,
        tax_bp: i64,
        at_least: i64,
    ) -> Result<Receipt, MarketError> {
        let quote = self.quote_sell(place, good, kg, condition, tax_bp)?;
        if quote.net < at_least {
            return Err(MarketError::PriceMoved);
        }
        let i = self.index(place)?;
        *self.places[i].stock.get_mut(good).unwrap() += kg;
        self.places[i].till -= quote.gross;
        let mut entries = vec![];
        carry(&mut entries, goods, warehouse(place), good, kg);
        pay(&mut entries, till(place), Holder::wallet(who), quote.net);
        pay(&mut entries, till(place), world(), quote.tax);
        Ok(Receipt { quote, entries })
    }

    /// Moves the living economy on: mines and farms make, plants convert, people use, freighters fly.
    /// Call every 10 game minutes. Longer gaps are safe but coarser; at most a day at a time.
    pub fn step(&mut self, minutes: i64) -> Vec<Entry> {
        let minutes = minutes.clamp(0, DAY);
        self.minute += minutes;
        let mut out = vec![];
        for i in 0..self.places.len() {
            self.step_place(i, minutes, &mut out);
        }
        self.land_freight(&mut out);
        self.send_freight(&mut out);
        for i in 0..self.places.len() {
            self.empty_till(i, &mut out);
        }
        if self.minute / HOUR > (self.minute - minutes) / HOUR {
            self.write_down_prices();
        }
        out
    }

    fn write_down_prices(&mut self) {
        for (p, st) in self.spec.places.iter().zip(&mut self.places) {
            for s in &p.shelves {
                let all = st.past.entry(s.good.clone()).or_default();
                all.push(s.price_at(st.stock[&s.good]));
                all.drain(..all.len().saturating_sub(HOURS_KEPT));
            }
        }
    }

    /// Credits per tonne at each of the last full hours, oldest first and twelve at most. Every shop shows its own.
    pub fn past(&self, place: &str, good: &str) -> &[i64] {
        self.index(place).ok().and_then(|i| self.places[i].past.get(good)).map_or(&[], Vec::as_slice)
    }

    /// A freighter was destroyed or robbed. What was aboard goes to `taker`: a raider's hold, or [`world`] if it burned.
    pub fn lose_shipment(&mut self, id: u64, taker: Holder) -> Result<Vec<Entry>, MarketError> {
        let at = self.shipments.iter().position(|s| s.id == id).ok_or(MarketError::UnknownShipment)?;
        let s = self.shipments.remove(at);
        let mut out = vec![];
        carry(&mut out, freight(), taker, &s.good, s.kg);
        Ok(out)
    }

    /// Shelves below half of normal, counting what is already on its way, worst first.
    pub fn shortages(&self) -> Vec<Shortage> {
        let mut out = vec![];
        for (p, st) in self.spec.places.iter().zip(&self.places) {
            for s in &p.shelves {
                let line = s.stock / 2;
                let have = st.stock[&s.good] + self.incoming(&p.key, &s.good);
                if have < line {
                    out.push(Shortage {
                        place: p.key.clone(),
                        good: s.good.clone(),
                        short_kg: s.stock - have,
                        price: s.price_at(st.stock[&s.good]),
                        urgency: ((line - have) * 100 / line) as u8,
                    });
                }
            }
        }
        out.sort_by_key(|s| std::cmp::Reverse(s.urgency));
        out
    }

    fn index(&self, place: &str) -> Result<usize, MarketError> {
        self.spec.places.iter().position(|p| p.key == place).ok_or(MarketError::UnknownPlace)
    }

    fn shelf(&self, i: usize, good: &str) -> Result<&Shelf, MarketError> {
        let p = &self.spec.places[i];
        if p.banned.iter().any(|b| b == good) {
            return Err(MarketError::Banned);
        }
        p.shelves.iter().find(|s| s.good == good).ok_or(MarketError::NotTraded)
    }

    fn incoming(&self, place: &str, good: &str) -> i64 {
        self.shipments.iter().filter(|s| s.to == place && s.good == good).map(|s| s.kg).sum()
    }

    /// Whole units due this step at `per_day`, scaled by `permille`, remembering the fraction.
    fn due(&mut self, i: usize, what: String, per_day: i64, permille: i64, minutes: i64) -> i64 {
        let carry = self.places[i].carry.entry(what).or_default();
        let total = *carry + per_day * permille * minutes;
        *carry = total % (DAY * 1000);
        total / (DAY * 1000)
    }

    fn step_place(&mut self, i: usize, minutes: i64, out: &mut Vec<Entry>) {
        let spec: PlaceSpec = self.spec.places[i].clone();
        let shelf = |good: &str| spec.shelves.iter().find(|s| s.good == good).expect("checked when loaded");
        for f in &spec.makes {
            let s = shelf(&f.good);
            let stock = self.places[i].stock[&f.good];
            let kg = self.due(i, format!("make {}", f.good), f.kg_per_day, slowdown(s, stock), minutes).min(s.room - stock);
            *self.places[i].stock.get_mut(&f.good).unwrap() += kg;
            carry(out, world(), warehouse(&spec.key), &f.good, kg);
        }
        for w in &spec.works {
            let st = &self.places[i].stock;
            let worth = |v: &[(String, i64)]| v.iter().map(|(g, kg)| shelf(g).price_at(st[g]) * kg).sum::<i64>();
            let pays = worth(&w.gives) > worth(&w.takes);
            let pace = w.gives.iter().map(|(g, _)| slowdown(shelf(g), st[g])).min().unwrap_or(1000);
            let can = w
                .takes
                .iter()
                .map(|(g, kg)| st[g] / kg)
                .chain(w.gives.iter().map(|(g, kg)| (shelf(g).room - st[g]) / kg))
                .min()
                .unwrap_or(0);
            if !pays {
                continue;
            }
            let n = self.due(i, format!("work {}", w.name), w.batches_per_day, pace, minutes).min(can);
            for (g, kg) in &w.takes {
                *self.places[i].stock.get_mut(g).unwrap() -= kg * n;
                carry(out, warehouse(&spec.key), world(), g, kg * n);
            }
            for (g, kg) in &w.gives {
                *self.places[i].stock.get_mut(g).unwrap() += kg * n;
                carry(out, world(), warehouse(&spec.key), g, kg * n);
            }
        }
        for f in &spec.uses {
            let s = shelf(&f.good);
            let stock = self.places[i].stock[&f.good];
            // People go easy on things that run short, down to four tenths of normal.
            let thrift = 400 + 600 * stock.min(s.stock / 2) / (s.stock / 2).max(1);
            let kg = self.due(i, format!("use {}", f.good), f.kg_per_day, thrift, minutes).min(stock);
            let paid = s.worth_down(stock - kg, stock);
            *self.places[i].stock.get_mut(&f.good).unwrap() -= kg;
            self.places[i].till += paid;
            carry(out, warehouse(&spec.key), world(), &f.good, kg);
            pay(out, world(), till(&spec.key), paid);
        }
    }

    fn land_freight(&mut self, out: &mut Vec<Entry>) {
        for mut s in std::mem::take(&mut self.shipments) {
            if s.arrives <= self.minute {
                let i = self.index(&s.to).expect("sent there");
                let shelf = self.shelf(i, &s.good).expect("sent there").clone();
                let stock = self.places[i].stock[&s.good];
                // If the shop is full or broke, sell half as much, and so on; the rest waits at the dock.
                let mut kg = s.kg.min(shelf.room - stock);
                while kg > 0 && shelf.worth_down(stock, stock + kg) > self.places[i].till {
                    kg /= 2;
                }
                let paid = shelf.worth_down(stock, stock + kg);
                *self.places[i].stock.get_mut(&s.good).unwrap() += kg;
                self.places[i].till -= paid;
                carry(out, freight(), warehouse(&s.to), &s.good, kg);
                pay(out, till(&s.to), world(), paid);
                s.kg -= kg;
            }
            if s.kg > 0 {
                self.shipments.push(s);
            }
        }
    }

    fn send_freight(&mut self, out: &mut Vec<Entry>) {
        let f = self.spec.freight.clone();
        while self.shipments.len() < f.ships {
            let Some((from, to, good, kg)) = self.best_run() else { break };
            self.set_off(from, to, good, kg, out);
        }
    }

    fn set_off(&mut self, from: usize, to: usize, good: String, kg: i64, out: &mut Vec<Entry>) {
        let shelf = self.shelf(from, &good).expect("found there").clone();
        let stock = self.places[from].stock[&good];
        let paid = shelf.worth_up(stock - kg, stock);
        *self.places[from].stock.get_mut(&good).unwrap() -= kg;
        self.places[from].till += paid;
        pay(out, world(), till(&self.spec.places[from].key), paid);
        carry(out, warehouse(&self.spec.places[from].key), freight(), &good, kg);
        self.shipments.push(Shipment {
            id: self.next_shipment,
            good,
            kg,
            from: self.spec.places[from].key.clone(),
            to: self.spec.places[to].key.clone(),
            arrives: self.minute + self.spec.freight.trip_minutes,
        });
        self.next_shipment += 1;
    }

    // What events do to a shop: see `tl-server/src/events.rs`.

    /// A freighter flies for its people's sake, not for the price, from whoever has the most to spare. It takes
    /// nobody below three quarters of normal and no more than `kg`. `None` if nobody has enough to be worth the trip.
    pub fn send(&mut self, to: &str, good: &str, kg: i64) -> Result<Option<Vec<Entry>>, MarketError> {
        let b = self.index(to)?;
        let shelf = self.shelf(b, good)?;
        let free = shelf.room - self.places[b].stock[good] - self.incoming(to, good);
        let spare = |a: usize| self.shelf(a, good).ok().map(|s| self.places[a].stock[good] - s.stock * 3 / 4);
        let most = (0..self.places.len()).filter(|a| *a != b).filter_map(|a| Some((spare(a)?, a))).max();
        let Some((kg, from)) = most.map(|(s, a)| (s.min(kg).min(free), a)).filter(|(kg, _)| *kg >= 100) else { return Ok(None) };
        let mut out = vec![];
        self.set_off(from, b, good.into(), kg, &mut out);
        Ok(Some(out))
    }

    /// People buy this much more than they use, as far as there is any.
    pub fn run_down(&mut self, place: &str, good: &str, kg: i64) -> Result<Vec<Entry>, MarketError> {
        let i = self.index(place)?;
        let shelf = self.shelf(i, good)?;
        let stock = self.places[i].stock[good];
        let kg = kg.clamp(0, stock);
        let paid = shelf.worth_down(stock - kg, stock);
        *self.places[i].stock.get_mut(good).unwrap() -= kg;
        self.places[i].till += paid;
        let mut out = vec![];
        carry(&mut out, warehouse(place), world(), good, kg);
        pay(&mut out, world(), till(place), paid);
        self.empty_till(i, &mut out);
        Ok(out)
    }

    /// This much goes bad on the shelf, and nobody is paid for it.
    pub fn spoil(&mut self, place: &str, good: &str, kg: i64) -> Result<Vec<Entry>, MarketError> {
        let i = self.index(place)?;
        self.shelf(i, good)?;
        let kg = kg.clamp(0, self.places[i].stock[good]);
        *self.places[i].stock.get_mut(good).unwrap() -= kg;
        let mut out = vec![];
        carry(&mut out, warehouse(place), world(), good, kg);
        Ok(out)
    }

    /// The run with the best return for its price, if any clears the cost of flying.
    fn best_run(&self) -> Option<(usize, usize, String, i64)> {
        let f = &self.spec.freight;
        let mut best: Option<(i64, usize, usize, String, i64)> = None;
        for (a, pa) in self.spec.places.iter().enumerate() {
            for sa in &pa.shelves {
                let stock = self.places[a].stock[&sa.good];
                // Small, dear goods travel in part loads.
                let kg = f.load_kg.min(stock / 4);
                if kg < 100 {
                    continue;
                }
                let buy = sa.price_at(stock - kg);
                for (b, pb) in self.spec.places.iter().enumerate() {
                    let Some(sb) = pb.shelves.iter().find(|s| b != a && s.good == sa.good) else { continue };
                    let have = self.places[b].stock[&sa.good] + self.incoming(&pb.key, &sa.good);
                    let kg = kg.min((sb.room - have).max(0)).min(sb.stock / 2);
                    if kg < 100 {
                        continue;
                    }
                    let gain = sb.price_at(have + kg) - buy - f.cost_per_tonne - buy * f.cover_percent / 100;
                    let score = gain * 1000 / buy.max(1);
                    if gain > 0 && best.as_ref().is_none_or(|x| score > x.0) {
                        best = Some((score, a, b, sa.good.clone(), kg));
                    }
                }
            }
        }
        best.map(|(_, a, b, good, kg)| (a, b, good, kg))
    }

    /// Takings above what the shop keeps go to its owners, out of the game.
    fn empty_till(&mut self, i: usize, out: &mut Vec<Entry>) {
        let over = (self.places[i].till - self.spec.places[i].till_max).max(0);
        self.places[i].till -= over;
        pay(out, till(&self.spec.places[i].key), world(), over);
    }
}

/// Makers ease off as their warehouse fills past normal: full speed at normal, stopped when full.
fn slowdown(s: &Shelf, stock: i64) -> i64 {
    if stock <= s.stock || s.room == s.stock {
        return if stock >= s.room { 0 } else { 1000 };
    }
    1000 * (s.room - stock) / (s.room - s.stock)
}
