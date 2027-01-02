//! Where the points of a job are, for steps such as flying through gates or scanning rocks.
//! `data/jobs/marks.ron` maps a job's key to its points. A step's points are visited in order, so how
//! many are done also says which is next. The server watches for them and the client shows them.
//! `data/jobs/twists` holds points too, one file for each kind of work: see `crate::twists`.

use crate::{outposts::Outpost, Goal, JobDef, Verb};
use glam::DVec3;
use serde::Deserialize;
use tl_core::{person::ToolHead, FrameId, Pose};

#[derive(Clone, Copy, Debug, PartialEq, Eq, Deserialize)]
pub enum By {
    /// The ship you fly goes through it.
    Ship,
    /// This head of the hand tool is held on it.
    Tool(ToolHead),
    /// Someone of the crew on foot comes near it.
    Foot,
    /// The same, with a ship of theirs standing at that port. For people who are to come aboard.
    Boarding,
    /// A ship of the crew stands at that port or outpost, wherever on it. The point only leads there.
    Landed,
}

/// Somewhere in the ship the job is flown in, whichever ship that is.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Deserialize)]
pub enum Spot {
    Hold,
    Reactor,
    Cooler,
    Engines,
    Shield,
    Air,
    Scanner,
    Galley,
    Bed,
    /// A seat that is not the pilot's, by number from 0. Small ships run out of them and use the bunk or hold.
    Seat(u8),
}

impl Spot {
    /// For `tl_sim::cabin::Cabin::spot`: words in the names of its panels or rooms, and which seat.
    pub fn find(self) -> (&'static [&'static str], Option<u8>) {
        let words: &[&str] = match self {
            Spot::Hold => &["hold"],
            Spot::Reactor => &["reactor"],
            Spot::Cooler => &["cooler"],
            Spot::Engines => &["term_engine", "bay_engine", "engine"],
            Spot::Shield => &["shield"],
            Spot::Air => &["air"],
            Spot::Scanner => &["scanner"],
            Spot::Galley => &["galley", "kitchen", "food", "mess"],
            Spot::Bed => &["bed", "medical", "bunk"],
            Spot::Seat(n) => return (&["bunk", "hold"], Some(n)),
        };
        (words, None)
    }
}

/// The sky over a point of a moon or of Ondra.
#[derive(Clone, Copy, Debug, PartialEq, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Sky {
    pub over: World,
    /// Degrees.
    pub lat: f64,
    pub lon: f64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Deserialize)]
pub enum World {
    Ondra,
    Oru,
    Sill,
    Hale,
}

impl World {
    /// Its frame, and its radius in metres. `data/world/system.ron` has both.
    fn body(self) -> (u16, f64) {
        match self {
            World::Ondra => (1, 2.0e6),
            World::Oru => (2, 2.0e5),
            World::Sill => (3, 1.25e5),
            World::Hale => (4, 9.0e4),
        }
    }
}

/// What there is to see at a point besides its marker, until it is done.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Deserialize)]
pub enum Look {
    Steam,
    Sparks,
    /// Somebody waiting on their feet, whose floor is at the point.
    Person,
    /// Somebody lying there hurt.
    Hurt,
    /// A case of goods or gear left standing, whose floor is at the point.
    Crate,
    /// A lamp on a post with a dish: what is set down, looked for or read.
    Beacon,
    /// A box on the wall or a stand with a dial and a lever, at chest height like the point itself.
    Panel,
    /// A piece of torn hull, about 2 m across.
    Scrap,
    /// A rock worth a look, knee high.
    Rock,
}

#[derive(Clone, Debug, PartialEq, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Mark {
    /// Index of the step it belongs to.
    pub step: u8,
    pub by: By,
    pub near: Near,
    /// Metres from the middle of that place, in its own axes. In a town, Y is up.
    pub at: (f64, f64, f64),
    /// How near counts, metres.
    pub radius: f64,
    /// How long it takes, inside the radius all the while.
    #[serde(default)]
    pub seconds: f64,
    /// What it adds to the step, such as kilograms.
    #[serde(default = "one")]
    pub counts: u32,
    #[serde(default)]
    pub look: Option<Look>,
    /// On the way here from the point before, a ship higher than this is seen, metres. Each climb above
    /// it is the job's `Seen` mishap once.
    #[serde(default)]
    pub under: Option<f64>,
    /// Half as high as it is, metres, and then `radius` is how wide. For layers of air to fly along in.
    #[serde(default)]
    pub tall: Option<f64>,
    /// What it adds comes bit by bit, and leaving loses nothing. Without this, leaving starts it again.
    #[serde(default)]
    pub flows: bool,
    /// A ship faster or slower than this does not count, metres a second.
    #[serde(default)]
    pub most: Option<f64>,
    #[serde(default)]
    pub least: Option<f64>,
    /// Only with the engines at rest: no thrust, no lift engines.
    #[serde(default)]
    pub quiet: bool,
    /// A hull hotter than this takes nothing in, and is the job's `Overheat` mishap once each time, kelvin.
    #[serde(default)]
    pub hot: Option<f64>,
    /// Not shown until somebody is this near, metres. On foot a marker leads to about the right place. A
    /// ship gets none: the step's hint has to say where to look.
    #[serde(default)]
    pub hides: Option<f64>,
    /// What the crew reads on the job's card once it is done.
    #[serde(default)]
    pub tells: Option<String>,
}

#[derive(Clone, Copy, Debug, PartialEq, Deserialize)]
pub enum Near {
    Corrin,
    /// Corrin's wheel, with the arrivals hall. It turns, and up is towards the axle, its Y axis.
    CorrinRing,
    Vantry,
    /// An outpost, by its scene, in its own axes: `At("harrow_depot")`. On a moon Y is up.
    At(Outpost),
    /// High over a world: `at` is metres east, up from the datum and south of that point.
    Sky(Sky),
    /// In the crew's own ship. `at` is from that spot, in the ship's axes, and usually all 0.
    Aboard(Spot),
}

impl Near {
    /// 0 aboard a ship, which has no place of its own.
    pub fn body(self) -> u16 {
        match self {
            Near::At(o) => o.id,
            Near::Sky(s) => s.over.body().0,
            Near::Aboard(_) => 0,
            Near::Corrin => 5,
            Near::CorrinRing => 6,
            Near::Vantry => 7,
        }
    }
    /// The port's key, or the outpost's or the world's. Empty aboard a ship.
    pub fn station(self) -> &'static str {
        match self {
            Near::Corrin | Near::CorrinRing => "corrin",
            Near::Vantry => "vantry",
            Near::At(o) => o.scene,
            Near::Sky(s) => match s.over {
                World::Ondra => "ondra",
                World::Oru => "oru",
                World::Sill => "sill",
                World::Hale => "hale",
            },
            Near::Aboard(_) => "",
        }
    }
    /// How high a spot in its frame is: over the middle of the place, or over the datum of a world.
    pub fn height(self, at: DVec3) -> f64 {
        if let Near::Sky(s) = self { at.length() - s.over.body().1 } else { at.y }
    }
    pub fn aboard(self) -> Option<Spot> {
        if let Near::Aboard(spot) = self { Some(spot) } else { None }
    }
}

/// Chest height above the feet of somebody standing, metres.
const CHEST: f64 = 1.2;

impl Mark {
    /// What to point a tool at.
    pub fn aim(&self) -> Pose {
        let mut p = self.pose();
        if self.look == Some(Look::Person) {
            p.pos += p.rot * DVec3::Y * CHEST;
        }
        p
    }
    pub fn pose(&self) -> Pose {
        let pos = DVec3::from(self.at);
        if let Near::Sky(s) = self.near {
            let ((sa, ca), (so, co)) = (s.lat.to_radians().sin_cos(), s.lon.to_radians().sin_cos());
            let (body, radius) = s.over.body();
            // As `tl_world::ground` has it: +Y is north and longitude grows eastward from +X.
            let up = DVec3::new(ca * co, sa, -ca * so);
            let east = DVec3::Y.cross(up).normalize_or(DVec3::X);
            let rot = glam::DQuat::from_mat3(&glam::DMat3::from_cols(east, up, east.cross(up)));
            // Along the curve, so that a long layer stays at one height.
            let flat = rot * pos.with_y(0.0);
            let above = radius + pos.y;
            let dir = (up + flat / radius).normalize();
            return Pose { frame: FrameId::Body(body), pos: dir * above, rot: glam::DQuat::from_rotation_arc(up, dir) * rot };
        }
        let up = match self.near {
            Near::CorrinRing => DVec3::new(-pos.x, 0.0, -pos.z).normalize_or(DVec3::Y),
            _ => DVec3::Y,
        };
        Pose { frame: FrameId::Body(self.near.body()), pos, rot: glam::DQuat::from_rotation_arc(DVec3::Y, up) }
    }
}

impl Default for Mark {
    fn default() -> Self {
        Self {
            step: 0,
            by: By::Foot,
            near: Near::Vantry,
            at: (0.0, 0.0, 0.0),
            radius: 1.0,
            seconds: 0.0,
            counts: 1,
            look: None,
            under: None,
            tall: None,
            flows: false,
            most: None,
            least: None,
            quiet: false,
            hot: None,
            hides: None,
            tells: None,
        }
    }
}

impl Mark {
    /// The speed that it asks for, in words for its marker. Empty if any will do.
    pub fn pace(&self) -> String {
        match (self.least, self.most) {
            _ if self.by != By::Ship => String::new(),
            (Some(l), Some(m)) => format!(", {l:.0} to {m:.0} m/s"),
            (Some(l), None) => format!(", over {l:.0} m/s"),
            (None, Some(m)) => format!(", under {m:.0} m/s"),
            _ => String::new(),
        }
    }
    /// Whether somewhere, from this point and in its own axes, is inside it.
    pub fn holds(&self, from: DVec3) -> bool {
        match self.tall {
            Some(half) => from.y.abs() < half && from.with_y(0.0).length() < self.radius,
            None => from.length() < self.radius,
        }
    }
}

/// The point to go to now, its number from 0, and how many the step has. `done` counts what the step
/// counts, which is more than one a point for some.
pub fn next(marks: &[Mark], stage: u8, mut done: u32) -> Option<(&Mark, u32, u32)> {
    let of: Vec<_> = marks.iter().filter(|m| m.step == stage).collect();
    let i = of.iter().position(|m| {
        let here = done < m.counts;
        done = done.saturating_sub(m.counts);
        here
    })?;
    Some((of[i], i as u32, of.len() as u32))
}

fn one() -> u32 {
    1
}

pub(crate) fn check(def: &JobDef, marks: &[Mark]) -> Result<(), String> {
    for s in &def.steps {
        if let Goal::Do(verb, target, _) = &s.goal {
            if def.mishaps.iter().any(|m| m.when == *verb && m.what == *target) {
                return Err(format!("doing {:?} would be a mishap too", s.title));
            }
        }
    }
    for m in marks {
        let Some(step) = def.steps.get(usize::from(m.step)) else { return Err(format!("no step {}", m.step)) };
        let have: u32 = marks.iter().filter(|o| o.step == m.step).map(|o| o.counts).sum();
        match step.goal {
            Goal::Do(_, _, n) if n == have => {}
            _ => return Err(format!("step {} does not ask for {have} things", m.step)),
        }
        if m.counts == 0 || m.radius <= 0.0 || m.seconds < 0.0 {
            return Err("impossible numbers".into());
        }
        if m.flows && (m.seconds <= 0.0 || m.counts < 2) {
            return Err("what flows needs seconds and more than one of something".into());
        }
        let flown = m.tall.is_some() || m.most.is_some() || m.least.is_some() || m.quiet || m.hot.is_some();
        if flown && m.by != By::Ship {
            return Err("only a ship has a speed, a height and heat".into());
        }
        if m.near.aboard().is_some() && !matches!(m.by, By::Foot | By::Tool(_)) {
            return Err("aboard a ship only people can do something".into());
        }
        if m.hot.is_some() && !def.mishaps.iter().any(|h| h.when == Verb::Overheat) {
            return Err("running hot has no price".into());
        }
        if m.tells.as_ref().is_some_and(|t| t.is_empty() || t.chars().count() > 110) {
            return Err("what a point tells is 1 to 110 characters".into());
        }
        if m.under.is_some() && !def.mishaps.iter().any(|h| h.when == Verb::Seen) {
            return Err("being seen has no price".into());
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_person_on_the_wheel_stands_towards_the_axle() {
        let (floor, at) = (224.0, 0.5_f64);
        let mark = Mark {
            near: Near::CorrinRing,
            at: (floor * at.cos(), -2.5, -floor * at.sin()),
            radius: 2.0,
            look: Some(Look::Person),
            ..Mark::default()
        };
        let chest = mark.aim();
        assert_eq!((chest.frame, mark.near.station()), (FrameId::Body(6), "corrin"));
        assert!((chest.pos.x.hypot(chest.pos.z) - (floor - CHEST)).abs() < 1e-9 && chest.pos.y == -2.5, "{chest:?}");
        assert_eq!(Mark { near: Near::Vantry, at: (1.0, 2.0, 3.0), ..mark }.aim().pos, DVec3::new(1.0, 2.0 + CHEST, 3.0));
    }

    #[test]
    fn a_layer_of_cloud_keeps_its_height_all_along() {
        let sky = Near::Sky(Sky { over: World::Ondra, lat: 12.0, lon: -40.0 });
        for x in [0.0, 30_000.0, 120_000.0] {
            let p = Mark { near: sky, at: (x, 250_000.0, 0.0), ..Mark::default() }.pose();
            assert_eq!(p.frame, FrameId::Body(1));
            assert!((p.pos.length() - 2.25e6).abs() < 1e-3);
            assert!((p.rot * DVec3::Y).dot(p.pos.normalize()) > 0.999_999_9, "up is away from the middle");
        }
        let m = Mark { radius: 8_000.0, tall: Some(200.0), ..Mark::default() };
        assert!(m.holds(DVec3::new(7_000.0, 150.0, 0.0)) && !m.holds(DVec3::new(0.0, 250.0, 0.0)));
    }

    #[test]
    fn outposts_are_known_by_their_scenes() {
        let depot = crate::outposts::named("harrow_depot").unwrap();
        assert_eq!((Near::At(depot).body(), Near::At(depot).station(), depot.name), (22, "harrow_depot", "Harrow depot"));
        assert!(ron::from_str::<Near>("At(\"atlantis\")").is_err());
    }
}
