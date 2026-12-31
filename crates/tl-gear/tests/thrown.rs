use glam::DVec3;
use tl_core::TICK_DT;
use tl_gear::{catalogue::Catalogue, melee::*, thrown::*};

/// A closed room 10 m on a side with its floor at zero.
fn room(from: DVec3, to: DVec3) -> Option<Contact> {
    let walls = [
        (DVec3::Y, 0.0), (DVec3::NEG_Y, -10.0), (DVec3::X, -5.0), (DVec3::NEG_X, -5.0), (DVec3::Z, -5.0), (DVec3::NEG_Z, -5.0),
    ];
    walls
        .into_iter()
        .filter_map(|(normal, off)| {
            let (a, b) = (from.dot(normal) - off, to.dot(normal) - off);
            (a >= 0.0 && b < 0.0).then(|| (a / (a - b), Contact { point: from.lerp(to, a / (a - b)), normal }))
        })
        .min_by(|a, b| a.0.total_cmp(&b.0))
        .map(|(_, c)| c)
}

fn fly(id: &str, gravity: f64, speed: f64, ray: &dyn Fn(DVec3, DVec3) -> Option<Contact>) -> (Flying, f64, ThrownEvent) {
    let cat = Catalogue::builtin();
    let spec = cat.thrown.iter().find(|t| t.id == id).unwrap();
    let mut f = Flying::throw(DVec3::new(0.0, 1.6, 0.0), DVec3::ZERO, DVec3::X, speed);
    let mut touched = f64::NAN;
    loop {
        match f.step(spec, DVec3::NEG_Y * gravity, 0.0, ray, TICK_DT) {
            Some(ThrownEvent::Touched(_)) => touched = f.age,
            Some(event) => return (f, f.age - touched, event),
            None => {}
        }
        assert!(f.pos.abs().max_element() < 1e4);
    }
}

#[test]
fn everything_drifts_in_free_fall_until_it_touches() {
    for spec in Catalogue::builtin().thrown {
        // Slow enough that a timed fuse would have gone off on the way.
        let (f, after, event) = fly(&spec.id, 0.0, 1.0, &room);
        assert_eq!(event, ThrownEvent::Goes(spec.effect), "{}", spec.id);
        assert!((after - spec.fuse).abs() < 2.5 * TICK_DT, "{}: {after}", spec.id);
        assert!((f.pos.y - 1.6).abs() < 1e-6, "{} should fly straight", spec.id);
        assert!(f.age >= 5.0);
        let (_, _, lost) = fly(&spec.id, 0.0, 1.0, &|_, _| None);
        assert_eq!(lost, ThrownEvent::Fizzled);
    }
}

#[test]
fn sticky_things_stay_where_they_land_and_others_stay_inside() {
    let (light, ..) = fly("dray_sticky_light", 9.8, 9.0, &room);
    assert!(light.stuck);
    let (frag, ..) = fly("ostrell_frag", 9.8, 14.0, &room);
    assert!(frag.pos.x.abs() <= 5.0 && frag.pos.y >= 0.0);
}

#[test]
fn foam_seals_doors_and_hull_holes_once_grown() {
    let cat = Catalogue::builtin();
    let foam = cat.thrown.iter().find(|t| t.id == "harrow_foam").unwrap().effect;
    assert!(foam.seals(1.8, 2.0) && foam.seals(0.05, 2.0));
    assert!(!foam.seals(1.8, 0.5) && !foam.seals(12.0, 60.0));
}

#[test]
fn frag_fades_with_distance() {
    let cat = Catalogue::builtin();
    let frag = cat.thrown.iter().find(|t| t.id == "ostrell_frag").unwrap().effect;
    assert!(frag.blast(1.0) > 100.0 && frag.blast(4.0) < 60.0 && frag.blast(7.0) == 0.0);
}

#[test]
fn takedowns_only_from_behind_and_knock_out_leaves_them_alive() {
    let facing = DVec3::NEG_Z;
    let target = DVec3::ZERO;
    assert!(can_take_down(DVec3::Z * 0.9, target, facing, false));
    assert!(!can_take_down(DVec3::Z * 0.9, target, facing, true));
    assert!(!can_take_down(DVec3::NEG_Z * 0.9, target, facing, false));
    assert!(!can_take_down(DVec3::Z * 1.5, target, facing, false));
    assert!(take_down(Takedown::KnockOut).alive());
    assert!(!take_down(Takedown::Kill).alive());
    assert_eq!(swing(&Catalogue::builtin().blades[0], 5.0), None);
}
