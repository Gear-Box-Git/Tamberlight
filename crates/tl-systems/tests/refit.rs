//! Parts pulled out, carried, swapped, bought and sold.

use glam::DVec3;
use tl_core::EntityId;
use tl_systems::{crew, dock, guns::Catalogue, order, spec::FitError, step, Consumer, Event, Grade, Job, Maker, No, Order, Outside, Part, PartKind, Refit, Role, Status, Systems, SystemsSpec};

const ANN: EntityId = EntityId(1);
const BOB: EntityId = EntityId(2);

fn run(s: &mut Systems, spec: &SystemsSpec, seconds: f64) -> Vec<Event> {
    let mut events = Vec::new();
    for _ in 0..(seconds * 30.0) as usize {
        step(s, spec, &Outside::default(), 1.0 / 30.0, &mut events);
    }
    events
}

fn ship(name: &str) -> (Systems, SystemsSpec) {
    let spec = SystemsSpec::named(name).unwrap();
    (Systems::new(&spec, 7), spec)
}

/// Does a job from start to end, standing in the right room.
fn work(s: &mut Systems, spec: &SystemsSpec, who: EntityId, job: Job) -> Result<(), No> {
    s.board(who, job.room(spec).unwrap());
    s.moved(who, job.room(spec).unwrap());
    order(s, spec, who, Order::Start(job))?;
    run(s, spec, job.seconds() + 0.2);
    Ok(())
}

/// Every unit there is, wherever it is: none may be lost or copied.
fn count(s: &Systems, kind: PartKind) -> usize {
    usize::from(!s.part(kind).out) + s.loose.iter().filter(|u| u.kind == kind).count()
}

#[test]
fn sys_001_every_part_of_every_ship_is_opened_pulled_and_put_back() {
    for spec in SystemsSpec::builtin() {
        let mut s = Systems::new(&spec, 3);
        for k in PartKind::ALL {
            let say = format!("{} {k:?}", spec.name);
            assert_eq!(work(&mut s, &spec, ANN, Job::PullPart(k)), Err(No::Shut), "{say}");
            work(&mut s, &spec, ANN, Job::OpenBay(k)).expect(&say);
            let heavy = s.part(k).part.size > 2;
            if heavy {
                assert_eq!(work(&mut s, &spec, ANN, Job::PullPart(k)), Err(No::NeedsDock), "{say}");
            }
            s.docked = heavy;
            work(&mut s, &spec, ANN, Job::PullPart(k)).expect(&say);
            assert!(s.part(k).out && s.part(k).working() == 0.0, "{say}");
            assert_eq!(s.carried_by(ANN).is_some(), !heavy, "{say}");
            assert_eq!(count(&s, k), 1, "{say}");
            work(&mut s, &spec, ANN, Job::FitPart(k)).expect(&say);
            assert!(!s.part(k).out && s.part(k).health == 1.0 && s.loose.is_empty(), "{say}");
            work(&mut s, &spec, ANN, Job::ShutBay(k)).expect(&say);
            s.docked = false;
        }
        assert_eq!(s.status(&spec), Status::Working, "{}", spec.name);
    }
}

#[test]
fn a_ship_does_without_what_was_pulled() {
    let (mut s, spec) = ship("tern");
    let out = |k| {
        let mut t = s.clone();
        work(&mut t, &spec, ANN, Job::OpenBay(k)).unwrap();
        work(&mut t, &spec, ANN, Job::PullPart(k)).unwrap();
        run(&mut t, &spec, 20.0);
        t
    };
    let none = out(PartKind::Reactor);
    assert_eq!((none.supply(&spec), none.status(&spec)), (0.0, Status::Disabled));
    assert_eq!(out(PartKind::Engines).status(&spec), Status::Disabled);
    let dry = out(PartKind::Tanks);
    assert_eq!((dry.status(&spec), dry.condition(&spec).fuel_leak), (Status::Disabled, 0.0), "the valves shut");
    assert!(out(PartKind::Shield).shield.sides.iter().all(|x| *x < 1.0));
    assert!(!out(PartKind::LongDrive).condition(&spec).drive_ready);
    assert_eq!(out(PartKind::AirPlant).effect(&spec, Consumer::Air), 0.0);
    s.board(BOB, 0);
    assert_eq!(s.status(&spec), Status::Working);
}

#[test]
fn what_broke_after_a_patch_is_cured_by_a_spare() {
    let (mut s, mut spec) = ship("tern");
    let k = PartKind::Cooler;
    let part = Part { maker: Maker::Reefwright, grade: Grade::B, size: 2 };
    s.refit(&mut spec, Refit::Part { kind: k, part, fit: false }, DVec3::new(1.0, -2.04, 4.0)).unwrap();
    (s.part_mut(k).health, s.part_mut(k).spent) = (0.0, true);
    s.board(ANN, spec.bay(k).room);
    let mut done = Vec::new();
    while let Some(f) = crew::fix_here(&s, &spec, spec.bay(k).room).first().copied() {
        if f.job == Job::PullPart(k) {
            work(&mut s, &spec, ANN, f.job).unwrap();
            // The dead one has to leave their hands first. A hatch can be opened with an elbow.
            assert_eq!(order(&mut s, &spec, ANN, Order::Start(Job::SwapFuse(k))), Err(No::NothingToDo));
            work(&mut s, &spec, ANN, Job::OpenBay(PartKind::Shield)).unwrap();
            assert_eq!(order(&mut s, &spec, ANN, Order::Start(Job::PullPart(PartKind::Shield))), Err(No::HandsFull));
            order(&mut s, &spec, ANN, Order::PutDown(DVec3::ZERO)).unwrap();
        } else {
            work(&mut s, &spec, ANN, f.job).unwrap();
        }
        done.push(f.job);
        assert!(done.len() < 10, "{done:?}");
    }
    assert!(done.contains(&Job::FitPart(k)), "{done:?}");
    let now = s.part(k);
    assert_eq!((now.part, now.health, now.spent), (part, 1.0, false));
    assert_eq!(count(&s, k), 2, "the dead one is still aboard");
}

#[test]
fn sys_002_a_bay_takes_nothing_bigger_than_itself() {
    for mut spec in SystemsSpec::builtin() {
        let mut s = Systems::new(&spec, 1);
        s.docked = true;
        for k in PartKind::ALL {
            let limit = spec.bay(k).size;
            for size in 0..=5 {
                let what = Refit::Part { kind: k, part: Part { maker: Maker::Dray, grade: Grade::C, size }, fit: true };
                let mut t = s.clone();
                let got = t.refit(&mut spec, what, DVec3::ZERO);
                if size > limit {
                    assert!(matches!(got, Err(FitError::TooBig { .. })), "{} {k:?} {size}", spec.name);
                    assert_eq!(t, s);
                } else {
                    got.unwrap();
                    assert_eq!(t.part(k).part.size, size);
                }
            }
        }
    }
    // Nor by hand, should one ever get aboard.
    let (mut s, spec) = ship("wren");
    let k = PartKind::Cooler;
    work(&mut s, &spec, ANN, Job::OpenBay(k)).unwrap();
    work(&mut s, &spec, ANN, Job::PullPart(k)).unwrap();
    s.loose[0].state.part.size = spec.bay(k).size + 1;
    assert_eq!(order(&mut s, &spec, ANN, Order::Start(Job::FitPart(k))), Err(No::TooBig));
}

#[test]
fn hands_hold_one_thing_and_let_go_when_they_must() {
    let (mut s, spec) = ship("tern");
    for k in [PartKind::Cooler, PartKind::Shield] {
        work(&mut s, &spec, ANN, Job::OpenBay(k)).unwrap();
    }
    work(&mut s, &spec, ANN, Job::PullPart(PartKind::Cooler)).unwrap();
    assert_eq!(work(&mut s, &spec, ANN, Job::PullPart(PartKind::Shield)), Err(No::HandsFull));
    let id = s.carried_by(ANN).unwrap().id;
    s.board(BOB, 0);
    assert_eq!(order(&mut s, &spec, BOB, Order::Take(id)), Err(No::Taken));
    // Another's hands are not at hand for the bay.
    assert_eq!(order(&mut s, &spec, BOB, Order::Start(Job::FitPart(PartKind::Cooler))), Err(No::NoSupplies));
    s.person_mut(ANN).unwrap().able = false;
    run(&mut s, &spec, 0.1);
    assert!(s.carried_by(ANN).is_none());
    order(&mut s, &spec, BOB, Order::Take(id)).unwrap();
    s.leave(BOB);
    assert_eq!((count(&s, PartKind::Cooler), s.unit(id).unwrap().held), (1, None));
    // However far off they ask for, it stays beside them and in the room.
    s.board(BOB, 0);
    order(&mut s, &spec, BOB, Order::Take(id)).unwrap();
    for far in [DVec3::splat(1.0e9), DVec3::splat(f64::NAN), DVec3::NEG_X * 50.0] {
        order(&mut s, &spec, BOB, Order::PutDown(far)).unwrap();
        let (at, r) = (s.unit(id).unwrap().at, &spec.rooms[0]);
        assert!(((at - r.at).with_y(0.0).abs() - r.half).max_element() <= 0.0, "{at}");
        order(&mut s, &spec, BOB, Order::Take(id)).unwrap();
    }
}

#[test]
fn nobody_makes_money_by_taking_a_ship_apart() {
    let (mut s, mut spec) = ship("tern");
    s.docked = true;
    let (mut spent, mut sold) = (0, 0);
    for k in PartKind::ALL {
        work(&mut s, &spec, ANN, Job::OpenBay(k)).unwrap();
        work(&mut s, &spec, ANN, Job::PullPart(k)).unwrap();
        let id = s.carried_by(ANN).unwrap().id;
        assert!(s.refit_price(&spec, Refit::Sell { unit: id }).is_err(), "it is in their hands");
        s.let_go(ANN);
        // The last of what she cannot fly without is not taken.
        if matches!(k, PartKind::Reactor | PartKind::Engines | PartKind::Tanks) {
            assert!(s.refit_price(&spec, Refit::Sell { unit: id }).is_err(), "{k:?}");
            continue;
        }
        assert_eq!(s.refit_price(&spec, Refit::Sell { unit: id }), Ok(0));
        s.refit(&mut spec, Refit::Sell { unit: id }, DVec3::ZERO).unwrap();
        sold += spec.bay(k).fitted.price();
    }
    // A dock puts new ones in, for the full price.
    assert!(sold > 0 && dock::quote(&s, &spec).price >= sold);
    assert!(dock::repair(&mut s, &spec));
    assert_eq!(s.status(&spec), Status::Working);
    // Bought and sold again is a loss, for parts and guns.
    let part = Part { maker: Maker::Calloway, grade: Grade::A, size: 2 };
    for what in [Refit::Part { kind: PartKind::Shield, part, fit: false }, Refit::Gun { mount: 1, gun: Some((6, 3)) }] {
        spent += s.refit_price(&spec, what).unwrap();
        s.refit(&mut spec, what, DVec3::ZERO).unwrap();
    }
    assert!(spent > 0);
    let back = s.loose.iter().map(|u| u.id).collect::<Vec<_>>().into_iter().map(|unit| Refit::Sell { unit }).chain([Refit::Gun { mount: 1, gun: None }]);
    let got: i64 = back.map(|b| -s.refit_price(&spec, b).unwrap()).sum();
    assert!(got > 0 && got < spent * 7 / 10, "{got} of {spent}");
}

#[test]
fn a_dock_keeps_what_the_owner_chose() {
    let (mut s, mut spec) = ship("tern");
    let part = Part { maker: Maker::Halloran, grade: Grade::A, size: 2 };
    let before = s.output(&spec, PartKind::Engines);
    s.refit(&mut spec, Refit::Part { kind: PartKind::Engines, part, fit: true }, DVec3::ZERO).unwrap();
    assert!(s.output(&spec, PartKind::Engines) > before * 1.2);
    assert_eq!(s.loose.len(), 1, "the old one is left aboard");
    let gun = Catalogue::builtin().guns.iter().position(|g| g.name == "Gravel").unwrap() as u8;
    s.refit(&mut spec, Refit::Gun { mount: 1, gun: Some((gun, 3)) }, DVec3::ZERO).unwrap();
    assert!(spec.check(Catalogue::builtin()).is_ok());
    assert!(matches!(s.refit_price(&spec, Refit::Gun { mount: 1, gun: Some((gun, 4)) }), Err(FitError::TooBig { .. })));
    (s.part_mut(PartKind::Engines).health, s.part_mut(PartKind::Engines).patched) = (0.3, true);
    dock::repair(&mut s, &spec);
    let p = s.part(PartKind::Engines);
    assert_eq!((p.part, p.health, p.patched, p.paid), (part, 1.0, false, part.price()));
    assert_eq!((s.loose.len(), s.mounts[1].gun.as_ref().unwrap().model.as_str()), (1, "Gravel"));
}

#[test]
fn weight_follows_the_parts() {
    let (mut s, mut spec) = ship("tern");
    assert_eq!(s.extra_mass(&spec), 0.0);
    let part = Part { maker: Maker::Harrow, grade: Grade::C, size: 2 };
    s.refit(&mut spec, Refit::Part { kind: PartKind::Engines, part, fit: false }, DVec3::ZERO).unwrap();
    assert!((s.extra_mass(&spec) - 270.0 * 1.45).abs() < 1e-9);
}

#[test]
fn saves_from_before_parts_came_out_still_open() {
    let (s, _) = ship("tern");
    let mut old = serde_json::to_value(&s).unwrap();
    for gone in ["loose", "mounts", "docked"] {
        old.as_object_mut().unwrap().remove(gone);
    }
    for p in old["parts"].as_array_mut().unwrap() {
        for gone in ["open", "out", "paid"] {
            p.as_object_mut().unwrap().remove(gone);
        }
    }
    let read: Systems = serde_json::from_value(old).unwrap();
    assert_eq!(read.parts, s.parts);
    assert!(read.mounts.is_empty() && read.loose.is_empty());
}

#[test]
fn an_engineer_at_the_panel_still_swaps_fuses_and_the_hatch_opens() {
    let (mut s, spec) = ship("tern");
    let seat = spec.seats.iter().position(|x| x.role == Role::Engineer).unwrap();
    s.board(ANN, spec.seats[seat].room);
    order(&mut s, &spec, ANN, Order::Sit(seat)).unwrap();
    s.part_mut(PartKind::Shield).fuses = 0b0111_1111;
    order(&mut s, &spec, ANN, Order::Start(Job::SwapFuse(PartKind::Shield))).unwrap();
    assert!(s.part(PartKind::Shield).open);
    run(&mut s, &spec, 4.0);
    assert_eq!(s.part(PartKind::Shield).fuses, 0xFF);
}

#[test]
fn what_lies_by_a_bay_goes_in_only_with_free_hands_or_a_crane() {
    let spec = SystemsSpec::builtin().into_iter().find(|s| s.bays.iter().all(|b| b.size == 4)).expect("a big ship");
    let mut spec = spec;
    let mut s = Systems::new(&spec, 3);
    let k = PartKind::Cooler;
    let light = Part { maker: Maker::Dray, grade: Grade::C, size: 2 };
    s.docked = true;
    // Bought from the far end of her, the heavy one that comes out still stands by its bay.
    s.refit(&mut spec, Refit::Part { kind: k, part: light, fit: true }, DVec3::splat(500.0)).unwrap();
    let (heavy, bay) = (s.loose[0], spec.bay(k));
    assert!(heavy.state.part.size == 4 && (heavy.at - bay.at).with_y(0.0).length() < 3.0, "{} for {}", heavy.at, bay.at);
    s.docked = false;
    work(&mut s, &spec, ANN, Job::OpenBay(k)).unwrap();
    work(&mut s, &spec, ANN, Job::PullPart(k)).unwrap();
    // Somebody else with nothing in their hands cannot lift the heavy one in, though Ann could fit hers.
    s.board(BOB, bay.room);
    assert_eq!(order(&mut s, &spec, BOB, Order::Start(Job::FitPart(k))), Err(No::NeedsDock));
    // Down on the deck beside it, hers is the one that goes in.
    order(&mut s, &spec, ANN, Order::PutDown(DVec3::NAN)).unwrap();
    s.loose.iter_mut().for_each(|u| u.at = heavy.at);
    work(&mut s, &spec, BOB, Job::FitPart(k)).unwrap();
    assert_eq!((s.part(k).part, s.loose.len()), (light, 1));
    // With another part in their hands nobody works the crane.
    s.docked = true;
    work(&mut s, &spec, ANN, Job::PullPart(k)).unwrap();
    s.let_go(ANN);
    let other = PartKind::Tanks;
    s.refit(&mut spec, Refit::Part { kind: other, part: light, fit: false }, DVec3::ZERO).unwrap();
    let id = s.loose.iter().find(|u| u.kind == other).unwrap().id;
    order(&mut s, &spec, BOB, Order::Take(id)).unwrap();
    assert_eq!(order(&mut s, &spec, BOB, Order::Start(Job::FitPart(k))), Err(No::HandsFull));
}

#[test]
fn an_engineer_gets_up_to_pull_a_part() {
    let (mut s, spec) = ship("tern");
    let seat = spec.seats.iter().position(|x| x.role == Role::Engineer).unwrap();
    s.board(ANN, spec.seats[seat].room);
    order(&mut s, &spec, ANN, Order::Sit(seat)).unwrap();
    s.part_mut(PartKind::Cooler).open = true;
    assert_eq!(order(&mut s, &spec, ANN, Order::Start(Job::PullPart(PartKind::Cooler))), Err(No::SittingDown));
}
