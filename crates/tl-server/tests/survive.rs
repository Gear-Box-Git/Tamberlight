//! Air, warmth, dose, food, breath and hard turns on foot and at the controls, on a real game.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_body::Life;
use tl_core::{fight::*, msg::*, test::{Hour, TestAsk}, AccountId, EntityId, FrameId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_foot::{FootInput, FootState};
use tl_gear::{armour::{Piece, PieceSlot, Weight}, catalogue::{Catalogue, Maker}};
use tl_jobs::Content;
use tl_ledger::{Ledger, MemoryStorage};
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_sim::{scene, Own};

const ANN: AccountId = AccountId(4100);
type G = Game<MemoryStorage>;

fn open(disk: &MemoryStorage, survival: bool) -> G {
    static OUTPOSTS: std::sync::Once = std::sync::Once::new();
    OUTPOSTS.call_once(|| tl_world::set_outposts(true));
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut g = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_000_000).unwrap();
    g.start = Start::Flat;
    g.allow_tests();
    g.turn_on(Preview::Fight).unwrap();
    if survival {
        g.turn_on(Preview::Survival).unwrap();
    }
    g.join(ANN, "Ann").unwrap();
    g
}
fn game() -> G {
    open(&MemoryStorage::new(), true)
}
fn rest(g: &mut G, seconds: f64) {
    (0..(seconds * 30.0).round() as u32).for_each(|_| g.step(|_, _| Control::None));
}
fn hands(g: &mut G, seconds: f64, input: FootInput) {
    (0..(seconds * 30.0).round() as u32).for_each(|_| g.step(|_, _| Control::Foot(input)));
}
fn ask(g: &mut G, a: Action) -> Result<(), Refusal> {
    g.request(ANN, TxId(rand::random()), a)
}
fn go(g: &mut G, to: &str) {
    ask(g, Action::Test(TestAsk::Go { to: to.into(), ship: false })).unwrap();
    rest(g, 1.0);
}
fn foot(g: &G) -> FootState {
    match g.snapshot(ANN).unwrap().1 {
        Some(Own::Person { state, .. }) => *state,
        other => panic!("{other:?}"),
    }
}
fn gauge(g: &G) -> f64 {
    g.snapshot(ANN).unwrap().0.own_person.expect("on foot").air.into()
}
fn needs(g: &mut G) -> tl_body::Needs {
    *g.with_fight(|f, _| f.needs_mut(ANN).map(|n| *n)).flatten().as_ref().unwrap()
}
fn life(g: &G) -> Life {
    g.fighting().unwrap().body_of(ANN).unwrap().life
}
fn card(g: &mut G) -> Option<NeedsCard> {
    g.take_out().into_iter().filter_map(|(a, m)| if let (ANN, ToClient::Event(GameEvent::Fight(FightEvent::Needs(c)))) = (a, m) { Some(c) } else { None }).last()
}
fn wear(g: &mut G, maker: Maker, weight: Weight, slots: &[PieceSlot]) {
    let cat = Catalogue::builtin();
    g.with_fight(|f, _| {
        for slot in slots {
            f.kit_for_test(ANN).worn.put_on(&cat.armour, Piece::new(maker, weight, *slot)).unwrap();
        }
    });
}
/// Beside her ship, in open space.
fn outside(g: &mut G) {
    ask(g, Action::Test(TestAsk::Go { to: "flight/far".into(), ship: true })).unwrap();
    rest(g, 1.0);
    let ship = ship(g);
    g.move_person(ANN, Pose { frame: FrameId::Beside(ship), pos: DVec3::new(0.0, 14.0, 0.0), rot: DQuat::IDENTITY });
    rest(g, 1.0);
}
fn ship(g: &G) -> EntityId {
    g.ship(g.jobs().player(ANN).unwrap().first_ship).unwrap().0
}
fn lost(g: &mut G, seconds: f64, input: FootInput) -> f64 {
    let was = gauge(g);
    hands(g, seconds, input);
    was - gauge(g)
}

#[test]
fn a_tear_empties_the_gauge_and_ten_seconds_by_hand_shut_it() {
    let mut g = open(&MemoryStorage::new(), false);
    outside(&mut g);
    let calm = lost(&mut g, 3.0, FootInput::default());
    g.with_fight(|f, _| f.tear(ANN));
    let torn = lost(&mut g, 3.0, FootInput::default());
    assert!(calm > 0.0 && torn > 8.0 * calm && torn < 0.06, "{torn} a tear, {calm} whole");
    let me = g.snapshot(ANN).unwrap().0.entities.iter().find(|e| e.person.is_some()).unwrap().id;
    ask(&mut g, Action::Fight(FightAction::PatchSuit { who: me })).unwrap();
    rest(&mut g, 9.5);
    assert!(g.fighting().unwrap().is_torn(me), "not after nine and a half");
    rest(&mut g, 0.7);
    assert!(!g.fighting().unwrap().is_torn(me));
    let after = lost(&mut g, 3.0, FootInput::default());
    assert!((after - calm).abs() < calm * 0.3, "{after} patched, {calm} before");
}

#[test]
fn an_empty_suit_brings_someone_home_and_not_to_the_morgue() {
    let mut g = open(&MemoryStorage::new(), false);
    outside(&mut g);
    g.with_fight(|f, _| f.tear(ANN));
    for _ in 0..180 {
        rest(&mut g, 1.0);
        assert!(!matches!(life(&g), Life::Dead), "died with {} air", gauge(&g));
        if !matches!(foot(&g).frame, FrameId::Beside(_)) {
            return;
        }
    }
    panic!("nobody came");
}

#[test]
fn held_breath_uses_the_air_of_the_suit() {
    let mut g = open(&MemoryStorage::new(), false);
    outside(&mut g);
    g.with_fight(|f, _| f.arm_for_test(ANN, "ostrell_p9"));
    rest(&mut g, 1.0);
    let aim = FootInput { gun: GunHold::Aiming, ..Default::default() };
    hands(&mut g, 2.0, aim);
    let calm = lost(&mut g, 3.0, aim);
    let held = lost(&mut g, 3.0, FootInput { breath: true, ..aim });
    assert!(held > calm * 2.0, "{held} held, {calm} breathing");
}

#[test]
fn the_wrong_suit_gives_minutes_on_sill_and_at_vantry_at_midday() {
    let plates: Vec<_> = PieceSlot::ALL.into_iter().filter(|s| *s != PieceSlot::Skin).collect();
    for (place, wrong, right) in [("wild/frozen_sea", Maker::Harrow, Maker::Calloway), ("wild/canyon_rim_above_vantry", Maker::Calloway, Maker::Harrow)] {
        let mut g = game();
        go(&mut g, place);
        ask(&mut g, Action::Test(TestAsk::Hour(Hour::Noon))).unwrap();
        wear(&mut g, wrong, Weight::Light, &plates);
        rest(&mut g, 2.0);
        let c = card(&mut g).unwrap();
        println!("{place}: {c:?}");
        let felt = c.felt.unwrap();
        assert!(felt < c.coldest || felt > c.hottest, "{place}: {c:?}");
        let was = needs(&mut g).core.abs();
        rest(&mut g, 20.0);
        let minutes = 20.0 / 60.0 / (needs(&mut g).core.abs() - was);
        println!("{minutes} minutes");
        assert!((2.0..60.0).contains(&minutes), "{place}: {minutes} minutes");
        // All the way through, it hurts, and still leaves time to get in.
        g.with_fight(|f, _| f.needs_mut(ANN).unwrap().core = if felt < c.coldest { -1.0 } else { 1.0 });
        rest(&mut g, 30.0);
        assert_eq!(life(&g), Life::Up, "{place}");
        // The right suit stands it for good.
        wear(&mut g, right, Weight::Light, &plates);
        g.with_fight(|f, _| f.needs_mut(ANN).unwrap().core = 0.0);
        rest(&mut g, 20.0);
        assert_eq!(needs(&mut g).core, 0.0, "{place} in {right:?}: {:?}", card(&mut g));
    }
}

#[test]
fn a_dose_builds_outside_and_not_indoors() {
    let mut g = game();
    rest(&mut g, 10.0);
    assert_eq!((needs(&mut g).dose, needs(&mut g).core), (0.0, 0.0), "at home");
    outside(&mut g);
    rest(&mut g, 20.0);
    let hours = 20.0 / 3600.0 / needs(&mut g).dose;
    assert!((2.0..12.0).contains(&hours), "{hours} hours for a full dose");
}

#[test]
fn a_galley_feeds_someone_and_a_counter_wants_paying() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk, true);
    let hungry = |g: &mut G| g.with_fight(|f, _| {
        let n = f.needs_mut(ANN).unwrap();
        (n.food, n.water, n.fed) = (0.1, 0.1, 0.0);
    });
    let ship = ship(&g);
    let stove = tl_sim::cabin::cabin("tern").unwrap().terms.iter().find(|t| t.name == "term_kitchen").unwrap().pos;
    g.move_person(ANN, Pose { frame: FrameId::Interior(ship), pos: stove + DVec3::new(0.0, 0.0, 0.0), rot: DQuat::IDENTITY });
    rest(&mut g, 1.0);
    hungry(&mut g);
    let money = g.credits(ANN);
    let eat = |target, point: &str| Action::Fight(FightAction::Eat { target, point: point.into() });
    assert!(ask(&mut g, eat(ship, "term_bed")).is_err());
    ask(&mut g, eat(ship, "term_kitchen")).unwrap();
    rest(&mut g, 5.2);
    let n = needs(&mut g);
    assert!(n.food > 0.9 && n.water > 0.9 && n.fed > 0.0, "{n:?}");
    assert_eq!(g.credits(ANN), money, "her own food");
    assert_eq!(ask(&mut g, eat(ship, "term_kitchen")), Err(Refusal::NotAllowed), "full");
    // At a counter it costs, once, and only when eaten.
    let (i, p) = scene().iter().enumerate().find_map(|(i, b)| b.place.point("term_food").map(|p| (i, p))).expect("a counter");
    let id = g.building_at(i).unwrap();
    assert_eq!(ask(&mut g, eat(id, "term_food")), Err(Refusal::TooFar));
    g.move_person(ANN, scene()[i].out(p.at, DQuat::IDENTITY));
    g.step(|_, _| Control::None);
    hungry(&mut g);
    ask(&mut g, eat(id, "term_food")).unwrap();
    assert_eq!(g.credits(ANN), money);
    rest(&mut g, 5.2);
    assert_eq!(g.credits(ANN), money - 15);
    assert!(needs(&mut g).food > 0.9);
    assert!(Ledger::open(disk).unwrap().audit().is_ok());
}

#[test]
fn a_load_over_the_limit_tires_sooner_and_jumps_lower() {
    let high = |kg: u32| {
        let mut g = game();
        let b = &scene()[0];
        g.move_person(ANN, b.out(DVec3::new(-15.0, 0.02, 12.0), DQuat::IDENTITY));
        g.with_fight(|f, _| f.give_supplies_for_test(ANN, kg * 2 / 3));
        rest(&mut g, 1.0);
        let run = FootInput { move_dir: DVec3::NEG_Z, run: true, ..Default::default() };
        hands(&mut g, 2.0, run);
        let breath = needs(&mut g).stamina;
        rest(&mut g, 1.0);
        let (floor, up) = (foot(&g).pos, foot(&g).up());
        let mut top = 0.0f64;
        for i in 0..30 {
            g.step(|_, _| Control::Foot(FootInput { jump: i == 0, ..Default::default() }));
            top = top.max((foot(&g).pos - floor).dot(up));
        }
        (1.0 - breath, top)
    };
    let (light, heavy) = (high(0), high(48));
    println!("tired and jumped: {light:?} light, {heavy:?} heavy");
    assert!(heavy.0 > light.0 * 1.5, "{heavy:?} {light:?}");
    assert!(light.1 > 0.3 && heavy.1 < light.1 * 0.85, "{heavy:?} {light:?}");
}

#[test]
fn a_hard_turn_puts_out_who_wears_heavy_plates_sooner_by_what_the_locker_says() {
    let cat = Catalogue::builtin();
    let holds = |plates: bool| {
        let mut g = game();
        if plates {
            wear(&mut g, Maker::Ostrell, Weight::Heavy, &[PieceSlot::Helmet, PieceSlot::Chest, PieceSlot::Arms, PieceSlot::Legs]);
        }
        let shown = g.fighting().unwrap().kit_of(ANN).unwrap().worn.totals(&cat.armour, 0.0).turn;
        let out = |g: &mut G, pull: f64| {
            g.with_fight(|f, _| {
                f.needs_mut(ANN).unwrap().grey = 0.0;
                (0..1_800).for_each(|_| f.strain(ANN, pull));
            });
            !matches!(life(g), Life::Up)
        };
        let most = (0..200).map(|i| f64::from(i) * 0.1).take_while(|p| !out(&mut g, *p)).last().unwrap();
        (most, shown)
    };
    let (bare, plated) = (holds(false), holds(true));
    println!("{bare:?} {plated:?}");
    assert!(plated.1 < bare.1 - 0.5);
    assert!(((bare.0 - plated.0) - (bare.1 - plated.1)).abs() < 0.15, "{bare:?} {plated:?}");
}

#[test]
fn a_powered_suit_runs_down_outside_and_fills_up_indoors() {
    let mut g = open(&MemoryStorage::new(), false);
    let all: Vec<_> = PieceSlot::ALL.into_iter().filter(|s| !matches!(s, PieceSlot::Skin | PieceSlot::Pressure)).collect();
    wear(&mut g, Maker::Ostrell, Weight::Powered, &all);
    let cell = |g: &G| g.fighting().unwrap().kit_of(ANN).unwrap().worn.cell;
    assert!(g.fighting().unwrap().kit_of(ANN).unwrap().worn.powered());
    g.with_fight(|f, _| f.kit_for_test(ANN).worn.cell = 100.0);
    outside(&mut g);
    let was = cell(&g);
    rest(&mut g, 5.0);
    assert!(cell(&g) < was, "{} then {was}", cell(&g));
    g.with_fight(|f, _| f.kit_for_test(ANN).worn.cell = 0.01);
    rest(&mut g, 3.0);
    assert!(!g.fighting().unwrap().kit_of(ANN).unwrap().worn.can_walk(), "flat");
    go(&mut g, "corrin_hangar/hangar");
    rest(&mut g, 5.0);
    assert!(cell(&g) > 20.0 && g.fighting().unwrap().kit_of(ANN).unwrap().worn.can_walk(), "{}", cell(&g));
    assert!(card(&mut g).unwrap().cell.is_some());
}

#[test]
fn hunger_is_kept_and_people_from_before_it_start_well_fed() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk, true);
    g.with_fight(|f, _| f.needs_mut(ANN).unwrap().food = 0.4);
    rest(&mut g, 1.0);
    g.save();
    drop(g);
    let mut g = open(&disk, true);
    assert!((needs(&mut g).food - 0.4).abs() < 0.01, "{:?}", needs(&mut g));
    let old: tl_body::Needs = Default::default();
    assert_eq!((old.food, old.water, old.stamina, old.core), (1.0, 1.0, 1.0, 0.0));
}

#[test]
fn without_the_preview_nobody_is_hungry_cold_or_short_of_breath() {
    let mut g = open(&MemoryStorage::new(), false);
    go(&mut g, "wild/frozen_sea");
    rest(&mut g, 20.0);
    let n = needs(&mut g);
    assert_eq!((n.core, n.dose, n.food), (0.0, 0.0, 1.0));
    assert!(!card(&mut g).is_some_and(|c| c.on));
    let target = ship(&g);
    assert!(ask(&mut g, Action::Fight(FightAction::Eat { target, point: "term_kitchen".into() })).is_err());
}
