use tl_gear::{catalogue::*, gun::*, range::*, stats::fit};

const DT: f64 = 1.0 / 30.0;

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
