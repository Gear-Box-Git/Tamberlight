//! Getting ore out of a seam: warm the rock until it glows, then crack it before it cools. Too much heat
//! shatters it. What each kind of ore stands is in `crate::seams`. Pure rules: the server decides who is holding which tool to what.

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
    /// The heat at which it is ruined. Ice melts long before rock bursts.
    #[serde(default = "whole")]
    pub bursts: f64,
    /// Heat gained each second under the drill, from the rubbing.
    #[serde(default)]
    pub drill_warms: f64,
    /// Once tested, the drill ruins it after `BITE_S` whenever it is too cold or too hot to crack.
    #[serde(default)]
    pub brittle: bool,
}

fn whole() -> f64 {
    1.0
}

/// Where in the span that `ready` gives a clean break begins, as a part of it. Above what the tool tells a
/// beginner to stop at, so it takes an eye on the heat, or somebody to keep it warm.
const SWEET: f64 = 0.4;

/// How long a brittle seam stands the drill at the wrong heat, seconds. Long enough to let go.
pub const BITE_S: f64 = 0.7;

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
    /// Seconds a drill has now been on brittle rock at the wrong heat.
    pub wrong: f64,
    /// It has been hotter than `Rules::scorches`.
    pub scorched: bool,
    /// The drill has found it too cold for a clean break since it began.
    pub rough: bool,
    /// With `Event::Cracked`: it was a clean break.
    pub clean: bool,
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
        // The drill keeps warming it while it works, so that much less has to be left by then.
        self.is_ready(heat) && self.is_ready(heat * (-self.cools * (self.crack_s + CHANGE_S)).exp() + self.drill_warms * self.crack_s)
    }

    /// Rock that is at least this hot all the while it is drilled breaks clean.
    pub fn sweet(&self) -> f64 {
        self.ready.0 + (self.ready.1 - self.ready.0) * SWEET
    }

    /// Hotter than this it is scorched, and breaks clean no more. Half way from too hot to ruined.
    pub fn scorches(&self) -> f64 {
        (self.ready.1 + self.bursts) / 2.0
    }

    /// The least heat to stop at: enough to change tools and still crack it.
    pub fn enough(&self) -> f64 {
        let (low, high) = self.ready;
        (0..=100).map(|i| low + (high - low) * f64::from(i) / 100.0).find(|h| self.stays_ready(*h)).unwrap_or(low)
    }
}

impl Seam {
    /// One step of `dt` seconds. Several people may work on one seam, each with a tool of their own.
    pub fn step(&mut self, rules: &Rules, tools: &[Tool], dt: f64) -> Option<Event> {
        let cutters = tools.iter().filter(|t| **t == Tool::Cutter).count() as f64;
        let drills = tools.iter().filter(|t| **t == Tool::Drill).count() as f64;
        self.heat = (self.heat * (1.0 - rules.cools * dt) + (rules.warms * cutters + rules.drill_warms * drills) * dt).max(0.0);
        if self.heat >= rules.bursts {
            *self = Self::default();
            return Some(Event::Shattered);
        }
        self.scorched |= self.heat > rules.scorches();
        self.clean = false;
        let takes = if self.tested { rules.crack_s } else { rules.test_s };
        self.wrong = if drills > 0.0 && self.tested && rules.brittle && !self.is_open(rules) { self.wrong + dt } else { 0.0 };
        if self.wrong >= BITE_S {
            *self = Self::default();
            return Some(Event::Shattered);
        }
        // Cold rock only blunts the drill once it is tested.
        if drills == 0.0 || (self.tested && !self.is_open(rules)) {
            self.drilled = 0.0;
            self.rough = false;
            return None;
        }
        self.rough |= self.heat < rules.sweet();
        self.drilled += drills * dt / takes;
        if self.drilled < 1.0 {
            return None;
        }
        self.drilled = 0.0;
        if self.tested {
            *self = Self { clean: !self.rough && !self.scorched, ..Self::default() };
            return Some(Event::Cracked);
        }
        self.tested = true;
        self.rough = false;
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
        Seam { heat: to, tested: true, ..Seam::default() }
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
    fn rubbing_warms_soft_rock_and_ruins_it_past_its_own_heat() {
        let r = Rules { bursts: 0.5, drill_warms: 0.1, ready: (0.2, 0.45), ..Rules::standard() };
        let mut s = Seam { heat: 0.3, tested: true, ..Seam::default() };
        for _ in 0..30 {
            assert_eq!(s.step(&r, &[Tool::Drill], DT), None);
        }
        assert!(s.heat > 0.35, "{s:?}");
        s.heat = 0.499;
        assert_eq!(s.step(&r, &[Tool::Cutter], DT), Some(Event::Shattered));
    }

    #[test]
    fn brittle_rock_breaks_under_the_drill_at_the_wrong_heat_but_not_at_once() {
        let r = Rules { brittle: true, ..Rules::standard() };
        let held = |heat: f64, seconds: f64| {
            let mut s = warmed(heat);
            (0..(seconds / DT) as u32).find_map(|_| s.step(&r, &[Tool::Drill], DT))
        };
        assert_eq!(held(0.3, BITE_S - 0.1), None);
        assert_eq!(held(0.3, BITE_S + 0.1), Some(Event::Shattered));
        assert_eq!(held(0.8, r.crack_s + 0.1), Some(Event::Cracked));
        // Testing it cold is safe.
        let mut s = Seam::default();
        assert_eq!((0..90).find_map(|_| s.step(&r, &[Tool::Drill], DT)), Some(Event::Tested));
    }

    /// Warms it to `heat`, lets go for as long as it takes to change tools, and drills.
    fn broke(heat: f64) -> Seam {
        let r = Rules::standard();
        let mut s = warmed(0.0);
        while s.heat < heat {
            assert_eq!(s.step(&r, &[Tool::Cutter], DT), None);
        }
        let _ = work(&mut s, &[], CHANGE_S);
        while !r.is_ready(s.heat) {
            assert_eq!(s.step(&r, &[], DT), None);
        }
        assert_eq!(work(&mut s, &[Tool::Drill], r.crack_s + 0.1).0, Some(Event::Cracked), "{heat}");
        s
    }

    #[test]
    fn hot_all_through_breaks_clean_and_barely_warm_or_scorched_does_not() {
        let r = Rules::standard();
        assert!(!broke(r.enough()).clean, "the least that will do is not clean");
        assert!(broke(0.84).clean && broke(0.92).clean);
        assert!(!broke(r.scorches() + 0.01).clean);
        // It is said once, and the next step forgets it.
        let mut s = broke(0.84);
        s.step(&r, &[], DT);
        assert_eq!(s, Seam::default());
    }

    #[test]
    fn two_people_are_quicker_than_one() {
        let time = |tools: &[Tool]| work(&mut Seam::default(), tools, 60.0).1;
        assert!(time(&[Tool::Drill, Tool::Drill]) < time(&[Tool::Drill]) * 0.6);
    }
}
