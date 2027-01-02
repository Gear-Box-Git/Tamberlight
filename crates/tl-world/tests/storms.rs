//! The storms of the three moons: where they go, what hides in them, how they look from outside, and their lightning.

use glam::DVec3;
use tl_core::{FrameId, Pose, Tick, TICK_DT};
use tl_world::{body, data::Kind, StormKind, Strike, World};

/// Days of the server's clock, so that every storm has been everywhere it goes.
const LONG: u64 = 30 * 86_400 * 4;

fn storm(w: &World, moon: u16, tick: Tick) -> tl_world::NearStorm {
    w.nearest_storm(moon, DVec3::Y * 1.0e5, tick).expect("it has a storm")
}

#[test]
fn each_moon_has_its_own_kind_of_storm_and_it_moves() {
    let w = World::tamber();
    for (moon, kind) in [(body::ORU, StormKind::Dust), (body::SILL, StormKind::Ice), (body::HALE, StormKind::Metal)] {
        let (now, later) = (storm(&w, moon, Tick(0)), storm(&w, moon, Tick(30 * 600)));
        assert_eq!(now.kind, kind);
        let inside = w.weather(moon, now.centre, Tick(0));
        assert!(inside.dust > 0.9 && inside.storm > 0.9 && inside.kind == kind, "{inside:?}");
        let gone = later.centre - now.centre;
        assert!(gone.length() > 2_500.0 && gone.normalize().dot(now.ahead) > 0.99, "{moon}: {gone} the way it says");
    }
}

#[test]
fn the_ice_and_metal_storms_keep_off_every_place_that_people_live_in() {
    let w = World::tamber();
    tl_world::set_outposts(true);
    let all = World::current();
    let sites: Vec<_> = all.bodies().iter().filter(|b| b.kind == Kind::Site).filter_map(|b| Some((b.name.clone(), all.anchor(b.id)?))).collect();
    let mut looked = 0;
    for moon in [body::SILL, body::HALE] {
        let caves = all.open_caves().all().iter().filter(|c| c.on == moon).map(|c| ("a cave".to_string(), c.body(DVec3::ZERO)));
        let homes = sites.iter().filter(|(_, a)| a.frame == FrameId::Body(moon)).map(|(n, a)| (n.clone(), a.pos)).chain(caves);
        for (name, at) in homes {
            looked += 1;
            for tick in (0..LONG).step_by(30 * 600) {
                let s = w.weather(moon, at, Tick(tick)).storm;
                assert!(s == 0.0, "{name} has {s:.2} of a storm at {tick}");
            }
        }
    }
    assert!(looked > 15, "only {looked} places");
}

/// What is drawn and what hides has to be in one place.
#[test]
fn the_edge_that_is_drawn_is_where_the_dust_ends() {
    let w = World::tamber();
    for moon in [body::ORU, body::SILL, body::HALE] {
        for tick in [Tick(0), Tick(30 * 5_000)] {
            let s = storm(&w, moon, tick);
            let side = s.centre.normalize().cross(s.ahead);
            let r = s.centre.length();
            for (i, edge) in s.rim.iter().enumerate() {
                let (sin, cos) = (i as f64 / s.rim.len() as f64 * std::f64::consts::TAU).sin_cos();
                let at = |out: f64| w.weather(moon, (s.centre + (s.ahead * cos + side * sin) * out).normalize() * r, tick).dust;
                let edge = f64::from(*edge);
                let (past, wall, within) = (at(edge * 1.2), at(edge * 0.85), at(edge * 0.6));
                assert!(past < 0.02 && (0.25..0.45).contains(&wall) && within > 0.8, "{moon} {i}: {edge:.0} m, {past:.2} {wall:.2} {within:.2}");
            }
        }
    }
}

/// Anyone in its way has minutes to see it come and get indoors.
#[test]
fn a_storm_is_seen_coming_long_before_it_arrives() {
    let w = World::tamber();
    for moon in [body::ORU, body::SILL, body::HALE] {
        let s = storm(&w, moon, Tick(0));
        let r = w.body(moon).unwrap().radius;
        // Somebody on the ground straight ahead of it, five kilometres before its edge.
        let from = (s.centre + s.ahead * (f64::from(s.rim[0]) + 5_000.0)).normalize() * (r + 2.0);
        // How much of its wall the moon's own curve hides, and how high the rest stands over the horizon.
        let away = (s.centre - from).length() - 0.85 * f64::from(s.rim[0]);
        let over = ((s.top * 0.8 - away * away / (2.0 * r)) / away).atan().to_degrees();
        assert!(over > 10.0, "{moon}: its wall stands {over:.1} degrees high");
        let comes = (0..).step_by(30).find(|t| w.weather(moon, from, Tick(*t)).dust > 0.1).unwrap() as f64 * TICK_DT;
        assert!((240.0..3_600.0).contains(&comes), "{moon}: it is there after {comes:.0} s");
    }
}

#[test]
fn whoever_asks_about_the_weather_may_stand_in_any_frame() {
    let w = World::tamber();
    let s = storm(&w, body::ORU, Tick(0));
    let pose = |frame, pos| Pose { frame, pos, rot: glam::DQuat::IDENTITY };
    assert!(w.weather_at(&pose(FrameId::Body(body::ORU), s.centre), Tick(0)).dust > 0.9);
    // The same spot, measured from the town.
    let town = w.anchor(body::VANTRY).unwrap();
    let there = town.rot.inverse() * (s.centre - town.pos);
    assert!(w.weather_at(&pose(FrameId::Body(body::VANTRY), there), Tick(0)).dust > 0.9);
    for frame in [FrameId::System, FrameId::Interior(tl_core::EntityId(3)), FrameId::Body(body::CORRIN), FrameId::Body(999)] {
        assert_eq!(w.weather_at(&pose(frame, s.centre), Tick(0)), tl_world::Weather::default());
    }
}

#[test]
fn lightning_is_rare_the_same_for_everyone_and_only_in_dust() {
    let (a, b) = (World::tamber(), World::tamber());
    let hour = a.strikes(body::ORU, 7_200.0, 3_600.0);
    assert!((120..260).contains(&hour.len()), "{} flashes in an hour", hour.len());
    let bolts = hour.iter().filter(|s| s.bolt).count();
    assert!(bolts > 20 && bolts * 2 < hour.len(), "{bolts} of {} are bolts", hour.len());
    assert_eq!(hour, b.strikes(body::ORU, 7_200.0, 3_600.0));
    assert!(a.strikes(body::SILL, 7_200.0, 3_600.0).is_empty() && a.strikes(body::HALE, 7_200.0, 3_600.0).is_empty());
    assert!(a.strikes(body::CORRIN, 7_200.0, 3_600.0).is_empty() && a.strikes(body::ORU, 0.0, 3_600.0).len() < 2);

    let mut ids: Vec<_> = hour.iter().map(|s| s.id).collect();
    ids.sort_unstable();
    ids.dedup();
    assert_eq!(ids.len(), hour.len(), "each has a name of its own");
    for s in &hour {
        // Asked a little later it is the same flash in the same spot.
        let began = 7_200.0 - s.age;
        let seen = a.strikes(body::ORU, began + 0.3, Strike::LASTS);
        let again = seen.iter().find(|o| o.id == s.id).expect("still there");
        assert!(again.at == s.at && (again.age - 0.3).abs() < 1e-6);
        let dust = a.weather(body::ORU, s.at, Tick((began / TICK_DT) as u64)).dust;
        assert!(if s.bolt { dust < 0.3 } else { dust > 0.2 }, "bolt {}: dust {dust}", s.bolt);
        if s.bolt {
            let land = a.surface(body::ORU, s.at.normalize()).unwrap().0;
            assert!((s.at.length() - 2.0e5 - land).abs() < 40.0, "it meets the ground");
        }
        let start = Strike { age: 0.0, ..*s };
        let end = Strike { age: Strike::LASTS, ..*s };
        assert!(start.light() > 0.4 && start.light() <= 1.0 && end.light() < 0.01);
    }
}

#[test]
fn old_data_without_a_kind_means_dust() {
    let old = "(body: 2, lat: 0.0, lon: 0.0, radius: 1.0e4, top: 5.0e3, drift: 1.0, wind: 9.0, dust: 1.0)";
    let s: tl_world::data::Storm = ron::from_str(old).unwrap();
    assert_eq!(s.kind, StormKind::Dust);
}
