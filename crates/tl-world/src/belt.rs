//! The Grindstone: which rocks are where, how rich they are, and how dangerous it is there.
//!
//! In the world only after [`World::open_belt`], which [`World::current`] calls. Like the rest of the crate it is a pure function of position and time.
//!
//! Space round Ondra is cut into cubes, one grid for each size of rock. A cube holds one rock or
//! none, and all of that rock, so a rock's id is just its size and its cube.

use crate::data::Kind;
use crate::noise::{hash, lerp, noise, smoothstep};
use crate::rock::{Rock, FORMS};
use crate::{Environment, World};
use glam::{DQuat, DVec3, I64Vec3};
use serde::Deserialize;
use std::f64::consts::TAU;
use tl_core::Tick;

/// The key of the belt's middle in `tl-law`: no patrols, no tax.
pub const LAW_AREA: &str = "grindstone";

/// Shape of `data/world/belt.ron`.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct BeltData {
    /// The body it circles.
    pub body: u16,
    pub seed: u32,
    /// From the body to the middle of the belt.
    pub radius: f64,
    pub half_width: f64,
    pub half_thickness: f64,
    /// Square to the plane of the ring, in system axes.
    pub pole: (f64, f64, f64),
    /// Direction from the body to the richest stretch, and how many degrees it spreads each way.
    pub heart: (f64, f64, f64),
    pub heart_reach: f64,
    /// Richness of the rest of the ring against the heart, 0..=1.
    pub elsewhere: f64,
    /// Share of rocks left at the outer edge, 0..=1.
    pub thin: f64,
    /// How far in the patrols stop: 0 is the edge, 1 the middle.
    pub lawless_from: f64,
    /// About how wide the crowded and empty patches are.
    pub clump: f64,
    /// Radius kept clear round Grindstone Station.
    pub pocket: f64,
    /// Rocks of this radius and more do not turn, so that ships can land on them.
    pub still_above: f64,
    /// Largest first.
    pub sizes: Vec<Size>,
}

/// Rocks between two radii, one to a cube of side `cell` at most.
#[derive(Clone, Copy, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Size {
    pub least: f64,
    pub most: f64,
    pub cell: f64,
    /// Chance that a cube holds a rock in the most crowded spot.
    pub share: f64,
}

/// Names a rock for good: the same on every machine and after a restart. Fits a positive `i64`.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, PartialOrd, Ord)]
pub struct RockId(pub u64);

/// Kept free of rocks beyond the radius of a site in the belt.
const SITE_POCKET: f64 = 3_000.0;

const BITS: u32 = 20;
const HALF: i64 = 1 << (BITS - 1);

impl RockId {
    fn new(size: usize, cell: I64Vec3) -> Self {
        let part = |v: i64| (v + HALF) as u64;
        Self((size as u64) << (3 * BITS) | part(cell.x) << (2 * BITS) | part(cell.y) << BITS | part(cell.z))
    }
    fn parts(self) -> (usize, I64Vec3) {
        let part = |n: u32| ((self.0 >> (n * BITS)) & ((1 << BITS) - 1)) as i64 - HALF;
        ((self.0 >> (3 * BITS)) as usize, I64Vec3::new(part(2), part(1), part(0)))
    }
}

/// What the belt is like at a place. All 0..=1, and all 0 outside it.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Zone {
    /// 0 at the edge, 1 along the middle of the ring.
    pub depth: f64,
    /// Typical ore quality. A rock's own is [`Rock::grade`].
    pub richness: f64,
    /// For raider numbers and warnings.
    pub danger: f64,
}

/// The first rock a ray meets.
#[derive(Clone, Copy, Debug)]
pub struct RockHit {
    pub rock: Rock,
    /// Metres along the ray.
    pub distance: f64,
    /// Outward, in system axes.
    pub normal: DVec3,
}

impl World {
    /// Puts the Grindstone in. Costs next to nothing: rocks are worked out where someone looks.
    pub fn open_belt(&self) -> &Belt {
        self.belt.get_or_init(|| Belt::grindstone(self))
    }

    /// The belt, if it has been put in.
    pub fn belt(&self) -> Option<&Belt> {
        self.belt.get()
    }
}

/// All positions are in the system frame, in metres.
pub struct Belt {
    data: BeltData,
    centre: DVec3,
    /// From belt axes (+Y along the pole, +X to the heart) to system axes.
    turn: DQuat,
    station: DVec3,
    /// Sites in the belt and the radius kept clear round each.
    clear: Vec<(DVec3, f64)>,
}

impl Belt {
    /// The belt built into the program.
    pub fn grindstone(world: &World) -> Self {
        Self::from_ron(include_str!("../../../data/world/belt.ron"), world).expect("built-in belt data is valid")
    }

    pub fn from_ron(text: &str, world: &World) -> Result<Self, String> {
        let data: BeltData = ron::from_str(text).map_err(|e| e.to_string())?;
        if world.body(data.body).is_none() {
            return Err(format!("belt round unknown body {}", data.body));
        }
        let centre = world.body_pose(data.body, Tick(0)).pos;
        let far = data.radius + data.half_width + data.half_thickness;
        if data.sizes.len() > 8 || data.sizes.windows(2).any(|w| w[1].most > w[0].least) {
            return Err("sizes must go down, without overlapping, and number 8 at most".into());
        }
        for s in &data.sizes {
            if s.least <= 0.0 || s.most < s.least || s.cell < s.most * 4.0 || far / s.cell > (HALF - 2) as f64 {
                return Err(format!("rocks of {} m do not suit cells of {} m", s.most, s.cell));
            }
        }
        let v = |(x, y, z): (f64, f64, f64)| DVec3::new(x, y, z).normalize_or(DVec3::Y);
        let up = v(data.pole);
        let heart = v(data.heart).reject_from_normalized(up).normalize_or(up.any_orthonormal_vector());
        let turn = DQuat::from_mat3(&glam::DMat3::from_cols(heart, up, heart.cross(up)));
        let station = centre + heart * data.radius;
        let mut belt = Self { station, clear: vec![(station, data.pocket)], data, centre, turn };
        for b in world.bodies().iter().filter(|b| b.id != belt.data.body) {
            let reach = b.radius + b.gravity.map_or(0.0, |g| g.zero_at) + belt.data.sizes.first().map_or(0.0, |s| s.most);
            let pos = world.body_pose(b.id, Tick(0)).pos;
            if belt.gap(pos) < reach {
                if b.kind == Kind::Station {
                    belt.clear.push((pos, b.radius + SITE_POCKET));
                    continue;
                }
                return Err(format!("the belt runs into {}", b.name));
            }
        }
        Ok(belt)
    }

    pub fn data(&self) -> &BeltData {
        &self.data
    }
    /// Middle of the ring.
    pub fn centre(&self) -> DVec3 {
        self.centre
    }
    /// Belt axes to system axes: +Y is the pole and +X points at Grindstone Station.
    pub fn turn(&self) -> DQuat {
        self.turn
    }
    /// Where Grindstone Station goes, and the radius round it that is free of rocks.
    pub fn station(&self) -> (DVec3, f64) {
        (self.station, self.data.pocket)
    }

    /// At least this far from any rock, for a place outside the belt. 0 inside.
    pub fn gap(&self, pos: DVec3) -> f64 {
        let p = self.turn.inverse() * (pos - self.centre);
        let out = (p.x.hypot(p.z) - self.data.radius).abs() - self.data.half_width;
        out.max(0.0).hypot((p.y.abs() - self.data.half_thickness).max(0.0))
    }

    /// Whether a straight line goes through the part of space that rocks are in.
    pub fn meets(&self, from: DVec3, to: DVec3) -> bool {
        let [a, b] = [from, to].map(|p| self.turn.inverse() * (p - self.centre));
        let (half, rise) = (self.data.half_thickness, b.y - a.y);
        // The part of the line that is as low as the belt.
        let at = |y: f64| if rise.abs() > 1e-6 { (y - a.y) / rise } else if a.y.abs() < half { f64::INFINITY * y.signum() } else { f64::NAN };
        let (p, q) = (at(-half), at(half));
        let (enter, leave) = (p.min(q).max(0.0), p.max(q).min(1.0));
        if p.is_nan() || enter > leave {
            return false;
        }
        // Nearest to the middle and farthest from it: if it crosses the band, one look is inside or
        // they are on both sides.
        let flat = |t: f64| { let v = a.lerp(b, t); DVec3::new(v.x, 0.0, v.z) };
        let (c, d) = (flat(enter), flat(leave));
        let way = d - c;
        let near = (c + way * (-c.dot(way) / way.length_squared().max(1e-9)).clamp(0.0, 1.0)).length();
        near < self.data.radius + self.data.half_width && c.length().max(d.length()) > self.data.radius - self.data.half_width
    }

    pub fn zone(&self, pos: DVec3) -> Zone {
        let d = &self.data;
        let p = self.turn.inverse() * (pos - self.centre);
        let depth = 1.0 - ((p.x.hypot(p.z) - d.radius) / d.half_width).hypot(p.y / d.half_thickness);
        if depth <= 0.0 {
            return Zone::default();
        }
        let round = p.z.atan2(p.x).abs().to_degrees();
        let richness = smoothstep(0.0, 1.0, depth) * lerp(1.0, d.elsewhere, smoothstep(0.0, d.heart_reach, round));
        Zone { depth, richness, danger: smoothstep(0.05, 0.95, richness) }
    }

    /// A spot in the middle of the ring.
    pub fn middle_for_test(&self) -> DVec3 {
        self.centre + self.turn * DVec3::X * self.data.radius
    }

    /// [`LAW_AREA`] in the unpatrolled middle. In the outer belt the usual law of open space holds.
    pub fn law_area(&self, pos: DVec3) -> Option<&'static str> {
        (self.zone(pos).depth >= self.data.lawless_from).then_some(LAW_AREA)
    }

    /// How crowded it is, 0..=1, patches and all.
    pub fn crowding(&self, pos: DVec3) -> f64 {
        let zone = self.zone(pos);
        if zone.depth <= 0.0 {
            return 0.0;
        }
        let p = pos - self.centre;
        let patch = 0.55 + 1.1 * noise(p / self.data.clump, self.data.seed) + 0.6 * noise(p / (self.data.clump * 0.23), self.data.seed + 1);
        patch.clamp(0.05, 1.0) * lerp(self.data.thin, 1.0, zone.richness) * smoothstep(0.0, 0.08, zone.depth)
    }

    /// The rock a cube would hold if there were no larger rocks: middle and radius.
    fn candidate(&self, size: usize, cell: I64Vec3) -> Option<(DVec3, f64)> {
        let s = &self.data.sizes[size];
        let roll = |n| self.roll(size, cell, n);
        let chance = roll(0);
        if chance >= s.share {
            return None;
        }
        // Many small rocks and few large ones.
        let radius = s.least / (1.0 - roll(1) * (1.0 - (s.least / s.most).powi(2))).sqrt();
        let inside = DVec3::splat(radius) + DVec3::new(roll(2), roll(3), roll(4)) * (s.cell - 2.0 * radius);
        let at = self.centre + cell.as_dvec3() * s.cell + inside;
        let free = || self.clear.iter().all(|(p, r)| at.distance_squared(*p) > (r + radius).powi(2));
        (free() && chance < s.share * self.crowding(at)).then_some((at, radius))
    }

    fn roll(&self, size: usize, cell: I64Vec3, n: u32) -> f64 {
        hash(cell.x, cell.y, cell.z, self.data.seed + 100 + 16 * size as u32 + n) as f64 / (1u64 << 32) as f64
    }

    fn rock_in(&self, size: usize, cell: I64Vec3) -> Option<Rock> {
        let (centre, radius) = self.candidate(size, cell)?;
        // A small rock gives way to a larger one.
        for larger in 0..size {
            let (from, to) = self.cells(larger, centre, radius);
            if each_cell(from, to).filter_map(|c| self.candidate(larger, c)).any(|(at, r)| at.distance(centre) < r + radius) {
                return None;
            }
        }
        let roll = |n| self.roll(size, cell, n);
        let (up, side) = (2.0 * roll(5) - 1.0, TAU * roll(6));
        let flat = (1.0 - up * up).sqrt();
        let seed = hash(cell.x, cell.y, cell.z, self.data.seed + 90 + size as u32);
        // Fresh small rocks are broken and angular; big old ones are worn and cratered.
        let half = FORMS as u32 / 2;
        let form = seed % half + if radius < 60.0 { 0 } else { half };
        Some(Rock {
            id: RockId::new(size, cell),
            centre,
            radius,
            grade: (self.zone(centre).richness * lerp(0.6, 1.1, roll(7))).min(1.0),
            axis: DQuat::from_rotation_arc(DVec3::Y, DVec3::new(flat * side.cos(), up, flat * side.sin())),
            phase: TAU * roll(8),
            spin: if radius < self.data.still_above { lerp(0.15, 1.0, roll(9)) * (1.2 / radius).min(0.2) } else { 0.0 },
            form: form as u8,
            seed,
        })
    }

    fn cells(&self, size: usize, pos: DVec3, reach: f64) -> (I64Vec3, I64Vec3) {
        let cell = self.data.sizes[size].cell;
        let at = |p: DVec3| ((p - self.centre) / cell).floor().as_i64vec3().clamp(I64Vec3::splat(-HALF), I64Vec3::splat(HALF - 1));
        (at(pos - reach), at(pos + reach))
    }

    /// Looks a rock up by id. `None` if there is no such rock.
    pub fn rock(&self, id: RockId) -> Option<Rock> {
        let (size, cell) = id.parts();
        (size < self.data.sizes.len()).then(|| self.rock_in(size, cell)).flatten()
    }

    /// Every rock with some part within `reach` of a position and a radius of `least` or more.
    /// Work grows with the cube of `reach`: keep it to a few km when asking for the smallest.
    pub fn rocks_near(&self, pos: DVec3, reach: f64, least: f64) -> Vec<Rock> {
        (0..self.data.sizes.len()).flat_map(|size| self.rocks_of_size(size, pos, reach)).filter(|r| r.radius >= least).collect()
    }

    /// Like [`Belt::rocks_near`] for one entry of [`BeltData::sizes`].
    pub fn rocks_of_size(&self, size: usize, pos: DVec3, reach: f64) -> Vec<Rock> {
        if self.gap(pos) > reach {
            return Vec::new();
        }
        let (from, to) = self.cells(size, pos, reach);
        each_cell(from, to).filter_map(|c| self.rock_in(size, c)).filter(|r| r.centre.distance(pos) <= reach + r.radius).collect()
    }

    /// The first rock hit by a ray from `from` along the unit vector `dir`, within `reach` metres.
    pub fn ray(&self, from: DVec3, dir: DVec3, reach: f64, seconds: f64) -> Option<RockHit> {
        let mut best: Option<RockHit> = None;
        for (size, s) in self.data.sizes.iter().enumerate() {
            // Walk the cubes the ray passes through. A rock never sticks out of its own.
            let start = (from - self.centre) / s.cell;
            let mut cell = start.floor();
            let step = dir.signum();
            let each = (s.cell / dir).abs();
            let mut next = ((cell + (step + 1.0) * 0.5 - start) * s.cell / dir).map(|t| if t.is_nan() { f64::INFINITY } else { t });
            let mut at = 0.0;
            while at <= best.map_or(reach, |b| b.distance) {
                let index = cell.as_i64vec3();
                if index.abs().max_element() < HALF {
                    if let Some(rock) = self.rock_in(size, index) {
                        let pose = rock.pose(seconds);
                        let inv = pose.rot.inverse();
                        let limit = best.map_or(reach, |b| b.distance);
                        if let Some((distance, normal)) = rock.ray(inv * (from - pose.pos), inv * dir, limit) {
                            best = Some(RockHit { rock, distance, normal: pose.rot * normal });
                        }
                    }
                }
                at = next.min_element();
                let k = if next.x == at { 0 } else if next.y == at { 1 } else { 2 };
                cell[k] += step[k];
                next[k] += each[k];
            }
        }
        best
    }
}

fn each_cell(from: I64Vec3, to: I64Vec3) -> impl Iterator<Item = I64Vec3> {
    (from.x..=to.x).flat_map(move |x| (from.y..=to.y).flat_map(move |y| (from.z..=to.z).map(move |z| I64Vec3::new(x, y, z))))
}
