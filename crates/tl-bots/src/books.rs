//! Checks that property is neither lost nor copied.

use std::collections::BTreeMap;
use tl_core::{AccountId, ItemId};

/// A server's property at one moment, as plainly as it can be put. `items` holds one entry for
/// each place an item is found in, so a copied item shows up twice.
#[derive(Clone, Debug, Default)]
pub struct Books {
    pub credits: BTreeMap<AccountId, i64>,
    pub items: Vec<ItemId>,
}

/// What should be there.
#[derive(Clone, Debug, Default)]
pub struct Expected {
    /// Sum over every account, shops and escrow included.
    pub credits: i64,
    pub items: Vec<ItemId>,
}

pub fn faults(books: &Books, expected: &Expected) -> Vec<String> {
    let mut out = Vec::new();
    let total: i64 = books.credits.values().sum();
    if total != expected.credits {
        out.push(format!("credits add up to {total}, not {}", expected.credits));
    }
    for (who, amount) in &books.credits {
        if *amount < 0 {
            out.push(format!("account {} has {amount} credits", who.0));
        }
    }
    let mut count: BTreeMap<ItemId, i32> = BTreeMap::new();
    for item in &expected.items {
        count.entry(*item).or_default();
    }
    for item in &books.items {
        *count.entry(*item).or_default() += 1;
    }
    for (item, n) in count {
        match (n, expected.items.contains(&item)) {
            (0, _) => out.push(format!("item {} is lost", item.0)),
            (_, false) => out.push(format!("item {} should not exist", item.0)),
            (1, true) => {}
            (n, true) => out.push(format!("item {} is in {n} places", item.0)),
        }
    }
    out
}
