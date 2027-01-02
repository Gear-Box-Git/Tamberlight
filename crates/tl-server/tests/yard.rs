//! Buying ships, keeping them and bringing them out, without a network.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{deal::*, msg::*, ship::PilotInput, test::TestAsk, AccountId, FrameId, ItemId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_jobs::{ship_id, Content, MOST_SHIPS};
use tl_ledger::{derive_id, Entry, Fault, Holder, MemoryStorage, Place, MINT};
use tl_market::ships::ships;
use tl_world::{Environment, World};
use tl_server::{game::{Game, Start}, preview::Preview};

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
type G = Game<MemoryStorage>;

fn open(disk: &MemoryStorage) -> G {
    open_with(disk, &[Preview::Trade, Preview::Combat, Preview::Wick])
}
fn open_with(disk: &MemoryStorage, on: &[Preview]) -> G {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let files = std::fs::read_dir(data.join("ships")).unwrap().map(|f| f.unwrap().path()).filter(|p| p.extension().is_some_and(|e| e == "ron"));
    let specs: HashMap<_, _> = files.map(|p| (p.file_stem().unwrap().to_string_lossy().into_owned(), ShipSpec::from_ron(&std::fs::read_to_string(&p).unwrap()).unwrap())).collect();
    let mut content = Content::load(&data).unwrap();
    // Work that waits for other work first is offered as well.
    content.jobs.values_mut().filter(|d| d.trial).for_each(|d| d.after = None);
    let mut g = Game::open(disk.clone(), content, specs, 1_000).unwrap();
    g.start = Start::Flat;
    g.market = Some(tl_market::MarketSpec::standard());
    on.iter().for_each(|p| g.turn_on(*p).unwrap());
    g
}
fn join(g: &mut G, who: AccountId, rich: bool) {
    g.join(who, "Someone").unwrap();
    if rich {
        g.give(TxId(rand::random()), &Entry::credits(Holder::wallet(MINT), Holder::wallet(who), 500_000));
    }
    wait(g, 2);
}
fn wait(g: &mut G, ticks: u32) {
    (0..ticks).for_each(|_| g.step(|_, _| Control::None));
}
fn tx(name: &str) -> TxId {
    TxId(derive_id(name, &[]))
}
fn ask(g: &mut G, who: AccountId, name: &str, a: DealAsk) -> Result<(), Refusal> {
    g.request(who, tx(name), Action::Deal(a))
}
fn buy(model: &str) -> DealAsk {
    DealAsk::BuyShip { model: model.into(), at_most: 1_000_000 }
}
fn mine(g: &mut G, who: AccountId) -> Vec<OwnShip> {
    g.take_out();
    g.request(who, TxId(rand::random()), Action::Deal(DealAsk::Ships)).unwrap();
    let news = g.take_out().into_iter().find_map(|(a, m)| if let (true, ToClient::Event(GameEvent::Deal(DealNews::Ships { mine, .. }))) = (a == who, m) { Some(mine) } else { None });
    news.unwrap()
}
fn money(g: &G, who: AccountId) -> i64 {
    g.jobs().ledger().credits(who)
}
fn first(g: &G, who: AccountId) -> ItemId {
    g.jobs().player(who).unwrap().first_ship
}
/// By the lift, clear of the pad.
fn aside(g: &mut G, who: AccountId) {
    g.move_person(who, tl_sim::scene()[0].out(DVec3::new(25.0, 0.1, 3.0), DQuat::IDENTITY));
}

/// Buys one, brings it out, sits down in it and flies it out through the hangar's door.
fn try_out(model: &str, price: i64) {
    let mut g = open(&MemoryStorage::new());
    join(&mut g, ANN, true);
    aside(&mut g, ANN);
    let before = money(&g, ANN);
    ask(&mut g, ANN, model, buy(model)).unwrap();
    ask(&mut g, ANN, model, buy(model)).unwrap(); // the reply was lost
    assert_eq!(before - money(&g, ANN), price);
    let ship = ship_id(tx(model));
    assert!(g.ship(ship).is_none(), "in store");
    ask(&mut g, ANN, "bring", DealAsk::BringShip { ship }).unwrap_or_else(|e| panic!("{model}: {e:?}"));
    wait(&mut g, 60);
    let out: Vec<_> = mine(&mut g, ANN).into_iter().filter(|s| !s.in_store).map(|s| s.ship).collect();
    assert_eq!(out, [ship], "one out at a time");
    let (id, state) = g.ship(ship).unwrap();
    assert!(state.on_ground(), "{model} stands");
    let from = state.pose;
    let cabin = tl_sim::cabin::cabin(model).unwrap();
    let seat = cabin.seats.iter().find(|s| s.name == "seat_pilot").unwrap().pos;
    g.move_person(ANN, Pose { frame: FrameId::Interior(id), pos: seat, rot: DQuat::IDENTITY });
    let sit = |g: &mut G| g.request(ANN, TxId(rand::random()), Action::Interact { target: id, point: "seat_pilot".into() });
    sit(&mut g).unwrap_or_else(|e| panic!("{model}: {e:?}"));
    // Nobody can put her away while someone is in her.
    let tern = first(&g, ANN);
    assert_eq!(ask(&mut g, ANN, "too soon", DealAsk::BringShip { ship: tern }), Err(Refusal::Busy));

    g.request(ANN, TxId(rand::random()), Action::HailTower { station: tl_world::body::CORRIN }).unwrap();
    let steer = |g: &mut G, translate| {
        let input = PilotInput { gear_down: true, lift_engines: translate != DVec3::ZERO, translate, ..Default::default() };
        g.step(|_, _| Control::Pilot(input));
    };
    (0..22 * 30).for_each(|_| steer(&mut g, DVec3::ZERO));
    let mut ahead = 0.0;
    for tick in 0..90 * 30 {
        let s = g.ship(ship).unwrap().1;
        let (off, speed) = (from.rot.inverse() * (s.pose.pos - from.pos), from.rot.inverse() * s.vel.linear);
        ahead = -off.z;
        if ahead > 90.0 {
            break;
        }
        // The Drudge has a metre to spare, over and under together.
        let up = (0.5 - off.y) * 0.4 - speed.y * 0.5;
        let on = if tick > 90 { (4.0 + speed.z) * 0.2 } else { 0.0 };
        steer(&mut g, DVec3::new(0.0, up, -on).clamp(DVec3::splat(-0.5), DVec3::splat(0.5)));
    }
    let hull = g.ship(ship).unwrap().1.hull;
    assert!(ahead > 90.0 && hull > 0.99, "{model}: {ahead:.0} m out, hull {hull:.2}");
}

#[test]
fn every_ship_for_sale_can_be_bought_brought_out_and_flown_out_of_the_hangar() {
    let all = ships();
    std::thread::scope(|s| {
        let tries: Vec<_> = all.iter().map(|r| (&r.model, s.spawn(|| try_out(&r.model, r.price)))).collect();
        let bad: Vec<_> = tries.into_iter().filter_map(|(m, t)| t.join().is_err().then_some(m)).collect();
        assert!(bad.is_empty(), "{bad:?}");
    });
}

#[test]
fn a_ship_like_the_first_one_is_sold_back_but_the_first_never() {
    let mut g = open(&MemoryStorage::new());
    join(&mut g, ANN, true);
    aside(&mut g, ANN);
    ask(&mut g, ANN, "tern", buy("tern")).unwrap();
    let (old, new) = (first(&g, ANN), ship_id(tx("tern")));
    let own = mine(&mut g, ANN);
    let back = |i| own.iter().find(|s| s.ship == i).unwrap().back;
    assert_eq!((back(old), back(new)), (None, Some(66_000)));
}

/// The seller pays for what was bought for her what a dock would, in store and out, and says so beforehand.
#[test]
fn a_ship_sold_with_bought_parts_and_guns_pays_for_those_too() {
    use tl_systems::{Grade, Maker, Part, PartKind, Refit};
    let disk = MemoryStorage::new();
    let mut g = open(&disk);
    join(&mut g, ANN, true);
    aside(&mut g, ANN);
    ask(&mut g, ANN, "wren", buy("wren")).unwrap();
    let (tern, wren) = (first(&g, ANN), ship_id(tx("wren")));
    let back = |g: &mut G| mine(g, ANN).into_iter().find(|s| s.ship == wren).unwrap().back.unwrap();
    let bare = back(&mut g);
    ask(&mut g, ANN, "out", DealAsk::BringShip { ship: wren }).unwrap();
    wait(&mut g, 60);
    let id = g.ship(wren).unwrap().0;
    let seat = tl_sim::cabin::cabin("wren").unwrap().seats.iter().find(|s| s.name == "seat_pilot").unwrap().pos;
    g.move_person(ANN, Pose { frame: FrameId::Interior(id), pos: seat, rot: DQuat::IDENTITY });
    wait(&mut g, 5);
    let size = tl_systems::SystemsSpec::named("wren").unwrap().bay(PartKind::Cooler).size;
    let part = Part { maker: Maker::Calloway, grade: Grade::A, size };
    let before = money(&g, ANN);
    for what in [Refit::Part { kind: PartKind::Cooler, part, fit: true }, Refit::Gun { mount: 0, gun: None }, Refit::Gun { mount: 0, gun: Some((0, 1)) }] {
        g.request(ANN, TxId(rand::random()), Action::Combat(tl_combat::encode(&tl_combat::Ask::Refit(what)))).unwrap();
    }
    let gun = before - money(&g, ANN) - part.price();
    assert!(gun > 0);
    let worth = part.price() * 60 / 100 + gun * 60 / 100;
    assert_eq!(back(&mut g), bare + worth);
    aside(&mut g, ANN);
    ask(&mut g, ANN, "in", DealAsk::BringShip { ship: tern }).unwrap();
    assert_eq!(back(&mut g), bare + worth, "in store as well");
    let before = money(&g, ANN);
    for _ in 0..2 {
        ask(&mut g, ANN, "sold", DealAsk::SellShip { ship: wren, at_least: bare + worth }).unwrap();
        assert_eq!(money(&g, ANN), before + bare + worth, "once");
    }
    drop(g);
    let mut books = tl_ledger::Ledger::open(disk).unwrap();
    assert!(!books.records("ship_systems").unwrap().iter().any(|r| r.0 == format!("{:032x}", wren.0)), "her parts went with her");
}

#[test]
fn a_ship_from_store_is_as_it_was_and_a_restart_changes_nothing() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk);
    join(&mut g, ANN, true);
    aside(&mut g, ANN);
    ask(&mut g, ANN, "wren", buy("wren")).unwrap();
    let (tern, wren) = (first(&g, ANN), ship_id(tx("wren")));
    let s = g.ship_mut(tern).unwrap();
    (s.fuel, s.hull) = (1234.0, 0.5);
    ask(&mut g, ANN, "out", DealAsk::BringShip { ship: wren }).unwrap();
    assert!(g.ship(tern).is_none());
    g.save();
    drop(g);
    let mut g = open(&disk);
    assert!(g.ship(tern).is_none() && g.ship(wren).is_some());
    join(&mut g, ANN, false);
    assert!(g.ship(tern).is_none(), "coming back does not bring it out");
    aside(&mut g, ANN);
    ask(&mut g, ANN, "back", DealAsk::BringShip { ship: tern }).unwrap();
    let s = g.ship(tern).unwrap().1;
    assert_eq!((s.fuel, s.hull), (1234.0, 0.5));
    assert!(g.ship(wren).is_none());
}

#[test]
fn what_the_seller_will_not_do() {
    let mut g = open(&MemoryStorage::new());
    join(&mut g, ANN, true);
    join(&mut g, BOB, false);
    aside(&mut g, ANN);
    assert_eq!(ask(&mut g, BOB, "poor", buy("wren")), Err(Refusal::NotEnoughMoney));
    assert_eq!(ask(&mut g, ANN, "what", buy("patience")), Err(Refusal::Invalid));
    assert_eq!(ask(&mut g, ANN, "dearer", DealAsk::BuyShip { model: "wren".into(), at_most: 10 }), Err(Refusal::PriceMoved));
    ask(&mut g, ANN, "wren", buy("wren")).unwrap();
    let (tern, wren) = (first(&g, ANN), ship_id(tx("wren")));
    assert_eq!(ask(&mut g, BOB, "not his", DealAsk::BringShip { ship: wren }), Err(Refusal::Gone));
    assert_eq!(ask(&mut g, BOB, "nor to sell", DealAsk::SellShip { ship: wren, at_least: 1 }), Err(Refusal::NotAllowed));
    assert_eq!(ask(&mut g, ANN, "the first", DealAsk::SellShip { ship: tern, at_least: 1 }), Err(Refusal::NotAllowed));
    // Cargo stays with her, so she stays too.
    ask(&mut g, ANN, "tea", DealAsk::Buy { good: "tea_and_coffee".into(), crates: 1, at_most: 1_000, aboard: true }).unwrap();
    assert_eq!(ask(&mut g, ANN, "loaded", DealAsk::BringShip { ship: wren }), Err(Refusal::Busy));
    let tea = tl_jobs::bought_id(tx("tea"), 0);
    ask(&mut g, ANN, "sell tea", DealAsk::Sell { items: vec![tea], at_least: 1 }).unwrap();
    // Nor does one appear on top of anybody.
    let under = Pose { pos: g.ship(tern).unwrap().1.pose.pos, ..g.ship(tern).unwrap().1.pose };
    g.move_person(BOB, under);
    assert_eq!(ask(&mut g, ANN, "in the way", DealAsk::BringShip { ship: wren }), Err(Refusal::NoSpace));
    aside(&mut g, BOB);
    // Away on the moon there is no seller.
    g.move_person(ANN, Pose { frame: FrameId::Body(tl_world::body::VANTRY), pos: DVec3::new(18.0, 0.0, 10.0), rot: DQuat::IDENTITY });
    assert_eq!(ask(&mut g, ANN, "far", DealAsk::Ships), Err(Refusal::TooFar));
    aside(&mut g, ANN);
    // And only a ship that stands here can be changed for another.
    g.ship_mut(tern).unwrap().pose.pos += DVec3::Y * 4_000.0;
    wait(&mut g, 2);
    assert_eq!(ask(&mut g, ANN, "she is out", DealAsk::BringShip { ship: wren }), Err(Refusal::NotAllowed));
    let before = money(&g, ANN);
    let back = mine(&mut g, ANN).into_iter().find(|s| s.ship == wren).unwrap().back.unwrap();
    for _ in 0..2 {
        ask(&mut g, ANN, "sold", DealAsk::SellShip { ship: wren, at_least: back }).unwrap();
    }
    assert_eq!(money(&g, ANN), before + back);
    for n in 1..MOST_SHIPS {
        ask(&mut g, ANN, &format!("another {n}"), buy("stray")).unwrap();
    }
    assert_eq!(ask(&mut g, ANN, "one too many", buy("stray")), Err(Refusal::NoSpace));
}

#[test]
fn a_failing_disk_never_loses_or_doubles_a_ship() {
    let ready = |disk: &MemoryStorage| {
        let mut g = open(disk);
        join(&mut g, ANN, true);
        aside(&mut g, ANN);
        g
    };
    let story = |g: &mut G| {
        let _ = ask(g, ANN, "wren", buy("wren"));
        let _ = ask(g, ANN, "out", DealAsk::BringShip { ship: ship_id(tx("wren")) });
    };
    for fault in [Fault::BeforeCommit, Fault::AfterCommit, Fault::LostReply] {
        for n in 0..3 {
            let disk = MemoryStorage::new();
            let mut g = ready(&disk);
            let had = money(&g, ANN);
            disk.fail_after(n, fault);
            story(&mut g);
            drop(g);
            disk.restart();
            let mut g = open(&disk);
            join(&mut g, ANN, false);
            aside(&mut g, ANN);
            story(&mut g);
            let own = mine(&mut g, ANN);
            assert_eq!((own.len(), own.iter().filter(|s| s.in_store).count()), (2, 1), "{fault:?} {n}");
            assert_eq!(had - money(&g, ANN), 46_000);
            assert!(own.iter().all(|s| s.in_store == g.ship(s.ship).is_none()));
            assert!(own.iter().all(|s| s.in_store == (g.jobs().ledger().holder(s.ship).unwrap().place == Place::Store(tl_jobs::SHIP_STORE.into()))));
        }
    }
}

#[test]
fn a_job_too_big_for_the_ship_says_so_and_takes_no_deposit() {
    let mut g = open(&MemoryStorage::new());
    join(&mut g, ANN, true);
    aside(&mut g, ANN);
    g.offer_all_work(true);
    let board = |g: &mut G| {
        g.take_out();
        g.request(ANN, TxId(rand::random()), Action::ListJobs).unwrap();
        let news = g.take_out().into_iter().find_map(|(a, m)| if let (true, ToClient::Event(GameEvent::Jobs { offers, .. })) = (a == ANN, m) { Some(offers) } else { None });
        news.unwrap()
    };
    let late = |o: &JobCard| o.notes.first().is_some_and(|n| n.starts_with("It starts at "));
    assert!(board(&mut g).iter().all(|o| o.notes.is_empty() || late(o)), "the first ship can do them all");
    ask(&mut g, ANN, "stray", buy("stray")).unwrap();
    ask(&mut g, ANN, "out", DealAsk::BringShip { ship: ship_id(tx("stray")) }).unwrap();
    let offers = board(&mut g);
    assert!(offers.iter().any(|o| o.notes.is_empty()), "some need no hold");
    let big: Vec<_> = offers.iter().filter(|o| !o.notes.is_empty() && !late(o)).collect();
    assert!(!big.is_empty());
    let before = money(&g, ANN);
    for o in big.into_iter().take(5) {
        assert!(o.notes[0].starts_with("Your Stray has places for "), "{:?}", o.notes);
        assert_eq!(g.request(ANN, TxId(rand::random()), Action::AcceptJob { offer: o.id }), Err(Refusal::NoSpace), "{}", o.key);
    }
    assert_eq!(money(&g, ANN), before);
    // Goods to buy for a job have to fit as well.
    let tea = offers.iter().find(|o| o.key == "trading_tea_for_the_tea_house").unwrap();
    assert!(tea.notes[0].ends_with("This job has 10."), "{:?}", tea.notes);
}

/// Someone bleeding at Vantry cannot wait for a flight from Corrin, and no pay is worth starting late.
#[test]
fn a_job_in_a_hurry_is_taken_where_it_starts() {
    let mut g = open(&MemoryStorage::new());
    join(&mut g, ANN, true);
    aside(&mut g, ANN);
    g.offer_all_work(true);
    let content = g.jobs().content().clone();
    let (mut here, mut there, mut outposts) = (0, 0, 0);
    for o in g.jobs().offers(ANN) {
        let d = content.def(&o.def).unwrap();
        let Some(minutes) = d.due_minutes.into_iter().chain(d.expires_minutes).min().filter(|m| *m <= 45 && d.trial) else { continue };
        let note = {
            g.take_out();
            g.request(ANN, TxId(rand::random()), Action::ListJobs).unwrap();
            let cards = g.take_out().into_iter().find_map(|(_, m)| if let ToClient::Event(GameEvent::Jobs { offers, .. }) = m { Some(offers) } else { None }).unwrap();
            cards.into_iter().find(|c| c.id == o.id).unwrap().notes
        };
        let start = content.sites[&d.from].station.as_str();
        let outpost = tl_jobs::outposts::named(tl_server::stations::building(start));
        // Ports have a tower and a job board. The others need not, so their jobs can be taken from anywhere.
        let port = outpost.is_none_or(|o| tl_sim::towers().contains(&o.id));
        let name = outpost.map_or("Vantry", |o| o.name);
        if start == "corrin" {
            here += 1;
            assert!(note.is_empty(), "{}: {note:?}", o.def);
        } else if port {
            there += 1;
            assert_eq!(note, [format!("It starts at {name} and has only {minutes} minutes. Take it from a job board there.")], "{}", o.def);
            assert_eq!(g.request(ANN, TxId(rand::random()), Action::AcceptJob { offer: o.id }), Err(Refusal::TooFar), "{}", o.def);
        } else {
            outposts += 1;
            assert_eq!(note, [format!("It starts at {name}, and its {minutes} minutes run from when you take it.")], "{}", o.def);
        }
    }
    assert!(here > 0 && there > 1 && outposts > 0, "{here} {there} {outposts}");
}

#[test]
fn running_dry_is_no_cheap_way_to_fill_up() {
    let mut g = open(&MemoryStorage::new());
    join(&mut g, ANN, true);
    let tern = first(&g, ANN);
    let tow = |g: &mut G| {
        let before = money(g, ANN);
        g.request(ANN, TxId(rand::random()), Action::Say { channel: Channel::Nearby, text: "/tow".into() }).unwrap();
        before - money(g, ANN)
    };
    assert_eq!(tow(&mut g), 150, "her tank is full");
    g.ship_mut(tern).unwrap().fuel = 0.0;
    assert_eq!(tow(&mut g), 150 + 180, "and nine tenths of a tank at the price of the pump");
    assert!(g.ship(tern).unwrap().1.fuel > 0.0);
}

/// To be with friends on another copy of the system. Everything a trader has goes along.
#[test]
fn a_trader_moves_to_another_server_with_ships_in_store_prices_seen_and_a_case_half_solved() {
    let on = [Preview::Trade, Preview::Combat];
    let (from, to) = (MemoryStorage::new(), MemoryStorage::new());
    let mut a = open_with(&from, &on);
    join(&mut a, ANN, true);
    drop(a);
    // The case is only for those who have done the job before it.
    let mut books = tl_ledger::Ledger::open(from.clone()).unwrap();
    let (row, bytes) = books.records("player").unwrap().into_iter().next().unwrap();
    let mut player: serde_json::Value = serde_json::from_slice(&bytes).unwrap();
    player["done"]["surveying_dark_lamps"] = 1.into();
    let records = vec![tl_ledger::RecordChange::put("player", row, serde_json::to_vec(&player).unwrap())];
    books.commit(tl_ledger::Batch { tx: tx("practice"), entries: vec![], records }).unwrap();
    let (mut a, mut b) = (open_with(&from, &on), open_with(&to, &on));
    join(&mut a, ANN, false);
    join(&mut b, BOB, false);
    aside(&mut a, ANN);
    // The Tern goes into store, so what was saved of it still names the pad that the Wren stands on.
    a.save();
    ask(&mut a, ANN, "wren", buy("wren")).unwrap();
    let (tern, wren) = (first(&a, ANN), ship_id(tx("wren")));
    ask(&mut a, ANN, "out", DealAsk::BringShip { ship: wren }).unwrap();
    ask(&mut a, ANN, "look", DealAsk::Shop).unwrap();
    let offer = a.jobs().offers(ANN).into_iter().find(|o| o.def == "investigation_the_missing_lamps").unwrap().id;
    a.request(ANN, tx("case"), Action::AcceptJob { offer }).unwrap();
    wait(&mut a, 60);
    let kinds = ["trader", "job_case"];
    let rows = |disk: &MemoryStorage| {
        let mut l = tl_ledger::Ledger::open(disk.clone()).unwrap();
        kinds.map(|k| l.records(k).unwrap().into_iter().filter(|(k, _)| *k != format!("{:032x}", BOB.0)).collect::<Vec<_>>())
    };
    let money_before = money(&a, ANN);

    let parcel = a.pack(&[ANN], tx("move"), "b").unwrap();
    let sent = kinds.map(|k| parcel.records.iter().filter(|r| r.0 == k).map(|r| (r.1.clone(), r.2.clone())).collect::<Vec<_>>());
    assert!(sent.iter().all(|s| s.len() == 1), "{sent:?}");
    wait(&mut a, 60);
    assert!(rows(&from).iter().all(Vec::is_empty), "nothing of hers is written here again");
    b.unpack(&parcel).unwrap();
    b.unpack(&parcel).unwrap();
    a.delivered(parcel.id).unwrap();
    assert_eq!(rows(&to), sent);

    b.join(ANN, "Ann").unwrap();
    wait(&mut b, 60);
    assert_eq!(rows(&to)[1], sent[1], "whoever did it there did it here");
    assert_eq!(money(&b, ANN), money_before);
    assert!(b.ship(tern).is_none() && b.ship(wren).is_some());
    aside(&mut b, ANN);
    assert_eq!(mine(&mut b, ANN).len(), 2);
    for disk in [&from, &to] {
        tl_ledger::Ledger::open(disk.clone()).unwrap().audit().unwrap();
    }
}

// Rovers

fn my_rovers(g: &mut G, who: AccountId) -> Vec<OwnRover> {
    g.take_out();
    g.request(who, TxId(rand::random()), Action::Deal(DealAsk::Ships)).unwrap();
    g.take_out().into_iter().find_map(|(a, m)| if let (true, ToClient::Event(GameEvent::Deal(DealNews::Ships { my_rovers, .. }))) = (a == who, m) { Some(my_rovers) } else { None }).unwrap()
}
fn with_rovers(disk: &MemoryStorage) -> G {
    open_with(disk, &[Preview::Trade, Preview::Combat, Preview::Wick, Preview::Rovers])
}

#[test]
fn a_rover_is_bought_brought_put_away_and_sold() {
    let disk = MemoryStorage::new();
    let mut g = with_rovers(&disk);
    join(&mut g, ANN, true);
    join(&mut g, BOB, false);
    aside(&mut g, ANN);
    aside(&mut g, BOB);
    let before = money(&g, ANN);
    let buy = |at_most| DealAsk::BuyRover { model: "cob".into(), at_most };
    assert_eq!(ask(&mut g, ANN, "cheap", buy(11_999)), Err(Refusal::PriceMoved));
    assert_eq!(ask(&mut g, ANN, "none", DealAsk::BuyRover { model: "tern".into(), at_most: 1_000_000 }), Err(Refusal::Invalid));
    ask(&mut g, ANN, "buy", buy(12_000)).unwrap();
    ask(&mut g, ANN, "buy", buy(12_000)).unwrap(); // the reply was lost
    assert_eq!(before - money(&g, ANN), 12_000);
    let rover = tl_jobs::rover_id(tx("buy"));
    let listed = |in_store, fetch| OwnRover { rover, model: "cob".into(), in_store, back: 7_200, fetch, loaded: false };
    assert_eq!(my_rovers(&mut g, ANN), [listed(true, 0)]);
    assert!(g.rover(ANN).is_none(), "in store");

    for a in [DealAsk::BringRover { rover }, DealAsk::StoreRover { rover, at_most: 9_999 }, DealAsk::SellRover { rover, at_least: 1 }] {
        assert_eq!(ask(&mut g, BOB, &format!("{a:?}"), a), Err(Refusal::Gone), "not Bob's");
    }
    ask(&mut g, ANN, "bring", DealAsk::BringRover { rover }).unwrap();
    ask(&mut g, ANN, "bring", DealAsk::BringRover { rover }).unwrap();
    assert!(ask(&mut g, ANN, "again", DealAsk::BringRover { rover }).is_err(), "it is out already");
    assert!(ask(&mut g, ANN, "sell out", DealAsk::SellRover { rover, at_least: 1 }).is_err(), "only from store");
    wait(&mut g, 60);
    let (_, s) = g.rover(ANN).unwrap();
    let (s, hangar) = (*s, &tl_sim::scene()[0]);
    assert!(s.asleep && s.pose.up().dot(hangar.pose.up()) > 0.999, "it does not stand: {s:?}");
    assert!(s.pose.pos.distance(hangar.pose.pos) < 60.0);
    assert_eq!(my_rovers(&mut g, ANN), [listed(false, 0)]);

    // It is where it was after a restart, and still one.
    g.save();
    drop(g);
    let mut g = with_rovers(&disk);
    join(&mut g, ANN, false);
    aside(&mut g, ANN);
    wait(&mut g, 10);
    assert!(g.rover(ANN).unwrap().1.pose.pos.distance(s.pose.pos) < 0.05);
    ask(&mut g, ANN, "store", DealAsk::StoreRover { rover, at_most: 0 }).unwrap();
    wait(&mut g, 10);
    assert!(g.rover(ANN).is_none());
    let had = money(&g, ANN);
    assert_eq!(ask(&mut g, ANN, "dear", DealAsk::SellRover { rover, at_least: 7_201 }), Err(Refusal::PriceMoved));
    ask(&mut g, ANN, "sell", DealAsk::SellRover { rover, at_least: 7_200 }).unwrap();
    assert_eq!(money(&g, ANN) - had, 7_200);
    assert!(my_rovers(&mut g, ANN).is_empty());
    g.save();
    drop(g);
    let mut g = with_rovers(&disk);
    join(&mut g, ANN, false);
    wait(&mut g, 10);
    assert!(g.rover(ANN).is_none(), "a sold one came back");
}

#[test]
fn a_rover_left_far_away_is_fetched_for_a_fee() {
    let mut g = with_rovers(&MemoryStorage::new());
    join(&mut g, ANN, true);
    aside(&mut g, ANN);
    ask(&mut g, ANN, "buy", DealAsk::BuyRover { model: "cob".into(), at_most: 12_000 }).unwrap();
    let rover = tl_jobs::rover_id(tx("buy"));
    ask(&mut g, ANN, "bring", DealAsk::BringRover { rover }).unwrap();
    let far = World::tamber();
    let up = DVec3::new(0.3, 0.9, 0.2).normalize();
    let ground = far.body(2).unwrap().radius + far.height(2, up) + 0.3;
    *g.rover_mut(ANN).unwrap() = tl_sim::rover::RoverState::new(Pose { frame: FrameId::Body(2), pos: up * ground, rot: DQuat::from_rotation_arc(DVec3::Y, up) });
    wait(&mut g, 30);
    assert_eq!(my_rovers(&mut g, ANN)[0].fetch, 600);
    let before = money(&g, ANN);
    assert_eq!(ask(&mut g, ANN, "free", DealAsk::StoreRover { rover, at_most: 0 }), Err(Refusal::PriceMoved));
    ask(&mut g, ANN, "fetch", DealAsk::StoreRover { rover, at_most: 600 }).unwrap();
    assert_eq!(before - money(&g, ANN), 600);
    assert!(my_rovers(&mut g, ANN)[0].in_store && g.rover(ANN).is_none());
}

#[test]
fn nobody_buys_a_rover_without_money_or_too_many_or_where_there_are_none() {
    let mut g = with_rovers(&MemoryStorage::new());
    join(&mut g, ANN, true);
    join(&mut g, BOB, false);
    [ANN, BOB].into_iter().for_each(|w| aside(&mut g, w));
    let buy = || DealAsk::BuyRover { model: "cob".into(), at_most: 12_000 };
    assert!(money(&g, BOB) < 12_000);
    assert_eq!(ask(&mut g, BOB, "poor", buy()), Err(Refusal::NotEnoughMoney));
    for n in 0..tl_jobs::MOST_ROVERS {
        ask(&mut g, ANN, &format!("one {n}"), buy()).unwrap();
        wait(&mut g, 60);
    }
    assert_eq!(ask(&mut g, ANN, "one more", buy()), Err(Refusal::NoSpace));
    // They all find room beside one Tern, and none stands in another.
    for n in 0..tl_jobs::MOST_ROVERS {
        ask(&mut g, ANN, &format!("bring {n}"), DealAsk::BringRover { rover: tl_jobs::rover_id(tx(&format!("one {n}"))) }).unwrap();
        wait(&mut g, 60);
    }
    let mut off = open(&MemoryStorage::new());
    join(&mut off, ANN, true);
    aside(&mut off, ANN);
    assert_eq!(ask(&mut off, ANN, "off", buy()), Err(Refusal::Invalid));
}

/// It could not be put away while a crate was on it, and nobody could take the crate off.
#[test]
fn a_loaded_rover_that_went_with_a_ship_comes_back_and_so_does_its_crate() {
    let mut g = with_rovers(&MemoryStorage::new());
    g.allow_tests();
    join(&mut g, ANN, true);
    aside(&mut g, ANN);
    let load = Action::Test(TestAsk::Rover { model: "cob".into(), load: Some("tea_and_coffee".into()) });
    g.request(ANN, tx("loaded"), load).unwrap();
    wait(&mut g, 60);
    let rover = my_rovers(&mut g, ANN)[0].clone();
    assert!(rover.loaded && !rover.in_store);
    let away = |to| DealAsk::StoreRover { rover: rover.rover, at_most: to };
    assert_eq!(ask(&mut g, ANN, "full", away(600)), Err(Refusal::Busy), "it stands there with a crate on");
    let item = first(&g, ANN);
    let ship = g.ship(item).unwrap().0;
    *g.rover_mut(ANN).unwrap() = tl_sim::rover::RoverState::new(Pose { frame: FrameId::Interior(ship), pos: DVec3::new(0.0, -2.0, -6.0), rot: DQuat::IDENTITY });
    assert!(g.store_ship(item, tl_world::body::CORRIN));
    wait(&mut g, 60);
    assert!(g.rover(ANN).is_none());
    assert!(!my_rovers(&mut g, ANN)[0].loaded, "nothing that she could take off");
    ask(&mut g, ANN, "fetch", away(600)).unwrap();
    wait(&mut g, 2);
    assert!(my_rovers(&mut g, ANN)[0].in_store);
    let (_, c) = g.crates().crates().next().expect("the crate is in the world again");
    assert!(c.on.is_none() && c.held.is_none());
    let at = g.jobs().ledger().holder(c.item).unwrap().clone();
    assert_eq!((at.owner, at.place), (ANN, tl_ledger::Place::Site("corrin.freight".into())));
}
