//! What a client that was tampered with can send and learn.

use glam::{DQuat, DVec3};
use std::{path::Path, time::{Duration, Instant}};
use tl_combat::{decode_all, encode, Tell};
use tl_core::{fight::*, msg::*, deal::*, ship::PilotInput, AccountId, EntityId, FrameId, ItemId, Pose, TxId, Velocity};
use tl_foot::{FootInput, FootState};
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_net::*;
use tl_server::{game::{Game, Start}, host::{Host, HostOptions}, preview::Preview};
use tl_sim::{cabin::ship_spec, scene, Own};

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);

type G = Game<MemoryStorage>;

fn open(start: Start) -> G {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = [("tern".to_string(), ship_spec("tern").unwrap().clone())].into();
    let mut g = Game::open(MemoryStorage::new(), Content::load(&data).unwrap(), ships, 1_000_000).unwrap();
    g.start = start;
    g.market = Some(tl_market::MarketSpec::standard());
    g.data = Some(data);
    g.turn_on(Preview::Trade).unwrap();
    g.turn_on(Preview::Fight).unwrap();
    g
}
fn ask(g: &mut G, action: Action) -> Result<(), Refusal> {
    g.request(ANN, TxId(rand::random()), action)
}
fn foot(g: &G, who: AccountId) -> FootState {
    match g.own_view(who).unwrap().1 {
        Some(Own::Person { state, .. }) => *state,
        other => panic!("{other:?}"),
    }
}
fn walk(g: &mut G, ticks: u32, c: FootInput) {
    (0..ticks).for_each(|_| g.step(|w, _| if w == ANN { Control::Foot(c) } else { Control::None }));
}
/// On the open floor of the first hangar.
fn floor(z: f64) -> Pose {
    scene()[0].out(DVec3::new(-15.0, 0.02, z), DQuat::IDENTITY)
}

/// There is no message that says where somebody is, whom they hurt, what they have or how much is left
/// in a gun. What there is to forge are the numbers in what they ask for.
#[test]
fn net_001_forged_position_damage_money_and_ammo_get_nowhere() {
    let mut g = open(Start::Flat);
    g.join(ANN, "Ann").unwrap();
    let bob = g.join(BOB, "Bob").unwrap();

    // Position: a stride of a kilometre is a stride.
    let run = |way: DVec3| {
        let mut g = open(Start::Flat);
        g.join(ANN, "Ann").unwrap();
        g.move_person(ANN, floor(12.0));
        walk(&mut g, 30, FootInput { move_dir: way, run: true, ..Default::default() });
        foot(&g, ANN).pos
    };
    let honest = run(DVec3::NEG_Z);
    assert!(honest.distance(run(DVec3::NEG_Z * 1_000.0)) < 1.0e-6);
    let wild = run(DVec3::splat(f64::NAN));
    assert!(wild.is_finite() && wild.distance(floor(12.0).pos) < 6.5, "{wild}");
    // Nor is an engine stronger for being asked harder.
    let fly = |throttle: f64, push: f64| {
        let mut g = open(Start::Seat);
        g.join(ANN, "Ann").unwrap();
        g.put_at_controls(ANN).unwrap();
        let ship = g.jobs().player(ANN).unwrap().first_ship;
        let s = g.ship_mut(ship).unwrap();
        s.pose = Pose { frame: FrameId::System, pos: DVec3::new(1.0e8, 2.0e7, 5.0e7), rot: DQuat::IDENTITY };
        let input = PilotInput { throttle, translate: DVec3::X * push, ..Default::default() };
        (0..30).for_each(|_| g.step(|_, _| Control::Pilot(input)));
        g.ship(ship).unwrap().1.pose.pos
    };
    assert!(fly(1.0, 1.0).distance(fly(1.0e9, 1.0e9)) < 1.0e-6);

    // A crate is not put down, or taken up, across the hangar.
    g.move_person(ANN, floor(12.0));
    let offer = g.jobs().offers(ANN).into_iter().find(|o| o.def == "first_delivery").unwrap().id;
    ask(&mut g, Action::AcceptJob { offer }).unwrap();
    let (id, at) = g.crates().crates().map(|(id, c)| (id, c.pose)).next().unwrap();
    g.move_person(ANN, Pose { pos: at.pos + at.rot * DVec3::new(0.0, 0.0, 15.0), ..at });
    assert_eq!(ask(&mut g, Action::PickUp { item: id }), Err(Refusal::TooFar));
    g.move_person(ANN, at);
    ask(&mut g, Action::PickUp { item: id }).unwrap();
    for off in [400.0, f64::NAN, f64::INFINITY] {
        let pose = Pose { pos: at.pos + at.rot * DVec3::X * off, ..at };
        assert!(ask(&mut g, Action::Place { pose, strap: false }).is_err(), "{off}");
        assert_eq!(g.crates().get(id).unwrap().held, Some(ANN));
    }
    assert!(ask(&mut g, Action::Place { pose: at, strap: false }).is_ok());

    // Money: nobody is paid by paying, selling what is not theirs, or naming a price.
    g.move_person(ANN, floor(12.0));
    g.move_person(BOB, floor(10.5));
    g.step(|_, _| Control::None);
    let money = |g: &G| [ANN, BOB].map(|w| g.jobs().ledger().credits(w));
    let (was, bobs) = (money(&g), g.jobs().player(BOB).unwrap().first_ship);
    for deal in [
        DealAsk::Pay { to: bob, amount: -500 },
        DealAsk::Pay { to: bob, amount: i64::MIN },
        DealAsk::Pay { to: bob, amount: i64::MAX },
        DealAsk::Sell { items: vec![bobs], at_least: 1 },
        DealAsk::Sell { items: vec![ItemId(7); 50], at_least: i64::MIN },
        DealAsk::SellShip { ship: bobs, at_least: 0 },
        DealAsk::List { item: bobs, price: 1 },
        DealAsk::Buy { good: "tea".into(), crates: u32::MAX, at_most: -1, aboard: false },
        DealAsk::BuyShip { model: "tern".into(), at_most: i64::MAX },
    ] {
        assert!(ask(&mut g, Action::Deal(deal.clone())).is_err(), "{deal:?}");
        assert_eq!(money(&g), was, "{deal:?}");
    }

    // Damage: a swing or a dressing does not reach across the hangar, and no gun fires that is not in hand.
    g.move_person(BOB, floor(4.0));
    walk(&mut g, 30, FootInput { gun: GunHold::Aiming, trigger: true, ..Default::default() });
    let _ = ask(&mut g, Action::Fight(FightAction::Strike { alive: false }));
    walk(&mut g, 40, FootInput::default());
    let unhurt = |g: &G| {
        let b = g.fighting().unwrap().body_of(BOB).unwrap();
        b.is_up() && b.bleed_rate() == 0.0
    };
    assert!(unhurt(&g));
    assert!(ask(&mut g, Action::Fight(FightAction::Search { who: bob })).is_err());
    assert!(ask(&mut g, Action::Fight(FightAction::Arrest { who: bob })).is_err());

    // Ammunition: every shot takes a round she had, however fast the trigger is pulled and whatever is
    // asked between. Rounds of a kind she has none of do not come from asking for them.
    ask(&mut g, Action::Fight(FightAction::Draw { gun: Some(0) })).unwrap();
    walk(&mut g, 60, FootInput { pitch: 1.2, gun: GunHold::Aiming, ..Default::default() });
    let has = |g: &G| {
        let kit = g.fighting().unwrap().kit_of(ANN).unwrap();
        let spare = kit.pouch.belt.iter().chain(&kit.pouch.pack).map(|m| m.count).sum::<u32>() + kit.pouch.loose.values().sum::<u32>();
        kit.guns.iter().map(|g| g.loaded()).sum::<u32>() + spare
    };
    assert!(ask(&mut g, Action::Fight(FightAction::Draw { gun: Some(200) })).is_err());
    g.take_out();
    let (full, mut fired) = (has(&g), 0);
    for i in 0..1_200 {
        // Any more often and no shot would come between.
        if i % 50 == 0 {
            let _ = ask(&mut g, Action::Fight(FightAction::Reload { round: RoundKind::Hot }));
        }
        walk(&mut g, 1, FootInput { pitch: 1.2, gun: GunHold::Aiming, trigger: i % 2 == 0, ..Default::default() });
        for (w, m) in g.take_out() {
            if let ToClient::Event(GameEvent::Fight(FightEvent::Shots { burst, .. })) = m {
                assert!(w != ANN || burst.round == RoundKind::Standard, "hot rounds came from nowhere");
                fired += if w == ANN { burst.shots.len() as u32 } else { 0 };
            }
        }
    }
    // One in the middle of a reload is in neither place.
    assert!(fired > 5 && fired + has(&g) <= full, "{fired} shots and {} left from {full}", has(&g));
}

/// Everything that reaches a client over the network, in words, with what ship combat packs unpacked.
fn words(e: &ClientEvent) -> String {
    match e {
        ClientEvent::Message(ToClient::Combat(b)) => format!("{:?}", decode_all::<Tell>(b).expect("whatever we send can be read")),
        ClientEvent::Snapshot { snap, own, .. } => format!("{snap:?} {:?}", own.as_ref().and_then(|o| Own::from_bytes(o))),
        ClientEvent::Message(m) => format!("{m:?}"),
        _ => String::new(),
    }
}

/// The real server with real clients. Ann never hears a thing of a raider her ship has not found, of
/// somebody far off or of their ship, until she could see them.
#[test]
fn net_004_nothing_about_an_unseen_enemy_is_ever_on_the_line() {
    let folder = std::env::temp_dir().join(format!("tl-cheats-{:016x}", rand::random::<u64>()));
    let mut host = Host::start(HostOptions {
        history_days: None,
        slow_disk: Duration::ZERO,
        bind: ([127, 0, 0, 1], 0).into(),
        folder: folder.clone(),
        data: Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data"),
        players: 4,
        shards: 1,
        start: Start::Seat,
        previews: [Preview::Combat].into(),
        kind: tl_server::save::Kind::Online,
    })
    .unwrap();
    let address = host.net().local_addr().unwrap().to_string();
    let ids = [0; 2].map(|_| Identity::generate().unwrap());
    let [ann, bob] = [0, 1].map(|i| ids[i].account());
    let mut clients = ids.map(|id| Client::connect(ConnectOptions::new(address.clone(), "Someone", id)).unwrap());
    // Both have to be in before either is moved apart, so what was said until then does not count.
    let mut play = |host: &mut Host, seconds: f64, done: &dyn Fn(&mut Host) -> bool| {
        let (start, mut ticks, mut line) = (Instant::now(), 0.0, Vec::new());
        while start.elapsed().as_secs_f64() < seconds && !done(host) {
            while ticks < start.elapsed().as_secs_f64() {
                host.tick();
                ticks += tl_core::TICK_DT;
            }
            while let Some(e) = clients[0].poll() {
                line.push(words(&e));
            }
            while clients[1].poll().is_some() {}
            std::thread::sleep(Duration::from_millis(4));
        }
        line
    };
    play(&mut host, 20.0, &|h| h.game().has(ann) && h.game().has(bob));
    assert!(host.game().has(ann) && host.game().has(bob), "they never got in");

    let space = Pose { frame: FrameId::System, pos: DVec3::new(1.0e8, 2.0e7, 5.0e7), rot: DQuat::IDENTITY };
    let mut ship = |who, off: f64| {
        let g = host.game();
        g.put_at_controls(who).unwrap();
        let item = g.jobs().player(who).unwrap().first_ship;
        let s = g.ship_mut(item).unwrap();
        (s.pose, s.vel) = (Pose { pos: space.pos + DVec3::X * off, ..space }, Velocity::default());
        (item, g.ship(item).unwrap().0)
    };
    ship(ann, 0.0);
    let (bobs, bobs_ship) = ship(bob, 1.0e6);
    let raider = {
        let mut n = 7_000_000;
        let at = Pose { pos: space.pos + DVec3::Z * 60_000.0, ..space };
        host.game().combat_mut().unwrap().raider(&tl_world::World::tamber(), "scrap", &at, Velocity::default(), &mut || { n += 1; EntityId(n) }).unwrap()
    };
    let body = {
        let g = host.game();
        let Some((_, Some(Own::Ship { .. }))) = g.own_view(bob) else { panic!("Bob is not flying") };
        g.join(bob, "Someone").unwrap()
    };
    play(&mut host, 1.5, &|_| false); // what was on its way
    let hidden = [("the raider", raider), ("Bob's ship", bobs_ship), ("Bob", body)];
    // Ids as they are written in words, whole.
    let about = |line: &[String], id: EntityId| line.iter().filter(|l| l.contains(&format!("{id:?}"))).count();
    let line = play(&mut host, 4.0, &|_| false);
    assert!(line.len() > 50, "only {} messages", line.len());
    for (what, id) in hidden {
        assert_eq!(about(&line, id), 0, "{what}: {:?}", line.iter().find(|l| l.contains(&format!("{id:?}"))));
    }
    // Nor does asking after it tell her that it is there.
    let guess = |id| Action::Combat(encode(&tl_combat::Ask::Target(Some(id))));
    let g = host.game();
    assert_eq!(g.request(ann, TxId(1), guess(raider)), g.request(ann, TxId(2), guess(EntityId(8_888_888))));

    // The same ear hears them at once when they come near.
    host.game().ship_mut(bobs).unwrap().pose.pos = space.pos + DVec3::X * 120.0;
    let mut n = 7_100_000;
    let at = Pose { pos: space.pos + DVec3::Z * 1_500.0, ..space };
    let near = host.game().combat_mut().unwrap().raider(&tl_world::World::tamber(), "scrap", &at, Velocity::default(), &mut || { n += 1; EntityId(n) }).unwrap();
    let line = play(&mut host, 2.0, &|_| false);
    assert!(about(&line, near) > 0 && about(&line, bobs_ship) > 0, "the test is deaf");
    host.stop();
    let _ = std::fs::remove_dir_all(folder);
}
