//! A small world of boxes, ladders, water and lifts for tests.

use crate::{Capsule, Collision, Fluid, Grip, Hit, Ladder, Surroundings, Tow};
use glam::{DQuat, DVec3};
use std::sync::Arc;

/// A solid box, possibly turned and moving.
#[derive(Clone, Copy, Debug)]
pub struct Solid {
    pub centre: DVec3,
    pub half: DVec3,
    pub rot: DQuat,
    pub vel: DVec3,
}

/// One flat side: which way it faces and how far out it is.
pub type Side = (DVec3, f64);

/// A solid with flat sides and no hollows, such as a piece of a ship's hull. `sides` are in its own axes.
#[derive(Clone, Debug)]
pub struct Convex {
    pub sides: Arc<[Side]>,
    pub centre: DVec3,
    pub rot: DQuat,
    pub vel: DVec3,
    pub spin: DVec3,
}

/// A box of water whose local +Y face is the surface.
#[derive(Clone, Copy, Debug)]
pub struct Water {
    pub centre: DVec3,
    pub half: DVec3,
    pub rot: DQuat,
    pub flow: DVec3,
}

#[derive(Clone, Copy, Debug)]
pub enum Gravity {
    None,
    Uniform(DVec3),
    /// Constant strength towards a point.
    Planet {
        centre: DVec3,
        g: f64,
    },
    /// Inside of a spinning station: `omega`^2 r, away from the axis.
    Spin {
        point: DVec3,
        axis: DVec3,
        omega: f64,
    },
}

#[derive(Clone, Debug)]
pub struct TestWorld {
    pub solids: Vec<Solid>,
    pub convex: Vec<Convex>,
    pub ladders: Vec<Ladder>,
    pub water: Vec<Water>,
    pub gravity: Gravity,
    pub air_density: f64,
    pub wind: DVec3,
    pub rest: Option<DVec3>,
    pub tow: Option<Tow>,
    pub grip: Option<Grip>,
}

impl TestWorld {
    pub fn new(gravity: Gravity) -> Self {
        Self {
            solids: vec![],
            convex: vec![],
            ladders: vec![],
            water: vec![],
            gravity,
            air_density: 0.0,
            wind: DVec3::ZERO,
            rest: Some(DVec3::ZERO),
            tow: None,
            grip: None,
        }
    }

    /// Earth-like weight along -Y and a 200 m floor with its top at y = 0.
    pub fn flat() -> Self {
        let mut w = Self::new(Gravity::Uniform(DVec3::NEG_Y * 9.81));
        w.block(DVec3::new(0.0, -0.5, 0.0), DVec3::new(100.0, 0.5, 100.0));
        w
    }

    /// Adds an upright box and returns its index in `solids`.
    pub fn block(&mut self, centre: DVec3, half: DVec3) -> usize {
        self.turned_block(centre, half, DQuat::IDENTITY)
    }

    pub fn turned_block(&mut self, centre: DVec3, half: DVec3, rot: DQuat) -> usize {
        self.solids.push(Solid {
            centre,
            half,
            rot,
            vel: DVec3::ZERO,
        });
        self.solids.len() - 1
    }

    /// Six 1 m thick walls around an inner space.
    pub fn room(&mut self, centre: DVec3, half: DVec3) {
        for i in 0..3 {
            for side in [-1.0, 1.0] {
                let (mut c, mut h) = (centre, half + 1.0);
                c[i] += side * (half[i] + 0.5);
                h[i] = 0.5;
                self.block(c, h);
            }
        }
    }

    /// A ramp climbing towards -Z from `foot`, with its surface passing through `foot`.
    pub fn ramp(&mut self, foot: DVec3, angle: f64, length: f64, width: f64) {
        let rot = DQuat::from_rotation_x(angle);
        let half = DVec3::new(width * 0.5, 0.5, length * 0.5);
        self.turned_block(foot + rot * DVec3::new(0.0, -0.5, -length * 0.5), half, rot);
    }

    /// Stairs climbing towards -Z. `foot` is the middle of the bottom of the first riser.
    pub fn stairs(&mut self, foot: DVec3, steps: u32, rise: f64, tread: f64, width: f64) {
        for i in 0..steps {
            let top = rise * f64::from(i + 1);
            let c = foot + DVec3::new(0.0, top * 0.5, -tread * (f64::from(i) + 0.5));
            self.block(c, DVec3::new(width, top, tread) * 0.5);
        }
    }

    /// The same world turned about the origin and then moved.
    pub fn placed(&self, rot: DQuat, offset: DVec3) -> Self {
        let mut w = self.clone();
        let at = |p: DVec3| rot * p + offset;
        for s in &mut w.solids {
            (s.centre, s.rot, s.vel) = (at(s.centre), rot * s.rot, rot * s.vel);
        }
        for c in &mut w.convex {
            (c.centre, c.rot) = (at(c.centre), rot * c.rot);
            (c.vel, c.spin) = (rot * c.vel, rot * c.spin);
        }
        for l in &mut w.ladders {
            (l.bottom, l.up, l.out) = (at(l.bottom), rot * l.up, rot * l.out);
        }
        for x in &mut w.water {
            (x.centre, x.rot, x.flow) = (at(x.centre), rot * x.rot, rot * x.flow);
        }
        w.gravity = match self.gravity {
            Gravity::None => Gravity::None,
            Gravity::Uniform(g) => Gravity::Uniform(rot * g),
            Gravity::Planet { centre, g } => Gravity::Planet {
                centre: at(centre),
                g,
            },
            Gravity::Spin { point, axis, omega } => Gravity::Spin {
                point: at(point),
                axis: rot * axis,
                omega,
            },
        };
        w.wind = rot * self.wind;
        w
    }

    /// Moves everything that has a velocity.
    pub fn advance(&mut self, dt: f64) {
        for s in &mut self.solids {
            s.centre += s.vel * dt;
        }
    }

    /// How deep the capsule is inside the worst box. Negative or zero when clear.
    pub fn overlap(&self, shape: Capsule, centre: DVec3, up: DVec3) -> f64 {
        self.solids
            .iter()
            .map(|s| -s.gap(shape, centre, up).0)
            .fold(f64::NEG_INFINITY, f64::max)
    }
}

impl Solid {
    /// Signed gap to a capsule, outward normal and nearest point on the box. Exact while the
    /// capsule's core line is outside the box, otherwise the shallowest way out through a face.
    fn gap(&self, shape: Capsule, centre: DVec3, up: DVec3) -> (f64, DVec3, DVec3) {
        let inv = self.rot.inverse();
        let arm = inv * up * (shape.height * 0.5 - shape.radius).max(0.0);
        let mid = inv * (centre - self.centre);
        let (a, d, h) = (mid - arm, arm * 2.0, self.half);
        // Half the slope of squared distance along the core line. It only ever rises, in straight pieces.
        let slope = |t: f64| {
            let p = a + d * t;
            (p - p.clamp(-h, h)).dot(d)
        };
        let (mut lo, mut hi) = (0.0, 1.0);
        let t = if slope(0.0) >= 0.0 {
            0.0
        } else if slope(1.0) <= 0.0 {
            1.0
        } else {
            for i in 0..3 {
                for side in [-h[i], h[i]] {
                    let t = (side - a[i]) / d[i];
                    if t > lo && t < hi {
                        if slope(t) < 0.0 {
                            lo = t
                        } else {
                            hi = t
                        }
                    }
                }
            }
            let (s0, s1) = (slope(lo), slope(hi));
            if s1 > s0 {
                lo + (hi - lo) * (-s0 / (s1 - s0)).clamp(0.0, 1.0)
            } else {
                lo
            }
        };
        let p = a + d * t;
        let q = p.clamp(-h, h);
        let dist = (p - q).length();
        if dist > 1e-9 {
            return (
                dist - shape.radius,
                self.rot * ((p - q) / dist),
                self.centre + self.rot * q,
            );
        }
        let mut best = (f64::MAX, DVec3::Y);
        for i in 0..3 {
            for side in [-1.0, 1.0] {
                let depth = h[i] - (side * a[i]).min(side * (a[i] + d[i]));
                if depth < best.0 {
                    let mut n = DVec3::ZERO;
                    n[i] = side;
                    best = (depth, n);
                }
            }
        }
        (
            -best.0 - shape.radius,
            self.rot * best.1,
            self.centre + self.rot * (p + best.1 * best.0),
        )
    }

    /// Steps forward by the distance to the plane that separates the two shapes, so it can never
    /// pass a surface and stops as soon as the shapes are moving apart.
    fn sweep(&self, shape: Capsule, centre: DVec3, up: DVec3, delta: DVec3) -> Option<Hit> {
        const TOUCH: f64 = 1e-5;
        let len = delta.length();
        let far = self.half.length() + shape.height * 0.5 + len * 0.5;
        if len < 1e-12 || (centre + delta * 0.5 - self.centre).length_squared() > far * far {
            return None;
        }
        let dir = delta / len;
        let mut gone = 0.0;
        for i in 0..100 {
            let (gap, normal, point) = self.gap(shape, centre + dir * gone, up);
            let closing = -normal.dot(dir);
            if closing <= 1e-9 {
                return None;
            }
            if gap <= TOUCH || i == 99 {
                return Some(Hit {
                    fraction: gone / len,
                    point,
                    normal,
                    surface_velocity: self.vel,
                });
            }
            gone += gap / closing;
            if gone > len {
                return None;
            }
        }
        None
    }

    fn ray(&self, from: DVec3, delta: DVec3) -> Option<Hit> {
        let inv = self.rot.inverse();
        let (o, d) = (inv * (from - self.centre), inv * delta);
        let (mut near, mut far, mut normal) = (0.0, 1.0, DVec3::ZERO);
        for i in 0..3 {
            if d[i].abs() < 1e-12 {
                if o[i].abs() > self.half[i] {
                    return None;
                }
                continue;
            }
            let side = -d[i].signum();
            let enter = (side * self.half[i] - o[i]) / d[i];
            if enter >= near {
                near = enter;
                normal = DVec3::ZERO;
                normal[i] = side;
            }
            far = f64::min(far, (-side * self.half[i] - o[i]) / d[i]);
        }
        if near > far {
            return None;
        }
        let normal = if normal == DVec3::ZERO {
            -delta.normalize_or_zero()
        } else {
            self.rot * normal
        };
        Some(Hit {
            fraction: near,
            point: from + delta * near,
            normal,
            surface_velocity: self.vel,
        })
    }
}

impl Convex {
    /// The sides of the smallest such solid round some points.
    pub fn round(points: &[DVec3]) -> Arc<[Side]> {
        let mut sides: Vec<Side> = Vec::new();
        for (i, a) in points.iter().enumerate() {
            for (j, b) in points.iter().enumerate().skip(i + 1) {
                for c in &points[j + 1..] {
                    let Some(n) = (*b - *a).cross(*c - *a).try_normalize() else {
                        continue;
                    };
                    for n in [n, -n] {
                        let d = n.dot(*a);
                        let known = |s: &Side| s.0.dot(n) > 0.999_99 && (s.1 - d).abs() < 1e-3;
                        if !sides.iter().any(known) && points.iter().all(|p| n.dot(*p) <= d + 1e-4)
                        {
                            sides.push((n, d));
                        }
                    }
                }
            }
        }
        // Round sharp edges the sides alone would keep people too far off.
        for n in [DVec3::X, DVec3::Y, DVec3::Z]
            .into_iter()
            .flat_map(|n| [n, -n])
        {
            sides.push((
                n,
                points
                    .iter()
                    .map(|p| n.dot(*p))
                    .fold(f64::NEG_INFINITY, f64::max),
            ));
        }
        sides.into()
    }

    /// How fast it moves at some point.
    pub fn moves(&self, at: DVec3) -> DVec3 {
        self.vel + self.spin.cross(at - self.centre)
    }

    /// Gap to a capsule and the side it is measured from. Never more than the true gap.
    pub fn gap(&self, shape: Capsule, centre: DVec3, up: DVec3) -> (f64, DVec3) {
        let inv = self.rot.inverse();
        let arm = inv * up * (shape.height * 0.5 - shape.radius).max(0.0);
        let mid = inv * (centre - self.centre);
        let gap = |(n, d): &Side| n.dot(mid) - d - n.dot(arm).abs() - shape.radius;
        let far = self.sides.iter().map(|s| (gap(s), s.0));
        let (gap, n) = far
            .max_by(|a, b| a.0.total_cmp(&b.0))
            .unwrap_or((f64::MAX, DVec3::Y));
        (gap, self.rot * n)
    }

    fn sweep(&self, shape: Capsule, centre: DVec3, up: DVec3, delta: DVec3) -> Option<Hit> {
        let inv = self.rot.inverse();
        let arm = inv * up * (shape.height * 0.5 - shape.radius).max(0.0);
        let (from, way) = (inv * (centre - self.centre), inv * delta);
        // Already inside counts only when going deeper.
        let (gap, deepest) = self.gap(shape, centre, up);
        if gap <= 0.0 {
            return (deepest.dot(delta) < -1e-12)
                .then(|| self.hit(0.0, deepest, centre - deepest * shape.radius));
        }
        let (mut near, mut far, mut normal) = (0.0, 1.0, None);
        for (n, d) in self.sides.iter() {
            let gap = n.dot(from) - d - n.dot(arm).abs() - shape.radius;
            let rate = n.dot(way);
            if rate.abs() < 1e-12 {
                if gap > 0.0 {
                    return None;
                }
            } else if rate < 0.0 {
                let t = -gap / rate;
                if t >= near {
                    (near, normal) = (t, Some(*n));
                }
            } else {
                far = f64::min(far, -gap / rate);
            }
        }
        let n = self.rot * normal.filter(|_| near <= far)?;
        let reach = (up * n.dot(up).signum() * (shape.height * 0.5 - shape.radius).max(0.0))
            + n * shape.radius;
        Some(self.hit(near, n, centre + delta * near - reach))
    }

    /// Whether something moving this way goes into it at all, or starts in it and does not leave at once.
    pub fn crossed(&self, shape: Capsule, from: DVec3, delta: DVec3) -> bool {
        self.sweep(shape, from, DVec3::Y, delta).is_some()
    }

    fn hit(&self, fraction: f64, normal: DVec3, point: DVec3) -> Hit {
        Hit {
            fraction,
            normal,
            point,
            surface_velocity: self.moves(point),
        }
    }

    fn ray(&self, from: DVec3, delta: DVec3) -> Option<Hit> {
        self.sweep(
            Capsule {
                radius: 0.0,
                height: 0.0,
            },
            from,
            DVec3::Y,
            delta,
        )
    }
}

fn first(hits: impl Iterator<Item = Hit>) -> Option<Hit> {
    hits.min_by(|a, b| a.fraction.total_cmp(&b.fraction))
}

impl TestWorld {
    /// The nearest surface to a point and how it moves, for holding on to.
    pub fn nearest(&self, at: DVec3, within: f64) -> Option<Grip> {
        let dot = Capsule {
            radius: 0.0,
            height: 0.0,
        };
        let boxes = self.solids.iter().map(|s| {
            let (far, normal, _) = s.gap(dot, at, DVec3::Y);
            Grip {
                normal,
                far,
                vel: s.vel,
                spin: DVec3::ZERO,
            }
        });
        let hulls = self.convex.iter().map(|c| {
            let (far, normal) = c.gap(dot, at, DVec3::Y);
            Grip {
                normal,
                far,
                vel: c.moves(at),
                spin: c.spin,
            }
        });
        boxes
            .chain(hulls)
            .filter(|g| g.far < within)
            .min_by(|a, b| a.far.total_cmp(&b.far))
    }
}

impl Collision for TestWorld {
    fn sweep(&self, shape: Capsule, centre: DVec3, up: DVec3, delta: DVec3) -> Option<Hit> {
        first(
            self.solids
                .iter()
                .filter_map(|s| s.sweep(shape, centre, up, delta))
                .chain(
                    self.convex
                        .iter()
                        .filter_map(|c| c.sweep(shape, centre, up, delta)),
                ),
        )
    }

    fn push_out(&self, shape: Capsule, centre: DVec3, up: DVec3) -> DVec3 {
        let mut moved = DVec3::ZERO;
        let mut worst = DVec3::ZERO;
        for _ in 0..12 {
            // Only solids that reach into the shape matter, so skip those that are clear of it.
            let near = |s: &&Solid| {
                let room = s.half.length() + shape.height * 0.5 + shape.radius;
                s.centre.distance_squared(centre + moved) <= room * room
            };
            let gaps = self.solids.iter().filter(near);
            let gaps = gaps.map(|s| s.gap(shape, centre + moved, up));
            let gaps = gaps.map(|(gap, normal, _)| (gap, normal));
            let gaps = gaps.chain(self.convex.iter().map(|c| c.gap(shape, centre + moved, up)));
            match gaps.min_by(|a, b| a.0.total_cmp(&b.0)) {
                Some((gap, normal)) if gap < -1e-6 => {
                    let push = normal * -gap;
                    moved += push;
                    if push.length() > worst.length() {
                        worst = push;
                    }
                }
                _ => return moved,
            }
        }
        // Pushed back and forth between two walls.
        worst
    }

    fn ray(&self, from: DVec3, delta: DVec3) -> Option<Hit> {
        let hulls = self.convex.iter().filter_map(|c| c.ray(from, delta));
        first(
            self.solids
                .iter()
                .filter_map(|s| s.ray(from, delta))
                .chain(hulls),
        )
    }

    fn surroundings(&self, at: DVec3) -> Surroundings {
        let gravity = match self.gravity {
            Gravity::None => DVec3::ZERO,
            Gravity::Uniform(g) => g,
            Gravity::Planet { centre, g } => (centre - at).normalize_or_zero() * g,
            Gravity::Spin { point, axis, omega } => (at - point).reject_from(axis) * omega * omega,
        };
        let water = self.water.iter().find_map(|w| {
            let p = w.rot.inverse() * (at - w.centre);
            let over = p.x.abs() <= w.half.x && p.z.abs() <= w.half.z && p.y >= -w.half.y;
            over.then_some(Fluid {
                depth: w.half.y - p.y,
                flow: w.flow,
            })
        });
        Surroundings {
            gravity,
            air_density: self.air_density,
            wind: self.wind,
            rest: self.rest,
            tow: self.tow,
            grip: self.grip,
            water,
        }
    }
}
