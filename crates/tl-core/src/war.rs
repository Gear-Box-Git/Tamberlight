//! Wars that two companies agree to, as they cross the network. What is said to somebody always puts
//! their own side first, and so does what they ask for.

use crate::{social::{CompanyTag, Who, Whom}, EntityId, ItemId};
use serde::{Deserialize, Serialize};

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum WarAsk {
    /// Answered with `WarNews::Board`, and for those who may offer a war with `WarNews::Companies`: the ones
    /// they could challenge whose name or tag has this in it, or any for an empty one.
    List { find: String },
    Offer { against: u64, terms: WarTerms },
    /// Sends an offer back with other terms.
    Change { war: u64, terms: WarTerms },
    /// Says no to an offer, or takes back your own.
    Refuse { war: u64 },
    /// Signs exactly these terms, which are what the signer read.
    Sign { war: u64, terms: WarTerms },
    /// Gives up. The other side wins and gets all that was staked.
    GiveUp { war: u64 },
    /// Asks somebody who is in neither company to fight for yours.
    AskAlly { war: u64, whom: Whom },
    /// Says yes to that.
    Join { war: u64, company: u64 },
    /// As an ally: goes home, or says no.
    Leave { war: u64 },
    /// Gives a ship of yours that is in store to your company, which can then put it up as a stake.
    GiveShip(ItemId),
    /// Takes a ship out of the company, into your own store.
    TakeShip(ItemId),
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum WarGoal {
    /// Most minutes alone at this place by the end.
    HoldPlace { site: String },
    /// Most kilograms of cargo in the ships of the other side that were destroyed.
    SinkCargo,
    /// First to keep this place without a break for so many hours.
    TakeStation { site: String, hours: u32 },
}

#[derive(Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct WarStake {
    pub credits: i64,
    pub ships: Vec<ItemId>,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct WarTerms {
    pub goal: WarGoal,
    pub hours: u32,
    /// How many outsiders each side may hire.
    pub allies: u16,
    pub yours: WarStake,
    pub theirs: WarStake,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum WarNews {
    /// Every war you have a part in, and what you need to offer one. Sent on joining to those who have a part
    /// in one, when asked for, and after each change.
    Board(Box<WarBoard>),
    Companies(Vec<CompanyTag>),
    /// Something has just happened in a war of yours with `them`.
    Told { war: u64, them: String, what: WarTold },
    /// The people and ships in sight that a war lets you fire on now.
    Foes(Vec<EntityId>),
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum WarTold {
    /// The first four are for those who may answer.
    Offered,
    /// They sent it back with other terms.
    Changed,
    Refused,
    /// Signed by both.
    Signed { starts_in: u32 },
    StartsIn { seconds: u32 },
    Begun,
    EndsIn { seconds: u32 },
    /// An outsider fights for one of the sides now.
    Joined { who: String, yours: bool },
    /// You have joined the game while it goes on.
    Runs,
    Won,
    Lost,
    Draw,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct WarBoard {
    pub wars: Vec<WarCard>,
    /// Places that can be fought over.
    pub sites: Vec<WarSite>,
    pub limits: WarLimits,
    /// You may speak for your company.
    pub may: bool,
    /// You are its head, and can put up what it owns.
    pub stakes: bool,
    /// You may take ships out of it.
    pub may_take: bool,
    /// The company's ships.
    pub hold: Vec<WarShip>,
    /// Ships of yours that you could give it.
    pub own: Vec<WarShip>,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct WarSite {
    pub key: String,
    pub name: String,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct WarShip {
    pub ship: ItemId,
    pub model: String,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct WarLimits {
    /// Between signing and the first shot that is allowed.
    pub notice_minutes: u32,
    pub shortest_hours: u32,
    pub longest_hours: u32,
    pub most_allies: u16,
    /// Whoever leaves can still be fired on for this long.
    pub quitter_hours: u32,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct WarCard {
    pub id: u64,
    /// Your side, or the one that asks for your help.
    pub you: CompanyTag,
    pub them: CompanyTag,
    pub part: WarPart,
    /// You may answer, give up and ask allies for your side.
    pub speaks: bool,
    /// You may also risk or lose what your side puts up.
    pub may_risk: bool,
    pub terms: WarTerms,
    /// What the ships in the terms are.
    pub ships: Vec<WarShip>,
    pub phase: WarPhase,
    /// Yours and theirs: minutes or kilograms.
    pub score: [u64; 2],
    pub holder: Option<WarHolder>,
    /// Yours and theirs: hired outsiders, and everyone who left and can still be fired on.
    pub others: [Vec<WarPerson>; 2],
    /// Whom your side has asked and who has not answered.
    pub asked: Vec<WarPerson>,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum WarPart {
    Member,
    Ally,
    /// Your help is asked for.
    Asked,
    /// You left, and can be fired on for this many more seconds.
    Left { seconds: u32 },
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum WarPhase {
    /// `yours` if it is your side that has to answer.
    Offered { yours: bool, lapses_in: u32 },
    /// Signed, but nobody may fire yet.
    Notice { starts_in: u32, ends_in: u32 },
    On { ends_in: u32 },
}

/// Who has the place that is fought over, and for how many seconds without a break.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct WarHolder {
    pub yours: bool,
    pub seconds: u32,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct WarPerson {
    pub who: Who,
    pub name: String,
    /// Seconds that someone who left can still be fired on.
    pub left: Option<u32>,
}
