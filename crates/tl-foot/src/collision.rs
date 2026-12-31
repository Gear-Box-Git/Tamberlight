use glam::DVec3;

/// What movement needs to know about the world. The server implements this over rapier; the client
/// over its own copy of nearby collision; tests use [`crate::testworld::TestWorld`].
///
/// Every position is in the person's current frame (`FrameId`), so inside a ship the ship is still.
/// Implementations leave out the person being moved and whatever they are carrying.
pub trait Collision {
    /// Moves a capsule from `centre` by `delta` and reports the first thing it touches. The capsule's
    /// long axis is `up`. A capsule already touching a surface may still slide along or leave it:
    /// only report hits where `delta` moves INTO the surface.
    fn sweep(&self, shape: Capsule, centre: DVec3, up: DVec3, delta: DVec3) -> Option<Hit>;
    /// The shortest move that takes the capsule out of anything it overlaps. Zero if it is
    /// clear, and only then: if it is wedged and nothing nearby is clear, return the push out of the
    /// deepest overlap, never pushes that cancel out.
    fn push_out(&self, shape: Capsule, centre: DVec3, up: DVec3) -> DVec3;
    /// First solid surface on the line from `from` to `from + delta`. Starting inside something solid is
    /// a hit at fraction 0.
    fn ray(&self, from: DVec3, delta: DVec3) -> Option<Hit>;
    /// Gravity, air and water at a point.
    fn surroundings(&self, at: DVec3) -> Surroundings;
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Capsule {
    pub radius: f64,
    /// Total height, both round ends included.
    pub height: f64,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Hit {
    /// 0..=1 along `delta`.
    pub fraction: f64,
    pub point: DVec3,
    /// Unit length, pointing out of the surface.
    pub normal: DVec3,
    /// How fast that point of the surface is itself moving (lifts, doors, trams).
    pub surface_velocity: DVec3,
}

#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Surroundings {
    /// Weight felt here, m/s2, in this frame. Zero in free fall. Points away from the axis on a spinning station.
    pub gravity: DVec3,
    /// kg/m3.
    pub air_density: f64,
    /// Wind, m/s.
    pub wind: DVec3,
    /// How fast whatever a floating person would call still is moving: the ship or station beside
    /// them. `None` far from everything.
    pub rest: Option<DVec3>,
    /// Where the suit's jets should take someone who asked to be flown back.
    pub tow: Option<Tow>,
    /// Something within arm's reach of a floating person who wants to hold on.
    pub grip: Option<Grip>,
    /// Set when the point is over or in a body of water.
    pub water: Option<Fluid>,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Tow {
    /// The velocity to have now.
    pub vel: DVec3,
    /// Which way the head should point.
    pub up: DVec3,
}

/// A surface in reach, and how it moves.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Grip {
    /// Out of the surface, unit length.
    pub normal: DVec3,
    /// From the surface to the middle of the body, metres.
    pub far: f64,
    /// How fast that thing moves where the person is.
    pub vel: DVec3,
    /// How it turns, rad/s.
    pub spin: DVec3,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Fluid {
    /// Height of the water surface above the sampled point, against gravity. Negative if the point is dry.
    pub depth: f64,
    /// Current, m/s.
    pub flow: DVec3,
}

/// A ladder, from a model's `ladder_*` node: origin at the bottom between the rails, +Y up the
/// ladder, +Z towards the climber. Rungs are every [`Ladder::RUNG`] metres starting at the origin.
#[derive(Clone, Copy, Debug, PartialEq, serde::Serialize, serde::Deserialize)]
pub struct Ladder {
    pub bottom: DVec3,
    /// Unit length.
    pub up: DVec3,
    /// Unit length, from the ladder towards the climber.
    pub out: DVec3,
    pub length: f64,
}

impl Ladder {
    pub const RUNG: f64 = 0.3;
    /// Distance from the rungs to the climber's feet position, along `out`.
    pub const STAND_OFF: f64 = 0.42;
}
