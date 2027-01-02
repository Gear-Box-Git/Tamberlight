//! Taking a beaten raider: clamped, cut open, taken and sold, on the real server without a network.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_combat::{decode_all, encode, Ask, Side, Tell};
use tl_core::{msg::*, ship::PilotInput, AccountId, EntityId, FrameId, ItemId, Pose, TxId, Velocity};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::{game::{Game, Start, PILOT}, preview::Preview};
use tl_sim::cabin::cabin;
use tl_systems::Status;
use tl_world::{body, World};

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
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
    /// Ann's hands, while she flies.
    hands: PilotInput,
    /// Where Bob floats to, in a ship's axes.
    goal: Option<(EntityId, DVec3)>,
    told: Vec<(AccountId, ToClient)>,
}

impl Play {
    /// Ann at the controls and Bob in the hold, in empty space.
    fn new() -> Self {
        Self::with(&[Preview::Combat])
    }
    fn with(previews: &[Preview]) -> Self {
        let disk = MemoryStorage::new();
        let game = Self::open(&disk, previews);
        let mut p = Self { game, disk, hands: PilotInput::default(), goal: None, told: Vec::new() };
        let ship = p.ship();
        p.put(BOB, FrameId::Interior(ship), DVec3::new(0.0, -2.05, -9.0));
        p.fly_to(Pose { frame: FrameId::System, pos: EMPTY, rot: DQuat::from_rotation_y(0.7) });
        p.run(5);
        p
    }
    fn open(disk: &MemoryStorage, previews: &[Preview]) -> Game<MemoryStorage> {
        let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
        let mut game = Game::open(disk.clone(), Content::load(&data).unwrap(), specs(), 1_000).unwrap();
        game.start = Start::Seat;
        previews.iter().for_each(|p| game.turn_on(*p).unwrap());
        game.join(ANN, "Ann").unwrap();
        game.join(BOB, "Bob").unwrap();
        game
    }
    /// The server dies and starts again with what was saved.
    fn restart(&mut self, previews: &[Preview]) {
        self.disk.restart();
        self.game = Self::open(&self.disk, previews);
        (self.goal, self.hands) = (None, PilotInput::default());
        self.told.clear();
    }
    /// A little over a day later by the clock on the wall. The tests start at 1,000.
    fn next_day(&mut self) {
        self.game.set_now(1_000 + 24 * 3600 + 5);
        self.run(60);
    }
    /// The prize there is, if any.
    fn prize(&mut self) -> Option<EntityId> {
        let all: Vec<_> = self.game.ships_mut().map(|s| s.0).collect();
        let c = self.game.combat_mut().unwrap();
        all.into_iter().find(|id| matches!(c.introduce(*id), Some(Tell::Contact(c)) if c.side == Side::Prize))
    }
    /// The crates aboard her: each one's number, item and place.
    fn crates(&self, id: EntityId) -> Vec<(EntityId, ItemId, Pose)> {
        self.game.crates().crates().filter(|(_, c)| c.held.is_none() && c.pose.frame == FrameId::Interior(id)).map(|(n, c)| (n, c.item, c.pose)).collect()
    }
    /// Bob stands by a crate and takes it: from any side there is room on.
    fn take(&mut self, id: EntityId, n: EntityId, at: Pose) -> Result<(), Refusal> {
        let mut last = Err(Refusal::TooFar);
        for side in 0..12 {
            let way = DQuat::from_rotation_y(f64::from(side) * std::f64::consts::FRAC_PI_6) * DVec3::X;
            self.put(BOB, FrameId::Interior(id), at.pos + way);
            last = self.ask(BOB, Action::PickUp { item: n });
            if last.is_ok() {
                break;
            }
        }
        last
    }
    fn owner(&self, item: ItemId) -> Option<AccountId> {
        self.game.jobs().ledger().holder(item).map(|h| h.owner)
    }
    fn item(&self) -> ItemId {
        self.game.jobs().player(ANN).unwrap().first_ship
    }
    fn ship(&self) -> EntityId {
        self.game.ship(self.item()).unwrap().0
    }
    fn fly_to(&mut self, pose: Pose) {
        let item = self.item();
        let s = self.game.ship_mut(item).unwrap();
        (s.pose, s.vel) = (pose, Velocity::default());
    }
    fn put(&mut self, who: AccountId, frame: FrameId, pos: DVec3) {
        self.game.move_person(who, Pose { frame, pos, rot: DQuat::IDENTITY });
    }
    fn ask(&mut self, who: AccountId, action: Action) -> Result<(), Refusal> {
        self.game.request(who, TxId(rand::random()), action)
    }
    fn combat(&mut self, who: AccountId, ask: Ask) -> Result<(), Refusal> {
        self.ask(who, Action::Combat(encode(&ask)))
    }
    fn press(&mut self, who: AccountId, target: EntityId, point: &str) -> Result<(), Refusal> {
        self.ask(who, Action::Interact { target, point: point.into() })
    }
    fn run(&mut self, ticks: u32) {
        for _ in 0..ticks {
            let hands = self.hands;
            let feet = self.float();
            self.game.step(|who, _| if who == ANN { Control::Pilot(hands) } else { Control::Foot(feet) });
            self.told.extend(self.game.take_out());
        }
    }
    /// Where Bob is in a ship's axes, inside or out.
    fn bob_in(&self, id: EntityId) -> Option<(DVec3, DQuat)> {
        let me = self.game.where_is(BOB)?;
        if me.frame == FrameId::Interior(id) || me.frame == FrameId::Beside(id) {
            return Some((me.pos, me.rot));
        }
        let ship = |i: EntityId| self.game.ship_pose(i);
        let out = match me.frame {
            FrameId::Interior(s) | FrameId::Beside(s) => me.out_of(&ship(s)?),
            _ => me,
        };
        let to = ship(id)?;
        Some((to.rot.inverse() * (out.pos - to.pos), to.rot.inverse() * out.rot))
    }
    /// The jets that take Bob to his goal.
    fn float(&self) -> FootInput {
        let mut input = FootInput { dampeners: true, ..Default::default() };
        if let Some((id, to)) = self.goal {
            let Some((at, rot)) = self.bob_in(id) else { return input };
            let way = rot.inverse() * (to - at);
            input.move_dir = way.clamp_length_max(1.0);
        }
        input
    }
    fn tells(&self, who: AccountId) -> Vec<Tell> {
        let all = self.told.iter().filter(move |(a, _)| *a == who);
        all.flat_map(|(_, m)| match m { ToClient::Combat(b) => decode_all(b).unwrap(), _ => Vec::new() }).collect()
    }
    fn money(&self, who: AccountId) -> i64 {
        self.game.jobs().ledger().credits(who)
    }
    /// A raider of this kind near Ann's ship, who has just been shot to a standstill.
    fn beaten(&mut self, kind: &str, off: DVec3) -> EntityId {
        let me = self.pose(self.ship());
        let mut n = 900_000;
        let at = Pose { pos: me.pos + off, rot: DQuat::from_euler(glam::EulerRot::XYZ, 0.4, 2.0, -0.8), ..me };
        let c = self.game.combat_mut().unwrap();
        let id = c.raider(&World::tamber(), kind, &at, Velocity::default(), &mut || { n += 1; EntityId(n) }).unwrap();
        self.run(2);
        let mine = self.ship();
        for _ in 0..200 {
            let c = self.game.combat_mut().unwrap();
            let (s, spec) = c.systems(id).unwrap();
            if s.status(spec) == Status::Disabled {
                break;
            }
            c.harm(mine, id, 60.0);
        }
        // Until she counts as beaten. A ship left burning can blow up, some minutes later and with all that is in her.
        self.douse(id);
        self.run(30 * 13);
        self.douse(id);
        id
    }
    fn douse(&mut self, id: EntityId) {
        if let Some(s) = self.game.combat_mut().unwrap().systems_mut(id) {
            s.rooms.iter_mut().for_each(|r| r.fire = 0.0);
        }
    }
    /// A beaten raider with somebody left alive in her, and how many they are. Now and then the shots that
    /// beat a small ship also kill everybody aboard, and then it takes another game.
    fn beaten_alive(previews: &[Preview], kind: &str) -> (Self, EntityId, usize) {
        (0..20).find_map(|_| {
            let mut p = Self::with(previews);
            let id = p.beaten(kind, off());
            let fit = p.game.combat_mut().unwrap().systems(id)?.0.people.iter().filter(|x| x.able).count();
            (fit > 0).then_some((p, id, fit))
        }).expect("a crew that lived")
    }
    fn pose(&mut self, id: EntityId) -> Pose {
        self.game.ships_mut().find(|s| s.0 == id).unwrap().1.pose
    }
    /// Ann marks her and clamps on, and waits until the clamps have her.
    fn clamp(&mut self, id: EntityId) {
        self.combat(ANN, Ask::Target(Some(id))).unwrap();
        self.combat(ANN, Ask::Clamp).unwrap();
        self.run(30 * 12);
    }
    /// Just outside her outer door, in her axes, and the door.
    fn porch(&mut self, id: EntityId, model: &str) -> (DVec3, String) {
        let c = cabin(model).unwrap();
        let door = c.doors.iter().find(|d| d.is_outer()).unwrap();
        let way = c.way_out(door).unwrap();
        let _ = id;
        (way.at + way.out * 0.9 - DVec3::Y * 0.9, door.name.clone())
    }
}

/// Near raiders bring themselves to a stop, which this makes sure of.
fn off() -> DVec3 {
    DVec3::new(45.0, 12.0, -30.0)
}

#[test]
fn a_raider_is_clamped_cut_open_taken_and_sold() {
    for kind in ["scrap", "digger", "wren", "magpie", "drudge"] {
        let (mut p, id, _) = Play::beaten_alive(&[Preview::Combat], kind);
        p.clamp(id);
        assert!(p.tells(BOB).contains(&Tell::Prize { ship: id, held: Some(p.ship()), taken: false, locked: true }), "{kind}");
        assert!(p.tells(ANN).iter().any(|t| matches!(t, Tell::Contact(c) if c.ship == id && c.side == Side::Prize)));
        let model = p.game.combat_mut().unwrap().introduce(id).map(|t| match t { Tell::Contact(c) => c.model, _ => panic!() }).unwrap();

        // Bob goes over and cuts his way in.
        let (at, door) = p.porch(id, &model);
        p.put(BOB, FrameId::Beside(id), at);
        p.press(BOB, id, &door).unwrap();
        p.run(30 * 5);
        let done = |p: &Play| p.told.iter().rev().find_map(|(a, m)| match m {
            ToClient::Event(GameEvent::PointChanged { target, point, open }) if *a == ANN && *target == id && *point == format!("cut_{door}") => Some(*open),
            _ => None,
        });
        assert!(done(&p).is_some_and(|d| (0.25..0.45).contains(&d)), "{kind}: {:?}", done(&p));
        p.run(30 * 12);
        assert_eq!(done(&p), Some(1.0), "{kind}");
        let open = |m: &ToClient| matches!(m, ToClient::Event(GameEvent::PointChanged { target, point, open }) if *target == id && *point == door && *open == 1.0);
        assert!(p.told.iter().any(|(a, m)| *a == ANN && open(m)), "{kind}: everybody sees it open");
        assert_eq!(p.press(BOB, id, &door), Err(Refusal::NotAllowed), "it never shuts again");

        // Her crew have to be beaten first. Fighting on foot is off here, so they give up after a second.
        let seat = cabin(&model).unwrap().seat(PILOT).unwrap().pos;
        p.put(BOB, FrameId::Interior(id), seat);
        assert_eq!(p.ask(BOB, Action::Interact { target: id, point: PILOT.into() }), Err(Refusal::NotAllowed), "{kind}: her crew are at the controls");
        p.run(31);
        p.put(BOB, FrameId::Interior(id), seat);
        p.press(BOB, id, PILOT).unwrap();
        p.run(40);
        assert!(p.tells(ANN).contains(&Tell::Prize { ship: id, held: Some(p.ship()), taken: true, locked: false }), "{kind}");

        // Towed to Corrin, where the harbour has her.
        let before = (p.money(ANN), p.money(BOB));
        p.fly_to(Pose { frame: FrameId::Body(body::CORRIN), pos: DVec3::new(0.0, 900.0, 5_000.0), rot: DQuat::IDENTITY });
        let mine = p.pose(p.ship());
        p.game.ships_mut().find(|s| s.0 == id).unwrap().1.pose = mine;
        p.run(90);
        let got = (p.money(ANN) - before.0, p.money(BOB) - before.1);
        assert!(got.0 > 100 && got.0 == got.1, "{kind}: {got:?}");
        p.run(90);
        assert_eq!((p.money(ANN) - before.0, p.money(BOB) - before.1), got, "{kind}: paid once");
        assert!(p.game.ships_mut().any(|s| s.0 == id), "{kind}: Bob is still aboard");
        p.put(BOB, FrameId::Interior(id), seat);
        assert_eq!(p.press(BOB, id, PILOT), Err(Refusal::NotAllowed), "{kind}: she is sold");
        let ship = p.ship();
        p.put(BOB, FrameId::Interior(ship), DVec3::new(0.0, -2.05, -9.0));
        p.run(60);
        assert!(!p.game.ships_mut().any(|s| s.0 == id), "{kind}: gone with the tugs");
    }
}

/// The whole way over, on the suit's jets: out of the Tern's own door, across, through the door that was cut.
#[test]
fn bob_floats_across_and_in_through_the_hole() {
    // Every kind of raider there is to board: a Pick's door is down a slot between two decks.
    for (kind, model) in [("scrap", "stray"), ("digger", "pick"), ("wren", "wren"), ("magpie", "magpie"), ("drudge", "drudge")] {
        let mut p = Play::new();
        let id = p.beaten(kind, off());
        p.clamp(id);
        let how = tl_sim::alongside(("tern", tl_sim::cabin::ship_spec("tern").unwrap()), (model, tl_sim::cabin::ship_spec(model).unwrap())).unwrap();
        let c = cabin("tern").unwrap();
        let way = c.way_out(c.door(how.ours).unwrap()).unwrap();
        p.put(BOB, FrameId::Beside(p.ship()), way.at + way.out * 0.8 - DVec3::Y * 0.9);
        let c = cabin(model).unwrap();
        let way = c.way_out(c.door(how.theirs).unwrap()).unwrap();
        let from_door = |far: f64| way.at + way.out * far - DVec3::Y * 0.9;
        for far in [2.5, 0.9] {
            p.goal = Some((id, from_door(far)));
            p.run(30 * 10);
        }
        let now = p.bob_in(id).unwrap().0;
        assert!(now.distance(from_door(0.9)) < 0.8, "{kind} across: {now} for {}", from_door(0.9));
        p.press(BOB, id, how.theirs).unwrap();
        p.run(30 * 18);
        p.goal = Some((id, from_door(-1.2)));
        p.run(30 * 10);
        assert_eq!(p.game.where_is(BOB).unwrap().frame, FrameId::Interior(id), "{kind}: {:?}", p.bob_in(id));
    }
}

#[test]
fn clamps_only_take_a_beaten_raider_who_is_near_and_slow() {
    let mut p = Play::new();
    let me = p.pose(p.ship());
    let mut n = 800_000;
    let c = p.game.combat_mut().unwrap();
    let whole = c.raider(&World::tamber(), "scrap", &Pose { pos: me.pos + off(), ..me }, Velocity::default(), &mut || { n += 1; EntityId(n) }).unwrap();
    p.run(10);
    assert_eq!(p.combat(ANN, Ask::Clamp), Err(Refusal::Gone), "nothing marked");
    p.combat(ANN, Ask::Target(Some(whole))).unwrap();
    assert_eq!(p.combat(ANN, Ask::Clamp), Err(Refusal::NotAllowed), "still fighting");
    p.game.combat_mut().unwrap().remove(whole);

    let id = p.beaten("wren", off());
    p.combat(ANN, Ask::Target(Some(id))).unwrap();
    assert!(p.combat(BOB, Ask::Clamp).is_err(), "Bob does not fly");
    let near = p.pose(p.ship());
    p.fly_to(Pose { pos: near.pos + DVec3::Y * 400.0, ..near });
    p.run(1);
    assert_eq!(p.combat(ANN, Ask::Clamp), Err(Refusal::TooFar));
    p.fly_to(near);
    let item = p.item();
    p.game.ship_mut(item).unwrap().vel.linear = DVec3::X * 40.0;
    assert_eq!(p.combat(ANN, Ask::Clamp), Err(Refusal::TooFar), "too fast");
    p.fly_to(near);
    p.combat(ANN, Ask::Clamp).unwrap();
    assert_eq!(p.combat(ANN, Ask::Clamp), Err(Refusal::Busy), "one at a time");
    assert_eq!(p.combat(ANN, Ask::LetGo), Ok(()));
    assert_eq!(p.combat(ANN, Ask::LetGo), Err(Refusal::Gone));
    p.run(30);
    p.clamp(id);
    assert!(matches!(p.tells(ANN).iter().rev().find(|t| matches!(t, Tell::Prize { .. })), Some(Tell::Prize { held: Some(_), .. })), "and again");
}

/// How she lies against Ann's ship.
fn lies(p: &mut Play, id: EntityId) -> (DVec3, DQuat) {
    let (me, her) = (p.pose(p.ship()), p.pose(id));
    (me.rot.inverse() * (her.pos - me.pos), me.rot.inverse() * her.rot)
}

#[test]
fn she_stays_on_the_clamps_through_hard_flying_and_is_a_weight_on_them() {
    let push = |p: &mut Play| {
        let item = p.item();
        p.run(30);
        let was = p.game.ship(item).unwrap().1.vel.linear;
        p.hands = PilotInput { throttle: 1.0, ..Default::default() };
        p.run(60);
        p.hands = PilotInput::default();
        p.game.ship(item).unwrap().1.vel.linear.distance(was)
    };
    let mut p = Play::new();
    let alone = push(&mut p);
    let me = p.pose(p.ship());
    p.fly_to(me);
    let id = p.beaten("drudge", DVec3::new(70.0, 0.0, 0.0));
    p.clamp(id);
    let at = lies(&mut p, id);
    let laden = push(&mut p);
    assert!(laden < alone * 0.85, "{laden} against {alone}");
    p.hands = PilotInput { throttle: 1.0, rotate: DVec3::new(0.7, -1.0, 0.8), ..Default::default() };
    for _ in 0..30 {
        p.run(10);
        let now = lies(&mut p, id);
        assert!(now.0.distance(at.0) < 0.01 && now.1.angle_between(at.1) < 0.01, "{now:?} {at:?}");
    }
}

#[test]
fn a_prize_that_blows_up_leaves_her_boarders_alive_in_the_other_ship() {
    for held in [true, false] {
        let mut p = Play::new();
        let id = p.beaten("magpie", off());
        p.clamp(id);
        if !held {
            p.combat(ANN, Ask::LetGo).unwrap();
        }
        let seat = cabin("magpie").unwrap().seat(PILOT).unwrap().pos;
        p.put(BOB, FrameId::Interior(id), seat);
        p.run(5);
        let c = p.game.combat_mut().unwrap();
        for _ in 0..400 {
            c.harm(EntityId(1), id, 400.0);
        }
        p.run(60);
        assert!(!p.game.ships_mut().any(|s| s.0 == id), "gone");
        let frame = p.game.where_is(BOB).unwrap().frame;
        if held {
            assert_eq!(frame, FrameId::Interior(p.ship()));
        } else {
            assert!(!matches!(frame, FrameId::Interior(i) | FrameId::Beside(i) if i == id), "{frame:?}");
        }
        assert!(p.game.snapshot(BOB).is_some());
    }
}

#[test]
fn a_prize_nobody_wants_is_cleared_away_and_air_or_a_landing_opens_the_clamps() {
    let mut p = Play::new();
    let id = p.beaten("scrap", off());
    p.clamp(id);
    let held = |p: &Play| p.tells(ANN).iter().rev().find_map(|t| match t { Tell::Prize { held, .. } => Some(held.is_some()), _ => None });
    assert_eq!(held(&p), Some(true));
    // As the tow home does it: suddenly somewhere else.
    p.fly_to(Pose { frame: FrameId::System, pos: EMPTY + DVec3::Y * 5.0e6, rot: DQuat::IDENTITY });
    p.run(3);
    assert_eq!(held(&p), Some(false));
    assert!(p.game.ships_mut().any(|s| s.0 == id));
    p.run(30 * 602);
    assert!(p.game.ships_mut().any(|s| s.0 == id), "a wreck now, for whoever finds her");
    p.next_day();
    assert!(!p.game.ships_mut().any(|s| s.0 == id));
}

#[test]
fn a_prize_can_be_mended_and_flown_away() {
    let mut p = Play::new();
    let id = p.beaten("wren", off());
    p.clamp(id);
    let seat = cabin("wren").unwrap().seat(PILOT).unwrap().pos;
    p.put(BOB, FrameId::Interior(id), seat);
    p.run(31);
    p.put(BOB, FrameId::Interior(id), seat);
    p.press(BOB, id, PILOT).unwrap();
    p.ask(BOB, Action::LeaveSeat).unwrap();
    // What there is to do is done room by room.
    let rooms: Vec<_> = cabin("wren").unwrap().rooms.iter().map(|r| ((r.min + r.max) / 2.0).with_y(r.min.y)).collect();
    for i in 0..60 {
        p.put(BOB, FrameId::Interior(id), rooms[i % rooms.len()]);
        p.run(2);
        while p.combat(BOB, Ask::FixHere).is_ok() {
            p.run(30 * 12);
        }
        let (s, spec) = p.game.combat_mut().unwrap().systems(id).unwrap();
        if s.status(spec) == Status::Working {
            break;
        }
    }
    let (s, spec) = p.game.combat_mut().unwrap().systems(id).unwrap();
    assert_eq!(s.status(spec), Status::Working);
    p.put(BOB, FrameId::Interior(id), seat);
    p.press(BOB, id, PILOT).unwrap();
    p.run(2);
    p.combat(BOB, Ask::LetGo).unwrap();
}

/// With fighting on foot, her crew stand in her rooms with guns until the last of them is out of it.
#[test]
fn her_crew_fight_for_her_until_the_last_is_down() {
    for (kind, crew) in [("scrap", 1), ("digger", 1), ("wren", 2), ("magpie", 3), ("drudge", 4)] {
        let (mut p, id, fit) = Play::beaten_alive(&[Preview::Combat, Preview::Fight], kind);
        assert!(fit <= crew, "{kind}: {fit} of {crew}");
        p.clamp(id);
        let model = p.game.combat_mut().unwrap().introduce(id).map(|t| match t { Tell::Contact(c) => c.model, _ => panic!() }).unwrap();
        let there = p.game.fighting().unwrap().crew(id).count();
        assert_eq!(there, fit, "{kind}: everybody who lived is aboard");
        // Let go and caught again, she has the same people in her.
        p.combat(ANN, Ask::LetGo).unwrap();
        p.run(10);
        p.clamp(id);
        assert_eq!(p.game.fighting().unwrap().crew(id).count(), there, "{kind}");

        // Nobody gives up because somebody walked in.
        let seat = cabin(&model).unwrap().seat(PILOT).unwrap().pos;
        p.put(BOB, FrameId::Interior(id), seat);
        p.run(31);
        p.put(BOB, FrameId::Interior(id), seat);
        assert_eq!(p.press(BOB, id, PILOT), Err(Refusal::NotAllowed), "{kind}: they hold her");

        // One after the other falls, and only the last counts.
        for left in (0..there).rev() {
            let body = p.game.fighting().unwrap().crew(id).find(|(_, f)| f.body.is_up() && !f.given_up).map(|(_, f)| f.id);
            let Some(body) = body else { break }; // one of them gave up by himself
            while p.game.fighting().unwrap().crew(id).any(|(_, f)| f.id == body && f.body.is_up()) {
                p.game.with_fight(|f, h| f.hurt_aboard(h, body, 200.0, false));
            }
            p.run(1);
            let locked = p.tells(ANN).iter().rev().find_map(|t| match t { Tell::Prize { ship, locked, .. } if *ship == id => Some(*locked), _ => None });
            let fights = p.game.fighting().unwrap().crew(id).any(|(_, f)| f.body.is_up() && !f.given_up);
            assert_eq!(locked, Some(fights), "{kind}: {left} left");
        }
        // Somebody well takes her: Bob may have been shot.
        p.put(ANN, FrameId::Interior(id), seat);
        let _ = p.ask(ANN, Action::LeaveSeat);
        p.put(ANN, FrameId::Interior(id), seat);
        p.press(ANN, id, PILOT).unwrap();
        p.run(5);
        assert!(p.tells(ANN).iter().any(|t| matches!(t, Tell::Prize { taken: true, locked: false, .. })), "{kind}");

        // They go when she does.
        let c = p.game.combat_mut().unwrap();
        for _ in 0..400 {
            c.harm(EntityId(1), id, 400.0);
        }
        p.run(60);
        assert_eq!(p.game.fighting().unwrap().crew(id).count(), 0, "{kind}");
    }
}

/// A jammed flap and lost heat tiles could only be put right by a dock.
#[test]
fn sys_001_flaps_and_tiles_are_mended_from_outside() {
    let mut p = Play::new();
    let ship = p.ship();
    let (sys, spec) = p.game.combat_mut().unwrap().systems(ship).unwrap();
    let (flap, half) = spec.flaps.unwrap();
    let (patches, belly) = (sys.stores.patches, -spec.half.y);
    {
        let s = p.game.combat_mut().unwrap().systems_mut(ship).unwrap();
        s.flap_jam = [None, Some(0.2)];
        s.tiles_lost = 0.4;
    }
    p.run(40);
    let mend = |p: &Play| p.tells(BOB).into_iter().rev().find_map(|t| match t { Tell::Look { ship: s, look } if s == ship => Some(look.mend), _ => None });
    assert_eq!(mend(&p), Some(0b110));

    // Not from inside, not from the other wing, and not one that is whole.
    assert_eq!(p.press(BOB, ship, "mend_flap_right"), Err(Refusal::TooFar));
    let by = |side: f64| DVec3::new(flap.x * side, flap.y + half.y + 0.3, flap.z);
    p.put(BOB, FrameId::Beside(ship), by(-1.0));
    assert_eq!(p.press(BOB, ship, "mend_flap_right"), Err(Refusal::TooFar));
    assert_eq!(p.press(BOB, ship, "mend_flap_left"), Err(Refusal::Gone));
    p.put(BOB, FrameId::Beside(ship), by(1.0));
    p.press(BOB, ship, "mend_flap_right").unwrap();
    p.run(30 * 4);
    let jam = |p: &mut Play| p.game.combat_mut().unwrap().systems(ship).unwrap().0.flap_jam[1];
    assert!(jam(&mut p).is_some(), "it takes eight seconds");
    p.run(30 * 5);
    assert_eq!(jam(&mut p), None);

    // Tiles from under the belly, a patch at a time.
    for left in [0.15, 0.0] {
        p.put(BOB, FrameId::Beside(ship), DVec3::new(1.0, belly - 2.5, 0.0));
        p.press(BOB, ship, "mend_tiles").unwrap();
        p.run(30 * 11);
        let s = p.game.combat_mut().unwrap().systems(ship).unwrap().0;
        assert!((s.tiles_lost - left).abs() < 1.0e-9, "{}", s.tiles_lost);
    }
    assert_eq!(p.game.combat_mut().unwrap().systems(ship).unwrap().0.stores.patches, patches - 2);
    assert_eq!(mend(&p), Some(0));

    // Drifting off leaves it undone.
    p.game.combat_mut().unwrap().systems_mut(ship).unwrap().flap_jam[1] = Some(0.2);
    p.put(BOB, FrameId::Beside(ship), by(1.0));
    p.press(BOB, ship, "mend_flap_right").unwrap();
    p.run(30);
    p.put(BOB, FrameId::Beside(ship), by(1.0) + DVec3::Y * 6.0);
    p.run(30 * 9);
    assert!(jam(&mut p).is_some());
}

/// Every kind of raider has something in her hold, and whoever carries it off has it.
#[test]
fn crates_are_carried_off_a_prize_and_the_rest_goes_with_her() {
    for kind in ["scrap", "digger", "wren", "stoat", "magpie", "drudge"] {
        let mut p = Play::new();
        let id = p.beaten(kind, off());
        p.clamp(id);
        let there = p.crates(id);
        assert!(!there.is_empty(), "{kind}");
        for (_, item, _) in &there {
            assert_eq!(p.owner(*item), Some(tl_jobs::finders_keepers()), "{kind}");
        }
        // Each can be reached, and is carried over to the Tern.
        let ship = p.ship();
        let text = std::fs::read_to_string(Path::new(env!("CARGO_MANIFEST_DIR")).join("../../client/assets/ships/tern/tern.json")).unwrap();
        let bays = tl_server::work::Hold::from_json(&text).unwrap().bays;
        let most = there.len().min(2);
        for ((n, item, at), bay) in there.iter().zip(&bays).take(most) {
            p.take(id, *n, *at).unwrap_or_else(|e| panic!("{kind}: {e:?} at {at:?}"));
            assert_eq!(p.owner(*item), Some(BOB), "{kind}");
            let to = Pose { frame: FrameId::Interior(ship), pos: bay.pos, rot: DQuat::IDENTITY };
            let done = (0..12).any(|side| {
                let way = DQuat::from_rotation_y(f64::from(side) * std::f64::consts::FRAC_PI_6) * DVec3::X;
                p.put(BOB, to.frame, to.pos + way);
                p.ask(BOB, Action::Place { pose: to, strap: true }).is_ok()
            });
            assert!(done, "{kind}: {to:?}");
        }
        p.put(BOB, FrameId::Interior(ship), DVec3::new(0.0, -2.05, -9.0));
        // She is let go and forgotten.
        p.combat(ANN, Ask::LetGo).unwrap();
        p.fly_to(Pose { frame: FrameId::System, pos: EMPTY + DVec3::Y * 5.0e6, rot: DQuat::IDENTITY });
        p.run(30 * 602);
        p.next_day();
        assert_eq!(p.prize(), None, "{kind}");
        for (i, (_, item, _)) in there.iter().enumerate() {
            assert_eq!(p.owner(*item).filter(|o| *o != tl_ledger::SCRAP), (i < most).then_some(BOB), "{kind}: {i}");
        }
        assert!(!p.disk.all_records().keys().any(|(kind, _)| kind == "prize"), "{kind}");
        tl_ledger::Ledger::open(p.disk.clone()).unwrap().audit().unwrap();
    }
}

/// What a player leaves aboard is brought in, and is still theirs.
#[test]
fn a_crate_of_yours_left_in_a_prize_comes_back_to_you() {
    let mut p = Play::new();
    let id = p.beaten("magpie", off());
    p.clamp(id);
    let (n, item, at) = p.crates(id)[0];
    let aboard = p.game.jobs().ledger().holder(item).unwrap().place.clone();
    p.take(id, n, at).unwrap();
    p.ask(BOB, Action::Place { pose: at, strap: true }).unwrap();
    assert_eq!(p.game.jobs().ledger().holder(item).unwrap(), &tl_ledger::Holder::new(BOB, aboard), "his, and back in her hold");
    let ship = p.ship();
    p.put(BOB, FrameId::Interior(ship), DVec3::new(0.0, -2.05, -9.0));
    p.combat(ANN, Ask::LetGo).unwrap();
    // Or she may burn until she blows up, and the crate with her.
    p.game.combat_mut().unwrap().systems_mut(id).unwrap().rooms.iter_mut().for_each(|r| r.fire = 0.0);
    p.fly_to(Pose { frame: FrameId::System, pos: EMPTY + DVec3::Y * 5.0e6, rot: DQuat::IDENTITY });
    p.run(30 * 602);
    let held = p.game.jobs().ledger().holder(item).unwrap().clone();
    assert_eq!((held.owner, held.place), (BOB, tl_ledger::Place::Site("corrin.freight".into())));
}

/// A server that stops in the middle of it all goes on where it was.
#[test]
fn a_prize_outlasts_a_restart() {
    let on = [Preview::Combat, Preview::Fight];
    let mut p = Play::with(&on);
    let id = p.beaten("wren", off());
    p.clamp(id);
    let crew = p.game.fighting().unwrap().crew(id).count();
    assert!(crew > 0);
    let (at, door) = p.porch(id, "wren");
    p.put(BOB, FrameId::Beside(id), at);
    p.press(BOB, id, &door).unwrap();
    p.run(30 * 20);
    let goods = |p: &Play, id| p.crates(id).iter().map(|c| c.1).collect::<std::collections::BTreeSet<_>>();
    let (had, hull) = (goods(&p, id), p.game.combat_mut().unwrap().hull_left(id));
    let (me, her) = (p.pose(p.ship()), p.pose(id));
    let gap = me.pos.distance(her.pos);
    p.game.save();

    p.restart(&on);
    let id = p.prize().expect("still there");
    assert_eq!(goods(&p, id), had);
    assert!((p.game.combat_mut().unwrap().hull_left(id) - hull).abs() < 1e-6);
    // Out of sight of her crew, who would shoot him through the hole.
    p.put(BOB, FrameId::Interior(p.ship()), DVec3::new(0.0, -2.05, -9.0));
    p.run(30 * 5);
    let (me, her) = (p.pose(p.ship()), p.pose(id));
    assert!((me.pos.distance(her.pos) - gap).abs() < 0.5, "still on the clamps");
    assert_eq!(p.game.fighting().unwrap().crew(id).count(), crew, "and so are her crew");
    p.put(BOB, FrameId::Beside(id), at);
    assert_eq!(p.press(BOB, id, &door), Err(Refusal::NotAllowed), "the hole is still there");

    // Taken, and the server dies again: she is still theirs.
    let crew: Vec<_> = p.game.fighting().unwrap().crew(id).map(|(_, f)| f.id).collect();
    for body in crew {
        for _ in 0..40 {
            p.game.with_fight(|f, h| f.hurt_aboard(h, body, 200.0, false));
        }
    }
    p.run(2);
    let seat = cabin("wren").unwrap().seat(PILOT).unwrap().pos;
    p.put(BOB, FrameId::Interior(id), seat);
    p.press(BOB, id, PILOT).unwrap();
    p.run(5);
    p.game.save();
    p.restart(&on);
    let id = p.prize().expect("still there");
    assert_eq!(p.game.where_is(BOB).unwrap().frame, FrameId::Interior(id), "he is where he was");
    p.run(31);
    assert_eq!(p.game.fighting().unwrap().crew(id).count(), 0, "nobody comes back to life");

    // Sold, and the server dies at once, with nothing saved since: not sold twice.
    p.fly_to(Pose { frame: FrameId::Body(body::CORRIN), pos: DVec3::new(0.0, 900.0, 5_000.0), rot: DQuat::IDENTITY });
    let mine = p.pose(p.ship());
    p.game.ships_mut().find(|s| s.0 == id).unwrap().1.pose = mine;
    p.game.save();
    let before = p.money(BOB);
    for _ in 0..90 {
        p.run(1);
        if p.money(BOB) > before {
            break;
        }
    }
    let after = p.money(BOB);
    assert!(after > before);
    p.restart(&on);
    p.run(90);
    assert_eq!(p.money(BOB), after);
    tl_ledger::Ledger::open(p.disk.clone()).unwrap().audit().unwrap();
}

/// Beaten and left, she is there for a day, also after a restart, and then her hold is for whoever comes.
#[test]
fn a_beaten_raider_nobody_boarded_lies_there_for_a_day() {
    let on = [Preview::Combat, Preview::Fight];
    let mut p = Play::with(&on);
    let id = p.beaten("wren", off());
    let away = Pose { frame: FrameId::System, pos: EMPTY + DVec3::Y * 5.0e6, rot: DQuat::IDENTITY };
    p.fly_to(away);
    p.run(30 * 3);
    assert_eq!(p.prize(), Some(id), "a wreck, with the same number");
    let lies = p.pose(id);
    p.run(30 * 60);
    assert_eq!(p.pose(id), lies, "she does not drift off");

    // The server dies with nothing saved since.
    p.restart(&on);
    let id = p.prize().expect("still there");
    p.run(30);
    assert!(p.pose(id).pos.distance(lies.pos) < 0.01);

    // Somebody comes, clamps on and walks in: her crew are gone, her crates are not.
    p.fly_to(Pose { pos: lies.pos - off(), rot: DQuat::from_rotation_y(0.7), ..lies });
    p.run(45);
    p.clamp(id);
    assert_eq!(p.game.fighting().unwrap().crew(id).count(), 0);
    let (n, item, at) = p.crates(id)[0];
    p.take(id, n, at).unwrap();
    assert_eq!(p.owner(item), Some(BOB));
    p.combat(ANN, Ask::LetGo).unwrap();
    let ship = p.ship();
    p.put(BOB, FrameId::Interior(ship), DVec3::new(0.0, -2.05, -9.0));
    p.fly_to(away);
    p.run(60);
    assert_eq!(p.prize(), Some(id));
    p.next_day();
    assert_eq!(p.prize(), None);
    assert!(!p.disk.all_records().keys().any(|(kind, _)| kind == "prize"));
    tl_ledger::Ledger::open(p.disk.clone()).unwrap().audit().unwrap();
}

/// Nobody puts this job on the boards: a beaten raider near a port is left, and there it is (COR-005). Whoever
/// takes her is paid for it on top of the prize, and nobody else is blamed for being late.
#[test]
fn a_wreck_near_a_port_puts_a_job_on_the_boards() {
    let on = [Preview::Combat];
    let mut p = Play::with(&on);
    let key = "wreck_corrin_ring_wren";
    let at = |far: f64| Pose { frame: FrameId::Body(body::CORRIN), pos: DVec3::new(0.0, 30_000.0, -60_000.0 - far), rot: DQuat::from_rotation_y(0.7) };
    let offer = |p: &Play, who| p.game.jobs().offers(who).into_iter().find(|o| o.def == key).map(|o| o.id);
    p.fly_to(at(0.0));
    p.run(5);
    let id = p.beaten("wren", off());
    p.run(30);
    assert_eq!(offer(&p, ANN), None, "she is not a wreck yet");
    p.told.clear();
    p.fly_to(at(5.0e6));
    p.run(30 * 4);
    assert_eq!(p.prize(), Some(id));
    let told = |p: &Play, who: AccountId| p.told.iter().rev().find_map(|(a, m)| match m {
        ToClient::Event(GameEvent::Jobs { offers, .. }) if *a == who => Some(offers.iter().any(|o| o.key == key)),
        _ => None,
    });
    assert_eq!((told(&p, ANN), told(&p, BOB)), (Some(true), Some(true)), "on everybody's board without asking");

    // It is still the same wreck after a restart, and nobody can take her job twice.
    let job = offer(&p, ANN).unwrap();
    p.ask(ANN, Action::AcceptJob { offer: job }).unwrap();
    p.restart(&on);
    p.fly_to(at(5.0e6));
    p.run(40);
    let id = p.prize().expect("still there");
    assert_eq!(offer(&p, ANN), None);
    let bobs = offer(&p, BOB).expect("for him too");
    p.ask(BOB, Action::AcceptJob { offer: bobs }).unwrap();
    let stage = |p: &Play, job| p.game.jobs().job(job).map(|j| j.stage);
    let way = |p: &Play| p.told.iter().rev().find_map(|(a, m)| match m {
        ToClient::Event(GameEvent::JobSpot { name, pose, .. }) if *a == BOB => Some((name.clone(), *pose)),
        _ => None,
    });
    p.run(40);
    let lies = p.pose(id);
    let (name, to) = way(&p).expect("a marker leads to her");
    assert!(["Plain Dealing", "No Receipt", "Good Neighbour"].contains(&name.as_str()) && to.pos.distance(lies.pos) < 1.0, "{name}");
    assert_eq!(stage(&p, bobs), Some(0));

    p.fly_to(Pose { pos: lies.pos - off(), rot: DQuat::from_rotation_y(0.7), ..lies });
    p.run(45);
    assert_eq!(stage(&p, bobs), Some(1), "found");
    p.clamp(id);
    assert_eq!(stage(&p, bobs), Some(2), "clamped");
    p.put(BOB, FrameId::Interior(id), cabin("wren").unwrap().seat(PILOT).unwrap().pos);
    p.press(BOB, id, PILOT).unwrap();
    p.run(40);
    assert_eq!((stage(&p, bobs), stage(&p, job)), (Some(3), Some(2)), "his");
    assert_eq!(way(&p).unwrap().0, "Corrin Ring", "and now home");

    let trust = |p: &Play, who| p.game.jobs().player(who).unwrap().trust.get("harbour_board").map_or(0, |t| t.points);
    let before = (p.money(ANN), p.money(BOB), trust(&p, ANN), trust(&p, BOB));
    p.fly_to(Pose { pos: DVec3::new(0.0, 900.0, 5_000.0), ..at(0.0) });
    let mine = p.pose(p.ship());
    p.game.ships_mut().find(|s| s.0 == id).unwrap().1.pose = mine;
    p.run(90);
    let got = (p.money(ANN) - before.0, p.money(BOB) - before.1);
    assert!(got.0 > 100 && got.1 == got.0 + 600, "both have the prize and he has the job's pay too: {got:?}");
    assert_eq!((stage(&p, bobs), stage(&p, job)), (None, None));
    assert_eq!((trust(&p, ANN) - before.2, trust(&p, BOB) - before.3), (0, 10));
    assert!(offer(&p, ANN).is_none() && offer(&p, BOB).is_none(), "she is off the boards");
    tl_ledger::Ledger::open(p.disk.clone()).unwrap().audit().unwrap();
}

/// Work about a wreck that blows up before anybody gets there ends, and costs nothing.
#[test]
fn the_job_of_a_wreck_ends_with_her() {
    let mut p = Play::with(&[Preview::Combat]);
    let at = |far: f64| Pose { frame: FrameId::Body(body::CORRIN), pos: DVec3::new(0.0, 30_000.0, -60_000.0 - far), rot: DQuat::IDENTITY };
    p.fly_to(at(0.0));
    p.run(5);
    let id = p.beaten("scrap", off());
    p.fly_to(at(5.0e6));
    p.run(30 * 4);
    let offer = p.game.jobs().offers(ANN).into_iter().find(|o| o.def == "wreck_corrin_ring_stray").unwrap().id;
    p.ask(ANN, Action::AcceptJob { offer }).unwrap();
    p.run(40);
    let (money, trust) = (p.money(ANN), p.game.jobs().player(ANN).unwrap().trust.clone());
    let mine = p.ship();
    for _ in 0..400 {
        p.game.combat_mut().unwrap().harm(mine, id, 500.0);
    }
    p.run(90);
    assert_eq!(p.prize(), None);
    assert!(p.game.jobs().job(offer).is_none());
    assert!(p.told.iter().any(|(a, m)| *a == ANN && matches!(m, ToClient::Event(GameEvent::JobLost { job, .. }) if *job == offer)), "and she is told");
    assert_eq!((p.money(ANN), &p.game.jobs().player(ANN).unwrap().trust), (money, &trust));
}

/// What raiders carry has to be something a person can lift and a game knows.
#[test]
fn raiders_carry_goods_that_exist() {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let content = Content::load(&data).unwrap();
    for good in tl_combat::goods_carried() {
        assert!(content.goods.get(&good).is_some_and(|g| g.by_hand), "{good}");
    }
}

/// A raider's ship without a row in `data/events/jobs.ron` would leave a wreck that nobody is asked to bring in.
#[test]
fn every_ship_raiders_fly_has_a_job_for_her_wreck() {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let content = Content::load(&data).unwrap();
    for port in &content.ports {
        for model in tl_combat::raider_models() {
            let key = tl_jobs::rush::key(tl_jobs::rush::WRECK, &port.place, &model);
            assert!(content.rush.contains_key(&key), "{key}");
        }
    }
}

/// Somebody who goes to another copy of the world takes their crates along, and nothing of the prize is left
/// behind to come back after a restart.
#[test]
fn a_prize_does_not_follow_anybody_to_another_server() {
    let mut p = Play::new();
    let id = p.beaten("magpie", off());
    p.clamp(id);
    let (n, item, at) = p.crates(id)[0];
    p.take(id, n, at).unwrap();
    p.ask(BOB, Action::Place { pose: at, strap: true }).unwrap();
    let seat = cabin("magpie").unwrap().seat(PILOT).unwrap().pos;
    p.run(31);
    p.put(BOB, FrameId::Interior(id), seat);
    p.press(BOB, id, PILOT).unwrap();
    p.combat(ANN, Ask::LetGo).unwrap();
    // Or she may burn until she blows up, and the crate with her.
    p.game.combat_mut().unwrap().systems_mut(id).unwrap().rooms.iter_mut().for_each(|r| r.fire = 0.0);
    p.ask(BOB, Action::LeaveSeat).unwrap();
    // She stands on the ground, and he is back in the hall.
    let pad = tl_sim::pads(body::VANTRY)[0];
    let stands = specs()["magpie"].standing_height();
    let her = p.game.ships_mut().find(|s| s.0 == id).unwrap().1;
    (her.pose, her.vel, her.visible.gear) = (Pose { pos: pad.pos + pad.up() * (stands + 0.1), ..pad }, Velocity::default(), 1.0);
    let home = p.game.jobs().player(BOB).unwrap().first_ship;
    let (ship, _) = p.game.ship(home).unwrap();
    p.put(BOB, FrameId::Interior(ship), DVec3::new(0.0, -2.05, -9.0));
    p.run(30 * 10);
    assert!(p.game.ships_mut().any(|s| s.0 == id && s.1.is_down()), "she stands there");
    // Nobody may go within five minutes of a fight.
    let parcel = (0..13).find_map(|_| {
        p.run(30 * 30);
        p.game.pack(&[BOB], TxId(77), "elsewhere").ok()
    });
    let parcel = parcel.unwrap_or_else(|| panic!("{:?}, {:?}", p.game.may_leave(&[BOB]), p.game.held(BOB)));
    let there = parcel.holdings.iter().find(|h| h.1 == tl_ledger::Asset::Item(item)).map(|h| h.0.place.clone());
    assert_eq!(there, Some(tl_ledger::Place::Site("vantry.pad".into())));
    assert!(!p.disk.all_records().keys().any(|(kind, _)| kind == "prize"));
    assert!(!p.game.ships_mut().any(|s| s.0 == id));
}
