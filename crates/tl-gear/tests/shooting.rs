use tl_core::TICK_DT;
use tl_gear::{
    catalogue::*,
    feel::Feel,
    gun::*,
    hold::*,
    stats::{fit, kick_now, Stats},
};

const CALM: Around = Around { gravity: 1.0, dust: 0.0 };
const PULL: GunInput = GunInput { trigger: true, reload: None, next_mode: false, clear: false, unheard: false };
const IDLE: GunInput = GunInput { trigger: false, reload: None, next_mode: false, clear: false, unheard: false };

struct Range {
    cat: Catalogue,
    spec: GunSpec,
    stats: Stats,
    gun: Gun,
    pouch: Pouch,
}

impl Range {
    fn new(id: &str) -> Self {
        let cat = Catalogue::builtin();
        let spec = cat.gun(id).unwrap().clone();
        let stats = fit(&cat, &spec, &[], 1).unwrap();
        let mut gun = Gun::new(&spec, 42);
        gun.mode = 0;
        if spec.feed == Feed::Magazine {
            gun.mag = Some(Self::mag(&spec, spec.capacity));
        } else {
            gun.mag.as_mut().unwrap().count = spec.capacity;
        }
        Self { cat, spec, stats, gun, pouch: Pouch::default() }
    }

    fn mag(spec: &GunSpec, count: u32) -> Magazine {
        Magazine { maker: spec.maker, ammo: spec.ammo, round: Round::Standard, count, capacity: spec.capacity }
    }

    fn step(&mut self, input: GunInput, around: Around) -> Vec<GunEvent> {
        self.gun.step(&self.spec, &self.stats, &input, &mut self.pouch, &around, TICK_DT)
    }

    fn run(&mut self, input: GunInput, seconds: f64) -> Vec<GunEvent> {
        (0..(seconds / TICK_DT).round() as u32).flat_map(|_| self.step(input, CALM)).collect()
    }

    fn total(&self) -> u32 {
        self.gun.loaded() + self.pouch.rounds(self.spec.ammo)
    }
}

fn shots(events: &[GunEvent]) -> usize {
    events.iter().filter(|e| matches!(e, GunEvent::Shot { .. })).count()
}

fn at(events: &[GunEvent], want: &GunEvent) -> usize {
    events.iter().position(|e| e == want).unwrap_or_else(|| panic!("no {want:?} in {events:?}"))
}

#[test]
fn every_gun_fires_and_runs_dry() {
    for spec in &Catalogue::builtin().guns {
        let mut r = Range::new(&spec.id);
        let mut fired = 0;
        for i in 0..200_000 {
            // Let go for a while each second so single shots and hot guns both get through.
            let input = if i % 120 < 60 && (i % 4 != 0 || matches!(spec.modes[0], FireMode::Charge(_))) { PULL } else { IDLE };
            let events = r.step(input, CALM);
            fired += shots(&events);
            if r.gun.loaded() == 0 {
                break;
            }
        }
        assert_eq!(fired, spec.capacity as usize, "{}", spec.id);
        r.run(IDLE, 8.0);
        assert!(r.run(PULL, 0.1).contains(&GunEvent::Empty), "{}", spec.id);
    }
}

#[test]
fn rate_of_fire_is_right_even_above_the_tick_rate() {
    for (id, mode) in [("volt_spark", 1), ("ostrell_sg8", 0)] {
        let mut r = Range::new(id);
        r.gun.mode = mode;
        r.stats.heat = 0.0;
        r.gun.mag.as_mut().unwrap().count = 1000;
        let fired = shots(&r.run(PULL, 10.0)) as f64;
        assert!((fired / 10.0 * 60.0 / r.spec.rpm - 1.0).abs() < 0.02, "{id}: {fired}");
    }
}

#[test]
fn single_and_burst_obey_the_trigger() {
    let mut r = Range::new("ostrell_p9");
    assert_eq!(shots(&r.run(PULL, 1.0)), 1);
    r.run(IDLE, 0.2);
    r.gun.mode = 1;
    assert_eq!(shots(&r.run(PULL, 1.0)), 3);
    r.run(IDLE, 0.2);
    // Even a tap gives the whole burst.
    let mut events = r.step(PULL, CALM);
    events.extend(r.run(IDLE, 1.0));
    assert_eq!(shots(&events), 3);
}

#[test]
fn lever_moves_before_the_mode_changes() {
    let mut r = Range::new("ostrell_p9");
    let mut events = r.step(GunInput { next_mode: true, ..IDLE }, CALM);
    assert_eq!(r.gun.mode, 0);
    events.extend(r.run(PULL, 0.15));
    assert_eq!(shots(&events), 0, "cannot fire while the lever moves");
    events.extend(r.run(IDLE, 0.3));
    assert!(at(&events, &GunEvent::LeverMoving(1)) < at(&events, &GunEvent::ModeReady(1)));
    assert_eq!(r.gun.mode, 1);
}

#[test]
fn rail_gun_charges_then_fires() {
    let mut r = Range::new("volt_long44");
    assert_eq!(shots(&r.run(PULL, 0.8)), 0);
    assert_eq!(shots(&r.run(PULL, 0.2)), 1);
    r.run(IDLE, 5.0);
    // Letting go early costs nothing.
    let loaded = r.gun.loaded();
    r.run(PULL, 0.5);
    r.run(IDLE, 1.0);
    assert_eq!(r.gun.loaded(), loaded);
}

#[test]
fn cutter_burns_while_held() {
    let mut r = Range::new("harrow_torch");
    let n = shots(&r.run(PULL, 2.0));
    assert!((19..=21).contains(&n), "{n}");
    assert_eq!(shots(&r.run(IDLE, 1.0)), 0);
}

#[test]
fn old_magazine_leaves_before_the_new_one_enters() {
    let mut r = Range::new("ostrell_p9");
    r.gun.mag.as_mut().unwrap().count = 3;
    r.pouch.belt = vec![Range::mag(&r.spec, 11), Range::mag(&r.spec, 30)];
    let before = r.total();
    let mut events = r.step(GunInput { reload: Some(Round::Standard), ..IDLE }, CALM);
    events.extend(r.run(IDLE, 3.0));
    assert!(at(&events, &GunEvent::MagazineOut) < at(&events, &GunEvent::MagazineIn));
    assert_eq!(r.gun.loaded(), 30);
    let mut left: Vec<_> = r.pouch.belt.iter().map(|m| m.count).collect();
    left.sort();
    assert_eq!(left, [3, 11], "magazines keep their count");
    assert_eq!(r.total(), before);
}

#[test]
fn pack_reload_takes_longer() {
    let time = |pack: bool| {
        let mut r = Range::new("ostrell_p9");
        let m = Range::mag(&r.spec, 30);
        if pack { &mut r.pouch.pack } else { &mut r.pouch.belt }.push(m);
        r.gun.mag.as_mut().unwrap().count = 0;
        r.step(GunInput { reload: Some(Round::Standard), ..IDLE }, CALM);
        let mut ticks = 0;
        while r.gun.reloading() {
            r.step(IDLE, CALM);
            ticks += 1;
        }
        assert_eq!(r.gun.loaded(), 30);
        ticks as f64 * TICK_DT
    };
    assert!((time(false) - 2.4).abs() < 0.1);
    assert!((time(true) / time(false) - PACK_RELOAD).abs() < 0.05);
}

/// Random mashing on every gun: rounds in all places plus rounds fired never change.
#[test]
fn rounds_are_never_made_or_lost() {
    let cat = Catalogue::builtin();
    for (n, spec) in cat.guns.iter().enumerate() {
        let mut r = Range::new(&spec.id);
        r.pouch.belt = vec![Range::mag(spec, spec.capacity), Range::mag(spec, 1)];
        r.pouch.pack = vec![Range::mag(spec, spec.capacity / 2)];
        for (round, count) in [(Round::Standard, 20), (Round::HardTip, 7), (Round::Hot, 5)] {
            r.pouch.loose.insert((spec.ammo, round), count);
        }
        let start = r.total();
        let (mut fired, mut x) = (0, 77u64 + n as u64);
        let charges = matches!(spec.modes[0], FireMode::Charge(_));
        for tick in 0..12_000 {
            x = x.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
            let roll = (x >> 40) % 100;
            // Each of these comes up about once in 300 ticks.
            let rare = |n: u64| (x >> 20) % 300 == n;
            let round = [Round::Standard, Round::HardTip, Round::Hot][(x >> 50) as usize % 3];
            let input = GunInput {
                trigger: tick % 90 < 60 && (charges || roll < 60),
                reload: rare(0).then_some(round),
                next_mode: rare(1),
                clear: rare(2) || r.gun.jammed,
                unheard: false,
            };
            fired += shots(&r.step(input, Around { gravity: 1.0, dust: 1.0 })) as u32;
            if rare(3) {
                r.gun.interrupt();
            }
            if rare(4) {
                if let Some(mut mag) = r.pouch.belt.pop() {
                    r.pouch.refill(&mut mag, round);
                    r.pouch.belt.push(mag);
                }
            }
            assert_eq!(r.total() + fired, start, "{}", spec.id);
        }
        assert!(fired > 5, "{} fired {fired}", spec.id);
    }
}

#[test]
fn tube_loads_one_at_a_time_and_a_shot_stops_it() {
    let mut r = Range::new("harrow_breaker");
    r.gun.mag.as_mut().unwrap().count = 0;
    r.pouch.loose.insert((Ammo::Shell12, Round::Standard), 20);
    r.step(GunInput { reload: Some(Round::Standard), ..IDLE }, CALM);
    r.run(IDLE, 1.4);
    assert_eq!(r.gun.loaded(), 2);
    // It was empty, so it is pumped first.
    let events = r.run(PULL, 0.4);
    assert!(events.contains(&GunEvent::Worked) && shots(&events) == 0, "{events:?}");
    assert_eq!(shots(&r.run(PULL, 0.1)), 1, "holding the trigger while it is pumped");
    assert!(!r.gun.reloading());
    // Now there is one in the chamber.
    r.step(GunInput { reload: Some(Round::Standard), ..IDLE }, CALM);
    r.run(IDLE, 0.7);
    assert_eq!(shots(&r.run(PULL, 0.1)), 1);
}

#[test]
fn a_gun_that_was_empty_takes_longer_to_load_and_has_its_bolt_worked() {
    for spec in Catalogue::builtin().guns.iter().filter(|g| g.feed == Feed::Magazine) {
        let load = |left: u32| {
            let mut r = Range::new(&spec.id);
            r.gun.mag.as_mut().unwrap().count = left;
            r.pouch.belt.push(Range::mag(spec, spec.capacity));
            let mut events = r.step(GunInput { reload: Some(Round::Standard), ..IDLE }, CALM);
            let mut ticks = 0;
            while r.gun.reloading() {
                events.extend(r.step(IDLE, CALM));
                ticks += 1;
            }
            assert_eq!(r.gun.loaded(), spec.capacity);
            (ticks, events.contains(&GunEvent::Worked))
        };
        let (empty, some) = (load(0), load(1));
        assert!(empty.0 > some.0 && empty.1 && !some.1, "{}: {empty:?} {some:?}", spec.id);
    }
}

#[test]
fn rough_sound_always_comes_long_before_a_jam() {
    for spec in Catalogue::builtin().guns.iter().filter(|g| g.maker != Maker::Kettle) {
        for seed in 0..6 {
            let mut r = Range::new(&spec.id);
            r.gun.seed = seed;
            r.stats.heat = 0.0;
            let (mut rough_at, mut n) = (None, 0);
            for i in 0..400_000u32 {
                r.gun.mag.as_mut().unwrap().count = 5;
                // Charge guns need the trigger held; the rest need it let go.
                let trigger = matches!(spec.modes[0], FireMode::Charge(_)) || i % 2 == 0;
                let events = r.step(GunInput { trigger, ..IDLE }, Around { gravity: 1.0, dust: 1.0 });
                n += shots(&events) as u32;
                if events.contains(&GunEvent::Rough) && rough_at.is_none() {
                    rough_at = Some(n);
                }
                if events.contains(&GunEvent::Jammed) {
                    break;
                }
            }
            assert!(r.gun.jammed, "{} never jammed", spec.id);
            assert!(n - rough_at.expect("no warning") >= WARNING_SHOTS, "{}", spec.id);
        }
    }
}

#[test]
fn jam_is_a_quick_fix() {
    let mut r = Range::new("dray_no20");
    r.gun.jammed = true;
    r.gun.dirt = 1.0;
    assert_eq!(shots(&r.run(PULL, 1.0)), 0);
    r.step(GunInput { clear: true, ..IDLE }, CALM);
    assert!(r.run(IDLE, CLEAR_S).contains(&GunEvent::Cleared));
    assert_eq!(shots(&r.run(PULL, 0.1)), 1);
}

#[test]
fn kettle_never_jams_and_dirt_slows_everything_else() {
    let mut r = Range::new("kettle_lever");
    r.gun.dirt = 1.0;
    for i in 0..60_000 {
        r.gun.mag.as_mut().unwrap().count = 5;
        assert!(!r.step(if i % 2 == 0 { PULL } else { IDLE }, CALM).contains(&GunEvent::Jammed));
    }
    let rate = |dirt: f64| {
        let mut r = Range::new("ostrell_sg8");
        r.stats.dirt = 0.0;
        r.stats.heat = 0.0;
        r.gun.dirt = dirt;
        shots(&r.run(PULL, 5.0))
    };
    assert!((rate(0.55) as f64) < rate(0.0) as f64 * 0.92);
}

#[test]
fn hot_guns_lock_until_they_cool() {
    let mut r = Range::new("volt_long44");
    r.gun.mag.as_mut().unwrap().count = 50;
    let events = r.run(PULL, 20.0);
    assert!(events.contains(&GunEvent::TooHot));
    let mut cool = Range::new("ostrell_p9");
    cool.gun.mode = 2;
    assert!(!cool.run(PULL, 5.0).contains(&GunEvent::TooHot), "a rifle empties without locking");
}

#[test]
fn reefwright_mends_and_harrow_repairs_in_the_field() {
    let mut r = Range::new("reef_tide");
    r.gun.condition = 0.5;
    r.run(IDLE, 60.0);
    assert!(r.gun.condition > 0.505);
    let mut other = Range::new("dray_no20");
    other.gun.condition = 0.2;
    other.run(IDLE, 60.0);
    assert_eq!(other.gun.condition, 0.2);
    let mut fix = |id: &str| {
        let spec = r.cat.gun(id).unwrap().clone();
        r.gun.condition = 0.2;
        r.gun.repair(&spec, false);
        r.gun.condition
    };
    assert!(fix("harrow_breaker") > 2.0 * fix("ostrell_p9"));
}

#[test]
fn bullets_kick_harder_where_you_weigh_less() {
    let r = Range::new("ostrell_p9");
    let kick = |id: &str, parts: &[String], g: f64| {
        let spec = r.cat.gun(id).unwrap();
        kick_now(spec, &fit(&r.cat, spec, parts, 1).unwrap(), g)
    };
    assert!(kick("ostrell_p9", &[], 0.0) > 1.5 * kick("ostrell_p9", &[], 1.0));
    assert_eq!(kick("reef_tide", &[], 0.0), kick("reef_tide", &[], 1.0));
    let tamed = kick("ostrell_p9", &["grip_ballast".into()], 0.0);
    assert!(tamed < 1.3 * kick("ostrell_p9", &[], 1.0));
}

#[test]
fn pellets_stay_in_the_cone_and_repeat() {
    let a = pellets(9, 400, 2.0);
    assert_eq!(a, pellets(9, 400, 2.0));
    assert!(a.iter().all(|(x, y)| x.hypot(*y) <= 2.0));
    let mean = a.iter().map(|p| p.0).sum::<f64>() / 400.0;
    assert!(mean.abs() < 0.2);
}

const STEADY: Holder =
    Holder { stamina: 1.0, moving: false, rested: false, hands_c: 20.0, wants_breath: false, shake: 0.0 };

#[test]
fn stances_go_through_ready_and_take_time() {
    let r = Range::new("ostrell_p9");
    let mut h = Hold::default();
    assert!(!h.can_fire());
    let mut t = 0.0;
    while h.aimed < 1.0 {
        h.step(&r.stats, Stance::Aiming, &STEADY, TICK_DT);
        assert!(h.aimed == 0.0 || h.raised == 1.0, "sights come up after the gun");
        t += TICK_DT;
    }
    assert!((0.45..0.65).contains(&t), "{t}");
    while h.raised > 0.0 {
        h.step(&r.stats, Stance::Lowered, &STEADY, TICK_DT);
        assert!(h.aimed == 0.0 || h.raised == 1.0, "sights go down before the gun");
    }
}

#[test]
fn rest_and_breath_steady_the_gun_and_breath_costs_air() {
    let r = Range::new("ostrell_lr9");
    let mut h = Hold { stance: Stance::Aiming, raised: 1.0, aimed: 1.0, ..Hold::default() };
    let free = h.sway(&r.stats, &STEADY);
    assert!(h.sway(&r.stats, &Holder { rested: true, ..STEADY }) < free * 0.5);
    let calm: f64 = (0..30).map(|_| h.step(&r.stats, Stance::Aiming, &STEADY, TICK_DT)).sum();
    let hold = Holder { wants_breath: true, ..STEADY };
    let mut held = 0.0;
    let mut air = 0.0;
    while h.step(&r.stats, Stance::Aiming, &hold, TICK_DT) > AIR_CALM * TICK_DT * 1.01 {
        assert!(h.sway(&r.stats, &hold) < free * 0.4);
        held += TICK_DT;
        air += AIR_HELD * TICK_DT;
    }
    assert!((4.7..5.3).contains(&held), "{held}");
    // Out of breath: the sights wander more than before, and holding the key does not bring it back.
    for _ in 0..30 {
        h.step(&r.stats, Stance::Aiming, &hold, TICK_DT);
        assert!(!h.holding && h.sway(&r.stats, &hold) > free * 1.5, "{h:?}");
    }
    (0..200).for_each(|_| {
        h.step(&r.stats, Stance::Aiming, &hold, TICK_DT);
        assert!(!h.holding);
    });
    h.step(&r.stats, Stance::Aiming, &STEADY, TICK_DT);
    h.step(&r.stats, Stance::Aiming, &hold, TICK_DT);
    assert!(h.holding, "after a rest and a fresh press");
    assert!(air > calm * held * 2.0);
    let worn = Holder { stamina: 0.0, ..hold };
    let mut h = Hold { stance: Stance::Aiming, raised: 1.0, aimed: 1.0, ..Hold::default() };
    let short = (0..300).take_while(|_| h.step(&r.stats, Stance::Aiming, &worn, TICK_DT) > AIR_CALM * TICK_DT * 1.01).count();
    assert!((28..33).contains(&short), "{short}");
}

#[test]
fn every_kind_of_gun_feels_its_own() {
    use Kind::*;
    let kinds = [Pistol, ShortGun, Shotgun, Rifle, LongGun, SupportGun, Launcher];
    for (i, a) in kinds.iter().enumerate() {
        for b in &kinds[..i] {
            let (x, y) = (a.feel(), b.feel());
            let apart = |f: fn(&Feel) -> f64| (f(&x) / f(&y)).ln().abs() > 0.15;
            let ways = [apart(|f| f.raise_s), apart(|f| f.bloom), apart(|f| f.loose), apart(|f| f.back), apart(|f| f.settle_s), apart(|f| f.lag_s), apart(|f| f.walk)];
            assert!(ways.iter().filter(|w| **w).count() >= 3, "{a:?} and {b:?} differ in {ways:?}");
        }
    }
    let fresh = Holder { stamina: 1.0, moving: false, rested: false, hands_c: 20.0, wants_breath: false, shake: 0.0 };
    // Seconds from the side to where it can be fired from the hip.
    let raised = |id: &str| {
        let stats = Range::new(id).stats;
        let mut hold = Hold::default();
        (1..).find(|_| {
            hold.step(&stats, Stance::Ready, &fresh, TICK_DT);
            hold.can_fire()
        }).unwrap() as f64 * TICK_DT
    };
    let (pistol, rifle, support) = (raised("dray_courier"), raised("ostrell_p9"), raised("ostrell_sg8"));
    assert!(pistol < rifle && rifle < support, "{pistol} {rifle} {support}");
    assert!(pistol < 0.3 && support < 1.2, "{pistol} {support}");
}

#[test]
fn firing_fast_spreads_the_shots_and_a_pause_brings_them_back() {
    let mut r = Range::new("ostrell_pd3");
    let cone = |r: &Range| r.gun.cone(&r.stats, 0.0);
    let first = cone(&r);
    r.step(GunInput { next_mode: true, ..IDLE }, CALM);
    r.run(IDLE, 0.5);
    r.run(PULL, 1.5);
    let sprayed = cone(&r);
    assert!(sprayed > first + 0.6, "{first} then {sprayed}");
    r.run(IDLE, 2.0);
    assert!(cone(&r) < first + 0.2, "{first} again, not {}", cone(&r));
}

#[test]
fn a_storm_takes_many_minutes_to_make_a_gun_sound_rough_and_longer_to_jam_it() {
    let storm = Around { gravity: 0.6, dust: 1.0 };
    let mut r = Range::new("ostrell_p9");
    let (mut rough, mut jammed) = (None, None);
    // A shot every ten seconds in the worst of a storm, for an hour.
    for i in 0..(3600.0 / TICK_DT) as u64 {
        r.gun.mag = Some(Range::mag(&r.spec, 30));
        let minutes = i as f64 * TICK_DT / 60.0;
        for e in r.step(if i % 300 == 0 { PULL } else { IDLE }, storm) {
            match e {
                GunEvent::Rough => rough = rough.or(Some(minutes)),
                GunEvent::Jammed => jammed = jammed.or(Some(minutes)),
                _ => {}
            }
        }
    }
    let (rough, jammed) = (rough.expect("it warns"), jammed.unwrap_or(f64::MAX));
    assert!(rough > 10.0, "rough after {rough} min");
    assert!(jammed > rough + 2.0, "jammed at {jammed} min, rough at {rough}");
}

#[test]
fn taking_the_wear_off_costs_by_the_wear() {
    assert_eq!(tl_gear::gun::repair_price(1.0, 4200), 0);
    assert_eq!(tl_gear::gun::repair_price(0.995, 4200), 0);
    assert_eq!(tl_gear::gun::repair_price(0.5, 4200), 840);
    assert_eq!(tl_gear::gun::repair_price(0.0, 4200), 1680);
}
