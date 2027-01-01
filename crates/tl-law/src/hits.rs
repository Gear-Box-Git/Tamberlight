//! Was that shot an accident? Stray hits that shields absorb bring a warning. Steady fire, hull
//! damage or a kill is a crime.

use crate::{Crime, Time};
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;
use tl_core::AccountId;

/// Shield hits within [`WINDOW`] seconds that still count as stray.
pub const STRAY_HITS: u32 = 5;
pub const WINDOW: Time = 10;
/// Warnings against one victim within [`MEMORY`] before the next stray counts as an attack.
pub const WARNINGS: u32 = 3;
pub const MEMORY: Time = 10 * 60;

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Damage {
    Shield,
    Hull,
    /// A ship was left dead in space, or blown up. Hull damage usually came before it.
    Ship,
    /// The pilot or crew died of it.
    Kill,
}

/// Why this attack is allowed, if it is. The server knows these facts.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct Standing {
    pub victim_is_outlaw: bool,
    /// Both companies signed, and this war covers both people.
    pub at_war: bool,
    /// Duel, race or training both agreed to.
    pub agreed: bool,
    /// A marshal on shift against someone with a sentence to serve. They may be brought down, not killed.
    pub on_duty: bool,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Verdict {
    Allowed,
    Warning,
    /// Already charged for this fight.
    Continuing,
    Crime(Crime),
}

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
struct Fight {
    hits: Vec<Time>,
    warned: Vec<Time>,
    /// When the attacker was last charged over this victim.
    charged: Option<Time>,
    /// When the attacker last stopped this victim's ship.
    #[serde(default)]
    stopped: Option<Time>,
}

/// Recent fire between pairs of people. Safe to lose on a restart.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct HitLog {
    fights: BTreeMap<AccountId, BTreeMap<AccountId, Fight>>,
}

impl HitLog {
    pub fn hit(&mut self, by: AccountId, on: AccountId, damage: Damage, standing: Standing, now: Time) -> Verdict {
        if by == on || standing.victim_is_outlaw || standing.at_war || standing.agreed || (standing.on_duty && damage != Damage::Kill) {
            return Verdict::Allowed;
        }
        // Shooting back at someone charged with attacking you is self-defence.
        let provoked = self.fights.get(&on).and_then(|f| f.get(&by)).and_then(|f| f.charged).is_some_and(|t| now - t < MEMORY);
        if provoked {
            return Verdict::Allowed;
        }
        let f = self.fights.entry(by).or_default().entry(on).or_default();
        f.hits.retain(|t| now - t < WINDOW);
        f.warned.retain(|t| now - t < MEMORY);
        if damage == Damage::Kill {
            f.charged = Some(now);
            return Verdict::Crime(Crime::Murder);
        }
        if damage == Damage::Ship {
            let known = f.stopped.is_some_and(|t| now - t < MEMORY);
            (f.charged, f.stopped) = (Some(now), Some(now));
            return if known { Verdict::Continuing } else { Verdict::Crime(Crime::Piracy) };
        }
        let first = f.hits.is_empty();
        f.hits.push(now);
        let steady = f.hits.len() as u32 > STRAY_HITS || (first && f.warned.len() as u32 >= WARNINGS);
        if damage == Damage::Hull || steady {
            let known = f.charged.is_some_and(|t| now - t < MEMORY);
            f.charged = Some(now);
            return if known { Verdict::Continuing } else { Verdict::Crime(Crime::Assault) };
        }
        if first {
            f.warned.push(now);
        }
        Verdict::Warning
    }

    /// Whether the attacker was charged over this victim within [`MEMORY`].
    pub fn charged(&self, by: AccountId, on: AccountId, now: Time) -> bool {
        self.fights.get(&by).and_then(|f| f.get(&on)).and_then(|f| f.charged).is_some_and(|t| now - t < MEMORY)
    }

    /// Forget old fights. Call now and then.
    pub fn tidy(&mut self, now: Time) {
        for f in self.fights.values_mut() {
            f.retain(|_, f| {
                let last = f.hits.iter().chain(&f.warned).chain(&f.charged).max();
                last.is_some_and(|t| now - t < MEMORY)
            });
        }
        self.fights.retain(|_, f| !f.is_empty());
    }
}
