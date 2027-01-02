use crate::{guns::Catalogue, parts::*};
use glam::DVec3;
use serde::{Deserialize, Serialize};

/// Everything about a ship's insides that does not change in play. One RON file per ship in
/// `data/systems`. Ship axes as in tl-flight: +X right, +Y up, -Z forward. Lists are indexed by
/// the numbers used everywhere else in this crate.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SystemsSpec {
    pub name: String,
    /// Half length, height and width.
    pub half: DVec3,
    /// Middle and half size of the box round the right-hand flap. None without flaps.
    #[serde(default)]
    pub flaps: Option<(DVec3, DVec3)>,
    /// Damage the hull takes before the ship is dead in space.
    pub hull: f64,
    /// Further damage the dead ship takes before it blows up.
    pub structure: f64,
    pub power: PowerSpec,
    pub shield: ShieldSpec,
    pub rooms: Vec<Room>,
    /// Pairs of rooms with a door between them.
    pub doors: Vec<(usize, usize)>,
    /// Pairs of rooms that are always open to each other: stairs, lifts and archways.
    pub passages: Vec<(usize, usize)>,
    /// Exactly one for each of the eight parts.
    pub bays: Vec<Bay>,
    pub plates: Vec<Plate>,
    pub seats: Vec<Seat>,
    pub hardpoints: Vec<Hardpoint>,
    pub racks: Vec<Rack>,
    pub tubes: Vec<Tube>,
    /// Metres a working scanner sees an ordinary ship.
    pub scan_range: f64,
    /// Flares, chaff and blinders carried, each.
    pub decoys: u16,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PowerSpec {
    /// Blocks from a healthy ordinary reactor.
    pub blocks: u8,
    /// Blocks at which each consumer does its ordinary work, in `Consumer::ALL` order.
    pub normal: [u8; 6],
    /// Most blocks each will take.
    pub most: [u8; 6],
    pub fight: [u8; 6],
    pub run: [u8; 6],
    pub work: [u8; 6],
    pub hide: [u8; 6],
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Preset {
    Fight,
    Run,
    Work,
    Hide,
}

impl PowerSpec {
    pub fn preset(&self, p: Preset) -> [u8; 6] {
        match p {
            Preset::Fight => self.fight,
            Preset::Run => self.run,
            Preset::Work => self.work,
            Preset::Hide => self.hide,
        }
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ShieldSpec {
    /// 2 (front, back) or 4 (front, back, left, right).
    pub sides: usize,
    /// Damage each side soaks up when full.
    pub strength: f64,
    /// Whole shield, damage a second at normal power.
    pub regen: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Room {
    pub name: String,
    pub at: DVec3,
    pub half: DVec3,
}

impl Room {
    pub fn volume(&self) -> f64 {
        8.0 * self.half.x * self.half.y * self.half.z
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Bay {
    pub part: PartKind,
    pub room: usize,
    pub at: DVec3,
    /// Nothing bigger fits.
    pub size: u8,
    pub fitted: Part,
    /// How far from it somebody may stand to work on it, metres along the deck.
    #[serde(default = "arm")]
    pub reach: f64,
    /// The service hatch people open to get at it. Without one it is drawn at `at`, facing the room.
    #[serde(default)]
    pub hatch: Option<Hatch>,
}

/// Where a bay's hatch sits on the fitting it belongs to.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Hatch {
    /// The middle of its frame, on the face of the fitting.
    pub at: DVec3,
    /// Straight out of that face, towards whoever works on it. Length 1.
    pub faces: DVec3,
    /// Width of the frame, metres. Its height is three quarters of that.
    pub wide: f64,
    /// How far back its own housing reaches, metres, where it stands proud of the fitting. 0 is set flush into it.
    #[serde(default)]
    pub deep: f64,
    /// How long the foot under that housing is, metres, where nothing behind carries it. 0 is none.
    #[serde(default)]
    pub foot: f64,
    /// Which way its upper edge lies, for a lid on a low top: away from whoever opens it. Zero for all others, which are upright.
    #[serde(default)]
    pub up: DVec3,
}

fn arm() -> f64 {
    1.6
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Plate {
    pub name: String,
    pub at: DVec3,
    pub hp: f64,
    /// Share of damage it keeps out while it lasts, 0..1.
    pub stops: f64,
    pub mass: f64,
    /// Extra drag area in air once it is gone, m².
    pub drag: f64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Role {
    Pilot,
    Gunner,
    Engineer,
    Scanner,
    Loader,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Seat {
    pub name: String,
    pub role: Role,
    pub room: usize,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Mount {
    /// Fires where the nose points.
    Fixed,
    /// Moves a little by itself. Costs one gun size.
    Swivel,
    /// Turret with its own seat. Costs two gun sizes. Silent until somebody sits there.
    Crewed(usize),
    /// Turret aimed on a screen from any station but the pilot's, one person to each. Costs two.
    /// Someone whose seat is itself a turret has their hands full.
    Remote,
    /// Shoots missiles by itself while at least one station besides the pilot's is filled. Costs two.
    PointDefence,
}

impl Mount {
    pub fn size_cost(self) -> u8 {
        match self {
            Mount::Fixed => 0,
            Mount::Swivel => 1,
            _ => 2,
        }
    }
    pub fn is_turret(self) -> bool {
        self.size_cost() == 2
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Hardpoint {
    pub name: String,
    pub mount: Mount,
    /// 1 to 8, before the mount takes its share.
    pub size: u8,
    pub at: DVec3,
    /// Middle of the arc.
    pub facing: DVec3,
    /// Half angle it can cover, radians.
    pub arc: f64,
    pub fitted: Option<Gun>,
}

/// A gun from `data/systems/guns.ron` in one of its sizes.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Gun {
    pub model: String,
    pub size: u8,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Rack {
    pub missile: String,
    pub count: u16,
    /// Largest missile it holds.
    pub size: u8,
    pub at: DVec3,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Tube {
    pub torpedo: String,
    pub size: u8,
    /// Where somebody has to stand to load it.
    pub room: usize,
    pub spares: u16,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum FitError {
    /// Part or gun bigger than the bay, rack or mount takes.
    TooBig { slot: String, size: u8, limit: u8 },
    /// Not in the catalogue, or not made in that size.
    Unknown(String),
    Broken(String),
}

impl SystemsSpec {
    pub fn from_ron(text: &str) -> Result<Self, String> {
        let spec: Self = ron::from_str(text).map_err(|e| e.to_string())?;
        spec.check(Catalogue::builtin()).map_err(|e| format!("{}: {e:?}", spec.name))?;
        Ok(spec)
    }

    /// One of the game's own ships, by its file name in `data/systems`, the same as in `data/ships`.
    pub fn named(name: &str) -> Option<Self> {
        let (_, text) = HULLS.iter().find(|(n, _)| *n == name)?;
        Some(Self::from_ron(text).unwrap_or_else(|e| panic!("{name}.ron: {e}")))
    }

    pub fn tern() -> Self {
        Self::named("tern").expect("built in")
    }
    /// One seat, 17 m.
    pub fn stoat() -> Self {
        Self::named("stoat").expect("built in")
    }
    /// Pilot, gunner and engineer, 24 m.
    pub fn stoat_crew() -> Self {
        Self::named("stoat_crew").expect("built in")
    }
    /// Pilot, gunner, engineer and scanner, 34 m.
    pub fn mastiff() -> Self {
        Self::named("mastiff").expect("built in")
    }
    /// Every hull there is.
    pub fn builtin() -> Vec<Self> {
        HULLS.iter().filter_map(|(n, _)| Self::named(n)).collect()
    }

    /// The server runs this on every change of fit.
    pub fn check(&self, cat: &Catalogue) -> Result<(), FitError> {
        let broken = |s: &str| Err(FitError::Broken(s.into()));
        let rooms = self.rooms.len();
        for (i, kind) in PartKind::ALL.iter().enumerate() {
            if self.bays.get(i).map(|b| b.part) != Some(*kind) {
                return broken("bays must list the eight parts once each, in order");
            }
        }
        for b in &self.bays {
            if b.size > 4 || b.room >= rooms {
                return broken("bay size or room");
            }
            if b.fitted.size > b.size {
                return Err(FitError::TooBig { slot: format!("{:?}", b.part), size: b.fitted.size, limit: b.size });
            }
        }
        if self.ways().any(|(a, b)| a >= rooms || b >= rooms || a == b) {
            return broken("door leads nowhere");
        }
        if (1..rooms).any(|r| self.walk(0, r).is_none()) {
            return broken("a room cannot be walked to");
        }
        if self.seats.iter().filter(|s| s.role == Role::Pilot).count() != 1 {
            return broken("needs one pilot seat");
        }
        if self.seats.iter().any(|s| s.room >= rooms) || self.tubes.iter().any(|t| t.room >= rooms) {
            return broken("seat or tube room");
        }
        if self.shield.sides != 2 && self.shield.sides != 4 {
            return broken("shields have two or four sides");
        }
        let p = &self.power;
        for set in [p.fight, p.run, p.work, p.hide] {
            if set.iter().map(|&b| b as u32).sum::<u32>() > p.blocks as u32 {
                return broken("a saved set-up uses more blocks than the reactor gives");
            }
            if set.iter().zip(p.most).any(|(&b, m)| b > m) {
                return broken("a saved set-up gives one consumer too much");
            }
        }
        if p.normal.contains(&0) {
            return broken("every consumer needs a normal draw");
        }
        for h in &self.hardpoints {
            if !(1..=8).contains(&h.size) {
                return broken("gun mounts are size 1 to 8");
            }
            if let Mount::Crewed(s) = h.mount {
                if self.seats.get(s).map(|s| s.role) != Some(Role::Gunner) {
                    return broken("a crewed turret needs a gunner seat");
                }
            }
            let Some(g) = &h.fitted else { continue };
            let limit = h.size.saturating_sub(h.mount.size_cost());
            if g.size > limit {
                return Err(FitError::TooBig { slot: h.name.clone(), size: g.size, limit });
            }
            if !cat.gun(&g.model).is_some_and(|m| (m.sizes.0..=m.sizes.1).contains(&g.size)) {
                return Err(FitError::Unknown(g.model.clone()));
            }
        }
        let missiles = self
            .racks
            .iter()
            .map(|r| (&r.missile, r.size, false))
            .chain(self.tubes.iter().map(|t| (&t.torpedo, t.size, true)));
        for (name, limit, torpedo) in missiles {
            match cat.missile(name) {
                Some(m) if m.size > limit => {
                    return Err(FitError::TooBig { slot: name.clone(), size: m.size, limit })
                }
                Some(m) if m.torpedo == torpedo => {}
                _ => return Err(FitError::Unknown(name.clone())),
            }
        }
        Ok(())
    }

    /// Doors and passages alike.
    pub fn ways(&self) -> impl Iterator<Item = (usize, usize)> + '_ {
        self.doors.iter().chain(&self.passages).copied()
    }

    pub fn bay(&self, kind: PartKind) -> &Bay {
        &self.bays[kind as usize]
    }

    pub fn has_role(&self, role: Role) -> bool {
        self.seats.iter().any(|s| s.role == role)
    }

    /// Metres on foot between two rooms.
    pub fn walk(&self, from: usize, to: usize) -> Option<f64> {
        let mut best = vec![f64::INFINITY; self.rooms.len()];
        best[from] = 0.0;
        for _ in 0..self.rooms.len() {
            for (a, b) in self.ways() {
                let d = self.rooms[a].at.distance(self.rooms[b].at);
                best[b] = best[b].min(best[a] + d);
                best[a] = best[a].min(best[b] + d);
            }
        }
        best[to].is_finite().then_some(best[to])
    }

    /// Which shield side covers a point on the hull. Front, back, left, right.
    pub fn side(&self, at: DVec3) -> usize {
        let v = at / self.half;
        if self.shield.sides == 4 && v.x.abs() > v.z.abs() {
            if v.x < 0.0 { 2 } else { 3 }
        } else if v.z <= 0.0 {
            0
        } else {
            1
        }
    }

    /// Rooms a straight line through the ship meets, in order. Never empty: a line that misses them
    /// all gives the nearest one.
    pub fn rooms_on_line(&self, at: DVec3, dir: DVec3) -> Vec<usize> {
        let inv = (dir + DVec3::splat(1.0e-9)).recip();
        let mut met: Vec<(f64, usize)> = Vec::new();
        for (i, r) in self.rooms.iter().enumerate() {
            let (a, b) = ((r.at - r.half - at) * inv, (r.at + r.half - at) * inv);
            let (near, far) = (a.min(b).max_element(), a.max(b).min_element());
            if near <= far && far >= 0.0 {
                met.push((near.max(0.0), i));
            }
        }
        if met.is_empty() {
            let miss = |i: &usize| off_line(self.rooms[*i].at, at, dir);
            return (0..self.rooms.len()).min_by(|a, b| miss(a).total_cmp(&miss(b))).into_iter().collect();
        }
        met.sort_by(|a, b| a.0.total_cmp(&b.0));
        met.into_iter().map(|(_, i)| i).collect()
    }
}

/// Distance of a point from a line.
pub(crate) fn off_line(p: DVec3, at: DVec3, dir: DVec3) -> f64 {
    (p - at).cross(dir).length()
}

macro_rules! hulls {
    ($($name:literal)*) => {
        [$(($name, include_str!(concat!("../../../data/systems/", $name, ".ron")))),*]
    };
}

/// File name and contents.
pub const HULLS: [(&str, &str); 22] = hulls! {
    "arc_44" "commons" "conger" "drudge" "evensong" "fry" "gannet" "linnet"
    "magpie" "mastiff" "meridian" "nocturne" "patience" "pick" "relay" "shoal"
    "slow_lorry" "stoat" "stoat_crew" "stray" "tern" "wren"
};
