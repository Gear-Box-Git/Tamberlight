//! Civil ships at the ports: their lanes, a day of them, and how they get on with players.

use glam::{DQuat, DVec3};
use std::{collections::{BTreeMap, HashMap, HashSet}, path::{Path, PathBuf}, sync::Once, time::{Duration, Instant}};
use tl_core::{msg::*, ship::PilotInput, story::LocalNews, AccountId, EntityId, FrameId, Pose, Tick, TxId, Velocity, TICK_DT};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_residents::{residents::Where, Library, Population, Setting};
use tl_server::{game::{Game, Start}, preview::Preview, stations::Station, traffic::{Around, Lane, Phase, Traffic, BURN, MOST, REACH, TURN}};
use tl_sim::{berths, cabin::ship_spec, pads, scene, ship_in_way};
use tl_world::{body, World};

const ANN: AccountId = AccountId(1000);
const NOW: u64 = 1_800_000_000;
const DAY: u64 = 9_000 * 30;

fn data() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")
}

/// The lesser ports are outposts.
fn open_all() {
    static OPEN: Once = Once::new();
    OPEN.call_once(|| tl_world::set_outposts(true));
}

/// Every port that civil ships come to.
fn ports() -> Vec<u16> {
    open_all();
    let lesser = ["harrow_refinery", "lantern_drum_two", "ostrell_bastion", "odd_lot", "reefwright_shell", "stackhouse", "burrow"];
    let id = |n: &str| match scene().iter().find(|b| b.name == n).unwrap().pose.frame {
        FrameId::Body(id) => id,
        f => panic!("{n} stands in {f:?}"),
    };
    [body::CORRIN, body::VANTRY].into_iter().chain(lesser.into_iter().map(id)).collect()
}

fn least(a: &Lane, b: &Lane) -> f64 {
    let along = |l: &Lane| (0..600).map(|i| l.at(f64::from(i) * 10.0).0).collect::<Vec<_>>();
    let (a, b) = (along(a), along(b));
    a.iter().flat_map(|p| b.iter().map(move |q| p.distance(*q))).fold(f64::INFINITY, f64::min)
}

#[test]
fn every_lane_is_clear_of_buildings_pads_and_the_other_lanes() {
    open_all();
    let world = World::current();
    let began = Instant::now();
    let t = Traffic::new(&world, &[]);
    println!("lanes worked out in {:?}", began.elapsed());
    assert_eq!(t.ports.iter().map(|p| p.body).collect::<Vec<_>>(), ports());
    for port in &t.ports {
        println!("port {}: {} berths, {:?}", port.body, port.berths.len(), port.models());
        port.unused.iter().for_each(|w| println!("  not used: {w}"));
        assert!(port.berths.len() >= 3, "port {} has only {} berths with a clear way in and out: {:?}", port.body, port.berths.len(), port.unused);
        for (i, b) in port.berths.iter().enumerate() {
            println!("  pad {:?} at {:.0}, up {:.0} m, in {:.2}, out {:.2}", b.pad, b.stand.pos, b.arrive.high, b.arrive.at(3e4).1, b.leave.at(3e4).1);
            assert_eq!(port.in_way(&world, b), None, "the way to berth {i} of port {} goes through something", port.body);
            for other in &port.berths[..i] {
                for (x, y) in [(&b.arrive, &other.arrive), (&b.arrive, &other.leave), (&b.leave, &other.arrive), (&b.leave, &other.leave)] {
                    let far = |a: &Lane, b: &Lane| (40..1_200).map(|i| { let (p, (q, way)) = (a.at(f64::from(i) * 100.0).0, b.at(3_500.0)); let off = p - q; (off - way * off.dot(way).max(0.0)).length() }).fold(f64::INFINITY, f64::min);
                    assert!(far(x, y) > 2.0 * REACH, "two lanes of port {} cross far out, {:.0} m apart", port.body, far(x, y));
                    assert!(least(x, y) > 2.0 * REACH, "two lanes of port {} are {:.0} m apart", port.body, least(x, y));
                }
            }
            // Players fly straight out from hangars, and up from pads.
            for (k, pad) in (0u16..).zip(berths(port.body)) {
                let way = if b.pad.is_some() { pad.up() } else { pad.forward() };
                for s in (0..150).map(|s| f64::from(s) * 20.0).filter(|_| b.pad != Some(k)) {
                    for lane in [&b.arrive, &b.leave] {
                        let off = lane.at(s).0 - pad.pos;
                        let off = off - way * off.dot(way).clamp(0.0, 3_000.0);
                        assert!(off.length() > 2.0 * REACH - 5.0, "berth {i} of port {} crosses the way from pad {k}, {:.0} m off", port.body, off.length());
                    }
                }
            }
        }
    }
}

/// The ports without the rest of the game, which makes a whole day quick.
struct Alone {
    world: World,
    setting: Setting,
    people: Population,
    stations: Vec<Station>,
    traffic: Traffic,
    tick: Tick,
    next: u64,
    spent: Duration,
}

impl Alone {
    fn new(tick: u64) -> Self {
        open_all();
        let world = World::current();
        let setting = Library::load(&data()).unwrap().setting;
        let people = Population::new(&setting, 7);
        Self { stations: Station::all(&world), traffic: Traffic::new(&world, &[]), world, setting, people, tick: Tick(tick), next: 1, spent: Duration::ZERO }
    }
    /// With somebody looking on from `eyes`, and these ships about.
    fn step(&mut self, eyes: &[Pose], ships: &[(Pose, Velocity, f64)], small: &[Pose]) {
        self.tick.0 += 1;
        let a = Around { world: &self.world, tick: self.tick, now: NOW, setting: &self.setting, people: &self.people, eyes: eyes.to_vec(), ships: ships.to_vec(), small: small.to_vec() };
        let next = &mut self.next;
        let began = Instant::now();
        self.traffic.step(&a, &mut self.stations, &mut || {
            *next += 1;
            EntityId(*next)
        });
        self.spent += began.elapsed();
    }
}

/// Three ports at a time.
fn at_every_port(look: impl Fn(u16) + Sync) {
    for some in ports().chunks(3) {
        std::thread::scope(|s| some.iter().for_each(|p| drop(s.spawn(|| look(*p)))));
    }
}

fn beside(port: u16) -> Pose {
    Pose { frame: FrameId::Body(port), pos: DVec3::new(-60.0, 30.0, 200.0), rot: DQuat::IDENTITY }
}

/// Whether the ship touches a building, by its own outline.
fn in_a_wall(world: &World, pose: &Pose, spec: &ShipSpec, tick: Tick) -> Option<&'static str> {
    scene().iter().find(|b| {
        let Some((p, _)) = world.change_frame(pose, &Velocity::default(), b.pose.frame, tick) else { return false };
        let at = b.pose.rot.inverse() * (p.pos - b.pose.pos);
        at.length() < 900.0 && b.place.colliders.iter().filter(|c| c.at.distance(at) < c.half.length() + REACH).any(|c| ship_in_way(world, b, c, pose, spec, tick))
    }).map(|b| b.name)
}

#[test]
fn ships_come_and_go_all_day_smoothly_and_clear_of_everything() {
    at_every_port(|port| {
        let mut g = Alone::new(0);
        let eyes = [beside(port)];
        let mut last: HashMap<EntityId, (Pose, Velocity, f64)> = HashMap::new();
        let (mut stood, mut went, mut most, mut flew) = (HashSet::new(), HashSet::new(), 0, 0);
        let mut hours: BTreeMap<u64, HashSet<EntityId>> = BTreeMap::new();
        let (mut worst_turn, mut worst_push) = (0.0f64, 0.0f64);
        let began = g.spent;
        for n in 0..DAY {
            g.step(&eyes, &[], &[]);
            let all: Vec<_> = g.traffic.ships().collect();
            most = most.max(all.len());
            assert!(all.len() <= MOST);
            for (id, c) in &all {
                let s = c.state();
                assert!(s.pose.pos.is_finite() && s.pose.rot.is_normalized());
                let v = s.vel.linear;
                if let Some((was, old, t)) = last.get(id) {
                    let went = (s.pose.pos - was.pos - (v + old.linear) * 0.5 * TICK_DT).length();
                    assert!(went < 0.05 + v.length() * 1e-3, "{} jumps {went:.2} m, {:.0} m out", c.model, c.out());
                    let push = (v - old.linear).length() / TICK_DT;
                    worst_push = worst_push.max(push);
                    assert!(push < BURN * 1.3, "{} is pushed at {push:.1} m/s2 {:.0} m out at {:.0} m/s", c.model, c.out(), v.length());
                    let turn = was.rot.angle_between(s.pose.rot) / TICK_DT;
                    worst_turn = worst_turn.max(turn);
                    assert!(turn < TURN * 1.3, "{} turns at {turn:.2} rad/s {:.0} m out", c.model, c.out());
                    let _ = t;
                }
                last.insert(*id, (s.pose, s.vel, 0.0));
                hours.entry(n / (DAY / 24)).or_default().insert(*id);
                match c.phase {
                    Phase::Standing => drop(stood.insert(*id)),
                    Phase::Leaving if c.out() > 100.0 => drop(went.insert(*id)),
                    _ => {}
                }
                // Nose first, unless she brakes with her main engines or has just done so.
                let ahead = s.pose.forward().dot(v.normalize_or_zero());
                let look = s.ship.unwrap();
                if v.length() > 30.0 && ahead < -0.2 {
                    flew += 1;
                    assert!(c.phase == Phase::Arriving && (c.burning() || v.length() > 100.0), "{} flies tail first {:.0} m out at {:.0} m/s", c.model, c.out(), v.length());
                }
                if c.burning() && v.length() > 300.0 {
                    assert!(look.throttle > 0.5, "the engines are lit");
                    assert!(ahead.abs() > 0.97, "she burns along her way: {ahead:.2} at {:.0} m", c.out());
                    assert!((ahead < 0.0) == (c.phase == Phase::Arriving));
                }
                if port == body::VANTRY && c.out() < 20.0 && n % 7 == 0 {
                    assert!(look.gear > 0.95, "legs out near the ground: {}", look.gear);
                    assert!(c.phase == Phase::Standing || c.out() < 0.1 || look.lift > 0.2, "held up by something");
                }
                if (n + id.0).is_multiple_of(25) && c.out() < 900.0 {
                    assert_eq!(in_a_wall(&g.world, &s.pose, c.spec(), g.tick), None, "{} {:.0} m out", c.model, c.out());
                }
            }
            for (i, (_, a)) in all.iter().enumerate() {
                for (_, b) in &all[..i] {
                    let far = a.state().pose.pos.distance(b.state().pose.pos);
                    assert!(a.port != b.port || far > a.reach() + b.reach(), "{} and {} are {far:.0} m apart at port {port}, {:?} {:.0} m out at berth {} and {:?} {:.0} m out at berth {}", a.model, b.model, a.phase, a.out(), a.berth, b.phase, b.out(), b.berth);
                }
            }
        }
        let busy: Vec<usize> = (0..24).map(|h| hours.get(&h).map_or(0, HashSet::len)).collect();
        println!("port {port}: {} stood, {} left, {most} at once, tail first {flew} ticks, turn {worst_turn:.2} rad/s, push {worst_push:.1} m/s2, by hour {busy:?}", stood.len(), went.len());
        println!("  {:.1} us a tick here", (g.spent - began).as_secs_f64() * 1e6 / DAY as f64);
        let least = if [body::CORRIN, body::VANTRY].contains(&port) { 40 } else { 25 };
        assert!(stood.len() > least && went.len() > least, "port {port}: {} stood, {} left", stood.len(), went.len());
        assert!(busy.iter().filter(|n| **n > 0).count() == 24, "some at every hour: {busy:?}");
        // Nobody looks on any more.
        for _ in 0..30 {
            g.step(&[], &[], &[]);
        }
        assert_eq!(g.traffic.ships().count(), 0);
        let st = g.stations.iter().find(|s| s.id == port).unwrap();
        assert!((0..st.tower.pads()).all(|p| st.tower.is_free(p)), "every pad is given back");
    });
}

#[test]
fn whoever_flies_is_a_resident_who_is_in_the_air_then() {
    let mut g = Alone::new(DAY / 24);
    let mut seen = HashSet::new();
    for _ in 0..30 * 600 {
        g.step(&[beside(body::VANTRY)], &[], &[]);
        for (id, c) in g.traffic.ships() {
            if seen.insert(id) {
                let r = g.people.get(c.pilot).unwrap();
                let w = g.people.whereabouts(&g.setting, r, tl_residents::clock::minute(g.tick));
                assert!(matches!(w, Where::Flying { ship, .. } if ship == c.model), "{}: {w:?}", c.name);
                assert_eq!(c.name, g.people.name(&g.setting, r));
            }
        }
    }
    assert!(seen.len() > 5);
}

#[test]
fn they_wait_for_players_in_the_way_and_never_touch_them() {
    at_every_port(|port| {
        let mut g = Alone::new(DAY / 10);
        // A Tern that hangs in the middle of each lane in turn, 300 m out.
        let eyes = [beside(port)];
        let lanes: Vec<Lane> = g.traffic.ports.iter().find(|p| p.body == port).unwrap().berths.iter().flat_map(|b| [b.arrive.clone(), b.leave.clone()]).collect();
        let reach = ShipSpec::tern().size.length() / 2.0;
        let still: Vec<(Pose, Velocity, f64)> = lanes.iter().map(|l| (Pose { frame: FrameId::Body(port), pos: l.at(300.0).0, rot: DQuat::IDENTITY }, Velocity::default(), reach)).collect();
        for _ in 0..40 {
            g.step(&eyes, &still, &[]);
        }
        let mut waited = HashSet::new();
        for _ in 0..30 * 700 {
            g.step(&eyes, &still, &[]);
            for (id, c) in g.traffic.ships() {
                for (p, _, r) in &still {
                    let (p, _) = g.world.change_frame(p, &Velocity::default(), c.state().pose.frame, g.tick).unwrap();
                    let far = p.pos.distance(c.state().pose.pos);
                    assert!(far > r + c.reach() || c.out() > 20_000.0, "{} {far:.0} m from a player at port {port}, {:.0} m out", c.model, c.out());
                }
                if c.phase != Phase::Standing && c.state().vel.linear.length() < 0.5 && c.out() > 5.0 {
                    waited.insert(id);
                }
            }
        }
        assert!(!waited.is_empty(), "somebody had to wait at port {port}");
        // Once the way is clear they go on.
        let held: Vec<_> = waited.into_iter().filter(|id| g.traffic.get(*id).is_some()).map(|id| (id, g.traffic.get(id).unwrap().out())).collect();
        for _ in 0..30 * 60 {
            g.step(&eyes, &[], &[]);
        }
        assert!(held.iter().all(|(id, out)| g.traffic.get(*id).is_none_or(|c| (c.out() - out).abs() > 50.0 || c.phase == Phase::Standing)));
    });
}

#[test]
fn they_land_on_nobody_and_take_no_pad_from_a_player() {
    let mut g = Alone::new(DAY / 10);
    let eyes = [beside(body::VANTRY)];
    let vantry = |g: &Alone| g.stations.iter().position(|s| s.id == body::VANTRY).unwrap();
    let (i, all) = (vantry(&g), pads(body::VANTRY));
    // People stand on every pad.
    let crowd: Vec<Pose> = all.iter().map(|p| Pose { pos: p.pos + DVec3::X * 4.0, ..*p }).collect();
    let (mut low, mut turned) = (f64::INFINITY, 0);
    for _ in 0..30 * 900 {
        g.step(&eyes, &[], &crowd);
        for (_, c) in g.traffic.ships() {
            assert_ne!(c.phase, Phase::Standing, "{} came down on somebody", c.model);
            low = low.min(if c.phase == Phase::Arriving { c.out() } else { f64::INFINITY });
            turned += usize::from(c.phase == Phase::Leaving && c.out() < 50.0);
        }
    }
    assert!(low > 10.0 && low < 30.0, "as low as {low:.1} m over them");
    assert!(turned > 0, "they give up in the end and go");
    // One pad is always left, and a player who wants more gets those too, soon.
    for _ in 0..30 * 300 {
        g.step(&eyes, &[], &[]);
        assert!((0..all.len() as u16).any(|p| g.stations[i].tower.is_free(p)));
    }
    let items: Vec<_> = (1..=all.len() as u128).map(tl_core::ItemId).collect();
    for it in &items {
        g.stations[i].tower.hail(*it, NOW);
    }
    let mut took = None;
    for n in 0..30 * 300 {
        g.step(&eyes, &[], &[]);
        if n % 30 == 0 {
            g.stations[i].tower.update(NOW);
            if items.iter().all(|it| g.stations[i].tower.pad(*it).is_some()) {
                took = Some(n / 30);
                break;
            }
        }
    }
    println!("four players had all four pads after {took:?} s");
    assert!(took.is_some_and(|s| s < 120));
    // A pad robbed while a ship comes down to it: she turns round over it.
    let mut g = Alone::new(DAY / 10);
    let (mut robbed, mut last) = (None, None::<(Pose, Velocity)>);
    for _ in 0..30 * 1_200 {
        g.step(&eyes, &[], &[]);
        if robbed.is_none() {
            let found = g.traffic.ships().find(|(_, c)| c.phase == Phase::Arriving && (100.0..3_000.0).contains(&c.out())).map(|(id, c)| (id, c.berth));
            if let Some((id, b)) = found {
                let pad = g.traffic.ports.iter().find(|p| p.body == body::VANTRY).unwrap().berths[b].pad.unwrap();
                g.stations[i].tower.landed(tl_core::ItemId(5), pad);
                robbed = Some(id);
            }
        }
        if let Some(c) = robbed.and_then(|id| g.traffic.get(id)) {
            assert_ne!(c.phase, Phase::Standing);
            assert!(c.out() > 20.0);
            let s = c.state();
            if let Some((was, old)) = last.replace((s.pose, s.vel)) {
                let (push, turn) = ((s.vel.linear - old.linear).length() / TICK_DT, was.rot.angle_between(s.pose.rot) / TICK_DT);
                assert!(push < BURN * 2.0 && turn < TURN * 2.0, "turning back: {push:.1} m/s2, {turn:.2} rad/s, {:.0} m out", c.out());
                assert!(s.pose.pos.distance(was.pos) < (s.vel.linear.length() + 2.0) * TICK_DT * 1.5);
            }
        }
    }
    assert!(robbed.is_some_and(|id| g.traffic.get(id).is_none()), "she has gone");
}

fn open(life: bool, previews: &[Preview]) -> Game<MemoryStorage> {
    open_all();
    let specs = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut g = Game::open(MemoryStorage::new(), Content::load(&data()).unwrap(), specs, NOW).unwrap();
    g.start = Start::Seat;
    g.data = Some(data());
    for p in previews {
        g.turn_on(*p).unwrap();
    }
    if life {
        g.turn_on(Preview::Life).unwrap();
    }
    g.join(ANN, "Ann").unwrap();
    g
}

/// Ships that Ann has been told of, by model, besides her own.
fn told(g: &mut Game<MemoryStorage>, all: &mut HashMap<EntityId, String>) -> Vec<String> {
    let mut said = Vec::new();
    for (_, m) in g.take_out() {
        match m {
            ToClient::Spawn { id, item: None, kind: EntityKind::Ship { model }, .. } => drop(all.insert(id, model)),
            ToClient::Despawn { id } => drop(all.remove(&id)),
            ToClient::Event(GameEvent::Local(LocalNews::Says { line, .. })) => said.push(line.text),
            _ => {}
        }
    }
    said
}

#[test]
fn players_are_shown_them_and_only_with_the_preview_on() {
    for life in [false, true] {
        let mut g = open(life, &[]);
        let mut all = HashMap::new();
        for _ in 0..90 {
            g.step(|_, _| Control::None);
            told(&mut g, &mut all);
        }
        assert_eq!(g.traffic().is_some(), life);
        assert_eq!(all.is_empty(), !life, "{all:?}");
        if life {
            assert!(all.keys().all(|id| g.traffic().unwrap().get(*id).is_some()));
            // Using her door is refused, and nothing breaks.
            let id = *all.keys().next().unwrap();
            for point in ["ramp", "door_side", "seat_pilot", "term_ship"] {
                assert!(g.request(ANN, TxId(rand::random()), Action::Interact { target: id, point: point.into() }).is_err());
            }
        }
    }
}

/// Puts Ann's ship `off` from a ship at a mooring, in that ship's own axes, and gives that ship.
fn meet(g: &mut Game<MemoryStorage>, off: DVec3, speed: f64) -> EntityId {
    for _ in 0..30 * 400 {
        g.step(|_, _| Control::None);
        let found = g.traffic().unwrap().ships().find(|(_, c)| c.phase == Phase::Standing).map(|(id, c)| (id, c.state().pose));
        if let Some((id, pose)) = found {
            let (_, s) = g.ships_mut().next().unwrap();
            s.pose = Pose { pos: pose.pos + pose.rot * off, rot: pose.rot * DQuat::from_rotation_arc(DVec3::NEG_Z, -off.normalize()), ..pose };
            s.vel = Velocity { linear: pose.rot * -off.normalize() * speed, angular: DVec3::ZERO };
            return id;
        }
    }
    panic!("nobody came")
}

#[test]
fn flying_into_one_is_like_flying_into_a_wall_and_the_pilot_says_so() {
    let mut g = open(true, &[]);
    let id = meet(&mut g, DVec3::new(70.0, 0.0, 0.0), 15.0);
    let before = g.traffic().unwrap().get(id).unwrap().state().pose;
    let (mut said, mut all) = (Vec::new(), HashMap::new());
    for _ in 0..30 * 8 {
        g.step(|_, _| Control::Pilot(PilotInput::default()));
        said.extend(told(&mut g, &mut all));
        let c = g.traffic().unwrap().get(id).unwrap();
        let (pose, reach) = (c.state().pose, c.spec().size.z / 2.0);
        assert!(c.phase != Phase::Standing || pose == before, "nothing moves her");
        let far = g.ships_mut().next().unwrap().1.pose.pos.distance(pose.pos);
        assert!(far > reach.min(5.0) + 3.0, "{far:.1} m: inside her");
    }
    assert_eq!(said.len(), 1, "once, not every tick: {said:?}");
}

#[test]
fn shots_stop_at_her_shield_and_she_is_none_the_worse() {
    let mut g = open(true, &[Preview::Combat]);
    let (mut said, mut hits, mut id) = (Vec::new(), 0, None);
    for _ in 0..30 * 400 {
        g.step(|_, _| Control::Pilot(PilotInput { aim: DVec3::NEG_Z, trigger: 1, ..PilotInput::default() }));
        // Guns are locked near the port, so Ann keeps behind one who leaves.
        let found = g.traffic().unwrap().ships().find(|(i, c)| c.phase == Phase::Leaving && c.out() > 30_000.0 && id.is_none_or(|id| id == *i)).map(|(i, c)| (i, c.state().clone()));
        if let Some((i, c)) = found {
            id = Some(i);
            let (_, s) = g.ships_mut().next().unwrap();
            (s.pose, s.vel) = (Pose { pos: c.pose.pos + c.pose.rot * DVec3::Z * 300.0, ..c.pose }, c.vel);
        }
        for (_, m) in g.take_out() {
            match m {
                ToClient::Combat(bytes) => {
                    let tells = tl_combat::decode_all(&bytes).unwrap();
                    hits += tells.iter().filter(|t| matches!(t, tl_combat::Tell::Hit { ship, on: tl_combat::Struck::Shield, .. } if Some(*ship) == id)).count();
                }
                ToClient::Event(GameEvent::Local(LocalNews::Says { line, .. })) => said.push(line.text),
                _ => {}
            }
        }
        if hits > 1 {
            break;
        }
    }
    assert!(hits > 1, "{hits} hits");
    assert_eq!(said.len(), 1, "{said:?}");
    assert!(g.traffic().unwrap().get(id.unwrap()).is_some());
}

/// Run with `--release --nocapture --ignored` for the real figure.
#[test]
#[ignore]
fn what_it_costs() {
    for port in ports() {
        let mut g = Alone::new(DAY / 24);
        let ship = |n: usize| (Pose { pos: DVec3::new(300.0 * n as f64, 400.0, 900.0), ..beside(port) }, Velocity { linear: DVec3::X * 40.0, angular: DVec3::ZERO }, 24.0);
        let ships: Vec<_> = (0..32).map(ship).collect();
        let (mut slowest, ticks) = (Duration::ZERO, 30 * 1_800);
        let (mut all, mut over) = (0, 0);
        for _ in 0..ticks {
            let was = g.spent;
            g.step(&[beside(port)], &ships, &[]);
            slowest = slowest.max(g.spent - was);
            over += usize::from(g.spent - was > Duration::from_micros(100));
            all += g.traffic.ships().count();
        }
        println!("port {port}: {:.2} us a tick, slowest {slowest:?}, {over} of {ticks} over 0.1 ms, {:.1} ships about", g.spent.as_secs_f64() * 1e6 / f64::from(ticks), all as f64 / f64::from(ticks));
    }
    let _ = ship_spec("tern");
}
