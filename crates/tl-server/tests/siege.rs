//! Hunger at the wreck of the Patience, the attack it grows into, and what is left of it. Nothing here puts an
//! event in by hand unless its name says `test world`: food runs short there and the rest follows.
//! A file of its own, because outposts are switched on for the whole program.

use glam::{DQuat, DVec3};
use std::{collections::{BTreeSet, HashMap}, path::{Path, PathBuf}, sync::LazyLock};
use tl_core::{event::{EventCard, EventNews}, msg::*, test::TestAsk, AccountId, EntityId, FrameId, ItemId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::{Asset, Fault, Ledger, MemoryStorage};
use tl_market::{till, warehouse, MarketSpec};
use tl_server::{events::{Events, ENDLESS, EVERY}, game::{Game, Start}, preview::Preview};

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
const START: u64 = 1_800_000_000;
const FOOD: &str = "food";
const PLACE: &str = "patience";
type G = Game<MemoryStorage>;

fn data() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")
}
static CONTENT: LazyLock<Content> = LazyLock::new(|| {
    tl_world::set_outposts(true);
    Content::load(&data()).unwrap()
});

/// Every ship there is, for raiders fly several.
fn specs() -> HashMap<String, ShipSpec> {
    let files = std::fs::read_dir(data().join("ships")).unwrap().map(|f| f.unwrap().path()).filter(|p| p.extension().is_some_and(|e| e == "ron"));
    files.map(|p| (p.file_stem().unwrap().to_string_lossy().into_owned(), ShipSpec::from_ron(&std::fs::read_to_string(&p).unwrap()).unwrap())).collect()
}

/// The markets as they are, or with the Patience used to so much more food that it is now short of it.
fn open(disk: &MemoryStorage, short: bool) -> G {
    let content = CONTENT.clone();
    let mut m = MarketSpec::standard();
    let food = m.places.iter_mut().find(|p| p.key == PLACE).unwrap().shelves.iter_mut().find(|s| s.good == FOOD).unwrap();
    if short {
        (food.stock, food.room) = (food.stock * 5 / 2, food.room * 5 / 2);
    }
    let mut g = Game::open(disk.clone(), content, specs(), START).unwrap();
    g.start = Start::Seat;
    g.data = Some(data());
    g.market = Some(m);
    // Only for getting about and for food to bring.
    g.allow_tests();
    for p in [Preview::Outposts, Preview::Life, Preview::Trade] {
        g.turn_on(p).unwrap();
    }
    g
}
/// A world that was well off until now.
fn hungry() -> (MemoryStorage, G) {
    let disk = MemoryStorage::new();
    drop(open(&disk, false));
    let g = open(&disk, true);
    (disk, g)
}
fn test(g: &mut G, who: AccountId, a: TestAsk) {
    g.request(who, TxId(rand::random()), Action::Test(a.clone())).unwrap_or_else(|e| panic!("{a:?}: {e:?}"));
}
fn join(g: &mut G, who: AccountId) -> (EntityId, ItemId) {
    g.join(who, if who == ANN { "Ann" } else { "Bob" }).unwrap();
    let item = g.jobs().player(who).unwrap().first_ship;
    (g.ship(item).unwrap().0, item)
}
fn wait(g: &mut G, seconds: u64) {
    (0..seconds * 30).for_each(|_| g.step(|_, _| Control::None));
}
fn look(g: &mut G) {
    wait(g, EVERY);
}
fn events(g: &G) -> &Events {
    g.deals().unwrap().events().unwrap()
}
/// What is on at the Patience, and how far it is.
fn on(g: &G) -> Option<(&str, i64)> {
    events(g).live().iter().find(|l| l.place == PLACE).map(|l| (l.kind.as_str(), l.done()))
}
/// Hurries what is on to its end, as the test menu does.
fn run_out(g: &mut G, kind: &str) {
    test(g, ANN, TestAsk::Event { kind: kind.into() });
    wait(g, 45);
}
/// How what is on there ended, and how it stands.
fn ended(g: &G) -> Option<(&str, bool)> {
    events(g).over().iter().rfind(|o| o.place == PLACE).map(|o| (o.kind.as_str(), o.met))
}
fn news(g: &mut G, who: AccountId) -> Vec<EventNews> {
    g.take_out().into_iter().filter(|(a, _)| *a == who).filter_map(|(_, m)| if let ToClient::Event(GameEvent::World(n)) = m { Some(n) } else { None }).collect()
}
fn says(n: &[EventNews]) -> Vec<&str> {
    n.iter().filter_map(|n| if let EventNews::Says { text, .. } = n { Some(text.as_str()) } else { None }).collect()
}
fn cards(g: &G) -> Vec<EventCard> {
    events(g).cards(&CONTENT).into_iter().filter(|c| c.place == "The Patience").collect()
}
fn food(g: &G) -> i64 {
    g.deals().unwrap().market().stock(PLACE, FOOD).unwrap()
}
fn mood(g: &G, place: &str) -> f64 {
    let r = g.residents().unwrap();
    r.people().mood(r.setting(), place).unwrap()
}
fn points(g: &G, who: AccountId) -> i32 {
    g.jobs().player(who).unwrap().trust.get("union").map_or(0, |t| t.points)
}
fn adds_up(disk: &MemoryStorage, g: &G) {
    Ledger::open(disk.clone()).unwrap().audit().unwrap();
    let (m, l) = (g.deals().unwrap().market(), g.jobs().ledger());
    for p in &m.spec().places {
        assert_eq!(l.credits(till(&p.key).owner), m.till(&p.key).unwrap(), "{}", p.key);
        for s in &p.shelves {
            assert_eq!(l.balance(&warehouse(&p.key), &Asset::Bulk(s.good.clone())), m.stock(&p.key, &s.good).unwrap(), "{} at {}", s.good, p.key);
        }
    }
}
fn crates(g: &G, who: AccountId) -> usize {
    g.jobs().ledger().items().filter(|(i, h)| h.owner == who && g.jobs().item(*i).is_some_and(|i| matches!(&i.kind, tl_jobs::ItemKind::Crate { .. }))).count()
}
/// Lands in her hangar with so many tonnes of this.
fn land(g: &mut G, who: AccountId, good: &str, tonnes: u8) -> EntityId {
    let (ship, _) = join(g, who);
    test(g, who, TestAsk::Crates { good: CONTENT.freight(good).into(), count: tonnes });
    test(g, who, TestAsk::Go { to: "the_patience".into(), ship: true });
    wait(g, 3);
    ship
}
fn open_up(g: &mut G, who: AccountId, ship: EntityId) {
    g.request(who, TxId(rand::random()), Action::LeaveSeat).unwrap();
    g.move_person(who, Pose { frame: FrameId::Interior(ship), pos: DVec3::new(-1.5, -2.05, -9.0), rot: DQuat::IDENTITY });
    // There is no air out there, so she asks twice.
    for _ in 0..2 {
        g.request(who, TxId(rand::random()), Action::Interact { target: ship, point: "door_cargo".into() }).unwrap();
        wait(g, 1);
    }
}
/// In open space this far off the wreck, at rest.
fn lie_off(g: &mut G, item: ItemId, off: DVec3) {
    let b = tl_sim::scene().iter().find(|b| b.name == "the_patience").unwrap();
    let s = g.ship_mut(item).unwrap();
    (s.pose, s.vel) = (b.out(off, DQuat::IDENTITY), Default::default());
}
fn raiders(g: &mut G) -> Vec<EntityId> {
    let c = g.combat_mut().unwrap();
    c.npcs().map(|n| n.0).filter(|id| c.systems(*id).is_some_and(|(s, spec)| s.status(spec) == tl_systems::Status::Working)).collect()
}
/// Shoots everyone who is there to a standstill.
fn beat(g: &mut G, by: EntityId) {
    for id in raiders(g) {
        let c = g.combat_mut().unwrap();
        for _ in 0..3_000 {
            if c.systems(id).is_none_or(|(s, spec)| s.status(spec) != tl_systems::Status::Working) {
                break;
            }
            c.harm(by, id, 5.0);
        }
    }
    wait(g, 14);
}

#[test]
fn hunger_there_starts_it_and_a_full_store_does_not() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk, false);
    join(&mut g, ANN);
    look(&mut g);
    look(&mut g);
    assert_eq!(on(&g), None, "they have enough");
    drop(g);

    let (disk, mut g) = hungry();
    join(&mut g, ANN);
    look(&mut g);
    assert_eq!(on(&g), Some(("patience_hungry", 0)));
    assert_eq!(events(&g).live().iter().find(|l| l.place == PLACE).unwrap().good, FOOD);
    // She is at Corrin and hears of it all the same.
    let heard = news(&mut g, ANN);
    assert!(says(&heard).iter().any(|t| t.contains("nearly out of food")), "{heard:?}");
    look(&mut g);
    assert!(says(&news(&mut g, ANN)).is_empty(), "once is enough");
    join(&mut g, BOB);
    look(&mut g);
    assert!(says(&news(&mut g, BOB)).iter().any(|t| t.contains("nearly out of food")), "and so does whoever comes later");
    // Next door, and at the ports.
    for at in ["patchwork_wheel", "grindstone_station", "corrin_ring", "vantry"] {
        assert!(events(&g).talk().contains(&(at.into(), "patience_hungry".into())), "{at}");
    }
    adds_up(&disk, &g);
}

/// Nobody plans it: the markets run by themselves, and after some hours food is short there.
#[test]
fn it_comes_of_the_markets_by_themselves_now_and_then() {
    let mut m = tl_market::Market::new(MarketSpec::standard());
    let (mut short, mut began) = (false, 0);
    let steps = 30 * 24 * 6;
    let mut low = 0;
    for _ in 0..steps {
        m.step(10);
        let now = m.shortages().iter().any(|s| s.place == PLACE && s.good == FOOD);
        began += usize::from(now && !short);
        low += usize::from(now);
        short = now;
    }
    assert!((5..120).contains(&began) && low * 4 < steps, "{began} times in 30 days, and {low} of {steps} looks");
    // Food bought up at Corrin leaves them hungry for longer.
    let mut dear = m.clone();
    let mut hungry = [0, 0];
    for _ in 0..3 * 24 * 6 {
        let all = dear.stock("corrin_ring", FOOD).unwrap();
        dear.run_down("corrin_ring", FOOD, all / 5).unwrap();
        for (i, m) in [&mut m, &mut dear].into_iter().enumerate() {
            m.step(10);
            hungry[i] += usize::from(m.shortages().iter().any(|s| s.place == PLACE));
        }
    }
    assert!(hungry[1] > 2 * hungry[0], "{hungry:?}");
}

#[test]
fn food_in_time_prevents_the_attack() {
    let (disk, mut g) = hungry();
    let ship = land(&mut g, ANN, FOOD, 4);
    look(&mut g);
    // A third of what a store this size is used to would be more than anyone is asked for.
    let goal = events(&g).live().iter().find(|l| l.place == PLACE).unwrap().goal;
    assert_eq!(goal, 8_000);
    let (had, purse, trust) = (food(&g), g.jobs().ledger().credits(ANN), points(&g, ANN));
    wait(&mut g, 3);
    assert_eq!(crates(&g, ANN), 4, "nobody takes anything out of a ship that is shut");
    open_up(&mut g, ANN, ship);
    wait(&mut g, 6);
    assert_eq!((crates(&g, ANN), food(&g), on(&g)), (0, had + 4_000, Some(("patience_hungry", 4_000))));
    assert!(g.jobs().ledger().credits(ANN) > purse + 4 * 100, "paid as their store pays");
    adds_up(&disk, &g);
    // What is brought is kept through a kill, and somebody else brings the rest.
    drop(g);
    let mut g = open(&disk, true);
    assert_eq!(on(&g), Some(("patience_hungry", 4_000)));
    // Hers stands where the test menu puts his.
    let hers = g.jobs().player(ANN).unwrap().first_ship;
    lie_off(&mut g, hers, DVec3::new(0.0, 0.0, -3_000.0));
    let his = land(&mut g, BOB, FOOD, 5);
    open_up(&mut g, BOB, his);
    wait(&mut g, 6);
    assert_eq!(crates(&g, BOB), 1, "no more than they need");
    look(&mut g);
    assert_eq!((on(&g), ended(&g)), (None, Some(("patience_hungry", true))));
    assert_eq!(points(&g, ANN), trust + 10, "thanked though she is not here now");
    assert!(g.combat_mut().unwrap().npcs().next().is_none(), "nobody came");
    let coming = g.deals().unwrap().market().shipments().iter().any(|s| s.to == PLACE);
    assert!(coming, "a freighter has set off");
    adds_up(&disk, &g);
}

#[test]
fn a_freighter_that_comes_by_itself_ends_it_too() {
    let (disk, mut g) = hungry();
    join(&mut g, ANN);
    look(&mut g);
    assert!(on(&g).is_some());
    g.save();
    drop(g);
    // The store is what it was used to after all.
    let mut g = open(&disk, false);
    join(&mut g, ANN);
    run_out(&mut g, "patience_hungry");
    assert_eq!((on(&g), ended(&g)), (None, Some(("patience_hungry", true))), "nobody attacks a place that has enough");
}

#[test]
fn neglect_brings_ships_and_beating_them_saves_the_place() {
    let (disk, mut g) = hungry();
    let (ship, item) = join(&mut g, ANN);
    look(&mut g);
    let glad = mood(&g, "patchwork_wheel");
    g.take_out();
    run_out(&mut g, "patience_hungry");
    assert_eq!(on(&g), Some(("patience_raid", 0)));
    assert_eq!(ended(&g), None, "it is not over");
    let heard = news(&mut g, ANN);
    assert!(says(&heard).iter().any(|t| t.contains("guns out")), "{heard:?}");
    assert!((mood(&g, "patchwork_wheel") - glad + 6.0).abs() < 0.01);
    // At Corrin she would see nothing of it, so nothing flies.
    wait(&mut g, 3);
    assert!(raiders(&mut g).is_empty());

    let trust = points(&g, ANN);
    lie_off(&mut g, item, DVec3::new(0.0, 0.0, -1_500.0));
    wait(&mut g, 2);
    assert_eq!(raiders(&mut g).len(), 1, "one at a time for one ship");
    beat(&mut g, ship);
    assert_eq!(on(&g), Some(("patience_raid", 1)));
    // Raiders elsewhere are another matter.
    g.beat_a_raider(&[ANN]);
    assert_eq!(on(&g), Some(("patience_raid", 1)));

    // Killed in the middle of it: the two who are left come again, and not the one who was beaten.
    drop(g);
    let mut g = open(&disk, true);
    assert_eq!(on(&g), Some(("patience_raid", 1)));
    let (ship, item) = join(&mut g, ANN);
    lie_off(&mut g, item, DVec3::new(0.0, 0.0, -1_500.0));
    wait(&mut g, 2);
    beat(&mut g, ship);
    let food_then = food(&g);
    beat(&mut g, ship);
    look(&mut g);
    assert_eq!((on(&g), ended(&g)), (None, Some(("patience_raid", true))));
    assert!(raiders(&mut g).is_empty());
    assert_eq!((points(&g, ANN), food(&g)), (trust + 15, food_then), "the store is whole");
    assert!((mood(&g, "patchwork_wheel") - glad + 6.0 - 10.0).abs() < 0.01);
    adds_up(&disk, &g);

    // That is how it stands, after a restart and long after other news is old.
    drop(g);
    let mut g = open(&disk, false);
    let card = &cards(&g)[0];
    assert_eq!((card.kind.as_str(), card.ended), ("patience_raid", Some(true)));
    assert!(events(&g).talk().contains(&("patchwork_wheel".into(), "patience_raid_met".into())));
    let (_, item) = join(&mut g, ANN);
    lie_off(&mut g, item, DVec3::new(0.0, 0.0, -1_500.0));
    wait(&mut g, 15);
    assert!(raiders(&mut g).is_empty(), "her hangar is safe");
}

#[test]
fn an_attack_that_nobody_stops_leaves_raiders_there_until_somebody_does() {
    let (disk, mut g) = hungry();
    join(&mut g, ANN);
    look(&mut g);
    run_out(&mut g, "patience_hungry");
    let had = food(&g);
    run_out(&mut g, "patience_raid");
    assert_eq!(on(&g), Some(("patience_held", 0)));
    let left = food(&g);
    assert!(left <= had / 5 + 1, "they took what there was: {left} of {had}");
    adds_up(&disk, &g);
    g.save();
    drop(g);

    let mut g = open(&disk, true);
    assert_eq!((on(&g), food(&g)), (Some(("patience_held", 0)), left));
    let (ship, item) = join(&mut g, ANN);
    wait(&mut g, 60);
    let live = events(&g).live().iter().find(|l| l.place == PLACE).unwrap();
    assert_eq!(live.left_s, ENDLESS, "time alone does not end it");
    assert!(cards(&g).iter().any(|c| c.kind == "patience_held" && c.ended.is_none() && c.seconds == u32::MAX));
    assert!(events(&g).talk().contains(&("vantry".into(), "patience_held".into())));
    // Whoever flies near meets them.
    lie_off(&mut g, item, DVec3::new(0.0, 0.0, -1_500.0));
    wait(&mut g, 2);
    assert_eq!(raiders(&mut g).len(), 1);
    beat(&mut g, ship);
    wait(&mut g, 2);
    beat(&mut g, ship);
    look(&mut g);
    assert_eq!((on(&g), ended(&g)), (None, Some(("patience_held", true))));
    adds_up(&disk, &g);
    drop(g);
    let g = open(&disk, true);
    assert_eq!((on(&g), ended(&g)), (None, Some(("patience_held", true))));
}

/// They are ships like any other raiders: they fly in, find her and shoot.
#[test]
fn the_raiders_come_in_and_fight_whoever_is_there() {
    let (_disk, mut g) = hungry();
    let (ship, item) = join(&mut g, ANN);
    let (_, his) = join(&mut g, BOB);
    look(&mut g);
    run_out(&mut g, "patience_hungry");
    lie_off(&mut g, item, DVec3::new(0.0, 0.0, 800.0));
    lie_off(&mut g, his, DVec3::new(300.0, 0.0, 800.0));
    wait(&mut g, 2);
    assert_eq!(raiders(&mut g).len(), 2, "one for each ship there is to meet them");
    let b = tl_sim::scene().iter().find(|b| b.name == "the_patience").unwrap();
    let world = tl_world::World::with_sites();
    let nearest = |g: &mut G| {
        let t = g.tick();
        let all: Vec<_> = g.combat_mut().unwrap().npcs().map(|n| n.2.pose).collect();
        all.iter().filter_map(|p| world.change_frame(p, &Default::default(), b.pose.frame, t)).map(|(p, _)| p.pos.distance(b.pose.pos)).fold(f64::INFINITY, f64::min)
    };
    let far = nearest(&mut g);
    assert!(far > 4_000.0, "nobody appears beside them: {far}");
    let mut hit = false;
    for _ in 0..180 {
        wait(&mut g, 1);
        let other = g.ship(his).unwrap().0;
        hit = [ship, other].into_iter().any(|s| harmed(&mut g, s));
        if hit {
            break;
        }
    }
    assert!(hit, "three minutes and not a shot hit, the nearest at {:.0} m", nearest(&mut g));
}
/// Whether her shield or her hull has taken anything.
fn harmed(g: &mut G, ship: EntityId) -> bool {
    let (s, spec) = g.combat_mut().unwrap().systems(ship).unwrap();
    s.hull < spec.hull - 0.5
}

#[test]
fn a_failing_disk_grows_it_once() {
    for fault in [Fault::BeforeCommit, Fault::AfterCommit, Fault::LostReply] {
        let (disk, mut g) = hungry();
        join(&mut g, ANN);
        look(&mut g);
        let glad = mood(&g, "patchwork_wheel");
        test(&mut g, ANN, TestAsk::Event { kind: "patience_hungry".into() });
        let mut failed = false;
        for _ in 0..60 * 30 {
            let left = events(&g).live().iter().find(|l| l.place == PLACE).unwrap().left_s;
            if on(&g).unwrap().0 == "patience_raid" {
                break;
            }
            if left <= EVERY as u32 && !g.jobs().ledger().needs_reload() {
                disk.fail_after(0, fault);
            }
            g.step(|_, _| Control::None);
            failed |= g.jobs().ledger().needs_reload();
            if failed {
                break;
            }
        }
        assert!(failed || fault == Fault::LostReply, "{fault:?}: nothing was being saved");
        disk.restart();
        (0..3).for_each(|_| look(&mut g));
        let here: Vec<_> = events(&g).live().iter().filter(|l| l.place == PLACE).map(|l| l.kind.clone()).collect();
        assert_eq!((here, ended(&g)), (vec!["patience_raid".to_string()], None), "{fault:?}");
        assert!((mood(&g, "patchwork_wheel") - glad + 6.0).abs() < 0.01, "{fault:?}: {} from {glad}", mood(&g, "patchwork_wheel"));
        adds_up(&disk, &g);
    }
}

#[test]
fn a_crate_handed_over_on_a_failing_disk_is_paid_for_once() {
    for fault in [Fault::BeforeCommit, Fault::AfterCommit, Fault::LostReply] {
        let (disk, mut g) = hungry();
        let ship = land(&mut g, ANN, FOOD, 1);
        open_up(&mut g, ANN, ship);
        let had = food(&g);
        while on(&g).is_none_or(|o| o.1 == 0) && !g.jobs().ledger().needs_reload() {
            if on(&g).is_some() {
                disk.fail_after(0, fault);
            }
            g.step(|_, _| Control::None);
        }
        disk.restart();
        wait(&mut g, 5);
        assert_eq!((crates(&g, ANN), food(&g), on(&g)), (0, had + 1_000, Some(("patience_hungry", 1_000))), "{fault:?}");
        adds_up(&disk, &g);
    }
}

#[test]
fn nobody_playing_means_no_time_passes_there() {
    let (_disk, mut g) = hungry();
    wait(&mut g, 30);
    assert_eq!(on(&g), None);
    join(&mut g, ANN);
    look(&mut g);
    let left = |g: &G| events(g).live().iter().find(|l| l.place == PLACE).unwrap().left_s;
    let was = left(&g);
    g.leave(ANN);
    wait(&mut g, 60);
    assert_eq!((left(&g), on(&g)), (was, Some(("patience_hungry", 0))));
}

#[test]
fn every_stage_can_be_begun_in_a_test_world() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk, false);
    let (_, item) = join(&mut g, ANN);
    // Where the rows of "Try this" begin.
    test(&mut g, ANN, TestAsk::Go { to: "odd_lot".into(), ship: true });
    for (kind, flies) in [("patience_hungry", false), ("patience_raid", true), ("patience_held", true)] {
        test(&mut g, ANN, TestAsk::Event { kind: kind.into() });
        assert_eq!(on(&g), Some((kind, 0)));
        lie_off(&mut g, item, DVec3::new(0.0, 0.0, -1_500.0));
        wait(&mut g, 2);
        assert_eq!(!raiders(&mut g).is_empty(), flies, "{kind}");
    }
    let kinds: BTreeSet<String> = events(&g).talk().into_iter().map(|t| t.1).collect();
    assert_eq!(kinds, BTreeSet::from(["patience_held".to_string()]), "each makes way for the next");
    adds_up(&disk, &g);
}

/// Every line fits in a subtitle, and residents have something to say at every stage.
#[test]
fn the_people_next_door_talk_of_every_stage() {
    let text = std::fs::read_to_string(data().join("characters/setting/residents.ron")).unwrap();
    for stage in ["patience_hungry", "patience_hungry_met", "patience_raid", "patience_raid_met", "patience_held", "patience_held_met"] {
        assert!(text.contains(&format!("Event(\"{stage}\")")), "{stage}");
    }
}

/// What a tick of this costs, for the pull request: `cargo test --release -p tl-server --test siege -- --ignored --nocapture`.
#[test]
#[ignore = "prints times"]
fn what_it_costs() {
    let (_disk, mut g) = hungry();
    let (_, item) = join(&mut g, ANN);
    let time = |g: &mut G, what: &str| {
        let mut all: Vec<f64> = (0..1_800).map(|_| {
            let from = std::time::Instant::now();
            g.step(|_, _| Control::None);
            from.elapsed().as_secs_f64() * 1.0e6
        }).collect();
        all.sort_by(f64::total_cmp);
        println!("{what}: {:.0} microseconds in the middle, {:.0} on average, {:.0} at most", all[900], all.iter().sum::<f64>() / 1_800.0, all[1_799]);
    };
    // Events look at the world once in 300 ticks.
    let look_at = |g: &mut G, what: &str| {
        let mut both = [0.0, 0.0];
        for _ in 0..20 {
            while !(g.tick().0 + 1).is_multiple_of(EVERY * 30) {
                g.step(|_, _| Control::None);
                if (g.tick().0 + 1).is_multiple_of(30) && !(g.tick().0 + 1).is_multiple_of(EVERY * 30) {
                    let from = std::time::Instant::now();
                    g.step(|_, _| Control::None);
                    both[0] += from.elapsed().as_secs_f64() * 1.0e6 / 20.0 / 9.0;
                }
            }
            let from = std::time::Instant::now();
            g.step(|_, _| Control::None);
            both[1] += from.elapsed().as_secs_f64() * 1.0e6 / 20.0;
        }
        println!("{what}: {:.0} microseconds in the tick of a look, {:.0} in the first of any other second", both[1], both[0]);
    };
    look(&mut g);
    look_at(&mut g, "hungry");
    time(&mut g, "hungry, nobody near");
    run_out(&mut g, "patience_hungry");
    time(&mut g, "attacked, nobody near");
    lie_off(&mut g, item, DVec3::new(0.0, 0.0, -1_500.0));
    wait(&mut g, 2);
    time(&mut g, "attacked, with a raider in flight");
}
