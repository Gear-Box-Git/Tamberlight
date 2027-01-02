//! What a body needs besides not being shot: warmth, clean surroundings, food, water and breath.
//! Everything here is slow and gives warning. Only heat, cold and dose can hurt, and only after minutes.

use crate::Grade;
use serde::{Deserialize, Serialize};

/// Everything in `data/body/needs.ron`, which explains each number.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct NeedsSpec {
    pub gap: f64,
    pub gap_s: f64,
    pub quickest: f64,
    pub recover: f64,
    pub felt: f64,
    pub harm: f64,
    pub sunlight: f64,
    pub room: f64,
    pub dose_space: f64,
    pub dose_bare: f64,
    pub dose_belt: f64,
    pub hull: f64,
    pub dose_clears: f64,
    pub dose_bed: f64,
    pub food_h: f64,
    pub water_h: f64,
    pub low: f64,
    pub weak: f64,
    pub meal_s: f64,
    pub meal: f64,
    pub meal_price: i64,
    pub kitchens: Vec<String>,
    pub run_s: f64,
    pub load: f64,
    pub breath_s: f64,
    pub winded: f64,
    pub jump: f64,
    pub turning: f64,
    pub grey: f64,
    pub grey_back: f64,
    pub out_s: f64,
}

impl NeedsSpec {
    pub fn standard() -> Self {
        ron::from_str(include_str!("../../../data/body/needs.ron")).expect("data/body/needs.ron")
    }

    /// Share of a jump left under this share of what a person can carry.
    pub fn spring(&self, load: f64) -> f64 {
        (1.0 - self.jump * load * load).max(0.5)
    }
}

/// What is round somebody now.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Surroundings {
    /// Degrees C as it feels. `None` in vacuum, where a shut suit neither gains nor loses much.
    pub felt: Option<f64>,
    /// Share of a full dose each second.
    pub dose: f64,
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct Needs {
    /// -1 frozen through, 0 right, 1 overheated.
    pub core: f64,
    /// 0 clean to 1 a full dose.
    pub dose: f64,
    /// 1 full to 0.
    pub food: f64,
    pub water: f64,
    /// Seconds that the last hot meal still does good.
    pub fed: f64,
    /// 1 fresh to 0 out of breath.
    pub stamina: f64,
    #[serde(skip)]
    pub winded: bool,
    /// How near somebody is to blacking out in a turn, 0 to 1.
    #[serde(skip)]
    pub grey: f64,
}

impl Default for Needs {
    fn default() -> Self {
        Self { core: 0.0, dose: 0.0, food: 1.0, water: 1.0, fed: 0.0, stamina: 1.0, winded: false, grey: 0.0 }
    }
}

const HOUR: f64 = 3600.0;

fn towards(x: f64, to: f64, by: f64) -> f64 {
    if x < to { (x + by).min(to) } else { (x - by).max(to) }
}

impl Needs {
    /// Time passes, for somebody whose suit is good from `coldest` to `hottest`. Returns harm a second.
    pub fn step(&mut self, spec: &NeedsSpec, round: Surroundings, (coldest, hottest): (f64, f64), dt: f64) -> f64 {
        let over = round.felt.map_or(0.0, |t| (t - hottest).max(0.0) - (coldest - t).max(0.0));
        if over == 0.0 {
            self.core = towards(self.core, 0.0, dt / spec.recover);
        } else {
            let takes = (spec.gap_s * spec.gap / over.abs()).max(spec.quickest);
            // Whoever comes out of the cold into the heat is warmed first.
            self.core = (self.core + over.signum() * dt / takes).clamp(-1.0, 1.0);
        }
        self.dose = (self.dose + (round.dose - 1.0 / (spec.dose_clears * HOUR)) * dt).clamp(0.0, 1.0);
        self.food = (self.food - dt / (spec.food_h * HOUR)).max(0.0);
        self.water = (self.water - dt / (spec.water_h * HOUR)).max(0.0);
        self.fed = (self.fed - dt).max(0.0);
        let all_in = |x: f64| if x >= 1.0 { spec.harm } else { 0.0 };
        all_in(self.core.abs()).max(all_in(self.dose))
    }

    /// Running, or getting breath back. `load` is the share of what a person can carry.
    pub fn breathe(&mut self, spec: &NeedsSpec, running: bool, load: f64, dt: f64) {
        let starved = self.food.min(self.water);
        if running {
            let heavy = 1.0 + spec.load * load * load;
            let weak = if starved <= 0.0 { spec.weak } else { 1.0 };
            let meal = if self.fed > 0.0 { spec.meal } else { 1.0 };
            self.stamina -= dt / spec.run_s * heavy * weak * meal * (1.0 + self.feels(spec));
        } else {
            let slow = if starved < spec.low { 2.0 } else { 1.0 } * (1.0 + self.feels(spec));
            self.stamina += dt / (spec.breath_s * slow);
        }
        self.stamina = self.stamina.clamp(0.0, 1.0);
        self.winded = if self.winded { self.stamina < spec.winded } else { self.stamina <= 0.0 };
    }

    /// How much heat, cold or dose is felt: 0 not yet, 1 all the way in.
    pub fn feels(&self, spec: &NeedsSpec) -> f64 {
        ((self.core.abs().max(self.dose) - spec.felt) / (1.0 - spec.felt)).clamp(0.0, 1.0)
    }

    /// A turn at this many g, for somebody who can stand `tolerance`. True when it puts them out.
    pub fn strain(&mut self, spec: &NeedsSpec, g: f64, tolerance: f64, dt: f64) -> bool {
        // A knock lasts a moment and is no turn, however hard.
        let over = (g - tolerance).min(6.0);
        self.grey = if over > 0.0 { self.grey + over / spec.grey * dt } else { self.grey - dt / spec.grey_back }.clamp(0.0, 1.0);
        let out = self.grey >= 1.0;
        if out {
            self.grey = 0.0;
        }
        out
    }

    /// Something hot to eat and drink.
    pub fn eat(&mut self, spec: &NeedsSpec) {
        (self.food, self.water, self.fed) = (1.0, 1.0, spec.meal_s);
    }

    /// Lying in a medical bed: warm, and the dose is washed out.
    pub fn rest(&mut self, spec: &NeedsSpec, grade: Grade, dt: f64) {
        let slow = match grade {
            Grade::Hospital => 1.0,
            Grade::SickBay => 3.0,
            Grade::Cot => 8.0,
        };
        self.dose = (self.dose - dt / (spec.dose_bed * slow)).max(0.0);
        self.core = towards(self.core, 0.0, dt / 20.0);
    }

    /// Waking in a bed after death: looked after, if not feasted.
    pub fn wake(&mut self) {
        *self = Self { food: self.food.max(0.5), water: self.water.max(0.5), ..Self::default() };
    }
}
