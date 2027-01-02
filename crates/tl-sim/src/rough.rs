//! Solid things that are not boxes: the inside of caves, the rocks of the belt and boulders on the moons.

use crate::{hull::AllDoors, shot::Struck};
use glam::{DQuat, DVec3};
use tl_core::{FrameId, Pose, Tick, Velocity};
use tl_foot::{testworld::TestWorld, Capsule, Collision, FootState, Grip, Hit, Surroundings};
use tl_world::{boulder::Boulder, cave::Cave, rock::Rock, World};

enum Shape<'a> {
    Cave(&'a Cave),
    Rock(Rock),
    Boulder(Boulder),
}

/// One of them, and how to get from a person's axes to its own.
pub(crate) struct Rough<'a> {
    world: &'a World,
    shape: Shape<'a>,
    /// Where the person's frame is, measured in the shape's.
    frame: Pose,
    /// How the shape moves, seen from the person's frame. `linear` is that of its middle.
    vel: Velocity,
}

/// The cave that is solid round a place, if any.
pub(crate) fn cave_at<'a>(world: &'a World, here: &Pose, tick: Tick) -> Option<Rough<'a>> {
    let caves = world.caves()?;
    let still = Velocity::default();
    let (id, on) = on_moon(world, here, tick)?;
    let cave = caves.round(world, id, on.pos)?;
    let rot = cave.turn().inverse() * on.rot;
    Some(Rough { world, shape: Shape::Cave(cave), frame: Pose { frame: here.frame, pos: cave.local(on.pos) - rot * here.pos, rot }, vel: still })
}

/// The moon a place is on, and the same place in that moon's axes.
fn on_moon(world: &World, here: &Pose, tick: Tick) -> Option<(u16, Pose)> {
    let id = match here.frame {
        // Sites stand on their moon, and moons are where caves are.
        FrameId::Body(id) if world.body(id)?.ground.is_some() => id,
        FrameId::Body(id) => match world.anchor(id)?.frame {
            FrameId::Body(moon) => moon,
            _ => return None,
        },
        _ => return None,
    };
    let (on, _) = world.change_frame(&Pose { rot: DQuat::IDENTITY, ..*here }, &Velocity::default(), FrameId::Body(id), tick)?;
    Some((id, on))
}

/// Big boulders within `reach` of a place, less the ones that were cleared away for a base.
pub(crate) fn boulders_at<'a>(world: &'a World, doors: &AllDoors, here: &Pose, reach: f64, tick: Tick) -> Vec<Rough<'a>> {
    let Some((id, on)) = on_moon(world, here, tick) else { return Vec::new() };
    let mut near = world.boulders_near(id, on.pos, reach);
    if near.is_empty() {
        return Vec::new();
    }
    for base in &doors.1 {
        if base.built.pose.frame == FrameId::Body(id) {
            near.retain(|b| !b.gone(base.built.pose.pos, base.built.clear_of()));
        }
    }
    let rough = |b: Boulder| {
        let rot = b.rot.inverse() * on.rot;
        Rough { world, frame: Pose { frame: here.frame, pos: b.rot.inverse() * (on.pos - b.at) - rot * here.pos, rot }, shape: Shape::Boulder(b), vel: Velocity::default() }
    };
    near.into_iter().map(rough).collect()
}

/// Rocks of the belt within `reach` of a place.
pub(crate) fn rocks_at<'a>(world: &'a World, here: &Pose, reach: f64, tick: Tick) -> Vec<Rough<'a>> {
    let Some(belt) = world.belt() else { return Vec::new() };
    if matches!(here.frame, FrameId::Interior(_)) {
        return Vec::new();
    }
    let still = Velocity::default();
    let Some((sys, _)) = world.change_frame(&Pose { rot: DQuat::IDENTITY, ..*here }, &still, FrameId::System, tick) else { return Vec::new() };
    let seconds = tick.0 as f64 * tl_core::TICK_DT;
    let rough = |rock: Rock| {
        let pose = rock.pose(seconds);
        let rot = pose.rot.inverse() * sys.rot;
        let frame = Pose { frame: here.frame, pos: pose.rot.inverse() * (sys.pos - pose.pos) - rot * here.pos, rot };
        // Rocks only turn, so a second's worth of turn for each axis gives it all.
        let spin = DVec3::from_array([0, 1, 2].map(|i| {
            let (b, c) = (DVec3::AXES[(i + 1) % 3], DVec3::AXES[(i + 2) % 3]);
            rock.velocity(b).dot(c)
        }));
        let middle = Pose { frame: FrameId::System, pos: pose.pos, rot: DQuat::IDENTITY };
        let vel = world.change_frame(&middle, &Velocity { linear: DVec3::ZERO, angular: spin }, here.frame, tick).map_or(still, |(_, v)| v);
        Rough { world, shape: Shape::Rock(rock), frame, vel }
    };
    belt.rocks_near(sys.pos, reach, 0.0).into_iter().map(rough).collect()
}

impl Rough<'_> {
    /// The same thing for a person whose axes are turned and shifted, and move: `still` takes their
    /// own motion off a speed at a place, and `spin` is how they turn.
    pub fn placed(mut self, turn: DQuat, shift: DVec3, still: impl Fn(DVec3, DVec3) -> DVec3, spin: DVec3) -> Self {
        self.frame.rot *= turn.inverse();
        self.frame.pos -= self.frame.rot * shift;
        let middle = self.frame.rot.inverse() * -self.frame.pos;
        self.vel = Velocity { linear: still(turn * self.vel.linear, middle), angular: turn * self.vel.angular - spin };
        self
    }

    /// Metres from a point to the surface, less than 0 inside it, and the way out.
    pub fn gap(&self, at: DVec3) -> (f64, DVec3) {
        let p = self.frame.pos + self.frame.rot * at;
        let (gap, out) = match &self.shape {
            Shape::Rock(r) => r.distance(p),
            Shape::Boulder(b) => b.distance(p),
            Shape::Cave(c) => {
                // The nearest wall, found by going straight at it and looking again from there.
                let (mut q, mut out, mut first) = (p, DVec3::Y, None);
                for _ in 0..3 {
                    let (f, slope) = c.solid(self.world, q);
                    let steep = slope.length();
                    if steep < 0.05 {
                        // Between two walls equally far off.
                        return (-f, self.frame.rot.inverse() * out);
                    }
                    out = -slope / steep;
                    first.get_or_insert((-f, out));
                    q -= out * (-f / steep).clamp(-1.0, 1.0);
                }
                let off = p - q;
                // In the middle of a passage the way can lead on to the other wall, seen from behind. Nobody well
                // in the open is deep in rock.
                if let Some((gap, near)) = first.filter(|(gap, _)| *gap > FootState::RADIUS && off.dot(out) <= 0.0) {
                    return (gap, self.frame.rot.inverse() * near);
                }
                (off.length().copysign(off.dot(out)), out)
            }
        };
        (gap, self.frame.rot.inverse() * out)
    }

    /// Where a straight line first goes into a boulder.
    pub fn struck(&self, from: DVec3, along: DVec3) -> Option<Struck> {
        let Shape::Boulder(b) = &self.shape else { return None };
        let (part, normal) = b.struck_here(self.frame.pos + self.frame.rot * from, self.frame.rot * along)?;
        Some(Struck { part, normal: self.frame.rot.inverse() * normal })
    }

    /// Its middle, in the person's axes.
    pub fn middle(&self) -> DVec3 {
        self.frame.rot.inverse() * -self.frame.pos
    }

    /// How fast a point of the surface moves.
    pub fn speed(&self, at: DVec3) -> DVec3 {
        match self.shape {
            Shape::Cave(_) | Shape::Boulder(_) => DVec3::ZERO,
            Shape::Rock(_) => self.vel.linear + self.vel.angular.cross(at + self.frame.rot.inverse() * self.frame.pos),
        }
    }

    pub fn is_cave(&self) -> bool {
        matches!(self.shape, Shape::Cave(_))
    }

    /// Height of still water over a place in the cave, along the cave's own up.
    pub fn water(&self, at: DVec3) -> Option<(f64, DVec3)> {
        let Shape::Cave(c) = self.shape else { return None };
        let p = self.frame.pos + self.frame.rot * at;
        // Only in the cave: the valley outside is dry.
        c.inside(self.world, p).then_some((c.water? - p.y, self.frame.rot.inverse() * DVec3::Y))
    }

    fn capsule(&self, shape: Capsule, centre: DVec3, up: DVec3) -> (f64, DVec3, DVec3) {
        let arm = (shape.height * 0.5 - shape.radius).max(0.0);
        let balls = (arm * 2.0 / 0.25).ceil() as i32;
        let mut worst = (f64::MAX, DVec3::Y, centre);
        for i in 0..=balls {
            let ball = centre + up * arm * if balls == 0 { 0.0 } else { f64::from(i) / f64::from(balls) * 2.0 - 1.0 };
            let (gap, out) = self.gap(ball);
            if gap < worst.0 {
                worst = (gap, out, ball - out * gap);
            }
        }
        (worst.0 - shape.radius, worst.1, worst.2)
    }

    /// How far the soles of someone coming down are above the floor of a cave, and its normal. Where a
    /// floor bends, `gap` can find a wall for the lowest ball a little further off than the floor right
    /// under it. Only for coming down and standing: someone walking would catch on it.
    fn soles(&self, shape: Capsule, centre: DVec3, up: DVec3) -> Option<(f64, DVec3, DVec3)> {
        let Shape::Cave(c) = &self.shape else { return None };
        let sole = centre - up * (shape.height * 0.5).max(shape.radius);
        let (f, slope) = c.solid(self.world, self.frame.pos + self.frame.rot * sole);
        let out = self.frame.rot.inverse() * -slope.normalize_or_zero();
        // Banks and walls are for the balls.
        (out.dot(up) > 0.7 && slope.length() > 0.05).then(|| (-f / slope.length(), out, sole))
    }

    fn sweep(&self, shape: Capsule, centre: DVec3, up: DVec3, delta: DVec3) -> Option<Hit> {
        const TOUCH: f64 = 1e-4;
        let len = delta.length();
        if len < 1e-12 {
            return None;
        }
        let dir = delta / len;
        let down = shape.radius > 0.0 && dir.dot(up) < -0.99;
        let mut gone = 0.0;
        for _ in 0..200 {
            let (mut gap, mut normal, mut point) = self.capsule(shape, centre + dir * gone, up);
            if let Some(s) = self.soles(shape, centre + dir * gone, up).filter(|s| down && s.0 < gap) {
                (gap, normal, point) = s;
            }
            if gap <= TOUCH && normal.dot(dir) < -1e-6 {
                return Some(Hit { fraction: gone / len, point, normal, surface_velocity: self.speed(point) });
            }
            // Something further along may still be in the way of a slide.
            gone += (gap * 0.8).max(if gap <= TOUCH { 0.01 } else { TOUCH * 0.5 });
            if gone > len {
                return None;
            }
        }
        None
    }
}

/// Boxes and rough things together, as someone walking meets them.
pub(crate) struct Space<'a> {
    pub boxes: TestWorld,
    pub rough: Vec<Rough<'a>>,
}

impl Space<'_> {
    /// The nearest solid thing within `reach`, to hold on to.
    pub fn nearest(&self, at: DVec3, reach: f64) -> Option<Grip> {
        let rough = self.rough.iter().filter_map(|r| {
            let (far, normal) = r.gap(at);
            let spin = match r.shape {
                Shape::Rock(_) => r.vel.angular,
                Shape::Cave(_) | Shape::Boulder(_) => DVec3::ZERO,
            };
            (far < reach).then(|| Grip { normal, far, vel: r.speed(at - normal * far), spin })
        });
        rough.chain(self.boxes.nearest(at, reach)).min_by(|a, b| a.far.total_cmp(&b.far))
    }
}

impl Collision for Space<'_> {
    fn sweep(&self, shape: Capsule, centre: DVec3, up: DVec3, delta: DVec3) -> Option<Hit> {
        let hits = self.rough.iter().filter_map(|r| r.sweep(shape, centre, up, delta));
        hits.chain(self.boxes.sweep(shape, centre, up, delta)).min_by(|a, b| a.fraction.total_cmp(&b.fraction))
    }

    fn push_out(&self, shape: Capsule, centre: DVec3, up: DVec3) -> DVec3 {
        if self.rough.is_empty() {
            return self.boxes.push_out(shape, centre, up);
        }
        let (mut moved, mut worst) = (DVec3::ZERO, DVec3::ZERO);
        for _ in 0..12 {
            let mut push = self.boxes.push_out(shape, centre + moved, up);
            // The boxes give up where there is no room between them. Adding that up would carry someone through them.
            let wedged = push != DVec3::ZERO && self.boxes.push_out(shape, centre + moved + push, up).length() > 1e-3;
            for r in &self.rough {
                let (gap, out, _) = r.capsule(shape, centre + moved + push, up);
                if gap < -1e-5 {
                    push += out * -gap;
                }
                if let Some((gap, out, _)) = r.soles(shape, centre + moved + push, up).filter(|s| s.0 < -1e-3) {
                    push += up * (-gap / out.dot(up));
                }
            }
            if push == DVec3::ZERO {
                return moved;
            }
            moved += push;
            if push.length() > worst.length() {
                worst = push;
            }
            if wedged {
                break;
            }
        }
        worst
    }

    fn ray(&self, from: DVec3, delta: DVec3) -> Option<Hit> {
        let thin = Capsule { radius: 0.0, height: 0.0 };
        let hits = self.rough.iter().filter_map(|r| r.sweep(thin, from, DVec3::Y, delta));
        hits.chain(self.boxes.ray(from, delta)).min_by(|a, b| a.fraction.total_cmp(&b.fraction))
    }

    fn surroundings(&self, at: DVec3) -> Surroundings {
        self.boxes.surroundings(at)
    }
}
