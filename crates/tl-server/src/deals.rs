//! Shops, stalls, standing orders, player contracts and face-to-face trade in the running game.
//! On in every world the server program opens: see `Preview::OPEN`.
//!
//! The rules are elsewhere: prices in `tl-market`, ownership and escrow in `tl-jobs`. This decides who
//! is close enough to what, and keeps the market's own numbers in step with the ledger by saving them
//! in the same transaction as the money.

use crate::{game::wards::{BOUNTY, ESCORT, GUARD, GUNNER}, works::Works};
use std::collections::{BTreeMap, BTreeSet};
use tl_core::{
    deal::*,
    msg::Refusal,
    AccountId, EntityId, ItemId, TxId,
};
use tl_jobs::{locker, Contract, Ctx, ItemInfo, ItemKind, JobError, Jobs, NewContract, NewOrder, Verb, Work, MOST_SWAPPED};
use tl_ledger::{derive_id, Batch, Entry, Holder, Outcome, Place, RecordChange, Storage};
use tl_market::{seen::PriceBook, world, Condition, Market, MarketError, MarketSpec, MarketState};

pub const KIND_MARKET: &str = "market";
pub const KIND_TRADER: &str = "trader";
const KEY_MARKET: &str = "state";

/// The market moves on this often, in minutes. One market minute is one real one.
const MARKET_STEP: i64 = 10;
/// Trade tax while an area is calm, in hundredths of a percent, and wherever the law is not switched on.
pub(crate) const CALM_TAX: i64 = 200;
/// People this near can trade face to face, metres.
const TALK: f64 = 4.0;
/// Walking this far off ends it.
const APART: f64 = 8.0;
/// Goods this near their owner can go on the table.
const LAID_OUT: f64 = 12.0;
/// Prices from other places sent to one player.
const MOST_SEEN: usize = 120;
/// Contracts whose every step the server can check today.
const CHECKED: [&str; 5] = ["contract_haul", GUARD, GUNNER, ESCORT, BOUNTY];

/// A port with a shop.
#[derive(Clone, Copy, Debug)]
pub(crate) struct Port {
    /// What towers and jobs call it.
    pub station: &'static str,
    /// Key in `data/market/places.ron`.
    pub market: &'static str,
    /// Where bought goods come out.
    pub freight: &'static str,
}
/// The towns. The outposts with a shop desk come after them in [`ports`].
const PORTS: [Port; 2] = [
    Port { station: "corrin", market: "corrin_ring", freight: "corrin.freight" },
    Port { station: "vantry", market: "vantry", freight: "vantry.pad" },
];

/// Every port with a shop: the towns, then the outposts of `data/market/outposts.ron`, which have what one
/// of the places in `places.ron` has.
pub(crate) fn ports() -> &'static [Port] {
    #[derive(serde::Deserialize)]
    struct Row {
        outpost: String,
        shop: String,
    }
    static ALL: std::sync::OnceLock<Vec<Port>> = std::sync::OnceLock::new();
    ALL.get_or_init(|| {
        let rows: Vec<Row> = ron::from_str(include_str!("../../../data/market/outposts.ron")).expect("built-in data is valid");
        let keep = |s: String| &*Box::leak(s.into_boxed_str());
        let outpost = |r: Row| {
            let scene = tl_jobs::outposts::named(&r.outpost).unwrap_or_else(|| panic!("no outpost {}", r.outpost)).scene;
            Port { station: scene, market: keep(r.shop), freight: keep(format!("{scene}.pad")) }
        };
        PORTS.into_iter().chain(rows.into_iter().map(outpost)).collect()
    })
}

/// Whether players can buy and sell at this place of the market itself, and not only at outposts that share its prices.
pub(crate) fn is_shop(market: &str) -> bool {
    ports().iter().any(|p| p.market == market && p.is_its_own())
}

/// The places of the market whose prices somebody can walk up to and see, in a town or at an outpost that shares them.
fn priced() -> impl Iterator<Item = &'static str> {
    let open = if tl_world::outposts_open() { ports() } else { &PORTS[..] };
    open.iter().map(|p| p.market).collect::<BTreeSet<_>>().into_iter()
}

/// What trade needs to know about the rest of the game.
pub trait Town {
    /// The port this person is at, on foot or aboard a ship standing there.
    fn port(&self, who: AccountId) -> Option<&'static str>;
    /// The port a ship stands at, and the size of crate each of its bays takes.
    fn docked(&self, ship: ItemId) -> Option<(&'static str, Vec<f64>)>;
    fn account(&self, id: EntityId) -> Option<AccountId>;
    /// `None` for anyone who is not here, or not connected.
    fn body(&self, who: AccountId) -> Option<EntityId>;
    fn name(&self, who: AccountId) -> Option<String>;
    /// Metres between two people, infinite if either is away.
    fn apart(&self, a: AccountId, b: AccountId) -> f64;
    /// Metres from a person to a crate, infinite if it is behind a counter.
    fn crate_away(&self, who: AccountId, item: ItemId) -> f64;
    /// The trade tax where this person is, in hundredths of a percent.
    fn tax(&self, _who: AccountId) -> i64 {
        CALM_TAX
    }
    /// What the law pays for this person, if it wants them.
    fn price_on(&self, _who: AccountId) -> Option<i64> {
        None
    }
    /// Whether a ship of theirs is out here with a turret somebody can man.
    fn has_turret(&self, _who: AccountId) -> bool {
        false
    }
    /// Something a player made, as a buyer sees it. `None` for crates, ships and what shops sell.
    fn gear(&self, _item: ItemId) -> Option<GearCard> {
        None
    }
}

/// Remembered about everyone who trades.
#[derive(Clone, Debug, Default, serde::Serialize, serde::Deserialize)]
struct Trader {
    name: String,
    book: PriceBook,
}

pub struct Deals {
    pub(crate) market: Market,
    /// What grows from the state of the shops, where the residents are on.
    pub(crate) events: Option<crate::events::Events>,
    /// `Ledger::reloads` when the market was last read.
    loaded: u64,
    traders: BTreeMap<AccountId, Trader>,
    dirty: BTreeSet<AccountId>,
    tables: Vec<tl_jobs::SwapTable>,
    /// Who has asked whom to trade.
    asked: Vec<(AccountId, AccountId)>,
    /// Seconds since the market last moved.
    waited: i64,
    pub(crate) works: Works,
    /// Who may not take from whoever asks now, and whom they may not take from.
    pub(crate) hands_off: (Vec<AccountId>, Vec<AccountId>),
    /// Unix seconds at the last request.
    pub(crate) now: u64,
    pub(crate) out: Vec<(AccountId, DealNews)>,
}

pub(crate) fn why(e: MarketError) -> Refusal {
    match e {
        MarketError::NotEnoughStock | MarketError::UnknownShipment => Refusal::Gone,
        MarketError::WarehouseFull => Refusal::NoSpace,
        MarketError::ShopOutOfMoney => Refusal::NotEnoughMoney,
        MarketError::PriceMoved => Refusal::PriceMoved,
        MarketError::Banned | MarketError::NotLearned => Refusal::NotAllowed,
        MarketError::NotReady => Refusal::Busy,
        MarketError::UnknownPlace | MarketError::NotTraded | MarketError::BadAmount | MarketError::WrongMaterial => Refusal::Invalid,
    }
}
pub(crate) fn part(name: &str, tx: TxId, n: u128) -> TxId {
    TxId(derive_id(name, &[tx.0, n]))
}
pub(crate) fn market_record(m: &Market) -> RecordChange {
    RecordChange::put(KIND_MARKET, KEY_MARKET, serde_json::to_vec(&m.state()).expect("plain numbers"))
}
fn key(who: AccountId) -> String {
    format!("{:032x}", who.0)
}
/// What players call someone in a bounty. Their account's own number stays here.
fn wanted_key(who: AccountId) -> String {
    format!("{:016x}", derive_id("wanted", &[who.0]) as u64)
}
pub(crate) fn port_named(station: &str) -> Option<&'static Port> {
    ports().iter().find(|p| p.station == station)
}

impl Deals {
    /// Opens the saved market, or stocks every shop if this world never had one.
    pub fn open<S: Storage>(jobs: &mut Jobs<S>, spec: MarketSpec) -> Result<Self, JobError> {
        let (market, entries) = match Self::saved(jobs)? {
            Some(state) => Market::resume(spec, state),
            None => {
                let m = Market::new(spec);
                let entries = m.opening();
                (m, entries)
            }
        };
        if !entries.is_empty() {
            let records = vec![market_record(&market)];
            jobs.ledger_mut().commit(Batch { tx: TxId(rand::random()), entries, records })?;
        }
        let mut traders = BTreeMap::new();
        for (k, v) in jobs.ledger_mut().records(KIND_TRADER)? {
            // A lost price book is a pity, not a reason to stay shut.
            if let (Ok(who), Ok(t)) = (u128::from_str_radix(&k, 16), serde_json::from_slice(&v)) {
                traders.insert(AccountId(who), t);
            }
        }
        let works = Works::open(jobs)?;
        let loaded = jobs.ledger().reloads();
        Ok(Self { market, events: None, loaded, traders, dirty: BTreeSet::new(), tables: vec![], asked: vec![], waited: 0, works, hands_off: Default::default(), now: 0, out: vec![] })
    }

    fn saved<S: Storage>(jobs: &mut Jobs<S>) -> Result<Option<MarketState>, JobError> {
        let rows = jobs.ledger_mut().records(KIND_MARKET)?;
        let row = rows.into_iter().find(|(k, _)| k == KEY_MARKET);
        row.map(|(_, v)| serde_json::from_slice(&v).map_err(|e| JobError::BadRecord(format!("{KIND_MARKET}: {e}")))).transpose()
    }

    /// Reads the market again if storage failed, since the last sale may or may not have been saved.
    pub(crate) fn ready<S: Storage>(&mut self, jobs: &mut Jobs<S>) -> Result<(), JobError> {
        jobs.ready()?;
        let now = jobs.ledger().reloads();
        if self.loaded != now {
            let state = Self::saved(jobs)?.ok_or_else(|| JobError::BadRecord(KIND_MARKET.into()))?;
            self.works.reload(jobs)?;
            self.market = Market::resume(self.market.spec().clone(), state).0;
            if let Some(e) = &mut self.events {
                e.reload(jobs)?;
            }
            self.loaded = now;
        }
        Ok(())
    }

    pub fn market(&self) -> &Market {
        &self.market
    }
    pub fn take_out(&mut self) -> Vec<(AccountId, DealNews)> {
        std::mem::take(&mut self.out)
    }

    /// Once a second.
    pub fn step<S: Storage>(&mut self, jobs: &mut Jobs<S>, town: &impl Town) -> Result<(), JobError> {
        self.asked.retain(|(a, b)| town.apart(*a, *b) < APART);
        let over: Vec<_> = self.tables.iter().map(|t| [t.sides()[0].who, t.sides()[1].who]).filter(|[a, b]| town.apart(*a, *b) >= APART).collect();
        for [a, _] in over {
            self.end_swap(a, false);
        }
        self.waited += 1;
        if self.waited >= MARKET_STEP * 60 {
            self.ready(jobs)?;
            let mut next = self.market.clone();
            let entries = next.step(MARKET_STEP);
            let records = vec![market_record(&next)];
            jobs.ledger_mut().commit(Batch { tx: TxId(rand::random()), entries, records })?;
            (self.market, self.waited) = (next, 0);
        }
        self.write_down(jobs)
    }
    /// Saves what traders have seen since the last time.
    fn write_down<S: Storage>(&mut self, jobs: &mut Jobs<S>) -> Result<(), JobError> {
        if !self.dirty.is_empty() {
            let put = |who: &AccountId| RecordChange::put(KIND_TRADER, key(*who), serde_json::to_vec(&self.traders[who]).expect("plain numbers"));
            let records = self.dirty.iter().map(put).collect();
            jobs.ledger_mut().commit(Batch { tx: TxId(rand::random()), entries: vec![], records })?;
            self.dirty.clear();
        }
        Ok(())
    }

    /// Before these people go to another server: writes down what they know here. Refused with
    /// `Busy` while a furnace here holds something of theirs.
    pub fn pack<S: Storage>(&mut self, jobs: &mut Jobs<S>, who: &[AccountId]) -> Result<(), JobError> {
        self.ready(jobs)?;
        if who.iter().any(|a| self.works.melting(*a)) {
            return Err(Refusal::Busy.into());
        }
        self.write_down(jobs)
    }

    /// Someone's body has gone from the world.
    pub fn left(&mut self, who: AccountId) {
        self.end_swap(who, false);
        self.asked.retain(|(a, b)| *a != who && *b != who);
    }

    /// Whether something of theirs is in a furnace here.
    pub fn is_melting(&self, who: AccountId) -> bool {
        self.works.melting(who)
    }
    /// They have left for another server, with their price book.
    pub fn moved_away(&mut self, who: AccountId) {
        self.left(who);
        self.traders.remove(&who);
        self.dirty.remove(&who);
    }
    pub fn moved_in(&mut self, who: AccountId, trader: &[u8]) {
        if let Ok(t) = serde_json::from_slice(trader) {
            self.traders.insert(who, t);
        }
    }

    /// True for asks that can add to the save, which are limited to so many a minute.
    pub fn saves(ask: &DealAsk) -> bool {
        !matches!(ask, DealAsk::Shop | DealAsk::Works | DealAsk::Stalls | DealAsk::Contracts | DealAsk::Ships | DealAsk::Swap { .. } | DealAsk::Offer { .. } | DealAsk::Agree { .. } | DealAsk::EndSwap)
    }

    pub fn ask<S: Storage>(&mut self, jobs: &mut Jobs<S>, town: &impl Town, ctx: Ctx, who: AccountId, ask: DealAsk) -> Result<(), JobError> {
        self.ready(jobs)?;
        self.meet(town, who);
        self.now = ctx.now;
        let show = match &ask {
            DealAsk::Shop | DealAsk::Buy { .. } | DealAsk::Sell { .. } | DealAsk::Shift { .. } => Self::show_shop,
            DealAsk::Contracts | DealAsk::Post(_) | DealAsk::Unpost { .. } | DealAsk::Sign { .. } => Self::show_contracts,
            DealAsk::Pay { .. } | DealAsk::Swap { .. } | DealAsk::Offer { .. } | DealAsk::Agree { .. } | DealAsk::EndSwap => Self::show_nothing,
            DealAsk::Works | DealAsk::Melt { .. } | DealAsk::Tend { .. } | DealAsk::Pour { .. } => Self::show_works,
            _ => Self::show_stalls,
        };
        let on_stall = matches!(ask, DealAsk::List { .. } | DealAsk::BuyListed { .. } | DealAsk::Unlist { .. } | DealAsk::Fetch { .. } | DealAsk::Order { .. } | DealAsk::Fill { .. } | DealAsk::CancelOrder { .. });
        // Asked again after a lost reply: what it was about may be sold or moved by now. Buying still
        // has to tell the job.
        let again = !matches!(ask, DealAsk::Buy { .. }) && jobs.ledger_mut().applied(ctx.tx)?.is_some();
        if !again {
            self.fair(jobs, town, who, &ask)?;
            self.act(jobs, town, ctx, who, ask)?;
        }
        show(self, jobs, town, who)?;
        if on_stall {
            self.show_shop(jobs, town, who)?; // the crate or the money moved there too
        }
        Ok(())
    }

    /// Refuses what would pass something from a student to their mentor, or could at the wrong price.
    fn fair<S: Storage>(&self, jobs: &Jobs<S>, town: &impl Town, who: AccountId, ask: &DealAsk) -> Result<(), JobError> {
        let (from_me, from_them) = &self.hands_off;
        if from_me.is_empty() && from_them.is_empty() {
            return Ok(());
        }
        let either = |other: Option<AccountId>| other.is_some_and(|o| from_me.contains(&o) || from_them.contains(&o));
        let gives = |giver: AccountId, taker: AccountId| if giver == who { from_me.contains(&taker) } else { from_them.contains(&giver) };
        let wrong = match ask {
            DealAsk::BuyListed { id } => either(jobs.listings().find(|(i, _)| i == id).map(|(_, l)| l.seller)),
            DealAsk::Fill { id, .. } => either(jobs.orders().find(|(i, _)| i == id).map(|(_, o)| o.buyer)),
            DealAsk::Sign { id } => either(jobs.postings().find(|(i, _)| i == id).map(|(_, p)| p.poster)),
            DealAsk::Pay { to, .. } => town.account(*to).is_some_and(|to| from_me.contains(&to)),
            DealAsk::Offer { credits, items } => (*credits > 0 || !items.is_empty()) && self.across(who).is_some_and(|o| from_me.contains(&o)),
            // The lesson may have begun with things on the table.
            DealAsk::Agree { .. } => self.table(who).is_some_and(|i| {
                let [a, b] = self.tables[i].sides();
                [(a, b), (b, a)].into_iter().any(|(giver, taker)| (giver.credits > 0 || !giver.items.is_empty()) && gives(giver.who, taker.who))
            }),
            _ => false,
        };
        if wrong { Err(Refusal::NotAllowed.into()) } else { Ok(()) }
    }
    fn across(&self, who: AccountId) -> Option<AccountId> {
        self.tables[self.table(who)?].sides().iter().map(|s| s.who).find(|w| *w != who)
    }

    fn act<S: Storage>(&mut self, jobs: &mut Jobs<S>, town: &impl Town, ctx: Ctx, who: AccountId, ask: DealAsk) -> Result<(), JobError> {
        let listed = |jobs: &Jobs<S>, id| jobs.listings().find(|(i, _)| *i == id).map(|(_, l)| l.site.clone());
        match ask {
            DealAsk::Shop | DealAsk::Works | DealAsk::Stalls | DealAsk::Contracts => {}
            // The world has a part in these: see `yard`.
            DealAsk::Ships | DealAsk::BuyShip { .. } | DealAsk::BringShip { .. } | DealAsk::SellShip { .. } => return Err(Refusal::Invalid.into()),
            DealAsk::BuyRover { .. } | DealAsk::BringRover { .. } | DealAsk::StoreRover { .. } | DealAsk::SellRover { .. } => return Err(Refusal::Invalid.into()),
            DealAsk::Melt { method, items } => {
                let port = here(town, who)?;
                let mine = self.all_sellable(jobs, town, port, who);
                self.works.melt(jobs, port, &mine, ctx, who, &method, &items)?;
            }
            DealAsk::Tend { id, hotter } => self.works.tend(jobs, here(town, who)?, ctx, who, id, hotter)?,
            DealAsk::Pour { id, aboard } => self.works.pour(jobs, town, here(town, who)?, ctx, who, id, aboard)?,
            DealAsk::Buy { good, crates, at_most, aboard } => self.buy(jobs, town, ctx, who, &good, crates, at_most, aboard)?,
            DealAsk::Sell { items, at_least } => self.sell(jobs, town, ctx, who, &items, at_least)?,
            DealAsk::Shift { items, aboard } => self.shift(jobs, town, &ctx, who, &items, aboard)?,
            DealAsk::List { item, price } => {
                if let Some(g) = town.gear(item) {
                    let info = ItemInfo { condition: g.condition, ..ItemInfo::new(ItemKind::Gear { design: g.design, worth: g.worth }) };
                    jobs.list_gear(ctx, who, item, here(town, who)?.freight, price, info)?;
                } else {
                    self.at_port_with(jobs, town, who, item)?;
                    jobs.list(ctx, who, item, price)?;
                }
            }
            DealAsk::BuyListed { id } => {
                self.at_site(town, who, listed(jobs, id).as_deref())?;
                jobs.buy(ctx, who, id)?;
            }
            DealAsk::Unlist { id } => {
                self.at_site(town, who, listed(jobs, id).as_deref())?;
                jobs.unlist(ctx, who, id)?;
            }
            DealAsk::Fetch { item } => {
                let site = jobs.ledger().holder(item).and_then(|h| if let Place::Store(s) = &h.place { Some(s.clone()) } else { None });
                self.at_site(town, who, site.as_deref())?;
                jobs.fetch(ctx, who, item)?;
            }
            DealAsk::Order { good, price, crates, hours } => {
                let site = here(town, who)?.freight.to_owned();
                jobs.order(ctx, who, NewOrder { good, site, price, crates, hours })?;
            }
            DealAsk::Fill { id, item } => {
                let site = jobs.orders().find(|(i, _)| *i == id).map(|(_, o)| o.site.clone());
                self.at_site(town, who, site.as_deref())?;
                jobs.fill(ctx, who, id, item)?;
            }
            DealAsk::CancelOrder { id } => {
                let site = jobs.orders().find(|(i, _)| *i == id).map(|(_, o)| o.site.clone());
                self.at_site(town, who, site.as_deref())?;
                jobs.cancel_order(ctx, who, id)?;
            }
            DealAsk::Post(form) => self.post(jobs, town, ctx, who, form)?,
            DealAsk::Unpost { id } => drop(jobs.unpost(ctx, who, id)?),
            DealAsk::Sign { id } => {
                // Otherwise an escort could sign once the trip is over, and be paid for nothing.
                let left = |p: &tl_jobs::Posting| p.wanted.kind == ESCORT && station_of(jobs, &p.wanted.from) != town.port(p.poster);
                if jobs.postings().any(|(i, p)| i == id && left(p)) {
                    return Err(Refusal::TooFar.into());
                }
                let named = jobs.postings().find(|(i, p)| *i == id && p.wanted.kind == BOUNTY).map(|(_, p)| &p.wanted.terms.about);
                // Nobody signs for themselves, or for someone the law no longer wants.
                if named.is_some_and(|about| !self.wanted(town, who).iter().any(|w| w.key == *about)) {
                    return Err(Refusal::Gone.into());
                }
                jobs.sign(ctx, who, id, 1, &[])?;
            }
            DealAsk::Pay { to, amount } => {
                let to = near(town, who, to)?;
                jobs.send_money(ctx, who, to, amount)?;
            }
            DealAsk::Swap { with } => self.ask_swap(jobs, town, who, with)?,
            DealAsk::Offer { credits, items } => self.offer(jobs, town, who, credits, items)?,
            DealAsk::Agree { rev } => self.agree(jobs, town, ctx, who, rev)?,
            DealAsk::EndSwap => self.end_swap(who, false),
        }
        Ok(())
    }

    fn show_nothing<S: Storage>(&mut self, _: &Jobs<S>, _: &impl Town, _: AccountId) -> Result<(), JobError> {
        Ok(())
    }

    /// Names outlive visits, so that a stall can say whose it is.
    fn meet(&mut self, town: &impl Town, who: AccountId) {
        let Some(name) = town.name(who) else { return };
        let t = self.traders.entry(who).or_default();
        if t.name != name {
            t.name = name;
            self.dirty.insert(who);
        }
    }
    pub(crate) fn name(&self, who: AccountId) -> String {
        self.traders.get(&who).map_or_else(String::new, |t| t.name.clone())
    }

    fn at_site(&self, town: &impl Town, who: AccountId, site: Option<&str>) -> Result<(), JobError> {
        let site = site.ok_or(Refusal::Gone)?;
        if here(town, who)?.has(site) { Ok(()) } else { Err(Refusal::TooFar.into()) }
    }
    fn at_port_with<S: Storage>(&self, jobs: &Jobs<S>, town: &impl Town, who: AccountId, item: ItemId) -> Result<(), JobError> {
        match jobs.ledger().holder(item).map(|h| &h.place) {
            Some(Place::Site(s)) => self.at_site(town, who, Some(s)),
            Some(_) => Err(Refusal::TooFar.into()),
            None => Err(Refusal::Gone.into()),
        }
    }

    // The shop

    #[allow(clippy::too_many_arguments)]
    fn buy<S: Storage>(&mut self, jobs: &mut Jobs<S>, town: &impl Town, mut ctx: Ctx, who: AccountId, good: &str, crates: u32, at_most: i64, aboard: bool) -> Result<(), JobError> {
        let (tx, now) = (ctx.tx, ctx.now);
        let port = here(town, who)?;
        let sold_as = jobs.content().freight(good).to_owned();
        let kg = crate_kg(jobs, &sold_as)?;
        if jobs.ledger_mut().applied(tx)?.is_none() {
            if !(1..=MOST_SWAPPED as u32).contains(&crates) {
                return Err(Refusal::Invalid.into());
            }
            let place = if aboard { Place::Ship(room_aboard(jobs, town, port, who, &sold_as, crates)?) } else { Place::Site(port.freight.into()) };
            let mut next = self.market.clone();
            let r = next.buy(who, world(), port.market, good, kg * i64::from(crates), at_most).map_err(why)?;
            ctx.records.push(market_record(&next));
            let counted = self.events.as_ref().map(|e| e.traded(port.market, good, who, -kg * i64::from(crates)));
            ctx.records.extend(counted.iter().map(|t| t.record.clone()));
            if jobs.buy_from_market(ctx, who, &sold_as, crates, place, Some(port.station), r.entries, r.quote.gross)? == Outcome::Applied {
                self.market = next;
                self.events.iter_mut().zip(counted).for_each(|(e, t)| e.keep(jobs, t, who));
            }
        }
        // Also after a repeat, in case the server stopped between the two.
        self.traded(jobs, port, Ctx::new(part("deal.did", tx, 0), now), who, Verb::Buy, good, kg * i64::from(crates))
    }

    fn sell<S: Storage>(&mut self, jobs: &mut Jobs<S>, town: &impl Town, ctx: Ctx, who: AccountId, items: &[ItemId], at_least: i64) -> Result<(), JobError> {
        let port = here(town, who)?;
        let distinct = items.iter().collect::<BTreeSet<_>>().len() == items.len();
        if items.is_empty() || items.len() > MOST_SWAPPED || !distinct {
            return Err(Refusal::Invalid.into());
        }
        // One transaction for each crate, under ids that depend on the request, so a repeat after a
        // crash sells only what is left.
        let sale_of = |item: ItemId| part("deal.sell", ctx.tx, item.0);
        let mut left = Vec::new();
        for item in items {
            if jobs.ledger_mut().applied(sale_of(*item))?.is_none() {
                left.push(*item);
            }
        }
        let mut trial = self.market.clone();
        let mut total = 0;
        let tax = town.tax(who);
        for item in &left {
            let c = self.sellable(jobs, town, port, who, *item).ok_or(Refusal::Gone)?;
            total += sell_one(&mut trial, port, tax, who, &c).map_err(why)?.0;
        }
        if left.len() == items.len() && total < at_least {
            return Err(Refusal::PriceMoved.into());
        }
        for item in left {
            let c = self.sellable(jobs, town, port, who, item).ok_or(Refusal::Gone)?;
            let back = jobs.item(item).is_some_and(|i| i.bought.as_deref() == Some(port.station));
            let mut next = self.market.clone();
            let (net, entries) = sell_one(&mut next, port, tax, who, &c).map_err(why)?;
            let mut one = Ctx::new(sale_of(item), ctx.now);
            one.records.push(market_record(&next));
            let counted = self.events.as_ref().map(|e| e.traded(port.market, &c.traded, who, c.kg));
            one.records.extend(counted.iter().map(|t| t.record.clone()));
            if jobs.sell_to_market(one, who, item, entries, net)? == Outcome::Applied {
                self.market = next;
                self.events.iter_mut().zip(counted).for_each(|(e, t)| e.keep(jobs, t, who));
                let ctx = Ctx::new(part("deal.did", sale_of(item), 1), ctx.now);
                if back {
                    self.sold_back(jobs, port, ctx, who, &c.traded, c.kg)?;
                } else {
                    self.traded(jobs, port, ctx, who, Verb::Sell, &c.traded, c.kg)?;
                }
            }
        }
        Ok(())
    }

    fn shift<S: Storage>(&self, jobs: &mut Jobs<S>, town: &impl Town, ctx: &Ctx, who: AccountId, items: &[ItemId], aboard: bool) -> Result<(), JobError> {
        let port = here(town, who)?;
        if items.is_empty() || items.len() > MOST_SWAPPED {
            return Err(Refusal::Invalid.into());
        }
        for item in items {
            let one = Ctx::new(part("deal.shift", ctx.tx, item.0), ctx.now);
            let info = jobs.item(*item).ok_or(Refusal::Gone)?;
            let ItemKind::Crate { good, job } = info.kind.clone() else { return Err(Refusal::Invalid.into()) };
            if jobs.content().goods.get(&good).is_none_or(|g| g.by_hand) {
                return Err(Refusal::NotAllowed.into());
            }
            let to = job.and_then(|j| jobs.job(j)).map(|j| j.to.clone()).filter(|to| port.has(to));
            let at = jobs.ledger().holder(*item).map(|h| h.place.clone()).ok_or(Refusal::Gone)?;
            match (at, aboard) {
                (Place::Site(s), true) if port.has(&s) => {
                    let ship = room_aboard(jobs, town, port, who, &good, 1)?;
                    jobs.shift(one, who, *item, Some((ship, usize::MAX)), port.freight)?;
                }
                (Place::Ship(ship), false) if town.docked(ship).is_some_and(|d| d.0 == port.station) => {
                    jobs.shift(one, who, *item, None, to.as_deref().unwrap_or(port.freight))?;
                }
                // Already where it should be, as after a repeat.
                (Place::Site(_), false) | (Place::Ship(_), true) => {}
                // Half done when the server stopped, and still in these hands.
                (Place::Hands(h), _) if h == who => {
                    let ship = if aboard { Some((room_aboard(jobs, town, port, who, &good, 1)?, usize::MAX)) } else { None };
                    jobs.shift(one, who, *item, ship, to.as_deref().unwrap_or(port.freight))?;
                }
                _ => return Err(Refusal::TooFar.into()),
            }
        }
        Ok(())
    }

    /// A trading or mining job counts what is bought where it starts and what is sold where it ends. Otherwise
    /// the bonus could be had without flying anywhere. If the server stops between a sale and this, the
    /// sale stands but that crate is not counted.
    #[allow(clippy::too_many_arguments)]
    fn traded<S: Storage>(&self, jobs: &mut Jobs<S>, port: &Port, ctx: Ctx, who: AccountId, verb: Verb, good: &str, kg: i64) -> Result<(), JobError> {
        let on: Vec<u64> = jobs
            .jobs_of(who)
            .filter(|j| jobs.content().def(&j.def).is_some_and(|d| matches!(d.work, Work::Trading | Work::Mining)))
            .filter(|j| station_of(jobs, if verb == Verb::Buy { &j.from } else { &j.to }) == Some(port.station))
            .map(|j| j.id)
            .collect();
        for job in on {
            jobs.did(Ctx::new(part("deal.job", ctx.tx, job.into()), ctx.now), who, Some(job), verb, good, kg.clamp(0, 1_000_000) as u32)?;
        }
        Ok(())
    }

    /// What a shop takes back was not bought for any job that starts there.
    fn sold_back<S: Storage>(&self, jobs: &mut Jobs<S>, port: &Port, ctx: Ctx, who: AccountId, good: &str, kg: i64) -> Result<(), JobError> {
        let of = |d: &tl_jobs::JobDef| matches!(d.work, Work::Trading | Work::Mining);
        let on: Vec<u64> = jobs.jobs_of(who).filter(|j| jobs.content().def(&j.def).is_some_and(of) && station_of(jobs, &j.from) == Some(port.station)).map(|j| j.id).collect();
        // Whoever bought more than the job asks for can sell the rest back.
        let here = |i: &ItemId| jobs.item(*i).is_some_and(|i| i.bought.as_deref() == Some(port.station) && matches!(&i.kind, ItemKind::Crate { good: g, .. } if jobs.content().traded(g) == good));
        let left: i64 = jobs.ledger().items().filter(|(i, h)| h.owner == who && here(i)).map(|(i, _)| i).filter_map(|i| if let ItemKind::Crate { good, .. } = &jobs.item(i)?.kind { crate_kg(jobs, good).ok() } else { None }).sum();
        for job in on {
            let Some(j) = jobs.job(job) else { continue };
            let steps = &jobs.content().jobs[&j.def].steps;
            let Some(step) = steps.iter().position(|s| matches!(&s.goal, tl_jobs::Goal::Do(Verb::Buy, g, _) if g == good)) else { continue };
            let gone = (i64::from(j.count_at(step as u8)) - left).clamp(0, kg.max(0));
            if gone > 0 {
                jobs.undid(Ctx::new(part("deal.undo", ctx.tx, job.into()), ctx.now), job, Verb::Buy, good, gone as u32)?;
            }
        }
        Ok(())
    }

    fn sellable<S: Storage>(&self, jobs: &Jobs<S>, town: &impl Town, port: &Port, who: AccountId, item: ItemId) -> Option<Goods> {
        let at = jobs.ledger().holder(item).filter(|h| h.owner == who)?;
        let aboard = match &at.place {
            Place::Site(s) if port.has(s) => false,
            Place::Ship(ship) if town.docked(*ship).is_some_and(|d| d.0 == port.station) => true,
            _ => return None,
        };
        let info = jobs.item(item).filter(|i| !i.listed)?;
        let ItemKind::Crate { good, job: None } = &info.kind else { return None };
        let kg = crate_kg(jobs, good).ok()? * i64::from(info.condition) / 1000;
        Some(Goods { item, traded: jobs.content().traded(good).into(), good: good.clone(), condition: info.condition, kg, aboard })
    }

    /// Every crate this player could sell or melt here, in a fixed order.
    pub(crate) fn all_sellable<S: Storage>(&self, jobs: &Jobs<S>, town: &impl Town, port: &Port, who: AccountId) -> Vec<Goods> {
        let mut mine: Vec<ItemId> = jobs.ledger().items().filter(|(_, h)| h.owner == who).map(|(i, _)| i).collect();
        mine.sort_unstable();
        mine.into_iter().filter_map(|i| self.sellable(jobs, town, port, who, i)).collect()
    }

    fn show_shop<S: Storage>(&mut self, jobs: &Jobs<S>, town: &impl Town, who: AccountId) -> Result<(), JobError> {
        let port = here(town, who)?;
        let tax = town.tax(who);
        let m = &self.market;
        let spec = m.spec().places.iter().find(|p| p.key == port.market).ok_or(Refusal::Invalid)?;
        let mine = self.all_sellable(jobs, town, port, who);
        let shelves = spec.shelves.iter().filter_map(|s| {
            let sold_as = jobs.content().freight(&s.good);
            let kg = crate_kg(jobs, sold_as).ok()?;
            let cost = |n: usize| m.quote_buy(port.market, &s.good, kg * n as i64).ok().map(|q| q.gross);
            let mut trial = m.clone();
            let mut total = 0;
            let bring = mine.iter().filter(|c| c.traded == s.good).take(MOST_SWAPPED).map_while(|c| {
                total += sell_one(&mut trial, port, tax, who, c).ok()?.0;
                Some(total)
            });
            Some(ShelfRow {
                bring: bring.collect(),
                good: s.good.clone(),
                sold_as: sold_as.into(),
                crate_kg: kg,
                stock_kg: m.stock(port.market, &s.good)?,
                room_kg: s.room,
                price: m.price(port.market, &s.good)?,
                buy: (1..=MOST_SWAPPED).map_while(cost).collect(),
                sell: m.quote_sell(port.market, &s.good, kg, Condition::Clean, tax).ok().map(|q| q.net),
            })
        });
        let crates = mine.iter().map(|c| OwnCrate { item: c.item, worth: sell_one(&mut m.clone(), port, tax, who, c).ok().map(|s| s.0), good: c.good.clone(), condition: c.condition, aboard: c.aboard }).collect();
        let on: BTreeSet<u64> = jobs.jobs_of(who).map(|j| j.id).collect();
        let hauled = |i: &ItemId| {
            let at_port = match jobs.ledger().holder(*i).map(|h| &h.place) {
                Some(Place::Site(s)) => port.has(s),
                Some(Place::Ship(ship)) => town.docked(*ship).is_some_and(|d| d.0 == port.station),
                _ => false,
            };
            let freight = |good: &str| jobs.content().goods.get(good).is_some_and(|g| !g.by_hand);
            at_port && jobs.item(*i).is_some_and(|i| matches!(&i.kind, ItemKind::Crate { good, job: Some(j) } if on.contains(j) && freight(good)))
        };
        let mut cargo: Vec<ItemId> = jobs.ledger().items().map(|(i, _)| i).filter(hauled).collect();
        cargo.sort_unstable();
        let cargo = cargo.into_iter().filter_map(|i| own_crate(jobs, i)).collect();
        let book = &mut self.traders.entry(who).or_default().book;
        let before = book.clone();
        book.look(m, port.market);
        if *book != before {
            self.dirty.insert(who);
        }
        let mut seen = Vec::new();
        for p in m.spec().places.iter().filter(|p| p.key != port.market) {
            for s in &p.shelves {
                if let Some(x) = book.get(&p.key, &s.good) {
                    seen.push(SeenPrice { place: p.key.clone(), good: s.good.clone(), price: x.price, stock_kg: x.stock, age: m.minute() - x.minute });
                }
            }
        }
        seen.sort_by_key(|s| s.age);
        seen.truncate(MOST_SEEN);
        let shop = Shop { place: port.market.into(), outpost: (!port.is_its_own()).then(|| port.station.into()), minute: m.minute(), tax_bp: tax, furnace: self.works.furnace(port), shelves: shelves.collect(), crates, cargo, ports: priced().map(String::from).collect(), seen };
        self.out.push((who, DealNews::Shop(shop)));
        Ok(())
    }

    // Stalls and orders

    fn show_stalls<S: Storage>(&mut self, jobs: &Jobs<S>, town: &impl Town, who: AccountId) -> Result<(), JobError> {
        let port = here(town, who)?;
        let listings = jobs.listings().filter(|(_, l)| port.has(&l.site)).filter_map(|(id, l)| {
            let info = jobs.item(l.item)?;
            let good = match &info.kind {
                ItemKind::Crate { good, .. } => good,
                ItemKind::Gear { design, .. } => design,
                ItemKind::Ship { .. } | ItemKind::Rover { .. } => return None,
            };
            Some(ListingCard { id, good: good.clone(), condition: info.condition, price: l.price, seller: self.name(l.seller), mine: l.seller == who, gear: town.gear(l.item) })
        });
        let orders = jobs.orders().filter(|(_, o)| port.has(&o.site)).map(|(id, o)| OrderCard {
            id,
            good: o.good.clone(),
            price: o.price,
            left: o.left,
            buyer: self.name(o.buyer),
            mine: o.buyer == who,
            ends: o.ends,
        });
        let kept = |h: &Holder| h.owner == who && matches!(&h.place, Place::Store(s) if port.has(s));
        let mut stored: Vec<ItemId> = jobs.ledger().items().filter(|(i, h)| kept(h) && jobs.item(*i).is_some_and(|i| !i.listed)).map(|(i, _)| i).collect();
        stored.sort_unstable();
        let locker = locker(who);
        let mut gear: Vec<ItemId> = jobs.ledger().items_at(&locker.place).filter(|i| jobs.ledger().holder(*i) == Some(&locker)).collect();
        gear.sort_unstable();
        let gear = gear.into_iter().filter_map(|i| town.gear(i)).collect();
        let news = DealNews::Stalls { place: port.market.into(), listings: listings.collect(), orders: orders.collect(), stored: stored.into_iter().filter_map(|i| own_crate(jobs, i)).collect(), gear };
        self.out.push((who, news));
        Ok(())
    }

    // Contracts

    fn post<S: Storage>(&mut self, jobs: &mut Jobs<S>, town: &impl Town, ctx: Ctx, who: AccountId, mut f: ContractForm) -> Result<(), JobError> {
        if let (true, Some(first)) = (f.from.is_empty(), f.crates.first()) {
            let Some(Place::Site(at)) = jobs.ledger().holder(*first).map(|h| &h.place) else { return Err(Refusal::TooFar.into()) };
            f.from.clone_from(at);
        }
        if [GUARD, GUNNER, BOUNTY].contains(&f.kind.as_str()) {
            // It is about a person, not a place. It is posted where they are.
            f.from = here(town, who)?.freight.into();
            f.to.clone_from(&f.from);
        }
        if f.kind == ESCORT {
            // The trip starts where they are.
            let port = here(town, who)?;
            f.from = port.freight.into();
            f.count = 1;
            if port.has(&f.to) {
                return Err(Refusal::Invalid.into());
            }
        }
        if f.kind == BOUNTY {
            f.count = 1;
            if !self.wanted(town, who).iter().any(|w| w.key == f.about) {
                return Err(Refusal::Gone.into());
            }
        }
        if f.kind == GUNNER && !town.has_turret(who) {
            return Err(Refusal::NotAllowed.into());
        }
        let built = |s: &str| jobs.content().spots.contains_key(s);
        if !CHECKED.contains(&f.kind.as_str()) || !built(&f.from) || !built(&f.to) {
            return Err(Refusal::Invalid.into());
        }
        let terms = Contract { about: f.about, count: f.count, share_bp: f.share_bp, least_share: f.least_share, costs: f.costs };
        let wanted = NewContract { kind: f.kind, terms, from: f.from, to: f.to, crates: f.crates, flat: f.flat, bond: f.bond, hours: f.hours };
        jobs.post(ctx, who, wanted).map(drop)
    }

    /// Everybody the law wants but this player, whose name we know.
    fn wanted(&self, town: &impl Town, but: AccountId) -> Vec<WantedCard> {
        let all = self.traders.iter().filter(|(who, t)| **who != but && !t.name.is_empty());
        all.filter_map(|(who, t)| Some(WantedCard { key: wanted_key(*who), name: t.name.clone(), bounty: town.price_on(*who)? })).collect()
    }
    /// Who a bounty is about, by what [`wanted_key`] gave.
    pub(crate) fn named(&self, key: &str) -> Option<(AccountId, &str)> {
        self.traders.iter().find(|(who, _)| wanted_key(**who) == key).map(|(who, t)| (*who, t.name.as_str()))
    }

    fn show_contracts<S: Storage>(&mut self, jobs: &Jobs<S>, town: &impl Town, who: AccountId) -> Result<(), JobError> {
        let here = town.port(who);
        let open = jobs.postings().map(|(id, p)| {
            let mut w = p.wanted.clone();
            if w.kind == BOUNTY {
                w.terms.about = self.named(&w.terms.about).map_or_else(String::new, |n| n.1.into());
            }
            ContractCard {
                id,
                poster: self.name(p.poster),
                mine: p.poster == who,
                ends: p.ends,
                goods: w.crates.iter().filter_map(|i| own_crate(jobs, *i)).map(|c| c.good).collect(),
                form: ContractForm {
                    kind: w.kind,
                    about: w.terms.about,
                    count: w.terms.count,
                    from: w.from,
                    to: w.to,
                    crates: w.crates,
                    flat: w.flat,
                    share_bp: w.terms.share_bp,
                    least_share: w.terms.least_share,
                    costs: w.terms.costs,
                    bond: w.bond,
                    hours: w.hours,
                },
            }
        });
        let sites = PORTS.iter().filter(|p| Some(p.station) != here).map(|p| p.freight.to_owned());
        let news = DealNews::Contracts { open: open.collect(), sites: sites.collect(), wanted: self.wanted(town, who) };
        self.out.push((who, news));
        Ok(())
    }

    // Face to face

    fn table(&self, who: AccountId) -> Option<usize> {
        self.tables.iter().position(|t| t.sides().iter().any(|s| s.who == who))
    }

    fn ask_swap<S: Storage>(&mut self, jobs: &Jobs<S>, town: &impl Town, who: AccountId, with: EntityId) -> Result<(), JobError> {
        let other = near(town, who, with)?;
        if self.table(who).is_some() || self.table(other).is_some() {
            return Err(Refusal::Busy.into());
        }
        if self.asked.contains(&(other, who)) {
            self.asked.retain(|(a, b)| ![*a, *b].contains(&who) && ![*a, *b].contains(&other));
            self.tables.push(tl_jobs::SwapTable::new(other, who));
            self.show_table(jobs, town, self.tables.len() - 1);
        } else if !self.asked.contains(&(who, other)) {
            let by = town.body(who).ok_or(Refusal::Gone)?;
            self.asked.push((who, other));
            self.out.push((other, DealNews::SwapAsked { by }));
        }
        Ok(())
    }

    fn offer<S: Storage>(&mut self, jobs: &Jobs<S>, town: &impl Town, who: AccountId, credits: i64, items: Vec<ItemId>) -> Result<(), JobError> {
        let i = self.table(who).ok_or(Refusal::Gone)?;
        if credits > jobs.ledger().credits(who) {
            return Err(Refusal::NotEnoughMoney.into());
        }
        let laid_out = within_reach(jobs, town, who);
        if items.iter().any(|i| !laid_out.iter().any(|c| c.item == *i)) {
            return Err(Refusal::TooFar.into());
        }
        self.tables[i].offer(who, credits, items)?;
        self.show_table(jobs, town, i);
        Ok(())
    }

    fn agree<S: Storage>(&mut self, jobs: &mut Jobs<S>, town: &impl Town, ctx: Ctx, who: AccountId, rev: u32) -> Result<(), JobError> {
        let i = self.table(who).ok_or(Refusal::Gone)?;
        if self.tables[i].agree(who, rev)? {
            // Things may have been carried off since they were offered.
            let sides = self.tables[i].sides().clone();
            for s in &sides {
                let laid_out = within_reach(jobs, town, s.who);
                if s.items.iter().any(|i| !laid_out.iter().any(|c| c.item == *i)) {
                    let _ = self.tables[i].offer(s.who, s.credits, vec![]);
                    self.show_table(jobs, town, i);
                    return Err(Refusal::TooFar.into());
                }
            }
            if let Err(e) = jobs.swap(ctx, &mut self.tables[i]) {
                // Both must look again before trying once more.
                let _ = self.tables[i].offer(who, sides.iter().find(|s| s.who == who).map_or(0, |s| s.credits), vec![]);
                self.show_table(jobs, town, i);
                return Err(e);
            }
            self.end_swap(who, true);
        } else {
            self.show_table(jobs, town, i);
        }
        Ok(())
    }

    fn end_swap(&mut self, who: AccountId, done: bool) {
        if let Some(i) = self.table(who) {
            for s in self.tables.remove(i).sides() {
                self.out.push((s.who, DealNews::SwapOver { done }));
            }
        }
    }

    fn show_table<S: Storage>(&mut self, jobs: &Jobs<S>, town: &impl Town, i: usize) {
        let t = &self.tables[i];
        let [a, b] = t.sides();
        let side = |s: &tl_jobs::Side| SwapSide { credits: s.credits, crates: s.items.iter().filter_map(|i| own_crate(jobs, *i)).collect(), agreed: s.agreed() };
        for (me, other) in [(a, b), (b, a)] {
            let Some(with) = town.body(other.who) else { continue };
            let view = SwapView { with, rev: t.rev(), mine: side(me), theirs: side(other), can_offer: within_reach(jobs, town, me.who) };
            self.out.push((me.who, DealNews::Swap(view)));
        }
    }
}

/// Where the harbour puts crates it brings in, at this port or else at the first.
pub(crate) fn freight_site(station: Option<&str>) -> &'static str {
    PORTS.iter().find(|p| Some(p.station) == station).unwrap_or(&PORTS[0]).freight
}

/// The market of a station, if it has a shop.
pub(crate) fn market_of(station: &str) -> Option<&'static str> {
    port_named(station).map(|p| p.market)
}

impl Port {
    /// Sites are named `place.spot`, and places in jobs data go by the station's or the market's name.
    fn has(&self, site: &str) -> bool {
        site.split('.').next().is_some_and(|p| p == self.station || p == self.market && self.is_its_own())
    }
    /// Whether the stock here is this place's own, and not that of a town it gets its goods from.
    pub(crate) fn is_its_own(&self) -> bool {
        self.market == self.station || PORTS.iter().any(|t| t.station == self.station)
    }
}

pub(crate) struct Goods {
    pub item: ItemId,
    pub good: String,
    /// What the shop calls it.
    pub traded: String,
    pub condition: u16,
    /// What is left of it.
    pub kg: i64,
    pub aboard: bool,
}

/// What the seller gets and everything that moves, after tax.
fn sell_one(market: &mut Market, port: &Port, tax: i64, who: AccountId, c: &Goods) -> Result<(i64, Vec<Entry>), MarketError> {
    let r = market.sell(who, world(), port.market, &c.traded, c.kg, Condition::Clean, tax, 0)?;
    Ok((r.quote.net, r.entries))
}

pub(crate) fn here(town: &impl Town, who: AccountId) -> Result<&'static Port, JobError> {
    Ok(town.port(who).and_then(port_named).ok_or(Refusal::TooFar)?)
}

/// Someone to deal with, standing near.
fn near(town: &impl Town, who: AccountId, other: EntityId) -> Result<AccountId, JobError> {
    let other = town.account(other).filter(|o| *o != who).ok_or(Refusal::Gone)?;
    if town.apart(who, other) < TALK { Ok(other) } else { Err(Refusal::TooFar.into()) }
}

fn station_of<'a, S: Storage>(jobs: &'a Jobs<S>, site: &str) -> Option<&'a str> {
    jobs.content().sites.get(site).map(|s| s.station.as_str())
}

pub(crate) fn crate_kg<S: Storage>(jobs: &Jobs<S>, good: &str) -> Result<i64, JobError> {
    Ok(jobs.content().goods.get(good).ok_or(Refusal::Invalid)?.crate_mass_kg.round() as i64)
}

fn own_crate<S: Storage>(jobs: &Jobs<S>, item: ItemId) -> Option<OwnCrate> {
    let info = jobs.item(item)?;
    let ItemKind::Crate { good, .. } = &info.kind else { return None };
    let aboard = jobs.ledger().holder(item).is_some_and(|h| matches!(h.place, Place::Ship(_)));
    Some(OwnCrate { item, good: good.clone(), condition: info.condition, aboard, worth: None })
}

/// Crates this person can put on the table: theirs, not promised to anyone, and near.
fn within_reach<S: Storage>(jobs: &Jobs<S>, town: &impl Town, who: AccountId) -> Vec<OwnCrate> {
    let free = |i: &ItemId| jobs.item(*i).is_some_and(|i| !i.listed && matches!(i.kind, ItemKind::Crate { job: None, .. }));
    let mut mine: Vec<ItemId> = jobs.ledger().items().filter(|(_, h)| h.owner == who).map(|(i, _)| i).filter(free).collect();
    mine.sort_unstable();
    mine.into_iter().filter(|i| town.crate_away(who, *i) < LAID_OUT).filter_map(|i| own_crate(jobs, i)).collect()
}

/// This player's ship at this port, if so many more crates fit in it.
pub(crate) fn room_aboard<S: Storage>(jobs: &Jobs<S>, town: &impl Town, port: &Port, who: AccountId, good: &str, crates: u32) -> Result<ItemId, JobError> {
    let edge = jobs.content().goods.get(good).ok_or(Refusal::Invalid)?.crate_edge_m;
    let mut ships: Vec<ItemId> = jobs.ledger().items().filter(|(_, h)| h.owner == who).map(|(i, _)| i).collect();
    ships.sort_unstable();
    let mut found = ships.into_iter().filter_map(|i| Some((i, town.docked(i)?))).filter(|(_, d)| d.0 == port.station).peekable();
    found.peek().ok_or(Refusal::TooFar)?;
    let fits = |(ship, (_, bays)): &(ItemId, (&str, Vec<f64>))| {
        let bays = bays.iter().filter(|size| **size + 1e-6 >= edge).count();
        bays >= jobs.ledger().items_at(&Place::Ship(*ship)).count() + crates as usize
    };
    Ok(found.find(fits).map(|(ship, _)| ship).ok_or(Refusal::NoSpace)?)
}
