//! Parts out of their bays and guns off their mounts: pulled, carried, bought, sold and fitted by the
//! people aboard, on the real server without a network.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_combat::{carry_id, decode_all, encode, Ask, Contact, Tell};
use tl_core::{fight::{FightAction, Held, Nook}, msg::*, person::Limb, ship::PilotInput, AccountId, EntityId, FrameId, ItemId, Pose, TxId, Velocity};
use tl_flight::ShipSpec;
use tl_jobs::{Content, Ctx, Jobs};
use tl_ledger::{Batch, Entry, Holder, Ledger, MemoryStorage, RecordChange, MINT};
use tl_server::{game::{Game, Start, PILOT}, preview::Preview};
use tl_systems::{guns::Catalogue, Grade, Job, Maker, Order, Part, PartKind, Refit, Status, Systems, SystemsSpec};

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
/// Empty space, far from any port.
const EMPTY: DVec3 = DVec3::new(1.0e8, 2.0e7, 5.0e7);
const SYSTEMS: &str = "ship_systems";
/// Where people stand at the parts of a Tern, as in `tl-systems/tests/reach.rs`, and where nobody is in the way.
const STAND: [(PartKind, f64, f64); 8] = [
    (PartKind::Reactor, -0.35, 4.65),
    (PartKind::Cooler, 1.25, 4.60),
    (PartKind::Shield, 1.25, 4.60),
    (PartKind::LongDrive, 0.95, 5.10),
    (PartKind::AirPlant, 1.25, 4.60),
    (PartKind::Scanner, 0.90, -15.95),
    (PartKind::Engines, 0.00, 5.10),
    (PartKind::Tanks, -0.35, 5.10),
];
const ASIDE: DVec3 = DVec3::new(0.0, -2.05, 3.0);

fn specs() -> HashMap<String, ShipSpec> {
    let dir = concat!(env!("CARGO_MANIFEST_DIR"), "/../../data/ships");
    let files = std::fs::read_dir(dir).unwrap().map(|f| f.unwrap().path()).filter(|p| p.extension().is_some_and(|e| e == "ron"));
    files.map(|p| (p.file_stem().unwrap().to_string_lossy().into_owned(), ShipSpec::from_ron(&std::fs::read_to_string(&p).unwrap()).unwrap())).collect()
}
fn content() -> Content {
    Content::load(&Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")).unwrap()
}
fn part(maker: Maker, grade: Grade, size: u8) -> Part {
    Part { maker, grade, size }
}
fn buy(kind: PartKind, part: Part, fit: bool) -> Ask {
    Ask::Refit(Refit::Part { kind, part, fit })
}
fn sell(unit: u32) -> Ask {
    Ask::Refit(Refit::Sell { unit })
}
/// This gun for the turret.
fn gun(model: &str, size: u8) -> Ask {
    let i = Catalogue::builtin().guns.iter().position(|g| g.name == model).unwrap();
    Ask::Refit(Refit::Gun { mount: 1, gun: Some((i as u8, size)) })
}
fn start(job: Job) -> Ask {
    Ask::Order(Order::Start(job))
}

/// A game with what everybody has been told.
struct Play {
    game: Game<MemoryStorage>,
    disk: MemoryStorage,
    told: Vec<(AccountId, ToClient)>,
    hands: HashMap<AccountId, PilotInput>,
}

impl Play {
    fn open(disk: &MemoryStorage, previews: &[Preview]) -> Self {
        let mut game = Game::open(disk.clone(), content(), specs(), 1_000).unwrap();
        game.start = Start::Seat;
        previews.iter().for_each(|p| game.turn_on(*p).unwrap());
        Self { game, disk: disk.clone(), told: Vec::new(), hands: HashMap::new() }
    }
    /// Ann and Bob on their feet in Ann's Tern, which stands in her hangar.
    fn aboard(disk: &MemoryStorage, previews: &[Preview]) -> Self {
        let mut p = Self::open(disk, previews);
        p.game.join(ANN, "Ann").unwrap();
        p.game.join(BOB, "Bob").unwrap();
        p.stand(ANN, ASIDE);
        p.stand(BOB, ASIDE - DVec3::Z * 1.5);
        p.run(60);
        p
    }
    fn docked() -> Self {
        Self::aboard(&MemoryStorage::new(), &[])
    }
    fn rich(mut self) -> Self {
        self.game.give(TxId(rand::random()), &Entry::credits(Holder::wallet(MINT), Holder::wallet(ANN), 2_000_000));
        self
    }
    /// The same, out in empty space.
    fn flying(previews: &[Preview]) -> Self {
        let mut p = Self::aboard(&MemoryStorage::new(), previews);
        p.fly_to(ANN, EMPTY);
        p.run(10);
        p
    }
    /// The power goes, and it starts again with what was saved by then.
    fn crash(self) -> Self {
        let disk = self.disk.clone();
        drop(self);
        disk.restart();
        Self::aboard(&disk, &[])
    }
    fn item(&self, who: AccountId) -> ItemId {
        self.game.jobs().player(who).unwrap().first_ship
    }
    fn ship(&self) -> EntityId {
        self.game.ship(self.item(ANN)).unwrap().0
    }
    fn fly_to(&mut self, who: AccountId, pos: DVec3) {
        let item = self.item(who);
        let s = self.game.ship_mut(item).unwrap();
        (s.pose, s.vel) = (Pose { frame: FrameId::System, pos, rot: DQuat::IDENTITY }, Velocity::default());
    }
    fn stand(&mut self, who: AccountId, pos: DVec3) {
        let ship = self.ship();
        self.game.move_person(who, Pose { frame: FrameId::Interior(ship), pos, rot: DQuat::IDENTITY });
    }
    /// In front of a part, on the deck. Fails if nobody can stand there.
    fn go(&mut self, who: AccountId, kind: PartKind) {
        let (_, x, z) = *STAND.iter().find(|s| s.0 == kind).unwrap();
        let spec = SystemsSpec::tern();
        let r = &spec.rooms[spec.bay(kind).room];
        let to = DVec3::new(x, r.at.y - r.half.y + 0.05, z);
        self.stand(who, to);
        self.run(8);
        let at = self.game.where_is(who).unwrap();
        assert!(at.frame == FrameId::Interior(self.ship()) && at.pos.distance(to) < 0.3, "nobody can stand at the {kind:?}: {to} became {}", at.pos);
    }
    fn request(&mut self, who: AccountId, action: Action) -> Result<(), Refusal> {
        self.game.request(who, TxId(rand::random()), action)
    }
    fn ask(&mut self, who: AccountId, ask: Ask) -> Result<(), Refusal> {
        self.request(who, Action::Combat(encode(&ask)))
    }
    /// A job from start to end.
    fn work(&mut self, who: AccountId, job: Job) -> Result<(), Refusal> {
        self.ask(who, start(job))?;
        self.run((job.seconds() * 30.0) as u32 + 4);
        Ok(())
    }
    /// Opens a bay and pulls what is in it.
    fn pull(&mut self, who: AccountId, kind: PartKind) {
        self.go(who, kind);
        if !self.sys().part(kind).open {
            self.work(who, Job::OpenBay(kind)).unwrap();
        }
        self.work(who, Job::PullPart(kind)).unwrap();
        assert!(self.sys().part(kind).out);
    }
    fn run(&mut self, ticks: u32) {
        for _ in 0..ticks {
            let hands = &self.hands;
            self.game.step(|who, _| hands.get(&who).map_or(Control::None, |p| Control::Pilot(*p)));
            self.told.extend(self.game.take_out());
        }
    }
    fn sys(&mut self) -> &mut Systems {
        let ship = self.ship();
        self.game.combat_mut().unwrap().systems_mut(ship).unwrap()
    }
    fn money(&self, who: AccountId) -> i64 {
        self.game.jobs().ledger().credits(who)
    }
    fn cargo(&self) -> f64 {
        self.game.ship(self.item(ANN)).unwrap().1.cargo.mass
    }
    /// Somebody's body, as the server names it to everybody.
    fn id(&self, who: AccountId) -> EntityId {
        self.told.iter().find_map(|(a, m)| match m { ToClient::Welcome { you, .. } if *a == who => Some(*you), _ => None }).unwrap()
    }
    /// What `by` sees in the hands of `of`.
    fn sees(&self, by: AccountId, of: AccountId) -> Option<EntityId> {
        let snap = self.game.snapshot(by).unwrap().0;
        let all = snap.entities.iter().find(|e| e.id == self.id(of)).expect("in sight");
        all.person.unwrap().carrying
    }
    fn tells(&self, who: AccountId) -> impl Iterator<Item = Tell> + '_ {
        self.told.iter().filter(move |(a, _)| *a == who).flat_map(|(_, m)| match m {
            ToClient::Combat(b) => decode_all(b).expect("whatever we send can be read"),
            _ => Vec::new(),
        })
    }
    fn contact(&self, who: AccountId, ship: EntityId) -> Option<Contact> {
        self.tells(who).filter_map(|t| match t { Tell::Contact(c) if c.ship == ship => Some(c), _ => None }).last()
    }
    /// The insides of Ann's ship in the books.
    fn saved(&self) -> Systems {
        let key = format!("{:032x}", self.item(ANN).0);
        let all = Ledger::open(self.disk.clone()).unwrap().records(SYSTEMS).unwrap();
        serde_json::from_slice(&all.into_iter().find(|r| r.0 == key).unwrap().1).unwrap()
    }
    /// The same people ask the same things, and nothing at all comes of it.
    fn refused(&mut self, who: AccountId, ask: Ask, why: Refusal) {
        let now = |p: &mut Self| (p.money(ANN), p.money(BOB), p.sys().loose.clone(), p.sys().mounts.clone(), p.sys().parts.iter().map(|x| (x.part, x.paid, x.out)).collect::<Vec<_>>());
        let was = now(self);
        assert_eq!(self.ask(who, ask), Err(why), "{ask:?}");
        assert!(now(self) == was, "{ask:?} was refused and did something");
    }
}

/// Every unit of a kind there is aboard.
fn count(s: &Systems, kind: PartKind) -> usize {
    usize::from(!s.part(kind).out) + s.loose.iter().filter(|u| u.kind == kind).count()
}

#[test]
fn sys_001_two_people_take_every_part_of_a_tern_out_and_put_it_back() {
    let mut p = Play::flying(&[]);
    let ship = p.ship();
    for (kind, ..) in STAND {
        // Ann has it out and leaves it on the deck. Bob picks it up and puts it in again.
        p.go(ANN, kind);
        assert_eq!(p.work(ANN, Job::PullPart(kind)), Err(Refusal::NotAllowed), "{kind:?} is behind its hatch");
        p.work(ANN, Job::OpenBay(kind)).unwrap();
        p.work(ANN, Job::PullPart(kind)).unwrap();
        let unit = *p.sys().loose.first().unwrap_or_else(|| panic!("{kind:?} did not come out"));
        assert!(p.sys().part(kind).out && unit.held == Some(p.id(ANN)), "{kind:?}: {unit:?}");
        p.go(BOB, kind);
        assert_eq!(p.sees(BOB, ANN), Some(carry_id(ship, unit.id)), "{kind:?}");
        // All of it is still aboard, so she weighs what she did.
        assert!(p.cargo().abs() < 1e-6, "{kind:?}: {}", p.cargo());
        let feet = p.game.where_is(ANN).unwrap().pos;
        p.ask(ANN, Ask::Order(Order::PutDown(feet + DVec3::NEG_Z * 0.6))).unwrap();
        p.run(3);
        assert_eq!((p.sees(BOB, ANN), p.sys().loose[0].held), (None, None));
        p.stand(ANN, ASIDE);
        p.ask(BOB, Ask::Order(Order::Take(unit.id))).unwrap();
        p.run(3);
        assert_eq!(p.sees(ANN, BOB), Some(carry_id(ship, unit.id)), "{kind:?}");
        p.work(BOB, Job::FitPart(kind)).unwrap();
        p.work(BOB, Job::ShutBay(kind)).unwrap();
        let now = *p.sys().part(kind);
        assert!(!now.out && !now.open && now.health == 1.0 && p.sys().loose.is_empty(), "{kind:?}: {now:?}");
        p.stand(BOB, ASIDE - DVec3::Z * 1.5);
    }
    let (sys, spec) = p.game.combat_mut().unwrap().systems(ship).unwrap();
    assert_eq!(sys.status(spec), Status::Working);
}

#[test]
fn weight_goes_with_the_parts_and_guns() {
    let mut p = Play::docked().rich();
    assert!(p.cargo().abs() < 1e-6);
    let engines = part(Maker::Harrow, Grade::C, 2);
    p.ask(ANN, buy(PartKind::Engines, engines, false)).unwrap();
    p.run(20);
    let heavier = engines.mass(PartKind::Engines);
    assert!((p.cargo() - heavier).abs() < 1e-6, "{} for {heavier}", p.cargo());
    let unit = p.sys().loose[0].id;
    p.ask(ANN, sell(unit)).unwrap();
    // Without a gun she is lighter than she was built, and still flies.
    p.ask(ANN, Ask::Refit(Refit::Gun { mount: 1, gun: None })).unwrap();
    for kind in [PartKind::Cooler, PartKind::Shield, PartKind::AirPlant] {
        p.pull(ANN, kind);
        p.ask(ANN, Ask::Order(Order::PutDown(ASIDE))).unwrap();
        let unit = p.sys().loose[0].id;
        p.ask(ANN, sell(unit)).unwrap();
    }
    p.run(20);
    assert!(p.cargo() < -300.0, "{}", p.cargo());
    p.fly_to(ANN, EMPTY);
    p.stand(ANN, DVec3::new(0.0, 1.15, -17.0));
    let ship = p.ship();
    p.request(ANN, Action::Interact { target: ship, point: PILOT.into() }).unwrap();
    p.hands.insert(ANN, PilotInput { translate: DVec3::NEG_Z, rotate: DVec3::Y * 0.3, ..Default::default() });
    p.run(60);
    let s = p.game.ship(p.item(ANN)).unwrap().1;
    assert!(s.vel.linear.is_finite() && s.vel.linear.length() > 1.0 && s.pose.pos.is_finite(), "{s:?}");
}

/// Stripped bare, with every gun off, no ship weighs so little that flying goes wrong.
#[test]
fn no_ship_is_ever_too_light_to_fly() {
    let flight = specs();
    for spec in SystemsSpec::builtin() {
        let (name, f) = flight.iter().find(|(_, f)| f.name == spec.name).unwrap_or_else(|| panic!("no flight data for {}", spec.name));
        let out: f64 = spec.bays.iter().map(|b| b.fitted.mass(b.part)).sum::<f64>() + spec.guns_mass();
        assert!(out < f.dry_mass * 0.6, "{name}: {out:.0} of {:.0} kg can be taken out", f.dry_mass);
    }
}

#[test]
fn hands_that_carry_a_part_do_nothing_else() {
    let disk = MemoryStorage::new();
    {
        // A crate of hers, small enough to carry.
        let mut j = Jobs::open(Ledger::open(disk.clone()).unwrap(), content()).unwrap();
        j.new_player(ANN).unwrap();
        let ship = j.player(ANN).unwrap().first_ship;
        j.grant(Ctx::new(TxId(1), 1), ANN, 500).unwrap();
        j.stock(Ctx::new(TxId(2), 1), ANN, "mail_sack", 1, ship, 8).unwrap();
    }
    let mut p = Play::aboard(&disk, &[]);
    let ship = p.ship();
    let (n, at) = p.game.crates().crates().map(|(n, c)| (n, c.pose)).next().expect("her crate");
    p.pull(ANN, PartKind::Cooler);
    let id = p.sys().loose[0].id;

    // No second part, no other work, no seat, no panel, no crate, and no leaving the world with it.
    p.go(ANN, PartKind::Shield);
    p.work(ANN, Job::OpenBay(PartKind::Shield)).unwrap();
    assert_eq!(p.ask(ANN, start(Job::PullPart(PartKind::Shield))), Err(Refusal::Busy));
    p.sys().part_mut(PartKind::Shield).fuses = 0x7F;
    assert_eq!(p.ask(ANN, start(Job::SwapFuse(PartKind::Shield))), Err(Refusal::Busy));
    p.ask(ANN, buy(PartKind::Shield, part(Maker::Patchwork, Grade::D, 0), false)).unwrap();
    let other = p.sys().loose.iter().find(|u| u.id != id).unwrap().id;
    assert_eq!(p.ask(ANN, Ask::Order(Order::Take(other))), Err(Refusal::Busy));
    let point = "term_shield".to_string();
    assert_eq!(p.request(ANN, Action::Interact { target: ship, point }), Err(Refusal::Busy));
    p.stand(ANN, DVec3::new(0.0, 1.15, -17.0));
    assert_eq!(p.request(ANN, Action::Interact { target: ship, point: PILOT.into() }), Err(Refusal::Busy));
    let take = |p: &mut Play, who| {
        let all = (0..12).map(|i| DQuat::from_rotation_y(f64::from(i) * std::f64::consts::FRAC_PI_6) * DVec3::X);
        all.map(|way| { p.stand(who, at.pos + way); p.request(who, Action::PickUp { item: n }) }).find(|r| *r != Err(Refusal::TooFar)).expect("in reach of the crate from somewhere")
    };
    assert_eq!(take(&mut p, ANN), Err(Refusal::Busy));
    assert_eq!(p.game.may_leave(&[ANN]), Err(Refusal::Busy));
    p.run(3);
    let ann = p.id(ANN);
    assert_eq!(p.sys().carried_by(ann).map(|u| u.id), Some(id));

    // The other way round: a crate in hands leaves no room for a part, nor for work.
    p.ask(ANN, Ask::Order(Order::PutDown(DVec3::ZERO))).unwrap();
    assert_eq!(take(&mut p, ANN), Ok(()));
    p.run(3);
    assert_eq!(p.sees(BOB, ANN), Some(n));
    let there = p.sys().unit(other).unwrap().at;
    p.stand(ANN, there);
    p.run(2);
    for ask in [Ask::Order(Order::Take(other)), start(Job::OpenBay(PartKind::Tanks)), Ask::FixHere] {
        assert_eq!(p.ask(ANN, ask), Err(Refusal::Busy), "{ask:?}");
    }
}

/// Out of the ship, hurt or gone: what they carried is on the deck, and there is one of it.
#[test]
fn a_part_stays_aboard_when_its_carrier_cannot() {
    for how in 0..4 {
        let mut p = Play::aboard(&MemoryStorage::new(), &[Preview::Fight]);
        p.pull(BOB, PartKind::Cooler);
        let bob = p.id(BOB);
        assert!(p.sys().carried_by(bob).is_some());
        let at = p.game.where_is(BOB).unwrap().pos;
        match how {
            0 => {
                let out = tl_sim::scene()[0].out(DVec3::new(-15.0, 0.05, 5.0), DQuat::IDENTITY);
                p.game.move_person(BOB, out);
            }
            1 => drop(p.game.with_fight(|f, h| f.harm_for_test(h, BOB, None, Limb::Chest, 5000.0))),
            2 => p.game.leave(BOB),
            // Mid-air, and the server stops before anything else happens.
            _ => {
                p.game.save();
                p = p.crash();
            }
        }
        p.run(5);
        let sys = p.sys().clone();
        assert_eq!((sys.loose.len(), count(&sys, PartKind::Cooler)), (1, 1), "way {how}");
        let u = sys.loose[0];
        assert!(u.held.is_none() && u.at.distance(at) < 1.0, "way {how}: {u:?} for {at}");
        // Ann can take it from there.
        p.stand(ANN, at);
        p.run(2);
        p.ask(ANN, Ask::Order(Order::Take(u.id))).unwrap_or_else(|e| panic!("way {how}: {e:?}"));
        p.run(40 * 30);
        assert_eq!(count(p.sys(), PartKind::Cooler), 1, "way {how}");
    }
}

#[test]
fn sys_002_the_server_refuses_what_is_too_big_and_keeps_no_money() {
    let mut p = Play::docked().rich();
    for (kind, ..) in STAND {
        for size in [3, 4, 5, 200, 255] {
            for fit in [false, true] {
                p.refused(ANN, buy(kind, part(Maker::Dray, Grade::C, size), fit), Refusal::NoSpace);
            }
        }
    }
    // The turret's mount is a 5 and costs two of those.
    for size in 4..=8 {
        p.refused(ANN, gun("Pike Single", size), Refusal::NoSpace);
    }
    p.refused(ANN, Ask::Refit(Refit::Gun { mount: 0, gun: Some((0, 2)) }), Refusal::NoSpace);
    for (mount, gun) in [(1, Some((250, 1))), (1, Some((0, 0))), (1, Some((0, 255))), (77, None), (77, Some((0, 1)))] {
        let was = p.money(ANN);
        assert!(p.ask(ANN, Ask::Refit(Refit::Gun { mount, gun })).is_err());
        assert_eq!(p.money(ANN), was);
    }
    // Every size that fits is sold.
    for size in 0..=2 {
        p.ask(ANN, buy(PartKind::Cooler, part(Maker::Dray, Grade::C, size), true)).unwrap();
        assert_eq!(p.sys().part(PartKind::Cooler).part.size, size);
    }
}

#[test]
fn money_and_ship_change_together_once_and_outlive_a_crash() {
    let mut p = Play::docked().rich();
    let new = part(Maker::Calloway, Grade::A, 2);
    let mut steps: Vec<(Ask, i64)> = vec![(buy(PartKind::Shield, new, true), new.price()), (gun("Gravel", 3), tl_systems::spec::Gun { model: "Gravel".into(), size: 3 }.price().unwrap())];
    steps.push((buy(PartKind::Cooler, part(Maker::Dray, Grade::D, 1), false), part(Maker::Dray, Grade::D, 1).price()));
    for (ask, price) in steps {
        let (before, tx) = (p.money(ANN), TxId(rand::random()));
        let action = Action::Combat(encode(&ask));
        p.game.request(ANN, tx, action.clone()).unwrap();
        let (sys, saved) = (p.sys().clone(), p.saved());
        p.game.request(ANN, tx, action).unwrap(); // the reply was lost
        assert!(p.money(ANN) == before - price && *p.sys() == sys, "{ask:?}");
        assert!(saved.parts == sys.parts && saved.mounts == sys.mounts && saved.loose == sys.loose, "{ask:?}");
        p = p.crash();
        assert_eq!(p.money(ANN), before - price, "{ask:?}");
        let now = p.sys();
        assert!(now.mounts == sys.mounts && now.loose == sys.loose && now.part(PartKind::Shield).part == new, "{ask:?}");
    }
    // The old shield came with the ship, and is worth nothing. The cooler gives back part of its price.
    let units: Vec<_> = p.sys().loose.iter().map(|u| (u.id, u.state.paid * 60 / 100)).collect();
    assert_eq!(units.len(), 2);
    for (unit, worth) in units {
        let (before, tx) = (p.money(ANN), TxId(rand::random()));
        for _ in 0..2 {
            p.game.request(ANN, tx, Action::Combat(encode(&sell(unit)))).unwrap();
            assert_eq!(p.money(ANN), before + worth);
        }
        p = p.crash();
        assert!(p.money(ANN) == before + worth && p.sys().unit(unit).is_none());
    }
    let (before, paid) = (p.money(ANN), p.sys().mounts[1].paid);
    p.ask(ANN, Ask::Refit(Refit::Gun { mount: 1, gun: None })).unwrap();
    p = p.crash();
    assert_eq!((p.money(ANN), p.sys().mounts[1].gun.clone()), (before + paid * 60 / 100, None));
    // And off again is nothing to do.
    p.refused(ANN, Ask::Refit(Refit::Gun { mount: 1, gun: None }), Refusal::Gone);
}

#[test]
fn only_the_owner_at_a_port_with_money_changes_her() {
    let cheap = buy(PartKind::Cooler, part(Maker::Patchwork, Grade::D, 0), true);
    let mut p = Play::docked();
    let dear = part(Maker::Calloway, Grade::A, 2);
    assert!(p.money(ANN) < dear.price());
    p.refused(ANN, buy(PartKind::Shield, dear, true), Refusal::NotEnoughMoney);

    // A guest neither buys for her nor sells what is hers.
    let mut p = p.rich();
    p.game.give(TxId(rand::random()), &Entry::credits(Holder::wallet(MINT), Holder::wallet(BOB), 100_000));
    p.ask(ANN, buy(PartKind::Shield, dear, false)).unwrap();
    let unit = p.sys().loose[0].id;
    for ask in [cheap, sell(unit), gun("Gravel", 3), Ask::Refit(Refit::Gun { mount: 1, gun: None })] {
        p.refused(BOB, ask, Refusal::NotAllowed);
    }
    // Not what somebody has in their hands.
    p.stand(BOB, p.game.where_is(ANN).unwrap().pos);
    p.run(2);
    p.ask(BOB, Ask::Order(Order::Take(unit))).unwrap();
    p.refused(ANN, sell(unit), Refusal::Gone);
    p.ask(BOB, Ask::Order(Order::PutDown(DVec3::NAN))).unwrap();
    assert!(p.sys().loose[0].at.is_finite());

    // While a dock works on her, what is in her bays stays there.
    p.go(ANN, PartKind::Cooler);
    p.work(ANN, Job::OpenBay(PartKind::Cooler)).unwrap();
    p.ask(ANN, start(Job::PullPart(PartKind::Cooler))).unwrap();
    p.sys().hull *= 0.5;
    p.ask(ANN, Ask::Repair).unwrap();
    for ask in [cheap, sell(unit), gun("Gravel", 3), start(Job::PullPart(PartKind::Cooler))] {
        p.refused(ANN, ask, Refusal::Busy);
    }
    p.run(6 * 30);
    assert!(!p.sys().part(PartKind::Cooler).out, "pulled during the work she paid for");
    p.run(120 * 30);
    assert_eq!(p.sys().hull, SystemsSpec::tern().hull);
    p.ask(ANN, cheap).unwrap();

    // A prize is not theirs to trade with.
    let ship = p.ship();
    p.game.combat_mut().unwrap().prize_again(ship, "Prize", None);
    p.refused(ANN, sell(unit), Refusal::Busy);

    // Far from any port.
    let mut p = Play::flying(&[]).rich();
    for ask in [cheap, gun("Gravel", 3)] {
        p.refused(ANN, ask, Refusal::TooFar);
    }
}

#[test]
fn a_borrowed_ship_is_not_for_changing() {
    let mut p = Play::open(&MemoryStorage::new(), &[Preview::Ships]);
    p.game.join(ANN, "Ann").unwrap();
    p.game.give(TxId(rand::random()), &Entry::credits(Holder::wallet(MINT), Holder::wallet(ANN), 100_000));
    p.request(ANN, Action::Say { channel: Channel::Nearby, text: "/ship wren fly".into() }).unwrap();
    p.game.combat_mut().unwrap().dock_everywhere(true);
    p.run(10);
    assert!(matches!(p.game.where_is(ANN).unwrap().frame, FrameId::Interior(s) if s != p.ship()));
    let was = p.money(ANN);
    for ask in [buy(PartKind::Cooler, part(Maker::Dray, Grade::C, 0), true), Ask::Refit(Refit::Gun { mount: 0, gun: None })] {
        assert_eq!(p.ask(ANN, ask), Err(Refusal::NotAllowed));
    }
    assert_eq!(p.money(ANN), was);
}

/// Whatever somebody buys, sells, strips, breaks and has mended, their money and what a dock would give for
/// all they bought never come to more than before.
#[test]
fn nobody_earns_by_taking_ships_apart() {
    let mut p = Play::docked().rich();
    let mut seed = 20_u64;
    let mut dice = |n: u64| {
        seed = seed.wrapping_mul(6_364_136_223_846_793_005).wrapping_add(1_442_695_040_888_963_407);
        (seed >> 33) % n
    };
    let makers = [Maker::Harrow, Maker::Calloway, Maker::Patchwork, Maker::Halloran];
    let grades = [Grade::A, Grade::B, Grade::C, Grade::D];
    let guns = Catalogue::builtin().guns.len() as u64;
    // As if every part were whole: what was broken and is mended again must not count as a gain.
    let wealth = |p: &mut Play| {
        let s = p.sys();
        let paid = s.parts.iter().map(|x| x.paid).chain(s.loose.iter().map(|u| u.state.paid)).chain(s.mounts.iter().map(|m| m.paid));
        paid.map(|n| n * 60 / 100).sum::<i64>() + p.money(ANN)
    };
    let (mut last, mut did) = (wealth(&mut p), [0; 7]);
    for turn in 0..500 {
        let kind = PartKind::ALL[dice(8) as usize];
        let what = dice(7) as usize;
        let ok = match what {
            0 | 1 => p.ask(ANN, buy(kind, part(makers[dice(4) as usize], grades[dice(4) as usize], dice(3) as u8), what == 0)).is_ok(),
            2 => {
                let all: Vec<_> = p.sys().loose.iter().map(|u| u.id).collect();
                !all.is_empty() && p.ask(ANN, sell(all[dice(all.len() as u64) as usize])).is_ok()
            }
            3 => {
                let gun = (dice(4) > 0).then(|| (dice(guns) as u8, dice(5) as u8));
                p.ask(ANN, Ask::Refit(Refit::Gun { mount: dice(2) as u8, gun })).is_ok()
            }
            4 | 5 => {
                let empty = PartKind::ALL.into_iter().find(|k| what == 5 && p.sys().part(*k).out);
                let kind = empty.unwrap_or(kind);
                p.go(ANN, kind);
                let _ = p.work(ANN, Job::OpenBay(kind));
                let done = p.work(ANN, if what == 4 { Job::PullPart(kind) } else { Job::FitPart(kind) }).is_ok();
                let _ = p.ask(ANN, Ask::Order(Order::PutDown(ASIDE)));
                done
            }
            _ => {
                let s = p.sys();
                if !s.part(kind).out {
                    s.part_mut(kind).health = 0.1 * dice(10) as f64;
                }
                let done = p.ask(ANN, Ask::Repair).is_ok();
                // Half of the time she does not wait for it.
                let wait = dice(2) * 40;
                (0..wait).take_while(|_| { p.run(30); p.sys().parts.iter().any(|x| x.health < 1.0) }).count();
                done
            }
        };
        did[what] += usize::from(ok);
        let now = wealth(&mut p);
        assert!(now <= last, "turn {turn}, {what}: {last} became {now}");
        last = now;
    }
    assert!(did.iter().all(|n| *n > 3), "{did:?}");
    assert!(p.sys().resale() <= last - p.money(ANN));
    let money = p.money(ANN);
    p.game.save();
    let mut p = p.crash();
    assert_eq!((p.money(ANN), wealth(&mut p)), (money, last));
}

/// The dock has one way to fill an empty bay and one to mend a wreck. Neither may copy the part that came out.
#[test]
fn a_part_in_hands_is_not_replaced_by_another() {
    for wreck in [false, true] {
        let mut p = Play::docked().rich();
        let new = part(Maker::Reefwright, Grade::A, 2);
        p.ask(ANN, buy(PartKind::Cooler, new, true)).unwrap();
        let old = p.sys().loose[0].id;
        p.ask(ANN, sell(old)).unwrap();
        p.pull(ANN, PartKind::Cooler);
        if wreck {
            p.sys().structure = 0.0;
            p.run(30);
        } else {
            p.ask(ANN, Ask::Repair).unwrap();
            p.run(90 * 30);
        }
        let s = p.sys();
        assert_eq!((count(s, PartKind::Cooler), s.part(PartKind::Cooler).part, s.part(PartKind::Cooler).paid), (1, new, new.price()), "wreck {wreck}");
        assert!(s.part(PartKind::Cooler).health == 1.0 && s.loose.is_empty());
    }
}

/// A test world that undoes all damage still lets people take a ship apart.
#[test]
fn a_ship_that_is_kept_whole_is_not_tidied_up() {
    let mut p = Play::docked();
    p.pull(ANN, PartKind::Cooler);
    let was = p.sys().clone();
    p.sys().hull = 10.0;
    let ship = p.ship();
    p.game.combat_mut().unwrap().keep_whole(ship);
    let now = p.sys();
    assert!(now.hull > 10.0 && now.loose == was.loose && now.part(PartKind::Cooler).out && now.part(PartKind::Cooler).open);
}

/// Nobody is ever stuck with a wreck they cannot pay for. But a ship whose reactor lies on the deck is no wreck.
#[test]
fn taking_the_reactor_out_makes_no_repair_cheaper() {
    let mut p = Play::docked();
    let money = p.money(ANN);
    p.sys().parts.iter_mut().for_each(|x| x.health = 0.6);
    p.sys().hull = 200.0;
    assert_eq!(p.ask(ANN, Ask::Repair), Err(Refusal::NotAllowed), "she flies, and it costs more than Ann has");
    p.pull(ANN, PartKind::Reactor);
    assert_eq!(p.ask(ANN, Ask::Repair), Err(Refusal::NotAllowed), "in her hands");
    p.ask(ANN, Ask::Order(Order::PutDown(ASIDE))).unwrap();
    let unit = p.sys().loose[0].id;
    p.refused(ANN, sell(unit), Refusal::Gone);
    assert_eq!(p.ask(ANN, Ask::Repair), Err(Refusal::NotAllowed), "on the deck");
    assert_eq!(p.money(ANN), money);
    // One that is truly broken is another matter.
    p.sys().loose[0].state.health = 0.0;
    p.ask(ANN, Ask::Repair).unwrap();
    p.run(200 * 30);
    let s = p.sys();
    assert!(s.hull > 200.0 && s.part(PartKind::Reactor).health == 1.0);
    assert!(p.money(ANN) < money);
}

/// A ship takes her own parts along to another server, and what lies about in her.
#[test]
fn parts_and_guns_go_along_to_another_server() {
    let mut p = Play::docked().rich();
    p.ask(ANN, buy(PartKind::Cooler, part(Maker::Reefwright, Grade::B, 2), true)).unwrap();
    p.ask(ANN, gun("Gravel", 3)).unwrap();
    p.stand(BOB, ASIDE);
    p.game.move_person(BOB, tl_sim::scene()[0].out(DVec3::new(-15.0, 0.05, 5.0), DQuat::IDENTITY));
    p.run(5);
    let was = p.sys().clone();
    let parcel = p.game.pack(&[ANN], TxId(77), "b").unwrap();
    let mut there = Play::open(&MemoryStorage::new(), &[]);
    there.game.unpack(&parcel).unwrap();
    there.game.join(ANN, "Ann").unwrap();
    there.run(5);
    let now = there.sys();
    assert!(now.mounts == was.mounts && now.loose == was.loose && now.part(PartKind::Cooler).part == was.part(PartKind::Cooler).part);
    assert_eq!(now.resale(), was.resale());
}

#[test]
fn saves_from_before_guns_came_off_open_with_her_own_guns() {
    let disk = MemoryStorage::new();
    let mut p = Play::aboard(&disk, &[]).rich();
    p.ask(ANN, buy(PartKind::Cooler, part(Maker::Reefwright, Grade::B, 2), true)).unwrap();
    p.sys().hull = 300.0;
    p.game.save();
    let key = format!("{:032x}", p.item(ANN).0);
    let good = serde_json::to_value(p.saved()).unwrap();
    drop(p);
    let stock: Vec<_> = SystemsSpec::tern().hardpoints.into_iter().map(|h| h.fitted).collect();
    let big = serde_json::json!([{ "gun": { "model": "Pike Single", "size": 8 }, "paid": 9_000_000 }, { "gun": { "model": "Gravel", "size": 3 }, "paid": 100 }]);
    let unknown = serde_json::json!([{ "gun": null, "paid": 0 }, { "gun": { "model": "A very big gun", "size": 1 }, "paid": 5 }]);
    let long = serde_json::json!((0..40).map(|_| serde_json::json!({ "gun": null, "paid": -5 })).collect::<Vec<_>>());
    for (say, mounts) in [("before guns", None), ("none", Some(serde_json::json!([]))), ("too big", Some(big)), ("unknown", Some(unknown)), ("too many", Some(long)), ("not a list", Some(serde_json::json!("guns")))] {
        let mut old = good.clone();
        let o = old.as_object_mut().unwrap();
        match &mounts {
            Some(m) => drop(o.insert("mounts".into(), m.clone())),
            None => {
                for gone in ["loose", "mounts", "docked"] {
                    o.remove(gone);
                }
                for p in o["parts"].as_array_mut().unwrap() {
                    for gone in ["open", "out", "paid"] {
                        p.as_object_mut().unwrap().remove(gone);
                    }
                }
            }
        }
        let records = vec![RecordChange::put(SYSTEMS, key.clone(), serde_json::to_vec(&old).unwrap())];
        Ledger::open(disk.clone()).unwrap().commit(Batch { tx: TxId(rand::random()), entries: Vec::new(), records }).unwrap();
        let mut p = Play::aboard(&disk, &[]);
        let guns: Vec<_> = p.sys().mounts.iter().map(|m| m.gun.clone()).collect();
        let hull = p.sys().hull;
        match say {
            // Only the mount that makes no sense is put right.
            "too big" => assert_eq!((guns[0].clone(), guns[1].as_ref().unwrap().model.as_str(), p.sys().mounts[0].paid), (stock[0].clone(), "Gravel", 0), "{say}"),
            "unknown" => assert_eq!(guns, [None, stock[1].clone()], "{say}"),
            _ => assert_eq!(guns, stock, "{say}"),
        }
        if say != "not a list" {
            assert!((hull - 300.0).abs() < 1.0, "{say}: {hull}");
        }
        p.run(30);
    }
}

#[test]
fn whoever_sees_her_learns_of_her_guns() {
    let mut p = Play::aboard(&MemoryStorage::new(), &[]).rich();
    p.game.combat_mut().unwrap().dock_everywhere(true);
    let (ship, his) = (p.ship(), p.game.ship(p.item(BOB)).unwrap().0);
    p.fly_to(ANN, EMPTY);
    p.fly_to(BOB, EMPTY + DVec3::X * 300.0);
    p.game.move_person(BOB, Pose { frame: FrameId::Interior(his), pos: ASIDE, rot: DQuat::IDENTITY });
    p.run(40);
    assert_eq!(p.contact(BOB, ship).expect("she is near").guns, Vec::new(), "as she was built");
    p.told.retain(|(_, m)| matches!(m, ToClient::Welcome { .. }));
    p.ask(ANN, gun("Gravel", 3)).unwrap();
    p.run(1);
    let guns = p.contact(BOB, ship).expect("told at once").guns;
    assert_eq!((guns.len(), guns[1].as_ref().unwrap().model.as_str()), (2, "Gravel"));
    assert!(p.contact(ANN, ship).is_some_and(|c| c.guns == guns), "and those aboard");

    // Out of sight, changed again, and back.
    p.fly_to(BOB, EMPTY + DVec3::X * 3.0e9);
    p.run(60);
    assert!(p.told.iter().any(|(a, m)| *a == BOB && matches!(m, ToClient::Despawn { id } if *id == ship)), "out of sight");
    p.told.retain(|(_, m)| matches!(m, ToClient::Welcome { .. }));
    p.ask(ANN, Ask::Refit(Refit::Gun { mount: 0, gun: None })).unwrap();
    p.run(5);
    assert!(p.contact(BOB, ship).is_none(), "nobody hears of a ship they cannot see");
    p.fly_to(BOB, EMPTY + DVec3::X * 300.0);
    p.run(60);
    let guns = p.contact(BOB, ship).expect("in sight again").guns;
    assert!(guns[0].is_none() && guns[1].as_ref().unwrap().model == "Gravel", "{guns:?}");
}

/// In a world for playing, where people can be hurt.
#[test]
fn sys_013_a_vented_room_harms_whoever_has_no_helmet_and_nobody_else() {
    let mut p = Play::flying(&[Preview::Fight]);
    let piece = Held::Piece { slot: "helmet".into() };
    p.request(BOB, Action::Fight(FightAction::Move { what: piece, from: Nook::Worn, to: Nook::Bag, count: 1, onto: None })).unwrap();
    let engineer = SystemsSpec::tern().rooms.iter().position(|r| r.name == "engineer").unwrap();
    p.stand(ANN, ASIDE);
    p.stand(BOB, ASIDE + DVec3::Z * 0.8);
    p.run(30);
    let health = |p: &Play, who| p.game.fighting().unwrap().body_of(who).unwrap().health();
    let was = (health(&p, ANN), health(&p, BOB));
    assert_eq!(was.0, was.1);
    p.sys().rooms[engineer].fire = 0.05;
    p.ask(ANN, Ask::Order(Order::Vent { room: engineer, open: true })).unwrap();
    p.run(30 * 30);
    let r = p.sys().rooms[engineer];
    assert!(r.fire == 0.0 && r.air < 0.1, "{r:?}");
    // The fire had a second or two to singe her.
    assert!(health(&p, ANN).iter().all(|x| *x > 0.99), "she wears hers: {:?}", health(&p, ANN));
    let now = health(&p, BOB);
    assert!(now.iter().sum::<f32>() < was.1.iter().sum::<f32>() - 0.1, "{now:?}");
}

/// The whole server with raiders about: whoever is in a seat or a room of a player's ship is a player.
#[test]
fn sys_018_nobody_computer_run_is_ever_aboard_a_players_ship() {
    let mut p = Play::flying(&[]);
    let ship = p.ship();
    p.stand(ANN, DVec3::new(0.0, 1.15, -17.0));
    p.request(ANN, Action::Interact { target: ship, point: PILOT.into() }).unwrap();
    let real = [p.id(ANN), p.id(BOB)];
    let world = tl_world::World::tamber();
    let mut next = 900_000;
    let mut id = || { next += 1; EntityId(next) };
    let only = |p: &mut Play| {
        let all: Vec<_> = p.game.ships_mut().map(|s| s.0).collect();
        let c = p.game.combat_mut().unwrap();
        for s in &all {
            let aboard: Vec<_> = c.systems(*s).map(|(s, _)| s.people.iter().map(|x| x.id).collect()).unwrap_or_default();
            assert!(aboard.iter().all(|x| real.contains(x)), "{aboard:?} in {s:?}");
        }
        for (_, m) in &p.told {
            if let ToClient::Event(GameEvent::Seated { who, ship, .. }) = m {
                assert!(real.contains(who) || !all.contains(ship), "{who:?} sat down in {ship:?}");
            }
        }
        all.len()
    };
    let before = only(&mut p);
    let at = Pose { frame: FrameId::System, pos: EMPTY + DVec3::new(0.0, 200.0, -1_200.0), rot: DQuat::IDENTITY };
    let gang = p.game.combat_mut().unwrap().gang(&world, 1, &["scrap", "scrap", "scrap"], &at, 200.0, &mut id);
    assert_eq!(gang.len(), 3);
    // Seats stay empty, whatever they do to her, for a minute and a half.
    for _ in 0..90 * 30 / 5 {
        p.run(5);
        only(&mut p);
    }
    assert!(p.tells(ANN).any(|t| matches!(t, Tell::Fired(f) if gang.iter().any(|g| g.0 == f.ship))), "they fought");

    // One of them is beaten and clamped on to, which makes her a player's ship too.
    gang.iter().for_each(|g| p.game.combat_mut().unwrap().remove(g.0));
    p.fly_to(ANN, EMPTY);
    p.game.combat_mut().unwrap().keep_whole(ship);
    let near = Pose { pos: EMPTY + DVec3::new(45.0, 12.0, -30.0), ..at };
    let raider = p.game.combat_mut().unwrap().raider(&world, "scrap", &near, Velocity::default(), &mut id).unwrap();
    p.run(2);
    for _ in 0..200 {
        let c = p.game.combat_mut().unwrap();
        let (s, spec) = c.systems(raider).unwrap();
        assert!(!s.people.is_empty(), "her own crew");
        if s.status(spec) == Status::Disabled {
            break;
        }
        c.harm(ship, raider, 60.0);
    }
    p.run(30 * 13);
    p.ask(ANN, Ask::Target(Some(raider))).unwrap();
    p.ask(ANN, Ask::Clamp).unwrap();
    for _ in 0..30 * 30 / 5 {
        p.run(5);
        only(&mut p);
    }
    assert_eq!(only(&mut p), before + 1, "the prize counts as a ship of theirs");
}
