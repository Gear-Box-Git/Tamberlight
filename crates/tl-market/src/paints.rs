//! Plain colours for ships, and who may use them.

use serde::Deserialize;
use tl_core::{look::Rgb, paint::Scheme};

/// How a player comes by a colour. Never for money.
#[derive(Clone, Debug, PartialEq, Eq, Deserialize)]
pub enum How {
    Given,
    /// For this many jobs done, of any kind.
    Jobs(u32),
    /// Comes with something earned by teaching others, a key in `data/social/social.ron`.
    Look(String),
}

#[derive(Clone, Debug, PartialEq, Eq, Deserialize)]
pub struct Colour {
    pub key: String,
    pub name: String,
    pub rgb: Rgb,
    pub how: How,
}

/// `data/market/paints.ron`.
#[derive(Clone, Debug, PartialEq, Eq, Deserialize)]
pub struct Paints {
    /// What painting any ship costs, and what each metre of her length adds. Every colour costs the same.
    pub call: i64,
    pub per_metre: i64,
    pub colours: Vec<Colour>,
}

impl Paints {
    pub fn standard() -> Self {
        ron::from_str(include_str!("../../../data/market/paints.ron")).expect("data/market/paints.ron")
    }
    pub fn get(&self, key: &str) -> Option<&Colour> {
        self.colours.iter().find(|c| c.key == key)
    }
    /// What it costs to paint a ship this long.
    pub fn price(&self, metres: f64) -> i64 {
        self.call + self.per_metre * metres.ceil() as i64
    }
    /// Main, second and trim as red, green and blue. `None` for the maker's own, and for a key that is not known here.
    pub fn rgb(&self, s: &Scheme) -> [Option<Rgb>; 3] {
        s.colours.each_ref().map(|k| self.get(k).map(|c| c.rgb))
    }
}

impl Colour {
    /// Whether it is free to use for someone who has done so many jobs and earned these looks.
    pub fn is_open(&self, jobs: u32, earned: impl Fn(&str) -> bool) -> bool {
        match &self.how {
            How::Given => true,
            How::Jobs(n) => jobs >= *n,
            How::Look(key) => earned(key),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::collections::HashSet;

    /// Brightness as the eye has it, 0 to 1.
    fn bright(c: Rgb) -> f64 {
        let part = |x: u8| (f64::from(x) / 255.0).powf(2.2);
        0.2126 * part(c[0]) + 0.7152 * part(c[1]) + 0.0722 * part(c[2])
    }

    #[test]
    fn no_colour_hides_a_ship_and_none_looks_like_another() {
        let all = Paints::standard();
        // The darkest skin a ship leaves its maker with is Ostrell's belly, #2F3133.
        for c in &all.colours {
            assert!(bright(c.rgb) >= bright([0x2f, 0x31, 0x33]), "{} is too dark to see in space", c.key);
        }
        for (i, a) in all.colours.iter().enumerate() {
            for b in &all.colours[i + 1..] {
                let gap: i32 = (0..3).map(|k| (i32::from(a.rgb[k]) - i32::from(b.rgb[k])).abs()).sum();
                assert!(gap >= 24, "{} and {} look the same", a.key, b.key);
            }
        }
        let keys: HashSet<_> = all.colours.iter().map(|c| &c.key).collect();
        assert_eq!(keys.len(), all.colours.len());
        assert!(all.colours.iter().filter(|c| c.how == How::Given).count() >= 6, "a new player has something to choose from");
        assert!(all.call > 0 && all.per_metre >= 0);
    }
}
