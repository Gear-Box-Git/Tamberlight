//! Buildings: solid boxes, doors and lifts, read from the file each place's builder writes.

use glam::{DQuat, DVec3};
use serde::Deserialize;
use tl_core::Pose;

/// One `client/assets/places/<name>.ron`. Everything is in the place's own frame.
#[derive(Clone, Debug, Deserialize)]
pub struct Place {
    pub name: String,
    pub colliders: Vec<Block>,
    pub points: Vec<Point>,
    pub spawns: Vec<Spawn>,
    pub volumes: Vec<Volume>,
    /// Flat pieces of wall, floor and shut door that nobody can see through anywhere, facing along
    /// their own Z. Files built before these were worked out have none.
    #[serde(default)]
    pub opaque: Vec<Block>,
    /// For a piece of a turning wheel: how far the axle is over the floor. 0 for everywhere that is level.
    #[serde(default)]
    pub round: f64,
}

impl Place {
    /// Turns somebody who stands at `at` from the place's own up to theirs: on a wheel, up is towards the axle.
    pub fn tilt(&self, at: DVec3) -> DQuat {
        tilt(self.round, at)
    }
}

/// [`Place::tilt`], for a place whose axle is `round` over the floor.
pub fn tilt(round: f64, at: DVec3) -> DQuat {
    if round > 0.0 { DQuat::from_rotation_x(-f64::atan2(at.z, round - at.y)) } else { DQuat::IDENTITY }
}

/// A solid box.
#[derive(Clone, Debug, Deserialize)]
pub struct Block {
    #[serde(deserialize_with = "vec3")]
    pub at: DVec3,
    #[serde(deserialize_with = "vec3")]
    pub half: DVec3,
    #[serde(deserialize_with = "quat")]
    pub rot: DQuat,
    /// Moves with this door or lift.
    pub point: Option<String>,
}

/// A crate whose underside has its middle at `pose`, with sides this long.
pub fn crate_block(pose: &Pose, edge: f64) -> Block {
    box_block(pose, DVec3::splat(edge))
}

/// A box of this size whose underside has its middle at `pose`.
pub fn box_block(pose: &Pose, size: DVec3) -> Block {
    Block { at: pose.pos + pose.up() * size.y * 0.5, half: size * 0.5, rot: pose.rot, point: None }
}

/// Something to use: a door, lift, seat, bed or terminal.
#[derive(Clone, Debug, Deserialize)]
pub struct Point {
    pub name: String,
    pub kind: String,
    /// Where to stand to use it, and how near.
    #[serde(deserialize_with = "vec3")]
    pub at: DVec3,
    pub radius: f64,
    /// Degrees about +Y.
    pub yaw: f64,
    /// The hinge, for things that turn.
    #[serde(deserialize_with = "vec3")]
    pub origin: DVec3,
    /// How far it slides, and how many degrees it turns about +Y, when fully open.
    #[serde(deserialize_with = "vec3")]
    pub travel: DVec3,
    pub turn: f64,
    /// Time to open fully.
    pub seconds: f64,
    /// A lift's floors, lowest `open` first, in the words on its buttons.
    #[serde(default)]
    pub stops: Vec<String>,
    /// Where a lift's buttons are.
    #[serde(default)]
    pub panels: Vec<Panel>,
}

/// Buttons of a lift: on a wall of the car, or at one of its landings.
#[derive(Clone, Debug, Deserialize)]
pub struct Panel {
    /// The middle of it, while the lift is at 0.
    #[serde(deserialize_with = "vec3")]
    pub at: DVec3,
    /// The way it faces, degrees about +Y from +Z.
    pub yaw: f64,
    /// Goes up and down with the car.
    pub rides: bool,
    /// The floor each button is for, from the lowest, by place in `stops`.
    pub buttons: Vec<u8>,
}

/// From somebody's feet to a lift's buttons, measured along the floor, metres.
pub const BUTTON_REACH: f64 = 1.6;

#[derive(Clone, Debug, Deserialize)]
pub struct Spawn {
    pub name: String,
    #[serde(deserialize_with = "vec3")]
    pub at: DVec3,
    /// Degrees about +Y.
    pub yaw: f64,
}

/// An upright box of space that means something.
#[derive(Clone, Debug, Deserialize)]
pub struct Volume {
    pub name: String,
    pub kind: String,
    #[serde(deserialize_with = "vec3")]
    pub at: DVec3,
    #[serde(deserialize_with = "vec3")]
    pub half: DVec3,
    /// m/s², for gravity volumes.
    #[serde(deserialize_with = "vec3")]
    pub down: DVec3,
}

fn vec3<'de, D: serde::Deserializer<'de>>(d: D) -> Result<DVec3, D::Error> {
    <(f64, f64, f64)>::deserialize(d).map(DVec3::from)
}

fn quat<'de, D: serde::Deserializer<'de>>(d: D) -> Result<DQuat, D::Error> {
    // The files round to six places.
    <(f64, f64, f64, f64)>::deserialize(d).map(|(x, y, z, w)| DQuat::from_xyzw(x, y, z, w).normalize())
}

impl Volume {
    pub fn holds(&self, pos: DVec3) -> bool {
        (pos - self.at).abs().cmple(self.half).all()
    }
}

impl Spawn {
    pub fn rot(&self) -> DQuat {
        DQuat::from_rotation_y(self.yaw.to_radians())
    }
}

impl Block {
    /// Height of the top of the box straight above or below a spot, if it is over or under it.
    pub fn top(&self, x: f64, z: f64) -> Option<f64> {
        let inv = self.rot.inverse();
        let (from, up) = (inv * (DVec3::new(x, self.at.y, z) - self.at), inv * DVec3::Y);
        let (mut enter, mut leave) = (f64::MIN, f64::MAX);
        for i in 0..3 {
            if up[i].abs() < 1e-9 {
                if from[i].abs() > self.half[i] {
                    return None;
                }
                continue;
            }
            let (a, b) = ((-self.half[i] - from[i]) / up[i], (self.half[i] - from[i]) / up[i]);
            enter = enter.max(a.min(b));
            leave = leave.min(a.max(b));
        }
        (enter <= leave).then_some(self.at.y + leave)
    }
    /// The nearest point of the box to `pos`, and the way out if `pos` is inside.
    pub fn nearest(&self, pos: DVec3) -> Nearest {
        let local = self.rot.inverse() * (pos - self.at);
        let held = local.clamp(-self.half, self.half);
        if held != local {
            return Nearest::Outside(self.at + self.rot * held);
        }
        let room = self.half - local.abs();
        let axis = room.min_position();
        let mut way = DVec3::ZERO;
        way[axis] = if local[axis] < 0.0 { -1.0 } else { 1.0 };
        Nearest::Inside { normal: self.rot * way, depth: room[axis] }
    }
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Nearest {
    Outside(DVec3),
    Inside { normal: DVec3, depth: f64 },
}

impl Point {
    pub fn moves(&self) -> bool {
        // A ladder's travel is the way it takes you.
        self.kind != "ladder" && (self.travel != DVec3::ZERO || self.turn != 0.0)
    }
    /// Where a block belonging to this point is when it is `open` of the way, 0..=1.
    pub fn moved(&self, block: &Block, open: f64) -> Block {
        let turn = DQuat::from_rotation_y((self.turn * open).to_radians());
        let at = self.origin + turn * (block.at - self.origin) + self.travel * open;
        Block { at, rot: (turn * block.rot).normalize(), ..block.clone() }
    }
}

impl Place {
    pub fn from_ron(text: &str) -> Result<Self, String> {
        let options = ron::Options::default();
        let place: Self = options.from_str(text).map_err(|e| e.to_string())?;
        for b in &place.colliders {
            if b.half.min_element() <= 0.0 || !b.rot.is_finite() {
                return Err(format!("{}: a solid box at {} has no size", place.name, b.at));
            }
            if let Some(name) = b.point.as_ref().filter(|n| place.point(n).is_none_or(|p| !p.moves())) {
                return Err(format!("{}: a solid box belongs to {name}, which does not move", place.name));
            }
        }
        for (i, p) in place.points.iter().enumerate() {
            if p.moves() && p.seconds <= 0.0 {
                return Err(format!("{}: {} moves but takes no time", place.name, p.name));
            }
            if place.points[..i].iter().any(|q| q.name == p.name) {
                return Err(format!("{}: {} is there twice", place.name, p.name));
            }
        }
        Ok(place)
    }

    pub fn point(&self, name: &str) -> Option<&Point> {
        self.points.iter().find(|p| p.name == name)
    }
    /// Everything that moves when this is used. Leaves of one door share the spot they are used
    /// from.
    pub fn leaves<'a>(&'a self, p: &'a Point) -> impl Iterator<Item = &'a Point> + 'a {
        self.points.iter().filter(move |q| q.moves() && q.kind == p.kind && q.at == p.at)
    }
    /// The lift a landing door (`door_lift*`) opens onto, and where the lift must be, 0 or 1.
    pub fn landing(&self, door: &Point) -> Option<(&Point, f64)> {
        if !door.name.starts_with("door_lift") {
            return None;
        }
        let floors = self.points.iter().filter(|p| p.kind == "lift").flat_map(|l| [(l, 0.0), (l, 1.0)]);
        let far = |(l, floor): &(&Point, f64)| (l.origin + l.travel * *floor).distance_squared(door.at);
        floors.min_by(|a, b| far(a).total_cmp(&far(b)))
    }
    /// The lift a button belongs to, and the floor it is for. Button 1 of `lift_a` is called `lift_a:1`.
    pub fn button(&self, name: &str) -> Option<(&Point, u8)> {
        let (lift, floor) = name.split_once(':')?;
        let (lift, floor) = (self.point(lift).filter(|p| p.kind == "lift" && p.moves())?, floor.parse().ok()?);
        (floor <= 1).then_some((lift, floor))
    }
    pub fn spawn(&self, name: &str) -> Option<&Spawn> {
        self.spawns.iter().find(|s| s.name == name)
    }
    /// Whether somewhere in space has air here: in rooms and over powered floors, but not in the torn rooms of a wreck.
    pub fn keeps_air(&self, at: DVec3) -> bool {
        let within = |kind: &str| self.volumes.iter().any(|v| v.kind == kind && v.holds(at));
        (within("gravity") || within("interior")) && !within("torn")
    }
    /// Where people are indoors, and the open floor of a hall that has no walls round it.
    pub fn halls(&self) -> impl Iterator<Item = &Volume> + '_ {
        self.volumes("interior").chain(self.volumes("hall"))
    }
    pub fn volumes(&self, kind: &str) -> impl Iterator<Item = &Volume> + '_ {
        let kind = kind.to_owned();
        self.volumes.iter().filter(move |v| v.kind == kind)
    }
}

/// The doors and lifts of one place, as they stand now. Server and client each keep one.
#[derive(Clone, Debug, Default)]
pub struct Doors(std::collections::BTreeMap<String, Door>, Vec<Call>);

/// Somebody pressed a button of a lift, which stays lit until the lift is there.
#[derive(Clone, Debug)]
struct Call {
    lift: String,
    floor: u8,
    /// How long the lift still waits before it leaves for it, seconds.
    wait: f64,
    tries: u32,
}

impl Call {
    fn name(&self) -> String {
        format!("{}:{}", self.lift, self.floor)
    }
}

/// A lift stands open this long before it leaves for the next floor somebody has called it to, seconds.
const LINGERS: f64 = 5.0;
/// After so many starts with somebody in the doorway, or under the car, the button goes out.
const TRIES: u32 = 6;

#[derive(Clone, Copy, Debug, Default, PartialEq)]
struct Door {
    open: f64,
    /// 0 or 1.
    heading: f64,
}

impl Doors {
    pub fn open(&self, point: &str) -> f64 {
        self.0.get(point).map_or(0.0, |d| d.open)
    }
    /// Where it is going, 0 or 1. For a button of a lift, whether it is lit.
    pub fn heading(&self, point: &str) -> f64 {
        if point.contains(':') {
            return f64::from(u8::from(self.1.iter().any(|c| c.name() == point)));
        }
        self.0.get(point).map_or(0.0, |d| d.heading)
    }
    fn turn(&mut self, place: &Place, p: &Point, heading: f64, told: &mut Vec<String>) {
        for leaf in place.leaves(p) {
            let d = self.0.entry(leaf.name.clone()).or_default();
            if d.heading != heading {
                d.heading = heading;
                told.push(leaf.name.clone());
            }
        }
    }
    /// Someone uses a door or lift: it goes the other way, half way there or not. Using a landing
    /// door calls the lift if it is elsewhere. Returns whatever has a new heading.
    pub fn use_point(&mut self, place: &Place, name: &str) -> Vec<String> {
        let mut told = Vec::new();
        let Some(p) = place.point(name).filter(|p| p.moves()) else { return told };
        match place.landing(p) {
            Some((lift, floor)) if (self.open(&lift.name), self.heading(&lift.name)) != (floor, floor) => {
                return self.press(place, lift, floor as u8);
            }
            _ if p.kind == "lift" => {
                self.1.retain(|c| c.lift != p.name);
                self.start_lift(place, p, 1.0 - self.heading(name), &mut told);
            }
            _ => self.turn(place, p, 1.0 - self.heading(name), &mut told),
        }
        told
    }
    /// Someone presses a button of a lift. One that is there opens its door. One that stands elsewhere comes at
    /// once, and one on its way with other people first takes them where they are going.
    pub fn press(&mut self, place: &Place, lift: &Point, floor: u8) -> Vec<String> {
        let mut told = Vec::new();
        let (to, d) = (f64::from(floor), self.0.get(&lift.name).copied().unwrap_or_default());
        if (d.open, d.heading) == (to, to) {
            for door in place.points.iter().filter(|q| place.landing(q).is_some_and(|(l, f)| l.name == lift.name && f == to)) {
                self.turn(place, door, 1.0, &mut told);
            }
        } else if !self.1.iter().any(|c| c.lift == lift.name && c.floor == floor) {
            let call = Call { lift: lift.name.clone(), floor, wait: LINGERS, tries: 1 };
            if d.open == d.heading && !self.1.iter().any(|c| c.lift == lift.name) {
                self.start_lift(place, lift, to, &mut told);
            }
            told.push(call.name());
            self.1.push(call);
        }
        told
    }
    /// Lifts that somebody waits for leave, and the buttons of those that have come go out.
    fn answer_calls(&mut self, place: &Place, dt: f64, told: &mut Vec<String>) {
        for mut c in std::mem::take(&mut self.1) {
            let d = self.0.get(&c.lift).copied().unwrap_or_default();
            let Some(lift) = place.point(&c.lift) else { continue };
            let there = (d.open, d.heading) == (f64::from(c.floor), f64::from(c.floor));
            if there || c.tries > TRIES {
                told.push(c.name());
                continue;
            }
            // It stands at the other floor.
            if d.open == d.heading {
                c.wait -= dt;
                if c.wait <= 0.0 {
                    (c.wait, c.tries) = (LINGERS, c.tries + 1);
                    if c.tries <= TRIES {
                        self.start_lift(place, lift, f64::from(c.floor), told);
                    }
                }
            }
            self.1.push(c);
        }
    }
    /// Opens or shuts a door, whichever way it was going.
    pub fn set(&mut self, place: &Place, name: &str, open: bool) -> Vec<String> {
        let mut told = Vec::new();
        if let Some(p) = place.point(name).filter(|p| p.moves()) {
            self.turn(place, p, f64::from(u8::from(open)), &mut told);
        }
        told
    }
    /// As `set`, but already open or shut, for loading a world.
    pub fn put(&mut self, place: &Place, name: &str, open: bool) {
        for name in self.set(place, name, open) {
            let d = self.0.entry(name).or_default();
            d.open = d.heading;
        }
    }
    /// As `put`, but part of the way.
    pub fn put_part(&mut self, place: &Place, name: &str, open: f64) {
        if let Some(p) = place.point(name).filter(|p| p.moves()) {
            for leaf in place.leaves(p) {
                self.0.entry(leaf.name.clone()).or_default().open = open.clamp(0.0, 1.0);
            }
        }
    }
    /// The lift itself waits in `step` until its landing doors have shut.
    fn start_lift(&mut self, place: &Place, lift: &Point, floor: f64, told: &mut Vec<String>) {
        self.turn(place, lift, floor, told);
        for door in place.points.iter().filter(|d| place.landing(d).is_some_and(|(l, _)| l.name == lift.name)) {
            self.turn(place, door, 0.0, told);
        }
    }
    /// Forgets doors that are no longer there.
    pub(crate) fn forget_all_but(&mut self, place: &Place) {
        self.0.retain(|name, _| place.point(name).is_some());
    }
    pub fn at_rest(&self) -> bool {
        self.1.is_empty() && self.0.values().all(|d| d.open == d.heading)
    }
    /// Every door that is open or on its way, and where it is heading.
    pub fn not_shut(&self) -> impl Iterator<Item = (&str, f64)> + '_ {
        self.0.iter().filter(|(_, d)| d.open > 0.0 || d.heading > 0.0).map(|(n, d)| (n.as_str(), d.heading))
    }
    /// What somebody who has just come has to hear, in order: where each door and lift that is not shut is heading,
    /// and before that how far it has come if it is on its way. Then the buttons that are lit.
    pub fn news(&self) -> Vec<(String, f64)> {
        let ajar = self.0.iter().filter(|(_, d)| d.open > 0.0 || d.heading > 0.0);
        let parts = ajar.flat_map(|(n, d)| {
            let part = (d.open != d.heading).then_some((n.clone(), d.open.clamp(0.001, 0.999)));
            part.into_iter().chain([(n.clone(), d.heading)])
        });
        parts.chain(self.1.iter().map(|c| (c.name(), 1.0))).collect()
    }
    /// Takes one of those in, for somebody who has just come.
    pub fn learn(&mut self, place: &Place, name: &str, open: f64) {
        let part = |x: f64| x > 0.0 && x < 1.0;
        if part(open) {
            self.put_part(place, name, open);
        } else if part(self.open(name)) {
            self.set(place, name, open > 0.5);
        } else {
            self.put(place, name, open > 0.5);
        }
    }
    /// One tick. `blocked` says whether something is in the way of a box's next position. Then a
    /// door opens again, and a lift coming down goes back up. Returns whatever has a new heading,
    /// so that everyone can be told.
    pub fn step(&mut self, place: &Place, dt: f64, blocked: impl Fn(&Block) -> bool) -> Vec<String> {
        let mut told = Vec::new();
        self.answer_calls(place, dt, &mut told);
        let moving: Vec<&Point> = self.0.iter().filter(|(_, d)| d.open != d.heading).filter_map(|(n, _)| place.point(n)).collect();
        for p in moving {
            let d = self.0[&p.name];
            let lift = p.kind == "lift";
            let mut landings = place.points.iter().filter(|q| lift && place.landing(q).is_some_and(|(l, _)| l.name == p.name));
            if landings.clone().any(|q| self.open(&q.name) > 0.0) {
                // Someone is standing in the landing door, so the lift stays where it is.
                if landings.clone().any(|q| self.heading(&q.name) > 0.0) {
                    self.turn(place, p, d.open.round(), &mut told);
                }
                continue;
            }
            let by = dt / p.seconds;
            let up = d.heading > d.open;
            let next = if up { (d.open + by).min(1.0) } else { (d.open - by).max(0.0) };
            let checked = if lift { (p.travel.y > 0.0) != up } else { !up };
            if checked && place.colliders.iter().any(|b| b.point.as_ref() == Some(&p.name) && blocked(&p.moved(b, next))) {
                self.turn(place, p, 1.0 - d.heading, &mut told);
                continue;
            }
            self.0.get_mut(&p.name).expect("listed above").open = next;
            if next == d.heading {
                if let Some(door) = landings.find(|q| place.landing(q).is_some_and(|(_, floor)| floor == next)) {
                    self.turn(place, door, 1.0, &mut told);
                }
            }
        }
        told
    }

    /// How fast a sliding door or lift is moving, metres a second.
    pub fn speed(&self, place: &Place, p: &Point) -> DVec3 {
        let Some(d) = self.0.get(&p.name).filter(|d| d.open != d.heading) else { return DVec3::ZERO };
        let waits = p.kind == "lift" && place.points.iter().any(|q| self.open(&q.name) > 0.0 && place.landing(q).is_some_and(|(l, _)| l.name == p.name));
        if waits { DVec3::ZERO } else { p.travel * ((d.heading - d.open).signum() / p.seconds) }
    }

    /// The boxes that move with one door or lift, where they are now.
    pub fn parts<'a>(&'a self, place: &'a Place, p: &'a Point) -> impl Iterator<Item = Block> + 'a {
        let own = place.colliders.iter().filter(move |b| b.point.as_ref() == Some(&p.name));
        own.map(move |b| p.moved(b, self.open(&p.name)))
    }

    /// Every solid box of the place, with doors and lifts where they are now.
    pub fn solid<'a>(&'a self, place: &'a Place) -> impl Iterator<Item = Block> + 'a {
        place.colliders.iter().map(|b| match b.point.as_ref().and_then(|n| place.point(n)) {
            Some(p) => p.moved(b, self.open(&p.name)),
            None => b.clone(),
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const ROOM: &str = r#"(name: "room",
        colliders: [
            (at: (0.0, 0.0, 0.0), half: (5.0, 0.5, 5.0), rot: (0.0, 0.0, 0.0, 1.0), point: None),
            (at: (1.0, 1.5, 3.0), half: (1.0, 1.0, 0.1), rot: (0.0, 0.0, 0.0, 1.0), point: Some("door_a")),
            (at: (1.0, 1.5, -3.0), half: (1.0, 1.0, 0.1), rot: (0.0, 0.0, 0.0, 1.0), point: Some("door_hinge")),
        ],
        points: [
            (name: "door_a", kind: "door", at: (1.0, 0.5, 2.0), radius: 2.0, yaw: 0.0, origin: (1.0, 0.5, 3.0), travel: (-2.0, 0.0, 0.0), turn: 0.0, seconds: 1.0),
            (name: "door_hinge", kind: "door", at: (1.0, 0.5, -2.0), radius: 2.0, yaw: 0.0, origin: (0.0, 0.5, -3.0), travel: (0.0, 0.0, 0.0), turn: 90.0, seconds: 1.0),
            (name: "seat_a", kind: "seat", at: (0.0, 0.0, 0.0), radius: 1.0, yaw: 0.0, origin: (0.0, 0.0, 0.0), travel: (0.0, 0.0, 0.0), turn: 0.0, seconds: 0.0),
        ],
        spawns: [], volumes: [(name: "g", kind: "gravity", at: (0.0, 2.0, 0.0), half: (5.0, 2.0, 5.0), down: (0.0, -9.81, 0.0))])"#;

    #[test]
    fn doors_slide_swing_and_never_shut_on_anyone() {
        let place = Place::from_ron(ROOM).unwrap();
        let mut doors = Doors::default();
        assert_eq!(doors.use_point(&place, "door_a"), ["door_a"]);
        doors.use_point(&place, "door_hinge");
        for _ in 0..15 {
            doors.step(&place, 1.0 / 30.0, |_| false);
        }
        assert!((doors.open("door_a") - 0.5).abs() < 1e-9);
        for _ in 0..30 {
            doors.step(&place, 1.0 / 30.0, |_| false);
        }
        let solid: Vec<Block> = doors.solid(&place).collect();
        assert!((solid[1].at - DVec3::new(-1.0, 1.5, 3.0)).length() < 1e-9);
        assert!((solid[2].at - DVec3::new(0.0, 1.5, -4.0)).length() < 1e-9, "{}", solid[2].at);

        // Someone stands in the doorway: it opens again and says so, every time it is tried.
        let person = DVec3::new(1.0, 1.0, 3.0);
        let in_way = |b: &Block| !matches!(b.nearest(person), Nearest::Outside(p) if p.distance(person) > 0.3);
        for _ in 0..2 {
            doors.use_point(&place, "door_a");
            let told = (0..60).filter(|_| !doors.step(&place, 1.0 / 30.0, in_way).is_empty()).count();
            assert_eq!((told, doors.open("door_a"), doors.heading("door_a")), (1, 1.0, 1.0));
        }
        doors.use_point(&place, "door_a");
        for _ in 0..40 {
            doors.step(&place, 1.0 / 30.0, |_| false);
        }
        assert_eq!(doors.not_shut().collect::<Vec<_>>(), [("door_hinge", 1.0)]);
    }

    const LIFT: &str = r#"(name: "shaft", colliders: [
            (at: (0.0, -0.1, 0.0), half: (1.0, 0.1, 1.0), rot: (0.0, 0.0, 0.0, 1.0), point: Some("lift_a")),
            (at: (0.0, 1.0, 1.1), half: (1.0, 1.0, 0.05), rot: (0.0, 0.0, 0.0, 1.0), point: Some("door_lift_low")),
            (at: (0.0, 11.0, 1.1), half: (1.0, 1.0, 0.05), rot: (0.0, 0.0, 0.0, 1.0), point: Some("door_lift_high")),
        ],
        points: [
            (name: "lift_a", kind: "lift", at: (0.0, 0.0, 0.0), radius: 2.0, yaw: 0.0, origin: (0.0, 0.0, 0.0), travel: (0.0, 10.0, 0.0), turn: 0.0, seconds: 2.0),
            (name: "door_lift_low", kind: "door", at: (0.0, 0.0, 1.1), radius: 2.0, yaw: 0.0, origin: (0.0, 0.0, 1.1), travel: (2.0, 0.0, 0.0), turn: 0.0, seconds: 1.0),
            (name: "door_lift_high", kind: "door", at: (0.0, 10.0, 1.1), radius: 2.0, yaw: 0.0, origin: (0.0, 10.0, 1.1), travel: (2.0, 0.0, 0.0), turn: 0.0, seconds: 1.0),
            (name: "bay_l", kind: "bay", at: (9.0, 0.0, 0.0), radius: 2.0, yaw: 0.0, origin: (9.0, 0.0, 0.0), travel: (0.0, 3.0, 0.0), turn: 0.0, seconds: 1.0),
            (name: "bay_r", kind: "bay", at: (9.0, 0.0, 0.0), radius: 2.0, yaw: 0.0, origin: (9.0, 0.0, 0.0), travel: (0.0, -3.0, 0.0), turn: 0.0, seconds: 1.0),
        ], spawns: [], volumes: [])"#;

    /// The rule that matters: a landing door is open only while the lift stands behind it.
    fn run(doors: &mut Doors, place: &Place, ticks: usize, blocked: impl Fn(&Block) -> bool) {
        for _ in 0..ticks {
            doors.step(place, 1.0 / 30.0, &blocked);
            for (door, floor) in [("door_lift_low", 0.0), ("door_lift_high", 1.0)] {
                assert!(doors.open(door) == 0.0 || doors.open("lift_a") == floor, "{door} opens onto the shaft");
            }
        }
    }

    #[test]
    fn landing_doors_open_only_onto_the_lift() {
        let place = Place::from_ron(LIFT).unwrap();
        let mut doors = Doors::default();
        // From above: the lift comes, then the door opens.
        assert_eq!(doors.use_point(&place, "door_lift_high"), ["lift_a", "lift_a:1"]);
        run(&mut doors, &place, 100, |_| false);
        assert_eq!((doors.open("lift_a"), doors.open("door_lift_high"), doors.open("door_lift_low")), (1.0, 1.0, 0.0));
        // Sent down with someone in the doorway: the door opens again and the lift stays.
        doors.use_point(&place, "lift_a");
        run(&mut doors, &place, 40, |b| b.point.as_deref() == Some("door_lift_high"));
        run(&mut doors, &place, 40, |_| false);
        assert_eq!((doors.open("lift_a"), doors.heading("lift_a"), doors.open("door_lift_high")), (1.0, 1.0, 1.0));
        // Someone below: it goes back up without touching them.
        doors.use_point(&place, "lift_a");
        run(&mut doors, &place, 200, |b| b.point.as_deref() == Some("lift_a") && b.at.y < 2.0);
        assert_eq!((doors.open("lift_a"), doors.open("door_lift_high")), (1.0, 1.0));
        doors.use_point(&place, "lift_a");
        run(&mut doors, &place, 130, |_| false);
        assert_eq!((doors.open("lift_a"), doors.open("door_lift_low"), doors.open("door_lift_high")), (0.0, 1.0, 0.0));
        // Pressed at every moment by two people who disagree.
        for i in 0..3000 {
            if i % 37 == 0 {
                doors.use_point(&place, ["lift_a", "door_lift_high", "door_lift_low"][i / 37 % 3]);
            }
            run(&mut doors, &place, 1, |_| i % 11 == 0);
        }
    }

    #[test]
    fn a_lift_answers_every_button_in_turn() {
        let place = Place::from_ron(LIFT).unwrap();
        let mut doors = Doors::default();
        let (lift, floor) = place.button("lift_a:1").unwrap();
        assert!(floor == 1 && ["lift_a", "lift_a:2", "door_lift_low:0", "lift_b:0"].iter().all(|n| place.button(n).is_none()));
        // At its own floor it only opens up.
        assert_eq!(doors.press(&place, lift, 0), ["door_lift_low"]);
        run(&mut doors, &place, 40, |_| false);
        assert_eq!(doors.press(&place, lift, 1), ["lift_a", "door_lift_low", "lift_a:1"]);
        assert!(doors.press(&place, lift, 1).is_empty(), "twice is no more than once");
        run(&mut doors, &place, 50, |_| false);
        assert!(doors.open("lift_a") > 0.0 && doors.open("lift_a") < 1.0);
        // Called back from below while somebody rides up: they get there first.
        assert_eq!(doors.use_point(&place, "door_lift_low"), ["lift_a:0"]);
        run(&mut doors, &place, 80, |_| false);
        assert_eq!((doors.open("lift_a"), doors.heading("lift_a:1"), doors.heading("lift_a:0")), (1.0, 0.0, 1.0));
        assert!(!doors.at_rest());
        run(&mut doors, &place, 300, |_| false);
        assert_eq!((doors.open("lift_a"), doors.open("door_lift_low"), doors.heading("lift_a:0")), (0.0, 1.0, 0.0));
        assert!(doors.at_rest());
        // Somebody in the doorway holds it up, and it leaves when they have gone.
        doors.press(&place, lift, 1);
        run(&mut doors, &place, 100, |b| b.point.as_deref() == Some("door_lift_low"));
        assert_eq!(doors.open("lift_a"), 0.0);
        run(&mut doors, &place, 400, |_| false);
        assert_eq!(doors.open("lift_a"), 1.0);
        doors.press(&place, lift, 0);
        run(&mut doors, &place, 3000, |b| b.point.as_deref() == Some("door_lift_high"));
        assert!(doors.at_rest() && doors.heading("lift_a:0") == 0.0, "it gives up in the end");
    }

    #[test]
    fn whoever_comes_part_way_finds_the_lift_part_way() {
        let place = Place::from_ron(LIFT).unwrap();
        let (mut doors, mut late) = (Doors::default(), Doors::default());
        doors.use_point(&place, "door_lift_high");
        run(&mut doors, &place, 30, |_| false);
        for (name, open) in doors.news() {
            late.learn(&place, &name, open);
        }
        assert!((doors.open("lift_a") - 0.5).abs() < 0.1 && (late.open("lift_a"), late.heading("lift_a")) == (doors.open("lift_a"), 1.0));
        run(&mut doors, &place, 200, |_| false);
        let mut late = Doors::default();
        doors.news().iter().for_each(|(name, open)| late.learn(&place, name, *open));
        assert_eq!((late.open("lift_a"), late.open("door_lift_high")), (1.0, 1.0));
    }

    #[test]
    fn leaves_of_one_door_move_together() {
        let place = Place::from_ron(LIFT).unwrap();
        let mut doors = Doors::default();
        assert_eq!(doors.use_point(&place, "bay_r"), ["bay_l", "bay_r"]);
        run(&mut doors, &place, 40, |_| false);
        assert_eq!((doors.open("bay_l"), doors.open("bay_r")), (1.0, 1.0));
    }

    #[test]
    fn nearest_point_and_way_out_of_a_turned_box() {
        let b = Block { at: DVec3::X * 10.0, half: DVec3::new(3.0, 1.0, 1.0), rot: DQuat::from_rotation_y(std::f64::consts::FRAC_PI_2), point: None };
        assert!(matches!(b.nearest(DVec3::ZERO), Nearest::Outside(p) if (p - DVec3::X * 9.0).length() < 1e-9));
        let ramp = Block { at: DVec3::ZERO, half: DVec3::new(2.0, 0.5, 2.0), rot: DQuat::from_rotation_z(std::f64::consts::FRAC_PI_4), point: None };
        assert!(ramp.top(1.0, 0.0).is_some_and(|y| (y - 1.0 - 0.5 * 2f64.sqrt()).abs() < 1e-9));
        assert_eq!((ramp.top(3.0, 0.0), ramp.top(0.0, 2.1)), (None, None));
        assert!(matches!(b.nearest(DVec3::new(9.2, 0.0, 2.0)), Nearest::Inside { normal, depth } if (normal + DVec3::X).length() < 1e-9 && (depth - 0.2).abs() < 1e-9));
    }

    #[test]
    fn bad_files_are_refused() {
        assert!(Place::from_ron(&ROOM.replace("Some(\"door_a\")", "Some(\"seat_a\")")).unwrap_err().contains("does not move"));
        let still = ROOM.replace("seconds: 1.0", "seconds: 0.0");
        assert!(Place::from_ron(&still).is_err());
        let ladders = still.replace("kind: \"door\"", "kind: \"ladder\"").replace("Some(\"door_a\")", "None").replace("Some(\"door_hinge\")", "None");
        assert!(Place::from_ron(&ladders).is_ok_and(|p| p.point("door_a").is_some_and(|l| !l.moves())));
        assert!(Place::from_ron(&ROOM.replace("(5.0, 0.5, 5.0)", "(5.0, 0.0, 5.0)")).is_err());
    }

    /// Checks whatever places have been built so far. `PLACES` can point at another folder.
    #[test]
    fn every_built_place_loads_and_its_doors_open() {
        let ours = concat!(env!("CARGO_MANIFEST_DIR"), "/../../client/assets/places");
        let Ok(files) = std::fs::read_dir(std::env::var("PLACES").unwrap_or(ours.into())) else { return };
        for path in files.map(|f| f.unwrap().path()).filter(|p| p.extension().is_some_and(|e| e == "ron")) {
            let place = Place::from_ron(&std::fs::read_to_string(&path).unwrap()).unwrap_or_else(|e| panic!("{}: {e}", path.display()));
            let mut doors = Doors::default();
            for p in place.points.iter().filter(|p| p.moves()) {
                if doors.heading(&p.name) == 1.0 {
                    continue; // its other leaf, or its lift, was used already
                }
                doors.use_point(&place, &p.name);
                let ticks = place.points.iter().map(|p| p.seconds * 30.0).fold(0.0, f64::max) as usize * 2 + 2;
                (0..ticks).for_each(|_| drop(doors.step(&place, 1.0 / 30.0, |_| false)));
                assert_eq!(doors.open(&p.name), 1.0, "{} {}", place.name, p.name);
            }
            println!("{}: {} boxes, {} doors and lifts", place.name, place.colliders.len(), doors.not_shut().count());
        }
    }
}
