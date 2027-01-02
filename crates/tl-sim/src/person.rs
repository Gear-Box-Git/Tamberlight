//! People on foot: what is solid near them, what weighs on them, and getting in and out of ships.
//! `tl-foot` moves them.

use crate::{
    air::{can_float, Air},
    cabin::{cabin, Cabin, CabinDoors, WIDE},
    docks::mated,
    frames::frame_for,
    hull::AllDoors,
    place::{Block, Doors},
    rough::{boulders_at, cave_at, rocks_at, Space},
    scene::{indoors, nearby, scene, Built},
    spacewalk::{self, ARMS, HOMING},
    ship::{ground_under, land_under},
};
use glam::{DQuat, DVec3};
use tl_core::{person::Stance, EntityId, FrameId, Pose, Tick, Velocity, TICK_DT};
use tl_foot::{
    sit,
    testworld::{Convex, Gravity, Solid, TestWorld, Water},
    Capsule, Collision, Exit, FootInput, FootState, Hit,
};
use tl_world::{body, Environment, World};

/// A ship people may be in or near, as it is now.
pub struct Aboard<'a> {
    pub id: EntityId,
    pub model: &'a str,
    pub pose: Pose,
    pub vel: Velocity,
    pub doors: &'a CabinDoors,
    /// `None` where it does not matter: every room is then full of it.
    pub air: Option<&'a Air>,
}

impl Aboard<'_> {
    /// Her door that is on a station's port, if she is docked.
    pub fn docked(&self) -> Option<&'static str> {
        mated(self.model, &self.pose).map(|m| m.door)
    }
}

/// Everything round people that matters to walking.
pub struct Around<'a> {
    pub world: &'a World,
    pub doors: &'a AllDoors,
    pub ships: Vec<Aboard<'a>>,
    /// Crates nobody is carrying, and the frame each is in.
    pub crates: Vec<(FrameId, Block)>,
    pub tick: Tick,
}

/// Solid things further away than this cannot be reached in a tick or stepped out on to, metres.
const REACH: f64 = 4.0;
/// Ships whose walls are further away than this are not felt, and buildings further than this give
/// no frame.
const SHIP: f64 = 60.0;
/// No ship reaches further than this from her middle.
const LONGEST: f64 = 400.0;
/// The suit keeps still beside a ship this near, metres.
const BESIDE: f64 = 500.0;
/// Coming this near a ship in space, people are measured from her, until this far away.
const JOIN: f64 = 100.0;
const PART: f64 = 600.0;
/// Turning ships carry along whoever is still beside them out to here, and nobody past there.
const SWING: (f64, f64) = (40.0, 90.0);
/// A faster change of speed than this in a tick is the ship being put somewhere else, m/s.
const YANK: f64 = 30.0;
/// People float where they weigh less than this, m/s².
const WEIGHTLESS: f64 = 0.35;
/// Lower than this over the ground the jets let go, metres.
const HIGH: f64 = 10.0;
const PLACE: f64 = 3_000.0;
/// Ships have powered floors.
const WEIGHT: DVec3 = DVec3::new(0.0, -9.81, 0.0);
/// Someone this deep in something is stuck in it, metres. Feet rest a little way into floors.
const OVERLAP: f64 = 0.1;
/// Lower things than this are stepped over.
const STEP: f64 = 0.42;
/// Past the walls of a ship's rooms by this much, someone is outside.
const OUT: f64 = 0.4;
/// Walls and doorways are no thicker than this.
const SILL: f64 = 1.0;
/// The walls of a cockpit can be this far inside the box of its room, metres.
const EDGE: f64 = 0.5;
/// Someone who has jumped, or stands on something, is no higher than this over the deck.
const DECK: f64 = 2.5;

/// Moves a person on by one tick. They change frame as they walk in and out of ships.
pub fn step_person(s: &mut FootState, input: &FootInput, around: &Around) {
    if s.stance == Stance::Seated {
        // Only the head moves, so nothing round them matters.
        return tl_foot::step(s, input, &TestWorld::new(Gravity::Uniform(WEIGHT)), TICK_DT);
    }
    // A ladder stays where it was taken hold of, so nobody changes frame half way up one.
    if s.climb.is_none() {
        around.settle_frame(s);
    }
    around.feel_the_ship(s, input);
    crate::taxi::carry(s, &around.doors.3, around.tick);
    let Some(mut space) = around.near(s) else { return };
    if s.stance == Stance::Float {
        if input.hold {
            space.boxes.grip = space.nearest(s.centre(), ARMS);
        } else if input.home {
            space.boxes.tow = around.way_home(s);
        }
    }
    let was = s.pos;
    tl_foot::step(s, input, &space, TICK_DT);
    if !matches!(s.frame, FrameId::Interior(_)) && s.climb.is_none() && s.stance != Stance::Float && s.pos.distance_squared(was) < 1e-8 {
        climb_out(s, &space);
    }
}

/// Puts someone on top of a floor that was built through them, with too little room under it to crouch.
/// Never in a ship, where the next deck up may be the hull.
fn climb_out(s: &mut FootState, space: &Space) {
    let up = s.up();
    if space.push_out(s.capsule(), s.centre(), up).length() < OVERLAP {
        return;
    }
    let low = Capsule { height: FootState::CROUCH_HEIGHT, ..s.capsule() };
    let middle = up * (low.height * 0.5);
    let above = (1..=24).map(|k| s.pos + up * (0.125 * f64::from(k)));
    let clear = |at: &DVec3| space.push_out(low, *at + middle, up).length() < 1e-3 && space.ray(*at + middle, up * -(low.height * 0.5 + 0.3)).is_some();
    if let Some(at) = above.into_iter().find(clear) {
        (s.pos, s.height) = (at, low.height);
    }
}

/// Gets someone out of their seat: back to where they sat down from if they came on foot, else to the nearest place they can stand and walk away from: ahead,
/// to a side or behind. Never through a wall, nor where they are shut in, as a pilot's footwell is.
pub fn leave_seat(s: &mut FootState, around: &Around, back: Option<DVec3>) -> bool {
    let Some(space) = around.near(s) else { return false };
    // Whether there is a way on does not depend on which doors happen to be shut.
    let Some(ajar) = around.near_as(s, true, false) else { return false };
    let up = s.up();
    let ship = if let FrameId::Interior(id) = s.frame { around.ship(id).and_then(|a| cabin(a.model)) } else { None };
    // The soles of someone in a high seat are off the floor.
    let deck = ship.and_then(|c| c.deck_under(s.pos)).unwrap_or(s.pos.dot(up));
    // Beside a canopy there may be room on the hull.
    let indoors = |at: DVec3| ship.is_none_or(|c| inside(c, at + up * 0.3, 0.1));
    if let Some(pos) = back {
        let mut stood = *s;
        if tl_foot::get_up_at(&mut stood, &space, &Exit { pos: pos + up * 0.01, yaw: 0.0 }) && stood.pos.distance(pos) < 0.05 {
            *s = stood;
            return true;
        }
    }
    let ways = [0.0, -2.0, 2.0, 4.0, -1.0, 1.0, -3.0, 3.0].map(|q: f64| s.basis * DQuat::from_rotation_y(q * std::f64::consts::FRAC_PI_4) * DVec3::NEG_Z);
    // The same deck if there is any of it, else a step up or down. Higher than that is furniture.
    // Better shut in than stuck in the seat.
    // Somewhere to stand if there is any, even if a spot to crouch is nearer: it may lead nowhere.
    let kinds = [(0.12, true, false), (0.35, true, false), (0.12, true, true), (0.35, true, true), (0.12, false, true), (0.5, false, true)];
    let places = kinds.into_iter().flat_map(|(level, free, low)| [0.6, 0.8, 1.0, 1.2, 1.5, 1.8].map(|far| (level, free, low, far)));
    for (level, free, low, far) in places {
        for way in ways {
            // Over the arms of the seat, then down to the floor, which may be higher or lower here.
            // From in front of the seat too: its back may be let into a slanting wall.
            // Under a low canopy, between the headrest and the roof.
            for (high, ahead) in [(1.2, 0.0), (1.6, 0.0), (1.2, 0.3), (1.5, 0.0)] {
                let chest = s.pos + up * high + s.basis * DVec3::NEG_Z * ahead;
                if space.ray(chest, way * far).is_some() {
                    continue;
                }
                let Some(floor) = space.ray(chest + way * far, up * (-high - 1.1)).filter(|h| h.normal.dot(up) > 0.7 && (h.point.dot(up) - deck).abs() < level) else { continue };
                let mut stood = *s;
                let pos = floor.point + up * 0.01;
                if tl_foot::get_up_at(&mut stood, &space, &Exit { pos, yaw: 0.0 }) && stood.pos.distance(pos) < 0.05 && (low || stood.height >= FootState::STAND_HEIGHT) && indoors(pos) && (!free || open(&ajar, &stood)) {
                    *s = stood;
                    return true;
                }
            }
        }
    }
    false
}

/// Puts someone in a ship, where they would stand after getting up from the first seat with room.
pub fn bring_in(s: &mut FootState, ship: EntityId, around: &Around) -> bool {
    let Some(cabin) = around.ships.iter().find(|a| a.id == ship).and_then(|a| cabin(a.model)) else { return false };
    cabin.seats.iter().any(|seat| {
        let mut up = *s;
        seat_pose(cabin, &seat.name, ship).is_some_and(|pose| {
            sit(&mut up, pose);
            let out = leave_seat(&mut up, around, None);
            if out {
                *s = up;
            }
            out
        })
    })
}

/// Puts someone who floats in the open doorway of a ship on the deck just inside it, or failing that
/// wherever there is room.
pub fn step_in(s: &mut FootState, ship: EntityId, around: &Around) -> bool {
    let Some((a, c)) = around.ships.iter().find(|a| a.id == ship).and_then(|a| Some((a, cabin(a.model)?))) else { return false };
    let at = s.centre();
    let open = c.doors.iter().filter(|d| d.is_outer() && a.doors.open(&d.name) >= WIDE);
    let near = open.filter_map(|d| c.way_out(d)).min_by(|a, b| a.at.distance_squared(at).total_cmp(&b.at.distance_squared(at)));
    let spot = near.and_then(|w| {
        let on = w.at - DVec3 { y: 0.0, ..w.out }.normalize_or_zero() * 1.0;
        Some(DVec3 { y: c.deck_under(on)? + 0.02, ..on })
    });
    if let Some(spot) = spot {
        let mut up = FootState::new(FrameId::Interior(ship), spot, DVec3::Y, 0.0);
        (up.last_input_yaw, up.last_input_pitch, up.carrying) = (s.last_input_yaw, s.last_input_pitch, s.carrying);
        if make_room(&mut up, around) {
            *s = up;
            return true;
        }
    }
    bring_in(s, ship, around)
}

/// Whether someone can be here: clear of everything solid, with room for a step and, if `floor`, with one
/// under their feet.
pub fn room_to_stand(s: &FootState, around: &Around, floor: bool) -> bool {
    let Some(space) = around.near(s) else { return false };
    let drop = -s.up() * (s.height / 2.0 + 0.3);
    space.push_out(s.capsule(), s.centre(), s.up()).length() < OVERLAP
        && (!floor || space.ray(s.centre(), drop).is_some_and(|h| h.normal.dot(s.up()) > 0.7))
        && open(&space, s)
}

/// Moves someone who is inside something solid, or shut in with no room for a step, to the nearest
/// clear floor. For places that were rebuilt while they were away. False if there is none near.
pub fn make_room(s: &mut FootState, around: &Around) -> bool {
    if room_to_stand(s, around, false) {
        return true;
    }
    let weight = around.near(s).is_some_and(|n| n.surroundings(s.centre()).gravity.length() > 0.1);
    for far in (1..=24).map(|i| f64::from(i) * 0.25) {
        for turn in 0..12 {
            for up in [0.05, 0.5, -0.4, 1.0] {
                let way = s.basis * DQuat::from_rotation_y(f64::from(turn) * std::f64::consts::FRAC_PI_6) * DVec3::NEG_Z;
                let mut there = *s;
                there.pos += way * far + s.up() * up;
                if room_to_stand(&there, around, weight) {
                    *s = there;
                    return true;
                }
            }
        }
    }
    false
}

/// The first solid thing a ball meets on its way, as people would. A radius of 0 is a line. Only for
/// short ways: things more than a few metres off are not looked at.
pub fn first_hit(around: &Around, from: &Pose, delta: DVec3, radius: f64) -> Option<Hit> {
    let space = around.near(&FootState::new(from.frame, from.pos, from.up(), 0.0))?;
    if radius > 0.0 {
        space.sweep(Capsule { radius, height: radius * 2.0 }, from.pos, from.up(), delta)
    } else {
        space.ray(from.pos, delta)
    }
}

/// Whether someone could walk a metre from here in some direction. Tried by walking, as a low
/// cushion or the side of a seat may stop feet where there is room above.
fn open(space: &Space, s: &FootState) -> bool {
    // It is about the spot. Someone hurt, or not at the controls, may be too slow to try it.
    let s = &FootState { speed_scale: 1.0, ..*s };
    let centre = s.centre() + s.up() * (STEP * 0.5); // so the head stays where it is
    let floating = space.surroundings(s.centre()).gravity.length() < 0.1;
    (0..8).any(|i| {
        let turn = f64::from(i) * std::f64::consts::FRAC_PI_4;
        let way = s.basis * DQuat::from_rotation_y(turn) * DVec3::NEG_Z;
        let clear = space.sweep(Capsule { height: s.height - STEP, ..s.capsule() }, centre, s.up(), way).is_none();
        clear && (floating || {
            let mut me = *s;
            let yaw = me.last_input_yaw + turn - me.look_yaw;
            (0..60).any(|_| {
                tl_foot::step(&mut me, &FootInput { yaw, move_dir: DVec3::NEG_Z, ..Default::default() }, space, TICK_DT);
                me.pos.distance(s.pos) > 1.05
            })
        })
    })
}

/// Height of every ship's seat points, which are at the hips, over whatever the seat stands on.
const SEAT_HEIGHT: f64 = 0.5;

/// Where the soles of someone in this seat are. Not on the room's floor: many seats stand on a step.
pub fn seat_pose(cabin: &Cabin, name: &str, ship: EntityId) -> Option<Pose> {
    let pose = cabin.seat(name)?.pose(ship);
    Some(Pose { pos: pose.pos - DVec3::Y * SEAT_HEIGHT, ..pose })
}

/// Close enough that the client's guess can stand.
pub fn people_agree(a: &FootState, b: &FootState) -> bool {
    a.frame == b.frame
        && a.stance == b.stance
        && a.carrying == b.carrying
        && a.climb.is_some() == b.climb.is_some()
        && a.pos.distance(b.pos) < 0.01
        && a.vel.distance(b.vel) < 0.02
        && a.view_rot().dot(b.view_rot()).abs() > 1.0 - 1.0e-6
}

/// Ships move first, so this is where one was when the people round her were last put anywhere.
fn before<'a>(ship: &Aboard<'a>) -> Aboard<'a> {
    let turn = DQuat::from_scaled_axis(ship.vel.angular * -TICK_DT);
    let pose = Pose { pos: ship.pose.pos - ship.vel.linear * TICK_DT, rot: (ship.pose.rot * turn).normalize(), ..ship.pose };
    Aboard { pose, ..*ship }
}

/// Out of a ship's axes, whether inside her or beside her, into those she is measured in.
fn leave(s: &mut FootState, ship: &Aboard) {
    let (p, v) = (ship.pose, ship.vel);
    let out = p.rot * s.pos;
    s.pos = p.pos + out;
    s.vel = p.rot * s.vel + v.linear + (p.rot * v.angular).cross(out);
    s.basis = (p.rot * s.basis).normalize();
    s.floor_vel = p.rot * s.floor_vel;
    s.frame = p.frame;
}

/// The reverse. `p` and `v` are the ship's in the frame the person is in.
fn enter(s: &mut FootState, p: &Pose, v: &Velocity, frame: FrameId) {
    let turn = p.rot.inverse();
    s.pos = turn * (s.pos - p.pos);
    s.vel = turn * (s.vel - v.linear) - v.angular.cross(s.pos);
    s.basis = (turn * s.basis).normalize();
    s.floor_vel = DVec3::ZERO;
    s.frame = frame;
}

/// How much a turning ship carries along someone this far from her middle.
fn swing(off: DVec3) -> f64 {
    1.0 - ((off.length() - SWING.0) / (SWING.1 - SWING.0)).clamp(0.0, 1.0)
}

fn solid(b: &Block, vel: DVec3) -> Solid {
    Solid { centre: b.at, half: b.half, rot: b.rot, vel }
}

fn inside(cabin: &Cabin, at: DVec3, by: f64) -> bool {
    cabin.rooms.iter().any(|r| at.cmpge(r.min - by).all() && at.cmple(r.max + by).all())
}

/// Adds what is solid of a building near `mid`. `pose` and `vel` say how it stands in the person's frame.
fn building(out: &mut TestWorld, b: &Built, doors: &Doors, pose: &Pose, vel: DVec3, mid: DVec3, reach: f64) {
    let local = pose.rot.inverse() * (mid - pose.pos);
    if local.length() > b.reach + reach {
        return;
    }
    let put = |c: &Block, own: DVec3| Solid { centre: pose.pos + pose.rot * c.at, half: c.half, rot: pose.rot * c.rot, vel: vel + pose.rot * own };
    out.solids.extend(b.still(local, reach).map(|c| put(c, DVec3::ZERO)));
    let close = b.leaves(doors).filter(|(c, _)| c.at.distance(local) < reach + c.half.length());
    out.solids.extend(close.map(|(c, p)| put(&c, doors.speed(&b.place, p))));
}

impl Around<'_> {
    fn ship(&self, id: EntityId) -> Option<&Aboard<'_>> {
        self.ships.iter().find(|s| s.id == id)
    }

    /// How much of its usual air a spot in a ship has, 0 to 1.
    pub fn cabin_air(&self, ship: EntityId, at: DVec3) -> f64 {
        let ship = self.ship(ship).and_then(|s| s.air.zip(cabin(s.model)));
        ship.map_or(1.0, |(air, c)| air.pressure(c, at))
    }

    /// Whether somebody stands in smoke too thick to breathe.
    pub fn in_smoke(&self, s: &FootState) -> bool {
        let FrameId::Interior(id) = s.frame else { return false };
        let ship = self.ship(id).and_then(|s| s.air.zip(cabin(s.model)));
        ship.is_some_and(|(air, c)| air.choking(c, s.pos + s.up()))
    }

    /// Where a ship is and how it moves, in another frame.
    fn seen_from(&self, ship: &Aboard, frame: FrameId) -> Option<(Pose, Velocity)> {
        if ship.pose.frame == frame {
            return Some((ship.pose, ship.vel));
        }
        self.world.change_frame(&ship.pose, &ship.vel, frame, self.tick)
    }

    /// Puts someone in the frame they belong in: the ship they are in, else the place or moon.
    pub(crate) fn settle_frame(&self, s: &mut FootState) {
        let aboard = matches!(s.frame, FrameId::Interior(_));
        if let FrameId::Beside(id) = s.frame {
            let Some(ship) = self.ship(id) else { return };
            let mut out = *s;
            leave(&mut out, &before(ship));
            if self.board(&mut out) {
                *s = out;
                return;
            }
            if s.pos.length() < PART && (self.weightless(&out) || self.carried(&out, ship)) {
                return;
            }
            *s = out;
        }
        if let FrameId::Interior(id) = s.frame {
            let Some(ship) = self.ship(id) else { return };
            // The step over the sill, not the lamp above it, decides.
            // Builders leave wide walls between rooms, so whoever is still on a deck is still aboard.
            if cabin(ship.model).is_none_or(|c| inside(c, s.pos + DVec3::Y * 0.1, OUT) || c.deck_under(s.pos).is_some_and(|y| s.pos.y - y < DECK) || c.between_rooms(ship.doors, s.pos)) {
                return;
            }
            leave(s, &before(ship));
        }
        let to = self.outside_frame(&s.pose());
        if to != s.frame {
            let was = Pose { frame: s.frame, pos: s.pos, rot: s.basis };
            let still = Velocity { linear: s.vel, ..Default::default() };
            let Some((p, v)) = self.world.change_frame(&was, &still, to, self.tick) else { return };
            let turn = p.rot * was.rot.inverse();
            (s.frame, s.pos, s.vel, s.basis, s.floor_vel) = (to, p.pos, v.linear, p.rot, turn * s.floor_vel);
        }
        if self.board(s) {
            return;
        }
        let weightless = self.weightless(s);
        if !weightless && s.grounded && !aboard {
            return;
        }
        // Round a station people are measured from the station, also where its rooms have no weight.
        let (here, still) = (s.pose(), Velocity::default());
        let round = |b: &Built| self.world.change_frame(&here, &still, b.pose.frame, self.tick).is_some_and(|(p, _)| p.pos.distance(b.pose.pos) < b.reach);
        if nearby(self.world, here, 0.0, self.tick).any(|(_, b)| round(b)) {
            return;
        }
        // Out in space, near a ship: from now on measured from her.
        let near = self.ships_near(s, JOIN, true).map(|(ship, p, v)| (ship, (p, v), p.pos.distance(s.pos))).filter(|n| n.2 < JOIN && (weightless || self.carried(s, n.0)));
        if let Some((ship, (p, v), _)) = near.min_by(|a, b| a.2.total_cmp(&b.2)) {
            enter(s, &p, &v, FrameId::Beside(ship.id));
            s.carrier = Some((ship.pose.frame, ship.vel));
        }
    }

    /// Whether nothing holds someone down here: no moon, and no station's powered floor.
    fn weightless(&self, s: &FootState) -> bool {
        let here = Pose { frame: s.frame, pos: s.centre(), rot: DQuat::IDENTITY };
        let mut env = self.world.calm(&here, self.tick);
        indoors(self.world, &here, &mut env, self.tick);
        env.gravity.length() < WEIGHTLESS
    }

    /// Whether the suit's jets carry someone here, near a ship that hangs or flies over a moon.
    fn carried(&self, s: &FootState, ship: &Aboard) -> bool {
        let high = |g: tl_flight::env::Ground| g.height > HIGH;
        ship.docked().is_none()
            && cabin(ship.model).is_some_and(|c| can_float(self.world, &ship.pose, c.reach, self.tick))
            && ground_under(self.world, &s.pose(), self.tick).is_none_or(high)
    }

    /// Puts someone who has come in through a door of a ship in her frame.
    fn board(&self, s: &mut FootState) -> bool {
        for (ship, p, v) in self.ships_near(s, SHIP, true) {
            let Some(c) = cabin(ship.model) else { continue };
            let turn = p.rot.inverse();
            let at = turn * (s.pos - p.pos);
            // Rooms reach past the round of the hull in places, and someone floating by is not in them.
            let floats = s.stance == Stance::Float;
            let middle = turn * (s.centre() - p.pos);
            if floats && !c.in_doorway(ship.doors, middle) {
                continue;
            }
            // Or on the sill of a doorway.
            let on_deck = || (!floats || c.past_door(ship.doors, middle)) && inside(c, at + DVec3::Y * 0.1, SILL) && c.deck_under(at + DVec3::Y * 0.1).is_some_and(|y| at.y - y < 0.3);
            // Or between a station's port and a door that is set back from it.
            let on_lip = || ship.docked().is_some_and(|d| c.docks.iter().any(|k| k.door == d && k.on_lip(at)));
            // Some decks go on past the walls, where someone can stand against the outside of them.
            let well_in = || inside(c, at + DVec3::Y * 0.1, -EDGE);
            if well_in() || (floats || c.by_way_in(at)) && (inside(c, at + DVec3::Y * 0.1, 0.0) || on_deck()) || on_lip() {
                enter(s, &p, &v, FrameId::Interior(ship.id));
                return true;
            }
        }
        false
    }

    /// Someone outside does not speed up or turn with the ship. Measured from her, they fall behind.
    fn feel_the_ship(&self, s: &mut FootState, input: &FootInput) {
        let FrameId::Beside(id) = s.frame else {
            s.carrier = None;
            return;
        };
        let Some(ship) = self.ship(id) else { return };
        let (turn, spin) = (ship.pose.rot.inverse(), ship.vel.angular);
        let was = s.carrier.replace((ship.pose.frame, ship.vel));
        let gained = was.filter(|w| w.0 == ship.pose.frame).map_or(DVec3::ZERO, |w| ship.vel.linear - w.1.linear);
        if gained.length() < YANK {
            s.vel -= turn * gained;
        }
        let spun = was.map_or(DVec3::ZERO, |w| spin - w.1.angular);
        s.vel -= spun.cross(s.pos) + (2.0 * spin.cross(s.vel) + spin.cross(spin.cross(s.pos))) * TICK_DT;
        // With the dampeners on, the suit turns with her too.
        if !input.dampeners && !input.hold && !input.home {
            s.basis = (DQuat::from_scaled_axis(-spin * TICK_DT) * s.basis).normalize();
        }
    }

    /// Whether a place is in the collar between a station and a ship that is docked there, which holds air.
    pub fn in_collar(&self, frame: FrameId, at: DVec3) -> bool {
        const LONG: f64 = 3.0;
        const WIDE: f64 = 1.5;
        self.ships.iter().filter_map(|s| mated(s.model, &s.pose)).any(|m| {
            let p = m.port.pose;
            let from = at - p.pos;
            let ahead = from.dot(p.forward());
            // A little past the sill: the ship's own door is set back in her hull.
            p.frame == frame && (-LONG..0.5).contains(&ahead) && (from - p.forward() * ahead - p.up()).length() < WIDE
        })
    }

    /// How fast something still beside this person moves. That is a ship nearby, or the place or moon
    /// they are measured from: whichever they move with most, so a ship flying past drags nobody along.
    fn still_beside(&self, s: &FootState, ships: &[(&Aboard, Pose, Velocity)], air: DVec3) -> Option<DVec3> {
        let ships = ships.iter().filter(|(_, p, _)| p.pos.distance_squared(s.pos) < BESIDE * BESIDE);
        let ships = ships.map(|(_, p, v)| {
            let off = s.pos - p.pos;
            v.linear + (p.rot * v.angular).cross(off) * swing(off)
        });
        let place = match s.frame {
            FrameId::System => (air != DVec3::ZERO).then_some(air),
            _ => Some(DVec3::ZERO),
        };
        ships.chain(place).min_by(|a, b| a.distance_squared(s.vel).total_cmp(&b.distance_squared(s.vel)))
    }

    /// Where the jets should take someone who asked to be flown home: to the nearest ship.
    fn way_home(&self, s: &FootState) -> Option<tl_foot::Tow> {
        if let FrameId::Beside(id) = s.frame {
            let ship = self.ship(id)?;
            let mut tow = spacewalk::tow(cabin(ship.model)?, ship.doors, s.centre())?;
            tow.vel -= ship.vel.angular.cross(s.centre()) * (1.0 - swing(s.centre()));
            return Some(tow);
        }
        let ships = self.ships.iter().filter_map(|ship| Some((ship, cabin(ship.model)?, self.seen_from(ship, s.frame)?)));
        let far = |p: &Pose| p.pos.distance(s.pos);
        let (ship, c, (p, v)) = ships.filter(|(.., (p, _))| far(p) < HOMING).min_by(|a, b| far(&a.2 .0).total_cmp(&far(&b.2 .0)))?;
        let off = s.centre() - p.pos;
        let mut tow = spacewalk::tow(c, ship.doors, p.rot.inverse() * off)?;
        tow.vel = p.rot * tow.vel + v.linear + (p.rot * v.angular).cross(off) * swing(off);
        tow.up = p.rot * tow.up;
        Some(tow)
    }

    /// How far the nearest ship is that someone could fly home to.
    pub fn home_away(&self, s: &FootState) -> Option<f64> {
        if matches!(s.frame, FrameId::Beside(_)) {
            return Some(s.pos.length());
        }
        let far = self.ships.iter().filter_map(|ship| Some(self.seen_from(ship, s.frame)?.0.pos.distance(s.pos)));
        far.min_by(f64::total_cmp).filter(|d| *d < HOMING)
    }

    /// Where a moon or place is in the whole system. Its `frame` is the moon's or place's own.
    fn origin(&self, frame: FrameId) -> Pose {
        match frame {
            FrameId::Body(id) => Pose { frame, ..self.world.body_pose(id, self.tick) },
            _ => Pose { frame, pos: DVec3::ZERO, rot: DQuat::IDENTITY },
        }
    }

    /// Where a spot measured from a moon, a place or nothing is in the whole system.
    pub(crate) fn whole(&self, at: &Pose) -> DVec3 {
        let from = self.origin(at.frame);
        from.pos + from.rot * at.pos
    }

    /// Gives a spot in the whole system as measured from any moon or place. Most things are measured
    /// from the same few, so it remembers the last answer.
    pub(crate) fn spot(&self, whole: DVec3) -> impl FnMut(FrameId) -> DVec3 + use<'_> {
        let mut last = (FrameId::System, whole);
        move |frame| {
            if last.0 != frame {
                let from = self.origin(frame);
                last = (frame, from.rot.inverse() * (whole - from.pos));
            }
            last.1
        }
    }

    /// Ships within `reach` of this person or big enough to be close all the same, as they are in this
    /// person's frame. `then` gives where they were a tick ago.
    fn ships_near<'a>(&'a self, s: &FootState, reach: f64, then: bool) -> impl Iterator<Item = (&'a Aboard<'a>, Pose, Velocity)> + use<'a> {
        let (frame, at, mid) = (s.frame, s.pos, self.whole(&Pose { frame: s.frame, pos: s.pos, rot: DQuat::IDENTITY }));
        let far = move |ship: &Aboard| cabin(ship.model).map_or(reach, |c| reach.max(c.reach + REACH));
        let mut spot = self.spot(mid);
        self.ships.iter().filter_map(move |ship| {
            // Hundreds of ships may be about, and nearly all of them far off: rule those out cheaply.
            // The metre is for rounding, which is worse this far from the frame's own origin.
            if ship.pose.frame != frame {
                let away = ship.pose.pos.distance_squared(spot(ship.pose.frame));
                let room = |hull: f64| (hull + 1.0 + ship.vel.linear.length() * TICK_DT).powi(2);
                if away > room(reach.max(LONGEST)) || away > room(far(ship)) {
                    return None;
                }
            }
            let (p, v) = if then { self.seen_from(&before(ship), frame) } else { self.seen_from(ship, frame) }?;
            (p.pos.distance_squared(at) < far(ship).powi(2)).then_some((ship, p, v))
        })
    }

    /// What someone out in the open here is measured from.
    pub fn outside_frame(&self, pose: &Pose) -> FrameId {
        let mut last = None;
        let mut nearest: Option<(f64, FrameId)> = None;
        for (_, b) in nearby(self.world, *pose, PLACE * 1.1, self.tick) {
            if last == Some(b.pose.frame) {
                continue;
            }
            last = Some(b.pose.frame);
            let here = if pose.frame == b.pose.frame { Some(pose.pos) } else { self.world.change_frame(pose, &Velocity::default(), b.pose.frame, self.tick).map(|(p, _)| p.pos) };
            let Some(far) = here.map(DVec3::length) else { continue };
            // Whoever walks out this far keeps the frame a little longer, so it does not flicker.
            // Two outposts can both be in reach.
            if pose.frame == b.pose.frame && far < PLACE * 1.1 {
                return b.pose.frame;
            }
            if far < PLACE && nearest.is_none_or(|n| far < n.0) {
                nearest = Some((far, b.pose.frame));
            }
        }
        if let Some((_, frame)) = nearest {
            return frame;
        }
        frame_for(self.world, pose, false, self.tick)
    }

    fn crates_near(&self, frame: FrameId, mid: DVec3, reach: f64) -> impl Iterator<Item = Solid> + '_ {
        self.crates.iter().filter(move |(f, b)| *f == frame && b.at.distance(mid) < reach + b.half.length()).map(|(_, b)| solid(b, DVec3::ZERO))
    }

    /// The solid things within reach, and the weight and air here.
    fn near(&self, s: &FootState) -> Option<Space<'_>> {
        self.near_as(s, false, false)
    }

    /// The same, with the doors of the ship they are in all open or as they are, and with or without weight.
    fn near_as(&self, s: &FootState, open: bool, light: bool) -> Option<Space<'_>> {
        self.near_with(s, open, light, true)
    }

    /// The same for a rover, and whether it is in a cave. Anywhere else the land is left out: every wheel
    /// looks for its own piece of it.
    pub(crate) fn for_rover(&self, s: &FootState) -> Option<(Space<'_>, bool)> {
        let space = self.near_with(s, false, false, false)?;
        let cave = space.rough.iter().any(|r| r.is_cave());
        Some((space, cave))
    }

    fn near_with(&self, s: &FootState, open: bool, light: bool, land: bool) -> Option<Space<'_>> {
        let mid = s.pos + s.up() * 0.9;
        // Someone falling fast covers more ground in a tick.
        let reach = REACH + s.vel.length() * TICK_DT;
        if let FrameId::Interior(id) = s.frame {
            let ship = self.ship(id)?;
            let mut out = TestWorld::new(Gravity::Uniform(WEIGHT));
            out.air_density = 1.2;
            if let Some(c) = cabin(ship.model) {
                out.air_density *= ship.air.map_or(1.0, |a| a.pressure(c, s.pos));
                let all = open.then(|| c.all_open());
                let close = c.solid_near(all.as_ref().unwrap_or(ship.doors), ship.docked(), mid, reach);
                out.solids.extend(close.map(|b| solid(&b, DVec3::ZERO)));
            }
            out.solids.extend(self.crates_near(s.frame, mid, reach));
            return Some(Space { boxes: out, rough: Vec::new() });
        }

        if let FrameId::Beside(id) = s.frame {
            // Laid out where the ship is, then measured from her.
            let ship = self.ship(id)?;
            let mut out = *s;
            leave(&mut out, ship);
            let turn = ship.pose.rot.inverse();
            let shift = turn * -ship.pose.pos;
            let Space { boxes, rough } = self.near_with(&out, false, self.carried(&out, ship), land)?;
            let mut boxes = boxes.placed(turn, shift);
            let (going, spin) = (turn * ship.vel.linear, ship.vel.angular);
            let still = |vel: DVec3, at: DVec3| vel - going - spin.cross(at);
            boxes.solids.iter_mut().for_each(|b| b.vel = still(b.vel, b.centre));
            for c in &mut boxes.convex {
                (c.vel, c.spin) = (still(c.vel, c.centre), c.spin - spin);
            }
            boxes.wind = still(boxes.wind, s.pos);
            boxes.rest = boxes.rest.map(|r| still(turn * r, s.pos));
            let rough = rough.into_iter().map(|r| r.placed(turn, shift, still, spin)).collect();
            return Some(Space { boxes, rough });
        }

        // In the frame's own axes, whichever way the person is turned.
        let here = Pose { frame: s.frame, pos: mid, rot: DQuat::IDENTITY };
        let mut env = self.world.sample(&here, self.tick);
        indoors(self.world, &here, &mut env, self.tick);
        if light {
            env.gravity = DVec3::ZERO;
        }
        let mut out = TestWorld::new(Gravity::Uniform(env.gravity));
        out.air_density = env.air_density;
        for (b, doors) in scene().iter().zip(&self.doors.0).filter(|(b, _)| b.pose.frame == s.frame) {
            building(&mut out, b, doors, &b.pose, DVec3::ZERO, mid, reach);
        }
        if s.frame == FrameId::Body(tl_world::body::VANTRY) {
            let (trams, cabs) = (crate::tram::near(mid, reach, self.tick), crate::taxi::near(&self.doors.3, mid, reach, self.tick));
            out.solids.extend(trams.iter().chain(&cabs).map(|b| solid(b, DVec3::ZERO)));
        }
        // Corrin Ring is one building in two frames: its wheel goes past whoever floats by the hub.
        let ring = [FrameId::Body(body::CORRIN), FrameId::Body(body::CORRIN_RIM)];
        if ring.contains(&s.frame) {
            for (b, doors) in scene().iter().zip(&self.doors.0).filter(|(b, _)| b.pose.frame != s.frame && ring.contains(&b.pose.frame)) {
                let Some((p, v)) = self.world.change_frame(&b.pose, &Velocity::default(), s.frame, self.tick) else { continue };
                let first = out.solids.len();
                building(&mut out, b, doors, &p, v.linear, mid, reach);
                let spin = p.rot * v.angular;
                out.solids[first..].iter_mut().for_each(|c| c.vel += spin.cross(c.centre - p.pos));
            }
        }
        for base in &self.doors.1 {
            let pose = &base.built.pose;
            if pose.frame == s.frame {
                building(&mut out, &base.built, &base.doors, pose, DVec3::ZERO, mid, reach);
            } else if let Some((p, v)) = self.world.change_frame(pose, &Velocity::default(), s.frame, self.tick) {
                // Out by the edge of a town, or on a moon with no air.
                building(&mut out, &base.built, &base.doors, &p, v.linear, mid, reach);
            }
        }
        let ships: Vec<_> = self.ships_near(s, BESIDE, false).collect();
        out.rest = self.still_beside(s, &ships, env.rest);
        out.solids.extend(self.crates_near(s.frame, mid, reach));
        let mut rough = rocks_at(self.world, &here, reach, self.tick);
        if let Some(cave) = cave_at(self.world, &here, self.tick) {
            if let Some((over, up)) = cave.water(mid) {
                let deep = DVec3::splat(60.0);
                out.water.push(Water { centre: mid + up * (over - deep.y), half: deep, rot: DQuat::from_rotation_arc(DVec3::Y, up), flow: DVec3::ZERO });
            }
            // Its walls join the ground outside, so the slab below is not needed.
            rough.push(cave);
        } else if let Some(g) = land_under(self.world, &here, self.tick).filter(|g| g.height < reach) {
            rough.extend(boulders_at(self.world, self.doors, &here, reach, self.tick));
            // The land is flat enough across a stride.
            let up = here.pos.normalize_or(DVec3::Y);
            let up = if env.gravity.length() > 0.1 { -env.gravity.normalize() } else { up };
            let at = here.pos - up * g.height;
            if land {
                out.solids.push(Solid { centre: at - g.normal * 2.0, half: DVec3::new(6.0, 2.0, 6.0), rot: DQuat::from_rotation_arc(DVec3::Y, g.normal), vel: DVec3::ZERO });
            }
        }
        for (ship, p, v) in ships {
            let Some(c) = cabin(ship.model) else { continue };
            let local = p.rot.inverse() * (mid - p.pos);
            let close = c.solid_near(ship.doors, ship.docked(), local, reach);
            out.solids.extend(close.map(|b| Solid { centre: p.pos + p.rot * b.at, half: b.half, rot: p.rot * b.rot, vel: v.linear + (p.rot * v.angular).cross(p.rot * b.at) }));
            // On the ground people walk up ramps between the wings and the hull, where pieces are too rough.
            if env.gravity.length() < WEIGHTLESS && !c.in_doorway(ship.doors, local) {
                let whole = |sides: &std::sync::Arc<[tl_foot::testworld::Side]>| Convex { sides: sides.clone(), centre: p.pos, rot: p.rot, vel: v.linear, spin: p.rot * v.angular };
                let (lo, hi) = c.extent();
                if local.cmpge(lo - reach).all() && local.cmple(hi + reach).all() {
                    out.convex.extend(c.hull().iter().map(whole));
                }
            }
        }
        Some(Space { boxes: out, rough })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::pads;
    use tl_flight::ShipSpec;
    use tl_world::body;

    struct Stage {
        world: World,
        doors: AllDoors,
        cabin: CabinDoors,
        ship: Pose,
        tick: Tick,
        who: FootState,
    }

    impl Stage {
        /// Someone at a named spot of a building, with a Tern parked on a pad.
        fn new(building: usize, spot: &str, station: u16, pad: usize) -> Self {
            let b = &scene()[building];
            let spot = b.place.spawn(spot).unwrap();
            let at = b.out(spot.at, spot.rot());
            let pad = pads(station)[pad];
            let ship = Pose { pos: pad.pos + pad.up() * ShipSpec::tern().standing_height(), ..pad };
            let who = FootState::new(at.frame, at.pos, DVec3::Y, 0.0);
            Self { world: World::tamber(), doors: AllDoors::default(), cabin: CabinDoors::default(), ship, tick: Tick(1000), who }
        }
        fn step(&mut self, input: &FootInput) {
            self.tick.0 += 1;
            for (i, b) in scene().iter().enumerate() {
                self.doors.0[i].step(&b.place, TICK_DT, |_| false);
            }
            self.cabin.step(cabin("tern").unwrap(), TICK_DT, |_| false);
            let ship = Aboard { id: EntityId(1), model: "tern", pose: self.ship, vel: Velocity::default(), doors: &self.cabin, air: None };
            let around = Around { world: &self.world, doors: &self.doors, ships: vec![ship], crates: vec![], tick: self.tick };
            step_person(&mut self.who, input, &around);
        }
        fn wait(&mut self, ticks: u32) {
            (0..ticks).for_each(|_| self.step(&FootInput { yaw: self.who.last_input_yaw, ..Default::default() }));
        }
        /// Where the person is in the ship's axes.
        fn in_ship(&self) -> DVec3 {
            if self.who.frame == FrameId::Interior(EntityId(1)) {
                return self.who.pos;
            }
            let (p, _) = self.world.change_frame(&self.who.pose(), &Velocity::default(), self.ship.frame, self.tick).unwrap();
            self.ship.rot.inverse() * (p.pos - self.ship.pos)
        }
        /// Runs straight at a spot, given in the axes that `at` measures in, and says how it went.
        fn walk(&mut self, to: DVec3, at: impl Fn(&Self) -> DVec3, turn: impl Fn(&Self) -> DQuat) {
            for _ in 0..30 * 20 {
                let way = (to - at(self)).with_y(0.0);
                if way.length() < 0.15 {
                    return;
                }
                let way = self.who.basis.inverse() * turn(self) * way;
                let want = (-way.x).atan2(-way.z);
                // The view turns by the change in the running total.
                let yaw = self.who.last_input_yaw + want - self.who.look_yaw;
                self.step(&FootInput { move_dir: DVec3::NEG_Z, yaw, run: way.length() > 2.0, ..Default::default() });
            }
            panic!("stuck at {} on the way to {to}, frame {:?}, {:?}", at(self), self.who.frame, self.who.stance);
        }
        fn walk_in(&mut self, building: usize, x: f64, z: f64) {
            let b = &scene()[building];
            self.walk(DVec3::new(x, 0.0, z), |s| b.pose.rot.inverse() * (s.who.pos - b.pose.pos), |_| b.pose.rot);
        }
        fn walk_ship(&mut self, x: f64, z: f64) {
            let aboard = |s: &Self| s.who.frame == FrameId::Interior(EntityId(1));
            self.walk(DVec3::new(x, 0.0, z), Self::in_ship, |s| if aboard(s) { DQuat::IDENTITY } else { s.ship.rot });
        }
    }

    #[test]
    fn from_the_flat_through_the_hangar_up_the_ramp_to_the_cockpit_and_out() {
        for hangar in [0, 1] {
            let mut s = Stage::new(hangar, "flat_1", body::CORRIN, hangar);
            let home = &scene()[hangar].place;
            s.wait(30);
            assert!(s.who.grounded && s.who.stance == Stance::Stand, "{:?}", s.who);
            s.doors.0[hangar].use_point(home, "door_flat");
            s.wait(40);
            for (x, z) in [(26.4, 20.0), (25.0, 14.6), (20.0, 14.6)] {
                s.walk_in(hangar, x, z);
            }
            // The hold is on the port side, up a ramp.
            s.cabin.set("door_cargo", true);
            s.wait(200);
            s.walk_in(hangar, 16.0, 19.0);
            s.walk_in(hangar, -12.0, 19.0);
            s.walk_in(hangar, -13.0, -9.0);
            for (x, z) in [(-9.5, -9.0), (-1.2, -9.0)] {
                s.walk_ship(x, z);
            }
            assert_eq!(s.who.frame, FrameId::Interior(EntityId(1)));
            assert!((s.who.pos.y - -2.05).abs() < 0.05, "on the deck of the hold: {}", s.who.pos);
            s.walk_ship(-6.0, -9.0);
            assert_eq!(s.who.frame, FrameId::Body(body::CORRIN), "back out on the ramp");
        }
    }

    #[test]
    fn nobody_walks_through_what_they_can_see_of_the_tern() {
        let mut s = Stage::new(0, "flat_1", body::CORRIN, 0);
        s.wait(5);
        let ground = -3.9;
        let foot = |n: &str| {
            let text: serde_json::Value = serde_json::from_str(crate::cabin::cabin_file("tern").unwrap()).unwrap();
            let gear = text["gear"].as_array().unwrap().iter().find(|g| g["name"].as_str().unwrap().contains(n)).unwrap().clone();
            DVec3::new(gear["pos"][0].as_f64().unwrap(), ground, gear["pos"][2].as_f64().unwrap())
        };
        for name in ["nose", "right"] {
            let at = foot(name);
            for k in 0..8 {
                let out = DQuat::from_rotation_y(f64::from(k) * std::f64::consts::FRAC_PI_4) * DVec3::Z;
                let start = s.ship.pos + s.ship.rot * (at + out * 2.5);
                s.who = FootState::new(s.ship.frame, start, s.ship.rot * DVec3::Y, 0.0);
                s.wait(20);
                for _ in 0..90 {
                    let way = (at - s.in_ship()).with_y(0.0);
                    assert!(way.length() > 0.12, "stood inside the {name} wheels, coming from {out}");
                    let to = s.who.basis.inverse() * s.ship.rot * way;
                    let yaw = s.who.last_input_yaw + (-to.x).atan2(-to.z) - s.who.look_yaw;
                    s.step(&FootInput { move_dir: DVec3::NEG_Z, yaw, ..Default::default() });
                }
            }
        }
    }

    #[test]
    fn someone_aboard_stays_put_however_the_ship_moves() {
        let mut s = Stage::new(0, "flat_1", body::CORRIN, 0);
        s.who = FootState::new(FrameId::Interior(EntityId(1)), DVec3::new(-1.2, -2.05, -9.0), DVec3::Y, 0.0);
        s.wait(30);
        let at = s.who.pos;
        for i in 0..60 {
            s.ship.pos += DVec3::Z * 200.0;
            s.ship.rot = DQuat::from_rotation_z(f64::from(i) * 0.05);
            s.wait(1);
        }
        assert!(s.who.pos.distance(at) < 0.01 && s.who.grounded);
    }

    #[test]
    fn from_a_pad_at_vantry_to_the_clinic_counter() {
        let vantry = scene().len() - 1;
        let mut s = Stage::new(vantry, "arrive_1", body::VANTRY, 0);
        s.wait(30);
        assert!(s.who.grounded, "{:?}", s.who);
        for (x, z) in [(40.0, 0.0), (60.0, 0.0), (69.0, 0.5)] {
            s.walk_in(vantry, x, z);
        }
        s.doors.0[vantry].use_point(&scene()[vantry].place, "door_clinic");
        s.wait(40);
        for (x, z) in [(69.0, 2.4), (69.0, 4.2), (70.4, 6.0)] {
            s.walk_in(vantry, x, z);
        }
    }

    #[test]
    fn the_pilot_can_get_up_and_go_down_to_the_hold() {
        let mut s = Stage::new(0, "flat_1", body::CORRIN, 0);
        let tern = cabin("tern").unwrap();
        for seat in &tern.seats {
            tl_foot::sit(&mut s.who, seat_pose(tern, &seat.name, EntityId(1)).unwrap());
            s.wait(10);
            let ship = Aboard { id: EntityId(1), model: "tern", pose: s.ship, vel: Velocity::default(), doors: &s.cabin, air: None };
            let around = Around { world: &s.world, doors: &s.doors, ships: vec![ship], crates: vec![], tick: s.tick };
            // Who cannot walk gets up in the same place.
            let mut hurt = FootState { speed_scale: 0.0, ..s.who };
            assert!(leave_seat(&mut hurt, &around, None));
            assert!(leave_seat(&mut s.who, &around, None), "no way out of {}", seat.name);
            assert_eq!(hurt.pos, s.who.pos);
            let room = |at: DVec3| tern.room(at + DVec3::Y * 0.3).map(|r| &r.name);
            assert_eq!(room(s.who.pos), room(seat.pos), "through a wall from {}", seat.name);
            s.wait(30);
            assert!(s.who.grounded && s.who.frame == FrameId::Interior(EntityId(1)), "{}: {:?}", seat.name, s.who);
            // Not shut in: from there they can walk on.
            let way: &[(f64, f64)] = match room(seat.pos).unwrap().as_str() {
                "cockpit" => &[(0.0, -15.2)],
                // Round the end of the table.
                "galley" if seat.pos.x > 0.0 && seat.pos.z < -2.7 => &[(-0.28, -3.63), (-1.15, -2.7)],
                "galley" if seat.pos.x > 0.0 => &[(1.4, -1.6), (-1.15, -1.6)],
                "galley" => &[(-1.15, -2.7)],
                "lobby" => &[(0.0, -11.0)],
                other => panic!("no way known out of {other}"),
            };
            way.iter().for_each(|(x, z)| s.walk_ship(*x, *z));
        }
        // From the last, in the cockpit, aft and down.
        for d in &tern.doors {
            s.cabin.set(&d.name, !d.is_outer());
        }
        s.wait(40);
        for (x, z) in [(0.0, -15.0), (0.0, -13.0), (0.0, -9.6), (-1.75, -9.6), (-1.75, -13.6)] {
            s.walk_ship(x, z);
        }
        assert!((s.who.pos.y - -2.05).abs() < 0.05, "down in the hold: {}", s.who.pos);
    }
}
