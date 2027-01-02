//! Fighting and the law at awkward moments: leaving, crashing, dying and being arrested in the
//! middle of things. Nothing may be lost or doubled, and prison has one way out.

use glam::{DQuat, DVec3};
use rand::{rngs::StdRng, Rng, SeedableRng};
use std::{collections::{BTreeMap, HashMap}, path::Path};
use tl_core::{fight::*, msg::*, person::Limb, AccountId, EntityId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_foot::{FootInput, FootState};
use tl_jobs::Content;
use tl_law::Crime;
use tl_ledger::{Entry, Fault, Holder, MemoryStorage, MINT};
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_sim::{scene, Own};

const ANN: AccountId = AccountId(2000);
const BOB: AccountId = AccountId(2001);
const NOW: u64 = 1_000_000;
type G = Game<MemoryStorage>;

/// The lodgings over the hall at Corrin, with the gun wall, the wardrobe and the bunks.
fn lodge() -> &'static tl_sim::Built {
    scene().iter().find(|b| b.name == "corrin_hall").unwrap()
}
fn open_at(disk: &MemoryStorage, now: u64) -> G {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut game = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, now).unwrap();
    game.start = Start::Flat;
    game.turn_on(Preview::Fight).unwrap();
    game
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
fn rest(g: &mut G, seconds: f64) {
    for _ in 0..(seconds * 30.0) as u32 {
        g.step(|_, _| Control::None);
    }
}
/// The clock on the wall, which the program moves and not the game.
fn later(g: &mut G, seconds: u64) {
    let now = g.with_fight(|_, h| h.now).unwrap() as u64;
    g.set_now(now + seconds);
}
/// On the floor of the first hangar, `z` metres along its open side.
fn floor(z: f64) -> Pose {
    scene()[0].out(DVec3::new(-15.0, 0.02, z), DQuat::IDENTITY)
}
fn two(disk: &MemoryStorage) -> G {
    let mut g = open_at(disk, NOW);
    for (who, z) in [(ANN, 12.0), (BOB, 5.0)] {
        g.join(who, "Someone").unwrap();
        g.move_person(who, floor(z));
    }
    rest(&mut g, 0.4);
    g
}
fn kill(g: &mut G, on: AccountId, by: Option<AccountId>) {
    g.with_fight(|f, h| f.harm_for_test(h, on, by, Limb::Head, 400.0));
    assert!(g.fighting().unwrap().body_of(on).unwrap().is_dead());
}
fn alive(g: &G, who: AccountId) -> bool {
    g.fighting().unwrap().body_of(who).unwrap().is_up()
}
fn tally(g: &mut G) -> BTreeMap<String, i64> {
    g.with_fight(|f, h| f.tally(h)).unwrap()
}
fn crimes(g: &G, who: AccountId) -> Vec<String> {
    g.fighting().unwrap().record_of(who).crimes.iter().map(|c| c.crime.clone()).collect()
}
/// Ann kills Bob with others looking on, and the guards lock her up.
fn jailed(g: &mut G) {
    g.with_fight(|f, h| {
        f.harm_for_test(h, BOB, Some(ANN), Limb::Chest, 105.0);
        f.take_in_for_test(h, ANN);
    });
    rest(g, 2.0);
    assert!(in_prison(g) && left(g).is_some_and(|s| s > 200), "{:?}", left(g));
}
fn left(g: &mut G) -> Option<i64> {
    g.with_fight(|f, h| f.sentence_left(ANN, h.now)).unwrap()
}
fn in_prison(g: &G) -> bool {
    let p = scene().iter().find(|b| b.name == "hale_prison").unwrap();
    let at = foot(g, ANN);
    at.frame == p.pose.frame && at.pos.distance(p.pose.pos) < 120.0
}

#[test]
fn dying_in_prison_is_no_way_out() {
    let mut g = two(&MemoryStorage::new());
    jailed(&mut g);
    kill(&mut g, ANN, None);
    for _ in 0..90 {
        rest(&mut g, 1.0);
        if alive(&g, ANN) {
            break;
        }
    }
    rest(&mut g, 1.0);
    assert!(alive(&g, ANN) && left(&mut g).is_some() && in_prison(&g), "woke at {:?}", foot(&g, ANN).pose());
}

/// The time also passes while someone is away, and nobody may be left behind in a cell then.
#[test]
fn a_sentence_that_ends_while_away_still_ends_at_home() {
    for restart in [false, true] {
        let disk = MemoryStorage::new();
        let mut g = two(&disk);
        jailed(&mut g);
        g.quit(ANN);
        rest(&mut g, 7.0);
        g.save();
        if restart {
            drop(g);
            g = open_at(&disk, NOW + 3000);
            g.join(BOB, "Bob").unwrap();
        } else {
            later(&mut g, 3000);
        }
        rest(&mut g, 3.0);
        g.join(ANN, "Ann").unwrap();
        rest(&mut g, 3.0);
        assert_eq!(left(&mut g), None);
        assert!(!in_prison(&g), "restart {restart}: free, but still in the cell");
    }
}

/// The server dies after the sentence is saved but before where she stands is.
#[test]
fn a_crash_on_the_way_to_prison_does_not_leave_a_prisoner_at_large() {
    let disk = MemoryStorage::new();
    let mut g = two(&disk);
    g.save();
    jailed(&mut g);
    drop(g);
    let mut g = open_at(&disk, NOW + 60);
    g.join(ANN, "Ann").unwrap();
    rest(&mut g, 3.0);
    assert!(left(&mut g).is_none() || in_prison(&g), "{:?} left, at {:?}", left(&mut g), foot(&g, ANN).pose());
}

#[test]
fn another_crime_never_makes_a_sentence_shorter() {
    let mut g = two(&MemoryStorage::new());
    let take_in = |g: &mut G, crime| {
        g.with_fight(|f, h| {
            f.charge_for_test(h, crime, ANN, BOB);
            f.take_in_for_test(h, ANN);
        });
        left(g).unwrap()
    };
    let murder = take_in(&mut g, Crime::Murder);
    assert!(murder > 800, "{murder}");
    let both = take_in(&mut g, Crime::Assault);
    assert!(both > murder, "{murder} became {both}");
}

#[test]
fn whoever_goes_down_or_to_prison_lets_go_of_their_crate() {
    for prison in [false, true] {
        let mut g = two(&MemoryStorage::new());
        let offer = g.jobs().offers(ANN).into_iter().find(|o| o.def == "first_delivery").unwrap().id;
        g.request(ANN, TxId(1), Action::AcceptJob { offer }).unwrap();
        rest(&mut g, 0.5);
        let (item, at) = g.crates().crates().map(|(id, c)| (id, c.pose)).next().unwrap();
        g.move_person(ANN, at);
        rest(&mut g, 0.7);
        g.request(ANN, TxId(3), Action::PickUp { item }).unwrap();
        rest(&mut g, 0.2);
        let held = |g: &G| g.crates().crates().any(|(_, c)| c.held == Some(ANN));
        assert!(held(&g));
        if prison {
            jailed(&mut g);
        } else {
            g.with_fight(|f, h| f.harm_for_test(h, ANN, None, Limb::Chest, 105.0));
            rest(&mut g, 0.2);
        }
        assert!(!held(&g), "prison {prison}");
        let near = g.crates().crates().next().unwrap().1.pose;
        assert!(near.frame == at.frame && near.pos.distance(at.pos) < 5.0, "prison {prison}: {near:?}");
    }
}

fn at_guns(g: &mut G) -> EntityId {
    let hangar = lodge().place.point("term_guns").unwrap();
    let shop = g.building_named("corrin_hall").unwrap();
    g.move_person(ANN, lodge().out(hangar.at, DQuat::IDENTITY));
    rest(g, 0.1);
    shop
}
fn buy(g: &mut G, target: EntityId, what: &str) -> Result<(), Refusal> {
    ask(g, ANN, FightAction::Buy { target, point: "term_guns".into(), id: what.into(), count: 1 })
}
fn rich(g: &mut G) {
    for who in [ANN, BOB] {
        let from = Holder::wallet(MINT);
        g.give(TxId(rand::random()), &Entry::credits(from, Holder::wallet(who), 1_000_000));
    }
}

/// A request is sent again after a dropped connection, with the same number.
#[test]
fn a_locker_request_sent_twice_counts_once() {
    let mut g = two(&MemoryStorage::new());
    rich(&mut g);
    let shop = at_guns(&mut g);
    let rows = shelf(&mut g, shop);
    let pistols: Vec<_> = rows.iter().filter(|r| r.kind == "gun").take(2).map(|r| r.id.clone()).collect();
    pistols.iter().for_each(|p| buy(&mut g, shop, p).unwrap());
    let guns = |g: &G| g.fighting().unwrap().kit_of(ANN).unwrap().guns.len();
    let had = guns(&g);
    for _ in 0..2 {
        g.request(ANN, TxId(77), Action::Fight(FightAction::Store { gun: 0 })).unwrap();
    }
    assert_eq!(guns(&g), had - 1, "one put away");
    for _ in 0..2 {
        g.request(ANN, TxId(78), Action::Fight(FightAction::Take { stored: 0 })).unwrap();
    }
    assert_eq!(guns(&g), had);
}

fn shelf(g: &mut G, target: EntityId) -> Vec<ShelfRow> {
    g.take_out();
    ask(g, ANN, FightAction::Browse { target, point: "term_guns".into() }).unwrap();
    g.take_out().into_iter().find_map(|(a, m)| match m {
        ToClient::Event(GameEvent::Fight(FightEvent::Shelf { rows, .. })) if a == ANN => Some(rows),
        _ => None,
    }).unwrap()
}

#[test]
fn a_new_blade_does_not_destroy_the_old_one() {
    let mut g = two(&MemoryStorage::new());
    rich(&mut g);
    let shop = at_guns(&mut g);
    let blades: Vec<_> = shelf(&mut g, shop).into_iter().filter(|r| r.kind == "blade").take(2).map(|r| r.id).collect();
    blades.iter().for_each(|b| buy(&mut g, shop, b).unwrap());
    let all = tally(&mut g);
    assert!(blades.iter().all(|b| all.get(&format!("blade {b}")) == Some(&1)), "{all:?}");
    // And back again.
    ask(&mut g, ANN, FightAction::Take { stored: 0 }).unwrap();
    assert_eq!(g.fighting().unwrap().kit_of(ANN).unwrap().blade.as_ref(), Some(&blades[0]));
    assert_eq!(tally(&mut g), all);
}

/// The disk fails at the very moment someone dies, and the server is restarted later.
#[test]
fn a_pack_is_not_lost_when_a_death_cannot_be_saved() {
    let disk = MemoryStorage::new();
    let mut g = two(&disk);
    g.save();
    let had = tally(&mut g);
    disk.fail_after(0, Fault::BeforeCommit);
    kill(&mut g, BOB, None);
    disk.restart();
    assert_eq!(tally(&mut g), had);
    g.save();
    drop(g);
    let mut g = open_at(&disk, NOW + 60);
    assert_eq!(tally(&mut g), had);
}

/// The ship someone died in goes away while they are still playing.
#[test]
fn a_pack_nobody_can_reach_comes_back_without_leaving_the_game() {
    let mut g = two(&MemoryStorage::new());
    let had = tally(&mut g);
    kill(&mut g, BOB, None);
    rest(&mut g, 60.0);
    assert!(alive(&g, BOB));
    let kit = |g: &G| g.fighting().unwrap().kit_of(BOB).unwrap().dressings;
    assert_eq!(kit(&g), 0, "it lies where he fell");
    later(&mut g, 2 * 86_400);
    rest(&mut g, 90.0);
    assert_eq!(kit(&g), 3);
    assert_eq!(tally(&mut g), had);
}

/// Leaving the game before somebody bleeds to death is no way to get away with it.
#[test]
fn a_killer_who_quits_first_is_still_a_killer() {
    let mut g = two(&MemoryStorage::new());
    let cat = AccountId(2002);
    g.join(cat, "Cat").unwrap(); // who sees it
    g.move_person(cat, floor(8.0));
    rest(&mut g, 0.2);
    g.with_fight(|f, h| {
        f.harm_for_test(h, BOB, Some(ANN), Limb::Chest, 105.0);
        f.harm_for_test(h, BOB, Some(ANN), Limb::LeftLeg, 60.0);
    });
    g.quit(ANN);
    rest(&mut g, 6.0);
    assert!(!g.fighting().unwrap().body_of(BOB).unwrap().is_dead(), "too soon for this test");
    for _ in 0..200 {
        rest(&mut g, 1.0);
        if g.fighting().unwrap().body_of(BOB).unwrap().is_dead() {
            break;
        }
    }
    g.join(ANN, "Ann").unwrap();
    assert!(crimes(&g, ANN).iter().any(|c| c == "Murder"), "{:?}", crimes(&g, ANN));
}

/// Twelve people do whatever they like in one hangar for a while: shoot, throw, die, loot, buy,
/// swap, quit and come back, and the server is stopped or killed under them.
#[test]
fn nothing_is_lost_or_doubled_whatever_twelve_people_do() {
    // `SEED=7 TURNS=1500` looks further than there is time for every day.
    let set = |name: &str, usual| std::env::var(name).map_or(usual, |s| s.parse().unwrap());
    chaos(set("SEED", 1), set("TURNS", 400));
}

fn chaos(seed: u64, turns: u64) {
    let mut r = StdRng::seed_from_u64(seed);
    let disk = MemoryStorage::new();
    let all: Vec<_> = (0..12).map(|i| AccountId(3000 + i)).collect();
    let mut now = NOW;
    let mut g = open_at(&disk, now);
    let mut on = vec![false; all.len()];
    let places: Vec<Pose> = ["term_guns", "term_wardrobe"].iter().map(|p| lodge().out(lodge().place.point(p).unwrap().at, DQuat::IDENTITY)).collect();
    // What there should be. Rounds, dressings and things to throw are used up; the rest is for ever.
    let mut have = BTreeMap::new();
    let mut what_happened = BTreeMap::<&str, u32>::new();
    for turn in 0..turns {
        let i = r.random_range(0..all.len());
        let who = all[i];
        let mut bought = false;
        let mut crashed = false;
        let mut did = "step";
        if !on[i] {
            g.join(who, "Someone").unwrap();
            use tl_ledger::{Entry, Holder, MINT};
            g.give(TxId(rand::random()), &Entry::credits(Holder::wallet(MINT), Holder::wallet(who), 20_000));
            g.save(); // Before that, a new player has nothing on the disk, and would only start again.
            on[i] = true;
            did = "join";
        } else {
            let ids: Vec<EntityId> = (0..all.len()).filter(|i| on[*i]).filter_map(|i| Some(g.snapshot(all[i])?.1).and_then(|o| match o { Some(Own::Person { id, .. }) => Some(id), _ => None })).collect();
            let other = ids[r.random_range(0..ids.len())];
            let kit = g.fighting().unwrap().kit_of(who).cloned();
            let tx = TxId(r.random());
            let act = match r.random_range(0..38) {
                0 => { g.quit(who); on[i] = false; did = "quit"; None }
                1 => { g.leave(who); on[i] = false; did = "drop"; None }
                2 | 3 => { g.move_person(who, places[r.random_range(0..2)]); None }
                4 => { g.move_person(who, floor(r.random_range(4.0..13.0))); None }
                5 => { let by = all[r.random_range(0..all.len())]; g.with_fight(|f, h| f.harm_for_test(h, who, Some(by), Limb::Chest, r.random_range(5.0..200.0))); did = "harm"; None }
                6 => Some(FightAction::LetGo),
                7 | 8 => Some(FightAction::Draw { gun: Some(r.random_range(0..3)) }),
                9 => Some(FightAction::Reload { round: [RoundKind::Standard, RoundKind::HardTip, RoundKind::Hot][r.random_range(0..3)] }),
                10 => kit.and_then(|k| k.thrown.iter().find(|(_, n)| **n > 0).map(|(k, _)| k.clone())).map(|kind| FightAction::Throw { kind, dir: DVec3::new(r.random_range(-1.0..1.0), 0.3, -1.0) }),
                11 => Some(FightAction::Treat { who: other }),
                12 | 13 => {
                    let pack = g.fighting().unwrap().others().filter(|o| matches!(o.1, EntityKind::Pack { .. })).map(|o| (o.0, o.2)).next();
                    pack.map(|(id, at)| { g.move_person(who, at); g.step(|_, _| Control::None); FightAction::Search { who: id } })
                }
                14 => Some(FightAction::Store { gun: r.random_range(0..3) }),
                15 | 16 => Some(FightAction::Take { stored: r.random_range(0..6) }),
                17 => kit.and_then(|k| k.stored.iter().find_map(|s| serde_json::to_value(s).ok()?.get("Part")?.as_str().map(String::from))).map(|part| FightAction::FitPart { gun: r.random_range(0..3), part }),
                18 => kit.and_then(|k| k.guns.iter().enumerate().find_map(|(i, g)| Some((i, g.parts.first()?.clone())))).map(|(i, part)| FightAction::RemovePart { gun: i as u8, part }),
                19 => Some(FightAction::TakeOff { slot: ["helmet", "chest", "pressure", "skin", "back"][r.random_range(0..5)].into() }),
                20 | 21 => {
                    // Something from whichever shelf they are at.
                    g.take_out();
                    let shop = r.random_range(0..2);
                    g.move_person(who, places[shop]);
                    g.step(|_, _| Control::None);
                    let point = ["term_guns", "term_wardrobe"][shop].to_string();
                    let target = g.building_named("corrin_hall").unwrap();
                    let _ = g.request(who, TxId(r.random()), Action::Fight(FightAction::Browse { target, point: point.clone() }));
                    let rows = g.take_out().into_iter().find_map(|(a, m)| match m {
                        ToClient::Event(GameEvent::Fight(FightEvent::Shelf { rows, .. })) if a == who => Some(rows),
                        _ => None,
                    });
                    bought = true;
                    rows.filter(|r| !r.is_empty()).map(|mut rows| {
                        // Mostly guns are for sale, and blades and grenades are where things go wrong too.
                        if r.random_bool(0.4) && rows.iter().any(|r| r.kind == "thrown") {
                            rows.retain(|r| r.kind == "thrown" || r.kind == "blade");
                        }
                        rows[r.random_range(0..rows.len())].id.clone()
                    }).map(|id| FightAction::Buy { target, point, id, count: 1 })
                }
                24 | 25 => {
                    // Any gun with any parts, most of which will not fit, and some of which are theirs.
                    g.move_person(who, places[0]);
                    g.step(|_, _| Control::None);
                    let guns = ["ostrell_p9", "dray_courier", "dray_steward"];
                    let parts = ["sight_ring", "sight_window", "muzzle_hider", "handle_cord", "handle_slim"];
                    let from = match r.random_range(0..3) {
                        0 => BuildFrom::Carried(r.random_range(0..3)),
                        1 => BuildFrom::Stored(r.random_range(0..6)),
                        _ => BuildFrom::New(guns[r.random_range(0..3)].into()),
                    };
                    let parts = parts.iter().filter(|_| r.random_bool(0.35)).map(|p| p.to_string()).collect();
                    bought = true;
                    Some(FightAction::Build { target: g.building_named("corrin_hall").unwrap(), point: "term_guns".into(), from, parts, at_most: r.random_range(0..9_000) })
                }
                26 => Some(FightAction::Repack),
                27..=37 => {
                    // Anything from anywhere to anywhere, sometimes by someone standing at a locker.
                    if r.random_bool(0.3) {
                        g.move_person(who, places[r.random_range(0..2)]);
                        g.step(|_, _| Control::None);
                    }
                    g.take_out();
                    let _ = g.request(who, TxId(r.random()), Action::Fight(FightAction::Rummage));
                    let near = g.take_out().into_iter().find_map(|(a, m)| match m {
                        ToClient::Event(GameEvent::Fight(FightEvent::Near { piles })) if a == who => Some(piles),
                        _ => None,
                    }).unwrap_or_default();
                    let pile = near.get(r.random_range(0..near.len().max(1)));
                    let nook = |p: &PileCard| p.who.map_or(Nook::Locker, Nook::Pile);
                    let from = [Nook::Worn, Nook::Worn, Nook::Belt, Nook::Bag, Nook::Bag, pile.map_or(Nook::Bag, nook), pile.map_or(Nook::Worn, nook)][r.random_range(0..7)];
                    let to = [Nook::Worn, Nook::Worn, Nook::Belt, Nook::Bag, Nook::Bag, Nook::Ground, Nook::Locker][r.random_range(0..7)];
                    let kit = kit.unwrap_or_default();
                    let gear: Vec<String> = match from {
                        Nook::Bag => kit.bag.iter().map(|s| match s {
                            tl_server::fight::fighter::Stored::Gun(g) => g.spec.clone(),
                            tl_server::fight::fighter::Stored::Piece(p) => p.id(),
                            tl_server::fight::fighter::Stored::Part(p) | tl_server::fight::fighter::Stored::Blade(p) => p.clone(),
                        }).collect(),
                        _ => pile.map(|p| p.inside.gear.iter().map(|s| s.id.clone()).collect()).unwrap_or_default(),
                    };
                    let mags: Vec<u32> = match from {
                        Nook::Belt => kit.pouch.belt.iter().map(|m| m.count).collect(),
                        Nook::Bag => kit.pouch.pack.iter().map(|m| m.count).collect(),
                        _ => pile.map(|p| p.inside.magazines.iter().map(|m| m.count).collect()).unwrap_or_default(),
                    };
                    let slots = ["helmet", "chest", "arms", "pack", "pressure", "boots"];
                    let what = match r.random_range(0..9) {
                        0 | 1 => Held::Piece { slot: slots[r.random_range(0..6)].into() },
                        2 => kit.guns.first().map_or(Held::Blade, |g| Held::Gun { at: 0, id: g.spec.clone() }),
                        3 => kit.guns.first().and_then(|g| g.parts.first()).map_or(Held::Blade, |p| Held::Fitted { gun: 0, part: p.clone() }),
                        4 => Held::Dressings,
                        5 if !mags.is_empty() => { let at = r.random_range(0..mags.len()); Held::Magazine { at: at as u16, count: mags[at] } }
                        6 => Held::Thrown { id: "ostrell_frag".into() },
                        _ if !gear.is_empty() => { let at = r.random_range(0..gear.len()); Held::Gear { at: at as u16, id: gear[at].clone() } }
                        _ => Held::Supplies,
                    };
                    Some(FightAction::Move { what, from, to, count: r.random_range(1..3), onto: r.random_bool(0.3).then_some(0) })
                }
                22 => { g.with_fight(|f, h| f.take_in_for_test(h, who)); did = "jail"; None }
                _ => {
                    if r.random_range(0..4) == 0 {
                        if r.random_bool(0.5) { g.save(); did = "stop"; } else { did = "crash"; crashed = true; }
                        drop(g);
                        now += r.random_range(10..4000);
                        g = open_at(&disk, now);
                        on.iter_mut().for_each(|o| *o = false);
                    }
                    None
                }
            };
            if let Some(a) = act {
                let name = format!("{a:?}");
                let before = tally(&mut g);
                let first = g.request(who, tx, Action::Fight(a.clone()));
                let once = tally(&mut g);
                if !matches!(a, FightAction::Buy { .. } | FightAction::Build { .. } | FightAction::Throw { .. }) {
                    assert_eq!(before, once, "seed {seed} turn {turn}: {name}");
                }
                // Sent again, as after a dropped connection.
                let _ = g.request(who, tx, Action::Fight(a.clone()));
                if matches!(a, FightAction::Buy { .. } | FightAction::Build { .. } | FightAction::Search { .. } | FightAction::Store { .. } | FightAction::Take { .. } | FightAction::Move { .. } | FightAction::Repack) {
                    assert_eq!(tally(&mut g), once, "seed {seed} turn {turn}: twice {name}");
                }
                did = if first.is_ok() { Box::leak(name.split([' ', '{']).next().unwrap().to_string().into_boxed_str()) } else { "refused" };
                bought &= first.is_ok();
            }
        }
        *what_happened.entry(did).or_default() += 1;
        now += 1;
        g.set_now(now);
        for t in 0..r.random_range(1..20) {
            let aim = |who: AccountId| {
                let i = who.0 as f64;
                Control::Foot(FootInput { gun: GunHold::Aiming, trigger: t % 6 < 3, yaw: i, ..Default::default() })
            };
            g.step(|w, _| aim(w));
        }
        let got = tally(&mut g);
        let used = |k: &str| k == "rounds" || k == "dressings" || k == "supplies" || k.starts_with("thrown");
        for k in have.keys().chain(got.keys()) {
            let (was, is) = (have.get(k).copied().unwrap_or(0), got.get(k).copied().unwrap_or(0));
            let fine = if bought || did == "join" {
                is >= was || used(k)
            } else if used(k) {
                // A crash gives back what was used up since the last save, and nothing else.
                is <= was || crashed
            } else {
                is == was
            };
            assert!(fine, "seed {seed} turn {turn}, {did}: {k} was {was}, is {is}");
        }
        have = got;
    }
    println!("seed {seed}: {what_happened:?}");
    println!("  ends with {have:?}");
}

#[test]
fn part_of_a_powered_suit_lets_its_wearer_shuffle_back_to_a_locker() {
    let mut g = two(&MemoryStorage::new());
    let wardrobe = lodge().place.point("term_wardrobe").unwrap();
    g.move_person(ANN, lodge().out(wardrobe.at, DQuat::IDENTITY));
    rest(&mut g, 0.5);
    let buy = |target| FightAction::Buy { target, point: "term_wardrobe".into(), id: "ostrell_powered_helmet".into(), count: 1 };
    let near = g.sight().look(id(&g, ANN), &[]);
    g.give(TxId(77), &Entry::credits(Holder::wallet(MINT), Holder::wallet(ANN), 1_000_000));
    let said: Vec<_> = near.into_iter().map(|t| ask(&mut g, ANN, buy(t))).collect();
    assert!(said.contains(&Ok(())), "{said:?}");
    g.move_person(ANN, floor(12.0));
    rest(&mut g, 1.0);
    let was = foot(&g, ANN).pos;
    for _ in 0..90 {
        g.step(|w, _| if w == ANN { Control::Foot(FootInput { move_dir: DVec3::X, ..Default::default() }) } else { Control::None });
    }
    let went = foot(&g, ANN).pos.distance(was);
    assert!((0.3..3.0).contains(&went), "{went} m in three seconds");
}
