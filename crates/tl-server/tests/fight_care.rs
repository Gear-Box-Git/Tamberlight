//! Looking after a gun, parts that do something, the cutter and charge from a ship.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{fight::*, msg::*, AccountId, EntityId, FrameId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_foot::{FootInput, FootState};
use tl_gear::catalogue::Catalogue;
use tl_jobs::Content;
use tl_ledger::{Entry, Holder, MemoryStorage, MINT};
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_sim::{scene, Own};

const ANN: AccountId = AccountId(2000);
const BOB: AccountId = AccountId(2001);
type G = Game<MemoryStorage>;

fn open(disk: &MemoryStorage) -> G {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut game = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_000_000).unwrap();
    game.start = Start::Flat;
    game.turn_on(Preview::Fight).unwrap();
    game
}
fn rest(g: &mut G, ticks: u32) {
    for _ in 0..ticks {
        g.step(|_, _| Control::None);
    }
}
fn ask(g: &mut G, who: AccountId, a: FightAction) -> Result<(), Refusal> {
    g.request(who, TxId(rand::random()), Action::Fight(a))
}
fn heard(g: &mut G, who: AccountId) -> Vec<FightEvent> {
    let mine = g.take_out().into_iter().filter(|(a, _)| *a == who);
    mine.filter_map(|(_, m)| if let ToClient::Event(GameEvent::Fight(e)) = m { Some(e) } else { None }).collect()
}
fn foot(g: &G, who: AccountId) -> FootState {
    match g.snapshot(who).unwrap().1 {
        Some(Own::Person { state, .. }) => *state,
        other => panic!("{other:?}"),
    }
}
fn id(g: &G, who: AccountId) -> EntityId {
    match g.snapshot(who).unwrap().1 {
        Some(Own::Person { id, .. }) => id,
        other => panic!("{other:?}"),
    }
}
/// On the floor of the first hangar, `z` metres along its open side.
fn floor(z: f64) -> Pose {
    scene()[0].out(DVec3::new(-15.0, 0.02, z), DQuat::IDENTITY)
}
fn join(disk: &MemoryStorage, who: &[(AccountId, f64)]) -> G {
    let mut g = open(disk);
    for (a, z) in who {
        g.join(*a, "Someone").unwrap();
        g.move_person(*a, floor(*z));
    }
    rest(&mut g, 10);
    g
}
fn gun(g: &G, who: AccountId, i: usize) -> tl_gear::gun::Gun {
    g.fighting().unwrap().kit_of(who).unwrap().guns[i].clone()
}
/// A second gun of this kind with these parts, in hand. Returns its place.
fn take_up(g: &mut G, who: AccountId, spec: &str, parts: &[&str]) -> u8 {
    let at = g.with_fight(|f, _| {
        f.arm_for_test(who, spec);
        let guns = &mut f.kit_for_test(who).guns;
        guns.last_mut().unwrap().parts = parts.iter().map(|p| p.to_string()).collect();
        guns.len() - 1
    }).unwrap() as u8;
    ask(g, who, FightAction::Draw { gun: None }).unwrap();
    ask(g, who, FightAction::Draw { gun: Some(at) }).unwrap();
    at
}
/// Ann at the gun bench in her flat, with money.
fn at_bench(disk: &MemoryStorage) -> (G, EntityId) {
    let mut g = open(disk);
    g.join(ANN, "Ann").unwrap();
    rest(&mut g, 3);
    let hangar = g.take_out().into_iter().find_map(|(_, m)| match m {
        ToClient::Spawn { id, kind: EntityKind::Place { name }, pose, .. } if name == "corrin_hangar" && pose == scene()[0].pose => Some(id),
        _ => None,
    }).unwrap();
    g.move_person(ANN, scene()[0].out(scene()[0].place.point("term_guns").unwrap().at, DQuat::IDENTITY));
    rest(&mut g, 2);
    g.take_out();
    (g, hangar)
}
fn wear(g: &mut G, dirt: f64, condition: f64) {
    g.with_fight(|f, _| {
        let gun = &mut f.kit_for_test(ANN).guns[0];
        (gun.dirt, gun.condition) = (dirt, condition);
    });
}

#[test]
fn a_gun_gets_dirty_in_the_open_and_not_indoors_or_aboard() {
    let disk = MemoryStorage::new();
    let mut g = join(&disk, &[(ANN, 12.0)]);
    let dirt = |g: &mut G| {
        ask(g, ANN, FightAction::Draw { gun: Some(0) }).unwrap();
        let was = gun(g, ANN, 0).dirt;
        rest(g, 600);
        gun(g, ANN, 0).dirt - was
    };
    assert_eq!(dirt(&mut g), 0.0, "in a hangar");
    let ship = g.jobs().player(ANN).unwrap().first_ship;
    let ship = g.ship(ship).unwrap().0;
    g.move_person(ANN, Pose { frame: FrameId::Interior(ship), pos: DVec3::new(0.0, 0.3, 0.0), rot: DQuat::IDENTITY });
    rest(&mut g, 3);
    assert_eq!(dirt(&mut g), 0.0, "in her ship");
    let town = scene().iter().find(|b| b.name == "vantry").unwrap();
    g.move_person(ANN, town.out(town.place.spawn("arrive_1").unwrap().at, DQuat::IDENTITY));
    rest(&mut g, 3);
    let got = dirt(&mut g);
    // Twenty seconds of Oru's dust, on a still day or in a storm.
    assert!((0.0019..=0.0085).contains(&got), "{got}");
}

#[test]
fn a_gun_is_cleaned_and_repaired_at_the_bench_for_the_price_once() {
    let disk = MemoryStorage::new();
    let (mut g, _) = at_bench(&disk);
    let money = |g: &G| g.jobs().ledger().credits(ANN);
    let price = tl_gear::gun::repair_price(0.5, Catalogue::builtin().gun("dray_courier").unwrap().price);
    assert_eq!(price, 84);
    let mine = || BuildFrom::Carried(0);
    assert_eq!(ask(&mut g, ANN, FightAction::Clean { gun: mine() }), Err(Refusal::Invalid), "already clean");
    assert_eq!(ask(&mut g, ANN, FightAction::Repair { gun: mine(), at_most: 1000 }), Err(Refusal::Invalid), "not worn");
    wear(&mut g, 0.7, 0.5);
    for (wrong, why) in [
        (FightAction::Clean { gun: BuildFrom::Carried(9) }, Refusal::Gone),
        (FightAction::Clean { gun: BuildFrom::New("dray_courier".into()) }, Refusal::Invalid),
        (FightAction::Repair { gun: BuildFrom::Stored(0), at_most: 1000 }, Refusal::Gone),
        (FightAction::Repair { gun: mine(), at_most: price - 1 }, Refusal::PriceMoved),
    ] {
        assert_eq!(ask(&mut g, ANN, wrong.clone()), Err(why), "{wrong:?}");
    }
    g.give(TxId(1), &Entry::credits(Holder::wallet(ANN), Holder::wallet(MINT), money(&g)));
    assert_eq!(ask(&mut g, ANN, FightAction::Repair { gun: mine(), at_most: price }), Err(Refusal::NotEnoughMoney));
    g.give(TxId(2), &Entry::credits(Holder::wallet(MINT), Holder::wallet(ANN), 500));
    ask(&mut g, ANN, FightAction::Clean { gun: mine() }).unwrap();
    assert_eq!((gun(&g, ANN, 0).dirt, gun(&g, ANN, 0).condition, money(&g)), (0.0, 0.5, 500));
    for _ in 0..2 {
        g.request(ANN, TxId(7), Action::Fight(FightAction::Repair { gun: mine(), at_most: price })).unwrap();
    }
    assert_eq!((gun(&g, ANN, 0).condition, money(&g)), (1.0, 500 - price));
    // One in the locker can be seen to as well, and both survive a kill.
    wear(&mut g, 0.3, 1.0);
    ask(&mut g, ANN, FightAction::Store { gun: 0 }).unwrap();
    ask(&mut g, ANN, FightAction::Clean { gun: BuildFrom::Stored(0) }).unwrap();
    drop(g);
    let mut g = open(&disk);
    g.join(ANN, "Ann").unwrap();
    let stored = g.with_fight(|f, _| f.kit_for_test(ANN).stored.clone()).unwrap();
    assert!(matches!(&stored[..], [tl_server::fight::fighter::Stored::Gun(g)] if g.dirt == 0.0), "{stored:?}");
    // Away from any counter or locker there is no bench.
    g.move_person(ANN, floor(12.0));
    rest(&mut g, 3);
    assert_eq!(ask(&mut g, ANN, FightAction::Clean { gun: mine() }), Err(Refusal::TooFar));
}

#[test]
fn harrow_is_mended_in_the_field_and_a_reefwright_mends_while_it_rests() {
    let disk = MemoryStorage::new();
    let mut g = join(&disk, &[(ANN, 12.0)]);
    let breaker = take_up(&mut g, ANN, "harrow_breaker", &[]);
    let tide = take_up(&mut g, ANN, "reef_tide", &[]);
    g.with_fight(|f, _| f.kit_for_test(ANN).guns.iter_mut().for_each(|g| g.condition = 0.2));
    rest(&mut g, 300);
    assert_eq!(gun(&g, ANN, 0).condition, 0.2, "others stay as they are");
    assert!((gun(&g, ANN, tide.into()).condition - 0.201).abs() < 2e-4, "{}", gun(&g, ANN, tide.into()).condition);
    for (at, to) in [(breaker, 0.9), (0, 0.4)] {
        ask(&mut g, ANN, FightAction::Mend { gun: at }).unwrap();
        assert_eq!(gun(&g, ANN, at.into()).condition, to);
        assert_eq!(ask(&mut g, ANN, FightAction::Mend { gun: at }), Err(Refusal::Invalid), "as far as it goes");
    }
    assert_eq!(ask(&mut g, ANN, FightAction::Mend { gun: 9 }), Err(Refusal::Gone));
}

#[test]
fn others_see_a_lit_gun_lamp_and_a_range_finder_reads_the_distance() {
    let disk = MemoryStorage::new();
    let mut g = join(&disk, &[(ANN, 12.0), (BOB, 5.0)]);
    let ann = id(&g, ANN);
    let lit = |g: &mut G| {
        rest(g, 3);
        heard(g, BOB).into_iter().filter_map(|e| if let FightEvent::Holding { who, lit, .. } = e { (who == ann).then_some(lit) } else { None }).next_back()
    };
    take_up(&mut g, ANN, "ostrell_p9", &["light_torch"]);
    assert_eq!(lit(&mut g), Some(false));
    ask(&mut g, ANN, FightAction::Light { on: true }).unwrap();
    assert_eq!(lit(&mut g), Some(true));
    ask(&mut g, ANN, FightAction::Light { on: true }).unwrap();
    assert_eq!(lit(&mut g), None, "said once");
    // A gun with no lamp is not lit, and one put away is not either.
    ask(&mut g, ANN, FightAction::Draw { gun: Some(0) }).unwrap();
    assert_eq!(lit(&mut g), Some(false));

    take_up(&mut g, ANN, "ostrell_p9", &["light_range"]);
    let mut range = 0;
    for _ in 0..90 {
        let (me, him) = (foot(&g, ANN), foot(&g, BOB));
        let eye = me.pos + me.up() * (me.height - 0.12);
        let d = (me.basis.inverse() * (him.pos + him.up() * 1.2 - eye)).normalize();
        let (yaw, pitch) = ((-d.x).atan2(-d.z), d.y.asin());
        let input = FootInput { yaw: me.last_input_yaw + yaw - me.look_yaw, pitch: me.last_input_pitch + pitch - me.look_pitch, gun: GunHold::Aiming, ..Default::default() };
        g.step(|w, _| if w == ANN { Control::Foot(input) } else { Control::None });
        for e in heard(&mut g, ANN) {
            if let FightEvent::Hands(h) = e {
                range = h.range;
            }
        }
    }
    assert_eq!(range, 7, "Bob stands seven metres off");
}

#[test]
fn the_cutter_is_sold_and_burns_only_close_up() {
    let disk = MemoryStorage::new();
    let (mut g, hangar) = at_bench(&disk);
    g.give(TxId(1), &Entry::credits(Holder::wallet(MINT), Holder::wallet(ANN), 5_000));
    ask(&mut g, ANN, FightAction::Buy { target: hangar, point: "term_guns".into(), id: "harrow_torch".into(), count: 1 }).unwrap();
    assert_eq!(gun(&g, ANN, 1).spec, "harrow_torch");
    for (z, hurt) in [(10.6, true), (8.0, false)] {
        let disk = MemoryStorage::new();
        let mut g = join(&disk, &[(ANN, 12.0), (BOB, z)]);
        take_up(&mut g, ANN, "harrow_torch", &[]);
        for i in 0..60 {
            let (me, him) = (foot(&g, ANN), foot(&g, BOB));
            let eye = me.pos + me.up() * (me.height - 0.12);
            let d = (me.basis.inverse() * (him.pos + him.up() * 1.2 - eye)).normalize();
            let (yaw, pitch) = ((-d.x).atan2(-d.z), d.y.asin());
            let input = FootInput { yaw: me.last_input_yaw + yaw - me.look_yaw, pitch: me.last_input_pitch + pitch - me.look_pitch, gun: GunHold::Aiming, trigger: i > 30, ..Default::default() };
            g.step(|w, _| if w == ANN { Control::Foot(input) } else { Control::None });
        }
        let harm = g.fighting().unwrap().body_of(BOB).unwrap().harm(tl_core::person::Limb::Chest);
        assert_eq!(harm > 0.0, hurt, "at {z}: {harm}");
    }
}

#[test]
fn energy_magazines_fill_slowly_aboard_ones_own_ship_only() {
    let disk = MemoryStorage::new();
    let mut g = join(&disk, &[(ANN, 12.0), (BOB, 5.0)]);
    for who in [ANN, BOB] {
        take_up(&mut g, who, "reef_tide", &[]);
        ask(&mut g, who, FightAction::Draw { gun: None }).unwrap();
        g.with_fight(|f, _| {
            let k = f.kit_for_test(who);
            k.guns[1].mag.as_mut().unwrap().count = 0;
            k.pouch.belt.iter_mut().for_each(|m| m.count = 0);
        });
    }
    let held = |g: &G, who| {
        let k = g.fighting().unwrap().kit_of(who).unwrap();
        let tide: Vec<u32> = k.pouch.belt.iter().filter(|m| m.ammo == tl_gear::catalogue::Ammo::PodAmber).map(|m| m.count).collect();
        (k.guns[1].loaded(), tide)
    };
    rest(&mut g, 30 * 30);
    assert_eq!(held(&g, ANN), (0, vec![0; 12]), "not in a hangar");
    let ship = g.jobs().player(ANN).unwrap().first_ship;
    let ship = g.ship(ship).unwrap().0;
    for who in [ANN, BOB] {
        g.move_person(who, Pose { frame: FrameId::Interior(ship), pos: DVec3::new(0.0, 0.3, 0.0), rot: DQuat::IDENTITY });
    }
    rest(&mut g, 30 * 30);
    let (loaded, belt) = held(&g, ANN);
    assert!((4..=6).contains(&loaded) && belt.iter().all(|n| *n == loaded), "{loaded} {belt:?}");
    assert_eq!(held(&g, BOB), (0, vec![0; 12]), "it is not his ship");
}

/// A client at a counter asks again each time its kit is told, so looking must not tell it the kit for ever.
#[test]
fn looking_at_the_bench_tells_the_kit_only_when_the_gun_has_changed() {
    let disk = MemoryStorage::new();
    let (mut g, hangar) = at_bench(&disk);
    let kits = |g: &mut G| {
        g.take_out();
        ask(g, ANN, FightAction::Browse { target: hangar, point: "term_guns".into() }).unwrap();
        rest(g, 2);
        heard(g, ANN).iter().filter(|e| matches!(e, FightEvent::Kit(_))).count()
    };
    kits(&mut g);
    assert_eq!(kits(&mut g), 0);
    wear(&mut g, 0.5, 0.9);
    assert_eq!(kits(&mut g), 1);
    assert_eq!(kits(&mut g), 0);
}
