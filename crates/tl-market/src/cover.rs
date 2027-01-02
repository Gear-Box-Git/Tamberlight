//! What insuring a ship costs, and how long the insurer takes to find another. `data/market/cover.ron`.

use serde::Deserialize;
use tl_core::calls::Cover;

/// Grows with the ship's length, up to a limit.
#[derive(Clone, Copy, Debug, Deserialize)]
struct BySize {
    base: f64,
    per_metre: f64,
    most: f64,
}

impl BySize {
    fn of(self, metres: f64) -> f64 {
        (self.base + self.per_metre * metres).min(self.most)
    }
}

#[derive(Clone, Debug, Deserialize)]
pub struct Covers {
    parts: BySize,
    cargo: BySize,
    wait: BySize,
}

impl Covers {
    pub fn standard() -> Self {
        ron::from_str(include_str!("../../../data/market/cover.ron")).expect("data/market/cover.ron")
    }
    /// Seconds until a ship of this length can be had again.
    pub fn wait(&self, metres: f64) -> u32 {
        self.wait.of(metres).round() as u32
    }
    /// What this level costs until the next claim, in tens of credits.
    pub fn price(&self, cover: Cover, metres: f64) -> i64 {
        let price = match cover {
            Cover::Hull => return 0,
            Cover::Parts => self.parts,
            Cover::Cargo => self.cargo,
        };
        (price.of(metres) / 10.0).round() as i64 * 10
    }
    /// From one level to a better one. `None` if it is no better.
    pub fn change(&self, from: Cover, to: Cover, metres: f64) -> Option<i64> {
        (to > from).then(|| self.price(to, metres) - self.price(from, metres))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn more_cover_costs_more_and_large_ships_wait_longer_but_never_long() {
        let c = Covers::standard();
        let mut before = 0;
        for metres in [10.0, 14.0, 24.0, 40.0, 90.0, 205.0] {
            let wait = c.wait(metres);
            assert!(wait >= before && (60..=600).contains(&wait), "{metres} m: {wait} s");
            before = wait;
            let (parts, cargo) = (c.price(Cover::Parts, metres), c.price(Cover::Cargo, metres));
            // Having her whole at once costs 400: nobody would pay more to have less.
            assert!(0 < parts && parts < cargo && cargo < 400, "{metres} m: {parts} and {cargo}");
            assert_eq!(c.change(Cover::Parts, Cover::Cargo, metres), Some(cargo - parts));
        }
        assert!(c.wait(40.0) > c.wait(14.0));
        assert_eq!(c.change(Cover::Cargo, Cover::Parts, 40.0), None);
        assert_eq!(c.change(Cover::Hull, Cover::Hull, 40.0), None);
    }
}
