//! Asks for everything a player can ask for, in every state a player can be in, and checks that each
//! gets an answer they could understand. Then puts them in trouble and checks that they are told.
//!
//! The words are the client's own, read from its script. What is wrong today is listed by name: the
//! lists may only get shorter.

use glam::{DQuat, DVec3};
use std::{collections::{BTreeSet, HashMap}, path::{Path, PathBuf}};
use tl_core::{deal::DealAsk, msg::*, ship::{Assists, FlightMode, PilotInput}, AccountId, EntityId, FrameId, ItemId, Pose, TxId, Velocity};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::game::{Game, Start};
use tl_sim::{cabin::cabin, scene, Own};
use tl_world::body;

type G = Game<MemoryStorage>;
const ME: AccountId = AccountId(1000);
const HOLD: DVec3 = DVec3::new(-1.5, -2.05, -9.0);
const COCKPIT: DVec3 = DVec3::new(0.0, 1.15, -16.5);

/// Asked by a button the client shows, or a place on its map, and answered with words that are not
/// true or do not say what is wrong. Each is one state, what was asked and the answer.
const POOR_ANSWERS: &[&str] = &[
    // "You are not allowed to do that." It is your own door. The ship has to be on the ground.
    "standing in flight: Open door_cargo -> NotAllowed",
    // "Someone else is using that." Nobody is: a burn is under way.
    "in a burn: Plot Corrin -> Busy",
    // "You are not allowed to do that." There is too little fuel.
    "out of fuel: Plot Vantry -> NotAllowed",
    // "You are not allowed to do that." The map plots only from the pilot's seat.
    "in the hold with a crate: Plot Vantry -> NotAllowed",
    "in another seat: Plot Vantry -> NotAllowed",
    "on the hangar floor: Plot Vantry -> NotAllowed",
    "on the street: Plot Corrin -> NotAllowed",
    "standing in flight: Plot Vantry -> NotAllowed",
    "standing in the cockpit: Plot Vantry -> NotAllowed",
    "in the flat: Plot Vantry -> NotAllowed",
    // "You are too far away." You stand at the bench. Nobody can sit in a building yet.
    "on the street: Sit seat_bench_1 -> TooFar",
];

/// Trouble that comes without any message from the server.
const NOT_TOLD: &[&str] = &[
    "the hull is gone and the engines are dead",
    "a burn stops half way because the fuel ran out",
    "a plotted burn is forgotten because the ship drifted off",
    "the tower clears a wreck to land",
    "a tower too far off clears a ship, and the autopilot gets no pad",
    "the main door is shut in front of a ship that did not call",
    "a job is given up or runs out of time",
    "a fine for landing without a call",
    "there is no air outside",
];

struct Scene {
    g: G,
    ship: EntityId,
    item: ItemId,
    /// The first hangar and the town, as the client knows them.
    hangar: EntityId,
    town: EntityId,
    held: Control,
}

fn ask(g: &mut G, a: Action) -> Result<(), Refusal> {
    g.request(ME, TxId(rand::random()), a)
}

impl Scene {
    fn new() -> Self {
        let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
        let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
        let mut g = Game::open(MemoryStorage::new(), Content::load(&data).unwrap(), ships, 1_000).unwrap();
        g.start = Start::Seat;
        g.join(ME, "Me").unwrap();
        let told: Vec<_> = g.take_out().into_iter().map(|(_, m)| m).collect();
        let find = |name: &str, at: Pose| told.iter().find_map(|m| match m {
            ToClient::Spawn { id, kind: EntityKind::Place { name: n }, pose, .. } if n == name && *pose == at => Some(*id),
            _ => None,
        });
        let (first, last) = (&scene()[0], scene().last().unwrap());
        let hangar = find(first.name, first.pose).expect("told about the hangar");
        // Far-off places are not told, and ids run in the order of the scene.
        let town = find(last.name, last.pose).unwrap_or(EntityId(hangar.0 + scene().len() as u64 - 1));
        let item = g.jobs().player(ME).unwrap().first_ship;
        let ship = g.ship(item).unwrap().0;
        let mut s = Self { g, ship, item, hangar, town, held: Control::Pilot(PilotInput { gear_down: true, ..Default::default() }) };
        s.wait(60);
        s
    }
    fn wait(&mut self, ticks: u32) {
        for _ in 0..ticks {
            self.g.step(|_, _| self.held.clone());
        }
    }
    fn fly(&mut self, p: PilotInput, ticks: u32) {
        self.held = Control::Pilot(p);
        self.wait(ticks);
    }
    fn stand(&mut self, frame: FrameId, pos: DVec3) {
        self.g.move_person(ME, Pose { frame, pos, rot: DQuat::IDENTITY });
        self.held = Control::None;
        self.wait(5);
    }
    fn aboard(&mut self, pos: DVec3) {
        self.stand(FrameId::Interior(self.ship), pos);
    }
    fn launch(&mut self) {
        let s = self.g.ship_mut(self.item).unwrap();
        s.pose = Pose { frame: FrameId::Body(body::CORRIN), pos: DVec3::new(0.0, 60.0, -7_000.0), rot: DQuat::IDENTITY };
        s.vel = Velocity::default();
        self.fly(PilotInput::default(), 5);
    }
    fn burn(&mut self) {
        self.launch();
        ask(&mut self.g, Action::PlotBurn { to: Some(body::VANTRY) }).unwrap();
        let go = PilotInput { mode: FlightMode::Travel, throttle: 1.0, ..Default::default() };
        for _ in 0..90 {
            self.fly(go, 30);
            if self.state().burn.is_some_and(|b| b.elapsed.is_some()) {
                return;
            }
        }
        panic!("the burn never lit");
    }
    fn take_job(&mut self) -> u64 {
        let offer = self.g.jobs().offers(ME).into_iter().find(|o| o.def == "first_delivery").unwrap().id;
        ask(&mut self.g, Action::AcceptJob { offer }).unwrap();
        self.wait(5);
        offer
    }
    /// Through the ship's systems: they say what the hull is worth.
    fn wreck(&mut self) {
        self.g.combat_mut().unwrap().systems_mut(self.ship).unwrap().hull = 0.0;
    }
    fn state(&self) -> &tl_flight::ShipState {
        self.g.ship(self.item).unwrap().1
    }
    fn told(&mut self) -> Vec<ToClient> {
        self.g.take_out().into_iter().map(|(_, m)| m).collect()
    }
    fn me(&self) -> Pose {
        let (snap, own) = self.g.snapshot(ME).unwrap();
        match own {
            Some(Own::Person { state, .. }) => state.pose(),
            _ => snap.entities.iter().find(|e| e.person.is_some()).unwrap().pose,
        }
    }
    /// What a player could see change, apart from messages.
    fn looks(&self) -> String {
        let (snap, own) = self.g.snapshot(ME).unwrap();
        let people: Vec<_> = snap.entities.iter().filter_map(|e| e.person).map(|p| (p.stance, p.carrying)).collect();
        format!("{people:?} {:?} {} {}", own.is_some_and(|o| matches!(o, Own::Ship { .. })), self.state().burn.is_some(), self.state().landing.is_some())
    }
    fn carrying(&self) -> bool {
        self.g.crates().carried_by(ME).is_some()
    }
}

type State = (&'static str, fn() -> Scene);

/// Each state a player can be in.
fn states() -> Vec<State> {
    vec![
        ("at the controls, parked", Scene::new),
        ("in another seat", || {
            let mut s = Scene::new();
            s.aboard(COCKPIT);
            ask(&mut s.g, Action::Interact { target: s.ship, point: "seat_copilot".into() }).unwrap();
            s
        }),
        ("standing in the cockpit", || {
            let mut s = Scene::new();
            s.aboard(COCKPIT);
            s
        }),
        ("in the hold with a crate", || {
            let mut s = Scene::new();
            s.take_job();
            let (id, at) = s.g.crates().crates().map(|(id, c)| (id, c.pose)).next().unwrap();
            s.g.move_person(ME, at);
            ask(&mut s.g, Action::PickUp { item: id }).unwrap();
            s.aboard(HOLD);
            assert!(s.carrying());
            s
        }),
        ("in the flat", || {
            let mut s = Scene::new();
            let b = &scene()[0];
            let at = b.out(b.place.point("door_flat").unwrap().at + DVec3::X * 1.0, DQuat::IDENTITY);
            s.stand(at.frame, at.pos);
            s
        }),
        ("on the hangar floor", || {
            let mut s = Scene::new();
            s.take_job();
            let at = s.g.crates().crates().next().unwrap().1.pose;
            s.stand(at.frame, at.pos + at.rot * DVec3::new(0.0, 0.0, 1.4));
            s
        }),
        ("flying", || {
            let mut s = Scene::new();
            s.launch();
            s
        }),
        ("standing in flight", || {
            let mut s = Scene::new();
            s.launch();
            s.aboard(HOLD);
            s
        }),
        ("in a burn", || {
            let mut s = Scene::new();
            s.burn();
            s.wait(30 * 60);
            s
        }),
        ("out of fuel", || {
            let mut s = Scene::new();
            s.launch();
            s.g.ship_mut(s.item).unwrap().fuel = 0.0;
            s.wait(5);
            s
        }),
        ("at the controls of a wreck", || {
            let mut s = Scene::new();
            s.launch();
            s.wreck();
            s.wait(5);
            s
        }),
        ("on the street", || {
            let mut s = Scene::new();
            let b = scene().last().unwrap();
            let at = b.out(b.place.point("seat_bench_1").unwrap().at + DVec3::X * 0.3, DQuat::IDENTITY);
            s.stand(at.frame, at.pos);
            s
        }),
    ]
}

/// Everything that can be asked, with a name.
fn asks(s: &Scene) -> Vec<(String, Action)> {
    let mut out = vec![];
    for (place, built) in [(s.hangar, &scene()[0]), (s.town, scene().last().unwrap())] {
        for p in built.place.points.iter().filter(|p| ["door", "lift", "seat"].contains(&p.kind.as_str())) {
            let verb = if p.kind == "seat" { "Sit" } else { "Use" };
            out.push((format!("{verb} {}", p.name), Action::Interact { target: place, point: p.name.clone() }));
        }
    }
    let inside = cabin("tern").unwrap();
    out.extend(inside.doors.iter().map(|d| (format!("Open {}", d.name), Action::Interact { target: s.ship, point: d.name.clone() })));
    out.extend(inside.seats.iter().map(|d| (format!("Sit {}", d.name), Action::Interact { target: s.ship, point: d.name.clone() })));
    let ahead = s.me();
    let ahead = Pose { pos: ahead.pos + ahead.rot * DVec3::NEG_Z * 0.9, ..ahead };
    let some_crate = s.g.crates().crates().next().map_or(EntityId(u64::MAX), |c| c.0);
    let offer = s.g.jobs().offers(ME).first().map_or(1, |o| o.id);
    let job = s.g.jobs().jobs_of(ME).next().map_or(1, |j| j.id);
    let mut more = vec![
        ("Leave the seat", Action::LeaveSeat),
        ("Pick up", Action::PickUp { item: some_crate }),
        ("Strap", Action::Place { pose: ahead, strap: true }),
        ("Put down", Action::Place { pose: ahead, strap: false }),
        ("List jobs", Action::ListJobs),
        ("Take a job", Action::AcceptJob { offer }),
        ("Take a job that is gone", Action::AcceptJob { offer: 1 }),
        ("Give up a job", Action::AbandonJob { job }),
        ("Say", Action::Say { channel: Channel::Nearby, text: "Hello".into() }),
        ("Say on the radio", Action::Say { channel: Channel::Radio(0), text: "Hello".into() }),
        ("Say to the party", Action::Say { channel: Channel::Party, text: "Hello".into() }),
        ("Shop", Action::Deal(DealAsk::Shop)),
        ("Plot nothing", Action::PlotBurn { to: None }),
    ];
    for (name, id) in [("Corrin", body::CORRIN), ("Vantry", body::VANTRY)] {
        more.push((if id == body::CORRIN { "Call Corrin" } else { "Call Vantry" }, Action::HailTower { station: id }));
        more.push((if name == "Corrin" { "Plot Corrin" } else { "Plot Vantry" }, Action::PlotBurn { to: Some(id) }));
    }
    out.extend(more.into_iter().map(|(n, a)| (n.to_owned(), a)));
    out
}

/// Whether the client shows a button for this now: the rules of `client/boot/hands.gd` and the map
/// screen, but for which way the player faces.
fn offered(s: &Scene, name: &str, a: &Action) -> bool {
    let me = s.me();
    let (snap, own) = s.g.snapshot(ME).unwrap();
    let flying = matches!(own, Some(Own::Ship { .. }));
    let seated = snap.entities.iter().any(|e| e.person.is_some_and(|p| p.stance == tl_core::person::Stance::Seated));
    let near = |place: &tl_sim::Built, at: DVec3| {
        let (p, _) = s.g.world.change_frame(&me, &Velocity::default(), place.pose.frame, s.g.tick()).unwrap();
        (place.pose.rot.inverse() * (p.pos - place.pose.pos)).distance(at)
    };
    let out = if matches!(me.frame, FrameId::Interior(_)) { s.state().pose } else { me };
    let here = |id| s.g.world.change_frame(&out, &Velocity::default(), FrameId::Body(id), s.g.tick()).is_some_and(|(p, _)| p.pos.length() < 8_000.0);
    match a {
        Action::LeaveSeat => seated,
        // The map can be opened anywhere, and offers every place but the one you are at and the one you
        // are going to.
        Action::PlotBurn { to: Some(to) } => !here(*to) && !(*to == body::VANTRY && s.state().burn.is_some()),
        Action::HailTower { station } => flying && here(*station),
        Action::Place { .. } => s.carrying() && (name == "Put down" || matches!(me.frame, FrameId::Interior(_))),
        _ if seated => false,
        Action::Interact { target, point } if *target == s.ship => {
            let c = cabin("tern").unwrap();
            let at = if let FrameId::Interior(_) = me.frame { me.pos } else { return false };
            c.door(point).is_some_and(|d| d.pos.distance(at) < 2.0) || !s.carrying() && c.seat(point).is_some_and(|q| q.pos.distance(at) < 1.3)
        }
        Action::Interact { target, point } => {
            let place = if *target == s.hangar { &scene()[0] } else { scene().last().unwrap() };
            if matches!(me.frame, FrameId::Interior(_)) {
                return false;
            }
            place.place.point(point).is_some_and(|p| near(place, p.at) < p.radius)
        }
        Action::PickUp { item } => !s.carrying() && s.g.crates().get(*item).is_some_and(|c| c.pose.frame == me.frame && c.pose.pos.distance(me.pos) < 2.2),
        _ => false,
    }
}

/// The client's sentence for each refusal.
fn words() -> HashMap<String, String> {
    let file: PathBuf = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../client/ui/model/ui_words.gd");
    let text = std::fs::read_to_string(file).unwrap();
    let list = text.split("const REFUSALS := {").nth(1).unwrap().split('}').next().unwrap();
    let quoted = |l: &str| l.split('"').skip(1).step_by(2).map(str::to_owned).collect::<Vec<_>>();
    list.lines().map(quoted).filter(|q| q.len() == 2).map(|q| (q[0].clone(), q[1].clone())).collect()
}

/// Nobody else is in this world, so whatever blames someone else is untrue, and so is "too far" for
/// a button that only shows within reach. The last two say nothing at all about why.
fn poor(r: Refusal) -> bool {
    matches!(r, Refusal::Busy | Refusal::TooFar | Refusal::NotAllowed | Refusal::Invalid)
}

#[test]
fn whatever_is_asked_gets_an_answer_a_player_can_use() {
    let words = words();
    let (mut found, mut silent) = (BTreeSet::new(), BTreeSet::new());
    for (state, make) in states() {
        let mut s = make();
        for i in 0..asks(&s).len() {
            let (name, a) = asks(&s).swap_remove(i);
            let button = offered(&s, &name, &a);
            s.told();
            let before = s.looks();
            let answer = ask(&mut s.g, a);
            match answer {
                Ok(()) => {
                    if s.told().is_empty() && s.looks() == before {
                        silent.insert(format!("{state}: {name}"));
                    }
                    s = make();
                }
                Err(r) => {
                    assert!(words.contains_key(&format!("{r:?}")), "the client has no words for {r:?}");
                    if button && poor(r) {
                        found.insert(format!("{state}: {name} -> {r:?}"));
                    }
                }
            }
        }
    }
    let known: BTreeSet<String> = POOR_ANSWERS.iter().map(|s| (*s).to_owned()).collect();
    known.difference(&found).for_each(|f| println!("no longer wrong, take it off the list: {f}"));
    assert_eq!(found.difference(&known).collect::<Vec<_>>(), Vec::<&String>::new(), "new poor answers");
    // Clearing a course that was never set, or taking the seat you are in, may do nothing and say yes.
    silent.retain(|s| !s.ends_with("Plot nothing") && !s.contains("Sit seat_"));
    assert_eq!(silent, BTreeSet::new(), "agreed to, with nothing to see for it");
}

/// Whether anything told the player about a kind of trouble.
fn trouble() -> Vec<(&'static str, bool)> {
    let event = |m: &ToClient| matches!(m, ToClient::Event(e) if !matches!(e, GameEvent::PointChanged { .. } | GameEvent::Jobs { .. }));
    let mut out = vec![];

    let mut s = Scene::new();
    s.launch();
    s.told();
    s.wreck();
    s.wait(90);
    assert!(s.state().faults.engines_dead);
    out.push((NOT_TOLD[0], s.told().iter().any(event)));
    // The tower does not mind that it cannot fly.
    ask(&mut s.g, Action::HailTower { station: body::CORRIN }).unwrap();
    let cleared = s.told().iter().any(|m| matches!(m, ToClient::Event(GameEvent::Tower { line: TowerLine::Cleared { .. }, .. })));
    out.push((NOT_TOLD[3], !cleared));

    let mut s = Scene::new();
    s.burn();
    s.told();
    s.g.ship_mut(s.item).unwrap().fuel = 0.0;
    s.wait(90);
    assert!(s.state().burn.is_none());
    out.push((NOT_TOLD[1], s.told().iter().any(event)));

    let mut s = Scene::new();
    s.launch();
    ask(&mut s.g, Action::PlotBurn { to: Some(body::VANTRY) }).unwrap();
    s.told();
    s.g.ship_mut(s.item).unwrap().pose.pos += DVec3::X * 1.0e6;
    s.wait(5);
    assert!(s.state().burn.is_none());
    out.push((NOT_TOLD[2], s.told().iter().any(event)));

    let mut s = Scene::new();
    s.launch();
    s.told();
    ask(&mut s.g, Action::HailTower { station: body::VANTRY }).unwrap();
    let cleared = s.told().iter().any(|m| matches!(m, ToClient::Event(GameEvent::Tower { line: TowerLine::Cleared { .. }, .. })));
    out.push((NOT_TOLD[4], !(cleared && s.state().landing.is_none())));

    // Off the floor and at the door without a word to the tower.
    let mut s = Scene::new();
    s.told();
    let up = PilotInput { translate: DVec3::Y * 0.12, lift_engines: true, gear_down: true, ..Default::default() };
    s.fly(up, 30);
    s.fly(PilotInput { translate: DVec3::NEG_Z * 0.3, ..up }, 30 * 25);
    let home = scene()[0].pose;
    let at = (home.rot.inverse() * (s.state().pose.pos - home.pos)).z;
    assert!(at > -25.0, "went out through the shut door, to {at}");
    out.push((NOT_TOLD[5], s.told().iter().any(event)));

    let mut s = Scene::new();
    let job = s.take_job();
    s.told();
    ask(&mut s.g, Action::AbandonJob { job }).unwrap();
    // All that comes is `done: false`, just as for the next step of a job that goes on.
    let told = s.told();
    let same = told.iter().filter(|m| event(m)).all(|m| matches!(m, ToClient::Event(GameEvent::JobChanged { done: false, .. })));
    out.push((NOT_TOLD[6], !same));

    let mut s = Scene::new();
    let above = Pose { frame: FrameId::Body(body::VANTRY), pos: DVec3::Y * 30.0, rot: DQuat::IDENTITY };
    let (above, _) = s.g.world.change_frame(&above, &Velocity::default(), FrameId::Body(body::ORU), s.g.tick()).unwrap();
    let ship = s.g.ship_mut(s.item).unwrap();
    (ship.pose, ship.vel, ship.visible.mode, ship.visible.panels) = (above, Velocity::default(), FlightMode::Air, 0.0);
    s.told();
    let down = PilotInput { translate: DVec3::NEG_Y * 0.4, lift_engines: true, gear_down: true, mode: FlightMode::Air, assists: Assists::default(), ..Default::default() };
    s.fly(down, 5);
    for _ in 0..60 {
        if !s.state().on_ground() {
            s.wait(30);
        }
    }
    let told = s.told();
    let paid = told.iter().any(|m| matches!(m, ToClient::Event(GameEvent::Paid { amount, .. }) if *amount < 0));
    assert!(paid, "no fine: {told:?}");
    // Money goes, and the tower says welcome. Nothing says why.
    let why = told.iter().any(|m| matches!(m, ToClient::Event(e) if !matches!(e, GameEvent::Paid { .. } | GameEvent::Tower { line: TowerLine::Landed, .. } | GameEvent::PointChanged { .. } | GameEvent::Jobs { .. })));
    out.push((NOT_TOLD[7], why));

    // Outside the station, on foot. The interface says "Outside air is safe".
    let mut s = Scene::new();
    s.stand(FrameId::Body(body::CORRIN), DVec3::new(0.0, 60.0, -900.0));
    let me = s.me();
    assert_eq!(tl_world::Environment::sample(&s.g.world, &me, s.g.tick()).air_density, 0.0);
    let own = s.g.snapshot(ME).unwrap().0.own_person.unwrap();
    out.push((NOT_TOLD[8], own.outside != tl_core::person::Outside::Safe));
    out
}

#[test]
fn trouble_comes_with_a_message() {
    let all = trouble();
    for t in NOT_TOLD {
        assert!(all.iter().any(|(n, _)| n == t), "never tried: {t}");
    }
    let told: Vec<_> = all.iter().filter(|t| t.1).map(|t| t.0).collect();
    told.iter().for_each(|t| println!("now told, take it off the list: {t}"));
}
