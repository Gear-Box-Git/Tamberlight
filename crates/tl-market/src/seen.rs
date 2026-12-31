//! What a player knows about prices: only what they, their scanner or a friend has seen, with its age.

use crate::Market;
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Sighting {
    pub price: i64,
    pub stock: i64,
    pub minute: i64,
}

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct PriceBook {
    /// Place, then good.
    seen: BTreeMap<String, BTreeMap<String, Sighting>>,
}

impl PriceBook {
    /// Note everything on show at a place the player is at or has scanned.
    pub fn look(&mut self, market: &Market, place: &str) {
        let Some(p) = market.spec().places.iter().find(|p| p.key == place) else { return };
        for s in &p.shelves {
            let stock = market.stock(place, &s.good).unwrap_or(0);
            let now = Sighting { price: s.price_at(stock), stock, minute: market.minute() };
            self.seen.entry(place.into()).or_default().insert(s.good.clone(), now);
        }
    }

    /// Take in a friend's book. The newer sighting wins.
    pub fn share(&mut self, friend: &PriceBook) {
        for (place, goods) in &friend.seen {
            let mine = self.seen.entry(place.clone()).or_default();
            for (good, s) in goods {
                if mine.get(good).is_none_or(|m| m.minute < s.minute) {
                    mine.insert(good.clone(), *s);
                }
            }
        }
    }

    pub fn get(&self, place: &str, good: &str) -> Option<Sighting> {
        self.seen.get(place)?.get(good).copied()
    }

    /// Up to four places that deal in `good`, newest sighting first, for the trade screen.
    pub fn compare(&self, good: &str) -> Vec<(&str, Sighting)> {
        let mut rows: Vec<_> = self.seen.iter().filter_map(|(p, g)| Some((p.as_str(), *g.get(good)?))).collect();
        rows.sort_by_key(|(_, s)| -s.minute);
        rows.truncate(4);
        rows
    }
}
