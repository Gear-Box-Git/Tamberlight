//! Hunting ships that carry a Wick (`docs/WICK_DRIVE.md`): who may read the ember a ship leaves, and
//! the tether that holds a ship so its Wick will not take.
//!
//! The drive itself and how long embers last belong to `tl-flight`; the caller passes those in.

use crate::marshal::{Cause, MarshalOffice};
use crate::{LawBook, LawError, Time, MINUTE};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use tl_core::AccountId;

/// A line can be thrown this far, metres.
pub const THROW: f64 = 2_000.0;
/// It parts beyond this.
pub const PARTS: f64 = 3_000.0;
/// Longest a marshal may hold someone who is not wanted, for a scan and a search.
pub const INNOCENT_HOLD: Time = 2 * MINUTE;
/// After that, no marshal may hold them again for this long, unless they become wanted.
pub const LEFT_ALONE: Time = 10 * MINUTE;

/// The ember of one crossing. Keep it beside the server's ember, for as long as that lasts.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Trail {
    pub who: AccountId,
    pub left: Time,
    /// Wanted when they crossed. Settled then, so an ember never goes out and comes back.
    pub wanted: bool,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Sight {
    Gone,
    /// Anyone who flies close can read where the ship went.
    Near,
    /// Also marked on this reader's map.
    Marked,
}

impl Trail {
    pub fn leave(book: &LawBook, who: AccountId, now: Time) -> Self {
        Self { who, left: now, wanted: book.is_outlaw(who) }
    }

    /// What `reader` sees of it. `plain` and `long` are the seconds an ember lasts for most people
    /// and for the wanted. `hunting` is true for a marshal on shift or someone on a bounty job.
    pub fn sight(&self, reader: AccountId, hunting: bool, plain: Time, long: Time, book: &LawBook, now: Time) -> Sight {
        let lasts = if self.wanted { long.max(plain) } else { plain };
        if !(0..lasts).contains(&(now - self.left)) {
            return Sight::Gone;
        }
        // Someone who has paid since then is nobody's business, and outlaws get no police map.
        if hunting && self.wanted && book.is_outlaw(self.who) && !book.is_outlaw(reader) {
            Sight::Marked
        } else {
            Sight::Near
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
struct Line {
    by: AccountId,
    /// When it must be let go, for someone who is not wanted.
    until: Option<Time>,
}

/// Every line out now, by the person whose ship is held. A restart may drop them all safely.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct Tethers {
    lines: BTreeMap<AccountId, Vec<Line>>,
    /// When each innocent may be held again.
    alone: BTreeMap<AccountId, Time>,
}

impl Tethers {
    /// Throw a line at `target`, `distance` metres away. Anyone honest may hold an outlaw, anywhere.
    /// To hold someone else takes a marshal on shift, where there is law, with a cause the game can
    /// see; trying without one is a strike like any other bad stop.
    #[allow(clippy::too_many_arguments)]
    pub fn throw(
        &mut self,
        by: AccountId,
        target: AccountId,
        distance: f64,
        cause: Option<Cause>,
        area: &str,
        office: &mut MarshalOffice,
        book: &mut LawBook,
        now: Time,
    ) -> Result<(), LawError> {
        if by == target || !(0.0..=THROW).contains(&distance) {
            return Err(LawError::OutOfReach);
        }
        if book.is_outlaw(by) {
            return Err(LawError::BadRecord);
        }
        // One line each: throwing again lets go of the last.
        let until = if book.is_outlaw(target) {
            None
        } else {
            if book.level(area, now)?.is_none() {
                return Err(LawError::NoCause);
            }
            let held = self.lines.get(&target).and_then(|l| l.iter().find_map(|l| l.until));
            if held.is_none() && self.alone.get(&target).is_some_and(|t| now < *t) {
                return Err(LawError::HeldLately);
            }
            office.stop(by, target, cause, area, book, now)?;
            // A second marshal shares the first one's time and does not add to it.
            let until = held.unwrap_or(now + INNOCENT_HOLD);
            self.alone.insert(target, until + LEFT_ALONE);
            Some(until)
        };
        self.let_go(by);
        self.lines.entry(target).or_default().push(Line { by, until });
        Ok(())
    }

    pub fn let_go(&mut self, by: AccountId) {
        self.lines.retain(|_, l| {
            l.retain(|l| l.by != by);
            !l.is_empty()
        });
    }

    /// Whether a line is on this ship, for `Hold::Tether`.
    pub fn holds(&self, target: AccountId) -> bool {
        self.lines.contains_key(&target)
    }

    /// Part the lines that must go: too far, out of time, or no longer lawful. Call every second or
    /// so. `apart` gives the metres between two people's ships, or `None` if either is gone or the
    /// holder's ship is disabled.
    pub fn step(&mut self, book: &LawBook, now: Time, apart: impl Fn(AccountId, AccountId) -> Option<f64>) {
        self.lines.retain(|target, l| {
            l.retain_mut(|l| {
                if l.until.is_none() && !book.is_outlaw(*target) {
                    // Their time is served or paid.
                    return false;
                }
                if book.is_outlaw(*target) {
                    // The search turned something up.
                    l.until = None;
                }
                !book.is_outlaw(l.by) && l.until.is_none_or(|t| now < t) && apart(l.by, *target).is_some_and(|d| d <= PARTS)
            });
            !l.is_empty()
        });
        self.alone.retain(|_, t| now < *t);
    }
}
