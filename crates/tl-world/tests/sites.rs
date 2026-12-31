//! Outposts from `data/world/sites.ron`: level ground, pits, spacing, and nothing changed when off.

use glam::{DQuat, DVec3};
use tl_core::{FrameId, Pose, Tick, Velocity};
use tl_world::belt::Belt;
use tl_world::data::{Body, Kind};
use tl_world::terrain::PieceId;
use tl_world::{body, Environment, World};

const FIRST: usize = 8;

fn ground_of(b: &Body) -> u16 {
    match b.place {
        tl_world::data::Place::Ground { body, .. } => body,
        _ => panic!("{} is not on the ground", b.name),
    }
}

/// Drawn ground under a point in a site's axes, as a height in the site's axes.
fn height_at(w: &World, b: &Body, x: f64, z: f64) -> f64 {
    let t = Tick(0);
    let on = FrameId::Body(ground_of(b));
    let spot = Pose { frame: FrameId::Body(b.id), pos: DVec3::new(x, 0.0, z), rot: DQuat::IDENTITY };
    let down = w.change_frame(&spot, &Velocity::default(), on, t).unwrap().0.pos;
    let (h, _) = w.surface(ground_of(b), down).unwrap();
    let r = w.body(ground_of(b)).unwrap().radius;
    let hit = Pose { frame: on, pos: down.normalize() * (r + h), rot: DQuat::IDENTITY };
    w.change_frame(&hit, &Velocity::default(), FrameId::Body(b.id), t).unwrap().0.pos.y
}

fn sites(w: &World) -> impl Iterator<Item = &Body> {
    w.bodies()[FIRST..].iter().filter(|b| b.kind == Kind::Site)
}

#[test]
fn ground_is_level_under_every_site_and_pits_are_empty() {
    let w = World::with_sites();
    for b in sites(&w) {
        for p in &b.level {
            for k in 0..23 * 23 {
                let at = |(a, b): (f64, f64), i: usize| a + (b - a) * i as f64 / 22.0;
                let (x, z) = (at(p.x, k % 23), at(p.z, k / 23));
                let inside = |c: &&tl_world::data::Cut| x >= c.x.0 && x <= c.x.1 && z >= c.z.0 && z <= c.z.1;
                let near = |c: &&tl_world::data::Cut| x > c.x.0 - 5.0 && x < c.x.1 + 5.0 && z > c.z.0 - 5.0 && z < c.z.1 + 5.0;
                let y = height_at(&w, b, x, z);
                if let Some(c) = b.cuts.iter().find(inside) {
                    assert!(y <= -c.depth + 0.01, "{}: ground at {y:.2} in its pit at {x:.1}, {z:.1}", b.name);
                } else if !b.cuts.iter().any(|c| near(&c)) {
                    assert!((-0.23..=-0.17).contains(&y), "{}: ground at {y:.2} under its floor at {x:.1}, {z:.1}", b.name);
                }
            }
        }
    }
}

#[test]
fn sites_suit_the_land_and_keep_apart() {
    let (w, plain) = (World::with_sites(), World::tamber());
    let scenes: std::collections::HashSet<_> = w.bodies()[FIRST..].iter().map(|b| b.scene.clone().expect("a scene")).collect();
    assert_eq!(scenes.len(), w.bodies().len() - FIRST, "a scene is used twice");
    let place = |b: &Body| w.body_pose(b.id, Tick(0)).pos;
    for b in sites(&w) {
        let (r, g) = (w.body(ground_of(b)).unwrap().radius, ground_of(b));
        // No mounds or trenches: old land along the edge is close to the new.
        let (mut low, mut high) = (0.0f64, 0.0f64);
        for p in &b.level {
            for (x, z) in [p.x.0, 0.0, p.x.1].into_iter().flat_map(|x| [p.z.0, 0.0, p.z.1].map(|z| (x, z))) {
                let spot = Pose { frame: FrameId::Body(b.id), pos: DVec3::new(x, 0.0, z), rot: DQuat::IDENTITY };
                let d = w.change_frame(&spot, &Velocity::default(), FrameId::Body(g), Tick(0)).unwrap().0.pos;
                let gap = r + plain.height(g, d.normalize()) - d.length();
                (low, high) = (low.min(gap), high.max(gap));
            }
        }
        assert!(low > -8.0 && high < 8.0, "{}: land from {low:.1} to {high:.1} m", b.name);
        for o in sites(&w).filter(|o| o.id > b.id) {
            let gap = place(b).distance(place(o));
            assert!(gap > b.radius + o.radius + 200.0, "{} is {gap:.0} m from {}", b.name, o.name);
        }
        let vantry = place(b).distance(place(w.body(body::VANTRY).unwrap()));
        assert!(vantry > 2_000.0, "{} is in Vantry", b.name);
    }
}

#[test]
fn space_sites_are_clear_of_rocks_and_moons() {
    let w = World::with_sites();
    let belt = Belt::grindstone(&w);
    let mut inside = 0;
    for b in w.bodies()[FIRST..].iter().filter(|b| b.kind == Kind::Station) {
        let at = w.body_pose(b.id, Tick(0)).pos;
        for o in w.bodies().iter().filter(|o| o.id != b.id && o.gravity.is_some() && o.id != body::ONDRA) {
            assert!(at.distance(w.body_pose(o.id, Tick(0)).pos) > o.radius + o.gravity.unwrap().zero_at, "{} is in reach of {}", b.name, o.name);
        }
        if belt.gap(at) == 0.0 {
            inside += 1;
            assert!(belt.rocks_near(at, b.radius + 2_900.0, 0.0).is_empty(), "rocks round {}", b.name);
        }
    }
    assert_eq!(inside, 6);
}

#[test]
fn the_shipped_world_has_no_sites() {
    let (w, off) = (World::with_sites(), World::tamber());
    assert_eq!(off.bodies().len(), FIRST);
    assert!(w.site("harrow_pithead").is_some());
    assert!(off.site("harrow_pithead").is_none());
    // Outside a site's reach both worlds are the same to the bit; inside they differ.
    let up = tl_world::ground::direction(36.272, 2.467);
    let same = |dir: DVec3| {
        let (a, b) = (w.piece(body::HALE, PieceId::under(dir, 11)).unwrap(), off.piece(body::HALE, PieceId::under(dir, 11)).unwrap());
        a.points == b.points && a.props.len() == b.props.len()
    };
    assert!(!same(up));
    assert!(same((up + DVec3::Y * 0.02).normalize()));
}
