//! Air in the rooms of a ship, and its airlocks.
//!
//! Pressure goes from 0, vacuum, to 1. Rooms with an open door between them share their air, and so
//! does a room with the world outside when an outer door is open. A door with different pressure on
//! its two sides does not open: the smaller side is sealed first, and pumped up or let out until
//! both are the same. That makes an airlock out of any room with a door on each side, and it is why
//! two doors of one never stand open together in vacuum.

use crate::{cabin::{Cabin, CabinDoor, CabinDoors, Room}, ground_under, scene::nearby};
use glam::DVec3;
use tl_core::{Pose, Tick, Velocity};
use tl_world::{Environment, World};

/// Pressures this close count as the same.
const SAME: f64 = 0.03;
/// With less difference than this a door opens at once, with a hiss.
const NEAR: f64 = 0.3;
/// A door this little open lets no air through.
const SEALED: f64 = 0.01;
/// How fast a room empties or fills, m³/s, and the least and most time that takes, seconds.
const PUMP: f64 = 5.0;
const TIMES: (f64, f64) = (3.0, 12.0);
/// A room bigger than this is no airlock: letting its air out has to be asked for twice, m³.
const LOCK: f64 = 60.0;
/// How long someone has to ask again, seconds.
const AGAIN: f64 = 6.0;
/// Air that fills a room through a wide open door takes about this long, seconds.
const RUSH: f64 = 0.4;
/// Standard pressure, Pa.
const SEA_LEVEL: f64 = 101_325.0;

/// The air in one ship.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct Air {
    /// By place in [`Cabin::rooms`].
    rooms: Vec<f64>,
    cycles: Vec<Cycle>,
    /// A door that would empty a big room, and how long the second ask counts, seconds.
    warned: Option<(String, f64)>,
    /// What the ship's own machines make of each room. Empty where nobody works them out: every room
    /// then fills by itself.
    worked: Vec<Worked>,
    /// Rooms losing their air through a lock or an outer door, as of the last step.
    emptied: Vec<bool>,
}

/// A room as the ship's insides have it.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
struct Worked {
    /// Open to the outside through a hole or a vent, so that it never fills.
    leaks: bool,
    /// 0 clear, 1 cannot see.
    smoke: f64,
}

/// Smoke thicker than this cannot be breathed.
const CHOKING: f64 = 0.4;

/// A door waiting for the pressure on both sides to match.
#[derive(Clone, Debug, PartialEq)]
struct Cycle {
    door: String,
    /// The room being filled or emptied.
    room: usize,
    fill: bool,
    /// Asked for twice: it does not wait for the pressure, only for the other doors of the room.
    now: bool,
}

/// What became of asking for a door.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Asked {
    /// It opens or shuts now.
    Moves,
    /// It opens once the pressure matches.
    Waits,
    /// It was waiting, and is not any more.
    Stopped,
    /// It would let the air out of a big room, or is dangerous. Ask again soon to do it.
    Warned,
}

/// How much air there is outside a ship, 0 to 1. A place with powered floors in space has air.
pub fn air_outside(world: &World, pose: &Pose, tick: Tick) -> f64 {
    let air = (world.sample(pose, tick).pressure / SEA_LEVEL).min(1.0);
    if air > SAME {
        return air;
    }
    let indoors = nearby(world, *pose, 0.0, tick).any(|(_, b)| {
        let here = world.change_frame(pose, &Velocity::default(), b.pose.frame, tick);
        here.is_some_and(|(p, _)| {
            let local = b.pose.rot.inverse() * (p.pos - b.pose.pos);
            b.place.volumes("gravity").any(|v| v.holds(local))
        })
    });
    if indoors { 1.0 } else { air }
}

/// Below this there is as good as no air outside.
const SPACE: f64 = 0.1;
/// A ship's lowest part is this far from the ground at least when people can float beside her, metres.
const LOW: f64 = 20.0;

/// Whether people can float beside a ship here: in space, and high over a moon with no air to speak of
/// or above its air, where the jets of the suit carry them. `reach` is how far she reaches from her middle.
pub fn can_float(world: &World, ship: &Pose, reach: f64, tick: Tick) -> bool {
    air_outside(world, ship, tick) < SPACE && ground_under(world, ship, tick).is_none_or(|g| g.height > reach + LOW)
}

impl Air {
    pub fn new(cabin: &Cabin) -> Self {
        Self { rooms: vec![1.0; cabin.rooms.len()], cycles: Vec::new(), warned: None, worked: Vec::new(), emptied: Vec::new() }
    }

    /// The pressure at a spot in the ship's axes. In a doorway it is that of the nearest room.
    pub fn pressure(&self, cabin: &Cabin, at: DVec3) -> f64 {
        let far = |r: &Room| at.distance_squared(at.clamp(r.min, r.max));
        let near = cabin.rooms.iter().zip(&self.rooms).min_by(|a, b| far(a.0).total_cmp(&far(b.0)));
        near.map_or(1.0, |(_, p)| *p)
    }

    /// Whether smoke makes the air at a spot unfit to breathe.
    pub fn choking(&self, cabin: &Cabin, at: DVec3) -> bool {
        let far = |r: &Room| at.distance_squared(at.clamp(r.min, r.max));
        let near = cabin.rooms.iter().zip(&self.worked).min_by(|a, b| far(a.0).total_cmp(&far(b.0)));
        near.is_some_and(|(_, w)| w.smoke > CHOKING)
    }

    /// What the ship's insides make of a room: holes, vents, fire and the air plant. From the first call
    /// on, rooms no longer fill by themselves.
    pub fn work(&mut self, cabin: &Cabin, room: &str, pressure: f64, leaks: bool, smoke: f64) {
        self.worked.resize(self.rooms.len(), Worked::default());
        if let Some(i) = place(cabin, room) {
            self.worked[i] = Worked { leaks, smoke };
            // The air plant leaves a room alone while its air is let out, or the two would fight over it.
            if self.emptied.get(i) == Some(&true) {
                return self.set(cabin, room, pressure.min(self.rooms[i]));
            }
        }
        self.set(cabin, room, pressure);
    }

    /// Whether a room loses its air for good, by itself or through a door that stands open.
    fn leaks(&self, cabin: &Cabin, doors: &CabinDoors, room: usize) -> bool {
        let (mut seen, mut next) = (vec![false; self.rooms.len()], vec![room]);
        while let Some(i) = next.pop() {
            if std::mem::replace(&mut seen[i], true) {
                continue;
            }
            if self.worked.get(i).is_some_and(|w| w.leaks) {
                return true;
            }
            let ways = others(cabin, i, "").filter(|d| doors.open(&d.name) > SEALED);
            next.extend(ways.flat_map(|d| d.joins.each_ref().map(|r| place(cabin, r))).flatten());
        }
        false
    }

    /// Every room and its pressure.
    pub fn rooms<'a>(&'a self, cabin: &'a Cabin) -> impl Iterator<Item = (&'a str, f64)> + 'a {
        cabin.rooms.iter().zip(&self.rooms).map(|(r, p)| (r.name.as_str(), *p))
    }

    pub fn set(&mut self, cabin: &Cabin, room: &str, pressure: f64) {
        if let Some(i) = place(cabin, room).filter(|_| pressure.is_finite()) {
            self.rooms[i] = pressure.clamp(0.0, 1.0);
        }
    }

    /// Nothing is moving and every room is full, so there is nothing to work out.
    pub fn at_rest(&self) -> bool {
        self.cycles.is_empty() && self.warned.is_none() && self.rooms.iter().all(|p| *p >= 1.0)
    }

    /// Doors that wait for the pressure to match.
    pub fn waiting(&self) -> impl Iterator<Item = &str> {
        self.cycles.iter().map(|c| c.door.as_str())
    }

    /// Nobody waits for this door any more.
    pub fn forget(&mut self, door: &str) {
        self.cycles.retain(|c| c.door != door);
    }

    /// Someone uses a door. Other doors it needs shut start to shut. `outside` is from [`air_outside`].
    /// A door to the outside opens without waiting for the pressure when asked for twice. With `risky` the
    /// first ask for one only warns.
    pub fn ask(&mut self, cabin: &Cabin, doors: &mut CabinDoors, door: &CabinDoor, outside: f64, risky: bool) -> Asked {
        if doors.heading(&door.name) > 0.0 {
            doors.set(&door.name, false);
            return Asked::Moves;
        }
        if let Some(c) = self.cycles.iter_mut().find(|c| c.door == door.name && door.is_outer()) {
            c.now = true;
            return Asked::Waits;
        }
        if self.cycles.iter().any(|c| c.door == door.name) {
            self.cycles.retain(|c| c.door != door.name);
            return Asked::Stopped;
        }
        let [a, b] = door.joins.each_ref().map(|r| place(cabin, r));
        let warned = self.warned.take().is_some_and(|(d, _)| d == door.name);
        if risky && door.is_outer() && !warned {
            self.warned = Some((door.name.clone(), AGAIN));
            return Asked::Warned;
        }
        // A room with a way out that is opening is as good as outside, whatever air it still has.
        let ajar = |i: usize| others(cabin, i, "").any(|d| d.is_outer() && doors.heading(&d.name).max(doors.open(&d.name)) > SEALED);
        let level = |r: Option<usize>| r.map_or(outside, |i| if ajar(i) { outside } else { self.rooms[i] });
        let (room, fill) = match (a, b) {
            _ if (level(a) - level(b)).abs() < NEAR => {
                // Whoever was letting air in or out here has to ask again.
                self.cycles.retain(|c| Some(c.room) != a && Some(c.room) != b);
                doors.set(&door.name, true);
                return Asked::Moves;
            }
            (Some(room), None) | (None, Some(room)) => (room, outside > self.rooms[room]),
            (Some(a), Some(b)) => (if self.rooms[a] < self.rooms[b] { a } else { b }, true),
            (None, None) => return Asked::Moves,
        };
        if !fill && !warned && volume(&cabin.rooms[room]) > LOCK {
            self.warned = Some((door.name.clone(), AGAIN));
            return Asked::Warned;
        }
        // A holed room never fills, and somebody has to get in to mend it. The air of this room goes with
        // them, so it is asked for twice, and the rest of the ship is shut off first.
        if let (true, Some(a), Some(b)) = (fill && self.leaks(cabin, doors, room), a, b) {
            if !warned {
                self.warned = Some((door.name.clone(), AGAIN));
                return Asked::Warned;
            }
            self.cycles.retain(|c| c.room != a && c.room != b);
            let full = if room == a { b } else { a };
            others(cabin, full, &door.name).for_each(|d| doors.set(&d.name, false));
            doors.set(&door.name, true);
            return Asked::Moves;
        }
        self.cycles.retain(|c| Some(c.room) != a && Some(c.room) != b);
        others(cabin, room, &door.name).for_each(|d| doors.set(&d.name, false));
        self.cycles.push(Cycle { door: door.name.clone(), room, fill, now: warned });
        Asked::Waits
    }

    /// One tick, after the doors have moved. Doors whose wait is over start to open.
    pub fn step(&mut self, cabin: &Cabin, doors: &mut CabinDoors, outside: f64, dt: f64) {
        self.warned = self.warned.take().map(|(d, left)| (d, left - dt)).filter(|w| w.1 > 0.0);

        let mut open = vec![false; self.rooms.len()];
        for d in cabin.doors.iter().filter(|d| doors.open(&d.name) > SEALED) {
            let part = (dt / RUSH * doors.open(&d.name)).min(1.0);
            match d.joins.each_ref().map(|r| place(cabin, r)) {
                [Some(a), Some(b)] if a != b => {
                    let (va, vb) = (volume(&cabin.rooms[a]), volume(&cabin.rooms[b]));
                    let mean = (self.rooms[a] * va + self.rooms[b] * vb) / (va + vb);
                    self.rooms[a] += (mean - self.rooms[a]) * part;
                    self.rooms[b] += (mean - self.rooms[b]) * part;
                }
                [Some(a), None] | [None, Some(a)] => {
                    self.rooms[a] += (outside - self.rooms[a]) * part;
                    open[a] = true;
                }
                _ => {}
            }
        }

        let cycles = std::mem::take(&mut self.cycles);
        for c in cycles {
            // Someone stood in the way and a door opened again, or somebody opened one.
            if others(cabin, c.room, &c.door).any(|d| doors.heading(&d.name) > 0.0) {
                continue;
            }
            let door = cabin.door(&c.door).expect("asked for by this door");
            let level = door.joins.iter().map(|r| place(cabin, r)).find(|r| *r != Some(c.room)).flatten().map_or(outside, |r| self.rooms[r]);
            let sealed = others(cabin, c.room, "").all(|d| doors.open(&d.name) <= SEALED);
            if sealed && c.now {
                doors.set(&c.door, true);
                continue;
            }
            if sealed {
                let by = dt / time(&cabin.rooms[c.room]);
                let p = &mut self.rooms[c.room];
                *p = if c.fill { (*p + by).min(level.max(*p)) } else { (*p - by).max(level.min(*p)) };
                if (*p - level).abs() < SAME {
                    doors.set(&c.door, true);
                    continue;
                }
            }
            open[c.room] = true;
            self.cycles.push(c);
        }
        self.emptied = open.iter().enumerate().map(|(i, o)| *o && !self.cycles.iter().any(|c| c.room == i && c.fill)).collect();

        // Rooms nobody is emptying fill again by themselves, unless the air plant is there to do it.
        if !self.worked.is_empty() {
            return;
        }
        for (i, p) in self.rooms.iter_mut().enumerate().filter(|(i, _)| !open[*i]) {
            *p = (*p + dt / time(&cabin.rooms[i]) / 4.0).min(1.0);
        }
    }
}

fn place(cabin: &Cabin, room: &str) -> Option<usize> {
    cabin.rooms.iter().position(|r| r.name == room)
}

fn volume(r: &Room) -> f64 {
    (r.max - r.min).element_product()
}

/// How long a room takes to fill or empty.
fn time(r: &Room) -> f64 {
    (volume(r) / PUMP).clamp(TIMES.0, TIMES.1)
}

/// The doors of a room other than one of them.
fn others<'a>(cabin: &'a Cabin, room: usize, but: &'a str) -> impl Iterator<Item = &'a CabinDoor> {
    let name = &cabin.rooms[room].name;
    cabin.doors.iter().filter(move |d| d.name != but && d.joins[0] != d.joins[1] && d.joins.contains(name))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::cabin::cabin;
    use tl_core::FrameId;
    use glam::DQuat;

    const DT: f64 = 1.0 / 30.0;

    struct Ship {
        cabin: &'static Cabin,
        doors: CabinDoors,
        air: Air,
        outside: f64,
        /// Someone stands in every doorway.
        blocked: bool,
    }

    impl Ship {
        fn new(outside: f64) -> Self {
            let cabin = cabin("tern").unwrap();
            Self { cabin, doors: CabinDoors::default(), air: Air::new(cabin), outside, blocked: false }
        }
        fn ask(&mut self, door: &str) -> Asked {
            self.air.ask(self.cabin, &mut self.doors, self.cabin.door(door).unwrap(), self.outside, false)
        }
        fn run(&mut self, seconds: f64) {
            for _ in 0..(seconds / DT).round() as usize {
                self.doors.step(self.cabin, DT, |_| self.blocked);
                self.air.step(self.cabin, &mut self.doors, self.outside, DT);
                let open = |d| self.doors.open(d) > SEALED;
                if self.outside < 0.5 {
                    assert!(!(open("door_side") && open("door_airlock")), "both lock doors open");
                    assert!(!(open("door_cargo") && (open("door_hold") || open("door_engineer"))), "the hold open to space");
                }
                for (room, p) in self.air.rooms(self.cabin) {
                    assert!((0.0..=1.0).contains(&p) && (p > 0.5 || room == "airlock" || room == "hold"), "{room} {p}");
                }
            }
        }
        fn room(&self, name: &str) -> f64 {
            self.air.rooms(self.cabin).find(|r| r.0 == name).unwrap().1
        }
    }

    #[test]
    fn an_airlock_lets_people_out_and_in_again() {
        let mut s = Ship::new(0.0);
        assert_eq!(s.ask("door_airlock"), Asked::Moves);
        s.run(2.0);
        assert_eq!(s.ask("door_side"), Asked::Waits);
        s.run(2.0);
        assert!(s.doors.open("door_airlock") == 0.0 && s.doors.heading("door_side") == 0.0 && s.room("airlock") < 0.9);
        s.run(8.0);
        assert!(s.doors.open("door_side") == 1.0 && s.room("airlock") < SAME && s.room("dockside") == 1.0);
        // In again, from inside the lock: the outer door shuts first.
        assert_eq!(s.ask("door_airlock"), Asked::Waits);
        s.run(3.0);
        assert!(s.doors.heading("door_side") == 0.0 && s.doors.heading("door_airlock") == 0.0);
        s.run(8.0);
        assert!(s.doors.open("door_airlock") == 1.0 && s.room("airlock") > 0.95);
        // Someone outside calls it.
        assert_eq!(s.ask("door_side"), Asked::Waits);
        s.run(12.0);
        assert_eq!((s.doors.open("door_side"), s.doors.open("door_airlock")), (1.0, 0.0));
    }

    #[test]
    fn the_hold_is_only_emptied_when_asked_twice() {
        let mut s = Ship::new(0.0);
        s.ask("door_hold");
        s.run(1.0);
        assert_eq!(s.ask("door_cargo"), Asked::Warned);
        s.run(AGAIN + 1.0);
        assert_eq!((s.ask("door_cargo"), s.room("hold")), (Asked::Warned, 1.0));
        s.run(2.0);
        assert_eq!(s.ask("door_cargo"), Asked::Waits);
        s.run(20.0);
        assert!(s.doors.open("door_cargo") == 1.0 && s.room("hold") < SAME && s.doors.open("door_hold") == 0.0);
        s.ask("door_cargo");
        s.run(70.0);
        assert_eq!((s.doors.open("door_cargo"), s.room("hold")), (0.0, 1.0), "it fills again by itself");
    }

    #[test]
    fn a_second_ask_opens_the_way_out_as_soon_as_the_room_is_shut_off() {
        let mut s = Ship::new(0.0);
        s.ask("door_airlock");
        s.run(2.0);
        assert_eq!((s.ask("door_side"), s.ask("door_side")), (Asked::Waits, Asked::Waits));
        s.run(4.0);
        assert!(s.doors.open("door_side") > 0.9 && s.doors.open("door_airlock") == 0.0 && s.room("airlock") < SAME && s.room("dockside") == 1.0);
        // Never from the ship into the empty lock.
        assert_eq!((s.ask("door_airlock"), s.ask("door_airlock")), (Asked::Waits, Asked::Stopped));
        s.run(5.0);
        assert_eq!(s.doors.heading("door_airlock"), 0.0);
        // A risk is told of first, whatever the room.
        let mut s = Ship::new(0.0);
        let mut risk = || s.air.ask(s.cabin, &mut s.doors, s.cabin.door("door_side").unwrap(), 0.0, true);
        assert_eq!((risk(), risk()), (Asked::Warned, Asked::Waits));
        s.run(4.0);
        assert!(s.doors.open("door_side") > 0.9);
    }

    #[test]
    fn doors_open_at_once_where_there_is_air() {
        for outside in [1.0, 0.78] {
            let mut s = Ship::new(outside);
            for d in ["door_side", "door_airlock", "door_cargo", "door_hold"] {
                assert_eq!(s.ask(d), Asked::Moves);
                s.run(1.0);
            }
            s.run(7.0);
            assert!(s.doors.open("door_cargo") == 1.0 && s.doors.open("door_side") == 1.0);
        }
    }

    /// A fire room vented to space could never be entered again to mend it: its door waited for ever.
    #[test]
    fn a_holed_room_is_entered_by_asking_twice_and_only_one_room_pays() {
        let mut s = Ship::new(0.0);
        s.ask("door_airlock");
        s.run(1.0);
        assert_eq!(s.ask("door_hold"), Asked::Moves);
        s.run(1.0);
        s.air.work(s.cabin, "engineer", 0.0, true, 0.0);
        assert_eq!(s.ask("door_engineer"), Asked::Warned);
        assert_eq!(s.ask("door_engineer"), Asked::Moves);
        // Not `run`, which would say that the engine room has no business being empty.
        let holed = |s: &mut Ship, leaks| for _ in 0..180 {
            s.doors.step(s.cabin, DT, |_| false);
            s.air.step(s.cabin, &mut s.doors, 0.0, DT);
            s.air.work(s.cabin, "engineer", 0.0, leaks, 0.0);
        };
        holed(&mut s, true);
        assert_eq!((s.doors.open("door_engineer"), s.doors.open("door_hold")), (1.0, 0.0));
        assert!(s.room("hold") < 0.05 && s.room("dockside") > 0.9, "{} {}", s.room("hold"), s.room("dockside"));
        // Mended, the way in waits for the pressure again.
        s.ask("door_engineer");
        holed(&mut s, false);
        s.air.work(s.cabin, "hold", 1.0, false, 0.0);
        assert_eq!(s.ask("door_engineer"), Asked::Waits);
    }

    /// With the ship's insides working, her air plant filled the lock as fast as it was pumped out.
    #[test]
    fn the_air_plant_does_not_fill_a_lock_that_is_being_emptied() {
        let mut s = Ship::new(0.0);
        assert_eq!(s.ask("door_side"), Asked::Waits);
        let mut took = None;
        for tick in 0..300 {
            s.doors.step(s.cabin, DT, |_| false);
            s.air.step(s.cabin, &mut s.doors, 0.0, DT);
            let full = (s.room("airlock") + 0.3 * DT).min(1.0);
            s.air.work(s.cabin, "airlock", full, false, 0.0);
            if took.is_none() && s.doors.open("door_side") > 0.0 {
                took = Some(f64::from(tick) * DT);
            }
        }
        assert!(took.is_some_and(|t| t < 6.0), "{took:?}");
        assert!(s.room("airlock") < 0.02, "{}", s.room("airlock"));
        // Shut again, it fills.
        s.ask("door_side");
        for _ in 0..200 {
            s.doors.step(s.cabin, DT, |_| false);
            s.air.step(s.cabin, &mut s.doors, 0.0, DT);
            let full = (s.room("airlock") + 0.3 * DT).min(1.0);
            s.air.work(s.cabin, "airlock", full, false, 0.0);
        }
        assert!(s.room("airlock") > 0.95, "{}", s.room("airlock"));
    }

    #[test]
    fn smoke_is_not_for_breathing() {
        let mut s = Ship::new(0.0);
        let at = DVec3::new(0.0, -0.5, 4.1);
        assert!(!s.air.choking(s.cabin, at));
        s.air.work(s.cabin, "engineer", 1.0, false, 0.9);
        assert!(s.air.choking(s.cabin, at) && !s.air.choking(s.cabin, at - DVec3::Z * 8.0));
    }

    #[test]
    fn someone_in_the_doorway_stops_it() {
        let mut s = Ship::new(0.0);
        s.ask("door_airlock");
        s.run(2.0);
        s.blocked = true;
        assert_eq!(s.ask("door_side"), Asked::Waits);
        s.run(20.0);
        assert!(s.doors.open("door_airlock") == 1.0 && s.doors.open("door_side") == 0.0 && s.air.waiting().next().is_none());
    }

    #[test]
    fn no_way_of_pressing_buttons_lets_the_air_out_of_the_ship() {
        let mut n = 7u64;
        let mut roll = |of: u64| {
            n = n.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
            (n >> 33) % of
        };
        for _ in 0..40 {
            let mut s = Ship::new(0.0);
            for _ in 0..60 {
                let doors = ["door_side", "door_airlock", "door_cargo", "door_cargo", "door_hold", "door_engineer"];
                s.ask(doors[roll(6) as usize]);
                s.blocked = roll(5) == 0;
                s.run(roll(40) as f64 / 10.0);
            }
        }
    }

    #[test]
    fn hangars_and_vantry_have_air_and_space_has_none() {
        let w = World::tamber();
        let pad = |station: u16| crate::pads(station).remove(0);
        for station in [tl_world::body::CORRIN, tl_world::body::VANTRY] {
            let p = pad(station);
            assert!(air_outside(&w, &Pose { frame: p.frame, pos: p.pos, rot: DQuat::IDENTITY }, Tick(0)) > 0.7, "{station}");
        }
        let out = Pose { frame: FrameId::Body(tl_world::body::CORRIN), pos: DVec3::new(0.0, 60.0, -2_000.0), rot: DQuat::IDENTITY };
        assert_eq!(air_outside(&w, &out, Tick(0)), 0.0);
    }
}
