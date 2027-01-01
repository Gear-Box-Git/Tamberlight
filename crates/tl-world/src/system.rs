use std::sync::atomic::{AtomicBool, Ordering::Relaxed};
use crate::data::{Air, Body, Place, SystemData};
use crate::noise::smoothstep;
use crate::ground::Cover;
use crate::works::Works;
use crate::{ground, weather, Env, Environment};
use glam::{DMat3, DQuat, DVec3};
use std::f64::consts::TAU;
use std::sync::atomic::{AtomicU64, Ordering};
use tl_core::{FrameId, Pose, Tick, Velocity, TICK_DT};

/// Ids from `data/world/system.ron`.
pub mod body {
    pub const TAMBER: u16 = 0;
    pub const ONDRA: u16 = 1;
    pub const ORU: u16 = 2;
    pub const SILL: u16 = 3;
    pub const HALE: u16 = 4;
    /// Hub and docking arms, which do not turn.
    pub const CORRIN: u16 = 5;
    /// The turning rim.
    pub const CORRIN_RIM: u16 = 6;
    pub const VANTRY: u16 = 7;
}

/// Whether the outposts are in the world this program plays in. The server program puts them there; a test has to ask.
static OUTPOSTS: AtomicBool = AtomicBool::new(false);

/// Puts the outposts in the world, or takes them out. A server does this once, before its game
/// opens; a client does it whenever it joins one, and then makes its [`World::current`] again.
pub fn set_outposts(open: bool) {
    OUTPOSTS.store(open, Relaxed);
}

pub fn outposts_open() -> bool {
    OUTPOSTS.load(Relaxed)
}

/// Where a body is before its own turning, and what it is carried by.
#[derive(Clone, Copy)]
struct Seat {
    parent: Option<usize>,
    pos: DVec3,
    rot: DQuat,
    /// Radians per second about its own +Y.
    spin: f64,
    phase: f64,
}

pub struct World {
    /// Tells this world from any other in [`remembered`].
    key: u64,
    data: SystemData,
    seats: Vec<Seat>,
    /// Ground reshaped for sites. Empty in the shipped world.
    works: Vec<Works>,
    /// Empty unless someone calls `open_caves`.
    pub(crate) caves: std::sync::OnceLock<std::sync::Arc<crate::cave::Caves>>,
    /// Empty unless someone calls `open_belt`.
    pub(crate) belt: std::sync::OnceLock<crate::belt::Belt>,
}

/// Everything in a tick asks where the same few bodies are, thousands of times over, so each
/// thread keeps the latest answers. Each has one place it can be, and new ones replace old.
const SLOTS: usize = 128;
type Slots<T> = std::cell::RefCell<Vec<Option<((u64, u16, u64), T)>>>;

fn remembered<T: Copy>(slots: &'static std::thread::LocalKey<Slots<T>>, key: (u64, u16, u64), work: impl FnOnce() -> T) -> T {
    let slot = (key.2.wrapping_mul(37) as usize).wrapping_add(key.1 as usize) % SLOTS;
    // Not held while working, since a velocity asks for poses.
    if let Some(found) = slots.with_borrow(|s| s.get(slot).copied().flatten()).filter(|(k, _)| *k == key) {
        return found.1;
    }
    let answer = work();
    slots.with_borrow_mut(|s| {
        s.resize(SLOTS, None);
        s[slot] = Some((key, answer));
    });
    answer
}

fn v((x, y, z): (f64, f64, f64)) -> DVec3 {
    DVec3::new(x, y, z)
}

fn read(text: &str) -> Result<SystemData, String> {
    let options = ron::Options::default().with_default_extension(ron::extensions::Extensions::IMPLICIT_SOME);
    options.from_str(text).map_err(|e| e.to_string())
}

/// Body, latitude and longitude of everything built on a moon.
pub(crate) fn settled() -> Vec<(u16, f64, f64)> {
    let texts = [include_str!("../../../data/world/system.ron"), include_str!("../../../data/world/sites.ron")];
    let bodies = texts.into_iter().flat_map(|t| read(t).expect("built-in world data is valid").bodies);
    bodies.filter_map(|b| if let Place::Ground { body, lat, lon, .. } = b.place { Some((body, lat, lon)) } else { None }).collect()
}

impl Default for World {
    fn default() -> Self {
        Self::tamber()
    }
}

impl World {
    /// The shipped system, built into the program.
    pub fn tamber() -> Self {
        Self::from_ron(include_str!("../../../data/world/system.ron")).expect("built-in world data is valid")
    }

    /// The world this program plays in: with caves, the belt, and outposts if they are open.
    pub fn current() -> Self {
        // Working out where cave walls meet the ground takes a second or two, so it is done once. No
        // site reshapes the ground near a cave, so it is the same with and without outposts.
        static CAVES: std::sync::OnceLock<std::sync::Arc<crate::cave::Caves>> = std::sync::OnceLock::new();
        let world = if outposts_open() { Self::with_sites() } else { Self::tamber() };
        let caves = CAVES.get_or_init(|| std::sync::Arc::new(crate::cave::Caves::built_in(&world)));
        let _ = world.caves.set(caves.clone());
        world.open_belt();
        world
    }

    /// The shipped system plus every outpost in `data/world/sites.ron`, each a frame of its own,
    /// with the ground made level under it. Tests that do not ask for them do without.
    pub fn with_sites() -> Self {
        let mut data = read(include_str!("../../../data/world/system.ron")).expect("built-in world data is valid");
        data.bodies.extend(read(include_str!("../../../data/world/sites.ron")).expect("built-in site data is valid").bodies);
        Self::new(data).expect("built-in site data is valid")
    }

    pub fn from_ron(text: &str) -> Result<Self, String> {
        Self::new(read(text)?)
    }

    fn new(data: SystemData) -> Result<Self, String> {
        let mut works = Vec::new();
        let mut seats: Vec<Seat> = Vec::new();
        for (i, b) in data.bodies.iter().enumerate() {
            if b.id as usize != i {
                return Err(format!("{}: ids must count up from 0, expected {i}", b.name));
            }
            // Parents must come first, so a chain always ends.
            let earlier = |id: u16| {
                if (id as usize) < i { Ok(id as usize) } else { Err(format!("{}: body {id} must be listed first", b.name)) }
            };
            let (parent, pos, rot) = match b.place {
                Place::Fixed { pos, pole } => (None, v(pos), DQuat::from_rotation_arc(DVec3::Y, v(pole).normalize())),
                Place::Near { body, pos } => (None, seats[earlier(body)?].pos + v(pos), DQuat::IDENTITY),
                Place::Facing { pos, body } => {
                    let to = seats[earlier(body)?].pos - v(pos);
                    (None, v(pos), DQuat::from_rotation_arc(DVec3::Y, to.normalize()))
                }
                Place::On { body, pos } => (Some(earlier(body)?), v(pos), DQuat::IDENTITY),
                Place::Ground { body, lat, lon, elevation, heading } => {
                    let parent = earlier(body)?;
                    let up = ground::direction(lat, lon);
                    let (east, north) = ground::compass(up);
                    let level = DQuat::from_mat3(&DMat3::from_cols(east, up, -north));
                    let rot = level * DQuat::from_rotation_y(-heading.to_radians());
                    let site = Works::new(&data.bodies[parent], b, up, rot, elevation);
                    let elevation = site.elevation;
                    if !b.level.is_empty() {
                        works.push(site);
                    }
                    (Some(parent), up * (data.bodies[parent].radius + elevation), rot)
                }
            };
            let spin = if b.day > 0.0 { TAU / b.day } else { 0.0 };
            seats.push(Seat { parent, pos, rot, spin, phase: b.phase.to_radians() });
        }
        for s in &data.storms {
            if data.bodies.get(s.body as usize).is_none() {
                return Err(format!("storm on unknown body {}", s.body));
            }
        }
        static WORLDS: AtomicU64 = AtomicU64::new(1);
        Ok(Self { key: WORLDS.fetch_add(1, Ordering::Relaxed), data, seats, works, caves: Default::default(), belt: Default::default() })
    }

    pub fn bodies(&self) -> &[Body] {
        &self.data.bodies
    }

    pub fn body(&self, id: u16) -> Option<&Body> {
        self.data.bodies.get(id as usize)
    }

    /// The site a scene in `client/assets/places` stands on. `None` without sites.
    pub fn site(&self, scene: &str) -> Option<&Body> {
        self.data.bodies.iter().find(|b| b.scene.as_deref() == Some(scene))
    }

    /// Where a body that does not turn stands in whatever carries it: a moon, or the system.
    /// That never changes, so it finds what is near without working out where everything is.
    pub fn anchor(&self, id: u16) -> Option<Pose> {
        let s = self.seats.get(id as usize).filter(|s| s.spin == 0.0)?;
        let frame = s.parent.map_or(FrameId::System, |p| FrameId::Body(p as u16));
        Some(Pose { frame, pos: s.pos, rot: s.rot * DQuat::from_rotation_y(s.phase) })
    }

    /// Height and cover of the ground with sites worked into it. `None` for bodies without ground.
    pub(crate) fn land(&self, b: &Body, dir: DVec3, spacing: f64) -> Option<(f64, Cover)> {
        let (h, cover) = ground::land(b.ground?, b.radius, dir, spacing);
        Some(match self.works.iter().find_map(|w| w.shape(b, dir, h)) {
            Some((h, kept)) => (h, Cover { scrub: cover.scrub * kept, ..cover }),
            None => (h, cover),
        })
    }

    /// Whether a place is on ground cleared for a site.
    pub(crate) fn cleared(&self, b: &Body, dir: DVec3) -> bool {
        self.works.iter().any(|w| w.shape(b, dir, 0.0).is_some_and(|(_, kept)| kept < 0.5))
    }

    /// Tells this world from every other one made so far.
    pub(crate) fn key(&self) -> u64 {
        self.key
    }

    /// Sites whose ground reaches within `reach` metres of a place on the ground.
    pub(crate) fn works_near(&self, b: &Body, dir: DVec3, reach: f64) -> bool {
        self.works.iter().any(|w| w.body == b.id && w.up.dot(dir) > ((w.reach + reach) / b.radius).min(3.0).cos())
    }

    pub(crate) fn storms(&self) -> &[crate::data::Storm] {
        &self.data.storms
    }

    /// Like [`Environment::body_pose`], for drawing between ticks.
    pub fn body_pose_at(&self, id: u16, seconds: f64) -> Pose {
        let mut pose = Pose { frame: FrameId::System, pos: DVec3::ZERO, rot: DQuat::IDENTITY };
        let mut next = self.seats.get(id as usize);
        while let Some(s) = next {
            // Whole turns are dropped first, so long uptimes stay exact.
            let turn = if s.spin > 0.0 { (seconds % (TAU / s.spin)) * s.spin } else { 0.0 };
            let here = Pose { frame: FrameId::System, pos: s.pos, rot: s.rot * DQuat::from_rotation_y(turn + s.phase) };
            pose = pose.out_of(&here);
            next = s.parent.map(|p| &self.seats[p]);
        }
        pose
    }

    /// Velocity of a body's origin and its turning, in system axes.
    pub fn body_velocity(&self, id: u16, tick: Tick) -> Velocity {
        thread_local!(static SPEEDS: Slots<Velocity> = const { Slots::new(Vec::new()) });
        remembered(&SPEEDS, (self.key, id, tick.0), || self.find_velocity(id, tick))
    }

    fn find_velocity(&self, id: u16, tick: Tick) -> Velocity {
        let mut total = Velocity::default();
        let mut next = self.seats.get(id as usize).map(|s| (id, s));
        let origin = self.body_pose(id, tick).pos;
        while let Some((at, s)) = next {
            let pose = self.body_pose(at, tick);
            let turning = pose.up() * s.spin;
            total.angular += turning;
            total.linear += turning.cross(origin - pose.pos);
            next = s.parent.map(|p| (p as u16, &self.seats[p]));
        }
        total
    }

    /// Moves a pose and its velocity from one frame to another without changing the real motion.
    /// Returns `None` for ship interiors, which only the server knows about.
    pub fn change_frame(&self, pose: &Pose, vel: &Velocity, to: FrameId, tick: Tick) -> Option<(Pose, Velocity)> {
        if pose.frame == to {
            return Some((*pose, *vel));
        }
        let frame = |f: FrameId| match f {
            FrameId::System => Some((Pose { frame: FrameId::System, pos: DVec3::ZERO, rot: DQuat::IDENTITY }, Velocity::default())),
            FrameId::Body(id) if (id as usize) < self.seats.len() => Some((self.body_pose(id, tick), self.body_velocity(id, tick))),
            _ => None,
        };
        let ((from, from_v), (into, into_v)) = (frame(pose.frame)?, frame(to)?);
        // Close frames share a parent, so subtract origins first to keep precision.
        let arm = from.rot * pose.pos;
        let linear = from.rot * vel.linear + from_v.linear + from_v.angular.cross(arm);
        let angular = from.rot * vel.angular + from_v.angular;
        let offset = (from.pos - into.pos) + arm;
        let inv = into.rot.inverse();
        Some((
            Pose { frame: to, pos: inv * offset, rot: inv * from.rot * pose.rot },
            Velocity {
                linear: inv * (linear - into_v.linear - into_v.angular.cross(offset)),
                angular: inv * (angular - into_v.angular),
            },
        ))
    }

    /// The moon (or giant) whose air or pull reaches a system position, if any.
    pub fn nearest_body(&self, system_pos: DVec3, tick: Tick) -> Option<u16> {
        self.data.bodies.iter().find_map(|b| {
            let reach = b.radius + b.gravity?.zero_at;
            (self.body_pose(b.id, tick).pos.distance_squared(system_pos) < reach * reach).then_some(b.id)
        })
    }

    /// Unit direction from a body to the star, in that body's own frame.
    pub fn sun_direction(&self, id: u16, tick: Tick) -> DVec3 {
        let pose = self.body_pose(id, tick);
        (pose.rot.inverse() * (self.body_pose(body::TAMBER, tick).pos - pose.pos)).normalize_or(DVec3::Y)
    }

    fn sample_near(&self, b: &Body, p: DVec3, tick: Tick, windy: bool) -> Env {
        let r = p.length();
        let altitude = r - b.radius;
        let mut env = Env::default();
        if r < 1.0 {
            return env;
        }
        let up = p / r;
        if let Some(g) = b.gravity {
            let pull = g.surface * (b.radius / r).powi(2) * (1.0 - smoothstep(g.full_to, g.zero_at, altitude));
            env.gravity = -up * pull;
        }
        if let Some(air) = b.air.filter(|a| altitude < a.top) {
            let sun = self.sun_direction(b.id, tick);
            (env.pressure, env.temperature, env.air_density) = column(&air, b.gravity.map_or(1.0, |g| g.surface), altitude, up.dot(sun));
            if windy {
                env.wind = weather::wind(self, b, &air, p, tick);
                if let Some(caves) = self.caves() {
                    env.wind *= caves.wind(self, b.id, p);
                }
            }
        }
        env
    }
}

/// Pressure, temperature and density at a height, balanced so each layer carries the one above.
fn column(air: &Air, g: f64, altitude: f64, sun: f64) -> (f64, f64, f64) {
    let at = |h: f64| (air.temperature - air.lapse * h).max(air.floor_temperature);
    let pressure = if air.lapse > 0.0 {
        let bend = (air.temperature - air.floor_temperature) / air.lapse;
        let low = altitude.min(bend);
        let p = air.pressure * (at(low) / air.temperature).powf(g / (air.gas * air.lapse));
        p * (-(altitude - low) * g / (air.gas * air.floor_temperature)).exp()
    } else {
        air.pressure * (-altitude * g / (air.gas * air.temperature)).exp()
    };
    let fade = 1.0 - smoothstep(air.fade_from, air.top, altitude);
    let swing = air.day_swing * (sun * 1.2).clamp(-1.0, 1.0) * (-altitude.max(0.0) / 3000.0).exp();
    let temperature = at(altitude) + swing;
    let pressure = pressure * fade;
    (pressure, temperature, pressure / (air.gas * temperature))
}

impl World {
    /// Gravity and air as [`Environment::sample`] gives them, but as if no wind blew, which is what
    /// takes longest to work out.
    pub fn calm(&self, pose: &Pose, tick: Tick) -> Env {
        self.sampled(pose, tick, false)
    }

    fn sampled(&self, pose: &Pose, tick: Tick, windy: bool) -> Env {
        let still = Velocity::default();
        let (id, in_body) = match pose.frame {
            FrameId::Interior(_) | FrameId::Beside(_) => return Env::default(),
            FrameId::Body(id) if self.body(id).is_none() => return Env::default(),
            FrameId::Body(id) if self.data.bodies[id as usize].gravity.is_some() => (id, *pose),
            _ => {
                let Some((sys, _)) = self.change_frame(pose, &still, FrameId::System, tick) else { return Env::default() };
                match self.nearest_body(sys.pos, tick) {
                    Some(id) => {
                        let Some((p, _)) = self.change_frame(pose, &still, FrameId::Body(id), tick) else { return Env::default() };
                        (id, p)
                    }
                    None => (body::TAMBER, sys),
                }
            }
        };
        let mut env = self.sample_near(&self.data.bodies[id as usize], in_body.pos, tick, windy);

        // Express it in the caller's frame.
        let from = self.body_pose(id, tick);
        let (into, turning) = match pose.frame {
            FrameId::Body(own) => (self.body_pose(own, tick), self.body_velocity(own, tick)),
            _ => (Pose { frame: FrameId::System, pos: DVec3::ZERO, rot: DQuat::IDENTITY }, still),
        };
        let inv = into.rot.inverse();
        env.gravity = inv * (from.rot * env.gravity);
        if env.air_density > 0.0 {
            let ground = self.body_velocity(id, tick);
            let offset = in_body.pos;
            let air = from.rot * env.wind + ground.linear + ground.angular.cross(from.rot * offset);
            let place = (from.pos - into.pos) + from.rot * offset;
            env.wind = inv * (air - turning.linear - turning.angular.cross(place));
            if pose.frame == FrameId::System {
                // Turns with the ground inside the air, and eases off near the top of it.
                let top = self.data.bodies[id as usize].air.map_or(1.0, |a| a.top);
                let altitude = offset.length() - self.data.bodies[id as usize].radius;
                env.rest = (ground.linear + ground.angular.cross(from.rot * offset)) * (1.0 - smoothstep(top * 0.6, top, altitude));
            }
        }
        if let FrameId::Body(own) = pose.frame {
            env.frame_spin = inv * turning.angular;
            // Outward push from every turning frame this one rides on.
            let here = into.pos + into.rot * pose.pos;
            let mut at = Some(own as usize);
            while let Some(i) = at {
                let carrier = self.body_pose(i as u16, tick);
                let axis = carrier.up();
                let arm = here - carrier.pos;
                env.gravity += inv * ((arm - axis * arm.dot(axis)) * self.seats[i].spin.powi(2));
                at = self.seats[i].parent;
            }
        }
        env
    }
}

impl Environment for World {
    fn sample(&self, pose: &Pose, tick: Tick) -> Env {
        self.sampled(pose, tick, true)
    }

    fn height(&self, body: u16, dir: DVec3) -> f64 {
        self.body(body).and_then(|b| self.land(b, dir, 0.1)).map_or(0.0, |l| l.0)
    }

    fn body_pose(&self, body: u16, tick: Tick) -> Pose {
        thread_local!(static POSES: Slots<Pose> = const { Slots::new(Vec::new()) });
        // Whole ticks per turn when the day divides evenly, so the angle never drifts.
        remembered(&POSES, (self.key, body, tick.0), || self.body_pose_at(body, tick.0 as f64 * TICK_DT))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn remembered_places_are_the_right_ones() {
        let (a, b) = (World::tamber(), World::with_sites());
        // Many more moments and bodies than there is room to remember, in a jumbled order.
        for i in 0..20_000u64 {
            let (world, tick) = (if i % 3 == 0 { &a } else { &b }, Tick(i.wrapping_mul(7919) % 400));
            let id = (i % world.bodies().len() as u64) as u16;
            assert_eq!(world.body_pose(id, tick), world.body_pose_at(id, tick.0 as f64 * TICK_DT));
            assert_eq!(world.body_velocity(id, tick), world.find_velocity(id, tick));
        }
    }

    #[test]
    fn no_site_reshapes_the_ground_near_a_cave() {
        // `World::current` shares one set of caves on the strength of this.
        let world = World::with_sites();
        for c in world.open_caves().all() {
            let b = world.body(c.on).unwrap();
            assert!(!world.works_near(b, c.body(DVec3::ZERO).normalize(), c.reach + 50.0), "{}", c.name);
        }
    }
}
