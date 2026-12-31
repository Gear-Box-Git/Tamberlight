use tl_gear::{armour::*, catalogue::*, gun::Gun, locker::*, stats::compare};

fn dray(weight: Weight, slot: PieceSlot) -> Piece {
    Piece::new(Maker::Dray, weight, slot)
}

fn suit(data: &ArmourData, weight: Weight) -> Worn {
    let mut worn = Worn::default();
    for slot in PieceSlot::ALL {
        change_into(&mut worn, data, dray(weight, slot)).unwrap();
    }
    worn
}

#[test]
fn changing_hands_back_everything_that_comes_off() {
    let data = Catalogue::builtin().armour;
    let mut worn = suit(&data, Weight::Heavy);
    let off = change_into(&mut worn, &data, dray(Weight::Light, PieceSlot::Chest)).unwrap();
    assert_eq!(off, [dray(Weight::Heavy, PieceSlot::Pack), dray(Weight::Heavy, PieceSlot::Chest)], "a light chest cannot hold a heavy pack");
    assert_eq!(worn.pieces.len(), 7);

    let mut worn = suit(&data, Weight::Medium);
    let off = change_out_of(&mut worn, PieceSlot::Chest);
    assert_eq!(off.len(), 2, "the pack hung from it");
    assert_eq!(change_out_of(&mut worn, PieceSlot::Chest), [], "already bare");
    assert_eq!(change_out_of(&mut worn, PieceSlot::Helmet).len(), 1);
    assert_eq!(change_out_of(&mut worn, PieceSlot::Pressure).len(), 4);
    assert_eq!(worn.pieces, [dray(Weight::Medium, PieceSlot::Skin)]);
}

#[test]
fn nothing_is_lost_and_every_outfit_is_allowed_whatever_the_order() {
    let data = Catalogue::builtin().armour;
    let weights = [Weight::Light, Weight::Medium, Weight::Heavy];
    let mut n = 7u64;
    let mut roll = |most: u64| {
        n = n.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        ((n >> 33) % most) as usize
    };
    let (mut worn, mut given, mut back) = (Worn::default(), 0, 0);
    for _ in 0..3000 {
        let slot = PieceSlot::ALL[roll(8)];
        if roll(3) == 0 {
            back += change_out_of(&mut worn, slot).len();
        } else if let Ok(off) = change_into(&mut worn, &data, dray(weights[roll(3)], slot)) {
            given += 1;
            back += off.len();
        }
        assert_eq!(given, back + worn.pieces.len());
        // Every outfit can be put together again one piece at a time, so it breaks no rule.
        let mut again = Worn::default();
        for p in worn.pieces.clone() {
            again.put_on(&data, p).unwrap();
        }
        assert_eq!(again.pieces, worn.pieces);
    }
}

#[test]
fn a_refused_change_leaves_the_outfit_alone() {
    let data = Catalogue::builtin().armour;
    let mut worn = suit(&data, Weight::Light);
    let was = worn.clone();
    assert_eq!(change_into(&mut worn, &data, dray(Weight::Heavy, PieceSlot::Pack)), Err(WearError::ChestTooLight));
    let unknown = Piece::new(Maker::Kettle, Weight::Light, PieceSlot::Chest);
    assert_eq!(change_into(&mut worn, &data, unknown), Err(WearError::UnknownPiece));
    assert_eq!(worn, was);
}

#[test]
fn a_powered_suit_leaves_the_locker_charged() {
    let data = Catalogue::builtin().armour;
    let mut worn = Worn::default();
    for slot in PieceSlot::ALL {
        let weight = if slot > PieceSlot::Pressure { Weight::Powered } else { Weight::Light };
        change_into(&mut worn, &data, Piece::new(Maker::Ostrell, weight, slot)).unwrap();
    }
    assert!(worn.can_walk());
}

#[test]
fn the_locker_lines_say_what_changes_and_whether_it_is_good() {
    let data = Catalogue::builtin().armour;
    let mut worn = suit(&data, Weight::Light);
    let before = worn.totals(&data, 5.0);
    assert!(compare_suits(&before, &before).iter().all(|b| b.better.is_none()));
    let old = worn.get(PieceSlot::Chest).map(|p| data.numbers(p).unwrap()).unwrap();
    change_into(&mut worn, &data, dray(Weight::Heavy, PieceSlot::Chest)).unwrap();
    let after = worn.totals(&data, 5.0);
    let new = data.numbers(worn.get(PieceSlot::Chest).unwrap()).unwrap();
    let lines = compare_suits(&before, &after);
    let line = |name| lines.iter().find(|b| b.name == name).unwrap();
    assert_eq!(line("Weight").better, Some(false));
    assert_eq!(line("Stops bullets").better, Some(true));
    assert_eq!(line("Running speed").better, Some(false));
    assert_eq!(line("Climbing").better, None);
    let turn = line("Turning in flight");
    assert_eq!(turn.better, Some(false));
    assert!((turn.after - turn.before - (new.turn - old.turn)).abs() < 1e-9, "the piece's own number is the change");
}

/// GUN-017: the preview is the gun you get, for every part on every gun, on top of other parts.
#[test]
fn the_workbench_preview_is_the_gun_you_get() {
    let cat = Catalogue::builtin();
    let mut fitted = 0;
    for spec in &cat.guns {
        let mut gun = Gun::new(spec, 99);
        for part in &cat.parts {
            let before = gun.stats(&cat).unwrap();
            let had = gun.parts.len();
            let Ok(shown) = gun.preview_part(&cat, &part.id) else {
                assert!(gun.clone().fit_part(&cat, &part.id).is_err());
                continue;
            };
            let old = gun.fit_part(&cat, &part.id).unwrap();
            assert_eq!(gun.parts.len(), had + usize::from(old.is_none()));
            assert_eq!(shown, compare(&before, &gun.stats(&cat).unwrap()));
            fitted += 1;
        }
        let bare = Gun::new(spec, 99).stats(&cat).unwrap();
        for slot in spec.slots.iter() {
            gun.remove_part(&cat, *slot);
        }
        assert!(gun.parts.is_empty());
        assert_eq!(gun.stats(&cat).unwrap(), bare);
    }
    assert!(fitted > 200, "{fitted}");
}

#[test]
fn every_piece_is_found_again_by_its_id() {
    for maker in Maker::ALL {
        for weight in [Weight::Light, Weight::Medium, Weight::Heavy, Weight::Powered] {
            for slot in PieceSlot::ALL {
                let piece = Piece::new(maker, weight, slot);
                assert_eq!(Piece::from_id(&piece.id()), Some(piece));
            }
        }
    }
    assert_eq!(dray(Weight::Light, PieceSlot::Chest).id(), "dray_light_chest");
    for bad in ["", "dray", "dray_light", "dray_light_hat", "dray_light_chest_2", "Dray_light_chest"] {
        assert_eq!(Piece::from_id(bad), None, "{bad}");
    }
}
