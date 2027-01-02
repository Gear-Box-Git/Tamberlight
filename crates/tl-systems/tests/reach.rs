//! Every part of every ship can be worked on by somebody who stands where the ship lets them.

use glam::DVec3;
use tl_systems::{Job, PartKind, PartKind::*, SystemsSpec};

/// Where feet can stand nearest each part, x and z in ship axes. Worked out from the walls and
/// fittings of the models, by walking every room from the door.
#[rustfmt::skip]
const STAND: &[(&str, PartKind, (f64, f64))] = &[
    ("arc_44", Reactor, (0.30, 3.75)),
    ("arc_44", Cooler, (-0.30, 3.75)),
    ("arc_44", Shield, (-0.35, 2.30)),
    ("arc_44", LongDrive, (0.35, 2.30)),
    ("arc_44", AirPlant, (-0.35, -2.25)),
    ("arc_44", Scanner, (-0.35, -2.25)),
    ("arc_44", Engines, (0.00, 3.75)),
    ("arc_44", Tanks, (-0.35, 2.30)),
    ("commons", Reactor, (0.00, 53.85)),
    ("commons", Cooler, (4.70, 3.50)),
    ("commons", Shield, (4.70, -8.90)),
    ("commons", LongDrive, (6.60, 54.00)),
    ("commons", AirPlant, (4.70, -15.10)),
    ("commons", Scanner, (6.95, -30.80)),
    ("commons", Engines, (-6.60, 54.00)),
    ("commons", Tanks, (4.70, 9.70)),
    ("conger", Reactor, (-0.70, 6.40)),
    ("conger", Cooler, (0.70, 6.40)),
    ("conger", Shield, (-0.70, 7.45)),
    ("conger", LongDrive, (-0.70, 8.50)),
    ("conger", AirPlant, (0.70, 7.45)),
    ("conger", Scanner, (2.70, -2.40)),
    ("conger", Engines, (-0.65, 9.45)),
    ("conger", Tanks, (0.70, 8.50)),
    ("drudge", Reactor, (1.95, 13.85)),
    ("drudge", Cooler, (1.95, 10.15)),
    ("drudge", Shield, (-1.95, 13.85)),
    ("drudge", LongDrive, (-1.95, 12.65)),
    ("drudge", AirPlant, (-1.95, 11.40)),
    ("drudge", Scanner, (-1.95, 10.15)),
    ("drudge", Engines, (1.95, 12.65)),
    ("drudge", Tanks, (1.95, 11.40)),
    ("evensong", Reactor, (1.20, 7.95)),
    ("evensong", Cooler, (1.40, 6.15)),
    ("evensong", Shield, (-1.40, 6.15)),
    ("evensong", LongDrive, (-1.20, 7.95)),
    ("evensong", AirPlant, (1.35, -9.20)),
    ("evensong", Scanner, (-1.35, -9.20)),
    ("evensong", Engines, (1.30, 7.05)),
    ("evensong", Tanks, (-1.30, 7.05)),
    ("fry", Reactor, (-0.25, 0.85)),
    ("fry", Cooler, (0.25, 0.85)),
    ("fry", Shield, (-0.25, 2.05)),
    ("fry", LongDrive, (-0.25, 3.25)),
    ("fry", AirPlant, (0.25, 2.05)),
    ("fry", Scanner, (-0.30, -2.50)),
    ("fry", Engines, (-0.25, 4.40)),
    ("fry", Tanks, (0.25, 3.25)),
    ("gannet", Reactor, (0.00, 25.00)),
    ("gannet", Cooler, (5.90, 32.00)),
    ("gannet", Shield, (5.90, 26.00)),
    ("gannet", LongDrive, (5.90, 23.00)),
    ("gannet", AirPlant, (-5.90, 32.00)),
    ("gannet", Scanner, (3.95, -37.80)),
    ("gannet", Engines, (0.00, 33.00)),
    ("gannet", Tanks, (-5.90, 27.80)),
    ("linnet", Reactor, (0.25, 2.35)),
    ("linnet", Cooler, (-0.25, 2.35)),
    ("linnet", Shield, (0.25, 2.90)),
    ("linnet", LongDrive, (-0.25, 2.90)),
    ("linnet", AirPlant, (-0.40, -2.10)),
    ("linnet", Scanner, (0.60, -3.05)),
    ("linnet", Engines, (0.25, 3.55)),
    ("linnet", Tanks, (-0.25, 3.45)),
    ("magpie", Reactor, (0.75, 11.20)),
    ("magpie", Cooler, (-1.35, 9.85)),
    ("magpie", Shield, (-1.25, 11.85)),
    ("magpie", LongDrive, (-0.75, 12.50)),
    ("magpie", AirPlant, (-1.00, -10.20)),
    ("magpie", Scanner, (1.20, -13.10)),
    ("magpie", Engines, (1.25, 10.15)),
    ("magpie", Tanks, (-1.50, 7.60)),
    ("mastiff", Reactor, (0.00, 6.95)),
    ("mastiff", Cooler, (0.90, 6.95)),
    ("mastiff", Shield, (2.00, -0.60)),
    ("mastiff", LongDrive, (0.00, 7.55)),
    ("mastiff", AirPlant, (-2.05, -1.05)),
    ("mastiff", Scanner, (0.65, 0.35)),
    ("mastiff", Engines, (0.00, 12.25)),
    ("mastiff", Tanks, (-2.00, 10.90)),
    ("meridian", Reactor, (1.95, 24.75)),
    ("meridian", Cooler, (-1.95, 24.75)),
    ("meridian", Shield, (-1.95, 22.00)),
    ("meridian", LongDrive, (1.95, 22.00)),
    ("meridian", AirPlant, (-1.95, 16.50)),
    ("meridian", Scanner, (1.95, 16.50)),
    ("meridian", Engines, (1.95, 19.25)),
    ("meridian", Tanks, (-1.95, 19.25)),
    ("nocturne", Reactor, (5.00, 27.00)),
    ("nocturne", Cooler, (-5.00, 27.00)),
    ("nocturne", Shield, (-5.00, 31.00)),
    ("nocturne", LongDrive, (5.00, 31.00)),
    ("nocturne", AirPlant, (2.60, 35.80)),
    ("nocturne", Scanner, (-4.50, -47.30)),
    ("nocturne", Engines, (5.00, 35.00)),
    ("nocturne", Tanks, (-5.00, 35.00)),
    ("patience", Reactor, (0.00, 79.20)),
    ("patience", Cooler, (8.70, 75.40)),
    ("patience", Shield, (-8.70, 75.40)),
    ("patience", LongDrive, (0.00, 90.70)),
    ("patience", AirPlant, (-9.20, 81.50)),
    ("patience", Scanner, (-5.40, 64.55)),
    ("patience", Engines, (0.00, 103.30)),
    ("patience", Tanks, (-10.60, 87.70)),
    ("pick", Reactor, (0.55, 0.80)),
    ("pick", Cooler, (0.55, 0.25)),
    ("pick", Shield, (-0.55, 0.80)),
    ("pick", LongDrive, (-0.55, 0.80)),
    ("pick", AirPlant, (-0.55, 0.25)),
    ("pick", Scanner, (-0.55, 0.25)),
    ("pick", Engines, (0.55, 0.80)),
    ("pick", Tanks, (0.55, 0.25)),
    ("relay", Reactor, (1.35, 4.50)),
    ("relay", Cooler, (-1.35, 4.50)),
    ("relay", Shield, (1.35, 3.95)),
    ("relay", LongDrive, (0.00, 5.50)),
    ("relay", AirPlant, (-1.35, 3.95)),
    ("relay", Scanner, (-1.15, -3.50)),
    ("relay", Engines, (0.70, 5.50)),
    ("relay", Tanks, (-0.70, 5.50)),
    ("shoal", Reactor, (0.00, 36.65)),
    ("shoal", Cooler, (2.65, 32.00)),
    ("shoal", Shield, (2.85, 37.00)),
    ("shoal", LongDrive, (0.00, 42.60)),
    ("shoal", AirPlant, (2.55, 46.40)),
    ("shoal", Scanner, (4.75, -34.60)),
    ("shoal", Engines, (-2.55, 46.40)),
    ("shoal", Tanks, (2.85, 42.00)),
    ("slow_lorry", Reactor, (-7.50, 77.70)),
    ("slow_lorry", Cooler, (7.50, 68.50)),
    ("slow_lorry", Shield, (-7.50, 68.50)),
    ("slow_lorry", LongDrive, (7.50, 77.70)),
    ("slow_lorry", AirPlant, (-7.50, 73.10)),
    ("slow_lorry", Scanner, (3.30, -89.55)),
    ("slow_lorry", Engines, (-7.50, 82.30)),
    ("slow_lorry", Tanks, (7.50, 82.30)),
    ("stoat", Reactor, (0.00, 0.20)),
    ("stoat", Cooler, (0.75, 2.00)),
    ("stoat", Shield, (-0.65, 2.00)),
    ("stoat", LongDrive, (0.00, 2.65)),
    ("stoat", AirPlant, (0.40, -1.85)),
    ("stoat", Scanner, (0.00, -2.45)),
    ("stoat", Engines, (0.00, 5.10)),
    ("stoat", Tanks, (0.00, 2.65)),
    ("stoat_crew", Reactor, (0.00, 1.85)),
    ("stoat_crew", Cooler, (0.80, 3.60)),
    ("stoat_crew", Shield, (0.60, -2.05)),
    ("stoat_crew", LongDrive, (0.00, 4.30)),
    ("stoat_crew", AirPlant, (-0.80, -1.50)),
    ("stoat_crew", Scanner, (0.00, -6.85)),
    ("stoat_crew", Engines, (0.00, 8.30)),
    ("stoat_crew", Tanks, (0.00, 4.30)),
    ("stray", Reactor, (-0.10, 2.45)),
    ("stray", Cooler, (0.60, 1.95)),
    ("stray", Shield, (0.60, 2.80)),
    ("stray", LongDrive, (0.60, 2.80)),
    ("stray", AirPlant, (-0.40, -0.60)),
    ("stray", Scanner, (0.35, -3.00)),
    ("stray", Engines, (0.60, 1.30)),
    ("stray", Tanks, (0.60, 2.55)),
    ("tern", Reactor, (-0.35, 4.65)),
    ("tern", Cooler, (1.25, 4.60)),
    ("tern", Shield, (1.25, 4.60)),
    ("tern", LongDrive, (0.95, 5.10)),
    ("tern", AirPlant, (1.25, 4.60)),
    ("tern", Scanner, (0.90, -15.95)),
    ("tern", Engines, (0.00, 5.10)),
    ("tern", Tanks, (-0.35, 5.10)),
    ("wren", Reactor, (0.00, 2.70)),
    ("wren", Cooler, (0.50, 2.75)),
    ("wren", Shield, (-0.85, 3.15)),
    ("wren", LongDrive, (-0.70, 3.15)),
    ("wren", AirPlant, (0.50, 2.70)),
    ("wren", Scanner, (0.00, -2.25)),
    ("wren", Engines, (-0.70, 3.15)),
    ("wren", Tanks, (-0.80, 3.15)),
];

/// Every flap as it is drawn, both sides, and the belly of every ship.
#[test]
fn sys_001_flaps_and_tiles_are_in_reach_from_outside() {
    use tl_systems::HullJob;
    let mut flaps = 0;
    for spec in SystemsSpec::builtin() {
        let belly = DVec3::NEG_Y * (spec.half.y + 1.0);
        assert!(HullJob::LayTiles.in_reach(&spec, belly), "{}", spec.name);
        assert!(!HullJob::LayTiles.in_reach(&spec, DVec3::Y * (spec.half.y + 1.0)), "{}: from the roof", spec.name);
        let Some((at, half)) = spec.flaps else { continue };
        flaps += 1;
        assert!(at.x > 0.5 && at.z > 0.0 && (at.abs() + half).cmple(spec.half * 1.1 + 0.5).all(), "{}: {at} {half}", spec.name);
        for (right, x) in [(true, 1.0), (false, -1.0)] {
            let by = DVec3::new(at.x * x, at.y - half.y - 1.0, at.z);
            assert!(HullJob::FreeFlap { right }.in_reach(&spec, by) && !HullJob::FreeFlap { right: !right }.in_reach(&spec, by), "{}", spec.name);
        }
    }
    assert_eq!(flaps, 13);
}

#[test]
fn sys_001_every_part_is_in_reach_of_somebody_standing() {
    for (model, part, (x, z)) in STAND {
        let spec = SystemsSpec::named(model).unwrap();
        let feet = DVec3::new(*x, 0.0, *z);
        assert!(Job::PatchPart(*part).in_reach(&spec, feet, false, 0.0), "{model}: nobody reaches the {part:?}");
        // And from the other end of the ship nobody does.
        let far = feet + DVec3::Z * spec.half.z;
        assert!(!Job::PatchPart(*part).in_reach(&spec, far, false, 0.0), "{model} {part:?}");
        assert!(Job::SwapFuse(*part).in_reach(&spec, far, true, 0.0), "{model} {part:?}: the fuse shelf is at the seat");
    }
    let ships: std::collections::BTreeSet<_> = STAND.iter().map(|s| s.0).collect();
    assert_eq!((ships.len(), STAND.len()), (22, 22 * PartKind::ALL.len()));
}

/// Where the service hatches are. That each lies flat on what is drawn there and opens freely is for
/// `layouts/build.py --check`, which has the models.
#[test]
fn sys_001_every_part_has_a_hatch_that_somebody_standing_reaches() {
    for (model, part, (x, z)) in STAND {
        let spec = SystemsSpec::named(model).unwrap();
        let bay = spec.bay(*part);
        let hatch = bay.hatch.unwrap_or_else(|| panic!("{model}: no hatch for the {part:?}"));
        let room = &spec.rooms[bay.room];
        let (deck, who) = (room.at.y - room.half.y, format!("{model} {part:?}: {hatch:?}"));
        assert!((hatch.faces.length() - 1.0).abs() < 1e-3, "{who}");
        assert!((0.4..=0.9).contains(&hatch.wide), "{who}");
        let way = (DVec3::new(*x, 0.0, *z) - hatch.at).with_y(0.0);
        assert!(way.length() <= 1.3, "{who} is {:.2} m from the feet", way.length());
        // Upright and turned to them, or a lid on something low.
        let lid = hatch.faces.y > 0.9;
        assert!(lid || (hatch.faces.y.abs() < 0.5 && way.dot(hatch.faces) > 0.1), "{who} looks away");
        let high = hatch.at.y - deck;
        assert!((0.45..=if lid { 1.2 } else { 1.9 }).contains(&high), "{who} is {high:.2} m above the deck");
        assert!((hatch.at - room.at).abs().cmple(room.half + 0.2).all(), "{who} is outside the {}", room.name);
        // Whoever stands in front of it can still be working on the part.
        let out = if lid { way.normalize() } else { hatch.faces.with_y(0.0).normalize() };
        let spots = (6..=18).flat_map(|o| (-3..=3).map(move |s| (o as f64 * 0.05, s as f64 * 0.1)));
        let near = spots.map(|(o, s)| hatch.at + out * o + DVec3::Y.cross(out) * s).any(|p| Job::PatchPart(*part).in_reach(&spec, p, false, 0.02));
        assert!(near, "{who}: too far from the part");
    }
}

/// The corners of a hatch's frame as a box: its middle, its three directions and half its size along each.
fn frame(h: &tl_systems::Hatch) -> ([DVec3; 3], DVec3) {
    if h.faces.y > 0.9 {
        return ([DVec3::X, DVec3::NEG_Z, DVec3::Y], DVec3::new(h.wide / 2.0, h.wide / 2.0, 0.03)); // whichever way it is turned
    }
    let up = (DVec3::Y - h.faces * h.faces.y).normalize();
    ([up.cross(h.faces), up, h.faces], DVec3::new(h.wide / 2.0, h.wide * 0.375, 0.03))
}

fn overlap(a: &tl_systems::Hatch, b: &tl_systems::Hatch) -> bool {
    let ((fa, ha), (fb, hb)) = (frame(a), frame(b));
    let reach = |f: &[DVec3; 3], half: DVec3, along: DVec3| (0..3).map(|i| f[i].dot(along).abs() * half[i]).sum::<f64>();
    let crossed = fa.iter().flat_map(|p| fb.iter().map(|q| p.cross(*q))).filter(|c| c.length() > 1e-3).map(DVec3::normalize);
    !fa.iter().copied().chain(fb).chain(crossed).any(|x| (b.at - a.at).dot(x).abs() >= reach(&fa, ha, x) + reach(&fb, hb, x) + 0.049)
}

#[test]
fn sys_001_no_hatch_lies_on_another() {
    let mut hatches = 0;
    for spec in SystemsSpec::builtin() {
        let all: Vec<_> = spec.bays.iter().filter_map(|b| Some((b.part, b.hatch?))).collect();
        hatches += all.len();
        for (i, (part, a)) in all.iter().enumerate() {
            assert!(overlap(a, a));
            for (other, b) in &all[..i] {
                assert!(!overlap(a, b), "{}: the hatches of {part:?} and {other:?} are less than 5 cm apart", spec.name);
            }
        }
    }
    assert_eq!(hatches, 22 * PartKind::ALL.len());
}
