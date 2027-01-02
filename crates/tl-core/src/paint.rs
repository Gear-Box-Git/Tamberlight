//! How a ship is painted. Looks only: nothing that flies, fights, scans or pays reads it.
//!
//! One scheme is the same thing wherever it is kept: with one ship, or later with a company for all of theirs.

use serde::{Deserialize, Serialize};

/// Colours are keys in `data/market/paints.ron`, so that a scheme stays small, can be checked against what
/// somebody has earned, and can never be a colour nobody sees against the dark.
#[derive(Clone, Debug, Default, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(default)]
pub struct Scheme {
    /// Main, second and trim. An empty key leaves the maker's own colour.
    pub colours: [String; 3],
    /// How worn the paint is made to look, 0 to 100. Nothing to do with damage.
    pub wear: u8,
    /// Painted on both sides. Up to [`Scheme::HIGHEST`].
    pub number: Option<u16>,
}

impl Scheme {
    pub const HIGHEST: u16 = 999;
    pub const MOST_WEAR: u8 = 100;

    /// As the maker delivers it.
    pub fn is_plain(&self) -> bool {
        *self == Self::default()
    }
    /// Whether the numbers are within their limits. Whether the colours are anybody's to use is for the seller.
    pub fn is_sound(&self) -> bool {
        self.wear <= Self::MOST_WEAR && self.number.is_none_or(|n| n <= Self::HIGHEST)
    }
}
