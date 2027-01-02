//! The Dray & Sons hand tool in the real game, with the network left out.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{fight::FightAction, msg::*, test::TestAsk, person::{Limb, ToolHead}, tool::*, AccountId, EntityId, FrameId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_foot::{FootInput, FootState};
use tl_jobs::Content;
use tl_ledger::{Ledger, MemoryStorage, Place};
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_sim::{scene, Own};

const ANN: AccountId = AccountId(3000);
const BOB: AccountId = AccountId(3001);
/// The floor of the Tern's hold.
const DECK: f64 = -2.05;
type G = Game<MemoryStorage>;

fn open(disk: &MemoryStorage, trade: bool) -> G {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut g = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_000_000).unwrap();
    g.allow_tests();
    g.start = Start::Flat;
    g.turn_on(Preview::Fight).unwrap();
    g.turn_on(Preview::Combat).unwrap();
    if trade {
        g.market = Some(tl_market::MarketSpec::standard());
        g.turn_on(Preview::Trade).unwrap();
    }
    g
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
fn ship(g: &G) -> EntityId {
    g.ship(g.jobs().player(ANN).unwrap().first_ship).unwrap().0
}
fn stand(g: &mut G, who: AccountId, x: f64, z: f64) {
    let at = Pose { frame: FrameId::Interior(ship(g)), pos: DVec3::new(x, DECK, z), rot: DQuat::IDENTITY };
    g.move_person(who, at);
}
/// Ann and Bob in the hold of her ship, he in front of her.
fn two(disk: &MemoryStorage, trade: bool) -> G {
    let mut g = open(disk, trade);
    for (who, name) in [(ANN, "Ann"), (BOB, "Bob")] {
        g.join(who, name).unwrap();
    }
    stand(&mut g, ANN, 0.0, 0.0);
    stand(&mut g, BOB, 0.0, -1.4);
    rest(&mut g, 20);
    g.take_out();
    g
}
fn rest(g: &mut G, ticks: u32) {
    (0..ticks).for_each(|_| g.step(|_, _| Control::None));
}
/// Ann points her tool at a place for this long. Returns what she was told.
fn point(g: &mut G, head: ToolHead, at: DVec3, trigger: bool, seconds: f64) -> Vec<ToolNews> {
    for _ in 0..(seconds * 30.0).round() as u32 {
        let me = foot(g, ANN);
        let eye = me.pos + me.up() * (me.height - 0.12);
        let d = (me.basis.inverse() * (at - eye)).normalize();
        let (yaw, pitch) = ((-d.x).atan2(-d.z), d.y.asin());
        let input = FootInput { yaw: me.last_input_yaw + yaw - me.look_yaw, pitch: me.last_input_pitch + pitch - me.look_pitch, tool: Some(head), trigger, ..Default::default() };
        g.step(|who, _| if who == ANN { Control::Foot(input) } else { Control::None });
    }
    heard(g, ANN)
}
fn heard(g: &mut G, who: AccountId) -> Vec<ToolNews> {
    let mine = g.take_out().into_iter().filter(|(a, _)| *a == who);
    mine.filter_map(|(_, m)| if let ToClient::Event(GameEvent::Tool(n)) = m { Some(n) } else { None }).collect()
}
fn refused(news: &[ToolNews]) -> Option<ToolNo> {
    news.iter().find_map(|n| if let ToolNews::Refused { why } = n { Some(*why) } else { None })
}
fn reading(news: Vec<ToolNews>) -> Option<Reading> {
    news.into_iter().find_map(|n| if let ToolNews::Read(r) = n { Some(r) } else { None })
}
fn chest(g: &G, who: AccountId) -> DVec3 {
    let f = foot(g, who);
    f.pos + f.up() * 1.2
}
fn ask(g: &mut G, who: AccountId, a: Action) -> Result<(), Refusal> {
    g.request(who, TxId(rand::random()), a)
}
/// A crate of Ann's that stands loose on the floor of the hold, and nothing else of hers.
fn loose(g: &mut G, good: &str, x: f64, z: f64) -> EntityId {
    ask(g, ANN, Action::Test(TestAsk::Crates { good: good.into(), count: 1 })).unwrap();
    rest(g, 2);
    let (id, at) = g.crates().crates().map(|(id, c)| (id, c.pose)).last().unwrap();
    g.move_person(ANN, Pose { pos: DVec3::new(0.0, DECK, at.pos.z), ..at });
    rest(g, 2);
    ask(g, ANN, Action::PickUp { item: id }).unwrap();
    stand(g, ANN, x, z + 1.0);
    rest(g, 2);
    let to = Pose { frame: at.frame, pos: DVec3::new(x, DECK, z), rot: DQuat::IDENTITY };
    ask(g, ANN, Action::Place { pose: to, strap: false }).unwrap();
    g.take_out();
    id
}
fn at(g: &G, id: EntityId) -> Pose {
    g.crates().floating(id).map_or_else(|| g.crates().get(id).unwrap().pose, |f| f.pose)
}
fn books(g: &G) -> Vec<(tl_core::ItemId, tl_ledger::Holder)> {
    let mut all: Vec<_> = g.jobs().ledger().items().map(|(i, h)| (i, h.clone())).collect();
    all.sort_by_key(|(i, _)| *i);
    all
}
/// How many crates have a body, and how many are in the books.
fn count(g: &G) -> (usize, usize) {
    (g.crates().crates().count(), g.jobs().ledger().items().count())
}
/// Somewhere ahead of Ann and up, where a beam would bring a crate.
fn up() -> DVec3 {
    DVec3::new(0.0, DECK + 1.3, -3.0)
}

#[test]
fn the_beam_lifts_a_crate_and_sets_it_down_and_the_books_never_change_count() {
    let disk = MemoryStorage::new();
    let mut g = two(&disk, false);
    stand(&mut g, BOB, 1.8, 1.5);
    let id = loose(&mut g, "cold_medicine", 0.0, -2.2);
    stand(&mut g, ANN, 0.0, 0.0);
    let (before, n) = (books(&g), count(&g));
    let low = at(&g, id).pos + DVec3::Y * 0.3;
    let news = point(&mut g, ToolHead::Beam, low, false, 0.5);
    assert!(news.contains(&ToolNews::Aim { on: Some(ToolAt::Crate(id)), no: None }), "{news:?}");
    let news = point(&mut g, ToolHead::Beam, low, true, 0.6);
    let me = crate::id(&g, ANN);
    assert!(news.contains(&ToolNews::Beam { who: me, on: Some(id) }), "{news:?}");
    point(&mut g, ToolHead::Beam, up(), true, 2.0);
    assert!(at(&g, id).pos.y > DECK + 0.6, "it came up: {:?}", at(&g, id));
    assert!(g.crates().solid().any(|(_, b)| b.at.distance(at(&g, id).pos) < 0.5), "nobody walks through it");
    assert_eq!(count(&g), n);
    // Everybody sees where it is, and that Ann carries nothing in her arms.
    let seen = g.snapshot(BOB).unwrap().0.entities;
    assert!(seen.iter().any(|e| e.id == id && e.pose.pos.distance(at(&g, id).pos) < 0.02), "Bob sees it float");
    assert!(seen.iter().find(|e| e.id == me).unwrap().person.unwrap().carrying.is_none());
    // Nobody else may take it meanwhile.
    assert!(ask(&mut g, BOB, Action::PickUp { item: id }).is_err());
    let news = point(&mut g, ToolHead::Beam, up(), false, 0.3);
    assert!(news.contains(&ToolNews::Beam { who: me, on: None }), "{news:?}");
    assert!((at(&g, id).pos.y - DECK).abs() < 0.05 && g.crates().floating(id).is_none(), "back on the floor");
    assert_eq!(books(&g), before);
    assert!(Ledger::open(disk).unwrap().audit().is_ok());
}

#[test]
fn the_beam_leaves_alone_what_is_too_heavy_strapped_or_not_ones_own() {
    let disk = MemoryStorage::new();
    let mut g = two(&disk, false);
    stand(&mut g, BOB, 1.8, 1.5);
    let id = loose(&mut g, "cold_medicine", 0.0, -2.2);
    stand(&mut g, ANN, 0.0, 0.0);
    let low = at(&g, id).pos + DVec3::Y * 0.3;
    // Bob has no right to it.
    let input = |g: &G, at: DVec3| {
        let me = foot(g, BOB);
        let d = (me.basis.inverse() * (at - me.pos - me.up() * (me.height - 0.12))).normalize();
        FootInput { yaw: me.last_input_yaw + (-d.x).atan2(-d.z) - me.look_yaw, pitch: me.last_input_pitch + d.y.asin() - me.look_pitch, tool: Some(ToolHead::Beam), trigger: true, ..Default::default() }
    };
    stand(&mut g, BOB, 1.2, -0.5);
    for _ in 0..30 {
        let i = input(&g, low);
        g.step(|who, _| if who == BOB { Control::Foot(i) } else { Control::None });
    }
    assert_eq!(refused(&heard(&mut g, BOB)), Some(ToolNo::NotYours));
    assert!(g.crates().floating(id).is_none());
    // Strapped down it stays.
    ask(&mut g, ANN, Action::PickUp { item: id }).unwrap();
    let bay = Pose { frame: at(&g, id).frame, pos: DVec3::new(0.0, DECK, -2.2), rot: DQuat::IDENTITY };
    ask(&mut g, ANN, Action::Place { pose: bay, strap: true }).unwrap();
    let to = at(&g, id).pos;
    stand(&mut g, ANN, 0.0, to.z);
    rest(&mut g, 5);
    assert_eq!(refused(&point(&mut g, ToolHead::Beam, to + DVec3::Y * 0.3, true, 1.0)), Some(ToolNo::Strapped));
    assert!(g.crates().floating(id).is_none());
    // A tonne is for cranes.
    ask(&mut g, ANN, Action::Test(TestAsk::EmptyHold)).unwrap();
    rest(&mut g, 2);
    ask(&mut g, ANN, Action::Test(TestAsk::Crates { good: "food_tonne".into(), count: 1 })).unwrap();
    rest(&mut g, 2);
    let (big, pose) = g.crates().crates().map(|(i, c)| (i, c.pose)).next().unwrap();
    stand(&mut g, ANN, 0.0, pose.pos.z);
    rest(&mut g, 5);
    let news = point(&mut g, ToolHead::Beam, pose.pos + DVec3::Y * 0.6, true, 1.0);
    assert!(refused(&news) == Some(ToolNo::TooHeavy), "{news:?} {pose:?} {:?}", foot(&g, ANN));
    assert!(g.crates().floating(big).is_none());
}

#[test]
fn a_crate_in_a_beam_goes_through_neither_hull_nor_people() {
    let mut g = two(&MemoryStorage::new(), false);
    stand(&mut g, BOB, 1.8, 1.5);
    let id = loose(&mut g, "cold_medicine", 0.0, -2.2);
    stand(&mut g, ANN, 0.0, 0.0);
    let low = at(&g, id).pos + DVec3::Y * 0.3;
    point(&mut g, ToolHead::Beam, low, true, 0.6);
    point(&mut g, ToolHead::Beam, up(), true, 1.5);
    assert!(g.crates().floating(id).is_some());
    // Swung about wildly, it never leaves the hold.
    for to in [DVec3::new(9.0, -1.0, -1.0), DVec3::new(-9.0, -1.0, -1.0), DVec3::new(0.0, 9.0, -3.0), DVec3::new(0.0, -9.0, -3.0), DVec3::new(0.5, -1.0, -9.0)] {
        for _ in 0..10 {
            point(&mut g, ToolHead::Beam, to, true, 0.1);
            let p = at(&g, id).pos;
            assert!(p.x.abs() < 2.45 && p.y > DECK - 0.02 && p.y < 0.1 && p.z < 2.3, "{p}");
        }
    }
    // Nor into Bob, who stands where it is wanted.
    if g.crates().floating(id).is_none() {
        let low = at(&g, id).pos + DVec3::Y * 0.3;
        point(&mut g, ToolHead::Beam, low, false, 0.2);
        point(&mut g, ToolHead::Beam, low, true, 0.6);
    }
    point(&mut g, ToolHead::Beam, DVec3::new(-1.6, -0.9, -2.5), true, 2.0);
    assert!(g.crates().floating(id).is_some());
    stand(&mut g, BOB, 0.0, -2.6);
    for _ in 0..40 {
        point(&mut g, ToolHead::Beam, DVec3::new(1.5, -0.9, -2.5), true, 0.1);
        let (p, b) = (at(&g, id).pos + DVec3::Y * 0.3, foot(&g, BOB).pos);
        let off = DVec3::new(p.x - b.x, 0.0, p.z - b.z).length();
        assert!(off > 0.45 || g.crates().floating(id).is_none(), "{off} from him");
    }
    // He has not been pushed anywhere.
    assert!(foot(&g, BOB).pos.distance(DVec3::new(0.0, DECK, -2.6)) < 0.3, "{:?}", foot(&g, BOB).pos);
}

#[test]
fn a_beam_reaches_through_no_wall() {
    let mut g = two(&MemoryStorage::new(), false);
    let id = loose(&mut g, "cold_medicine", 0.0, 1.5);
    // From the engineer's bay, behind a shut door.
    stand(&mut g, ANN, 0.0, 3.6);
    stand(&mut g, BOB, 1.8, -5.0);
    rest(&mut g, 90);
    let low = at(&g, id).pos + DVec3::Y * 0.3;
    let news = point(&mut g, ToolHead::Beam, low, true, 1.0);
    assert!(g.crates().floating(id).is_none() && !news.iter().any(|n| matches!(n, ToolNews::Aim { on: Some(_), .. })), "{news:?}");
}

#[test]
fn a_killed_server_and_someone_who_leaves_lose_no_crate() {
    let disk = MemoryStorage::new();
    let mut g = two(&disk, false);
    stand(&mut g, BOB, 1.8, 1.5);
    let id = loose(&mut g, "cold_medicine", 0.0, -2.2);
    stand(&mut g, ANN, 0.0, 0.0);
    let (before, n) = (books(&g), count(&g));
    let lift = |g: &mut G, id: EntityId| {
        let low = at(g, id).pos + DVec3::Y * 0.3;
        point(g, ToolHead::Beam, low, false, 0.2);
        point(g, ToolHead::Beam, low, true, 0.6);
        point(g, ToolHead::Beam, up(), true, 1.0);
        assert!(g.crates().floating(id).is_some());
    };
    lift(&mut g, id);
    let held: Vec<_> = g.jobs().ledger().items_at(&Place::Hands(ANN)).collect();
    assert_eq!(held.len(), 1);
    // Killed with the crate in the air.
    drop(g);
    let mut g = open(&disk, false);
    assert_eq!(count(&g), n);
    assert_eq!(books(&g), before, "where it was");
    g.join(ANN, "Ann").unwrap();
    stand(&mut g, ANN, 0.0, 0.0);
    rest(&mut g, 10);
    let id = g.crates().crates().next().unwrap().0;
    lift(&mut g, id);
    g.leave(ANN);
    rest(&mut g, 5);
    assert!(g.crates().floating(id).is_none());
    assert_eq!(books(&g), before);
    assert!(Ledger::open(disk).unwrap().audit().is_ok());
}

#[test]
fn a_friends_suit_is_whole_after_ten_seconds_and_not_after_nine() {
    let mut g = two(&MemoryStorage::new(), false);
    let bob = id(&g, BOB);
    g.with_fight(|f, _| f.tear(BOB));
    let to = chest(&g, BOB);
    point(&mut g, ToolHead::Patch, to, false, 0.6);
    let full = g.hand_tool(ANN).unwrap().filler;
    let news = point(&mut g, ToolHead::Patch, to, true, 9.0);
    assert!(g.fighting().unwrap().is_torn(bob), "{news:?}");
    assert!(news.iter().any(|n| matches!(n, ToolNews::Working { done: Some(d) } if *d > 0.8)), "{news:?}");
    let news = point(&mut g, ToolHead::Patch, to, true, 1.1);
    assert!(!g.fighting().unwrap().is_torn(bob));
    assert!(news.contains(&ToolNews::Sealed { on: ToolAt::Person(bob) }), "{news:?}");
    assert_eq!(g.hand_tool(ANN).unwrap().filler, full - 1);
    // Her own, with nobody in front of her.
    g.with_fight(|f, _| f.tear(ANN));
    let (me, away) = (id(&g, ANN), DVec3::new(0.0, -0.5, 9.0));
    point(&mut g, ToolHead::Patch, away, false, 0.3);
    point(&mut g, ToolHead::Patch, away, true, 10.2);
    assert!(!g.fighting().unwrap().is_torn(me));
    // Without filler there is no patch.
    g.with_fight(|f, _| f.tear(BOB));
    g.hand_tool(ANN).unwrap().filler = 0;
    point(&mut g, ToolHead::Patch, to, false, 0.3);
    assert_eq!(refused(&point(&mut g, ToolHead::Patch, to, true, 0.2)), Some(ToolNo::NoFiller));
}

fn hole(g: &mut G, size: f64) -> f64 {
    let ship = ship(g);
    let c = g.combat_mut().unwrap();
    let i = c.systems(ship).unwrap().1.rooms.iter().position(|r| r.name == "hold").unwrap();
    let room = &mut c.systems_mut(ship).unwrap().rooms[i];
    if size > 0.0 {
        room.breach = size;
    }
    room.breach
}

#[test]
fn a_hole_in_the_hull_is_shut_after_fourteen_seconds() {
    let mut g = two(&MemoryStorage::new(), false);
    stand(&mut g, ANN, 1.7, 0.0);
    stand(&mut g, BOB, -1.5, -6.0);
    rest(&mut g, 10);
    hole(&mut g, 0.01);
    let wall = DVec3::new(4.0, DECK + 1.4, 0.0);
    let news = point(&mut g, ToolHead::Patch, wall, false, 0.6);
    let at = ToolAt::Hole(ship(&g));
    assert!(news.contains(&ToolNews::Aim { on: Some(at.clone()), no: None }), "{news:?}");
    let full = g.hand_tool(ANN).unwrap().filler;
    point(&mut g, ToolHead::Patch, wall, true, 13.0);
    assert!(hole(&mut g, 0.0) > 0.0);
    let news = point(&mut g, ToolHead::Patch, wall, true, 1.2);
    assert_eq!(hole(&mut g, 0.0), 0.0, "{news:?}");
    assert!(news.contains(&ToolNews::Sealed { on: at }));
    assert_eq!(g.hand_tool(ANN).unwrap().filler, full - 3);
}

#[test]
fn the_scanner_reads_people_crates_parts_and_ships() {
    let mut g = two(&MemoryStorage::new(), false);
    g.with_fight(|f, h| f.harm_for_test(h, BOB, None, Limb::LeftLeg, 50.0));
    g.with_fight(|f, _| f.tear(BOB));
    let to = chest(&g, BOB);
    point(&mut g, ToolHead::Scan, to, false, 0.5);
    let r = reading(point(&mut g, ToolHead::Scan, to, true, 1.8));
    assert!(matches!(&r, Some(Reading::Person { name, you: false, worst: Some((Limb::LeftLeg, _)), torn: true, life: LifeSeen::Up, .. }) if name == "Bob"), "{r:?}");
    // One pull, one reading.
    assert_eq!(reading(point(&mut g, ToolHead::Scan, to, true, 4.0)), None);

    stand(&mut g, BOB, 1.8, 1.5);
    let id = loose(&mut g, "cold_medicine", 0.0, -2.2);
    stand(&mut g, ANN, 0.0, 0.0);
    let low = at(&g, id).pos + DVec3::Y * 0.3;
    point(&mut g, ToolHead::Scan, low, false, 0.5);
    let r = reading(point(&mut g, ToolHead::Scan, low, true, 1.8));
    assert_eq!(r, Some(Reading::Crate { good: "cold_medicine".into(), kg: 40.0, condition: 1.0, strapped: false, whose: Whose::Yours }));

    // A wall of the ship reads as the ship, and a part as that part.
    hole(&mut g, 0.01);
    let ship = ship(&g);
    let bays: Vec<_> = {
        let (_, spec) = g.combat_mut().unwrap().systems(ship).unwrap();
        spec.bays.iter().filter(|b| b.at.y > DECK && b.at.y < 0.1 && b.at.z > -10.0 && b.at.z < 2.0).map(|b| (b.at, format!("{:?}", b.part))).collect()
    };
    let (mut hull, mut parts) = (false, 0);
    for to in bays.iter().map(|b| b.0).chain([DVec3::new(4.0, -0.3, -5.0), DVec3::new(-4.0, 0.0, -8.5), DVec3::new(0.0, 4.0, -1.0)]) {
        stand(&mut g, ANN, 0.0, to.z);
        rest(&mut g, 3);
        point(&mut g, ToolHead::Scan, to, false, 0.5);
        match reading(point(&mut g, ToolHead::Scan, to, true, 1.8)) {
            Some(Reading::Ship { holes, .. }) => {
                hull = true;
                assert_eq!(holes, 1);
            }
            Some(Reading::Part { health, .. }) => {
                parts += 1;
                assert!(health > 0.99);
            }
            _ => {}
        }
    }
    assert!(hull, "no wall read");
    assert!(parts >= 1 || bays.is_empty(), "{bays:?}");
}

#[test]
fn med_opens_with_trade_stops_blood_and_mends_to_the_field_limit() {
    let mut g = two(&MemoryStorage::new(), false);
    g.with_fight(|f, h| f.harm_for_test(h, BOB, None, Limb::LeftLeg, 50.0));
    let to = chest(&g, BOB);
    point(&mut g, ToolHead::Med, to, false, 0.5);
    assert_eq!(refused(&point(&mut g, ToolHead::Med, to, true, 0.5)), Some(ToolNo::NotOpen));

    let mut g = two(&MemoryStorage::new(), true);
    let to = chest(&g, BOB);
    let news = point(&mut g, ToolHead::Med, to, false, 0.5);
    assert!(news.contains(&ToolNews::Aim { on: None, no: None }) || news.iter().all(|n| !matches!(n, ToolNews::Aim { on: Some(_), .. })), "nobody is hurt: {news:?}");
    g.with_fight(|f, h| f.harm_for_test(h, BOB, None, Limb::LeftLeg, 50.0));
    let body = |g: &G| g.fighting().unwrap().body_of(BOB).unwrap().clone();
    assert!(body(&g).bleed_rate() > 0.0);
    point(&mut g, ToolHead::Med, to, false, 0.3);
    point(&mut g, ToolHead::Med, to, true, 7.0);
    assert!(body(&g).bleed_rate() > 0.0, "not yet");
    point(&mut g, ToolHead::Med, to, true, 1.5);
    assert_eq!(body(&g).bleed_rate(), 0.0);
    let was = body(&g).harm(Limb::LeftLeg);
    point(&mut g, ToolHead::Med, to, true, 2.0);
    let now = body(&g).harm(Limb::LeftLeg);
    assert!(now < was - 2.0 && now > was - 4.0, "slowly: {was} {now}");
    let news = point(&mut g, ToolHead::Med, to, true, 25.0);
    assert_eq!(body(&g).harm(Limb::LeftLeg), 30.0, "no further without a bed");
    assert!(news.iter().any(|n| matches!(n, ToolNews::Aim { no: Some(ToolNo::NeedsBed), .. })), "{news:?}");
}

#[test]
fn charge_falls_comes_back_by_a_socket_and_is_kept() {
    let disk = MemoryStorage::new();
    let mut g = two(&disk, false);
    let to = chest(&g, BOB);
    g.hand_tool(ANN).unwrap().charge = 0.0;
    // A ship whose power is out has nothing to give.
    let item = ship(&g);
    let parts = |g: &mut G, health: f64| g.combat_mut().unwrap().systems_mut(item).unwrap().parts.iter_mut().for_each(|p| p.health = health);
    parts(&mut g, 0.0);
    rest(&mut g, 60);
    let news = point(&mut g, ToolHead::Scan, to, true, 0.6);
    assert_eq!(refused(&news), Some(ToolNo::NoCharge), "{news:?}");
    assert!(news.contains(&ToolNews::Cell { charge: 0.0, filler: 20 }), "{news:?}");
    parts(&mut g, 1.0);
    rest(&mut g, 90);
    let some = g.hand_tool(ANN).unwrap().charge;
    assert!(some > 10.0, "{some}");
    g.hand_tool(ANN).unwrap().filler = 7;
    // With the power off it stays as it is, and is saved now and then.
    parts(&mut g, 0.0);
    rest(&mut g, 30 * 12);
    drop(g);
    let mut g = open(&disk, false);
    g.join(ANN, "Ann").unwrap();
    let kept = g.hand_tool(ANN).unwrap().clone();
    assert!(kept.filler == 7 && (kept.charge - some).abs() < 20.0, "{kept:?}");
}

#[test]
fn forged_numbers_lift_nothing_and_break_nothing() {
    let mut g = two(&MemoryStorage::new(), true);
    stand(&mut g, BOB, 1.8, 1.5);
    let id = loose(&mut g, "cold_medicine", 0.0, -2.2);
    stand(&mut g, ANN, 0.0, 0.0);
    let n = count(&g);
    let low = at(&g, id).pos + DVec3::Y * 0.3;
    point(&mut g, ToolHead::Beam, low, true, 0.8);
    for bad in [f64::NAN, f64::INFINITY, -1e300] {
        for head in [ToolHead::Beam, ToolHead::Patch, ToolHead::Scan, ToolHead::Med, ToolHead::Cutter, ToolHead::Drill] {
            for _ in 0..8 {
                let i = FootInput { yaw: bad, pitch: bad, tool: Some(head), trigger: true, ..Default::default() };
                g.step(|who, _| if who == ANN { Control::Foot(i) } else { Control::None });
            }
        }
        assert!(at(&g, id).pos.is_finite() && foot(&g, ANN).pos.is_finite());
    }
    assert_eq!(count(&g), n);
    // Putting down what nobody holds, and somewhere that is nowhere.
    let nowhere = Pose { frame: FrameId::System, pos: DVec3::splat(f64::NAN), rot: DQuat::IDENTITY };
    assert!(ask(&mut g, ANN, Action::Place { pose: nowhere, strap: true }).is_err());
    assert!(ask(&mut g, ANN, Action::Fight(FightAction::Treat { who: id })).is_err());
    assert_eq!(count(&g), n);
}

#[test]
fn a_crate_strapped_in_from_the_beam_is_in_its_bay() {
    let mut g = two(&MemoryStorage::new(), false);
    stand(&mut g, BOB, 1.8, 1.5);
    let id = loose(&mut g, "cold_medicine", 0.0, -2.2);
    stand(&mut g, ANN, 0.0, 0.0);
    let low = at(&g, id).pos + DVec3::Y * 0.3;
    point(&mut g, ToolHead::Beam, low, true, 0.6);
    let pose = at(&g, id);
    ask(&mut g, ANN, Action::Place { pose, strap: true }).unwrap();
    assert!(g.crates().get(id).unwrap().strapped && g.crates().floating(id).is_none());
    // With the trigger still down, it is not pulled out again.
    let bay = at(&g, id).pos + DVec3::Y * 0.3;
    point(&mut g, ToolHead::Beam, bay, true, 1.0);
    assert!(g.crates().get(id).unwrap().strapped);
}

#[test]
fn in_a_hangar_it_lifts_as_well() {
    let mut g = two(&MemoryStorage::new(), false);
    stand(&mut g, BOB, 1.8, 1.5);
    let id = loose(&mut g, "cold_medicine", 0.0, -2.2);
    ask(&mut g, ANN, Action::PickUp { item: id }).unwrap();
    let b = &scene()[0];
    let floor = |z: f64| b.out(DVec3::new(-15.0, 0.02, z), DQuat::IDENTITY);
    g.move_person(ANN, floor(5.0));
    rest(&mut g, 5);
    ask(&mut g, ANN, Action::Place { pose: floor(3.6), strap: false }).unwrap();
    g.move_person(ANN, floor(6.5));
    rest(&mut g, 10);
    let feet = at(&g, id);
    let low = feet.pos + feet.up() * 0.3;
    let high = feet.pos + feet.up() * 1.5;
    point(&mut g, ToolHead::Beam, low, false, 0.4);
    let news = point(&mut g, ToolHead::Beam, low, true, 0.6);
    point(&mut g, ToolHead::Beam, high, true, 1.5);
    let rose = (at(&g, id).pos - feet.pos).dot(feet.up());
    assert!(rose > 0.6, "{rose} {news:?}");
    point(&mut g, ToolHead::Beam, high, false, 0.2);
    assert!((at(&g, id).pos - feet.pos).dot(feet.up()).abs() < 0.1);
}

/// In free fall too it lifts, and a crate lost to the beam stays aboard, back on the deck.
#[test]
fn someone_taken_out_of_the_ship_leaves_the_crate_aboard() {
    let mut g = two(&MemoryStorage::new(), false);
    stand(&mut g, BOB, 1.8, 1.5);
    let id = loose(&mut g, "cold_medicine", 0.0, -2.2);
    let item = g.jobs().player(ANN).unwrap().first_ship;
    let s = g.ship_mut(item).unwrap();
    s.pose = Pose { frame: FrameId::System, pos: DVec3::new(2.0e10, 3.0e9, 1.0e9), rot: DQuat::from_rotation_y(0.6) };
    s.vel = Default::default();
    stand(&mut g, ANN, 0.0, 0.0);
    rest(&mut g, 5);
    let n = count(&g);
    let low = at(&g, id).pos + DVec3::Y * 0.3;
    point(&mut g, ToolHead::Beam, low, true, 0.6);
    point(&mut g, ToolHead::Beam, up(), true, 1.0);
    assert!(g.crates().floating(id).is_some());
    // Out of the airlock with it: the beam loses what is behind the hull.
    let ship = ship(&g);
    g.move_person(ANN, Pose { frame: FrameId::Beside(ship), pos: DVec3::new(5.0, -2.0, -15.2), rot: DQuat::IDENTITY });
    point(&mut g, ToolHead::Beam, DVec3::new(5.0, -2.0, -25.0), true, 1.0);
    assert!(g.crates().floating(id).is_none());
    let c = g.crates().get(id).unwrap();
    assert!(c.held.is_none() && c.pose.frame == FrameId::Interior(ship), "{c:?}");
    assert_eq!(count(&g), n);
}

/// What the "Hand tool" row of the test menu asks for.
#[test]
fn the_test_menu_tears_a_suit_and_a_hull() {
    let mut g = two(&MemoryStorage::new(), false);
    ask(&mut g, ANN, Action::Test(TestAsk::Tear)).unwrap();
    rest(&mut g, 30);
    let me = id(&g, ANN);
    assert!(g.fighting().unwrap().is_torn(me) && hole(&mut g, 0.0) > 0.0);
    let at = foot(&g, ANN);
    assert!(at.grounded && at.frame == FrameId::Interior(ship(&g)) && (at.pos.y - DECK).abs() < 0.05, "{at:?}");
}
