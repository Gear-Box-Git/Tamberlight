//! Buying ships, keeping them and bringing them out, without a network.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{deal::*, msg::*, paint::Scheme, ship::PilotInput, AccountId, FrameId, ItemId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_jobs::{ship_id, Content, MOST_SHIPS};
use tl_ledger::{derive_id, Entry, Fault, Holder, MemoryStorage, Place, MINT};
use tl_market::ships::ships;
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
    fly_out(&mut g, ship, model);
}

/// Sits down in one that stands in a hangar and flies it out through the door.
fn fly_out(g: &mut G, ship: ItemId, model: &str) {
    let (id, state) = g.ship(ship).unwrap();
    assert!(state.on_ground(), "{model} stands");
    let from = state.pose;
    let cabin = tl_sim::cabin::cabin(model).unwrap();
    let seat = cabin.seats.iter().find(|s| s.name == "seat_pilot").unwrap().pos;
    g.move_person(ANN, Pose { frame: FrameId::Interior(id), pos: seat, rot: DQuat::IDENTITY });
    let sit = |g: &mut G| g.request(ANN, TxId(rand::random()), Action::Interact { target: id, point: "seat_pilot".into() });
    sit(g).unwrap_or_else(|e| panic!("{model}: {e:?}"));
    // Nobody can put her away while someone is in her.
    let tern = first(g, ANN);
    if tern != ship {
        assert_eq!(ask(g, ANN, "too soon", DealAsk::BringShip { ship: tern }), Err(Refusal::Busy));
    }

    g.request(ANN, TxId(rand::random()), Action::HailTower { station: tl_world::body::CORRIN }).unwrap();
    let steer = |g: &mut G, translate| {
        let input = PilotInput { gear_down: true, lift_engines: translate != DVec3::ZERO, translate, ..Default::default() };
        g.step(|_, _| Control::Pilot(input));
    };
    (0..22 * 30).for_each(|_| steer(g, DVec3::ZERO));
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
        steer(g, DVec3::new(0.0, up, -on).clamp(DVec3::splat(-0.5), DVec3::splat(0.5)));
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
    let (mut here, mut there) = (0, 0);
    for o in g.jobs().offers(ANN) {
        let d = content.def(&o.def).unwrap();
        let Some(minutes) = d.due_minutes.into_iter().chain(d.expires_minutes).min().filter(|m| *m <= 45 && d.trial) else { continue };
        let note = {
            g.take_out();
            g.request(ANN, TxId(rand::random()), Action::ListJobs).unwrap();
            let cards = g.take_out().into_iter().find_map(|(_, m)| if let ToClient::Event(GameEvent::Jobs { offers, .. }) = m { Some(offers) } else { None }).unwrap();
            cards.into_iter().find(|c| c.id == o.id).unwrap().notes
        };
        if content.sites[&d.from].station == "corrin" {
            here += 1;
            assert!(note.is_empty(), "{}: {note:?}", o.def);
        } else {
            there += 1;
            assert_eq!(note, [format!("It starts at Vantry and has only {minutes} minutes. Take it from a job board there.")]);
            assert_eq!(g.request(ANN, TxId(rand::random()), Action::AcceptJob { offer: o.id }), Err(Refusal::TooFar), "{}", o.def);
        }
    }
    assert!(here > 0 && there > 0, "{here} {there}");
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

fn sand_and_brick() -> Scheme {
    Scheme { colours: ["brick".into(), "sand".into(), String::new()], wear: 20, number: Some(42) }
}
fn paint(ship: ItemId, paint: Scheme) -> DealAsk {
    DealAsk::PaintShip { ship, paint, at_most: 10_000 }
}

#[test]
fn a_ship_is_painted_once_for_one_price_and_everybody_near_sees_it() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk);
    join(&mut g, ANN, true);
    join(&mut g, BOB, false);
    aside(&mut g, ANN);
    let tern = first(&g, ANN);
    let own = mine(&mut g, ANN).remove(0);
    assert!(own.paint.is_plain());
    let (before, id) = (money(&g, ANN), g.ship(tern).unwrap().0);
    // Bob stands in the same hangar.
    aside(&mut g, BOB);
    wait(&mut g, 60);
    g.take_out();
    for _ in 0..2 {
        ask(&mut g, ANN, "paint", paint(tern, sand_and_brick())).unwrap();
    }
    assert_eq!(before - money(&g, ANN), own.paint_price, "paid once, though the answer was lost");
    let told = |g: &mut G, who| g.take_out().into_iter().filter(|(a, m)| *a == who && *m == ToClient::Event(GameEvent::Painted { ship: id, paint: sand_and_brick() })).count();
    assert_eq!(told(&mut g, BOB), 1);
    assert_eq!(ask(&mut g, ANN, "again", paint(tern, sand_and_brick())), Err(Refusal::Invalid), "she looks like that already");
    // It is hers for good, and whoever comes later sees it at once.
    g.save();
    drop(g);
    let mut g = open(&disk);
    join(&mut g, ANN, false);
    wait(&mut g, 30);
    let seen = g.take_out().into_iter().find_map(|(_, m)| if let ToClient::Spawn { item: Some(i), kind: EntityKind::Ship { paint, .. }, .. } = m { (i == tern).then_some(paint) } else { None });
    assert_eq!(seen, Some(sand_and_brick()));
    aside(&mut g, ANN);
    assert_eq!(mine(&mut g, ANN)[0].paint, sand_and_brick());
    // And back to what Dray made of her.
    ask(&mut g, ANN, "plain", paint(tern, Scheme::default())).unwrap();
    assert!(g.jobs().paint_of(tern).is_plain());
}

#[test]
fn what_the_painter_will_not_do() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk);
    join(&mut g, ANN, true);
    join(&mut g, BOB, false);
    aside(&mut g, ANN);
    aside(&mut g, BOB);
    let (tern, his) = (first(&g, ANN), first(&g, BOB));
    let with = |main: &str| Scheme { colours: [main.into(), String::new(), String::new()], ..Scheme::default() };
    let before = money(&g, ANN);
    assert_eq!(ask(&mut g, ANN, "not hers", paint(his, with("sand"))), Err(Refusal::Gone));
    assert_eq!(ask(&mut g, ANN, "no such", paint(tern, with("invisible"))), Err(Refusal::Invalid));
    assert_eq!(ask(&mut g, ANN, "too long", paint(tern, Scheme { number: Some(1000), ..with("sand") })), Err(Refusal::Invalid));
    assert_eq!(ask(&mut g, ANN, "too worn", paint(tern, Scheme { wear: 101, ..with("sand") })), Err(Refusal::Invalid));
    assert_eq!(ask(&mut g, ANN, "not earned", paint(tern, with("signal_orange"))), Err(Refusal::NotAllowed));
    assert_eq!(ask(&mut g, ANN, "not earned by teaching", paint(tern, with("wingman_white"))), Err(Refusal::NotAllowed));
    assert_eq!(ask(&mut g, ANN, "dearer", DealAsk::PaintShip { ship: tern, paint: with("sand"), at_most: 1 }), Err(Refusal::PriceMoved));
    let all = money(&g, BOB);
    g.give(TxId(7), &Entry::credits(Holder::wallet(BOB), Holder::wallet(MINT), all));
    assert_eq!(ask(&mut g, BOB, "poor", paint(his, with("sand"))), Err(Refusal::NotEnoughMoney));
    g.ship_mut(tern).unwrap().pose.pos += DVec3::Y * 4_000.0;
    wait(&mut g, 2);
    assert_eq!(ask(&mut g, ANN, "she is out", paint(tern, with("sand"))), Err(Refusal::NotAllowed));
    // One in store can be painted without bringing it out.
    ask(&mut g, ANN, "wren", buy("wren")).unwrap();
    let wren = ship_id(tx("wren"));
    let price = mine(&mut g, ANN).into_iter().find(|s| s.ship == wren).unwrap().paint_price;
    ask(&mut g, ANN, "in store", paint(wren, with("sand"))).unwrap();
    assert_eq!(before - money(&g, ANN), 46_000 + price);
    assert!(g.jobs().paint_of(tern).is_plain() && g.jobs().paint_of(wren) == with("sand"));
}

/// Three jobs of any kind, and there is one more colour on the shelf.
#[test]
fn colours_are_earned_by_work() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk);
    join(&mut g, ANN, true);
    drop(g);
    let mut books = tl_ledger::Ledger::open(disk.clone()).unwrap();
    let (row, bytes) = books.records("player").unwrap().into_iter().next().unwrap();
    let mut player: serde_json::Value = serde_json::from_slice(&bytes).unwrap();
    player["done"] = serde_json::json!({ "courier_first": 2, "hauling_first": 1 });
    let records = vec![tl_ledger::RecordChange::put("player", row, serde_json::to_vec(&player).unwrap())];
    books.commit(tl_ledger::Batch { tx: tx("practice"), entries: vec![], records }).unwrap();
    drop(books);
    let mut g = open(&disk);
    join(&mut g, ANN, false);
    aside(&mut g, ANN);
    let tern = first(&g, ANN);
    let orange = Scheme { colours: ["signal_orange".into(), String::new(), String::new()], ..Scheme::default() };
    ask(&mut g, ANN, "orange", paint(tern, orange)).unwrap();
    let green = Scheme { colours: ["forest_green".into(), String::new(), String::new()], ..Scheme::default() };
    assert_eq!(ask(&mut g, ANN, "green", paint(tern, green)), Err(Refusal::NotAllowed), "that one takes six");
}

// SHP-006: cargo, medical and escort fits
fn refit(ship: ItemId, model: &str) -> DealAsk {
    DealAsk::Refit { ship, model: model.into(), at_most: 100_000 }
}
fn seen_model(g: &mut G, item: ItemId) -> Option<String> {
    g.take_out().into_iter().rev().find_map(|(_, m)| if let ToClient::Spawn { item: Some(i), kind: EntityKind::Ship { model, .. }, .. } = m { (i == item).then_some(model) } else { None })
}

#[test]
fn a_tern_is_fitted_out_once_for_one_price_stays_the_same_ship_and_loses_money_going_back() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk);
    join(&mut g, ANN, true);
    join(&mut g, BOB, false);
    aside(&mut g, ANN);
    aside(&mut g, BOB);
    let tern = first(&g, ANN);
    ask(&mut g, ANN, "paint", paint(tern, sand_and_brick())).unwrap();
    g.ship_mut(tern).unwrap().fuel = 9_000.0;
    wait(&mut g, 30);
    let own = mine(&mut g, ANN).remove(0);
    assert_eq!(own.fits.iter().map(|f| (f.model.as_str(), f.price)).collect::<Vec<_>>(), [("tern_cargo", 39_500), ("tern_medical", 43_500), ("tern_escort", 61_500)]);
    let (before, stood) = (money(&g, ANN), g.ship(tern).unwrap().1.pose);
    let mut paid = 0;
    for model in ["tern_escort", "tern_cargo", "tern_medical", "tern"] {
        let price = mine(&mut g, ANN)[0].fits.iter().find(|f| f.model == model).unwrap().price;
        g.take_out();
        for _ in 0..2 {
            ask(&mut g, ANN, model, refit(tern, model)).unwrap_or_else(|e| panic!("{model}: {e:?}"));
        }
        paid += price;
        assert_eq!(before - money(&g, ANN), paid, "{model}: once, though the answer was lost");
        wait(&mut g, 60);
        assert_eq!(seen_model(&mut g, tern).as_deref(), Some(model));
        let (id, state) = g.ship(tern).unwrap();
        assert!(state.on_ground() && state.hull == 1.0 && state.pose.pos.distance(stood.pos) < 0.2, "{model} stands where she stood");
        assert!((state.fuel - 9_000.0).abs() < 50.0, "{model}: no free fuel, {}", state.fuel);
        let (sys, spec) = g.combat_mut().unwrap().systems(id).unwrap();
        assert_eq!((sys.guns.len(), sys.racks.len()), (spec.hardpoints.len(), spec.racks.len()));
        let own = mine(&mut g, ANN).remove(0);
        assert_eq!((own.ship, own.model.as_str(), own.back, &own.paint), (tern, model, None, &sand_and_brick()), "the first ship is never sold, whatever she is");
    }
    assert!(paid > 50_000, "round and round costs {paid}");
    // For good, and the insides with it.
    ask(&mut g, ANN, "for good", refit(tern, "tern_escort")).unwrap();
    g.save();
    drop(g);
    let mut g = open(&disk);
    join(&mut g, ANN, false);
    wait(&mut g, 30);
    assert_eq!(seen_model(&mut g, tern).as_deref(), Some("tern_escort"));
    let id = g.ship(tern).unwrap().0;
    assert_eq!(g.combat_mut().unwrap().systems(id).unwrap().1.racks.len(), 2);
}

#[test]
fn what_the_yard_will_not_refit() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk);
    join(&mut g, ANN, true);
    join(&mut g, BOB, false);
    aside(&mut g, ANN);
    aside(&mut g, BOB);
    let (tern, his) = (first(&g, ANN), first(&g, BOB));
    let before = money(&g, ANN);
    let no = |g: &mut G, name: &str, a: DealAsk, why: Refusal| {
        assert_eq!(ask(g, ANN, name, a), Err(why), "{name}");
        assert_eq!(money(g, ANN), before, "{name}");
        assert_eq!(mine(g, ANN)[0].model, "tern", "{name}");
    };
    no(&mut g, "not hers", refit(his, "tern_escort"), Refusal::Gone);
    no(&mut g, "no such", refit(tern, "tern_gunboat"), Refusal::Invalid);
    no(&mut g, "another ship", refit(tern, "mastiff"), Refusal::Invalid);
    no(&mut g, "the same", refit(tern, "tern"), Refusal::Invalid);
    no(&mut g, "dearer", DealAsk::Refit { ship: tern, model: "tern_escort".into(), at_most: 1 }, Refusal::PriceMoved);
    // Somebody aboard, even a guest.
    let id = g.ship(tern).unwrap().0;
    g.move_person(BOB, Pose { frame: FrameId::Interior(id), pos: DVec3::new(0.0, 0.3, -8.0), rot: DQuat::IDENTITY });
    no(&mut g, "a guest aboard", refit(tern, "tern_escort"), Refusal::Busy);
    aside(&mut g, BOB);
    // Something aboard.
    let hold = Holder::new(ANN, Place::Ship(tern));
    g.give(TxId(8), &Entry::item(Holder::wallet(MINT), hold.clone(), ItemId(77)));
    no(&mut g, "a crate aboard", refit(tern, "tern_cargo"), Refusal::Busy);
    g.give(TxId(9), &Entry::item(hold, Holder::wallet(tl_ledger::SCRAP), ItemId(77)));
    // Shot up: the dock is paid first.
    g.combat_mut().unwrap().systems_mut(id).unwrap().hull *= 0.5;
    no(&mut g, "damaged", refit(tern, "tern_escort"), Refusal::Invalid);
    g.combat_mut().unwrap().renew(id);
    let all = money(&g, BOB);
    g.give(TxId(7), &Entry::credits(Holder::wallet(BOB), Holder::wallet(MINT), all));
    assert_eq!(ask(&mut g, BOB, "poor", refit(his, "tern_cargo")), Err(Refusal::NotEnoughMoney));
    g.ship_mut(tern).unwrap().pose.pos += DVec3::Y * 4_000.0;
    wait(&mut g, 2);
    no(&mut g, "she is out", refit(tern, "tern_escort"), Refusal::NotAllowed);
}

#[test]
fn a_failing_disk_never_takes_money_for_no_refit() {
    for fault in [Fault::BeforeCommit, Fault::AfterCommit, Fault::LostReply] {
        for n in 0..3 {
            let disk = MemoryStorage::new();
            let mut g = open(&disk);
            join(&mut g, ANN, true);
            aside(&mut g, ANN);
            let (had, tern) = (money(&g, ANN), first(&g, ANN));
            disk.fail_after(n, fault);
            let _ = ask(&mut g, ANN, "refit", refit(tern, "tern_medical"));
            drop(g);
            disk.restart();
            let mut g = open(&disk);
            join(&mut g, ANN, false);
            aside(&mut g, ANN);
            let paid = had - money(&g, ANN);
            assert_eq!((paid, mine(&mut g, ANN)[0].model.as_str()), if paid == 0 { (0, "tern") } else { (43_500, "tern_medical") }, "{fault:?} {n}");
            let _ = ask(&mut g, ANN, "refit", refit(tern, "tern_medical"));
            assert_eq!((had - money(&g, ANN), mine(&mut g, ANN)[0].model.as_str()), (43_500, "tern_medical"), "{fault:?} {n}");
            let id = g.ship(tern).unwrap().0;
            assert!(g.combat_mut().unwrap().systems(id).unwrap().1.rooms.iter().any(|r| r.name == "treatment"));
        }
    }
}

#[test]
fn a_bought_tern_sells_for_what_was_put_into_her_and_no_more() {
    let mut g = open(&MemoryStorage::new());
    join(&mut g, ANN, true);
    aside(&mut g, ANN);
    let had = money(&g, ANN);
    ask(&mut g, ANN, "tern", buy("tern")).unwrap();
    let second = ship_id(tx("tern"));
    assert_eq!(ask(&mut g, ANN, "in store", refit(second, "tern_cargo")), Err(Refusal::NotAllowed), "she has to be out");
    ask(&mut g, ANN, "out", DealAsk::BringShip { ship: second }).unwrap();
    wait(&mut g, 60);
    ask(&mut g, ANN, "refit", refit(second, "tern_cargo")).unwrap();
    let back = mine(&mut g, ANN).into_iter().find(|s| s.ship == second).unwrap().back.unwrap();
    assert_eq!(back, (110_000 + 38_000) * 60 / 100);
    let tern = first(&g, ANN);
    ask(&mut g, ANN, "away", DealAsk::BringShip { ship: tern }).unwrap();
    ask(&mut g, ANN, "sell", DealAsk::SellShip { ship: second, at_least: back }).unwrap();
    assert!(had - money(&g, ANN) > 50_000);
}

#[test]
fn every_fit_can_be_flown_out_of_the_hangar() {
    for model in ["tern_cargo", "tern_medical", "tern_escort"] {
        let mut g = open(&MemoryStorage::new());
        join(&mut g, ANN, true);
        aside(&mut g, ANN);
        let tern = first(&g, ANN);
        ask(&mut g, ANN, "refit", refit(tern, model)).unwrap();
        wait(&mut g, 60);
        fly_out(&mut g, tern, model);
    }
}
