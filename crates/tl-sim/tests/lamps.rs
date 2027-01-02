//! The lights that the towers tell ships to follow.

use glam::{DQuat, DVec3};
use tl_core::{FrameId, Pose, Tick, Velocity};
use tl_sim::{berths, cabin::ship_spec, lamps::{lamps, Lamps}, pad_list, room_round, AllDoors};
use tl_world::{body, Environment, World};

/// The middle of each pair, the pad's end first.
fn middles(l: &Lamps) -> Vec<DVec3> {
    l.rows.iter().map(|[a, b]| (*a + *b) / 2.0).collect()
}

fn round() -> impl Iterator<Item = DVec3> {
    (0..8).map(|i| DQuat::from_rotation_y(f64::from(i) * 0.785 + 0.2) * DVec3::new(0.0, 0.25, -1.0) * 12_000.0)
}

/// Whatever side a ship comes from, one that keeps between the lights touches nothing: no wall, roof, arm or hill.
fn open_all_along(world: &World, station: u16, berth: u16) {
    let spec = ship_spec("tern").unwrap();
    let doors = AllDoors::default();
    for from in round() {
        let l = lamps(world, station, berth, from, spec.size.z / 2.0, false).unwrap();
        assert!(l.rows.len() >= 10, "{station}/{berth}: {} pairs", l.rows.len());
        for (i, at) in middles(&l).into_iter().enumerate().skip(1) {
            let pose = Pose { frame: FrameId::Body(station), pos: at + l.up * 2.0, rot: DQuat::IDENTITY };
            let room = room_round(world, &doors, &pose, spec, 5.0, Tick(0));
            assert!(room > 0.5, "{station}/{berth} from {from:.0}: {room:.1} m of room at pair {i}, {at:.0}");
        }
    }
}

#[test]
fn a_ship_between_the_lights_of_corrin_meets_nothing() {
    let world = World::tamber();
    // One at each place round the hub and one of each size would do, but all of them are quick.
    for n in 0..berths(body::CORRIN).len() as u16 {
        open_all_along(&world, body::CORRIN, n);
    }
}

#[test]
fn a_ship_between_the_lights_of_vantry_meets_nothing() {
    let world = World::tamber();
    let host = world.anchor(body::VANTRY).unwrap().frame;
    let FrameId::Body(moon) = host else { panic!("a town stands on a moon") };
    for n in 0..berths(body::VANTRY).len() as u16 {
        open_all_along(&world, body::VANTRY, n);
        for from in round() {
            for lamp in lamps(&world, body::VANTRY, n, from, 9.0, false).unwrap().rows.into_iter().flatten() {
                let (p, _) = world.change_frame(&Pose { frame: FrameId::Body(body::VANTRY), pos: lamp, rot: DQuat::IDENTITY }, &Velocity::default(), host, Tick(0)).unwrap();
                let over = p.pos.length() - world.body(moon).unwrap().radius - world.height(moon, p.pos.normalize());
                assert!(over > 2.0, "pad {n}: a lamp {over:.1} m over the ground at {lamp:.0}");
            }
        }
    }
}

/// They end where the ship has to stop, and begin where it can see them.
#[test]
fn the_lights_lead_from_the_ships_side_to_its_own_pad() {
    let world = World::tamber();
    for station in [body::CORRIN, body::VANTRY] {
        for (n, pad) in pad_list(station).iter().enumerate() {
            for from in round() {
                let l = lamps(&world, station, n as u16, from, 9.0, false).unwrap();
                let way = middles(&l);
                let near = way[0].distance(pad.pose.pos);
                assert!(near < 130.0, "{station}/{n}: they stop {near:.0} m off");
                let nearest = (0..pad_list(station).len()).min_by(|a, b| {
                    let off = |i: &usize| l.edge.iter().map(|e| e.distance(pad_list(station)[*i].pose.pos)).sum::<f64>();
                    off(a).total_cmp(&off(b))
                });
                assert_eq!(nearest, Some(n), "the ring is round another pad");
                let off = way.last().unwrap().angle_between(from);
                assert!(off < 1.5, "{station}/{n}: they begin {off:.1} round from the ship");
            }
        }
    }
}

#[test]
fn a_ship_that_leaves_is_led_straight_out_of_its_door() {
    let world = World::tamber();
    for (n, pad) in pad_list(body::CORRIN).iter().enumerate() {
        let way = middles(&lamps(&world, body::CORRIN, n as u16, DVec3::ZERO, 9.0, true).unwrap());
        assert!(way.len() >= 10 && way.iter().all(|p| (*p - pad.pose.pos).normalize().dot(pad.pose.forward()) > 0.95));
    }
}

#[test]
fn a_docking_port_has_lights_too() {
    let world = World::with_sites();
    tl_world::set_outposts(true);
    let picket = world.site("ostrell_picket").unwrap().id;
    let l = lamps(&world, picket, 0, DVec3::new(9_000.0, 400.0, 9_000.0), 9.0, false).unwrap();
    assert!(l.rows.len() >= 10 && l.edge.is_empty());
    assert!(middles(&l)[0].distance(berths(picket)[0].pos) < 20.0);
    assert!(lamps(&world, picket, 9, DVec3::X, 9.0, false).is_none(), "no such port");
}

/// Evenly, and on the floor: none in a wall, and none over the side of an open pad.
#[test]
fn the_ring_lies_on_the_floor_round_the_pad() {
    let world = World::tamber();
    for station in [body::CORRIN, body::VANTRY] {
        for (n, pad) in pad_list(station).iter().enumerate() {
            let l = lamps(&world, station, n as u16, DVec3::NEG_Z * 9_000.0, 9.0, false).unwrap();
            for (i, at) in l.edge.iter().enumerate() {
                let next = at.distance(l.edge[(i + 1) % l.edge.len()]);
                assert!((2.5..8.0).contains(&next), "{station}/{n}: {next:.1} m to the next");
                let on = tl_sim::scene().iter().filter(|b| b.pose.frame == pad.pose.frame).flat_map(|b| {
                    let local = b.pose.rot.inverse() * (*at - b.pose.pos);
                    b.place.colliders.iter().filter(move |c| c.point.is_none()).filter_map(move |c| c.top(local.x, local.z).map(|y| local.y - y)).filter(|d| d.abs() < 0.5)
                });
                let over = on.map(f64::abs).fold(f64::MAX, f64::min);
                assert!(over < 0.2, "{station}/{n}: lamp {i} at {:.1} has no floor under it", pad.pose.rot.inverse() * (*at - pad.pose.pos));
            }
        }
    }
}
