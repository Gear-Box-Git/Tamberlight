//! Promises about the gear itself: who makes what, and that nothing is simply best.

use std::collections::{HashMap, HashSet};

use tl_gear::{
    catalogue::*,
    stats::{can_fit, compare, fit, FitError, Stats},
};

fn bare(cat: &Catalogue, gun: &GunSpec) -> Stats {
    fit(cat, gun, &[], 1).unwrap()
}

#[test]
fn nine_kinds_eight_makers_and_nobody_makes_everything() {
    let cat = Catalogue::builtin();
    let mut made: HashMap<Maker, HashSet<Kind>> = HashMap::new();
    for g in &cat.guns {
        made.entry(g.maker).or_default().insert(g.kind);
    }
    for b in &cat.blades {
        made.entry(b.maker).or_default().insert(Kind::Blade);
    }
    for t in &cat.thrown {
        made.entry(t.maker).or_default().insert(Kind::Thrown);
    }
    for kind in Kind::ALL {
        assert!(made.values().any(|k| k.contains(&kind)), "nobody makes a {kind:?}");
    }
    for maker in Maker::ALL {
        let kinds = made.get(&maker).map_or(0, |k| k.len());
        assert!((3..9).contains(&kinds), "{maker:?} makes {kinds} kinds");
    }
    assert_eq!(cat.thrown.len(), 6);
}

#[test]
fn ids_are_unique() {
    let cat = Catalogue::builtin();
    let mut seen = HashSet::new();
    let ids = cat.guns.iter().map(|g| &g.id).chain(cat.parts.iter().map(|p| &p.id));
    for id in ids.chain(cat.blades.iter().map(|b| &b.id)).chain(cat.thrown.iter().map(|t| &t.id)) {
        assert!(seen.insert(id), "{id} twice");
    }
}

#[test]
fn every_part_gains_and_costs() {
    let cat = Catalogue::builtin();
    assert!(cat.parts.len() >= 40);
    for p in &cat.parts {
        let (gains, costs) = p.trades();
        assert!(!gains.is_empty(), "{} gains nothing", p.id);
        assert!(!costs.is_empty(), "{} costs nothing", p.id);
    }
}

#[test]
fn every_part_fits_something_and_every_place_has_a_choice() {
    let cat = Catalogue::builtin();
    for p in &cat.parts {
        assert!(cat.guns.iter().any(|g| can_fit(g, p).is_ok()), "{} fits nothing", p.id);
    }
    for g in &cat.guns {
        for slot in &g.slots {
            let n = cat.parts.iter().filter(|p| p.slot == *slot && can_fit(g, p).is_ok()).count();
            assert!(n >= 1, "{} has a {slot:?} place and nothing fits it", g.id);
        }
    }
    let rifle = cat.gun("ostrell_p9").unwrap();
    assert_eq!(rifle.slots.len(), 9, "eight places and the handle");
}

#[test]
fn fitting_rules() {
    let cat = Catalogue::builtin();
    let try_fit = |gun: &str, parts: &[&str]| {
        let parts: Vec<String> = parts.iter().map(|p| p.to_string()).collect();
        fit(&cat, cat.gun(gun).unwrap(), &parts, 1).map(|_| ())
    };
    assert_eq!(try_fit("kettle_lever", &["sight_window"]), Err(FitError::NoPower));
    assert_eq!(try_fit("kettle_lever", &["sight_ring"]), Ok(()));
    assert_eq!(try_fit("dray_steward", &["sight_scope26"]), Err(FitError::WrongSize));
    // Ostrell parts swap across the whole range.
    assert_eq!(try_fit("ostrell_pd3", &["sight_scope26"]), Ok(()));
    assert_eq!(try_fit("ostrell_p9", &["muzzle_choke"]), Err(FitError::WrongKind));
    assert_eq!(try_fit("cal_brace", &["stock_wire"]), Err(FitError::NoPlace));
    assert_eq!(try_fit("ostrell_p9", &["muzzle_brake", "muzzle_hider"]), Err(FitError::PlaceTaken));
    assert_eq!(try_fit("ostrell_p9", &["nonsense"]), Err(FitError::UnknownPart));
}

/// The numbers on the artifact's workbench picture.
#[test]
fn the_workbench_picture_adds_up() {
    let cat = Catalogue::builtin();
    let gun = cat.gun("ostrell_p9").unwrap();
    let before = bare(&cat, gun);
    let after = fit(&cat, gun, &["muzzle_hush34".into()], 1).unwrap();
    assert_eq!((before.damage.round(), after.damage.round()), (31.0, 30.0));
    assert_eq!((before.noise_m.round(), after.noise_m.round()), (180.0, 60.0));
    assert!((after.weight_g - 4180.0).abs() < 1.0);
    assert!((after.kick / before.kick - 0.81).abs() < 1e-9);
    assert!((after.aim_s - 0.34).abs() < 0.005);
    assert_eq!(after.stops_at(), "Stops at medium");
    let bars = compare(&before, &after);
    let better: Vec<_> = bars.iter().filter(|b| b.better == Some(true)).map(|b| b.name).collect();
    assert_eq!(better, ["Kick", "Accuracy", "Noise"]);
}

#[test]
fn makers_keep_their_character() {
    let cat = Catalogue::builtin();
    for kind in Kind::ALL {
        let of = |m: Maker| cat.guns.iter().filter(move |g| g.kind == kind && g.maker == m);
        for g in cat.guns.iter().filter(|g| g.kind == kind) {
            for c in of(Maker::Calloway).filter(|c| c.id != g.id) {
                assert!(c.spread.0 < g.spread.0, "{} is more exact than {}", g.id, c.id);
                assert!(c.price > g.price, "{} is dearer than {}", g.id, c.id);
            }
            for d in of(Maker::Dray).filter(|d| d.id != g.id) {
                assert!(d.price < g.price, "{} is cheaper than {}", g.id, d.id);
            }
            for v in of(Maker::Halloran).filter(|v| v.id != g.id) {
                assert!(v.weight_g < g.weight_g, "{} is lighter than {}", g.id, v.id);
                assert!(v.heat > g.heat, "{} runs hotter than {}", g.id, v.id);
            }
        }
    }
}

/// No gun beats another of its kind at everything, price included.
#[test]
fn no_gun_is_simply_better() {
    let cat = Catalogue::builtin();
    for a in &cat.guns {
        for b in cat.guns.iter().filter(|b| b.kind == a.kind && b.id != a.id) {
            let rate = |g: &GunSpec| g.damage * f64::from(g.pellets) * g.rpm;
            let better = [
                a.damage >= b.damage,
                rate(a) >= rate(b),
                a.kick <= b.kick,
                a.aim <= b.aim,
                a.spread.0 <= b.spread.0,
                a.noise <= b.noise,
                a.weight_g <= b.weight_g,
                a.length_mm <= b.length_mm,
                a.pierce >= b.pierce,
                a.far >= b.far,
                a.capacity >= b.capacity,
                a.heat <= b.heat,
                a.price <= b.price,
            ];
            assert!(better.contains(&false), "{} beats {} at everything", a.id, b.id);
        }
    }
}

/// Time to put down an unarmoured person with chest hits, close up.
#[test]
fn fights_last_a_sensible_time() {
    let cat = Catalogue::builtin();
    for g in cat.guns.iter().filter(|g| !matches!(g.kind, Kind::Launcher | Kind::Blade)) {
        let hits = (100.0 / (g.damage * f64::from(g.pellets))).ceil();
        let seconds = (hits - 1.0) * 60.0 / g.rpm;
        assert!(seconds <= 1.7, "{} needs {seconds:.2} s", g.id);
        assert!(hits >= 2.0 || g.rpm < 100.0 || g.capacity <= 2, "{} kills in one quick shot", g.id);
    }
}

#[test]
fn patchwork_guns_differ_and_even_out() {
    let cat = Catalogue::builtin();
    let gun = cat.gun("patch_halves").unwrap();
    let mut seen = HashSet::new();
    for seed in 0..50 {
        let s = fit(&cat, gun, &[], seed).unwrap();
        assert_eq!(s, fit(&cat, gun, &[], seed).unwrap());
        seen.insert(s.damage.to_bits());
        let q = [gun.damage / s.damage, s.kick / gun.kick, s.aim_s / gun.aim, s.spread / gun.spread.0];
        assert!((q.iter().sum::<f64>() - 4.0).abs() < 1e-9);
        assert!(q.iter().all(|q| (0.88..1.12).contains(q)), "{q:?}");
    }
    assert_eq!(seen.len(), 50);
    let plain = cat.gun("dray_no20").unwrap();
    assert_eq!(fit(&cat, plain, &[], 1), fit(&cat, plain, &[], 2));
}

#[test]
fn long_guns_swing_slower_and_do_not_fit_in_corridors() {
    let cat = Catalogue::builtin();
    let long = bare(&cat, cat.gun("volt_long44").unwrap());
    let short = bare(&cat, cat.gun("volt_spark").unwrap());
    assert!(long.swing() < short.swing() * 0.5);
    assert!(short.fits_in(0.9) && !long.fits_in(0.9));
}
