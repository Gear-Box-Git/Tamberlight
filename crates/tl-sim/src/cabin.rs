//! The inside of a ship, from the file its builder writes. Everything is in the ship's own axes.

use crate::{docks::{self, ShipDock}, place::Block};
use glam::{BVec3, DMat3, DQuat, DVec3};
use serde::Deserialize;
use std::{collections::BTreeMap, sync::{Arc, OnceLock}};
use tl_core::{EntityId, FrameId, Pose};
use tl_flight::ShipSpec;
use tl_foot::{testworld::{Convex, Side}, Capsule, Ladder};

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
    /// Doors that fit a station's port, best first.
    #[serde(default)]
    pub docks: Vec<ShipDock>,
    /// How far its walls and ramps go from its middle, metres.
    #[serde(skip)]
    pub reach: f64,
    solids: Vec<Solid>,
    /// Middle and radius of a ball round each of `solids`, in the same order.
    #[serde(skip)]
    balls: OnceLock<Vec<[f32; 4]>>,
    /// The outside of the hull, as pieces with no hollows.
    #[serde(default)]
    shape: Vec<Piece>,
    #[serde(skip)]
    hull: OnceLock<Vec<Arc<[Side]>>>,
    #[serde(skip)]
    ramps: OnceLock<Vec<Arc<[Side]>>>,
    #[serde(skip)]
    bumps: OnceLock<Vec<Arc<[Side]>>>,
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

impl Cabin {
    /// Where someone works on this part of a ship, at chest height: the panel, bed or kitchen whose name has
    /// one of these words in it. Without any, the middle of the room named so, or of the biggest one.
    /// With `seat`, that of its seats which are not the pilot's comes first.
    pub fn spot(&self, words: &[&str], seat: Option<u8>) -> DVec3 {
        let free = |n: u8| self.passengers().nth(n.into()).map(|s| s.pos + DVec3::Y * 0.9);
        if let Some(at) = seat.and_then(free) {
            return at;
        }
        let term = |w: &&str| self.terms.iter().find(|t| t.name.contains(*w)).map(|t| t.pos);
        let room = |w: &&str| self.rooms.iter().find(|r| r.name.contains(*w));
        let big = || self.rooms.iter().max_by(|a, b| (a.max - a.min).element_product().total_cmp(&(b.max - b.min).element_product()));
        let middle = |r: &Room| ((r.min + r.max) * 0.5).with_y(r.min.y + 1.2);
        words.iter().find_map(term).or_else(|| words.iter().find_map(room).or_else(big).map(middle)).unwrap_or_default()
    }
}

impl Cabin {
    /// The seats that are not the pilot's.
    pub fn passengers(&self) -> impl Iterator<Item = &Seat> {
        self.seats.iter().filter(|s| s.name != "seat_pilot")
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
    /// `floor`, `ramp`, `wall`, `furniture`, or `ceiling`, which is worked out from the rooms.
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
    "stoat_crew", "stray", "tern", "tern_cargo", "tern_escort", "tern_medical", "wren",
);

fn read(model: &str) -> Cabin {
    let mut cabin: Cabin = serde_json::from_str(cabin_file(model).unwrap_or_default()).unwrap_or_else(|e| panic!("{model}.json: {e}"));
    if cabin.docks.is_empty() {
        cabin.docks = docks::not_in_file(model);
    }
    let more = shell(&cabin);
    cabin.solids.extend(more);
    cabin.reach = cabin.solids.iter().map(|s| s.pos.length() + s.half.length()).fold(0.0, f64::max);
    cabin
}

/// A lid on every room, and its walls carried up to it. The files have floors and walls, and without
/// this somebody on a table could climb over a wall and drop out through the hull.
fn shell(cabin: &Cabin) -> Vec<Solid> {
    /// Over the tops of walls, metres.
    const RIM: f64 = 0.4;
    /// Someone on a stair needs this much over it.
    const TALL: f64 = 2.3;
    /// Room for someone on a ladder or stepping off a stair.
    const HATCH: f64 = 0.7;
    const LANDING: f64 = 1.6;
    /// Walls stand no further than this outside the narrowest part of a room.
    const SLOPE: f64 = 3.5;
    const WALL: f64 = 0.2;
    /// Between a ceiling and the deck of the room on top of it, at most.
    const DECK: f64 = 1.2;
    let extra = |pos: DVec3, half: DVec3, quat: DQuat| Solid { pos, half, quat, kind: "ceiling".into(), door: None, when: None };
    // Whether something this big would be in the way at a door or a ladder.
    let in_the_way = |at: DVec3, half: DVec3| {
        let near = |p: DVec3| p.y < at.y + half.y + 1.0 && p.y > at.y - half.y - 2.3 && ((p - at).with_y(0.0).abs() - half.with_y(0.0)).max(DVec3::ZERO).length() < 1.0;
        cabin.doors.iter().any(|d| near(d.pos)) || cabin.ladders.iter().any(|l| near(l.foot) || near(l.top))
    };
    let mut out = Vec::new();
    for room in &cabin.rooms {
        let top = room.max.y;
        // The walls round it, and which side of it each is on.
        let (mid, half) = ((room.min + room.max) * 0.5, (room.max - room.min) * 0.5);
        let side = |s: &Solid| {
            let q = s.quat.normalize();
            let off = s.pos - mid;
            if s.kind != "wall" || s.door.is_some() || (q * DVec3::Y).y < 0.999 || s.pos.y - s.half.y > top - 0.1 || s.pos.y + s.half.y < room.min.y + 0.3 {
                return None;
            }
            [DVec3::X, DVec3::Z].into_iter().find_map(|a| {
                let beside = (off * (DVec3::X + DVec3::Z - a)).abs().element_sum() < half.dot(DVec3::X + DVec3::Z - a) + 0.1;
                let thin = (q * s.half).abs().dot(a) < 0.5;
                let at = off.dot(a);
                // Round a nose it is the last one that way.
                let last = || {
                    let along = DVec3::X + DVec3::Z - a;
                    at.abs() > half.dot(a) * 0.4 && !cabin.solids.iter().any(|w| {
                        let off = w.pos - mid;
                        w.kind == "wall" && off.dot(a) * at.signum() > at.abs() + 0.05 && off.dot(a).abs() < half.dot(a) + SLOPE && ((w.pos - s.pos) * along).length() < w.half.dot(along) + s.half.dot(along) * 0.5
                            && w.pos.y + w.half.y > s.pos.y - s.half.y + 0.1 && w.pos.y - w.half.y < s.pos.y + s.half.y - 0.1
                    })
                };
                (beside && thin && at.abs() < half.dot(a) + SLOPE && (at.abs() > half.dot(a) - 1.0 || last())).then_some(a * at.signum())
            })
        };
        let walls: Vec<_> = cabin.solids.iter().filter_map(|s| Some((s, side(s)?))).collect();
        let ladders = cabin.ladders.iter().filter(|l| l.foot.y < top && l.top.y > top - 0.5);
        let ladders = ladders.map(|l| (l.foot.min(l.top) - HATCH, l.foot.max(l.top) + HATCH));
        // The deck of a room higher up closes the way itself where it should.
        let others = cabin.rooms.iter().filter(|r| r.max.y > top + 0.05 && r.min.y < top + DECK);
        let others = others.flat_map(|r| [DVec3::X, DVec3::Z].map(|a| (r.min - a * WALL, r.max + a * WALL)));
        // A stair that goes on up to a deck well above.
        let climbing = cabin.solids.iter().filter(|s| s.kind == "ramp" && s.door.is_none()).filter_map(|s| {
            let half = (s.quat.normalize() * s.half).abs();
            let high = s.pos.y + half.y;
            let to = |r: &&Room| r.min.y > high - 0.1 && r.min.y < top + 5.0 && (s.pos.cmpge(r.min - 0.5) & s.pos.cmple(r.max + 0.5) | BVec3::new(false, true, false)).all();
            (high >= top + 0.05 && cabin.rooms.iter().any(|r| to(&r))).then_some((s.pos - half - HATCH, s.pos + half + HATCH))
        });
        let open: Vec<_> = others.chain(ladders).chain(climbing).collect();
        let stairs = cabin.solids.iter().filter(|s| (s.kind == "floor" || s.kind == "ramp") && s.door.is_none());
        let stairs = stairs.filter_map(|s| {
            let q = DMat3::from_quat(s.quat.normalize());
            let half = q.x_axis.abs() * s.half.x + q.y_axis.abs() * s.half.y + q.z_axis.abs() * s.half.z;
            let high = s.pos.y + half.y;
            (high > (top - TALL).max(room.min.y + 0.1) && high < top + 0.05).then_some((s.pos - half - HATCH, s.pos + half + HATCH, high))
        });
        // Steps come down into this room from a door to a higher one.
        let down = cabin.doors.iter().filter(|d| d.pos.y > room.min.y + 0.3 && d.pos.y < top && d.joins.contains(&room.name));
        let down = down.map(|d| (d.pos - LANDING, d.pos + LANDING, d.pos.y));
        // As far as its walls, which stand further out where a hull narrows upwards.
        let (mut rim_min, mut rim_max) = (room.min - RIM, room.max + RIM);
        for (s, out_of) in &walls {
            let edge = s.pos + *out_of * (s.quat.normalize() * s.half).abs().dot(out_of.abs());
            rim_min = if out_of.min_element() < 0.0 { rim_min.min(edge * out_of.abs() + rim_min * (DVec3::ONE - out_of.abs())) } else { rim_min };
            rim_max = if out_of.max_element() > 0.0 { rim_max.max(edge * out_of.abs() + rim_max * (DVec3::ONE - out_of.abs())) } else { rim_max };
        }
        let raised: Vec<_> = stairs.chain(down).map(|(a, b, high)| (a.max(rim_min), b.min(rim_max), high)).filter(|(a, b, _)| a.x < b.x && a.z < b.z).collect();
        let cut = |from: Vec<(DVec3, DVec3)>, holes: &[(DVec3, DVec3)]| holes.iter().fold(from, |l, (a, b)| l.into_iter().flat_map(|l| without(l, *a, *b)).collect());
        let mut lids: Vec<_> = cut(cut(vec![(rim_min, rim_max)], &open), &raised.iter().map(|r| (r.0, r.1)).collect::<Vec<_>>()).into_iter().map(|l| (l, top)).collect();
        // Over a stair the lid is higher, but not by enough to climb onto the rest of it.
        for (a, b, high) in &raised {
            let higher: Vec<_> = raised.iter().filter(|r| r.2 > *high).map(|r| (r.0, r.1)).collect();
            // It may reach the room above, whose own deck closes the way. It would stand up out of that
            // deck as a step nobody can see.
            let y = (high + TALL).max(top);
            let above: Vec<_> = cabin.rooms.iter().filter(|r| r.name != room.name && r.min.y < y + 0.2 && r.min.y > top && r.max.y > y).map(|r| (r.min, r.max)).collect();
            lids.extend(cut(cut(cut(vec![(*a, *b)], &open), &higher), &above).into_iter().map(|l| (l, y)));
        }
        out.extend(lids.into_iter().filter(|((a, b), _)| b.x - a.x > 0.02 && b.z - a.z > 0.02).map(|((a, b), y)| extra(((a + b) * 0.5).with_y(y + 0.1), ((b - a) * 0.5).with_y(0.1), DQuat::IDENTITY)));

        // Where one length of a wall stands further out than the next, the way round its end.
        for (n, (s, out_of)) in walls.iter().enumerate() {
            let along = DVec3::X + DVec3::Z - out_of.abs();
            for (w, _) in walls[n + 1..].iter().filter(|w| w.1 == *out_of) {
                let off = w.pos - s.pos;
                let (low, high) = ((w.pos.y - w.half.y, s.pos.y - s.half.y), (w.pos.y + w.half.y, s.pos.y + s.half.y));
                let step = (off * out_of.abs()).length();
                let apart = (off * along).length() - w.half.dot(along) - s.half.dot(along);
                if step < 0.3 || apart.abs() > 0.1 || (low.0 - low.1).abs() > 0.15 || (high.0 - high.1).abs() > 0.15 {
                    continue;
                }
                let seam = s.pos + off * out_of.abs() * 0.5 + along * (off * along).element_sum().signum() * s.half.dot(along);
                let goes_on = walls.iter().any(|(v, o)| o == out_of && (v.pos.y - v.half.y - high.0).abs() < 0.15 && ((v.pos - s.pos) * along).length() < v.half.dot(along));
                let (low, high) = (low.0.min(low.1), if goes_on { high.0 } else { high.0.max(top) });
                let (pos, half) = (seam.with_y((low + high) * 0.5), (out_of.abs() * (step * 0.5) + along * 0.05).with_y((high - low) * 0.5));
                if step < 1.6 && !in_the_way(pos, half) {
                    out.push(extra(pos, half, DQuat::IDENTITY));
                }
            }
        }

        // Walls that end short of it.
        for (s, out_of) in &walls {
            let end = s.pos.y + s.half.y;
            let along = DVec3::X + DVec3::Z - out_of.abs();
            // Another tier of it goes on from here, further in or out.
            let next = |(w, o): &&(&Solid, DVec3)| o == out_of && w.pos.y - w.half.y < end + 0.15 && w.pos.y + w.half.y > end + 0.2 && ((w.pos - s.pos) * along).length() < w.half.dot(along) + 0.05;
            let mut tiers = walls.iter().filter(next).peekable();
            if tiers.peek().is_some() {
                for (w, _) in tiers {
                    let step = ((w.pos - s.pos) * out_of.abs()).length();
                    // One that starts at the deck is another wall, not the next tier of this one.
                    if step > 0.3 && w.pos.y - w.half.y > end - 0.15 {
                        // Nothing closes the step between them.
                        let half = s.half * along + out_of.abs() * (step * 0.5) + along * 0.05;
                        let pos = (s.pos + (w.pos - s.pos) * out_of.abs() * 0.5).with_y(end - 0.05);
                        if !in_the_way(pos, half.with_y(0.05)) {
                            out.push(extra(pos, half.with_y(0.05), DQuat::IDENTITY));
                        }
                    }
                }
                // Behind one that leans in, this one still has to go up.
                if walls.iter().filter(next).any(|(w, _)| (w.pos - s.pos).dot(*out_of) > -0.3) {
                    continue;
                }
            }
            let beyond = s.pos + *out_of * 0.7;
            let beside = cabin.rooms.iter().filter(|r| r.name != room.name && (beyond.cmpge(r.min - 0.1) & beyond.cmple(r.max + 0.1) | BVec3::new(false, true, false)).all());
            // Up to the next door off a stairwell, whose own walls go on from there.
            let to = beside.filter(|r| r.max.y > end + 0.2).fold(top, |to, r| to.min(r.min.y));
            if to > end + 0.05 {
                out.push(extra(s.pos.with_y((end + to) * 0.5), s.half.with_y((to - end) * 0.5), s.quat.normalize()));
            }
        }
    }
    out
}

/// What is left of a rectangle, seen from above, once another is cut out of it.
fn without((a, b): (DVec3, DVec3), min: DVec3, max: DVec3) -> Vec<(DVec3, DVec3)> {
    if min.x >= b.x || max.x <= a.x || min.z >= b.z || max.z <= a.z {
        return vec![(a, b)];
    }
    let (left, right) = (min.x.max(a.x), max.x.min(b.x));
    let mut out = vec![];
    out.extend((left > a.x).then(|| (a, b.with_x(left))));
    out.extend((right < b.x).then(|| (a.with_x(right), b)));
    out.extend((min.z > a.z).then(|| (a.with_x(left), b.with_x(right).with_z(min.z))));
    out.extend((max.z < b.z).then(|| (a.with_x(left).with_z(max.z), b.with_x(right))));
    out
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
    /// What sticks out of the hull, such as legs, turrets and cranes, as one box for each `LUMP` of space it fills.
    pub(crate) fn bumps(&self) -> &[Arc<[Side]>] {
        const LUMP: f64 = 2.0;
        self.bumps.get_or_init(|| {
            let mut lumps: BTreeMap<[i32; 3], (DVec3, DVec3)> = BTreeMap::new();
            let hull: Vec<_> = self.hull().iter().map(|sides| Convex { sides: sides.clone(), centre: DVec3::ZERO, rot: DQuat::IDENTITY, vel: DVec3::ZERO, spin: DVec3::ZERO }).collect();
            let dot = Capsule { radius: 0.01, height: 0.02 };
            for s in self.solids.iter().filter(|s| s.kind == "hull") {
                let q = DMat3::from_quat(s.quat.normalize());
                let half = q.x_axis.abs() * s.half.x + q.y_axis.abs() * s.half.y + q.z_axis.abs() * s.half.z;
                if hull.iter().any(|h| h.gap(dot, s.pos, DVec3::Y).0 < 0.2) {
                    continue;
                }
                let lump = lumps.entry((s.pos / LUMP).floor().as_ivec3().to_array()).or_insert((DVec3::INFINITY, DVec3::NEG_INFINITY));
                *lump = (lump.0.min(s.pos - half), lump.1.max(s.pos + half));
            }
            // Close to a way in there is a clear way, if not a wide one.
            let ways: Vec<_> = self.doors.iter().filter(|d| d.is_outer()).filter_map(|d| self.way_out(d)).collect();
            let apart = |lo: DVec3, hi: DVec3| ways.iter().all(|w| (0..12).map(|i| w.at + w.out * (w.long + 4.0) * f64::from(i) / 11.0).all(|p| p.distance(p.clamp(lo, hi)) > 2.0));
            lumps.values().filter(|(lo, hi)| apart(*lo, *hi)).map(|(lo, hi)| Convex::round(&(0..8).map(|i| DVec3::new(if i & 1 == 0 { lo.x } else { hi.x }, if i & 2 == 0 { lo.y } else { hi.y }, if i & 4 == 0 { lo.z } else { hi.z })).collect::<Vec<_>>())).collect()
        })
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
    /// Whether someone aboard who is in none of the rooms is still in the ship: on a stair or a ladder
    /// between two of them, or anywhere in the hull while every way out is shut.
    pub(crate) fn between_rooms(&self, doors: &CabinDoors, at: DVec3) -> bool {
        let within = |p: DVec3| self.rooms.iter().any(|r| (p + DVec3::Y * 0.1).cmpge(r.min - 0.3).all() && p.cmple(r.max + 0.3).all());
        let mut ladders = self.ladders.iter().filter(|l| within(l.foot) && within(l.top));
        if ladders.any(|l| at.y > l.foot.y - 0.5 && at.y < l.top.y + 0.5 && (at - l.foot).with_y(0.0).length() < 1.5) {
            return true;
        }
        let shut = self.doors.iter().filter(|d| d.is_outer()).all(|d| doors.open(&d.name) <= 0.0);
        let in_hull = |p: DVec3| self.hull().iter().any(|sides| sides.iter().all(|(n, far)| n.dot(p) < *far));
        shut && (in_hull(at) || in_hull(at + DVec3::Y * 0.9)) || self.stair_under(at)
    }
    /// Whether an inside stair is close under someone.
    fn stair_under(&self, at: DVec3) -> bool {
        let mut stairs = self.solids.iter().filter(|s| s.kind == "ramp" && s.door.is_none());
        stairs.any(|s| {
            let turn = s.quat.normalize().inverse();
            let off = turn * (at - s.pos);
            off.x.abs() < s.half.x + 0.3 && off.z.abs() < s.half.z + 0.3 && off.y > -s.half.y - 0.1 && off.y < s.half.y + 1.5
        })
    }
    /// Whether a spot is by a door to the outside, or a ladder.
    pub(crate) fn by_way_in(&self, at: DVec3) -> bool {
        let doors = self.doors.iter().filter(|d| d.is_outer()).map(|d| (d.pos, d.size[0] * 0.5 + 1.2));
        let ladders = self.ladders.iter().flat_map(|l| [(l.foot, 1.5), (l.top, 1.5)]);
        doors.chain(ladders).any(|(p, by)| (at.y - p.y).abs() < 1.5 && (at - p).with_y(0.0).length() < by)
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
        let port = self.port(docked);
        self.solids.iter().filter(move |s| s.there(doors, port)).map(Solid::block).chain(port.map(ShipDock::lip))
    }
    /// Those of `solid_docked` that may reach to within `reach` of a point, in the same order. A step
    /// asks this for every person, and big ships have more than a thousand boxes.
    pub fn solid_near<'a>(&'a self, doors: &'a CabinDoors, docked: Option<&'a str>, at: DVec3, reach: f64) -> impl Iterator<Item = Block> + 'a {
        let balls = self.balls.get_or_init(|| {
            // A little more than they are, for what is lost by rounding.
            self.solids.iter().map(|s| [s.pos.x as f32, s.pos.y as f32, s.pos.z as f32, s.half.length() as f32 + 0.001]).collect()
        });
        let ([x, y, z], far) = (at.as_vec3().to_array(), reach as f32);
        let round = move |b: &[f32; 4]| (b[0] - x).powi(2) + (b[1] - y).powi(2) + (b[2] - z).powi(2) < (b[3] + far).powi(2);
        let close = balls.iter().zip(&self.solids).filter(move |(b, _)| round(b)).map(|(_, s)| s);
        let port = self.port(docked);
        let solids = close.filter(move |s| s.pos.distance(at) < reach + s.half.length() && s.there(doors, port)).map(Solid::block);
        solids.chain(port.map(ShipDock::lip).filter(move |b| b.at.distance(at) < reach + b.half.length()))
    }
    fn port(&self, docked: Option<&str>) -> Option<&ShipDock> {
        docked.and_then(|d| self.docks.iter().find(|k| k.door == d))
    }
}

impl Solid {
    /// Whether it is there with the doors as they are. Steps and their rails stay folded in at a port.
    fn there(&self, doors: &CabinDoors, port: Option<&ShipDock>) -> bool {
        let folds = |k: &ShipDock| self.door.as_ref() == Some(&k.door) && (self.kind == "ramp" || (self.pos - k.pos).dot(k.faces) > 0.0);
        match (&self.door, self.when) {
            (_, Some(When::Open)) if port.is_some_and(folds) => false,
            (Some(d), Some(when)) => (when == When::Open) == (doors.open(d) >= WIDE),
            _ => true,
        }
    }
    fn block(&self) -> Block {
        Block { at: self.pos, half: self.half, rot: self.quat.normalize(), point: None }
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
    fn every_room_has_a_lid_above_the_heads_of_people_in_it() {
        for model in SHIPS {
            let c = cabin(model).unwrap();
            for r in &c.rooms {
                let mid = (r.min + r.max) * 0.5;
                let over = |s: &&Solid| {
                    let q = DMat3::from_quat(s.quat.normalize());
                    let half = q.x_axis.abs() * s.half.x + q.y_axis.abs() * s.half.y + q.z_axis.abs() * s.half.z;
                    s.pos.y + half.y > r.min.y + 1.9 && (s.pos.x - mid.x).abs() <= half.x && (s.pos.z - mid.z).abs() <= half.z
                };
                assert!(c.solids.iter().any(|s| over(&s)), "{model}: {} is open to the sky", r.name);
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

    /// Run with `--ignored --nocapture` in release for the time each way takes.
    fn near_both_ways(model: &str, spots: usize) -> [std::time::Duration; 2] {
        let c = cabin(model).unwrap();
        let mut took = [std::time::Duration::ZERO; 2];
        for doors in [CabinDoors::default(), c.all_open()] {
            for i in 0..spots {
                let part = |k: f64| (i as f64 * k).fract() * 2.0 - 1.0;
                let at = DVec3::new(part(0.618), part(0.414) * 0.4, part(0.732)) * c.reach;
                let docked = (i % 2 == 0).then_some("door_side");
                let t = std::time::Instant::now();
                let slow: Vec<_> = c.solid_docked(&doors, docked).filter(|b| b.at.distance(at) < 1.5 + b.half.length()).collect();
                took[0] += t.elapsed();
                let t = std::time::Instant::now();
                let fast: Vec<_> = c.solid_near(&doors, docked, at, 1.5).collect();
                took[1] += t.elapsed();
                assert_eq!(format!("{slow:?}"), format!("{fast:?}"), "{model} at {at}");
            }
        }
        took.map(|t| t / (2 * spots) as u32)
    }

    #[test]
    fn the_quick_way_finds_the_same_boxes_in_the_same_order() {
        for model in ["tern", "shoal", "nocturne", "wren"] {
            near_both_ways(model, 300);
        }
    }

    #[test]
    #[ignore = "a measurement"]
    fn how_long_finding_boxes_takes() {
        for model in ["wren", "gannet", "shoal", "tern"] {
            println!("{model}: {} boxes, all then near {:?}", cabin(model).unwrap().solids.len(), near_both_ways(model, 5000));
        }
    }

    /// The ceiling over a stair in the corridor below stood 20 cm up out of the deck, across the door of
    /// the Slow Lorry's sick bay.
    #[test]
    fn no_unseen_ceiling_stands_up_out_of_a_deck() {
        let mut bad = vec![];
        for model in SHIPS {
            let cabin = cabin(model).unwrap();
            for s in cabin.solids.iter().filter(|s| s.kind == "ceiling" && s.half.y == 0.1) { // lids, not steps in a wall
                let (low, high) = (s.pos - s.half, s.pos + s.half);
                for r in cabin.rooms.iter().filter(|r| low.y > r.min.y + 0.05 && low.y < r.min.y + 1.0 && high.y < r.max.y - 0.5) {
                    let (a, b) = (low.max(r.min + 0.1), high.min(r.max - 0.1));
                    if a.x < b.x && a.z < b.z {
                        bad.push(format!("{model} {}: {low:.2} to {high:.2}", r.name));
                    }
                }
            }
        }
        assert!(bad.is_empty(), "{}", bad.join("\n"));
    }
}
