use serde::{Deserialize, Serialize};

/// The three grades of medical bed.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum Grade {
    /// A bunk with a first aid box, as in outposts.
    Cot,
    /// Aboard ships fitted for it, and in small clinics.
    SickBay,
    Hospital,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct BedSpec {
    pub grade: Grade,
    pub reach: f64,
    pub heals: f64,
    pub limit: f64,
    pub wait: f64,
    pub uses: u32,
}

/// Everything in `data/body/body.ron`, which explains each number.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct BodySpec {
    pub steps: (f64, f64, f64),
    pub bleed: f64,
    pub faint_at: f64,
    pub dead_at: f64,
    pub refill: f64,
    pub kill: f64,
    pub down: f64,
    pub pressed: f64,
    pub revived: f64,
    pub dress: f64,
    pub revive: f64,
    pub field_limit: f64,
    pub fall_from: f64,
    pub fall_harm: f64,
    pub beds: Vec<BedSpec>,
}

impl BodySpec {
    pub fn standard() -> Self {
        let s: Self = ron::from_str(include_str!("../../../data/body/body.ron")).expect("data/body/body.ron");
        s.check().expect("data/body/body.ron");
        s
    }

    pub fn check(&self) -> Result<(), String> {
        let (a, b, c) = self.steps;
        if !(0.0 < a && a < b && b < c && c < 100.0 && self.kill > 100.0) {
            return Err("steps must rise, below 100, and killing takes more than 100".into());
        }
        if !(self.dead_at < self.faint_at && self.revived < 100.0 && self.pressed < 1.0) {
            return Err("fainting comes before death, and help must help".into());
        }
        let grades: Vec<_> = self.beds.iter().map(|b| b.grade).collect();
        if grades != [Grade::Cot, Grade::SickBay, Grade::Hospital] {
            return Err("need the three grades of bed in order".into());
        }
        if self.beds.windows(2).any(|w| w[1].reach <= w[0].reach || w[1].heals <= w[0].heals || w[1].limit >= w[0].limit) {
            return Err("a better bed must reach further and heal faster and further".into());
        }
        Ok(())
    }

    pub fn bed(&self, grade: Grade) -> &BedSpec {
        &self.beds[grade as usize]
    }
}
