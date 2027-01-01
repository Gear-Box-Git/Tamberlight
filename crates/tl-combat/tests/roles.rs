//! Whole fights about who may do what: torpedoes shot down, locks countered, and crew posts on
//! computer-run ships and on players'. Real flight, ship systems and shots; no network.

use glam::{DQuat, DVec3};
use std::collections::{BTreeSet, HashMap};
use tl_combat::*;
use tl_core::{ship::PilotInput, EntityId, FrameId, Pose, Tick, Velocity, TICK_DT};
use tl_flight::{ShipSpec, ShipState};
use tl_sim::{step_ship, AllDoors};
use tl_systems::{missiles::Decoy, spec::Mount, Damage, Hit, Order, PartKind, Preset, Role, Status, SystemsSpec};
use tl_world::World;

const TERN: EntityId = EntityId(1);
const FOE: EntityId = EntityId(2);
const ANN: EntityId = EntityId(10);
const BOB: EntityId = EntityId(11);
const CAL: EntityId = EntityId(12);
/// Empty space, well away from any port or moon.
const EMPTY: DVec3 = DVec3::new(1.0e8, 2.0e7, 5.0e7);

fn flights() -> HashMap<String, ShipSpec> {
    let dir = concat!(env!("CARGO_MANIFEST_DIR"), "/../../data/ships");
    let files = std::fs::read_dir(dir).unwrap().map(|f| f.unwrap().path()).filter(|p| p.extension().is_some_and(|e| e == "ron"));
    files.map(|p| (p.file_stem().unwrap().to_string_lossy().into_owned(), ShipSpec::from_ron(&std::fs::read_to_string(&p).unwrap()).unwrap())).collect()
}

struct Player {
    id: EntityId,
    model: String,
    state: ShipState,
    flight: ShipSpec,
    levers: PilotInput,
}

struct Sim {
    world: World,
    combat: Combat,
    ships: Vec<Player>,
    /// Who, in which ship, and the seat.
    people: Vec<(EntityId, EntityId, &'static str)>,
    tick: Tick,
    next: u64,
    told: Vec<(To, Tell)>,
    happened: Vec<Happened>,
}

impl Sim {
    fn new(seed: u64) -> Self {
        let combat = Combat::new(flights(), RaiderData::builtin(), seed);
        Self { world: World::tamber(), combat, ships: vec![], people: vec![], tick: Tick(1000), next: 100, told: vec![], happened: vec![] }
    }
    fn player(&mut self, id: EntityId, model: &str, off: DVec3) {
        let flight = flights()[model].clone();
        let mut state = ShipState::new(Pose { frame: FrameId::System, pos: EMPTY + off, rot: DQuat::IDENTITY }, &flight);
        state.visible.gear = 0.0;
        assert!(self.combat.add(id, model, model, None));
        let levers = PilotInput { panels_open: true, ..Default::default() };
        self.ships.push(Player { id, model: model.into(), state, flight, levers });
    }
    fn state(&self, id: EntityId) -> &ShipState {
        &self.ships.iter().find(|s| s.id == id).unwrap().state
    }
    fn step(&mut self) {
        self.tick.0 += 1;
        for s in &mut self.ships {
            self.combat.before_flight(s.id, &mut s.state);
            step_ship(&mut s.state, &s.levers, &s.flight, &self.world, &AllDoors::default(), self.tick);
            self.combat.after_flight(s.id, &mut s.state);
        }
        let now: Vec<_> = self.ships.iter().map(|s| ShipNow { id: s.id, model: &s.model, name: &s.model, state: &s.state, air: None, docked: false, dark: 0.0, open: None }).collect();
        let people: Vec<_> = self
            .people
            .iter()
            .map(|(who, ship, seat)| {
                let spec = self.combat.systems(*ship).unwrap().1;
                let at = spec.rooms[spec.seats.iter().find(|s| s.name == *seat).unwrap().room].at;
                Aboard { who: *who, ship: *ship, at, seat: Some(seat), able: true }
            })
            .collect();
        let next = &mut self.next;
        self.combat.step(&self.world, &AllDoors::default(), self.tick, &now, &people, &mut || { *next += 1; EntityId(*next) });
        self.told.extend(self.combat.take_out());
        self.happened.extend(self.combat.take_happened());
    }
    fn secs(&mut self, s: f64) {
        for _ in 0..(s / TICK_DT) as u32 {
            self.step();
        }
    }
    fn hit_on(&self, ship: EntityId) -> bool {
        self.told.iter().any(|(_, t)| matches!(t, Tell::Hit { ship: s, .. } if *s == ship))
    }
    fn burst(&self) -> bool {
        self.told.iter().any(|(_, t)| matches!(t, Tell::MissileGone { burst: true, .. }))
    }
    /// A gunner at `seat`'s turret leads the first missile there is and holds the trigger.
    fn shoot_at_missile(&mut self, ship: EntityId, who: EntityId) {
        let Some((_, _, m)) = self.combat.missiles().next() else { return };
        let (sys, spec) = self.combat.systems(ship).unwrap();
        let turret = (0..spec.hardpoints.len()).find(|i| tl_systems::guns::may_use(sys, spec, who, *i).is_ok()).expect("a turret");
        let speed = shell_speed(spec, turret).unwrap();
        let me = self.state(ship);
        let gap = m.pose.pos - (me.pose.pos + me.pose.rot * spec.hardpoints[turret].at);
        let drift = m.vel.linear - me.vel.linear;
        let aim = me.pose.rot.inverse() * (gap + drift * time_to_meet(gap, drift, speed));
        self.combat.control(ship, who, &PilotInput { aim: aim.normalize(), trigger: 1, ..Default::default() });
    }
    /// The pilot of [`FOE`] marks `target` and asks until the missile is away.
    fn fire_on(&mut self, target: EntityId, ask: Ask) {
        self.step();
        self.combat.ask(FOE, CAL, Ask::Target(Some(target))).unwrap();
        for _ in 0..30 * 40 {
            if self.combat.ask(FOE, CAL, ask).is_ok() {
                self.step();
                assert_eq!(self.combat.missiles().count(), 1);
                return;
            }
            self.step();
        }
        panic!("no lock");
    }
}

/// [`FOE`], a Mastiff with her pilot, `range` metres astern of [`TERN`]'s place.
fn torpedo_boat(s: &mut Sim, range: f64) {
    s.player(FOE, "mastiff", DVec3::Z * range);
    s.people.push((CAL, FOE, "seat_pilot"));
}

/// Runs until the torpedo is gone. Gives whether it was shot down before it reached `target`.
fn shot_down(s: &mut Sim, target: EntityId, gunner: Option<EntityId>) -> bool {
    for _ in 0..30 * 40 {
        if let Some(who) = gunner {
            s.shoot_at_missile(target, who);
        }
        s.step();
        if s.combat.missiles().next().is_none() {
            let (burst, hit) = (s.burst(), s.hit_on(target));
            assert!(burst || hit, "it only ran out");
            return burst && !hit;
        }
    }
    let m = s.combat.missiles().next().unwrap().2;
    panic!("still flying {} m from the target, hit {}, burst {}", (m.pose.pos - s.combat.npc(target).map_or_else(|| s.state(target).pose.pos, |n| n.1.pose.pos)).length(), s.hit_on(target), s.burst());
}

#[test]
fn sys_006_a_gunner_shoots_a_torpedo_down() {
    for seed in 0..3 {
        let run = |fights_back: bool| {
            let mut s = Sim::new(seed);
            s.player(TERN, "tern", DVec3::ZERO);
            s.people = vec![(ANN, TERN, "seat_pilot"), (BOB, TERN, "seat_copilot")];
            torpedo_boat(&mut s, 2_500.0);
            s.fire_on(TERN, Ask::Torpedo);
            shot_down(&mut s, TERN, fights_back.then_some(BOB))
        };
        assert!(run(true), "seed {seed}: the gunner missed it");
        assert!(!run(false), "seed {seed}: and left alone it arrives");
    }
}

/// A gunner whose turret throws light and not shells can do it too.
#[test]
fn sys_006_a_gunner_with_a_beam_turret_shoots_a_torpedo_down() {
    for seed in 0..3 {
        let run = |fights_back: bool| {
            let mut s = Sim::new(seed);
            s.player(TERN, "relay", DVec3::ZERO);
            let spec = SystemsSpec::named("relay").unwrap();
            let seat = spec.seats.iter().find(|x| x.role != Role::Pilot).unwrap();
            s.people = vec![(BOB, TERN, Box::leak(seat.name.clone().into_boxed_str()))];
            torpedo_boat(&mut s, 2_500.0);
            s.fire_on(TERN, Ask::Torpedo);
            let turret = spec.hardpoints.iter().position(|h| h.mount == Mount::Remote).unwrap();
            s.combat.ask(TERN, BOB, Ask::Order(Order::Turret(Some(turret)))).unwrap();
            shot_down(&mut s, TERN, fights_back.then_some(BOB))
        };
        assert!(run(true), "seed {seed}: the gunner missed it");
        assert!(!run(false), "seed {seed}: and left alone it arrives");
    }
}

/// `hands` is whether anybody but the pilot is at a post. Nobody aims or asks for anything.
fn point_defence(seed: u64, computer_run: bool, hands: bool) -> bool {
    let mut s = Sim::new(seed);
    torpedo_boat(&mut s, 3_000.0);
    let target = if computer_run {
        let at = Pose { frame: FrameId::System, pos: EMPTY, rot: DQuat::IDENTITY };
        let next = &mut s.next;
        let ship = s.combat.convoy(&s.world, 1, "patience", "Long Haul", &at, &at, 0.0, true, &mut || { *next += 1; EntityId(*next) }).unwrap();
        if !hands {
            let (sys, spec) = s.combat.systems(ship).unwrap();
            let others: Vec<_> = sys.people.iter().filter(|p| p.seat().is_some_and(|i| spec.seats[i].role != Role::Pilot)).map(|p| p.id).collect();
            for id in others {
                s.combat.systems_mut(ship).unwrap().person_mut(id).unwrap().able = false;
            }
        }
        // Without her decoys, so that only the guns can save her.
        s.combat.systems_mut(ship).unwrap().decoys = [0; 3];
        ship
    } else {
        s.player(TERN, "patience", DVec3::ZERO);
        s.people.push((ANN, TERN, "seat_pilot"));
        if hands {
            s.people.push((BOB, TERN, "seat_loader"));
        }
        TERN
    };
    s.fire_on(target, Ask::Torpedo);
    shot_down(&mut s, target, None)
}

#[test]
fn sys_006_point_defence_shoots_a_torpedo_down() {
    for seed in 0..3 {
        assert!(point_defence(seed, false, true), "seed {seed}");
    }
}

#[test]
fn sys_007_point_defence_works_by_itself_and_only_on_a_crewed_ship() {
    for computer_run in [false, true] {
        assert!(point_defence(4, computer_run, true), "computer run {computer_run}: nobody was asked to aim it");
        assert!(!point_defence(4, computer_run, false), "computer run {computer_run}: only the pilot is there");
    }
}

#[test]
fn sys_006_every_lock_has_a_counter_in_a_fight() {
    // A ship that carries each kind, the decoy that answers it and one that does not.
    for (model, name, right, wrong) in [
        ("stoat", "Ember", Decoy::Flare, Decoy::Chaff),
        ("mastiff", "Tally", Decoy::Chaff, Decoy::Blinder),
        ("evensong", "Likeness", Decoy::Blinder, Decoy::Flare),
    ] {
        let escaped = |decoy: Option<Decoy>| {
            (0..12)
                .filter(|seed| {
                    let mut s = Sim::new(*seed);
                    s.player(TERN, "tern", DVec3::ZERO);
                    s.people.push((ANN, TERN, "seat_pilot"));
                    s.player(FOE, model, DVec3::Z * 900.0);
                    s.people.push((CAL, FOE, "seat_pilot"));
                    s.fire_on(TERN, Ask::Missile);
                    assert_eq!(s.combat.missiles().next().unwrap().1, name);
                    if let Some(d) = decoy {
                        s.combat.ask(TERN, ANN, Ask::Decoy(d)).unwrap();
                    }
                    s.secs(30.0);
                    assert!(s.combat.missiles().next().is_none());
                    !s.hit_on(TERN)
                })
                .count()
        };
        let (none, right, wrong) = (escaped(None), escaped(Some(right)), escaped(Some(wrong)));
        assert!(none == 0 && right >= 3 && wrong <= 2, "{name}: {none} {right} {wrong}");
    }
}

// SYS-024 and SYS-007 on computer-run ships.

/// Hits from above on the room somebody is in until they are out of it.
fn knock_out(s: &mut Sim, ship: EntityId, seat: usize) -> EntityId {
    let (sys, spec) = s.combat.systems(ship).unwrap();
    let who = sys.people.iter().find(|p| p.seat() == Some(seat)).unwrap();
    let (id, room, up) = (who.id, spec.rooms[who.room].at, spec.half.y);
    let hit = Hit { at: DVec3::new(room.x, up, room.z), dir: DVec3::NEG_Y, damage: 60.0, kind: Damage::Blast, weak_spots: false };
    for _ in 0..20 {
        for _ in 0..40 {
            let whole = s.combat.systems(ship).unwrap().1.hull;
            let sys = s.combat.systems_mut(ship).unwrap();
            sys.hull = whole;
            sys.shield.sides.fill(0.0);
            sys.plates.fill(0.0);
            s.combat.harm_at(TERN, ship, &hit);
        }
        s.step();
        if !s.combat.systems(ship).unwrap().0.person(id).unwrap().able {
            return id;
        }
    }
    panic!("never hit them");
}

#[test]
fn sys_024_hitting_the_engineer_stops_a_raiders_repairs() {
    // Two alike, with nobody about to fight. One has her engineer shot.
    let run = |shot: bool| {
        let mut s = Sim::new(2);
        let at = Pose { frame: FrameId::System, pos: EMPTY, rot: DQuat::IDENTITY };
        let next = &mut s.next;
        let ship = s.combat.gang(&s.world, 1, &["magpie"], &at, 0.0, &mut || { *next += 1; EntityId(*next) })[0].0;
        let spec = s.combat.systems(ship).unwrap().1.clone();
        let seat = spec.seats.iter().position(|x| x.role == Role::Engineer).unwrap();
        // The same damage for both, none of which stops her.
        let mut hurt = s.combat.systems(ship).unwrap().0.clone();
        hurt.part_mut(PartKind::Shield).health = 0.0;
        hurt.part_mut(PartKind::Cooler).health = 0.0;
        hurt.part_mut(PartKind::Scanner).fuses = 0;
        if shot {
            knock_out(&mut s, ship, seat);
        }
        let sys = s.combat.systems_mut(ship).unwrap();
        let crew = std::mem::take(&mut sys.people);
        *sys = hurt.clone();
        sys.people = crew;
        assert_eq!(sys.status(&spec), Status::Working);
        s.secs(90.0);
        let sys = s.combat.systems(ship).unwrap().0;
        let parts = [PartKind::Shield, PartKind::Cooler, PartKind::Scanner].map(|k| (sys.part(k).health, sys.part(k).fuses));
        (parts, [PartKind::Shield, PartKind::Cooler, PartKind::Scanner].map(|k| (hurt.part(k).health, hurt.part(k).fuses)), sys.stores == hurt.stores)
    };
    let (well, was, unused) = run(false);
    assert!(well[0].0 > 0.0 && well[1].0 > 0.0 && well[2].1 != was[2].1 && !unused, "a whole crew mends: {well:?}");
    let (shot, was, unused) = run(true);
    assert!(shot == was && unused, "nothing is mended: {shot:?}");
}

/// A dead engineer must not go on holding the job they were walking to.
#[test]
fn sys_024_another_engineer_takes_over_the_job_of_one_who_fell_on_the_way() {
    use tl_systems::bots::Crew;
    let mut spec = SystemsSpec::named("drudge").unwrap();
    // A second person in the cab who mends, besides the one already there.
    spec.seats[1].role = Role::Engineer;
    let mut sys = tl_systems::Systems::new(&spec, 3);
    let mut crew = Crew::board(&mut sys, &spec, (0..4).map(|i| EntityId(50 + i)));
    let dead = |crew: &mut Crew, who| crew.hurt(&[tl_systems::Event::PersonHit { who, damage: 1_000.0 }]);
    // The one who works in the bay is gone, and the job is there: a long walk from the cab.
    dead(&mut crew, EntityId(52));
    sys.part_mut(PartKind::Cooler).health = 0.0;
    for _ in 0..(3.0 / TICK_DT) as u32 {
        tl_systems::step(&mut sys, &spec, &Default::default(), TICK_DT, &mut Vec::new());
        crew.step(&mut sys, &spec, TICK_DT);
    }
    let walker = [EntityId(51), EntityId(53)].into_iter().find(|i| sys.person(*i).unwrap().seat().is_none()).expect("one is on the way");
    assert_eq!(sys.part(PartKind::Cooler).health, 0.0);
    dead(&mut crew, walker);
    for _ in 0..(60.0 / TICK_DT) as u32 {
        tl_systems::step(&mut sys, &spec, &Default::default(), TICK_DT, &mut Vec::new());
        crew.step(&mut sys, &spec, TICK_DT);
    }
    assert!(sys.part(PartKind::Cooler).health > 0.0, "the other goes instead");
}

#[test]
fn sys_007_a_raiders_turret_is_silent_once_her_gunner_is_out() {
    let spec = SystemsSpec::named("drudge").unwrap();
    let turret = spec.hardpoints.iter().position(|h| matches!(h.mount, Mount::Crewed(_))).unwrap();
    let Mount::Crewed(seat) = spec.hardpoints[turret].mount else { unreachable!() };
    let run = |out: bool| {
        let mut s = Sim::new(5);
        s.player(TERN, "tern", DVec3::ZERO);
        s.people.push((ANN, TERN, "seat_pilot"));
        let at = Pose { frame: FrameId::System, pos: EMPTY + DVec3::new(0.0, -600.0, -1_200.0), rot: DQuat::IDENTITY };
        let next = &mut s.next;
        let ship = s.combat.raider(&s.world, "drudge", &at, Velocity::default(), &mut || { *next += 1; EntityId(*next) }).unwrap();
        if out {
            let sys = s.combat.systems_mut(ship).unwrap();
            let gunner = sys.people.iter().find(|p| p.seat() == Some(seat)).unwrap().id;
            sys.person_mut(gunner).unwrap().able = false;
        }
        s.secs(90.0);
        let fired = |h: usize| s.told.iter().filter(|(_, t)| matches!(t, Tell::Fired(f) if f.ship == ship && f.hardpoint as usize == h)).count();
        (fired(turret), (0..spec.hardpoints.len()).map(fired).sum::<usize>())
    };
    let (turret_fired, _) = run(false);
    assert!(turret_fired > 5, "{turret_fired}");
    let (silent, others) = run(true);
    assert_eq!(silent, 0, "nobody is on it");
    assert!(others > 5, "she is still fighting: {others}");
}

// SYS-018.

#[derive(serde::Deserialize)]
struct Gangs {
    gangs: Vec<Gang>,
}
#[derive(serde::Deserialize)]
struct Gang {
    kinds: Vec<String>,
}

/// Every computer-run person is made by [`Combat`] with an id from here up; players are below.
const MADE: u64 = 100;

fn only_players(s: &Sim) {
    let real: BTreeSet<EntityId> = s.people.iter().map(|p| p.0).collect();
    for ship in &s.ships {
        let Some((sys, _)) = s.combat.systems(ship.id) else { continue };
        let odd: Vec<_> = sys.people.iter().filter(|p| !real.contains(&p.id) || p.id.0 >= MADE).map(|p| p.id).collect();
        assert!(odd.is_empty(), "computer-run people aboard a player's {}: {odd:?}", ship.model);
    }
}

#[test]
fn sys_018_nobody_computer_run_sits_in_a_players_ship_whoever_attacks() {
    let text = include_str!("../../../data/combat/raiders.ron");
    let gangs: Gangs = ron::from_str(text).unwrap();
    assert!(gangs.gangs.len() >= 10);
    let prizes = std::sync::atomic::AtomicUsize::new(0);
    let fights = |(n, gang): (usize, &Gang)| {
        let mut s = Sim::new(n as u64);
        // Empty seats stay empty: a Mastiff with half a crew, and a Tern left with nobody in her.
        s.player(TERN, "mastiff", DVec3::ZERO);
        s.player(FOE, "tern", DVec3::X * 300.0);
        s.people = vec![(ANN, TERN, "seat_pilot"), (BOB, TERN, "seat_gunner")];
        s.step();
        s.combat.ask(TERN, ANN, Ask::Order(Order::Preset(Preset::Fight))).unwrap();
        let kinds: Vec<&str> = gang.kinds.iter().map(String::as_str).collect();
        let at = Pose { frame: FrameId::System, pos: EMPTY + DVec3::new(300.0, 200.0, -1_500.0), rot: DQuat::IDENTITY };
        let next = &mut s.next;
        let raiders = s.combat.gang(&s.world, 1, &kinds, &at, 200.0, &mut || { *next += 1; EntityId(*next) });
        assert_eq!(raiders.len(), kinds.len());
        for _ in 0..30 * 25 {
            if let Some(m) = raiders.iter().find_map(|(id, _)| s.combat.npc(*id)) {
                let gap = s.state(TERN).pose.rot.inverse() * (m.1.pose.pos - s.state(TERN).pose.pos);
                let hands = PilotInput { aim: gap.normalize(), trigger: 1, ..Default::default() };
                s.combat.control(TERN, ANN, &hands);
                s.combat.control(TERN, BOB, &hands);
            }
            s.step();
            only_players(&s);
        }
        // The Mastiff can stop a small gang before one of their shots goes home.
        let won = raiders.iter().any(|(id, _)| s.hit_on(*id) && s.combat.systems(*id).is_none_or(|(sys, spec)| sys.status(spec) != Status::Working));
        assert!(s.hit_on(TERN) || s.hit_on(FOE) || won, "gang {n} never fought");
        // Then one of them is beaten and taken as a prize, which makes her a player's ship.
        let Some(first) = raiders.iter().map(|r| r.0).find(|id| s.combat.npc(*id).is_some()) else { return };
        let sys = s.combat.systems_mut(first).unwrap();
        sys.hull = 0.0;
        let prize = s.combat.hand_over(first).unwrap();
        assert!(prize.crew > 0);
        let flight = flights()[&prize.model].clone();
        s.ships.push(Player { id: first, model: prize.model, state: prize.state, flight, levers: PilotInput::default() });
        only_players(&s);
        for _ in 0..30 * 10 {
            s.step();
            only_players(&s);
        }
        assert!(s.combat.systems(first).is_some(), "the prize is still there");
        prizes.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
    };
    std::thread::scope(|scope| {
        let all: Vec<_> = gangs.gangs.iter().enumerate().collect();
        let fights = &fights;
        let jobs: Vec<_> = all.chunks(4).map(|some| { let some = some.to_vec(); scope.spawn(move || some.into_iter().for_each(fights)) }).collect();
        jobs.into_iter().for_each(|j| j.join().unwrap());
    });
    assert!(prizes.into_inner() >= 10);
}
