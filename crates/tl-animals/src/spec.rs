use crate::Act;
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum Kind {
    DuneGrazer,
    PackHunter,
    CaveCrab,
    IceEel,
    GasDrifter,
    SillGiant,
}

impl Kind {
    pub const ALL: [Kind; 6] =
        [Kind::DuneGrazer, Kind::PackHunter, Kind::CaveCrab, Kind::IceEel, Kind::GasDrifter, Kind::SillGiant];

    /// Name of its data file, model and manifest.
    pub fn file(self) -> &'static str {
        match self {
            Kind::DuneGrazer => "dune_grazer",
            Kind::PackHunter => "pack_hunter",
            Kind::CaveCrab => "cave_crab",
            Kind::IceEel => "ice_eel",
            Kind::GasDrifter => "gas_drifter",
            Kind::SillGiant => "sill_giant",
        }
    }
}

/// A band of speeds one clip can cover without its feet sliding.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Gait {
    pub clip: String,
    pub min: f64,
    pub max: f64,
    /// Fastest turn while moving this way, rad/s.
    pub turn: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Note {
    /// Share of a full scan at which this line appears, 0 to 1.
    pub at: f64,
    pub text: String,
}

/// Where a foot lands in the walk of an animal big enough to matter.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Footstep {
    /// Point in the walk cycle, 0 to 1.
    pub at: f64,
    /// Sideways (+ right) and forward distance from the animal's origin, metres.
    pub right: f64,
    pub ahead: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Spec {
    pub kind: Kind,
    pub name: String,
    pub mass: f64,
    /// `None`: nothing players carry can kill it.
    pub health: Option<f64>,
    /// Rough size of the body for spacing and touch, metres.
    pub radius: f64,
    /// Slowest first.
    pub gaits: Vec<Gait>,
    /// Turn rate on the spot, rad/s.
    pub pivot: f64,
    pub accel: f64,
    /// Notices a quiet, still person at this distance. Movement and noise carry further.
    pub notice: f64,
    /// Players this near are told of it, metres. It stirs a little before that.
    pub seen: f64,
    /// Seconds each timed act takes. Must match the clips; a test checks.
    pub acts: BTreeMap<Act, f64>,
    pub mind: Mind,
    pub scan_range: f64,
    pub scan_seconds: f64,
    pub notes: Vec<Note>,
    /// Behaviour worth filming.
    pub film: Vec<Act>,
}

impl PartialOrd for Act {
    fn partial_cmp(&self, o: &Self) -> Option<std::cmp::Ordering> {
        Some(self.cmp(o))
    }
}
impl Ord for Act {
    fn cmp(&self, o: &Self) -> std::cmp::Ordering {
        (*self as u8).cmp(&(*o as u8))
    }
}

/// The numbers behind each way of living.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum Mind {
    /// Grazes in a loose herd. One alarm sets off everyone.
    Herd { spacing: f64, flee_at: f64, safe_at: f64, wander: f64 },
    /// Hunts herds together, warns people first, leaves when hurt.
    Pack { prey_range: f64, ring: f64, stamina: f64, warn_at: f64, attack_at: f64, reach: f64, bite: f64, bite_at: f64, hungry_after: f64 },
    /// Hides from light, defends itself when cornered.
    Lurker { light_range: f64, warn_at: f64, reach: f64, pinch: f64, pinch_at: f64, wander: f64 },
    /// Holds a stretch of water. Curious, then dangerous.
    Swimmer { territory: f64, circle: f64, patience: f64, reach: f64, bite: f64, bite_at: f64, cooldown: f64 },
    /// Floats with the wind in a loose pod and drops away from danger.
    Floater { spacing: f64, band: f64, flee_at: f64, vent_at: f64, drop: f64, wander: f64 },
    /// Walks from geyser to geyser and ignores nearly everything.
    Giant { drink_for: f64, reach: f64, cycle: f64, foot: f64, crush: f64, steps: Vec<Footstep> },
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum Region {
    /// Latitude and longitude, degrees, on the surface.
    Surface { lat: f64, lon: f64 },
    /// The same with a height in metres; negative is below the surface.
    Volume { lat: f64, lon: f64, height: f64 },
    /// A cave in `data/world/caves.ron`, this share of the main way through it.
    Cave { name: String, along: f64 },
}

/// One group's home.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Site {
    pub kind: Kind,
    /// Name of the body in `data/world`.
    pub body: String,
    pub at: Region,
    /// How far the group ranges from home, metres.
    pub range: f64,
    pub count: (u32, u32),
    /// Hours for one lost animal to be replaced.
    pub regrow_hours: f64,
    /// Geysers and the like that they visit in turn, as latitude and longitude.
    #[serde(default)]
    pub stops: Vec<(f64, f64)>,
}

/// `data/animals/wildlife.ron`.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct WildlifePlan {
    pub sites: Vec<Site>,
}

#[derive(Debug)]
pub enum SpecError {
    Io(std::path::PathBuf, std::io::Error),
    Ron(std::path::PathBuf, Box<ron::error::SpannedError>),
    Bad(Kind, String),
}

impl std::fmt::Display for SpecError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        match self {
            SpecError::Io(p, e) => write!(f, "{}: {e}", p.display()),
            SpecError::Ron(p, e) => write!(f, "{}: {e}", p.display()),
            SpecError::Bad(k, why) => write!(f, "{}: {why}", k.file()),
        }
    }
}
impl std::error::Error for SpecError {}

#[derive(Clone, Debug)]
pub struct Catalogue {
    specs: Vec<Spec>,
    pub plan: WildlifePlan,
}

impl Catalogue {
    /// Reads every animal and the plan from `data/animals`.
    pub fn load(dir: &std::path::Path) -> Result<Self, SpecError> {
        fn read<T: serde::de::DeserializeOwned>(p: std::path::PathBuf) -> Result<T, SpecError> {
            let s = std::fs::read_to_string(&p).map_err(|e| SpecError::Io(p.clone(), e))?;
            ron::from_str(&s).map_err(|e| SpecError::Ron(p, Box::new(e)))
        }
        let specs = Kind::ALL
            .iter()
            .map(|k| read::<Spec>(dir.join(format!("{}.ron", k.file()))))
            .collect::<Result<Vec<_>, _>>()?;
        Self::new(specs, read(dir.join("wildlife.ron"))?)
    }

    pub fn new(specs: Vec<Spec>, plan: WildlifePlan) -> Result<Self, SpecError> {
        for (k, s) in Kind::ALL.iter().zip(&specs) {
            let bad = |why: &str| Err(SpecError::Bad(*k, why.into()));
            if s.kind != *k {
                return bad("wrong kind in file");
            }
            if s.gaits.is_empty() || s.gaits.iter().any(|g| g.min <= 0.0 || g.max < g.min) {
                return bad("gaits need 0 < min <= max");
            }
            if s.scan_seconds <= 0.0 || s.notes.is_empty() || s.notes.iter().any(|n| !(0.0..=1.0).contains(&n.at)) {
                return bad("scan notes need times from 0 to 1");
            }
        }
        if specs.len() != Kind::ALL.len() {
            return Err(SpecError::Bad(Kind::DuneGrazer, "not every animal is present".into()));
        }
        Ok(Self { specs, plan })
    }

    pub fn get(&self, kind: Kind) -> &Spec {
        &self.specs[kind as usize]
    }
}

impl Spec {
    /// Nearest speed some clip can show without sliding.
    pub fn fit_speed(&self, want: f64) -> f64 {
        if want < self.gaits[0].min * 0.5 {
            return 0.0;
        }
        let mut best = self.gaits[0].min;
        for g in &self.gaits {
            let s = want.clamp(g.min, g.max);
            if (s - want).abs() < (best - want).abs() {
                best = s;
            }
        }
        best
    }

    pub fn gait_at(&self, speed: f64) -> &Gait {
        self.gaits
            .iter()
            .min_by(|a, b| {
                let d = |g: &Gait| (speed.clamp(g.min, g.max) - speed).abs();
                d(a).total_cmp(&d(b))
            })
            .expect("checked on load")
    }

    /// Animals act only while someone is this close, metres.
    pub fn wakes_at(&self) -> f64 {
        self.seen * 1.3
    }

    pub fn walk(&self) -> f64 {
        (self.gaits[0].min + self.gaits[0].max) / 2.0
    }

    pub fn top(&self) -> f64 {
        self.gaits.last().expect("checked on load").max
    }

    pub fn act_seconds(&self, act: Act) -> Option<f64> {
        self.acts.get(&act).copied()
    }
}
