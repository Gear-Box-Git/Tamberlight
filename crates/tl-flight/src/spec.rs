use glam::DVec3;
use serde::{Deserialize, Serialize};

/// Everything about a ship that does not change in flight. One RON file per ship in `data/ships`.
/// Ship axes: +X right, +Y up, -Z forward, origin at the empty ship's centre of mass.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ShipSpec {
    pub name: String,
    pub maker: String,
    /// Length, height, width. Metres.
    pub size: DVec3,
    /// kg with no fuel and no cargo.
    pub dry_mass: f64,
    pub fuel_capacity: f64,
    pub cargo_capacity: f64,
    /// Radii of gyration about X (pitch), Y (yaw), Z (roll), metres.
    pub gyration: DVec3,
    pub main: Engine,
    /// Empty for a ship that can only land on wings.
    pub lift: Option<LiftEngines>,
    pub thrusters: Thrusters,
    /// `None` for a ship held up by thrust alone.
    pub wing: Option<Wing>,
    pub hull: Hull,
    pub heat: HeatShield,
    pub gear: Gear,
    pub limits: Limits,
    pub drive: LongDrive,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Engine {
    /// N in vacuum, all nozzles together.
    pub thrust: f64,
    /// Exhaust speed, m/s. Fuel used per second is thrust divided by this.
    pub exhaust: f64,
    /// Part of the thrust lost at one Earth sea-level pressure.
    pub nozzle_loss: f64,
    /// Seconds from nothing to full.
    pub spool: f64,
    /// Thrust and fuel multiplier while boosting.
    pub boost: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct LiftEngines {
    pub engine: Engine,
    /// Where each nozzle sits. They share thrust equally and point down.
    pub nozzles: Vec<DVec3>,
    /// Seconds of emergency burn kept apart from the main tanks. 0 for ships that can glide.
    pub reserve: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Thrusters {
    /// Largest push along +X/-X, +Y/-Y, and backwards (+Z). Forward uses the same as backwards. N.
    pub push: DVec3,
    /// Largest turning force about X, Y, Z. N m.
    pub torque: DVec3,
    pub exhaust: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Wing {
    /// m².
    pub area: f64,
    pub span: f64,
    /// Mean chord, metres.
    pub chord: f64,
    /// Lift per radian.
    pub lift_slope: f64,
    /// Lift at zero angle.
    pub lift_zero: f64,
    /// Radians.
    pub stall: f64,
    /// Extra lift with landing flaps out.
    pub flap_lift: f64,
    pub flap_drag: f64,
    /// Induced drag: `k` in `cd = cd0 + k * cl²`.
    pub induced: f64,
    /// Largest turning coefficients from the flaps about X, Y, Z.
    pub control: DVec3,
    /// Largest flap travel, radians.
    pub flap_travel: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Hull {
    /// Drag area (coefficient times m²) head-on, folded for air.
    pub drag_front: f64,
    /// The same, side-on and belly-on.
    pub drag_side: f64,
    pub drag_belly: f64,
    /// Added when out.
    pub drag_gear: f64,
    pub drag_panels: f64,
    /// Air brakes fully open.
    pub drag_brake: f64,
    /// How strongly the ship turns to face the airflow, and resists turning. Coefficients on
    /// `size.x * size.x * size.z / 10`.
    pub weathercock: f64,
    pub damping: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct HeatShield {
    /// Heating multiplier. Folds nose shape and game tuning into one number.
    pub intake: f64,
    /// How much hotter it gets when the airflow misses the belly tiles.
    pub off_belly: f64,
    /// J/(m² K).
    pub capacity: f64,
    /// K. Above this the hull is damaged.
    pub limit: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Gear {
    /// Foot positions with legs fully out and unloaded.
    pub feet: Vec<DVec3>,
    /// Metres each leg can squash.
    pub stroke: f64,
    /// Seconds to fold or unfold.
    pub time: f64,
    /// Seconds by hand, with the engines dead.
    pub time_by_hand: f64,
    /// Airspeed above which it shakes, m/s. It tears off at 1.5 times this.
    pub max_speed: f64,
    /// Downward touchdown speed it survives without damage, m/s.
    pub max_sink: f64,
    /// Wheels roll forwards; pads do not.
    pub wheels: bool,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Limits {
    /// Turn rates asked for at full stick, rad/s about X, Y, Z.
    pub turn_rate: DVec3,
    /// Earth g the "limit G" assist allows.
    pub g: f64,
    /// How quickly the flight computer chases the stick: the share of what is missing that it asks for, per
    /// second. Racers snap to it and heavy haulers lean into it.
    #[serde(default = "usual_answer")]
    pub answer: f64,
    /// Seconds to swing the heat panels.
    pub panel_time: f64,
    /// Seconds to change between work, travel and air mode.
    pub mode_time: f64,
}

fn usual_answer() -> f64 {
    8.0
}

/// The engine for the long burn between places.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct LongDrive {
    /// 1.0 is an ordinary drive. Better drives take less time, never under two minutes.
    pub speed: f64,
    /// kg of fuel per second.
    pub fuel_rate: f64,
}

impl ShipSpec {
    pub fn from_ron(text: &str) -> Result<Self, String> {
        let spec: Self = ron::from_str(text).map_err(|e| e.to_string())?;
        spec.check()?;
        Ok(spec)
    }

    /// The free starter ship, built in so that tests and prediction need no files.
    pub fn tern() -> Self {
        Self::from_ron(include_str!("../../../data/ships/tern.ron")).expect("data/ships/tern.ron")
    }

    fn check(&self) -> Result<(), String> {
        let bad = |what: &str| Err(format!("{}: {what}", self.name));
        if self.dry_mass <= 0.0 || self.gyration.min_element() <= 0.0 {
            return bad("mass and gyration must be above zero");
        }
        if self.main.exhaust <= 0.0 || self.thrusters.exhaust <= 0.0 {
            return bad("exhaust speed must be above zero");
        }
        if self.wing.is_none() && self.lift.is_none() {
            return bad("needs wings, lift engines or both");
        }
        if self.lift.as_ref().is_some_and(|l| l.nozzles.is_empty() || l.engine.exhaust <= 0.0) {
            return bad("lift engines need nozzles and an exhaust speed");
        }
        // Much more than this and one slice of time overshoots; much less and the autopilot wallows.
        if !(3.0..=20.0).contains(&self.limits.answer) {
            return bad("answer must be between 3 and 20");
        }
        if self.gear.feet.len() < 3 {
            return bad("needs at least three feet");
        }
        Ok(())
    }

    /// Height of the origin above flat ground with the legs out and unloaded.
    pub fn standing_height(&self) -> f64 {
        -self.gear.feet.iter().map(|f| f.y).fold(f64::INFINITY, f64::min)
    }

    /// The same with the legs folded, lying on its belly.
    pub fn lying_height(&self) -> f64 {
        self.standing_height() - crate::contact::LEG
    }
}
