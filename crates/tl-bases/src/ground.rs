//! Where a base stands: how level the ground is, what is under it, and the weather over it.

use crate::rules::{GroundRules, Rules};
use glam::{DQuat, DVec3};
use serde::{Deserialize, Serialize};
use tl_core::{FrameId, Pose, Tick, TICK_HZ};
use tl_ledger::derive_id;
use tl_world::belt::{Belt, RockId};
use tl_world::data::Kind;
use tl_world::{ground, Environment, World};

/// Metres along one side of a cell.
pub const CELL: f64 = 5.0;
/// How far floors stay above the highest ground in the first plot.
const CLEAR: f64 = 1.4;

/// Where a base was claimed. The frame's origin is the middle of the first plot, +Y up. At heading 0,
/// -Z faces north; 90 turns it to face east.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub enum Spot {
    Moon { body: u16, lat: f64, lon: f64, heading: f64 },
    /// On an asteroid: the way out from its middle, in the rock's own axes.
    Rock { id: u64, out: (f64, f64, f64), heading: f64 },
}

/// What is under a claim.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Under {
    pub water: i64,
    pub ore: i64,
    /// Kilograms of ore before anyone dug.
    pub reserve: i64,
    /// Quality of that ore, 0 to 1000.
    pub quality: i64,
    /// Chance of raiders in a day, in thousandths.
    pub danger: i64,
}

/// Weather over a base for one step of time.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Sky {
    /// Thousandths of what a wind tower makes at its best.
    pub wind: i64,
    pub sun: i64,
    pub storm: i64,
}

pub trait Weather {
    fn sky(&self, spot: &Spot, minute: i64) -> Sky;
}

/// The real world. Leave `belt` out while the belt is switched off, and nobody can claim there.
#[derive(Clone, Copy)]
pub struct Survey<'a> {
    pub world: &'a World,
    pub belt: Option<&'a Belt>,
}

/// The tick at the start of a minute. Bases count time from tick 0, like the world does.
pub fn tick(minute: i64) -> Tick {
    Tick(minute.max(0) as u64 * 60 * u64::from(TICK_HZ))
}

impl Spot {
    /// Turns the base's axes into the axes of the moon or rock it stands on.
    pub fn turn(&self) -> DQuat {
        let (up, heading) = match *self {
            Spot::Moon { lat, lon, heading, .. } => (ground::direction(lat, lon), heading),
            Spot::Rock { out: (x, y, z), heading, .. } => (DVec3::new(x, y, z).normalize_or(DVec3::Y), heading),
        };
        let (east, north) = ground::compass(up);
        DQuat::from_mat3(&glam::DMat3::from_cols(east, up, -north)) * DQuat::from_rotation_y(-heading.to_radians())
    }

    /// The spot under a point in a moon's own frame.
    pub fn under(body: u16, at: DVec3, heading: f64) -> Self {
        let up = at.normalize_or(DVec3::X);
        Spot::Moon { body, lat: up.y.clamp(-1.0, 1.0).asin().to_degrees(), lon: (-up.z).atan2(up.x).to_degrees(), heading }
    }

    /// Numbers a person can send that do not make sense.
    pub fn sound(&self) -> bool {
        match *self {
            // A compass has no north at the poles.
            Spot::Moon { lat, lon, heading, .. } => lat.abs() <= 85.0 && lon.abs() <= 360.0 && heading.abs() <= 360.0,
            Spot::Rock { out: (x, y, z), heading, .. } => {
                let v = DVec3::new(x, y, z);
                v.is_finite() && (0.9..1.1).contains(&v.length()) && v.normalize().y.abs() < 0.99 && heading.abs() <= 360.0
            }
        }
    }
}

impl<'a> Survey<'a> {
    fn rock(&self, id: u64) -> Option<tl_world::rock::Rock> {
        self.belt?.rock(RockId(id))
    }

    /// Where a point of the base is, in the frame of the moon or rock. `level` is the height of the
    /// base's floor from the middle of it.
    pub fn place(spot: &Spot, level: f64, at: DVec3) -> DVec3 {
        spot.turn() * (at + DVec3::Y * level)
    }

    /// Distance from the middle of the moon or rock to its surface, the way `p` lies.
    fn surface(&self, spot: &Spot, p: DVec3) -> Option<f64> {
        match *spot {
            Spot::Moon { body, .. } => {
                let b = self.world.body(body).filter(|b| b.ground.is_some())?;
                Some(b.radius + self.world.height(body, p.normalize()))
            }
            Spot::Rock { id, .. } => Some(self.rock(id)?.surface(p).0),
        }
    }

    /// Metres from the base's floor down to the ground at `x`, `z`. Less than 0 where the ground is higher.
    pub fn depth(&self, spot: &Spot, level: f64, x: f64, z: f64) -> Option<f64> {
        let p = Self::place(spot, level, DVec3::new(x, 0.0, z));
        Some(p.length() - self.surface(spot, p)?)
    }

    /// How far down the ground is under the cell with its middle at x, z. If ground anywhere in it comes up
    /// through the floor, as far as could be told from its corners, that is what counts.
    pub fn cell_depth(&self, spot: &Spot, level: f64, x: f64, z: f64) -> Option<f64> {
        let middle = self.depth(spot, level, x, z)?;
        let h = CELL / 2.0;
        let corners = [(-h, -h), (h, -h), (-h, h), (h, h)].map(|(a, b)| self.depth(spot, level, x + a, z + b));
        let highest = corners.into_iter().try_fold(middle, |m, d| Some(f64::min(m, d?)))?;
        Some(if highest < 0.0 { highest } else { middle })
    }

    /// [`Self::cell_depth`] for each cell of a plot.
    pub fn depths(&self, spot: &Spot, level: f64, plot: (i32, i32), cells: i32) -> Option<Vec<f64>> {
        let at = |plot: i32, k: i32| (f64::from(plot * cells + k) - f64::from(cells) / 2.0 + 0.5) * CELL;
        (0..cells * cells).map(|k| self.cell_depth(spot, level, at(plot.0, k % cells), at(plot.1, k / cells))).collect()
    }

    /// The floor height for a new base: just clear of the highest ground in its first plot.
    pub fn level(&self, spot: &Spot, cells: i32) -> Option<f64> {
        let middle = self.surface(spot, spot.turn() * DVec3::Y)?;
        let lowest = self.depths(spot, middle, (0, 0), cells)?.into_iter().fold(f64::INFINITY, f64::min);
        Some(middle - lowest + CLEAR)
    }

    /// Metres to the nearest port or outpost.
    pub fn to_places(&self, spot: &Spot) -> f64 {
        match *spot {
            Spot::Moon { body, lat, lon, .. } => {
                let here = ground::direction(lat, lon);
                let sites = self.world.bodies().iter().filter(|b| b.kind == Kind::Site);
                sites
                    .filter_map(|b| match b.place {
                        tl_world::data::Place::Ground { body: on, lat, lon, .. } if on == body => {
                            let r = self.world.body(on)?.radius;
                            Some(ground::direction(lat, lon).angle_between(here) * r - b.radius)
                        }
                        _ => None,
                    })
                    .fold(f64::INFINITY, f64::min)
            }
            Spot::Rock { id, .. } => match (self.belt, self.rock(id)) {
                (Some(belt), Some(rock)) => belt.station().0.distance(rock.centre) - rock.radius,
                _ => 0.0,
            },
        }
    }

    /// Metres between two bases, or `None` if they are on different worlds.
    pub fn between(&self, a: &Spot, b: &Spot) -> Option<f64> {
        match (*a, *b) {
            (Spot::Moon { body, lat, lon, .. }, Spot::Moon { body: other, lat: lat2, lon: lon2, .. }) if body == other => {
                Some(ground::direction(lat, lon).angle_between(ground::direction(lat2, lon2)) * self.world.body(body)?.radius)
            }
            // One base to a rock.
            (Spot::Rock { id, .. }, Spot::Rock { id: other, .. }) => Some(self.rock(id)?.centre.distance(self.rock(other)?.centre)),
            _ => None,
        }
    }

    /// Names the ground a base digs, about a square kilometre, so that leaving and claiming again
    /// does not put the ore back.
    pub fn ground_key(&self, spot: &Spot) -> String {
        match *spot {
            Spot::Moon { body, lat, lon, .. } => {
                let r = self.world.body(body).map_or(1.0, |b| b.radius);
                let c = (ground::direction(lat, lon) * r / 1000.0).floor();
                format!("{body}.{}.{}.{}", c.x, c.y, c.z)
            }
            Spot::Rock { id, .. } => format!("rock.{id}"),
        }
    }

    /// What is under a spot. The same every time, for everyone.
    pub fn under(&self, rules: &Rules, spot: &Spot) -> Option<Under> {
        let (g, rock) = match *spot {
            Spot::Moon { body, .. } => {
                let m = rules.base.grounds.iter().find(|g| g.body == body)?;
                (GroundRules { water: m.water, ore: m.ore, reserve: m.reserve, quality: m.quality, danger: m.danger }, None)
            }
            Spot::Rock { id, .. } => (rules.base.belt, Some(self.rock(id)?)),
        };
        let seed = derive_id(&format!("base.ground.{}", self.ground_key(spot)), &[]);
        let pick = |(a, b): (i64, i64), n: i64| a + (b - a) * n / 1000;
        let quality = match rock {
            Some(r) => (r.grade.clamp(0.0, 1.0) * 1000.0) as i64,
            None => i64::from((seed >> 96) as u32 % 1001),
        };
        let danger = match (self.belt, rock) {
            (Some(b), Some(r)) => (g.danger as f64 * (0.3 + 0.7 * b.zone(r.centre).danger)) as i64,
            _ => g.danger,
        };
        Some(Under {
            water: g.water,
            ore: g.ore,
            reserve: pick(g.reserve, ((seed >> 64) as u32 % 1001).into()) * 1000,
            quality: pick(g.quality, quality),
            danger,
        })
    }

    /// True on ground that can hold a base at all.
    pub fn holds(&self, rules: &Rules, spot: &Spot) -> bool {
        match *spot {
            Spot::Moon { body, .. } => rules.base.grounds.iter().any(|g| g.body == body),
            Spot::Rock { id, .. } => self.rock(id).is_some_and(|r| r.radius >= rules.base.least_rock && r.spin == 0.0),
        }
    }
}

impl Weather for Survey<'_> {
    fn sky(&self, spot: &Spot, minute: i64) -> Sky {
        let tick = tick(minute);
        let part = |x: f64| (x.clamp(0.0, 1.0) * 1000.0) as i64;
        match *spot {
            Spot::Moon { body, lat, lon, .. } => {
                let up = ground::direction(lat, lon);
                let Some(b) = self.world.body(body) else { return Sky::default() };
                let pos = up * (b.radius + self.world.height(body, up) + 15.0);
                let env = self.world.sample(&Pose { frame: FrameId::Body(body), pos, rot: DQuat::IDENTITY }, tick);
                let w = self.world.weather(body, pos, tick);
                // Big slow blades: full power in a fresh wind in thick air, and no more in a storm, when they
                // turn out of it.
                let wind = env.air_density / 1.2 * (env.wind.length() / 5.0).powi(3);
                let sun = up.dot(self.world.sun_direction(body, tick)).max(0.0).sqrt() * (1.0 - w.dust);
                Sky { wind: part(wind), sun: part(sun), storm: part(w.storm) }
            }
            Spot::Rock { id, .. } => {
                let Some(rock) = self.rock(id) else { return Sky::default() };
                let up = rock.pose(0.0).rot * (spot.turn() * DVec3::Y);
                let sun = (self.world.body_pose(tl_world::body::TAMBER, tick).pos - rock.centre).normalize_or(DVec3::Y);
                Sky { sun: part(up.dot(sun).max(0.0).sqrt()), ..Sky::default() }
            }
        }
    }
}
