use serde::{Deserialize, Serialize};

/// The eight parts a player can walk up to, open and pull out.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub enum PartKind {
    Reactor,
    Cooler,
    Shield,
    LongDrive,
    AirPlant,
    Scanner,
    Engines,
    Tanks,
}

impl PartKind {
    pub const ALL: [PartKind; 8] = [
        Self::Reactor,
        Self::Cooler,
        Self::Shield,
        Self::LongDrive,
        Self::AirPlant,
        Self::Scanner,
        Self::Engines,
        Self::Tanks,
    ];
}

/// The six columns of the power screen, in screen order.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Consumer {
    Guns,
    Shield,
    Engines,
    LongDrive,
    Air,
    Cooling,
}

impl Consumer {
    pub const ALL: [Consumer; 6] =
        [Self::Guns, Self::Shield, Self::Engines, Self::LongDrive, Self::Air, Self::Cooling];

    /// The part whose bay, and so whose fuses, this power runs through. Guns run off the reactor's.
    pub fn part(self) -> PartKind {
        match self {
            Self::Guns => PartKind::Reactor,
            Self::Shield => PartKind::Shield,
            Self::Engines => PartKind::Engines,
            Self::LongDrive => PartKind::LongDrive,
            Self::Air => PartKind::AirPlant,
            Self::Cooling => PartKind::Cooler,
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Grade {
    A,
    B,
    C,
    D,
}

/// The maker is the type: there is no separate "military" or "racing" label.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Maker {
    Harrow,
    Ostrell,
    Reefwright,
    Dray,
    Calloway,
    Halloran,
    Patchwork,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Part {
    pub maker: Maker,
    pub grade: Grade,
    /// 0 for vehicles up to 4 for the biggest ships.
    pub size: u8,
}

/// Multipliers on an ordinary part of the same size.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Traits {
    pub output: f64,
    pub toughness: f64,
    pub heat: f64,
    /// How easily scanners see it.
    pub noise: f64,
    pub mass: f64,
    pub price: f64,
}

impl Part {
    pub fn traits(&self) -> Traits {
        let t = |output, toughness, heat, noise, mass, price| Traits { output, toughness, heat, noise, mass, price };
        let maker = match self.maker {
            Maker::Harrow => t(0.97, 1.35, 0.95, 1.15, 1.45, 1.0),
            Maker::Ostrell => t(1.0, 1.5, 1.05, 1.2, 1.2, 1.35),
            Maker::Reefwright => t(0.98, 0.9, 0.9, 0.6, 0.9, 1.4),
            Maker::Dray => t(1.0, 1.0, 1.0, 1.0, 1.0, 1.0),
            Maker::Calloway => t(1.06, 0.9, 0.95, 0.85, 0.95, 1.8),
            Maker::Halloran => t(1.15, 0.8, 1.25, 1.1, 0.75, 1.5),
            Maker::Patchwork => t(1.0, 0.85, 1.1, 1.05, 1.05, 0.55),
        };
        let (output, price) = match self.grade {
            Grade::A => (1.12, 3.0),
            Grade::B => (1.06, 1.8),
            Grade::C => (1.0, 1.0),
            Grade::D => (0.92, 0.6),
        };
        Traits { output: maker.output * output, price: maker.price * price, ..maker }
    }

    /// Damage it takes to wreck. Three small parts are worth about one a size up.
    pub fn hp(&self) -> f64 {
        32.0 * 3f64.powf(0.6 * self.size as f64) * self.traits().toughness
    }

    /// Output against the part the bay was built for. A small part in a big bay does a third.
    pub fn output_in(&self, bay_size: u8) -> f64 {
        self.traits().output * 3f64.powi(self.size as i32 - bay_size as i32)
    }

    /// Kilograms. The size 1 figures are those of `data/craft/recipes.ron`.
    pub fn mass(&self, kind: PartKind) -> f64 {
        let one = match kind {
            PartKind::Reactor => 60.0,
            PartKind::Cooler => 40.0,
            PartKind::Shield => 45.0,
            PartKind::LongDrive => 55.0,
            PartKind::AirPlant => 30.0,
            PartKind::Scanner => 18.0,
            PartKind::Engines => 90.0,
            PartKind::Tanks => 50.0,
        };
        one * 3f64.powi(i32::from(self.size) - 1) * self.traits().mass
    }

    /// Credits, new.
    pub fn price(&self) -> i64 {
        (400.0 * 3f64.powi(self.size as i32) * self.traits().price).round() as i64
    }

    /// Only small and medium parts can be pulled and swapped away from a dock.
    pub fn swappable_in_flight(&self) -> bool {
        self.size <= 2
    }
}
