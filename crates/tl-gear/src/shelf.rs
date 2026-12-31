//! What a shop has left. Each kind of thing has a full number, and what is sold comes back one at a
//! time: cheap things within the hour, the dearest once a day. Only what is missing is kept, so an
//! untouched shop needs no saving and new goods in the catalogue are simply there.

use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

/// `(price below, how many on the shelf, seconds until one more comes)`
const TIERS: [(i64, u32, i64); 5] = [(200, 20, 180), (1_000, 8, 900), (4_000, 4, 3_600), (12_000, 2, 14_400), (i64::MAX, 1, 86_400)];

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
struct Gone {
    count: u32,
    /// Unix seconds when the count was last right.
    since: i64,
}

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct Stock {
    gone: BTreeMap<String, Gone>,
}

fn tier(price: i64) -> (u32, i64) {
    let (_, most, every) = *TIERS.iter().find(|t| price < t.0).expect("the last has no end");
    (most, every)
}

impl Stock {
    pub fn left(&self, id: &str, price: i64, now: i64) -> u32 {
        let (most, _) = tier(price);
        most - self.missing(id, price, now).map_or(0, |g| g.count.min(most))
    }

    /// Takes this many off the shelf, or none if there are too few.
    pub fn take(&mut self, id: &str, price: i64, count: u32, now: i64) -> bool {
        if self.left(id, price, now) < count {
            return false;
        }
        // Whatever has come back since is forgotten here, so the list stays as short as it can be.
        let mut gone = self.missing(id, price, now).unwrap_or(Gone { count: 0, since: now });
        gone.count += count;
        self.gone.insert(id.into(), gone);
        true
    }

    fn missing(&self, id: &str, price: i64, now: i64) -> Option<Gone> {
        let g = self.gone.get(id)?;
        let (_, every) = tier(price);
        let back = (now - g.since).max(0) / every;
        // Time towards the next one is kept.
        let count = i64::from(g.count) - back;
        (count > 0).then(|| Gone { count: count as u32, since: g.since + back * every })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn what_is_sold_comes_back_one_at_a_time() {
        let mut s = Stock::default();
        assert_eq!(s.left("gun", 980, 0), 8);
        assert!(s.take("gun", 980, 1, 0) && s.take("gun", 980, 7, 100));
        assert_eq!(s.left("gun", 980, 100), 0);
        assert!(!s.take("gun", 980, 1, 899));
        assert_eq!(s.left("gun", 980, 900), 1);
        // Buying it at once does not restart the wait for the next.
        assert!(s.take("gun", 980, 1, 1_000));
        assert_eq!((s.left("gun", 980, 1_799), s.left("gun", 980, 1_800)), (0, 1));
        assert_eq!(s.left("gun", 980, 1_000_000), 8, "and never more than full");
        assert_eq!(s.left("other", 980, 0), 8);
    }

    #[test]
    fn odd_asks_and_clocks_change_nothing() {
        let mut s = Stock::default();
        assert!(!s.take("ring", 50_000, 2, 0) && !s.take("ring", 50_000, u32::MAX, 0));
        assert_eq!(s, Stock::default());
        assert!(s.take("ring", 50_000, 1, 500));
        assert_eq!(s.left("ring", 50_000, 0), 0, "a clock set back brings nothing back");
        // A price that rose leaves fewer places on the shelf than were sold.
        let mut s = Stock::default();
        assert!(s.take("gun", 100, 20, 0));
        assert_eq!(s.left("gun", 50_000, 1), 0);
        let again: Stock = serde_json::from_str(&serde_json::to_string(&s).unwrap()).unwrap();
        assert_eq!(again, s);
    }
}
