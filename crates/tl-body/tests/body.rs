use tl_body::{Body, BodySpec, Cause, Grade, Hurt, Life, Step, LIMBS};
use tl_core::person::Limb;

fn spec() -> BodySpec {
    BodySpec::standard()
}

fn hurt(limb: Limb, harm: f64) -> Body {
    let mut b = Body::default();
    b.harm_by(&spec(), limb, harm, 0.0, Cause::Fall);
    b
}

/// CHR-009: every part at every step does something, and a worse step is never better.
#[test]
fn every_part_and_step_has_a_symptom() {
    let s = spec();
    for limb in LIMBS {
        let mut last = Body::default().symptoms(&s);
        for (harm, step) in [(20.0, Step::Hurt), (50.0, Step::Bad), (85.0, Step::Useless)] {
            let b = hurt(limb, harm);
            assert_eq!(b.step_of(&s, limb), step);
            assert!(b.is_up());
            let now = b.symptoms(&s);
            assert_ne!(now, last, "{limb:?} {step:?} changes nothing");
            assert!(now.speed <= last.speed && now.shake >= last.shake && now.slow_hands >= last.slow_hands);
            assert!(now.blur >= last.blur && now.breath >= last.breath);
            assert!(now.can_run <= last.can_run && now.can_climb <= last.can_climb);
            assert!(now.two_hands <= last.two_hands && now.can_hold <= last.can_hold);
            last = now;
        }
    }
}

#[test]
fn a_useless_arm_leaves_a_pistol_and_two_leave_nothing() {
    let s = spec();
    let mut b = hurt(Limb::LeftArm, 90.0);
    let one = b.symptoms(&s);
    assert!(!one.two_hands && one.can_hold);
    b.harm_by(&s, Limb::RightArm, 90.0, 0.0, Cause::Fall);
    assert!(!b.symptoms(&s).can_hold);
}

#[test]
fn someone_down_dies_alone_but_lasts_longer_pressing_the_wound() {
    let s = spec();
    let lasts = |press: bool| {
        let mut b = Body::default();
        assert_eq!(b.harm_by(&s, Limb::Chest, 110.0, 0.0, Cause::Shot), Hurt::WentDown);
        b.pressing = press;
        let mut t = 0.0;
        while !b.is_dead() {
            b.step(&s, 0.1);
            t += 0.1;
            assert!(t < 2000.0);
        }
        t
    };
    let (alone, pressed) = (lasts(false), lasts(true));
    assert!((30.0..=181.0).contains(&alone), "{alone}");
    assert!(pressed > alone * 2.0, "{pressed} after {alone}");
}

#[test]
fn help_is_dressing_every_wound_and_then_getting_them_up() {
    let s = spec();
    let mut b = Body::default();
    b.harm_by(&s, Limb::LeftLeg, 30.0, 0.0, Cause::Shot);
    b.harm_by(&s, Limb::Chest, 105.0, 0.0, Cause::Shot);
    assert!(!b.revive(&s), "still bleeding");
    while let Some(w) = b.worst_wound() {
        assert!(b.dress(w));
    }
    assert!(!b.dress(Limb::Chest), "nothing left to dress");
    assert!(b.revive(&s) && b.is_up());
    assert!(b.step(&s, 1.0).is_none(), "stays up");
    assert!(!b.revive(&s), "already up");
}

#[test]
fn shots_at_someone_down_finish_them_and_a_big_enough_one_kills_outright() {
    let s = spec();
    let mut b = Body::default();
    b.harm_by(&s, Limb::Chest, 110.0, 0.0, Cause::Shot);
    assert_eq!(b.harm_by(&s, Limb::Chest, 90.0, 0.0, Cause::Shot), Hurt::Died);
    assert_eq!(Body::default().harm_by(&s, Limb::Head, 195.0, 0.0, Cause::Shot), Hurt::Died);
    // Limbs alone never kill outright.
    assert_eq!(Body::default().harm_by(&s, Limb::LeftLeg, 120.0, 0.0, Cause::Fall), Hurt::Harmed);
}

#[test]
fn small_wounds_bleed_slowly_enough_to_be_noticed_and_dressed() {
    let s = spec();
    let mut b = Body::default();
    b.harm_by(&s, Limb::LeftArm, 22.0, 0.0, Cause::Shot);
    let mut t = 0.0;
    while b.is_up() {
        b.step(&s, 0.1);
        t += 0.1;
    }
    assert!((60.0..600.0).contains(&t), "went down after {t} s");
}

#[test]
fn falls_hurt_legs_and_steps_and_jumps_do_not() {
    let s = spec();
    let mut b = Body::default();
    assert!(b.land(&s, 6.0).is_none());
    // Twelve metres at 1 g.
    assert!(b.land(&s, 15.3).is_some());
    assert!(b.step_of(&s, Limb::LeftLeg) == Step::Useless && b.is_up());
}

#[test]
fn a_knock_out_wears_off_and_counts_as_alive() {
    let s = spec();
    let mut b = Body::default();
    b.knock_out(3.0);
    assert!(!b.is_dead() && !b.is_up() && b.symptoms(&s).speed == 0.0);
    let woke = (0..40).filter_map(|_| b.step(&s, 0.1)).collect::<Vec<_>>();
    assert_eq!(woke, [Hurt::Woke]);
    assert!(b.is_up());
}

/// CHR-010: better beds mend more, faster.
#[test]
fn beds_heal_by_grade_and_field_care_only_so_far() {
    let s = spec();
    let mut left = Vec::new();
    for grade in [Grade::Cot, Grade::SickBay, Grade::Hospital] {
        let mut b = hurt(Limb::LeftLeg, 90.0);
        for _ in 0..600 {
            b.rest(&s, grade, 0.5);
        }
        left.push(b.harm(Limb::LeftLeg));
        assert!(Body::wake(&s, grade).is_up());
    }
    assert_eq!(left, [30.0, 10.0, 0.0]);
    let mut b = hurt(Limb::Chest, 90.0);
    b.mend(Limb::Chest, 1000.0, s.field_limit);
    assert_eq!(b.harm(Limb::Chest), s.field_limit);
}

#[test]
fn hot_rounds_keep_burning_after_the_hit() {
    let s = spec();
    let mut b = Body::default();
    b.harm_by(&s, Limb::Chest, 20.0, 16.0, Cause::Shot);
    for _ in 0..30 {
        b.step(&s, 0.1);
    }
    assert!((b.harm(Limb::Chest) - 36.0).abs() < 1e-6);
}

#[test]
fn whatever_happens_the_numbers_stay_sane() {
    let s = spec();
    let mut seed = 7u64;
    let mut roll = || {
        seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        (seed >> 33) as f64 / (1u64 << 31) as f64
    };
    for _ in 0..300 {
        let mut b = Body::default();
        for _ in 0..60 {
            let limb = LIMBS[(roll() * 6.0) as usize % 6];
            match (roll() * 6.0) as u32 {
                0 | 1 => { b.harm_by(&s, limb, roll() * 60.0, roll() * 5.0, Cause::Shot); }
                2 => { b.dress(limb); }
                3 => { b.revive(&s); }
                4 => b.rest(&s, Grade::SickBay, roll()),
                _ => { b.step(&s, roll() * 5.0); }
            }
            assert!((0.0..=1.0).contains(&b.blood) && b.bleed_rate() >= 0.0);
            assert!(b.health().iter().all(|h| (0.0..=1.0).contains(h)));
            if let Life::Down { left } = b.life {
                assert!(left > 0.0 && left <= s.down);
            }
            let y = b.symptoms(&s);
            assert!((0.0..=1.0).contains(&y.speed) && (0.0..=1.0).contains(&y.blur));
        }
    }
}
