//! The law in space: patrols who come for wanted pilots, piracy between players, and outlaws caught
//! by players, on the real server without a network.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_combat::{decode_all, encode, Ask, Side, Tell};
use tl_core::{fight::*, msg::*, ship::PilotInput, AccountId, EntityId, FrameId, Pose, TxId, Velocity};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_law::{Crime, Relation, Report, Witness};
use tl_ledger::{Entry, Holder, MemoryStorage, Place, MINT};
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_systems::Status;
use tl_world::{body, Environment};

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
/// Outside Corrin, where guns work and the law is.
const OUTSIDE: DVec3 = DVec3::new(0.0, 1_500.0, -9_000.0);

struct Play {
    g: Game<MemoryStorage>,
    hands: HashMap<AccountId, PilotInput>,
    told: Vec<(AccountId, ToClient)>,
}

impl Play {
    /// Ann and Bob, each at the controls of their own ship, 300 metres apart.
    fn two() -> Self {
        let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
        let files = std::fs::read_dir(data.join("ships")).unwrap().map(|f| f.unwrap().path()).filter(|p| p.extension().is_some_and(|e| e == "ron"));
        let specs = files.map(|p| (p.file_stem().unwrap().to_string_lossy().into_owned(), ShipSpec::from_ron(&std::fs::read_to_string(&p).unwrap()).unwrap())).collect();
        let mut g = Game::open(MemoryStorage::new(), Content::load(&data).unwrap(), specs, 1_000_000).unwrap();
        g.start = Start::Seat;
        g.turn_on(Preview::Fight).unwrap();
        let mut p = Self { g, hands: HashMap::new(), told: Vec::new() };
        for (who, name, x) in [(ANN, "Ann", 0.0), (BOB, "Bob", 300.0)] {
            p.g.join(who, name).unwrap();
            p.g.give(TxId(rand::random()), &Entry::credits(Holder::wallet(MINT), Holder::wallet(who), 20_000));
            p.put(who, FrameId::Body(body::CORRIN), OUTSIDE + DVec3::X * x);
        }
        p.rest(2);
        p
    }
    fn ship(&self, who: AccountId) -> EntityId {
        self.g.ship(self.g.jobs().player(who).unwrap().first_ship).unwrap().0
    }
    fn put(&mut self, who: AccountId, frame: FrameId, pos: DVec3) {
        let item = self.g.jobs().player(who).unwrap().first_ship;
        let s = self.g.ship_mut(item).unwrap();
        (s.pose, s.vel) = (Pose { frame, pos, rot: DQuat::IDENTITY }, Velocity::default());
    }
    fn at(&self, who: AccountId) -> DVec3 {
        let s = self.g.ship(self.g.jobs().player(who).unwrap().first_ship).unwrap().1;
        self.g.world.change_frame(&s.pose, &s.vel, FrameId::System, self.g.tick()).unwrap().0.pos
    }
    fn rest(&mut self, seconds: u32) {
        for _ in 0..seconds * 30 {
            let hands = &self.hands;
            self.g.step(|who, _| hands.get(&who).map_or(Control::None, |p| Control::Pilot(*p)));
            self.told.extend(self.g.take_out());
        }
    }
    /// The clock on the wall, which the program moves and not the game.
    fn later(&mut self, seconds: u64) {
        let now = self.g.with_fight(|_, h| h.now).unwrap() as u64;
        self.g.set_now(now + seconds);
        self.rest(2);
    }
    fn charge(&mut self, by: AccountId, crime: Crime, area: &str, victim: u128) {
        self.g.with_fight(|f, h| {
            let r = Report { area: area.into(), crime, by, victim: Some(AccountId(victim)), relation: Relation::Strangers, witnesses: vec![(Witness::Person, false)], taken: 0 };
            f.law_for_test().0.report(&r, h.now).unwrap();
        });
        self.rest(2);
    }
    fn threat(&mut self, area: &str, points: i64) {
        self.g.with_fight(|f, h| f.law_for_test().0.set_points(area, points, h.now));
    }
    fn combat(&mut self) -> &mut tl_combat::Combat {
        self.g.combat_mut().unwrap()
    }
    /// The models of the patrol ships about, in order.
    fn patrols(&mut self) -> Vec<String> {
        let c = self.combat();
        let mut all: Vec<_> = c.patrols().filter(|p| p.working).map(|p| c.npc(p.id).unwrap().0.to_string()).collect();
        all.sort();
        all
    }
    fn radio(&self, who: AccountId) -> Vec<String> {
        self.tells(who).filter_map(|t| if let Tell::Says { text, .. } = t { Some(text) } else { None }).collect()
    }
    fn tells(&self, who: AccountId) -> impl Iterator<Item = Tell> + '_ {
        self.told.iter().filter(move |(a, _)| *a == who).flat_map(|(_, m)| match m {
            ToClient::Combat(b) => decode_all(b).unwrap(),
            _ => Vec::new(),
        })
    }
    /// How this player last saw that ship.
    fn side(&self, who: AccountId, ship: EntityId) -> Option<Side> {
        self.tells(who).filter_map(|t| match t { Tell::Contact(c) if c.ship == ship => Some(c.side), _ => None }).last()
    }
    fn crimes(&self, who: AccountId) -> Vec<String> {
        self.record(who).crimes.into_iter().map(|c| c.crime).collect()
    }
    fn record(&self, who: AccountId) -> RecordCard {
        self.g.fighting().unwrap().record_of(who)
    }
    fn in_prison(&mut self, who: AccountId) -> bool {
        self.g.with_fight(|f, h| f.sentence_left(who, h.now)).unwrap().is_some()
    }
    fn money(&self, who: AccountId) -> i64 {
        self.g.jobs().ledger().credits(who)
    }
    fn status(&mut self, who: AccountId) -> Status {
        let ship = self.ship(who);
        let (sys, spec) = self.combat().systems(ship).unwrap();
        sys.status(spec)
    }
    /// Bob's guns, on Ann, until she lies dead in space.
    fn stop_ann(&mut self) {
        let (a, b) = (self.ship(ANN), self.ship(BOB));
        for _ in 0..400 {
            if self.status(ANN) != Status::Working {
                self.rest(1);
                return;
            }
            self.combat().harm(b, a, 120.0);
            self.rest(1);
        }
        panic!("she never stopped");
    }
}

#[test]
fn a_patrol_comes_for_a_wanted_pilot_and_takes_in_whoever_holds_still() {
    let mut p = Play::two();
    p.charge(ANN, Crime::Murder, "corrin", 5);
    assert_eq!(p.side(BOB, p.ship(ANN)), Some(Side::Wanted), "everybody sees what she is");
    p.later(100);
    assert!(p.patrols().is_empty(), "they take four minutes when it is calm");
    p.later(150);
    assert_eq!(p.patrols(), ["stoat"]);
    let money = p.money(ANN);
    p.rest(90);
    assert!(p.radio(ANN).iter().any(|t| t.contains("wanted for murder")), "{:?}", p.radio(ANN));
    assert!(p.in_prison(ANN), "{:?}", p.radio(ANN));
    assert!(!p.in_prison(BOB));
    let ship = p.ship(ANN);
    assert_eq!(p.combat().systems(ship).unwrap().0.hull, 1080.0, "nobody fired on her");
    assert_eq!(money - p.money(ANN), 400);
    assert!(p.at(ANN).distance(p.g.world.body_pose(body::CORRIN, p.g.tick()).pos) < 1_000.0, "her ship waits at Corrin");
    p.rest(60);
    assert!(p.patrols().is_empty(), "and they have gone home");
}

#[test]
fn whoever_runs_is_shot_at_and_taken_from_the_wreck() {
    let mut p = Play::two();
    p.charge(ANN, Crime::Murder, "corrin", 5);
    p.hands.insert(ANN, PilotInput { translate: DVec3::new(0.0, 1.0, -0.4), ..Default::default() });
    p.later(250);
    let police = p.combat().patrols().next().unwrap().id;
    for _ in 0..40 {
        p.rest(10);
        if p.in_prison(ANN) {
            break;
        }
    }
    assert!(p.radio(ANN).iter().any(|t| t.contains("Guns free")), "{:?}", p.radio(ANN));
    assert_eq!(p.side(ANN, police), Some(Side::Raider), "she sees who fires on her");
    assert!(p.in_prison(ANN), "{:?} {:?}", p.status(ANN), p.radio(ANN));
}

/// Everybody's speed counts from the star, and a tick at 6 km/s is 200 metres. Patrols once pointed their
/// guns where she had been or would be, and hit nobody who was quick.
#[test]
fn being_quick_is_no_way_out() {
    for speed in [60.0, 1_000.0, 6_000.0] {
        let mut p = Play::two();
        p.charge(ANN, Crime::Murder, "corrin", 5);
        let item = p.g.jobs().player(ANN).unwrap().first_ship;
        p.g.ship_mut(item).unwrap().vel.linear = DVec3::Y * speed;
        p.hands.insert(ANN, PilotInput { assists: tl_core::ship::Assists { hold_velocity: false, ..Default::default() }, ..Default::default() });
        p.later(250);
        p.rest(70);
        assert!(p.in_prison(ANN), "still free at {speed} m/s");
    }
}

#[test]
fn a_higher_threat_sends_more_and_heavier_ships_sooner() {
    for (points, arrive, want) in [(60, 150, &["stoat", "stoat"][..]), (120, 90, &["mastiff", "stoat"]), (200, 45, &["mastiff", "patience", "stoat", "stoat"])] {
        let mut p = Play::two();
        p.charge(ANN, Crime::Piracy, "corrin", 5);
        p.threat("corrin", points);
        p.later(arrive - 15);
        assert!(p.patrols().is_empty(), "{points}");
        p.later(20);
        assert_eq!(p.patrols(), want, "{points}");
    }
}

#[test]
fn a_tense_town_sends_them_further_and_never_into_the_middle_of_the_belt() {
    let mut p = Play::two();
    p.charge(ANN, Crime::Piracy, "corrin", 5);
    let corrin = p.g.world.body_pose(body::CORRIN, p.g.tick()).pos;
    let far = corrin + DVec3::Y * 1.0e6;
    // Bob is where no patrol on its round comes past him.
    p.put(BOB, FrameId::System, p.g.world.open_belt().middle_for_test());
    p.put(ANN, FrameId::System, far);
    p.rest(2);
    p.later(600);
    assert!(p.patrols().is_empty(), "a calm town looks after its own front door");
    p.threat("corrin", 60);
    p.rest(2);
    p.later(200);
    assert_eq!(p.patrols().len(), 2, "on watch they keep the main routes too");

    let mut p = Play::two();
    p.charge(ANN, Crime::Piracy, "corrin", 5);
    for area in ["corrin", "oru", "sill", "hale"] {
        p.threat(area, 220);
    }
    let belt = p.g.world.open_belt().middle_for_test();
    p.put(ANN, FrameId::System, belt);
    p.rest(2);
    p.later(600);
    assert!(p.patrols().is_empty(), "nobody comes to the Grindstone");
}

#[test]
fn paying_sends_them_home() {
    let mut p = Play::two();
    p.charge(ANN, Crime::Piracy, "corrin", 5);
    p.hands.insert(ANN, PilotInput { translate: DVec3::new(0.0, 1.0, 0.0), ..Default::default() });
    p.later(250);
    p.rest(8);
    p.g.request(ANN, TxId(9), Action::Fight(FightAction::PayFines)).unwrap();
    p.rest(3);
    assert!(p.patrols().is_empty() && !p.in_prison(ANN));
    assert_eq!(p.side(BOB, p.ship(ANN)), Some(Side::Player));
}

#[test]
fn stopping_another_players_ship_is_piracy_where_there_is_law() {
    let mut p = Play::two();
    p.stop_ann();
    let crimes = p.crimes(BOB);
    assert_eq!(crimes, ["Assault", "Piracy"]);
    assert!(p.record(BOB).wanted && p.record(BOB).bounty == 1000);
    assert!(!p.record(ANN).wanted);
    // Then she is mended and shoots back: nobody minds.
    let (a, b) = (p.ship(ANN), p.ship(BOB));
    p.combat().renew(a);
    p.combat().harm(a, b, 200.0);
    p.rest(2);
    assert!(p.crimes(ANN).is_empty());

    let mut p = Play::two();
    for (who, x) in [(ANN, 0.0), (BOB, 300.0)] {
        p.put(who, FrameId::System, DVec3::new(1.0e8 + x, 2.0e7, 5.0e7));
    }
    p.stop_ann();
    assert!(p.crimes(BOB).is_empty(), "far from every town nobody hears");
}

#[test]
fn who_dies_aboard_was_murdered() {
    let mut p = Play::two();
    let (a, b) = (p.ship(ANN), p.ship(BOB));
    p.combat().harm(b, a, 400.0);
    p.combat().harm(b, a, 400.0);
    p.rest(1);
    assert_eq!(p.crimes(BOB), ["Assault"]);
    // A splinter, as `Happened::Hurt` brings it.
    let ann = p.g.fighting().unwrap().fighter(ANN).unwrap().id;
    for _ in 0..20 {
        p.g.with_fight(|f, h| f.hurt_aboard(h, ann, 60.0, false));
    }
    p.rest(1);
    assert!(p.crimes(BOB).iter().any(|c| c == "Murder"), "{:?}", p.crimes(BOB));
}

#[test]
fn a_player_clamps_on_to_an_outlaw_and_is_paid() {
    let mut p = Play::two();
    p.charge(ANN, Crime::Murder, "corrin", 5);
    let (a, money) = (p.ship(ANN), p.money(BOB));
    p.g.request(BOB, TxId(1), Action::Combat(encode(&Ask::Target(Some(a))))).unwrap();
    assert!(p.g.request(BOB, TxId(2), Action::Combat(encode(&Ask::Clamp))).is_err(), "she still flies");
    p.stop_ann();
    assert!(p.crimes(BOB).is_empty(), "an outlaw is fair game");
    assert_eq!(p.g.request(BOB, TxId(3), Action::Combat(encode(&Ask::Clamp))), Err(Refusal::TooFar));
    let item = p.g.jobs().player(ANN).unwrap().first_ship;
    let (pose, vel) = p.g.ship(item).map(|(_, s)| (s.pose, s.vel)).unwrap();
    p.put(BOB, pose.frame, pose.pos + DVec3::X * 45.0);
    let mine = p.g.jobs().player(BOB).unwrap().first_ship;
    p.g.ship_mut(mine).unwrap().vel = vel;
    p.g.request(BOB, TxId(4), Action::Combat(encode(&Ask::Clamp))).unwrap();
    p.rest(2);
    assert!(p.in_prison(ANN));
    assert_eq!(p.money(BOB) - money, 1500);
}

#[test]
fn beating_a_patrol_is_piracy_and_brings_another() {
    let mut p = Play::two();
    p.charge(ANN, Crime::Piracy, "corrin", 5);
    p.hands.insert(ANN, PilotInput { translate: DVec3::Y, ..Default::default() });
    p.later(250);
    let police = p.combat().patrols().next().unwrap().id;
    let a = p.ship(ANN);
    for _ in 0..60 {
        p.combat().harm(a, police, 150.0);
        p.rest(1);
        if p.patrols().is_empty() {
            break;
        }
    }
    p.rest(14);
    assert!(p.crimes(ANN).len() > 2, "{:?}", p.crimes(ANN));
    assert!(p.patrols().is_empty());
    p.later(245);
    assert!(!p.patrols().is_empty());
}

#[test]
fn a_patrol_over_a_moon_keeps_off_the_ground() {
    let mut p = Play::two();
    p.charge(ANN, Crime::Murder, "oru", 5);
    let site = p.g.world.body_pose(body::VANTRY, p.g.tick()).pos;
    let moon = p.g.world.body_pose(body::ORU, p.g.tick());
    let up = (site - moon.pos).normalize();
    // Just over the land, some way from Vantry, with the engines holding her up.
    let side = up.any_orthonormal_vector() * 30_000.0;
    let pos = moon.rot.inverse() * (up * 207_000.0 + side);
    p.put(ANN, FrameId::Body(body::ORU), pos);
    p.threat("oru", 0);
    p.rest(2);
    p.later(250);
    let police = p.combat().patrols().next().expect("one comes").id;
    let mut lowest = f64::INFINITY;
    for _ in 0..100 {
        p.put(ANN, FrameId::Body(body::ORU), pos);
        p.hands.insert(ANN, PilotInput { trigger: 1, aim: DVec3::NEG_Z, ..Default::default() });
        p.rest(1);
        let Some((_, s)) = p.combat().npc(police).map(|n| (n.0.to_string(), n.1.clone())) else { break };
        let high = tl_sim::ground_under(&p.g.world, &s.pose, p.g.tick()).map_or(5_000.0, |g| g.height);
        lowest = lowest.min(high);
    }
    assert!(lowest > 600.0, "{lowest} m");
}

#[test]
fn near_a_port_they_wait_with_their_guns_locked() {
    let mut p = Play::two();
    p.put(ANN, FrameId::Body(body::CORRIN), DVec3::new(0.0, 0.0, -4_000.0));
    p.charge(ANN, Crime::Murder, "corrin", 5);
    p.hands.insert(ANN, PilotInput { translate: DVec3::X, ..Default::default() });
    p.later(250);
    // Back and forth, never still and never far.
    for i in 0..40 {
        let x = if i % 2 == 0 { -1.0 } else { 1.0 };
        p.hands.insert(ANN, PilotInput { translate: DVec3::X * x, trigger: 1, aim: DVec3::NEG_Z, ..Default::default() });
        p.rest(2);
    }
    assert!(p.radio(ANN).iter().any(|t| t.contains("wanted for murder")));
    assert!(!p.radio(ANN).iter().any(|t| t.contains("Guns free")));
    assert!(!p.in_prison(ANN) && p.status(ANN) == Status::Working);
}

// Patrols on their rounds

impl Play {
    /// A case of a smuggler's job, in the hold of Ann's ship.
    fn smuggles(&mut self) {
        let item = self.g.jobs().player(ANN).unwrap().first_ship;
        let before = self.g.ship(item).unwrap().1.clone();
        self.g.offer_all_work(true);
        let offer = self.g.jobs().offers(ANN).into_iter().find(|o| o.def == "smuggling_ice_bar_spirits").unwrap().id;
        self.g.request(ANN, TxId(rand::random()), Action::AcceptJob { offer }).unwrap();
        self.rest(1);
        let id = self.g.crates().crates().map(|c| c.1.item).next().unwrap();
        let from = self.g.jobs().ledger().holder(id).unwrap().clone();
        let hold = Holder { owner: ANN, place: Place::Ship(item) };
        self.g.give(TxId(rand::random()), &Entry::item(from, hold, id));
        let s = self.g.ship_mut(item).unwrap();
        (s.pose, s.vel) = (before.pose, before.vel);
    }
    fn cases(&self) -> usize {
        let item = self.g.jobs().player(ANN).unwrap().first_ship;
        self.g.jobs().ledger().items_at(&Place::Ship(item)).count()
    }
    /// Bob is far away, and a patrol comes by Ann's ship. What the scanner shows is up to luck, so this
    /// goes on until she is told to stop. The clock on the wall stands still meanwhile: the goods are
    /// nothing to hide once her job has lapsed.
    fn stopped(&mut self) -> StopWhy {
        self.put(BOB, FrameId::Body(body::CORRIN), OUTSIDE * 4.0);
        for _ in 0..40 {
            self.told.clear();
            self.g.round_now(ANN);
            for _ in 0..90 {
                self.rest(1);
                if let Some(why) = self.fights(ANN).find_map(|e| if let FightEvent::Stopped { why, .. } = e { Some(*why) } else { None }) {
                    return why;
                }
                if self.radio(ANN).iter().any(|t| t.contains("All in order")) {
                    break;
                }
            }
        }
        panic!("nobody stopped her: {:?}", self.radio(ANN));
    }
    fn fights(&self, who: AccountId) -> impl Iterator<Item = &FightEvent> {
        self.told.iter().filter(move |(a, _)| *a == who).filter_map(|(_, m)| if let ToClient::Event(GameEvent::Fight(e)) = m { Some(e) } else { None })
    }
    fn ends(&self) -> Vec<StopEnd> {
        self.fights(ANN).filter_map(|e| if let FightEvent::StopOver { how } = e { Some(*how) } else { None }).collect()
    }
    fn answer(&mut self, how: StopAnswer) {
        self.g.request(ANN, TxId(rand::random()), Action::Fight(FightAction::Answer { how })).unwrap();
    }
}

#[test]
fn a_patrol_on_its_round_scans_a_clean_ship_and_flies_on() {
    let mut p = Play::two();
    p.put(BOB, FrameId::Body(body::CORRIN), OUTSIDE * 4.0);
    p.rest(35);
    assert!(p.patrols().is_empty(), "nobody is looked over the moment they set out");
    p.later(2_000);
    p.rest(60);
    let said = p.radio(ANN);
    assert!(said.iter().any(|t| t.contains("scanning you")), "{said:?}");
    assert!(said.iter().any(|t| t.contains("All in order")), "{said:?}");
    assert!(p.ends().is_empty() && p.crimes(ANN).is_empty());
    p.rest(60);
    assert!(p.patrols().is_empty(), "and it has gone on");
}

#[test]
fn whoever_pays_a_patrol_loses_the_goods_and_keeps_a_clean_record() {
    let mut p = Play::two();
    p.smuggles();
    assert_eq!(p.stopped(), StopWhy::Goods);
    let money = p.money(ANN);
    p.answer(StopAnswer::Pay);
    p.rest(3);
    assert!(p.ends().is_empty(), "they come alongside first");
    p.rest(40);
    assert_eq!(p.ends(), [StopEnd::Fined], "{:?}", p.radio(ANN));
    assert_eq!((money - p.money(ANN), p.cases()), (1_500, 0));
    assert!(p.crimes(ANN).is_empty());
}

#[test]
fn saying_nothing_to_a_patrol_is_a_search() {
    let mut p = Play::two();
    p.smuggles();
    p.stopped();
    p.rest(70);
    match p.ends()[..] {
        [StopEnd::Caught] => assert_eq!((p.cases(), p.crimes(ANN)), (0, vec!["Smuggling".to_string()])),
        [StopEnd::Waved] => assert_eq!((p.cases(), p.crimes(ANN).len()), (1, 0)),
        ref other => panic!("{other:?}"),
    }
}

#[test]
fn whoever_runs_from_a_patrol_is_shot_at_until_she_stops() {
    let mut p = Play::two();
    p.smuggles();
    p.stopped();
    let ship = p.ship(ANN);
    p.answer(StopAnswer::Run);
    p.rest(2);
    assert_eq!((p.ends(), p.crimes(ANN)), (vec![StopEnd::Ran], vec!["FleeingAStop".to_string()]));
    // She dodges about for a while, and they fire.
    for _ in 0..90 {
        let item = p.g.jobs().player(ANN).unwrap().first_ship;
        p.g.ship_mut(item).unwrap().vel.linear = DVec3::X * 60.0;
        p.rest(1);
    }
    let (sys, spec) = p.combat().systems(ship).unwrap();
    let whole = spec.shield.strength * spec.shield.sides as f64;
    assert!(sys.hull < spec.hull || sys.shield.sides.iter().sum::<f64>() < whole * 0.99, "nobody fired at her");
    let item = p.g.jobs().player(ANN).unwrap().first_ship;
    p.g.ship_mut(item).unwrap().vel = Velocity::default();
    p.rest(60);
    assert_eq!(p.ends().last(), Some(&StopEnd::Caught), "{:?}", p.radio(ANN));
    assert_eq!(p.cases(), 0);
    assert_eq!(p.crimes(ANN), ["FleeingAStop", "Smuggling"]);
    assert!(!p.in_prison(ANN), "that is for outlaws");
}

#[test]
fn a_crackdown_puts_out_checkpoints_and_honest_people_are_soon_on_their_way() {
    let mut p = Play::two();
    for area in ["corrin", "oru", "sill", "hale"] {
        p.threat(area, 130);
    }
    p.put(BOB, FrameId::Body(body::CORRIN), OUTSIDE * 4.0);
    p.g.allow_tests();
    let before = p.money(ANN);
    p.rest(32);
    // As the row in the test menu does it: outside the guns' lock at Corrin, in a world just started.
    p.g.request(ANN, TxId(rand::random()), Action::Test(tl_core::test::TestAsk::Go { to: "flight/out".into(), ship: true })).unwrap();
    p.rest(1);
    p.g.request(ANN, TxId(rand::random()), Action::Test(tl_core::test::TestAsk::Law(tl_core::test::LawScene::Checkpoint))).unwrap();
    p.rest(45);
    assert!(p.fights(ANN).any(|e| matches!(e, FightEvent::Stopped { why: StopWhy::Checkpoint, fine: 0, .. })), "{:?}", p.radio(ANN));
    p.answer(StopAnswer::Pay);
    p.rest(40);
    assert_eq!(p.ends(), [StopEnd::Waved], "{:?}", p.radio(ANN));
    assert_eq!(p.money(ANN), before);
}

#[test]
fn whoever_fires_on_a_patrol_that_stopped_them_has_it_after_them() {
    let mut p = Play::two();
    p.smuggles();
    p.stopped();
    p.charge(ANN, Crime::Murder, "corrin", 5);
    let ship = p.ship(ANN);
    p.rest(2);
    assert_eq!(p.ends(), [StopEnd::Off]);
    assert!(!p.patrols().is_empty(), "the same ships go on with it, and need not be sent for");
    p.rest(90);
    assert!(p.in_prison(ANN), "{:?} {:?}", p.radio(ANN), p.combat().quarry(ship));
}

// Patrol ships on loan to marshals

#[test]
fn a_marshal_borrows_a_stoat_for_a_shift_and_a_gunship_with_rank() {
    let mut p = Play::two();
    let borrow = |p: &mut Play, model: &str| p.g.request(ANN, TxId(rand::random()), Action::Fight(FightAction::Borrow { model: model.into() }));
    let lent = |p: &Play| p.g.fighting().unwrap().record_of(ANN).ships;
    let hangar = tl_sim::scene()[0].out(DVec3::new(-15.0, 0.02, 5.0), DQuat::IDENTITY);
    p.g.move_person(ANN, hangar);
    p.rest(2);
    let before = p.g.hulls();
    assert_eq!(borrow(&mut p, "stoat"), Err(Refusal::NotAllowed), "not without a badge");
    assert!(lent(&p).is_empty());
    p.g.with_fight(|f, h| {
        let (book, office, _) = f.law_for_test();
        office.join(ANN, book, h.now).unwrap();
    });
    assert_eq!(borrow(&mut p, "stoat"), Err(Refusal::NotAllowed), "nor off shift");
    p.g.with_fight(|f, h| {
        let (book, office, _) = f.law_for_test();
        office.set_shift(ANN, true, book, h.now).unwrap();
    });
    assert_eq!(lent(&p), ["stoat"]);
    assert_eq!(borrow(&mut p, "mastiff"), Err(Refusal::NotAllowed), "a cadet flies the small one");
    borrow(&mut p, "stoat").unwrap();
    p.rest(2);
    assert_eq!(p.g.hulls(), before + 1);
    assert!(p.fights(ANN).any(|e| matches!(e, FightEvent::Lent { model, .. } if model == "Stoat")));
    borrow(&mut p, "stoat").unwrap();
    p.rest(2);
    assert_eq!(p.g.hulls(), before + 1, "another takes the place of the first");
    p.g.with_fight(|f, _| {
        let office = f.law_for_test().1;
        (0..25).for_each(|_| office.answered_call(ANN));
    });
    assert_eq!(lent(&p), ["stoat", "mastiff"]);
    borrow(&mut p, "mastiff").unwrap();
    p.rest(2);
    assert_eq!(p.g.hulls(), before + 1);
    p.g.with_fight(|f, h| {
        let (book, office, _) = f.law_for_test();
        office.set_shift(ANN, false, book, h.now).unwrap();
    });
    p.rest(3);
    assert_eq!(p.g.hulls(), before, "it goes back with the end of the shift");
}

#[test]
fn a_lockdown_brings_one_warship_and_no_second() {
    let mut p = Play::two();
    p.threat("corrin", 200);
    p.charge(ANN, Crime::Murder, "corrin", 5);
    p.later(60);
    assert_eq!(p.patrols(), ["mastiff", "patience", "stoat", "stoat"]);
    p.rest(90);
    assert!(p.in_prison(ANN), "{:?}", p.radio(ANN));
}

// Officers who come aboard at Lockdown

impl Play {
    fn officers(&self, ship: EntityId) -> Vec<(AccountId, DVec3, bool)> {
        self.g.fighting().unwrap().officers(ship).map(|(w, f)| (w, f.foot.pos, f.body.is_up())).collect()
    }
    /// Ann's ship told to hold still at Lockdown, up to when the first officer stands in her.
    fn boarded(&mut self) -> EntityId {
        self.threat("corrin", 1_000);
        self.stopped();
        let ship = self.ship(ANN);
        for _ in 0..90 {
            self.rest(1);
            if self.officers(ship).len() == 2 {
                self.rest(5);
                return ship;
            }
        }
        panic!("nobody came aboard: {:?}", self.radio(ANN));
    }
    /// Until no officer is left in her. Gives how many seconds that took.
    fn alone_again(&mut self, ship: EntityId) -> u32 {
        for n in 0..180 {
            if self.officers(ship).is_empty() {
                self.rest(3);
                return n;
            }
            self.rest(1);
        }
        panic!("they never left: {:?}", self.officers(ship));
    }
    /// The least air there was in any room of hers.
    fn least_air(&self, ship: EntityId) -> f32 {
        let air = self.told.iter().filter_map(|(_, m)| match m {
            ToClient::Event(GameEvent::PointChanged { target, point, open }) if *target == ship && point.starts_with("air_") => Some(*open),
            _ => None,
        });
        air.fold(1.0, f32::min)
    }
}

#[test]
fn at_lockdown_two_officers_come_aboard_look_through_her_and_go() {
    let mut p = Play::two();
    p.threat("corrin", 1_000);
    let ship = p.boarded();
    assert!(p.ends().is_empty(), "nothing is settled before they have looked");
    let (mut seen, mut still) = (std::collections::BTreeSet::new(), 0);
    let c = tl_sim::cabin::cabin("tern").unwrap();
    while p.ends().is_empty() {
        p.rest(1);
        still += 1;
        assert!(still < 120, "{:?}", p.officers(ship));
        for (_, at, _) in p.officers(ship) {
            seen.extend(c.rooms.iter().filter(|r| (at + DVec3::Y * 0.3).cmpge(r.min).all() && at.cmple(r.max).all()).map(|r| r.name.clone()));
        }
    }
    assert!(seen.contains("hold") && seen.contains("cockpit") || seen.len() >= 4, "{seen:?}");
    assert_eq!(p.ends(), [StopEnd::Waved], "{:?}", p.radio(ANN));
    p.alone_again(ship);
    p.rest(5);
    assert!(p.least_air(ship) > 0.9, "the patrol's collar holds her air in, and her own people breathe a little: {}", p.least_air(ship));
    assert!(p.g.ship(p.g.jobs().player(ANN).unwrap().first_ship).is_some());
    p.later(60);
    assert!(p.patrols().is_empty(), "and the patrol goes its way: {:?}", p.patrols());
    let hits: Vec<_> = p.tells(ANN).filter(|t| matches!(t, Tell::Hit { ship: s, .. } if *s == ship)).collect();
    assert!(hits.is_empty(), "without a shot: {hits:?}");
    assert!(p.crimes(ANN).is_empty());
}

/// Between the two ships there is nothing but the patrol's collar.
#[test]
fn officers_have_their_helmets_on_until_they_are_inside() {
    let mut p = Play::two();
    p.threat("corrin", 1_000);
    p.stopped();
    let ship = p.ship(ANN);
    let c = tl_sim::cabin::cabin("tern").unwrap();
    let (mut out, mut aboard) = (0, 0);
    for _ in 0..180 * 30 {
        p.g.step(|_, _| Control::None);
        p.told.extend(p.g.take_out());
        let f = p.g.fighting().unwrap();
        for (_, o) in f.officers(ship) {
            let (_, _, pose, body) = f.others().find(|e| e.0 == o.id).unwrap();
            let inside = c.rooms.iter().any(|r| (pose.pos + DVec3::Y * 0.3).cmpge(r.min).all() && pose.pos.cmple(r.max).all());
            let helmet = body.unwrap().1;
            assert!(inside || helmet, "bareheaded in space at {:?}", pose.pos);
            out += u32::from(!inside);
            aboard += u32::from(inside && !helmet);
        }
        if out > 0 && f.officers(ship).next().is_none() {
            break;
        }
    }
    assert!(out > 30 && aboard > 300, "{out} {aboard}");
}

#[test]
fn whoever_pays_at_lockdown_is_searched_too_and_keeps_a_clean_record() {
    let mut p = Play::two();
    p.smuggles();
    p.threat("corrin", 1_000);
    p.stopped();
    p.answer(StopAnswer::Pay);
    let (ship, before) = (p.ship(ANN), p.money(ANN));
    let mut most = 0;
    for _ in 0..180 {
        p.rest(1);
        most = most.max(p.officers(ship).len());
        if !p.ends().is_empty() && p.officers(ship).is_empty() {
            break;
        }
    }
    assert_eq!((most, p.ends()), (2, vec![StopEnd::Fined]));
    assert!(p.money(ANN) < before && p.crimes(ANN).is_empty());
    assert_eq!(p.cases(), 0);
}

#[test]
fn a_crackdown_sends_nobody_aboard() {
    let mut p = Play::two();
    p.threat("corrin", 130);
    p.stopped();
    let ship = p.ship(ANN);
    for _ in 0..60 {
        p.rest(1);
        assert!(p.officers(ship).is_empty());
    }
    assert!(!p.ends().is_empty());
}

#[test]
fn officers_find_what_is_in_the_hold_and_then_go() {
    let mut p = Play::two();
    p.smuggles();
    let ship = p.boarded();
    assert_eq!(p.cases(), 1, "until they have been through her");
    p.alone_again(ship);
    assert_eq!(p.ends(), [StopEnd::Caught], "{:?}", p.radio(ANN));
    assert_eq!((p.cases(), p.crimes(ANN)), (0, vec!["Smuggling".to_string()]));
}

#[test]
fn whoever_flies_off_with_officers_aboard_has_them_to_deal_with() {
    let mut p = Play::two();
    let ship = p.boarded();
    p.hands.insert(ANN, PilotInput { translate: DVec3::new(0.0, 1.0, -0.4), ..Default::default() });
    for _ in 0..90 {
        p.rest(1);
        if !p.ends().is_empty() {
            break;
        }
    }
    assert_eq!(p.ends(), [StopEnd::Ran], "{:?}", p.radio(ANN));
    p.rest(60);
    let down = !p.g.fighting().unwrap().may_act(ANN, p.g.tick());
    assert!(down || p.in_prison(ANN) || p.officers(ship).is_empty(), "they do not sit by: {:?}", p.officers(ship));
}

#[test]
fn killing_an_officer_aboard_is_murder() {
    let mut p = Play::two();
    let ship = p.boarded();
    let victim = p.officers(ship)[0].0;
    p.g.with_fight(|f, h| f.harm_for_test(h, victim, Some(ANN), tl_core::person::Limb::Head, 5_000.0));
    p.rest(3);
    assert!(p.crimes(ANN).contains(&"Murder".to_string()), "{:?}", p.crimes(ANN));
}

#[test]
fn officers_leave_when_the_pilot_is_gone() {
    let mut p = Play::two();
    let ship = p.boarded();
    p.g.leave(ANN);
    for _ in 0..180 {
        p.rest(1);
        if p.officers(ship).is_empty() {
            return;
        }
    }
    panic!("they never left");
}

/// Every ship has a way in for them, and rooms they can walk to. What they cannot get to they give up on.
fn officers_find_their_way_about(part: usize) {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data/ships");
    let mut models: Vec<_> = std::fs::read_dir(data).unwrap().map(|f| f.unwrap().path()).filter(|p| p.extension().is_some_and(|e| e == "ron")).map(|p| p.file_stem().unwrap().to_string_lossy().into_owned()).collect();
    models.sort();
    assert!(models.len() > 20, "{models:?}");
    let mut bad = Vec::new();
    for m in models.iter().filter(|m| tl_sim::cabin::cabin(m).is_some_and(|c| c.seat(tl_server::game::PILOT).is_some())).skip(part).step_by(4) {
        let mut p = Play::two();
        p.g.allow_tests();
        p.g.request(ANN, TxId(rand::random()), Action::Test(tl_core::test::TestAsk::Ship { model: m.clone() })).unwrap_or_else(|e| panic!("{m}: {e:?}"));
        p.rest(1);
        p.g.request(ANN, TxId(rand::random()), Action::Test(tl_core::test::TestAsk::Go { to: "flight/out".into(), ship: true })).unwrap();
        p.rest(2);
        let FrameId::Interior(ship) = p.g.where_is(ANN).unwrap().frame else { panic!("{m}") };
        p.told.clear();
        let begun = p.g.with_fight(|f, h| {
            f.stop_ship(h, ship, ANN, ship, StopWhy::Checkpoint, Default::default());
            f.search_ship(h, ship)
        });
        if begun != Some(true) {
            bad.push(format!("{m}: no way in"));
            continue;
        }
        let (mut took, mut far) = (0, 0.0_f64);
        let from = p.officers(ship)[0].1;
        while p.g.fighting().unwrap().searching(ship, p.g.tick()) == tl_server::fight::Searching::Looks && took < 100 {
            p.rest(1);
            took += 1;
            far = p.officers(ship).iter().map(|o| o.1.distance(from)).fold(far, f64::max);
        }
        p.g.with_fight(|f, h| f.board_ship(h, ship));
        let left = (0..100).find(|_| {
            p.rest(1);
            p.officers(ship).is_empty()
        });
        p.rest(4);
        println!("{m}: looked for {took} s, up to {far:.1} m in, gone after {left:?} s, least air {}", p.least_air(ship));
        if took >= 90 || far < 2.0 || left.is_none_or(|l| l > 85) || p.least_air(ship) < 1.0 {
            bad.push(format!("{m}: looked {took} s, {far:.1} m, left {left:?}, air {}", p.least_air(ship)));
        }
    }
    assert!(bad.is_empty(), "{bad:#?}");
}

// In four parts, which run side by side.
#[test]
fn officers_find_their_way_about_in_every_ship_1() {
    officers_find_their_way_about(0);
}
#[test]
fn officers_find_their_way_about_in_every_ship_2() {
    officers_find_their_way_about(1);
}
#[test]
fn officers_find_their_way_about_in_every_ship_3() {
    officers_find_their_way_about(2);
}
#[test]
fn officers_find_their_way_about_in_every_ship_4() {
    officers_find_their_way_about(3);
}

impl Play {
    /// Tick by tick, whether a patrol ship would fire on Ann's.
    fn ever_aimed_at(&mut self, seconds: u32) -> bool {
        let ship = self.ship(ANN);
        (0..seconds * 30).any(|_| {
            self.g.step(|_, _| Control::None);
            self.told.extend(self.g.take_out());
            let c = self.combat();
            // Those on their way home count too.
            let all: Vec<_> = c.patrols().map(|p| p.id).collect();
            all.into_iter().any(|id| c.hunts(id, ship))
        })
    }
}

/// They went for her with everything as they turned for home: whom they came for was forgotten a moment
/// before whom they aimed at.
#[test]
fn a_patrol_that_lets_her_go_does_not_fire_on_her() {
    let mut p = Play::two();
    p.threat("corrin", 130);
    p.stopped();
    assert!(!p.ever_aimed_at(75));
    assert_eq!(p.ends(), [StopEnd::Waved], "{:?}", p.radio(ANN));
    assert!(p.patrols().is_empty(), "they have gone home");
}

/// The same when a wanted pilot pays, and the patrol that came for her is called off.
#[test]
fn a_patrol_that_is_called_off_does_not_fire_on_whoever_paid() {
    let mut p = Play::two();
    p.charge(ANN, Crime::Piracy, "corrin", 5);
    p.hands.insert(ANN, PilotInput { translate: DVec3::new(0.0, 1.0, 0.0), ..Default::default() });
    p.later(250);
    p.rest(8);
    assert!(!p.patrols().is_empty());
    p.g.request(ANN, TxId(9), Action::Fight(FightAction::PayFines)).unwrap();
    assert!(!p.ever_aimed_at(10));
    assert!(p.patrols().is_empty(), "{:?}", p.patrols());
}
