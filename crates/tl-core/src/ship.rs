use glam::DVec3;
use serde::{Deserialize, Serialize};

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub enum FlightMode {
    #[default]
    Work,
    /// Long burns. Heat panels must be open.
    Travel,
    /// In atmosphere: wings, lift engines or both hold the ship up. Heat panels must be shut.
    Air,
}

/// What a pilot (or autopilot, or computer-run pilot) asks for. All axes are -1..=1.
#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct PilotInput {
    /// +X right, +Y up, -Z forward.
    pub translate: DVec3,
    /// Pitch up (x), yaw left (y), roll left (z): positive rotations about +X, +Y, +Z.
    pub rotate: DVec3,
    /// Main engines, 0..=1.
    pub throttle: f64,
    pub mode: FlightMode,
    pub gear_down: bool,
    pub panels_open: bool,
    /// Hold the ship up on thrust (VTOL). Burns more fuel than wings.
    pub lift_engines: bool,
    /// Extra main thrust for more fuel and heat.
    pub boost: bool,
    pub assists: Assists,
    /// Where this person points the guns their seat works, ship axes from the ship's middle. Zero is
    /// straight ahead. Every seat sends it; only the pilot's other controls do anything.
    #[serde(default)]
    pub aim: DVec3,
    /// One bit for each trigger held: 1 guns, 2 stunners.
    #[serde(default)]
    pub trigger: u8,
    /// How many ticks behind their own ship this person's picture of everything else is.
    #[serde(default)]
    pub seen: u8,
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Assists {
    /// Damp unwanted drift.
    pub hold_velocity: bool,
    pub limit_g: bool,
    pub prevent_stall: bool,
    pub autoland: bool,
    /// Keep the present speed without holding the throttle.
    pub cruise: bool,
    /// Gentler controls near the ground.
    pub landing: bool,
    /// Metres per second. 0 is off.
    pub speed_limit: f64,
}

impl Default for Assists {
    /// New players start with the easy settings on.
    fn default() -> Self {
        Self { hold_velocity: true, limit_g: true, prevent_stall: true, autoland: false, cruise: false, landing: true, speed_limit: 0.0 }
    }
}

/// The parts of a ship's state that everyone nearby can see.
#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct ShipVisible {
    pub mode: FlightMode,
    pub throttle: f32,
    /// Lift engine output, 0..=1.
    pub lift: f32,
    /// 0 stowed, 1 fully out.
    pub gear: f32,
    pub panels: f32,
    /// Left and right flap deflection, radians.
    pub flaps: [f32; 2],
    /// Hottest part of the hull, kelvin.
    pub skin_temp: f32,
    /// How many of the ship's lights are out, 0..=1: up while its Wick drive warms, down after arriving.
    pub dimmed: f32,
}

/// What only the people flying the ship are told, for prediction and cockpit screens.
#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct ShipOwn {
    /// Kilograms left.
    pub fuel: f32,
    pub fuel_max: f32,
    /// Separate emergency landing reserve, kilograms.
    pub reserve: f32,
    /// Heat held in the ship's systems, 0..=1 of what it can take.
    pub heat: f32,
    pub stalling: bool,
}
