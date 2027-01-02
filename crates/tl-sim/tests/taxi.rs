//! Riding Vantry's taxis.

use glam::DVec3;
use tl_core::{person::Stance, FrameId, Tick, TICK_DT};
use tl_foot::{FootInput, FootState};
use tl_sim::taxi::{air, Cabs, Trip, CABS};
use tl_sim::{step_person, tram, AllDoors, Around};
use tl_world::{body::VANTRY, World};

const OFF: u64 = 1_000;

fn ways() -> impl Iterator<Item = (usize, usize)> {
    (0..4).flat_map(|a| (0..4).map(move |b| (a, b))).filter(|(a, b)| a != b)
}
fn secs(t: u64) -> f64 {
    t as f64 * TICK_DT
}
fn last(from: usize, to: usize) -> u64 {
    OFF + (air().seconds(from, to) / TICK_DT) as u64 + 90
}
/// One cab on its way and the others where they are not in the way.
fn flying(from: usize, to: usize) -> AllDoors {
    let mut doors = AllDoors::default();
    let rest: Vec<_> = (0..4).filter(|b| *b != to && *b != from).map(|b| Trip { from: b, to: b, at: Tick(0) }).collect();
    doors.3 = Cabs([Trip { from, to, at: Tick(OFF) }, rest[0], rest[1]]);
    doors
}

#[test]
fn there_is_a_way_from_everywhere_to_everywhere_and_it_never_jumps() {
    assert!(air().bays.len() > CABS, "one bay is always free");
    for (from, to) in ways() {
        let trip = Trip { from, to, at: Tick(OFF) };
        assert!(air().fare(from, to).is_some_and(|f| (10..100).contains(&f)));
        let (mut speed, mut a) = (DVec3::ZERO, trip.place(secs(OFF - 90)));
        assert!(trip.stands(secs(OFF - 90)) == Some(from) && trip.stands(secs(last(from, to))) == Some(to));
        for t in OFF - 89..last(from, to) {
            let b = trip.place(secs(t));
            let now = (b.pos - a.pos) / TICK_DT;
            assert!(now.length() < 36.0 && now.distance(speed) < 0.7, "{from} to {to} at {t}: {speed:.2} then {now:.2}");
            assert!(a.rot.angle_between(b.rot) < 0.04, "{from} to {to} turns too fast at {t}");
            assert!(trip.stands(secs(t)).is_none() || now.length() < 1e-6, "{from} to {to}: moves with its doors open at {t}");
            (speed, a) = (now, b);
        }
    }
}

/// Two cabs that change places pass each other well clear.
#[test]
fn there_and_back_keep_apart() {
    for (a, b) in ways().filter(|(a, b)| a < b) {
        let (there, back) = (Trip { from: a, to: b, at: Tick(OFF) }, Trip { from: b, to: a, at: Tick(OFF) });
        let near = (OFF..last(a, b)).map(|t| there.place(secs(t)).pos.distance(back.place(secs(t)).pos)).fold(f64::MAX, f64::min);
        assert!(near > 10.0, "{near:.1} m between {a} and {b}");
    }
}

#[test]
fn whoever_stands_runs_and_jumps_in_a_cab_stays_in_it() {
    let world = World::tamber();
    let ride = |from: usize, to: usize, how: u64| {
        let doors = flying(from, to);
        let trip = doors.3 .0[0];
        let first = (OFF - 90..OFF).find(|t| trip.stands(secs(*t)).is_none()).unwrap();
        let mut s = FootState::new(FrameId::Body(VANTRY), trip.place(secs(first)).floor(0.4, -0.2), DVec3::Y, 0.0);
        for t in first + 1..last(from, to) {
            let shut = trip.stands(secs(t)).is_none();
            let turn = (t / 25 * 7 + how) as f64;
            let input = FootInput { move_dir: if how == 0 || !shut { DVec3::ZERO } else { DVec3::NEG_Z }, yaw: turn, run: t % 90 < 60, jump: shut && how == 2 && t % 40 < 3, ..Default::default() };
            step_person(&mut s, &input, &Around { world: &world, doors: &doors, ships: vec![], crates: vec![], tick: Tick(t) });
            let c = trip.place(secs(t));
            assert!(c.holds(s.pos), "{from} to {to}, tick {t}: out of it at {:.2}, {:?}", c.local(s.pos), s.stance);
            assert_ne!(s.stance, Stance::Float);
        }
    };
    std::thread::scope(|all| (0..3).for_each(|how| drop(all.spawn(move || ways().for_each(|(a, b)| ride(a, b, how))))));
}

/// Bots that wait at a gate, leaning on it, walk into the cab that lands, ride and walk out.
#[test]
fn whoever_waits_at_a_stand_gets_in_and_out_again_and_never_falls() {
    let world = World::tamber();
    let all: Vec<_> = ways().collect();
    let each = |bot: u64| {
        let (from, to) = all[bot as usize % all.len()];
        let (stand, goal) = (air().stand(from), air().stand(to));
        // It comes in from where the bot will go.
        let mut doors = flying(to, from);
        let (along, out) = (stand.rot * DVec3::X, stand.rot * DVec3::NEG_Z);
        let mut s = FootState::new(FrameId::Body(VANTRY), stand.pos + along * ((bot % 7) as f64 * 0.2 - 0.6), DVec3::Y, 0.0);
        let (mut aboard, mut left) = (false, false);
        let gate = doors.3 .0[0].place(secs(last(to, from))).floor(0.0, -0.3);
        for t in last(to, from) - 400 + bot % 300..last(to, from) + 6_000 {
            let cabs = &mut doors.3;
            let inside = cabs.riding(s.pos, secs(t - 1)) == Some(0);
            let trip = &mut cabs.0[0];
            if inside && trip.to == from && trip.stands(secs(t)).is_some() && trip.place(secs(t)).local(s.pos).z > -0.2 {
                *trip = Trip { from, to, at: Tick(t + 75) };
            }
            let trip = doors.3 .0[0];
            aboard |= inside;
            left |= aboard && !inside;
            let at = trip.place(secs(t));
            let aim = match (aboard, inside) {
                // To the gap first, then through it, whether it is open or not.
                (false, _) if (s.pos - gate).dot(along).abs() > 0.2 => gate - out * 1.0,
                (false, _) => at.floor(0.0, 0.2) * f64::from(u8::from(trip.stands(secs(t)).is_some())) + (gate + out * 2.0) * f64::from(u8::from(trip.stands(secs(t)).is_none())),
                (_, true) if trip.stands(secs(t)) == Some(to) => at.floor(0.0, -2.0),
                (_, true) => at.floor(0.0, 0.1),
                _ => goal.pos,
            };
            let way = s.basis.inverse() * (aim - s.pos);
            let far = way.with_y(0.0).length();
            let yaw = s.last_input_yaw + (-way.x).atan2(-way.z) - s.look_yaw;
            let input = FootInput { move_dir: if far > 0.15 { DVec3::NEG_Z } else { DVec3::ZERO }, yaw, run: bot.is_multiple_of(3), ..Default::default() };
            step_person(&mut s, &input, &Around { world: &world, doors: &doors, ships: vec![], crates: vec![], tick: Tick(t) });
            let deck = if inside { s.pos.y } else if aboard { goal.pos.y } else { stand.pos.y };
            assert!((s.pos.y - deck).abs() < 0.3, "bot {bot} fell at tick {t}: {:.2} m off the deck, aboard {aboard}", s.pos.y - deck);
            if left && s.pos.distance(goal.pos) < 1.0 {
                return;
            }
        }
        panic!("bot {bot}, {from} to {to}, is still at {:.2} of the cab, aboard {aboard}", doors.3 .0[0].place(0.0).local(s.pos));
    };
    let bots = std::env::var("TAXI_BOTS").map_or(500, |n| n.parse().unwrap());
    std::thread::scope(|all| (0..4).for_each(|k| drop(all.spawn(move || (k..bots).step_by(4).for_each(each)))));
}

/// A tram that goes by does not take anybody out of a cab or off its stand.
#[test]
fn stands_and_trams_keep_out_of_each_other() {
    for t in 0..(tram::line().lap_seconds * 10.0) as u64 {
        for bay in 0..4 {
            let at = Trip { from: bay, to: bay, at: Tick(0) }.place(0.0);
            for p in [at.floor(0.0, 0.0), at.floor(1.4, 0.8), air().stand(bay).pos] {
                assert!(tram::line().riding(p, t as f64 * 0.1).is_none());
            }
        }
    }
}
