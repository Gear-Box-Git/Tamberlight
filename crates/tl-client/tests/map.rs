//! What the map promises, against a real server: the way there, the weather, the law and who is there.

use glam::{DQuat, DVec3};
use std::{collections::{HashMap, HashSet}, path::Path, sync::Once};
use serde_json::{json, Value};
use tl_client::{map, pilot::trips_from, social::Friends, view::View};
use tl_core::{msg::*, ship::{FlightMode, PilotInput}, social::*, test::TestAsk, AccountId, EntityId, FrameId, Pose, Tick, TxId, Velocity, TICK_HZ};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_sim::cabin::ship_spec;
use tl_world::{body, data::Kind, World};

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
const CAT: AccountId = AccountId(1002);
const SHIPS: [&str; 3] = ["tern", "wren", "conger"];
type G = Game<MemoryStorage>;

fn open(more: &[Preview]) -> G {
    static OUTPOSTS: Once = Once::new();
    OUTPOSTS.call_once(|| tl_world::set_outposts(true));
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships: HashMap<String, ShipSpec> = SHIPS.iter().map(|m| (m.to_string(), ship_spec(m).unwrap().clone())).collect();
    let mut g = Game::open(MemoryStorage::new(), Content::load(&data).unwrap(), ships, 1_000).unwrap();
    g.start = Start::Seat;
    for p in more {
        if *p == Preview::Social {
            g.social = Some(tl_social::Rules::load(&data).unwrap());
        }
        g.turn_on(*p).unwrap();
    }
    g
}

fn ask(g: &mut G, who: AccountId, a: Action) {
    g.request(who, TxId(rand()), a).unwrap();
}
fn rand() -> u128 {
    use std::sync::atomic::{AtomicU64, Ordering};
    static N: AtomicU64 = AtomicU64::new(1);
    u128::from(N.fetch_add(1, Ordering::Relaxed))
}
fn steps(g: &mut G, n: u32) {
    for _ in 0..n {
        g.step(|_, _| Control::None);
    }
}

/// From the same spot, in the same ship, at the same moment.
#[test]
fn minutes_and_fuel_to_every_place_are_the_servers() {
    let mut g = open(&[]);
    g.allow_tests();
    g.join(ANN, "Ann").unwrap();
    let item = g.jobs().player(ANN).unwrap().first_ship;
    for model in SHIPS {
        if model != "tern" {
            ask(&mut g, ANN, Action::Test(TestAsk::Ship { model: model.into() }));
        }
        let spec = ship_spec(model).unwrap();
        for (frame, pos) in [(body::CORRIN, DVec3::new(0.0, 60.0, -7_000.0)), (body::SILL, DVec3::new(0.0, 600_000.0, 0.0))] {
            let s = g.ship_mut(item).unwrap();
            (s.pose, s.vel, s.held, s.fuel, s.burn) = (Pose { frame: FrameId::Body(frame), pos, rot: DQuat::IDENTITY }, Velocity::default(), false, spec.fuel_capacity, None);
            steps(&mut g, 1);
            let trips = trips_from(&g.world, model, g.ship(item).unwrap().1.pose, g.tick());
            let mut seen = 0;
            for (id, to) in [("oru", body::ORU), ("sill", body::SILL), ("hale", body::HALE), ("corrin", body::CORRIN), ("harrow", 49), ("picket", 51), ("53", 53)] {
                let asked = g.request(ANN, TxId(rand()), Action::PlotBurn { to: Some(to) });
                let t = &trips[id];
                assert_eq!(asked.is_ok(), t["trip_min"].is_number(), "{model} to {id}: {asked:?}, {t}");
                if asked.is_err() {
                    continue;
                }
                let burn = g.ship(item).unwrap().1.burn.unwrap();
                let secs = t["trip_min"].as_f64().unwrap() * 60.0;
                if t["round"] == false {
                    assert!((secs - burn.duration).abs() < 0.5, "{model} to {id}: {secs} s on the map, {} for the server", burn.duration);
                    let fuel = burn.fuel(spec) / spec.fuel_capacity;
                    assert!((t["fuel"].as_f64().unwrap() - fuel).abs() < 0.001, "{model} to {id}: {t}, not {fuel}");
                    seen += 1;
                } else {
                    assert!(secs > burn.duration, "the first of two burns");
                }
            }
            assert!(seen >= 3, "{model}: {seen} places straight ahead");
            ask(&mut g, ANN, Action::PlotBurn { to: None });
        }
    }
}

/// And it takes what was promised once it is flown.
#[test]
fn a_trip_that_is_flown_takes_the_minutes_and_the_fuel_on_the_map() {
    let mut g = open(&[]);
    g.join(ANN, "Ann").unwrap();
    let item = g.jobs().player(ANN).unwrap().first_ship;
    let spec = ship_spec("tern").unwrap();
    let go = PilotInput { mode: FlightMode::Travel, throttle: 1.0, ..Default::default() };
    for (id, to) in [("oru", body::ORU), ("hale", body::HALE)] {
        let s = g.ship_mut(item).unwrap();
        (s.pose, s.vel, s.held, s.fuel) = (Pose { frame: FrameId::Body(body::CORRIN), pos: DVec3::new(0.0, 60.0, -7_000.0), rot: DQuat::IDENTITY }, Velocity::default(), false, spec.fuel_capacity);
        steps(&mut g, 1);
        let trip = trips_from(&g.world, "tern", g.ship(item).unwrap().1.pose, g.tick())[id].clone();
        assert_eq!(trip["round"], false, "{trip}");
        ask(&mut g, ANN, Action::PlotBurn { to: Some(to) });
        let (mut lit, mut full) = (0, 0.0);
        while let Some(b) = g.ship(item).unwrap().1.burn {
            if b.elapsed.is_none() {
                full = g.ship(item).unwrap().1.fuel;
            } else {
                lit += 1;
            }
            g.step(|_, _| Control::Pilot(go));
            assert!(lit < 60 * 60 * TICK_HZ, "never arrived");
        }
        let (min, fuel) = (f64::from(lit) / f64::from(TICK_HZ) / 60.0, (full - g.ship(item).unwrap().1.fuel) / spec.fuel_capacity);
        assert!((min - trip["trip_min"].as_f64().unwrap()).abs() < 0.1, "{id}: {min} minutes, not {trip}");
        assert!((fuel - trip["fuel"].as_f64().unwrap()).abs() < 0.01, "{id}: {fuel} of a tank, not {trip}");
    }
}

fn view_of(g: &G, who: AccountId) -> View {
    let snap = g.snapshot(who).unwrap().0;
    let mut v = View::default();
    for e in &snap.entities {
        v.spawn(e.clone(), g.tick());
    }
    v.heard(g.tick());
    v.advance(0.0);
    v
}

/// What the storms of a moon are called.
fn carries(moon: u16) -> &'static str {
    match moon {
        body::SILL => "n ice storm",
        body::HALE => " metal-dust storm",
        _ => " dust storm",
    }
}

/// Every place of the world model, through a few days, against what the server blows people about with.
#[test]
fn the_weather_on_the_map_is_the_servers_at_that_place_and_time() {
    let g = open(&[]);
    let world = &g.world;
    let mut said = HashSet::new();
    for hour in 0..72 {
        let tick = Tick(hour * 3_600 * u64::from(TICK_HZ));
        let mut v = View::default();
        v.spawn(EntityState { id: EntityId(1), pose: Pose { frame: FrameId::Body(body::CORRIN), pos: DVec3::ZERO, rot: DQuat::IDENTITY }, vel: Velocity::default(), ship: None, person: None }, tick);
        v.heard(tick);
        v.advance(0.0);
        let mut places = json!({});
        map::fill(&v, &[], (None, vec![]), &mut places);
        for b in world.bodies().iter().filter(|b| b.kind == Kind::Site && b.id != body::CORRIN_RIM) {
            let at = world.anchor(b.id).unwrap();
            let FrameId::Body(moon) = at.frame else { continue };
            let storm = world.weather(moon, at.pos, tick).storm;
            let card = &places[b.id.to_string()];
            let words = card["weather"].as_str().unwrap();
            let right = if storm > 0.6 { "In a" } else if storm > 0.15 { "Edge of a" } else { "Clear" };
            assert!(words.starts_with(right) && (storm <= 0.15 || words.contains(carries(moon))), "{} at {hour} h: {words}, storm {storm}", b.name);
            assert_eq!(card["weather_tone"] != "", storm > 0.15);
            said.insert(right);
        }
        assert_eq!(places["vantry"]["weather"], places[body::VANTRY.to_string()]["weather"]);
        for (id, moon) in [("oru", body::ORU), ("sill", body::SILL), ("hale", body::HALE)] {
            let storms = world.storm_tracks(moon, tick).len();
            let words = places[id]["weather"].as_str().unwrap();
            assert_eq!(words.contains(carries(moon)), storms > 0, "{id}: {words}, {storms} storms");
        }
        assert!(places["corrin"].get("weather").is_none() && places["grindstone"].get("weather").is_none(), "no weather without air");
    }
    assert!(said.len() > 1, "only ever {said:?}");
}

struct Ear {
    friends: Friends,
    map: Vec<PlaceNow>,
    maps: usize,
    circle: Option<Circle>,
}

fn listen(g: &mut G, who: AccountId, ear: &mut Ear) {
    for m in g.take_out().into_iter().filter(|m| m.0 == who).map(|m| m.1) {
        match m {
            ToClient::Event(GameEvent::Social(news)) => {
                ear.friends.hear(&news);
                if let SocialNews::Circle(c) = news {
                    ear.circle = Some(*c);
                }
            }
            ToClient::Event(GameEvent::Map(all)) => {
                ear.map = all;
                ear.maps += 1;
            }
            _ => {}
        }
    }
}

fn card(g: &G, ear: &Ear) -> Value {
    let v = view_of(g, ANN);
    let mut out = json!({});
    map::fill(&v, &ear.map, ear.friends.there(&v), &mut out);
    out
}

fn ear() -> Ear {
    Ear { friends: Friends::default(), map: vec![], maps: 0, circle: None }
}

#[test]
fn the_party_is_on_the_map_where_the_server_has_them() {
    let mut g = open(&[Preview::Social]);
    let mut ear = ear();
    for (who, name) in [(ANN, "Ann"), (BOB, "Bob"), (CAT, "Cat")] {
        g.join(who, name).unwrap();
    }
    steps(&mut g, 31);
    listen(&mut g, ANN, &mut ear);
    assert!(card(&g, &ear)["corrin"].get("crew").is_none(), "no party, nothing said of one");

    ask(&mut g, ANN, Action::Social(SocialAsk::Invite(Whom::Named("bob".into()))));
    steps(&mut g, 31);
    let party = g.take_out().into_iter().rev().find_map(|(to, m)| match m {
        ToClient::Event(GameEvent::Social(SocialNews::Circle(c))) if to == BOB => Some(c.invites[0].id),
        _ => None,
    }).unwrap();
    ask(&mut g, BOB, Action::Social(SocialAsk::AnswerParty { party, yes: true }));
    let bobs = g.jobs().player(BOB).unwrap().first_ship;
    for (place, moon, pos) in [(body::VANTRY, "oru", DVec3::Y * 200.0), (body::SILL, "sill", DVec3::Y * 200_000.0), (49, "harrow", DVec3::X * 900.0), (body::CORRIN, "corrin", DVec3::Y * 3_000.0)] {
        let s = g.ship_mut(bobs).unwrap();
        (s.pose, s.vel, s.held) = (Pose { frame: FrameId::Body(place), pos, rot: DQuat::IDENTITY }, Velocity::default(), false);
        steps(&mut g, 31);
        listen(&mut g, ANN, &mut ear);
        let all = card(&g, &ear);
        let at: Vec<_> = all.as_object().unwrap().iter().filter(|(k, v)| k.parse::<u16>().is_err() && v["crew"] == json!(["Bob"])).map(|(k, _)| k.as_str()).collect();
        let mut right = vec![moon];
        right.extend((place == body::VANTRY).then_some("vantry"));
        assert_eq!(at, right, "he is at {place}");
        assert!(all.as_object().unwrap().values().all(|v| v["crew"].is_array()), "and nobody elsewhere");
        assert!(!all.to_string().contains("Cat"), "a stranger is never named");
    }
    // A friend who is in no party shows only while in sight.
    ask(&mut g, BOB, Action::Social(SocialAsk::LeaveParty));
    ask(&mut g, ANN, Action::Social(SocialAsk::Befriend(Whom::Named("cat".into()))));
    ask(&mut g, CAT, Action::Social(SocialAsk::Befriend(Whom::Named("ann".into()))));
    steps(&mut g, 31);
    listen(&mut g, ANN, &mut ear);
    let cats = ear.circle.as_ref().unwrap().friends[0].body.unwrap();
    let seen = g.snapshot(ANN).unwrap().0.entities.iter().any(|e| e.id == cats);
    assert_eq!(card(&g, &ear)["corrin"]["friends"] == json!(["Cat"]), seen);
    let hers = g.jobs().player(CAT).unwrap().first_ship;
    g.ship_mut(hers).unwrap().pose = Pose { frame: FrameId::Body(body::HALE), pos: DVec3::Y * 200_000.0, rot: DQuat::IDENTITY };
    steps(&mut g, 31);
    listen(&mut g, ANN, &mut ear);
    assert!(!card(&g, &ear).to_string().contains("Cat"), "the server does not say where a friend went");
}

/// Of strangers the map says only how many, in fives, and nothing where there is no law.
#[test]
fn strangers_are_a_number_and_only_where_there_is_law() {
    let mut g = open(&[]);
    let mut ear = ear();
    let crowd: Vec<_> = (0..12).map(|n| AccountId(1000 + n)).collect();
    let round = |g: &mut G, ear: &mut Ear| {
        steps(g, 10 * TICK_HZ + 1);
        listen(g, ANN, ear);
    };
    for who in &crowd[..4] {
        g.join(*who, "Someone").unwrap();
    }
    round(&mut g, &mut ear);
    assert_eq!((ear.maps, ear.map.len()), (0, 0), "four are too few to speak of, and so is one");
    for who in &crowd[4..] {
        g.join(*who, "Someone").unwrap();
    }
    round(&mut g, &mut ear);
    assert_eq!(ear.map, [PlaceNow { body: body::CORRIN, people: 10, law: None }], "twelve, told in fives");
    assert_eq!((card(&g, &ear)["corrin"]["people"].clone(), card(&g, &ear)["oru"]["people"].clone()), (json!(10), json!(0)));
    round(&mut g, &mut ear);
    assert_eq!(ear.maps, 1, "said again only when it changes");

    // Seven go to the belt's station, where nobody hears of them.
    let belt = World::current().bodies().iter().find(|b| b.name == "False Bottom").unwrap().id;
    for who in &crowd[5..] {
        let item = g.jobs().player(*who).unwrap().first_ship;
        let s = g.ship_mut(item).unwrap();
        (s.pose, s.held) = (Pose { frame: FrameId::Body(belt), pos: DVec3::new(900.0 + 200.0 * who.0 as f64 % 1_500.0, 800.0, 0.0), rot: DQuat::IDENTITY }, false);
    }
    round(&mut g, &mut ear);
    assert_eq!(ear.map, [PlaceNow { body: body::CORRIN, people: 5, law: None }], "and not that they are there");
}

#[test]
fn the_law_on_the_map_is_what_the_server_says_to_those_who_are_there() {
    let mut g = open(&[Preview::Fight]);
    g.join(ANN, "Ann").unwrap();
    let mut told = None;
    let mut ear = ear();
    for _ in 0..11 {
        steps(&mut g, TICK_HZ);
        for (_, m) in g.take_out() {
            match m {
                ToClient::Event(GameEvent::Fight(tl_core::fight::FightEvent::Area { name, threat, .. })) => told = Some((name, threat)),
                ToClient::Event(GameEvent::Map(all)) => ear.map = all,
                _ => {}
            }
        }
    }
    let (name, threat) = told.unwrap();
    assert_eq!(name, "Corrin");
    let all = card(&g, &ear);
    assert_eq!(all["corrin"]["threat"], json!(format!("{:?}", threat.unwrap())));
    assert!(all["sill"]["threat"].is_string() && all["vantry"]["threat"].is_string());
    assert_eq!(all["grindstone"].get("threat"), Some(&Value::Null), "no law in the belt");
}
