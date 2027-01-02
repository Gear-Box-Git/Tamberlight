//! Workshops in the running game, and what bases share with them. Switched on with `--preview craft`;
//! `--preview bases` brings [`crate::bases`] as well. Without either this does not exist.
//!
//! The rules are in `tl-craft` and `tl-bases`. This decides which bench or base someone stands at, what
//! they may reach there, and turns crates into the loose goods that both work with.

use crate::{
    bases::{Firms, Homes},
    deals::{here, part, Town},
};
use glam::DVec3;
use std::collections::{BTreeMap, BTreeSet};
use tl_bases::{Bases, By, Owner};
use tl_core::{make::*, msg::Refusal, AccountId, ItemId, Pose, Tick, TxId, TICK_HZ};
use tl_craft::{Bench, CraftError, Crafts, Fault, Maker, Rules, Work};
use tl_gear::catalogue::Maker as Brand;
use tl_jobs::{crate_id, Ctx, ItemKind, JobError, Jobs, Notice};
use tl_ledger::{Asset, Batch, Entry, Holder, Outcome, Place, RecordChange, Storage};
use tl_social::Right;
use tl_world::World;

pub const KIND_MAKING: &str = "making";
const KEY_CLOCK: &str = "clock";
const KEY_SECRET: &str = "secret";
pub const KIND_NAME: &str = "making_name";

/// Crates this near can be emptied, and a ship this near filled, metres. Dock hands or drones carry them. From one end of
/// a base to a ship beside the other.
const REACH: f64 = 200.0;
/// Kilograms of material one person can keep at a port's workshop.
const DRAWER: i64 = 20_000;
/// Crates in one request.
const MOST_CRATES: usize = 24;
/// The most time that passes in workshops and bases while the server is off, minutes. Someone who hosts
/// their own game finds last night's work done, and a server that was down for a month has not cost
/// anyone their base.
const MOST_AWAY: i64 = 24 * 60;
/// Gear someone owns and is not wearing.
pub use tl_jobs::LOCKER;

/// Ports with a workshop anyone may use, and the level of its bench.
const WORKSHOPS: [(&str, u8); 2] = [("corrin", 2), ("vantry", 1)];

/// Whom to do well for before a maker sells its plans, as clients in `data/jobs/clients.ron`. Kettle &
/// Pike hires nobody, but asks the City Guard, who buy there.
const TRUSTED_BY: [(Brand, &str); 8] = [
    (Brand::Harrow, "harrow"),
    (Brand::Ostrell, "ostrell"),
    (Brand::Reefwright, "reefwright"),
    (Brand::Dray, "dray"),
    (Brand::Calloway, "calloway"),
    (Brand::Halloran, "race_office"),
    (Brand::Patchwork, "union"),
    (Brand::Kettle, "vantry.guard"),
];

/// What bases need to know about the rest of the game, besides what trade does.
pub trait Land: Town {
    /// Where someone's feet are in a moon's own frame, on foot or aboard a ship standing on the ground.
    fn stands(&self, who: AccountId, body: u16) -> Option<DVec3>;
    /// Ships and loose crates as balls, in the axes of `at`: middle and radius.
    fn heavy_things(&self, at: &Pose) -> Vec<(DVec3, f64)>;
    /// Ships of theirs that stand on the ground, how far off, and the size of crate each bay takes.
    fn ships(&self, who: AccountId) -> Vec<(ItemId, f64, Vec<f64>)>;
    /// The parts that someone has fitted to a gun that is put away.
    fn fitted(&self, _gun: ItemId) -> Vec<String> {
        Vec::new()
    }
    fn firms(&self) -> Firms<'_> {
        Firms::default()
    }
}

/// Minutes for workshops and bases. It runs with the world, and goes on for a while when that stops.
#[derive(Clone, Copy, Debug, Default, serde::Serialize, serde::Deserialize)]
struct Clock {
    /// How far it is ahead of the world's own time.
    ahead: i64,
    /// Unix seconds when it was last saved.
    seen: u64,
}

impl Clock {
    fn world(tick: Tick) -> i64 {
        (tick.0 / (60 * u64::from(TICK_HZ))) as i64
    }
    fn now(&self, tick: Tick) -> i64 {
        Self::world(tick) + self.ahead
    }
}

/// Where someone works: a port's workshop or a base.
pub(crate) struct Desk {
    pub key: String,
    pub level: u8,
    /// The base it is in.
    pub base: Option<u64>,
    pub goods: Holder,
    /// Kilograms that still fit in.
    pub room: i64,
    /// The site where a filled crate comes out.
    pub freight: Option<&'static str>,
    pub may: Leave,
}

/// One moment, as passed down.
#[derive(Clone, Copy)]
pub(crate) struct Moment<'a> {
    pub world: &'a World,
    pub now: i64,
    /// How far `now` is ahead of the world's own time.
    pub ahead: i64,
    pub firms: Firms<'a>,
}

impl<'a> Moment<'a> {
    pub fn by(self, who: AccountId) -> By<'a> {
        self.firms.by(who)
    }
    /// Whose a base is to be: theirs, or their company's. `None` without a company.
    pub fn owner(self, who: AccountId, company: bool) -> Option<Owner> {
        if company { self.firms.social?.company_of(who).map(|c| Owner::Company(c.0)) } else { Some(Owner::Person(who)) }
    }
}

/// Something a player made.
pub(crate) struct WorkOf<'a> {
    pub design: &'a tl_craft::Design,
    pub quality: i64,
    pub by: &'a str,
}

pub struct Making {
    pub(crate) crafts: Crafts,
    pub(crate) homes: Option<Homes>,
    /// Guns, suits and ship parts can be made, and not only materials. They are of no use in a world without
    /// fighting, so this comes with `Preview::Craft`.
    pub(crate) things: bool,
    clock: Clock,
    /// Mentors and students of whoever asks now. They keep out of each other's stores.
    pub(crate) hands_off: BTreeSet<AccountId>,
    /// Those of them whom the one asking teaches.
    pub(crate) students: BTreeSet<AccountId>,
    pub(crate) names: BTreeMap<AccountId, String>,
    new_names: BTreeSet<AccountId>,
    /// Orders ready up to this minute have been announced.
    told: i64,
    pub(crate) out: Vec<(AccountId, MakeNews)>,
    /// Crates that went into or out of a store here, for whoever draws them.
    pub(crate) moved: Vec<Notice>,
}

pub(crate) fn bad_craft(e: Fault) -> JobError {
    use CraftError as C;
    match e {
        Fault::Ledger(e) => JobError::Ledger(e),
        Fault::BadRecord(e) => JobError::BadRecord(e),
        Fault::No(e) => JobError::Refused(match e {
            C::UnknownPlan | C::BadAmount | C::AlreadyKnown => Refusal::Invalid,
            C::NotLearned | C::NotTrusted | C::BenchTooSmall | C::NotYours => Refusal::NotAllowed,
            C::BenchFull | C::NotReady | C::Finished => Refusal::Busy,
            C::NotEnoughGoods | C::UnknownOrder => Refusal::Gone,
            C::NotEnoughMoney => Refusal::NotEnoughMoney,
        }),
    }
}

fn hex(who: AccountId) -> String {
    format!("{:032x}", who.0)
}
fn json(kind: &str, key: String, v: &impl serde::Serialize) -> RecordChange {
    RecordChange::put(kind, key, serde_json::to_vec(v).expect("plain data"))
}

impl Making {
    /// Opens what was saved. `bases` also switches bases on.
    pub fn open<S: Storage>(jobs: &mut Jobs<S>, unix: u64, tick: Tick, bases: bool) -> Result<Self, String> {
        let text = |e: &dyn std::fmt::Display| e.to_string();
        let l = jobs.ledger_mut();
        let rows: BTreeMap<String, Vec<u8>> = l.records(KIND_MAKING).map_err(|e| text(&e))?.into_iter().collect();
        let mut clock: Clock = rows.get(KEY_CLOCK).map_or(Ok(Clock { ahead: 0, seen: unix }), |v| serde_json::from_slice(v)).map_err(|e| text(&e))?;
        clock.ahead += ((unix.saturating_sub(clock.seen) / 60) as i64).min(MOST_AWAY);
        clock.seen = unix;
        let mut records = vec![json(KIND_MAKING, KEY_CLOCK.into(), &clock)];
        let secret = match rows.get(KEY_SECRET) {
            Some(v) => serde_json::from_slice(v).map_err(|e| text(&e))?,
            None => {
                let s: u64 = rand::random();
                records.push(json(KIND_MAKING, KEY_SECRET.into(), &s));
                s
            }
        };
        l.commit(Batch { tx: TxId(rand::random()), entries: vec![], records }).map_err(|e| text(&e))?;
        let mut names = BTreeMap::new();
        for (k, v) in l.records(KIND_NAME).map_err(|e| text(&e))? {
            if let (Ok(who), Ok(name)) = (u128::from_str_radix(&k, 16), serde_json::from_slice(&v)) {
                names.insert(AccountId(who), name);
            }
        }
        let crafts = Crafts::open(l, Rules::standard()).map_err(|e| text(&e))?;
        let homes = if bases { Some(Homes::open(l, secret.into())?) } else { None };
        let told = clock.now(tick);
        Ok(Self { crafts, homes, things: false, clock, hands_off: BTreeSet::new(), students: BTreeSet::new(), names, new_names: BTreeSet::new(), told, out: vec![], moved: vec![] })
    }

    pub fn crafts(&self) -> &Crafts {
        &self.crafts
    }
    pub fn homes(&self) -> Option<&Homes> {
        self.homes.as_ref()
    }
    pub(crate) fn homes_mut(&mut self) -> Option<&mut Homes> {
        self.homes.as_mut()
    }
    /// Minutes, on the clock that orders and bases go by.
    pub fn minute(&self, tick: Tick) -> i64 {
        self.clock.now(tick)
    }
    pub fn take_out(&mut self) -> Vec<(AccountId, MakeNews)> {
        std::mem::take(&mut self.out)
    }
    pub fn take_moved(&mut self) -> Vec<Notice> {
        std::mem::take(&mut self.moved)
    }
    /// The first things someone hears on joining: what is open, and where their bases are.
    pub fn hello(&self, by: By, tick: Tick) -> Vec<MakeNews> {
        let mut out = vec![MakeNews::Open { bases: self.homes.is_some(), things: self.things }];
        out.extend(self.homes.as_ref().map(|h| MakeNews::Bases(h.cards(by, self.clock.now(tick)))));
        out
    }

    fn moment<'a>(&self, world: &'a World, tick: Tick, firms: Firms<'a>) -> Moment<'a> {
        Moment { world, now: self.clock.now(tick), ahead: self.clock.ahead, firms }
    }

    /// Whether something keeps them on this server: a base, or work on a bench.
    pub fn keeps(&self, who: AccountId) -> bool {
        let base = |h: &Homes| h.bases().bases().any(|(_, b)| b.owner == Owner::Person(who));
        self.crafts.orders_of(who).next().is_some() || self.homes.as_ref().is_some_and(base)
    }
    pub fn moved_away<S: Storage>(&mut self, l: &mut tl_ledger::Ledger<S>, who: AccountId) -> Result<(), Fault> {
        self.names.remove(&who);
        self.new_names.remove(&who);
        self.crafts.read_again(l)
    }
    /// What they know, and how good their things are, came with them.
    pub fn moved_in<S: Storage>(&mut self, l: &mut tl_ledger::Ledger<S>, who: AccountId, name: Option<&[u8]>) -> Result<(), Fault> {
        if let Some(name) = name.and_then(|n| serde_json::from_slice(n).ok()) {
            self.names.insert(who, name);
        }
        self.crafts.read_again(l)
    }

    /// What goes with the game's regular save. A crash loses at most a few seconds of it.
    pub fn records(&mut self, unix: u64) -> Vec<RecordChange> {
        self.clock.seen = unix;
        let mut out = vec![json(KIND_MAKING, KEY_CLOCK.into(), &self.clock)];
        out.extend(std::mem::take(&mut self.new_names).into_iter().filter_map(|w| Some(json(KIND_NAME, hex(w), self.names.get(&w)?))));
        if let Some(h) = &mut self.homes {
            out.extend(h.records());
        }
        out
    }

    /// Once a second.
    pub fn step<S: Storage>(&mut self, jobs: &mut Jobs<S>, world: &World, tick: Tick, firms: Firms) -> Result<(), JobError> {
        let at = self.moment(world, tick, firms);
        if at.now > self.told {
            for (_, o) in self.crafts.orders().filter(|(_, o)| (self.told + 1..=at.now).contains(&o.ready)) {
                self.out.push((o.owner, MakeNews::Ready { bench: o.bench.clone(), what: what(&o.work).0 }));
            }
            self.told = at.now;
        }
        self.run_bases(jobs, at)
    }

    /// True for asks that can add to the save, which are limited to so many a minute.
    pub fn saves(ask: &MakeAsk) -> bool {
        use MakeAsk as A;
        !matches!(ask, A::Bench | A::Mine | A::Base | A::Ground | A::Survey { .. } | A::Course { .. })
    }

    #[allow(clippy::too_many_arguments)]
    pub fn ask<S: Storage>(&mut self, jobs: &mut Jobs<S>, land: &impl Land, world: &World, tick: Tick, ctx: Ctx, who: AccountId, ask: MakeAsk) -> Result<(), JobError> {
        jobs.ready()?;
        self.crafts.ready(jobs.ledger_mut()).map_err(bad_craft)?;
        self.meet(land, who);
        let at = self.moment(world, tick, land.firms());
        use MakeAsk as A;
        if !self.things && matches!(ask, A::Make { .. } | A::BuyPlan { .. } | A::TakeApart { .. }) {
            return Err(Refusal::Invalid.into());
        }
        // At a base the bench is part of it.
        let on_bench = matches!(ask, A::Bench | A::Make { .. } | A::Refine { .. } | A::Collect { .. } | A::Stop { .. } | A::BuyPlan { .. } | A::TakeApart { .. } | A::Reclaim);
        let on_store = matches!(ask, A::Bring { .. } | A::Pack { .. });
        if !on_bench && !on_store {
            return self.ask_base(jobs, land, at, ctx, who, ask);
        }
        let desk = self.desk(jobs, land, at, who)?;
        match ask {
            A::Bring { items } => self.bring(jobs, land, at, &ctx, who, &desk, &items)?,
            A::Pack { crate_of, aboard } => self.pack(jobs, land, ctx, who, &desk, &crate_of, aboard)?,
            other => self.work(jobs, land, at, ctx, who, &desk, other)?,
        }
        match desk.base {
            Some(id) if on_store => self.show_base(jobs, land, at, who, id),
            _ => self.show_bench(jobs, land, at, who),
        }
    }

    /// Names outlive visits, so that a gun can say who made it.
    fn meet(&mut self, land: &impl Land, who: AccountId) {
        if let Some(name) = land.name(who).filter(|n| self.names.get(&who) != Some(n)) {
            self.names.insert(who, name);
            self.new_names.insert(who);
        }
    }

    /// The base someone stands at, if they belong to it, or else the workshop of the port they are at.
    fn desk<S: Storage>(&mut self, jobs: &mut Jobs<S>, land: &impl Land, at: Moment, who: AccountId) -> Result<Desk, JobError> {
        if let Some(d) = self.base_desk(jobs, land, at, who)? {
            return Ok(d);
        }
        let port = here(land, who)?;
        let (key, level) = WORKSHOPS.into_iter().find(|w| w.0 == port.station).ok_or(Refusal::TooFar)?;
        let key = format!("works.{key}");
        let goods = Holder::new(who, Place::Store(key.clone()));
        let held: i64 = self.heaps(jobs, &goods).iter().map(|h| h.kg).sum();
        let may = Leave { work: true, take: true, ..Leave::default() };
        Ok(Desk { key, level, base: None, goods, room: (DRAWER - held).max(0), freight: Some(port.freight), may })
    }

    #[allow(clippy::too_many_arguments)]
    fn work<S: Storage>(&mut self, jobs: &mut Jobs<S>, land: &impl Land, at: Moment, ctx: Ctx, who: AccountId, desk: &Desk, ask: MakeAsk) -> Result<(), JobError> {
        let c = tl_craft::Ctx { tx: ctx.tx, now: at.now };
        let bench = Bench { key: &desk.key, level: desk.level };
        let by = Maker { who, goods: &desk.goods };
        if !desk.may.work {
            return Err(Refusal::NotAllowed.into());
        }
        let trust = |s: &Self, jobs: &Jobs<S>, design: &str| s.crafts.rules().designs.get(design).map_or(0, |m| m.design.maker.map_or(5, |b| trusts(jobs, who, b)));
        // What is made at a base is the maker's, so it needs leave to take the material.
        let taking = matches!(ask, MakeAsk::Make { .. });
        if taking && !desk.may.take {
            return Err(Refusal::NotAllowed.into());
        }
        let l = |jobs: &mut Jobs<S>| -> Result<bool, JobError> { Ok(jobs.ledger_mut().applied(ctx.tx)?.is_some()) };
        let done = match ask {
            MakeAsk::Bench => return Ok(()),
            MakeAsk::Make { design } => self.crafts.make(jobs.ledger_mut(), c, by, bench, &design),
            MakeAsk::Refine { process, batches } => self.crafts.process(jobs.ledger_mut(), c, by, bench, &process, batches.into()),
            MakeAsk::Collect { order } => {
                if l(jobs)? {
                    return Ok(());
                }
                let o = self.crafts.order(order).filter(|o| self.may_collect(o, desk, at.by(who))).ok_or(Refusal::Gone)?;
                let maker = o.owner;
                let to = match &o.work {
                    Work::Thing(_) => Holder::new(who, Place::Store(LOCKER.into())),
                    Work::Goods { kg, .. } if *kg > desk.room => return Err(Refusal::NoSpace.into()),
                    Work::Goods { .. } => desk.goods.clone(),
                };
                self.crafts.collect(jobs.ledger_mut(), c, maker, order, &to)
            }
            MakeAsk::Stop { order } => {
                if l(jobs)? {
                    return Ok(());
                }
                self.crafts.order(order).filter(|o| o.owner == who && o.bench == desk.key).ok_or(Refusal::Gone)?;
                self.crafts.stop(jobs.ledger_mut(), c, who, order)
            }
            MakeAsk::BuyPlan { design } => {
                let trust = trust(self, jobs, &design);
                self.crafts.buy_plan(jobs.ledger_mut(), ctx.tx, who, &design, trust)
            }
            MakeAsk::TakeApart { item } => {
                if l(jobs)? {
                    return Ok(());
                }
                if desk.level == 0 {
                    return Err(Refusal::NotAllowed.into());
                }
                // Only what is put away here or in their locker, never what someone wears or fires.
                let put_away = |h: &&Holder| h.owner == who && h.place == Place::Store(LOCKER.into());
                jobs.ledger().holder(item).filter(put_away).ok_or(Refusal::Gone)?;
                // They would be lost with the gun.
                if !land.fitted(item).is_empty() {
                    return Err(Refusal::Busy.into());
                }
                let key = self.crafts.made(item).map(|m| m.item.clone()).ok_or(Refusal::Gone)?;
                self.crafts.take_apart(jobs.ledger_mut(), ctx.tx, by, item, &key)
            }
            MakeAsk::Reclaim => {
                return if desk.base.is_some() { Err(Refusal::TooFar.into()) } else { self.reclaim(jobs, at, &ctx, who, desk) };
            }
            _ => return Err(Refusal::Invalid.into()),
        };
        done.map(drop).map_err(bad_craft)
    }

    /// Whether an order can be collected here. What someone made is theirs, but goods refined at a base were made
    /// of the base's own, so anyone who works there can put them in its store.
    fn may_collect(&self, o: &tl_craft::Order, desk: &Desk, by: By) -> bool {
        let goods = matches!(o.work, Work::Goods { .. });
        if o.bench == desk.key {
            return o.owner == by.who || goods && desk.base.is_some() && desk.may.work;
        }
        // Orders at a base that is gone can be collected anywhere, and so can a thing whose maker is no longer let in.
        let Some(id) = o.bench.strip_prefix("base.").and_then(|id| id.parse().ok()) else { return false };
        let Some(bases) = self.homes.as_ref().map(|h| h.bases()) else { return false };
        o.owner == by.who && (bases.base(id).is_none() || !goods && !bases.may(id, by, tl_bases::Need::Use))
    }

    /// Where things of theirs wait after a base is gone, and those of their company if they may take from it.
    fn lost(&self, at: Moment, who: AccountId) -> Vec<Holder> {
        let company = at.firms.social.and_then(|s| s.company_of(who)).filter(|(_, x)| x.may(who, Right::Remove) && !x.givers().any(|a| self.hands_off.contains(a)));
        let owners = [Some(Owner::Person(who)), company.map(|c| Owner::Company(c.0))];
        owners.into_iter().flatten().map(Bases::lost).collect()
    }

    /// What was left when a base was given up or cleared comes to a port's workshop.
    fn reclaim<S: Storage>(&mut self, jobs: &mut Jobs<S>, at: Moment, ctx: &Ctx, who: AccountId, desk: &Desk) -> Result<(), JobError> {
        let all = self.lost(at, who);
        let mut entries = vec![];
        let mut room = desk.room;
        for lost in &all {
            for h in self.heaps(jobs, lost) {
                let kg = h.kg.min(room);
                if kg > 0 {
                    entries.extend(Entry::transfer(lost.clone(), desk.goods.clone(), Asset::Bulk(h.good), kg));
                    room -= kg;
                }
            }
        }
        let mut moved = vec![];
        let holder = |i: ItemId| jobs.ledger().holder(i).filter(|h| all.contains(h)).cloned();
        let items: Vec<_> = jobs.ledger().items_at(&Place::Store(tl_bases::LOST.into())).filter_map(|i| Some((i, holder(i)?))).collect();
        for (item, lost) in items {
            let place = if jobs.item(item).is_some() {
                moved.push(Notice::CrateMoved { item });
                Place::Site(desk.freight.ok_or(Refusal::TooFar)?.into())
            } else {
                Place::Store(LOCKER.into())
            };
            entries.extend(Entry::item(lost.clone(), Holder::new(who, place), item));
        }
        if entries.is_empty() {
            return Ok(());
        }
        let done = self.crafts.commit(jobs.ledger_mut(), Batch { tx: ctx.tx, entries, records: vec![] }, &BTreeMap::new())?;
        if done == Outcome::Applied {
            self.moved.extend(moved);
        }
        Ok(())
    }

    // Crates

    /// A crate of theirs that nothing else has a claim on, near enough to be fetched.
    pub(crate) fn near_crate<S: Storage>(jobs: &Jobs<S>, land: &impl Land, who: AccountId, item: ItemId) -> Option<NearCrate> {
        let h = jobs.ledger().holder(item).filter(|h| h.owner == who)?;
        let info = jobs.item(item).filter(|i| !i.listed && i.share.is_none())?;
        let ItemKind::Crate { good, job: None } = &info.kind else { return None };
        let fits = match &h.place {
            Place::Hands(by) => *by == who,
            Place::Site(_) | Place::Ship(_) | Place::Loose => true,
            _ => false,
        };
        let docked = matches!(h.place, Place::Ship(ship) if Self::same_port(land, who, ship));
        let near = fits && (docked || land.crate_away(who, item) < REACH);
        near.then(|| NearCrate { item, good: good.clone(), kg: jobs.contents(item).map_or(0, |c| c.1), quality: 0 })
    }
    /// Dock hands reach every hangar of the port someone is at, even on the far side of the ring.
    fn same_port(land: &impl Land, who: AccountId, ship: ItemId) -> bool {
        land.docked(ship).is_some_and(|d| land.port(who) == Some(d.0))
    }
    pub(crate) fn near_crates<S: Storage>(&self, jobs: &Jobs<S>, land: &impl Land, who: AccountId) -> Vec<NearCrate> {
        let mut mine: Vec<ItemId> = jobs.ledger().items().filter(|(_, h)| h.owner == who).map(|(i, _)| i).collect();
        mine.sort_unstable();
        let near = mine.into_iter().filter_map(|i| Self::near_crate(jobs, land, who, i));
        near.map(|c| NearCrate { quality: self.crafts.crate_quality(c.item), ..c }).collect()
    }

    /// Empties crates into the store here. Each has its own transactions, under ids that depend on the
    /// request, so a repeat after a crash goes on where it stopped.
    #[allow(clippy::too_many_arguments)]
    fn bring<S: Storage>(&mut self, jobs: &mut Jobs<S>, land: &impl Land, at: Moment, ctx: &Ctx, who: AccountId, desk: &Desk, items: &[ItemId]) -> Result<(), JobError> {
        let distinct = items.iter().collect::<BTreeSet<_>>().len() == items.len();
        if items.is_empty() || items.len() > MOST_CRATES || !distinct {
            return Err(Refusal::Invalid.into());
        }
        if !desk.may.work {
            return Err(Refusal::NotAllowed.into());
        }
        let open_of = |item: ItemId| part("make.open", ctx.tx, item.0);
        let mut left = vec![];
        let mut kg = 0;
        for item in items {
            if jobs.ledger_mut().applied(open_of(*item))?.is_none() {
                let c = Self::near_crate(jobs, land, who, *item).ok_or(Refusal::Gone)?;
                let good = jobs.contents(*item).map(|c| c.0.to_owned()).ok_or(Refusal::Gone)?;
                if desk.base.is_some() && self.homes.as_ref().is_some_and(|h| !h.bases().rules().goods.contains(&good)) {
                    return Err(Refusal::Invalid.into());
                }
                kg += c.kg;
                left.push((*item, good, c.kg));
            }
        }
        if kg > desk.room {
            return Err(Refusal::NoSpace.into());
        }
        // At a base the goods change hands, through the base's own rules.
        let to = if desk.base.is_some() { Homes::on_the_way(who) } else { desk.goods.clone() };
        for (item, good, kg) in left {
            let packed = self.crafts.opening(jobs.ledger_mut(), item, &good, kg, &to).map_err(bad_craft)?;
            let mut one = Ctx::new(open_of(item), ctx.now);
            one.records = packed.records();
            if jobs.open_crate(one, who, item, to.clone())? == Outcome::Applied {
                self.crafts.packed(packed);
            }
        }
        match desk.base {
            Some(id) => self.hand_in(jobs, at, who, id),
            None => Ok(()),
        }
    }

    /// Fills one crate from the store here.
    #[allow(clippy::too_many_arguments)]
    fn pack<S: Storage>(&mut self, jobs: &mut Jobs<S>, land: &impl Land, mut ctx: Ctx, who: AccountId, desk: &Desk, crate_of: &str, aboard: bool) -> Result<(), JobError> {
        if jobs.ledger_mut().applied(ctx.tx)?.is_some() {
            return Ok(());
        }
        if !desk.may.take {
            return Err(Refusal::NotAllowed.into());
        }
        let g = jobs.content().goods.get(crate_of).ok_or(Refusal::Invalid)?;
        let good = jobs.content().traded(crate_of).to_owned();
        let kg = jobs.crate_kg(crate_of)?;
        let to = match (aboard, desk.freight) {
            (true, _) => Place::Ship(Self::ship_room(jobs, land, who, g.crate_edge_m)?),
            (false, Some(site)) => Place::Site(site.into()),
            (false, None) if !g.by_hand => return Err(Refusal::NotAllowed.into()),
            (false, None) => Place::Hands(who),
        };
        let from = match desk.base {
            Some(id) => self.homes.as_ref().and_then(|h| h.heap_with(jobs.ledger(), id, &good, kg)).ok_or(Refusal::Gone)?,
            None => desk.goods.clone(),
        };
        let packed = self.crafts.filling(jobs.ledger_mut(), crate_id(ctx.tx), &good, kg, &from).map_err(bad_craft)?;
        ctx.records.extend(packed.records());
        if jobs.fill_crate(ctx, who, crate_of, from, to)? == Outcome::Applied {
            self.crafts.packed(packed);
        }
        Ok(())
    }

    /// A ship of theirs standing near, with room for one more crate of this size.
    pub(crate) fn ship_room<S: Storage>(jobs: &Jobs<S>, land: &impl Land, who: AccountId, edge: f64) -> Result<ItemId, Refusal> {
        let near: Vec<_> = land.ships(who).into_iter().filter(|s| s.1 < REACH || Self::same_port(land, who, s.0)).collect();
        if near.is_empty() {
            return Err(Refusal::TooFar);
        }
        let fits = |(ship, _, bays): &(ItemId, f64, Vec<f64>)| bays.iter().filter(|b| **b + 1e-6 >= edge).count() > jobs.ledger().items_at(&Place::Ship(*ship)).count();
        near.into_iter().find(fits).map(|s| s.0).ok_or(Refusal::NoSpace)
    }

    // Showing

    pub(crate) fn heaps<S: Storage>(&self, jobs: &Jobs<S>, h: &Holder) -> Vec<Heap> {
        let of = |good: &String| {
            let kg = jobs.ledger().balance(h, &Asset::Bulk(good.clone()));
            if kg <= 0 {
                return None;
            }
            let kinds = jobs.content().goods.iter().filter(|(k, _)| jobs.content().traded(k) == good);
            let mut crates: Vec<_> = kinds.filter_map(|(k, g)| Some(CrateSize { kind: k.clone(), kg: jobs.crate_kg(k).ok()?, by_hand: g.by_hand })).collect();
            crates.sort_unstable_by_key(|c| c.kg);
            Some(Heap { good: good.clone(), kg, quality: self.crafts.quality(jobs.ledger(), h, good), crates })
        };
        let mut goods: Vec<&String> = jobs.content().goods.iter().filter(|(_, g)| g.of.is_none()).map(|(k, _)| k).collect();
        goods.sort_unstable();
        goods.into_iter().filter_map(of).collect()
    }

    /// Something a player made, as fighting and stalls know it. `None` for anything else.
    pub(crate) fn work_of(&self, item: ItemId) -> Option<WorkOf<'_>> {
        let m = self.crafts.made(item)?;
        let design = &self.crafts.rules().designs.get(&m.item)?.design;
        Some(WorkOf { design, quality: m.quality, by: self.names.get(&m.creator).map_or("someone long gone", |n| n) })
    }

    /// What an item is, for a list. `None` for ships.
    pub(crate) fn thing<S: Storage>(&self, jobs: &Jobs<S>, item: ItemId) -> Option<Thing> {
        if let Some(m) = self.crafts.made(item) {
            return Some(Thing { item, what: m.item.clone(), quality: m.quality, maker: self.names.get(&m.creator).cloned() });
        }
        match &jobs.item(item)?.kind {
            ItemKind::Crate { good, .. } => Some(Thing { item, what: good.clone(), quality: self.crafts.crate_quality(item), maker: None }),
            _ => None,
        }
    }

    fn show_bench<S: Storage>(&mut self, jobs: &mut Jobs<S>, land: &impl Land, at: Moment, who: AccountId) -> Result<(), JobError> {
        let desk = self.desk(jobs, land, at, who)?;
        let orders = self.crafts.orders().filter(|(_, o)| self.may_collect(o, &desk, at.by(who))).map(|(id, o)| {
            let (what, kg) = what(&o.work);
            OrderView { id, what, kg, quality: o.quality_now(), waits: (o.begins - at.now).max(0), left: (o.ready - at.now).max(0), minutes: o.ready - o.begins }
        });
        let mut orders: Vec<OrderView> = orders.collect();
        orders.sort_by_key(|o| (o.left, o.id));
        let known = self.crafts.rules().designs.keys().map(|k| (k.clone(), self.crafts.knows(who, k))).filter(|k| k.1 > 0).collect();
        let locker = Place::Store(LOCKER.into());
        let mut things: Vec<ItemId> = jobs.ledger().items_at(&locker).filter(|i| jobs.ledger().holder(*i).is_some_and(|h| h.owner == who)).collect();
        things.sort_unstable();
        let unclaimed = self.lost(at, who).iter().any(|lost| !self.heaps(jobs, lost).is_empty() || jobs.ledger().items_at(&lost.place).any(|i| jobs.ledger().holder(i) == Some(lost)));
        let view = BenchView {
            goods: if desk.may.work { self.heaps(jobs, &desk.goods) } else { vec![] },
            room: desk.room,
            crates: self.near_crates(jobs, land, who),
            orders,
            known,
            trust: Brand::ALL.into_iter().map(|b| (b.name().into(), trusts(jobs, who, b))).collect(),
            things: things.into_iter().filter_map(|i| self.thing(jobs, i)).collect(),
            unclaimed: unclaimed && desk.base.is_none(),
            bench: desk.key,
            level: desk.level,
        };
        self.out.push((who, MakeNews::Bench(view)));
        Ok(())
    }
}

fn trusts<S: Storage>(jobs: &Jobs<S>, who: AccountId, brand: Brand) -> u8 {
    let client = TRUSTED_BY.iter().find(|t| t.0 == brand).map(|t| t.1);
    client.zip(jobs.player(who)).map_or(0, |(c, p)| p.trust(c))
}

fn what(w: &Work) -> (String, i64) {
    match w {
        Work::Thing(key) => (key.clone(), 0),
        Work::Goods { process, kg, .. } => (process.clone(), *kg),
    }
}
