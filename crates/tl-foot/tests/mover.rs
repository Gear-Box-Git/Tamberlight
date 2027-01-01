use glam::{DQuat, DVec3, EulerRot};
use std::f64::consts::{PI, TAU};
use tl_core::{person::Stance, EntityId, FrameId, Pose, TICK_DT};
use tl_foot::{
    grab_ladder, leave_seat, pick_up, put_down, sit, step,
    testworld::{Gravity, TestWorld, Water},
    Capsule, Climb, Collision, Exit, FootInput, FootState, Ladder,
};

const FRAME: FrameId = FrameId::Body(1);
const Y: DVec3 = DVec3::Y;

fn v(x: f64, y: f64, z: f64) -> DVec3 {
    DVec3::new(x, y, z)
}

/// A person in a world. Checks every tick that they are finite, clear of walls and did not jump about.
struct Sim {
    w: TestWorld,
    s: FootState,
    i: FootInput,
}

impl Sim {
    fn new(w: TestWorld, pos: DVec3) -> Self {
        let g = w.surroundings(pos).gravity;
        let up = if g == DVec3::ZERO { Y } else { -g.normalize() };
        Self {
            w,
            s: FootState::new(FRAME, pos, up, 0.0),
            i: FootInput::default(),
        }
    }
    fn press(&mut self, x: f64, z: f64, run: bool) -> &mut Self {
        self.i.move_dir = v(x, 0.0, z);
        self.i.run = run;
        self
    }
    fn tick(&mut self) {
        self.w.advance(TICK_DT);
        let before = self.s;
        step(&mut self.s, &self.i, &self.w, TICK_DT);
        check(&self.w, &before, &self.s);
    }
    fn secs(&mut self, t: f64) -> &mut Self {
        for _ in 0..(t / TICK_DT).round() as u32 {
            self.tick();
        }
        self
    }
    fn until(&mut self, what: &str, most: f64, done: impl Fn(&FootState) -> bool) -> f64 {
        for n in 0..(most / TICK_DT) as u32 {
            if done(&self.s) {
                return f64::from(n) * TICK_DT;
            }
            self.tick();
        }
        panic!("never {what}: {:?}", self.s);
    }
    fn jump(&mut self) -> &mut Self {
        self.i.jump = true;
        self.tick();
        self.i.jump = false;
        self
    }
}

fn check(w: &TestWorld, a: &FootState, b: &FootState) {
    let numbers = [
        b.pos,
        b.vel,
        v(b.look_yaw, b.look_pitch, b.body_yaw),
        v(b.height, b.air_time, b.landed_at),
    ];
    assert!(
        numbers.iter().all(|x| x.is_finite()) && b.basis.is_finite(),
        "not finite: {b:?}"
    );
    let deep = w.overlap(b.capsule(), b.centre(), b.up());
    assert!(deep < 0.02, "{deep} into a wall: {b:?}\nfrom {a:?}");
    // The middle of the body, because the soles swing when the body turns about its middle.
    let moved = b.centre() - a.centre();
    let speed = a.vel.length().max(b.vel.length()) + a.floor_vel.length();
    let allowed = speed * TICK_DT
        + 0.02
        + if a.grounded || a.stance == Stance::Swim {
            0.36
        } else {
            0.1
        };
    assert!(
        moved.length() < allowed,
        "jumped {moved}: {b:?}\nfrom {a:?}"
    );
}

fn ang(a: f64) -> f64 {
    (a + PI).rem_euclid(TAU) - PI
}

#[test]
fn every_direction_reaches_its_speed() {
    for k in 0..16 {
        let a = f64::from(k) * TAU / 16.0;
        let (x, z) = (a.sin(), -a.cos());
        for (run, crouch) in [(false, false), (true, false), (false, true)] {
            let mut sim = Sim::new(TestWorld::flat(), DVec3::ZERO);
            sim.i.yaw = 0.7;
            sim.i.crouch = crouch;
            sim.press(x, z, run).secs(1.0);
            let want = if crouch {
                1.0
            } else if run {
                5.5 / ((z / if z > 0.0 { 0.6 } else { 1.0 }).powi(2) + (x / 0.8).powi(2)).sqrt()
            } else {
                1.5
            };
            let dir = DQuat::from_rotation_y(0.7) * v(x, 0.0, z);
            assert!(
                (sim.s.vel - dir * want).length() < 0.02,
                "{k} {run} {crouch}: {} not {}",
                sim.s.vel,
                dir * want
            );
            assert!((sim.s.pos.normalize() - dir).length() < 0.01);
            assert!(sim.s.grounded && sim.s.pos.y.abs() < 0.01);
            assert!(
                ang(sim.s.body_yaw - 0.7).abs() < 0.01,
                "body faces the view"
            );
            assert_eq!(sim.s.stance == Stance::Crouch, crouch);
            let t = sim
                .press(0.0, 0.0, false)
                .until("stopped", 0.35, |s| s.vel.length() < 1e-9);
            assert!(t > 0.03);
        }
    }
    let mut half = Sim::new(TestWorld::flat(), DVec3::ZERO);
    half.press(0.0, -0.5, false).secs(1.0);
    assert!((half.s.vel.length() - 0.75).abs() < 0.01);
}

#[test]
fn body_follows_the_view_only_when_the_neck_runs_out() {
    let mut sim = Sim::new(TestWorld::flat(), DVec3::ZERO);
    sim.i.yaw = 0.9;
    sim.secs(1.0);
    assert_eq!(sim.s.body_yaw, 0.0);
    sim.i.yaw = 2.0;
    sim.tick();
    assert!(sim.s.body_yaw < 0.3);
    sim.secs(1.0);
    assert!((sim.s.look_yaw - sim.s.body_yaw - PI / 3.0).abs() < 0.01);
}

#[test]
fn stairs_both_ways() {
    for (rise, tread) in [(0.17, 0.28), (0.25, 0.25), (0.35, 0.4)] {
        for (run, laden) in [(false, false), (true, false), (true, true)] {
            let mut w = TestWorld::flat();
            w.stairs(v(0.0, 0.0, -3.0), 20, rise, tread, 2.0);
            let (len, top) = (20.0 * tread, 20.0 * rise);
            w.block(v(0.0, top * 0.5, -3.0 - len - 5.0), v(1.0, top * 0.5, 5.0));
            let mut sim = Sim::new(w, DVec3::ZERO);
            if laden {
                pick_up(&mut sim.s, EntityId(9), 1000.0);
            }
            let speed = if run && !laden { 5.5 } else { 1.5 };
            for (z, there) in [(-1.0, -3.0 - len - 1.0), (1.0, -2.0)] {
                if z > 0.0 {
                    sim.i.yaw = PI; // Turn round, so it is still forwards.
                    sim.secs(0.5);
                }
                sim.press(0.0, -1.0, run);
                let far = (sim.s.pos.z - there).abs();
                let mut t = 0.0;
                while (sim.s.pos.z - there) * z < 0.0 {
                    sim.tick();
                    t += TICK_DT;
                    assert!(
                        sim.s.grounded,
                        "left the ground: {rise} {run} {z} {:?}",
                        sim.s
                    );
                    assert!(t < 60.0, "stuck: {:?}", sim.s);
                }
                let mean = far / t;
                assert!(mean > speed * 0.85, "{rise} run {run} dir {z}: {mean} m/s");
                sim.press(0.0, 0.0, false).secs(0.5);
                let level = if z < 0.0 { top } else { 0.0 };
                assert!((sim.s.pos.y - level).abs() < 0.02);
            }
        }
    }
}

#[test]
fn steps_up_to_the_limit_only() {
    for (h, yes) in [
        (0.05, true),
        (0.2, true),
        (0.35, true),
        (0.45, false),
        (0.6, false),
    ] {
        for x in [0.0, 0.5] {
            for run in [false, true] {
                let mut w = TestWorld::flat();
                w.block(v(0.0, h * 0.5, -12.0), v(15.0, h * 0.5, 10.0));
                let mut sim = Sim::new(w, DVec3::ZERO);
                sim.press(x, -1.0, run).secs(2.5);
                assert!(
                    (sim.s.pos.y - if yes { h } else { 0.0 }).abs() < 0.02,
                    "{h} {x} {run}: {}",
                    sim.s.pos
                );
            }
        }
    }
}

#[test]
fn slopes() {
    for deg in [10.0f64, 25.0, 40.0, 45.0, 50.0, 60.0, 75.0] {
        for (run, laden) in [(false, false), (true, false), (true, true)] {
            let mut w = TestWorld::flat();
            w.ramp(v(0.0, 0.0, -3.0), deg.to_radians(), 40.0, 10.0);
            let mut sim = Sim::new(w, DVec3::ZERO);
            if laden {
                pick_up(&mut sim.s, EntityId(9), 1000.0);
            }
            sim.press(0.0, -1.0, run).secs(4.0);
            if deg > 45.0 {
                assert!(sim.s.pos.y < 0.3, "climbed {deg}: {:?}", sim.s);
                continue;
            }
            assert!(
                sim.s.pos.y > 0.45 && sim.s.grounded,
                "{deg} {run}: {:?}",
                sim.s
            );
            sim.press(0.0, 0.0, false).secs(0.4);
            let rest = sim.s.pos;
            sim.secs(3.0);
            assert!((sim.s.pos - rest).length() < 1e-6, "creeps on {deg}");
            sim.press(0.0, 1.0, run);
            while sim.s.pos.z < -2.0 {
                sim.tick();
                assert!(sim.s.grounded, "flew off {deg}: {:?}", sim.s);
            }
        }
    }
    // Put on a slope too steep to stand on, a person slides down it.
    let mut w = TestWorld::flat();
    w.ramp(v(0.0, 0.0, 0.0), 55f64.to_radians(), 20.0, 10.0);
    let mut sim = Sim::new(w, v(0.0, 7.5, -5.0));
    sim.until("at the bottom", 5.0, |s| s.grounded && s.pos.y < 0.1);
}

#[test]
fn lifts_and_trams() {
    let mut w = TestWorld::flat();
    let lift = w.block(v(0.0, 0.0, 0.0), v(2.0, 0.1, 2.0));
    let mut sim = Sim::new(w, v(0.0, 0.11, 0.0));
    sim.secs(0.2);
    for (vel, t) in [(2.0, 4.0), (0.0, 1.0), (-3.0, 2.5), (0.0, 0.5), (4.0, 1.0)] {
        sim.w.solids[lift].vel = Y * vel;
        for _ in 0..(t * 30.0) as u32 {
            sim.tick();
            assert!(sim.s.grounded, "{vel}: {:?}", sim.s);
        }
        let top = sim.w.solids[lift].centre.y + 0.1;
        assert!(
            (sim.s.pos.y - top).abs() < 0.02,
            "{vel}: {} over {top}",
            sim.s.pos.y
        );
        assert!((sim.s.vel.y - vel).abs() < 1e-6);
    }
    // A jump on a rising lift adds to its speed.
    sim.jump();
    assert!(sim.s.vel.y > 6.5);

    let mut w = TestWorld::flat();
    let tram = w.block(v(0.0, 0.0, 0.0), v(20.0, 0.5, 2.0));
    let mut sim = Sim::new(w, v(0.0, 0.51, 0.0));
    sim.secs(0.2);
    sim.w.solids[tram].vel = v(8.0, 0.0, 0.0);
    sim.secs(2.0);
    assert!((sim.s.pos.x - sim.w.solids[tram].centre.x).abs() < 0.6);
    assert!((sim.s.vel.x - 8.0).abs() < 1e-6 && (sim.s.floor_vel.x - 8.0).abs() < 1e-6);
    let aboard = sim.s.pos.x - sim.w.solids[tram].centre.x;
    sim.jump();
    assert!(!sim.s.grounded && (sim.s.vel.x - 8.0).abs() < 1e-6);
    sim.until("landed", 1.0, |s| s.grounded);
    assert!((sim.s.pos.x - sim.w.solids[tram].centre.x - aboard).abs() < 0.01);
}

#[test]
fn a_moving_wall_pushes_people_along() {
    let mut w = TestWorld::flat();
    let wall = w.block(v(-3.0, 1.5, 0.0), v(0.5, 1.5, 3.0));
    w.solids[wall].vel = v(2.0, 0.0, 0.0);
    let mut sim = Sim::new(w, DVec3::ZERO);
    sim.secs(3.0);
    assert!((sim.s.pos.x - 3.8).abs() < 0.05, "{}", sim.s.pos);
}

#[test]
fn jump_height_depends_on_weight() {
    for (g, want) in [(9.81, 0.5), (3.7, 1.32), (0.9, 5.44)] {
        let mut w = TestWorld::flat();
        w.gravity = Gravity::Uniform(-Y * g);
        let mut sim = Sim::new(w, DVec3::ZERO);
        sim.secs(0.1).jump();
        let mut top: f64 = 0.0;
        let mut landed = 0.0;
        while !sim.s.grounded {
            sim.tick();
            top = top.max(sim.s.pos.y);
            landed = sim.s.landed_at;
        }
        assert!((top - want).abs() < 0.03, "{g}: {top}");
        assert!((landed - 3.13).abs() < 0.35, "landed at {landed}");
        sim.tick();
        assert_eq!(sim.s.landed_at, 0.0);
        // Holding the button does not jump again.
        sim.i.jump = true;
        sim.tick();
        sim.until("landed", 10.0, |s| s.grounded);
        sim.secs(0.2);
        assert!(sim.s.grounded);
    }
}

#[test]
fn walking_works_in_low_gravity() {
    let mut w = TestWorld::flat();
    w.gravity = Gravity::Uniform(-Y * 0.6);
    w.stairs(v(0.0, 0.0, -3.0), 5, 0.17, 0.28, 3.0);
    let mut sim = Sim::new(w, DVec3::ZERO);
    sim.press(0.0, -1.0, true);
    while sim.s.pos.z > -4.2 {
        sim.tick();
        assert!(sim.s.grounded);
    }
    assert!(sim.s.vel.length() > 3.0);
}

#[test]
fn a_late_jump_still_counts_once() {
    for (late, ok) in [(2, true), (8, false)] {
        let mut w = TestWorld::new(Gravity::Uniform(-Y * 9.81));
        w.block(v(0.0, 9.5, 0.0), v(2.0, 0.5, 2.0));
        let mut sim = Sim::new(w, v(0.0, 10.0, 0.0));
        sim.press(0.0, -1.0, true)
            .until("over the edge", 2.0, |s| !s.grounded);
        for _ in 0..late {
            sim.tick();
        }
        sim.jump();
        assert_eq!(sim.s.vel.y > 2.0, ok);
        sim.tick();
        sim.jump();
        assert!(sim.s.vel.y < 2.9, "no second jump");
    }
}

#[test]
fn air_control_is_weak() {
    let mut sim = Sim::new(TestWorld::flat(), DVec3::ZERO);
    sim.press(0.0, -1.0, true).secs(1.0).jump();
    sim.press(0.0, 1.0, true).secs(0.3);
    assert!(sim.s.vel.z < -4.0 && sim.s.vel.z > -5.0);
}

#[test]
fn crouch_under_a_low_roof() {
    let mut w = TestWorld::flat();
    w.block(v(0.0, 1.8, -4.0), v(2.0, 0.4, 2.0)); // 1.4 m of headroom.
    let mut sim = Sim::new(w, DVec3::ZERO);
    sim.press(0.0, -1.0, false).secs(3.0);
    assert!(sim.s.pos.z > -2.0, "walked in standing");
    sim.i.crouch = true;
    sim.secs(2.0);
    assert!(sim.s.pos.z < -2.5);
    sim.press(0.0, 0.0, false).i.crouch = false;
    sim.secs(0.5);
    assert!(sim.s.stance == Stance::Crouch && sim.s.height == 1.2);
    sim.press(0.0, -1.0, true).secs(6.0);
    assert!(sim.s.stance == Stance::Stand && sim.s.height == 1.8 && sim.s.pos.z < -6.0);
}

fn odd_turns() -> [DQuat; 5] {
    [
        DQuat::IDENTITY,
        DQuat::from_rotation_x(PI),
        DQuat::from_rotation_z(PI / 2.0),
        DQuat::from_euler(EulerRot::XYZ, 0.7, -1.9, 2.4),
        DQuat::from_euler(EulerRot::XYZ, -2.1, 0.4, 1.0),
    ]
}

/// A deck 4 m up with a ladder on its edge.
fn ladder_world() -> TestWorld {
    let mut w = TestWorld::flat();
    w.block(v(0.0, 2.0, -3.1), v(3.0, 2.0, 3.0));
    w.ladders.push(Ladder {
        bottom: DVec3::ZERO,
        up: Y,
        out: DVec3::Z,
        length: 4.0,
    });
    w
}

#[test]
fn ladder_both_ways_at_odd_angles() {
    for q in odd_turns() {
        let offset = v(5.0, -30.0, 12.0);
        let w = ladder_world().placed(q, offset);
        let ladder = w.ladders[0];
        let home = |s: &FootState| q.inverse() * (s.pos - offset);
        let mut sim = Sim::new(w, q * v(0.3, 0.0, 0.9) + offset);
        sim.secs(0.2);
        assert!(grab_ladder(&mut sim.s, ladder));
        sim.press(0.0, -1.0, false).secs(1.5);
        let p = home(&sim.s);
        assert!(
            (p.z - Ladder::STAND_OFF).abs() < 0.01 && p.x.abs() < 0.01,
            "{p}"
        );
        assert!(sim.s.stance == Stance::Climb && (sim.s.vel.length() - 0.9).abs() < 0.01);
        let facing = q.inverse() * sim.s.body_rot() * DVec3::NEG_Z;
        assert!((facing - DVec3::NEG_Z).length() < 0.01);
        let t = sim.until("up", 6.0, |s| s.climb.is_none());
        assert!(t > 2.0);
        let p = home(&sim.s);
        assert!(
            (p.y - 4.0).abs() < 0.02 && p.z < -0.1 && sim.s.grounded,
            "{p}"
        );

        sim.press(0.0, 0.0, false).secs(0.3);
        assert!(grab_ladder(&mut sim.s, ladder));
        sim.press(0.0, 1.0, false)
            .until("down", 7.0, |s| s.climb.is_none());
        assert!(home(&sim.s).y.abs() < 0.02 && sim.s.grounded);

        assert!(grab_ladder(&mut sim.s, ladder));
        sim.press(0.0, -1.0, false).secs(2.0).jump();
        assert!(sim.s.climb.is_none());
        sim.press(0.0, 0.0, false)
            .until("down", 2.0, |s| s.grounded);
        assert!(home(&sim.s).z > 0.6);
    }
}

#[test]
fn ladder_through_a_hatch_steps_off_sideways() {
    let mut w = TestWorld::flat();
    w.block(v(0.0, 3.0, -0.6), v(4.0, 3.0, 0.5)); // Wall behind it, up past the next deck.
    for x in [-2.6, 2.6] {
        w.block(v(x, 3.0, 2.0), v(2.0, 0.1, 2.1));
    }
    let ladder = Ladder {
        bottom: DVec3::ZERO,
        up: Y,
        out: DVec3::Z,
        length: 3.1,
    };
    let mut sim = Sim::new(w, v(0.0, 0.0, 0.5));
    assert!(grab_ladder(&mut sim.s, ladder));
    sim.press(0.0, -1.0, false)
        .until("off", 8.0, |s| s.climb.is_none());
    assert!(
        (sim.s.pos.y - 3.1).abs() < 0.02 && sim.s.pos.x.abs() > 0.5,
        "{:?}",
        sim.s
    );
}

#[test]
fn ladder_without_weight() {
    let mut w = ladder_world();
    w.gravity = Gravity::None;
    let ladder = w.ladders[0];
    let mut sim = Sim::new(w, v(0.2, 1.0, 0.8));
    assert!(grab_ladder(&mut sim.s, ladder));
    sim.press(0.0, -1.0, false)
        .until("up", 6.0, |s| s.climb.is_none());
    sim.press(0.0, 0.0, false).secs(0.2);
    assert!(sim.s.stance == Stance::Float && sim.s.pos.y > 3.5);
}

#[test]
fn mantle_up_to_two_metres() {
    for q in odd_turns() {
        for (h, yes) in [(0.6, true), (1.2, true), (2.0, true), (2.2, false)] {
            let mut w = TestWorld::flat();
            w.block(v(0.0, h * 0.5, -3.0), v(3.0, h * 0.5, 2.0));
            let w = w.placed(q, DVec3::ZERO);
            let mut sim = Sim::new(w, q * v(0.0, 0.0, -0.4));
            // Face the ledge whatever heading the basis came out with.
            let ahead = sim.s.basis.inverse() * q * DVec3::NEG_Z;
            sim.i.yaw = (-ahead.x).atan2(-ahead.z);
            sim.press(0.0, -1.0, false).secs(0.4);
            sim.jump();
            assert_eq!(
                matches!(sim.s.climb, Some(Climb::Mantle { .. })),
                yes,
                "{h}"
            );
            if yes {
                let t = sim.until("up", 1.3, |s| s.climb.is_none());
                assert!(t > 0.5 && t < 1.15, "{h}: {t}");
                assert!(((q.inverse() * sim.s.pos).y - h).abs() < 0.03 && sim.s.grounded);
            }
        }
    }
    // No room on top.
    let mut w = TestWorld::flat();
    w.block(v(0.0, 0.5, -3.0), v(3.0, 0.5, 2.0));
    w.block(v(0.0, 2.5, -3.0), v(3.0, 0.5, 2.0));
    let mut sim = Sim::new(w, v(0.0, 0.0, -0.6));
    sim.press(0.0, -1.0, false).secs(0.1).jump();
    assert!(sim.s.climb.is_none());
}

/// A 4 m deep pool with a wall at -Z and a beach at +Z.
fn pool() -> TestWorld {
    let mut w = TestWorld::new(Gravity::Uniform(-Y * 9.81));
    w.block(v(0.0, -4.5, 0.0), v(20.0, 0.5, 40.0));
    w.block(v(0.0, -2.2, -12.0), v(20.0, 2.4, 4.0)); // Bank, top 0.2 m above the water.
    w.ramp(v(0.0, 1.0, 20.0), -0.3, 30.0, 40.0);
    let end = w.solids.last_mut().unwrap();
    end.centre = v(0.0, 1.0, 20.0) + end.rot * v(0.0, -0.5, 0.0);
    w.water.push(Water {
        centre: v(0.0, -2.0, 0.0),
        half: v(20.0, 2.0, 40.0),
        rot: DQuat::IDENTITY,
        flow: DVec3::ZERO,
    });
    w
}

#[test]
fn swimming() {
    let mut sim = Sim::new(pool(), v(0.0, 0.5, 0.0));
    sim.secs(5.0);
    assert!(
        sim.s.stance == Stance::Swim && (sim.s.pos.y + 1.55).abs() < 0.05,
        "{:?}",
        sim.s
    );
    sim.press(0.0, -1.0, false).secs(1.5);
    assert!((sim.s.vel.length() - 1.6).abs() < 0.05 && (sim.s.pos.y + 1.55).abs() < 0.1);
    // Dive, then float back up without leaping out.
    sim.i.pitch = -1.3;
    sim.secs(1.2);
    assert!(sim.s.pos.y < -2.8, "{}", sim.s.pos);
    sim.i.pitch = 1.3;
    for _ in 0..200 {
        sim.tick();
        assert!(sim.s.pos.y < -1.2, "leapt out: {}", sim.s.pos);
    }
    // Out over the bank.
    sim.i.pitch = 0.0;
    sim.until("on the bank", 12.0, |s| s.grounded && s.climb.is_none());
    assert!((sim.s.pos.y - 0.2).abs() < 0.03, "{}", sim.s.pos);
    sim.secs(0.3);
    assert_eq!(sim.s.height, 1.8);

    // Back across and out up the beach, slower while wading.
    let mut sim = Sim::new(pool(), v(0.0, -1.5, 0.0));
    sim.i.yaw = PI;
    sim.press(0.0, -1.0, true)
        .until("wading", 20.0, |s| s.grounded);
    sim.secs(0.5);
    assert!(sim.s.vel.length() < 3.5, "{}", sim.s.vel);
    sim.until("dry", 10.0, |s| s.pos.y > 0.3);
    assert!(sim.s.grounded && sim.s.vel.length() > 5.0);
}

#[test]
fn currents_carry_swimmers() {
    let mut w = pool();
    w.water[0].flow = v(1.0, 0.0, 0.0);
    let mut sim = Sim::new(w, v(0.0, -1.5, 0.0));
    sim.secs(4.0);
    assert!((sim.s.vel.x - 1.0).abs() < 0.01 && sim.s.pos.x > 3.0);
}

#[test]
fn floating_moves_turns_and_settles() {
    let mut sim = Sim::new(TestWorld::new(Gravity::None), DVec3::ZERO);
    sim.tick();
    for (dir, axis) in [(-DVec3::Z, -DVec3::Z), (DVec3::X, DVec3::X), (Y, Y)] {
        sim.s.vel = DVec3::ZERO;
        sim.i.move_dir = dir;
        sim.secs(3.0);
        assert!((sim.s.vel - axis * 3.0).length() < 0.01);
    }
    sim.i.move_dir = DVec3::ZERO;
    sim.secs(0.5);
    assert!(sim.s.vel.length() > 1.0, "slows down, not at once");
    sim.secs(1.0);
    assert!(sim.s.vel.length() < 0.01);
    let middle = sim.s.centre();
    sim.i.yaw += 0.15;
    sim.tick();
    let ahead = sim.s.body_rot() * DVec3::NEG_Z;
    assert!((ahead - DQuat::from_rotation_y(0.15) * DVec3::NEG_Z).length() < 1e-9);
    // All the way over, forwards.
    for _ in 0..40 {
        sim.i.pitch -= PI / 40.0;
        sim.tick();
    }
    assert!((sim.s.up() + Y).length() < 1e-6, "{}", sim.s.up());
    sim.i.roll = 1.0;
    let before = sim.s.basis;
    sim.tick();
    let head = before.inverse() * sim.s.up();
    assert!(head.x < -0.04 && head.z.abs() < 1e-9, "rolls left: {head}");
    assert!(
        (sim.s.centre() - middle).length() < 0.02,
        "turns about the middle"
    );
}

#[test]
fn floating_into_a_wall_does_not_bounce() {
    let mut w = TestWorld::new(Gravity::None);
    w.room(DVec3::ZERO, v(3.0, 3.0, 3.0));
    let mut sim = Sim::new(w, DVec3::ZERO);
    sim.press(0.3, -1.0, false).secs(4.0);
    assert!(
        sim.s.vel.z.abs() < 1e-6 && (sim.s.pos.z + 2.7).abs() < 0.02,
        "{:?}",
        sim.s
    );
    // Look straight at the floor while against the wall: the body has to come off the wall to fit.
    for _ in 0..30 {
        sim.i.pitch -= PI / 60.0;
        sim.tick();
    }
}

#[test]
fn weight_comes_and_goes_smoothly() {
    for angle in [0.3, 1.5, 2.6, PI] {
        let mut w = TestWorld::new(Gravity::Uniform(-Y * 9.81));
        w.room(DVec3::ZERO, v(4.0, 3.0, 4.0));
        let mut sim = Sim::new(w, v(0.0, -3.0, 0.0));
        sim.i.yaw = 0.8;
        sim.i.pitch = 0.4;
        sim.secs(0.5);
        let mut view = sim.s.view_rot();
        let mut watch = |sim: &mut Sim, secs: f64| {
            for _ in 0..(secs * 30.0) as u32 {
                sim.tick(); // Position is checked in there.
                let now = sim.s.view_rot();
                assert!(
                    now.angle_between(view) < 0.2,
                    "view jumped by {}",
                    now.angle_between(view)
                );
                view = now;
            }
        };
        sim.w.gravity = Gravity::None;
        sim.i.move_dir = Y;
        watch(&mut sim, 1.0);
        assert!(sim.s.stance == Stance::Float && !sim.s.grounded);
        assert!(sim.s.look_pitch.abs() < 0.05, "body lines up with the view");
        sim.i.move_dir = DVec3::ZERO;
        sim.w.gravity = Gravity::Uniform(DQuat::from_rotation_x(angle) * -Y * 6.0);
        watch(&mut sim, 3.0);
        let up = DQuat::from_rotation_x(angle) * Y;
        assert!((sim.s.up() - up).length() < 1e-6, "upright again: {angle}");
        assert_ne!(sim.s.stance, Stance::Float);
        sim.w.gravity = Gravity::Uniform(up * -0.32);
        watch(&mut sim, 0.2);
        assert_ne!(sim.s.stance, Stance::Float);
        sim.w.gravity = Gravity::Uniform(up * -0.2);
        watch(&mut sim, 0.2);
        assert_eq!(sim.s.stance, Stance::Float);
        sim.w.gravity = Gravity::Uniform(up * -0.32);
        watch(&mut sim, 0.2);
        assert_eq!(sim.s.stance, Stance::Float);
    }
}

#[test]
fn dampeners_bring_a_floating_person_to_rest_and_without_them_they_drift() {
    // Beside a ship on its way.
    let ship = v(40.0, -5.0, 210.0);
    let start = |dampeners: bool| {
        let mut w = TestWorld::new(Gravity::None);
        w.rest = Some(ship);
        let mut sim = Sim::new(w, DVec3::ZERO);
        sim.s.vel = ship;
        sim.i.dampeners = dampeners;
        sim.i.move_dir = v(1.0, 0.0, 0.0);
        (0..60).for_each(|_| step(&mut sim.s, &sim.i, &sim.w, TICK_DT));
        assert!((sim.s.vel - ship - v(3.0, 0.0, 0.0)).length() < 0.05);
        sim.i.move_dir = DVec3::ZERO;
        (0..60).for_each(|_| step(&mut sim.s, &sim.i, &sim.w, TICK_DT));
        sim
    };
    assert!((start(true).s.vel - ship).length() < 1e-9, "at rest");
    let mut sim = start(false);
    assert!(
        (sim.s.vel - ship - v(3.0, 0.0, 0.0)).length() < 0.05,
        "drifts"
    );
    // Switched on again, and turned to push another way: only what is asked for is left.
    sim.i.dampeners = true;
    sim.i.move_dir = v(0.0, 1.0, 0.0);
    (0..60).for_each(|_| step(&mut sim.s, &sim.i, &sim.w, TICK_DT));
    assert!((sim.s.vel - ship - v(0.0, 3.0, 0.0)).length() < 1e-9);
    // Far from everything there is nothing to stop beside.
    sim.w.rest = None;
    sim.i.move_dir = DVec3::ZERO;
    let before = sim.s.vel;
    (0..60).for_each(|_| step(&mut sim.s, &sim.i, &sim.w, TICK_DT));
    assert_eq!(sim.s.vel, before);
}

#[test]
fn positive_roll_tips_a_floating_person_to_their_left() {
    let mut sim = Sim::new(TestWorld::new(Gravity::None), DVec3::ZERO);
    sim.i.roll = 1.0;
    (0..15).for_each(|_| step(&mut sim.s, &sim.i, &sim.w, TICK_DT));
    // Half a second: the head has gone to the left, and they still face the same way.
    let (up, ahead) = (sim.s.view_rot() * Y, sim.s.view_rot() * -DVec3::Z);
    assert!(
        (up.x.abs() - 0.75_f64.sin()).abs() < 0.02 && up.x < 0.0,
        "{up}"
    );
    assert!((ahead + DVec3::Z).length() < 1e-6);
}

#[test]
fn round_a_small_planet_and_a_spinning_ring() {
    let mut w = TestWorld::new(Gravity::Planet {
        centre: DVec3::ZERO,
        g: 5.0,
    });
    for k in 0..240 {
        let q = DQuat::from_rotation_x(-f64::from(k) * TAU / 240.0);
        w.turned_block(q * v(0.0, 29.5, 0.0), v(4.0, 0.5, 0.45), q);
    }
    let mut sim = Sim::new(w, v(0.0, 30.0, 0.0));
    let mut around = 0.0;
    sim.press(0.0, -1.0, true);
    while around < TAU * 1.1 {
        let a = sim.s.pos;
        sim.tick();
        around += a.angle_between(sim.s.pos);
        assert!(
            sim.s.grounded && sim.s.up().dot(sim.s.pos.normalize()) > 0.9999,
            "{:?}",
            sim.s
        );
        assert!(sim.s.pos.x.abs() < 0.1);
    }

    let mut w = TestWorld::new(Gravity::Spin {
        point: DVec3::ZERO,
        axis: DVec3::X,
        omega: 0.4,
    });
    for k in 0..240 {
        let q = DQuat::from_rotation_x(f64::from(k) * TAU / 240.0);
        w.turned_block(q * v(0.0, -50.5, 0.0), v(4.0, 0.5, 0.7), q);
    }
    let mut sim = Sim::new(w, v(0.0, -49.98, 0.0));
    sim.press(0.0, -1.0, true).secs(10.0);
    assert!(sim.s.grounded && sim.s.vel.length() > 5.3, "{:?}", sim.s);
    assert!((sim.s.up() + sim.s.pos.normalize()).length() < 0.01);
    // Straight up the spoke to where there is no weight.
    sim.press(0.0, 0.0, false);
    sim.s.pos *= 0.03;
    step(&mut sim.s, &sim.i, &sim.w, TICK_DT);
    assert_eq!(sim.s.stance, Stance::Float);
}

#[test]
fn seats() {
    let mut w = TestWorld::new(Gravity::Uniform(-Y * 9.81));
    w.room(v(0.0, 1.5, 0.0), v(1.5, 1.5, 1.5));
    w.block(v(0.0, 0.5, -1.0), v(1.5, 0.5, 0.5)); // Console ahead.
    let seat = Pose {
        frame: FRAME,
        pos: v(0.0, 0.1, 0.0),
        rot: DQuat::from_rotation_y(0.0),
    };
    let mut sim = Sim::new(w, v(1.0, 0.0, 1.0));
    sit(&mut sim.s, seat);
    sim.i.yaw = 1.0;
    sim.press(0.0, -1.0, true).secs(0.5);
    assert!(
        sim.s.stance == Stance::Seated
            && sim.s.pos == seat.pos
            && (sim.s.look_yaw - 1.0).abs() < 1e-9
    );

    let blocked = Exit {
        pos: v(0.0, 0.0, -1.0),
        yaw: 0.0,
    };
    let outside = Exit {
        pos: v(2.0, 0.0, 0.0),
        yaw: 0.0,
    };
    let good = Exit {
        pos: v(0.9, 0.0, 0.5),
        yaw: 1.2,
    };
    let seated = sim.s;
    assert!(leave_seat(&mut sim.s, &sim.w, &[blocked, outside, good]));
    assert!((sim.s.pos - good.pos).length() < 0.03);
    assert!(
        (sim.s.view_rot() * DVec3::NEG_Z - DQuat::from_rotation_y(1.2) * DVec3::NEG_Z).length()
            < 1e-6
    );
    sim.press(0.0, 0.0, false).secs(0.5);
    assert!(sim.s.stance == Stance::Stand && sim.s.grounded);

    sim.s = seated;
    assert!(leave_seat(&mut sim.s, &sim.w, &[blocked, outside]));
    sim.secs(0.5);
    let p = sim.s.pos;
    assert!(p.x.abs() < 1.5 && p.z.abs() < 1.5 && p.y < 0.4, "{p}");

    // Boxed in completely.
    sim.s = seated;
    sim.w.room(v(0.0, 0.8, 0.0), v(0.28, 0.8, 0.28));
    assert!(!leave_seat(&mut sim.s, &sim.w, &[blocked, outside]));
    assert_eq!(sim.s, seated);
}

#[test]
fn a_heavy_crate_is_walked_and_not_run_with() {
    let mut sim = Sim::new(ladder_world(), v(0.0, 0.0, 20.0));
    pick_up(&mut sim.s, EntityId(9), 40.0);
    sim.press(0.0, -1.0, true).secs(1.0);
    assert!((sim.s.vel.length() - 1.5).abs() < 0.01);
    pick_up(&mut sim.s, EntityId(9), 1000.0);
    sim.secs(1.0);
    assert!((sim.s.vel.length() - 1.5).abs() < 0.01, "however heavy");
    let ladder = sim.w.ladders[0];
    assert!(!grab_ladder(&mut sim.s, ladder));
    assert_eq!(put_down(&mut sim.s), Some(EntityId(9)));
    pick_up(&mut sim.s, EntityId(9), 5.0);
    sim.secs(1.0);
    assert!(sim.s.vel.length() > 5.0);
}

#[test]
fn a_fast_fall_does_not_go_through_a_thin_floor() {
    let mut w = TestWorld::new(Gravity::Uniform(-Y * 9.81));
    w.air_density = 1.2;
    w.block(DVec3::ZERO, v(50.0, 0.01, 50.0));
    let mut sim = Sim::new(w, v(0.0, 600.0, 0.0));
    sim.s.grounded = false;
    sim.until("landed", 30.0, |s| s.grounded);
    assert!((sim.s.pos.y - 0.01).abs() < 0.02);
    assert!(
        sim.s.landed_at > 48.0 && sim.s.landed_at < 54.0,
        "{}",
        sim.s.landed_at
    );
}

#[test]
fn bad_input_does_no_harm() {
    let mut sim = Sim::new(TestWorld::flat(), DVec3::ZERO);
    sim.i = FootInput {
        move_dir: DVec3::NAN,
        yaw: f64::NAN,
        pitch: f64::INFINITY,
        roll: f64::NAN,
        ..sim.i
    };
    sim.s.vel = DVec3::NAN;
    sim.secs(0.2);
    let before = sim.s;
    step(&mut sim.s, &sim.i, &sim.w, 0.0);
    assert_eq!(before, sim.s);
    sim.i = FootInput {
        move_dir: v(0.0, 0.0, -50.0),
        ..FootInput::default()
    };
    sim.secs(1.0);
    assert!((sim.s.vel.length() - 1.5).abs() < 0.01);
}

struct Rng(u64);
impl Rng {
    fn next(&mut self) -> f64 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        (self.0 >> 11) as f64 / (1u64 << 53) as f64
    }
    fn between(&mut self, a: f64, b: f64) -> f64 {
        a + (b - a) * self.next()
    }
    fn vec(&mut self, h: DVec3) -> DVec3 {
        v(
            self.between(-h.x, h.x),
            self.between(-h.y, h.y),
            self.between(-h.z, h.z),
        )
    }
    fn mash(&mut self, i: &mut FootInput) {
        if self.next() < 0.08 {
            i.move_dir = if self.next() < 0.2 {
                DVec3::ZERO
            } else {
                self.vec(DVec3::ONE * 1.5)
            };
            i.run = self.next() < 0.7;
            i.crouch = self.next() < 0.2;
            i.roll = if self.next() < 0.3 {
                self.between(-1.0, 1.0)
            } else {
                0.0
            };
        }
        i.jump = self.next() < 0.15;
        let quick = if self.next() < 0.02 { 3.0 } else { 0.1 };
        i.yaw += self.between(-quick, quick);
        i.pitch += self.between(-quick, quick);
    }
}

const ROOM: DVec3 = v_const(5.0, 2.5, 5.0);
const fn v_const(x: f64, y: f64, z: f64) -> DVec3 {
    DVec3::new(x, y, z)
}

fn cluttered(seed: u64) -> TestWorld {
    let mut r = Rng(seed);
    let mut w = TestWorld::new(Gravity::Uniform(-Y * 9.81));
    w.room(DVec3::ZERO, ROOM);
    w.stairs(v(3.5, -2.5, 3.0), 8, 0.25, 0.3, 1.5);
    for _ in 0..18 {
        let half = v(
            r.between(0.05, 0.9),
            r.between(0.05, 0.8),
            r.between(0.05, 0.9),
        );
        let turn = if r.next() < 0.5 {
            r.vec(DVec3::ONE * PI)
        } else {
            Y * r.between(-PI, PI)
        };
        let at = r.vec(ROOM);
        // Leave the middle free to start in.
        if at.length() > half.length() + 1.2 {
            w.turned_block(at, half, DQuat::from_scaled_axis(turn));
        }
    }
    w
}

/// Random keys in a cluttered room. Weight changes now and then.
fn mash(seed: u64, ticks: u32, q: DQuat, change_weight: bool) -> FootState {
    let mut r = Rng(seed * 7919 + 17);
    let mut sim = Sim::new(cluttered(seed * 31 + 5).placed(q, DVec3::ZERO), DVec3::ZERO);
    sim.s.pos = q * v(0.0, -0.9, 0.0);
    let inv = q.inverse();
    for n in 0..ticks {
        r.mash(&mut sim.i);
        if change_weight && r.next() < 0.004 {
            let g = [DVec3::ZERO, -Y * 9.81, -Y * 1.2, r.vec(DVec3::ONE * 8.0)]
                [(r.next() * 4.0) as usize];
            sim.w.gravity = Gravity::Uniform(q * g);
        }
        sim.tick();
        let p = inv * sim.s.centre();
        assert!(
            p.abs().cmple(ROOM).all(),
            "left the room, seed {seed} tick {n}: {p}"
        );
    }
    sim.s
}

#[test]
fn walls_hold_whatever_is_pressed() {
    for seed in 1..=25 {
        let q = odd_turns()[seed as usize % 5];
        mash(seed, 3000, q, false);
        mash(seed + 100, 3000, q, true);
    }
}

#[test]
fn the_same_inputs_give_the_same_result() {
    let q = odd_turns()[3];
    assert_eq!(mash(42, 2000, q, true), mash(42, 2000, q, true));
}

#[test]
fn orientation_of_the_world_does_not_matter() {
    // Scripted rather than random: contact with corners is chaotic, so rounding would grow.
    let run = |q: DQuat| {
        let mut w = TestWorld::flat();
        w.stairs(v(0.0, 0.0, -4.0), 6, 0.2, 0.3, 3.0);
        w.block(v(0.0, 0.6, -10.0), v(3.0, 0.6, 4.25));
        w.block(v(1.0, 1.7, -9.0), v(0.2, 0.5, 1.0));
        let mut sim = Sim::new(w.placed(q, DVec3::ZERO), DVec3::ZERO);
        sim.s.basis = q;
        let mut path = vec![];
        for n in 0..240 {
            sim.press(if n % 50 < 10 { 0.4 } else { 0.0 }, -1.0, n > 60);
            sim.i.yaw = 0.1 * (f64::from(n) * 0.05).sin();
            sim.i.jump = n % 70 == 65;
            sim.tick();
            path.push(q.inverse() * sim.s.pos);
        }
        path
    };
    let level = run(DQuat::IDENTITY);
    for q in odd_turns() {
        for (n, (a, b)) in level.iter().zip(run(q)).enumerate() {
            assert!((*a - b).length() < 1e-5, "tick {n}: {a} against {b}");
        }
    }
}

#[test]
fn many_ticks_in_the_open() {
    let mut w = TestWorld::flat();
    w.stairs(v(0.0, 0.0, -4.0), 6, 0.2, 0.3, 3.0);
    let mut sim = Sim::new(w, DVec3::ZERO);
    let mut r = Rng(3);
    let start = std::time::Instant::now();
    for _ in 0..100_000 {
        r.mash(&mut sim.i);
        sim.tick();
        if sim.s.pos.length() > 60.0 {
            sim.s.pos = v(0.0, 0.01, 0.0);
        }
        assert!(sim.s.pos.y > -0.02);
    }
    let took = start.elapsed().as_secs_f64();
    eprintln!("100,000 ticks in {took:.2} s");
    assert!(took < 60.0);
}

#[test]
fn a_crushing_door_leaves_a_way_out() {
    let mut w = TestWorld::flat();
    w.block(v(1.0, 1.5, 0.0), v(0.5, 1.5, 3.0));
    let door = w.block(v(-2.0, 1.5, 0.0), v(0.5, 1.5, 3.0));
    let mut sim = Sim::new(w, DVec3::ZERO);
    sim.w.solids[door].vel = v(1.5, 0.0, 0.0);
    for n in 0..60 {
        if n == 40 {
            sim.w.solids[door].vel = v(-1.5, 0.0, 0.0);
        }
        sim.w.advance(TICK_DT);
        step(&mut sim.s, &sim.i, &sim.w, TICK_DT);
        assert!(sim.s.pos.is_finite());
    }
    let shape = Capsule {
        radius: 0.3,
        height: sim.s.height,
    };
    assert!(
        sim.w.overlap(shape, sim.s.centre(), sim.s.up()) < 0.02,
        "{:?}",
        sim.s
    );
}
