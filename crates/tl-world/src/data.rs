//! Shape of `data/world/system.ron`.

use serde::Deserialize;

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SystemData {
    pub bodies: Vec<Body>,
    #[serde(default)]
    pub storms: Vec<Storm>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Deserialize)]
pub enum Kind {
    Star,
    Giant,
    Moon,
    Station,
    /// A place on the ground with its own level frame, such as a port.
    Site,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Body {
    pub id: u16,
    pub name: String,
    pub kind: Kind,
    /// Datum radius. For stations and sites, how far they reach.
    pub radius: f64,
    pub place: Place,
    /// Seconds per turn about the body's own +Y, eastward. Zero means it does not turn.
    #[serde(default)]
    pub day: f64,
    /// Turn at tick 0, in degrees.
    #[serde(default)]
    pub phase: f64,
    #[serde(default)]
    pub gravity: Option<Gravity>,
    #[serde(default)]
    pub air: Option<Air>,
    #[serde(default)]
    pub ground: Option<GroundKind>,
    #[serde(default)]
    pub rings: Option<Rings>,
}

#[derive(Clone, Copy, Debug, Deserialize)]
pub enum Place {
    /// Fixed in the system frame.
    Fixed { pos: (f64, f64, f64), pole: (f64, f64, f64) },
    /// Fixed in the system frame with its north pole pointed at another body.
    Facing { pos: (f64, f64, f64), body: u16 },
    /// Carried by another body's frame, with the same axes.
    On { body: u16, pos: (f64, f64, f64) },
    /// Level on the ground of a moon. Degrees; heading is clockwise from north; elevation is above datum.
    Ground { body: u16, lat: f64, lon: f64, elevation: f64, heading: f64 },
}

#[derive(Clone, Copy, Debug, Deserialize)]
pub struct Gravity {
    pub surface: f64,
    /// Inverse square up to this altitude, then fading to nothing at `zero_at`, so that open space is free of pull.
    pub full_to: f64,
    pub zero_at: f64,
}

#[derive(Clone, Copy, Debug, Deserialize)]
pub struct Air {
    /// At datum.
    pub pressure: f64,
    pub temperature: f64,
    /// Specific gas constant, J/(kg K).
    pub gas: f64,
    /// Kelvin lost per metre climbed, until `floor_temperature`.
    pub lapse: f64,
    pub floor_temperature: f64,
    /// Density is eased to exactly zero between these altitudes.
    pub fade_from: f64,
    pub top: f64,
    /// Kelvin above and below the average, at ground level, over a day.
    pub day_swing: f64,
    /// Typical wind near the ground, m/s.
    pub wind: f64,
}

#[derive(Clone, Copy, Debug, Deserialize)]
pub struct Rings {
    pub inner: f64,
    pub outer: f64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Deserialize)]
pub enum GroundKind {
    Oru,
    Sill,
    Hale,
}

#[derive(Clone, Copy, Debug, Deserialize)]
pub struct Storm {
    pub body: u16,
    /// Centre at tick 0, degrees.
    pub lat: f64,
    pub lon: f64,
    pub radius: f64,
    pub top: f64,
    /// Eastward speed over the ground, m/s.
    pub drift: f64,
    /// Extra wind at the worst part, m/s.
    pub wind: f64,
    /// 0..=1, how thick the dust is at the centre.
    pub dust: f64,
}
