//! Jobs in the world: crates as things you can lift, strap in, drop and hand over, and the job steps
//! that depend on where people are. Job rules and money are in `tl-jobs`; who owns a crate and what
//! it is in are in the ledger. This adds exactly where each crate is, and saves that in the same
//! transaction as the move, so a crash at any moment neither loses nor copies one.

use crate::save::key;
use glam::{DMat3, DQuat, DVec3};
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, HashMap};
use tl_core::{
    msg::{GameEvent, Refusal},
    AccountId, EntityId, FrameId, ItemId, Pose, TxId,
};
use tl_jobs::{Area, Content, Ctx, Fact, Goal, ItemKind, JobError, Jobs, Notice};
use tl_ledger::{Place as Held, RecordChange, Storage};
use tl_sim::place::{Block, Nearest, Place};

pub const KIND_CRATE: &str = "crate_at";

/// How far a person can reach to take a crate, and to put one down, from their feet.
pub const REACH: f64 = 2.5;
/// A crate asked to be strapped goes to a free bay no further than this.
const TO_BAY: f64 = 2.0;
/// A crate let go of drops to whatever is under it, if that is no further down than this.
const DROP: f64 = 3.0;
/// How much of a knock to the ship a strapped crate feels.
const STRAPPED: f64 = 0.25;

/// What the crates need to know about the rest of the game.
pub trait Around {
    fn ship(&self, item: ItemId) -> Option<EntityId>;
    fn ship_item(&self, ship: EntityId) -> Option<ItemId>;
    /// Where a crate can go aboard. `None` for ships that carry none.
    fn hold(&self, ship: EntityId) -> Option<&Hold>;
    /// Where this person's feet are, also while seated or after dropping out.
    fn person(&self, who: AccountId) -> Option<Pose>;
    /// False while seated, badly hurt or offline.
    fn hands_free(&self, who: AccountId) -> bool;
    /// Metres between two poses in any frames. Infinite if one is nowhere.
    fn apart(&self, a: &Pose, b: &Pose) -> f64;
}

/// The part of `client/assets/ships/<model>/<model>.json` that matters for cargo.
#[derive(Clone, Debug, Deserialize)]
pub struct Hold {
    /// Cargo bays, lowest of each stack first. `pos` is the middle of the crate's underside.
    #[serde(rename = "crates")]
    pub bays: Vec<Bay>,
    pub rooms: Vec<Room>,
}
#[derive(Clone, Copy, Debug, Deserialize)]
pub struct Bay {
    pub pos: DVec3,
    /// The largest crate that fits.
    pub size: f64,
}
#[derive(Clone, Copy, Debug, Deserialize)]
pub struct Room {
    pub min: DVec3,
    pub max: DVec3,
}

impl Hold {
    pub fn from_json(text: &str) -> Result<Self, String> {
        serde_json::from_str(text).map_err(|e| e.to_string())
    }
    fn room(&self, pos: DVec3) -> Option<&Room> {
        self.rooms.iter().find(|r| pos.cmpge(r.min - 0.3).all() && pos.cmple(r.max).all())
    }
}

/// A built place, standing at `origin`. Corrin has four hangars built from one file.
struct Built {
    place: Place,
    origin: Pose,
}

impl Built {
    fn local(&self, pose: &Pose) -> Option<Pose> {
        (pose.frame == self.origin.frame).then(|| pose.into_frame(&self.origin, pose.frame))
    }
}

#[derive(Clone, Debug, PartialEq)]
pub struct Crate {
    pub item: ItemId,
    /// Key into `data/goods`.
    pub good: String,
    /// The middle of its underside.
    pub pose: Pose,
    pub strapped: bool,
    pub held: Option<AccountId>,
    edge: f64,
}

impl Crate {
    fn block(&self) -> Block {
        block(&self.pose, self.edge)
    }
}

/// Ship numbers change from run to run, so a crate aboard is saved with the ship's item id.
#[derive(Debug, Serialize, Deserialize)]
struct Saved {
    pose: Pose,
    #[serde(default)]
    aboard: Option<ItemId>,
    #[serde(default)]
    strapped: bool,
}

pub struct Work {
    built: Vec<Built>,
    crates: BTreeMap<EntityId, Crate>,
    /// Crates whose saved place can be deleted.
    gone: Vec<ItemId>,
}

impl Work {
    /// `places` says where each built place stands, as often as it stands somewhere. Call `reload`
    /// once the ships are in the world.
    pub fn new(content: &Content, places: Vec<(Place, Pose)>) -> Result<Self, String> {
        let built: Vec<Built> = places.into_iter().map(|(place, origin)| Built { place, origin }).collect();
        for (key, spot) in &content.spots {
            for b in built.iter().filter(|b| b.place.name == spot.place) {
                for area in spot.area.iter().chain(&spot.drop) {
                    bounds(&b.place, area).ok_or_else(|| format!("{key}: {} has no volume {area:?}", spot.place))?;
                }
            }
        }
        Ok(Self { built, crates: BTreeMap::new(), gone: Vec::new() })
    }

    pub fn crates(&self) -> impl Iterator<Item = (EntityId, &Crate)> + '_ {
        self.crates.iter().map(|(id, c)| (*id, c))
    }
    pub fn get(&self, id: EntityId) -> Option<&Crate> {
        self.crates.get(&id)
    }
    /// The crate in someone's hands. Nobody can take the controls with one.
    pub fn carried_by(&self, who: AccountId) -> Option<EntityId> {
        self.crates.iter().find(|(_, c)| c.held == Some(who)).map(|(id, _)| *id)
    }
    /// Where a crate is now: a carried one goes with its carrier.
    pub fn pose(&self, id: EntityId, around: &impl Around) -> Option<Pose> {
        let c = self.crates.get(&id)?;
        Some(c.held.and_then(|who| around.person(who)).map_or(c.pose, |p| in_hands(&p)))
    }
    fn id_of(&self, item: ItemId) -> Option<EntityId> {
        self.crates.iter().find(|(_, c)| c.item == item).map(|(id, _)| *id)
    }

    // Requests

    pub fn pick_up<S: Storage>(&mut self, jobs: &mut Jobs<S>, around: &impl Around, mut ctx: Ctx, who: AccountId, id: EntityId) -> Result<(), JobError> {
        if jobs.ledger_mut().applied(ctx.tx)?.is_some() {
            return Ok(()); // asked again after a lost reply
        }
        let c = self.crates.get(&id).ok_or(Refusal::Gone)?;
        let me = around.person(who).filter(|_| around.hands_free(who)).ok_or(Refusal::NotAllowed)?;
        if around.apart(&me, &c.pose) > REACH {
            return Err(Refusal::TooFar.into());
        }
        // Where it was, in case the server stops while it is in someone's hands.
        ctx.records.push(record(c.item, &c.pose, false, around));
        jobs.pick_up(ctx, who, c.item)?;
        let c = self.crates.get_mut(&id).expect("found above");
        (c.held, c.strapped) = (Some(who), false);
        Ok(())
    }

    /// Puts down what this person carries. In a ship it can be strapped into the nearest free bay. At
    /// the job's destination it is handed over.
    pub fn place<S: Storage>(&mut self, jobs: &mut Jobs<S>, around: &impl Around, ctx: Ctx, who: AccountId, pose: Pose, strap: bool) -> Result<(), JobError> {
        if jobs.ledger_mut().applied(ctx.tx)?.is_some() {
            return Ok(());
        }
        let id = self.carried_by(who).ok_or(Refusal::Invalid)?;
        let me = around.person(who).filter(|_| around.hands_free(who)).ok_or(Refusal::NotAllowed)?;
        let turned = pose.rot.length_squared();
        if !pose.pos.is_finite() || !turned.is_finite() || turned < 0.5 {
            return Err(Refusal::Invalid.into());
        }
        let pose = Pose { rot: pose.rot.normalize(), ..pose };
        if around.apart(&me, &pose) > REACH {
            return Err(Refusal::TooFar.into());
        }
        let edge = self.crates[&id].edge;
        match pose.frame {
            FrameId::Interior(ship) => {
                let hold = around.hold(ship).ok_or(Refusal::NotAllowed)?;
                let pose = if strap { self.bay(ship, hold, &pose, edge) } else { self.on_deck(hold, &pose, edge) }.ok_or(Refusal::NoSpace)?;
                self.put_aboard(jobs, around, ctx, who, id, pose, strap, hold.bays.len())
            }
            _ if strap => Err(Refusal::Invalid.into()),
            _ => {
                let pose = self.upright(&pose);
                if !self.fits(&pose, edge) {
                    return Err(Refusal::NoSpace.into());
                }
                self.put_down(jobs, around, ctx, who, id, self.settled(&pose, edge))
            }
        }
    }

    /// Someone drops out for good, dies or lets go: what they carry stays where they are.
    pub fn let_go<S: Storage>(&mut self, jobs: &mut Jobs<S>, around: &impl Around, ctx: Ctx, who: AccountId) -> Result<(), JobError> {
        let Some(id) = self.carried_by(who) else { return Ok(()) };
        let pose = around.person(who).unwrap_or(self.crates[&id].pose);
        match pose.frame {
            // It must go somewhere, so a full hold does not matter here.
            FrameId::Interior(_) => self.put_aboard(jobs, around, ctx, who, id, pose, false, usize::MAX),
            _ => self.put_down(jobs, around, ctx, who, id, self.settled(&self.upright(&pose), self.crates[&id].edge)),
        }
    }

    #[allow(clippy::too_many_arguments)]
    fn put_aboard<S: Storage>(&mut self, jobs: &mut Jobs<S>, around: &impl Around, mut ctx: Ctx, who: AccountId, id: EntityId, pose: Pose, strapped: bool, room: usize) -> Result<(), JobError> {
        let FrameId::Interior(ship) = pose.frame else { return Err(Refusal::Invalid.into()) };
        let ship = around.ship_item(ship).ok_or(Refusal::Gone)?;
        let item = self.crates[&id].item;
        ctx.records.push(record(item, &pose, strapped, around));
        jobs.load(ctx, who, item, ship, room)?;
        self.rests(id, pose, strapped);
        Ok(())
    }

    fn put_down<S: Storage>(&mut self, jobs: &mut Jobs<S>, around: &impl Around, mut ctx: Ctx, who: AccountId, id: EntityId, pose: Pose) -> Result<(), JobError> {
        let item = self.crates[&id].item;
        ctx.records.push(record(item, &pose, false, around));
        let site = self.site_at(jobs.content(), &pose, true);
        jobs.set_down(ctx, who, item, site.as_deref())?;
        self.rests(id, pose, false);
        Ok(())
    }

    fn rests(&mut self, id: EntityId, pose: Pose, strapped: bool) {
        if let Some(c) = self.crates.get_mut(&id) {
            (c.pose, c.strapped, c.held) = (pose, strapped, None);
        }
    }

    // Knocks

    /// Something hit this crate, or it fell, at `speed` metres a second.
    pub fn knock<S: Storage>(&self, jobs: &mut Jobs<S>, id: EntityId, speed: f64) -> Result<(), JobError> {
        let Some(c) = self.crates.get(&id) else { return Ok(()) };
        jobs.knock(c.item, speed).map(drop)
    }
    /// The ship hit something, or landed hard. Straps take most of it.
    pub fn jolt<S: Storage>(&self, jobs: &mut Jobs<S>, ship: EntityId, speed: f64) -> Result<(), JobError> {
        for c in self.crates.values().filter(|c| c.held.is_none() && c.pose.frame == FrameId::Interior(ship)) {
            jobs.knock(c.item, if c.strapped { speed * STRAPPED } else { speed })?;
        }
        Ok(())
    }

    // Jobs

    /// Tells the jobs who has reached the places their next steps ask for. Twice a second is enough.
    pub fn watch<S: Storage>(&self, jobs: &mut Jobs<S>, around: &impl Around, people: impl IntoIterator<Item = AccountId>) -> Result<(), JobError> {
        for who in people {
            let wanted: Vec<String> = jobs
                .jobs_of(who)
                .filter_map(|j| Some((j, jobs.content().def(&j.def)?)))
                .flat_map(|(j, def)| def.steps.iter().skip(j.stage.into()))
                .filter_map(|s| if let Goal::Enter(site) = &s.goal { Some(site.clone()) } else { None })
                .collect();
            let Some(pose) = around.person(who).filter(|_| !wanted.is_empty()) else { continue };
            for site in wanted {
                if self.at_site(jobs.content(), &site, &pose, false) {
                    jobs.report(Fact::Entered { who, site: &site })?;
                }
            }
        }
        Ok(())
    }

    /// True if this pose is at the site: in its area, or where its crates go. Floors are at the very
    /// edge of most areas, hence the margin.
    fn at_site(&self, content: &Content, site: &str, pose: &Pose, crates: bool) -> bool {
        let Some(spot) = content.spots.get(site) else { return false };
        let areas = match &spot.drop {
            Some(drop) if crates => std::slice::from_ref(drop),
            _ => &spot.area,
        };
        self.built.iter().filter(|b| b.place.name == spot.place).filter_map(|b| Some((b, b.local(pose)?))).any(|(b, p)| {
            areas.iter().filter_map(|a| bounds(&b.place, a)).any(|(at, half)| (p.pos - at).abs().cmple(half + 0.1).all())
        })
    }
    fn site_at(&self, content: &Content, pose: &Pose, crates: bool) -> Option<String> {
        // Those with a counter of their own first: the freight lift is inside the hangar's area.
        let mut sites: Vec<_> = content.spots.iter().collect();
        sites.sort_by_key(|(_, s)| s.drop.is_none());
        sites.into_iter().map(|(k, _)| k).find(|k| self.at_site(content, k, pose, crates)).cloned()
    }

    // Keeping up with the ledger

    /// Call for every notice from the jobs. Returns what to tell everyone who can see the crate.
    pub fn notice<S: Storage>(&mut self, n: &Notice, jobs: &mut Jobs<S>, around: &impl Around, next_id: &mut u64) -> Result<Option<(EntityId, GameEvent)>, JobError> {
        match n {
            Notice::CrateAppeared { item, .. } => self.sync(jobs, around, next_id, *item, None),
            Notice::CrateGone { item } => {
                if let Some(id) = self.id_of(*item) {
                    self.crates.remove(&id);
                }
                self.gone.push(*item);
            }
            Notice::CrateDamaged { item, condition } => {
                return Ok(self.id_of(*item).map(|id| (id, GameEvent::CrateDamaged { id, condition: f32::from(*condition) / 1000.0 })));
            }
            Notice::Reloaded => self.reload(jobs, around, next_id)?,
            _ => {}
        }
        Ok(None)
    }

    /// Makes the crates match what is saved: at the start, and after a storage failure.
    pub fn reload<S: Storage>(&mut self, jobs: &mut Jobs<S>, around: &impl Around, next_id: &mut u64) -> Result<(), JobError> {
        let rows: HashMap<String, Vec<u8>> = jobs.ledger_mut().records(KIND_CRATE)?.into_iter().collect();
        let mut items: Vec<ItemId> = jobs.ledger().items().map(|(i, _)| i).collect();
        items.sort_unstable();
        let mut saved: BTreeMap<ItemId, Saved> = BTreeMap::new();
        for item in &items {
            if let Some(s) = rows.get(&key(*item)).and_then(|b| serde_json::from_slice::<Saved>(b).ok()) {
                saved.insert(*item, s);
            }
        }
        self.gone.extend(rows.keys().filter_map(|k| u128::from_str_radix(k, 16).ok().map(ItemId)).filter(|i| items.binary_search(i).is_err()));
        self.crates.retain(|_, c| items.binary_search(&c.item).is_ok());
        // Known places first, so that the rest find free ones.
        items.sort_by_key(|i| !saved.contains_key(i));
        for item in items {
            self.sync(jobs, around, next_id, item, saved.get(&item));
        }
        Ok(())
    }

    /// After a restart nobody is there to hold anything, so carried crates go down where they were
    /// last known to be. Call after the first `reload`.
    pub fn drop_all<S: Storage>(&mut self, jobs: &mut Jobs<S>, around: &impl Around, now: u64) -> Result<(), JobError> {
        let held: Vec<AccountId> = self.crates.values().filter_map(|c| c.held).collect();
        for who in held {
            self.let_go(jobs, around, Ctx::new(TxId(rand::random()), now), who)?;
        }
        Ok(())
    }

    /// Where carried crates are now, and saved places nobody needs. Save these with the ships.
    pub fn records(&mut self, around: &impl Around) -> Vec<RecordChange> {
        let mut out: Vec<_> = self.gone.drain(..).map(|i| RecordChange::delete(KIND_CRATE, key(i))).collect();
        out.extend(self.crates.values().filter_map(|c| Some(record(c.item, &around.person(c.held?)?, false, around))));
        out
    }

    /// Gives one crate the body it should have, or none.
    fn sync<S: Storage>(&mut self, jobs: &Jobs<S>, around: &impl Around, next_id: &mut u64, item: ItemId, saved: Option<&Saved>) {
        let Some(ItemKind::Crate { good, job }) = jobs.item(item).map(|i| &i.kind) else { return };
        let old = self.id_of(item);
        let edge = jobs.content().goods.get(good).map_or(0.6, |g| g.crate_edge_m);
        let known = saved.and_then(|s| Some((restore(s, around)?, s.strapped)));
        let known = known.or_else(|| old.map(|id| (self.crates[&id].pose, self.crates[&id].strapped)));
        let leader = job.and_then(|j| jobs.job(j)).map(|j| j.leader);
        let near = leader.and_then(|who| around.person(who));
        let place = jobs.ledger().holder(item).map(|h| h.place.clone());
        let body = match place {
            Some(Held::Hands(who)) => {
                let pose = known.map(|k| k.0).or_else(|| self.appear(jobs.content(), None, near, around, edge));
                pose.map(|p| (p, false, Some(who)))
            }
            Some(Held::Ship(ship)) => around.ship(ship).and_then(|ship| {
                let frame = FrameId::Interior(ship);
                let free = || {
                    let hold = around.hold(ship)?;
                    let first = Pose { frame, pos: hold.bays.first()?.pos, rot: DQuat::IDENTITY };
                    Some((hold.bays.iter().find_map(|b| self.bay(ship, hold, &Pose { pos: b.pos, ..first }, edge)).unwrap_or(first), true))
                };
                known.filter(|k| k.0.frame == frame).or_else(free).map(|(p, s)| (p, s, None))
            }),
            Some(Held::Site(site)) => {
                let right = |k: &(Pose, bool)| self.at_site(jobs.content(), &site, &k.0, true);
                let pose = known.filter(right).map(|k| k.0).or_else(|| self.appear(jobs.content(), Some(&site), near, around, edge));
                pose.map(|p| (p, false, None))
            }
            Some(Held::Loose) => {
                let out = |k: &(Pose, bool)| !matches!(k.0.frame, FrameId::Interior(_));
                let pose = known.filter(out).map(|k| k.0).or_else(|| self.appear(jobs.content(), None, near, around, edge));
                pose.map(|p| (p, false, None))
            }
            _ => None,
        };
        match body {
            Some((pose, strapped, held)) => {
                let id = old.unwrap_or_else(|| {
                    *next_id += 1;
                    EntityId(*next_id - 1)
                });
                self.crates.insert(id, Crate { item, good: good.clone(), pose, strapped, held, edge });
            }
            None => drop(old.and_then(|id| self.crates.remove(&id))),
        }
    }

    // Room

    /// A free spot on the floor of the site nearest to `near`. `None` for sites that are not built yet.
    /// Without a site, or for one that is not built, the first site that is.
    fn appear(&self, content: &Content, site: Option<&str>, near: Option<Pose>, around: &impl Around, edge: f64) -> Option<Pose> {
        let spot = match site {
            Some(s) => content.spots.get(s)?,
            None => content.spots.values().find(|s| self.built.iter().any(|b| b.place.name == s.place))?,
        };
        let far = |b: &&Built| near.map_or(0.0, |n| around.apart(&n, &b.origin));
        let b = self.built.iter().filter(|b| b.place.name == spot.place).min_by(|a, b| far(a).total_cmp(&far(b)))?;
        let mid = DVec3::from(spot.crates);
        let step = edge + 0.1;
        let at = |x: i32, y: i32, z: i32| {
            let pos = mid + DVec3::new(f64::from(x) * step, f64::from(y) * (edge + 0.01), f64::from(z) * step);
            Pose { frame: b.origin.frame, pos, rot: DQuat::IDENTITY }.out_of(&b.origin)
        };
        // Middle first, then outwards, then on top.
        let ring = [0, 1, -1, 2, -2];
        let spots = (0..3).flat_map(|y| ring.into_iter().flat_map(move |z| ring.into_iter().map(move |x| (x, y, z))));
        let mut poses = spots.map(|(x, y, z)| at(x, y, z));
        let free = poses.find(|p| self.fits(p, edge) && site.is_none_or(|s| self.at_site(content, s, p, true)));
        Some(free.unwrap_or_else(|| at(0, 0, 0)))
    }

    /// Solid things that could touch a crate at this pose.
    fn solids(&self, pose: &Pose, reach: f64) -> Vec<Block> {
        let near = |b: &Block| b.at.distance(pose.pos) < reach + b.half.length();
        let walls = self.built.iter().filter(|b| b.origin.frame == pose.frame).flat_map(|b| {
            // Doors and lifts move, so they cannot hold anything up or keep anything out.
            let still = b.place.colliders.iter().filter(|c| c.point.is_none());
            still.map(|c| {
                let at = Pose { frame: pose.frame, pos: c.at, rot: c.rot }.out_of(&b.origin);
                Block { at: at.pos, rot: at.rot, ..c.clone() }
            })
        });
        let crates = self.crates.values().filter(|c| c.held.is_none() && c.pose.frame == pose.frame).map(Crate::block);
        walls.chain(crates).filter(near).collect()
    }
    fn fits(&self, pose: &Pose, edge: f64) -> bool {
        self.solids(pose, edge * 2.0).iter().all(|b| gap(b, middle(pose, edge)) > edge * 0.45)
    }
    /// Stands a crate on its base if it is in or near a built place, whose floors are level.
    fn upright(&self, pose: &Pose) -> Pose {
        let near = |b: &&Built| b.origin.frame == pose.frame && b.origin.pos.distance(pose.pos) < 1_000.0;
        self.built.iter().find(near).map_or(*pose, |b| level(pose, b.origin.up()))
    }
    /// Lowers a crate on to what is under it.
    fn settled(&self, pose: &Pose, edge: f64) -> Pose {
        let solids = self.solids(pose, DROP + edge * 2.0);
        let up = pose.up();
        let mid = middle(pose, edge);
        let lands = |down: f64| {
            let at = mid - up * down;
            solids.iter().any(|b| match b.nearest(at) {
                Nearest::Outside(p) => p.distance(at) < edge * 0.5 && (at - p).dot(up) > edge * 0.4,
                Nearest::Inside { .. } => true,
            })
        };
        let steps = (DROP / 0.02) as u32;
        let down = (0..steps).map(|i| f64::from(i) * 0.02).find(|d| lands(*d));
        Pose { pos: pose.pos - up * down.unwrap_or(0.0), ..*pose }
    }

    /// The free bay nearest to where a crate was asked to go. Crates stack from the floor up.
    fn bay(&self, ship: EntityId, hold: &Hold, asked: &Pose, edge: f64) -> Option<Pose> {
        let frame = FrameId::Interior(ship);
        let taken = |at: DVec3| self.crates.values().find(|c| c.held.is_none() && c.pose.frame == frame && c.pose.pos.distance(at) < 0.5);
        let mut best: Option<(f64, DVec3)> = None;
        for (i, b) in hold.bays.iter().enumerate().filter(|(_, b)| b.size + 1e-6 >= edge) {
            let under = hold.bays[..i].iter().rev().find(|u| u.pos.x == b.pos.x && u.pos.z == b.pos.z);
            let pos = match under {
                Some(u) => match taken(u.pos) {
                    Some(c) => u.pos + DVec3::Y * (c.edge + 0.01),
                    None => continue,
                },
                None => b.pos,
            };
            let far = pos.distance(asked.pos);
            let used = self.crates.values().any(|c| c.held.is_none() && c.pose.frame == frame && gap(&c.block(), pos + DVec3::Y * edge * 0.5) < edge * 0.45);
            if !used && far < TO_BAY && best.is_none_or(|(d, _)| far < d) {
                best = Some((far, pos));
            }
        }
        best.map(|(_, pos)| Pose { frame, pos, rot: DQuat::IDENTITY })
    }

    /// Set down loose in a ship: on the floor of a room, or on another crate.
    fn on_deck(&self, hold: &Hold, pose: &Pose, edge: f64) -> Option<Pose> {
        let pose = &level(pose, DVec3::Y);
        let room = hold.room(pose.pos)?;
        let floor = Pose { pos: pose.pos.with_y(room.min.y.min(pose.pos.y)), ..*pose };
        let settled = self.settled(pose, edge);
        let pose = if settled.pos.y < pose.pos.y { settled } else { floor };
        self.fits(&pose, edge).then_some(pose)
    }
}

/// The same place and heading, with this way up.
fn level(pose: &Pose, up: DVec3) -> Pose {
    let across = pose.forward().cross(up);
    let across = if across.length_squared() > 1e-6 { across.normalize() } else { up.any_orthonormal_vector() };
    Pose { rot: DQuat::from_mat3(&DMat3::from_cols(across, up, across.cross(up))), ..*pose }
}
/// How a crate is held, seen from the carrier's feet.
fn in_hands(person: &Pose) -> Pose {
    Pose { frame: person.frame, pos: DVec3::new(0.0, 0.9, -0.55), rot: DQuat::IDENTITY }.out_of(person)
}
fn middle(pose: &Pose, edge: f64) -> DVec3 {
    pose.pos + pose.up() * edge * 0.5
}
fn block(pose: &Pose, edge: f64) -> Block {
    Block { at: middle(pose, edge), half: DVec3::splat(edge * 0.5), rot: pose.rot, point: None }
}
/// From a point to the side of a box, or 0 inside it.
fn gap(b: &Block, at: DVec3) -> f64 {
    match b.nearest(at) {
        Nearest::Outside(p) => p.distance(at),
        Nearest::Inside { .. } => 0.0,
    }
}

fn bounds(place: &Place, area: &Area) -> Option<(DVec3, DVec3)> {
    match area {
        Area::Volume(name) => place.volumes.iter().find(|v| v.name == *name).map(|v| (v.at, v.half)),
        Area::Box(at, half) => Some(((*at).into(), (*half).into())),
    }
}

fn record(item: ItemId, pose: &Pose, strapped: bool, around: &impl Around) -> RecordChange {
    let aboard = if let FrameId::Interior(ship) = pose.frame { around.ship_item(ship) } else { None };
    let saved = Saved { pose: *pose, aboard, strapped };
    RecordChange::put(KIND_CRATE, key(item), serde_json::to_vec(&saved).expect("finite numbers"))
}

fn restore(s: &Saved, around: &impl Around) -> Option<Pose> {
    let sound = s.pose.pos.is_finite() && s.pose.rot.is_finite() && s.pose.rot.length_squared() > 0.5;
    let frame = match (s.aboard, s.pose.frame) {
        (Some(ship), _) => FrameId::Interior(around.ship(ship)?),
        (None, FrameId::Interior(_)) => return None,
        (None, f) => f,
    };
    sound.then(|| Pose { frame, pos: s.pose.pos, rot: s.pose.rot.normalize() })
}
