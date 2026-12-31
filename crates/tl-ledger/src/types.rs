use serde::{Deserialize, Serialize};
use std::{fmt, str::FromStr};
use tl_core::{AccountId, ItemId};

/// Where new credits and items come from. The only holder whose balances may be negative.
pub const MINT: AccountId = AccountId(0);
/// Where destroyed items end up, so an item id can never come back.
pub const SCRAP: AccountId = AccountId(1);
/// Property that went to another server's ledger, or less than nothing for what came from one.
/// See [`crate::parcel`].
pub const AWAY: AccountId = AccountId(2);

/// Saved as text (see `Display`), so never change an existing spelling.
#[derive(Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum Asset {
    /// Whole in-game credits.
    Credits,
    /// One particular ship, crate, gun or part. There is only ever one of each.
    Item(ItemId),
    /// Loose goods in whole kilograms, by key into `data/goods`: water in a tank, ore in a silo.
    /// Goods in a crate are the crate's [`Asset::Item`] instead.
    Bulk(String),
}

impl fmt::Display for Asset {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Asset::Credits => write!(f, "credits"),
            Asset::Item(item) => write!(f, "item:{:032x}", item.0),
            Asset::Bulk(good) => write!(f, "bulk:{good}"),
        }
    }
}

impl FromStr for Asset {
    type Err = ParseError;
    fn from_str(s: &str) -> Result<Self, Self::Err> {
        match s.split_once(':') {
            None if s == "credits" => Ok(Asset::Credits),
            Some(("item", v)) => u128::from_str_radix(v, 16).map(|i| Asset::Item(ItemId(i))).map_err(|_| ParseError(s.to_owned())),
            Some(("bulk", v)) => Ok(Asset::Bulk(v.to_owned())),
            _ => Err(ParseError(s.to_owned())),
        }
    }
}

/// Where a holding is. Saved as text (see `Display`), so never change an existing spelling.
#[derive(Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum Place {
    /// Money that can be spent. Also used by [`MINT`], [`SCRAP`] and [`AWAY`].
    Wallet,
    /// Money locked by a contract until the server has checked the work.
    Escrow(u64),
    /// Carried by this person.
    Hands(AccountId),
    /// Aboard this ship.
    Ship(ItemId),
    /// Out in the world at a named site, such as `corrin.hangar`.
    Site(String),
    /// Behind the counter at a named site: owned, but not a thing you can see or grab.
    Store(String),
    /// Loose, away from any site. The server saves the exact position as its own record.
    Loose,
}

impl fmt::Display for Place {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Place::Wallet => write!(f, "wallet"),
            Place::Escrow(job) => write!(f, "escrow:{job}"),
            Place::Hands(who) => write!(f, "hands:{:032x}", who.0),
            Place::Ship(ship) => write!(f, "ship:{:032x}", ship.0),
            Place::Site(site) => write!(f, "site:{site}"),
            Place::Store(site) => write!(f, "store:{site}"),
            Place::Loose => write!(f, "loose"),
        }
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct ParseError(pub String);

impl fmt::Display for ParseError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "not a place or asset: {:?}", self.0)
    }
}
impl std::error::Error for ParseError {}

impl FromStr for Place {
    type Err = ParseError;
    fn from_str(s: &str) -> Result<Self, Self::Err> {
        let bad = || ParseError(s.to_owned());
        let hex = |v: &str| u128::from_str_radix(v, 16).map_err(|_| bad());
        Ok(match s.split_once(':') {
            None if s == "wallet" => Place::Wallet,
            None if s == "loose" => Place::Loose,
            Some(("escrow", v)) => Place::Escrow(v.parse().map_err(|_| bad())?),
            Some(("hands", v)) => Place::Hands(AccountId(hex(v)?)),
            Some(("ship", v)) => Place::Ship(ItemId(hex(v)?)),
            Some(("site", v)) => Place::Site(v.to_owned()),
            Some(("store", v)) => Place::Store(v.to_owned()),
            _ => return Err(bad()),
        })
    }
}

/// One owner's holdings in one place.
#[derive(Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub struct Holder {
    pub owner: AccountId,
    pub place: Place,
}

impl Holder {
    pub fn new(owner: AccountId, place: Place) -> Self {
        Self { owner, place }
    }
    pub fn wallet(owner: AccountId) -> Self {
        Self::new(owner, Place::Wallet)
    }
}

/// One side of a change. Moving something is a `-` entry at the old holder and a `+` at the new one.
#[derive(Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub struct Entry {
    pub holder: Holder,
    pub asset: Asset,
    pub amount: i64,
}

impl Entry {
    /// The two entries that move `amount` of `asset`.
    pub fn transfer(from: Holder, to: Holder, asset: Asset, amount: i64) -> [Entry; 2] {
        [Entry { holder: from, asset: asset.clone(), amount: -amount }, Entry { holder: to, asset, amount }]
    }
    pub fn credits(from: Holder, to: Holder, amount: i64) -> [Entry; 2] {
        Self::transfer(from, to, Asset::Credits, amount)
    }
    pub fn item(from: Holder, to: Holder, item: ItemId) -> [Entry; 2] {
        Self::transfer(from, to, Asset::Item(item), 1)
    }
}

/// The same inputs always give the same id, on any machine and in any version, so work repeated
/// after a crash names the same transaction. FNV-1a, 128 bit. Not a secret: never use it as a token.
pub fn derive_id(domain: &str, parts: &[u128]) -> u128 {
    const PRIME: u128 = 0x0000000001000000000000000000013b;
    let mut h: u128 = 0x6c62272e07bb014262b821756295c58d;
    let mut eat = |bytes: &[u8]| {
        for b in bytes {
            h = (h ^ u128::from(*b)).wrapping_mul(PRIME);
        }
    };
    eat(&(domain.len() as u64).to_le_bytes());
    eat(domain.as_bytes());
    for p in parts {
        eat(&p.to_le_bytes());
    }
    h
}

/// The account of a computer-run owner, such as `vantry.clinic`.
pub fn npc_account(key: &str) -> AccountId {
    AccountId(derive_id(&format!("npc:{key}"), &[]))
}
