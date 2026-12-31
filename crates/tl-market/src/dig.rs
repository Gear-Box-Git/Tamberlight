//! Getting ore out of a seam: warm the rock until it glows, then crack it before it cools. Too much heat
//! shatters it. Pure rules: the server decides who is holding which tool to what.

use serde::{Deserialize, Serialize};

/// `data/market/digging.ron`. Heat runs from 0, cold, to 1, where the rock bursts.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Rules {
    /// Gained each second under the cutter.
    pub warms: f64,
    /// Share of the heat lost each second.
    pub cools: f64,
    /// The drill cracks rock between these two.
    pub ready: (f64, f64),
    /// Seconds of drilling to test a seam, and to crack it.
    pub test_s: f64,
    pub crack_s: f64,
    /// Seconds until a seam that was cracked or shattered can be worked again.
    pub back_s: u64,
}

/// Time to put one tool away and bring the other to bear, seconds.
const CHANGE_S: f64 = 1.5;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Tool {
    Cutter,
    Drill,
}

/// One seam as it is now. Heat is not saved: rock cools while the server is down.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Seam {
    pub heat: f64,
    /// Somebody has tested it since it came back.
    pub tested: bool,
    /// Work with the drill so far, 0 to 1.
    pub drilled: f64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Event {
    Tested,
    Cracked,
    /// Nothing is left of it.
    Shattered,
}

impl Rules {
    pub fn standard() -> Self {
        ron::from_str(include_str!("../../../data/market/digging.ron")).expect("data/market/digging.ron")
    }

    pub fn is_ready(&self, heat: f64) -> bool {
        (self.ready.0..=self.ready.1).contains(&heat)
    }

    /// Ready, and still so after changing tools and drilling. Rock that has only just begun to glow goes cold
    /// under the drill, so nobody should be told that it is time to stop.
    pub fn stays_ready(&self, heat: f64) -> bool {
        self.is_ready(heat) && self.is_ready(heat * (-self.cools * (self.crack_s + CHANGE_S)).exp())
    }
}

impl Seam {
    /// One step of `dt` seconds. Several people may work on one seam, each with a tool of their own.
    pub fn step(&mut self, rules: &Rules, tools: &[Tool], dt: f64) -> Option<Event> {
        let cutters = tools.iter().filter(|t| **t == Tool::Cutter).count() as f64;
        let drills = tools.iter().filter(|t| **t == Tool::Drill).count() as f64;
        self.heat = (self.heat * (1.0 - rules.cools * dt) + rules.warms * cutters * dt).max(0.0);
        if self.heat >= 1.0 {
            *self = Self::default();
            return Some(Event::Shattered);
        }
        let takes = if self.tested { rules.crack_s } else { rules.test_s };
        // Cold rock only blunts the drill once it is tested.
        if drills == 0.0 || (self.tested && !self.is_open(rules)) {
            self.drilled = 0.0;
            return None;
        }
        self.drilled += drills * dt / takes;
        if self.drilled < 1.0 {
            return None;
        }
        self.drilled = 0.0;
        if self.tested {
            *self = Self::default();
            return Some(Event::Cracked);
        }
        self.tested = true;
        Some(Event::Tested)
    }

    fn is_open(&self, rules: &Rules) -> bool {
        rules.is_ready(self.heat)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const DT: f64 = 1.0 / 30.0;

    /// Works until something happens or `limit` seconds pass. Returns that and the seconds taken.
    fn work(s: &mut Seam, tools: &[Tool], limit: f64) -> (Option<Event>, f64) {
        let mut t = 0.0;
        while t < limit {
            t += DT;
            if let Some(e) = s.step(&Rules::standard(), tools, DT) {
                return (Some(e), t);
            }
        }
        (None, t)
    }

    fn warmed(to: f64) -> Seam {
        Seam { heat: to, tested: true, drilled: 0.0 }
    }

    #[test]
    fn test_warm_and_crack() {
        let r = Rules::standard();
        let mut s = Seam::default();
        assert_eq!(work(&mut s, &[Tool::Drill], 60.0).0, Some(Event::Tested));
        assert_eq!(work(&mut s, &[Tool::Drill], 60.0).0, None, "cold rock does not crack");
        // A little past the first glow, since it cools while the drill bites.
        while s.heat < r.ready.0 + 0.05 {
            assert_eq!(s.step(&r, &[Tool::Cutter], DT), None);
        }
        assert_eq!(work(&mut s, &[Tool::Drill], r.crack_s + 1.0).0, Some(Event::Cracked), "there is time to change tools and crack it");
        assert_eq!(s, Seam::default());
    }

    #[test]
    fn too_much_heat_shatters_it_but_not_before_a_careful_person_can_stop() {
        let r = Rules::standard();
        let mut s = warmed(r.ready.0);
        let (e, t) = work(&mut s, &[Tool::Cutter], 60.0);
        assert_eq!(e, Some(Event::Shattered));
        assert!(t > 2.0, "{t} s between ready and ruined");
    }

    #[test]
    fn a_glowing_rock_gives_time_to_change_tools_and_then_goes_cold() {
        let r = Rules::standard();
        let mut s = warmed((r.ready.0 + r.ready.1) / 2.0);
        assert_eq!(work(&mut s, &[], 1.0).0, None);
        assert_eq!(work(&mut s.clone(), &[Tool::Drill], r.crack_s + 0.1).0, Some(Event::Cracked));
        work(&mut s, &[], 30.0);
        assert_eq!(work(&mut s, &[Tool::Drill], 10.0).0, None);
    }

    /// Stopping the moment the game says so has to work.
    #[test]
    fn rock_that_is_called_ready_can_be_cracked() {
        let r = Rules::standard();
        let mut s = warmed(0.0);
        while !r.stays_ready(s.heat) {
            assert_eq!(s.step(&r, &[Tool::Cutter], DT), None);
        }
        assert_eq!(work(&mut s, &[], CHANGE_S).0, None);
        assert_eq!(work(&mut s, &[Tool::Drill], r.crack_s + 0.1).0, Some(Event::Cracked));
    }

    #[test]
    fn two_people_are_quicker_than_one() {
        let time = |tools: &[Tool]| work(&mut Seam::default(), tools, 60.0).1;
        assert!(time(&[Tool::Drill, Tool::Drill]) < time(&[Tool::Drill]) * 0.6);
    }
}
