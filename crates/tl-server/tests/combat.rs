//! Several people in one ship, fighting, mending and being fetched home, on the real server
//! without a network.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_combat::{decode_all, encode, Ask, Report, Tell};
use tl_core::{msg::*, ship::PilotInput, AccountId, EntityId, FrameId, ItemId, Pose, TxId, Velocity};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::{game::{Game, Start, PILOT}, preview::Preview};
use tl_systems::{Damage, Hit, Order, PartKind, Status};

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
/// Empty space, far from any port.
const EMPTY: DVec3 = DVec3::new(1.0e8, 2.0e7, 5.0e7);

fn specs() -> HashMap<String, ShipSpec> {
    let dir = concat!(env!("CARGO_MANIFEST_DIR"), "/../../data/ships");
    let files = std::fs::read_dir(dir).unwrap().map(|f| f.unwrap().path()).filter(|p| p.extension().is_some_and(|e| e == "ron"));
    files.map(|p| (p.file_stem().unwrap().to_string_lossy().into_owned(), ShipSpec::from_ron(&std::fs::read_to_string(&p).unwrap()).unwrap())).collect()
}

/// `asked` as well switches combat on by name, as `--preview combat` does.
fn open(disk: &MemoryStorage, asked: bool) -> Game<MemoryStorage> {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let mut game = Game::open(disk.clone(), Content::load(&data).unwrap(), specs(), 1_000).unwrap();
    game.start = Start::Seat;
    if asked {
        game.turn_on(Preview::Combat).unwrap();
    }
    game
}

/// A game with what everybody has been told, and what their hands do.
struct Play {
    game: Game<MemoryStorage>,
    hands: HashMap<AccountId, PilotInput>,
    told: Vec<(AccountId, ToClient)>,
}

impl Play {
    fn new(game: Game<MemoryStorage>) -> Self {
        Self { game, hands: HashMap::new(), told: Vec::new() }
    }
    /// Ann at the controls and Bob beside her, in empty space.
    fn crewed(disk: &MemoryStorage) -> Self {
        let mut p = Self::new(open(disk, true));
        p.game.join(ANN, "Ann").unwrap();
        p.game.join(BOB, "Bob").unwrap();
        let ship = p.ship();
        p.stand(BOB, DVec3::new(0.0, 1.15, -16.5));
        p.ask(BOB, Action::Interact { target: ship, point: "seat_copilot".into() }).unwrap();
        p.fly_to(EMPTY);
        p.run(5);
        p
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
        (s.pose, s.vel) = (Pose { frame: FrameId::System, pos, rot: DQuat::IDENTITY }, Velocity::default());
    }
    fn stand(&mut self, who: AccountId, pos: DVec3) {
        let ship = self.ship();
        self.game.move_person(who, Pose { frame: FrameId::Interior(ship), pos, rot: DQuat::IDENTITY });
    }
    fn ask(&mut self, who: AccountId, action: Action) -> Result<(), Refusal> {
        self.game.request(who, TxId(rand::random()), action)
    }
    fn combat(&mut self, who: AccountId, ask: Ask) -> Result<(), Refusal> {
        self.ask(who, Action::Combat(encode(&ask)))
    }
    fn run(&mut self, ticks: u32) {
        for _ in 0..ticks {
            let hands = &self.hands;
            self.game.step(|who, _| hands.get(&who).map_or(Control::None, |p| Control::Pilot(*p)));
            self.told.extend(self.game.take_out());
        }
    }
    fn tells(&self, who: AccountId) -> impl Iterator<Item = Tell> + '_ {
        self.told.iter().filter(move |(a, _)| *a == who).flat_map(|(_, m)| match m {
            ToClient::Combat(b) => decode_all(b).expect("whatever we send can be read"),
            _ => Vec::new(),
        })
    }
    fn report(&self, who: AccountId) -> Report {
        self.tells(who).filter_map(|t| match t { Tell::Report(r) => Some(*r), _ => None }).last().expect("a report")
    }
    fn raider(&mut self, off: DVec3) -> EntityId {
        let (pose, vel) = self.game.ship(self.item()).map(|(_, s)| (s.pose, s.vel)).unwrap();
        let world = tl_world::World::tamber();
        let mut n = 900_000;
        let at = Pose { pos: pose.pos + off, ..pose };
        self.game.combat_mut().unwrap().raider(&world, "scrap", &at, vel, &mut || { n += 1; EntityId(n) }).unwrap()
    }
    fn spawned(&self, who: AccountId, id: EntityId) -> bool {
        self.told.iter().any(|(a, m)| *a == who && matches!(m, ToClient::Spawn { id: i, .. } if *i == id))
    }
    fn money(&self, who: AccountId) -> i64 {
        self.game.jobs().ledger().credits(who)
    }
    fn hurt(&mut self, damage: f64) {
        let ship = self.ship();
        let spec = tl_systems::SystemsSpec::named("tern").unwrap();
        let sys = self.game.combat_mut().unwrap().systems_mut(ship).unwrap();
        // On the nose, well clear of the engine room.
        for _ in 0..2 {
            let hit = Hit { at: DVec3::NEG_Z * 18.0, dir: DVec3::Z, damage, kind: Damage::Shell, weak_spots: false };
            tl_systems::hit(sys, &spec, &hit, &mut Vec::new());
        }
    }
    fn hull(&mut self) -> f64 {
        let ship = self.ship();
        self.game.combat_mut().unwrap().systems(ship).unwrap().0.hull
    }
}

#[test]
fn combat_is_on_without_being_asked_for() {
    for asked in [false, true] {
        let disk = MemoryStorage::new();
        let mut p = Play::new(open(&disk, asked));
        p.game.join(ANN, "Ann").unwrap();
        p.fly_to(EMPTY);
        p.hands.insert(ANN, PilotInput { aim: DVec3::NEG_Z, trigger: 1, ..Default::default() });
        p.run(30 * 11);
        // Clients hear of it as of a preview, once, whether or not it was asked for by name.
        let listed: Vec<_> = p
            .told
            .iter()
            .filter_map(|(_, m)| match m {
                ToClient::Welcome { previews, .. } => Some(previews.clone()),
                _ => None,
            })
            .collect();
        assert_eq!(listed, [["combat"]]);
        assert_ne!(p.combat(ANN, Ask::Repair), Err(Refusal::Invalid));
        let ship = p.ship();
        assert!(p.tells(ANN).any(|t| matches!(t, Tell::Fired(f) if f.ship == ship)), "her guns fire");
        assert!(p.game.combat_mut().unwrap().systems(ship).is_some());
        let mut books = tl_ledger::Ledger::open(disk).unwrap();
        assert!(!books.records("ship_systems").unwrap().is_empty());
    }
}

#[test]
fn a_pilot_and_a_gunner_beat_a_raider_and_share_the_bounty() {
    let mut p = Play::crewed(&MemoryStorage::new());
    let before = (p.money(ANN), p.money(BOB));
    let id = p.raider(DVec3::new(0.0, 150.0, -900.0));
    p.run(10);
    assert!(p.spawned(ANN, id) && p.spawned(BOB, id));
    assert!(p.tells(BOB).any(|t| matches!(t, Tell::Contact(c) if c.ship == id)));
    let gunner_only = |p: &Play| p.tells(ANN).filter(|t| matches!(t, Tell::Fired(f) if f.ship == p.ship() && f.hardpoint == 1)).count();
    for _ in 0..30 * 240 {
        let Some(s) = p.game.combat_mut().unwrap().npc(id).map(|n| n.1.clone()) else { break };
        let me = p.game.ship(p.item()).unwrap().1.clone();
        // A raider that has had enough runs, and one that gets away pays nothing: she keeps up.
        if s.pose.pos.distance(me.pose.pos) > 1_500.0 {
            let item = p.item();
            let mine = p.game.ship_mut(item).unwrap();
            (mine.pose.pos, mine.vel) = (s.pose.pos + DVec3::Y * 500.0, Velocity { linear: s.vel.linear, ..mine.vel });
            p.run(1);
            continue;
        }
        let (gap, drift) = (s.pose.pos - me.pose.pos, s.vel.linear - me.vel.linear);
        let aim = me.pose.rot.inverse() * (gap + drift * gap.length() / 1100.0);
        let (axis, angle) = DQuat::from_rotation_arc(DVec3::NEG_Z, aim.normalize()).to_axis_angle();
        let turn = (axis * angle * 2.0).clamp(DVec3::NEG_ONE, DVec3::ONE);
        p.hands.insert(ANN, PilotInput { aim, trigger: 1, rotate: turn, ..Default::default() });
        p.hands.insert(BOB, PilotInput { aim, trigger: 1, ..Default::default() });
        p.run(1);
        if p.money(ANN) > before.0 {
            break;
        }
    }
    assert!(gunner_only(&p) > 5, "Bob's turret fired, and Ann saw it");
    assert!(p.tells(BOB).any(|t| matches!(t, Tell::Hit { ship, .. } if ship == id)));
    assert_eq!((p.money(ANN) - before.0, p.money(BOB) - before.1), (450, 450));
}

#[test]
fn everybody_knows_the_ships_they_see_and_the_damage_on_them() {
    let mut p = Play::crewed(&MemoryStorage::new());
    let ship = p.ship();
    let names = |p: &Play, who| p.tells(who).filter_map(|t| match t { Tell::Contact(c) if c.ship == ship => Some(c.name), _ => None }).last();
    for who in [ANN, BOB] {
        assert!(names(&p, who).is_some_and(|n| n.starts_with("Ann's")), "{:?}", names(&p, who));
    }
    p.game.combat_mut().unwrap().harm(EntityId(1), ship, 700.0);
    p.run(35);
    let marks = |p: &Play, who| p.tells(who).filter_map(|t| match t { Tell::Look { ship: s, look } if s == ship => Some(look.marks), _ => None }).last();
    assert!(marks(&p, ANN).is_some_and(|m| m.len() == 1) && marks(&p, ANN) == marks(&p, BOB));
}

#[test]
fn a_raider_nobody_has_found_is_never_sent() {
    let mut p = Play::crewed(&MemoryStorage::new());
    let id = p.raider(DVec3::new(0.0, 0.0, 60_000.0));
    p.run(30);
    assert!(!p.spawned(ANN, id) && !p.spawned(BOB, id));
    let snap = p.game.snapshot(ANN).unwrap().0;
    assert!(snap.entities.iter().all(|e| e.id != id));
    assert_eq!(p.combat(ANN, Ask::Target(Some(id))), Err(Refusal::Gone), "nor can it be guessed at");
}

#[test]
fn sys_014_bob_patches_her_in_flight_and_a_dock_does_the_rest_once() {
    let disk = MemoryStorage::new();
    let mut p = Play::crewed(&disk);
    let ship = p.ship();
    let part = |p: &mut Play| p.game.combat_mut().unwrap().systems(ship).unwrap().0.part(PartKind::Cooler).health;
    p.hurt(300.0);
    p.game.combat_mut().unwrap().systems_mut(ship).unwrap().part_mut(PartKind::Cooler).health = 0.1;
    let hurt = p.hull();
    // From his seat he cannot, and across the ship he cannot either.
    let use_it = |p: &mut Play| p.ask(BOB, Action::Interact { target: ship, point: "term_cooler".into() });
    assert_eq!(use_it(&mut p), Err(Refusal::Busy));
    p.stand(BOB, DVec3::new(0.0, 0.3, -11.0));
    assert_eq!(use_it(&mut p), Err(Refusal::TooFar));
    p.stand(BOB, DVec3::new(0.8, -2.05, 4.0));
    p.run(2);
    let was = part(&mut p);
    for _ in 0..12 {
        let _ = use_it(&mut p); // pressing again half way through does no harm
        p.run(30 * 4);
    }
    let patched = part(&mut p);
    assert!(patched > was && patched < 1.0, "{was} to {patched}: better, not good as new");
    assert_eq!(p.combat(BOB, Ask::Repair), Err(Refusal::TooFar), "no dock out here");

    // A crash keeps the damage.
    p.game.save();
    let hull = p.hull();
    assert!((hull - hurt).abs() < 1.0);
    let mut p = Play::new(open(&disk, true));
    p.game.join(ANN, "Ann").unwrap();
    assert!((p.hull() - hull).abs() < 1.0);

    // Home, and she pays once however often she asks, even if the server dies half way.
    p.combat(ANN, Ask::Tow).unwrap_err();
    let item = p.item();
    {
        let mut fresh = Play::new(open(&MemoryStorage::new(), false));
        fresh.game.join(ANN, "Ann").unwrap();
        let pose = fresh.game.ship(fresh.item()).unwrap().1.pose;
        let s = p.game.ship_mut(item).unwrap();
        (s.pose, s.vel, s.visible.gear) = (pose, Velocity::default(), 1.0);
    }
    p.hands.insert(ANN, PilotInput { gear_down: true, ..Default::default() });
    // Hits land at random, so the bill is set here. She can fly, so a bill she cannot pay is refused.
    let hull_at = |p: &mut Play, share: f64, parts: f64| {
        let ship = p.ship();
        let sys = p.game.combat_mut().unwrap().systems_mut(ship).unwrap();
        sys.rooms.iter_mut().for_each(|r| r.fire = 0.0); // or the bill grows while she reads it
        sys.parts.iter_mut().for_each(|p| p.health = parts as _);
        sys.hull = tl_systems::SystemsSpec::tern().hull * share;
        p.run(60);
        p.report(ANN).docked.expect("standing in the hangar").quote
    };
    let before = p.money(ANN);
    let dear = hull_at(&mut p, 0.5, 0.6);
    assert!(dear.price > before, "{} for {before}", dear.price);
    assert_eq!(p.combat(ANN, Ask::Repair), Err(Refusal::NotAllowed));
    assert_eq!(p.money(ANN), before);
    let quote = hull_at(&mut p, 0.95, 1.0);
    assert!(quote.price > 0 && quote.price <= before && quote.seconds > 1);
    let tx = TxId(rand::random());
    let price = quote.price;
    p.game.request(ANN, tx, Action::Combat(encode(&Ask::Repair))).unwrap();
    assert_eq!(p.game.request(ANN, tx, Action::Combat(encode(&Ask::Repair))), Err(Refusal::Busy));
    assert_eq!(p.money(ANN), before - price);
    drop(p);
    let mut p = Play::new(open(&disk, true));
    p.game.join(ANN, "Ann").unwrap();
    assert_eq!(p.money(ANN), before - price);
    assert_eq!(p.hull(), tl_systems::SystemsSpec::tern().hull);
    // And the save still opens with combat off.
    drop(p);
    let mut p = Play::new(open(&disk, false));
    p.game.join(ANN, "Ann").unwrap();
    p.run(5);
}

#[test]
fn a_wreck_and_a_tow_bring_everybody_home() {
    for tow in [false, true] {
        let mut p = Play::crewed(&MemoryStorage::new());
        let (ship, item, before) = (p.ship(), p.item(), p.money(ANN));
        p.game.ship_mut(item).unwrap().fuel = 0.0;
        let sys = p.game.combat_mut().unwrap().systems_mut(ship).unwrap();
        sys.hull = 0.0;
        if !tow {
            sys.structure = 0.0;
        }
        let status = p.game.combat_mut().unwrap().systems(ship).map(|(s, spec)| s.status(spec)).unwrap();
        assert_eq!(status, if tow { Status::Disabled } else { Status::Destroyed });
        if tow {
            p.run(30);
            p.combat(BOB, Ask::Tow).unwrap();
        }
        p.run(60);
        let (id, s) = p.game.ship(item).map(|(id, s)| (id, s.clone())).unwrap();
        assert_eq!(id, ship);
        assert_eq!(s.pose.frame, FrameId::Body(tl_world::body::CORRIN));
        assert!(s.on_ground() && s.fuel > 0.0, "tow {tow}: {s:?}");
        assert_eq!(p.hull(), tl_systems::SystemsSpec::tern().hull);
        assert_eq!(p.game.jobs().ledger().holder(item).unwrap().place, tl_ledger::Place::Site("corrin.hangar".into()));
        for who in [ANN, BOB] {
            let snap = p.game.snapshot(who).unwrap().0;
            let heat = snap.own_ship.expect("still in their seats").heat;
            assert!(heat > 0.0 && heat < 0.82, "a ship that is running is warm, and not at its limit: {heat}");
        }
        assert_eq!(p.money(ANN) + p.money(BOB), 2 * before - 400);
        p.ask(ANN, Action::LeaveSeat).unwrap();
        p.ask(ANN, Action::Interact { target: ship, point: PILOT.into() }).unwrap();
    }
}

/// The button that a wreck's pilot is shown asks the tower, not the engineer's screen.
#[test]
fn a_wreck_towed_by_the_tower_can_fly_again() {
    let mut p = Play::crewed(&MemoryStorage::new());
    let (ship, item) = (p.ship(), p.item());
    p.game.combat_mut().unwrap().systems_mut(ship).unwrap().hull = 0.0;
    p.run(30);
    assert_eq!(p.game.ship(item).unwrap().1.hull, 0.0);
    p.ask(ANN, Action::HailTower { station: tl_world::body::CORRIN }).unwrap();
    p.run(60);
    let s = p.game.ship(item).unwrap().1.clone();
    assert!(s.hull >= 0.4 && !s.faults.engines_dead && s.on_ground(), "{s:?}");
}

#[test]
fn damage_goes_along_to_another_server() {
    for on in [true, false] {
        let mut a = Play::new(open(&MemoryStorage::new(), true));
        a.game.join(ANN, "Ann").unwrap();
        a.run(60);
        a.hurt(300.0);
        let (hull, item) = (a.hull(), a.item());
        let parcel = a.game.pack(&[ANN], TxId(77), "b").unwrap();
        // A server without combat keeps the record for later.
        let there = MemoryStorage::new();
        let mut b = Play::new(open(&there, on));
        b.game.unpack(&parcel).unwrap();
        if !on {
            b.game.save();
            b = Play::new(open(&there, true));
        }
        b.game.join(ANN, "Ann").unwrap();
        assert_eq!(b.item(), item);
        assert!((b.hull() - hull).abs() < 1.0 && hull < tl_systems::SystemsSpec::tern().hull - 1.0, "{hull} there, {} here", b.hull());
    }
}

#[test]
fn a_hit_holds_the_wick_and_the_dark_has_no_guns_or_shields() {
    let mut p = Play::new(open(&MemoryStorage::new(), true));
    p.game.turn_on(Preview::Wick).unwrap();
    p.game.join(ANN, "Ann").unwrap();
    p.fly_to(EMPTY);
    p.run(60);
    let ship = p.ship();
    let hold = |p: &mut Play| p.game.wicks_mut().unwrap().get(ship).unwrap().hold;
    assert_eq!(hold(&mut p), None);

    // Shooting at somebody and missing holds nobody. Hitting them does.
    let id = p.raider(DVec3::new(0.0, 0.0, -300.0));
    let mut fired = false;
    for _ in 0..30 * 20 {
        let Some(at) = p.game.combat_mut().unwrap().npc(id).map(|n| n.1.pose.pos) else { break };
        let me = p.game.ship(p.item()).unwrap().1.pose;
        let aim = me.rot.inverse() * (at - me.pos);
        p.hands.insert(ANN, PilotInput { aim, trigger: 1, rotate: DVec3::ZERO, ..Default::default() });
        p.run(1);
        fired |= p.tells(ANN).any(|t| matches!(t, Tell::Fired(_)));
        if p.tells(ANN).any(|t| matches!(t, Tell::Hit { .. })) {
            break;
        }
    }
    p.run(2);
    assert!(fired && hold(&mut p) == Some(tl_flight::wick::Hold::Fight), "{:?}", hold(&mut p));

    // Just through: nothing fires, and what hits her goes straight to the plates.
    p.game.combat_mut().unwrap().remove(id);
    p.run(90);
    p.told.clear();
    p.game.wicks_mut().unwrap().get_mut(ship).unwrap().wick.dark = 3.0;
    p.run(3);
    p.told.clear();
    p.hands.insert(ANN, PilotInput { aim: DVec3::NEG_Z * 500.0, trigger: 1, ..Default::default() });
    p.run(30);
    assert!(!p.tells(ANN).any(|t| matches!(t, Tell::Fired(_))), "dark");
    let shield = |p: &mut Play| p.game.combat_mut().unwrap().systems(ship).unwrap().0.shield.sides.clone();
    let before = shield(&mut p);
    p.hurt(50.0);
    assert_eq!(shield(&mut p), before, "the shield is not up to stop anything");
    p.run(90);
    assert!(p.tells(ANN).any(|t| matches!(t, Tell::Fired(_))), "and then she can fight again");
}

#[test]
fn beginners_are_not_ambushed_until_their_first_job_is_done() {
    let disk = MemoryStorage::new();
    let mut p = Play::crewed(&disk);
    p.run(31);
    let ship = p.ship();
    assert!(p.game.combat_mut().unwrap().is_spared(ship));
    drop(p);
    // Once they have finished one, raiders take them as they come.
    let mut l = tl_ledger::Ledger::open(disk.clone()).unwrap();
    let mut rows = l.records(tl_jobs::KIND_PLAYER).unwrap();
    for (_, row) in &mut rows {
        let mut player: serde_json::Value = serde_json::from_slice(row).unwrap();
        player["done"] = serde_json::json!({ "medicine": 1 });
        *row = serde_json::to_vec(&player).unwrap();
    }
    let records = rows.into_iter().map(|(k, r)| tl_ledger::RecordChange::put(tl_jobs::KIND_PLAYER, k, r)).collect();
    l.commit(tl_ledger::Batch { tx: TxId(77), entries: vec![], records }).unwrap();
    drop(l);
    let mut p = Play::crewed(&disk);
    p.run(31);
    let ship = p.ship();
    assert!(!p.game.combat_mut().unwrap().is_spared(ship));
}

#[test]
fn a_ship_hurt_before_there_was_combat_is_still_hurt_with_it() {
    for hull in [0.0, 0.4, 1.0] {
        let disk = MemoryStorage::new();
        let mut old = Play::new(open(&disk, false));
        old.game.join(ANN, "Ann").unwrap();
        old.fly_to(EMPTY);
        let item = old.item();
        old.run(30);
        old.game.ship_mut(item).unwrap().hull = hull;
        old.game.save();
        drop(old);
        // A save from before there was ship combat holds nothing of her insides.
        let mut books = tl_ledger::Ledger::open(disk.clone()).unwrap();
        let systems = books.records("ship_systems").unwrap();
        assert!(!systems.is_empty());
        let records = systems.into_iter().map(|(key, _)| tl_ledger::RecordChange::delete("ship_systems", key)).collect();
        books.commit(tl_ledger::Batch { tx: TxId(rand::random()), entries: Vec::new(), records }).unwrap();
        assert!(books.records("ship_systems").unwrap().is_empty());
        let mut p = Play::new(open(&disk, true));
        p.game.join(ANN, "Ann").unwrap();
        p.run(30);
        let now = p.game.ship(item).unwrap().1.clone();
        assert!((now.hull - hull).abs() < 0.02, "{} for {hull}", now.hull);
        assert_eq!(now.faults.engines_dead, hull == 0.0);
        if hull == 0.0 {
            // And there is a way home.
            p.ask(ANN, Action::HailTower { station: tl_world::body::CORRIN }).unwrap();
            p.run(30);
            assert!(!p.game.ship(item).unwrap().1.faults.engines_dead);
        }
    }
}

/// The air of the ship's systems and the air people breathe were two things: a hole harmed nobody, and
/// opening the ramp in space put no fire out.
#[test]
fn sys_013_holes_vents_ramps_and_smoke_are_in_the_air_people_breathe() {
    let mut p = Play::crewed(&MemoryStorage::new());
    let ship = p.ship();
    let room = |p: &mut Play, name: &str| {
        let (sys, spec) = p.game.combat_mut().unwrap().systems(ship).unwrap();
        let r = sys.rooms[spec.rooms.iter().position(|r| r.name == name).unwrap()];
        (r.air, r.fire, r.smoke)
    };
    let set = |p: &mut Play, name: &str, f: fn(&mut tl_systems::state::RoomState)| {
        let i = p.game.combat_mut().unwrap().systems(ship).unwrap().1.rooms.iter().position(|r| r.name == name).unwrap();
        f(&mut p.game.combat_mut().unwrap().systems_mut(ship).unwrap().rooms[i]);
    };
    let suit = |p: &Play| p.game.own_view(BOB).unwrap().0.own_person.unwrap();
    p.stand(BOB, DVec3::new(0.0, -2.05, 3.0));
    p.run(30);
    assert_eq!(suit(&p).outside, tl_core::person::Outside::Safe);

    // Smoke first: air enough, but not to breathe.
    set(&mut p, "engineer", |r| r.smoke = 0.9);
    p.run(15);
    assert_eq!(suit(&p).outside, tl_core::person::Outside::Bad);

    // A hole takes the air, the smoke and the fire, and the shut door keeps the hold.
    set(&mut p, "engineer", |r| (r.fire, r.breach) = (0.4, 0.05));
    p.run(30 * 20);
    let (air, fire, smoke) = room(&mut p, "engineer");
    assert!(air < 0.1 && fire == 0.0 && smoke < 0.1, "{air} {fire} {smoke}");
    assert_eq!(suit(&p).outside, tl_core::person::Outside::None);
    assert!(suit(&p).air < 1.0 && room(&mut p, "hold").0 > 0.95);

    // Mended, the air plant fills it again.
    set(&mut p, "engineer", |r| r.breach = 0.0);
    p.run(30 * 70);
    assert!(room(&mut p, "engineer").0 > 0.95);
    assert_eq!(suit(&p).outside, tl_core::person::Outside::Safe);

    // A burning hold goes out when the ramp is opened, which has to be asked for twice.
    set(&mut p, "hold", |r| r.fire = 0.5);
    for _ in 0..2 {
        p.stand(BOB, DVec3::new(-1.8, -2.05, -9.0));
        p.ask(BOB, Action::Interact { target: ship, point: "door_cargo".into() }).unwrap();
        p.run(5);
    }
    p.stand(BOB, DVec3::new(0.0, 0.25, -5.8));
    p.run(30 * 25);
    let (air, fire, _) = room(&mut p, "hold");
    assert!(air < 0.1 && fire == 0.0, "{air} {fire}");
    assert!(room(&mut p, "bunks").0 > 0.95);
}

/// Venting a room from its own controls shuts its doors first, so only its own air goes.
#[test]
fn sys_013_a_vented_room_puts_its_fire_out_and_keeps_the_rest_of_the_air() {
    let mut p = Play::crewed(&MemoryStorage::new());
    let ship = p.ship();
    let (engineer, hold) = {
        let (_, spec) = p.game.combat_mut().unwrap().systems(ship).unwrap();
        let at = |n: &str| spec.rooms.iter().position(|r| r.name == n).unwrap();
        (at("engineer"), at("hold"))
    };
    let cabin = tl_sim::cabin::cabin("tern").unwrap();
    let door = cabin.doors.iter().find(|d| d.joins.iter().any(|r| r == "engineer") && !d.is_outer()).unwrap();
    p.stand(BOB, DVec3::new(0.0, -2.05, 3.0));
    p.run(5);
    p.stand(BOB, door.pos);
    p.ask(BOB, Action::Interact { target: ship, point: door.name.clone() }).unwrap();
    p.stand(BOB, DVec3::new(0.0, -2.05, 3.0));
    p.run(60);
    let rooms = |p: &mut Play| {
        let (sys, _) = p.game.combat_mut().unwrap().systems(ship).unwrap();
        (sys.rooms[engineer], sys.rooms[hold], sys.doors.iter().filter(|d| **d).count())
    };
    let open = rooms(&mut p).2;
    p.game.combat_mut().unwrap().systems_mut(ship).unwrap().rooms[engineer].fire = 0.5;
    p.combat(BOB, Ask::Order(Order::Vent { room: engineer, open: true })).unwrap();
    p.run(30 * 25);
    let (e, h, now) = rooms(&mut p);
    assert!(now < open, "its door shut: {open} to {now}");
    assert!(e.fire == 0.0 && e.air < 0.1 && h.air > 0.9, "{e:?} {h:?}");
    assert_eq!(p.game.own_view(BOB).unwrap().0.own_person.unwrap().outside, tl_core::person::Outside::None);
    p.combat(BOB, Ask::Order(Order::Vent { room: engineer, open: false })).unwrap();
    p.run(30 * 70);
    assert!(rooms(&mut p).0.air > 0.95);
}

/// Whatever goes wrong, and whenever, whoever reads the engineer's screen is told within a quarter of a second.
#[test]
fn sys_011_the_engineer_is_told_within_250_ms() {
    let mut p = Play::crewed(&MemoryStorage::new());
    let ship = p.ship();
    for late in 0..7_u32 {
        p.run(10 + late);
        let now = f64::from(late + 1) / 10.0;
        let sys = p.game.combat_mut().unwrap().systems_mut(ship).unwrap();
        let blocks = if sys.blocks[1] > 2 { sys.blocks[1] - 1 } else { sys.blocks[1] + 1 };
        (sys.rooms[1].fire, sys.blocks[1], sys.parts[1].health, sys.parts[1].temp) = (now, blocks, now, 400.0 + 50.0 * now);
        p.told.clear();
        p.run(tl_core::TICK_HZ / 4);
        let (true_now, told) = (p.game.combat_mut().unwrap().systems(ship).unwrap().0.clone(), p.report(BOB).systems);
        assert_eq!(told.blocks[1], blocks, "begun {late} ticks on");
        assert!((told.parts[1].health - now).abs() < 0.05 && (told.parts[1].temp - true_now.parts[1].temp).abs() < 5.0, "begun {late} ticks on: {:?}", told.parts[1]);
        assert!((told.rooms[1].fire - true_now.rooms[1].fire).abs() < 0.05, "begun {late} ticks on: {:?}", told.rooms[1]);
    }
}
