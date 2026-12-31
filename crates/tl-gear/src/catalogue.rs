//! What exists: guns, parts and armour as read from `data/gear`.

use serde::{Deserialize, Serialize};

use crate::{armour::ArmourData, thrown::ThrownSpec};

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, PartialOrd, Ord, Serialize, Deserialize)]
pub enum Maker {
    Harrow,
    Ostrell,
    Reefwright,
    Dray,
    Calloway,
    Halloran,
    Patchwork,
    Kettle,
}

impl Maker {
    pub const ALL: [Maker; 8] = [
        Maker::Harrow,
        Maker::Ostrell,
        Maker::Reefwright,
        Maker::Dray,
        Maker::Calloway,
        Maker::Halloran,
        Maker::Patchwork,
        Maker::Kettle,
    ];

    pub fn name(self) -> &'static str {
        match self {
            Maker::Harrow => "Harrow",
            Maker::Ostrell => "Ostrell Heavy",
            Maker::Reefwright => "Reefwright",
            Maker::Dray => "Dray & Sons",
            Maker::Calloway => "Calloway & Finch",
            Maker::Halloran => "Halloran Volt",
            Maker::Patchwork => "Patchwork Union",
            Maker::Kettle => "Kettle & Pike",
        }
    }

    /// Ostrell parts swap across the whole range, whatever the gun's size.
    pub fn shares_parts(self) -> bool {
        self == Maker::Ostrell
    }

    /// Kettle & Pike guns never jam.
    pub fn never_jams(self) -> bool {
        self == Maker::Kettle
    }

    /// Condition a gun regains each second while it rests.
    pub fn mends_per_s(self) -> f64 {
        // A worn-out Reefwright gun is whole again after about three hours.
        if self == Maker::Reefwright { 1e-4 } else { 0.0 }
    }

    /// Best condition a repair without a workbench can reach.
    pub fn field_repair(self) -> f64 {
        if self == Maker::Harrow { 0.9 } else { 0.4 }
    }

    /// No two guns from this maker measure the same.
    pub fn one_of_a_kind(self) -> bool {
        self == Maker::Patchwork
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, PartialOrd, Ord, Serialize, Deserialize)]
pub enum Kind {
    Pistol,
    ShortGun,
    Shotgun,
    Rifle,
    LongGun,
    SupportGun,
    Launcher,
    Thrown,
    Blade,
}

impl Kind {
    pub const ALL: [Kind; 9] = [
        Kind::Pistol,
        Kind::ShortGun,
        Kind::Shotgun,
        Kind::Rifle,
        Kind::LongGun,
        Kind::SupportGun,
        Kind::Launcher,
        Kind::Thrown,
        Kind::Blade,
    ];
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, PartialOrd, Ord, Serialize, Deserialize)]
pub enum Slot {
    Sight,
    Muzzle,
    Barrel,
    Shroud,
    FrontGrip,
    Light,
    Stock,
    Magazine,
    Handle,
}

/// How a shot does its harm.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub enum Energy {
    Bullet,
    Rail,
    Beam,
    CuttingHeat,
    Blast,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, PartialOrd, Ord, Serialize, Deserialize)]
pub enum Ammo {
    Mm9,
    Mm68,
    Mm86,
    Mm102,
    Long44,
    Shell12,
    Shell40,
    Slug4,
    CellVolt,
    PodAmber,
    Gas,
}

impl Ammo {
    pub fn energy(self) -> Energy {
        match self {
            Ammo::Slug4 => Energy::Rail,
            Ammo::CellVolt | Ammo::PodAmber => Energy::Beam,
            Ammo::Gas => Energy::CuttingHeat,
            Ammo::Shell40 => Energy::Blast,
            _ => Energy::Bullet,
        }
    }

    /// Only bullets come as hard tip or hot rounds.
    pub fn has_round_types(self) -> bool {
        self.energy() == Energy::Bullet
    }

    /// Grams for each round carried. Charge weighs nothing by itself.
    pub fn round_g(self) -> f64 {
        match self {
            Ammo::Mm9 => 12.0,
            Ammo::Mm68 => 17.0,
            Ammo::Mm86 => 22.0,
            Ammo::Mm102 => 46.0,
            Ammo::Long44 => 22.0,
            Ammo::Shell12 => 45.0,
            Ammo::Shell40 => 230.0,
            Ammo::Slug4 => 9.0,
            Ammo::CellVolt | Ammo::PodAmber | Ammo::Gas => 0.0,
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Feed {
    /// Swaps whole magazines, which keep their count.
    Magazine,
    /// Takes loose rounds one at a time.
    Tube,
    /// Opens in the middle and takes all its loose rounds at once.
    Break,
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub enum FireMode {
    Single,
    Burst(u32),
    Auto,
    /// Hold to charge for this many seconds, then it fires.
    Charge(f64),
    /// Works for as long as the trigger is held.
    Hold,
    /// Hand worked: one shot for each pull.
    Pump,
    Lever,
    Bolt,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct GunSpec {
    pub id: String,
    pub name: String,
    pub maker: Maker,
    pub kind: Kind,
    pub size: u8,
    pub ammo: Ammo,
    pub feed: Feed,
    pub capacity: u32,
    pub slots: Vec<Slot>,
    pub damage: f64,
    pub pellets: u32,
    pub rpm: f64,
    pub modes: Vec<FireMode>,
    pub kick: f64,
    pub aim: f64,
    pub spread: (f64, f64),
    pub noise: f64,
    pub weight_g: f64,
    pub length_mm: f64,
    pub pierce: f64,
    pub speed: f64,
    pub near: f64,
    pub far: f64,
    /// Seconds for a whole reload, or for each round into a tube.
    pub reload: f64,
    /// How much its own sight magnifies, used until another sight is fitted.
    #[serde(default = "one")]
    pub zoom: f64,
    pub heat: f64,
    pub price: i64,
}

fn one() -> f64 {
    1.0
}

/// A gun part. Multipliers of 1 and additions of 0 mean no change.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PartSpec {
    pub id: String,
    pub name: String,
    pub slot: Slot,
    pub sizes: (u8, u8),
    #[serde(default)]
    pub kinds: Vec<Kind>,
    pub line: String,
    pub price: i64,
    #[serde(default = "one")]
    pub damage: f64,
    #[serde(default = "one")]
    pub kick: f64,
    #[serde(default = "one")]
    pub aim: f64,
    #[serde(default = "one")]
    pub spread: f64,
    #[serde(default = "one")]
    pub hip: f64,
    #[serde(default = "one")]
    pub noise: f64,
    #[serde(default = "one")]
    pub pierce: f64,
    #[serde(default = "one")]
    pub reach: f64,
    #[serde(default = "one")]
    pub heat: f64,
    #[serde(default = "one")]
    pub dirt: f64,
    #[serde(default = "one")]
    pub sway: f64,
    #[serde(default = "one")]
    pub cold_sway: f64,
    /// Sway left when the gun rests on something.
    #[serde(default = "one")]
    pub rest: f64,
    #[serde(default = "one")]
    pub low_g_kick: f64,
    #[serde(default = "one")]
    pub reload: f64,
    #[serde(default = "one")]
    pub capacity: f64,
    #[serde(default = "one")]
    pub flash: f64,
    #[serde(default = "one")]
    pub zoom: f64,
    #[serde(default)]
    pub weight_g: f64,
    #[serde(default)]
    pub length_mm: f64,
    /// Needs a battery, so it does not go on Kettle & Pike guns.
    #[serde(default)]
    pub powered: bool,
    #[serde(default)]
    pub sees_heat: bool,
    #[serde(default)]
    pub ranges: bool,
    #[serde(default)]
    pub light_m: f64,
}

impl PartSpec {
    /// What gets better and what gets worse, in plain words.
    pub fn trades(&self) -> (Vec<&'static str>, Vec<&'static str>) {
        let (mut gains, mut costs) = (Vec::new(), Vec::new());
        let mut lower_is_better = |value: f64, word| match value {
            v if v < 1.0 => gains.push(word),
            v if v > 1.0 => costs.push(word),
            _ => {}
        };
        for (value, word) in [
            (self.kick, "kick"),
            (self.aim, "aim speed"),
            (self.spread, "accuracy"),
            (self.hip, "accuracy from the hip"),
            (self.noise, "noise"),
            (self.heat, "heat"),
            (self.dirt, "dirt"),
            (self.sway, "sway"),
            (self.cold_sway, "steadiness in the cold"),
            (self.rest, "steadiness when rested"),
            (self.low_g_kick, "kick in low gravity"),
            (self.reload, "reload"),
            (self.flash, "flash"),
            (1.0 / self.damage, "damage"),
            (1.0 / self.pierce, "going through armour"),
            (1.0 / self.reach, "reach"),
            (1.0 / self.capacity, "rounds held"),
            (1.0 / self.zoom, "sight"),
            (1.0 + self.weight_g, "weight"),
            (1.0 + self.length_mm, "length"),
        ] {
            lower_is_better(value, word);
        }
        if self.sees_heat {
            gains.push("sees heat");
        }
        if self.ranges {
            gains.push("reads distance");
        }
        if self.light_m > 0.0 {
            gains.push("light");
        }
        (gains, costs)
    }
}

/// A knife or bar. The Harrow cutter is a gun entry, because it burns fuel and has a trigger.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct BladeSpec {
    pub id: String,
    pub name: String,
    pub maker: Maker,
    pub damage: f64,
    /// Seconds between swings.
    pub swing: f64,
    pub reach: f64,
    pub weight_g: f64,
    /// Forces jammed doors and crates.
    pub pries: bool,
    pub price: i64,
}

#[derive(Clone, Debug, PartialEq)]
pub struct Catalogue {
    pub guns: Vec<GunSpec>,
    pub parts: Vec<PartSpec>,
    pub blades: Vec<BladeSpec>,
    pub thrown: Vec<ThrownSpec>,
    pub armour: ArmourData,
}

impl Catalogue {
    /// The files as shipped in `data/gear`. Tests check that they load.
    pub fn builtin() -> Self {
        fn read<T: serde::de::DeserializeOwned>(name: &str, text: &str) -> T {
            ron::from_str(text).unwrap_or_else(|e| panic!("data/gear/{name}: {e}"))
        }
        Self {
            guns: read("guns.ron", include_str!("../../../data/gear/guns.ron")),
            parts: read("parts.ron", include_str!("../../../data/gear/parts.ron")),
            blades: read("blades.ron", include_str!("../../../data/gear/blades.ron")),
            thrown: read("thrown.ron", include_str!("../../../data/gear/thrown.ron")),
            armour: read("armour.ron", include_str!("../../../data/gear/armour.ron")),
        }
    }

    pub fn gun(&self, id: &str) -> Option<&GunSpec> {
        self.guns.iter().find(|g| g.id == id)
    }

    pub fn part(&self, id: &str) -> Option<&PartSpec> {
        self.parts.iter().find(|p| p.id == id)
    }
}
