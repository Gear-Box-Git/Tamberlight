//! Walks the player's own person at once, without waiting for the server to answer.

use crate::doors::{Crates, Ships};
use crate::rovers::Rovers;
use crate::view::{Stepping, View};
use glam::DVec3;
use tl_core::person::Stance;
use tl_core::{Pose, Tick};
use tl_foot::{FootInput, FootState};
use tl_net::{Correction, Predictor, Smoother};
use tl_sim::taxi::ride;
use tl_sim::{people_agree, step_person, AllDoors, Around};
use tl_world::World;

/// A tick and what was held in it. After a stall the ticks between `after` and it were left out.
type Step = (Tick, Tick, FootInput);

fn step(s: &mut FootState, i: &Step, world: &World, near: &Nearby) {
    if i.0 .0 > i.1 .0 + 1 {
        ride(s, &near.doors.3, i.1, Tick(i.0 .0 - 1));
    }
    step_person(s, &i.2, &near.at(world, i.0));
}

pub struct Walker {
    world: World,
    predictor: Predictor<FootState, Step>,
    last: Option<Tick>,
    smoother: Smoother,
}

/// What is round the player, besides the moons.
pub struct Nearby<'a> {
    pub doors: &'a AllDoors,
    pub ships: &'a Ships,
    pub crates: &'a Crates,
    pub rovers: &'a Rovers,
    pub view: &'a View,
}

impl Nearby<'_> {
    pub fn at<'a>(&'a self, world: &'a World, tick: Tick) -> Around<'a> {
        let mut all = self.without_rovers(world, tick);
        all.crates.extend(self.rovers.solid(self.view, None));
        all
    }

    /// For a rover, which would bump into itself.
    pub fn without_rovers<'a>(&'a self, world: &'a World, tick: Tick) -> Around<'a> {
        Around { world, doors: self.doors, ships: self.ships.aboard(self.view), crates: self.crates.solid(self.view), tick }
    }
}

impl Walker {
    pub fn new(state: FootState) -> Self {
        Self { world: World::current(), predictor: Predictor::new(state), last: None, smoother: Smoother::default() }
    }

    pub fn state(&self) -> &FootState {
        self.predictor.state()
    }

    pub fn predict(&mut self, tick: Tick, input: FootInput, near: &Nearby) {
        // The server has answered for this tick already, so it is over and its input comes too late.
        if self.last.is_some_and(|last| last >= tick) {
            return;
        }
        let world = &self.world;
        let after = self.last.replace(tick).unwrap_or(Tick(tick.0.saturating_sub(1)));
        self.predictor.predict(tick, (tick, after, input), |s, i| step(s, i, world, near));
    }

    /// Returns how far off the guess was now, in metres, if it was wrong.
    pub fn correct(&mut self, tick: Tick, truth: FootState, near: &Nearby) -> Option<f64> {
        let mut old = *self.state();
        // The server is ahead of a game that stalls. How far a tram or a taxi went since is no mistake.
        if let Some(last) = self.last.filter(|last| *last < tick) {
            ride(&mut old, &near.doors.3, last, tick);
            self.last = Some(tick);
        }
        let old = old.pose();
        let world = &self.world;
        let done = self.predictor.correct(tick, truth, people_agree, |s, i| {
            // The truth may be from among the ticks that a stall left out. Only what came after it is made up for.
            step(s, &(i.0, i.1.max(tick), i.2), world, near)
        });
        if done == Correction::None {
            return None;
        }
        let new = self.state().pose();
        if new.frame == old.frame {
            self.smoother.corrected((old.pos, old.rot), (new.pos, new.rot));
            Some(old.pos.distance(new.pos))
        } else {
            self.smoother = Smoother::default();
            Some(0.0)
        }
    }

    /// Where to draw the person, `part` of the way from the last tick to `next`, which has not come
    /// yet. `input` is what the player holds right now, so a key shows in the very next picture.
    pub fn drawn(&mut self, part: f64, dt: f64, next: Tick, input: FootInput, near: &Nearby) -> (Pose, Stepping) {
        let mut now = *self.state();
        // After a stall they may be further on than the trams and taxis that are drawn round them.
        let drawn = Tick(next.0.saturating_sub(1));
        if let Some(last) = self.last.filter(|last| *last != drawn) {
            ride(&mut now, &near.doors.3, last, drawn);
        }
        let mut ahead = now;
        step_person(&mut ahead, &input, &near.at(&self.world, next));
        // About to board or leave a ship: the next tick is measured from something else.
        let ahead = if ahead.frame == now.frame { ahead } else { now };
        let rot = now.body_rot().slerp(ahead.body_rot(), part);
        let (pos, rot) = self.smoother.apply(now.pos.lerp(ahead.pos, part), rot, dt);

        // What the mouse did since the tick. Floating, it turns the whole body, so that waits for the tick.
        let since = if matches!(now.stance, Stance::Float) { 0.0 } else { 1.0 };
        let heading = now.basis.inverse() * rot * DVec3::NEG_Z;
        let turn = now.look_yaw + since * (input.yaw - now.last_input_yaw) - (-heading.x).atan2(-heading.z);
        let tilt = now.look_pitch + since * (input.pitch - now.last_input_pitch);
        let stepping = Stepping {
            vel: now.vel.lerp(ahead.vel, part),
            stance: now.stance,
            holding: now.holding,
            look_yaw: near_zero(turn) as f32,
            look_pitch: tilt.clamp(-1.5, 1.5) as f32,
        };
        (Pose { frame: now.frame, pos, rot }, stepping)
    }
}

fn near_zero(angle: f64) -> f64 {
    angle - (angle / std::f64::consts::TAU).round() * std::f64::consts::TAU
}

#[cfg(test)]
mod tests {
    use super::*;
    use glam::DQuat;
    use tl_core::msg::{EntityKind, EntityState, ToClient};
    use tl_core::{EntityId, FrameId, Velocity, TICK_DT};
    use tl_sim::tram::line;
    use tl_world::body::VANTRY;

    /// Someone walks forward in the Tern's hold while the ship flies, and is pushed once.
    #[test]
    fn a_late_push_is_corrected_without_a_visible_jump() {
        let ship = EntityId(3);
        let pose = Pose { frame: FrameId::System, pos: DVec3::X * 5.0e10, rot: DQuat::IDENTITY };
        let mut view = View::default();
        view.spawn(EntityState { id: ship, pose, vel: Velocity::default(), ship: None, person: None }, Tick(0));
        let mut ships = Ships::default();
        ships.hear(&ToClient::Spawn { id: ship, item: None, kind: EntityKind::Ship { model: "tern".into() }, pose });
        let doors = AllDoors::default();
        let near = Nearby { doors: &doors, ships: &ships, crates: &Crates::default(), rovers: &crate::rovers::Rovers::default(), view: &view };
        let world = World::tamber();

        let mut truth = FootState::new(FrameId::Interior(ship), DVec3::new(0.0, -2.05, 1.0), DVec3::Y, 0.0);
        let start = truth.pos;
        let mut me = Walker::new(truth);
        let input = FootInput { move_dir: DVec3::NEG_Z, ..Default::default() };
        let mut history = vec![];
        let mut last: Option<DVec3> = None;
        for t in 1..=90u64 {
            step_person(&mut truth, &input, &near.at(&world, Tick(t)));
            if t == 40 {
                truth.pos += DVec3::X * 0.3; // something the client could not foresee
            }
            history.push(truth);
            me.predict(Tick(t), input, &near);
            if t > 6 {
                me.correct(Tick(t - 6), history[t as usize - 7], &near);
            }
            for part in [0.25, 0.75] {
                let (p, _) = me.drawn(part, TICK_DT / 2.0, Tick(t + 1), input, &near);
                if let Some(l) = last {
                    assert!(p.pos.distance(l) < 0.2, "jumped {} at {t}", p.pos.distance(l));
                }
                last = Some(p.pos);
            }
        }
        assert!(truth.pos.distance(start) > 2.0, "did not walk: {}", truth.pos);
        assert!(me.state().pos.distance(truth.pos) < 0.02);
    }

    /// The game stalls for a second while the player rides in a tram, and leaves ticks out.
    #[test]
    fn a_stall_leaves_nobody_behind_the_tram() {
        let (doors, view) = (AllDoors::default(), View::default());
        let near = Nearby { doors: &doors, ships: &Ships::default(), crates: &Crates::default(), rovers: &Rovers::default(), view: &view };
        let begin = Tick(1500); // under way from the port
        let car = line().car(0, begin);
        let start = FootState::new(FrameId::Body(VANTRY), car.floor(0.5, 0.2), DVec3::Y, 0.0);
        let mut me = Walker::new(start);
        for t in (1501..1530).chain(1560..1590) {
            me.predict(Tick(t), FootInput::default(), &near);
            let at = line().car(0, Tick(t)).local(me.state().pos);
            assert!((at.x - 0.5).abs() < 0.05 && (at.z - 0.2).abs() < 0.05, "at {at:.2} in the car at {t}");
        }
    }

    /// The server's answer comes from among the ticks that a stall left out, in a taxi at full speed.
    #[test]
    fn an_answer_from_the_middle_of_a_stall_leaves_nobody_outside_the_cab() {
        let mut doors = AllDoors::default();
        doors.3.set(0, 0, 3, Tick(1_000));
        let (trip, view) = (doors.3 .0[0], View::default());
        let near = Nearby { doors: &doors, ships: &Ships::default(), rovers: &Default::default(), crates: &Crates::default(), view: &view };
        let cab = |t: u64| trip.place(t as f64 * TICK_DT);
        let at = |t: u64| FootState::new(FrameId::Body(VANTRY), cab(t).floor(0.5, 0.2), DVec3::Y, 0.0);
        let mut me = Walker::new(at(1_600));
        for t in (1_601..1_610).chain([1_622, 1_623]) {
            me.predict(Tick(t), FootInput::default(), &near);
        }
        me.correct(Tick(1_615), at(1_615), &near);
        let (pos, off) = (cab(1_623).local(me.state().pos), me.drawn(0.0, 0.0, Tick(1_624), FootInput::default(), &near).0.pos.distance(me.state().pos));
        assert!((pos.x - 0.5).abs() < 0.05 && off < 0.05, "at {pos:.2} in the cab, drawn {off:.2} m from there");
        // And from after everything that this game has got to.
        assert!(me.correct(Tick(1_640), at(1_640), &near).is_none_or(|off| off < 0.05));
        let late = me.drawn(0.0, 0.0, Tick(1_625), FootInput::default(), &near).0.pos;
        assert!((cab(1_624).local(late).x - 0.5).abs() < 0.05, "drawn in the cab as it is drawn");
        for t in 1_639..1_645 {
            me.predict(Tick(t), FootInput::default(), &near);
        }
        assert!((cab(1_644).local(me.state().pos).x - 0.5).abs() < 0.05, "{:.2}", cab(1_644).local(me.state().pos));
    }
}
