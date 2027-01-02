use serde::{Deserialize, Serialize};

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum Level {
    Calm,
    Watch,
    Crackdown,
    Lockdown,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum Crime {
    Murder,
    Piracy,
    ShipTheft,
    Assault,
    Smuggling,
    FleeingAStop,
    Trespass,
    RecklessLanding,
    PrisonBreak,
}

impl Crime {
    /// Raises the area's threat and makes the offender an outlaw.
    pub fn is_serious(self) -> bool {
        matches!(self, Crime::Murder | Crime::Piracy | Crime::ShipTheft)
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Patrol {
    OneSeat,
    /// Fighters in pairs, with more scans.
    Pairs,
    Gunships,
    WarshipBoarding,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Reach {
    NearStations,
    MainRoutes,
    /// With checkpoints.
    AllRoutes,
    Everywhere,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct LevelSpec {
    pub level: Level,
    pub from: i64,
    /// Trade tax in hundredths of a percent.
    pub tax_bp: i64,
    pub sentence_percent: i64,
    pub patrols: u32,
    pub patrol: Patrol,
    pub reach: Reach,
    /// Seconds for help to arrive.
    pub arrive: i64,
    /// Seconds between two patrols that look a ship in flight over, on average.
    #[serde(default)]
    pub rounds: i64,
    pub shift_percent: i64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct CrimeSpec {
    pub crime: Crime,
    pub points: i64,
    pub minutes: i64,
    pub fine: i64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct BountySpec {
    pub murder: i64,
    pub piracy: i64,
    pub ship_theft: i64,
    /// For bringing back someone who got out of the mine.
    #[serde(default)]
    pub prison_break: i64,
    pub most: i64,
    /// Share paid if the outlaw is brought in dead.
    pub dead_percent: i64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct MarshalSpec {
    pub shift_minute: i64,
    pub arrest: i64,
    pub most_minutes_a_day: i64,
    pub strikes: u32,
}

/// Everything in `data/law/law.ron`.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct LawSpec {
    pub levels: Vec<LevelSpec>,
    pub most_points: i64,
    pub forget: i64,
    pub margin: i64,
    pub arrest_relief: i64,
    pub crimes: Vec<CrimeSpec>,
    pub bounty: BountySpec,
    pub marshal: MarshalSpec,
}

/// Shortest and longest time in the Hale mine, whatever the multipliers say.
pub const SHORTEST_MINUTES: i64 = 5;
pub const LONGEST_MINUTES: i64 = 40;

impl LawSpec {
    pub fn standard() -> Self {
        let s: Self = ron::from_str(include_str!("../../../data/law/law.ron")).expect("data/law/law.ron");
        s.check().expect("data/law/law.ron");
        s
    }

    pub fn check(&self) -> Result<(), String> {
        use Level::*;
        if self.levels.iter().map(|l| l.level).ne([Calm, Watch, Crackdown, Lockdown]) || self.levels[0].from != 0 {
            return Err("need the four levels in order, Calm from 0".into());
        }
        if self.levels.windows(2).any(|w| w[1].from <= w[0].from + self.margin || w[1].tax_bp < w[0].tax_bp) {
            return Err("each level must start above the last by more than the margin, with no less tax".into());
        }
        if self.forget <= 0 || self.levels[3].from >= self.most_points {
            return Err("points must be forgotten, and Lockdown must be reachable".into());
        }
        use Crime::*;
        for c in [Murder, Piracy, ShipTheft, Assault, Smuggling, FleeingAStop, Trespass, RecklessLanding, PrisonBreak] {
            let n = self.crimes.iter().filter(|x| x.crime == c).count();
            if n != 1 {
                return Err(format!("{c:?} listed {n} times"));
            }
            if (self.crime(c).points > 0) != c.is_serious() {
                return Err(format!("{c:?}: only serious crimes raise the threat"));
            }
        }
        Ok(())
    }

    pub fn crime(&self, c: Crime) -> &CrimeSpec {
        self.crimes.iter().find(|x| x.crime == c).expect("checked when loaded")
    }

    pub fn level(&self, l: Level) -> &LevelSpec {
        &self.levels[l as usize]
    }

    pub(crate) fn bounty_for(&self, c: Crime) -> i64 {
        match c {
            Crime::Murder => self.bounty.murder,
            Crime::Piracy => self.bounty.piracy,
            Crime::ShipTheft => self.bounty.ship_theft,
            _ => 0,
        }
    }
}
