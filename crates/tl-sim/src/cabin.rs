//! The inside of a ship, from the file its builder writes. Everything is in the ship's own axes.

use crate::place::Block;
use glam::{DQuat, DVec3};
use serde::Deserialize;
use std::{collections::BTreeMap, sync::{Arc, OnceLock}};
use tl_core::{EntityId, FrameId, Pose};
use tl_flight::ShipSpec;
use tl_foot::{testworld::{Convex, Side}, Ladder};

#[derive(Clone, Debug, Deserialize)]
pub struct Cabin {
    pub seats: Vec<Seat>,
    pub doors: Vec<CabinDoor>,
    pub rooms: Vec<Room>,
    /// Where crates stand in the hold, bottom ones first.
    pub crates: Vec<CrateSpot>,
    #[serde(default)]
    pub terms: Vec<Term>,
    /// Where people on the ground come aboard.
    pub entries: Vec<Entry>,
    pub ladders: Vec<Rungs>,
    /// How far its walls and ramps go from its middle, metres.
    #[serde(skip)]
    pub reach: f64,
    solids: Vec<Solid>,
    /// The outside of the hull, as pieces with no hollows.
    #[serde(default)]
    shape: Vec<Piece>,
    #[serde(skip)]
    hull: OnceLock<Vec<Arc<[Side]>>>,
    #[serde(skip)]
    ramps: OnceLock<Vec<Arc<[Side]>>>,
    #[serde(skip)]
    pub(crate) routes: OnceLock<Vec<crate::spacewalk::Route>>,
}

#[derive(Clone, Debug, Deserialize)]
struct Piece {
    points: Vec<DVec3>,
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
    /// How wide and high the way through is.
    pub size: [f64; 2],
    /// The rooms on either side, or `outside`.
    pub joins: [String; 2],
    /// What moves with it, which is how an [`Entry`] names it.
    pub group: String,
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

/// Something on a wall to use. `pos` is at hand height.
#[derive(Clone, Debug, Deserialize)]
pub struct Term {
    pub name: String,
    pub pos: DVec3,
    /// Out of the wall.
    pub faces: DVec3,
    pub reach: f64,
}

impl Term {
    /// Every ship's builder names its sick bay's beds alike.
    pub fn heals(&self) -> bool {
        self.name.starts_with("term_med")
    }
}

/// The foot of a ramp or stair, or a place on the ground to climb from.
#[derive(Clone, Debug, Deserialize)]
pub struct Entry {
    pub name: String,
    pub pos: DVec3,
    pub group: Option<String>,
}

/// A ladder that is part of a ship.
#[derive(Clone, Debug, Deserialize)]
pub struct Rungs {
    pub name: String,
    /// On the floors it leads from and to, where someone stands.
    pub foot: DVec3,
    pub top: DVec3,
    /// Towards the climber.
    pub faces: DVec3,
}

#[derive(Clone, Debug, Deserialize)]
struct Solid {
    pos: DVec3,
    half: DVec3,
    quat: DQuat,
    /// `floor`, `ramp`, `wall` or `furniture`.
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
pub(crate) const WIDE: f64 = 0.8;
/// How near someone must be to use a door or seat, metres.
const REACH: f64 = 2.0;
/// The same for someone on the ground, from the foot of the ramp.
const FOOT: f64 = 3.0;

macro_rules! ships {
    ($($name:literal),* $(,)?) => {
        /// Every ship model there is.
        pub const SHIPS: &[&str] = &[$($name),*];

        /// The file of a ship model, for whoever needs parts of it that are not here.
        pub fn cabin_file(model: &str) -> Option<&'static str> {
            match model {
                $($name => Some(include_str!(concat!("../../../client/assets/ships/", $name, "/", $name, ".json"))),)*
                _ => None,
            }
        }

        /// The inside of a ship model, if it has been built.
        pub fn cabin(model: &str) -> Option<&'static Cabin> {
            match model {
                $($name => {
                    static IT: OnceLock<Cabin> = OnceLock::new();
                    Some(IT.get_or_init(|| read(model)))
                })*
                _ => None,
            }
        }

        /// How a ship model flies. The same file the server reads, for prediction.
        pub fn ship_spec(model: &str) -> Option<&'static ShipSpec> {
            match model {
                $($name => {
                    static IT: OnceLock<ShipSpec> = OnceLock::new();
                    let text = include_str!(concat!("../../../data/ships/", $name, ".ron"));
                    Some(IT.get_or_init(|| ShipSpec::from_ron(text).unwrap_or_else(|e| panic!("{model}.ron: {e}"))))
                })*
                _ => None,
            }
        }
    };
}

ships!(
    "arc_44", "commons", "conger", "drudge", "evensong", "fry",
    "gannet", "linnet", "magpie", "mastiff", "meridian", "nocturne",
    "patience", "pick", "relay", "shoal", "slow_lorry", "stoat",
    "stoat_crew", "stray", "tern", "wren",
);

fn read(model: &str) -> Cabin {
    let mut cabin: Cabin = serde_json::from_str(cabin_file(model).unwrap_or_default()).unwrap_or_else(|e| panic!("{model}.json: {e}"));
    cabin.reach = cabin.solids.iter().map(|s| s.pos.length() + s.half.length()).fold(0.0, f64::max);
    cabin
}

impl Seat {
    pub fn pose(&self, ship: EntityId) -> Pose {
        Pose { frame: FrameId::Interior(ship), pos: self.pos, rot: tl_flight::state::level(self.faces, DVec3::Y) }
    }
}

impl Rungs {
    /// As `tl-foot` climbs it, in the ship's own axes.
    pub fn ladder(&self) -> Ladder {
        let bottom = self.foot - self.faces * Ladder::STAND_OFF;
        Ladder { bottom, up: DVec3::Y, out: self.faces, length: self.top.y - self.foot.y }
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
    /// The door that an entry leads to. `None` for a ladder that folds down by itself.
    pub fn way_in(&self, entry: &Entry) -> Option<&CabinDoor> {
        self.doors.iter().find(|d| d.is_outer() && Some(&d.group) == entry.group.as_ref())
    }
    /// Whether someone standing at `at`, outside, is at the foot of this door's ramp or stair.
    pub fn at_foot(&self, door: &CabinDoor, at: DVec3) -> bool {
        self.entries.iter().any(|e| Some(&door.group) == e.group.as_ref() && at.distance(e.pos) < FOOT)
    }
    pub fn ladder(&self, name: &str) -> Option<&Rungs> {
        self.ladders.iter().find(|l| l.name == name)
    }
    pub fn in_reach(at: DVec3, of: DVec3) -> bool {
        at.distance(of) < REACH
    }
    pub fn room(&self, at: DVec3) -> Option<&Room> {
        self.rooms.iter().find(|r| at.cmpge(r.min).all() && at.cmple(r.max).all())
    }
    /// The sides of each piece of the hull.
    pub fn hull(&self) -> &[Arc<[Side]>] {
        self.hull.get_or_init(|| self.shape.iter().map(|p| Convex::round(&p.points)).collect())
    }
    /// The box round the whole hull.
    pub fn extent(&self) -> (DVec3, DVec3) {
        let points = || self.shape.iter().flat_map(|p| &p.points);
        points().fold((DVec3::ZERO, DVec3::ZERO), |(lo, hi), p| (lo.min(*p), hi.max(*p)))
    }
    pub fn all_open(&self) -> CabinDoors {
        CabinDoors(self.doors.iter().map(|d| (d.name.clone(), (1.0, 1.0))).collect())
    }
    /// How high the deck is under a point: the top of the floor below it, whatever stands on that.
    pub fn deck_under(&self, at: DVec3) -> Option<f64> {
        let floors = self.solids.iter().filter(|s| s.kind == "floor" && s.quat.xyz().length() < 1e-3);
        let under = floors.filter(|s| (at.x - s.pos.x).abs() <= s.half.x && (at.z - s.pos.z).abs() <= s.half.z);
        under.map(|s| s.pos.y + s.half.y).filter(|y| *y <= at.y + 0.05).max_by(f64::total_cmp)
    }
    /// What sticks out of the hull: rails, and the ramps and stairs of the ways out, let down.
    pub(crate) fn ramps(&self) -> &[Arc<[Side]>] {
        self.ramps.get_or_init(|| {
            let down = self.solids.iter().filter(|s| s.kind == "rail" || s.kind == "ramp" && s.when == Some(When::Open));
            down.map(|s| {
                let sides = [(DVec3::X, s.half.x), (DVec3::Y, s.half.y), (DVec3::Z, s.half.z)].into_iter().flat_map(|(n, h)| [(n, h), (-n, h)]);
                let turned = sides.map(|(n, h)| (s.quat.normalize() * n, h));
                turned.map(|(n, h)| (n, h + n.dot(s.pos))).collect()
            }).collect()
        })
    }
    /// Every solid box, with the doors as they are now.
    pub fn solid<'a>(&'a self, doors: &'a CabinDoors) -> impl Iterator<Item = Block> + 'a {
        self.solid_docked(doors, None)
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
    fn every_ship_can_be_boarded_and_flown() {
        for model in SHIPS {
            let (c, spec) = (cabin(model).unwrap(), ship_spec(model).unwrap());
            assert!(c.seat("seat_pilot").is_some(), "{model} has no seat_pilot: {:?}", c.seats.iter().map(|s| &s.name).collect::<Vec<_>>());
            assert!(c.doors.iter().any(CabinDoor::is_outer), "{model} has no way in");
            let ways: Vec<_> = c.entries.iter().filter(|e| c.way_in(e).is_some()).collect();
            assert!(!ways.is_empty(), "{model} cannot be boarded from the ground");
            assert!(ways.iter().all(|e| (e.pos.y + spec.standing_height()).abs() < 0.05), "{model}: a way in does not meet the ground");
            for s in &c.solids {
                assert!(s.half.min_element() > 0.0, "{model}: {} has no size", s.pos);
                assert_eq!(s.door.is_some(), s.when.is_some(), "{model}: {}", s.pos);
                // The roof of the Magpie's hold is worked by its crane, so to people it stays shut.
                assert!(s.door.as_ref().is_none_or(|d| c.door(d).is_some() || d == "bay_top"), "{model}: no door {:?}", s.door);
            }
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
