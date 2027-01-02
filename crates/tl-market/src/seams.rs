//! Seams of ore at outposts, and what each kind of ore stands: `data/mining/seams.ron`. The cutting at
//! Vantry has its seams in the place's own file, and they are all `lampstone`.

use crate::dig::Rules;
use serde::Deserialize;
use std::{collections::BTreeMap, sync::OnceLock};

/// What the seams of a place without an entry in the file hold.
pub const USUAL: &str = "lampstone";

/// One kind of ore in the rock. Two kinds may give the same good and still ask for different handling.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Lode {
    /// What people call it, such as `Hale iron`.
    pub name: String,
    /// A key of `data/goods`.
    pub good: String,
    /// What to read on the rock once it is tested, such as `brittle, so never drill it cold`.
    pub asks: String,
    /// Left out, the usual rules of `data/market/digging.ron`.
    #[serde(default = "Rules::standard")]
    pub rules: Rules,
    /// Of the stone and of the crystals in it, red, green and blue from 0 to 1.
    pub stone: (f32, f32, f32),
    pub crystal: (f32, f32, f32),
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct At {
    pub name: String,
    pub lode: String,
    /// On the rock, in the place's own axes.
    pub at: (f64, f64, f64),
    /// Degrees, as for every other point: 0 looks to -Z, 90 to -X, 180 to +Z.
    pub yaw: f64,
    /// Degrees up from level. 0 is an upright wall.
    #[serde(default)]
    pub tilt: f64,
    /// Crates it gives before it is worked out.
    #[serde(default = "one")]
    pub rich: u8,
    /// It lies in the open, so the game draws the rock that it is in, half buried.
    #[serde(default)]
    pub rock: bool,
}

fn one() -> u8 {
    1
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Seams {
    pub lodes: BTreeMap<String, Lode>,
    /// By the scene of the place.
    pub places: BTreeMap<String, Vec<At>>,
}

impl Seams {
    pub fn standard() -> &'static Self {
        static ALL: OnceLock<Seams> = OnceLock::new();
        ALL.get_or_init(|| {
            let all: Self = ron::from_str(include_str!("../../../data/mining/seams.ron")).expect("data/mining/seams.ron");
            all.check().expect("data/mining/seams.ron");
            all
        })
    }

    pub fn at(&self, place: &str) -> &[At] {
        self.places.get(place).map_or(&[], Vec::as_slice)
    }

    /// The kind of ore of a seam, whichever file the seam is in.
    pub fn lode(&self, place: &str, point: &str) -> &Lode {
        let key = self.at(place).iter().find(|s| s.name == point).map_or(USUAL, |s| &s.lode);
        &self.lodes[key]
    }

    /// Whether any seam gives this good.
    pub fn give(&self, good: &str) -> bool {
        self.lodes.values().any(|l| l.good == good)
    }

    fn check(&self) -> Result<(), String> {
        if !self.lodes.contains_key(USUAL) {
            return Err(format!("there is no {USUAL}"));
        }
        for (key, l) in &self.lodes {
            let r = &l.rules;
            let ok = r.warms > 0.0 && r.cools >= 0.0 && r.test_s > 0.0 && r.crack_s > 0.0 && r.drill_warms >= 0.0;
            if !ok || !(0.0 < r.ready.0 && r.ready.0 < r.ready.1 && r.ready.1 <= r.bursts && r.bursts <= 1.0) {
                return Err(format!("{key}: impossible numbers"));
            }
            if l.asks.is_empty() || l.asks.chars().count() > 60 {
                return Err(format!("{key}: what it asks for is 1 to 60 characters"));
            }
        }
        for (place, all) in &self.places {
            for (i, s) in all.iter().enumerate() {
                if !self.lodes.contains_key(&s.lode) {
                    return Err(format!("{place}/{}: no ore called {}", s.name, s.lode));
                }
                if s.rich == 0 || !(0.0..=80.0).contains(&s.tilt) || all[..i].iter().any(|o| o.name == s.name) {
                    return Err(format!("{place}/{}: nothing in it, lying on its back, or named twice", s.name));
                }
            }
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::dig::{Event, Seam, Tool};

    const DT: f64 = 1.0 / 30.0;

    /// Stops warming when the game says so, takes a moment to change tools, and drills.
    fn by_the_book(r: &Rules, late: f64) -> Option<Event> {
        let mut s = Seam { tested: true, ..Seam::default() };
        while !r.stays_ready(s.heat) {
            assert_eq!(s.step(r, &[Tool::Cutter], DT), None);
        }
        for _ in 0..(late / DT) as u32 {
            if let Some(e) = s.step(r, &[Tool::Cutter], DT) {
                return Some(e);
            }
        }
        for _ in 0..30 {
            assert_eq!(s.step(r, &[], DT), None);
        }
        (0..((r.crack_s + 0.5) / DT) as u32).find_map(|_| s.step(r, &[Tool::Drill], DT))
    }

    #[test]
    fn every_ore_can_be_cracked_by_someone_who_reads_what_it_asks_for() {
        for (key, l) in &Seams::standard().lodes {
            assert_eq!(by_the_book(&l.rules, 0.0), Some(Event::Cracked), "{key}");
            assert_eq!(by_the_book(&l.rules, 0.5), Some(Event::Cracked), "{key}: half a second late");
            assert!(l.rules.stays_ready(l.rules.enough()), "{key}");
        }
    }

    /// Alone, with a moment to change tools, and with time to react.
    #[test]
    fn every_ore_can_be_broken_clean_by_one_person_with_a_good_eye() {
        for (key, l) in &Seams::standard().lodes {
            let r = &l.rules;
            let clean = |stop: f64| {
                let mut s = Seam { tested: true, ..Seam::default() };
                while s.heat < stop {
                    if s.step(r, &[Tool::Cutter], DT).is_some() {
                        return false;
                    }
                }
                (0..36).for_each(|_| {
                    s.step(r, &[], DT);
                });
                // Too hot for the drill is no harm: they wait and watch.
                while s.heat > r.ready.1 {
                    s.step(r, &[], DT);
                }
                (0..((r.crack_s + 0.5) / DT) as u32).find_map(|_| s.step(r, &[Tool::Drill], DT)) == Some(Event::Cracked) && s.clean
            };
            let good = (0..1000).filter(|i| f64::from(*i) / 1000.0 < r.bursts && clean(f64::from(*i) / 1000.0)).count() as f64 / 1000.0;
            let seconds = good / r.warms;
            assert!(seconds > 0.6, "{key}: {seconds:.2} s in which to let go of the cutter");
            assert!(!clean(r.enough()), "{key}: the least that will do is clean already");
        }
    }

    /// What is right for one ore has to be wrong for another, or they are one ore in different colours.
    #[test]
    fn each_ore_wants_handling_of_its_own() {
        let all = &Seams::standard().lodes;
        for (a, one) in all {
            for (b, other) in all.iter().filter(|o| o.0 > a) {
                let same = one.rules.stays_ready(other.rules.enough() + 0.02) && other.rules.stays_ready(one.rules.enough() + 0.02) && one.rules.brittle == other.rules.brittle;
                assert!(!same, "{a} and {b} are worked in the same way");
            }
        }
    }
}
