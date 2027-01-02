//! Ships for sale.

use serde::Deserialize;

/// Percent of the price that the seller gives for a ship brought back.
pub const BACK: i64 = 60;

/// One entry of `data/market/ships.ron`.
#[derive(Clone, Debug, PartialEq, Deserialize)]
pub struct ForSale {
    /// File name in `data/ships`.
    pub model: String,
    pub price: i64,
    pub about: String,
}

pub fn ships() -> Vec<ForSale> {
    ron::from_str(include_str!("../../../data/market/ships.ron")).expect("data/market/ships.ron")
}

/// One way the yard can fit a ship out. `data/market/fits.ron`.
#[derive(Clone, Debug, PartialEq, Deserialize)]
pub struct Fit {
    /// File name in `data/ships`.
    pub model: String,
    pub price: i64,
    pub about: String,
}

#[derive(Clone, Debug, Deserialize)]
pub struct Fits {
    labour: i64,
    /// By the ship as her maker builds her.
    ships: std::collections::BTreeMap<String, Vec<Fit>>,
}

impl Fits {
    pub fn standard() -> Self {
        ron::from_str(include_str!("../../../data/market/fits.ron")).expect("data/market/fits.ron")
    }
    /// The ship this one is made from, and everything she can be. `None` if she cannot be changed.
    pub fn of(&self, model: &str) -> Option<(&str, &[Fit])> {
        self.ships.iter().find(|(_, f)| f.iter().any(|f| f.model == model)).map(|(base, f)| (base.as_str(), f.as_slice()))
    }
    pub fn get(&self, model: &str) -> Option<&Fit> {
        self.of(model)?.1.iter().find(|f| f.model == model)
    }
    /// What a change costs. Less than nothing when more comes back for what is taken off.
    pub fn change(&self, from: &str, to: &str) -> Option<i64> {
        let all = self.of(from)?.1;
        let price = |model: &str| all.iter().find(|f| f.model == model).map(|f| f.price);
        (from != to).then_some(price(to)? + self.labour - price(from)? * BACK / 100)
    }
}

/// What a ship cost new, with what the yard has fitted. `None` if nobody sells her.
pub fn worth(model: &str) -> Option<i64> {
    let fits = Fits::standard();
    let (base, fitted) = fits.get(model).map_or((model, 0), |f| (fits.of(model).map_or(model, |o| o.0), f.price));
    ships().iter().find(|r| r.model == base).map(|r| r.price + fitted)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn no_round_of_refits_makes_money() {
        let fits = Fits::standard();
        for (base, all) in &fits.ships {
            assert_eq!((all[0].model.as_str(), all[0].price), (base.as_str(), 0), "the first is as she was made");
            // The cheapest way from each to each, by any number of changes. Money made anywhere would show as a way home below nothing.
            let n = all.len();
            let mut best = vec![vec![i64::MAX / 4; n]; n];
            for (i, a) in all.iter().enumerate() {
                for (j, b) in all.iter().enumerate().filter(|(j, _)| *j != i) {
                    best[i][j] = fits.change(&a.model, &b.model).unwrap();
                }
            }
            for k in 0..n {
                for i in 0..n {
                    for j in 0..n {
                        best[i][j] = best[i][j].min(best[i][k] + best[k][j]);
                    }
                }
            }
            assert!((0..n).all(|i| best[i][i] > 0), "{base}: {best:?}");
            // Nor does selling her changed bring back more than the change cost.
            for (i, a) in all.iter().enumerate() {
                for (j, b) in all.iter().enumerate() {
                    let gain = (worth(&b.model).unwrap() - worth(&a.model).unwrap()) * BACK / 100;
                    assert!(i == j || gain < best[i][j], "{} to {}", a.model, b.model);
                }
            }
        }
        assert_eq!(fits.change("tern", "tern"), None);
        assert_eq!(fits.change("tern", "wren"), None);
        assert_eq!(fits.change("wren", "tern_escort"), None);
    }
}
