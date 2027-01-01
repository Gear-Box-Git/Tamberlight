//! The Wick drive in the real star system: where a crossing ends, what is in its way, what holds it,
//! and one tick of a ship that carries one. The rules are in `tl_flight::wick`, the design in
//! `docs/WICK_DRIVE.md`. Switched off: only a server started with `--preview wick` gives ships one.

use crate::{change_ship_frame, frame_for, rough::rocks_at, ship, AllDoors};
use glam::{DQuat, DVec3};
use serde::{Deserialize, Serialize};
use std::sync::OnceLock;
use tl_core::{ship::PilotInput, FrameId, Pose, Tick, Velocity, TICK_DT};
use tl_flight::{
    burn::Obstacle,
    flame::{Flame, Pull},
    wick::{arrival, well, Crossing, Event, Hold, PlotError, Trouble, Wick, WickSpec, DARK_SECONDS},
    ShipSpec, ShipState,
};
use tl_world::{body, data::Kind, Environment, World};

/// Metres from a station inside which no wick will take.
pub const HARBOUR: f64 = 10_000.0;
/// A crossing to a station ends about this far from it.
const OFF_STATION: f64 = 40_000.0;

/// The drive aboard one ship. The server owns it, and the pilot's client gets it to predict with.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Fitted {
    pub drive: WickSpec,
    pub wick: Wick,
    /// Fights, nets and tethers, which only the server knows about.
    pub hold: Option<Hold>,
    /// What dampers on the ship do to the flame, which only the server knows as well.
    #[serde(default)]
    pub damp: Option<Pull>,
}

impl Fitted {
    /// How many of the ship's lights are out, 0..=1.
    pub fn dimmed(&self) -> f32 {
        self.wick.crossing.map_or((self.wick.dark / DARK_SECONDS).min(1.0), |c| c.warmed) as f32
    }
}

/// Room round the place where a ship comes out: from other ships, rocks and the edge of stations, metres.
const ROOM: (f64, f64, f64) = (300.0, 500.0, 5_000.0);
/// How many places it tries, further and further off, and how far the first and last of them are, metres.
const TRIES: u32 = 160;
const OFF: (f64, f64) = (400.0, 40_000.0);

/// The nearest place to `at`, in the system's frame, where a ship can come out with nothing near it.
/// `at` itself if there is none.
fn clear_spot(world: &World, doors: &AllDoors, at: DVec3, spec: &ShipSpec, tick: Tick) -> DVec3 {
    let own = spec.size.length() / 2.0;
    let place = |id: u16| world.body_pose(id, tick).pos;
    let ships: Vec<(DVec3, f64)> = doors.2.iter().filter_map(|o| {
        let there = world.change_frame(&o.pose, &o.vel, FrameId::System, tick)?.0.pos;
        (there.distance(at) < OFF.1 * 2.0).then(|| (there, own + o.spec.size.length() / 2.0 + ROOM.0))
    }).collect();
    let stations = world.bodies().iter().filter(|b| b.kind == Kind::Station).map(|b| (place(b.id), b.radius + own + ROOM.2));
    // A little less than where a crossing ends, which is outside them.
    let pulls = wells(world).iter().map(|(id, r)| (place(*id), *r));
    let taken: Vec<_> = ships.into_iter().chain(stations).chain(pulls).collect();
    let clear = |at: DVec3| {
        taken.iter().all(|(p, r)| p.distance(at) > *r)
            && (world.belt().is_none_or(|b| b.gap(at) > own + ROOM.1)
                || rocks_at(world, &Pose { frame: FrameId::System, pos: at, rot: DQuat::IDENTITY }, own + ROOM.1, tick).iter().all(|r| r.gap(at).0 > own + ROOM.1))
    };
    let tries = (0..TRIES).map(|i| {
        let y = 1.0 - 2.0 * (f64::from(i) * 0.618_033_988_75).fract();
        let (s, c) = (f64::from(i) * 2.399_963_229_728_653).sin_cos();
        let flat = (1.0 - y * y).sqrt();
        at + DVec3::new(flat * c, y, flat * s) * OFF.0 * (OFF.1 / OFF.0).powf(f64::from(i) / f64::from(TRIES - 1))
    });
    std::iter::once(at).chain(tries).find(|p| clear(*p)).unwrap_or(at)
}

/// What a crossing would take, for the map.
#[derive(Clone, Copy, Debug, PartialEq, Serialize)]
pub struct Quote {
    pub distance: f64,
    /// kg of lampglass.
    pub glass: f64,
}

/// Each body with a pull, and how far out ships must keep from its middle. Worked out once.
fn wells(world: &World) -> &'static [(u16, f64)] {
    static WELLS: OnceLock<Vec<(u16, f64)>> = OnceLock::new();
    WELLS.get_or_init(|| {
        let pull = |id: u16, r: f64| {
            let pose = Pose { frame: FrameId::Body(id), pos: DVec3::Y * r, rot: DQuat::IDENTITY };
            world.sample(&pose, Tick(0)).gravity.length()
        };
        let heavy = world.bodies().iter().filter(|b| b.gravity.is_some() || b.id == body::TAMBER);
        heavy.map(|b| (b.id, well(b.radius, b.air.map_or(0.0, |a| a.top), |up| pull(b.id, b.radius + up)))).collect()
    })
}

/// A crossing from where the ship is to a body, town or station. `scatter` is where round the middle
/// of the arrival it comes out, each part -1..=1.
#[allow(clippy::too_many_arguments)]
fn route(world: &World, ship: &ShipState, spec: &ShipSpec, fitted: &Fitted, glass: f64, to: u16, scatter: [f64; 2], tick: Tick) -> Result<Crossing, PlotError> {
    let place = world.body(to).filter(|b| b.id != body::TAMBER).ok_or(PlotError::TooClose)?;
    let (here, _) = world.change_frame(&ship.pose, &ship.vel, FrameId::System, tick).ok_or(PlotError::TooClose)?;
    let wells = wells(world);
    let at = |id: u16| world.body_pose(id, tick).pos;
    // A town means the moon it stands on.
    let moon = wells.iter().find(|(id, r)| *id != body::TAMBER && (*id == place.id || at(*id).distance(at(place.id)) < *r));
    // For the moon as a whole, its first town.
    let town = moon.and_then(|(id, r)| {
        let mut towns = world.bodies().iter().filter(|b| b.kind == Kind::Site && at(b.id).distance(at(*id)) < *r);
        if place.kind == Kind::Site { Some(place) } else { towns.next() }
    });
    let town = town.map(|b| at(b.id));
    let end = match moon {
        Some((id, r)) => arrival(at(*id), *r, here.pos, town, scatter),
        None => arrival(at(place.id), OFF_STATION, here.pos, None, scatter),
    };
    let round: Vec<_> = wells.iter().map(|(id, r)| Obstacle { pos: at(*id), radius: *r }).collect();
    Crossing::plot(here.pos, end, ship.mass(spec), &fitted.drive, glass, &round)
}

/// Distance and glass to a place, whether or not there is enough aboard.
pub fn quote_crossing(world: &World, ship: &ShipState, spec: &ShipSpec, fitted: &Fitted, to: u16, tick: Tick) -> Result<Quote, PlotError> {
    let c = route(world, ship, spec, fitted, f64::INFINITY, to, [0.0; 2], tick)?;
    Ok(Quote { distance: c.from.distance(c.to), glass: c.glass })
}

/// Plots a crossing and gives it to the ship in place of any burn. On an error nothing changes.
pub fn plot_crossing(world: &World, ship: &mut ShipState, spec: &ShipSpec, fitted: &mut Fitted, to: u16, scatter: [f64; 2], tick: Tick) -> Result<(), PlotError> {
    let c = route(world, ship, spec, fitted, fitted.wick.glass, to, scatter, tick)?;
    change_ship_frame(world, ship, FrameId::System, tick);
    ship.burn = None;
    fitted.wick.crossing = Some(c);
    Ok(())
}

/// What outside the ship keeps the wick out: whatever the server says, else a station close by.
pub fn hold(world: &World, ship: &ShipState, fitted: &Fitted, tick: Tick) -> Option<Hold> {
    fitted.hold.or_else(|| {
        let (here, _) = world.change_frame(&ship.pose, &Velocity::default(), FrameId::System, tick)?;
        let mut stations = world.bodies().iter().filter(|b| b.kind == Kind::Station);
        stations.any(|b| world.body_pose(b.id, tick).pos.distance(here.pos) < HARBOUR).then_some(Hold::Harbour)
    })
}

/// Why the wick would not take now. `None` means go.
pub fn trouble(world: &World, ship: &ShipState, spec: &ShipSpec, fitted: &Fitted, tick: Tick) -> Option<Trouble> {
    let mut there = ship.clone();
    if frame_for(world, &ship.pose, false, tick) == FrameId::System {
        change_ship_frame(world, &mut there, FrameId::System, tick);
    }
    let env = world.sample(&there.pose, tick);
    fitted.wick.trouble(&there, &env, spec, hold(world, ship, fitted, tick))
}

/// [`step_ship`](crate::step_ship) for a ship that carries a Wick.
pub fn step_fitted(ship: &mut ShipState, fitted: &mut Fitted, input: &PilotInput, spec: &ShipSpec, world: &World, doors: &AllDoors, tick: Tick) -> Option<Event> {
    let hold = hold(world, ship, fitted, tick);
    let Fitted { drive, wick, damp, .. } = fitted;
    let mut event = None;
    ship::step_with(ship, input, spec, world, doors, tick, |ship, env| {
        event = tl_flight::wick::step(wick, ship, input, hold, *damp, env, spec, drive, TICK_DT);
        // A plotted crossing means something only in the system's frame, like a burn.
        wick.crossing.is_some()
    });
    if let Some(Event::Crossed(ember) | Event::Short(ember)) = &mut event {
        // What was there when it was plotted says little about a minute later.
        change_ship_frame(world, ship, FrameId::System, tick);
        ember.to = clear_spot(world, doors, ship.pose.pos, spec, tick);
        ship.pose.pos = ember.to;
        let to = frame_for(world, &ship.pose, false, tick);
        change_ship_frame(world, ship, to, tick);
    }
    event
}

/// Close enough that the client's guess can stand.
pub fn wicks_agree(a: &Fitted, b: &Fitted) -> bool {
    a.drive == b.drive
        && a.hold == b.hold
        && same_pull(a.damp, b.damp)
        && same_course(a.wick.crossing, b.wick.crossing)
        && (a.wick.glass - b.wick.glass).abs() < 0.01
        && (a.wick.rest - b.wick.rest).abs() < 0.1
        && (a.wick.dark - b.wick.dark).abs() < 0.1
}

fn same_pull(a: Option<Pull>, b: Option<Pull>) -> bool {
    match (a, b) {
        (Some(a), Some(b)) => a.way.distance(b.way) < 0.03 && (a.force - b.force).abs() < 0.02,
        (a, b) => a.is_none() && b.is_none(),
    }
}

fn same_flame(a: Option<Flame>, b: Option<Flame>) -> bool {
    match (a, b) {
        (Some(a), Some(b)) => a.at.distance(b.at) < 0.02 && (a.grip - b.grip).abs() < 0.02,
        (a, b) => a.is_none() && b.is_none(),
    }
}

/// Less than one tick of the minute. A guess that is a tick ahead would cross, be told that the ship has
/// not, and cross again: the whole sky would flicker.
const SAME_WARMTH: f64 = 0.0002;

fn same_course(a: Option<Crossing>, b: Option<Crossing>) -> bool {
    match (a, b) {
        (Some(a), Some(b)) => a.to.distance(b.to) < 1.0 && (a.warmed - b.warmed).abs() < SAME_WARMTH && same_flame(a.flame, b.flame),
        (None, None) => true,
        _ => false,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{plot_burn, step_ship};
    use tl_core::ship::FlightMode;
    use tl_flight::wick::{fits, LINE_UP_BY};

    fn tern(world: &World, off: f64) -> (ShipState, Fitted) {
        let hub = world.body_pose(body::CORRIN, Tick(0));
        let s = ShipState::new(Pose { frame: FrameId::System, pos: hub.pos + DVec3::Z * off, rot: DQuat::IDENTITY }, &ShipSpec::tern());
        let drive = fits()["tern"];
        (s, Fitted { drive, wick: Wick::full(&drive), hold: None, damp: None })
    }

    fn go() -> PilotInput {
        PilotInput { mode: FlightMode::Travel, throttle: 1.0, ..Default::default() }
    }

    fn until_event(world: &World, s: &mut ShipState, f: &mut Fitted, input: PilotInput, tick: &mut Tick, seconds: u64) -> Option<Event> {
        for _ in 0..seconds * 30 {
            tick.0 += 1;
            let e = step_fitted(s, f, &input, &ShipSpec::tern(), world, &AllDoors::default(), *tick);
            if e.is_some() {
                return e;
            }
        }
        None
    }

    #[test]
    fn a_ship_crosses_to_every_moon_and_town_and_back() {
        let (world, spec) = (World::tamber(), ShipSpec::tern());
        for place in [body::ORU, body::VANTRY, body::SILL, body::HALE, body::ONDRA] {
            let mut tick = Tick(0);
            let (mut s, mut f) = tern(&world, 12_000.0);
            let quote = quote_crossing(&world, &s, &spec, &f, place, tick).unwrap();
            plot_crossing(&world, &mut s, &spec, &mut f, place, [0.4, -0.9], tick).unwrap();
            let e = until_event(&world, &mut s, &mut f, go(), &mut tick, 200);
            assert!(matches!(e, Some(Event::Crossed(_))), "{place}: {e:?}");
            assert_eq!(s.pose.frame, FrameId::System);
            let left = f.drive.glass - f.wick.glass;
            assert!((left - quote.glass).abs() < 0.5, "{place}: quoted {} used {left}", quote.glass);
            // Nothing but the rest keeps it from leaving again.
            assert_eq!(trouble(&world, &s, &spec, &f, tick), Some(Trouble::Resting), "{place}");
            f.wick.rest = 0.0;
            assert_eq!(trouble(&world, &s, &spec, &f, tick), None, "{place}");
            plot_crossing(&world, &mut s, &spec, &mut f, body::CORRIN, [0.0; 2], tick).unwrap();
            let e = until_event(&world, &mut s, &mut f, go(), &mut tick, 200);
            assert!(matches!(e, Some(Event::Crossed(_))), "back from {place}: {e:?}");
            let off = world.body_pose(body::CORRIN, tick).pos.distance(s.pose.pos);
            assert!((HARBOUR..60_000.0).contains(&off), "{off} m from the ring");
        }
    }

    #[test]
    fn a_ship_comes_out_clear_of_others_and_of_rocks() {
        let (world, spec) = (World::with_sites(), ShipSpec::tern());
        world.open_belt();
        let (mut s, mut f) = tern(&world, 12_000.0);
        let mut tick = Tick(0);
        plot_crossing(&world, &mut s, &spec, &mut f, body::ORU, [0.3, 0.1], tick).unwrap();
        let wanted = f.wick.crossing.unwrap().to;
        // Someone waits just there, and a few more round it.
        let spec_of = crate::cabin::ship_spec("mastiff").unwrap();
        let others = [DVec3::ZERO, DVec3::X * 300.0, DVec3::Y * -500.0].map(|off| crate::Other { pose: Pose { frame: FrameId::System, pos: wanted + off, rot: DQuat::IDENTITY }, vel: Velocity::default(), spec: spec_of });
        let doors = AllDoors { 2: others.to_vec(), ..Default::default() };
        let mut event = None;
        while event.is_none() && tick.0 < 30 * 200 {
            tick.0 += 1;
            event = step_fitted(&mut s, &mut f, &go(), &spec, &world, &doors, tick);
        }
        let Some(Event::Crossed(ember)) = event else { panic!("{event:?}") };
        assert_eq!(ember.to, s.pose.pos);
        let least = doors.2.iter().map(|o| o.pose.pos.distance(s.pose.pos)).fold(f64::INFINITY, f64::min);
        assert!(least > 300.0 && s.pose.pos.distance(wanted) < 5_000.0, "{least:.0} m from a ship, {:.0} m off", s.pose.pos.distance(wanted));
        // Nothing in the way, nothing changes.
        assert_eq!(clear_spot(&world, &AllDoors::default(), wanted, &spec, tick), wanted);
        // Among the rocks, in a station and too near a moon.
        let belt = world.belt().unwrap();
        let hub = world.body_pose(body::CORRIN, tick).pos;
        let grind = world.bodies().iter().find(|b| b.kind == Kind::Station && belt.gap(world.body_pose(b.id, tick).pos) <= 0.0);
        let inside = grind.map(|b| world.body_pose(b.id, tick).pos + DVec3::Y * (b.radius + 6_000.0));
        for at in [Some(hub + DVec3::X * 50.0), inside].into_iter().flatten() {
            let out = clear_spot(&world, &AllDoors::default(), at, &spec, tick);
            let pose = Pose { frame: FrameId::System, pos: out, rot: DQuat::IDENTITY };
            let rock = rocks_at(&world, &pose, 1_000.0, tick).iter().map(|r| r.gap(out).0).fold(f64::INFINITY, f64::min);
            assert!(rock > 500.0 && out.distance(hub) > 5_000.0, "{at}: {rock:.0} m from a rock");
        }
    }

    #[test]
    fn harbours_and_fights_hold_it_and_nothing_burns() {
        let (world, spec) = (World::tamber(), ShipSpec::tern());
        for (off, server, why) in [(9_000.0, None, Hold::Harbour), (7_000.0, None, Hold::Harbour), (12_000.0, Some(Hold::Fight), Hold::Fight)] {
            let (mut s, mut f) = tern(&world, off);
            f.hold = server;
            plot_crossing(&world, &mut s, &spec, &mut f, body::ORU, [0.0; 2], Tick(0)).unwrap();
            assert_eq!(until_event(&world, &mut s, &mut f, go(), &mut Tick(0), 120), None);
            assert_eq!(f.wick.glass, f.drive.glass);
            assert_eq!(trouble(&world, &s, &spec, &f, Tick(0)), Some(Trouble::Held(why)));
        }
    }

    #[test]
    fn plots_that_cannot_work_change_nothing() {
        let (world, spec) = (World::tamber(), ShipSpec::tern());
        let (s, f) = tern(&world, 12_000.0);
        for to in [body::CORRIN, body::TAMBER, 999] {
            let (mut a, mut b) = (s.clone(), f);
            assert_eq!(plot_crossing(&world, &mut a, &spec, &mut b, to, [0.0; 2], Tick(0)), Err(PlotError::TooClose), "{to}");
            assert!(a == s && b == f);
        }
        let mut empty = Fitted { wick: Wick::default(), ..f };
        assert_eq!(plot_crossing(&world, &mut s.clone(), &spec, &mut empty, body::ORU, [0.0; 2], Tick(0)), Err(PlotError::NotEnoughGlass));
        assert!(quote_crossing(&world, &s, &spec, &empty, body::ORU, Tick(0)).is_ok(), "the map can still say what it would take");
    }

    #[test]
    fn one_plan_at_a_time_and_an_idle_drive_changes_nothing() {
        let (world, spec) = (World::tamber(), ShipSpec::tern());
        let (mut s, mut f) = tern(&world, 12_000.0);
        plot_burn(&world, &mut s, &spec, body::ORU, Tick(0)).unwrap();
        plot_crossing(&world, &mut s, &spec, &mut f, body::ORU, [0.0; 2], Tick(0)).unwrap();
        assert!(s.burn.is_none());
        plot_burn(&world, &mut s, &spec, body::ORU, Tick(0)).unwrap();
        step_fitted(&mut s, &mut f, &PilotInput::default(), &spec, &world, &AllDoors::default(), Tick(1));
        assert!(f.wick.crossing.is_none() && s.burn.is_some());

        let (mut a, mut f) = tern(&world, 5_000.0);
        let mut b = a.clone();
        for t in 1..600 {
            let input = PilotInput { throttle: 0.7, rotate: DVec3::new(0.2, 0.1, 0.0), ..Default::default() };
            step_ship(&mut a, &input, &spec, &world, &AllDoors::default(), Tick(t));
            step_fitted(&mut b, &mut f, &input, &spec, &world, &AllDoors::default(), Tick(t));
        }
        assert_eq!(a, b);
    }

    #[test]
    fn whichever_way_the_ship_faced_it_lights_once_and_crosses() {
        let world = World::tamber();
        for (axis, angle) in [(DVec3::X, 2.6), (DVec3::Y, 2.6), (DVec3::Y, -1.2), (DVec3::Z, 3.0), (DVec3::new(0.6, 0.8, 0.0), 3.1), (DVec3::new(0.6, 0.0, 0.8), -2.0)] {
            for spin in [0.0, 0.6] {
                let (mut s, mut f) = tern(&world, 12_000.0);
                s.pose.rot = DQuat::from_axis_angle(axis, angle);
                s.vel.angular = DVec3::new(spin, -spin, spin);
                let mut tick = Tick(0);
                plot_crossing(&world, &mut s, &ShipSpec::tern(), &mut f, body::ORU, [0.0; 2], tick).unwrap();
                let mut e = None;
                while e.is_none() && tick.0 < 30 * 200 {
                    e = until_event(&world, &mut s, &mut f, go(), &mut tick, 1);
                    // Past the first part it warms only while the nose is on the line.
                    if let Some(c) = f.wick.crossing.filter(|c| c.warmed > LINE_UP_BY) {
                        let off = s.pose.forward().angle_between(c.to - s.pose.pos).to_degrees();
                        assert!(off < 5.0, "{off} degrees off at {tick:?}");
                    }
                }
                assert!(matches!(e, Some(Event::Crossed(_))), "{axis} {angle} {spin}: {e:?} at {tick:?}");
            }
        }
    }
}
