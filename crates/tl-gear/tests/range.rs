//! Every gun fired and loaded by someone who stands still, as at the firing range.

use tl_gear::{
    catalogue::*,
    gun::*,
    hold::{Hold, Holder, Stance},
    stats::{fit, FitError, Stats},
};

const DT: f64 = 1.0 / 30.0;

/// Someone standing still, rested and well.
const HOLDER: Holder = Holder { stamina: 1.0, moving: false, rested: false, hands_c: 15.0, wants_breath: false, shake: 0.0 };

struct Range {
    spec: GunSpec,
    gun: Gun,
    stats: Stats,
    hold: Hold,
    /// Degrees right and up that the sights are off by now.
    sway: (f64, f64),
    seconds: f64,
}

#[derive(Clone, Debug, Default, PartialEq)]
struct Fired {
    events: Vec<GunEvent>,
    /// Each bullet or pellet, in degrees right and up of where the player pointed.
    shots: Vec<(f64, f64)>,
}

impl Range {
    fn new(cat: &Catalogue, id: &str, parts: &[String], seed: u64) -> Result<Self, FitError> {
        let spec = cat.gun(id).ok_or(FitError::UnknownPart)?.clone();
        let stats = fit(cat, &spec, parts, seed)?;
        let mut gun = Gun::new(&spec, seed);
        gun.parts = parts.to_vec();
        gun.mag = Some(full(&spec));
        Ok(Self { spec, gun, stats, hold: Hold::default(), sway: (0.0, 0.0), seconds: 0.0 })
    }

    fn step(&mut self, input: &GunInput, aim: bool, breath: bool, dt: f64) -> Fired {
        self.seconds += dt;
        let holder = Holder { wants_breath: breath, ..HOLDER };
        self.hold.step(&self.stats, if aim { Stance::Aiming } else { Stance::Ready }, &holder, dt);
        self.sway = self.hold.sway_at(&self.stats, &holder, self.seconds);
        let input = GunInput { trigger: input.trigger && self.hold.can_fire(), ..*input };
        // The counter hands over another magazine whenever one is wanted.
        let mut pouch = Pouch { belt: vec![full(&self.spec)], ..Pouch::default() };
        pouch.loose.insert((self.spec.ammo, Round::Standard), self.spec.capacity);
        let events = self.gun.step(&self.spec, &self.stats, &input, &mut pouch, &Around { gravity: 1.0, dust: 0.0 }, dt);
        let cone = self.gun.cone(&self.stats, self.hold.aimed);
        let shots = events.iter().filter_map(|e| if let GunEvent::Shot { seed, .. } = e { Some(*seed) } else { None });
        let shots = shots.flat_map(|seed| pellets(seed, self.spec.pellets, cone)).map(|(x, y)| (x + self.sway.0, y + self.sway.1)).collect();
        Fired { events, shots }
    }
}

fn full(spec: &GunSpec) -> Magazine {
    Magazine { maker: spec.maker, ammo: spec.ammo, round: Round::Standard, count: spec.capacity, capacity: spec.capacity }
}

/// How wide a group of holes is: the distance between the furthest two.
fn group(holes: &[(f64, f64)]) -> f64 {
    let mut most: f64 = 0.0;
    for (i, a) in holes.iter().enumerate() {
        for b in &holes[i + 1..] {
            most = most.max((a.0 - b.0).hypot(a.1 - b.1));
        }
    }
    most
}

/// Aims for a second, then holds the trigger for most of every three seconds until this many shots are gone.
fn shoot(r: &mut Range, want: usize) -> Vec<(f64, f64)> {
    let mut holes = Vec::new();
    for i in 0..9000 {
        let trigger = i > 45 && i % 90 < 70;
        let input = GunInput { trigger, reload: (r.gun.loaded() == 0 && !r.gun.reloading()).then_some(Round::Standard), ..Default::default() };
        holes.extend(r.step(&input, true, false, DT).shots);
        if holes.len() >= want {
            return holes;
        }
    }
    panic!("{} fired {} of {want}", r.gun.spec, holes.len());
}

#[test]
fn every_gun_can_be_tried_and_reloaded_for_nothing() {
    let cat = Catalogue::builtin();
    for spec in &cat.guns {
        let mut r = Range::new(&cat, &spec.id, &[], 5).unwrap();
        let more = (spec.capacity * spec.pellets) as usize + 1;
        shoot(&mut r, more.min(200));
    }
    assert!(Range::new(&cat, "nonsense", &[], 0).is_err());
}

/// GUN-017: what the range shows is what the bench says, and what the gun will do.
#[test]
fn shots_at_the_range_stay_in_the_cone_the_bench_shows() {
    let cat = Catalogue::builtin();
    let spec = cat.gun("ostrell_p9").unwrap();
    let parts = vec!["sight_scope26".to_string()];
    let stats = fit(&cat, spec, &parts, 5).unwrap();
    let mut r = Range::new(&cat, "ostrell_p9", &parts, 5).unwrap();
    assert_eq!(r.stats, stats);
    let input = |trigger| GunInput { trigger, ..Default::default() };
    for _ in 0..60 {
        assert!(r.step(&input(false), true, false, DT).shots.is_empty());
    }
    let mut n = 0;
    for i in 0..300 {
        let cone = r.gun.cone(&stats, 1.0) * 1.5;
        for (x, y) in r.step(&input(i % 10 == 0), true, true, DT).shots {
            assert!((x - r.sway.0).hypot(y - r.sway.1) <= cone, "{x} {y} {cone}");
            n += 1;
        }
    }
    assert!(n >= 25, "{n}");
}

#[test]
fn from_the_hip_a_group_is_wider() {
    let cat = Catalogue::builtin();
    let run = |aim: bool| {
        let mut r = Range::new(&cat, "ostrell_p9", &[], 5).unwrap();
        let mut holes = Vec::new();
        for i in 0..400 {
            holes.extend(r.step(&GunInput { trigger: i > 45 && i % 20 == 0, ..Default::default() }, aim, false, DT).shots);
        }
        group(&holes)
    };
    assert!(run(false) > 2.0 * run(true));
    assert_eq!(group(&[]), 0.0);
    assert_eq!(group(&[(0.0, 0.0), (3.0, 4.0), (1.0, 1.0)]), 5.0);
}
