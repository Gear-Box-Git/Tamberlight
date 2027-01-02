//! The dock crews. Wherever there is a shop, people who work there carry crates between the dock and a ship on
//! her pad, for nothing: that is what the trade tax is for. What belongs to a job they take by themselves, both
//! at its start and where it is wanted. Anything else a player asks for at the shop. Everybody may still carry
//! their own, and a crate in somebody's hands is left to them.
//!
//! In the books a crate stays where it was until it has been put down where it is wanted, and then moves in one
//! save. So whatever stops the crew on the way, be it a take-off, a sale or the server, it is never lost and never
//! in two places. Crates of a job are found again by looking; what a player asked for is saved as a record.
//!
//! The crew are only for show: they are solid to nobody. They walk as `tl_sim::route` says, worked out beside the
//! game. Where there is no way on foot, a crate goes over after a few seconds without anyone to carry it.

use super::*;
use crate::{deals::{here, port_named, room_aboard, Port as Shop}, work::Around as _};
use serde::{Deserialize, Serialize};
use std::{
    collections::{BTreeSet, VecDeque},
    sync::mpsc::{channel, Receiver, TryRecvError},
};
use tl_core::{clothes::{Kind as Wear, Outfit, Worn}, look::Build, event::EventNews};
use tl_jobs::{Goal, Verb, Work as Trade};
use tl_ledger::Place;
use tl_sim::route::{built_round, Ways};

/// What players have asked for and has not been done, by crate.
pub const KIND_HAUL: &str = "dock_work";

/// Of each player's own crates, those that one crew is given at a time.
const MOST: usize = 24;
/// The most people in a crew, and crates for each of them.
const CREW: usize = 6;
const EACH: usize = 2;
/// Metres a second with a crate, and without.
const LADEN: f64 = 2.2;
const EMPTY: f64 = 3.0;
/// Where nobody sees them they are this much quicker.
const UNSEEN: f64 = 4.0;
/// Radians a second.
const TURN: f64 = 5.0;
/// Ticks for bending down to a crate, for putting one down, and between two of them setting out.
const LIFT: u64 = SECOND;
const SET_DOWN: u64 = SECOND;
const APART: u64 = SECOND * 2;
/// Ticks before they come, and the longest the game goes on without knowing the way.
const CALLED: u64 = SECOND * 2;
const NO_LATER: u64 = SECOND * 10;
/// Ticks for a crate that nobody can carry on foot.
const BY_HOIST: u64 = SECOND * 5;
/// Nobody waits longer than this for a door, in ticks.
const AT_DOOR: u64 = SECOND * 15;
/// They stop this far short of a ship that is shut, so that the ramp does not come down on them, metres.
const CLEAR: f64 = 5.0;
/// They stand this far from a crate to lift it.
const REACH: f64 = 0.7;
/// A crate lying further than this from who dug it is not brought in.
const FETCHED: f64 = 250.0;
/// A ship that has moved this far is no longer where they were sent.
const MOVED: f64 = 0.3;
/// They come and go by a door at least this far from the crates, metres.
const AWAY: f64 = 6.0;
/// Doors looked at for that.
const DOORS: usize = 5;

/// Nobody pays tax there, so nobody is paid to carry.
const UNTAXED: &str = vault::PLACE;

/// One crate to move.
#[derive(Clone, Debug, Serialize, Deserialize)]
struct Order {
    who: AccountId,
    item: ItemId,
    /// Into the ship, or out of it.
    aboard: bool,
    /// As towers and jobs call it.
    port: String,
    tx: TxId,
    /// Somebody asked for it, so it is saved.
    #[serde(default)]
    asked: bool,
}

/// A walk in the axes of the building, a step between each two spots.
type Walk = Vec<DVec3>;

/// What was worked out beside the game.
#[derive(Default)]
struct Plan {
    /// From a door to the first crate.
    come: Walk,
    /// From the first crate to each, and from each to where it goes. `None` where nobody can walk.
    near: Vec<Walk>,
    ways: Vec<Option<Walk>>,
    /// From where the first goes to the door, if that is not back the way they came.
    leave: Option<Walk>,
    /// The ship's door on the way, and where it is.
    hatch: Option<(DVec3, String)>,
}

#[derive(Clone, Copy, Debug, PartialEq)]
enum Does {
    /// On the way to a crate, by its place in the orders.
    Come(usize),
    Lift(usize),
    Carry(usize),
    SetDown(usize),
    Leave,
}

struct Loader {
    id: EntityId,
    does: Does,
    /// Still to walk, the next spot first.
    path: VecDeque<DVec3>,
    at: DVec3,
    yaw: f64,
    speed: f64,
    /// Stands still until then.
    until: Tick,
    /// Since when they have waited for a door.
    held_up: Option<Tick>,
    /// The crate in their hands.
    holds: Option<EntityId>,
    /// Where they are in the world, and how they move.
    pose: Pose,
    vel: Velocity,
    helmet: bool,
}

/// Those who work on one ship, or on one player's crates, at one time.
struct Gang {
    who: AccountId,
    aboard: bool,
    shop: &'static Shop,
    /// Her, and where she stands in the axes of the building.
    ship: Option<(EntityId, Pose)>,
    /// By its place in `scene()`.
    hall: usize,
    orders: Vec<Order>,
    /// Where each goes: a bay in the ship's axes, or a spot in the building's.
    goals: Vec<DVec3>,
    since: Tick,
    asked: Option<Receiver<Plan>>,
    plan: Plan,
    loaders: Vec<Loader>,
    /// Crates nobody has set out for yet.
    left: VecDeque<usize>,
    /// Those that go without anyone to carry them, and when the next is over.
    hoist: VecDeque<usize>,
    next: Tick,
    done: usize,
    /// They opened her, so they shut her again.
    opened: bool,
    /// Who sent for them knows that it is all done.
    told: bool,
}

#[derive(Default)]
pub struct Loaders {
    orders: Vec<Order>,
    gangs: Vec<Gang>,
    /// Crates of jobs that were moved once, or that there was something to say about. Whoever then carries one off
    /// again has a reason to.
    done: BTreeSet<(ItemId, bool)>,
    told: BTreeSet<(AccountId, u64)>,
}

impl Loaders {
    pub(super) fn open<S: Storage>(jobs: &mut Jobs<S>) -> Result<Self, String> {
        let rows = jobs.ledger_mut().records(KIND_HAUL).map_err(|e| e.to_string())?;
        // One that cannot be read is a walk saved, and no reason to stay shut.
        Ok(Self { orders: rows.iter().filter_map(|(_, v)| serde_json::from_slice(v).ok()).collect(), ..Self::default() })
    }

    fn knows(&self, item: ItemId) -> bool {
        self.orders.iter().chain(self.gangs.iter().flat_map(|g| &g.orders)).any(|o| o.item == item)
    }

    /// Crates that somebody waits for.
    pub fn waiting(&self) -> usize {
        self.orders.len() + self.gangs.iter().map(|g| g.orders.len() - g.done).sum::<usize>()
    }

    /// Those at work now.
    pub fn people(&self) -> usize {
        self.gangs.iter().map(|g| g.loaders.len()).sum()
    }
    pub fn is_one(&self, id: EntityId) -> bool {
        self.gangs.iter().flat_map(|g| &g.loaders).any(|l| l.id == id)
    }

    pub(super) fn seen(&self) -> impl Iterator<Item = (EntityId, Pose, Velocity, PersonVisible)> + '_ {
        self.gangs.iter().flat_map(|g| &g.loaders).map(|l| (l.id, l.pose, l.vel, PersonVisible { carrying: l.holds, helmet_on: l.helmet, ..Default::default() }))
    }

    pub(super) fn intro(&self, id: EntityId) -> Option<(EntityKind, Pose)> {
        let l = self.gangs.iter().flat_map(|g| &g.loaders).find(|l| l.id == id)?;
        Some((EntityKind::Person { name: "Dock crew".into(), player: false, look: Some(look(id)), outfit: Some(outfit(id)) }, l.pose))
    }
}

/// No two that work together look alike.
fn look(id: EntityId) -> Look {
    let n = id.0.wrapping_mul(0x9e37_79b9_7f4a_7c15) >> 40;
    let hair = [[38, 26, 20], [88, 58, 38], [20, 18, 18], [140, 104, 66]][(n / 8 % 4) as usize];
    let mut look = Look { skin: (n * 37 % 90) as u8, hair_colour: hair, ..Look::default() };
    look.body = [Build::BodyM, Build::BodyF, Build::BodyM2, Build::BodyF2][(n % 4) as usize];
    look
}

fn outfit(id: EntityId) -> Outfit {
    let n = id.0;
    let worn = |id: &str| Worn { id: id.into(), colour: 0 };
    let head = if n.is_multiple_of(2) { "cap" } else { "beanie" };
    let all = [(Wear::Shirt, "work_shirt"), (Wear::Legwear, "cargo_trousers"), (Wear::Footwear, "work_boots"), (Wear::Gloves, "work_gloves"), (Wear::Outerwear, "gilet"), (Wear::Headgear, head)];
    Outfit { on: true, worn: all.into_iter().map(|(k, w)| (k, worn(w))).collect() }
}

/// The shop whose crew carries for people there.
fn staffed(station: &str) -> Option<&'static Shop> {
    port_named(station).filter(|p| p.station != UNTAXED)
}

fn crates(n: usize) -> String {
    if n == 1 { "1 crate".into() } else { format!("{n} crates") }
}

fn length(walk: &[DVec3]) -> f64 {
    walk.windows(2).map(|w| w[0].distance(w[1])).sum()
}

fn short_of(mut walk: Walk, by: f64) -> Walk {
    let Some(end) = walk.last().copied() else { return walk };
    while walk.len() > 1 && walk[walk.len() - 1].with_y(0.0).distance(end.with_y(0.0)) < by {
        walk.pop();
    }
    walk
}

/// Everything about how to walk, for one gang. Runs beside the game: across Vantry it takes longer than a tick.
/// A crate comes `from` or goes `to` nowhere in this building when that is `None`: then it is by the door.
fn find_ways(hall: &'static Built, ship: Option<(Pose, &'static Cabin)>, from: &[Option<DVec3>], to: &[Option<DVec3>]) -> Plan {
    let parked: Vec<_> = ship.into_iter().map(|(p, c)| (p.out_of(&hall.pose), c)).collect();
    let mut ways = Ways::new(hall, &parked);
    // Crates stand on each other, and a walk begins on the floor.
    let mut walk = |from: DVec3, to: DVec3| (0..4).find_map(|down| ways.route(from - DVec3::Y * (0.65 * f64::from(down)), to)).map(|stops| ways.footing(&stops));
    let mut plan = Plan::default();
    let Some(some) = from.iter().chain(to).flatten().next().copied() else { return plan };
    let mut doors: Vec<DVec3> = hall.place.points.iter().filter(|p| p.kind == "door" && !p.name.starts_with(MAIN_DOOR.trim_end_matches('1'))).map(|p| p.at).collect();
    doors.sort_by(|a, b| a.distance(some).total_cmp(&b.distance(some)));
    doors.dedup_by(|a, b| a.distance(*b) < 1.0);
    let far: Vec<DVec3> = doors.iter().copied().filter(|d| d.distance(some) > AWAY).take(DOORS).collect();
    let first = from.iter().flatten().next().copied();
    let door = far.into_iter().chain(doors.first().copied()).find_map(|d| Some((d, walk(d, some)?)));
    let exit = door.as_ref().map(|d| d.0);
    plan.come = match (first, door) {
        (Some(_), Some((_, w))) => short_of(w, REACH),
        (_, Some((d, _))) => vec![d],
        (Some(f), None) => vec![f],
        (None, None) => return Plan { ways: vec![None; from.len()], near: vec![vec![]; from.len()], ..plan },
    };
    for (a, b) in from.iter().zip(to) {
        let near = match (first, a) {
            (Some(f), Some(a)) if f.distance(*a) > 0.1 => short_of(walk(f, *a).unwrap_or_else(|| vec![*a]), REACH),
            _ => vec![],
        };
        plan.near.push(near);
        plan.ways.push(a.or(exit).zip(b.or(exit)).and_then(|(a, b)| walk(a, b)));
    }
    // A crate that went across the town leaves them far from where they came in.
    let end = to.iter().flatten().next().copied().filter(|_| ship.is_none() || from.iter().all(Option::is_some));
    plan.leave = end.zip(exit).and_then(|(a, b)| walk(a, b)).filter(|w| w.len() > 1);
    if let Some((pose, cabin)) = ship {
        let hatch = |w: &Walk| {
            let doors = cabin.doors.iter().filter(|d| d.is_outer()).map(|d| (pose.pos + pose.rot * d.pos, d));
            let near = |at: DVec3| w.iter().map(|p| ((*p - at) * DVec3::new(1.0, 0.5, 1.0)).length()).fold(f64::INFINITY, f64::min);
            doors.map(|(at, d)| (near(at), at, d.name.clone())).min_by(|a, b| a.0.total_cmp(&b.0)).map(|(_, at, name)| (at, name))
        };
        plan.hatch = plan.ways.iter().flatten().next().and_then(hatch);
    }
    plan
}

impl Gang {
    /// The way out from where a crate was put down, back to the first crate.
    fn back(&self, i: usize) -> Walk {
        let way = self.plan.ways[i].iter().flatten().rev().copied();
        way.chain(self.plan.near[i].iter().rev().copied()).collect()
    }
}

impl<S: Storage> Game<S> {
    pub fn loaders(&self) -> &Loaders {
        &self.loaders
    }

    fn crew_says(&mut self, who: AccountId, text: String) {
        // As a line to read in passing: a talk with somebody would take the screen.
        self.send(who, ToClient::Event(GameEvent::World(EventNews::Says { who: "Dock crew".into(), text })));
    }

    /// A ship of this player's that stands out in the open at this port, and has room for so many more.
    fn her_here(&self, who: AccountId, shop: &Shop, good: &str, crates: usize) -> Result<EntityId, Refusal> {
        let item = room_aboard(&self.jobs, &self.streets(), shop, who, good, crates as u32).map_err(|e| if let JobError::Refused(r) = e { r } else { Refusal::Busy })?;
        self.ships.iter().find(|(_, s)| s.item == item && !s.in_store()).map(|(id, _)| *id).ok_or(Refusal::TooFar)
    }

    /// Somebody at a shop wants crates moved. What is too heavy for people is left for the shop's own hands.
    pub(super) fn ask_loaders(&mut self, who: AccountId, items: Vec<ItemId>, aboard: bool) -> Result<DealAsk, Refusal> {
        let content = self.jobs.content();
        let good = |i: &ItemId| if let Some(ItemKind::Crate { good, .. }) = self.jobs.item(*i).map(|i| &i.kind) { Some(good.clone()) } else { None };
        let light = |i: &ItemId| good(i).is_some_and(|g| content.goods.get(&g).is_none_or(|g| g.by_hand));
        let (mine, freight): (Vec<ItemId>, Vec<ItemId>) = items.iter().partition(|i| light(i));
        if mine.is_empty() {
            return Ok(DealAsk::Shift { items, aboard });
        }
        let town = self.streets();
        let port = here(&town, who).map_err(|_| Refusal::TooFar)?;
        let shop = staffed(port.station).ok_or(Refusal::NotAllowed)?;
        if mine.len() > MOST {
            return Err(Refusal::Invalid);
        }
        let mut new: Vec<Order> = Vec::new();
        for item in mine {
            let at = self.jobs.ledger().holder(item).ok_or(Refusal::Gone)?;
            let Some(ItemKind::Crate { job, .. }) = self.jobs.item(item).map(|i| &i.kind) else { return Err(Refusal::Gone) };
            let theirs = job.map_or(at.owner == who, |j| self.jobs.job(j).is_some_and(|j| j.has(who)));
            if !theirs || self.hot(who, item).is_some() || self.jobs.item(item).is_some_and(|i| i.listed) {
                return Err(Refusal::NotAllowed);
            }
            match &at.place {
                Place::Site(s) if shop.has(s) => if !aboard { continue },
                Place::Ship(s) if town.docked(*s).is_some_and(|d| d.0 == shop.station) => if aboard { continue },
                _ => return Err(Refusal::TooFar),
            }
            if !self.loaders.knows(item) && new.iter().all(|o| o.item != item) {
                new.push(Order { who, item, aboard, port: shop.station.into(), tx: TxId(rand::random()), asked: true });
            }
        }
        if let (true, Some(first)) = (aboard, new.first()) {
            self.her_here(who, shop, &good(&first.item).unwrap_or_default(), new.len())?;
        }
        if !new.is_empty() {
            let records = new.iter().map(|o| RecordChange::put(KIND_HAUL, key(o.item), serde_json::to_vec(o).expect("plain data"))).collect();
            self.jobs.ledger_mut().commit(Batch { tx: TxId(rand::random()), entries: vec![], records }).map_err(|e| refusal("dock work", e.into()))?;
            self.loaders.orders.extend(new);
        }
        // With nothing left to do for the shop it just shows what there is.
        Ok(if freight.is_empty() { DealAsk::Shop } else { DealAsk::Shift { items: freight, aboard } })
    }

    /// Crates that somebody's work has waiting here.
    fn find_work(&self, who: AccountId, told: &mut Vec<(u64, String)>) -> Vec<Order> {
        let (town, content) = (self.streets(), self.jobs.content());
        let mut out = Vec::new();
        let order = |item, aboard, shop: &Shop| Order { who, item, aboard, port: shop.station.into(), tx: TxId(rand::random()), asked: false };
        let free = |item: ItemId, aboard: bool| !self.loaders.knows(item) && !self.loaders.done.contains(&(item, aboard)) && self.work.crates().any(|(_, c)| c.item == item && c.stands());
        for job in self.jobs.jobs_of(who) {
            let Some(def) = content.def(&job.def) else { continue };
            for item in job.waiting() {
                let Some(ItemKind::Crate { good, .. }) = self.jobs.item(item).map(|i| &i.kind) else { continue };
                if content.goods.get(good).is_some_and(|g| !g.by_hand) {
                    continue;
                }
                let found = match self.jobs.ledger().holder(item).map(|h| &h.place) {
                    Some(Place::Site(s)) => crate::deals::ports().iter().find(|p| p.has(s)).map(|p| (p, !p.has(&job.to))),
                    Some(Place::Ship(s)) => town.docked(*s).and_then(|d| port_named(d.0)).filter(|p| p.has(&job.to)).map(|p| (p, false)),
                    _ => None,
                };
                let Some((shop, aboard)) = found.and_then(|(p, aboard)| Some((staffed(p.station)?, aboard))).filter(|(_, aboard)| free(item, *aboard)) else { continue };
                // One of the crew has a ship here. Nobody carries anything on to a pad where nothing stands.
                if aboard && !job.crew.iter().any(|m| self.her_here(m.who, shop, good, 1).is_ok()) {
                    continue;
                }
                if def.illegal || self.hot(who, item).is_some() {
                    told.push((job.id, "We don't touch that, and we never saw it. You'll have to carry it yourself.".into()));
                    break;
                }
                out.push(order(item, aboard, shop));
            }
            // What was dug or cut beside a port, and has to be sold there.
            let sells = |good: &str| def.steps.iter().skip(job.stage.into()).any(|s| matches!(&s.goal, Goal::Do(Verb::Sell, what, _) if what == content.traded(good)));
            if !matches!(def.work, Trade::Mining | Trade::Trading | Trade::Salvage) {
                continue;
            }
            let Some((shop, me)) = town.port(who).and_then(staffed).zip(self.people.get(&who).map(|p| p.pose())) else { continue };
            for (_, c) in self.work.crates().filter(|(_, c)| c.stands() && !matches!(c.pose.frame, FrameId::Interior(_)) && sells(&c.good)) {
                let mine = self.jobs.ledger().holder(c.item).is_some_and(|h| h.owner == who && h.place == Place::Loose);
                let free_of_jobs = matches!(self.jobs.item(c.item).map(|i| &i.kind), Some(ItemKind::Crate { job: None, .. }));
                if mine && free_of_jobs && free(c.item, false) && self.near().apart(&me, &c.pose) < FETCHED {
                    out.push(order(c.item, false, shop));
                }
            }
        }
        out
    }

    /// Every tick.
    pub(super) fn step_loaders(&mut self) {
        if self.deals.is_none() || self.crates_lost {
            return;
        }
        if self.tick.0.is_multiple_of(SECOND) {
            let here: Vec<AccountId> = self.people.iter().filter(|(_, p)| p.gone.is_none()).map(|(a, _)| *a).collect();
            for who in here {
                let mut told = Vec::new();
                let found = self.find_work(who, &mut told);
                self.loaders.orders.extend(found);
                for (job, text) in told {
                    if self.loaders.told.insert((who, job)) {
                        self.crew_says(who, text);
                    }
                }
            }
            self.send_gangs();
        }
        for mut g in std::mem::take(&mut self.loaders.gangs) {
            if self.step_gang(&mut g) {
                self.loaders.gangs.push(g);
            }
        }
    }

    /// Takes an order off the books, for good or because it cannot be done.
    fn drop_order(&mut self, o: &Order) {
        if o.asked {
            let records = vec![RecordChange::delete(KIND_HAUL, key(o.item))];
            if let Err(e) = self.jobs.ledger_mut().commit(Batch { tx: TxId(rand::random()), entries: vec![], records }) {
                log("dock work", e);
            }
        } else {
            self.loaders.done.insert((o.item, o.aboard));
        }
    }

    /// Puts orders that wait together and sends people for them.
    fn send_gangs(&mut self) {
        let mut waiting = std::mem::take(&mut self.loaders.orders);
        while let Some(first) = waiting.first().cloned() {
            let (mut mine, rest): (Vec<Order>, Vec<Order>) = waiting.into_iter().partition(|o| (o.who, o.aboard, &o.port) == (first.who, first.aboard, &first.port));
            waiting = rest;
            let later = mine.split_off(mine.len().min(MOST));
            self.loaders.orders.extend(later);
            // One after the other: two crews for the same bays would be in each other's way.
            if self.loaders.gangs.iter().any(|g| g.who == first.who) {
                self.loaders.orders.extend(mine);
                continue;
            }
            match self.gang(first.who, first.aboard, &first.port, mine) {
                Ok(Some(g)) => {
                    let n = crates(g.orders.len());
                    let what = if g.aboard { format!("We'll put your {n} aboard and strap it all down. No charge.") } else { format!("We'll take your {n} from here. No charge.") };
                    self.crew_says(g.who, what);
                    self.loaders.gangs.push(g);
                }
                Ok(None) => {}
                // Her owner has put her in the store, or somebody else has: they wait for her.
                Err(wait) => self.loaders.orders.extend(wait.into_iter().filter(|o| o.asked)),
            }
        }
    }

    fn in_hall(&self, hall: usize, pose: &Pose) -> Option<DVec3> {
        let out = if let FrameId::Interior(ship) = pose.frame { pose.out_of(&self.ships.get(&ship)?.state.pose) } else { *pose };
        let frame = scene()[hall].pose.frame;
        let (p, _) = self.world.change_frame(&out, &Velocity::default(), frame, self.tick)?;
        (built_round(&p)?.0 == hall).then(|| scene()[hall].pose.rot.inverse() * (p.pos - scene()[hall].pose.pos))
    }

    fn gang(&mut self, who: AccountId, aboard: bool, port: &str, mut orders: Vec<Order>) -> Result<Option<Gang>, Vec<Order>> {
        let Some(shop) = staffed(port) else { return Ok(None) };
        // Sold, carried off or taken away since.
        let (stand, gone): (Vec<Order>, Vec<Order>) = orders.into_iter().partition(|o| {
            let at = self.jobs.ledger().holder(o.item).map(|h| h.place.clone());
            let right = match at {
                Some(Place::Site(s)) => shop.has(&s),
                Some(Place::Loose) => !aboard,
                Some(Place::Ship(_)) => !aboard,
                _ => false,
            };
            right && self.work.standing(o.item).is_some()
        });
        orders = stand;
        gone.iter().filter(|o| o.asked).for_each(|o| self.drop_order(o));
        let Some(first) = orders.first().map(|o| o.item) else { return Ok(None) };
        let Some(ItemKind::Crate { good, job }) = self.jobs.item(first).map(|i| i.kind.clone()) else { return Ok(None) };
        let ship = if aboard {
            let crew: Vec<AccountId> = job.and_then(|j| self.jobs.job(j)).map_or(vec![who], |j| j.crew.iter().map(|m| m.who).collect());
            let Some(her) = crew.into_iter().find_map(|m| self.her_here(m, shop, &good, 1).ok()) else { return Err(orders) };
            Some(her)
        } else {
            match self.jobs.ledger().holder(first).map(|h| h.place.clone()) {
                Some(Place::Ship(item)) => {
                    let her = self.ships.iter().find(|(_, s)| s.item == item && !s.in_store()).map(|(id, _)| *id);
                    if her.is_none() || self.streets().docked(item).is_none_or(|d| d.0 != shop.station) {
                        return Err(orders);
                    }
                    her
                }
                _ => None,
            }
        };
        // Those in another place are for the next crew.
        let here = |g: &Self, o: &Order| match g.jobs.ledger().holder(o.item).map(|h| &h.place) {
            Some(Place::Ship(s)) => aboard || ship.and_then(|id| g.ships.get(&id)).is_some_and(|her| her.item == *s),
            _ => aboard || ship.is_none(),
        };
        let (mine, others): (Vec<Order>, Vec<Order>) = orders.into_iter().partition(|o| here(self, o));
        self.loaders.orders.extend(others);
        orders = mine;

        let around = match ship {
            Some(id) => self.ships[&id].state.pose,
            None => self.work.standing(first).map(|c| c.0).expect("seen above"),
        };
        let mut frames: Vec<FrameId> = Vec::new();
        scene().iter().for_each(|b| if !frames.contains(&b.pose.frame) { frames.push(b.pose.frame) });
        let moved = frames.into_iter().find_map(|f| {
            let (p, _) = self.world.change_frame(&around, &Velocity::default(), f, self.tick)?;
            built_round(&p).map(|(n, _)| (n, p))
        });
        let Some((hall, at)) = moved else { return Ok(None) };
        let built = &scene()[hall];
        let stands = ship.map(|id| (id, at.into_frame(&built.pose, built.pose.frame)));

        let goals: Vec<DVec3> = if let (true, Some((id, _))) = (aboard, stands) {
            let edge = self.jobs.content().crate_edge(&good);
            let bays = self.work.bays_left(&self.near(), id, edge);
            if orders.len() > bays.len() {
                let over = orders.split_off(bays.len());
                self.crew_says(who, format!("She's nearly full. {} won't fit, so we'll leave it on the dock.", crates(over.len())));
                over.iter().for_each(|o| self.drop_order(o));
            }
            bays.into_iter().take(orders.len()).collect()
        } else {
            orders.iter().map(|o| {
                let edge = self.work.standing(o.item).map_or(0.6, |c| c.1);
                let spot = self.work.drop_spot(self.jobs.content(), &self.near(), &self.crate_goes_to(o, shop), around, edge);
                spot.and_then(|p| self.in_hall(hall, &p)).unwrap_or(DVec3::NAN)
            }).collect()
        };
        if orders.is_empty() {
            return Ok(None);
        }
        let from: Vec<Option<DVec3>> = orders.iter().map(|o| self.work.standing(o.item).and_then(|c| self.in_hall(hall, &c.0))).collect();
        let to: Vec<Option<DVec3>> = goals.iter().map(|g| match stands.filter(|_| aboard) {
            Some((_, her)) => Some(her.pos + her.rot * *g),
            None => Some(*g).filter(|g| g.is_finite()),
        }).collect();
        let cabin = stands.and_then(|(id, pose)| Some((pose, cabin(&self.ships[&id].model)?)));
        let (tell, answer) = channel();
        std::thread::spawn(move || drop(tell.send(find_ways(built, cabin, &from, &to))));
        let n = orders.len();
        Ok(Some(Gang {
            who, aboard, shop, ship: stands, hall, orders, goals, since: self.tick, asked: Some(answer), plan: Plan::default(), loaders: vec![], left: (0..n).collect(), hoist: VecDeque::new(), next: self.tick, done: 0, opened: false, told: false,
        }))
    }

    /// The site a crate is put down at when it does not go into a ship.
    fn crate_goes_to(&self, o: &Order, shop: &Shop) -> String {
        let job = match self.jobs.item(o.item).map(|i| &i.kind) {
            Some(ItemKind::Crate { job: Some(j), .. }) => self.jobs.job(*j),
            _ => None,
        };
        job.map(|j| j.to.clone()).filter(|to| shop.has(to)).unwrap_or_else(|| shop.freight.into())
    }

    /// One tick of a crew. False once they have all gone home.
    fn step_gang(&mut self, g: &mut Gang) -> bool {
        if let Some((id, stood)) = g.ship {
            let built = &scene()[g.hall].pose;
            let still = self.ships.get(&id).filter(|s| s.state.is_down() && !s.in_store()).is_some_and(|s| {
                let now = self.world.change_frame(&s.state.pose, &Velocity::default(), built.frame, self.tick);
                now.is_some_and(|(p, _)| p.into_frame(built, built.frame).pos.distance(stood.pos) < MOVED)
            });
            if !still {
                self.crew_called_off(g);
                return false;
            }
        }
        if let Some(answer) = &g.asked {
            let waited = self.tick.0 - g.since.0;
            if waited < CALLED {
                return true;
            }
            g.plan = match answer.try_recv() {
                Ok(plan) => plan,
                Err(TryRecvError::Empty) if waited < NO_LATER => return true,
                _ => answer.recv().unwrap_or_default(),
            };
            g.asked = None;
            g.plan.ways.resize(g.orders.len(), None);
            g.plan.near.resize(g.orders.len(), vec![]);
            let (walk, hoist): (Vec<usize>, Vec<usize>) = g.left.iter().partition(|i| g.plan.ways[**i].is_some());
            (g.left, g.hoist) = (walk.into(), hoist.into());
            g.next = Tick(self.tick.0 + BY_HOIST);
            self.turn_out(g);
        }
        if g.next <= self.tick {
            if let Some(i) = g.hoist.pop_front() {
                self.put_over(g, i);
                g.next = Tick(self.tick.0 + BY_HOIST);
            }
        }
        for mut l in std::mem::take(&mut g.loaders) {
            if self.step_loader(g, &mut l) {
                g.loaders.push(l);
            }
        }
        let at_it = !g.hoist.is_empty() || !g.left.is_empty() || g.loaders.iter().any(|l| l.does != Does::Leave);
        if !at_it && !g.told {
            g.told = true;
            if g.done > 0 {
                let what = if g.aboard { "aboard and strapped down. Safe flight." } else { "where it belongs. That's us done." };
                self.crew_says(g.who, format!("{} {what}", crates(g.done)));
                self.show_moved(g);
            }
        }
        if at_it || !g.loaders.is_empty() {
            return true;
        }
        if let Some(((id, _), (_, name))) = g.ship.zip(g.plan.hatch.clone()).filter(|_| g.opened) {
            self.dock_door(id, &name, false);
        }
        false
    }

    /// Whoever asked at a shop sees what has moved, if they still look at it.
    fn show_moved(&mut self, g: &Gang) {
        if g.orders.iter().any(|o| o.asked) && self.people.get(&g.who).is_some_and(|p| p.gone.is_none()) {
            let (who, ctx) = (g.who, Ctx::new(TxId(rand::random()), self.now));
            // Not at the port any more, so there is nothing to show.
            let _ = self.with_deals(|d, jobs, town| d.ask(jobs, town, ctx, who, DealAsk::Shop));
        }
    }

    /// People for a crew, one behind the other at the door.
    fn turn_out(&mut self, g: &mut Gang) {
        let n = g.left.len().div_ceil(EACH).min(CREW);
        for k in 0..n {
            let Some(i) = g.left.pop_front() else { return };
            let id = self.new_id();
            let at = g.plan.come[0];
            let path: VecDeque<DVec3> = g.plan.come.iter().chain(&g.plan.near[i]).copied().collect();
            let mut l = Loader { id, does: Does::Come(i), path, at, yaw: 0.0, speed: 0.0, until: Tick(self.tick.0 + APART * k as u64), held_up: None, holds: None, pose: Pose { frame: FrameId::System, pos: DVec3::ZERO, rot: DQuat::IDENTITY }, vel: Velocity::default(), helmet: false };
            if let Some(next) = l.path.iter().find(|p| p.distance(at) > 0.1) {
                l.yaw = facing(*next - at);
            }
            self.place_loader(g, &mut l);
            l.helmet = tl_sim::air::air_outside(&self.world, &l.pose, self.tick) < 0.5;
            g.loaders.push(l);
        }
    }

    /// Where a loader is as others see it: aboard, in the ship's own axes.
    fn place_loader(&self, g: &Gang, l: &mut Loader) {
        let built = &scene()[g.hall].pose;
        let rot = DQuat::from_rotation_y(l.yaw);
        let way = rot * DVec3::NEG_Z * l.speed;
        let here = Pose { frame: built.frame, pos: l.at, rot };
        let aboard = g.ship.filter(|(id, her)| {
            let at = here.into_frame(her, FrameId::Interior(*id)).pos;
            self.ships.get(id).and_then(|s| cabin(&s.model)).is_some_and(|c| c.room(at + DVec3::Y * 0.5).is_some())
        });
        (l.pose, l.vel.linear) = match aboard {
            Some((id, her)) => (here.into_frame(&her, FrameId::Interior(id)), her.rot.inverse() * way),
            None => (here.out_of(built), built.rot * way),
        };
    }

    /// Whether the way ahead is open. Asks for a door to open if it is not. `None` if it will stay shut.
    fn way_clear(&mut self, g: &mut Gang, l: &Loader) -> Option<bool> {
        let ahead = |far: f64| {
            let (mut left, mut at) = (far, l.at);
            for p in &l.path {
                left -= p.distance(at);
                at = *p;
                if left <= 0.0 {
                    break;
                }
            }
            at
        };
        if let (Some((id, her)), Some((at, name))) = (g.ship, g.plan.hatch.clone()) {
            let flat = |p: DVec3| ((p - at) * DVec3::new(1.0, 0.5, 1.0)).length();
            let open = self.ships.get(&id).map_or(0.0, |s| s.doors.open(&name));
            let goes_through = l.at.distance(at) < CLEAR && l.path.iter().any(|p| flat(*p) < 1.5) || (1..=10).any(|i| flat(ahead(CLEAR * f64::from(i) / 10.0)) < 1.5);
            if open < 1.0 && goes_through {
                let shut = self.ships.get(&id).is_some_and(|s| s.doors.heading(&name) == 0.0);
                if !self.dock_door(id, &name, true) {
                    return None;
                }
                g.opened |= shut;
                return Some(false);
            }
            let next = her.rot.inverse() * (ahead(1.2) - her.pos);
            let inner = self.ships.get(&id).and_then(|s| {
                let c = cabin(&s.model)?;
                let door = c.doors.iter().find(|d| !d.is_outer() && s.doors.open(&d.name) < 1.0 && ((next - d.pos) * DVec3::new(1.0, 0.5, 1.0)).length() < d.size[0] * 0.5 + 0.3)?;
                Some(door.name.clone())
            });
            if let Some(name) = inner {
                self.dock_door(id, &name, true);
                return Some(false);
            }
        }
        let (built, doors) = (&scene()[g.hall], &self.doors.0[g.hall]);
        let chest = [0.3, 0.7, 1.1].map(|f| ahead(f) + DVec3::Y);
        let hits = |b: &Block| chest.iter().any(|c| matches!(b.nearest(*c), Nearest::Inside { .. }) || matches!(b.nearest(*c), Nearest::Outside(p) if p.distance(*c) < 0.25));
        let shut = built.place.colliders.iter().filter_map(|b| Some((b, b.point.as_ref()?))).filter(|(_, n)| doors.open(n) < 1.0 && !n.starts_with("door_main")).filter(|(_, n)| built.place.point(n).is_some_and(|p| p.kind == "door" && built.place.landing(p).is_none())).find(|(b, _)| hits(b)).map(|(_, n)| n.clone());
        let Some(name) = shut else { return Some(true) };
        let told = self.doors.0[g.hall].set(&built.place, &name, true);
        self.tell_points(self.buildings[g.hall], told);
        Some(false)
    }

    /// One tick of one of them. False once they have gone.
    fn step_loader(&mut self, g: &mut Gang, l: &mut Loader) -> bool {
        // Sold or given up on the way: there is nothing in their hands any more.
        if let (Some(id), Does::Carry(i) | Does::SetDown(i)) = (l.holds, l.does) {
            if !self.work.crew_has(id) {
                l.holds = None;
                self.go_on_from(g, l, i, false);
            }
        }
        l.speed = 0.0;
        if self.tick >= l.until {
            match (l.does, l.path.is_empty()) {
                (Does::Leave, true) => return false,
                (Does::Come(i), true) => (l.does, l.until) = (Does::Lift(i), Tick(self.tick.0 + LIFT)),
                (Does::Carry(i), true) => (l.does, l.until) = (Does::SetDown(i), Tick(self.tick.0 + SET_DOWN)),
                (Does::Lift(i), _) => {
                    let o = &g.orders[i];
                    // Somebody else may have it in their own hands by now.
                    l.holds = self.work.crew_lifts(o.item);
                    if l.holds.is_some() {
                        l.does = Does::Carry(i);
                        l.path = g.plan.ways[i].iter().flatten().copied().skip_while(|p| p.distance(l.at) < REACH).collect();
                    } else {
                        self.go_on_from(g, l, i, false);
                    }
                }
                (Does::SetDown(i), _) => {
                    l.holds = None;
                    self.put_over(g, i);
                    self.go_on_from(g, l, i, true);
                }
                _ => self.walk(g, l),
            }
        }
        self.place_loader(g, l);
        if let Some(id) = l.holds {
            self.work.crew_walks(id, &l.pose);
        }
        true
    }

    fn walk(&mut self, g: &mut Gang, l: &mut Loader) {
        match self.way_clear(g, l) {
            Some(true) => l.held_up = None,
            Some(false) => {
                let since = *l.held_up.get_or_insert(self.tick);
                if self.tick.0 - since.0 < AT_DOOR {
                    return;
                }
            }
            // Nobody opens her, so it goes in by her hatch from where they stand.
            None => {
                l.path.clear();
                return;
            }
        }
        let seen = self.people.values().any(|p| p.gone.is_none() && p.known.binary_search(&l.id).is_ok());
        let pace = if l.holds.is_some() { LADEN } else { EMPTY } * if seen { 1.0 } else { UNSEEN };
        let mut left = pace * TICK_DT;
        let Some(next) = l.path.iter().find(|p| p.with_y(0.0).distance(l.at.with_y(0.0)) > 0.3).or(l.path.back()) else { return };
        let to = facing(*next - l.at);
        let turn = (to - l.yaw + std::f64::consts::PI).rem_euclid(std::f64::consts::TAU) - std::f64::consts::PI;
        if (*next - l.at).with_y(0.0).length() > 0.05 {
            l.yaw += turn.clamp(-TURN * TICK_DT, TURN * TICK_DT);
        }
        // They turn round before they set off.
        if seen && turn.abs() > 1.2 {
            return;
        }
        l.speed = if seen { pace } else { EMPTY };
        while let Some(p) = l.path.front().copied() {
            let far = p.distance(l.at);
            if far > left {
                l.at += (p - l.at) * (left / far);
                return;
            }
            left -= far;
            l.at = p;
            l.path.pop_front();
        }
    }

    /// On to the next crate, or home. `there` is whether they are at the far end of the way or at its start.
    fn go_on_from(&mut self, g: &mut Gang, l: &mut Loader, i: usize, there: bool) {
        // From wherever they are on the way.
        let mut back = g.back(i);
        let nearest = (0..back.len()).min_by(|a, b| back[*a].distance(l.at).total_cmp(&back[*b].distance(l.at))).unwrap_or(0);
        let mut path: VecDeque<DVec3> = back.split_off(if there || length(&back) > 0.0 { nearest } else { 0 }).into();
        match g.left.pop_front() {
            Some(next) => {
                l.does = Does::Come(next);
                let near = &g.plan.near[next];
                if near.is_empty() {
                    while path.len() > 1 && g.plan.ways[next].as_ref().is_some_and(|w| path[path.len() - 1].distance(w[0]) < REACH) {
                        path.pop_back();
                    }
                }
                path.extend(near);
            }
            None => {
                l.does = Does::Leave;
                path.extend(g.plan.come.iter().rev());
                if let Some(short) = g.plan.leave.as_ref().filter(|w| there && length(w) < length(path.make_contiguous())) {
                    path = short.iter().copied().collect();
                }
            }
        }
        l.path = path;
    }

    /// A crate has come to where it is wanted: now it moves in the books as well.
    fn put_over(&mut self, g: &mut Gang, i: usize) {
        let o = g.orders[i].clone();
        let mut ctx = Ctx::new(o.tx, self.now);
        if o.asked {
            ctx.records.push(RecordChange::delete(KIND_HAUL, key(o.item)));
        }
        let (site, goal) = (self.crate_goes_to(&o, g.shop), g.goals[i]);
        // It goes in from where it stood, so that no mishap leaves it in the air.
        let id = self.work.crates().find(|(_, c)| c.item == o.item).map(|(id, _)| id);
        let Some(id) = id else { return self.drop_order(&o) };
        self.work.crew_returns(id);
        let hall = &scene()[g.hall].pose;
        let spot = Some(goal).filter(|p| !g.aboard && p.is_finite()).map(|pos| Pose { frame: hall.frame, pos, rot: DQuat::IDENTITY }.out_of(hall));
        let near = spot.or_else(|| Some(self.ships.get(&g.ship?.0)?.state.pose)).or_else(|| self.work.standing(o.item).map(|c| c.0));
        let Some(near) = near else { return self.drop_order(&o) };
        let her = g.ship.filter(|_| g.aboard).map(|s| s.0);
        let done = self.with_crates(|w, jobs, around, _| match her {
            Some(ship) => w.hauled_aboard(jobs, around, ctx, o.who, o.item, ship, goal),
            None => w.hauled_out(jobs, around, ctx, o.who, o.item, &site, near),
        });
        match done {
            Ok(()) => {
                g.done += 1;
                if !o.asked {
                    self.loaders.done.insert((o.item, o.aboard));
                }
            }
            Err(e) => {
                // Taken by its owner, sold, or no room: it stands where it stood.
                let _ = refusal("dock work", e);
                self.drop_order(&o);
            }
        }
        self.pass_on_notices();
    }

    /// She has left, or has gone into the store: what is in their hands goes back where it was.
    fn crew_called_off(&mut self, g: &mut Gang) {
        for id in g.loaders.iter().filter_map(|l| l.holds) {
            self.work.crew_returns(id);
        }
        let left = g.orders.len() - g.done;
        if left == 0 {
            return;
        }
        let where_ = if g.aboard { "on the dock" } else { "in her hold" };
        self.crew_says(g.who, format!("She's gone before we were done. {} still {where_}.", crates(left)));
        for o in std::mem::take(&mut g.orders) {
            // A job's are found again when she is back.
            if o.asked {
                self.drop_order(&o);
            }
        }
    }
}

/// Which way to turn to walk along `way`.
fn facing(way: DVec3) -> f64 {
    (-way.x).atan2(-way.z)
}
