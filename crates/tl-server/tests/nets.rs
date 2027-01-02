//! FLT-018. A pirate net is carried outside and spread by hand. Travellers go round it, are stopped by it, or cut it.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_combat::{decode_all, encode, Ask, Tell};
use tl_core::{msg::*, ship::{FlightMode, PilotInput}, social::{SocialAsk, Whom}, AccountId, EntityId, FrameId, ItemId, Pose, TxId, Velocity};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_world::{body, Environment};

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
const CAT: AccountId = AccountId(1002);
/// Empty space, far from any port.
const EMPTY: DVec3 = DVec3::new(1.0e8, 2.0e7, 5.0e7);

fn specs() -> HashMap<String, ShipSpec> {
    let dir = concat!(env!("CARGO_MANIFEST_DIR"), "/../../data/ships");
    let files = std::fs::read_dir(dir).unwrap().map(|f| f.unwrap().path()).filter(|p| p.extension().is_some_and(|e| e == "ron"));
    files.map(|p| (p.file_stem().unwrap().to_string_lossy().into_owned(), ShipSpec::from_ron(&std::fs::read_to_string(&p).unwrap()).unwrap())).collect()
}

struct Play {
    game: Game<MemoryStorage>,
    disk: MemoryStorage,
    hands: PilotInput,
    told: Vec<(AccountId, Tell)>,
}

impl Play {
    /// Ann flies a Tern through empty space and Bob is aboard. `met` is whether raiders, and nets, bother with her.
    fn new(met: bool) -> Self {
        let disk = MemoryStorage::new();
        let game = Self::open(&disk, met);
        let mut p = Self { game, disk, hands: PilotInput::default(), told: Vec::new() };
        p.fly_to(EMPTY);
        p.run(35);
        p
    }
    fn open(disk: &MemoryStorage, met: bool) -> Game<MemoryStorage> {
        let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
        let mut game = Game::open(disk.clone(), Content::load(&data).unwrap(), specs(), 1_000).unwrap();
        game.start = Start::Seat;
        game.social = Some(tl_social::Rules::load(&data).unwrap());
        game.turn_on(Preview::Social).unwrap();
        game.turn_on(Preview::Wick).unwrap();
        game.join(ANN, "Ann").unwrap();
        game.join(BOB, "Bob").unwrap();
        if met {
            game.allow_tests(); // in a test world nobody is spared
        }
        game
    }
    fn item(&self) -> ItemId {
        self.game.jobs().player(ANN).unwrap().first_ship
    }
    fn ship(&self) -> EntityId {
        self.game.ship(self.item()).unwrap().0
    }
    fn fly_to(&mut self, pos: DVec3) {
        let item = self.item();
        let s = self.game.ship_mut(item).unwrap();
        (s.pose, s.vel, s.burn) = (Pose { frame: FrameId::System, pos, rot: DQuat::from_rotation_y(0.7) }, Velocity::default(), None);
    }
    fn ask(&mut self, who: AccountId, action: Action) -> Result<(), Refusal> {
        self.game.request(who, TxId(rand::random()), action)
    }
    fn combat(&mut self, who: AccountId, ask: Ask) -> Result<(), Refusal> {
        self.ask(who, Action::Combat(encode(&ask)))
    }
    fn run(&mut self, ticks: u32) {
        for _ in 0..ticks {
            let hands = self.hands;
            self.game.step(|who, _| if who == ANN { Control::Pilot(hands) } else { Control::Foot(FootInput { dampeners: true, ..Default::default() }) });
            for (who, m) in self.game.take_out() {
                if let ToClient::Combat(b) = m {
                    self.told.extend(decode_all(&b).unwrap().into_iter().map(|t| (who, t)));
                }
            }
        }
    }
    fn heard(&self, who: AccountId, what: impl Fn(&Tell) -> bool) -> usize {
        self.told.iter().filter(|(a, t)| *a == who && what(t)).count()
    }
    /// Bob comes by a net, takes it up and floats out with it.
    fn bob_lays_one_at(&mut self, pos: DVec3) -> Result<(), Refusal> {
        let (item, ship) = (self.item(), self.ship());
        self.game.put_crate_in(item, "snare_net");
        self.run(20);
        let (n, at) = self.game.crates().crates().find(|(_, c)| c.good == "snare_net" && c.held.is_none()).map(|(n, c)| (n, c.pose)).unwrap();
        let took = (0..12).any(|side| {
            let way = DQuat::from_rotation_y(f64::from(side) * std::f64::consts::FRAC_PI_6) * DVec3::X;
            self.game.move_person(BOB, Pose { frame: FrameId::Interior(ship), pos: at.pos + way, rot: DQuat::IDENTITY });
            self.ask(BOB, Action::PickUp { item: n }).is_ok()
        });
        assert!(took);
        assert_eq!(self.combat(BOB, Ask::LayNet), Err(Refusal::NotAllowed), "not in here");
        self.game.move_person(BOB, Pose { frame: FrameId::System, pos, rot: DQuat::IDENTITY });
        self.combat(BOB, Ask::LayNet)
    }
    fn bob_home(&mut self) {
        let ship = self.ship();
        self.game.move_person(BOB, Pose { frame: FrameId::Interior(ship), pos: DVec3::new(0.0, -2.05, -9.0), rot: DQuat::IDENTITY });
    }
    fn plot(&mut self) {
        self.ask(ANN, Action::PlotBurn { to: Some(body::VANTRY) }).unwrap();
    }
    /// A point this many metres along the course she has plotted.
    fn along(&mut self, far: f64) -> DVec3 {
        let item = self.item();
        let b = self.game.ship(item).unwrap().1.burn.unwrap();
        // It bends, so follow it there.
        let (mut a, mut z) = (0.0, b.duration);
        for _ in 0..80 {
            let mid = (a + z) / 2.0;
            if b.at(mid).0.distance(b.from) < far { a = mid } else { z = mid }
        }
        b.at(a).0
    }
    /// Burns until the drive goes out, or for this many seconds of burn. In a net it goes out as it lights.
    fn burn(&mut self, seconds: f64) -> bool {
        self.hands = PilotInput { mode: FlightMode::Travel, throttle: 1.0, ..Default::default() };
        let item = self.item();
        let mut lit = false;
        for _ in 0..30 * 120 {
            self.run(1);
            let t = self.game.ship(item).unwrap().1.burn.and_then(|b| b.elapsed);
            lit |= t.is_some();
            if lit && t.is_none() || t.is_some_and(|t| t > seconds) {
                self.hands = PilotInput::default();
                return t.is_some();
            }
        }
        self.hands = PilotInput::default();
        false
    }
    fn to_hub(&self, hub: DVec3) -> f64 {
        self.game.ship_pose(self.ship()).unwrap().pos.distance(hub)
    }
}

/// So far out that no scanner shows it from where the burn begins.
const UNSEEN: f64 = 2.0e6;
const SEEN: f64 = 50_000.0;

#[test]
fn flt_018_a_net_nobody_saw_stops_a_ship_and_holds_its_wick_until_it_is_cut() {
    let mut p = Play::new(true);
    p.plot();
    let hub = p.along(UNSEEN);
    p.bob_lays_one_at(hub).unwrap();
    assert_eq!(p.game.nets().count(), 1);
    assert!(p.game.crates().crates().all(|(_, c)| c.good != "snare_net"), "used up");
    p.bob_home();
    p.run(35);
    p.plot();
    p.run(2);
    assert_eq!(p.heard(ANN, |t| matches!(t, Tell::RoundNet { .. })), 0);
    assert!(!p.burn(60.0), "stopped");
    let far = p.to_hub(hub);
    assert!((300.0..12_500.0).contains(&far), "{far} m from the hub");
    assert_eq!(p.heard(ANN, |t| matches!(t, Tell::Netted { .. })), 1);
    p.run(35);
    assert!(p.heard(ANN, |t| matches!(t, Tell::Net { mine: false, .. })) > 0, "now they see it");

    // In the net neither drive gets her away.
    let held = |p: &mut Play| { let ship = p.ship(); p.game.wicks_mut().unwrap().get(ship).and_then(|f| f.hold) };
    assert_eq!(held(&mut p), Some(tl_flight::wick::Hold::Net));
    p.plot();
    assert!(!p.burn(60.0), "still in it");

    // Bob goes over and cuts. It takes a while, and he has to stay.
    assert_eq!(p.combat(BOB, Ask::CutNet), Err(Refusal::NotAllowed), "not from in here");
    let out = |p: &mut Play, off: f64| p.game.move_person(BOB, Pose { frame: FrameId::System, pos: hub + DVec3::X * off, rot: DQuat::IDENTITY });
    out(&mut p, 40.0);
    assert_eq!(p.combat(BOB, Ask::CutNet), Err(Refusal::TooFar));
    out(&mut p, 2.0);
    p.combat(BOB, Ask::CutNet).unwrap();
    p.run(30 * 6);
    out(&mut p, 40.0);
    p.run(3);
    out(&mut p, 2.0);
    p.run(30 * 10);
    assert_eq!(p.game.nets().count(), 1, "he let go of it");
    p.combat(BOB, Ask::CutNet).unwrap();
    p.run(30 * 12 + 5);
    assert_eq!(p.game.nets().count(), 0);
    assert!(p.heard(ANN, |t| matches!(t, Tell::NetGone { .. })) > 0);
    p.bob_home();
    p.run(35);
    assert_eq!(held(&mut p), None);
    p.plot();
    assert!(p.burn(60.0), "and on they go");
}

#[test]
fn flt_018_a_net_the_scanner_shows_is_gone_round() {
    let mut p = Play::new(true);
    p.plot();
    let hub = p.along(SEEN);
    p.bob_lays_one_at(hub).unwrap();
    p.bob_home();
    p.run(35);
    p.plot();
    p.run(2);
    assert_eq!(p.heard(ANN, |t| matches!(t, Tell::RoundNet { .. })), 1, "and the crew are told");
    assert!(p.burn(60.0), "past it");
    assert_eq!(p.heard(ANN, |t| matches!(t, Tell::Netted { .. })), 0);
}

/// FLT-008 with FLT-018: one who goes along is led round a net that only she who leads can see, as he is behind her.
#[test]
fn friends_in_one_shell_go_round_a_net_together() {
    let mut p = Play::new(true);
    p.game.join(CAT, "Cat").unwrap();
    for (me, them) in [(ANN, "Cat"), (CAT, "Ann")] {
        p.ask(me, Action::Social(SocialAsk::Befriend(Whom::Named(them.into())))).unwrap();
    }
    p.plot();
    let sight = 80_000.0; // of a Tern whose scanner nobody sits at
    let hub = p.along(sight - 700.0);
    p.bob_lays_one_at(hub).unwrap();
    p.bob_home();
    let hers = p.game.jobs().player(CAT).unwrap().first_ship;
    let at = p.game.ship_pose(p.ship()).unwrap();
    let back = (at.pos - hub).normalize();
    for side in [back, (back + back.any_orthonormal_vector()).normalize()] {
        p.fly_to(at.pos);
        let s = p.game.ship_mut(hers).unwrap();
        (s.pose, s.vel, s.burn) = (Pose { pos: at.pos + side * 1_900.0, ..at }, Velocity::default(), None);
        let both = |p: &mut Play, throttle: f64, ticks: u32| {
            for _ in 0..ticks {
                p.game.step(|who, _| match who {
                    ANN => Control::Pilot(PilotInput { mode: FlightMode::Travel, throttle, panels_open: true, ..Default::default() }),
                    CAT => Control::Pilot(PilotInput { mode: FlightMode::Travel, panels_open: true, ..Default::default() }),
                    _ => Control::None,
                });
                for (who, m) in p.game.take_out() {
                    if let ToClient::Combat(b) = m {
                        p.told.extend(decode_all(&b).unwrap().into_iter().map(|t| (who, t)));
                    }
                }
            }
        };
        both(&mut p, 0.0, 30 * 12);
        p.plot();
        let with = p.ship();
        p.ask(CAT, Action::FlyAlong { with }).unwrap();
        let lit = |p: &Play, item| p.game.ship(item).unwrap().1.burn.and_then(|b| b.elapsed);
        let item = p.item();
        for _ in 0..120 {
            if lit(&p, item).is_none_or(|t| t < 40.0) {
                both(&mut p, 1.0, 30);
            }
        }
        assert!(lit(&p, item).is_some_and(|t| t >= 40.0) && lit(&p, hers).is_some_and(|t| t >= 40.0), "{side}: both past it");
        assert_eq!(p.told.iter().filter(|(_, t)| matches!(t, Tell::Netted { .. })).count(), 0, "{side}");
        both(&mut p, 0.0, 30);
    }
}

#[test]
fn a_net_lets_beginners_through() {
    let mut p = Play::new(false);
    p.plot();
    let hub = p.along(UNSEEN);
    p.bob_lays_one_at(hub).unwrap();
    p.bob_home();
    p.plot();
    assert!(p.burn(60.0));
}

#[test]
fn nets_keep_away_from_ports_and_moons_and_each_other_and_outlast_a_restart() {
    let mut p = Play::new(true);
    let corrin = tl_world::World::tamber().body_pose(body::CORRIN, p.game.tick()).pos;
    assert_eq!(p.bob_lays_one_at(corrin + DVec3::Y * 20_000.0), Err(Refusal::NoSpace));
    p.game.move_person(BOB, Pose { frame: FrameId::System, pos: EMPTY + DVec3::Y * 9_000.0, rot: DQuat::IDENTITY });
    p.combat(BOB, Ask::LayNet).unwrap();
    assert_eq!(p.bob_lays_one_at(EMPTY + DVec3::Y * 10_000.0), Err(Refusal::NoSpace), "in the other");
    let was: Vec<_> = p.game.nets().map(|n| n.1).collect();

    p.disk.restart();
    p.game = Play::open(&p.disk, true);
    assert_eq!(p.game.nets().map(|n| n.1).collect::<Vec<_>>(), was);
    p.game.set_now(1_000 + 2 * 3600 + 1);
    p.run(31);
    assert_eq!(p.game.nets().count(), 0, "the threads let go by themselves");
    assert!(!p.disk.all_records().keys().any(|(kind, _)| kind == "net"));
}
