use tl_body::{Grade, Needs, NeedsSpec, Surroundings};

const DT: f64 = 1.0 / 30.0;

fn at(felt: f64) -> Surroundings {
    Surroundings { felt: Some(felt), dose: 0.0 }
}

/// Minutes until somebody in a suit for this range starts to be harmed.
fn minutes(felt: f64, suit: (f64, f64)) -> f64 {
    let (spec, mut n) = (NeedsSpec::standard(), Needs::default());
    let mut t = 0.0;
    while n.step(&spec, at(felt), suit, 1.0) == 0.0 && t < 36_000.0 {
        t += 1.0;
    }
    t / 60.0
}

#[test]
fn the_wrong_suit_gives_minutes_and_the_right_one_all_day() {
    // Sill at night: bare, the first suit with what goes under it, and one for the ice.
    let (bare, first) = (minutes(-83.0, (-5.0, 40.0)), minutes(-83.0, (-55.0, 80.0)));
    assert!((2.0..6.0).contains(&bare), "{bare}");
    assert!((6.0..15.0).contains(&first), "{first}");
    assert_eq!(minutes(-83.0, (-85.0, 60.0)), 600.0);
    // Vantry's street at midday in shirtsleeves, and in the first suit.
    let street = minutes(65.0, (-5.0, 40.0));
    assert!((5.0..15.0).contains(&street), "{street}");
    assert_eq!(minutes(65.0, (-55.0, 80.0)), 600.0);
}

#[test]
fn coming_indoors_puts_it_right_before_it_is_felt_again() {
    let (spec, mut n) = (NeedsSpec::standard(), Needs::default());
    while n.core > -0.9 {
        n.step(&spec, at(-83.0), (-5.0, 40.0), 1.0);
    }
    assert!(n.feels(&spec) > 0.7);
    for _ in 0..100 {
        n.step(&spec, at(21.0), (-5.0, 40.0), 1.0);
    }
    assert_eq!((n.core, n.feels(&spec)), (0.0, 0.0));
}

#[test]
fn one_meal_lasts_an_evening_and_hunger_never_harms() {
    let (spec, mut n) = (NeedsSpec::standard(), Needs::default());
    let mut low = None;
    for s in 0..8 * 3600 {
        assert_eq!(n.step(&spec, at(21.0), (-5.0, 40.0), 1.0), 0.0);
        if n.food.min(n.water) < spec.low {
            low.get_or_insert(s as f64 / 3600.0);
        }
    }
    assert!((3.0..5.0).contains(&low.unwrap()), "{low:?} hours");
    assert_eq!((n.food, n.water), (0.0, 0.0));
    n.eat(&spec);
    assert_eq!((n.food, n.water, n.fed), (1.0, 1.0, spec.meal_s));
}

/// Seconds somebody runs before they are out of breath.
fn runs(mut n: Needs, load: f64) -> f64 {
    let spec = NeedsSpec::standard();
    let mut t = 0.0;
    while !n.winded {
        n.breathe(&spec, true, load, DT);
        t += DT;
    }
    t
}

#[test]
fn a_heavy_load_tires_sooner_and_jumps_lower_and_a_hot_meal_helps() {
    let spec = NeedsSpec::standard();
    let n = Needs::default();
    let (light, full, over) = (runs(n, 0.3), runs(n, 1.0), runs(n, 1.5));
    assert!(light > 1.8 * full && full > 1.5 * over, "{light} {full} {over}");
    assert!(spec.spring(0.3) > 0.97 && spec.spring(1.0) < 0.85 && spec.spring(1.5) < spec.spring(1.0) && spec.spring(9.0) == 0.5);
    let fed = runs(Needs { fed: 999.0, ..n }, 0.3);
    assert!((1.1..1.25).contains(&(fed / light)), "{}", fed / light);
    assert!(runs(Needs { food: 0.0, ..n }, 0.3) < 0.7 * light);
    assert!(runs(Needs { core: 1.0, ..n }, 0.3) < 0.6 * light);
}

#[test]
fn a_pilot_blacks_out_sooner_by_what_the_armour_costs() {
    let spec = NeedsSpec::standard();
    // The hardest turn that somebody can hold for a minute.
    let most = |turn: f64| (0..200).map(|i| f64::from(i) * 0.1).take_while(|g| {
        let mut n = Needs::default();
        (0..1800).all(|_| !n.strain(&spec, *g, spec.turning + turn, DT))
    }).last().unwrap();
    assert!((most(0.0) - 9.0).abs() < 0.16, "{}", most(0.0));
    assert!((most(0.0) - most(-1.5) - 1.5).abs() < 0.16, "{}", most(-1.5));
    // A hard landing is a knock and not a turn.
    assert!(!Needs::default().strain(&spec, 500.0, 9.0, DT));
}

#[test]
fn a_dose_builds_slowly_and_a_bed_washes_it_out() {
    let (spec, mut n) = (NeedsSpec::standard(), Needs::default());
    let out = Surroundings { felt: None, dose: 1.0 / (spec.dose_belt * 3600.0) };
    let mut s = 0;
    while n.step(&spec, out, (-5.0, 40.0), 1.0) == 0.0 {
        s += 1;
    }
    assert!((15..25).contains(&(s / 60)), "{} minutes in the belt", s / 60);
    (0..30).for_each(|_| n.rest(&spec, Grade::Hospital, 1.0));
    assert!(n.dose < 0.01);
}
