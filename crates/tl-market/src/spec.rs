use serde::{Deserialize, Serialize};
use std::collections::BTreeSet;

/// Everything in `data/market/places.ron`.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct MarketSpec {
    pub places: Vec<PlaceSpec>,
    pub freight: FreightSpec,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct PlaceSpec {
    pub key: String,
    pub name: String,
    /// Credits in the shop's till at the start, and the most it keeps.
    pub till: i64,
    pub till_max: i64,
    pub shelves: Vec<Shelf>,
    /// Mines, wells, farms and gas depots.
    pub makes: Vec<Flow>,
    /// What residents and local trades use up. They pay the shop for it.
    pub uses: Vec<Flow>,
    pub works: Vec<Works>,
    /// Goods the law forbids here.
    pub banned: Vec<String>,
    /// What the shop pays for goods it knows are stolen, in hundredths of the price.
    #[serde(default = "half")]
    pub stolen_percent: i64,
}

fn half() -> i64 {
    50
}

/// One good at one place. The price depends on the stock and nothing else, in a straight line:
/// `empty_price` with nothing left, `price` at `stock`, lower still as the warehouse fills.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Shelf {
    pub good: String,
    pub stock: i64,
    pub price: i64,
    pub empty_price: i64,
    /// Most the warehouse can hold, kg.
    pub room: i64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Flow {
    pub good: String,
    pub kg_per_day: i64,
}

/// A plant that turns goods into other goods. Amounts are per batch.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Works {
    pub name: String,
    pub takes: Vec<(String, i64)>,
    pub gives: Vec<(String, i64)>,
    pub batches_per_day: i64,
}

/// Computer-run freighters. They only fly for a wide gap in price, which leaves the rest to players.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct FreightSpec {
    pub ships: usize,
    pub load_kg: i64,
    pub trip_minutes: i64,
    /// Credits per tonne a trip must earn before anyone bothers.
    pub cost_per_tonne: i64,
    /// Insurance on the load, in hundredths of what it cost. Dear goods need a wider gap.
    pub cover_percent: i64,
}

impl Shelf {
    /// Credits per tonne when `stock` kg are on hand, rounded to the nearest credit.
    pub fn price_at(&self, stock: i64) -> i64 {
        let n = self.stock as i128;
        let p = self.empty_price as i128 * n - (self.empty_price - self.price) as i128 * stock as i128;
        ((2 * p + n) / (2 * n)) as i64
    }

    /// Exact worth of the stock between `low` and `high` kg, as (numerator, denominator) in credits.
    /// It is the area under the price line, so splitting a trade never changes its worth.
    pub(crate) fn worth(&self, low: i64, high: i64) -> (i128, i128) {
        let (a, b, n) = (low as i128, high as i128, self.stock as i128);
        let (e, d) = (self.empty_price as i128, (self.empty_price - self.price) as i128);
        (2 * n * e * (b - a) - d * (b * b - a * a), 2000 * n)
    }

    /// What `kg` cost with `stock` on hand, or `None` if there is not so much.
    pub fn costs(&self, stock: i64, kg: i64) -> Option<i64> {
        (kg > 0 && kg <= stock).then(|| self.worth_up(stock - kg, stock))
    }

    /// What a shop pays for `kg` with `stock` on hand, before tax, or `None` if it has no room.
    pub fn pays(&self, stock: i64, kg: i64) -> Option<i64> {
        (kg > 0 && kg <= self.room - stock).then(|| self.worth_down(stock, stock + kg))
    }

    pub(crate) fn worth_down(&self, low: i64, high: i64) -> i64 {
        let (n, d) = self.worth(low, high);
        (n / d) as i64
    }

    pub(crate) fn worth_up(&self, low: i64, high: i64) -> i64 {
        let (n, d) = self.worth(low, high);
        ((n + d - 1) / d) as i64
    }
}

impl MarketSpec {
    /// The markets that ship with the game.
    pub fn standard() -> Self {
        Self::from_ron(include_str!("../../../data/market/places.ron")).expect("data/market/places.ron")
    }

    pub fn from_ron(text: &str) -> Result<Self, String> {
        let spec: Self = ron::from_str(text).map_err(|e| e.to_string())?;
        spec.check()?;
        Ok(spec)
    }

    /// Refuses data that would let the shops make goods or money from nothing.
    pub fn check(&self) -> Result<(), String> {
        let f = &self.freight;
        if f.load_kg <= 0 || f.trip_minutes <= 0 || f.cost_per_tonne < 0 || f.cover_percent < 0 {
            return Err("freight: load and trip must be above zero".into());
        }
        let mut keys = BTreeSet::new();
        for p in &self.places {
            let err = |what: String| Err(format!("{}: {what}", p.key));
            if !keys.insert(&p.key) {
                return err("listed twice".into());
            }
            if p.till < 0 || p.till > p.till_max {
                return err("till must be between 0 and till_max".into());
            }
            if !(0..100).contains(&p.stolen_percent) {
                return err("stolen goods must sell for less than honest ones".into());
            }
            let mut goods = BTreeSet::new();
            for s in &p.shelves {
                if !goods.insert(s.good.as_str()) {
                    return err(format!("{} listed twice", s.good));
                }
                if p.banned.contains(&s.good) {
                    return err(format!("{} is both sold and banned", s.good));
                }
                if s.stock <= 0 || s.stock > s.room || s.room > 1_000_000_000 {
                    return err(format!("{}: stock must be above 0 and fit the room", s.good));
                }
                if s.price <= 0 || s.price >= s.empty_price || s.empty_price > 1_000_000 {
                    return err(format!("{}: need 0 < price < empty_price", s.good));
                }
                if s.price_at(s.room) < 1 {
                    return err(format!("{}: worthless before the warehouse is full", s.good));
                }
            }
            for f in p.makes.iter().chain(&p.uses) {
                if !goods.contains(f.good.as_str()) || f.kg_per_day <= 0 {
                    return err(format!("{}: flow needs a shelf and a rate above 0", f.good));
                }
            }
            for w in &p.works {
                let all = w.takes.iter().chain(&w.gives);
                if all.clone().any(|(g, kg)| !goods.contains(g.as_str()) || *kg <= 0) || w.batches_per_day <= 0 {
                    return err(format!("{}: works need shelves and amounts above 0", w.name));
                }
                let sum = |v: &[(String, i64)]| v.iter().map(|x| x.1).sum::<i64>();
                if sum(&w.gives) > sum(&w.takes) {
                    return err(format!("{}: gives more kilograms than it takes", w.name));
                }
            }
        }
        Ok(())
    }
}
