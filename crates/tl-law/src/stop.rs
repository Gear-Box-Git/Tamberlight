//! Being scanned, stopped and searched. You can pay, talk, hide the goods or run.
//!
//! Chances are in thousandths. The caller supplies each roll, 0 to 999, so results can be replayed.

use serde::{Deserialize, Serialize};

/// What a patrol's scanner has to work with.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct Load {
    /// Banned or stolen goods aboard, kg.
    pub kg: i64,
    /// Of those, how much sits behind hidden panels.
    pub hidden_kg: i64,
    /// Engine heat, 0 cold to 1000 flat out. Heat draws the eye.
    pub heat: i64,
    /// Lampstone or lampglass among it. It gives off stored light that a scanner can feel through
    /// a panel, so hiding it helps half as much.
    pub glows: bool,
    /// Quality of false papers, 0 to 1000.
    pub papers: i64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Answer {
    /// Pay the fine now and lose the goods.
    Pay,
    /// Show papers and keep calm.
    Talk,
    /// Say nothing and hope the torch misses it.
    Hide,
    Run,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Outcome {
    /// Sent on your way.
    Waved,
    /// Fined on the spot. The goods are taken; nothing goes on record.
    Fined,
    /// Goods taken and `Crime::Smuggling` goes on record.
    Caught,
    /// A chase starts and `Crime::FleeingAStop` goes on record. The flying decides the rest.
    Chase,
}

/// Chance that a scan shows something wrong. `strength` is the scanner, 0 to 1000.
pub fn scan_chance(load: &Load, strength: i64) -> i64 {
    let open = (load.kg - load.hidden_kg).max(0);
    let hidden = load.kg.min(load.hidden_kg).max(0);
    if load.kg <= 0 {
        return 0;
    }
    // A single open crate is nearly certain to show; panels cut that to a seventh.
    let seen = (300 + open).min(900) * i64::from(open > 0);
    let guess = (40 + hidden / 20).min(250) * i64::from(hidden > 0);
    let guess = if load.glows && hidden > 0 { guess.max(300 + hidden.min(300)) } else { guess };
    let heat = 700 + load.heat.clamp(0, 1000) * 6 / 10;
    (seen.max(guess) * heat / 1000 * (500 + strength.clamp(0, 1000)) / 1000).clamp(10, 980)
}

/// Chance that a torch search of the hold finds it. `care` rises with the area's level, 0 to 1000.
pub fn search_chance(load: &Load, care: i64) -> i64 {
    if load.kg <= 0 {
        return 0;
    }
    if load.kg > load.hidden_kg {
        return 1000;
    }
    (100 + load.kg / 10 + care.clamp(0, 1000) * 3 / 10).min(900)
}

pub fn answer(a: Answer, load: &Load, care: i64, roll: i64) -> Outcome {
    match a {
        Answer::Run => Outcome::Chase,
        _ if load.kg <= 0 => Outcome::Waved,
        Answer::Pay => Outcome::Fined,
        Answer::Talk => {
            // Good papers may end it there. If they fail, the search follows on the same roll.
            let believed = load.papers.clamp(0, 1000) * (1000 - care.clamp(0, 1000) / 2) / 1250;
            if roll < believed { Outcome::Waved } else { Outcome::Caught }
        }
        Answer::Hide if roll < search_chance(load, care) => Outcome::Caught,
        Answer::Hide => Outcome::Waved,
    }
}
