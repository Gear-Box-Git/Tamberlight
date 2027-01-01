//! The service the server calls. Every change is one ledger commit, with the base saved beside it.

// Every request needs the ledger, the workshop, the moment and who asks, before what is asked.
#![allow(clippy::too_many_arguments)]

use crate::base::{Base, Build, Cell, Module, News, Owner, Role, DAY, STEP};
use crate::ground::{Spot, Survey, Under, Weather};
use crate::rules::{Gun, Power, Rules};
use glam::DVec3;
use serde::{de::DeserializeOwned, Serialize};
use std::collections::{BTreeMap, BTreeSet};
use std::fmt;
use tl_core::{AccountId, ItemId, TxId};
use tl_craft::Crafts;
use tl_ledger::{derive_id, npc_account, Asset, Batch, Entry, Holder, Ledger, LedgerError, Outcome, Place, RecordChange, Storage};
use tl_market::world;
use tl_social::{company_account, Right, Social};

const KIND_BASE: &str = "base";
const KIND_DUG: &str = "base_dug";

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, serde::Deserialize)]
pub enum BaseError {
    /// No such base or module.
    Unknown,
    NotAllowed,
    /// This owner has as many bases or plots as they may.
    TooMany,
    /// Nobody can build on this kind of ground.
    BadGround,
    TooSteep,
    /// Too near a port, an outpost or another base.
    TooNear,
    /// Outside the plots.
    OffPlot,
    /// Something stands there already.
    Taken,
    /// Wind towers need air.
    NoAir,
    TopLevel,
    /// The drones are already at work on it.
    Busy,
    /// Its goods or things would not fit in what is left.
    NoRoom,
    BadAmount,
    NotEnoughGoods,
    NotEnoughMoney,
    /// The rent has run out.
    RentOwed,
    /// Its guards still stand, or it was robbed a short while ago.
    Guarded,
}

#[derive(Debug)]
pub enum Fault {
    No(BaseError),
    Ledger(LedgerError),
    BadRecord(String),
}
impl From<BaseError> for Fault {
    fn from(e: BaseError) -> Self {
        Self::No(e)
    }
}
impl From<LedgerError> for Fault {
    fn from(e: LedgerError) -> Self {
        Self::Ledger(e)
    }
}
impl fmt::Display for Fault {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::No(e) => write!(f, "refused: {e:?}"),
            Self::Ledger(e) => e.fmt(f),
            Self::BadRecord(e) => write!(f, "unreadable record {e}"),
        }
    }
}
impl std::error::Error for Fault {}

/// The transaction this call saves under, the time, and the world it happens in.
#[derive(Clone, Copy)]
pub struct Ctx<'a> {
    pub tx: TxId,
    /// Minutes since tick 0.
    pub now: i64,
    pub survey: &'a Survey<'a>,
    /// Usually the survey again. Tests bring their own weather.
    pub weather: &'a dyn Weather,
}

/// Who asks, and the companies they might ask for.
#[derive(Clone, Copy)]
pub struct By<'a> {
    pub who: AccountId,
    pub social: Option<&'a Social>,
}

/// What a request needs leave for.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Need {
    /// Work at the benches and put goods in.
    Use,
    /// Take goods and things out.
    Take,
    /// Build, take down and switch modules.
    Build,
    /// Claim more ground, choose guests, give the place up.
    Own,
}

#[derive(Default)]
struct Change {
    entries: Vec<Entry>,
    bases: BTreeMap<u64, Option<Base>>,
    dug: BTreeMap<String, Option<i64>>,
    fresh: BTreeMap<String, i64>,
    news: Vec<(u64, News)>,
}

/// Every base on one server.
pub struct Bases {
    rules: Rules,
    /// Known only to this server, so that nobody can work out when raiders come.
    secret: u128,
    bases: BTreeMap<u64, Base>,
    /// Grams of ore dug from each square kilometre.
    dug: BTreeMap<String, i64>,
    /// Bases with one of their own people in them now. Not saved.
    watched: BTreeSet<u64>,
    news: Vec<(u64, News)>,
    loaded: Option<u64>,
}

impl Bases {
    pub fn open<S: Storage>(l: &mut Ledger<S>, rules: Rules, secret: u128) -> Result<Self, Fault> {
        let mut s = Self { rules, secret, bases: BTreeMap::new(), dug: BTreeMap::new(), watched: BTreeSet::new(), news: Vec::new(), loaded: None };
        s.ready(l)?;
        Ok(s)
    }

    pub fn rules(&self) -> &Rules {
        &self.rules
    }
    pub fn base(&self, id: u64) -> Option<&Base> {
        self.bases.get(&id)
    }
    pub fn bases(&self) -> impl Iterator<Item = (u64, &Base)> + '_ {
        self.bases.iter().map(|(id, b)| (*id, b))
    }
    /// What has happened since the last call, and at which base.
    pub fn take_news(&mut self) -> Vec<(u64, News)> {
        std::mem::take(&mut self.news)
    }
    /// The server says when a base has one of its own people in it. Raiders are then real ships
    /// ([`News::RaidersComing`]), not sums.
    pub fn watch(&mut self, id: u64, there: bool) {
        if there { self.watched.insert(id) } else { self.watched.remove(&id) };
    }

    /// The id of the base a claim makes.
    pub fn id_of(tx: TxId) -> u64 {
        (derive_id("base", &[tx.0]) as u64) >> 1
    }
    /// Where a base's goods and things are kept. Also the `goods` to give [`Crafts::make`].
    pub fn holder(&self, id: u64) -> Option<Holder> {
        Some(store(id, self.bases.get(&id)?.owner))
    }
    /// Goods beside the pad: what was brought for the drones, and what the store had no room for. Each
    /// time the base moves on, as much goes into the store as fits. Raiders leave it alone.
    pub fn yard(&self, id: u64) -> Option<Holder> {
        Some(yard(id, self.bases.get(&id)?.owner))
    }
    /// Names its benches for [`Crafts`]. Their level is [`Base::bench`].
    pub fn bench_key(id: u64) -> String {
        format!("base.{id}")
    }

    /// Loose goods in the store, kilograms by good.
    pub fn stock<S: Storage>(&self, l: &Ledger<S>, id: u64) -> BTreeMap<String, i64> {
        self.holder(id).map(|h| self.goods_at(l, &h)).unwrap_or_default()
    }
    /// The same for its yard.
    pub fn in_yard<S: Storage>(&self, l: &Ledger<S>, id: u64) -> BTreeMap<String, i64> {
        self.yard(id).map(|h| self.goods_at(l, &h)).unwrap_or_default()
    }
    fn goods_at<S: Storage>(&self, l: &Ledger<S>, h: &Holder) -> BTreeMap<String, i64> {
        let of = |g: &String| (g.clone(), l.balance(h, &Asset::Bulk(g.clone())));
        self.rules.goods.iter().map(of).filter(|(_, kg)| *kg > 0).collect()
    }

    pub fn may(&self, id: u64, by: By, need: Need) -> bool {
        self.bases.get(&id).is_some_and(|b| may(b, by, need))
    }

    /// Whether its guns should leave this person alone unless they fire first.
    pub fn friend(&self, id: u64, by: By) -> bool {
        let Some(b) = self.bases.get(&id) else { return false };
        let member = |c| by.social.and_then(|s| s.company(c)).is_some_and(|c| c.members.contains_key(&by.who));
        b.guests.contains_key(&by.who)
            || match b.owner {
                Owner::Person(p) => p == by.who,
                Owner::Company(c) => member(c),
            }
    }

    /// Whether someone may attack a base: only in the lawless belt, or in a war both sides signed.
    /// `seconds` is the clock wars run on.
    pub fn fair_game(&self, id: u64, by: By, survey: &Survey, seconds: u64) -> bool {
        let Some(b) = self.bases.get(&id) else { return false };
        if self.friend(id, by) {
            return false;
        }
        if let (Spot::Rock { id, .. }, Some(belt)) = (&b.spot, survey.belt) {
            if belt.rock(tl_world::belt::RockId(*id)).is_some_and(|r| belt.law_area(r.centre).is_some()) {
                return true;
            }
        }
        let Some(social) = by.social else { return false };
        let other = match b.owner {
            Owner::Person(p) => Some(p),
            Owner::Company(c) => social.company(c).and_then(|c| c.head()),
        };
        other.is_some_and(|o| social.may_fight(by.who, o, seconds))
    }

    /// Gun posts that can fire now: module, muzzle in the base's own frame, and the gun.
    pub fn guns(&self, id: u64) -> Vec<(u32, DVec3, Gun)> {
        let Some(b) = self.bases.get(&id) else { return vec![] };
        let guns = b.modules.iter().filter(|(_, m)| m.running);
        guns.filter_map(|(k, m)| {
            let (w, d) = m.size(&self.rules);
            let (x, z) = Base::metres(&self.rules, f64::from(m.at.x) + f64::from(w) / 2.0, f64::from(m.at.z) + f64::from(d) / 2.0);
            Some((*k, DVec3::new(x, m.spec(&self.rules).height, z), m.now(&self.rules)?.gun?))
        })
        .collect()
    }

    /// Reads everything again after a storage failure. Every change does this first; call it before only looking.
    pub fn ready<S: Storage>(&mut self, l: &mut Ledger<S>) -> Result<(), Fault> {
        if l.needs_reload() {
            l.reload()?;
        }
        if self.loaded != Some(l.reloads()) {
            self.bases = load(l, KIND_BASE, |k| k.parse().ok())?;
            self.dug = load(l, KIND_DUG, |k| Some(k.to_owned()))?;
            if let Some((id, m)) = self.bases.iter().flat_map(|(id, b)| b.modules.values().map(move |m| (id, m))).find(|(_, m)| !self.rules.modules.contains_key(&m.kind)) {
                return Err(Fault::BadRecord(format!("{KIND_BASE}/{id}: unknown module {}", m.kind)));
            }
            self.loaded = Some(l.reloads());
        }
        Ok(())
    }

    fn act<S: Storage>(&mut self, l: &mut Ledger<S>, crafts: &mut Crafts, tx: TxId, work: impl FnOnce(&Self, &Ledger<S>, &mut Change) -> Result<(), Fault>) -> Result<Outcome, Fault> {
        self.ready(l)?;
        if l.applied(tx)?.is_some() {
            return Ok(Outcome::AlreadyApplied);
        }
        let mut c = Change::default();
        work(self, l, &mut c)?;
        let mut records = Vec::new();
        record(&mut records, KIND_BASE, &c.bases);
        record(&mut records, KIND_DUG, &c.dug);
        match crafts.commit(l, Batch { tx, entries: c.entries, records }, &c.fresh) {
            Ok(Outcome::Applied) => {}
            Ok(done) => return Ok(done),
            Err(LedgerError::NotHeld { asset: Asset::Credits, .. }) => return Err(BaseError::NotEnoughMoney.into()),
            Err(LedgerError::NotHeld { .. }) => return Err(BaseError::NotEnoughGoods.into()),
            Err(e) => return Err(e.into()),
        }
        update(&mut self.bases, c.bases);
        update(&mut self.dug, c.dug);
        self.news.append(&mut c.news);
        Ok(Outcome::Applied)
    }

    /// As [`Bases::act`], for one base, brought up to date first and checked for leave.
    fn change<S: Storage>(&mut self, l: &mut Ledger<S>, crafts: &mut Crafts, ctx: Ctx, id: u64, leave: Option<(By, Need)>, work: impl FnOnce(&Self, &Ledger<S>, &mut Base, &mut Change) -> Result<(), Fault>) -> Result<Outcome, Fault> {
        self.ready(l)?;
        if l.applied(ctx.tx)?.is_some() {
            return Ok(Outcome::AlreadyApplied);
        }
        while self.pass(l, crafts, ctx, id)? {}
        self.act(l, crafts, ctx.tx, |s, l, c| {
            let mut b = s.bases.get(&id).ok_or(BaseError::Unknown)?.clone();
            c.news.extend(b.catch_up(&s.rules, ctx.weather, ctx.now).into_iter().map(|n| (id, n)));
            if leave.is_some_and(|(by, need)| !may(&b, by, need)) {
                return Err(BaseError::NotAllowed.into());
            }
            work(s, l, &mut b, c)?;
            c.bases.entry(id).or_insert(Some(b));
            Ok(())
        })
    }

    /// Whether [`Bases::pass`] has anything to do at a base.
    pub fn behind(&self, b: &Base, weather: &dyn Weather, now: i64) -> bool {
        now >= b.at + STEP || b.finished(&self.rules, weather, now)
    }

    /// Lets up to a day pass at one base. True while there is more to do. A base left alone for a
    /// month takes thirty calls, so the server can spread them out.
    pub fn pass<S: Storage>(&mut self, l: &mut Ledger<S>, crafts: &mut Crafts, ctx: Ctx, id: u64) -> Result<bool, Fault> {
        self.ready(l)?;
        let Some(b) = self.bases.get(&id) else { return Err(BaseError::Unknown.into()) };
        if ctx.now < b.at + STEP {
            if b.finished(&self.rules, ctx.weather, ctx.now) {
                let tx = TxId(derive_id("base.built", &[id.into(), b.at as u128, b.worked as u128, b.queue[0].module.into(), b.queue[0].level.into()]));
                self.act(l, crafts, tx, |s, _, c| {
                    let mut b = s.bases[&id].clone();
                    c.news.extend(b.catch_up(&s.rules, ctx.weather, ctx.now).into_iter().map(|n| (id, n)));
                    c.bases.insert(id, Some(b));
                    Ok(())
                })?;
            }
            return Ok(false);
        }
        let tx = TxId(derive_id("base.pass", &[id.into(), b.at as u128]));
        let was = b.at;
        self.act(l, crafts, tx, |s, l, c| {
            let mut b = s.bases[&id].clone();
            let under = ctx.survey.under(&s.rules, &b.spot).ok_or(BaseError::BadGround)?;
            let key = ctx.survey.ground_key(&b.spot);
            let before = s.dug.get(&key).copied().unwrap_or(0);
            let mut dug = before;
            let stock = s.stock(l, id);
            let tally = b.advance(&s.rules, &under, ctx.weather, &stock, &mut dug, s.secret, s.watched.contains(&id), ctx.now);
            let home = store(id, b.owner);
            for (g, kg) in &tally.goods {
                let (from, to) = if *kg > 0 { (world(), home.clone()) } else { (home.clone(), world()) };
                c.entries.extend(Entry::transfer(from, to, Asset::Bulk(g.clone()), kg.abs()));
            }
            for (g, kg) in &tally.taken {
                c.entries.extend(Entry::transfer(home.clone(), raiders(), Asset::Bulk(g.clone()), *kg));
            }
            let held = stock.values().sum::<i64>() + tally.goods.values().sum::<i64>() - tally.taken.values().sum::<i64>();
            let mut free = b.room(&s.rules) - held;
            // Fuel first, then the smallest heaps, so a mountain of plate never keeps the lights off.
            let mut waiting: Vec<_> = s.in_yard(l, id).into_iter().collect();
            waiting.sort_by_key(|(g, kg)| (g != crate::rules::FUEL, *kg));
            for (g, kg) in waiting {
                let kg = kg.min(free);
                carry(c, yard(id, b.owner), home.clone(), &g, kg);
                free -= kg.max(0);
            }
            c.fresh.insert("metal_ore".into(), under.quality);
            if dug != before {
                c.dug.insert(key, Some(dug));
            }
            c.news.extend(tally.news.into_iter().map(|n| (id, n)));
            c.bases.insert(id, Some(b));
            Ok(())
        })?;
        Ok(self.bases.get(&id).is_some_and(|b| b.at > was && self.behind(b, ctx.weather, ctx.now)))
    }

    /// Clears bases whose rent ran out long ago. `ctx.tx` is not used: each base has its own.
    pub fn sweep<S: Storage>(&mut self, l: &mut Ledger<S>, crafts: &mut Crafts, ctx: Ctx) -> Result<Vec<u64>, Fault> {
        self.ready(l)?;
        let grace = self.rules.base.grace_days * DAY;
        let gone: Vec<u64> = self.bases.iter().filter(|(_, b)| ctx.now >= b.paid + grace).map(|(id, _)| *id).collect();
        for id in &gone {
            let tx = TxId(derive_id("base.sweep", &[u128::from(*id)]));
            self.change(l, crafts, Ctx { tx, ..ctx }, *id, None, |s, l, b, c| {
                s.clear(l, id, b, c);
                Ok(())
            })?;
        }
        Ok(gone)
    }

    /// Everything goes to the owner's lost property: goods, things, and what the modules are worth.
    fn clear<S: Storage>(&self, l: &Ledger<S>, id: &u64, b: &Base, c: &mut Change) {
        let home = store(*id, b.owner);
        let lost = Self::lost(b.owner);
        for (g, kg) in self.stock(l, *id) {
            c.entries.extend(Entry::transfer(home.clone(), lost.clone(), Asset::Bulk(g), kg));
        }
        for (g, kg) in self.in_yard(l, *id) {
            carry(c, yard(*id, b.owner), lost.clone(), &g, kg);
        }
        for item in l.items_at(&home.place) {
            // Things left here by guests are theirs.
            if let Some(h) = l.holder(item) {
                let to = Holder::new(h.owner, Place::Store(LOST.into()));
                c.entries.extend(Entry::item(h.clone(), to, item));
            }
        }
        for m in b.modules.values() {
            self.salvage(m, &lost, c);
        }
        for q in &b.queue {
            self.give_back(q, &lost, c);
        }
        c.bases.insert(*id, None);
    }

    /// Where an owner's things wait after their base is gone. Any port can hand them over.
    pub fn lost(owner: Owner) -> Holder {
        Holder::new(account(owner), Place::Store(LOST.into()))
    }

    fn salvage(&self, m: &Module, to: &Holder, c: &mut Change) {
        for l in &m.spec(&self.rules).levels[..usize::from(m.level)] {
            for (g, kg) in &l.cost {
                carry(c, world(), to.clone(), g, kg * self.rules.base.returns / 100);
            }
        }
    }

    fn give_back(&self, q: &Build, to: &Holder, c: &mut Change) {
        for (g, kg, quality) in &q.took {
            carry(c, world(), to.clone(), g, if q.begun { kg * self.rules.base.returns / 100 } else { *kg });
            c.fresh.insert(g.clone(), *quality);
        }
    }

    // Requests. The server checks first that the person is there, or is at a terminal that may ask.

    /// Claims a first plot. The fee comes from the wallet of whoever asks. The base's id is
    /// [`Bases::id_of`] the transaction.
    pub fn claim<S: Storage>(&mut self, l: &mut Ledger<S>, crafts: &mut Crafts, ctx: Ctx, by: By, owner: Owner, name: &str, spot: Spot) -> Result<Outcome, Fault> {
        self.act(l, crafts, ctx.tx, |s, _, c| {
            if !good_name(name) {
                return Err(BaseError::BadAmount.into());
            }
            let level = s.could_claim(ctx.survey, by, owner, &spot)?;
            let r = &s.rules.base;
            pay(c, by.who, r.claim_fee);
            c.bases.insert(Self::id_of(ctx.tx), Some(Base::new(owner, name, spot, level, ctx.now, r.free_days)));
            Ok(())
        })
    }

    /// Whether this owner could claim that spot, money aside. Gives the height its floor would have.
    pub fn could_claim(&self, survey: &Survey, by: By, owner: Owner, spot: &Spot) -> Result<f64, BaseError> {
        let r = &self.rules.base;
        let limit = match owner {
            Owner::Person(p) if p == by.who => r.person,
            Owner::Company(id) if by.social.and_then(|x| x.company(id)).is_some_and(|x| x.may(by.who, Right::Station)) => r.company,
            _ => return Err(BaseError::NotAllowed),
        };
        if self.bases.values().filter(|b| b.owner == owner).count() >= limit.bases {
            return Err(BaseError::TooMany);
        }
        if !spot.sound() || !survey.holds(&self.rules, spot) {
            return Err(BaseError::BadGround);
        }
        if survey.to_places(spot) < r.from_places || self.bases.values().any(|b| survey.between(&b.spot, spot).is_some_and(|d| d < r.from_bases)) {
            return Err(BaseError::TooNear);
        }
        let level = survey.level(spot, r.plot_cells).ok_or(BaseError::BadGround)?;
        self.flat_enough(survey, spot, level, (0, 0))?;
        Ok(level)
    }

    /// At least half of a plot must be within reach of a module's legs.
    fn flat_enough(&self, survey: &Survey, spot: &Spot, level: f64, plot: (i32, i32)) -> Result<(), BaseError> {
        let depths = survey.depths(spot, level, plot, self.rules.base.plot_cells).ok_or(BaseError::BadGround)?;
        let good = depths.iter().filter(|d| (0.0..=self.rules.base.legs).contains(*d)).count();
        if good * 2 < depths.len() { Err(BaseError::TooSteep) } else { Ok(()) }
    }

    /// Joins the next plot to a base. Days already paid for shrink to match the higher rent.
    pub fn extend<S: Storage>(&mut self, l: &mut Ledger<S>, crafts: &mut Crafts, ctx: Ctx, by: By, id: u64, plot: (i32, i32)) -> Result<Outcome, Fault> {
        self.change(l, crafts, ctx, id, Some((by, Need::Own)), |s, _, b, c| {
            let r = &s.rules.base;
            let limit = if matches!(b.owner, Owner::Person(_)) { r.person } else { r.company };
            if b.dormant(ctx.now) {
                return Err(BaseError::RentOwed.into());
            }
            if b.plots.contains(&plot) {
                return Err(BaseError::Taken.into());
            }
            if b.plots.len() >= limit.plots {
                return Err(BaseError::TooMany.into());
            }
            if ![(1, 0), (-1, 0), (0, 1), (0, -1)].iter().any(|(x, z)| plot.0.checked_add(*x).zip(plot.1.checked_add(*z)).is_some_and(|p| b.plots.contains(&p))) {
                return Err(BaseError::OffPlot.into());
            }
            s.flat_enough(ctx.survey, &b.spot, b.level, plot)?;
            let had = b.plots.len() as i64;
            b.plots.insert(plot);
            b.paid = ctx.now + (b.paid - ctx.now) * had / (had + 1);
            pay(c, by.who, r.claim_fee * (had + 1));
            Ok(())
        })
    }

    /// Anyone may pay a base's rent.
    pub fn pay_rent<S: Storage>(&mut self, l: &mut Ledger<S>, crafts: &mut Crafts, ctx: Ctx, by: By, id: u64, days: i64) -> Result<Outcome, Fault> {
        self.change(l, crafts, ctx, id, None, |s, _, b, c| {
            let r = &s.rules.base;
            // A base left dark owes nothing for the dark days, but starts again from today.
            let from = b.paid.max(ctx.now);
            if !(1..=r.most_days_ahead).contains(&days) || from + days * DAY > ctx.now + r.most_days_ahead * DAY {
                return Err(BaseError::BadAmount.into());
            }
            b.paid = from + days * DAY;
            pay(c, by.who, r.rent * days * b.plots.len() as i64);
            Ok(())
        })
    }

    pub fn rename<S: Storage>(&mut self, l: &mut Ledger<S>, crafts: &mut Crafts, ctx: Ctx, by: By, id: u64, name: &str) -> Result<Outcome, Fault> {
        self.change(l, crafts, ctx, id, Some((by, Need::Own)), |_, _, b, _| {
            if !good_name(name) {
                return Err(BaseError::BadAmount.into());
            }
            b.name = name.into();
            Ok(())
        })
    }

    /// Lets someone in, changes what they may do, or with `None` shuts them out.
    pub fn set_guest<S: Storage>(&mut self, l: &mut Ledger<S>, crafts: &mut Crafts, ctx: Ctx, by: By, id: u64, guest: AccountId, role: Option<Role>) -> Result<Outcome, Fault> {
        self.change(l, crafts, ctx, id, Some((by, Need::Own)), |_, _, b, _| {
            match role {
                Some(_) if b.guests.len() >= 64 && !b.guests.contains_key(&guest) => return Err(BaseError::TooMany.into()),
                Some(r) => b.guests.insert(guest, r),
                None => b.guests.remove(&guest),
            };
            Ok(())
        })
    }

    /// Whether a cell is anywhere a base could ever reach, so that sums with it cannot overflow.
    pub fn sane(&self, at: Cell) -> bool {
        let reach = 100 * self.rules.base.plot_cells;
        [at.x, at.z].iter().all(|v| (-reach..=reach).contains(v))
    }

    /// Whether a module could stand there. The interface colours its outline with this.
    pub fn fits(&self, b: &Base, survey: &Survey, kind: &str, at: Cell, turn: u8) -> Result<(), BaseError> {
        let spec = self.rules.modules.get(kind).ok_or(BaseError::Unknown)?;
        if turn > 3 || !self.sane(at) {
            return Err(BaseError::OffPlot);
        }
        if spec.later {
            return Err(BaseError::Unknown);
        }
        if b.modules.values().filter(|m| m.kind == kind).count() >= spec.most {
            return Err(BaseError::TooMany);
        }
        let airless = match b.spot {
            Spot::Moon { body, .. } => survey.world.body(body).is_none_or(|x| x.air.is_none()),
            Spot::Rock { .. } => true,
        };
        if airless && matches!(spec.levels[0].power, Power::Wind(_)) {
            return Err(BaseError::NoAir);
        }
        let size = if turn.is_multiple_of(2) { spec.size } else { (spec.size.1, spec.size.0) };
        let taken: BTreeSet<Cell> = b.modules.values().flat_map(|m| Base::cells(m.at, m.size(&self.rules))).collect();
        for cell in Base::cells(at, size) {
            if !b.plots.contains(&Base::plot_of(&self.rules, cell)) {
                return Err(BaseError::OffPlot);
            }
            if taken.contains(&cell) {
                return Err(BaseError::Taken);
            }
            let (x, z) = Base::metres(&self.rules, f64::from(cell.x) + 0.5, f64::from(cell.z) + 0.5);
            let depth = survey.cell_depth(&b.spot, b.level, x, z).ok_or(BaseError::BadGround)?;
            if !(0.0..=self.rules.base.legs).contains(&depth) {
                return Err(BaseError::TooSteep);
            }
        }
        Ok(())
    }

    /// Takes what a level costs: from the base's store and then its yard, or from goods the builder holds.
    fn order<S: Storage>(&self, l: &Ledger<S>, crafts: &Crafts, by: By, id: u64, b: &mut Base, module: u32, level: u8, from: &Holder, c: &mut Change) -> Result<(), BaseError> {
        if from.owner != by.who && *from != store(id, b.owner) {
            return Err(BaseError::NotAllowed);
        }
        let l1 = &b.modules[&module].spec(&self.rules).levels[usize::from(level) - 1];
        let mut took = Vec::new();
        for (g, kg) in &l1.cost {
            let ours = *from == store(id, b.owner);
            let near = l.balance(from, &Asset::Bulk(g.clone())).min(*kg);
            let rest = kg - near;
            let outside = yard(id, b.owner);
            if rest > 0 && (!ours || l.balance(&outside, &Asset::Bulk(g.clone())) < rest) {
                return Err(BaseError::NotEnoughGoods);
            }
            let quality = near * crafts.quality(l, from, g) + rest * crafts.quality(l, &outside, g);
            took.push((g.clone(), *kg, quality / kg));
            carry(c, from.clone(), world(), g, near);
            carry(c, outside, world(), g, rest);
        }
        b.queue.push(Build { module, level, minutes_left: l1.minutes, begun: false, took });
        Ok(())
    }

    /// Marks out a new module and gives the drones what they need for it.
    pub fn place<S: Storage>(&mut self, l: &mut Ledger<S>, crafts: &mut Crafts, ctx: Ctx, by: By, id: u64, kind: &str, at: Cell, turn: u8, from: &Holder) -> Result<Outcome, Fault> {
        self.with_quality(l, crafts, ctx, by, id, |s, l, crafts, b, c| {
            s.fits(b, ctx.survey, kind, at, turn)?;
            let module = b.next;
            b.next += 1;
            b.modules.insert(module, Module { kind: kind.into(), at, turn, level: 0, hp: 0, on: true, running: false });
            s.order(l, crafts, by, id, b, module, 1, from, c)
        })
    }

    /// Orders a module's next level. It keeps working as it is until the drones are done.
    pub fn upgrade<S: Storage>(&mut self, l: &mut Ledger<S>, crafts: &mut Crafts, ctx: Ctx, by: By, id: u64, module: u32, from: &Holder) -> Result<Outcome, Fault> {
        self.with_quality(l, crafts, ctx, by, id, |s, l, crafts, b, c| {
            let m = b.modules.get(&module).ok_or(BaseError::Unknown)?;
            if b.queue.iter().any(|q| q.module == module) {
                return Err(BaseError::Busy);
            }
            if usize::from(m.level) >= m.spec(&s.rules).levels.len() {
                return Err(BaseError::TopLevel);
            }
            let next = m.level + 1;
            s.order(l, crafts, by, id, b, module, next, from, c)
        })
    }

    /// [`Bases::change`] for building, which also reads the quality of goods.
    fn with_quality<S: Storage>(&mut self, l: &mut Ledger<S>, crafts: &mut Crafts, ctx: Ctx, by: By, id: u64, work: impl FnOnce(&Self, &Ledger<S>, &Crafts, &mut Base, &mut Change) -> Result<(), BaseError>) -> Result<Outcome, Fault> {
        self.ready(l)?;
        if l.applied(ctx.tx)?.is_some() {
            return Ok(Outcome::AlreadyApplied);
        }
        while self.pass(l, crafts, ctx, id)? {}
        // Worked out here, because saving it needs `crafts` for itself.
        let mut c = Change::default();
        let mut b = self.bases.get(&id).ok_or(BaseError::Unknown)?.clone();
        c.news.extend(b.catch_up(&self.rules, ctx.weather, ctx.now).into_iter().map(|n| (id, n)));
        if !may(&b, by, Need::Build) {
            return Err(BaseError::NotAllowed.into());
        }
        if b.dormant(ctx.now) {
            return Err(BaseError::RentOwed.into());
        }
        work(self, l, crafts, &mut b, &mut c)?;
        c.bases.insert(id, Some(b));
        self.act(l, crafts, ctx.tx, |_, _, out| {
            *out = c;
            Ok(())
        })
    }

    /// Calls the drones off a module or an upgrade. Everything comes back to the store if they had not
    /// begun, and part of it if they had.
    pub fn cancel<S: Storage>(&mut self, l: &mut Ledger<S>, crafts: &mut Crafts, ctx: Ctx, by: By, id: u64, module: u32) -> Result<Outcome, Fault> {
        self.change(l, crafts, ctx, id, Some((by, Need::Build)), |s, _, b, c| {
            let at = b.queue.iter().position(|q| q.module == module).ok_or(BaseError::Unknown)?;
            let q = b.queue.remove(at);
            s.give_back(&q, &store(id, b.owner), c);
            if b.modules.get(&module).is_some_and(|m| m.level == 0) {
                b.modules.remove(&module);
            }
            Ok(())
        })
    }

    /// Takes a finished module down for part of its material.
    pub fn take_down<S: Storage>(&mut self, l: &mut Ledger<S>, crafts: &mut Crafts, ctx: Ctx, by: By, id: u64, module: u32) -> Result<Outcome, Fault> {
        self.change(l, crafts, ctx, id, Some((by, Need::Build)), |s, l, b, c| {
            if b.queue.iter().any(|q| q.module == module) {
                return Err(BaseError::Busy.into());
            }
            let m = b.modules.remove(&module).ok_or(BaseError::Unknown)?;
            let level = m.now(&s.rules).ok_or(BaseError::Unknown)?;
            let home = store(id, b.owner);
            let kg: i64 = s.stock(l, id).values().sum();
            if level.store > 0 && kg > b.room(&s.rules) || level.racks > 0 && l.items_at(&home.place).count() > b.racks(&s.rules) {
                return Err(BaseError::NoRoom.into());
            }
            s.salvage(&m, &home, c);
            Ok(())
        })
    }

    pub fn switch<S: Storage>(&mut self, l: &mut Ledger<S>, crafts: &mut Crafts, ctx: Ctx, by: By, id: u64, module: u32, on: bool) -> Result<Outcome, Fault> {
        self.change(l, crafts, ctx, id, Some((by, Need::Build)), |_, _, b, _| {
            let m = b.modules.get_mut(&module).ok_or(BaseError::Unknown)?;
            m.on = on;
            m.running &= on;
            Ok(())
        })
    }

    /// Loose goods into the store.
    pub fn put<S: Storage>(&mut self, l: &mut Ledger<S>, crafts: &mut Crafts, ctx: Ctx, by: By, id: u64, from: &Holder, good: &str, kg: i64) -> Result<Outcome, Fault> {
        self.change(l, crafts, ctx, id, Some((by, Need::Use)), |s, l, b, c| {
            if kg <= 0 || from.owner != by.who || !s.rules.goods.iter().any(|g| g == good) {
                return Err(BaseError::BadAmount.into());
            }
            let held: i64 = s.stock(l, id).values().sum();
            if held.checked_add(kg).is_none_or(|n| n > b.room(&s.rules)) {
                return Err(BaseError::NoRoom.into());
            }
            carry(c, from.clone(), store(id, b.owner), good, kg);
            Ok(())
        })
    }

    /// Goods brought to the base: into the store as far as they fit, and the rest into the yard.
    pub fn bring<S: Storage>(&mut self, l: &mut Ledger<S>, crafts: &mut Crafts, ctx: Ctx, by: By, id: u64, from: &Holder, good: &str, kg: i64) -> Result<Outcome, Fault> {
        self.change(l, crafts, ctx, id, Some((by, Need::Use)), |s, l, b, c| {
            if kg <= 0 || from.owner != by.who || !s.rules.goods.iter().any(|g| g == good) {
                return Err(BaseError::BadAmount.into());
            }
            let held: i64 = s.stock(l, id).values().sum();
            let inside = kg.min((b.room(&s.rules) - held).max(0));
            let waiting: i64 = s.in_yard(l, id).values().sum();
            if waiting + (kg - inside) > s.rules.base.yard && kg > inside {
                return Err(BaseError::NoRoom.into());
            }
            carry(c, from.clone(), store(id, b.owner), good, inside);
            carry(c, from.clone(), yard(id, b.owner), good, kg - inside);
            Ok(())
        })
    }

    /// Loose goods out of the store, or the yard if that has more of them. Works when the rent is owed, so nothing is ever held to ransom.
    pub fn take<S: Storage>(&mut self, l: &mut Ledger<S>, crafts: &mut Crafts, ctx: Ctx, by: By, id: u64, to: &Holder, good: &str, kg: i64) -> Result<Outcome, Fault> {
        self.change(l, crafts, ctx, id, Some((by, Need::Take)), |_, l, b, c| {
            if kg <= 0 || to.owner != by.who {
                return Err(BaseError::BadAmount.into());
            }
            let (inside, outside) = (store(id, b.owner), yard(id, b.owner));
            let has = |h: &Holder| l.balance(h, &Asset::Bulk(good.into()));
            let from = if has(&inside) < kg && has(&outside) >= kg { outside } else { inside };
            carry(c, from, to.clone(), good, kg);
            Ok(())
        })
    }

    /// Racks a crate, gun or part. It becomes the base owner's.
    pub fn rack<S: Storage>(&mut self, l: &mut Ledger<S>, crafts: &mut Crafts, ctx: Ctx, by: By, id: u64, item: ItemId) -> Result<Outcome, Fault> {
        self.change(l, crafts, ctx, id, Some((by, Need::Use)), |s, l, b, c| {
            let home = store(id, b.owner);
            let from = l.holder(item).filter(|h| h.owner == by.who && h.place != home.place).ok_or(BaseError::NotEnoughGoods)?;
            if l.items_at(&home.place).count() >= b.racks(&s.rules) {
                return Err(BaseError::NoRoom.into());
            }
            c.entries.extend(Entry::item(from.clone(), home, item));
            Ok(())
        })
    }

    pub fn unrack<S: Storage>(&mut self, l: &mut Ledger<S>, crafts: &mut Crafts, ctx: Ctx, by: By, id: u64, item: ItemId, to: &Holder) -> Result<Outcome, Fault> {
        self.change(l, crafts, ctx, id, Some((by, Need::Take)), |_, _, b, c| {
            if to.owner != by.who {
                return Err(BaseError::BadAmount.into());
            }
            c.entries.extend(Entry::item(store(id, b.owner), to.clone(), item));
            Ok(())
        })
    }

    /// Gives a base up. Everything goes to the owner's lost property.
    pub fn leave<S: Storage>(&mut self, l: &mut Ledger<S>, crafts: &mut Crafts, ctx: Ctx, by: By, id: u64) -> Result<Outcome, Fault> {
        self.change(l, crafts, ctx, id, Some((by, Need::Own)), |s, l, b, c| {
            s.clear(l, &id, b, c);
            Ok(())
        })
    }

    /// A shot lands on a module. The server decides that it hit, and asks [`Bases::fair_game`] before
    /// it lets a player's shot count. Nothing is ever knocked flat.
    pub fn hit<S: Storage>(&mut self, l: &mut Ledger<S>, crafts: &mut Crafts, ctx: Ctx, id: u64, module: u32, damage: f64) -> Result<Outcome, Fault> {
        self.change(l, crafts, ctx, id, None, |s, _, b, c| {
            if !damage.is_finite() || damage < 0.0 {
                return Err(BaseError::BadAmount.into());
            }
            let kept = 100 - b.shelter(&s.rules);
            let m = b.modules.get_mut(&module).ok_or(BaseError::Unknown)?;
            let was = m.fit(&s.rules);
            m.hurt(&s.rules, (damage.min(1e6) * kept as f64) as i64);
            if was && !m.fit(&s.rules) {
                m.running = false;
                c.news.push((id, News::Broken { module }));
            }
            Ok(())
        })
    }

    /// Someone who broke in carries goods off. Only where [`Bases::fair_game`] allows it, only once
    /// the guards are down, and never more than computer raiders could take.
    pub fn rob<S: Storage>(&mut self, l: &mut Ledger<S>, crafts: &mut Crafts, ctx: Ctx, by: By, id: u64, seconds: u64, goods: &[(String, i64)], to: &Holder) -> Result<Outcome, Fault> {
        if !self.fair_game(id, by, ctx.survey, seconds) {
            return Err(BaseError::NotAllowed.into());
        }
        self.change(l, crafts, ctx, id, None, |s, l, b, c| {
            let r = &s.rules.base.raids;
            let quiet = b.raided.is_some_and(|t| ctx.now - t < r.quiet_days * DAY);
            if b.guard(&s.rules) > 0 || quiet || ctx.now - b.claimed < r.settled_days * DAY {
                return Err(BaseError::Guarded.into());
            }
            let stock = s.stock(l, id);
            let mut asked: BTreeMap<&str, i64> = BTreeMap::new();
            for (g, kg) in goods {
                if *kg <= 0 || asked.insert(g, *kg).is_some() || *kg > stock.get(g).copied().unwrap_or(0) * r.most_taken / 100 {
                    return Err(BaseError::BadAmount.into());
                }
            }
            if asked.is_empty() || to.owner != by.who {
                return Err(BaseError::BadAmount.into());
            }
            for (g, kg) in asked {
                carry(c, store(id, b.owner), to.clone(), g, kg);
            }
            b.raided = Some(ctx.now);
            Ok(())
        })
    }

    /// What is under a base, less what has been dug.
    pub fn ore_left(&self, id: u64, survey: &Survey) -> Option<(Under, i64)> {
        let b = self.bases.get(&id)?;
        let u = survey.under(&self.rules, &b.spot)?;
        let dug = self.dug.get(&survey.ground_key(&b.spot)).copied().unwrap_or(0);
        Some((u, (u.reserve * 1000 - dug) / 1000))
    }
}

/// Where things wait after their base is gone.
pub const LOST: &str = "lost_property";

fn account(owner: Owner) -> AccountId {
    match owner {
        Owner::Person(p) => p,
        Owner::Company(c) => company_account(c),
    }
}

fn store(id: u64, owner: Owner) -> Holder {
    Holder::new(account(owner), Place::Store(format!("base.{id}")))
}

fn yard(id: u64, owner: Owner) -> Holder {
    Holder::new(account(owner), Place::Store(format!("base.{id}.yard")))
}

/// What raiders have carried off, for bounty hunters and salvagers to win back.
pub fn raiders() -> Holder {
    Holder::new(npc_account("raiders"), Place::Store("raiders".into()))
}

fn may(b: &Base, by: By, need: Need) -> bool {
    let role = b.guests.get(&by.who);
    let guest = match need {
        Need::Use => role >= Some(&Role::Helper),
        Need::Take => role >= Some(&Role::Keeper),
        Need::Build => role >= Some(&Role::Builder),
        Need::Own => false,
    };
    guest
        || match b.owner {
            Owner::Person(p) => p == by.who,
            Owner::Company(c) => by.social.and_then(|s| s.company(c)).is_some_and(|c| {
                c.may(by.who, match need {
                    Need::Use => Right::Use,
                    Need::Take => Right::Remove,
                    Need::Build | Need::Own => Right::Station,
                })
            }),
        }
}

fn good_name(name: &str) -> bool {
    (2..=32).contains(&name.chars().count()) && name.trim() == name && name.chars().all(|c| c.is_alphanumeric() || " '&.-".contains(c))
}

fn pay(c: &mut Change, who: AccountId, credits: i64) {
    c.entries.extend(Entry::credits(Holder::wallet(who), world(), credits));
}

fn carry(c: &mut Change, from: Holder, to: Holder, good: &str, kg: i64) {
    if kg > 0 {
        c.entries.extend(Entry::transfer(from, to, Asset::Bulk(good.into()), kg));
    }
}

fn load<K: Ord, V: DeserializeOwned, S: Storage>(l: &mut Ledger<S>, kind: &str, key: impl Fn(&str) -> Option<K>) -> Result<BTreeMap<K, V>, Fault> {
    let rows = l.records(kind)?;
    rows.into_iter()
        .map(|(k, v)| {
            let id = key(&k).ok_or_else(|| Fault::BadRecord(format!("{kind}/{k}: bad key")))?;
            let value = serde_json::from_slice(&v).map_err(|e| Fault::BadRecord(format!("{kind}/{k}: {e}")))?;
            Ok((id, value))
        })
        .collect()
}

fn record<K: ToString, V: Serialize>(out: &mut Vec<RecordChange>, kind: &str, changes: &BTreeMap<K, Option<V>>) {
    out.extend(changes.iter().map(|(k, v)| match v {
        Some(v) => RecordChange::put(kind, k.to_string(), serde_json::to_vec(v).expect("plain data always serialises")),
        None => RecordChange::delete(kind, k.to_string()),
    }));
}

fn update<K: Ord, V>(table: &mut BTreeMap<K, V>, changes: BTreeMap<K, Option<V>>) {
    for (k, v) in changes {
        match v {
            Some(v) => table.insert(k, v),
            None => table.remove(&k),
        };
    }
}
