//! Nobody may be left in a wall, a ceiling or a gap they cannot walk out of.

use glam::{DQuat, DVec3};
use tl_core::{EntityId, FrameId, Pose, Tick, Velocity};
use tl_foot::{sit, FootInput, FootState};
use tl_sim::cabin::{cabin, CabinDoors, SHIPS};
use tl_sim::{leave_seat, seat_pose, step_person, Aboard, AllDoors, Around};
use tl_world::World;

const SHIP: EntityId = EntityId(1);

fn aboard(model: &str, test: impl Fn(&Around)) {
    let (world, all, doors) = (World::tamber(), AllDoors::default(), CabinDoors::default());
    let pose = Pose { frame: FrameId::System, pos: DVec3::X * 5.0e10, rot: DQuat::IDENTITY };
    let ship = Aboard { id: SHIP, model, pose, vel: Velocity::default(), doors: &doors };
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
    let ship = cabin(around.ships[0].model).unwrap();
    let Some(room) = ship.room(s.pos + DVec3::Y * 0.3) else { return Some(format!("in no room at {}", s.pos)) };
    let far = reach(s, around);
    let headroom = room.max.y - (s.pos.y + s.height);
    (!s.grounded || headroom < 0.0 || far < 1.0).then(|| format!("{} at {}: on the floor {}, headroom {headroom:.2}, walks {far:.2} m", room.name, s.pos, s.grounded))
}

#[test]
fn everyone_can_get_up_from_every_seat_and_walk_away() {
    let mut wrong = vec![];
    for model in SHIPS {
        // Rows of the same seat are alike.
        let ship = cabin(model).unwrap();
        for seat in ship.seats.iter().enumerate().filter(|(i, _)| *i < 20 || i % 7 == 0).map(|s| s.1) {
            aboard(model, |around| {
                let mut s = FootState::new(FrameId::Interior(SHIP), seat.pos, DVec3::Y, 0.0);
                sit(&mut s, seat_pose(ship, &seat.name, SHIP).unwrap());
                if !leave_seat(&mut s, around, None) {
                    WRONG.with_borrow_mut(|w| w.push(format!("{model} {}: cannot get up", seat.name)));
                    return;
                }
                let yaw = s.last_input_yaw;
                wait(&mut s, around, 30, FootInput { yaw, ..Default::default() });
                WRONG.with_borrow_mut(|w| w.extend(problem(&s, around).map(|p| format!("{model} {}: {p}", seat.name))));
            });
        }
        wrong.append(&mut WRONG.take());
    }
    assert!(wrong.is_empty(), "{wrong:#?}");
}

thread_local!(static WRONG: std::cell::RefCell<Vec<String>> = const { std::cell::RefCell::new(Vec::new()) });

#[test]
fn whoever_is_put_in_a_ceiling_comes_down_and_can_walk() {
    aboard("tern", |around| {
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
