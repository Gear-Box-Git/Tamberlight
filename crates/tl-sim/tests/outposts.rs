//! Every outpost of `data/world/sites.ron`, with the outposts open: ships land there and
//! people walk in.

use glam::{DQuat, DVec3};
use std::collections::{HashMap, VecDeque};
use std::f64::consts::{PI, TAU};
use tl_core::msg::FootInput;
use tl_core::ship::{FlightMode, PilotInput};
use tl_core::{FrameId, Pose, Tick, Velocity};
use tl_flight::{LandingTarget, ShipSpec, ShipState};
use tl_foot::FootState;
use tl_sim::place::{Block, Nearest};
use tl_sim::{berths, dock_target, frame_for, ground_under, pad_target, pads, ports, scene, ship_in_way, step_person, step_ship, AllDoors, Around, Built};
use tl_world::data::Kind;
use tl_world::World;

/// The world with outposts, and the outposts themselves.
/// Everything built by somebody, and so with a pad or a dock. The small wrecks have neither.
fn open() -> (World, Vec<&'static Built>) {
    let (world, all) = every();
    (world, all.into_iter().filter(|b| !b.name.starts_with("wreck_")).collect())
}

fn every() -> (World, Vec<&'static Built>) {
    static ONCE: std::sync::Once = std::sync::Once::new();
    ONCE.call_once(|| tl_world::set_outposts(true));
    (World::current(), scene().iter().filter(|b| b.bay.is_none() && matches!(b.pose.frame, FrameId::Body(id) if id > tl_world::body::VANTRY)).collect())
}

fn id(b: &Built) -> u16 {
    match b.pose.frame {
        FrameId::Body(id) => id,
        _ => unreachable!(),
    }
}

/// Runs a check on every outpost at once and tells about all that fail.
fn each(all: &[&'static Built], check: impl Fn(&'static Built) -> Result<(), String> + Sync) {
    let bad: Vec<String> = std::thread::scope(|s| {
        let check = &check;
        let runs: Vec<_> = (0..8).map(|k| s.spawn(move || all.iter().skip(k).step_by(8).filter_map(|b| check(b).err().map(|e| format!("{}: {e}", b.name))).collect::<Vec<_>>())).collect();
        runs.into_iter().flat_map(|r| r.join().unwrap()).collect()
    });
    assert!(bad.is_empty(), "{} of {}\n{}", bad.len(), all.len(), bad.join("\n"));
}

/// Flies the autopilot until the ship stands still.
fn land(world: &World, spec: &ShipSpec, frame: FrameId, start: Pose, vel: DVec3, pad: LandingTarget) -> Result<(), String> {
    let mut s = ShipState::new(start, spec);
    s.vel.linear = vel;
    s.landing = Some(pad);
    if frame != start.frame {
        return Err("starts in the wrong frame".into());
    }
    s.visible.mode = FlightMode::Air;
    if vel.length() > 50.0 {
        s.visible.gear = 0.0;
    }
    let mut input = PilotInput { mode: FlightMode::Air, gear_down: true, lift_engines: true, ..Default::default() };
    input.assists.autoland = true;
    let doors = AllDoors::default();
    for t in 9_000..9_000 + 30 * 400 {
        step_ship(&mut s, &input, spec, world, &doors, Tick(t));
        if s.on_ground() && s.vel.linear.length() < 0.05 {
            break;
        }
    }
    let miss = s.pose.pos.distance(pad.pos);
    match s.on_ground() && miss < 6.0 && s.hull > 0.99 && s.pose.frame == frame {
        true => Ok(()),
        false => Err(format!("on the ground {}, {:.1} from the pad in its axes, hull {:.3}, gear {:.2} {:?}, in {:?}", s.on_ground(), pad.attitude().inverse() * (s.pose.pos - pad.pos), s.hull, s.visible.gear, s.faults, s.pose.frame)),
    }
}

#[test]
fn every_outpost_is_built_and_has_a_pad() {
    let (world, all) = open();
    let sites = world.bodies().iter().filter(|b| b.scene.as_ref().is_some_and(|s| !s.starts_with("wreck_"))).count();
    assert_eq!(all.len(), sites);
    each(&all, |b| (!berths(id(b)).is_empty()).then_some(()).ok_or("no pad and no port".into()));
}

#[test]
fn ships_land_at_every_outpost_on_the_ground() {
    let (world, mut all) = open();
    all.retain(|b| world.body(id(b)).unwrap().kind == Kind::Site);
    each(&all, |b| {
        let pad = pad_target(&world, id(b), 0).unwrap();
        let frame = world.anchor(id(b)).unwrap().frame;
        // Down an easy line, and from so high and near that she flies past and has to come back.
        for (up, back) in [(2_000.0, 8_000.0), (3_000.0, 6_000.0)] {
            let from = Pose { frame, pos: pad.pos + pad.up * up - pad.heading * back, rot: pad.attitude() };
            land(&world, &ShipSpec::tern(), frame, from, pad.heading * 120.0, pad).map_err(|e| format!("from {up} m up: {e}"))?;
        }
        Ok(())
    });
}

/// The way in is straight, and the last metres are down on the deck's own weight.
#[test]
fn ships_get_in_and_land_at_every_station() {
    let (world, mut all) = open();
    all.retain(|b| world.body(id(b)).unwrap().kind == Kind::Station);
    each(&all, |b| {
        // Some are docked at instead. More of that in docks.rs.
        if let Some(port) = ports().iter().find(|p| p.pose.frame == b.pose.frame) {
            let spec = ShipSpec::tern();
            let d = dock_target(port, &spec).ok_or("no ship fits the port")?;
            let gate = Pose { frame: b.pose.frame, pos: d.gate() + d.out * 100.0, rot: d.attitude() };
            let mut s = ShipState::new(gate, &spec);
            s.docking = Some(d);
            let mut input = PilotInput::default();
            input.assists.autoland = true;
            (0..30 * 300).for_each(|t| step_ship(&mut s, &input, &spec, &world, &AllDoors::default(), Tick(t)));
            return s.is_down().then_some(()).ok_or(format!("not docked: {:?} off", d.off(&s.pose)));
        }
        let spec = ShipSpec::tern();
        let pad = pads(id(b))[0];
        let hover = Pose { pos: pad.pos + pad.up() * (spec.standing_height() + 1.0), ..pad };
        let clear = |way: DVec3| (0..=300).all(|i| {
            let at = Pose { pos: hover.pos + way * f64::from(i), ..hover };
            !b.place.colliders.iter().any(|c| c.point.is_none() && ship_in_way(&world, b, c, &at, &spec, Tick(0)))
        });
        if ![DVec3::Y, DVec3::X, DVec3::NEG_X, DVec3::Z, DVec3::NEG_Z, pad.forward(), -pad.forward()].into_iter().any(clear) {
            return Err("no straight way in".into());
        }
        land(&world, &spec, pad.frame, hover, DVec3::ZERO, LandingTarget::open(pad.pos, pad.up(), pad.forward()))
    });
}

#[test]
fn floors_and_frames_hold_at_outposts_from_any_frame() {
    let (world, all) = open();
    let tick = Tick(5_000);
    each(&all, |b| {
        let Some(pad) = pads(id(b)).first().copied() else { return Ok(()) };
        let above = Pose { pos: pad.pos + DVec3::Y * 3.0, rot: DQuat::IDENTITY, ..pad };
        let host = world.anchor(id(b)).unwrap().frame;
        for frame in [above.frame, host, FrameId::System] {
            let (p, _) = world.change_frame(&above, &Velocity::default(), frame, tick).unwrap();
            let high = ground_under(&world, &p, tick).map(|g| g.height);
            if high.is_none_or(|h| (h - 3.0).abs() > 0.05) {
                return Err(format!("the pad is {high:?} m below from {frame:?}"));
            }
            let wants = if host == FrameId::System { above.frame } else { host };
            if frame_for(&world, &p, false, tick) != wants {
                return Err(format!("ships there use {:?}", frame_for(&world, &p, false, tick)));
            }
        }
        Ok(())
    });
}

/// Grid the way in is looked for on, metres.
const CELL: f64 = 0.25;
/// The most a person steps up or down without jumping.
const STEP: f64 = 0.36;
/// How fast a jump leaves the floor, metres a second.
const JUMP: f64 = 3.13;

/// A person's idea of an outpost: walls and floors with every door open and every lift down, on
/// level ground if it is on a moon.
struct Inside {
    /// Where a lift or ladder starts, how near it to stand, and where it takes you.
    rides: Vec<(DVec3, f64, DVec3)>,
    blocks: Vec<Block>,
    bins: HashMap<(i32, i32), Vec<usize>>,
    ground: Option<f64>,
    /// The most it goes up or down at once.
    step: f64,
}

impl Inside {
    fn new(b: &Built, on_ground: bool) -> Self {
        let place = &b.place;
        let open = |c: &Block| match c.point.as_ref().and_then(|n| place.point(n)) {
            Some(p) if p.kind == "lift" => Some(c.clone()),
            Some(p) => Some(p.moved(c, 1.0)),
            None => Some(c.clone()),
        };
        let blocks: Vec<Block> = place.colliders.iter().filter_map(open).collect();
        let mut bins: HashMap<_, Vec<usize>> = HashMap::new();
        for (i, c) in blocks.iter().enumerate() {
            // How far it reaches along each axis.
            let r = [DVec3::X, DVec3::Y, DVec3::Z].map(|a| c.rot * a).iter().zip(c.half.to_array()).fold(DVec3::ZERO, |s, (a, h)| s + a.abs() * h);
            let span = |v: f64, r: f64| ((v - r - 0.4) / 2.0).floor() as i32..=((v + r + 0.4) / 2.0).floor() as i32;
            for x in span(c.at.x, r.x) {
                for z in span(c.at.z, r.z) {
                    bins.entry((x, z)).or_default().push(i);
                }
            }
        }
        let rides = place.points.iter().filter_map(|p| match p.kind.as_str() {
            "ladder" => Some((p.at, 0.9, p.origin + p.travel)),
            "lift" => Some((p.origin, 1.5, p.origin + p.travel)),
            _ => None,
        });
        Self { rides: rides.collect(), blocks, bins, ground: on_ground.then_some(-0.2), step: STEP }
    }
    fn near(&self, x: f64, z: f64) -> impl Iterator<Item = &Block> {
        self.bins.get(&((x / 2.0).floor() as i32, (z / 2.0).floor() as i32)).into_iter().flatten().map(|i| &self.blocks[*i])
    }
    fn floors(&self, x: f64, z: f64, y: f64) -> impl Iterator<Item = f64> + '_ {
        self.near(x, z).filter_map(move |c| c.top(x, z)).chain(self.ground).filter(move |t| (t - y).abs() <= self.step)
    }
    /// The floor a person standing at height `y` next door would step onto here.
    fn floor(&self, x: f64, z: f64, y: f64) -> Option<f64> {
        self.floors(x, z, y).max_by(f64::total_cmp)
    }
    fn fits(&self, feet: DVec3) -> bool {
        let clear = |c: &Block| (0..5).all(|i| match c.nearest(feet + DVec3::Y * (STEP + 0.31 + 0.27 * f64::from(i))) {
            Nearest::Outside(p) => p.distance(feet + DVec3::Y * (STEP + 0.31 + 0.27 * f64::from(i))) > 0.3,
            Nearest::Inside { .. } => false,
        });
        self.near(feet.x, feet.z).all(clear)
    }
    /// Everywhere somebody gets to from a floor with jumps, bent down where it is low.
    fn climb(&self, from: DVec3) -> Vec<DVec3> {
        /// A person fits through a door that leans, but only just.
        const FINE: f64 = CELL / 3.0;
        let wide = from.length() + 3.0;
        let key = |p: DVec3| ((p.x / FINE).round() as i32, (p.z / FINE).round() as i32, (p.y / 0.25).round() as i32);
        // A little slimmer than a person, who slides along a wall where this grid only sees it in the way.
        let low = |feet: DVec3| [STEP + 0.31, 0.95].into_iter().all(|h| {
            let p = feet + DVec3::Y * h;
            self.near(p.x, p.z).all(|c| matches!(c.nearest(p), Nearest::Outside(q) if q.distance(p) > 0.24))
        });
        let mut seen = std::collections::HashSet::from([key(from)]);
        let (mut next, mut all) = (VecDeque::from([(key(from), from)]), Vec::new());
        while let Some((k, at)) = next.pop_front() {
            all.push(at);
            // Up on to something higher than a step from as near as it lets them stand: first straight up, then over it.
            for (far, (dx, dz)) in (1..=4).flat_map(|far| [(1, 0), (-1, 0), (0, 1), (0, -1)].map(|d| (far, d))) {
                let (x, z) = (f64::from(k.0 + dx * far) * FINE, f64::from(k.1 + dz * far) * FINE);
                if x.hypot(z) > wide {
                    continue;
                }
                for y in self.floors(x, z, at.y) {
                    let p = DVec3::new(x, y, z);
                    if far > 1 && (y - at.y <= STEP || !low(DVec3 { y, ..at })) {
                        continue;
                    }
                    if !seen.contains(&key(p)) && low(p) {
                        seen.insert(key(p));
                        next.push_back((key(p), p));
                    }
                }
            }
        }
        all
    }
    /// Everywhere somebody can float to, curled up as small as a suit allows.
    fn float(&self, from: DVec3) -> Vec<DVec3> {
        let wide = from.length() + 3.0;
        let key = |p: DVec3| (p / CELL).round().as_ivec3();
        let free = |p: DVec3| self.near(p.x, p.z).all(|c| matches!(c.nearest(p), Nearest::Outside(q) if q.distance(p) > 0.4));
        let mut seen = std::collections::HashSet::from([key(from)]);
        let mut next = VecDeque::from([key(from)]);
        while let Some(k) = next.pop_front() {
            for way in [glam::IVec3::X, glam::IVec3::Y, glam::IVec3::Z].into_iter().flat_map(|a| [a, -a]) {
                let p = (k + way).as_dvec3() * CELL;
                if p.length() < wide && !seen.contains(&(k + way)) && free(p) {
                    seen.insert(k + way);
                    next.push_back(k + way);
                }
            }
        }
        seen.into_iter().map(|k| k.as_dvec3() * CELL).collect()
    }
    /// The shortest walk from a floor to somewhere `there` accepts.
    fn way(&self, from: DVec3, there: impl Fn(DVec3) -> bool) -> Result<Vec<DVec3>, usize> {
        type Spot = (i32, i32, i32);
        let key = |p: DVec3| ((p.x / CELL).round() as i32, (p.z / CELL).round() as i32, (p.y / 0.5).round() as i32);
        let mut came: HashMap<Spot, (Spot, DVec3)> = HashMap::from([(key(from), (key(from), from))]);
        let mut next = VecDeque::from([(key(from), from)]);
        while let Some((k, at)) = next.pop_front() {
            if there(at) {
                let (mut path, mut k) = (vec![at], k);
                while came[&k].0 != k {
                    k = came[&k].0;
                    path.push(came[&k].1);
                }
                path.reverse();
                return Ok(path);
            }
            for (_, _, top) in self.rides.iter().filter(|(foot, r, _)| foot.distance(at) < *r) {
                // Off at the first place with room to stand round the top.
                let round = (0..5).flat_map(|r| (0..12).map(move |k| (f64::from(r) * 0.5, f64::from(k) * TAU / 12.0)));
                let off = round.map(|(r, a)| *top + DVec3::new(r * a.cos(), 0.0, r * a.sin()));
                let off = off.filter_map(|p| Some(DVec3 { y: self.floor(p.x, p.z, p.y)?, ..p }));
                for p in off.filter(|p| self.fits(*p)) {
                    came.entry(key(p)).or_insert_with(|| {
                        next.push_back((key(p), p));
                        (k, p)
                    });
                }
            }
            for (dx, dz) in [(1, 0), (-1, 0), (0, 1), (0, -1)] {
                let (x, z) = (f64::from(k.0 + dx) * CELL, f64::from(k.1 + dz) * CELL);
                if x.hypot(z) > 110.0 {
                    continue;
                }
                let Some(y) = self.floor(x, z, at.y) else { continue };
                let p = DVec3::new(x, y, z);
                let to = key(p);
                if !came.contains_key(&to) && self.fits(p) {
                    came.insert(to, (k, p));
                    next.push_back((to, p));
                }
            }
        }
        Err(came.len())
    }
}

/// From beside the ship to the inside, on foot, through every door on the way.
#[test]
fn people_walk_from_the_pad_to_the_inside_of_every_outpost() {
    let (world, all) = open();
    each(&all, |b| {
        let on_ground = world.body(id(b)).unwrap().kind == Kind::Site;
        let start = match pads(id(b)).first() {
            Some(p) => p.pos,
            None => b.place.spawn("dock").unwrap().at,
        };
        let inside = Inside::new(b, on_ground);
        let rooms: Vec<_> = b.place.volumes("interior").collect();
        let weight: Vec<_> = b.place.volumes("gravity").collect();
        // Two have only open halls, where someone works.
        let staff = |p: DVec3| b.place.spawns.iter().any(|s| s.name.starts_with("npc_") && s.at.distance(p) < 1.5);
        let within = |p: DVec3| rooms.is_empty() && staff(p) || rooms.iter().any(|v| ((p + DVec3::Y - v.at).abs() + 0.5).cmple(v.half).all());
        let way = inside.way(start, within).map_err(|n| format!("no way in from {start:.1}; {n} spots to walk on"))?;
        if let Some(p) = way.iter().find(|p| !on_ground && !weight.iter().any(|v| v.holds(**p + DVec3::Y * 0.1))) {
            return Err(format!("nothing holds feet down at {p:.1}"));
        }
        let mut doors = AllDoors::default();
        let which = scene().iter().position(|o| o.name == b.name).unwrap();
        for p in b.place.points.iter().filter(|p| p.moves() && p.kind != "lift") {
            doors.0[which].put(&b.place, &p.name, true);
        }
        let mut me = FootState::new(b.pose.frame, start + DVec3::Y * 0.05, DVec3::Y, 0.0);
        let (mut i, mut t) = (0, 0);
        while i < way.len() {
            // Lifts and ladders have tests of their own.
            if i > 0 && way[i].distance(way[i - 1]) > 1.0 {
                me = FootState::new(me.frame, way[i] + DVec3::Y * 0.05, DVec3::Y, 0.0);
            }
            let to = (way[i] - me.pos) * DVec3::new(1.0, 0.0, 1.0);
            if to.length() < 0.25 {
                i += 1;
                continue;
            }
            t += 1;
            if t > 30 * 60 * 8 {
                return Err(format!("stuck at {:.1} on the way to {:.1}", me.pos, way[i]));
            }
            let input = FootInput { move_dir: DVec3::NEG_Z * (to.length() * 2.0).min(1.0), yaw: (-to.x).atan2(-to.z), ..Default::default() };
            step_person(&mut me, &input, &Around { world: &world, doors: &doors, ships: Vec::new(), crates: vec![], tick: Tick(t) });
        }
        (me.grounded && me.frame == b.pose.frame && me.pos.distance(way[way.len() - 1]) < 0.4).then_some(()).ok_or(format!("ended at {:.1}", me.pos))
    });
}

/// Somebody lives above the stair of the Patience. Her torn hangar and the rooms that open on it have weight and no air.
#[test]
fn only_the_whole_rooms_of_the_wreck_have_air() {
    let (world, all) = open();
    let b = *all.iter().find(|b| b.name == "the_patience").unwrap();
    let air = |p: [f64; 3]| {
        let at = Pose { frame: b.pose.frame, pos: b.pose.pos + b.pose.rot * (DVec3::from(p) + DVec3::Y), rot: b.pose.rot };
        tl_sim::air::air_outside(&world, &at, Tick(0))
    };
    for room in [[-10.9, -9.5, 68.6], [14.6, -9.5, 58.0], [-5.25, 23.3, 59.25], [-5.4, 26.8, 64.2], [0.0, -16.5, 61.0]] {
        assert!(air(room) == 1.0, "no air at {room:?}");
    }
    for room in [[18.0, -16.5, 31.0], [-7.0, -16.5, 69.95], [16.0, -16.5, 64.0], [0.0, -16.5, 78.85], [-34.5, -16.5, 0.0]] {
        assert!(air(room) == 0.0, "air at {room:?}");
    }
    // A door stands in every way between the two, and it holds people when it is shut.
    let which = scene().iter().position(|o| o.name == b.name).unwrap();
    for (door, from, yaw) in [("door_hangar_stair", [0.0, -16.5, 54.0], PI), ("door_fuel_stair", [-7.0, -16.5, 57.1], -PI / 2.0), ("door_magazine_stair", [7.0, -16.5, 57.1], PI / 2.0), ("door_engine_deck", [0.0, -16.5, 68.0], 0.0)] {
        let at = b.place.point(door).unwrap_or_else(|| panic!("no {door}")).at;
        for shut in [true, false] {
            let mut doors = AllDoors::default();
            doors.0[which].put(&b.place, door, !shut);
            let mut me = FootState::new(b.pose.frame, DVec3::from(from) + DVec3::Y * 0.05, DVec3::Y, 0.0);
            for t in 0..30 * 3 {
                let input = FootInput { move_dir: DVec3::NEG_Z, yaw, ..Default::default() };
                step_person(&mut me, &input, &Around { world: &world, doors: &doors, ships: Vec::new(), crates: vec![], tick: Tick(t) });
            }
            let through = (me.pos - DVec3::from(from)).dot(at - DVec3::from(from)) > (at - DVec3::from(from)).length_squared();
            assert!(through != shut, "{door}, shut: {shut}, and somebody walked to {:.1}", me.pos);
        }
    }
}

/// Two lift engines once stood up through the deck of her hangar. They are below it now, and nothing unseen is left in the way.
#[test]
fn the_hangar_deck_of_the_wreck_is_clear_over_the_lift_engines() {
    let (world, all) = open();
    let b = *all.iter().find(|b| b.name == "the_patience").unwrap();
    for (x, yaw) in [(18.0, -PI / 2.0), (-18.0, PI / 2.0)] {
        let from = DVec3::new(x, -16.45, 52.6);
        let mut me = FootState::new(b.pose.frame, from, DVec3::Y, 0.0);
        for t in 0..30 * 12 {
            let input = FootInput { move_dir: DVec3::NEG_Z, yaw, ..Default::default() };
            step_person(&mut me, &input, &Around { world: &world, doors: &AllDoors::default(), ships: Vec::new(), crates: vec![], tick: Tick(t) });
        }
        assert!((me.pos.x - x).abs() > 13.0 && me.grounded, "stopped at {:.1} on the way out from {from:.1}", me.pos);
    }
}

/// The switches, the generator and both shut doors can be walked up to from the pad.
#[test]
fn every_old_switch_of_first_landing_can_be_reached() {
    let (_, all) = open();
    let b = *all.iter().find(|b| b.name == "first_landing").unwrap();
    let inside = Inside::new(b, true);
    for p in b.place.points.iter().filter(|p| p.moves()) {
        let way = inside.way(b.place.spawn("arrive_1").unwrap().at, |at| at.distance(p.at) < 0.8);
        assert!(way.is_ok(), "no way to {}", p.name);
    }
}

/// Two rooms of First Landing are shut until somebody brings back the old power. Then people walk right in, and out again.
#[test]
fn the_old_doors_of_first_landing_hold_shut_and_let_people_through_open() {
    let (world, all) = open();
    let b = *all.iter().find(|b| b.name == "first_landing").unwrap();
    let which = scene().iter().position(|o| o.name == b.name).unwrap();
    for name in ["door_old_school", "door_old_store"] {
        let door = b.place.point(name).unwrap().at;
        let out = (door * DVec3::new(1.0, 0.0, 1.0)).normalize();
        for (shut, way) in [(true, out), (false, out), (false, -out)] {
            let mut doors = AllDoors::default();
            doors.0[which].put(&b.place, name, !shut);
            let mut me = FootState::new(b.pose.frame, door - way * 1.5 + DVec3::Y * 0.05, DVec3::Y, 0.0);
            for t in 0..30 * 2 {
                let input = FootInput { move_dir: DVec3::NEG_Z, yaw: (-way.x).atan2(-way.z), ..Default::default() };
                step_person(&mut me, &input, &Around { world: &world, doors: &doors, ships: Vec::new(), crates: vec![], tick: Tick(t) });
            }
            let through = (me.pos - door).dot(way) > 0.5;
            assert!(through != shut, "{name}, shut: {shut}, and somebody walked to {:.1}", me.pos);
        }
    }
}

/// A story turns on it: First Landing's fifth wing was sealed on purpose with its people in it, its roof is sound, and nobody
/// has been in since. So no way leads in, and there is no gap to look in by. A way does lead to its door.
#[test]
fn nobody_gets_into_the_fifth_wing_of_first_landing() {
    let (_, all) = open();
    let b = *all.iter().find(|b| b.name == "first_landing").unwrap();
    let inside = Inside::new(b, true);
    let (sin, cos) = 18f64.to_radians().sin_cos();
    // Along the wing from the middle of the hall, and across it.
    let wing = |p: DVec3| (p.x * cos + p.z * sin, p.z * cos - p.x * sin);
    let at = |x: f64, y: f64, z: f64| DVec3::new(x * cos - z * sin, y, x * sin + z * cos);
    let within = |p: DVec3| {
        let (x, z) = wing(p);
        (7.3..31.4).contains(&x) && z.hypot(p.y) < 4.4
    };
    let start = pads(id(b))[0].pos;
    let door = b.place.spawn("wing_five").unwrap().at;
    assert!(!within(door) && inside.way(start, |p| p.distance(door) < 0.5).is_ok(), "no way to the welded door");
    if let Ok(way) = inside.way(start, within) {
        panic!("somebody can walk into the fifth wing at {:.1}", way[way.len() - 1]);
    }
    // Whoever looked out from in there would see nothing but walls.
    for x in [9.0, 16.0, 23.0, 30.0] {
        let eye = at(x, 1.7, 0.0);
        for i in 0..1500 {
            let y = 1.0 - (f64::from(i) + 0.5) / 750.0;
            let a = f64::from(i) * 2.399_963;
            let way = DVec3::new((1.0 - y * y).sqrt() * a.cos(), y, (1.0 - y * y).sqrt() * a.sin());
            let hit = (1..).map(|k| eye + way * 0.06 * f64::from(k)).take_while(|p| p.y > 0.0 && p.distance(eye) < 32.0).any(|p| inside.near(p.x, p.z).any(|c| matches!(c.nearest(p), Nearest::Inside { .. })));
            assert!(hit || way.y < 0.0, "a gap in the fifth wing: from {eye:.1} towards {way:.2}");
        }
    }
}

/// The log and the cases of each small wreck, from where somebody lands or lets go of their ship: on foot with jumps on the
/// moons, and floating where there is no weight. Nobody has to squeeze through a gap narrower than a suit.
#[test]
fn every_log_and_case_in_the_small_wrecks_can_be_reached() {
    let (world, all) = every();
    let all: Vec<_> = all.into_iter().filter(|b| b.name.starts_with("wreck_")).collect();
    assert_eq!(all.len(), 20);
    each(&all, |b| {
        let on_ground = world.body(id(b)).unwrap().kind == Kind::Site;
        let inside = Inside { step: if on_ground { JUMP * JUMP / 2.0 / tl_world::Environment::sample(&world, &b.out(DVec3::ZERO, DQuat::IDENTITY), Tick(0)).gravity.length() - 0.1 } else { STEP }, ..Inside::new(b, on_ground) };
        let start = b.place.spawn("arrive_1").unwrap().at;
        let spots = if on_ground { inside.climb(start) } else { inside.float(start) };
        let lost: Vec<_> = b.place.points.iter().filter(|p| p.name.starts_with("term_")).filter_map(|p| {
            let near = spots.iter().min_by(|a, b| a.distance_squared(p.at).total_cmp(&b.distance_squared(p.at))).unwrap();
            (near.distance(p.at) > p.radius - 0.2).then(|| format!("{} at {:.1}, only {near:.1}", p.name, p.at))
        }).collect();
        if lost.is_empty() { Ok(()) } else { Err(format!("no way to {}", lost.join(", "))) }
    });
}

/// Where the ship leans, her stair is only just as wide as a person: somebody really walks it, from the ramp bay to her cab.
#[test]
fn the_steep_stair_of_the_long_haul_can_be_walked() {
    let (world, all) = every();
    let b = *all.iter().find(|b| b.name == "wreck_long_haul").unwrap();
    // The stair itself: the one long narrow slope.
    let stair = b.place.colliders.iter().find(|c| (c.half - DVec3::new(0.37, 0.04, 3.0022)).length() < 1e-3).unwrap();
    let way = stair.rot * DVec3::Z * if (stair.rot * DVec3::Z).y > 0.0 { 1.0 } else { -1.0 };
    let (foot, top) = (stair.at - way * 3.1 + DVec3::Y * 0.3, stair.at + way * 3.2);
    let mut me = FootState::new(b.pose.frame, foot, DVec3::Y, 0.0);
    for t in 0..30 * 20 {
        let to = top - me.pos;
        let input = FootInput { move_dir: DVec3::NEG_Z, yaw: (-to.x).atan2(-to.z), ..Default::default() };
        step_person(&mut me, &input, &Around { world: &world, doors: &AllDoors::default(), ships: Vec::new(), crates: vec![], tick: Tick(t) });
        if me.pos.y > top.y - 0.3 {
            return;
        }
    }
    panic!("from {foot:.1} to {top:.1}, and only got to {:.1}", me.pos);
}
