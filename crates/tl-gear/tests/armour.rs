use tl_gear::{armour::*, catalogue::*, gun::Round, stats::fit};

fn suit(data: &ArmourData, maker: Maker, weight: Weight) -> Worn {
    let mut worn = Worn { cell: data.powered.cell, ..Worn::default() };
    for slot in PieceSlot::ALL {
        worn.put_on(data, Piece::new(maker, weight, slot)).unwrap();
    }
    worn
}

const MAKERS: [Maker; 5] = [Maker::Harrow, Maker::Ostrell, Maker::Reefwright, Maker::Calloway, Maker::Dray];
const WEIGHTS: [Weight; 3] = [Weight::Light, Weight::Medium, Weight::Heavy];
const CHEST: Spot = Spot { part: BodyPart::Chest, side: Side::Front, tip: false };

fn bullet(damage: f64, pierce: f64) -> Blow {
    Blow::shot(Energy::Bullet, Round::Standard, damage, pierce)
}

#[test]
fn five_makers_three_weights_eight_pieces() {
    let data = Catalogue::builtin().armour;
    for maker in MAKERS {
        for weight in WEIGHTS {
            let worn = suit(&data, maker, weight);
            assert_eq!(worn.pieces.len(), 8);
            assert!(worn.pieces.iter().all(|p| data.name(p).is_some() && data.numbers(p).unwrap().weight_g > 0.0));
        }
        let kg = |w| suit(&data, maker, w).totals(&data, 0.0).weight_kg;
        assert!(kg(Weight::Light) < kg(Weight::Medium) && kg(Weight::Medium) < kg(Weight::Heavy));
        assert!(kg(Weight::Heavy) < data.limit_kg, "{maker:?} heavy leaves nothing for a gun");
    }
}

#[test]
fn listed_protection_is_twenty_thirty_forty() {
    let data = Catalogue::builtin().armour;
    for (weight, share) in WEIGHTS.into_iter().zip([0.2, 0.3, 0.4]) {
        let mut worn = suit(&data, Maker::Ostrell, weight);
        let wound = worn.take(&data, CHEST, bullet(20.0, 0.0));
        assert!((wound.stopped - 20.0 * share).abs() < 1e-9, "{weight:?}: {wound:?}");
        assert!((suit(&data, Maker::Ostrell, weight).totals(&data, 0.0).gun - share).abs() < 1e-9);
    }
}

/// The numbers on the artifact's suit locker picture, which leaves out the skin suit.
#[test]
fn the_suit_locker_picture_adds_up() {
    let data = Catalogue::builtin().armour;
    let t = suit(&data, Maker::Harrow, Weight::Heavy).totals(&data, 0.0);
    assert!((t.weight_kg - 0.8 - 39.2).abs() < 1e-9, "{}", t.weight_kg);
    assert!((t.rock - 0.64).abs() < 0.005 && (t.gun - 0.22).abs() < 0.005);
    assert_eq!((t.hottest, t.coldest), (140.0, -40.0));
    assert!((t.slower - 0.24).abs() < 0.02, "{}", t.slower);
}

#[test]
fn every_mix_of_makers_can_be_worn() {
    let data = Catalogue::builtin().armour;
    for i in 0..MAKERS.len().pow(4) {
        let mut worn = Worn::default();
        for (n, slot) in PieceSlot::ALL.into_iter().enumerate() {
            let maker = MAKERS[(i / 5usize.pow(n as u32 % 4) + n) % 5];
            worn.put_on(&data, Piece::new(maker, Weight::Medium, slot)).unwrap();
        }
        let t = worn.totals(&data, 0.0);
        assert!(t.weight_kg.is_finite() && t.hottest > t.coldest);
    }
}

#[test]
fn dressing_rules() {
    let data = Catalogue::builtin().armour;
    let dray = |w, s| Piece::new(Maker::Dray, w, s);
    let mut worn = Worn::default();
    let bare = worn.put_on(&data, dray(Weight::Light, PieceSlot::Chest));
    assert_eq!(bare, Err(WearError::NeedsPressureSuit));
    worn.put_on(&data, dray(Weight::Light, PieceSlot::Pressure)).unwrap();
    worn.put_on(&data, dray(Weight::Light, PieceSlot::Chest)).unwrap();
    assert_eq!(worn.put_on(&data, dray(Weight::Heavy, PieceSlot::Pack)), Err(WearError::ChestTooLight));
    worn.put_on(&data, dray(Weight::Light, PieceSlot::Pack)).unwrap();
    assert_eq!(worn.take_off(PieceSlot::Pressure), Err(WearError::NeedsPressureSuit));
    let kettle = Piece::new(Maker::Kettle, Weight::Light, PieceSlot::Helmet);
    assert_eq!(worn.put_on(&data, kettle), Err(WearError::UnknownPiece));
    assert_eq!(worn.pieces.len(), 3, "a refusal changes nothing");
    let old = worn.put_on(&data, Piece::new(Maker::Harrow, Weight::Medium, PieceSlot::Chest)).unwrap();
    assert_eq!(old, Some(dray(Weight::Light, PieceSlot::Chest)), "the old piece comes back");
}

#[test]
fn round_types_against_each_weight() {
    let cat = Catalogue::builtin();
    let data = &cat.armour;
    for spec in cat.guns.iter().filter(|g| g.ammo.has_round_types()) {
        let stats = fit(&cat, spec, &[], 1).unwrap();
        let shot = |round, weight: Option<Weight>| {
            let mut worn = weight.map_or(Worn::default(), |w| suit(data, Maker::Ostrell, w));
            worn.take(data, CHEST, Blow::shot(Energy::Bullet, round, stats.damage, stats.pierce))
        };
        assert!(shot(Round::HardTip, Some(Weight::Light)).went_through, "{}", spec.id);
        assert!(shot(Round::HardTip, Some(Weight::Medium)).went_through, "{}", spec.id);
        assert!(shot(Round::HardTip, None).flesh < shot(Round::Standard, None).flesh, "{}", spec.id);
        // Worth loading against medium armour whenever ordinary rounds would be stopped.
        if !shot(Round::Standard, Some(Weight::Heavy)).went_through && spec.pierce < 45.0 {
            assert!(!shot(Round::Standard, Some(Weight::Medium)).went_through);
        }
        assert!(shot(Round::Hot, None).burn > 0.0);
    }
}

#[test]
fn heavier_armour_always_lets_less_through() {
    let data = Catalogue::builtin().armour;
    for maker in MAKERS {
        for pierce in [0.0, 30.0, 50.0, 80.0] {
            let mut last = 100.0;
            for weight in WEIGHTS {
                let flesh = suit(&data, maker, weight).take(&data, CHEST, bullet(20.0, pierce)).flesh;
                assert!(flesh < last, "{maker:?} {weight:?} at {pierce}");
                last = flesh;
            }
        }
    }
}

#[test]
fn plates_wear_only_where_hit() {
    let data = Catalogue::builtin().armour;
    let mut worn = suit(&data, Maker::Ostrell, Weight::Medium);
    let first = worn.take(&data, CHEST, bullet(31.0, 20.0));
    let mut last = first;
    let mut hits = 1;
    while !last.plate_spent {
        last = worn.take(&data, CHEST, bullet(31.0, 20.0));
        hits += 1;
    }
    assert!((8..40).contains(&hits), "{hits}");
    let chest = worn.get(PieceSlot::Chest).unwrap();
    assert_eq!(chest.sides, [0.0, 1.0, 1.0, 1.0]);
    assert!(worn.pieces.iter().filter(|p| p.slot != PieceSlot::Chest).all(|p| p.sides == [1.0; 4]));
    let bare = worn.take(&data, CHEST, bullet(31.0, 20.0));
    assert_eq!((bare.stopped, bare.flesh, bare.tear), (0.0, 31.0, true));
    assert!(!first.tear);
}

#[test]
fn reefwright_bands_crack_whole() {
    let data = Catalogue::builtin().armour;
    let mut worn = suit(&data, Maker::Reefwright, Weight::Heavy);
    for _ in 0..100 {
        worn.take(&data, CHEST, bullet(20.0, 0.0));
        let left = worn.get(PieceSlot::Chest).unwrap().sides[0];
        assert!(left == 0.0 || left >= 0.3);
    }
    assert_eq!(worn.get(PieceSlot::Chest).unwrap().sides[0], 0.0);
}

#[test]
fn makers_are_best_at_what_they_say() {
    let data = Catalogue::builtin().armour;
    let t = |m| suit(&data, m, Weight::Heavy).totals(&data, 0.0);
    for m in MAKERS {
        assert!(m == Maker::Ostrell || t(m).gun < t(Maker::Ostrell).gun, "Ostrell is best against guns");
        assert!(m == Maker::Harrow || (t(m).rock < t(Maker::Harrow).rock && t(m).hottest < t(Maker::Harrow).hottest));
        assert!(m == Maker::Ostrell || t(m).climb > t(Maker::Ostrell).climb, "Ostrell is poor for climbing");
        assert!(m == Maker::Reefwright || t(m).step_noise > t(Maker::Reefwright).step_noise, "Reefwright is quiet");
    }
}

#[test]
fn turning_tolerance_falls_by_the_shown_numbers() {
    let data = Catalogue::builtin().armour;
    for maker in MAKERS {
        for weight in WEIGHTS {
            let worn = suit(&data, maker, weight);
            let shown: f64 = worn.pieces.iter().map(|p| data.numbers(p).unwrap().turn).sum();
            assert!((worn.totals(&data, 0.0).turn - shown).abs() < 1e-9);
        }
        let t = |w| suit(&data, maker, w).totals(&data, 0.0).turn;
        assert!(t(Weight::Heavy) < t(Weight::Medium) && t(Weight::Medium) < t(Weight::Light));
    }
    assert!(suit(&data, Maker::Dray, Weight::Light).totals(&data, 0.0).turn > 0.0, "a flight suit helps");
}

#[test]
fn hottest_and_coldest_pieces_both_count() {
    let data = Catalogue::builtin().armour;
    let mut worn = suit(&data, Maker::Harrow, Weight::Medium);
    worn.put_on(&data, Piece::new(Maker::Calloway, Weight::Medium, PieceSlot::Helmet)).unwrap();
    let t = worn.totals(&data, 0.0);
    assert_eq!((t.hottest, t.coldest), (65.0, -40.0), "the helmet limits heat, the rest limits cold");
}

#[test]
fn powered_suit_needs_charge_and_all_its_pieces() {
    let data = Catalogue::builtin().armour;
    let mut worn = suit(&data, Maker::Ostrell, Weight::Powered);
    assert!(worn.can_walk());
    let t = worn.totals(&data, 10.0);
    assert!(t.gun > 0.54 && t.weight_kg > 90.0 && t.slower < 0.30, "{t:?}");
    worn.drain(&data, true, 1e6);
    assert!(!worn.can_walk());
    assert_eq!(worn.totals(&data, 0.0).slower, 1.0);
    let mut part = suit(&data, Maker::Ostrell, Weight::Powered);
    part.take_off(PieceSlot::Helmet).unwrap();
    assert!(!part.can_walk());
    assert_eq!(part.totals(&data, 0.0).slower, 0.9, "but it can be shuffled along in, back to the locker");
}

#[test]
fn over_the_limit_slows_more_and_more() {
    let data = Catalogue::builtin().armour;
    let worn = suit(&data, Maker::Dray, Weight::Light);
    let s = |kg| worn.totals(&data, kg).slower;
    assert!(s(0.0) < 0.05 && s(20.0) < 0.2 && s(60.0) > 0.7 && s(1000.0) <= 0.75);
}

#[test]
fn death_returns_everything_with_wear() {
    let data = Catalogue::builtin().armour;
    let mut worn = suit(&data, Maker::Dray, Weight::Medium);
    let before = worn.clone();
    worn.after_death();
    assert_eq!(worn.pieces.len(), before.pieces.len());
    assert!(worn.pieces.iter().all(|p| p.sides.iter().all(|s| (*s - 0.9).abs() < 1e-9)));
}
