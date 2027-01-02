//! `data/fight/fight.ron`, built into the program.

use serde::Deserialize;
use std::collections::BTreeMap;
use tl_body::Grade;
use tl_gear::{
    armour::Weight,
    catalogue::{Catalogue, Maker},
};
use tl_sim::scene;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Deserialize)]
pub enum Side {
    Law,
    Folk,
    Outlaw,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct KindSpec {
    pub side: Side,
    pub names: Vec<String>,
    pub gun: Option<String>,
    pub armour: Option<(Maker, Weight)>,
    pub miss: f64,
    pub react: f64,
    pub sees: f64,
    pub bounty: i64,
    pub back: i64,
}

/// When someone stands there.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Deserialize)]
pub enum When {
    #[default]
    Always,
    /// While the area's threat is at this level or above.
    From(tl_law::Level),
    /// Once an outlaw has been about for as long as help takes to arrive.
    SentFor,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Group {
    pub kind: String,
    pub place: String,
    #[serde(default)]
    pub spots: Vec<String>,
    /// More places to stand, in the place's own axes: x, y, z and degrees to turn.
    #[serde(default)]
    pub at: Vec<(f64, f64, f64, f64)>,
    #[serde(default)]
    pub when: When,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct BedPoint {
    pub place: String,
    pub point: String,
    pub name: String,
    pub grade: Grade,
    /// The most supplies it holds, and the seconds until the town brings one more. A first aid box
    /// at home never runs out, so that everyone always has somewhere to wake.
    #[serde(default)]
    pub stock: Option<(u32, f64)>,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CameraSpot {
    pub place: String,
    pub spot: String,
    pub way: (f64, f64),
    pub high: f64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Deserialize)]
pub enum Ware {
    Guns,
    Parts,
    Ammo,
    Blades,
    Thrown,
    Armour,
    Care,
    Supplies,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Shelf {
    pub place: String,
    pub point: String,
    pub sells: Vec<Ware>,
}

/// Beds of an outpost that are better than a bunk: those whose name begins with `beds`. The first that fits counts.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Ward {
    pub place: String,
    pub beds: String,
    pub grade: Grade,
    /// The most it holds, and the seconds until one more comes.
    pub stock: (u32, f64),
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct FightData {
    pub air: f64,
    pub pack_waits: i64,
    pub hearing: f64,
    pub again: i64,
    pub dead_percent: i64,
    pub kinds: BTreeMap<String, KindSpec>,
    pub groups: Vec<Group>,
    pub beds: Vec<BedPoint>,
    /// How far from a clinic at an outpost someone can die and still be carried there, metres.
    pub near: f64,
    pub wards: Vec<Ward>,
    pub cameras: Vec<CameraSpot>,
    pub shelves: Vec<Shelf>,
    /// What is sold at a point of this name, wherever there is one.
    pub counters: BTreeMap<String, Vec<Ware>>,
    pub dressing_price: i64,
    /// Taking away every scar that injuries left.
    pub scar_price: i64,
    pub ammo_price: f64,
    /// One medical supply, and how many a ship's sick bay holds.
    pub supply_price: i64,
    pub ship_stock: u32,
}

impl FightData {
    pub fn standard() -> Self {
        ron::from_str(include_str!("../../../../data/fight/fight.ron")).expect("data/fight/fight.ron")
    }

    /// What this point of this place sells, if it sells anything.
    pub fn sells(&self, place: &str, point: &str) -> Option<&[Ware]> {
        let own = self.shelves.iter().find(|s| s.place == place && s.point == point).map(|s| &s.sells);
        own.or_else(|| self.counters.get(point)).map(Vec::as_slice)
    }

    /// The same without what stands at outposts, if they are not in the world this program plays in.
    pub fn here() -> Self {
        let mut all = Self::standard();
        if !tl_world::outposts_open() {
            let world = tl_world::World::with_sites();
            let here = |place: &str| world.site(place).is_none();
            all.groups.retain(|g| here(&g.place));
            all.beds.retain(|b| here(&b.place));
            all.shelves.retain(|s| here(&s.place));
        }
        all
    }

    /// Every name in the file must exist.
    pub fn check(&self, cat: &Catalogue) -> Result<(), String> {
        let point = |place: &str, name: &str| scene().iter().any(|b| b.name == place && b.place.point(name).is_some());
        for g in &self.groups {
            self.kinds.get(&g.kind).ok_or(format!("no kind {}", g.kind))?;
            let place = scene().iter().find(|b| b.name == g.place).ok_or(format!("no place {}", g.place))?;
            if let Some(s) = g.spots.iter().find(|s| place.place.spawn(s).is_none()) {
                return Err(format!("no spot {s} in {}", g.place));
            }
        }
        if let Some(k) = self.kinds.values().find(|k| k.names.is_empty() || k.gun.as_ref().is_some_and(|g| cat.gun(g).is_none())) {
            return Err(format!("no names or no such gun: {k:?}"));
        }
        // The outposts are only there when they are switched on.
        let wards = self.wards.iter().filter(|_| tl_world::outposts_open());
        if let Some(w) = wards.into_iter().find(|w| !scene().iter().any(|b| b.name == w.place && b.place.points.iter().any(|p| p.kind == "bed" && p.name.starts_with(&w.beds)))) {
            return Err(format!("no beds {} in {}", w.beds, w.place));
        }
        let points = self.beds.iter().map(|b| (&b.place, &b.point)).chain(self.shelves.iter().map(|s| (&s.place, &s.point)));
        match points.into_iter().find(|(place, p)| !point(place, p)) {
            Some((place, p)) => Err(format!("no point {p} in {place}")),
            None => Ok(()),
        }
    }
}
