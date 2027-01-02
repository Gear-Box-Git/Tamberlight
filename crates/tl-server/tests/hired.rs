//! Bounties, escorts, piracy and picket duty on the real server without a network. Every shot is fired by
//! the ship's own guns.

use glam::{DQuat, DVec3};
use std::{collections::{BTreeSet, HashMap}, path::Path};
use tl_core::{msg::*, ship::PilotInput, AccountId, EntityId, FrameId, Pose, TxId, Velocity};
use tl_flight::ShipSpec;
use tl_jobs::{Content, Fact};
use tl_ledger::{MemoryStorage, Place};
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_world::body::CORRIN;

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);

fn game(disk: &MemoryStorage, previews: &[Preview]) -> Game<MemoryStorage> {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let files = std::fs::read_dir(data.join("ships")).unwrap().map(|f| f.unwrap().path()).filter(|p| p.extension().is_some_and(|e| e == "ron"));
    let specs: HashMap<_, _> = files.map(|p| (p.file_stem().unwrap().to_string_lossy().into_owned(), ShipSpec::from_ron(&std::fs::read_to_string(&p).unwrap()).unwrap())).collect();
    let mut content = Content::load(&data).unwrap();
    content.jobs.values_mut().filter(|d| d.trial).for_each(|d| d.after = None);
    let mut g = Game::open(disk.clone(), content, specs, 1_000).unwrap();
    g.start = Start::Seat;
    g.market = Some(tl_market::MarketSpec::standard());
    previews.iter().for_each(|p| g.turn_on(*p).unwrap());
    g
}

struct Play {
    g: Game<MemoryStorage>,
    hands: HashMap<AccountId, PilotInput>,
    told: Vec<GameEvent>,
    job: u64,
    def: String,
}

impl Play {
    /// Ann at the controls with Bob at the turret, outside Corrin with the job in hand.
    fn on(def: &str) -> Self {
        Self::with(def, &[Preview::Trade, Preview::Combat])
    }
    fn with(def: &str, previews: &[Preview]) -> Self {
        let mut g = game(&MemoryStorage::new(), previews);
        // A new player's first job is done alone, in the ship it comes with.
        let alone = g.jobs().content().begun_with(def).map(|s| s.key.clone());
        if let Some(start) = &alone {
            g.start = Start::Hall;
            g.join(ANN, "Ann").unwrap();
            g.request(ANN, TxId(1), Action::Begin { start: start.clone() }).unwrap();
            let ship = g.jobs().player(ANN).unwrap().first_ship;
            g.request(ANN, TxId(3), Action::Ships(tl_core::calls::ShipAsk::Call { ship, at_most: 0 })).unwrap();
            (0..8 * 30).for_each(|_| g.step(|_, _| Control::None));
        } else {
            g.join(ANN, "Ann").unwrap();
            g.join(BOB, "Bob").unwrap();
        }
        let mut p = Self { g, hands: HashMap::new(), told: Vec::new(), job: 0, def: def.into() };
        let ship = p.ship();
        if alone.is_some() {
            let seat = tl_sim::cabin::cabin("stoat").unwrap().seat("seat_pilot").unwrap().pos;
            p.g.move_person(ANN, Pose { frame: FrameId::Interior(ship), pos: seat, rot: DQuat::IDENTITY });
            p.g.request(ANN, TxId(2), Action::Interact { target: ship, point: "seat_pilot".into() }).unwrap();
            p.job = p.g.jobs().jobs_of(ANN).next().unwrap().id;
        } else {
            let at = DVec3::new(0.0, 1.15, -16.5);
            p.g.move_person(BOB, Pose { frame: FrameId::Interior(ship), pos: at, rot: DQuat::IDENTITY });
            p.g.request(BOB, TxId(1), Action::Interact { target: ship, point: "seat_copilot".into() }).unwrap();
            p.job = p.g.jobs().offers(ANN).into_iter().find(|o| o.def == def).unwrap().id;
            p.g.request(ANN, TxId(2), Action::AcceptJob { offer: p.job }).unwrap();
        }
        p.put(DVec3::new(0.0, 0.0, -3_000.0), DVec3::ZERO);
        let item = p.item();
        for f in [Fact::Cleared { ship: item, station: "corrin" }, Fact::Left { ship: item, station: "corrin" }] {
            p.g.tell_jobs(f);
        }
        p.run(35);
        p
    }
    fn item(&self) -> tl_core::ItemId {
        self.g.jobs().player(ANN).unwrap().first_ship
    }
    fn ship(&self) -> EntityId {
        self.g.ship(self.item()).unwrap().0
    }
    fn put(&mut self, pos: DVec3, vel: DVec3) {
        let item = self.item();
        let s = self.g.ship_mut(item).unwrap();
        s.pose = Pose { frame: FrameId::Body(CORRIN), pos, ..s.pose };
        s.vel = Velocity { linear: vel, ..Default::default() };
    }
    /// Time passes, and nothing that hits her lasts.
    fn run(&mut self, ticks: u32) {
        let ship = self.ship();
        for _ in 0..ticks {
            let hands = &self.hands;
            self.g.step(|who, _| hands.get(&who).map_or(Control::None, |p| Control::Pilot(*p)));
            self.told.extend(self.g.take_out().into_iter().filter(|(a, _)| *a == ANN).filter_map(|(_, m)| if let ToClient::Event(e) = m { Some(e) } else { None }));
            if let Some(s) = self.g.combat_mut().unwrap().systems_mut(ship) {
                (s.hull, s.structure) = (s.hull.max(400.0), s.structure.max(400.0));
            }
        }
    }
    fn stage(&self) -> Option<u8> {
        self.g.jobs().job(self.job).map(|j| j.stage)
    }
    fn near_corrin(&self, p: &Pose, v: &Velocity) -> (DVec3, DVec3) {
        let (p, v) = self.g.world.change_frame(p, v, FrameId::Body(CORRIN), self.g.tick()).unwrap();
        (p.pos, v.linear)
    }
    fn freighter(&mut self) -> Option<(EntityId, DVec3, DVec3)> {
        let job = self.job;
        let (id, p, v) = self.g.combat_mut().unwrap().convoy_pose(job)?;
        let (p, v) = self.near_corrin(&p, &v);
        Some((id, p, v))
    }
    fn others(&mut self) -> BTreeSet<EntityId> {
        let her = self.freighter().map(|f| f.0);
        self.g.combat_mut().unwrap().npcs().map(|n| n.0).filter(|id| Some(*id) != her).collect()
    }
    /// Shoots at somebody from close by until the job moves on from this stage.
    fn shoot(&mut self, pick: impl Fn(&mut Self) -> Option<EntityId>) {
        let stage = self.stage();
        for _ in 0..30 * 400 {
            if self.stage() != stage {
                self.hands.clear();
                return;
            }
            let Some(s) = pick(self).and_then(|id| self.g.combat_mut().unwrap().npc(id).map(|n| n.1.clone())) else {
                self.run(1);
                continue;
            };
            let (at, vel) = self.near_corrin(&s.pose, &s.vel);
            if at.length() > 40_000.0 {
                // Running for her life. She counts as driven off once nobody follows, so stop following.
                self.put(DVec3::new(0.0, 3000.0, -9000.0), DVec3::ZERO);
                self.run(30);
                continue;
            }
            let me = self.g.ship(self.item()).unwrap().1.clone();
            let (mine, _) = self.near_corrin(&me.pose, &me.vel);
            if mine.distance(at) > 700.0 || mine.distance(at) < 60.0 {
                self.put(at + DVec3::Y * 350.0, vel);
                self.run(1);
                continue;
            }
            // In the frame her nose is given in.
            let (them, theirs) = self.g.world.change_frame(&s.pose, &s.vel, me.pose.frame, self.g.tick()).unwrap();
            let (gap, drift) = (them.pos - me.pose.pos, theirs.linear - me.vel.linear);
            let aim = me.pose.rot.inverse() * (gap + drift * gap.length() / 1100.0);
            let (axis, angle) = DQuat::from_rotation_arc(DVec3::NEG_Z, aim.normalize()).to_axis_angle();
            let turn = (axis * angle * 2.0).clamp(DVec3::NEG_ONE, DVec3::ONE);
            self.hands.insert(ANN, PilotInput { aim, trigger: 1, rotate: turn, ..Default::default() });
            self.hands.insert(BOB, PilotInput { aim, trigger: 1, ..Default::default() });
            self.run(1);
        }
        let left: Vec<_> = self.others().iter().map(|id| format!("{:?}", self.g.combat_mut().unwrap().npc(*id).map(|n| n.1.pose))).collect();
        panic!("{}: still at stage {:?} after a long fight, with {left:?}", self.def, self.stage());
    }
    fn paid(&self) -> bool {
        self.told.iter().any(|e| matches!(e, GameEvent::JobChanged { job, done: true, .. } if *job == self.job))
    }
    fn spots(&self) -> usize {
        self.told.iter().filter(|e| matches!(e, GameEvent::JobSpot { job, .. } if *job == self.job)).count()
    }
}

#[test]
fn work_with_guns_needs_trade_to_be_on() {
    let offered = |previews: &[Preview]| {
        let mut g = game(&MemoryStorage::new(), previews);
        g.join(ANN, "Ann").unwrap();
        let fights = g.jobs().content().fights.clone();
        assert!(fights.len() >= 8);
        g.jobs().offers(ANN).iter().filter(|o| fights.contains_key(&o.def)).count()
    };
    assert_eq!((offered(&[]), offered(&[Preview::Combat])), (0, 0));
    assert_eq!((offered(&[Preview::Trade]), offered(&[Preview::Trade, Preview::Combat]), offered(&[Preview::Combat, Preview::Trade])), (8, 8, 8));
}

/// Every ship and raider named in the data is one that combat can make, where the crew is told.
#[test]
fn every_fight_starts_and_goes_home() {
    let defs: Vec<String> = game(&MemoryStorage::new(), &[]).jobs().content().fights.keys().cloned().collect();
    for def in defs {
        let mut p = Play::on(&def);
        let f = p.g.jobs().content().fights[&def].clone();
        if f.first == 3 {
            // Take up the post first.
            let post = p.g.jobs().content().marks[&def][0].pose().pos;
            for _ in 0..11 * 30 {
                p.put(post, DVec3::ZERO);
                p.run(1);
            }
            p.run(31);
        }
        assert_eq!(p.others().len(), f.gang.map_or(0, |g| g.kinds.len()), "{def}");
        assert_eq!(p.freighter().is_some(), f.freighter.is_some(), "{def}");
        assert!(p.spots() > 0, "{def}: nobody says where");
        let job = p.job;
        p.g.request(ANN, TxId(9), Action::AbandonJob { job }).unwrap();
        p.put(DVec3::new(0.0, 0.0, 200_000.0), DVec3::ZERO);
        p.run(60);
        assert!(p.g.combat_mut().unwrap().running(job), "{def}: gone in plain sight");
        p.run(125 * 30);
        assert!(!p.g.combat_mut().unwrap().running(job), "{def}: still about");
    }
}

/// The marker stayed where the raiders started, and led to nobody once the fight had moved on.
#[test]
fn the_marker_goes_where_the_raider_goes() {
    let mut p = Play::on("bounty_the_scrap_thief");
    let id = *p.others().first().unwrap();
    let start = p.g.combat_mut().unwrap().npc(id).unwrap().1.pose.pos;
    p.put(DVec3::new(4000.0, 2500.0, -7500.0), DVec3::ZERO);
    p.run(30 * 30);
    let now = p.g.combat_mut().unwrap().npc(id).unwrap().1.pose.pos;
    assert!(now.distance(start) > 500.0, "she never moved");
    let said = p.told.iter().rev().find_map(|e| if let GameEvent::JobSpot { pose, .. } = e { Some(*pose) } else { None }).unwrap();
    let said = p.near_corrin(&said, &Velocity::default()).0;
    let s = p.g.combat_mut().unwrap().npc(id).unwrap().1.clone();
    let there = p.near_corrin(&s.pose, &s.vel).0;
    assert!(said.distance(there) < 500.0, "{said} and {there}");
}

#[test]
fn a_bounty_is_paid_for_beating_the_raider() {
    beat("bounty_the_scrap_thief", 2);
}

/// Alone in a Stoat, as somebody does on their first day.
#[test]
fn a_new_hunter_can_win_their_first_fight() {
    beat("first_bounty", 4);
}

fn beat(def: &str, stage: u8) {
    let mut p = Play::on(def);
    assert_eq!(p.stage(), Some(stage));
    let before = p.g.jobs().ledger().credits(ANN);
    p.shoot(|p| p.others().first().copied());
    assert!(p.stage().is_none() && p.paid());
    assert!(p.g.jobs().ledger().credits(ANN) - before >= p.g.jobs().content().jobs[&p.def].pay, "the job, and her share of the bounty");
}

#[test]
fn an_escort_is_paid_when_she_arrives_and_not_when_she_is_lost() {
    for lost in [false, true] {
        let mut p = Play::on("escort_slow_and_steady");
        assert_eq!(p.stage(), Some(2));
        let beside = |p: &mut Play, off: f64| {
            let (_, at, vel) = p.freighter().unwrap();
            p.put(at + DVec3::X * off, vel);
        };
        beside(&mut p, 500.0);
        p.run(31);
        assert_eq!(p.stage(), Some(3));
        beside(&mut p, 8_000.0);
        p.run(100);
        assert_eq!(p.g.jobs().job(p.job).unwrap().lost, 20, "left her once");
        let before = p.g.jobs().ledger().credits(ANN);
        if lost {
            let her = p.freighter().unwrap().0;
            p.g.combat_mut().unwrap().systems_mut(her).unwrap().structure = 0.0;
            p.run(31);
            assert!(p.stage().is_none() && !p.paid());
            assert_eq!(p.g.jobs().ledger().credits(ANN), before);
            continue;
        }
        // Clear of the raider first, so that how the fight goes is not what is tested here.
        for id in p.others() {
            p.g.combat_mut().unwrap().remove(id);
        }
        for _ in 0..30 * 600 {
            if p.stage().is_none() {
                break;
            }
            if p.g.tick().0.is_multiple_of(30) {
                beside(&mut p, 500.0);
            }
            p.run(1);
        }
        assert!(p.paid(), "she never got there: {:?}", p.freighter());
        assert_eq!(p.g.jobs().ledger().credits(ANN) - before, p.g.jobs().content().jobs[&p.def].pay * 8 / 10);
    }
}

#[test]
fn pirates_stop_a_freighter_and_take_her_cargo_aboard() {
    let mut p = Play::on("piracy_three_tonnes_of_lunch");
    p.shoot(|p| p.freighter().map(|f| f.0));
    assert_eq!(p.stage(), Some(3), "stopped, not lost");
    p.run(60);
    assert_eq!(p.g.jobs().job(p.job).unwrap().count(), 0, "too far off to pass anything over");
    for _ in 0..30 * 40 {
        if p.stage() != Some(3) {
            break;
        }
        let (_, at, vel) = p.freighter().unwrap();
        p.put(at + DVec3::Y * 90.0, vel);
        p.run(1);
    }
    p.run(65);
    let job = p.g.jobs().job(p.job).unwrap().clone();
    assert_eq!((job.stage, job.crates.len()), (5, 3), "loaded, and on to the long burn");
    let hold = Place::Ship(p.item());
    assert!(job.crates.iter().all(|c| p.g.jobs().ledger().holder(*c).unwrap().place == hold));
}

#[test]
fn a_hired_pirate_is_only_wanted_if_somebody_saw_it() {
    let crimes = |seen: bool| {
        let mut p = Play::with("piracy_three_tonnes_of_lunch", &[Preview::Trade, Preview::Fight]);
        if seen {
            p.g.join(AccountId(1002), "Cat").unwrap();
            let item = p.g.jobs().player(AccountId(1002)).unwrap().first_ship;
            let at = p.freighter().unwrap().1;
            let s = p.g.ship_mut(item).unwrap();
            (s.pose.frame, s.pose.pos, s.vel) = (FrameId::Body(CORRIN), at + DVec3::new(0.0, 4_000.0, 0.0), Velocity::default());
        }
        let (me, her) = (p.ship(), p.freighter().unwrap().0);
        for _ in 0..60 {
            if p.stage() == Some(3) {
                break;
            }
            p.g.combat_mut().unwrap().harm(me, her, 60.0);
            p.run(30);
        }
        assert_eq!(p.stage(), Some(3), "stopped");
        p.g.fighting().unwrap().record_of(ANN).crimes.into_iter().map(|c| c.crime).collect::<Vec<_>>()
    };
    assert!(crimes(false).is_empty(), "her calls were jammed");
    assert_eq!(crimes(true), ["Assault", "Piracy"], "another pilot told");
}

#[test]
fn soldiers_drive_them_off_and_hold_the_post() {
    let mut p = Play::on("soldier_hold_the_north_lane");
    let post = p.g.jobs().content().marks[&p.def][0].pose().pos;
    let hold = |p: &mut Play, seconds: u32| {
        for _ in 0..seconds * 30 {
            p.put(post, DVec3::ZERO);
            p.run(1);
        }
    };
    hold(&mut p, 7);
    assert_eq!(p.stage(), Some(3));
    p.shoot(|p| p.others().first().copied());
    assert_eq!(p.stage(), Some(4));
    hold(&mut p, 62);
    assert!(p.paid());
}

/// A freighter that stopped can be clamped on to. Her crew let boarders in but keep the ship, the job's cargo
/// comes across as it does alongside, and what else she carries is for whoever takes it.
#[test]
fn pirates_board_a_freighter_and_take_what_is_in_her_hold() {
    use tl_combat::{encode, Ask, Side, Tell};
    let mut p = Play::on("piracy_three_tonnes_of_lunch");
    let her = p.freighter().unwrap().0;
    let ask = |p: &mut Play, a: Ask| p.g.request(ANN, TxId(rand::random()), Action::Combat(encode(&a)));
    p.shoot(|p| p.freighter().map(|f| f.0));
    assert_eq!(p.stage(), Some(3), "stopped, not lost");
    let (_, at, vel) = p.freighter().unwrap();
    p.put(at + DVec3::Y * 40.0, vel);
    p.run(2);
    assert!(matches!(p.g.combat_mut().unwrap().introduce(her), Some(Tell::Contact(c)) if c.side == Side::Prize), "pilots are shown that they can");
    ask(&mut p, Ask::Target(Some(her))).unwrap();
    ask(&mut p, Ask::Clamp).unwrap();
    // On her clamps, and with nobody at the controls, the cargo still comes across.
    p.g.request(ANN, TxId(rand::random()), Action::LeaveSeat).unwrap();
    for _ in 0..40 {
        p.run(30);
        if p.stage() != Some(3) && p.stage() != Some(4) {
            break;
        }
    }
    assert_eq!(p.stage(), Some(5), "loaded, and on to the long burn");
    assert_eq!(p.freighter().unwrap().0, her, "and no second one has come");
    let hold = Place::Ship(p.item());
    assert!(p.g.jobs().job(p.job).unwrap().crates.iter().all(|c| p.g.jobs().ledger().holder(*c).unwrap().place == hold));

    // There is more aboard, and she is not theirs to fly.
    let more: Vec<_> = p.g.crates().crates().filter(|(_, c)| c.pose.frame == FrameId::Interior(her)).map(|(n, c)| (n, c.item, c.pose)).collect();
    assert!(!more.is_empty());
    let seat = tl_sim::cabin::cabin("wren").unwrap().seat("seat_pilot").unwrap().pos;
    p.g.move_person(ANN, Pose { frame: FrameId::Interior(her), pos: seat, rot: DQuat::IDENTITY });
    assert_eq!(p.g.request(ANN, TxId(rand::random()), Action::Interact { target: her, point: "seat_pilot".into() }), Err(Refusal::NotAllowed));
    let (n, item, at) = more[0];
    let taken = (0..12).any(|side| {
        let way = DQuat::from_rotation_y(f64::from(side) * std::f64::consts::FRAC_PI_6) * DVec3::X;
        p.g.move_person(ANN, Pose { frame: FrameId::Interior(her), pos: at.pos + way, rot: DQuat::IDENTITY });
        p.g.request(ANN, TxId(rand::random()), Action::PickUp { item: n }).is_ok()
    });
    assert!(taken);
    assert_eq!(p.g.jobs().ledger().holder(item).unwrap().owner, ANN);
}
