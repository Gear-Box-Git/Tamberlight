//! Who sees what. Everything that players could see is listed once a tick with [`Sight::add`].
//! From that list alone, [`Sight::look`] decides what each player may know of, and
//! [`Sight::pick`] what goes in their next snapshot. Whatever `look` leaves out is never sent.
//!
//! Positions and encoded states are worked out once for everybody, so the cost of one more
//! player is comparing distances and copying bytes.

use crate::{game::copies::{parted, Copy}, walls::{Spots, Walls}};
use glam::{DQuat, DVec3};
use std::{collections::BTreeMap, sync::OnceLock};
use tl_core::{msg::EntityState, person::PersonVisible, ship::ShipVisible, EntityId, FrameId, Pose, Tick};
use tl_net::PackedEntity;
use tl_sim::AllDoors;
use tl_world::{Environment, World};

use crate::wicks::SEE_EMBER;

/// Metres at which each kind of thing is first sent to a player.
const SEE_PLACE: f64 = 30_000.0;
const SEE_SHIP: f64 = 100_000.0;
const SEE_PERSON: f64 = 500.0;
const SEE_ROVER: f64 = 2_000.0;
/// The same for a ship when it or whoever looks is in the worst of a storm, which hides it from eyes and scanners. Well
/// past the last of it that can be seen there.
const SEE_IN_STORM: f64 = 6_000.0;
const SEE_FARTHEST: f64 = if SEE_SHIP > SEE_EMBER { SEE_SHIP } else { SEE_EMBER };
/// The pilot shows through the windscreen this far away, metres.
const GLASS: f64 = 200.0;
/// Whoever and whatever else is in a ship shows this far away, and only while a way in is open.
const DOORWAY: f64 = 60.0;
/// A little further to lose sight than to gain it, so nothing flickers at the edge.
const LINGER: f64 = 1.1;
/// Each player looks round once in this many ticks.
pub const LOOK: u64 = 5;
/// Within this, walls are not asked: footsteps would give anyone away.
const BESIDE: f64 = 4.0;
/// How much of a moon's radius surely blocks the view, whatever its canyons.
const SOLID: f64 = 0.99;

/// Within these, ships and crates are sent in every snapshot.
const CLOSE: f64 = 3_000.0;
const ROOM: f64 = 15.0;
/// Further away things move slowly across the view: once in this many snapshots.
const TURNS: u64 = 8;
/// Among more than `FEW` things, what has not stirred for `SETTLED` ticks goes in one snapshot of
/// `RESTS` until it does. Clients take something for lost after four.
const FEW: usize = 20;
const SETTLED: u8 = 8;
const RESTS: u64 = 3;
/// The nearest this many are never thinned out,
pub const DETAIL: usize = 50;
/// and everything past them shares about this many places in each snapshot.
const SHARE: usize = 30;

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub enum Kind {
    /// In the order they must be sent, since people and crates stand in places and ships.
    Place,
    Ship {
        /// A door or ramp to the outside is not shut.
        open: bool,
    },
    Person {
        /// In a seat behind a windscreen.
        at_glass: bool,
    },
    Crate,
    /// The glow left by a ship that crossed.
    Ember,
    Animal {
        /// Metres at which it is first sent: a giant is news from further off than a crab.
        reach: u16,
    },
    Rover,
}

impl Kind {
    /// Things that stand still are told once, not in every snapshot.
    fn moves(self) -> bool {
        !matches!(self, Self::Place | Self::Ember)
    }
}

struct Thing {
    kind: Kind,
    state: EntityState,
    /// Measured from the star.
    at: DVec3,
    /// The ship it is in, and how far away it can be seen from outside that ship.
    hull: Option<(EntityId, f64)>,
    /// Shown only to these people and whoever is aboard these ships, in order.
    only: Option<Vec<EntityId>>,
    /// The copy of a hall it is in, when it is only there.
    copy: Option<Copy>,
    /// Ticks for which nothing about it has changed, up to `SETTLED`.
    still: u8,
    /// Where it may be seen, if there are buildings about that could hide it.
    /// Worked out when somebody is first near enough to ask.
    spots: OnceLock<Option<Spots>>,
    /// How thick the storm round it is, 0..=1.
    murk: f64,
}

/// Rebuilt every tick. Things are in order of id once [`Sight::finish`] has run.
#[derive(Default)]
pub struct Sight {
    things: Vec<Thing>,
    /// Middle and radius of everything big enough to hide a ship.
    moons: Vec<(DVec3, f64)>,
    walls: Walls,
    /// Where each body in use is, from the star.
    frames: BTreeMap<u16, Pose>,
    tick: Tick,
}

impl Sight {
    /// `state.pose` may be in any frame. Ids must be unique.
    pub fn add(&mut self, kind: Kind, state: EntityState) {
        self.add_in(None, kind, state);
    }

    /// Someone or something that is only in one copy of a hall.
    pub(crate) fn add_in(&mut self, copy: Option<Copy>, kind: Kind, state: EntityState) {
        self.things.push(Thing { kind, state, at: DVec3::INFINITY, hull: None, only: None, copy, still: 0, spots: OnceLock::new(), murk: 0.0 });
    }

    /// Something hidden, such as a ship lying in wait, that only the people and the ships' crews
    /// in `to` have found. They still have to be near enough.
    pub fn add_hidden(&mut self, kind: Kind, state: EntityState, mut to: Vec<EntityId>) {
        to.sort_unstable();
        self.things.push(Thing { kind, state, at: DVec3::INFINITY, hull: None, only: Some(to), copy: None, still: 0, spots: OnceLock::new(), murk: 0.0 });
    }

    /// Call once everything has been added.
    pub fn finish(&mut self, world: &World, doors: &AllDoors, tick: Tick) {
        self.things.sort_unstable_by_key(|t| t.state.id);
        debug_assert!(self.things.windows(2).all(|w| w[0].state.id != w[1].state.id));
        let mut frames: BTreeMap<u16, Pose> = BTreeMap::new();
        let mut outside = |pose: &Pose| match pose.frame {
            FrameId::System => pose.pos,
            FrameId::Body(id) if world.body(id).is_some() => {
                let f = frames.entry(id).or_insert_with(|| world.body_pose(id, tick));
                f.pos + f.rot * pose.pos
            }
            _ => DVec3::INFINITY,
        };
        for i in 0..self.things.len() {
            let t = &self.things[i];
            let pose = t.state.pose;
            let (at, hull) = match pose.frame {
                FrameId::Beside(ship) => (self.find(ship).map_or(DVec3::INFINITY, |s| outside(&pose.out_of(&self.things[s].state.pose))), None),
                FrameId::Interior(ship) => match self.find(ship).map(|s| &self.things[s]) {
                    Some(s) => {
                        let shows = match (t.kind, s.kind) {
                            (Kind::Person { at_glass: true }, _) => GLASS,
                            (_, Kind::Ship { open: true }) => DOORWAY,
                            _ => 0.0,
                        };
                        (outside(&pose.out_of(&s.state.pose)), Some((ship, shows)))
                    }
                    None => (DVec3::INFINITY, None),
                },
                _ => (outside(&pose), None),
            };
            (self.things[i].at, self.things[i].hull) = (at, hull);
            let out = hull.and_then(|(ship, _)| Some(self.things[self.find(ship)?].state.pose)).unwrap_or(pose);
            self.things[i].murk = world.weather_at(&out, tick).dust;
        }
        self.frames = frames;
        self.tick = tick;
        self.walls = Walls::now(world, doors, tick);
        let big = world.bodies().iter().filter(|b| b.gravity.is_some());
        self.moons = big.map(|b| (world.body_pose(b.id, tick).pos, b.radius * SOLID)).collect();
    }

    /// Notes what has not changed since the list before this one. Call after [`Sight::finish`].
    pub fn compare(&mut self, before: &Sight) {
        let mut old = before.things.iter().peekable();
        for t in &mut self.things {
            while old.next_if(|o| o.state.id < t.state.id).is_some() {}
            if let Some(o) = old.next_if(|o| settled(&o.state, &t.state)) {
                t.still = if self.tick == before.tick { o.still } else { (o.still + 1).min(SETTLED) };
            }
        }
    }

    pub(crate) fn find(&self, id: EntityId) -> Option<usize> {
        self.things.binary_search_by_key(&id, |t| t.state.id).ok()
    }

    pub fn state(&self, id: EntityId) -> Option<&EntityState> {
        Some(&self.things[self.find(id)?].state)
    }

    /// Where something is from the star, and the ship it is in.
    pub(crate) fn place(&self, id: EntityId) -> Option<(DVec3, Option<EntityId>)> {
        let t = &self.things[self.find(id)?];
        t.at.is_finite().then_some((t.at, t.hull.map(|(ship, _)| ship)))
    }

    /// A direction in a thing's own axes, as seen from the star. `None` inside a ship.
    pub(crate) fn turned(&self, id: EntityId, way: DVec3) -> Option<DVec3> {
        let pose = self.state(id)?.pose;
        match pose.frame {
            FrameId::System => Some(pose.rot * way),
            FrameId::Body(b) => Some(self.frames.get(&b)?.rot * (pose.rot * way)),
            _ => None,
        }
    }

    /// A direction in the frame a thing is in, as seen from the star.
    pub(crate) fn unframed(&self, id: EntityId, way: DVec3) -> Option<DVec3> {
        match self.state(id)?.pose.frame {
            FrameId::System => Some(way),
            FrameId::Body(b) => Some(self.frames.get(&b)?.rot * way),
            FrameId::Interior(ship) | FrameId::Beside(ship) => self.turned(ship, way),
        }
    }

    /// How far off the last ship is that `viewer` sees in full detail, metres.
    pub fn detail(&self, viewer: EntityId, known: &[EntityId]) -> f64 {
        let Some(me) = self.find(viewer).map(|i| self.things[i].at) else { return 0.0 };
        let ship = |id: &EntityId| self.find(*id).map(|i| &self.things[i]).filter(|t| matches!(t.kind, Kind::Ship { .. }));
        let mut far: Vec<_> = known.iter().filter_map(ship).map(|t| t.at.distance_squared(me)).collect();
        if far.len() <= DETAIL {
            return f64::INFINITY;
        }
        far.select_nth_unstable_by(DETAIL - 1, f64::total_cmp).1.sqrt()
    }

    /// Metres between two things, or `None` if either is nowhere.
    pub fn apart(&self, a: EntityId, b: EntityId) -> Option<f64> {
        let far = self.things[self.find(a)?].at.distance(self.things[self.find(b)?].at);
        far.is_finite().then_some(far)
    }

    /// Everything `viewer` may know of, in order of id. `known` is the answer they had last time.
    pub fn look(&self, viewer: EntityId, known: &[EntityId]) -> Vec<EntityId> {
        let Some(me) = self.find(viewer).map(|i| &self.things[i]) else { return Vec::new() };
        let eyes = self.walls.viewer(me.at, over_ground(&self.frames, &me.state), me.hull.is_some());
        // A moon further off than anything can be seen hides nothing.
        let moons: Vec<_> = self.moons.iter().copied().filter(|m| m.0.distance_squared(me.at) < (SEE_FARTHEST * LINGER + m.1).powi(2)).collect();
        let mut known = known.iter().copied().peekable();
        let mut out = Vec::new();
        for t in &self.things {
            let id = t.state.id;
            while known.next_if(|k| *k < id).is_some() {}
            let slack = if known.peek() == Some(&id) { LINGER } else { 1.0 };
            // Whoever is in view is checked for having gone behind something about twice a second.
            // Whoever is not is checked every time, so that they appear at once.
            let trust = slack > 1.0 && !(id.0 + viewer.0 + self.tick.0 / LOOK).is_multiple_of(3);
            if self.may_see(me, t, slack, &moons) && (trust || !self.behind_walls(me, eyes.as_ref(), t)) {
                out.push(id);
            }
        }
        out
    }

    fn behind_walls(&self, me: &Thing, eyes: Option<&Spots>, t: &Thing) -> bool {
        let Some(eyes) = eyes else { return false };
        if t.at.distance_squared(me.at) <= BESIDE * BESIDE {
            return false;
        }
        let spots = t.spots.get_or_init(|| {
            let vel = || over_ground(&self.frames, &t.state);
            match t.kind {
                _ if t.hull.is_some() || !t.at.is_finite() => None,
                Kind::Person { .. } => self.walls.standing(t.at, vel()),
                Kind::Crate => self.walls.lying(t.at, vel()),
                _ => None,
            }
        });
        spots.as_ref().is_some_and(|spots| self.walls.hide(eyes, spots))
    }

    fn may_see(&self, me: &Thing, t: &Thing, slack: f64, moons: &[(DVec3, f64)]) -> bool {
        let id = t.state.id;
        let mine = me.hull.map(|(ship, _)| ship);
        if id == me.state.id || mine == Some(id) || (mine.is_some() && mine == t.hull.map(|(ship, _)| ship)) {
            return true;
        }
        if parted(me.copy, t.copy) || t.hull.is_some_and(|(_, shows)| shows == 0.0) {
            return false;
        }
        // Whatever is aboard a hidden ship is as hidden as the ship.
        let ship = t.hull.and_then(|(ship, _)| Some(&self.things[self.find(ship)?]));
        for only in [t, ship.unwrap_or(t)].into_iter().filter_map(|t| t.only.as_ref()) {
            let found = |id: &EntityId| only.binary_search(id).is_ok();
            if !found(&me.state.id) && !mine.as_ref().is_some_and(found) {
                return false;
            }
        }
        let reach = match t.kind {
            Kind::Place => SEE_PLACE,
            Kind::Ship { .. } => SEE_SHIP + (SEE_IN_STORM - SEE_SHIP) * me.murk.max(t.murk),
            Kind::Ember => SEE_EMBER,
            Kind::Person { .. } | Kind::Crate => SEE_PERSON,
            Kind::Rover => SEE_ROVER,
            Kind::Animal { reach } => reach.into(),
        };
        let reach = t.hull.map_or(reach, |(_, shows)| reach.min(shows)) * slack;
        // Written so that a place nobody can work out counts as out of sight.
        let near = t.at.distance_squared(me.at) < reach * reach;
        near && (reach <= SEE_PERSON * LINGER || !moons.iter().any(|m| blocks(*m, me.at, t.at)))
    }

    /// Encodes everything that moves, once, for [`Sight::pick`] to choose from.
    pub fn encode(&self) -> Vec<Option<PackedEntity>> {
        self.things.iter().map(|t| t.kind.moves().then(|| PackedEntity::new(&t.state))).collect()
    }

    /// Which of the things in `known` go in this player's snapshot, as positions in the list, which
    /// is also the order of [`Sight::encode`]. Nearest first, so that they share a packet.
    pub fn pick(&self, viewer: EntityId, known: &[EntityId], tick: Tick) -> Vec<usize> {
        let Some(me) = self.find(viewer).map(|i| &self.things[i]) else { return Vec::new() };
        let mut near = Vec::with_capacity(known.len());
        let mut i = 0;
        for id in known {
            while self.things.get(i).is_some_and(|t| t.state.id < *id) {
                i += 1;
            }
            match self.things.get(i) {
                Some(t) if t.state.id == *id && t.kind.moves() => near.push((t.at.distance_squared(me.at), i)),
                _ => {}
            }
        }
        let order = |a: &(f64, usize), b: &(f64, usize)| a.0.total_cmp(&b.0);
        let many = near.len() > FEW;
        let crowd = near.len().saturating_sub(DETAIL);
        if crowd > 0 {
            near.select_nth_unstable_by(DETAIL, order);
        }
        let every = crowd.div_ceil(SHARE).max(1) as u64;
        let turn = |i: usize, n: u64| (self.things[i].state.id.0 + tick.0 / 2).is_multiple_of(n);
        let mut out: Vec<_> = near
            .into_iter()
            .enumerate()
            .filter(|(place, (far, i))| {
                let calm = match self.things[*i].kind {
                    Kind::Ship { .. } => *far >= CLOSE * CLOSE,
                    Kind::Crate => *far >= ROOM * ROOM,
                    // Small in the view by then, and slow.
                    Kind::Animal { reach } => *far >= (f64::from(reach) * 0.4).powi(2),
                    _ => false,
                };
                let calm = match self.things[*i].still {
                    _ if calm => TURNS,
                    SETTLED if many => RESTS,
                    _ => 1,
                };
                turn(*i, if *place < DETAIL { calm } else { calm.max(every) })
            })
            .map(|(_, t)| t)
            .collect();
        out.sort_unstable_by(order);
        out.into_iter().map(|(_, i)| i).collect()
    }

    pub fn states<'a>(&'a self, picked: &'a [usize]) -> impl Iterator<Item = &'a EntityState> + 'a {
        picked.iter().map(|i| &self.things[*i].state)
    }

    /// Sorts new arrivals so that whatever others stand in comes first.
    pub fn in_order(&self, ids: &mut [EntityId]) {
        ids.sort_by_key(|id| self.find(*id).map(|i| self.things[i].kind));
    }
}

/// How fast something goes across the body it is measured from, in the star's axes.
/// Whether so little changed in a tick that nobody would notice it missing from a snapshot or two.
fn settled(a: &EntityState, b: &EntityState) -> bool {
    let near = |a: f32, b: f32, by: f32| (a - b).abs() < by;
    a.id == b.id
        && a.pose.frame == b.pose.frame
        && a.pose.pos.distance_squared(b.pose.pos) < 1e-6
        && a.pose.rot.dot(b.pose.rot).abs() > 1.0 - 1e-9
        && a.vel.linear.distance_squared(b.vel.linear) < 1e-4
        && a.vel.angular.distance_squared(b.vel.angular) < 1e-6
        && match (&a.ship, &b.ship) {
            (Some(a), Some(b)) => {
                // Cooling down after a landing takes minutes.
                let cooled = ShipVisible { skin_temp: b.skin_temp, ..*a };
                near(a.skin_temp, b.skin_temp, 1.0) && cooled == *b
            }
            (a, b) => a.is_none() && b.is_none(),
        }
        && match (&a.person, &b.person) {
            (Some(a), Some(b)) => {
                let turned = PersonVisible { look_yaw: b.look_yaw, look_pitch: b.look_pitch, ..*a };
                near(a.look_yaw, b.look_yaw, 1e-3) && near(a.look_pitch, b.look_pitch, 1e-3) && turned == *b
            }
            (a, b) => a.is_none() && b.is_none(),
        }
}

fn over_ground(frames: &BTreeMap<u16, Pose>, s: &EntityState) -> DVec3 {
    match s.pose.frame {
        FrameId::Body(b) => frames.get(&b).map_or(DVec3::ZERO, |f| f.rot * s.vel.linear),
        _ => DVec3::ZERO,
    }
}

/// Whether a ball hides two points from each other.
fn blocks((middle, radius): (DVec3, f64), a: DVec3, b: DVec3) -> bool {
    let (way, to) = (b - a, middle - a);
    let k = (to.dot(way) / way.length_squared().max(1e-9)).clamp(0.0, 1.0);
    // Someone inside the ball is in a deep hole or a cave: say nothing about them.
    (to - way * k).length_squared() < radius * radius
        && to.length_squared() > radius * radius
        && b.distance_squared(middle) > radius * radius
}

/// A thing that stands still.
pub fn still(id: EntityId, pose: Pose) -> EntityState {
    EntityState { id, pose: Pose { rot: if pose.rot.is_finite() { pose.rot } else { DQuat::IDENTITY }, ..pose }, vel: Default::default(), ship: None, person: None }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tl_world::body;

    const ME: EntityId = EntityId(1);

    fn at(id: u64, frame: FrameId, x: f64) -> EntityState {
        still(EntityId(id), Pose { frame, pos: DVec3::X * x, rot: DQuat::IDENTITY })
    }
    /// Me at the middle of Corrin, with these round me.
    fn sight(things: impl IntoIterator<Item = (Kind, EntityState)>) -> Sight {
        let mut s = Sight::default();
        s.add(PERSON, at(1, CORRIN, 0.0));
        things.into_iter().for_each(|(k, t)| s.add(k, t));
        s.finish(&World::tamber(), &AllDoors::default(), Tick(90));
        s
    }
    fn sees(s: &Sight) -> Vec<u64> {
        s.look(ME, &[]).into_iter().map(|id| id.0).collect()
    }

    const CORRIN: FrameId = FrameId::Body(body::CORRIN);
    const PERSON: Kind = Kind::Person { at_glass: false };
    const PILOT: Kind = Kind::Person { at_glass: true };
    const SHUT: Kind = Kind::Ship { open: false };
    const OPEN: Kind = Kind::Ship { open: true };

    #[test]
    fn whoever_is_in_a_shut_ship_is_not_given_away() {
        let ship = |id| FrameId::Interior(EntityId(id));
        let inside = [(PERSON, at(3, ship(2), 1.0)), (PILOT, at(4, ship(2), 0.0)), (Kind::Crate, at(5, ship(2), 2.0))];
        let near = |kind, x| sight([(kind, at(2, CORRIN, x))].into_iter().chain(inside.clone()));
        assert_eq!(sees(&near(SHUT, 30.0)), [1, 2, 4]);
        assert_eq!(sees(&near(OPEN, 30.0)), [1, 2, 3, 4, 5]);
        assert_eq!(sees(&near(OPEN, 100.0)), [1, 2, 4]);
        assert_eq!(sees(&near(OPEN, 300.0)), [1, 2]);
        // Those aboard see each other, and out.
        assert_eq!(near(SHUT, 30.0).look(EntityId(3), &[]).len(), 5);
    }

    #[test]
    fn hidden_ships_show_only_to_those_who_found_them() {
        for (to, seen) in [(vec![], 1), (vec![EntityId(7)], 1), (vec![EntityId(9), ME], 3)] {
            let mut s = Sight::default();
            s.add(PERSON, at(1, CORRIN, 0.0));
            s.add_hidden(SHUT, at(2, CORRIN, 50.0), to);
            s.add(PILOT, at(3, FrameId::Interior(EntityId(2)), 0.0));
            s.finish(&World::tamber(), &AllDoors::default(), Tick(0));
            assert_eq!(sees(&s).len(), seen);
        }
        // Finding it is the crew's, not only the scanner's.
        let mut s = Sight::default();
        s.add(PERSON, at(1, FrameId::Interior(EntityId(4)), 0.0));
        s.add(SHUT, at(4, CORRIN, 0.0));
        s.add_hidden(SHUT, at(2, CORRIN, 50.0), vec![EntityId(4)]);
        s.finish(&World::tamber(), &AllDoors::default(), Tick(0));
        assert_eq!(sees(&s), [1, 2, 4]);
    }

    #[test]
    fn a_moon_hides_what_is_behind_it() {
        let world = World::tamber();
        let r = world.body(body::HALE).unwrap().radius;
        let look = |angle: f64| {
            let mut s = Sight::default();
            let high = r + 200.0;
            let hale = FrameId::Body(body::HALE);
            s.add(PERSON, still(ME, Pose { frame: hale, pos: DVec3::X * high, rot: DQuat::IDENTITY }));
            s.add(SHUT, still(EntityId(2), Pose { frame: hale, pos: DVec3::new(angle.cos(), angle.sin(), 0.0) * high, rot: DQuat::IDENTITY }));
            s.finish(&world, &AllDoors::default(), Tick(0));
            assert!(s.apart(ME, EntityId(2)).unwrap() < SEE_SHIP);
            sees(&s).len() == 2
        };
        assert!(look(20_000.0 / r));
        assert!(!look(95_000.0 / r));
    }

    #[test]
    fn a_ship_in_a_storm_is_told_of_only_close_by() {
        let world = World::tamber();
        let oru = FrameId::Body(body::ORU);
        let (mid, _) = world.storm_tracks(body::ORU, Tick(0))[0];
        let clear = DQuat::from_rotation_y(1.7) * mid;
        // Somebody over `dir`, and a ship so far to one side of them, both two kilometres up.
        let look = |dir: DVec3, off: f64| {
            let here = dir * 202_000.0;
            let there = (here + DVec3::Y.cross(dir).normalize() * off).normalize() * 202_000.0;
            let mut s = Sight::default();
            s.add(PERSON, still(ME, Pose { frame: oru, pos: here, rot: DQuat::IDENTITY }));
            s.add(SHUT, still(EntityId(2), Pose { frame: oru, pos: there, rot: DQuat::IDENTITY }));
            s.finish(&world, &AllDoors::default(), Tick(0));
            sees(&s).len() == 2
        };
        assert!(look(clear, 15_000.0) && look(clear, 3_000.0), "in clear air it is known of from far off");
        assert!(!look(mid, 15_000.0) && look(mid, 3_000.0), "in the storm only when it is near");
        // From outside a ship in the middle of it is as hidden, however clear it is where they stand.
        assert!(!look((mid * 200_000.0 + DVec3::Y.cross(mid).normalize() * 42_000.0).normalize(), -42_000.0));
    }

    #[test]
    fn things_do_not_flicker_at_the_edge() {
        let s = sight([(PERSON, at(2, CORRIN, SEE_PERSON * 1.05))]);
        assert_eq!(sees(&s), [1]);
        assert_eq!(s.look(ME, &[ME, EntityId(2)]).len(), 2);
        // Nowhere is out of sight, even for someone who saw it.
        let lost = sight([(PERSON, at(2, FrameId::Interior(EntityId(77)), 0.0))]);
        assert_eq!(lost.look(ME, &[ME, EntityId(2)]).len(), 1);
    }

    #[test]
    fn a_crowd_is_thinned_but_nobody_is_forgotten() {
        let world = World::tamber();
        let known: Vec<_> = (1..=500).map(EntityId).collect();
        let mut last = vec![0u64; 501];
        let mut most = 0;
        for shot in 1..=64u64 {
            let mut s = Sight::default();
            s.add(PERSON, at(1, CORRIN, 0.0));
            (2..=500).for_each(|i| s.add(SHUT, at(i, CORRIN, i as f64 * 5.0)));
            s.finish(&world, &AllDoors::default(), Tick(shot * 2));
            let picked = s.pick(ME, &known, Tick(shot * 2));
            most = most.max(picked.len());
            let ids: Vec<_> = s.states(&picked).map(|e| e.id.0).collect();
            assert!((1..=DETAIL as u64).all(|i| ids.contains(&i)));
            for id in ids {
                last[id as usize] = shot;
            }
            assert!(shot < 20 || last[1..].iter().all(|l| shot - l < 16), "someone waited over a second");
        }
        assert!(most <= DETAIL + SHARE + 5, "{most} in one snapshot");
    }

    #[test]
    fn what_stands_still_is_sent_less_until_it_stirs() {
        let world = World::tamber();
        let known: Vec<_> = (1..=30).map(EntityId).collect();
        let mut last = Sight::default();
        let mut sent = Vec::new();
        for tick in 1..=80u64 {
            let mut s = Sight::default();
            s.add(PERSON, at(1, CORRIN, 0.0));
            s.add(PERSON, at(2, CORRIN, if tick < 61 { 5.0 } else { 5.0 + tick as f64 * 0.1 }));
            (3..=30).for_each(|i| s.add(PERSON, at(i, CORRIN, i as f64)));
            s.finish(&world, &AllDoors::default(), Tick(tick));
            s.compare(&last);
            if tick % 2 == 0 && s.states(&s.pick(ME, &known, Tick(tick))).any(|e| e.id.0 == 2) {
                sent.push(tick);
            }
            last = s;
        }
        assert!(sent.windows(2).all(|w| w[1] - w[0] <= 6), "{sent:?}");
        assert!(sent.iter().filter(|t| **t <= 60).count() < 16, "{sent:?}");
        assert_eq!(last.pick(ME, &known[..5], Tick(80)).len(), 5, "a few are always sent");
        assert!((62..=80).step_by(2).all(|t| sent.contains(&t)), "{sent:?}");
    }
}
