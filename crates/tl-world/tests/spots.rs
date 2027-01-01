//! Natural places worth a visit, for the test mode, each with a safe spot on foot and with a ship.
//! `SPOTS=/path/places.json cargo test -p tl-world --test spots` writes the list. Take single lines from it, not all of
//! it: the ground near each listed spot is kept plain, so a new list changes the land the old one was chosen for.

use glam::DVec3;
use tl_world::belt::Belt;
use tl_world::data::Body;
use tl_world::ground::{compass, direction, land, vantry};
use tl_world::{body, World};

/// What the caves are called in the list, in the order of `caves.ron`.
const CAVES: [&str; 4] = ["Mouth of Threadneedle", "Mouth of the Long Crack", "Mouth of Stillwater", "Mouth of Cinder Way"];

/// A Tern's origin over flat ground, and her feet across and ahead.
const STANDING: f64 = 4.2;
const FEET: [(f64, f64); 5] = [(0.0, 17.4), (3.75, -9.0), (-3.75, -9.0), (0.0, 0.0), (0.0, -18.0)];

struct Spot {
    group: &'static str,
    name: &'static str,
    body: i32,
    foot: DVec3,
    ship: DVec3,
    heading: f64,
    air: bool,
}

struct Moon<'a> {
    world: &'a World,
    b: &'a Body,
}

impl Moon<'_> {
    fn height(&self, dir: DVec3) -> f64 {
        self.world.surface(self.b.id, dir).unwrap().0
    }
    fn level(&self, dir: DVec3) -> f64 {
        self.world.surface(self.b.id, dir).unwrap().1.dot(dir)
    }
    /// So many metres from a spot, towards a compass heading in degrees.
    fn off(&self, dir: DVec3, heading: f64, far: f64) -> DVec3 {
        let (east, north) = compass(dir);
        let (s, c) = heading.to_radians().sin_cos();
        (dir * self.b.radius + (east * s + north * c) * far).normalize()
    }
    /// The heading in which the ground falls (or rises) the most within `far` metres.
    fn view(&self, dir: DVec3, far: f64, down: bool) -> (f64, f64) {
        let here = self.height(dir);
        (0..12).map(|k| f64::from(k) * 30.0).map(|h| (h, (self.height(self.off(dir, h, far)) - here) * if down { -1.0 } else { 1.0 })).max_by(|a, b| a.1.total_cmp(&b.1)).unwrap()
    }
    /// The best of many places all over the moon, then of many round that one.
    fn best(&self, score: impl Fn(DVec3) -> f64) -> DVec3 {
        let all = (0..2_400).map(|k| {
            // Not at the poles, which have no north.
            let y = (1.0 - (f64::from(k) + 0.5) / 1_200.0) * 0.98;
            let (s, c) = (f64::from(k) * 2.399963).sin_cos();
            DVec3::new((1.0 - y * y).sqrt() * c, y, (1.0 - y * y).sqrt() * s)
        });
        let pick = |i: Box<dyn Iterator<Item = DVec3> + '_>| i.map(|d| (score(d), d)).max_by(|a, b| a.0.total_cmp(&b.0)).unwrap().1;
        let mut at = pick(Box::new(all));
        for wide in [2_000.0, 300.0] {
            at = pick(Box::new((0..400).map(move |k| self.off(at, f64::from(k) * 137.5, wide * (f64::from(k) / 400.0).sqrt()))));
        }
        at
    }
    fn spot(&self, group: &'static str, name: &'static str, near: DVec3, heading: Option<f64>) -> Spot {
        // On foot: level enough to stand on.
        let ring = |step: f64, n: u32| (0..n).map(move |k| (f64::from(k) * 137.5, step * f64::from(k).sqrt()));
        let foot = ring(1.5, 400).map(|(h, d)| self.off(near, h, d)).find(|d| self.level(*d) > 0.97).unwrap_or_else(|| panic!("{name}: nowhere to stand"));
        let r = self.b.radius;
        // A ship: all feet on one slope of at most 5 degrees, near but not on top of the person.
        let flat = |d: DVec3| {
            let plane = FEET.iter().map(|(x, z)| self.height(self.off(self.off(d, 90.0, *x), 0.0, *z)));
            let (low, high) = plane.fold((f64::MAX, f64::MIN), |(a, b), h| (a.min(h), b.max(h)));
            high - low < 1.2 && self.level(d) > 0.996
        };
        let park = ring(6.0, 500).filter(|(_, d)| *d > 30.0).map(|(h, d)| self.off(foot, h, d)).find(|d| flat(*d));
        let ship = match park {
            Some(d) => d * (r + self.height(d) + STANDING),
            None => foot * (r + self.height(foot) + 80.0),
        };
        let heading = heading.unwrap_or_else(|| self.view(foot, 150.0, true).0);
        Spot { group, name, body: i32::from(self.b.id), foot: foot * (r + self.height(foot) + 0.02), ship, heading, air: park.is_none() }
    }
}

fn spots(world: &World) -> Vec<Spot> {
    let moon = |id: u16| Moon { world, b: world.body(id).unwrap() };
    let (oru, sill, hale) = (moon(body::ORU), moon(body::SILL), moon(body::HALE));
    let mut all = Vec::new();

    let vantry = direction(vantry::LAT, vantry::LON);
    // Vantry's own x runs west and z north.
    let canyon = |x: f64, z: f64| {
        let (east, north) = compass(vantry);
        (vantry * oru.b.radius - east * x + north * z).normalize()
    };
    all.push(oru.spot("Oru", "Canyon floor south of Vantry", canyon(vantry::middle(-3_000.0), -3_000.0), Some(0.0)));
    all.push(oru.spot("Oru", "Canyon rim above Vantry", canyon(vantry::middle(600.0) + 640.0, 600.0), Some(90.0)));
    all.push(oru.spot("Oru", "Broken peaks", canyon(vantry::middle(15_000.0), 15_000.0), Some(0.0)));
    let cover = |m: &Moon, d: DVec3| land(m.b.ground.unwrap(), m.b.radius, d, 2.4).1;
    let relief = |m: &Moon, d: DVec3, far: f64| m.view(d, far, true).1 + m.view(d, far, false).1;
    // High on a dune with nothing but dunes for a kilometre round, and not near a pole, where the sun hardly rises.
    let sea = |d: DVec3| (0..18).map(|k| cover(&oru, oru.off(d, f64::from(k % 6) * 60.0, f64::from(k / 6) * 500.0)).dune).fold(1.0, f64::min);
    all.push(oru.spot("Oru", "Dune sea", oru.best(|d| if d.y.abs() > 0.6 || cover(&oru, d).dune < 0.95 || sea(d) < 0.95 { -1.0 } else { relief(&oru, d, 70.0).min(30.0) }), None));
    all.push(oru.spot("Oru", "Salt flat", oru.best(|d| cover(&oru, d).salt - relief(&oru, d, 300.0) * 0.01), None));
    all.push(oru.spot("Oru", "Scrubland", oru.best(|d| cover(&oru, d).scrub - relief(&oru, d, 100.0) * 0.005), None));
    all.push(oru.spot("Oru", "Cliff top", oru.best(|d| if oru.level(d) < 0.98 { -1.0 } else { oru.view(d, 60.0, true).1 }), None));
    let foot = oru.best(|d| if oru.level(d) < 0.98 { -1.0 } else { oru.view(d, 60.0, false).1 });
    all.push(oru.spot("Oru", "Foot of a cliff", foot, Some(oru.view(foot, 60.0, false).0)));
    // The peaks north of Vantry are higher, but too sharp to stand on, and have a spot of their own.
    all.push(oru.spot("Oru", "Highest butte", oru.best(|d| if d.dot(vantry) > 0.95 { -1e6 } else { oru.height(d) }), None));
    all.push(oru.spot("Oru", "Far north", direction(86.0, 20.0), None));
    all.push(oru.spot("Oru", "Far side", direction(-10.0, vantry::LON + 180.0), None));

    all.push(sill.spot("Sill", "Frozen sea", sill.best(|d| cover(&sill, d).salt - relief(&sill, d, 200.0) * 0.05), None));
    // A ridge has open ground on its other side, and does not stand round people like the wall of a pit.
    let rises = |m: &Moon, d: DVec3, far: f64| (0..12).filter(|k| m.height(m.off(d, f64::from(*k) * 30.0, far)) - m.height(d) > 12.0).count();
    let ridge = sill.best(|d| { let c = cover(&sill, d); if c.salt < 0.02 || c.rock > 0.1 || rises(&sill, d, 90.0) > 4 || rises(&sill, d, 400.0) > 3 { -1.0 } else { sill.view(d, 90.0, false).1.min(40.0) } });
    all.push(sill.spot("Sill", "Pressure ridge", ridge, Some(sill.view(ridge, 90.0, false).0)));
    all.push(sill.spot("Sill", "Edge of a crevasse", sill.best(|d| {
        // The far side of a crevasse is near, and as high as this one.
        let (way, deep) = sill.view(d, 15.0, true);
        let across = (sill.height(sill.off(d, way, 60.0)) - sill.height(d)).abs();
        if sill.level(d) < 0.98 || rises(&sill, d, 90.0) > 2 { -1.0 } else { deep.min(40.0) - across }
    }), None));
    // Among the slabs, on one of them, with more of them standing on some sides and a way out on the others.
    let blocks = sill.best(|d| {
        let (open, steep) = (rises(&sill, d, 60.0), cover(&sill, d).rock);
        if sill.level(d) < 0.98 || steep > 0.3 || open > 5 || rises(&sill, d, 400.0) > 6 { -1.0 } else { sill.view(d, 60.0, false).1.min(25.0) + 0.5 * sill.view(d, 60.0, true).1.min(20.0) + 0.5 * sill.view(d, 150.0, false).1.min(30.0) }
    });
    all.push(sill.spot("Sill", "Broken ice blocks", blocks, Some(sill.view(blocks, 60.0, false).0)));
    all.push(sill.spot("Sill", "Southern ice plain", direction(-80.0, 60.0), None));

    all.push(hale.spot("Hale", "Crater rim", hale.best(|d| if hale.level(d) < 0.95 { -1.0 } else { hale.view(d, 400.0, true).1 - hale.view(d, 400.0, false).1.max(0.0) }), None));
    all.push(hale.spot("Hale", "Floor of a deep crater", hale.best(|d| -hale.height(d)), None));
    let step = hale.best(|d| { let c = cover(&hale, d); if hale.level(d) < 0.97 { -1.0 } else { c.rock * 20.0 + hale.view(d, 60.0, true).1.min(60.0) } });
    all.push(hale.spot("Hale", "Steps of an old mine pit", step, None));
    all.push(hale.spot("Hale", "South pole", direction(-87.0, 0.0), None));
    all.push(hale.spot("Hale", "Highest point", hale.best(|d| hale.height(d)), None));

    let caved = World::tamber();
    for (c, name) in caved.open_caves().all().iter().zip(CAVES) {
        let (moon, group) = [(&oru, "Oru"), (&sill, "Sill"), (&hale, "Hale")].into_iter().find(|m| m.0.b.id == c.on).unwrap();
        // A few steps outside, looking in.
        let m = &c.mouths[0];
        let outside = c.body(m.at + m.out * (m.width + 6.0)).normalize();
        let (east, north) = compass(outside);
        let inward = c.turn() * -m.out;
        all.push(moon.spot(group, name, outside, Some(inward.dot(east).atan2(inward.dot(north)).to_degrees().rem_euclid(360.0))));
    }

    let belt = Belt::grindstone(world);
    let home = belt.station().0;
    for (name, least) in [("Beside a giant rock", 900.0), ("Among large rocks", 150.0), ("Among small rocks", 12.0)] {
        let size = belt.data().sizes.iter().position(|s| s.least <= least && s.most > least).unwrap();
        let reach = if least > 500.0 { 300_000.0 } else { 40.0 * least + 20_000.0 };
        let rock = belt.rocks_of_size(size, home, reach).into_iter().find(|r| r.radius >= least).unwrap_or_else(|| panic!("no rock for {name}"));
        // On the sunny side: the star is in the middle of the system.
        let sun = -rock.centre.normalize();
        let at = |far: f64| (0..200).map(|k| rock.centre + sun * (rock.radius * 1.3 + far + f64::from(k) * 25.0)).find(|p| belt.rocks_near(*p, 35.0, 0.0).is_empty()).unwrap();
        all.push(Spot { group: "The belt", name, body: -1, foot: at(20.0), ship: at(120.0), heading: 0.0, air: true });
    }
    all
}

#[test]
fn every_natural_spot_is_safe_on_foot_and_with_a_ship() {
    let world = World::tamber();
    let all = spots(&world);
    let belt = Belt::grindstone(&world);
    let mut lines = Vec::new();
    for s in &all {
        if let Ok(id) = u16::try_from(s.body) {
            let r = world.body(id).unwrap().radius;
            let over = |p: DVec3| p.length() - r - world.surface(id, p).unwrap().0;
            assert!((0.0..0.1).contains(&over(s.foot)), "{}: feet {} up", s.name, over(s.foot));
            let (h, clear) = (over(s.ship), s.ship.distance(s.foot));
            assert!(if s.air { h > 50.0 } else { (h - STANDING).abs() < 0.1 && clear > 25.0 }, "{}: ship {h} up, {clear} away", s.name);
        } else {
            assert!(belt.rocks_near(s.foot, 5.0, 0.0).is_empty() && belt.rocks_near(s.ship, 30.0, 0.0).is_empty(), "{}", s.name);
        }
        let list = |p: DVec3| format!("[{:.3}, {:.3}, {:.3}]", p.x, p.y, p.z);
        let id = s.name.to_lowercase().replace(' ', "_");
        lines.push(format!("  {{\"id\": \"{id}\", \"group\": \"{}\", \"name\": \"{}\", \"body\": {}, \"foot\": {}, \"ship\": {}, \"heading\": {:.0}, \"air\": {}}}", s.group, s.name, s.body, list(s.foot), list(s.ship), s.heading, s.air));
    }
    if let Ok(path) = std::env::var("SPOTS") {
        std::fs::write(path, format!("[\n{}\n]\n", lines.join(",\n"))).unwrap();
    }
}

/// The floor of Hale's deepest crater lies 3.8 km below the datum, and was drawn so coarsely that people
/// stood under it and looked out through holes.
#[test]
fn the_ground_under_every_spot_is_drawn_at_its_finest() {
    use tl_world::terrain::{choose, PieceId, FINEST};
    let w = World::tamber();
    let mut looked = 0;
    for line in include_str!("../../../data/world/places.json").lines().filter(|l| l.contains("\"foot\"")) {
        let after = |key: &str| line.split_once(key).unwrap().1.trim_start_matches([':', ' ', '[']);
        // Spots by the belt have a body below 0.
        let Ok(body) = after("\"body\"").split(',').next().unwrap().trim().parse::<u16>() else { continue };
        if w.body(body).is_none_or(|b| b.ground.is_none()) {
            continue;
        }
        let foot: Vec<f64> = after("\"foot\"").split(']').next().unwrap().split(',').map(|n| n.trim().parse().unwrap()).collect();
        let foot = DVec3::from_slice(&foot);
        let eye = foot + foot.normalize() * 1.7;
        let under = PieceId::under(foot.normalize(), FINEST);
        let drawn = choose(&w, body, eye, 0.6, &mut |_| true, &mut Vec::new());
        assert!(drawn.contains(&under), "coarse ground underfoot: {line}");
        looked += 1;
    }
    assert!(looked > 15, "only {looked} spots");
}

#[test]
fn the_dune_sea_is_one() {
    let world = World::tamber();
    let oru = Moon { world: &world, b: world.body(body::ORU).unwrap() };
    let spot = spots(&world).into_iter().find(|s| s.name == "Dune sea").unwrap();
    let here = spot.foot.normalize();
    // Crests and hollows along a kilometre, whichever way the rows run.
    let turns = |heading: f64| {
        let line: Vec<f64> = (0..=100).map(|k| oru.height(oru.off(here, heading, f64::from(k) * 10.0))).collect();
        line.windows(9).filter(|w| w[4] > w[0] + 3.0 && w[4] > w[8] + 3.0 && w.iter().all(|h| *h <= w[4])).count()
    };
    assert!(turns(0.0).max(turns(90.0)) >= 3, "{} and {} crests", turns(0.0), turns(90.0));
}

/// Boulders lie all over Oru, but deep sand has none. The sea is kept clear round the spot itself
/// anyway, so this looks a few hundred metres off.
#[test]
fn no_boulder_lies_in_deep_sand() {
    let world = World::tamber();
    let oru = Moon { world: &world, b: world.body(body::ORU).unwrap() };
    let here = spots(&world).into_iter().find(|s| s.name == "Dune sea").unwrap().foot.normalize();
    let near = |d: DVec3| world.boulders_near(body::ORU, d * (oru.b.radius + oru.height(d)), 120.0);
    for k in 0..12 {
        let d = oru.off(here, f64::from(k) * 30.0, 300.0);
        assert!(near(d).is_empty(), "boulders in the dune sea: {:?}", near(d));
    }
    let mut all = 0;
    for k in 0..3000 {
        let (y, turn) = (1.0 - (f64::from(k) + 0.5) / 1500.0, f64::from(k) * 2.399963);
        let d = DVec3::new((1.0 - y * y).sqrt() * turn.cos(), y, (1.0 - y * y).sqrt() * turn.sin());
        for b in near(d) {
            all += 1;
            let dune = land(oru.b.ground.unwrap(), oru.b.radius, b.at.normalize(), 2.4).1.dune;
            assert!(dune < 0.15, "a boulder in sand of {dune:.2} at {:?}", b.at);
        }
    }
    assert!(all > 300, "only {all} boulders on Oru");
}
