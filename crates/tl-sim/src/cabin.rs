//! The inside of a ship, from the file its builder writes. Everything is in the ship's own axes.

use crate::place::Block;
use glam::{DQuat, DVec3};
use serde::Deserialize;
use std::{collections::BTreeMap, sync::OnceLock};
use tl_core::{EntityId, FrameId, Pose};

#[derive(Clone, Debug, Deserialize)]
pub struct Cabin {
    pub seats: Vec<Seat>,
    pub doors: Vec<CabinDoor>,
    pub rooms: Vec<Room>,
    /// Where crates stand in the hold, bottom ones first.
    pub crates: Vec<CrateSpot>,
    solids: Vec<Solid>,
}

#[derive(Clone, Debug, Deserialize)]
pub struct Seat {
    pub name: String,
    pub pos: DVec3,
    pub faces: DVec3,
}

#[derive(Clone, Debug, Deserialize)]
pub struct CabinDoor {
    pub name: String,
    /// Middle of its sill.
    pub pos: DVec3,
    /// The rooms on either side, or `outside`.
    pub joins: [String; 2],
    /// Time to open fully.
    pub seconds: f64,
}

#[derive(Clone, Debug, Deserialize)]
pub struct Room {
    pub name: String,
    pub min: DVec3,
    pub max: DVec3,
}

#[derive(Clone, Debug, Deserialize)]
pub struct CrateSpot {
    pub pos: DVec3,
    pub size: f64,
}

#[derive(Clone, Debug, Deserialize)]
struct Solid {
    pos: DVec3,
    half: DVec3,
    quat: DQuat,
    kind: String,
    door: Option<String>,
    when: Option<When>,
}

#[derive(Clone, Copy, Debug, PartialEq, Deserialize)]
#[serde(rename_all = "lowercase")]
enum When {
    Open,
    Shut,
}

/// A door lets people through once it is this far open, and its ramp bears them.
const WIDE: f64 = 0.8;
/// How near someone must be to use a door or seat, metres.
const REACH: f64 = 2.0;

/// The file of a ship model, for whoever needs parts of it that are not here.
pub fn cabin_file(model: &str) -> Option<&'static str> {
    match model {
        "tern" => Some(include_str!("../../../client/assets/ships/tern/tern.json")),
        _ => None,
    }
}

/// The inside of a ship model, if it has been built.
pub fn cabin(model: &str) -> Option<&'static Cabin> {
    static TERN: OnceLock<Cabin> = OnceLock::new();
    let text = cabin_file(model)?;
    let load = || serde_json::from_str(text).unwrap_or_else(|e| panic!("{model}.json: {e}"));
    match model {
        "tern" => Some(TERN.get_or_init(load)),
        _ => None,
    }
}

impl Seat {
    pub fn pose(&self, ship: EntityId) -> Pose {
        Pose { frame: FrameId::Interior(ship), pos: self.pos, rot: tl_flight::state::level(self.faces, DVec3::Y) }
    }
}

impl CabinDoor {
    pub fn is_outer(&self) -> bool {
        self.joins.iter().any(|r| r == "outside")
    }
}

impl Cabin {
    pub fn seat(&self, name: &str) -> Option<&Seat> {
        self.seats.iter().find(|s| s.name == name)
    }
    pub fn door(&self, name: &str) -> Option<&CabinDoor> {
        self.doors.iter().find(|d| d.name == name)
    }
    pub fn in_reach(at: DVec3, of: DVec3) -> bool {
        at.distance(of) < REACH
    }
    pub fn room(&self, at: DVec3) -> Option<&Room> {
        self.rooms.iter().find(|r| at.cmpge(r.min).all() && at.cmple(r.max).all())
    }
    /// Every solid box, with one door on a station's port: its steps stay folded away, because there is a
    /// floor where they would go.
    pub fn solid_docked<'a>(&'a self, doors: &'a CabinDoors, docked: Option<&'a str>) -> impl Iterator<Item = Block> + 'a {
        let there = move |s: &&Solid| match (&s.door, s.when) {
            (Some(d), Some(_)) if s.kind == "ramp" && docked == Some(d) => false,
            (Some(d), Some(when)) => (when == When::Open) == (doors.open(d) >= WIDE),
            _ => true,
        };
        self.solids.iter().filter(there).map(|s| Block {
            at: s.pos,
            half: s.half,
            rot: s.quat.normalize(),
            point: None,
        })
    }
    /// The same for a ship that is not docked.
    pub fn solid<'a>(&'a self, doors: &'a CabinDoors) -> impl Iterator<Item = Block> + 'a {
        self.solid_docked(doors, None)
    }
}

/// How open each door of one ship is, and where it is heading, 0 or 1.
#[derive(Clone, Debug, Default, PartialEq)]
pub struct CabinDoors(BTreeMap<String, (f64, f64)>);

impl CabinDoors {
    pub fn open(&self, door: &str) -> f64 {
        self.0.get(door).map_or(0.0, |d| d.0)
    }
    pub fn heading(&self, door: &str) -> f64 {
        self.0.get(door).map_or(0.0, |d| d.1)
    }
    pub fn set(&mut self, door: &str, open: bool) {
        self.0.entry(door.to_owned()).or_default().1 = f64::from(u8::from(open));
    }
    pub fn not_shut(&self) -> impl Iterator<Item = (&str, f64)> + '_ {
        self.0.iter().filter(|(_, d)| d.0 > 0.0 || d.1 > 0.0).map(|(n, d)| (n.as_str(), d.1))
    }
    /// One tick. `blocked` says whether someone is where a door is about to be solid; it then
    /// opens again. Returns the names of doors that did.
    pub fn step(&mut self, cabin: &Cabin, dt: f64, blocked: impl Fn(&Block) -> bool) -> Vec<String> {
        let mut told = Vec::new();
        for (name, d) in &mut self.0 {
            let Some(door) = cabin.door(name).filter(|_| d.0 != d.1) else {
                continue;
            };
            let by = dt / door.seconds.max(0.1);
            let next = if d.1 > d.0 { (d.0 + by).min(1.0) } else { (d.0 - by).max(0.0) };
            let solid = if d.1 > d.0 { When::Open } else { When::Shut };
            let turns_solid = if solid == When::Open { d.0 < WIDE && next >= WIDE } else { d.0 >= WIDE && next < WIDE };
            let parts = cabin.solids.iter().filter(|s| s.door.as_ref() == Some(name) && s.when == Some(solid));
            let mut parts = parts.map(|s| Block { at: s.pos, half: s.half, rot: s.quat.normalize(), point: None });
            if turns_solid && solid == When::Shut && parts.any(|b| blocked(&b)) {
                d.1 = 1.0;
                told.push(name.clone());
            } else {
                d.0 = next;
            }
        }
        told
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn the_tern_has_what_the_first_delivery_needs() {
        let tern = cabin("tern").unwrap();
        assert!(cabin("nothing").is_none());
        let pilot = tern.seat("seat_pilot").unwrap();
        assert!(pilot.pose(EntityId(1)).forward().distance(DVec3::NEG_Z) < 1e-9);
        assert_eq!(tern.room(pilot.pos).unwrap().name, "cockpit");
        assert!(tern.door("door_side").unwrap().is_outer() && tern.door("door_cargo").unwrap().is_outer());
        assert!(tern.crates.len() >= 24);
        for s in &tern.solids {
            assert!(s.half.min_element() > 0.0, "{} has no size", s.pos);
            assert_eq!(s.door.is_some(), s.when.is_some());
            assert!(s.door.as_ref().is_none_or(|d| tern.door(d).is_some()), "{:?}", s.door);
        }
    }

    #[test]
    fn an_open_door_swaps_its_wall_for_its_ramp_and_never_shuts_on_anyone() {
        let tern = cabin("tern").unwrap();
        let mut doors = CabinDoors::default();
        let sill = tern.door("door_cargo").unwrap().pos + DVec3::Y;
        let there = |d: &CabinDoors, at: DVec3| tern.solid(d).any(|b| matches!(b.nearest(at), crate::place::Nearest::Inside { .. }));
        let wall = |d: &CabinDoors| there(d, sill);
        let ramp = |d: &CabinDoors| [DVec3::new(-3.6, -2.05, -9.0), DVec3::new(-6.5, -3.0, -9.0)].map(|at| there(d, at));
        assert!(wall(&doors) && ramp(&doors) == [false; 2]);
        doors.set("door_cargo", true);
        (0..30 * 7).for_each(|_| drop(doors.step(tern, 1.0 / 30.0, |_| false)));
        assert!(!wall(&doors) && doors.open("door_cargo") == 1.0);
        assert_eq!(ramp(&doors), [true; 2]);
        doors.set("door_cargo", false);
        let told = (0..30 * 7).filter(|_| !doors.step(tern, 1.0 / 30.0, |_| true).is_empty()).count();
        assert_eq!((told, doors.open("door_cargo")), (1, 1.0));
    }
}
