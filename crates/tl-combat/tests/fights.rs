//! Whole fights with the real flight model, ship systems and shots. No network.

use glam::{DQuat, DVec3};
use std::collections::HashMap;
use tl_combat::*;
use tl_core::{msg::Refusal, ship::PilotInput, EntityId, FrameId, Pose, Tick, TICK_DT};
use tl_flight::{ShipSpec, ShipState};
use tl_sim::{step_ship, AllDoors};
use tl_systems::{missiles::Decoy, Damage, Event, Hit, Job, Order, PartKind, Preset, Status};
use tl_world::{body, World};

const TERN: EntityId = EntityId(1);
const ANN: EntityId = EntityId(10);
const BOB: EntityId = EntityId(11);
/// Empty space, well away from any port or moon.
const EMPTY: DVec3 = DVec3::new(1.0e8, 2.0e7, 5.0e7);

fn hull() -> f64 {
    tl_systems::SystemsSpec::tern().hull
}

fn flights() -> HashMap<String, ShipSpec> {
    let dir = concat!(env!("CARGO_MANIFEST_DIR"), "/../../data/ships");
    let files = std::fs::read_dir(dir).unwrap().map(|f| f.unwrap().path()).filter(|p| p.extension().is_some_and(|e| e == "ron"));
    files.map(|p| (p.file_stem().unwrap().to_string_lossy().into_owned(), ShipSpec::from_ron(&std::fs::read_to_string(&p).unwrap()).unwrap())).collect()
}

struct Sim {
    model: String,
    world: World,
    combat: Combat,
    ship: ShipState,
    spec: ShipSpec,
    people: Vec<(EntityId, DVec3, Option<&'static str>)>,
    levers: PilotInput,
    docked: bool,
    /// Other players' Terns, drifting.
    others: Vec<(EntityId, ShipState)>,
    tick: Tick,
    next: u64,
    told: Vec<(To, Tell)>,
    happened: Vec<Happened>,
    /// How hard the player's ship was thrown, each time she hit another.
    knocks: Vec<f64>,
}

impl Sim {
    fn new(model: &str, seed: u64) -> Self {
        let spec = flights()[model].clone();
        let mut ship = ShipState::new(Pose { frame: FrameId::System, pos: EMPTY, rot: DQuat::IDENTITY }, &spec);
        ship.visible.gear = 0.0;
        let mut combat = Combat::new(flights(), RaiderData::builtin(), seed);
        assert!(combat.add(TERN, "Ann's Tern", model, None));
        let levers = PilotInput { panels_open: true, ..Default::default() };
        Self {
            model: model.into(), world: World::tamber(), combat, ship, spec, levers, docked: false, others: vec![], tick: Tick(1000), next: 100,
            people: vec![(ANN, DVec3::new(0.0, 2.0, -17.0), Some("seat_pilot"))], told: vec![], happened: vec![], knocks: vec![],
        }
    }
    fn raider(&mut self, kind: &str, off: DVec3) -> EntityId {
        let at = Pose { pos: self.ship.pose.pos + off, ..self.ship.pose };
        let next = &mut self.next;
        self.combat.raider(&self.world, kind, &at, self.ship.vel, &mut || { *next += 1; EntityId(*next) }).unwrap()
    }
    fn step(&mut self) {
        self.tick.0 += 1;
        self.combat.before_flight(TERN, &mut self.ship);
        step_ship(&mut self.ship, &self.levers, &self.spec, &self.world, &AllDoors::default(), self.tick);
        self.combat.after_flight(TERN, &mut self.ship);
        let mut now = vec![ShipNow { id: TERN, model: &self.model, name: "Ann's Tern", state: &self.ship, docked: self.docked, dark: 0.0, open: Some(&|_, _| true), air: None }];
        now.extend(self.others.iter().map(|(id, state)| ShipNow { id: *id, model: "tern", name: "Another Tern", state, docked: false, dark: 0.0, open: None, air: None }));
        let people: Vec<_> = self.people.iter().map(|(who, at, seat)| Aboard { who: *who, ship: TERN, at: *at, seat: *seat, able: true }).collect();
        let next = &mut self.next;
        self.combat.step(&self.world, &AllDoors::default(), self.tick, &now, &people, &mut || { *next += 1; EntityId(*next) });
        let knocks = self.combat.part_ships(&self.world, &AllDoors::default(), &mut [(TERN, &self.spec, &mut self.ship)]);
        self.knocks.extend(knocks.iter().map(|k| k.1));
        self.told.extend(self.combat.take_out());
        self.happened.extend(self.combat.take_happened());
    }
    fn secs(&mut self, s: f64) {
        for _ in 0..(s / TICK_DT) as u32 {
            self.step();
        }
    }
    fn gap(&self, id: EntityId) -> Option<(DVec3, DVec3)> {
        let s = self.combat.npc(id)?.1;
        Some((s.pose.pos - self.ship.pose.pos, s.vel.linear - self.ship.vel.linear))
    }
    /// A simple player: points at the raider and holds the trigger when lined up.
    fn duel(&mut self, id: EntityId, limit: f64, gunner: bool) -> f64 {
        self.step();
        let start = self.tick.0;
        self.combat.ask(TERN, ANN, Ask::Order(Order::Preset(Preset::Fight))).unwrap();
        while !self.happened.iter().any(|h| matches!(h, Happened::Beaten { .. } | Happened::Away { .. } | Happened::Lost { .. })) {
            let secs = (self.tick.0 - start) as f64 * TICK_DT;
            if secs > limit || self.combat.systems(TERN).unwrap().0.hull <= 0.0 {
                break;
            }
            let Some((gap, drift)) = self.gap(id) else { break };
            let lead = self.ship.pose.rot.inverse() * (gap + drift * gap.length() / 1100.0);
            let nose = lead.normalize();
            let (axis, angle) = DQuat::from_rotation_arc(DVec3::NEG_Z, nose).to_axis_angle();
            self.levers.rotate = (axis * angle * 3.0 / self.spec.limits.turn_rate).clamp(DVec3::NEG_ONE, DVec3::ONE);
            let hands = PilotInput { aim: nose, trigger: 1, ..self.levers };
            self.combat.control(TERN, ANN, &hands);
            if gunner {
                self.combat.control(TERN, BOB, &hands);
            }
            self.step();
        }
        (self.tick.0 - start) as f64 * TICK_DT
    }
    fn sys(&mut self) -> &mut tl_systems::Systems {
        self.combat.systems_mut(TERN).unwrap()
    }
}

#[test]
fn sys_007_a_crewed_turret_is_silent_until_somebody_sits_there() {
    let mut s = Sim::new("tern", 1);
    let up = PilotInput { aim: DVec3::Y, trigger: 1, ..Default::default() };
    let fired = |s: &mut Sim, who| {
        s.told.clear();
        for _ in 0..90 {
            s.combat.control(TERN, who, &up);
            s.step();
        }
        s.told.iter().filter_map(|(_, t)| match t { Tell::Fired(f) => Some(f.hardpoint), _ => None }).collect::<Vec<_>>()
    };
    s.people.push((BOB, DVec3::new(0.0, 1.4, -11.0), None));
    assert!(fired(&mut s, BOB).is_empty(), "standing about works nothing");
    assert!(fired(&mut s, ANN).iter().all(|h| *h == 0), "the pilot has only the nose gun");
    s.people[1] = (BOB, DVec3::new(0.0, 2.0, -17.0), Some("seat_copilot"));
    let shots = fired(&mut s, BOB);
    assert!(!shots.is_empty() && shots.iter().all(|h| *h == 1), "{shots:?}");
}

#[test]
fn a_lone_player_can_beat_the_smallest_raider_and_a_gunner_helps() {
    let run = |gunner: bool| {
        std::thread::scope(|scope| {
            let jobs: Vec<_> = (0..4)
                .map(|seed| {
                    scope.spawn(move || {
                        let mut s = Sim::new("tern", seed);
                        if gunner {
                            s.people.push((BOB, DVec3::new(0.0, 2.0, -17.0), Some("seat_copilot")));
                        }
                        let id = s.raider("scrap", DVec3::new(400.0, 0.0, -2500.0));
                        let secs = s.duel(id, 300.0, gunner);
                        let won = s.happened.iter().any(|h| matches!(h, Happened::Beaten { by, bounty: 900, .. } if by == &[TERN]));
                        let hurt = 1.0 - s.combat.systems(TERN).unwrap().0.hull / s.combat.systems(TERN).unwrap().1.hull;
                        println!("gunner {gunner} seed {seed}: won {won} in {secs:.0} s, hull lost {hurt:.2}");
                        (won, secs)
                    })
                })
                .collect();
            jobs.into_iter().map(|j| j.join().unwrap()).collect::<Vec<_>>()
        })
    };
    let (solo, pair) = (run(false), run(true));
    assert!(solo.iter().filter(|r| r.0).count() >= 3, "{solo:?}");
    assert!(pair.iter().filter(|r| r.0).count() >= 3, "{pair:?}");
    let mean = |r: &[(bool, f64)]| r.iter().map(|x| x.1).sum::<f64>() / r.len() as f64;
    assert!(mean(&pair) < mean(&solo), "{} {}", mean(&pair), mean(&solo));
}

#[test]
fn raiders_do_harm_to_somebody_who_does_nothing_and_stop_at_dead_in_space() {
    let mut s = Sim::new("tern", 3);
    let id = s.raider("stoat", DVec3::new(0.0, 0.0, -3000.0));
    let hits = |s: &Sim| s.told.iter().filter(|(_, t)| matches!(t, Tell::Hit { ship: TERN, .. })).count();
    for _ in 0..240 {
        s.secs(1.0);
        if s.combat.systems(TERN).unwrap().0.status(s.combat.systems(TERN).unwrap().1) == Status::Disabled {
            break;
        }
    }
    assert!(hits(&s) > 10, "{}", hits(&s));
    assert!(s.told.iter().any(|(_, t)| matches!(t, Tell::Happened { ship: TERN, what: Event::Disabled })), "hull {}", s.sys().hull);
    s.told.clear();
    s.secs(60.0);
    assert!(!s.happened.iter().any(|h| matches!(h, Happened::Lost { .. })), "they do not finish you off");
    assert!(hits(&s) < 6, "{}", hits(&s));
    assert!(s.combat.npc(id).is_none_or(|(_, n)| n.pose.pos.distance(s.ship.pose.pos) > 2_000.0), "and they go");
    // She can be brought home, once it is quiet.
    assert!(matches!(s.combat.ask(TERN, ANN, Ask::Tow), Ok(Some(Bill::Tow { .. }))));
}

#[test]
fn net_003_shots_meet_the_target_where_the_shooter_saw_it() {
    // They pass at 60 m/s; the shooter's picture is 8 ticks old.
    let hits = |claimed: u8| {
        let mut s = Sim::new("tern", 5);
        s.levers.assists.hold_velocity = false;
        s.ship.vel.linear = DVec3::X * 60.0;
        let id = s.raider("scrap", DVec3::new(-60.0, 0.0, -500.0));
        s.combat.systems_mut(id).unwrap().people.clear();
        s.secs(0.5);
        s.ship.vel.linear = DVec3::ZERO;
        s.combat.systems_mut(id).unwrap().people.clear();
        s.combat.systems_mut(id).unwrap().hull = 1.0e6;
        for _ in 0..60 {
            let late = 8.0 * TICK_DT;
            let (gap, drift) = s.gap(id).unwrap();
            // Without the ship's own offsets, aim exactly at the old picture.
            let old = gap - drift * late;
            let lead = s.ship.pose.rot.inverse() * (old + drift * old.length() / 1100.0);
            // The nose gun is a slow one; this is about where its shots go.
            s.sys().guns[0].wait = 0.0;
            s.combat.control(TERN, ANN, &PilotInput { aim: lead, trigger: 1, seen: claimed, ..Default::default() });
            s.step();
        }
        s.secs(1.0);
        s.told.iter().filter(|(_, t)| matches!(t, Tell::Hit { ship, .. } if *ship == id)).count()
    };
    let (fair, unfair) = (hits(8), hits(0));
    assert!(fair >= 20 && unfair * 5 < fair, "{fair} {unfair}");
}

#[test]
fn guns_stay_locked_near_a_port() {
    let mut s = Sim::new("tern", 6);
    s.ship.pose = Pose { frame: FrameId::Body(tl_world::body::CORRIN), pos: DVec3::new(0.0, 0.0, -3000.0), rot: DQuat::IDENTITY };
    for _ in 0..60 {
        s.combat.control(TERN, ANN, &PilotInput { trigger: 1, ..Default::default() });
        s.step();
    }
    assert!(!s.told.iter().any(|(_, t)| matches!(t, Tell::Fired(_))));
    assert!(s.told.iter().any(|(_, t)| matches!(t, Tell::Report(r) if r.held)));
}

/// A part was once mended from anywhere in its room.
#[test]
fn a_part_is_mended_beside_it_and_walking_away_stops_the_work() {
    let mut s = Sim::new("tern", 7);
    let spec = tl_systems::SystemsSpec::tern();
    let bay = spec.bay(PartKind::Cooler).at;
    let room = &spec.rooms[spec.bay(PartKind::Cooler).room];
    let far = bay.with_z(if bay.z > room.at.z { room.at.z - room.half.z + 0.2 } else { room.at.z + room.half.z - 0.2 });
    let job = Ask::Order(Order::Start(Job::PatchPart(PartKind::Cooler)));
    s.people.push((BOB, far, None));
    s.secs(0.2);
    s.sys().part_mut(PartKind::Cooler).health = 0.1;
    assert_eq!(s.combat.ask(TERN, BOB, job), Err(Refusal::TooFar));
    assert_eq!(s.combat.ask(TERN, BOB, Ask::FixHere), Err(Refusal::TooFar));
    s.people.last_mut().unwrap().1 = bay;
    s.step();
    s.combat.ask(TERN, BOB, job).unwrap();
    s.secs(5.0);
    s.people.last_mut().unwrap().1 = far;
    s.step();
    assert!(s.sys().person(BOB).unwrap().task().is_none(), "walked away");
    s.people.last_mut().unwrap().1 = bay;
    s.step();
    s.combat.ask(TERN, BOB, Ask::FixHere).unwrap();
    s.secs(10.5);
    assert!(s.sys().part(PartKind::Cooler).patched);
}

#[test]
fn sys_014_patches_are_partial_and_a_dock_is_full() {
    let mut s = Sim::new("tern", 7);
    let bay = DVec3::new(0.0, -0.97, 4.1);
    s.people.push((BOB, bay, None));
    s.secs(0.2);
    s.sys().part_mut(PartKind::Engines).health = 0.0;
    s.sys().hull = 200.0;
    assert_eq!(s.combat.ask(TERN, ANN, Ask::Order(Order::Start(Job::PatchPart(PartKind::Engines)))), Err(Refusal::Busy), "not from a chair");
    s.combat.ask(TERN, BOB, Ask::FixHere).unwrap();
    s.secs(14.0);
    // The first job was the worst one; carry on until the engines are done.
    for _ in 0..12 {
        let _ = s.combat.ask(TERN, BOB, Ask::FixHere);
        s.secs(12.5);
    }
    let e = *s.sys().part(PartKind::Engines);
    assert!(e.patched && (0.5..0.7).contains(&e.health), "{e:?}");
    assert!(s.sys().hull <= 0.6 * hull() + 1.0 && s.sys().hull > 300.0, "{}", s.sys().hull);

    assert_eq!(s.combat.ask(TERN, ANN, Ask::Repair), Err(Refusal::TooFar));
    s.docked = true;
    s.step();
    let Ok(Some(bill @ Bill::Repair { price, .. })) = s.combat.ask(TERN, ANN, Ask::Repair) else { panic!("no bill") };
    assert!(price > 100, "{price}");
    s.combat.paid(bill);
    s.secs(120.0);
    assert!(s.happened.contains(&Happened::Mended { ship: TERN }));
    let e = *s.sys().part(PartKind::Engines);
    assert!(!e.patched && e.health == 1.0 && s.sys().hull == hull());
    assert_eq!(s.combat.ask(TERN, ANN, Ask::Repair), Err(Refusal::Gone), "nothing left to do");
    assert_eq!(s.sys().people.len(), 2, "nobody is lost in a repair");
}

#[test]
fn the_engineer_works_standing_at_the_fuse_panel() {
    let mut s = Sim::new("tern", 8);
    let panel = DVec3::new(1.0, -1.2, 3.4);
    s.people.push((BOB, panel, None));
    s.step();
    let more = Ask::Order(Order::MoveBlock { from: None, to: Some(tl_systems::Consumer::Shield) });
    assert_eq!(s.combat.ask(TERN, BOB, more), Err(Refusal::NotAllowed));
    assert_eq!(s.combat.use_panel(TERN, BOB, panel, "term_fuses"), Ok(true));
    s.step();
    s.combat.ask(TERN, BOB, more).unwrap();
    s.people[1].1 = DVec3::new(-1.5, -1.2, 5.5);
    s.step();
    assert_eq!(s.combat.ask(TERN, BOB, more), Err(Refusal::NotAllowed), "walked away");
}

#[test]
fn scrapes_become_damage_inside_and_insides_change_the_flying() {
    let mut s = Sim::new("tern", 9);
    s.step();
    s.combat.before_flight(TERN, &mut s.ship);
    s.ship.hull -= 0.25;
    s.combat.after_flight(TERN, &mut s.ship);
    assert_eq!(s.sys().hull, hull() * 0.75);
    assert_eq!(s.ship.hull, 0.75);
    s.sys().part_mut(PartKind::Engines).health = 0.0;
    s.levers.throttle = 1.0;
    let v = s.ship.vel.linear;
    s.secs(3.0);
    assert!(s.ship.vel.linear.distance(v) < 1.0, "dead engines do not push");
    // Saved and opened again, the damage is still there.
    let saved = s.combat.record(TERN).unwrap();
    assert!(s.combat.add(TERN, "Ann's Tern", "tern", Some(&saved)));
    assert_eq!(s.sys().part(PartKind::Engines).health, 0.0);
    assert!(s.combat.add(TERN, "Ann's Tern", "tern", Some(b"{}")));
    assert_eq!(s.sys().hull, hull(), "a broken save is a whole ship");
}

#[test]
fn missiles_need_a_lock_and_decoys_fool_them() {
    let mut fooled = 0;
    for seed in 0..12 {
        let mut s = Sim::new("tern", seed);
        let id = s.raider("stoat", DVec3::new(0.0, 0.0, -1800.0));
        let mut thrown = false;
        for _ in 0..30 * 40 {
            s.step();
            let coming = s.told.iter().rev().find_map(|(_, t)| match t { Tell::Report(r) => Some(r.incoming.clone()), _ => None }).unwrap_or_default();
            if let Some(m) = coming.first().filter(|m| m.far < 900.0 && !thrown) {
                assert_eq!(m.model, "Ember");
                s.combat.ask(TERN, ANN, Ask::Decoy(Decoy::Flare)).unwrap();
                thrown = true;
                let m = m.id;
                s.told.clear();
                s.secs(12.0);
                fooled += s.told.iter().any(|(_, t)| *t == Tell::MissileGone { id: m, burst: false }) as u32;
                break;
            }
        }
        assert!(thrown, "seed {seed}: no missile came from {id:?}");
    }
    assert!((2..=10).contains(&fooled), "{fooled} of 12");
}

#[test]
fn hidden_ships_show_once_the_scanner_reaches_them() {
    let mut s = Sim::new("tern", 11);
    let id = s.raider("scrap", DVec3::new(0.0, 0.0, -9000.0));
    s.step();
    assert!(!s.combat.spots(Some(TERN), id, 30_000.0));
    assert!(s.combat.spots(Some(TERN), id, 2_000.0) && s.combat.spots(None, id, 2_000.0));
    assert!(!s.combat.spots(None, id, 6_000.0), "nobody on foot sees that far");
}

#[test]
fn a_storm_hides_ships_from_scanners_and_seekers() {
    let mut s = Sim::new("tern", 11);
    s.tick = Tick(0);
    // Two kilometres up, in the middle of Oru's storm and then a hundred degrees round from it, 4 km from a raider each time.
    let (mid, _) = s.world.storm_tracks(body::ORU, s.tick)[0];
    let mut seen = Vec::new();
    for dir in [mid, DQuat::from_rotation_y(1.7) * mid] {
        let high = s.world.body(body::ORU).unwrap().radius + 2_000.0;
        let east = DVec3::Y.cross(dir).normalize();
        s.ship.pose = Pose { frame: FrameId::Body(body::ORU), pos: dir * high, rot: DQuat::IDENTITY };
        s.ship.vel = Default::default();
        let at = Pose { pos: s.ship.pose.pos + east * 4_000.0, ..s.ship.pose };
        let next = &mut s.next;
        let id = s.combat.raider(&s.world, "stoat", &at, Default::default(), &mut || { *next += 1; EntityId(*next) }).unwrap();
        s.step();
        seen.push((s.combat.spots(Some(TERN), id, 4_000.0), s.combat.spots(Some(TERN), id, 2_000.0), s.combat.spots(Some(TERN), id, 900.0)));
    }
    assert_eq!(seen[0], (false, false, true), "in the storm nothing shows until it is right there");
    assert_eq!(seen[1], (true, true, true), "and out of it all of that does");
}

#[test]
fn a_lair_wakes_when_somebody_comes_and_sleeps_after() {
    let mut s = Sim::new("tern", 12);
    let lair = RaiderData::builtin().lairs[0].clone();
    s.ship.pose = Pose { frame: FrameId::Body(lair.body), pos: lair.at + DVec3::Z * 10_000.0, rot: DQuat::IDENTITY };
    s.secs(3.0);
    let first = s.combat.npcs().count();
    assert_eq!(first, 1, "one raider for a lone player");
    s.secs(10.0);
    assert_eq!(s.combat.npcs().count(), first);
}

/// A beginner's escort goes past a lair, and met its raiders as well as those of the job.
#[test]
fn nobody_joins_in_the_fight_of_a_job() {
    let mut s = Sim::new("tern", 12);
    let lair = RaiderData::builtin().lairs[0].clone();
    s.ship.pose = Pose { frame: FrameId::Body(lair.body), pos: lair.at + DVec3::Z * 10_000.0, rot: DQuat::IDENTITY };
    let (from, to) = (Pose { pos: s.ship.pose.pos + DVec3::X * 300.0, ..s.ship.pose }, Pose { pos: s.ship.pose.pos + DVec3::X * 9_000.0, ..s.ship.pose });
    s.combat.convoy(&s.world, 7, "drudge", "Patient Margin", &from, &to, 80.0, true, &mut || { s.next += 1; EntityId(s.next) }).unwrap();
    s.secs(10.0);
    assert_eq!(s.combat.npcs().count(), 1, "only the freighter");
    s.combat.stop(7);
    s.secs(3.0);
    assert_eq!(s.combat.npcs().count(), 1, "and the lair wakes once the job is over");
}

#[test]
fn a_lair_never_wakes_on_top_of_a_ship_that_is_already_there() {
    for seed in 0..8 {
        let mut s = Sim::new("tern", 40 + seed);
        let lair = RaiderData::builtin().lairs[0].clone();
        s.ship.pose = Pose { frame: FrameId::Body(lair.body), pos: lair.at, rot: DQuat::IDENTITY };
        s.secs(1.5);
        let me = s.ship.pose;
        for (_, name, n) in s.combat.npcs() {
            assert_eq!(n.pose.frame, me.frame);
            assert!(n.pose.pos.distance(me.pos) > 4_500.0, "{name} came out of nowhere");
        }
        assert_eq!(s.combat.npcs().count(), 1);
    }
}

#[test]
fn words_on_the_wire_survive_and_rubbish_is_refused() {
    let ask = Ask::Order(Order::Start(Job::PatchPart(PartKind::Cooler)));
    let bytes = encode(&ask);
    assert!(bytes.len() < 16);
    assert_eq!(decode::<Ask>(&bytes), Some(ask));
    for n in 0..2000u32 {
        let junk: Vec<u8> = (0..n % 40).map(|i| (n.wrapping_mul(2654435761).rotate_left(i) >> 5) as u8).collect();
        let _ = decode::<Ask>(&junk);
        let _ = decode::<Tell>(&junk);
    }
    let mut s = Sim::new("tern", 13);
    s.secs(0.5);
    let report = s.told.iter().find(|(_, t)| matches!(t, Tell::Report(_))).unwrap();
    let size = encode(&report.1).len();
    assert!(size < 1500, "{size} bytes five times a second");
}

#[test]
fn blowing_up_is_told_once_and_the_insurer_makes_her_whole() {
    let mut s = Sim::new("tern", 14);
    s.step();
    let (sys, spec) = (s.combat.systems(TERN).unwrap().0.clone(), s.combat.systems(TERN).unwrap().1.clone());
    let mut sys = sys;
    tl_systems::hit(&mut sys, &spec, &Hit { at: DVec3::Z * 20.0, dir: DVec3::NEG_Z, damage: 9.0e4, kind: Damage::Blast, weak_spots: false }, &mut vec![]);
    *s.sys() = sys;
    s.secs(1.0);
    assert_eq!(s.happened.iter().filter(|h| **h == Happened::Lost { ship: TERN }).count(), 1);
    s.combat.renew(TERN);
    s.secs(1.0);
    assert_eq!(s.sys().hull, hull());
    assert_eq!(s.sys().people.len(), 1);
}

const CAT: EntityId = EntityId(12);

/// A ship with one to three people against these raiders: whether she won, after how many seconds, and
/// the hull left. `clumsy` and `fresh` are as in [`balance`].
fn pilot_against(ship: &str, gang: &[&str], crew: usize, seed: u64, clumsy: f64, fresh: bool) -> (bool, i32, f64) {
    let mut s = Sim::new(ship, seed);
    s.people.push((BOB, DVec3::new(0.0, 2.0, -17.0), Some("seat_copilot")));
    s.people.push((CAT, DVec3::new(0.0, -2.0, 4.0), None));
    s.people.truncate(crew);
    s.step(); // so that the raiders know whom they come for
    for (n, kind) in gang.iter().enumerate() {
        let off = DVec3::new(200.0 * n as f64, 100.0, -5000.0);
        if fresh { s.gang(n as u64, &[*kind], off); } else { s.raider(kind, off); }
    }
    s.step();
    s.combat.ask(TERN, ANN, Ask::Order(Order::Preset(Preset::Fight))).unwrap();
    for i in 0..30 * 300 {
        if i % 30 == 0 {
            let mark = s.combat.npcs().map(|n| n.0).filter(|id| s.combat.systems(*id).is_some_and(|(s, spec)| s.status(spec) == Status::Working)).min_by_key(|id| s.gap(*id).unwrap().0.length() as u64);
            let _ = s.combat.ask(TERN, ANN, Ask::Target(mark));
        }
        let left = s.combat.npcs().filter(|n| s.combat.systems(n.0).is_some_and(|(s, spec)| s.status(spec) == Status::Working)).map(|n| n.0).min_by_key(|id| s.gap(*id).unwrap().0.length() as u64);
        let Some(id) = left else { return (true, i / 30, s.sys().hull) };
        let (mine, spec) = s.combat.systems(TERN).unwrap();
        if mine.status(spec) != Status::Working {
            return (false, i / 30, 0.0);
        }
        let (gap, drift) = s.gap(id).unwrap();
        let t = i as f64 / 30.0;
        let wide = DVec3::new((t * 1.1 + seed as f64).sin(), (t * 1.7).sin(), 0.0) * clumsy;
        let nose = ((s.ship.pose.rot.inverse() * (gap + drift * gap.length() / 1100.0)).normalize() + wide).normalize();
        let (axis, angle) = DQuat::from_rotation_arc(DVec3::NEG_Z, nose).to_axis_angle();
        let quick = if clumsy > 0.0 { 1.5 } else { 3.0 };
        s.levers.rotate = (axis * angle * quick / s.spec.limits.turn_rate).clamp(DVec3::NEG_ONE, DVec3::ONE);
        let side = if i / 90 % 2 == 0 { 1.0 } else { -1.0 };
        s.levers.translate = DVec3::new(side, if i / 60 % 2 == 0 { 1.0 } else { -1.0 }, 0.0);
        if clumsy > 0.0 {
            s.levers.translate = DVec3::ZERO;
        }
        let hands = PilotInput { aim: nose, trigger: 1, ..s.levers };
        s.combat.control(TERN, ANN, &hands);
        s.combat.control(TERN, BOB, &hands);
        if crew == 3 && i % 30 == 0 {
            let _ = s.combat.ask(TERN, CAT, Ask::FixHere);
        }
        s.step();
    }
    (false, 300, s.sys().hull)
}

/// Somebody who has never fought wins alone in a Tern, aiming almost three degrees wide and never dodging.
/// Before raiders went easier on them and the guns helped more, they lost to all three.
#[test]
fn a_beginner_wins_their_first_fights_alone() {
    for gang in [&["scrap"], &["digger"], &["wren"]] {
        let won = (0..6).filter(|seed| pilot_against("tern", gang, 1, *seed, 0.05, true).0).count();
        assert!(won >= 5, "{gang:?}: won {won} of 6");
    }
    let small = (0..6).filter(|seed| pilot_against("pick", &["digger"], 1, *seed, 0.05, true).0).count();
    assert!(small >= 4, "in a Pick: won {small} of 6");
}

/// Raiders who changed their guns shoot with what they fitted: a stunner blows fuses on a ship that only
/// shells would have holed, and gravel does nothing until it is near.
#[test]
fn raiders_use_the_guns_they_fitted() {
    let under_fire = |kind: &str| {
        let mut s = Sim::new("tern", 3);
        let id = s.raider(kind, DVec3::new(0.0, 0.0, -3000.0));
        let (mut stunned, mut fuses, mut from) = (0, 0, 0.0_f64);
        for _ in 0..30 * 120 {
            s.told.clear();
            s.step();
            let gap = s.gap(id).map_or(0.0, |g| g.0.length());
            for (_, t) in &s.told {
                match t {
                    Tell::Hit { ship: TERN, kind, .. } => {
                        stunned += i32::from(*kind == Damage::Stunner);
                        from = from.max(gap);
                    }
                    Tell::Happened { ship: TERN, what: Event::FuseBlew(_) } => fuses += 1,
                    _ => {}
                }
            }
        }
        (stunned, fuses, from)
    };
    let (stunned, fuses, _) = under_fire("hush");
    assert!(stunned > 5 && fuses > 0, "{stunned} {fuses}");
    let (stunned, _, from) = under_fire("gravel");
    assert!(stunned == 0 && from > 0.0 && from < 1_300.0, "{stunned} {from}");
}

/// A raider is never made with a gun that does not exist or does not fit.
#[test]
fn raiders_cannot_be_given_guns_that_do_not_fit() {
    let text = include_str!("../../../data/combat/raiders.ron");
    assert!(RaiderData::from_ron(text).is_ok());
    for wrong in ["guns: [\"Hushh\"]", "guns: [\"\", \"\", \"Hush\"]", "guns: [\"Bolt Driver\", \"Nothing\"]"] {
        assert!(RaiderData::from_ron(&text.replace("guns: [\"Hush\"]", wrong)).is_err(), "{wrong}");
    }
}

/// The guns help a beginner more against raiders, never against another player.
#[test]
fn a_beginner_gets_no_extra_help_against_players() {
    let hits = |raider: bool| {
        let mut s = Sim::new("tern", 3);
        let off = DVec3::NEG_Z * 500.0;
        let id = if raider {
            s.raider("scrap", off)
        } else {
            let mut state = s.ship.clone();
            state.pose.pos += off;
            s.others.push((EntityId(2), state));
            EntityId(2)
        };
        s.step();
        s.combat.ask(TERN, ANN, Ask::Target(Some(id))).unwrap();
        for _ in 0..30 * 20 {
            let to = if raider { s.gap(id).map(|g| g.0 + g.1 * g.0.length() / 1100.0) } else { Some(s.others[0].1.pose.pos - s.ship.pose.pos) };
            let Some(to) = to else { break };
            let aim = (s.ship.pose.rot.inverse() * to).normalize() + DVec3::Y * 0.045;
            s.combat.control(TERN, ANN, &PilotInput { aim, trigger: 1, ..Default::default() });
            s.step();
        }
        s.told.iter().filter(|(_, t)| matches!(t, Tell::Hit { ship, .. } if *ship == id)).count()
    };
    let (raider, player) = (hits(true), hits(false));
    assert!(raider >= 3 && player == 0, "{raider} {player}");
}

/// How crews do against each gang. For setting the numbers in raiders.ron:
/// cargo test --release -p tl-combat --test fights -- --ignored --nocapture balance
/// `CLUMSY=0.05` is a beginner: aims that wide, turns half as well, and flies straight. `FRESH=1` is a
/// ship that has never fought, for whom raiders go easy. `SHIP=pick` flies something else than a Tern.
#[test]
#[ignore = "prints a table"]
fn balance() {
    let clumsy: f64 = std::env::var("CLUMSY").map_or(0.0, |c| c.parse().unwrap());
    let fresh = std::env::var("FRESH").is_ok();
    let ship = &*std::env::var("SHIP").unwrap_or("tern".into());
    let gangs: [&[&str]; 14] = [&["gravel"], &["hush"], &["gravel", "scrap"], &["hush", "gravel"], &["scrap"], &["digger"], &["wren"], &["stoat"], &["stoat", "scrap"], &["scrap", "digger"], &["magpie"], &["wren", "scrap"], &["drudge", "scrap"], &["magpie", "wren"]];
    for gang in gangs {
        for crew in 1..=if ship == "tern" { 3 } else { 1 } {
            let runs: Vec<_> = std::thread::scope(|scope| {
                let jobs: Vec<_> = (0..6)
                    .map(|seed| {
                        scope.spawn(move || pilot_against(ship, gang, crew, seed, clumsy, fresh))
                    })
                    .collect();
                jobs.into_iter().map(|j| j.join().unwrap()).collect()
            });
            let won: Vec<_> = runs.iter().filter(|r| r.0).collect();
            let secs = |all: &[&(bool, i32, f64)]| all.iter().map(|r| r.1).sum::<i32>() / all.len().max(1) as i32;
            let lost: Vec<_> = runs.iter().filter(|r| !r.0).collect();
            println!("{:28} crew {crew}: won {}/6 in {:3} s with hull {:4.0}, else down in {:3} s", gang.join("+"), won.len(), secs(&won), won.iter().map(|r| r.2).sum::<f64>() / won.len().max(1) as f64, secs(&lost));
        }
    }
}

/// Each ship a new player can begin with, flown badly, against those who come for somebody new and alone.
/// Only the Tern was ever tried, and the Wren lost to both every time.
#[test]
fn a_clumsy_beginner_holds_their_own_in_every_first_ship() {
    let ships = ["tern", "wren", "pick", "stray", "fry", "arc_44", "linnet", "stoat"];
    let all: Vec<_> = std::thread::scope(|scope| {
        let jobs: Vec<_> = ships.into_iter().flat_map(|m| ["scrap", "digger"].map(|k| (m, k))).map(|(m, k)| (m, k, scope.spawn(move || (0..6).map(|seed| pilot_against(m, &[k], 1, seed, 0.05, true)).collect::<Vec<_>>()))).collect();
        jobs.into_iter().map(|(m, k, j)| (m, k, j.join().unwrap())).collect()
    });
    for (ship, kind, runs) in all {
        let (won, beaten) = (runs.iter().filter(|r| r.0).count(), runs.iter().filter(|r| !r.0 && r.2 <= 0.0).count());
        println!("{ship} against {kind}: won {won}, beaten {beaten} of 6");
        assert!(won >= 3 && beaten <= 1, "{ship} against {kind}: won {won}, beaten {beaten} of 6");
    }
}

/// Weaker raiders are for beginners in small ships, not for good.
#[test]
fn raiders_are_weaker_only_for_beginners_in_small_ships() {
    // How many hits it takes to stop the next one, after some wins.
    let hits = |ship: &str, wins: u64| {
        let mut s = Sim::new(ship, 5);
        s.step();
        let mut n = 0;
        for tag in 0..=wins {
            let id = s.gang(50 + tag, &["scrap"], DVec3::new(0.0, 100.0, -900.0))[0].0;
            n = 0_u32;
            while s.combat.systems(id).is_some_and(|(sys, spec)| sys.status(spec) == Status::Working) {
                s.combat.harm(TERN, id, 1.0);
                n += 1;
            }
            s.secs(20.0);
        }
        n
    };
    let full = hits("tern", 0);
    assert!(hits("wren", 0) * 2 < full, "{} of {full}", hits("wren", 0));
    assert!(hits("wren", 2) > hits("wren", 0));
    assert!(hits("wren", 4).abs_diff(hits("tern", 4)) <= 2, "{} of {}", hits("wren", 4), hits("tern", 4));
}

/// Every ship with everybody in their seats, and a drifting wreck put in front of each gun in turn.
#[test]
fn every_gun_on_every_ship_hits_what_its_crew_aims_at() {
    let mut models: Vec<_> = flights().into_keys().collect();
    models.sort();
    assert_eq!(models.len(), 22);
    let mut bad = Vec::new();
    for model in &models {
        let spec = tl_systems::SystemsSpec::named(model).unwrap();
        for (gun, point) in spec.hardpoints.iter().enumerate() {
            let Some(stats) = tl_systems::guns::stats(point) else { continue };
            if point.mount == tl_systems::spec::Mount::PointDefence {
                continue; // it only shoots missiles, by itself
            }
            let mut s = Sim::new(model, 5);
            let who = |i: usize| EntityId(500 + i as u64);
            s.people = spec.seats.iter().enumerate().map(|(i, seat)| (who(i), spec.rooms[seat.room].at, Some(&*seat.name.clone().leak()))).collect();
            // Only this gun has anything in it, and whoever is free goes to it.
            let mut user = None;
            // A little off the middle of its arc, past its own hull.
            let way = (DQuat::from_axis_angle(point.facing.any_orthonormal_vector(), point.arc * 0.5) * point.facing).normalize();
            let target = s.raider("magpie", point.at + way * (stats.range * 0.4).min(600.0));
            s.step();
            s.combat.ask(TERN, who(0), Ask::Target(Some(target))).unwrap_or_else(|e| panic!("{model}: {e:?}"));
            let mut hit = false;
            for _ in 0..30 * 12 {
                let Some((gap, _)) = s.gap(target) else { break };
                s.combat.systems_mut(target).unwrap().parts.iter_mut().for_each(|p| p.health = 0.0);
                let sys = s.combat.systems_mut(TERN).unwrap();
                sys.guns.iter_mut().enumerate().filter(|(i, _)| *i != gun).for_each(|(_, g)| g.locked = true);
                if point.mount == tl_systems::spec::Mount::Remote && user.is_none() {
                    user = (0..spec.seats.len()).map(who).find(|w| s.combat.ask(TERN, *w, Ask::Order(Order::Turret(Some(gun)))).is_ok());
                }
                let sys = s.combat.systems(TERN).unwrap().0;
                if let Some(p) = (0..spec.seats.len()).map(who).find(|p| tl_systems::guns::may_use(sys, &spec, *p, gun).is_ok()) {
                    let aim = s.ship.pose.rot.inverse() * gap - tl_systems::guns::eye(sys, &spec, p);
                    let trigger = if stats.kind == Damage::Stunner { 2 } else { 1 };
                    s.combat.control(TERN, p, &PilotInput { aim, trigger, ..Default::default() });
                }
                s.told.clear();
                s.step();
                hit |= s.told.iter().any(|(_, t)| matches!(t, Tell::Hit { ship, .. } if *ship == target));
                if hit {
                    break;
                }
            }
            if !hit {
                let sys = s.combat.systems(TERN).unwrap().0;
                let hands = sys.people.iter().filter(|p| tl_systems::guns::may_use(sys, &spec, p.id, gun).is_ok()).count();
                bad.push(format!("{model} {} {:?} {:?}: {hands} at it, {} rounds", point.name, point.mount, stats.kind, sys.guns[gun].rounds));
            }
        }
    }
    assert!(bad.is_empty(), "{}", bad.join("\n"));
}

#[test]
fn torpedoes_are_fired_from_a_seat_and_loaded_by_hand() {
    // The pilot of the small one fires and somebody walks over to load. The big one has a loader's seat.
    for (model, name) in [("mastiff", "seat_pilot"), ("patience", "seat_loader")] {
        let spec = tl_systems::SystemsSpec::named(model).unwrap();
        let mut s = Sim::new(model, 3);
        let seat = spec.seats.iter().find(|s| s.name == name).unwrap();
        s.people = vec![(BOB, spec.rooms[seat.room].at, Some(name))];
        let target = s.raider("drudge", DVec3::NEG_Z * 2_000.0);
        s.step();
        assert_eq!(s.combat.ask(TERN, BOB, Ask::Torpedo), Err(Refusal::Busy), "{model}: nothing is locked");
        s.combat.ask(TERN, BOB, Ask::Target(Some(target))).unwrap();
        let mut fired = false;
        let mut hit = 0.0f32;
        for _ in 0..30 * 60 {
            let Some(wreck) = s.combat.systems_mut(target) else { break };
            wreck.parts.iter_mut().for_each(|p| p.health = 0.0);
            wreck.decoys = [0; 3];
            fired |= s.combat.ask(TERN, BOB, Ask::Torpedo).is_ok();
            s.step();
            for (_, t) in s.told.drain(..) {
                if let Tell::Hit { ship, damage, .. } = t {
                    assert_eq!(ship, target);
                    hit = hit.max(damage);
                }
            }
            if hit > 0.0 {
                break;
            }
        }
        assert!(fired && hit > 1_000.0, "{model}: fired {fired}, hit {hit}");
        s.sys().tubes.iter_mut().for_each(|t| t.loaded = false);
        let (left, who) = (s.sys().tubes[0].spares, if name == "seat_loader" { BOB } else { ANN });
        if who == BOB {
            s.combat.ask(TERN, BOB, Ask::Order(Order::Start(Job::LoadTube(0)))).unwrap();
        } else {
            assert_eq!(s.combat.ask(TERN, BOB, Ask::Order(Order::Start(Job::LoadTube(0)))), Err(Refusal::Busy), "not from the pilot's seat");
            s.people.push((ANN, spec.rooms[spec.tubes[0].room].at, None));
            s.step();
            s.combat.ask(TERN, ANN, Ask::FixHere).unwrap();
        }
        s.secs(if who == BOB { 12.5 } else { 20.5 });
        assert!(s.sys().tubes[0].loaded && s.sys().tubes[0].spares == left - 1, "{model}");
    }
}

/// Everything in space moves, and none of it may matter to a fight.
#[test]
fn missiles_and_guns_work_just_as_well_at_speed() {
    for speed in [0.0, 9_000.0] {
        let mut s = Sim::new("stoat", 3);
        s.ship.vel.linear = DVec3::new(speed, 0.0, speed);
        let target = s.raider("magpie", DVec3::NEG_Z * 1_200.0);
        s.people = vec![(ANN, DVec3::ZERO, Some("seat_pilot"))];
        s.step();
        s.combat.ask(TERN, ANN, Ask::Target(Some(target))).unwrap();
        let mut hit = false;
        for _ in 0..30 * 20 {
            let Some(wreck) = s.combat.systems_mut(target) else { break };
            wreck.parts.iter_mut().for_each(|p| p.health = 0.0);
            wreck.decoys = [0; 3];
            let _ = s.combat.ask(TERN, ANN, Ask::Missile);
            s.step();
            hit |= s.told.drain(..).any(|(_, t)| matches!(t, Tell::Hit { kind: Damage::Blast, .. }));
        }
        assert!(hit, "at {speed} m/s");
    }
}

#[test]
fn a_raider_who_loses_her_nerve_runs_says_so_and_pays_a_little() {
    let mut s = Sim::new("tern", 4);
    let id = s.raider("scrap", DVec3::NEG_Z * 900.0);
    s.step();
    s.secs(2.0);
    // Shots until she has had enough, as a good gunner would land them.
    let full = s.combat.systems(id).unwrap().0.hull;
    while s.combat.systems(id).unwrap().0.hull > full * 0.25 {
        s.combat.harm(TERN, id, 25.0);
        s.secs(1.0);
    }
    s.secs(150.0);
    assert!(s.gap(id).is_none(), "gone for good");
    let says = s.told.iter().filter(|(to, t)| *to == To::Seers(id) && matches!(t, Tell::Says { .. })).count();
    assert!((2..=4).contains(&says), "{says} things said");
    assert_eq!(s.told.iter().filter(|(_, t)| *t == Tell::Runs { ship: id }).count(), 1);
    assert!(s.told.iter().any(|(to, t)| *to == To::Crew(TERN) && matches!(t, Tell::Away { share: 360, .. })));
    let paid: Vec<_> = s.happened.iter().filter(|h| matches!(h, Happened::Away { bounty: 360, by, .. } if by == &[TERN])).collect();
    assert_eq!(paid.len(), 1, "{:?}", s.happened);
    assert!(!s.happened.iter().any(|h| matches!(h, Happened::Beaten { .. })), "never both");
}

#[test]
fn raiders_spread_out_over_the_ships_there_are() {
    let mut s = Sim::new("tern", 4);
    let friend = EntityId(2);
    assert!(s.combat.add(friend, "Another Tern", "tern", None));
    let mut state = s.ship.clone();
    state.pose.pos += DVec3::X * 300.0;
    s.others.push((friend, state));
    let gang: Vec<_> = (0..4).map(|i| s.raider("wren", DVec3::new(100.0 * i as f64, 0.0, -2_000.0))).collect();
    s.secs(4.0);
    let after = |t: EntityId, s: &Sim| gang.iter().filter(|g| s.combat.target_of(**g) == Some(t)).count();
    assert_eq!((after(TERN, &s), after(friend, &s)), (2, 2));
}

#[test]
fn raiders_are_solid_and_both_ships_are_hurt() {
    let mut s = Sim::new("tern", 3);
    let id = s.raider("scrap", DVec3::NEG_Z * 150.0);
    s.combat.systems_mut(id).unwrap().hull = 1.0; // she can no longer steer out of the way
    s.combat.systems_mut(id).unwrap().parts.iter_mut().for_each(|p| p.health = 0.0);
    s.step();
    let mut hull = s.sys().hull;
    s.ship.vel.linear += DVec3::NEG_Z * 40.0;
    let mut nearest = f64::MAX;
    for _ in 0..30 * 8 {
        s.step();
        nearest = nearest.min(s.gap(id).map_or(f64::MAX, |g| g.0.length()));
    }
    hull -= s.sys().hull;
    assert!(!s.knocks.is_empty() && hull > 0.0, "thrown {:?}, lost {hull}", s.knocks);
    assert!(nearest > 5.0, "{nearest}");
    assert_ne!(s.combat.systems(id).map(|(sys, spec)| sys.status(spec)), Some(Status::Working));
}

/// They fly close, and used to go through each other.
#[test]
fn raiders_do_not_fly_into_whoever_they_fight_or_each_other() {
    let mut knocks = 0;
    for (seed, gang) in [&["scrap", "digger"][..], &["wren", "stoat"], &["drudge", "magpie", "stoat"]].into_iter().enumerate() {
        let mut s = Sim::new("tern", seed as u64);
        let ids: Vec<_> = gang.iter().enumerate().map(|(n, k)| s.raider(k, DVec3::new(200.0 * n as f64, 100.0, -3000.0))).collect();
        for _ in 0..60 {
            s.secs(1.0);
            s.combat.systems_mut(TERN).unwrap().hull = s.combat.systems(TERN).unwrap().1.hull; // the fight goes on
        }
        println!("{gang:?}: thrown {:?}, their hulls {:?}", s.knocks, ids.iter().map(|id| s.combat.systems(*id).map(|(s, spec)| s.hull / spec.hull)).collect::<Vec<_>>());
        knocks += s.knocks.len();
        assert!(ids.iter().all(|id| s.combat.systems(*id).is_some_and(|(s, spec)| s.hull > spec.hull * 0.9)), "{gang:?}");
    }
    assert!(knocks <= 1, "{knocks}");
}

/// A hand that wanders 0.03 radians hit nothing and always lost, until the guns leaned to the mark.
#[test]
fn a_beginner_who_marks_the_raider_hits_it() {
    let hits = |marked: bool| {
        let mut s = Sim::new("tern", 3);
        let id = s.raider("scrap", DVec3::NEG_Z * 500.0);
        s.step();
        if marked {
            s.combat.ask(TERN, ANN, Ask::Target(Some(id))).unwrap();
        }
        for _ in 0..30 * 10 {
            let Some((gap, drift)) = s.gap(id) else { break };
            let lead = s.ship.pose.rot.inverse() * (gap + drift * gap.length() / 1100.0);
            let aim = lead.normalize() + DVec3::X * 0.025;
            s.combat.control(TERN, ANN, &PilotInput { aim, trigger: 1, ..Default::default() });
            s.step();
        }
        s.told.iter().filter(|(_, t)| matches!(t, Tell::Hit { ship, .. } if *ship == id)).count()
    };
    let (helped, alone) = (hits(true), hits(false));
    assert!(helped > alone * 2 + 1, "{helped} {alone}");
}

/// Only gunners and scanners could, so an engineer in a turret had nothing to aim by.
#[test]
fn an_engineer_marks_a_ship_once_they_have_a_turret() {
    let (model, turret) = ("magpie", 1);
    let spec = tl_systems::SystemsSpec::named(model).unwrap();
    let seat = spec.seats.iter().find(|s| s.role == tl_systems::Role::Engineer).unwrap();
    let mut s = Sim::new(model, 3);
    s.people = vec![(BOB, spec.rooms[seat.room].at, Some(&*seat.name.clone().leak()))];
    let id = s.raider("scrap", DVec3::NEG_Z * 900.0);
    s.step();
    s.combat.ask(TERN, BOB, Ask::Target(Some(id))).unwrap_err();
    s.combat.ask(TERN, BOB, Ask::Order(Order::Turret(Some(turret)))).unwrap();
    s.combat.ask(TERN, BOB, Ask::Target(Some(id))).unwrap();
}

#[test]
fn the_gangs_grow_with_a_ship_that_wins_and_shrink_with_one_that_loses() {
    let size = |form: i32| {
        let mut total = 0.0;
        for seed in 0..12 {
            let mut s = Sim::new("tern", seed);
            s.people.push((BOB, DVec3::new(0.0, 2.0, -17.0), Some("seat_copilot")));
            s.step();
            for _ in 0..form.abs() {
                if form > 0 {
                    let id = s.raider("scrap", DVec3::NEG_Z * 500.0);
                    s.combat.harm(TERN, id, 1.0e6);
                } else {
                    s.combat.harm(EntityId(77), TERN, 1.0);
                    s.sys().hull = 0.0;
                    s.step();
                    s.combat.renew(TERN);
                }
                s.step();
            }
            let lair = RaiderData::builtin().lairs[0].clone();
            s.ship.pose = Pose { frame: FrameId::Body(lair.body), pos: lair.at + DVec3::X * 9_000.0, rot: DQuat::IDENTITY };
            s.secs(3.0);
            total += s.combat.npcs().map(|n| s.combat.systems(n.0).unwrap().1.hull).sum::<f64>();
        }
        total
    };
    // A new ship begins gently, and four wins make it even.
    let (lost, new, even, high) = (size(-1), size(0), size(4), size(10));
    assert!(lost <= new && new < even && even < high, "{lost} {new} {even} {high}");
}

impl Sim {
    fn place(&self, off: DVec3) -> Pose {
        Pose { pos: EMPTY + off, ..self.ship.pose }
    }
    fn gang(&mut self, tag: u64, kinds: &[&str], off: DVec3) -> Vec<(EntityId, String)> {
        let at = self.place(off);
        let next = &mut self.next;
        self.combat.gang(&self.world, tag, kinds, &at, 200.0, &mut || { *next += 1; EntityId(*next) })
    }
    fn convoy(&mut self, tag: u64, model: &str, from: DVec3, to: DVec3, friendly: bool) -> Option<EntityId> {
        let (from, to) = (self.place(from), self.place(to));
        let next = &mut self.next;
        self.combat.convoy(&self.world, tag, model, "Patient Margin", &from, &to, 80.0, friendly, &mut || { *next += 1; EntityId(*next) })
    }
}

#[test]
fn a_gang_for_a_job_waits_and_its_news_carries_the_tag() {
    let mut s = Sim::new("tern", 4);
    s.step();
    // Further than any raider would wait for nobody.
    let gang = s.gang(7, &["scrap", "wren"], DVec3::X * 60_000.0);
    assert_eq!(gang.len(), 2);
    assert_eq!(s.gang(7, &["scrap", "wren"], DVec3::X * 60_000.0), gang, "asking twice is asking once");
    s.secs(90.0);
    assert!(s.combat.running(7) && s.happened.is_empty());
    s.ship.pose.pos = EMPTY + DVec3::X * 57_000.0;
    s.secs(3.0);
    for (id, _) in &gang {
        s.combat.harm(TERN, *id, 1.0e6);
    }
    s.secs(1.0);
    let beaten = s.happened.iter().filter(|h| matches!(h, Happened::Beaten { tag: Some(7), by, .. } if by == &[TERN])).count();
    assert_eq!((beaten, s.combat.running(7)), (2, false));
    // One left alone goes home, and says so without pay.
    let one = s.gang(8, &["scrap"], DVec3::X * 60_000.0);
    s.secs(3.0);
    s.ship.pose.pos = EMPTY;
    s.secs(60.0);
    assert!(s.happened.iter().any(|h| matches!(h, Happened::Away { ship, bounty: 0, tag: Some(8), .. } if *ship == one[0].0)), "{:?}", s.happened);
    s.gang(9, &["scrap"], DVec3::X * 60_000.0);
    s.combat.stop(9);
    assert!(!s.combat.running(9));
}

#[test]
fn a_gang_has_different_names_and_its_mark_goes_to_one_who_still_fights() {
    for seed in 0..6 {
        let mut s = Sim::new("tern", seed);
        s.step();
        let gang = s.gang(7, &["wren", "wren", "wren"], DVec3::X * 60_000.0);
        let names: std::collections::BTreeSet<_> = gang.iter().map(|g| &g.1).collect();
        assert_eq!(names.len(), 3, "{gang:?}");
        for (id, name) in &gang {
            let (marked, at) = s.combat.gang_pose(7).unwrap();
            assert_eq!((&marked, at.pos), (name, s.combat.npc(*id).unwrap().1.pose.pos));
            s.combat.harm(TERN, *id, 1.0e6);
        }
        s.secs(15.0);
        assert!(s.combat.gang_pose(7).is_none());
    }
}

#[test]
fn every_freighter_gets_where_she_is_going() {
    for model in ["drudge", "slow_lorry", "conger", "meridian", "stray"] {
        let mut s = Sim::new("tern", 4);
        s.step();
        let ship = s.convoy(1, model, DVec3::X * 3_000.0, DVec3::new(9_000.0, 500.0, 2_000.0), false).unwrap();
        assert_eq!(s.convoy(1, model, DVec3::ZERO, DVec3::ZERO, false), Some(ship));
        for _ in 0..400 {
            s.secs(1.0);
            if !s.happened.is_empty() {
                break;
            }
        }
        assert_eq!(s.happened, [Happened::Arrived { ship, tag: Some(1) }], "{model}");
        s.secs(60.0);
        let (_, p, v) = s.combat.convoy_pose(1).unwrap();
        assert!(p.pos.distance(EMPTY + DVec3::new(9_000.0, 500.0, 2_000.0)) < 600.0 && v.linear.length() < 5.0, "{model} stays: {} at {}", p.pos - EMPTY, v.linear);
        assert_eq!(s.happened.len(), 1);
    }
}

#[test]
fn raiders_go_for_a_freighter_and_she_mends_what_they_do() {
    let mut s = Sim::new("tern", 4);
    s.people.clear();
    s.step();
    s.ship.pose.pos += DVec3::X * 12_500.0;
    let ship = s.convoy(1, "drudge", DVec3::ZERO, DVec3::Z * 50_000.0, true).unwrap();
    let gang = s.gang(1, &["stoat", "magpie"], DVec3::NEG_Z * 2_000.0);
    s.secs(4.0);
    assert!(gang.iter().any(|(id, _)| s.combat.target_of(*id) == Some(ship)));
    assert!(s.combat.target_of(ship).is_some_and(|t| gang.iter().any(|g| g.0 == t)), "she shoots back");
    for _ in 0..600 {
        s.secs(1.0);
        if s.happened.iter().any(|h| matches!(h, Happened::Stopped { .. })) {
            break;
        }
    }
    assert!(s.happened.iter().any(|h| matches!(h, Happened::Stopped { tag: Some(1), by, .. } if gang.iter().any(|g| g.0 == by[0]))), "{:?}", s.happened);
    assert!(!s.happened.iter().any(|h| matches!(h, Happened::ConvoyLost { .. })), "they stop at dead in space");
    for (id, _) in gang {
        s.combat.harm(TERN, id, 1.0e6);
    }
    s.secs(240.0);
    let (sys, spec) = s.combat.systems(ship).unwrap();
    assert_eq!(sys.status(spec), Status::Working, "her crew brace the hull and go on");
}

#[test]
fn a_freighter_stopped_by_a_player_stays_stopped() {
    let mut s = Sim::new("tern", 4);
    s.step();
    let ship = s.convoy(1, "drudge", DVec3::X * 600.0, DVec3::X * 50_000.0, false).unwrap();
    s.secs(2.0);
    assert_eq!(s.combat.target_of(ship), None, "she minds her own business");
    s.combat.harm(TERN, ship, 60.0);
    s.secs(2.0);
    assert_eq!(s.combat.target_of(ship), Some(TERN), "until somebody shoots");
    while s.combat.systems(ship).unwrap().0.hull > 0.0 {
        s.combat.harm(TERN, ship, 60.0);
        s.step();
    }
    s.secs(180.0);
    let stopped = s.happened.iter().filter(|h| matches!(h, Happened::Stopped { tag: Some(1), by, .. } if by == &[TERN])).count();
    assert_eq!(stopped, 1);
    let (sys, spec) = s.combat.systems(ship).unwrap();
    assert_eq!((sys.status(spec), s.combat.target_of(ship)), (Status::Disabled, None), "nobody mends and nobody shoots");
    s.combat.harm(TERN, ship, 1.0e6);
    s.step();
    assert!(s.happened.iter().any(|h| matches!(h, Happened::ConvoyLost { tag: Some(1), .. })));
    s.step();
    assert!(!s.combat.running(1));

    let friend = s.convoy(2, "drudge", DVec3::X * 600.0, DVec3::X * 50_000.0, true).unwrap();
    s.combat.harm(TERN, friend, 60.0);
    s.secs(3.0);
    assert_ne!(s.combat.target_of(friend), Some(TERN), "a friendly one forgives an accident");
}

/// Every order there is, from everybody aboard every ship, sensible or not, in the middle of a fight.
#[test]
fn nothing_anybody_asks_for_breaks_a_fight() {
    let mut models: Vec<_> = flights().into_keys().collect();
    models.sort();
    for (n, model) in models.iter().enumerate() {
        let spec = tl_systems::SystemsSpec::named(model).unwrap();
        let mut s = Sim::new(model, n as u64);
        let mut dice = 0x9e37_79b9_7f4a_7c15u64 ^ (n as u64 + 1);
        let mut roll = |most: usize| {
            dice ^= dice << 13;
            dice ^= dice >> 7;
            dice ^= dice << 17;
            (dice % most as u64) as usize
        };
        let who = |i: usize| EntityId(500 + i as u64);
        let names: Vec<&'static str> = spec.seats.iter().map(|x| &*x.name.clone().leak()).collect();
        s.people = names.iter().enumerate().map(|(i, name)| (who(i), spec.rooms[spec.seats[i].room].at, Some(*name))).collect();
        s.raider("stoat", DVec3::NEG_Z * 1_500.0);
        s.convoy(1, "drudge", DVec3::X * 900.0, DVec3::X * 20_000.0, n % 2 == 0);
        for t in 0..30 * 40 {
            let i = roll(names.len() + 1); // one of them is not aboard
            let big = [0, 1, 2, 3, 7, 99, usize::MAX][roll(7)];
            let kind = PartKind::ALL[roll(PartKind::ALL.len())];
            let ask = match roll(18) {
                0 => Ask::Order(Order::Sit(big)),
                1 => Ask::Order(Order::Stand),
                2 | 3 => Ask::Order(Order::Turret(Some(big))),
                4 => Ask::Order(Order::Turret(None)),
                5 => Ask::Order(Order::Start(Job::LoadTube(big))),
                6 => Ask::Order(Order::Start(Job::SwapFuse(kind))),
                7 => Ask::Order(Order::Start(Job::PatchPart(kind))),
                8 => Ask::Order(Order::Start([Job::Extinguish, Job::SealBreach, Job::BraceHull, Job::RaiseShields, Job::StopReactor][roll(5)])),
                9 => Ask::Order(Order::Stop),
                10 => Ask::Order(Order::Preset([Preset::Fight, Preset::Run, Preset::Work, Preset::Hide][roll(4)])),
                11 => Ask::Target(Some([TERN, EntityId(101), EntityId(u64::MAX)][roll(3)])),
                12 => Ask::Target(s.combat.npcs().map(|n| n.0).nth(roll(2))),
                13 => Ask::Missile,
                14 => Ask::Torpedo,
                15 => Ask::Decoy([Decoy::Flare, Decoy::Chaff, Decoy::Blinder][roll(3)]),
                16 => Ask::Tow,
                _ => Ask::FixHere,
            };
            let _ = s.combat.ask(TERN, who(i), ask);
            let odd = [1.0, 0.0, -1.0, f64::NAN, f64::INFINITY, 1.0e300][roll(6)];
            let aim = DVec3::new([0.1, odd][roll(2)], -0.2, [-1.0, odd][roll(2)]);
            s.combat.control(TERN, who(i), &PilotInput { aim, trigger: roll(256) as u8, seen: roll(256) as u8, ..Default::default() });
            if t % 90 == 0 {
                let seat = roll(names.len());
                s.people[seat].2 = [None, Some(names[roll(names.len())])][roll(2)];
            }
            if t % 200 == 0 {
                s.combat.harm(EntityId(101), TERN, 150.0);
            }
            s.step();
            for (_, t) in s.told.drain(..) {
                assert!(decode::<Tell>(&encode(&t)).is_some(), "{model}: {t:?}");
            }
        }
        let (sys, spec) = s.combat.systems(TERN).unwrap();
        assert!(sys.hull.is_finite() && sys.hull <= spec.hull && sys.guns.iter().all(|g| g.aim.is_finite() && g.heat.is_finite()), "{model}");
        assert!(s.ship.pose.pos.is_finite());
        for (a, p) in sys.people.iter().enumerate() {
            assert!(sys.people.iter().skip(a + 1).all(|q| q.id != p.id && (q.turret().is_none() || q.turret() != p.turret())), "{model}: two at one turret");
        }
    }
}

#[derive(serde::Deserialize)]
struct Fight {
    gang: Option<Raiders>,
    freighter: Option<Freighter>,
}
#[derive(serde::Deserialize)]
struct Raiders {
    kinds: Vec<String>,
    at: DVec3,
    spread: f64,
}
#[derive(serde::Deserialize)]
struct Freighter {
    name: String,
    model: String,
    from: DVec3,
    to: DVec3,
    speed: f64,
    friendly: bool,
}

fn job_fights() -> std::collections::BTreeMap<String, Fight> {
    ron::Options::default().with_default_extension(ron::extensions::Extensions::IMPLICIT_SOME).from_str(include_str!("../../../data/jobs/fights.ron")).unwrap()
}

struct Outcome {
    won: bool,
    secs: f64,
    hull: f64,
    why: &'static str,
}

/// One job's fight in a Tern, from the place the job starts it to the last raider beaten and the
/// freighter safe, or stopped if she is the prey. The pilot takes the raiders one at a time,
/// nearest first, and does not dodge. She comes in to `near` metres, and with `gunner` somebody works the turret.
fn job_fight(f: &Fight, seed: u64, gunner: bool, near: f64) -> Outcome {
    let mut s = Sim::new("tern", seed);
    if gunner {
        s.people.push((BOB, DVec3::new(0.0, 2.0, -17.0), Some("seat_copilot")));
    }
    // She meets a convoy beside its start, and a gang on its own from five kilometres.
    let start = f.freighter.as_ref().map_or_else(|| f.gang.as_ref().unwrap().at + DVec3::Z * 5000.0, |t| t.from + DVec3::X * 500.0);
    if let Some(t) = &f.freighter {
        let (from, to) = (s.place(t.from - start), s.place(t.to - start));
        let next = &mut s.next;
        s.combat.convoy(&s.world, 7, &t.model, &t.name, &from, &to, t.speed, t.friendly, &mut || { *next += 1; EntityId(*next) }).unwrap();
    }
    if let Some(g) = &f.gang {
        let at = s.place(g.at - start);
        let next = &mut s.next;
        let kinds: Vec<&str> = g.kinds.iter().map(String::as_str).collect();
        assert_eq!(s.combat.gang(&s.world, 7, &kinds, &at, g.spread, &mut || { *next += 1; EntityId(*next) }).len(), kinds.len());
    }
    s.step();
    let her = s.combat.convoy_pose(7).map(|c| c.0);
    let friendly = f.freighter.as_ref().is_some_and(|t| t.friendly);
    s.combat.ask(TERN, ANN, Ask::Order(Order::Preset(Preset::Fight))).unwrap();
    let limit = 420.0;
    let mut after = None;
    let kinds = f.gang.as_ref().map_or(0, |g| g.kinds.len());
    for i in 0..(limit / TICK_DT) as u64 {
        let secs = i as f64 * TICK_DT;
        let (mine, spec) = s.combat.systems(TERN).unwrap();
        let hull = mine.hull / spec.hull;
        let over = |won, why| Outcome { won, secs, hull, why };
        if mine.status(spec) != Status::Working {
            return over(false, "beaten");
        }
        let works = |id: EntityId| s.combat.systems(id).is_some_and(|(s, spec)| s.status(spec) == Status::Working);
        if friendly && her.is_some_and(|h| !works(h) && s.combat.systems(h).is_none_or(|(s, _)| s.structure <= 0.0)) {
            return over(false, "freighter lost");
        }
        // A raider who ran is done with, unless the job is to stop her.
        let gone = s.happened.iter().filter(|h| matches!(h, Happened::Beaten { .. }) || f.freighter.is_some() && matches!(h, Happened::Away { .. }) || kinds > 1 && matches!(h, Happened::Away { .. })).count();
        if kinds > 0 && gone >= kinds {
            return over(true, "");
        }
        let foe = s.combat.npcs().map(|n| n.0).filter(|id| works(*id) && !(friendly && Some(*id) == her)).min_by_key(|id| if Some(*id) == after { 0 } else { s.gap(*id).unwrap().0.length() as u64 });
        if foe.is_some() && foe != after {
            let _ = s.combat.ask(TERN, ANN, Ask::Target(foe));
        }
        after = foe; // one at a time
        let Some(id) = foe else {
            if kinds == 0 {
                return over(true, "");
            }
            s.step();
            continue;
        };
        let (gap, drift) = s.gap(id).unwrap();
        let turn = s.ship.pose.rot.inverse();
        let nose = (turn * (gap + drift * gap.length() / 1100.0)).normalize();
        let (axis, angle) = DQuat::from_rotation_arc(DVec3::NEG_Z, nose).to_axis_angle();
        s.levers.rotate = (axis * angle * 3.0 / s.spec.limits.turn_rate).clamp(DVec3::NEG_ONE, DVec3::ONE);
        // Closes on whoever is far off, and slows down in good time.
        let closing = -drift.dot(gap.normalize());
        let want = ((gap.length() - near) * 0.12).clamp(-40.0, 250.0);
        s.levers.throttle = f64::from(closing < want && angle < 0.3);
        s.levers.translate = DVec3::Z * f64::from(closing > want + 5.0);
        let hands = PilotInput { aim: nose, trigger: u8::from(gap.length() < 2500.0), ..s.levers };
        s.combat.control(TERN, ANN, &hands);
        s.combat.control(TERN, BOB, &hands);
        s.step();
    }
    let (mine, spec) = s.combat.systems(TERN).unwrap();
    Outcome { won: false, secs: limit, hull: mine.hull / spec.hull, why: "out of time" }
}

/// Nobody is offered a job that their first ship cannot win. Those that tell the player to bring a gunner
/// get one. She works from 400 metres, but keeps well off the Stoat, which is quicker than her nose.
#[test]
fn a_careful_player_wins_the_fight_of_every_job() {
    let fights = job_fights();
    let with_gunner = ["bounty_a_deserter_in_a_stoat", "escort_the_medicine_ship", "soldier_the_long_watch"];
    std::thread::scope(|scope| {
        let all: Vec<_> = fights
            .iter()
            .map(|(def, f)| {
                let gunner = with_gunner.contains(&def.as_str());
                let near = if def == "bounty_a_deserter_in_a_stoat" { 1800.0 } else { 400.0 };
                (def, scope.spawn(move || (0..4).filter(|seed| job_fight(f, *seed, gunner, near).won).count()))
            })
            .collect();
        for (def, won) in all {
            let won = won.join().unwrap();
            println!("{def}: {won} of 4");
            assert!(won >= 3, "{def}: won only {won} of 4");
        }
    });
}

/// How a Tern does in the fight of each job, alone and with a gunner. For setting data/jobs/fights.ron:
/// cargo test --release -p tl-combat --test fights -- --ignored --nocapture job_balance
#[test]
#[ignore = "prints a table"]
fn job_balance() {
    let fights = job_fights();
    // `TRY="job:kind+kind@spread job:model"` plays other raiders instead, `NEAR=1000` keeps farther off.
    let other = std::env::var("TRY").unwrap_or_default();
    let mut all: Vec<(String, Fight)> = if other.is_empty() { fights.into_iter().collect() } else { Vec::new() };
    for t in other.split_whitespace() {
        let (def, kinds) = t.split_once(':').unwrap();
        let mut f: std::collections::BTreeMap<String, Fight> = job_fights();
        let mut f = f.remove(def).unwrap();
        match &mut f.gang {
            Some(g) => {
                let (kinds, spread) = kinds.split_once('@').unwrap_or((kinds, ""));
                g.spread = spread.parse().unwrap_or(g.spread);
                g.kinds = kinds.split('+').map(String::from).collect();
            }
            None => f.freighter.as_mut().unwrap().model = kinds.into(),
        }
        all.push((t.into(), f));
    }
    let near = std::env::var("NEAR").map_or(400.0, |n| n.parse().unwrap());
    for (def, f) in &all {
        for gunner in [false, true] {
            let runs: Vec<Outcome> = std::thread::scope(|scope| {
                let jobs: Vec<_> = (0..12).map(|seed| scope.spawn(move || job_fight(f, seed, gunner, near))).collect();
                jobs.into_iter().map(|j| j.join().unwrap()).collect()
            });
            let won: Vec<_> = runs.iter().filter(|r| r.won).collect();
            let n = won.len().max(1) as f64;
            let why: Vec<_> = runs.iter().filter(|r| !r.won).map(|r| format!("{} {:.0}s", r.why, r.secs)).collect();
            println!("{def:46} {}: won {:2}/12 in {:3.0} s, hull left {:3.0}% {}", if gunner { "gunner" } else { "alone " }, won.len(), won.iter().map(|r| r.secs).sum::<f64>() / n, won.iter().map(|r| r.hull).sum::<f64>() / n * 100.0, why.join(", "));
        }
    }
}

#[test]
fn nobody_ambushes_a_ship_that_is_spared() {
    for spared in [true, false] {
        let mut s = Sim::new("tern", 5);
        s.combat.spare(spared.then_some(TERN));
        s.step();
        let mut came = false;
        for _ in 0..3600 {
            s.secs(1.0);
            came |= s.combat.npcs().next().is_some();
            if came {
                break;
            }
        }
        assert_eq!(came, !spared);
    }
}

/// The same while her Wick warms up, which draws raiders to everybody else.
#[test]
fn a_warming_wick_draws_nobody_to_a_ship_that_is_spared() {
    for spared in [true, false] {
        let mut came = false;
        for seed in 0..40 {
            let mut s = Sim::new("tern", seed);
            s.combat.spare(spared.then_some(TERN));
            s.step();
            s.combat.set_warming(&[TERN], true);
            s.secs(70.0);
            came |= s.combat.npcs().next().is_some();
        }
        assert_eq!(came, !spared);
    }
}

#[test]
fn a_beaten_raider_stays_down_long_enough_to_be_boarded() {
    for kind in ["scrap", "digger", "wren", "stoat", "magpie", "drudge"] {
        let mut least = f64::INFINITY;
        for seed in 0..6 {
            let mut s = Sim::new("tern", seed);
            let id = s.raider(kind, DVec3::new(0.0, 60.0, -300.0));
            s.step();
            while s.combat.systems(id).is_some_and(|(sys, spec)| sys.status(spec) == Status::Working) {
                s.combat.harm(TERN, id, 20.0);
            }
            let mut down = 0.0;
            while down < 600.0 && s.combat.may_board(id).is_ok() {
                s.secs(1.0);
                down += 1.0;
            }
            if s.combat.systems(id).is_some_and(|(sys, spec)| sys.status(spec) == Status::Working) {
                least = least.min(down); // she did not blow up
            }
        }
        println!("{kind}: up again after {least} s at the soonest");
        assert!(least > 150.0, "{kind}: {least}");
    }
}

#[test]
fn sys_009_a_lost_plate_shows_until_a_dock_puts_one_on() {
    let mut s = Sim::new("tern", 7);
    s.secs(1.1);
    s.told.clear();
    s.sys().plates[3] = 0.0;
    s.secs(1.1);
    let bare = |s: &Sim| s.told.iter().rev().find_map(|(_, t)| match t { Tell::Look { ship, look } if *ship == TERN => Some(look.bare), _ => None });
    assert_eq!(bare(&s), Some(0b1000));
    s.docked = true;
    s.step();
    let Ok(Some(bill)) = s.combat.ask(TERN, ANN, Ask::Repair) else { panic!("no bill") };
    s.combat.paid(bill);
    s.secs(120.0);
    assert_eq!(bare(&s), Some(0));
}

/// Stephen, 2 January 2027: raiders at a jump "should be 1 in 100". Ordinary ambushes may not add to it.
#[test]
fn raiders_come_to_one_warming_wick_in_a_hundred() {
    let trips = |by_chance: bool, asked: bool, n: u64| {
        (0..n).filter(|seed| {
            let mut s = Sim::new("tern", *seed);
            s.tick = Tick(900);
            // Raiders think once a second, so only those ticks matter. An ambush needs two minutes of waiting.
            let second = |s: &mut Sim| { s.tick.0 += 29; s.step(); };
            (0..119).for_each(|_| second(&mut s));
            if asked {
                s.combat.expect_raiders(TERN);
            }
            for _ in 0..60 {
                s.combat.set_warming(&[TERN], by_chance);
                second(&mut s);
            }
            s.next > 100
        }).count()
    };
    let came = trips(true, false, 2000);
    assert!((8..=36).contains(&came), "{came} of 2000");
    assert_eq!(trips(false, false, 300), 0, "never, unless asked for");
    assert_eq!(trips(false, true, 5), 5);
}
