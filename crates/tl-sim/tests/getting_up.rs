//! Nobody may be left in a wall, a ceiling or a gap they cannot walk out of.

use glam::{DQuat, DVec3};
use tl_core::{EntityId, FrameId, Pose, Tick, Velocity};
use tl_foot::{sit, FootInput, FootState};
use tl_sim::cabin::{cabin, CabinDoors};
use tl_sim::{bring_in, leave_seat, seat_pose, step_person, Aboard, AllDoors, Around};
use tl_world::World;

const SHIP: EntityId = EntityId(1);

fn aboard(test: impl Fn(&Around)) {
    let (world, all, doors) = (World::tamber(), AllDoors::default(), CabinDoors::default());
    let pose = Pose { frame: FrameId::System, pos: DVec3::X * 5.0e10, rot: DQuat::IDENTITY };
    let ship = Aboard { id: SHIP, model: "tern", pose, vel: Velocity::default(), doors: &doors };
    test(&Around { world: &world, doors: &all, ships: vec![ship], tick: Tick(1) });
}

fn wait(s: &mut FootState, around: &Around, ticks: u32, input: FootInput) {
    (0..ticks).for_each(|_| step_person(s, &input, around));
}

/// How far they get in the best direction in two seconds.
fn reach(s: &FootState, around: &Around) -> f64 {
    let walk = |i: u32| {
        let mut me = *s;
        let yaw = me.last_input_yaw + f64::from(i) * std::f64::consts::FRAC_PI_4;
        wait(&mut me, around, 60, FootInput { move_dir: DVec3::NEG_Z, yaw, ..Default::default() });
        me.pos.distance(s.pos)
    };
    (0..8).map(walk).fold(0.0, f64::max)
}

fn problem(s: &FootState, around: &Around) -> Option<String> {
    let tern = cabin("tern").unwrap();
    let Some(room) = tern.room(s.pos + DVec3::Y * 0.3) else { return Some(format!("in no room at {}", s.pos)) };
    let far = reach(s, around);
    let headroom = room.max.y - (s.pos.y + s.height);
    (!s.grounded || headroom < 0.0 || far < 1.0).then(|| format!("{} at {}: on the floor {}, headroom {headroom:.2}, walks {far:.2} m", room.name, s.pos, s.grounded))
}

#[test]
fn everyone_can_get_up_from_every_seat_and_walk_away() {
    aboard(|around| {
        let tern = cabin("tern").unwrap();
        let mut wrong = vec![];
        for seat in &tern.seats {
            let mut s = FootState::new(FrameId::Interior(SHIP), seat.pos, DVec3::Y, 0.0);
            sit(&mut s, seat_pose(tern, &seat.name, SHIP).unwrap());
            if !leave_seat(&mut s, around) {
                wrong.push(format!("{}: cannot get up", seat.name));
                continue;
            }
            let yaw = s.last_input_yaw;
            wait(&mut s, around, 30, FootInput { yaw, ..Default::default() });
            wrong.extend(problem(&s, around).map(|p| format!("{}: {p}", seat.name)));
        }
        assert!(wrong.is_empty(), "{wrong:#?}");
    });
}

#[test]
fn whoever_is_put_in_a_ceiling_comes_down_and_can_walk() {
    aboard(|around| {
        let tern = cabin("tern").unwrap();
        let mut wrong = vec![];
        for room in &tern.rooms {
            for up in [0.0, 0.4, 0.9] {
                let mid = (room.min + room.max) * 0.5;
                let mut s = FootState::new(FrameId::Interior(SHIP), mid.with_y(room.min.y + up), DVec3::Y, 0.0);
                wait(&mut s, around, 90, FootInput::default());
                wrong.extend(problem(&s, around).map(|p| format!("{} raised {up}: {p}", room.name)));
            }
        }
        assert!(wrong.is_empty(), "{wrong:#?}");
    });
}

#[test]
fn whoever_was_pushed_out_can_be_brought_back_in() {
    aboard(|around| {
        let mut s = FootState::new(FrameId::System, DVec3::X * 5.0e10 + DVec3::Y * 40.0, DVec3::Y, 0.0);
        assert!(bring_in(&mut s, SHIP, around));
        let yaw = s.last_input_yaw;
        wait(&mut s, around, 30, FootInput { yaw, ..Default::default() });
        assert_eq!(problem(&s, around), None);
    });
}
