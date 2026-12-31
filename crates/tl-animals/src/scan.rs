use crate::{Act, Catalogue, Kind, Visible};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

/// What one player has learned. Saved with the account; it is knowledge, not property.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct FieldNotes {
    pub species: BTreeMap<Kind, SpeciesNotes>,
}

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct SpeciesNotes {
    /// 0 to 1.
    pub scanned: f64,
    pub filmed: Vec<Act>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ScanError {
    TooFar,
    /// Something is in the way.
    Blocked,
}

impl FieldNotes {
    /// Hold the scanner on an animal for `dt` seconds. Returns the lines this just revealed.
    ///
    /// `clear` is the server's line-of-sight check. Half range or closer scans at full speed.
    pub fn scan<'a>(&mut self, cat: &'a Catalogue, seen: &Visible, distance: f64, clear: bool, dt: f64) -> Result<Vec<&'a str>, ScanError> {
        let spec = cat.get(seen.kind);
        if !(0.0..=spec.scan_range).contains(&distance) {
            return Err(ScanError::TooFar);
        }
        if !clear {
            return Err(ScanError::Blocked);
        }
        let rate = (2.0 * (1.0 - distance / spec.scan_range)).clamp(0.1, 1.0);
        let n = self.species.entry(seen.kind).or_default();
        let before = n.scanned;
        n.scanned = (before + rate * dt.max(0.0) / spec.scan_seconds).min(1.0);
        let now = n.scanned;
        Ok(spec.notes.iter().filter(|l| (before < l.at || (before == 0.0 && l.at == 0.0)) && l.at <= now).map(|l| l.text.as_str()).collect())
    }

    /// Record a moment. True if it is behaviour worth having and new to this player.
    pub fn film(&mut self, cat: &Catalogue, seen: &Visible) -> bool {
        let n = self.species.entry(seen.kind).or_default();
        let new = cat.get(seen.kind).film.contains(&seen.act) && !n.filmed.contains(&seen.act);
        if new {
            n.filmed.push(seen.act);
        }
        new
    }

    /// Scanned fully and filmed doing everything on the list.
    pub fn complete(&self, cat: &Catalogue, kind: Kind) -> bool {
        self.species.get(&kind).is_some_and(|n| n.scanned >= 1.0 && cat.get(kind).film.iter().all(|a| n.filmed.contains(a)))
    }
}
