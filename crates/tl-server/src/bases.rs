//! Bases in the running game: who stands at which, what they ask of it, and time passing at all of them.
//! Switched on with `--preview bases`. The rules are in `tl-bases`.

use crate::{
    make::{bad_craft, Desk, Land, Making, Moment},
};
use glam::DVec3;
use std::collections::{BTreeMap, BTreeSet};
use tl_bases::{Base, BaseError, Bases, By, Cell, Fault, Need, News, Owner, Role, Rules, Sky, Spot, Survey, Trouble, Weather};
use tl_core::{make::*, msg::{EntityKind, Refusal}, AccountId, EntityId, FrameId, ItemId, Pose, TxId};
use tl_jobs::{Ctx, ItemKind, JobError, Jobs, Notice};
use tl_ledger::{derive_id, Asset, Batch, Entry, Holder, Ledger, Outcome, Place, RecordChange, Storage};
use tl_sim::{base, AllDoors};
use tl_social::{Company, Right, Social};
use tl_world::{Environment, World};

pub const KIND_LOG: &str = "base_log";

/// Someone this near a plot is at the base, metres. That takes in the seat of a ship that stands beside it.
const NEAR: f64 = 90.0;
/// Higher above the floor, or further below it, is somewhere else.
const TALL: f64 = 60.0;
/// People this near can be let in, metres.
const TALK: f64 = 4.0;
/// Bases brought up to date in one second. Each needs it every ten minutes, so this is enough for
/// thousands, and after a day away they catch up in a few seconds.
const A_SECOND: usize = 8;
/// Things that happened at a base, kept for its people.
const MOST_LOGGED: usize = 30;

type Log = Vec<(i64, Happening)>;

pub struct Homes {
    bases: Bases,
    logs: BTreeMap<u64, Log>,
    /// Logs to save, or to delete.
    dirty: BTreeSet<u64>,
    /// The last base brought up to date, so that all get their turn.
    last: u64,
    /// The minute rent was last looked at.
    swept: i64,
    /// How each base stands in the world now.
    shown: BTreeMap<u64, Shown>,
}

struct Shown {
    id: EntityId,
    name: String,
    modules: Vec<ModuleLook>,
}

/// The weather in the world, for a clock that is ahead of it.
struct Here<'a> {
    survey: Survey<'a>,
    ahead: i64,
}
impl Weather for Here<'_> {
    fn sky(&self, spot: &Spot, minute: i64) -> Sky {
        self.survey.sky(spot, minute - self.ahead)
    }
}

/// Nobody can fly to the belt's big rocks yet, so only the moons have ground to claim.
fn survey(world: &World) -> Survey<'_> {
    Survey { world, belt: None }
}

fn why(e: Fault) -> JobError {
    use BaseError as B;
    match e {
        Fault::Ledger(e) => JobError::Ledger(e),
        Fault::BadRecord(e) => JobError::BadRecord(e),
        Fault::No(e) => JobError::Refused(match e {
            B::Unknown | B::NotEnoughGoods => Refusal::Gone,
            B::NotAllowed | B::TooMany | B::TopLevel | B::RentOwed | B::Guarded => Refusal::NotAllowed,
            B::BadGround | B::TooSteep | B::TooNear | B::OffPlot | B::Taken | B::NoAir | B::NoRoom => Refusal::NoSpace,
            B::Busy => Refusal::Busy,
            B::BadAmount => Refusal::Invalid,
            B::NotEnoughMoney => Refusal::NotEnoughMoney,
        }),
    }
}

/// Runs one change to a base with everything it needs.
macro_rules! change {
    ($making:expr, $jobs:expr, $at:expr, $tx:expr, $what:ident($($arg:expr),*)) => {{
        let weather = Here { survey: survey($at.world), ahead: $at.ahead };
        let ctx = tl_bases::Ctx { tx: $tx, now: $at.now, survey: &weather.survey, weather: &weather };
        let homes = $making.homes.as_mut().ok_or(Refusal::Invalid)?;
        homes.bases.$what($jobs.ledger_mut(), &mut $making.crafts, ctx, $($arg),*).map_err(why)
    }};
}

/// The companies there are, as bases need to know them.
#[derive(Clone, Copy, Default)]
pub struct Firms<'a> {
    /// `None` without the social preview.
    pub social: Option<&'a Social>,
    /// Companies have their bases in another copy of the world than this.
    pub elsewhere: bool,
}

impl<'a> Firms<'a> {
    pub fn by(self, who: AccountId) -> By<'a> {
        By { who, social: self.social }
    }
    fn of(self, b: &Base) -> Option<(u64, &'a Company)> {
        let Owner::Company(id) = b.owner else { return None };
        Some((id, self.social?.company(id)?))
    }
    /// Everyone whose things may be in a base.
    fn givers(self, b: &Base) -> Vec<AccountId> {
        let members = self.of(b).into_iter().flat_map(|(_, x)| x.givers().copied());
        person(b).into_iter().chain(members).collect()
    }
    /// Everyone who should hear about a base: of a company, those who look after its bases.
    fn hear(self, b: &Base) -> Vec<AccountId> {
        let members = self.of(b).into_iter().flat_map(|(_, x)| x.members.keys().copied().filter(|a| x.may(*a, Right::Station)));
        let all: BTreeSet<_> = person(b).into_iter().chain(members).chain(b.guests.keys().copied()).collect();
        all.into_iter().collect()
    }
}
fn person(b: &Base) -> Option<AccountId> {
    if let Owner::Person(p) = b.owner { Some(p) } else { None }
}
/// A module as anyone passing by sees it.
fn look(r: &Rules, id: u32, m: &tl_bases::Module) -> ModuleLook {
    let health = (m.strength(r) / 10).clamp(0, 10) as u8;
    ModuleLook { id, kind: m.kind.clone(), x: m.at.x, z: m.at.z, turn: m.turn, level: m.level, running: m.running, health }
}
fn guest_id(base: u64, who: AccountId) -> u64 {
    (derive_id("base.guest", &[base.into(), who.0]) as u64) >> 1
}
fn role(r: GuestRole) -> Role {
    match r {
        GuestRole::Visitor => Role::Visitor,
        GuestRole::Helper => Role::Helper,
        GuestRole::Keeper => Role::Keeper,
        GuestRole::Builder => Role::Builder,
    }
}
fn role_shown(r: Role) -> GuestRole {
    match r {
        Role::Visitor => GuestRole::Visitor,
        Role::Helper => GuestRole::Helper,
        Role::Keeper => GuestRole::Keeper,
        Role::Builder => GuestRole::Builder,
    }
}

impl Homes {
    pub(crate) fn open<S: Storage>(l: &mut Ledger<S>, secret: u128) -> Result<Self, String> {
        let bases = Bases::open(l, Rules::standard(), secret).map_err(|e| e.to_string())?;
        let mut logs = BTreeMap::new();
        for (k, v) in l.records(KIND_LOG).map_err(|e| e.to_string())? {
            // A lost log is a pity, not a reason to stay shut.
            if let (Ok(id), Ok(log)) = (k.parse(), serde_json::from_slice(&v)) {
                logs.insert(id, log);
            }
        }
        Ok(Self { bases, logs, dirty: BTreeSet::new(), last: 0, swept: 0, shown: BTreeMap::new() })
    }

    pub fn bases(&self) -> &Bases {
        &self.bases
    }

    pub(crate) fn records(&mut self) -> Vec<RecordChange> {
        let one = |id: u64| match self.logs.get(&id) {
            Some(log) => RecordChange::put(KIND_LOG, id.to_string(), serde_json::to_vec(log).expect("plain data")),
            None => RecordChange::delete(KIND_LOG, id.to_string()),
        };
        std::mem::take(&mut self.dirty).into_iter().map(one).collect()
    }

    /// Where goods are for the moment between a crate and a base's own store.
    pub(crate) fn on_the_way(who: AccountId) -> Holder {
        Holder::new(who, Place::Store("base.arriving".into()))
    }

    /// The base's store, or its yard, whichever has this much.
    pub(crate) fn heap_with<S: Storage>(&self, l: &Ledger<S>, id: u64, good: &str, kg: i64) -> Option<Holder> {
        let has = |h: &Holder| l.balance(h, &Asset::Bulk(good.into())) >= kg;
        [self.bases.holder(id)?, self.bases.yard(id)?].into_iter().find(has)
    }

    /// Puts every base in the world as it is now. Gives those that look different, and whether any wall
    /// has changed.
    pub(crate) fn stand(&mut self, world: &World, doors: &mut AllDoors, next_id: &mut u64) -> (Vec<(EntityId, Vec<ModuleLook>)>, bool) {
        let (r, mut changed, mut walls) = (self.bases.rules(), Vec::new(), false);
        self.shown.retain(|base, s| {
            let stays = self.bases.base(*base).is_some();
            if !stays {
                doors.1.retain(|b| b.id != s.id);
                walls = true;
            }
            stays
        });
        for (base, b) in self.bases.bases() {
            // Nothing is drawn or solid in the belt until it can be flown to.
            let Some(here) = pose(b) else { continue };
            let modules = looks_of(b, r);
            let was = self.shown.get(&base);
            if was.is_some_and(|s| s.modules == modules && s.name == b.name) {
                continue;
            }
            let id = was.map_or_else(
                || {
                    *next_id += 1;
                    EntityId(*next_id - 1)
                },
                |s| s.id,
            );
            if was.is_none_or(|s| !base::same_walls(&s.modules, &modules)) {
                doors.stand(id, base::put_up(world, here, &modules));
                walls = true;
            }
            if was.is_some_and(|s| s.modules != modules) {
                changed.push((id, modules.clone()));
            }
            self.shown.insert(base, Shown { id, name: b.name.clone(), modules });
        }
        (changed, walls)
    }

    /// What to draw for one of them.
    pub(crate) fn looks(&self, id: EntityId) -> Option<EntityKind> {
        self.shown.values().find(|s| s.id == id).map(|s| EntityKind::Base { name: s.name.clone(), modules: s.modules.clone() })
    }

    /// The doors of a base open from outside only to its own people. Anyone can get out.
    pub(crate) fn keeps_out(&self, id: EntityId, by: By, at: DVec3, place: &tl_sim::place::Place) -> bool {
        let Some((base, _)) = self.shown.iter().find(|(_, s)| s.id == id) else { return false };
        !self.bases.friend(*base, by) && base::outside(at, place)
    }

    /// The base someone is standing at.
    pub fn at(&self, land: &impl Land, who: AccountId) -> Option<u64> {
        let mut feet: BTreeMap<u16, Option<DVec3>> = BTreeMap::new();
        self.bases.bases().find_map(|(id, b)| {
            let Spot::Moon { body, .. } = b.spot else { return None };
            let at = (*feet.entry(body).or_insert_with(|| land.stands(who, body)))?;
            self.covers(b, at).then_some(id)
        })
    }

    /// The bases someone belongs to on a moon.
    pub(crate) fn homes_of<'a>(&'a self, by: By<'a>, moon: u16) -> impl Iterator<Item = (u64, &'a Base)> + 'a {
        self.bases.bases().filter(move |(id, b)| matches!(b.spot, Spot::Moon { body, .. } if body == moon) && self.bases.friend(*id, by))
    }

    /// The middle of each plot of a base, in the frame of its moon. The first claimed comes first.
    pub(crate) fn plots_of(&self, b: &Base) -> impl Iterator<Item = DVec3> + '_ {
        let n = self.bases.rules().base.plot_cells;
        let r = self.bases.rules();
        let half = f64::from(n) * 0.5;
        let mut plots: Vec<_> = b.plots.iter().copied().collect();
        plots.sort_by_key(|p| *p != (0, 0));
        let here = pose(b);
        plots.into_iter().filter_map(move |(x, z)| {
            let (x, z) = Base::metres(r, f64::from(x * n) + half, f64::from(z * n) + half);
            here.map(|h| h.pos + h.rot * DVec3::new(x, 0.0, z))
        })
    }

    /// The same for every base on a moon.
    pub(crate) fn plots(&self, moon: u16) -> impl Iterator<Item = DVec3> + '_ {
        let here = self.bases.bases().map(|b| b.1).filter(move |b| matches!(b.spot, Spot::Moon { body, .. } if body == moon));
        here.flat_map(|b| self.plots_of(b))
    }

    /// Landing pads of a base that will bear a ship: the middle of each, which way a ship on it looks, and
    /// whether it has power and fills ships up.
    pub(crate) fn pads(&self, b: &Base) -> Vec<(DVec3, DVec3, bool)> {
        let r = self.bases.rules();
        let Some(here) = pose(b) else { return vec![] };
        let pads = b.modules.iter().filter_map(|(id, m)| Some((id, m, m.now(r).filter(|l| l.pads > 0 && m.fit(r))?)));
        pads.filter_map(|(id, m, l)| Some((here.pos + here.rot * base::middle(&look(r, *id, m))?, here.forward(), l.refuels && m.running))).collect()
    }

    /// A base stands here, and its people may fly to it: its name and where.
    pub(crate) fn way_to(&self, id: u64, by: By) -> Result<(u16, DVec3), Refusal> {
        let b = self.bases.base(id).ok_or(Refusal::Gone)?;
        let Spot::Moon { body, .. } = b.spot else { return Err(Refusal::Invalid) };
        if !self.bases.friend(id, by) {
            return Err(Refusal::NotAllowed);
        }
        Ok((body, pose(b).ok_or(Refusal::Invalid)?.pos))
    }

    /// Beds in the bases of someone's own: a number for each that stays the same, where, and the base's name.
    pub(crate) fn beds(&self, by: By) -> Vec<(String, Pose, String)> {
        let r = self.bases.rules();
        let mine = self.bases.bases().filter(|(id, _)| self.bases.friend(*id, by));
        mine.filter_map(|(id, b)| Some((id, b, pose(b)?)))
            .flat_map(|(id, b, here)| {
                let beds = b.modules.iter().filter(|(_, m)| m.now(r).is_some_and(|l| l.beds > 0));
                beds.filter_map(move |(n, m)| {
                    let at = base::middle(&look(r, *n, m))? + DVec3::Y * 0.05;
                    Some((format!("{id}.{n}"), Pose { pos: here.pos + here.rot * at, ..here }, b.name.clone()))
                })
            })
            .collect()
    }

    /// Writes something down in a base's log.
    fn note(&mut self, id: u64, now: i64, what: Happening) {
        let log = self.logs.entry(id).or_default();
        log.push((now, what));
        log.drain(..log.len().saturating_sub(MOST_LOGGED));
        self.dirty.insert(id);
    }

    pub(crate) fn cards(&self, by: By, now: i64) -> Vec<BaseCard> {
        self.bases.bases().filter(|(id, _)| self.bases.friend(*id, by)).filter_map(|(id, _)| self.card(id, by.social, now)).collect()
    }

    fn covers(&self, b: &Base, at: DVec3) -> bool {
        let p = b.spot.turn().inverse() * at - DVec3::Y * b.level;
        let r = self.bases.rules();
        let n = r.base.plot_cells;
        p.y.abs() < TALL
            && b.plots.iter().any(|(x, z)| {
                let (low, high) = (Base::metres(r, (x * n).into(), (z * n).into()), Base::metres(r, ((x + 1) * n).into(), ((z + 1) * n).into()));
                (low.0 - NEAR..high.0 + NEAR).contains(&p.x) && (low.1 - NEAR..high.1 + NEAR).contains(&p.z)
            })
    }

    fn may(&self, id: u64, by: By) -> Leave {
        let ok = |need| self.bases.may(id, by, need);
        Leave { work: ok(Need::Use), take: ok(Need::Take), build: ok(Need::Build), own: ok(Need::Own) }
    }

    fn happening(&self, id: u64, n: News) -> Option<Happening> {
        let kind = |m: u32| self.bases.base(id).and_then(|b| b.modules.get(&m)).map(|m| m.kind.clone());
        Some(match n {
            News::Built { module, level } => Happening::Built { module: kind(module)?, level },
            News::Broken { module } => Happening::Broken { module: kind(module)? },
            News::Trouble(t) => match t {
                Trouble::NoPower => Happening::NoPower,
                Trouble::NoFuel => Happening::NoFuel,
                Trouble::NoWater => Happening::NoWater,
                Trouble::StoreFull => Happening::StoreFull,
                Trouble::OreGone => Happening::OreGone,
                Trouble::NoPlate => Happening::NoPlate,
            },
            News::Raid { held: true, .. } => Happening::RaidersHeld,
            News::Raid { taken, .. } => Happening::Raided { taken },
            News::RentDue { days } => Happening::RentDue { days },
            // Someone is there, and until ships can fight here raiders do not come then.
            News::RaidersComing { .. } => return None,
        })
    }

    fn card(&self, id: u64, social: Option<&Social>, now: i64) -> Option<BaseCard> {
        let b = self.bases.base(id)?;
        let Spot::Moon { body, lat, lon, .. } = b.spot else { return None };
        let last = self.logs.get(&id).and_then(|l| l.last()).map(|(m, h)| (now - m, h.clone()));
        Some(BaseCard { id, name: b.name.clone(), body, lat, lon, company: Firms { social, elsewhere: false }.of(b).map(|c| c.1.name.clone()), rent_minutes: b.paid - now, last })
    }
}

impl Making {
    /// Brings a few bases up to date, clears those nobody pays for, and passes on what happened.
    pub(crate) fn run_bases<S: Storage>(&mut self, jobs: &mut Jobs<S>, at: Moment) -> Result<(), JobError> {
        let Some(h) = &mut self.homes else { return Ok(()) };
        h.bases.ready(jobs.ledger_mut()).map_err(why)?;
        self.crafts.ready(jobs.ledger_mut()).map_err(bad_craft)?;
        let here = Here { survey: survey(at.world), ahead: at.ahead };
        let behind = |(_, b): &(u64, &Base)| h.bases.behind(b, &here, at.now);
        let mut due: Vec<u64> = h.bases.bases().filter(behind).map(|(id, _)| id).collect();
        due.sort_unstable_by_key(|id| (*id <= h.last, *id));
        let mut result = Ok(());
        due.truncate(A_SECOND);
        h.last = due.last().copied().unwrap_or(h.last);
        for id in due {
            // One base that cannot be worked out must not stop the others.
            result = result.and(change!(self, jobs, at, TxId(0), pass(id)).map(drop));
            self.pass_on_news(at);
        }
        self.sweep(jobs, at)?;
        result
    }

    fn sweep<S: Storage>(&mut self, jobs: &mut Jobs<S>, at: Moment) -> Result<(), JobError> {
        let Some(h) = self.homes.as_mut().filter(|h| at.now > h.swept) else { return Ok(()) };
        h.swept = at.now;
        let told: BTreeMap<u64, (String, Vec<AccountId>)> = h.bases.bases().filter(|(_, b)| b.dormant(at.now)).map(|(id, b)| (id, (b.name.clone(), at.firms.hear(b)))).collect();
        for id in change!(self, jobs, at, TxId(0), sweep())? {
            self.forget(id);
            for (name, who) in told.get(&id).into_iter().flat_map(|(n, all)| all.iter().map(move |w| (n, w))) {
                self.out.push((*who, MakeNews::Happened { base: id, name: name.clone(), what: Happening::Cleared }));
            }
        }
        Ok(())
    }

    /// What a base would put into a ship on its landing pad, for someone who may take from its store: kilograms
    /// of Ondra fuel, and the share of a tank they fill. `empty` is the share that is missing.
    pub(crate) fn pad_fuel<S: Storage>(&self, jobs: &Jobs<S>, now: i64, by: By, id: u64, empty: f64) -> Option<(i64, f64)> {
        let h = self.homes.as_ref().filter(|h| h.may(id, by).take)?;
        let (from, b) = (h.bases.holder(id)?, h.bases.base(id)?);
        let tank = h.bases.rules().base.pad_tank as f64;
        let kg = ((empty * tank).ceil() as i64).min(jobs.ledger().balance(&from, &Asset::Bulk(tl_bases::FUEL.into())));
        // Too little to matter stays in the store.
        (!b.dormant(now) && kg as f64 >= tank * 0.01).then(|| (kg, (kg as f64 / tank).min(empty)))
    }

    /// Takes that fuel, and saves the ship's record with it in her tank in the same step.
    pub(crate) fn fill_ship<S: Storage>(&mut self, jobs: &mut Jobs<S>, now: i64, who: AccountId, id: u64, kg: i64, ship: RecordChange) -> Result<(), JobError> {
        let h = self.homes.as_mut().ok_or(Refusal::Invalid)?;
        let from = h.bases.holder(id).ok_or(Refusal::Gone)?;
        let entries = Entry::transfer(from, tl_market::world(), Asset::Bulk(tl_bases::FUEL.into()), kg).into_iter().collect();
        self.crafts.commit(jobs.ledger_mut(), Batch { tx: TxId(rand::random()), entries, records: vec![ship] }, &BTreeMap::new())?;
        let what = Happening::Refuelled { kg };
        let name = h.bases.base(id).map_or(String::new(), |b| b.name.clone());
        self.out.push((who, MakeNews::Happened { base: id, name, what: what.clone() }));
        h.note(id, now, what);
        Ok(())
    }

    /// Which bases have one of their own people there. Raiders stay away from those.
    pub(crate) fn watch_bases(&mut self, land: &impl Land, online: &[AccountId]) {
        let Some(h) = &mut self.homes else { return };
        let there: BTreeSet<u64> = online.iter().filter_map(|who| h.at(land, *who).filter(|id| h.bases.friend(*id, land.firms().by(*who)))).collect();
        let all: Vec<u64> = h.bases.bases().map(|b| b.0).collect();
        all.into_iter().for_each(|id| h.bases.watch(id, there.contains(&id)));
    }

    fn forget(&mut self, id: u64) {
        if let Some(h) = &mut self.homes {
            h.logs.remove(&id);
            h.dirty.insert(id);
        }
    }

    fn pass_on_news(&mut self, at: Moment) {
        let Some(h) = &mut self.homes else { return };
        for (id, n) in h.bases.take_news() {
            let (Some(what), Some(b)) = (h.happening(id, n), h.bases.base(id)) else { continue };
            self.out.extend(at.firms.hear(b).into_iter().map(|w| (w, MakeNews::Happened { base: id, name: b.name.clone(), what: what.clone() })));
            h.note(id, at.now, what);
        }
    }

    pub(crate) fn base_desk<S: Storage>(&mut self, jobs: &mut Jobs<S>, land: &impl Land, at: Moment, who: AccountId) -> Result<Option<Desk>, JobError> {
        let Some(h) = &mut self.homes else { return Ok(None) };
        h.bases.ready(jobs.ledger_mut()).map_err(why)?;
        let Some(id) = h.at(land, who).filter(|id| h.bases.friend(*id, at.by(who))) else { return Ok(None) };
        let (Some(b), Some(goods)) = (h.bases.base(id), h.bases.holder(id)) else { return Ok(None) };
        if at.firms.givers(b).iter().any(|a| self.hands_off.contains(a)) || b.guests.keys().any(|a| self.students.contains(a)) {
            return Err(Refusal::NotAllowed.into());
        }
        let r = h.bases.rules();
        Ok(Some(Desk { key: Bases::bench_key(id), level: b.bench(r), base: Some(id), goods, room: h.space(jobs, id, b).0, freight: None, may: h.may(id, at.by(who)) }))
    }

    /// Hands what this person has just unpacked to the base.
    pub(crate) fn hand_in<S: Storage>(&mut self, jobs: &mut Jobs<S>, at: Moment, who: AccountId, id: u64) -> Result<(), JobError> {
        let from = Homes::on_the_way(who);
        for h in self.heaps(jobs, &from) {
            change!(self, jobs, at, TxId(rand::random()), bring(at.by(who), id, &from, &h.good, h.kg))?;
        }
        Ok(())
    }

    pub(crate) fn ask_base<S: Storage>(&mut self, jobs: &mut Jobs<S>, land: &impl Land, at: Moment, ctx: Ctx, who: AccountId, ask: MakeAsk) -> Result<(), JobError> {
        use MakeAsk as A;
        let tx = ctx.tx;
        let h = self.homes.as_mut().ok_or(Refusal::Invalid)?;
        h.bases.ready(jobs.ledger_mut()).map_err(why)?;
        let apart = |h: &Homes, id: u64| h.bases.base(id).is_some_and(|b| at.firms.givers(b).iter().any(|a| self.hands_off.contains(a)));
        match ask {
            A::Mine => {
                self.show_mine(at, who);
                return Ok(());
            }
            A::PayRent { base, .. } if apart(h, base) => return Err(Refusal::NotAllowed.into()),
            A::PayRent { base, days } => {
                change!(self, jobs, at, tx, pay_rent(at.by(who), base, days.into()))?;
                self.show_mine(at, who);
                return Ok(());
            }
            A::Survey { heading, company } => {
                let spot = spot_at(land, h.bases.rules(), at.world, who, heading)?;
                let view = self.look_over(at, who, company, spot)?;
                self.out.push((who, MakeNews::Survey(view)));
                return Ok(());
            }
            A::Claim { name, heading, company } => {
                // Asked again after a lost reply, the ground is taken: by this very claim.
                if jobs.ledger_mut().applied(tx)?.is_none() {
                    let spot = spot_at(land, h.bases.rules(), at.world, who, heading)?;
                    // It would be out of reach of the company's bank and of its end.
                    if company && at.firms.elsewhere {
                        return Err(Refusal::TooFar.into());
                    }
                    let owner = at.owner(who, company).ok_or(Refusal::NotAllowed)?;
                    change!(self, jobs, at, tx, claim(at.by(who), owner, &name, spot))?;
                }
                let id = Bases::id_of(tx);
                return self.show_base(jobs, land, at, who, id);
            }
            _ => {}
        }
        // Asked again: the base may be gone, as asked.
        let again = jobs.ledger_mut().applied(tx)?.is_some();
        let Some(id) = h.at(land, who) else { return if again { Ok(()) } else { Err(Refusal::TooFar.into()) } };
        let may = h.may(id, at.by(who));
        if !h.bases.friend(id, at.by(who)) || (apart(h, id) && !matches!(ask, A::Base | A::Ground)) {
            return Err(Refusal::NotAllowed.into());
        }
        // Anything left on the way by a crash comes in first.
        if may.work {
            match self.hand_in(jobs, at, who, id) {
                Err(JobError::Refused(_)) | Ok(()) => {}
                Err(e) => return Err(e),
            }
        }
        let h = self.homes.as_mut().ok_or(Refusal::Invalid)?;
        let store = h.bases.holder(id).ok_or(Refusal::Gone)?;
        // In a third person's base a student may have left things that their mentor could carry off.
        if matches!(ask, A::Unrack { .. }) && h.bases.base(id).is_some_and(|b| b.guests.keys().any(|a| self.students.contains(a))) {
            return Err(Refusal::NotAllowed.into());
        }
        match ask {
            _ if again => {}
            A::Base => {}
            A::Ground => return self.show_ground(at, who, id),
            A::Extend { x, z } => drop(change!(self, jobs, at, tx, extend(at.by(who), id, (x, z)))?),
            A::Rename { name } => drop(change!(self, jobs, at, tx, rename(at.by(who), id, &name))?),
            A::Admit { who: guest, role: r } => {
                let guest = land.account(guest).filter(|g| *g != who).ok_or(Refusal::Gone)?;
                if self.hands_off.contains(&guest) {
                    return Err(Refusal::NotAllowed.into());
                }
                if land.apart(who, guest) > TALK {
                    return Err(Refusal::TooFar.into());
                }
                change!(self, jobs, at, tx, set_guest(at.by(who), id, guest, Some(role(r))))?;
            }
            A::Dismiss { guest } => {
                let b = h.bases.base(id).ok_or(Refusal::Gone)?;
                let guest = b.guests.keys().copied().find(|g| guest_id(id, *g) == guest).ok_or(Refusal::Gone)?;
                change!(self, jobs, at, tx, set_guest(at.by(who), id, guest, None))?;
            }
            A::Place { module, x, z, turn } => {
                let b = h.bases.base(id).ok_or(Refusal::Gone)?;
                let here = pose(b).ok_or(Refusal::Invalid)?;
                if !h.bases.sane(Cell { x, z }) {
                    return Err(Refusal::NoSpace.into());
                }
                let new = ModuleLook { id: 0, kind: module.clone(), x, z, turn, level: 1, running: false, health: 10 };
                if land.heavy_things(&here).into_iter().any(|(at, r)| base::in_the_way(&new, at, r)) {
                    return Err(Refusal::NoSpace.into());
                }
                // Also keeps a place millions of cells away out of the sums below.
                h.bases.fits(b, &survey(at.world), &module, Cell { x, z }, turn).map_err(|e| why(e.into()))?;
                let looks = looks_of(b, h.bases.rules());
                if shuts_in(at.world, &here, &looks, looks.iter().cloned().chain([new]).collect()) {
                    return Err(Refusal::NoSpace.into());
                }
                change!(self, jobs, at, tx, place(at.by(who), id, &module, Cell { x, z }, turn, &store))?;
            }
            A::Upgrade { id: module } => drop(change!(self, jobs, at, tx, upgrade(at.by(who), id, module, &store))?),
            A::CancelBuild { id: module } => drop(change!(self, jobs, at, tx, cancel(at.by(who), id, module))?),
            A::TakeDown { id: module } => {
                let b = h.bases.base(id).ok_or(Refusal::Gone)?;
                let looks = looks_of(b, h.bases.rules());
                let rest = looks.iter().filter(|m| m.id != module).cloned().collect();
                if pose(b).is_some_and(|here| shuts_in(at.world, &here, &looks, rest)) {
                    return Err(Refusal::NoSpace.into());
                }
                change!(self, jobs, at, tx, take_down(at.by(who), id, module))?;
            }
            A::Switch { id: module, on } => drop(change!(self, jobs, at, tx, switch(at.by(who), id, module, on))?),
            A::Rack { item } => self.rack(jobs, land, at, tx, who, id, item)?,
            A::Unrack { item } => self.unrack(jobs, land, at, tx, who, id, item)?,
            A::Abandon => {
                change!(self, jobs, at, tx, leave(at.by(who), id))?;
                self.forget(id);
                self.show_mine(at, who);
                return Ok(());
            }
            _ => return Err(Refusal::Invalid.into()),
        }
        self.pass_on_news(at);
        self.show_base(jobs, land, at, who, id)
    }

    #[allow(clippy::too_many_arguments)]
    fn rack<S: Storage>(&mut self, jobs: &mut Jobs<S>, land: &impl Land, at: Moment, tx: TxId, who: AccountId, id: u64, item: ItemId) -> Result<(), JobError> {
        let is_crate = jobs.item(item).is_some();
        // Gear comes from their locker, and never from what they wear.
        let fine = if is_crate {
            Self::near_crate(jobs, land, who, item).is_some()
        } else {
            self.crafts.made(item).is_some() && jobs.ledger().holder(item).is_some_and(|h| h.place == locker())
        };
        if !fine {
            return Err(Refusal::Gone.into());
        }
        if change!(self, jobs, at, tx, rack(at.by(who), id, item))? == Outcome::Applied && is_crate {
            self.moved.push(Notice::CrateMoved { item });
        }
        Ok(())
    }

    #[allow(clippy::too_many_arguments)]
    fn unrack<S: Storage>(&mut self, jobs: &mut Jobs<S>, land: &impl Land, at: Moment, tx: TxId, who: AccountId, id: u64, item: ItemId) -> Result<(), JobError> {
        let good = jobs.item(item).and_then(|i| if let ItemKind::Crate { good, .. } = &i.kind { jobs.content().goods.get(good) } else { None });
        let to = match good {
            None => locker(),
            Some(g) if g.by_hand && jobs.ledger().items_at(&Place::Hands(who)).next().is_none() => Place::Hands(who),
            // Too heavy, or their hands are full: the drones take it to their ship.
            Some(g) => Place::Ship(Self::ship_room(jobs, land, who, g.crate_edge_m)?),
        };
        let crated = good.is_some();
        if change!(self, jobs, at, tx, unrack(at.by(who), id, item, &Holder::new(who, to)))? == Outcome::Applied && crated {
            self.moved.push(Notice::CrateMoved { item });
        }
        Ok(())
    }

    // Showing

    fn look_over(&self, at: Moment, who: AccountId, company: bool, spot: Spot) -> Result<SurveyView, JobError> {
        let b = &self.homes.as_ref().ok_or(Refusal::Invalid)?.bases;
        let s = survey(at.world);
        let under = s.under(b.rules(), &spot).ok_or(Refusal::NoSpace)?;
        let can = at.owner(who, company).map_or(Err(BaseError::NotAllowed), |owner| b.could_claim(&s, at.by(who), owner, &spot));
        let why_not = match can {
            _ if company && at.firms.elsewhere => Some(NoClaim::Elsewhere),
            Ok(_) => None,
            Err(BaseError::NotAllowed) => Some(NoClaim::Rank),
            Err(BaseError::TooMany) => Some(NoClaim::TooMany),
            Err(BaseError::TooSteep) => Some(NoClaim::TooSteep),
            Err(BaseError::TooNear) => Some(NoClaim::TooNear),
            Err(_) => Some(NoClaim::BadGround),
        };
        let fee = b.rules().base.claim_fee;
        Ok(SurveyView { fit: why_not.is_none(), why_not, fee, water: under.water, ore: under.ore, quality: under.quality, danger: under.danger })
    }

    fn show_mine(&mut self, at: Moment, who: AccountId) {
        let Some(h) = &self.homes else { return };
        let mine = h.cards(at.by(who), at.now);
        self.out.push((who, MakeNews::Bases(mine)));
    }

    fn show_ground(&mut self, at: Moment, who: AccountId, id: u64) -> Result<(), JobError> {
        let bases = &self.homes.as_ref().ok_or(Refusal::Invalid)?.bases;
        let b = bases.base(id).ok_or(Refusal::Gone)?;
        let s = survey(at.world);
        let cm = |d: f64| (d * 100.0).clamp(-32_000.0, 32_000.0) as i16;
        // The plots there are, and those that could be joined on.
        let mut plots = b.plots.clone();
        plots.extend(b.plots.iter().flat_map(|(x, z)| [(x + 1, *z), (x - 1, *z), (*x, z + 1), (*x, z - 1)]));
        let of = |p: (i32, i32)| Some((p.0, p.1, s.depths(&b.spot, b.level, p, bases.rules().base.plot_cells)?.into_iter().map(cm).collect()));
        self.out.push((who, MakeNews::Ground { base: id, plots: plots.into_iter().filter_map(of).collect() }));
        Ok(())
    }

    pub(crate) fn show_base<S: Storage>(&mut self, jobs: &mut Jobs<S>, land: &impl Land, at: Moment, who: AccountId, id: u64) -> Result<(), JobError> {
        let h = self.homes.as_ref().ok_or(Refusal::Invalid)?;
        let (b, r) = (h.bases.base(id).ok_or(Refusal::Gone)?, h.bases.rules());
        let here = Here { survey: survey(at.world), ahead: at.ahead };
        let p = b.power(r, here.sky(&b.spot, at.now));
        let module = |(id, m): (&u32, &tl_bases::Module)| ModuleView {
            id: *id,
            kind: m.kind.clone(),
            x: m.at.x,
            z: m.at.z,
            turn: m.turn,
            level: m.level,
            on: m.on,
            running: m.running,
            health: (m.strength(r) * 10).clamp(0, 1000) as u16,
        };
        let waits = b.waits(r, &here, at.now);
        let queue = b.queue.iter().zip(waits).map(|(q, (left, minutes))| BuildView { module: q.module, level: q.level, left, minutes });
        let store = h.bases.holder(id).ok_or(Refusal::Gone)?;
        let yard = h.bases.yard(id).ok_or(Refusal::Gone)?;
        let mut things: Vec<ItemId> = jobs.ledger().items_at(&store.place).collect();
        things.sort_unstable();
        let (_, yard_room) = h.space(jobs, id, b);
        let named = |w: &AccountId| self.names.get(w).cloned().unwrap_or_default();
        let guests = b.guests.iter().map(|(w, r)| GuestCard { id: guest_id(id, *w), name: named(w), role: role_shown(*r) }).collect();
        let air = matches!(b.spot, Spot::Moon { body, .. } if at.world.body(body).is_some_and(|x| x.air.is_some()));
        let log = h.logs.get(&id).into_iter().flatten().rev().map(|(m, x)| (at.now - m, x.clone())).collect();
        let view = BaseView {
            card: h.card(id, at.firms.social, at.now).ok_or(Refusal::Gone)?,
            may: h.may(id, at.by(who)),
            plots: b.plots.iter().copied().collect(),
            modules: b.modules.iter().map(module).collect(),
            queue: queue.collect(),
            power: [p.made, p.used, p.wanted, p.charge, p.battery],
            air,
            goods: self.heaps(jobs, &store),
            room: b.room(r),
            yard: self.heaps(jobs, &yard),
            yard_room,
            racks: b.racks(r) as u32,
            things: things.into_iter().filter_map(|i| self.thing(jobs, i)).collect(),
            crates: self.near_crates(jobs, land, who),
            guests,
            ore_left: h.bases.ore_left(id, &here.survey).map_or(0, |o| o.1),
            log,
        };
        self.out.push((who, MakeNews::Base(Box::new(view))));
        Ok(())
    }
}

impl Homes {
    /// Kilograms that could still be brought, and how many of them would lie in the yard.
    fn space<S: Storage>(&self, jobs: &Jobs<S>, id: u64, b: &Base) -> (i64, i64) {
        let r = self.bases.rules();
        let sum = |m: BTreeMap<String, i64>| m.values().sum::<i64>();
        let yard = (r.base.yard - sum(self.bases.in_yard(jobs.ledger(), id))).max(0);
        ((b.room(r) - sum(self.bases.stock(jobs.ledger(), id))).max(0) + yard, yard)
    }
}

fn looks_of(b: &Base, r: &Rules) -> Vec<ModuleLook> {
    b.modules.iter().map(|(id, m)| look(r, *id, m)).collect()
}

/// Where a base stands. `None` on a rock, where none can stand yet.
fn pose(b: &Base) -> Option<Pose> {
    let Spot::Moon { body, .. } = b.spot else { return None };
    let turned = b.spot.turn();
    Some(Pose { frame: FrameId::Body(body), pos: turned * DVec3::Y * b.level, rot: turned })
}

/// Whether a change leaves a room with no way in from outside that had one before.
fn shuts_in(world: &World, here: &Pose, was: &[ModuleLook], new: Vec<ModuleLook>) -> bool {
    let shut = |all: &[ModuleLook]| base::shut_in(all, |x, z| base::depth(world, here, x, z).unwrap_or(1.5));
    let before = shut(was);
    shut(&new).iter().any(|id| !before.contains(id))
}

fn locker() -> Place {
    Place::Store(crate::make::LOCKER.into())
}

/// The ground under someone's feet, or under the ship they stand in.
fn spot_at(land: &impl Land, r: &Rules, world: &World, who: AccountId, heading: f32) -> Result<Spot, JobError> {
    let on = r.base.grounds.iter().find_map(|g| {
        let at = land.stands(who, g.body)?;
        let up = at.normalize_or_zero();
        let height = at.length() - world.body(g.body)?.radius - world.height(g.body, up);
        (height.abs() < TALL).then_some((g.body, at))
    });
    let (body, at) = on.ok_or(Refusal::TooFar)?;
    let spot = Spot::under(body, at, f64::from(heading));
    if spot.sound() { Ok(spot) } else { Err(Refusal::Invalid.into()) }
}
