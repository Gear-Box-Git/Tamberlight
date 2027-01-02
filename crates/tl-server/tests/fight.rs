//! Fighting on foot, in the real game with the network left out.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_body::Life;
use tl_core::{fight::*, msg::*, person::Limb, AccountId, EntityId, FrameId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_foot::{FootInput, FootState};
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_sim::{scene, Own};
use tl_world::body;

const ANN: AccountId = AccountId(2000);
const BOB: AccountId = AccountId(2001);
const CAT: AccountId = AccountId(2002);
type G = Game<MemoryStorage>;

fn open_at(disk: &MemoryStorage, now: u64) -> G {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut game = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, now).unwrap();
    game.start = Start::Flat;
    game.turn_on(Preview::Fight).unwrap();
    game
}
fn open(disk: &MemoryStorage) -> G {
    open_at(disk, 1_000_000)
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
fn ask(g: &mut G, who: AccountId, a: FightAction) -> Result<(), Refusal> {
    g.request(who, TxId(rand::random()), Action::Fight(a))
}
fn heard(g: &mut G, who: AccountId) -> Vec<FightEvent> {
    let mine = g.take_out().into_iter().filter(|(a, _)| *a == who);
    mine.filter_map(|(_, m)| if let ToClient::Event(GameEvent::Fight(e)) = m { Some(e) } else { None }).collect()
}
fn buy_at(target: EntityId, id: &str) -> Action {
    Action::Fight(FightAction::Buy { target, point: "term_guns".into(), id: id.into(), count: 1 })
}
/// The lodgings over the hall at Corrin, with the gun wall, the wardrobe and the bunks.
fn lodge() -> &'static tl_sim::Built {
    scene().iter().find(|b| b.name == "corrin_hall").unwrap()
}
fn rest(g: &mut G, ticks: u32) {
    for _ in 0..ticks {
        g.step(|_, _| Control::None);
    }
}
fn body(g: &G, who: AccountId) -> &tl_body::Body {
    g.fighting().unwrap().body_of(who).unwrap()
}

/// On the floor of the first hangar, `z` metres along its open side, facing -Z.
fn floor(z: f64) -> Pose {
    let b = &scene()[0];
    b.out(DVec3::new(-15.0, 0.02, z), DQuat::IDENTITY)
}
/// Aims at someone and holds the trigger down.
fn aim(g: &G, who: AccountId, at: DVec3, trigger: bool) -> Control {
    let me = foot(g, who);
    let eye = me.pos + me.up() * (me.height - 0.12);
    let d = (me.basis.inverse() * (at - eye)).normalize();
    let (yaw, pitch) = ((-d.x).atan2(-d.z), d.y.asin());
    Control::Foot(FootInput { yaw: me.last_input_yaw + yaw - me.look_yaw, pitch: me.last_input_pitch + pitch - me.look_pitch, gun: GunHold::Aiming, trigger, ..Default::default() })
}
fn shoot(g: &mut G, who: AccountId, on: AccountId, up: f64, ticks: u32) {
    for i in 0..ticks {
        let at = foot(g, on);
        let c = aim(g, who, at.pos + at.up() * up, i > 25 && i % 8 < 4);
        g.step(|w, _| if w == who { c.clone() } else { Control::None });
    }
}
fn two(disk: &MemoryStorage) -> G {
    let mut g = open(disk);
    for (who, z) in [(ANN, 12.0), (BOB, 5.0)] {
        g.join(who, "Someone").unwrap();
        g.move_person(who, floor(z));
    }
    rest(&mut g, 10);
    g
}

#[test]
fn shots_go_through_armour_put_someone_down_and_death_loses_nothing() {
    let disk = MemoryStorage::new();
    let mut g = two(&disk);
    let before = g.fighting().unwrap().count();
    let wallet = g.jobs().ledger().credits(BOB);
    ask(&mut g, ANN, FightAction::Draw { gun: Some(0) }).unwrap();
    g.take_out();
    shoot(&mut g, ANN, BOB, 1.2, 60);
    let e = heard(&mut g, BOB);
    assert!(e.iter().any(|e| matches!(e, FightEvent::Struck { limb: Limb::Chest, .. })), "{e:?}");
    assert!(body(&g, BOB).harm(Limb::Chest) > 5.0 && body(&g, BOB).bleed_rate() > 0.0);
    let plate = |g: &G| g.fighting().unwrap().kit_of(BOB).unwrap().worn.get(tl_gear::armour::PieceSlot::Chest).unwrap().sides;
    assert!(plate(&g).iter().any(|s| *s < 1.0), "the plate wore: {:?}", plate(&g));
    // Until he falls, reloading as needed.
    for _ in 0..12 {
        if !body(&g, BOB).is_up() {
            break;
        }
        ask(&mut g, ANN, FightAction::Reload { round: RoundKind::Standard }).unwrap();
        shoot(&mut g, ANN, BOB, 1.2, 150);
    }
    assert!(matches!(body(&g, BOB).life, Life::Down { .. }), "{:?}", body(&g, BOB).life);
    let was = foot(&g, BOB).pos;
    g.step(|_, _| Control::Foot(FootInput { move_dir: DVec3::NEG_Z, ..Default::default() }));
    rest(&mut g, 30);
    assert!(foot(&g, BOB).pos.distance(was) < 0.3, "someone down cannot walk");
    // He lets go, and the server is killed just after.
    let fired = before.0 - g.fighting().unwrap().count().0;
    assert!(fired >= 5);
    ask(&mut g, BOB, FightAction::LetGo).unwrap();
    assert!(body(&g, BOB).is_dead());
    let after = g.fighting().unwrap().count();
    assert_eq!(after, (before.0 - fired, before.1, before.2));
    drop(g);
    let mut g = open(&disk);
    g.join(BOB, "Bob").unwrap();
    assert!(body(&g, BOB).is_dead());
    rest(&mut g, 30 * 14);
    assert!(body(&g, BOB).is_up());
    let near = |k: u8| (foot(&g, BOB).pos - lodge().out(lodge().place.point(&format!("bed_{k}")).unwrap().at, DQuat::IDENTITY).pos).length();
    assert!((1..=8).any(|k| near(k) < 1.5), "wakes in a bunk over the hall: {:?}", foot(&g, BOB).pos);
    let kit = g.fighting().unwrap().kit_of(BOB).unwrap();
    assert_eq!((kit.guns.len(), kit.worn.pieces.len(), kit.dressings), (1, 8, 0));
    assert!(kit.guns[0].condition < 0.95);
    assert_eq!(g.jobs().ledger().credits(BOB), wallet);
    // His pack still lies there, and only one person can have it.
    let pack = g.fighting().unwrap().others().find(|o| matches!(o.1, EntityKind::Pack { .. })).expect("a pack").0;
    assert_eq!(ask(&mut g, BOB, FightAction::Search { who: pack }), Err(Refusal::TooFar));
    g.move_person(BOB, floor(5.0));
    rest(&mut g, 2);
    ask(&mut g, BOB, FightAction::Search { who: pack }).unwrap();
    assert_eq!(ask(&mut g, BOB, FightAction::Search { who: pack }), Err(Refusal::Gone));
    assert_eq!(g.fighting().unwrap().kit_of(BOB).unwrap().dressings, 3);
}

#[test]
fn a_gun_held_through_a_gap_in_the_connection_fires_once() {
    let mut g = two(&MemoryStorage::default());
    ask(&mut g, ANN, FightAction::Draw { gun: Some(0) }).unwrap();
    rest(&mut g, 60);
    let rounds = |g: &G| g.fighting().unwrap().kit_of(ANN).unwrap().guns[0].loaded();
    let full = rounds(&g);
    let hold = |g: &mut G, trigger: bool, heard: bool, ticks: u32| {
        for _ in 0..ticks {
            let c = aim(g, ANN, DVec3::new(0.0, 1.5, -5.0), trigger);
            g.step(|w, _| if w == ANN && heard { c.clone() } else { Control::None });
        }
    };
    hold(&mut g, false, true, 40);
    hold(&mut g, true, true, 20);
    assert_eq!(rounds(&g), full - 1, "one pull");
    hold(&mut g, true, false, 30);
    hold(&mut g, true, true, 30);
    assert_eq!(rounds(&g), full - 1, "the same pull, heard of again");
    hold(&mut g, false, true, 5);
    hold(&mut g, true, true, 20);
    assert_eq!(rounds(&g), full - 2, "a second pull");
}

#[test]
fn a_friend_dresses_wounds_and_helps_them_up() {
    let mut g = two(&MemoryStorage::new());
    g.with_fight(|f, h| {
        f.harm_for_test(h, BOB, None, Limb::Chest, 110.0);
        f.harm_for_test(h, BOB, None, Limb::LeftLeg, 50.0);
    });
    let bob = id(&g, BOB);
    assert_eq!(ask(&mut g, ANN, FightAction::Treat { who: bob }), Err(Refusal::TooFar));
    g.move_person(ANN, floor(6.2));
    rest(&mut g, 5);
    ask(&mut g, ANN, FightAction::Treat { who: bob }).unwrap();
    rest(&mut g, 30 * 18);
    assert!(body(&g, BOB).is_up() && body(&g, BOB).bleed_rate() == 0.0, "{:?}", body(&g, BOB));
    assert_eq!(g.fighting().unwrap().kit_of(ANN).unwrap().dressings, 1);
    // He limps until a bed has seen to him.
    assert!(foot(&g, BOB).speed_scale < 0.8);
}

#[test]
fn nobody_is_punished_for_an_unseen_murder_and_everybody_for_a_seen_one() {
    let mut g = two(&MemoryStorage::new());
    let kill = |g: &mut G| {
        g.with_fight(|f, h| f.harm_for_test(h, BOB, Some(ANN), Limb::Head, 400.0));
        rest(g, 40);
    };
    kill(&mut g);
    assert!(!g.fighting().unwrap().is_wanted(ANN));
    rest(&mut g, 30 * 14);
    g.join(CAT, "Cat").unwrap();
    g.move_person(BOB, floor(5.0));
    g.move_person(CAT, floor(-2.0));
    rest(&mut g, 5);
    g.take_out();
    kill(&mut g);
    assert!(g.fighting().unwrap().is_wanted(ANN), "Cat saw it");
    let e = heard(&mut g, ANN);
    let card = e.iter().rev().find_map(|e| if let FightEvent::Record(r) = e { Some(r.clone()) } else { None }).expect("told");
    assert!(card.wanted && card.fines == 9000 && card.bounty == 1500, "{card:?}");
    // She pays, if she can.
    let have = g.jobs().ledger().credits(ANN);
    let paid = ask(&mut g, ANN, FightAction::PayFines);
    if have >= 9000 {
        paid.unwrap();
        assert_eq!(g.jobs().ledger().credits(ANN), have - 9000);
    } else {
        assert_eq!(paid, Err(Refusal::NotEnoughMoney));
        assert!(g.fighting().unwrap().is_wanted(ANN));
    }
}

#[test]
fn buying_takes_the_money_once_and_only_at_the_counter() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk);
    g.join(ANN, "Ann").unwrap();
    rest(&mut g, 3);
    let hangar = g.take_out().into_iter().find_map(|(_, m)| match m {
        ToClient::Spawn { id, kind: EntityKind::Place { name }, .. } if name == "corrin_hall" => Some(id),
        _ => None,
    }).unwrap();
    let buy = |id: &str, count| Action::Fight(FightAction::Buy { target: hangar, point: "term_guns".into(), id: id.into(), count });
    assert_eq!(g.request(ANN, TxId(1), buy("dray_steward", 1)), Err(Refusal::TooFar));
    let p = lodge().place.point("term_guns").unwrap();
    g.move_person(ANN, lodge().out(p.at, DQuat::IDENTITY));
    rest(&mut g, 2);
    let have = g.jobs().ledger().credits(ANN);
    assert!(have >= 980, "{have}");
    for _ in 0..2 {
        g.request(ANN, TxId(77), buy("dray_steward", 1)).unwrap();
    }
    assert_eq!(g.jobs().ledger().credits(ANN), have - 980);
    assert_eq!(g.fighting().unwrap().kit_of(ANN).unwrap().guns.len(), 2);
    assert_eq!(g.request(ANN, TxId(78), buy("cal_sporting", 1)), Err(Refusal::NotEnoughMoney));
    assert_eq!(g.request(ANN, TxId(80), buy("ostrell_frag", 4_000_000_000)), Err(Refusal::Invalid));
    drop(g);
    let mut g = open(&disk);
    g.join(ANN, "Ann").unwrap();
    assert_eq!(g.fighting().unwrap().kit_of(ANN).unwrap().guns.len(), 2, "bought is bought, even after a kill");
}

/// Ann with money to spend at a counter in her flat, and the entity that counter belongs to.
fn shopper(disk: &MemoryStorage, now: u64, point: &str) -> (G, EntityId) {
    let mut g = open_at(disk, now);
    g.join(ANN, "Ann").unwrap();
    rest(&mut g, 3);
    let hangar = g.take_out().into_iter().find_map(|(_, m)| match m {
        ToClient::Spawn { id, kind: EntityKind::Place { name }, .. } if name == "corrin_hall" => Some(id),
        _ => None,
    }).unwrap();
    g.move_person(ANN, lodge().out(lodge().place.point(point).unwrap().at, DQuat::IDENTITY));
    rest(&mut g, 2);
    g.take_out();
    (g, hangar)
}
fn shelf(g: &mut G, target: EntityId, point: &str) -> (Vec<ShelfRow>, Vec<StoredCard>) {
    g.take_out();
    ask(g, ANN, FightAction::Browse { target, point: point.into() }).unwrap();
    heard(g, ANN).into_iter().find_map(|e| if let FightEvent::Shelf { rows, stored } = e { Some((rows, stored)) } else { None }).unwrap()
}
fn worn(g: &G) -> Vec<String> {
    g.fighting().unwrap().kit_of(ANN).unwrap().worn.pieces.iter().map(|p| p.id()).collect()
}

#[test]
fn vantry_has_a_gunsmith_and_an_outfitter() {
    let disk = MemoryStorage::new();
    let (mut g, _) = shopper(&disk, 1_000_000, "term_guns");
    let vantry = scene().iter().find(|b| b.name == "vantry").unwrap();
    let mut at = None;
    for (point, sells) in [("term_gunsmith", vec!["ammo", "blade", "gun", "part"]), ("term_outfitter", vec!["armour"])] {
        g.move_person(ANN, vantry.out(vantry.place.point(point).unwrap().at, DQuat::IDENTITY));
        rest(&mut g, 5);
        // The client is told of the town once, on the way in.
        at = g.take_out().into_iter().find_map(|(_, m)| match m {
            ToClient::Spawn { id, kind: EntityKind::Place { name }, .. } if name == "vantry" => Some(id),
            _ => None,
        }).or(at);
        let mut kinds: Vec<String> = shelf(&mut g, at.unwrap(), point).0.into_iter().map(|r| r.kind).collect();
        kinds.sort();
        kinds.dedup();
        assert_eq!(kinds, sells, "{point}");
    }
}

#[test]
fn armour_goes_on_and_comes_off_and_nothing_is_lost_on_the_way() {
    let disk = MemoryStorage::new();
    let (mut g, at) = shopper(&disk, 1_000_000, "term_wardrobe");
    let count = |g: &G| {
        let k = g.fighting().unwrap().kit_of(ANN).unwrap();
        k.worn.pieces.len() + k.stored.len()
    };
    let had = count(&g);
    let off = |slot: &str| FightAction::TakeOff { slot: slot.into() };
    ask(&mut g, ANN, off("chest")).unwrap();
    assert!(!worn(&g).iter().any(|p| p.ends_with("chest")));
    assert_eq!(ask(&mut g, ANN, off("chest")), Err(Refusal::Gone));
    assert_eq!(ask(&mut g, ANN, off("hat")), Err(Refusal::Invalid));
    // Everyone is told what is left on, and how worn it is.
    rest(&mut g, 1);
    let told = heard(&mut g, ANN).into_iter().find_map(|e| if let FightEvent::Wearing { pieces, .. } = e { Some(pieces) } else { None }).unwrap();
    assert!(!told.iter().any(|p| p.0.ends_with("chest")) && told.iter().all(|p| p.1 == 0), "{told:?}");
    ask(&mut g, ANN, off("pressure")).unwrap();
    assert_eq!(worn(&g), ["dray_light_skin"], "everything hung from the pressure suit");
    // A plate cannot go on without it, and the refusal loses nothing.
    let (_, stored) = shelf(&mut g, at, "term_wardrobe");
    let find = |stored: &[StoredCard], id: &str| stored.iter().position(|s| s.id == id).unwrap() as u16;
    assert_eq!(ask(&mut g, ANN, FightAction::Take { stored: find(&stored, "dray_light_chest") }), Err(Refusal::NotAllowed));
    assert_eq!(count(&g), had);
    assert_eq!(stored[usize::from(find(&stored, "dray_light_chest"))].sides, Some([1.0; 4]));
    ask(&mut g, ANN, FightAction::Take { stored: find(&stored, "dray_light_pressure") }).unwrap();
    let (_, stored) = shelf(&mut g, at, "term_wardrobe");
    ask(&mut g, ANN, FightAction::Take { stored: find(&stored, "dray_light_chest") }).unwrap();
    assert_eq!((worn(&g).len(), count(&g)), (3, had));
    // Bought pieces go straight on, and what they replace is kept.
    ask(&mut g, ANN, FightAction::Buy { target: at, point: "term_wardrobe".into(), id: "ostrell_light_chest".into(), count: 1 }).unwrap();
    assert!(worn(&g).contains(&"ostrell_light_chest".to_string()));
    assert_eq!(count(&g), had + 1);
    let paint = Paint { colours: [Some([200, 40, 10]), None, Some([1, 2, 3])], number: Some(47), wear: 30 };
    ask(&mut g, ANN, FightAction::Paint { paint }).unwrap();
    assert_eq!(ask(&mut g, ANN, FightAction::Paint { paint: Paint { number: Some(1000), ..paint } }), Err(Refusal::Invalid), "only three figures fit");
    // Away from the locker there is nothing to change into.
    g.move_person(ANN, floor(12.0));
    rest(&mut g, 2);
    assert_eq!(ask(&mut g, ANN, off("chest")), Err(Refusal::TooFar));
    assert_eq!(ask(&mut g, ANN, FightAction::Paint { paint: Paint::default() }), Err(Refusal::TooFar));
    let was = (worn(&g), count(&g));
    drop(g);
    let mut g = open(&disk);
    g.join(ANN, "Ann").unwrap();
    assert_eq!((worn(&g), count(&g)), was, "the same after a kill");
    assert_eq!(g.fighting().unwrap().kit_of(ANN).unwrap().paint, paint);
}

#[test]
fn a_shelf_runs_out_stays_empty_after_a_kill_and_fills_again() {
    let disk = MemoryStorage::new();
    let (mut g, at) = shopper(&disk, 1_000_000, "term_guns");
    let left = |g: &mut G, at, id: &str| shelf(g, at, "term_guns").0.into_iter().find(|r| r.id == id).unwrap().left;
    let buy = |at, id: &str| Action::Fight(FightAction::Buy { target: at, point: "term_guns".into(), id: id.into(), count: 1 });
    assert_eq!(left(&mut g, at, "handle_cord"), Some(20));
    for _ in 0..2 {
        g.request(ANN, TxId(5), buy(at, "handle_cord")).unwrap();
    }
    assert_eq!(left(&mut g, at, "handle_cord"), Some(19), "one request takes one, however often it is sent");
    for _ in 0..19 {
        ask(&mut g, ANN, FightAction::Buy { target: at, point: "term_guns".into(), id: "handle_cord".into(), count: 1 }).unwrap();
    }
    let have = g.jobs().ledger().credits(ANN);
    assert_eq!(g.request(ANN, TxId(6), buy(at, "handle_cord")), Err(Refusal::Gone));
    assert_eq!(g.jobs().ledger().credits(ANN), have, "nothing left, nothing paid");
    let rounds = shelf(&mut g, at, "term_guns").0.into_iter().find(|r| r.kind == "ammo").unwrap();
    assert_eq!(rounds.left, None, "rounds never run out");
    drop(g);
    let (mut g, at) = shopper(&disk, 1_000_000, "term_guns");
    assert_eq!(left(&mut g, at, "handle_cord"), Some(0), "still empty after a kill");
    drop(g);
    let (mut g, at) = shopper(&disk, 1_000_000 + 3_600, "term_guns");
    assert_eq!(left(&mut g, at, "handle_cord"), Some(20), "and full an hour later");
}

#[test]
fn a_gun_built_at_the_counter_costs_only_what_the_player_has_not_got() {
    use tl_ledger::{Entry, Holder, MINT};
    let disk = MemoryStorage::new();
    let (mut g, at) = shopper(&disk, 1_000_000, "term_guns");
    g.give(TxId(1), &Entry::credits(Holder::wallet(MINT), Holder::wallet(ANN), 20_000));
    let kit = |g: &G| g.fighting().unwrap().kit_of(ANN).unwrap().clone();
    let money = |g: &G| g.jobs().ledger().credits(ANN);
    let cat = tl_gear::catalogue::Catalogue::builtin();
    let part = |id: &str| cat.part(id).unwrap().price;
    let build = |from: BuildFrom, parts: &[&str], at_most| FightAction::Build { target: at, point: "term_guns".into(), from, parts: parts.iter().map(|p| p.to_string()).collect(), at_most };
    let new = || BuildFrom::New("ostrell_p9".into());
    let p9 = cat.gun("ostrell_p9").unwrap().price;

    // One of the two parts is in the locker already.
    ask(&mut g, ANN, FightAction::Buy { target: at, point: "term_guns".into(), id: "sight_ring".into(), count: 1 }).unwrap();
    let (was, had) = (kit(&g), money(&g));
    let cost = p9 + part("muzzle_hider");
    for (wrong, why) in [
        (build(new(), &["sight_ring", "muzzle_hider"], cost - 1), Refusal::PriceMoved),
        (build(new(), &["sight_ring", "sight_window"], 90_000), Refusal::NotAllowed),
        (build(new(), &["sight_ring", "sight_ring"], 90_000), Refusal::NotAllowed),
        (build(new(), &["nonsense"], 90_000), Refusal::NotAllowed),
        (build(BuildFrom::New("nonsense".into()), &[], 90_000), Refusal::Gone),
        (build(BuildFrom::Carried(7), &[], 90_000), Refusal::Gone),
        (build(BuildFrom::Stored(0), &[], 90_000), Refusal::Gone),
    ] {
        assert_eq!(ask(&mut g, ANN, wrong.clone()), Err(why), "{wrong:?}");
    }
    assert_eq!((kit(&g), money(&g)), (was, had), "a refusal changes nothing");
    for _ in 0..2 {
        g.request(ANN, TxId(5), Action::Fight(build(new(), &["sight_ring", "muzzle_hider"], cost))).unwrap();
    }
    assert_eq!(money(&g), had - cost, "paid once, and not for the sight");
    let k = kit(&g);
    assert_eq!((k.guns.len(), k.stored.len()), (2, 0));
    assert_eq!((k.guns[1].spec.as_str(), k.guns[1].parts.clone()), ("ostrell_p9", vec!["sight_ring".to_string(), "muzzle_hider".to_string()]));
    let left = |g: &mut G, id: &str| shelf(g, at, "term_guns").0.into_iter().find(|r| r.id == id).unwrap().left;
    assert_eq!(left(&mut g, "muzzle_hider"), Some(7));

    // Changing it: the ring sight comes off and is kept, and putting it back is free.
    let had = money(&g);
    ask(&mut g, ANN, build(BuildFrom::Carried(1), &["sight_window", "muzzle_hider"], part("sight_window"))).unwrap();
    assert_eq!(money(&g), had - part("sight_window"));
    ask(&mut g, ANN, build(BuildFrom::Carried(1), &["sight_ring"], 0)).unwrap();
    assert_eq!(money(&g), had - part("sight_window"));
    assert_eq!(kit(&g).guns[1].parts, ["sight_ring"]);
    assert_eq!(kit(&g).stored.len(), 2, "the window sight and the muzzle are kept");

    // One in the locker stays there, with parts before and after it on the list.
    ask(&mut g, ANN, FightAction::Store { gun: 1 }).unwrap();
    ask(&mut g, ANN, FightAction::Buy { target: at, point: "term_guns".into(), id: "handle_cord".into(), count: 1 }).unwrap();
    ask(&mut g, ANN, build(BuildFrom::Stored(2), &["sight_window", "muzzle_hider"], 0)).unwrap();
    let (_, stored) = shelf(&mut g, at, "term_guns");
    let mut ids: Vec<_> = stored.iter().map(|s| s.id.as_str()).collect();
    ids.sort_unstable();
    assert_eq!(ids, ["handle_cord", "ostrell_p9", "sight_ring"]);
    assert_eq!(stored.iter().find(|s| s.id == "ostrell_p9").unwrap().parts, ["sight_window", "muzzle_hider"]);

    // Too dear, and nothing is half bought.
    let dear = cat.guns.iter().filter(|g| g.ammo.energy() != tl_gear::catalogue::Energy::CuttingHeat).max_by_key(|g| g.price).unwrap();
    g.give(TxId(2), &Entry::credits(Holder::wallet(ANN), Holder::wallet(MINT), money(&g) - dear.price + 1));
    let was = (kit(&g), money(&g));
    assert_eq!(ask(&mut g, ANN, build(BuildFrom::New(dear.id.clone()), &[], 1_000_000)), Err(Refusal::NotEnoughMoney));
    assert_eq!((kit(&g), money(&g)), was);
    drop(g);
    let (g, _) = shopper(&disk, 1_000_000, "term_guns");
    assert_eq!((kit(&g), money(&g)), was, "the same after a kill");
}

#[test]
fn parts_go_on_and_come_off_a_gun_at_the_bench() {
    let disk = MemoryStorage::new();
    let (mut g, at) = shopper(&disk, 1_000_000, "term_guns");
    for id in ["handle_cord", "handle_slim"] {
        ask(&mut g, ANN, FightAction::Buy { target: at, point: "term_guns".into(), id: id.into(), count: 1 }).unwrap();
        ask(&mut g, ANN, FightAction::FitPart { gun: 0, part: id.into() }).unwrap();
    }
    let kit = |g: &G| g.fighting().unwrap().kit_of(ANN).unwrap().clone();
    assert_eq!(kit(&g).guns[0].parts, ["handle_slim"]);
    let off = |part: &str| FightAction::RemovePart { gun: 0, part: part.into() };
    assert_eq!(ask(&mut g, ANN, off("handle_cord")), Err(Refusal::Gone), "it is in the locker, not on the gun");
    assert_eq!(ask(&mut g, ANN, off("nonsense")), Err(Refusal::Invalid));
    assert_eq!(ask(&mut g, ANN, FightAction::RemovePart { gun: 9, part: "handle_slim".into() }), Err(Refusal::Gone));
    ask(&mut g, ANN, off("handle_slim")).unwrap();
    assert!(kit(&g).guns[0].parts.is_empty());
    let mut stored: Vec<_> = shelf(&mut g, at, "term_guns").1.into_iter().map(|s| s.id).collect();
    stored.sort();
    assert_eq!(stored, ["handle_cord", "handle_slim"]);
    // A gun in the hand is not on the back.
    rest(&mut g, 1);
    g.take_out();
    ask(&mut g, ANN, FightAction::Draw { gun: Some(0) }).unwrap();
    rest(&mut g, 1);
    let slung = |g: &mut G| heard(g, ANN).into_iter().find_map(|e| if let FightEvent::Slung { guns, .. } = e { Some(guns) } else { None });
    assert_eq!(slung(&mut g), Some(vec![]));
    ask(&mut g, ANN, FightAction::Draw { gun: None }).unwrap();
    rest(&mut g, 1);
    assert_eq!(slung(&mut g), Some(vec![("dray_courier".into(), vec![])]));
}

#[test]
fn a_fast_gun_is_told_of_a_few_shots_at_a_time() {
    let mut g = two(&MemoryStorage::new());
    let hangar = g.building_named("corrin_hall").unwrap();
    g.move_person(ANN, lodge().out(lodge().place.point("term_guns").unwrap().at, DQuat::IDENTITY));
    rest(&mut g, 2);
    g.request(ANN, TxId(10), buy_at(hangar, "dray_steward")).unwrap();
    g.move_person(ANN, floor(12.0));
    ask(&mut g, ANN, FightAction::Draw { gun: Some(1) }).unwrap();
    rest(&mut g, 2);
    ask(&mut g, ANN, FightAction::Reload { round: RoundKind::Standard }).unwrap();
    rest(&mut g, 150);
    g.take_out();
    let (mut own, mut told) = (Vec::new(), Vec::new());
    for i in 0..110u64 {
        // Past him, into the wall.
        let c = aim(&g, ANN, foot(&g, BOB).pos + DVec3::Y * 3.5, (40..90).contains(&i));
        g.step(|w, _| if w == ANN { c.clone() } else { Control::None });
        for (to, m) in g.take_out() {
            let ToClient::Event(GameEvent::Fight(FightEvent::Shots { burst, .. })) = m else { continue };
            let shots = burst.shots.iter().enumerate().map(|(n, s)| (i, burst.seed(n), s.dir()));
            if to == ANN { own.extend(shots) } else { told.push(shots.collect::<Vec<_>>()) }
        }
    }
    let all: Vec<_> = told.iter().flatten().collect();
    assert!(own.len() >= 10, "{} shots", own.len());
    assert_eq!(all.len(), own.len(), "everyone hears of every shot in the end");
    assert!(all.iter().zip(&own).all(|(a, b)| a.1 == b.1 && a.2 == b.2), "and of the same ones");
    assert!(told.len() <= 50 / 8 + 3, "{} shots in {} messages", own.len(), told.len());
}

/// A client only asks for it: others see a slate come up on an arm that is free, and never what is on it.
#[test]
fn others_see_who_reads_their_slate_and_only_when_an_arm_is_free() {
    let mut g = two(&MemoryStorage::new());
    let ann = id(&g, ANN);
    let read = |g: &mut G, tool| g.step(|who, _| if who == ANN { Control::Foot(FootInput { reading: true, tool, ..Default::default() }) } else { Control::None });
    let seen = |g: &G| g.snapshot(BOB).unwrap().0.entities.iter().find(|e| e.id == ann).unwrap().person.unwrap().reading;
    assert!(!seen(&g));
    read(&mut g, None);
    assert!(seen(&g), "Bob sees it come up");
    assert!(!g.snapshot(ANN).unwrap().0.entities.iter().any(|e| e.id != ann && e.person.is_some_and(|p| p.reading)), "and nobody else reads");
    rest(&mut g, 1);
    assert!(!seen(&g), "and go down");
    ask(&mut g, ANN, FightAction::Draw { gun: Some(0) }).unwrap();
    read(&mut g, None);
    assert!(!seen(&g), "a gun takes both hands");
    ask(&mut g, ANN, FightAction::Draw { gun: None }).unwrap();
    read(&mut g, None);
    assert!(seen(&g));
    ask(&mut g, BOB, FightAction::Draw { gun: Some(0) }).unwrap();
    for _ in 0..12 {
        if !body(&g, ANN).is_up() {
            break;
        }
        ask(&mut g, BOB, FightAction::Reload { round: RoundKind::Standard }).unwrap();
        shoot(&mut g, BOB, ANN, 1.2, 150);
    }
    assert!(!body(&g, ANN).is_up());
    read(&mut g, None);
    assert!(!seen(&g), "nobody reads while they lie there");
}

#[test]
fn foam_sets_where_it_lands_and_can_be_shot_away_and_a_light_stays() {
    let mut g = two(&MemoryStorage::new());
    let hangar = lodge().place.point("term_guns").unwrap();
    let shop = g.building_named("corrin_hall").unwrap();
    g.move_person(ANN, lodge().out(hangar.at, DQuat::IDENTITY));
    rest(&mut g, 2);
    for (n, what) in ["harrow_foam", "dray_sticky_light"].into_iter().enumerate() {
        g.request(ANN, TxId(10 + n as u128), buy_at(shop, what)).unwrap();
    }
    g.move_person(ANN, floor(12.0));
    g.move_person(BOB, floor(-2.0));
    rest(&mut g, 2);
    g.take_out();
    let seen = |g: &mut G| -> Vec<(EntityId, String, [f32; 3])> {
        g.take_out().into_iter().filter_map(|(to, m)| match m {
            ToClient::Spawn { id, kind: EntityKind::Stuck { kind, size }, .. } if to == BOB => Some((id, kind, size)),
            _ => None,
        }).collect()
    };
    // At the floor in front of her.
    let way = (floor(7.0).pos - (floor(12.0).pos + DVec3::Y * 1.6)).normalize();
    ask(&mut g, ANN, FightAction::Throw { kind: "harrow_foam".into(), dir: way }).unwrap();
    rest(&mut g, 40);
    ask(&mut g, ANN, FightAction::Throw { kind: "dray_sticky_light".into(), dir: DVec3::new(way.x, 0.6, way.z) }).unwrap();
    rest(&mut g, 150);
    let there = seen(&mut g);
    assert_eq!(there.len(), 2, "{there:?}");
    let foam = there.iter().find(|t| t.1 == "harrow_foam").unwrap();
    assert!(foam.2[0] > 1.0 && there.iter().any(|t| t.2 == [0.0; 3]));
    // Nobody walks through it.
    let gone = |g: &mut G| g.take_out().into_iter().any(|(to, m)| to == BOB && matches!(m, ToClient::Despawn { id } if id == foam.0));
    let ahead = Control::Foot(FootInput { move_dir: DVec3::NEG_Z, ..Default::default() });
    let start = foot(&g, ANN).pos;
    for _ in 0..150 {
        g.step(|w, _| if w == ANN { ahead.clone() } else { Control::None });
    }
    let walked = foot(&g, ANN).pos.distance(start);
    assert!((1.0..7.0).contains(&walked), "{walked}");
    assert!(!gone(&mut g));
    // Enough shots clear it.
    ask(&mut g, ANN, FightAction::Draw { gun: Some(0) }).unwrap();
    let at = g.fighting().unwrap().other(foam.0).unwrap().1;
    let middle = at.pos + at.rot * DVec3::Y * f64::from(foam.2[1] / 2.0);
    let mut cleared = false;
    for i in 0..900 {
        let c = aim(&g, ANN, middle, i % 12 < 3);
        g.step(|w, _| if w == ANN { c.clone() } else { Control::None });
        if i % 240 == 200 {
            let _ = ask(&mut g, ANN, FightAction::Reload { round: RoundKind::Standard });
        }
        cleared |= gone(&mut g);
    }
    assert!(cleared, "shot away");
}

/// Kills her and waits until she is up again. Says where she woke.
fn wake(g: &mut G) -> String {
    g.take_out();
    g.with_fight(|f, h| f.harm_for_test(h, ANN, None, Limb::Head, 400.0));
    for _ in 0..30 * 16 {
        rest(g, 1);
        let woke = heard(g, ANN).into_iter().find_map(|e| if let FightEvent::Woke { place } = e { Some(place) } else { None });
        if let Some(place) = woke {
            return place;
        }
    }
    panic!("never woke");
}

#[test]
fn a_ships_sick_bay_wakes_people_only_while_it_has_supplies() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk);
    g.join(ANN, "Ann").unwrap();
    rest(&mut g, 3);
    let mut out = g.take_out().into_iter();
    let ship = out.find_map(|(_, m)| if let ToClient::Spawn { id, kind: EntityKind::Ship { .. }, .. } = m { Some(id) } else { None }).unwrap();
    let bay = Pose { frame: FrameId::Interior(ship), pos: DVec3::new(0.2, 0.27, 2.4), rot: DQuat::IDENTITY };
    let lie = |g: &mut G| {
        g.move_person(ANN, bay);
        rest(g, 3);
        g.take_out();
        ask(g, ANN, FightAction::Rest { target: ship, point: "term_medical".into() }).unwrap();
        rest(g, 1);
        heard(g, ANN).into_iter().find_map(|e| if let FightEvent::Bed { left, .. } = e { Some(left) } else { None }).unwrap()
    };
    assert_eq!(lie(&mut g), Some((0, 6)), "a ship carries none until they are brought");
    assert_ne!(wake(&mut g), "the ship's sick bay", "an empty one wakes nobody");
    g.with_fight(|f, _| f.give_supplies_for_test(ANN, 2));
    assert_eq!(lie(&mut g), Some((2, 6)));
    assert_eq!(g.fighting().unwrap().kit_of(ANN).unwrap().supplies, 0);
    assert_eq!(wake(&mut g), "the ship's sick bay");
    assert_eq!(foot(&g, ANN).frame, FrameId::Interior(ship));
    drop(g);
    // Ships get new numbers when the server starts again, and the cupboard goes with the ship.
    let mut g = open(&disk);
    g.join(ANN, "Ann").unwrap();
    rest(&mut g, 3);
    assert_eq!(wake(&mut g), "the ship's sick bay");
    assert_ne!(wake(&mut g), "the ship's sick bay", "both used up");
}

#[test]
fn robbers_shoot_travellers_and_a_bounty_is_paid_once() {
    let mut g = open(&MemoryStorage::new());
    g.join(ANN, "Ann").unwrap();
    rest(&mut g, 60);
    let robbers: Vec<_> = g.fighting().unwrap().people().into_iter().filter(|p| p.2 == "robber").collect();
    assert_eq!(robbers.len(), 3);
    let (rid, _, _, at) = robbers[0].clone();
    assert_eq!(at.frame, FrameId::Body(body::VANTRY));
    // Standing on the land, not falling through it.
    rest(&mut g, 60);
    let now = g.fighting().unwrap().people().into_iter().find(|p| p.0 == rid).unwrap().3;
    assert!(now.pos.distance(at.pos) < 4.0, "{at:?} {now:?}");
    g.move_person(ANN, Pose { pos: at.pos + DVec3::new(0.0, 0.5, -14.0), rot: DQuat::IDENTITY, ..at });
    g.take_out();
    let mut hit = 0;
    for _ in 0..30 * 12 {
        rest(&mut g, 1);
        hit += heard(&mut g, ANN).iter().filter(|e| matches!(e, FightEvent::Struck { .. })).count();
    }
    assert!(hit > 0, "twelve seconds in the open, and nobody hit her");
}

/// Everyone of the computer's falls down.
fn fell(g: &mut G, kind: &str, by: Option<AccountId>) -> Vec<(EntityId, AccountId, String, Pose)> {
    let all: Vec<_> = g.fighting().unwrap().people().into_iter().filter(|p| p.2.starts_with(kind)).collect();
    g.with_fight(|f, h| all.iter().for_each(|p| f.harm_for_test(h, p.1, by, Limb::Chest, 105.0)));
    all
}

#[test]
fn a_robber_brought_in_alive_pays_once() {
    let mut g = open(&MemoryStorage::new());
    g.join(ANN, "Ann").unwrap();
    rest(&mut g, 60);
    let robbers = fell(&mut g, "robber", Some(ANN));
    let (rid, _, _, at) = robbers.iter().find(|r| r.2 == "robber").unwrap().clone();
    g.move_person(ANN, Pose { pos: at.pos + DVec3::new(0.5, 0.2, 0.0), ..at });
    rest(&mut g, 3);
    let have = g.jobs().ledger().credits(ANN);
    ask(&mut g, ANN, FightAction::Arrest { who: rid }).unwrap();
    assert_eq!(g.jobs().ledger().credits(ANN), have + 450);
    assert_eq!(ask(&mut g, ANN, FightAction::Arrest { who: rid }), Err(Refusal::Gone));
    assert!(!g.fighting().unwrap().is_wanted(ANN), "robbers are fair game");
}

fn wanted(g: &mut G) {
    g.join(CAT, "Cat").unwrap();
    g.move_person(CAT, floor(-2.0));
    rest(g, 5);
    g.with_fight(|f, h| f.harm_for_test(h, BOB, Some(ANN), Limb::Head, 400.0));
    assert!(g.fighting().unwrap().is_wanted(ANN));
}

#[test]
fn nobody_is_brought_back_out_of_a_fight_or_from_the_law() {
    let back = |g: &mut G, who| g.request(who, TxId(rand::random()), Action::BringBack);
    let mut g = two(&MemoryStorage::new());
    back(&mut g, BOB).unwrap();
    g.with_fight(|f, h| f.harm_for_test(h, BOB, Some(ANN), Limb::Chest, 5.0));
    let at = foot(&g, BOB).pos;
    rest(&mut g, 330);
    assert!(foot(&g, BOB).pos.distance(at) < 1.0, "being hurt stops it");
    assert_eq!(back(&mut g, BOB), Err(Refusal::NotAllowed), "hurt a moment ago");
    rest(&mut g, 1_600);
    ask(&mut g, BOB, FightAction::Draw { gun: Some(0) }).unwrap();
    assert_eq!(back(&mut g, BOB), Err(Refusal::NotAllowed), "gun in hand");
    ask(&mut g, BOB, FightAction::Draw { gun: None }).unwrap();
    back(&mut g, BOB).unwrap();
    wanted(&mut g);
    assert_eq!(back(&mut g, ANN), Err(Refusal::NotAllowed), "wanted");
}

#[test]
fn an_outlaw_who_gives_up_works_off_the_sentence_and_goes_home() {
    let disk = MemoryStorage::new();
    let mut g = two(&disk);
    wanted(&mut g);
    let ann = id(&g, ANN);
    g.move_person(CAT, floor(11.0));
    rest(&mut g, 2);
    assert_eq!(ask(&mut g, CAT, FightAction::Arrest { who: ann }), Err(Refusal::NotAllowed), "still on her feet");
    ask(&mut g, ANN, FightAction::GiveUp).unwrap();
    let have = g.jobs().ledger().credits(CAT);
    ask(&mut g, CAT, FightAction::Arrest { who: ann }).unwrap();
    assert_eq!(g.jobs().ledger().credits(CAT), have + 1500);
    g.take_out();
    rest(&mut g, 60);
    let built = scene().iter().find(|b| b.name == "hale_prison").unwrap();
    let inside = |g: &G| built.pose.rot.inverse() * (foot(g, ANN).pos - built.pose.pos);
    assert_eq!(foot(&g, ANN).frame, FrameId::Body(body::HALE));
    assert!(foot(&g, ANN).grounded && inside(&g).y.abs() < 0.2, "{}", inside(&g));
    let mut out = g.take_out();
    let mine = out.iter().find_map(|(a, m)| match m {
        ToClient::Spawn { id, kind: EntityKind::Place { name }, .. } if *a == ANN && name == "hale_prison" => Some(*id),
        _ => None,
    }).expect("she sees the mine");
    let left = |out: &mut Vec<(AccountId, ToClient)>| out.drain(..).filter_map(|(a, m)| match m {
        ToClient::Event(GameEvent::Fight(FightEvent::Prison { left, .. })) if a == ANN => Some(left),
        _ => None,
    }).next_back();
    let first = left(&mut out).unwrap().unwrap();
    assert!((880..=900).contains(&first), "a quarter of an hour for murder: {first}");
    assert_eq!(ask(&mut g, ANN, FightAction::Draw { gun: Some(0) }), Err(Refusal::NotAllowed));
    // She digs twice and weighs it.
    let go = |g: &mut G, point: &str| {
        let p = built.place.point(point).unwrap();
        g.move_person(ANN, built.out(p.at + DVec3::Y * 0.05, DQuat::IDENTITY));
        rest(g, 3);
        ask(g, ANN, FightAction::Labour { target: mine, point: point.into() })
    };
    for _ in 0..2 {
        go(&mut g, "ore_1").unwrap();
        rest(&mut g, 30 * 7);
    }
    go(&mut g, "weigh_1").unwrap();
    rest(&mut g, 60);
    let after = left(&mut g.take_out()).unwrap().unwrap();
    assert_eq!(first - after, 12);
    // The clock runs while the server is off.
    g.save();
    rest(&mut g, 31);
    drop(g);
    let mut g = open_at(&disk, 1_000_000 + 890);
    g.join(ANN, "Ann").unwrap();
    rest(&mut g, 60);
    assert_eq!(foot(&g, ANN).frame, lodge().pose.frame, "served, and home");
    assert!(!g.fighting().unwrap().is_wanted(ANN));
}

#[test]
fn the_vent_leads_out_and_makes_things_worse() {
    let mut g = two(&MemoryStorage::new());
    wanted(&mut g);
    let ann = id(&g, ANN);
    g.move_person(CAT, floor(11.0));
    rest(&mut g, 2);
    ask(&mut g, ANN, FightAction::GiveUp).unwrap();
    ask(&mut g, CAT, FightAction::Arrest { who: ann }).unwrap();
    g.take_out();
    rest(&mut g, 30);
    let built = scene().iter().find(|b| b.name == "hale_prison").unwrap();
    let mine = g.take_out().into_iter().find_map(|(_, m)| match m {
        ToClient::Spawn { id, kind: EntityKind::Place { name }, .. } if name == "hale_prison" => Some(id),
        _ => None,
    }).unwrap();
    let loose = g.fighting().unwrap().way_out(ANN).expect("one of them is loose");
    g.move_person(ANN, built.out(built.place.point(&loose).unwrap().at, DQuat::IDENTITY));
    rest(&mut g, 3);
    ask(&mut g, ANN, FightAction::Labour { target: mine, point: loose }).unwrap();
    rest(&mut g, 30 * 13);
    assert_eq!(foot(&g, ANN).frame, FrameId::Body(body::VANTRY));
    assert!(g.fighting().unwrap().is_wanted(ANN));
    assert_eq!(ask(&mut g, ANN, FightAction::PayFines), Err(Refusal::NotAllowed), "no paying your way out of that");
}

/// Nobody is charged a second time when someone dies of wounds that were already answered for.
#[test]
fn a_death_from_wounds_already_answered_for_is_no_new_crime() {
    for jailed in [false, true] {
        let mut g = two(&MemoryStorage::new());
        g.join(CAT, "Cat").unwrap();
        g.move_person(CAT, floor(11.0));
        rest(&mut g, 5);
        g.with_fight(|f, h| {
            f.harm_for_test(h, BOB, Some(ANN), Limb::Chest, 105.0);
            f.harm_for_test(h, BOB, Some(ANN), Limb::LeftLeg, 60.0);
        });
        assert!(!g.fighting().unwrap().record_of(ANN).crimes.is_empty());
        if jailed {
            g.with_fight(|f, h| f.take_in_for_test(h, ANN));
            assert!(g.fighting().unwrap().record_of(ANN).crimes.is_empty());
        }
        for _ in 0..30 * 120 {
            rest(&mut g, 1);
            if body(&g, BOB).is_dead() {
                break;
            }
        }
        assert!(body(&g, BOB).is_dead(), "bled out");
        rest(&mut g, 2);
        let murder = g.fighting().unwrap().record_of(ANN).crimes.iter().any(|c| c.crime == "Murder");
        assert_eq!(murder, !jailed, "jailed: {jailed}");
    }
}

/// In a test world nobody has to serve their time, or lie dead, before trying the next thing.
#[test]
fn going_somewhere_in_a_test_world_frees_and_heals() {
    use tl_core::test::TestAsk;
    let mut g = two(&MemoryStorage::new());
    g.allow_tests();
    let test = |g: &mut G, what| g.request(ANN, TxId(rand::random()), Action::Test(what)).unwrap();
    let street = || TestAsk::Go { to: "vantry/npc_street_1".into(), ship: false };
    wanted(&mut g);
    g.with_fight(|f, h| f.harm_for_test(h, ANN, None, Limb::LeftLeg, 50.0));
    test(&mut g, street());
    assert!(g.fighting().unwrap().is_wanted(ANN), "still wanted: going somewhere is not a pardon");
    test(&mut g, TestAsk::Mend);
    assert!(!g.fighting().unwrap().is_wanted(ANN) && body(&g, ANN).harm(Limb::LeftLeg) < 1.0);

    let mut g = two(&MemoryStorage::new());
    g.allow_tests();
    wanted(&mut g);
    ask(&mut g, ANN, FightAction::GiveUp).unwrap();
    let ann = id(&g, ANN);
    let at = foot(&g, ANN).pose();
    g.move_person(CAT, Pose { pos: at.pos + DVec3::X, ..at });
    rest(&mut g, 3);
    ask(&mut g, CAT, FightAction::Arrest { who: ann }).unwrap();
    rest(&mut g, 60);
    assert_eq!(foot(&g, ANN).frame, FrameId::Body(body::HALE));
    test(&mut g, street());
    g.take_out();
    rest(&mut g, 60);
    assert_eq!(foot(&g, ANN).frame, FrameId::Body(body::VANTRY));
    let told = g.take_out().into_iter().any(|(a, m)| a == ANN && matches!(m, ToClient::Event(GameEvent::Fight(FightEvent::Prison { left: None, .. }))));
    assert!(told, "her screen stops counting");

    g.with_fight(|f, h| f.harm_for_test(h, ANN, None, Limb::Head, 400.0));
    assert!(body(&g, ANN).is_dead());
    test(&mut g, street());
    assert!(body(&g, ANN).is_up());
}

#[test]
fn guards_shoot_a_wanted_killer_who_comes_to_town_and_lock_them_up() {
    let mut g = two(&MemoryStorage::new());
    wanted(&mut g);
    rest(&mut g, 40);
    let guard = g.fighting().unwrap().people().into_iter().find(|p| p.2 == "guard").unwrap().3;
    // Near enough to be noticed from behind, or it takes until they next turn round.
    g.move_person(ANN, Pose { pos: guard.pos + DVec3::new(-3.5, 0.3, 0.0), ..guard });
    for _ in 0..30 * 60 {
        rest(&mut g, 1);
        if foot(&g, ANN).frame == FrameId::Body(body::HALE) {
            return;
        }
    }
    panic!("after a minute: {:?} at {}", body(&g, ANN).life, foot(&g, ANN).pos);
}

/// Guards only looked where they last walked, so a killer could stand behind one for most of a minute.
#[test]
fn nobody_wanted_stands_near_a_guard_for_long_without_being_seen() {
    // Round the first guard of the hangar, but not over the edge of the floor, at +X.
    for side in [DVec3::NEG_X, DVec3::Z, DVec3::NEG_Z] {
        let mut g = two(&MemoryStorage::new());
        wanted(&mut g);
        rest(&mut g, 40);
        let guard = g.fighting().unwrap().people().into_iter().find(|p| p.2 == "guard").unwrap().3;
        let at = Pose { pos: guard.pos + side * 6.0 + DVec3::Y * 0.3, ..guard };
        g.move_person(ANN, at);
        let seen = (0..30 * 20).find(|_| {
            rest(&mut g, 1);
            foot(&g, ANN).frame == FrameId::Body(body::HALE) || body(&g, ANN).blood < 1.0 || !body(&g, ANN).is_up()
        });
        println!("{side}: {seen:?} ticks");
        assert!((foot(&g, ANN).pos.y - guard.pos.y).abs() < 1.0 || seen.is_some(), "{side}: fell off");
        assert!(seen.is_some(), "{side}: still not seen after 20 seconds");
    }
}

#[test]
fn a_marshal_joins_beside_a_guard_and_a_stop_without_cause_is_refused() {
    let mut g = two(&MemoryStorage::new());
    assert_eq!(ask(&mut g, ANN, FightAction::JoinMarshals), Err(Refusal::TooFar));
    rest(&mut g, 40);
    let guard = g.fighting().unwrap().people().into_iter().find(|p| p.2 == "guard").unwrap().3;
    g.move_person(ANN, Pose { pos: guard.pos + DVec3::new(1.0, 0.2, 0.0), ..guard });
    rest(&mut g, 2);
    ask(&mut g, ANN, FightAction::JoinMarshals).unwrap();
    ask(&mut g, ANN, FightAction::Shift { on: true }).unwrap();
    g.move_person(ANN, floor(8.0));
    rest(&mut g, 2);
    let bob = id(&g, BOB);
    assert_eq!(ask(&mut g, ANN, FightAction::Stop { who: bob }), Err(Refusal::NotAllowed));
    g.take_out();
    rest(&mut g, 4);
}

#[test]
fn a_tick_with_everyone_stays_cheap() {
    let mut g = two(&MemoryStorage::new());
    let at = g.fighting().unwrap().people().first().map(|p| p.3);
    if let Some(at) = at {
        g.move_person(ANN, Pose { pos: at.pos + DVec3::new(3.0, 0.5, 0.0), ..at });
    }
    rest(&mut g, 30);
    let start = std::time::Instant::now();
    rest(&mut g, 90);
    let each = start.elapsed().as_secs_f64() * 1000.0 / 90.0;
    println!("{each:.2} ms a tick");
    assert!(each < 200.0, "{each} ms, even unoptimised");
}

#[test]
fn the_air_outside_is_told_truly_with_fighting_off() {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut g = Game::open(MemoryStorage::new(), Content::load(&data).unwrap(), ships, 1_000_000).unwrap();
    g.start = Start::Flat;
    g.join(ANN, "Ann").unwrap();
    rest(&mut g, 12);
    let outside = |g: &G| g.snapshot(ANN).unwrap().0.own_person.unwrap().outside;
    assert_eq!(outside(&g), tl_core::person::Outside::Safe);
    let up = DVec3::new(0.3, 0.8, 0.5).normalize();
    g.move_person(ANN, Pose { frame: FrameId::Body(body::HALE), pos: up * 90_300.0, rot: DQuat::from_rotation_arc(DVec3::Y, up) });
    rest(&mut g, 12);
    assert_ne!(outside(&g), tl_core::person::Outside::Safe, "Hale has nothing to breathe");
}

#[test]
fn a_camera_is_a_witness_until_it_is_shot_out() {
    let prison = scene().iter().find(|b| b.name == "hale_prison").unwrap();
    let at = |x: f64| prison.out(prison.place.spawn("arrive_1").unwrap().at + DVec3::new(x, 0.02, 0.0), DQuat::IDENTITY);
    for shot_out in [false, true] {
        let mut g = open(&MemoryStorage::new());
        for (who, x) in [(ANN, 3.0), (BOB, 1.5)] {
            g.join(who, "Someone").unwrap();
            g.move_person(who, at(x));
        }
        rest(&mut g, 10);
        assert_eq!(g.fighting().unwrap().cameras().len(), 6);
        if shot_out {
            ask(&mut g, ANN, FightAction::Draw { gun: Some(0) }).unwrap();
            for i in 0..240 {
                let near = g.fighting().unwrap().cameras().into_iter().map(|c| c.1).filter(|p| p.frame == at(0.0).frame).min_by(|a, b| a.pos.distance(at(0.0).pos).total_cmp(&b.pos.distance(at(0.0).pos)));
                let Some(cam) = near else { break };
                let c = aim(&g, ANN, cam.pos + cam.up() * 0.08, i > 60 && i % 20 < 3);
                g.step(|w, _| if w == ANN { c.clone() } else { Control::None });
            }
            assert_eq!(g.fighting().unwrap().cameras().len(), 5, "shot out");
        }
        g.with_fight(|f, h| f.harm_for_test(h, BOB, Some(ANN), Limb::Head, 400.0));
        rest(&mut g, 5);
        assert_eq!(g.fighting().unwrap().is_wanted(ANN), !shot_out, "shot out: {shot_out}");
    }
}

#[test]
fn a_bed_wakes_people_only_as_far_away_as_its_grade_reaches() {
    let mut g = open(&MemoryStorage::new());
    g.join(ANN, "Ann").unwrap();
    rest(&mut g, 3);
    let bunk = lodge().place.point("bed_3").unwrap().at;
    g.move_person(ANN, lodge().out(bunk, DQuat::IDENTITY));
    rest(&mut g, 3);
    let hangar = g.sight().look(id(&g, ANN), &[]).into_iter().find(|i| ask(&mut g, ANN, FightAction::Rest { target: *i, point: "bed_3".into() }).is_ok());
    assert!(hangar.is_some());
    assert_eq!(wake(&mut g), "your bunk at Corrin", "the bed she chose, close by");
    let vantry = scene().iter().find(|b| b.name == "vantry").unwrap();
    g.move_person(ANN, vantry.out(vantry.place.spawn("npc_street_3").unwrap().at, DQuat::IDENTITY));
    rest(&mut g, 3);
    assert_eq!(wake(&mut g), "the clinic at Vantry", "too far for a cot, and a sick bay is near");
}

/// Everyone once woke in the one bed of the first flat, on top of each other.
#[test]
fn two_who_die_at_corrin_wake_in_bunks_of_their_own() {
    let mut g = two(&MemoryStorage::new());
    for who in [ANN, BOB] {
        g.with_fight(|f, h| f.harm_for_test(h, who, None, Limb::Head, 400.0));
    }
    rest(&mut g, 30 * 30);
    assert!(body(&g, ANN).is_up() && body(&g, BOB).is_up());
    let (ann, bob) = (foot(&g, ANN), foot(&g, BOB));
    assert_eq!((ann.frame, bob.frame), (lodge().pose.frame, lodge().pose.frame));
    assert!(ann.pos.distance(bob.pos) > 1.0, "{} {}", ann.pos, bob.pos);
}

#[test]
fn townspeople_are_told_apart_from_players() {
    let mut g = two(&MemoryStorage::new());
    rest(&mut g, 40);
    let guard = g.fighting().unwrap().people().into_iter().find(|p| p.2 == "guard").unwrap().3;
    g.take_out();
    for (who, off) in [(ANN, 1.0), (BOB, 2.0)] {
        g.move_person(who, Pose { pos: guard.pos + DVec3::new(off, 0.2, 0.0), ..guard });
    }
    rest(&mut g, 10);
    let bob = id(&g, BOB);
    let mut told = vec![];
    for (to, m) in g.take_out() {
        if let ToClient::Spawn { id, kind: EntityKind::Person { player, .. }, .. } = m {
            if to == ANN {
                assert_eq!(player, id == bob, "{id:?}");
                told.push(player);
            }
        }
    }
    assert!(told.contains(&false), "{told:?}");
}

/// Quitting used to make someone vanish within five seconds, whoever was shooting at them.
#[test]
fn quitting_is_no_way_out_of_a_fight() {
    let mut g = two(&MemoryStorage::new());
    g.quit(BOB);
    rest(&mut g, 30 * 6);
    assert!(!g.has(BOB), "at peace, his place is free again soon");
    g.join(BOB, "Bob").unwrap();
    g.move_person(BOB, floor(5.0));
    rest(&mut g, 10);
    g.with_fight(|f, h| f.harm_for_test(h, BOB, Some(ANN), Limb::LeftLeg, 5.0));
    g.quit(BOB);
    rest(&mut g, 30 * 6);
    assert!(g.has(BOB), "he was hit a moment ago and still stands there");
    g.with_fight(|f, h| f.harm_for_test(h, BOB, Some(ANN), Limb::Chest, 400.0));
    g.join(BOB, "Bob").unwrap();
    assert!(!body(&g, BOB).is_up(), "what was done to him meanwhile counts");
    // And the one who shoots and runs.
    let mut g = two(&MemoryStorage::new());
    wanted(&mut g);
    g.quit(ANN);
    rest(&mut g, 30 * 6);
    assert!(g.has(ANN), "the law wants her");
    rest(&mut g, 30 * 60 * 5);
    assert!(!g.has(ANN), "but not for ever");
}

fn scars(g: &G, who: AccountId) -> Scars {
    g.fighting().unwrap().kit_of(who).unwrap().scars
}

#[test]
fn a_bad_head_wound_leaves_a_scar_until_a_clinic_removes_it() {
    let disk = MemoryStorage::new();
    let mut g = two(&disk);
    let look = tl_core::look::Look { shape: tl_core::look::Shape { nose: 40, ..Default::default() }, ..Default::default() };
    g.request(BOB, TxId(1), Action::Look(look)).unwrap();
    let hurt = |g: &mut G, limb, much| g.with_fight(|f, h| f.harm_for_test(h, BOB, None, limb, much));
    hurt(&mut g, Limb::Chest, 50.0);
    hurt(&mut g, Limb::Head, 30.0);
    assert_eq!(scars(&g, BOB), [0; 3], "a graze heals");
    g.take_out();
    hurt(&mut g, Limb::Head, 20.0);
    hurt(&mut g, Limb::Head, 5.0);
    let now = scars(&g, BOB);
    assert!(now.iter().filter(|s| **s >= 70).count() == 1 && now.iter().filter(|s| **s == 0).count() == 2, "one wound, one scar: {now:?}");
    rest(&mut g, 2);
    let bob = id(&g, BOB);
    let told = |g: &mut G, to| heard(g, to).into_iter().find_map(|e| if let FightEvent::Wearing { who, scars, .. } = e { (who == bob).then_some(scars) } else { None });
    assert_eq!(told(&mut g, ANN), Some(now), "who stands near sees it");

    // Dying and a kill of the server leave it where it was, and the chosen face is still the same.
    hurt(&mut g, Limb::Chest, 400.0);
    rest(&mut g, 30 * 60);
    assert_eq!(scars(&g, BOB), now);
    drop(g);
    let mut g = open(&disk);
    g.join(BOB, "Bob").unwrap();
    rest(&mut g, 2);
    assert_eq!(scars(&g, BOB), now);
    let bob = id(&g, BOB);
    let face = g.take_out().into_iter().find_map(|(_, m)| match m {
        ToClient::Spawn { id, kind: EntityKind::Person { look, .. }, .. } if id == bob => look,
        _ => None,
    });
    assert_eq!(face, Some(look), "the face that was made, without the scar written into it");

    // The clinic.
    let vantry = scene().iter().find(|b| b.name == "vantry").unwrap();
    g.move_person(BOB, vantry.out(vantry.place.point("term_clinic").unwrap().at, DQuat::IDENTITY));
    rest(&mut g, 5);
    let target = g.take_out().into_iter().find_map(|(_, m)| match m {
        ToClient::Spawn { id, kind: EntityKind::Place { name }, .. } if name == "vantry" => Some(id),
        _ => None,
    }).unwrap();
    let have = g.jobs().ledger().credits(BOB);
    let buy = |count| Action::Fight(FightAction::Buy { target, point: "term_clinic".into(), id: "scars".into(), count });
    for _ in 0..2 {
        g.request(BOB, TxId(50), buy(5)).unwrap();
    }
    assert_eq!((scars(&g, BOB), g.jobs().ledger().credits(BOB)), ([0; 3], have - 300), "paid once, however it is asked");
    assert_eq!(g.request(BOB, TxId(51), buy(1)), Err(Refusal::Invalid), "nothing left to remove");
    drop(g);
    let mut g = open(&disk);
    g.join(BOB, "Bob").unwrap();
    assert_eq!(scars(&g, BOB), [0; 3]);
}

/// Guards, clerks and robbers at the far ends of the system used to look, walk and turn for nobody.
#[test]
fn whoever_holds_a_post_waits_until_somebody_comes_near() {
    let mut g = open(&MemoryStorage::default());
    g.join(ANN, "Ann").unwrap();
    g.move_person(ANN, floor(12.0));
    rest(&mut g, 90); // they come, and settle on the floor
    let world = tl_world::World::tamber();
    let outside = |g: &G, p: &Pose| world.change_frame(p, &Default::default(), tl_core::FrameId::System, g.tick()).unwrap().0.pos;
    let posts = |g: &G| g.fighting().unwrap().others().filter_map(|(id, _, pose, foot)| Some((id, pose, *foot?))).collect::<Vec<_>>();
    let far = |g: &G, p: &Pose| outside(g, p).distance(outside(g, &foot(g, ANN).pose())) > 1_000.0;
    let moved = |g: &G, was: &[(EntityId, Pose, FootState)]| {
        let now: HashMap<_, _> = posts(g).into_iter().map(|(id, _, f)| (id, f)).collect();
        was.iter().filter(|(id, _, f)| now.get(id).is_some_and(|n| n.pos != f.pos || n.look_yaw != f.look_yaw)).count()
    };
    let was: Vec<_> = posts(&g).into_iter().filter(|p| far(&g, &p.1)).collect();
    assert!(was.len() > 5, "only {} are far off", was.len());
    rest(&mut g, 30 * 30);
    assert_eq!(moved(&g, &was), 0, "of {} with nobody near", was.len());
    // Somebody comes to one of them at Vantry, and those there carry on.
    let town = tl_core::FrameId::Body(tl_world::body::VANTRY);
    let there = was.iter().find(|p| p.1.frame == town).expect("a guard at Vantry").1;
    g.move_person(ANN, Pose { pos: there.pos + there.rot * DVec3::X * 1.5, ..there });
    rest(&mut g, 30 * 30);
    assert!(moved(&g, &was) > 0, "they never woke");
}
