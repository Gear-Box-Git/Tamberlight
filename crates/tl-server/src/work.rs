//! Jobs in the world: crates as things you can lift, strap in, drop and hand over, and the job steps
//! that depend on where people are. Job rules and money are in `tl-jobs`; who owns a crate and what
//! it is in are in the ledger. This adds exactly where each crate is, and saves that in the same
//! transaction as the move, so a crash at any moment neither loses nor copies one.

use crate::save::key;
use glam::{DMat3, DQuat, DVec3};
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet, HashMap};
use tl_core::{
    msg::{GameEvent, Refusal},
    AccountId, EntityId, FrameId, ItemId, Pose, TxId,
};
use tl_jobs::{Area, Content, Ctx, Fact, Goal, ItemKind, JobError, Jobs, Notice, Spot, Verb};
use tl_ledger::{derive_id, Outcome, Place as Held, RecordChange, Storage};
use tl_sim::place::{crate_block, Block, Nearest, Place};

pub const KIND_CRATE: &str = "crate_at";

/// How far a person can reach to take a crate, and to put one down, from their feet.
pub const REACH: f64 = 2.5;
/// A crate asked to be strapped goes to a free bay no further than this.
const TO_BAY: f64 = 2.0;
/// A crate let go of drops to whatever is under it, if that is no further down than this.
const DROP: f64 = 3.0;
/// Let go of higher than this over anything solid, a crate is lost, metres.
const FALL: f64 = 50.0;
/// Someone nearer than this to a crate out in the open is with it, metres.
const BESIDE: f64 = 45.0;
/// No part of a base is further than this from its middle, metres.
const BASE_REACH: f64 = 160.0;
/// Half the width of a ship's foot, metres.
const FOOT: f64 = 0.5;
/// How much of a knock to the ship a strapped crate feels.
const STRAPPED: f64 = 0.25;

/// What the crates need to know about the rest of the game.
pub trait Around {
    fn ship(&self, item: ItemId) -> Option<EntityId>;
    fn ship_item(&self, ship: EntityId) -> Option<ItemId>;
    /// The rover of this item, if it is in the world, and where the crate on its bed stands.
    fn bed(&self, _rover: ItemId) -> Option<(EntityId, Pose)> {
        None
    }
    /// Where a crate can go aboard. `None` for ships that carry none.
    fn hold(&self, ship: EntityId) -> Option<&Hold>;
    /// Where this person's feet are, also while seated or after dropping out.
    fn person(&self, who: AccountId) -> Option<Pose>;
    /// False while seated, badly hurt or offline.
    fn hands_free(&self, who: AccountId) -> bool;
    /// Metres between two poses in any frames. Infinite if one is nowhere.
    fn apart(&self, a: &Pose, b: &Pose) -> f64;
    /// A pose out of the ship it is in, if it is in one.
    fn outside(&self, pose: &Pose) -> Pose {
        *pose
    }
    /// How far open a door or lift of the place standing at `origin` is, 0 to 1. `None` if unknown,
    /// and then it is taken to be out of the way.
    fn open(&self, _place: &str, _origin: &Pose, _point: &str) -> Option<f64> {
        None
    }
    /// Whether the world still has this frame. Outposts can be switched off again.
    fn is_there(&self, _frame: FrameId) -> bool {
        true
    }
    /// How high the pose is over a moon's ground, metres. Infinite where there is none, not above 0 in
    /// a cave, and 0 if unknown.
    fn over_ground(&self, _pose: &Pose) -> f64 {
        0.0
    }
}

/// The part of `client/assets/ships/<model>/<model>.json` that matters for cargo.
#[derive(Clone, Debug, Deserialize)]
pub struct Hold {
    /// Cargo bays, lowest of each stack first. `pos` is the middle of the crate's underside.
    #[serde(rename = "crates")]
    pub bays: Vec<Bay>,
    pub rooms: Vec<Room>,
    #[serde(default)]
    solids: Vec<Solid>,
}
#[derive(Clone, Debug, Deserialize)]
struct Solid {
    pos: DVec3,
    half: DVec3,
    quat: DQuat,
    door: Option<String>,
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
        let mut hold: Self = serde_json::from_str(text).map_err(|e| e.to_string())?;
        // Some ships have crates drawn in the places for crates. They would be in the way of every real one.
        let Self { bays, solids, .. } = &mut hold;
        solids.retain(|s| {
            let block = Block { at: s.pos, half: s.half, rot: s.quat.normalize(), point: None };
            bays.iter().all(|b| gap(&block, b.pos + DVec3::Y * (b.size / 2.0)) > 0.0)
        });
        Ok(hold)
    }
    fn room(&self, pos: DVec3) -> Option<&Room> {
        self.rooms.iter().find(|r| pos.cmpge(r.min - DVec3::Y * 0.3).all() && pos.cmple(r.max).all())
    }
    /// Without the doors: which are open is not known here.
    fn blocks(&self) -> impl Iterator<Item = Block> + '_ {
        self.solids.iter().filter(|s| s.door.is_none()).map(|s| Block { at: s.pos, half: s.half, rot: s.quat.normalize(), point: None })
    }
}

/// A built place, standing at `origin`. Most hangars are built from a few files.
struct Built {
    place: Place,
    origin: Pose,
    /// The port it belongs to, by its key, for those whose hangars share their files with other ports'.
    port: Option<&'static str>,
    /// Everything that never moves, in the frame of `origin`.
    walls: Vec<Block>,
}

impl Built {
    fn new(place: Place, origin: Pose) -> Self {
        let mut b = Self { place, origin, port: crate::stations::port_at(origin.frame), walls: Vec::new() };
        b.walls = b.place.colliders.iter().filter(|c| c.point.is_none()).map(|c| b.out(c)).collect();
        b
    }
    /// Where a site is in this building. Hangars of one kind stand at many ports, and only those at the site's own count.
    fn part<'a>(&self, content: &'a Content, site: &str) -> Option<&'a Spot> {
        let spot = content.spots.get(site)?.all().find(|s| s.place == self.place.name)?;
        let port = &content.sites.get(site)?.station;
        self.port.is_none_or(|p| crate::stations::building(p) == crate::stations::building(port)).then_some(spot)
    }
    fn local(&self, pose: &Pose) -> Option<Pose> {
        (pose.frame == self.origin.frame).then(|| pose.into_frame(&self.origin, pose.frame))
    }
    fn out(&self, b: &Block) -> Block {
        let at = Pose { frame: self.origin.frame, pos: b.at, rot: b.rot }.out_of(&self.origin);
        Block { at: at.pos, rot: at.rot, ..b.clone() }
    }
    /// True on a lift or in its shaft, where nothing can be left.
    fn on_lift(&self, pose: &Pose) -> bool {
        let Some(p) = self.local(pose) else { return false };
        if self.place.volumes("car").any(|v| v.holds(p.pos + DVec3::Y * 0.1)) {
            return true;
        }
        self.place.points.iter().filter(|q| q.kind == "lift" && q.moves()).any(|lift| {
            self.place.colliders.iter().filter(|c| c.point.as_ref() == Some(&lift.name)).any(|c| {
                let (low, high) = (c.at.min(c.at + lift.travel) - c.half, c.at.max(c.at + lift.travel) + c.half);
                p.pos.cmpge(low - 0.1).all() && p.pos.cmple(high + 0.3).all()
            })
        })
    }
}

/// The bed of a rover that someone may load. It takes one crate.
#[derive(Clone, Copy, Debug)]
pub struct Bed {
    pub rover: EntityId,
    pub item: ItemId,
    /// Where its crate stands.
    pub pose: Pose,
    /// The largest that fits, metres.
    pub size: f64,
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
    /// The rover it is strapped on, and goes along with.
    pub on: Option<(EntityId, ItemId)>,
    /// The dock crew has it: where it stood, and whether it was strapped down. In the books it is still there.
    pub crew: Option<(Pose, bool)>,
    pub edge: f64,
}

impl Crate {
    /// Nobody carries it, and it is on no rover.
    pub(crate) fn stands(&self) -> bool {
        self.held.is_none() && self.on.is_none() && self.crew.is_none()
    }
    /// Where it is in the books, and whether it is strapped down there.
    fn rest(&self) -> (Pose, bool) {
        self.crew.unwrap_or((self.pose, self.strapped))
    }
    fn block(&self) -> Block {
        crate_block(&self.pose, self.edge)
    }
}

/// Ship numbers change from run to run, so a crate aboard is saved with the ship's item id, or the rover's.
#[derive(Debug, Serialize, Deserialize)]
struct Saved {
    pose: Pose,
    #[serde(default)]
    aboard: Option<ItemId>,
    #[serde(default)]
    strapped: bool,
}

#[derive(Clone, Copy, PartialEq)]
enum Use {
    /// Someone walks in.
    Visit,
    /// A crate stands there, and has not been handed over.
    Wait,
    /// A crate is put down there.
    HandOver,
}

pub struct Work {
    built: Vec<Built>,
    /// How many of those were there from the start. The rest are players' bases.
    towns: usize,
    crates: BTreeMap<EntityId, Crate>,
    /// Crates whose saved place can be deleted.
    gone: BTreeSet<ItemId>,
    /// Crates that appeared, or were put somewhere here, since the last save.
    fresh: BTreeSet<ItemId>,
    /// Where a crate that is about to appear belongs.
    due: BTreeMap<ItemId, Pose>,
}

impl Work {
    /// `places` says where each built place stands, as often as it stands somewhere. Call `reload`
    /// once the ships are in the world.
    pub fn new(content: &Content, places: Vec<(Place, Pose)>) -> Result<Self, String> {
        let built: Vec<Built> = places.into_iter().map(|(place, origin)| Built::new(place, origin)).collect();
        for (key, spot) in &content.spots {
            for (b, spot) in built.iter().filter_map(|b| Some((b, spot.all().find(|s| s.place == b.place.name)?))) {
                for area in spot.area.iter().chain(&spot.drop) {
                    bounds(&b.place, area).ok_or_else(|| format!("{key}: {} has no volume {area:?}", spot.place))?;
                }
            }
        }
        Ok(Self { towns: built.len(), built, crates: BTreeMap::new(), gone: BTreeSet::new(), fresh: BTreeSet::new(), due: BTreeMap::new() })
    }

    /// The bases that stand now, in place of those before. A crate whose floor has gone falls to the next
    /// one or to the ground, and one that something was built into comes to lie on top of it. `ground` says
    /// how far a place is above the ground.
    pub fn bases_are<'a>(&mut self, bases: impl Iterator<Item = (&'a Place, Pose)>, ground: impl Fn(&Pose) -> Option<f64>) {
        let mut round: Vec<Pose> = self.built.drain(self.towns..).map(|b| b.origin).collect();
        self.built.extend(bases.map(|(place, origin)| Built::new(place.clone(), origin)));
        round.extend(self.built[self.towns..].iter().map(|b| b.origin));
        let by_a_base = |p: &Pose| round.iter().any(|b| b.frame == p.frame && b.pos.distance(p.pos) < BASE_REACH);
        let loose = self.crates.iter().filter(|(_, c)| c.stands() && by_a_base(&c.pose));
        // The lowest first, so that what is stacked on it follows it down.
        let mut loose: Vec<(EntityId, f64)> = loose.filter_map(|(id, c)| Some((*id, ground(&c.pose)?))).collect();
        loose.sort_by(|a, b| a.1.total_cmp(&b.1));
        for (id, above) in loose {
            self.rest(id, self.crates[&id].pose, above, &ground);
        }
    }

    /// For a world that has changed since it was saved: loose crates in the land or in a wall come out of it,
    /// and those left in the air come down. `now` gives a crate's place as people there measure it, and
    /// `None` for one that is where it was. `ground` is as for `bases_are`.
    pub fn land_changed(&mut self, around: &impl Around, now: impl Fn(&Pose) -> Option<Pose>, ground: impl Fn(&Pose) -> Option<f64>) {
        let loose = self.crates.iter().filter(|(_, c)| c.stands());
        let mut loose: Vec<_> = loose.filter_map(|(id, c)| now(&c.pose).and_then(|p| Some((*id, p, ground(&p)?)))).collect();
        loose.sort_by(|a, b| a.2.total_cmp(&b.2));
        for (id, pose, above) in loose {
            let (buried, above) = if above < -0.05 { (-above, 0.0) } else { (0.0, above) };
            self.rest(id, Pose { pos: pose.pos + pose.up() * buried, ..pose }, above, &ground);
            let (at, edge, item) = (self.crates[&id].pose, self.crates[&id].edge, self.crates[&id].item);
            let free = self.solids_round(&at, edge * 2.0, Some(id)).iter().all(|b| gap(b, middle(&at, edge)) > edge * 0.45);
            if !free {
                if let Some(spot) = self.free_spot(around, &at, edge, |_| true) {
                    self.rests(id, spot, false);
                    self.fresh.insert(item);
                }
            }
        }
    }

    /// Lets a crate come to rest at `at`, `above` metres over the ground: up out of whatever it is in, then
    /// down on to what is under it.
    fn rest(&mut self, id: EntityId, at: Pose, above: f64, ground: impl Fn(&Pose) -> Option<f64>) {
        let (was, edge, item) = (self.crates[&id].pose, self.crates[&id].edge, self.crates[&id].item);
        let up = at.up();
        let solids = self.solids_round(&at, above.max(DROP) + edge * 2.0, Some(id));
        let free = |p: &Pose| solids.iter().all(|b| gap(b, middle(p, edge)) > edge * 0.45);
        let raised = (0..60).map(|i| Pose { pos: at.pos + up * (f64::from(i) * 0.05), ..at }).find(free).unwrap_or(at);
        let mut pose = raised;
        // It looks down by a little at a time, so further falls take a few goes.
        for _ in 0..8 {
            let left = ground(&pose).unwrap_or(0.0);
            if left < 0.05 {
                break;
            }
            let fall = falls(&solids, &pose, edge, DROP).unwrap_or(DROP).min(left);
            pose.pos -= up * fall;
            if fall < DROP - 0.03 {
                break;
            }
        }
        if pose.frame != was.frame || pose.pos.distance(was.pos) > 0.03 {
            self.crates.get_mut(&id).unwrap().pose = pose;
            self.fresh.insert(item);
        }
    }

    /// Whether both are inside one and the same hall of one building.
    pub fn same_hall(&self, a: &Pose, b: &Pose) -> bool {
        let inside = |built: &Built, p: &Pose| built.place.volumes("interior").position(|v| built.local(p).is_some_and(|p| v.holds(p.pos + DVec3::Y * 0.1)));
        self.built.iter().any(|built| inside(built, a).is_some_and(|i| inside(built, b) == Some(i)))
    }

    pub fn crates(&self) -> impl Iterator<Item = (EntityId, &Crate)> + '_ {
        self.crates.iter().map(|(id, c)| (*id, c))
    }
    /// Those nobody is carrying, as people bump into them, and the frame each is in. Rovers answer for what is on them.
    pub fn solid(&self) -> impl Iterator<Item = (FrameId, Block)> + '_ {
        self.crates.values().filter(|c| c.stands()).map(|c| (c.pose.frame, c.block()))
    }
    pub fn get(&self, id: EntityId) -> Option<&Crate> {
        self.crates.get(&id)
    }
    /// The crate in someone's hands. Nobody can take the controls with one.
    /// The crates that stand at a site, in nobody's hands.
    pub fn waiting_at(&self, content: &Content, site: &str) -> Vec<ItemId> {
        let here = |c: &&Crate| c.held.is_none() && c.crew.is_none() && !matches!(c.pose.frame, FrameId::Interior(_)) && self.at_site(content, site, &c.pose, Use::Wait);
        let mut all: Vec<_> = self.crates.values().filter(here).map(|c| c.item).collect();
        all.sort_unstable();
        all
    }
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
        if c.crew.is_some() {
            return Err(Refusal::Busy.into());
        }
        let me = around.person(who).filter(|_| around.hands_free(who)).ok_or(Refusal::NotAllowed)?;
        self.reaches(around, &me, middle(&c.pose, c.edge), &c.pose)?;
        if jobs.content().goods.get(&c.good).is_some_and(|g| !g.by_hand) {
            return Err(Refusal::NotAllowed.into());
        }
        // Where it was, in case the server stops while it is in someone's hands.
        ctx.records.push(record(c.item, &c.pose, c.on.is_some(), c.on.map(|o| o.1), around));
        jobs.pick_up(ctx, who, c.item)?;
        let c = self.crates.get_mut(&id).expect("found above");
        (c.held, c.strapped, c.on) = (Some(who), false, None);
        Ok(())
    }

    /// Puts down what this person carries. In a ship it can be strapped into the nearest free bay, and anywhere
    /// on to one of `beds`, if that is nearer. At the job's destination it is handed over.
    #[allow(clippy::too_many_arguments)]
    pub fn place<S: Storage>(&mut self, jobs: &mut Jobs<S>, around: &impl Around, ctx: Ctx, who: AccountId, pose: Pose, strap: bool, beds: &[Bed]) -> Result<(), JobError> {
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
        let edge = self.crates[&id].edge;
        if strap {
            let bay = if let FrameId::Interior(ship) = pose.frame { around.hold(ship).and_then(|h| self.bay(ship, h, &pose, edge)) } else { None };
            let limit = bay.map_or(f64::INFINITY, |b| b.pos.distance(pose.pos));
            let taken = |b: &Bed| self.crates.values().any(|c| c.on.is_some_and(|o| o.0 == b.rover));
            let far = |b: &Bed| b.pose.pos.distance(pose.pos);
            let near = beds.iter().filter(|b| b.pose.frame == pose.frame && far(b) < TO_BAY.min(limit)).min_by(|a, b| far(a).total_cmp(&far(b)));
            match near {
                Some(b) if edge <= b.size + 1e-6 && !taken(b) => {
                    self.reaches(around, &me, middle(&b.pose, edge), &b.pose)?;
                    return self.put_on(jobs, around, ctx, who, id, b);
                }
                Some(_) if bay.is_none() => return Err(Refusal::NoSpace.into()),
                _ => {}
            }
        }
        match pose.frame {
            FrameId::Interior(ship) => {
                let hold = around.hold(ship).ok_or(Refusal::NotAllowed)?;
                self.reaches(around, &me, middle(&pose, edge), &pose)?;
                let pose = if strap { self.bay(ship, hold, &pose, edge) } else { self.on_deck(hold, &pose, edge) }.ok_or(Refusal::NoSpace)?;
                let now = ctx.now;
                self.put_aboard(jobs, around, ctx, who, id, pose, strap, hold.bays.len())?;
                if strap { self.stowed(jobs, who, id, now) } else { Ok(()) }
            }
            // Nothing stays put in open space.
            FrameId::System => Err(Refusal::NotAllowed.into()),
            _ if strap => Err(Refusal::Invalid.into()),
            _ => {
                let pose = self.upright(&pose);
                self.reaches(around, &me, middle(&pose, edge), &pose)?;
                if !self.fits(&pose, edge) {
                    return Err(Refusal::NoSpace.into());
                }
                // Nor in the sky. Whoever is falling holds on to it.
                let pose = self.landed(around, &pose, edge).ok_or(Refusal::NotAllowed)?;
                let handed_over = self.job_ends_at(jobs, id).is_some_and(|to| self.at_site(jobs.content(), &to, &pose, Use::HandOver));
                if !handed_over && self.built.iter().any(|b| b.on_lift(&pose)) {
                    return Err(Refusal::NoSpace.into());
                }
                self.put_down(jobs, around, ctx, who, id, pose)
            }
        }
    }

    /// Someone drops out for good, dies or lets go: what they carry stays where they are.
    pub fn let_go<S: Storage>(&mut self, jobs: &mut Jobs<S>, around: &impl Around, ctx: Ctx, who: AccountId) -> Result<(), JobError> {
        if jobs.ledger_mut().applied(ctx.tx)?.is_some() {
            return Ok(());
        }
        let Some(id) = self.carried_by(who) else { return Ok(()) };
        let (edge, item) = (self.crates[&id].edge, self.crates[&id].item);
        let kept = |p: Pose| match p.frame {
            FrameId::Interior(ship) => around.ship_item(ship).map(|_| p),
            FrameId::System | FrameId::Beside(_) => None,
            FrameId::Body(_) => Some(p).filter(|p| p.pos.is_finite()).and_then(|p| self.landed(around, &self.upright(&p), edge)),
        };
        let pose = around.person(who).unwrap_or(self.crates[&id].pose);
        // Adrift in space, high in the sky, or in a ship that is gone, it would be lost: back to where its job began.
        let from = jobs.item(item).and_then(|i| if let ItemKind::Crate { job, .. } = &i.kind { *job } else { None }).and_then(|j| jobs.job(j)).map(|j| j.from.clone());
        let back = || self.appear(jobs.content(), from.as_deref(), None, around, edge).or_else(|| self.appear(jobs.content(), None, None, around, edge));
        let pose = kept(pose).or_else(back).ok_or(Refusal::NoSpace)?;
        // On the floor and not inside another crate, if there is room anywhere near.
        let near = self.upright(&pose);
        // In a ship in the same room if it can be, as the next one is behind a wall.
        let room = |p: &Pose| if let FrameId::Interior(ship) = p.frame { around.hold(ship)?.room(p.pos).map(|r| (r.min, r.max)) } else { None };
        let here = room(&near);
        let free = self.free_spot(around, &near, edge, |p| room(p) == here).or_else(|| self.free_spot(around, &near, edge, |_| true));
        match pose.frame {
            // It must go somewhere, so a full hold does not matter here.
            FrameId::Interior(_) => self.put_aboard(jobs, around, ctx, who, id, free.unwrap_or(pose), false, usize::MAX),
            _ => self.put_down(jobs, around, ctx, who, id, free.unwrap_or_else(|| self.settled(&self.upright(&pose), edge))),
        }
    }

    /// Refuses what is out of reach or behind a wall. Reaching from a ship to the ground outside it
    /// would go through the hull, so both must be in the same frame.
    fn reaches(&self, around: &impl Around, me: &Pose, at: DVec3, thing: &Pose) -> Result<(), Refusal> {
        // Written so that a distance that is not a number is refused too.
        let near = me.frame == thing.frame && me.pos.distance(thing.pos) <= REACH;
        if !near {
            return Err(Refusal::TooFar);
        }
        let walls = self.walls(around, me, REACH * 2.0);
        // Over a low table, or under a low beam.
        let clear = [1.5, 0.9].into_iter().any(|height| {
            let eye = me.pos + me.up() * height;
            let steps = (eye.distance(at) / 0.05).ceil().max(1.0);
            (0..steps as u32).all(|i| walls.iter().all(|w| gap(w, eye.lerp(at, f64::from(i) / steps)) > 0.0))
        });
        if clear { Ok(()) } else { Err(Refusal::TooFar) }
    }
    fn job_ends_at<S: Storage>(&self, jobs: &Jobs<S>, id: EntityId) -> Option<String> {
        match &jobs.item(self.crates.get(&id)?.item)?.kind {
            ItemKind::Crate { job, .. } => Some(jobs.job((*job)?)?.to.clone()),
            _ => None,
        }
    }

    /// Tells the job that a crate of its own is strapped down. Each crate counts once, however often.
    fn stowed<S: Storage>(&self, jobs: &mut Jobs<S>, who: AccountId, id: EntityId, now: u64) -> Result<(), JobError> {
        let Some(item) = self.crates.get(&id).map(|c| c.item) else { return Ok(()) };
        let Some(ItemKind::Crate { good, job: Some(job) }) = jobs.item(item).map(|i| i.kind.clone()) else { return Ok(()) };
        let tx = TxId(derive_id("stowed", &[job.into(), item.0]));
        jobs.did(Ctx::new(tx, now), who, Some(job), Verb::Stow, &good, 1).map(drop)
    }

    #[allow(clippy::too_many_arguments)]
    fn put_aboard<S: Storage>(&mut self, jobs: &mut Jobs<S>, around: &impl Around, mut ctx: Ctx, who: AccountId, id: EntityId, pose: Pose, strapped: bool, room: usize) -> Result<(), JobError> {
        let FrameId::Interior(ship) = pose.frame else { return Err(Refusal::Invalid.into()) };
        let ship = around.ship_item(ship).ok_or(Refusal::Gone)?;
        let item = self.crates[&id].item;
        ctx.records.push(record(item, &pose, strapped, None, around));
        if jobs.load(ctx, who, item, ship, room)? == Outcome::Applied {
            self.rests(id, pose, strapped);
        }
        Ok(())
    }

    fn put_on<S: Storage>(&mut self, jobs: &mut Jobs<S>, around: &impl Around, mut ctx: Ctx, who: AccountId, id: EntityId, bed: &Bed) -> Result<(), JobError> {
        ctx.records.push(record(self.crates[&id].item, &bed.pose, true, Some(bed.item), around));
        if jobs.load(ctx, who, self.crates[&id].item, bed.item, 1)? == Outcome::Applied {
            self.rests(id, bed.pose, true);
            self.crates.get_mut(&id).expect("carried").on = Some((bed.rover, bed.item));
        }
        Ok(())
    }

    /// Takes the crates on rovers along. `bed` is where the crate on a rover stands now.
    pub fn ride(&mut self, bed: impl Fn(EntityId) -> Option<Pose>) {
        for c in self.crates.values_mut() {
            if let Some(pose) = c.on.and_then(|(rover, _)| bed(rover)) {
                c.pose = pose;
            }
        }
    }

    fn put_down<S: Storage>(&mut self, jobs: &mut Jobs<S>, around: &impl Around, mut ctx: Ctx, who: AccountId, id: EntityId, pose: Pose) -> Result<(), JobError> {
        let item = self.crates[&id].item;
        ctx.records.push(record(item, &pose, false, None, around));
        let site = self.site_at(jobs.content(), &pose);
        if jobs.set_down(ctx, who, item, site.as_deref())? == Outcome::Applied {
            self.rests(id, pose, false);
        }
        Ok(())
    }

    /// A crate out of the ground, for whoever dug it, on the floor by `near`. A crowded floor puts it
    /// a little to the side, and in the end on top.
    pub fn dug<S: Storage>(&mut self, jobs: &mut Jobs<S>, around: &impl Around, mut ctx: Ctx, who: AccountId, good: &str, near: Pose) -> Result<(), JobError> {
        let edge = jobs.content().goods.get(good).map_or(0.6, |g| g.crate_edge_m);
        let step = edge + 0.15;
        let at = |x: f64, z: f64| self.settled(&Pose { pos: near.pos + near.rot * DVec3::new(x * step, 0.0, -z * step), ..near }, edge);
        let mut spots = [0.0, 1.0].into_iter().flat_map(|z| [0.0, 1.0, -1.0].into_iter().map(move |x| (x, z))).map(|(x, z)| at(x, z));
        let pose = spots.find(|p| self.fits(p, edge)).unwrap_or_else(|| at(0.0, 0.0));
        let item = tl_jobs::bought_id(ctx.tx, 0);
        ctx.records.push(record(item, &pose, false, None, around));
        self.due.insert(item, pose);
        let site = self.site_at(jobs.content(), &pose);
        let done = jobs.dug(ctx, who, good, site.as_deref());
        if done.is_err() {
            self.due.remove(&item);
        }
        done.map(drop)
    }

    fn rests(&mut self, id: EntityId, pose: Pose, strapped: bool) {
        if let Some(c) = self.crates.get_mut(&id) {
            (c.pose, c.strapped, c.held, c.on, c.crew) = (pose, strapped, None, None, None);
        }
    }

    // The dock crew

    /// One of the dock crew lifts a crate that stands somewhere. Only what is seen changes: in the books it stays
    /// where it was until [`Work::hauled`].
    pub fn crew_lifts(&mut self, item: ItemId) -> Option<EntityId> {
        let (id, c) = self.crates.iter_mut().find(|(_, c)| c.item == item && c.stands())?;
        (c.crew, c.strapped) = (Some((c.pose, c.strapped)), false);
        Some(*id)
    }
    /// Whether the dock crew still has it. Whoever sold it or gave up its job has taken it out of their hands.
    pub fn crew_has(&self, id: EntityId) -> bool {
        self.crates.get(&id).is_some_and(|c| c.crew.is_some())
    }
    pub fn crew_walks(&mut self, id: EntityId, person: &Pose) {
        if let Some(c) = self.crates.get_mut(&id).filter(|c| c.crew.is_some()) {
            c.pose = in_hands(person);
        }
    }
    /// Back where it was, as if nobody had touched it.
    pub fn crew_returns(&mut self, id: EntityId) {
        if let Some((pose, strapped)) = self.crates.get(&id).and_then(|c| c.crew) {
            self.rests(id, pose, strapped);
        }
    }
    /// A crate that stands somewhere or is with the dock crew, and where it is in the books.
    pub fn standing(&self, item: ItemId) -> Option<(Pose, f64)> {
        self.crates.values().find(|c| c.item == item && c.held.is_none() && c.on.is_none()).map(|c| (c.rest().0, c.edge))
    }
    /// The bays of a ship that could take a crate of this size, the lowest of each stack first.
    pub fn bays_left(&self, around: &impl Around, ship: EntityId, edge: f64) -> Vec<DVec3> {
        let frame = FrameId::Interior(ship);
        let used = |at: DVec3| self.crates.values().filter(|c| c.held.is_none() && c.on.is_none()).map(Crate::rest).any(|(p, _)| p.frame == frame && p.pos.distance(at) < 0.4);
        around.hold(ship).map_or(Vec::new(), |h| h.bays.iter().filter(|b| b.size + 1e-6 >= edge && !used(b.pos)).map(|b| b.pos).collect())
    }
    /// The free bay by `near`, in the ship's own axes, or else the first that is free.
    fn berth(&self, around: &impl Around, ship: EntityId, edge: f64, near: DVec3) -> Option<Pose> {
        let hold = around.hold(ship)?;
        let at = |pos| Pose { frame: FrameId::Interior(ship), pos, rot: DQuat::IDENTITY };
        std::iter::once(near).chain(hold.bays.iter().map(|b| b.pos)).find_map(|pos| self.bay(ship, hold, &at(pos), edge))
    }
    /// Where the crew puts a crate down at a site, by `near`.
    pub fn drop_spot(&self, content: &Content, around: &impl Around, site: &str, near: Pose, edge: f64) -> Option<Pose> {
        self.appear(content, Some(site), Some(near), around, edge)
    }

    /// The dock crew straps a crate down in the bay by `near`. It moves in the books and here at once.
    #[allow(clippy::too_many_arguments)]
    pub fn hauled_aboard<S: Storage>(&mut self, jobs: &mut Jobs<S>, around: &impl Around, mut ctx: Ctx, who: AccountId, item: ItemId, ship: EntityId, near: DVec3) -> Result<(), JobError> {
        let (id, c) = self.crates.iter().find(|(_, c)| c.item == item).map(|(id, c)| (*id, c)).ok_or(Refusal::Gone)?;
        let pose = self.berth(around, ship, c.edge, near).ok_or(Refusal::NoSpace)?;
        let (hull, now) = (around.ship_item(ship).ok_or(Refusal::Gone)?, ctx.now);
        ctx.records.push(record(item, &pose, true, None, around));
        jobs.haul(ctx, who, item, Some((hull, usize::MAX)), "")?;
        self.rests(id, pose, true);
        self.stowed(jobs, who, id, now)
    }
    /// The dock crew puts a crate down at a site, or hands it over there.
    #[allow(clippy::too_many_arguments)]
    pub fn hauled_out<S: Storage>(&mut self, jobs: &mut Jobs<S>, around: &impl Around, mut ctx: Ctx, who: AccountId, item: ItemId, site: &str, near: Pose) -> Result<(), JobError> {
        let (id, c) = self.crates.iter().find(|(_, c)| c.item == item).map(|(id, c)| (*id, c)).ok_or(Refusal::Gone)?;
        let pose = self.drop_spot(jobs.content(), around, site, near, c.edge).ok_or(Refusal::NoSpace)?;
        ctx.records.push(record(item, &pose, false, None, around));
        jobs.haul(ctx, who, item, None, site)?;
        self.rests(id, pose, false);
        Ok(())
    }

    // Knocks

    /// Something hit this crate, or it fell, at `speed` metres a second.
    pub fn knock<S: Storage>(&self, jobs: &mut Jobs<S>, id: EntityId, speed: f64) -> Result<(), JobError> {
        let Some(c) = self.crates.get(&id) else { return Ok(()) };
        jobs.knock(c.item, speed).map(drop)
    }
    /// The ship hit something, or landed hard. Straps take most of it. A ship scraping along hits
    /// something every tick: report only the hardest knock each half second. The same for a rover.
    pub fn jolt<S: Storage>(&self, jobs: &mut Jobs<S>, ship: EntityId, speed: f64) -> Result<(), JobError> {
        let aboard = self.crates.values().filter(|c| c.held.is_none() && (c.pose.frame == FrameId::Interior(ship) || c.on.is_some_and(|o| o.0 == ship)));
        let hits: Vec<_> = aboard.map(|c| (c.item, if c.strapped { speed * STRAPPED } else { speed })).collect();
        jobs.knock_all(&hits)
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
                if self.at_site(jobs.content(), &site, &pose, Use::Visit) {
                    jobs.report(Fact::Entered { who, site: &site })?;
                }
            }
        }
        Ok(())
    }

    /// Crates still waiting where their job begins come over to the hangar its leader is in, if they are
    /// not there yet: whoever took the job in the hall had none yet, and no door joins the hangars. Not
    /// while someone of the crew is with them.
    pub fn follow<S: Storage>(&mut self, jobs: &Jobs<S>, around: &impl Around) {
        let waiting: Vec<_> = self.crates.iter().filter(|(_, c)| c.stands()).map(|(id, c)| (*id, c.item, c.pose, c.edge)).collect();
        for (id, item, pose, edge) in waiting {
            let Some(ItemKind::Crate { job: Some(job), .. }) = jobs.item(item).map(|i| &i.kind) else { continue };
            let Some(job) = jobs.job(*job) else { continue };
            if !jobs.content().spots.contains_key(&job.from) {
                continue;
            }
            if jobs.ledger().holder(item).is_none_or(|h| h.place != Held::Site(job.from.clone())) {
                continue;
            }
            let house = |at: &Pose| {
                let at = &around.outside(at);
                let hangar = |b: &Built| b.place.volumes("interior").any(|v| b.local(at).is_some_and(|p| v.holds(p.pos + DVec3::Y * 0.1))) && b.place.point("door_main_1").is_some();
                self.built.iter().position(|b| b.part(jobs.content(), &job.from).is_some() && hangar(b))
            };
            let here = house(&pose);
            let Some(leader) = around.person(job.leader) else { continue };
            let with_it = |who: AccountId| around.person(who).is_some_and(|p| if here.is_some() { house(&p) == here } else { around.apart(&p, &pose) < BESIDE });
            if house(&leader).is_none_or(|h| Some(h) == here) || job.crew.iter().any(|c| with_it(c.who)) {
                continue;
            }
            if let Some(spot) = self.appear(jobs.content(), Some(&job.from), Some(leader), around, edge) {
                self.rests(id, spot, false);
                self.fresh.insert(item);
            }
        }
    }

    /// True if this pose is at the site for this use. Floors are at the very
    /// edge of most areas, hence the margin.
    fn at_site(&self, content: &Content, site: &str, pose: &Pose, what: Use) -> bool {
        self.built.iter().filter_map(|b| Some((b, b.part(content, site)?, b.local(pose)?))).any(|(b, spot, p)| {
            let areas: Vec<&Area> = match (&spot.drop, what) {
                (Some(drop), Use::HandOver) => vec![drop],
                (Some(drop), Use::Wait) => spot.area.iter().chain([drop]).collect(),
                _ => spot.area.iter().collect(),
            };
            areas.into_iter().filter_map(|a| bounds(&b.place, a)).any(|(at, half)| (p.pos - at).abs().cmple(half + 0.1).all())
        })
    }
    fn site_at(&self, content: &Content, pose: &Pose) -> Option<String> {
        // Those with a counter of their own first: the freight lift is inside the hangar's area.
        let mut sites: Vec<_> = content.spots.iter().collect();
        sites.sort_by_key(|(_, s)| s.drop.is_none());
        sites.into_iter().map(|(k, _)| k).find(|k| self.at_site(content, k, pose, Use::HandOver)).cloned()
    }

    // Keeping up with the ledger

    /// Call for every notice from the jobs. Returns what to tell everyone who can see the crate.
    pub fn notice<S: Storage>(&mut self, n: &Notice, jobs: &mut Jobs<S>, around: &impl Around, next_id: &mut u64) -> Result<Option<(EntityId, GameEvent)>, JobError> {
        match n {
            Notice::CrateAppeared { item, .. } | Notice::CrateMoved { item } => self.sync(jobs, around, next_id, *item, None),
            Notice::CrateGone { item } => {
                if let Some(id) = self.id_of(*item) {
                    self.crates.remove(&id);
                }
                self.gone.insert(*item);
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

    /// Gives bodies to crates that came from another server, where their records say.
    pub fn take_in<S: Storage>(&mut self, jobs: &mut Jobs<S>, around: &impl Around, next_id: &mut u64, items: &[ItemId]) -> Result<(), JobError> {
        let rows: HashMap<String, Vec<u8>> = jobs.ledger_mut().records(KIND_CRATE)?.into_iter().collect();
        for item in items {
            self.gone.remove(item);
            let saved = rows.get(&key(*item)).and_then(|b| serde_json::from_slice::<Saved>(b).ok());
            self.sync(jobs, around, next_id, *item, saved.as_ref());
        }
        Ok(())
    }

    /// After a restart nobody is there to hold anything, so carried crates go down where they were
    /// last known to be. Call after the first `reload`. One that fails does not hold up the rest.
    pub fn drop_all<S: Storage>(&mut self, jobs: &mut Jobs<S>, around: &impl Around, now: u64) -> Result<(), JobError> {
        let held: Vec<AccountId> = self.crates.values().filter_map(|c| c.held).collect();
        let mut result = Ok(());
        for who in held {
            result = result.and(self.let_go(jobs, around, Ctx::new(TxId(rand::random()), now), who));
        }
        result
    }

    /// Where carried and newly appeared crates are now, and saved places nobody needs. Save these with
    /// the ships.
    pub fn records(&mut self, around: &impl Around) -> Vec<RecordChange> {
        let (gone, fresh) = (std::mem::take(&mut self.gone), std::mem::take(&mut self.fresh));
        let live: BTreeSet<ItemId> = self.crates.values().map(|c| c.item).collect();
        let mut out: Vec<_> = gone.difference(&live).map(|i| RecordChange::delete(KIND_CRATE, key(*i))).collect();
        out.extend(self.crates.values().filter_map(|c| match c.held {
            Some(who) => around.person(who).filter(|p| p.frame != FrameId::System).map(|p| record(c.item, &p, false, None, around)),
            None => fresh.contains(&c.item).then(|| record(c.item, &c.pose, c.strapped, c.on.map(|o| o.1), around)),
        }));
        out
    }

    /// Gives one crate the body it should have, or none.
    fn sync<S: Storage>(&mut self, jobs: &Jobs<S>, around: &impl Around, next_id: &mut u64, item: ItemId, saved: Option<&Saved>) {
        let Some(ItemKind::Crate { good, job }) = jobs.item(item).map(|i| &i.kind) else { return };
        let old = self.id_of(item);
        let edge = jobs.content().crate_edge(good);
        let known = saved.and_then(|s| Some((restore(s, around)?, s.strapped)));
        let known = known.or_else(|| self.due.remove(&item).map(|p| (p, false)));
        let known = known.or_else(|| old.map(|id| self.crates[&id].rest()));
        let leader = job.and_then(|j| jobs.job(j)).map(|j| j.leader);
        // Bought goods have no job, so they come out near whoever owns them.
        let owner = jobs.ledger().holder(item).map(|h| h.owner);
        let near = leader.or(owner).and_then(|who| around.person(who));
        let place = jobs.ledger().holder(item).map(|h| h.place.clone());
        let mut on = None;
        let body = match place {
            Some(Held::Hands(who)) => {
                let pose = known.map(|k| k.0).or_else(|| self.appear(jobs.content(), None, near, around, edge));
                pose.map(|p| (p, false, Some(who)))
            }
            Some(Held::Ship(rover)) if around.bed(rover).is_some() => around.bed(rover).map(|(id, pose)| {
                on = Some((id, rover));
                (pose, true, None)
            }),
            Some(Held::Ship(ship)) => around.ship(ship).and_then(|ship| {
                let frame = FrameId::Interior(ship);
                let free = || {
                    let hold = around.hold(ship)?;
                    let Some(first) = hold.bays.first() else {
                        // No place meant for it: on the floor of the largest room that has space.
                        let mut rooms: Vec<_> = hold.rooms.iter().collect();
                        let wide = |r: &Room| (r.max.x - r.min.x) * (r.max.z - r.min.z);
                        rooms.sort_by(|a, b| wide(b).total_cmp(&wide(a)));
                        let floor = |r: &&Room| Pose { frame, pos: ((r.min + r.max) / 2.0).with_y(r.min.y + 0.05), rot: DQuat::IDENTITY };
                        return rooms.iter().find_map(|r| self.free_spot(around, &floor(r), edge, |_| true)).map(|p| (p, false));
                    };
                    let first = Pose { frame, pos: first.pos, rot: DQuat::IDENTITY };
                    Some((hold.bays.iter().find_map(|b| self.bay(ship, hold, &Pose { pos: b.pos, ..first }, edge)).unwrap_or(first), true))
                };
                known.filter(|k| k.0.frame == frame).or_else(free).map(|(p, s)| (p, s, None))
            }),
            Some(Held::Site(site)) => {
                let right = |k: &(Pose, bool)| self.at_site(jobs.content(), &site, &k.0, Use::Wait);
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
                self.gone.remove(&item);
                if known.is_none_or(|k| k.0 != pose) || saved.is_none() {
                    self.fresh.insert(item);
                }
                let id = old.unwrap_or_else(|| {
                    *next_id += 1;
                    EntityId(*next_id - 1)
                });
                self.crates.insert(id, Crate { item, good: good.clone(), pose, strapped, held, on, crew: None, edge });
            }
            None => drop(old.and_then(|id| self.crates.remove(&id))),
        }
    }

    // Room

    /// A free spot on the floor of the site nearest to `near`. `None` for sites that nobody has placed yet.
    /// Without a site, or for one that is not built, the first site that is.
    fn appear(&self, content: &Content, site: Option<&str>, near: Option<Pose>, around: &impl Around, edge: f64) -> Option<Pose> {
        let built = |s: &str| !content.spots.contains_key(s) || self.built.iter().any(|b| b.part(content, s).is_some());
        let site = site.filter(|s| built(s));
        let of = match site {
            Some(s) => content.spots.contains_key(s).then_some(s)?,
            // The towns first, whatever the outposts are called.
            None => content.spots.keys().filter(|s| built(s)).min_by_key(|k| k.ends_with(".pad") && tl_jobs::outposts::named(k.trim_end_matches(".pad")).is_some())?,
        };
        let far = |b: &&Built| near.map_or(0.0, |n| around.apart(&n, &b.origin));
        let all = self.built.iter().filter_map(|b| Some((b, b.part(content, of)?)));
        let (b, spot) = all.min_by(|a, b| far(&a.0).total_cmp(&far(&b.0)))?;
        let mid = DVec3::from(spot.crates);
        let step = edge + 0.1;
        let at = |x: i32, y: i32, z: i32| {
            let pos = mid + DVec3::new(f64::from(x) * step, f64::from(y) * (edge + 0.01), f64::from(z) * step);
            Pose { frame: b.origin.frame, pos, rot: DQuat::IDENTITY }.out_of(&b.origin)
        };
        // Middle first, then outwards, then on top.
        let ring = [0, 1, -1, 2, -2, 3, -3, 4, -4];
        let around_it = self.solids(&at(0, 0, 0), step * 8.0);
        let spots = (0..3).flat_map(|y| ring.into_iter().flat_map(move |z| ring.into_iter().map(move |x| (x, y, z))));
        let mut poses = spots.map(|(x, y, z)| at(x, y, z));
        let clear = |p: &Pose| around_it.iter().all(|b| gap(b, middle(p, edge)) > edge * 0.45);
        let free = poses.find(|p| clear(p) && !b.on_lift(p) && site.is_none_or(|s| self.at_site(content, s, p, Use::Wait)));
        Some(free.unwrap_or_else(|| at(0, 0, 0)))
    }

    /// Solid things that could touch a crate at this pose.
    fn solids(&self, pose: &Pose, reach: f64) -> Vec<Block> {
        self.solids_round(pose, reach, None)
    }
    fn solids_round(&self, pose: &Pose, reach: f64, but: Option<EntityId>) -> Vec<Block> {
        let near = |b: &Block| b.at.distance(pose.pos) < reach + b.half.length();
        // Doors and lifts move, so they cannot hold anything up or keep anything out.
        let walls = self.built.iter().filter(|b| b.origin.frame == pose.frame).flat_map(|b| &b.walls).filter(|b| near(b)).cloned();
        let crates = self.crates.iter().filter(|(id, c)| Some(**id) != but && c.stands() && c.pose.frame == pose.frame).map(|(_, c)| c.block());
        walls.chain(crates.filter(near)).collect()
    }
    /// What keeps an arm from getting through: walls and shut doors, but not crates.
    fn walls(&self, around: &impl Around, pose: &Pose, reach: f64) -> Vec<Block> {
        let near = |b: &Block| b.at.distance(pose.pos) < reach + b.half.length();
        if let FrameId::Interior(ship) = pose.frame {
            return around.hold(ship).map(|h| h.blocks().filter(near).collect()).unwrap_or_default();
        }
        let mut out = Vec::new();
        for b in self.built.iter().filter(|b| b.origin.frame == pose.frame) {
            out.extend(b.walls.iter().filter(|w| near(w)).cloned());
            for c in &b.place.colliders {
                let Some(p) = c.point.as_ref().and_then(|n| b.place.point(n)) else { continue };
                if let Some(open) = around.open(&b.place.name, &b.origin, &p.name) {
                    out.extend([b.out(&p.moved(c, open))].into_iter().filter(near));
                }
            }
        }
        out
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
        lowered(self.solids(pose, DROP + edge * 2.0), pose, edge)
    }
    /// Where a crate let go of here, in a body's frame, comes to rest. `None` if that is too far down.
    fn landed(&self, around: &impl Around, pose: &Pose, edge: f64) -> Option<Pose> {
        let near = self.settled(pose, edge);
        let high = around.over_ground(pose);
        if near.pos != pose.pos || high < 0.5 {
            return Some(near);
        }
        // Someone who floats may hold it any way up, but it falls straight down.
        // On a station down is the deck's, not towards its middle.
        let pose = if high.is_finite() { level(pose, pose.pos.normalize_or(pose.up())) } else { *pose };
        let down = falls(&self.solids(&pose, FALL + edge * 2.0), &pose, edge, FALL).map_or(high, |d| d.min(high));
        (down <= FALL).then(|| Pose { pos: pose.pos - pose.up() * down, ..pose })
    }

    /// The nearest place to stand a crate on the floor by `near`, there itself if it is free.
    fn free_spot(&self, around: &impl Around, near: &Pose, edge: f64, ok: impl Fn(&Pose) -> bool) -> Option<Pose> {
        let hold = if let FrameId::Interior(ship) = near.frame { Some(around.hold(ship)?) } else { None };
        let ring = (1..=12).flat_map(|far| (0..12).map(move |turn| (f64::from(far) * 0.5, f64::from(turn) * std::f64::consts::FRAC_PI_6)));
        std::iter::once((0.0, 0.0)).chain(ring).find_map(|(far, turn)| {
            let pose = Pose { pos: near.pos + near.rot * (DQuat::from_rotation_y(turn) * DVec3::NEG_Z * far), ..*near };
            let pose = match hold {
                Some(hold) => self.on_deck(hold, &pose, edge)?,
                None => Some(self.settled(&pose, edge)).filter(|p| self.fits(p, edge))?,
            };
            ok(&pose).then_some(pose)
        })
    }

    /// Moves crates from under the feet of a ship that is coming down. `feet` are in `frame`.
    pub fn make_way(&mut self, around: &impl Around, frame: FrameId, up: DVec3, feet: &[DVec3]) {
        // The way a foot still has to go in the next moments, and its own width.
        let under = |b: &Block| feet.iter().any(|f| [0.0, 0.5, 1.0, 1.5, 2.0].iter().any(|down| gap(b, *f - up * *down) < FOOT));
        let hit: Vec<_> = self.crates.iter().filter(|(_, c)| c.stands() && !c.strapped && c.pose.frame == frame && under(&c.block())).map(|(id, c)| (*id, c.item, c.pose, c.edge)).collect();
        for (id, item, pose, edge) in hit {
            if let Some(spot) = self.free_spot(around, &pose, edge, |p| !under(&crate_block(p, edge))) {
                self.rests(id, spot, false);
                self.fresh.insert(item);
            }
        }
    }

    /// The free bay nearest to where a crate was asked to go. Crates stack from the floor up.
    fn bay(&self, ship: EntityId, hold: &Hold, asked: &Pose, edge: f64) -> Option<Pose> {
        let frame = FrameId::Interior(ship);
        let taken = |at: DVec3| self.crates.values().find(|c| c.stands() && c.pose.frame == frame && c.pose.pos.distance(at) < 0.5);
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
            let used = self.crates.values().any(|c| c.stands() && c.pose.frame == frame && gap(&c.block(), pos + DVec3::Y * edge * 0.5) < edge * 0.45);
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
        let mut solids = self.solids(pose, DROP + edge * 2.0);
        solids.extend(hold.blocks());
        let mut pose = lowered(solids, pose, edge);
        // The cargo bays are sunk a little into the floor.
        pose.pos.y = pose.pos.y.max(room.min.y - 0.25);
        let clear = hold.blocks().all(|b| gap(&b, middle(&pose, edge)) > edge * 0.4);
        (clear && self.fits(&pose, edge)).then_some(pose)
    }
}

fn lowered(solids: Vec<Block>, pose: &Pose, edge: f64) -> Pose {
    Pose { pos: pose.pos - pose.up() * falls(&solids, pose, edge, DROP).unwrap_or(0.0), ..*pose }
}
/// How far down something would hold it up. `None` if that is further than it looks.
fn falls(solids: &[Block], pose: &Pose, edge: f64, far: f64) -> Option<f64> {
    let up = pose.up();
    let mid = middle(pose, edge);
    let lands = |down: f64| {
        let at = mid - up * down;
        solids.iter().any(|b| match b.nearest(at) {
            Nearest::Outside(p) => p.distance(at) < edge * 0.5 && (at - p).dot(up) > edge * 0.4,
            Nearest::Inside { .. } => true,
        })
    };
    let steps = (far / 0.02) as u32;
    (0..steps).map(|i| f64::from(i) * 0.02).find(|d| lands(*d))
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

fn record(item: ItemId, pose: &Pose, strapped: bool, rover: Option<ItemId>, around: &impl Around) -> RecordChange {
    let ship = || if let FrameId::Interior(ship) = pose.frame { around.ship_item(ship) } else { None };
    let aboard = rover.or_else(ship);
    let saved = Saved { pose: *pose, aboard, strapped };
    RecordChange::put(KIND_CRATE, key(item), serde_json::to_vec(&saved).expect("finite numbers"))
}

fn restore(s: &Saved, around: &impl Around) -> Option<Pose> {
    let sound = s.pose.pos.is_finite() && s.pose.rot.is_finite() && s.pose.rot.length_squared() > 0.5;
    let frame = match (s.aboard, s.pose.frame) {
        (Some(rover), _) if around.bed(rover).is_some() => return around.bed(rover).map(|b| b.1),
        (Some(ship), _) => FrameId::Interior(around.ship(ship)?),
        (None, FrameId::Interior(_)) => return None,
        (None, f) => Some(f).filter(|f| around.is_there(*f))?,
    };
    sound.then(|| Pose { frame, pos: s.pose.pos, rot: s.pose.rot.normalize() })
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Ten ships once had crates drawn, and solid, where the real ones go, and nobody could reach those places.
    #[test]
    fn nothing_solid_stands_where_a_crate_goes() {
        let ships = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../client/assets/ships");
        let mut bays = 0;
        for model in std::fs::read_dir(ships).unwrap().map(|d| d.unwrap()) {
            let name = model.file_name().into_string().unwrap();
            let Ok(text) = std::fs::read_to_string(model.path().join(format!("{name}.json"))) else { continue };
            let Ok(hold) = Hold::from_json(&text) else { continue };
            for b in &hold.bays {
                bays += 1;
                let middle = b.pos + DVec3::Y * (b.size / 2.0);
                assert!(hold.blocks().all(|w| gap(&w, middle) > 0.0), "{name}: {b:?}");
            }
        }
        assert!(bays > 300, "only {bays} places looked at");
    }

    /// Hangars of one kind stand at eight ports. What was for a hangar at Corrin could be handed over in any of them.
    #[test]
    fn a_hangar_counts_only_for_its_own_port() {
        tl_world::set_outposts(true);
        let content = Content::load(&std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")).unwrap();
        let places: Vec<_> = tl_sim::scene().iter().map(|b| (b.place.clone(), b.pose)).collect();
        let work = Work::new(&content, places).unwrap();
        let mut seen = 0;
        for b in tl_sim::scene().iter().filter(|b| b.bay.is_some()) {
            let port = crate::stations::port_at(b.pose.frame).unwrap();
            let pad = b.place.spawns.iter().find(|s| s.name.starts_with("pad_") || s.name == "ship_tern").unwrap();
            let on = b.out(pad.at + DVec3::Y * 0.2, pad.rot());
            for (key, site) in content.sites.iter().filter(|(k, _)| k.ends_with(".hangar") || k.ends_with(".pad") || k.ends_with(".hall")) {
                // What is bought at an outpost waits outside, beside its pad, and never in a hangar.
                let outside = key.strip_suffix(".pad").is_some_and(|k| tl_jobs::outposts::named(k).is_some());
                assert_eq!(work.at_site(&content, key, &on, Use::HandOver), site.station == port && !outside, "{} of {port} for {key}", b.name);
                seen += 1;
            }
        }
        assert!(seen > 500, "{seen}");
        // And every port's dock hands have a clear place to put things.
        for (_, key, site) in crate::stations::PORTS {
            assert_eq!(content.sites[site].station, key);
            let s = &content.spots[site];
            let b = tl_sim::scene().iter().find(|b| b.place.name == s.place).unwrap();
            let at = b.out(DVec3::from(s.crates) + DVec3::Y * 0.05, DQuat::IDENTITY);
            assert!(work.at_site(&content, site, &at, Use::HandOver), "{site}");
            assert!(work.solids(&at, 1.0).iter().all(|w| gap(w, at.pos + at.up() * 0.5) > 0.4), "{site}: something stands there");
        }
    }
}
