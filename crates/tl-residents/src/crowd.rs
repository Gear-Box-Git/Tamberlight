//! Which residents are seen, and where they stand. A few spots at each address have been picked in the
//! built world (`data/characters/setting/spots.ron`), clear of walls and of the named characters. Whoever is
//! at that address by the clock and awake can stand on one. Nothing here is saved.

use crate::{mix, residents::Resident, stage::{Act, Busy, Near, Spot}, Population, Setting, Stages};
use glam::DVec3;
use serde::Deserialize;
use std::collections::BTreeMap;

/// A place for one resident to stand.
#[derive(Clone, Debug, PartialEq)]
pub struct Stand {
    /// "place/spot", as in `places.ron`.
    pub address: String,
    pub spot: Spot,
    pub busy: Busy,
}

/// A line of `spots.ron`.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Line {
    near: Near,
    at: (f64, f64, f64),
    #[serde(default)]
    yaw: f64,
    #[serde(default)]
    busy: Busy,
}

/// One person seen stands for this many who are there.
const EACH: usize = 6;
/// The same in a port's ship hall, which is where whoever flies or has just landed goes.
const EACH_IN_HALL: usize = 2;
/// But where so few live, as at an outpost, everybody who is up is seen.
const FEW: u32 = 40;
/// One spot in this many stays free, so that there is somewhere to walk to.
const FREE: usize = 5;
/// The chance, each minute of the town's, that somebody goes to see to something elsewhere in the building,
/// and that they then go back: one in so many.
const ERRAND: u64 = 10;
const BACK: u64 = 8;

/// `spots.ron`, in the order that both server and client number them.
#[derive(Clone, Debug, Default, Deserialize)]
#[serde(transparent)]
pub(crate) struct Listed(BTreeMap<String, Vec<Line>>);

impl Listed {
    pub fn into_stands(self) -> Vec<Stand> {
        self.0.into_iter().flat_map(|(address, all)| all.into_iter().map(move |l| Stand { address: address.clone(), spot: Spot { near: l.near, at: l.at, yaw: l.yaw }, busy: l.busy })).collect()
    }
}

/// Who is awake at each address.
#[derive(Clone, Debug, Default)]
pub struct Awake(BTreeMap<String, Vec<u32>>);

impl Awake {
    /// Goes through everybody, so once a minute is plenty.
    pub fn at(population: &Population, setting: &Setting, minute: u64) -> Self {
        let mut all: BTreeMap<String, Vec<u32>> = setting.stands.iter().map(|s| (s.address.clone(), Vec::new())).collect();
        for (r, address) in population.awake(setting, minute) {
            if let Some(v) = all.get_mut(&address) {
                v.push(r.id);
            }
        }
        Self(all)
    }

    pub fn count(&self, address: &str) -> usize {
        self.0.get(address).map_or(0, Vec::len)
    }
}

/// How the address of a port's ship hall ends.
pub const SHIP_HALL: &str = "/ship_hall";

/// The residents standing in one building, by the number of their spot. Where several are built alike, such
/// as Corrin's hangars, each has its share of the people.
#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub struct Crowd(BTreeMap<u16, u32>);

impl Crowd {
    pub fn iter(&self) -> impl Iterator<Item = (u16, u32)> + '_ {
        self.0.iter().map(|(s, r)| (*s, *r))
    }

    pub fn spot_of(&self, resident: u32) -> Option<u16> {
        self.iter().find(|(_, r)| *r == resident).map(|(s, _)| s)
    }

    /// Lets those go who have left the building, and fills their places. Whoever is due at another address
    /// here walks over to it, and now and then somebody has an errand and changes places. `spots` are those of
    /// this building, which is number `which` of `of` built alike.
    pub fn refresh(&mut self, setting: &Setting, awake: &Awake, spots: &[u16], which: u32, of: u32, minute: u64) {
        let address = |s: u16| setting.stands[usize::from(s)].address.as_str();
        let mut wanted: BTreeMap<&str, Vec<u16>> = BTreeMap::new();
        for s in spots {
            wanted.entry(address(*s)).or_default().push(*s);
        }
        let mine = |r: &u32| r % of == which;
        let due: BTreeMap<u32, &str> = wanted.keys().flat_map(|a| awake.0.get(*a).into_iter().flatten().copied().filter(mine).map(move |r| (r, *a))).collect();
        self.0.retain(|_, r| due.contains_key(r));
        let count = |crowd: &Self, a: &str| crowd.0.keys().filter(|s| address(**s) == a).count();
        // Their time at one address is over and they are due at the next.
        for (spot, who) in self.0.clone() {
            let (to, roll) = (due[&who], mix(u64::from(who) ^ mix(minute)));
            let away = address(spot) != to;
            let goes = roll.is_multiple_of(if away { BACK } else { ERRAND });
            if !goes {
                continue;
            }
            // Half of the errands are where they work, and half anywhere.
            let free: Vec<u16> = spots.iter().copied().filter(|s| !self.0.contains_key(s) && ((!away && roll >> 8 & 1 == 0) || address(*s) == to)).collect();
            if let Some(next) = free.get((roll >> 16) as usize % free.len().max(1)) {
                self.0.remove(&spot);
                self.0.insert(*next, who);
            }
        }
        for (a, all) in wanted {
            let here = due.iter().filter(|(_, to)| **to == a).map(|(r, _)| *r);
            let few = a.split('/').next().and_then(|p| setting.home(p)).is_some_and(|h| h.residents < FEW);
            let each = if few { 1 } else if a.ends_with(SHIP_HALL) { EACH_IN_HALL } else { EACH };
            let most = here.clone().count().div_ceil(each).min((all.len() - all.len() / FREE).max(1));
            let mut next: Vec<u32> = here.filter(|r| self.spot_of(*r).is_none()).collect();
            next.sort_by_key(|r| mix(u64::from(*r)));
            let free: Vec<u16> = all.into_iter().filter(|s| !self.0.contains_key(s)).collect();
            let coming = most.saturating_sub(count(self, a));
            self.0.extend(free.into_iter().zip(next).take(coming));
        }
    }
}

/// What somebody looks like: `body` and `wear` as in `data/stories/stage/people.ron`, and the colour of
/// their clothes. Both ends work it out from their number and name.
pub fn looks(setting: &Setting, resident: u32, name: &str) -> (&'static str, &'static str, &'static str) {
    const DYES: [&str; 12] = ["#8FA6B8", "#C9CDD0", "#5E6B72", "#A9B7A4", "#6B5442", "#D8A24A", "#5B5148", "#7A5C6E", "#9C6B4F", "#4F6A5B", "#B7A98F", "#5A6A8C"];
    let first = name.split(' ').next().unwrap_or_default();
    let woman = setting.rules.women.iter().any(|w| w == first);
    let roll = mix(u64::from(resident) ^ 0x6c6f_6f6b) as usize;
    let body = match (woman, roll % 2) {
        (true, 0) => "f",
        (true, _) => "f2",
        (false, 0) => "m",
        (false, _) => "m2",
    };
    let wear = if (roll >> 8).is_multiple_of(4) { "dray" } else { "work" };
    (body, wear, DYES[(roll >> 16) % DYES.len()])
}

impl Population {
    pub fn get(&self, id: u32) -> Option<&Resident> {
        self.people().get(id as usize)
    }
}

/// Room a person needs, metres.
const WIDE: f64 = 0.35;
const TALL: f64 = 1.85;
/// Nobody else stands this near a named character, or anything a story puts there.
const APART: f64 = 1.5;
/// Nor this near crates to be fetched, or where they go.
const LOADING: f64 = 2.0;

/// The floor under `at`, in the place's own axes, if someone fits there: level all round, clear of
/// everything solid with doors open or shut, and not in the way of anything to use.
pub fn room_at(place: &tl_sim::place::Place, at: DVec3) -> Option<DVec3> {
    let near: Vec<_> = place.colliders.iter().filter(|b| b.at.distance(at) < b.half.length() + TALL + 1.0).collect();
    let floor = |x: f64, z: f64| near.iter().filter_map(|b| b.top(x, z)).filter(|y| (y - at.y).abs() < 0.35).fold(None, |a: Option<f64>, y| Some(a.map_or(y, |a| a.max(y))));
    let y = floor(at.x, at.z)?;
    let feet = DVec3::new(at.x, y, at.z);
    // On a wheel the floor rises both ways, gently.
    let lean = place.tilt(feet);
    let level = (0..8).map(|i| lean * (DVec3::Z.rotate_y(f64::from(i) * 0.785) * WIDE) + feet).all(|p| floor(p.x, p.z).is_some_and(|f| (f - p.y).abs() < 0.03));
    let doors: Vec<_> = near.iter().filter_map(|b| Some(place.point(b.point.as_ref()?)?.moved(b, 1.0))).collect();
    let solid = near.iter().copied().chain(&doors);
    let clear = |b: &tl_sim::place::Block| {
        (1..=10).map(|i| feet + DVec3::Y * (TALL * f64::from(i) / 10.0)).all(|p| match b.nearest(p) {
            tl_sim::place::Nearest::Outside(q) => (q - p).with_y(0.0).length() > WIDE || (q.y - p.y).abs() > 0.15,
            tl_sim::place::Nearest::Inside { .. } => false,
        })
    };
    let in_use = place.points.iter().any(|p| p.at.distance(feet) < 1.2) || place.spawns.iter().any(|s| s.at.distance(feet) < 1.0);
    (level && !in_use && solid.into_iter().all(clear)).then_some(feet)
}

/// What a resident at `at` in this building would be in the way of, if anything.
pub fn clear_of(stages: &Stages, building: &str, at: DVec3) -> Option<String> {
    let here = |spot: &Spot, apart: f64| matches!(&spot.near, Near::Place(p) if p == building) && DVec3::from(spot.at).distance(at) < apart;
    let named = stages.spots().find(|(_, s)| here(s, APART)).map(|(what, _)| what);
    named.or_else(|| {
        let tasks = stages.beats.values().flat_map(|b| b.values()).flat_map(|s| &s.tasks);
        tasks.filter_map(|t| if let Act::Bring { from, .. } = &t.act { Some((t, from)) } else { None }).find(|(t, from)| here(from, LOADING) || here(&t.spot, LOADING)).map(|(t, _)| t.text.clone())
    })
}
