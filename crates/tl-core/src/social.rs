//! Friends, parties and companies, as they cross the network.

use crate::{calls::ShipAt, war::{WarAsk, WarNews}, EntityId, ItemId, Pose};
use serde::{Deserialize, Serialize};

/// A player, in the way other players are told of them. Not their account, which stays on the server.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub struct Who(pub u64);

/// Someone picked out by a player.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum Whom {
    /// Someone in a list.
    Known(Who),
    /// Someone in sight.
    Near(EntityId),
    /// Someone who has played here, by their full name.
    Named(String),
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum SocialAsk {
    /// Answered with `SocialNews::Company`, once a second at most.
    ShowCompany,
    /// Asks to be friends, or says yes to someone who asked.
    Befriend(Whom),
    /// Ends a friendship, says no to someone who asked, or takes back your own question.
    Unfriend(Who),
    Block { who: Whom, yes: bool },
    /// Whether people in your party may fly your ships.
    Lend(bool),

    Invite(Whom),
    AnswerParty { party: u64, yes: bool },
    LeaveParty,
    Kick(Who),
    Lead(Who),
    /// Everyone's part of the pay beside the others', from the next job on.
    Split(Vec<(Who, u16)>),
    Mark(Option<Marked>),
    /// Asks the leader of another party to follow yours.
    Link(Whom),
    AnswerLink(bool),
    /// As leader: brings everyone in the party and those linked with it into one copy of the world, where
    /// they can come. Answered with `SocialNews::Called`.
    Reunite,
    /// Your own party goes its own way, or sends away one that follows it.
    Unlink(Option<u64>),

    Found { name: String, tag: String },
    Recruit(Whom),
    AnswerCompany { company: u64, yes: bool },
    LeaveCompany,
    Dismiss(Who),
    SetRank { who: Who, rank: u8 },
    /// Changes a rank, or with `None` adds one above the lowest.
    EditRank { rank: Option<u8>, to: RankCard },
    PayIn(i64),
    PayOut { to: Who, amount: i64 },
    Disband,
    /// The paint scheme that the company's ships can wear, or none.
    SetPaint(Option<String>),
    /// Which of the company's bases is its station, by [`CompanyBase::id`], or none.
    SetStation(Option<u64>),

    /// As a new player: whether you would like someone to show you round.
    AskMentor(bool),
    /// Whether you would like to show new players round.
    Teach(bool),
    /// Ends the lesson you give or take.
    EndLesson,
    /// What you thought of someone who taught you, 1 to 5. Only ever shown as part of an average.
    Rate { who: Who, stars: u8 },
    /// Puts on a look you earned for teaching, instead of any other of its kind, or takes it off. The kind is
    /// the first word of its key: `patch`, `paint` or `jacket`.
    WearLook { look: String, on: bool },
    /// Wars between companies.
    War(WarAsk),
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum SocialNews {
    /// Everything about you and the people you know. Sent on joining, only by servers that have this
    /// switched on, and again after every change.
    Circle(Box<Circle>),
    /// Where the others in your party and those linked with it are. Every second while it changes.
    Crew(Vec<Whereabouts>),
    Company(Option<Box<CompanyCard>>),
    /// The company's card is out of date. Ask again if it is on screen. Sent once for each card.
    CompanyChanged,
    /// Someone asks you something. The question itself is in `Circle`.
    Asked { by: String, what: Asking },
    Lesson(LessonNews),
    Loan(LoanNews),
    /// Somebody of the party in another copy of the world says something.
    CrewSaid { by: String, text: String },
    /// The same for somebody of the company.
    FirmSaid { by: String, text: String },
    /// To the leader who called everyone together: who cannot come yet, by name, and why.
    Called { waiting: Vec<(String, WhyNot)> },
    /// The looks that someone in sight has on, or you yourself. Not sent for people who have none on until
    /// they put on their first. Looks change nothing but how somebody looks.
    Wears { who: EntityId, looks: Vec<String> },
    War(WarNews),
}

/// About a ship that somebody other than its owner flies.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum LoanNews {
    /// To who flies it: it is not lent to them now. If they have not landed by then it is towed in, and they pay.
    Over { owner: String, minutes: u32 },
    /// It was towed in. To its owner, and to who flew it.
    Towed { owner: String, yours: bool },
}

/// Why someone cannot come to the others in another copy of the world.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum WhyNot {
    /// Flying, a guest in someone's ship, carrying something, or with a trade or work here to finish.
    Busy,
    Fighting,
    /// The law has something to settle with them.
    Wanted,
    Full,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum LessonNews {
    /// `with` is the other one of the two.
    Began { with: String, teaching: bool, minutes: u32 },
    /// They sit together, but have work to finish that one of them is paid for by the other.
    NotYet { with: String, teaching: bool },
    /// It has been long enough to count.
    Counts { with: String, teaching: bool },
    Over { with: String, teaching: bool, counted: bool },
    /// The mentor has earned something to show: a key such as `patch_first_lesson`.
    Earned { look: String },
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Asking {
    Friend,
    Party,
    Link,
    Company,
    War,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Circle {
    pub you: Who,
    pub friends: Vec<Contact>,
    /// Who would like to be your friend.
    pub asking: Vec<Contact>,
    /// Lately in a party with you, and not a friend.
    pub played_with: Vec<Contact>,
    pub blocked: Vec<Contact>,
    pub lends: bool,
    /// Yours first, then those linked with it. Empty when you are on your own.
    pub parties: Vec<PartyCard>,
    pub invites: Vec<Invite>,
    /// Another party's leader asks yours to follow them.
    pub link: Option<Invite>,
    pub company: Option<CompanyTag>,
    pub offers: Vec<Invite>,
    /// What starting a company costs. It goes into the bank.
    pub founding_fee: i64,
    pub lessons: Lessons,
}

/// Mentors: players who know the game show new ones round, and earn looks for it.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct Lessons {
    /// You wait for a mentor.
    pub asking: bool,
    /// You offer to teach, and whether you may: you know the game well enough. Until then you may ask.
    pub teaches: bool,
    pub may_teach: bool,
    /// Students were not happy, so no new ones for some days.
    pub paused: bool,
    pub now: Option<LessonCard>,
    /// People online who wait for a mentor. Only for those who teach.
    pub waiting: Vec<Contact>,
    /// Those who taught you long enough to be rated, and what you gave them.
    pub mentors: Vec<Taught>,
    /// Your students, those of them who stayed for a month, and your average once enough have rated.
    pub students: u32,
    pub stayed: u32,
    pub stars: Option<f32>,
    pub looks: Vec<String>,
    /// Which of them you have on.
    pub wears: Vec<String>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct LessonCard {
    pub with: Contact,
    pub teaching: bool,
    /// It has been long enough to count.
    pub counts: bool,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Taught {
    pub who: Who,
    pub name: String,
    pub stars: Option<u8>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Contact {
    pub who: Who,
    pub name: String,
    /// Only ever true for a friend.
    pub online: bool,
    /// Their body in the world, for a friend who is online.
    pub body: Option<EntityId>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Invite {
    /// The party or company.
    pub id: u64,
    /// Who asks, to be able to block them.
    pub by: Who,
    /// The leader's name, or the company's.
    pub name: String,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct PartyCard {
    pub id: u64,
    pub leader: Who,
    /// Follows the first of the linked parties.
    pub follows: bool,
    pub members: Vec<Mate>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Mate {
    pub who: Who,
    pub name: String,
    /// Their body in the world, while they are online.
    pub body: Option<EntityId>,
    /// Their part of the pay beside the others'.
    pub share: u16,
    /// The party may fly their ships.
    pub lends: bool,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Marked {
    pub at: Pose,
    pub label: String,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Whereabouts {
    pub who: Who,
    /// Never inside a ship: then it is the ship's own place.
    pub at: Option<Pose>,
    pub doing: Doing,
    pub mark: Option<Marked>,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub enum Doing {
    #[default]
    Offline,
    OnFoot,
    Aboard,
    Flying,
    /// In another copy of the world. The party's leader can bring everyone together.
    Elsewhere,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct CompanyTag {
    pub id: u64,
    pub name: String,
    pub tag: String,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct CompanyCard {
    pub company: CompanyTag,
    pub bank: i64,
    /// Highest first. The first is the head's.
    pub ranks: Vec<RankCard>,
    pub members: Vec<Colleague>,
    /// Its ships, also those at stake in a war.
    pub ships: Vec<HangarShip>,
    /// Its bases, the station first.
    pub bases: Vec<CompanyBase>,
    pub paint: Option<String>,
    /// You are in the copy of the world where its ships and bases are. In another they can only be looked at.
    pub here: bool,
}

/// A ship that a company owns.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct HangarShip {
    pub ship: ItemId,
    pub model: String,
    /// `None` while it is at stake in a war, and nowhere in the world.
    pub at: Option<ShipAt>,
    /// 0 to 1.
    pub hull: f32,
    pub fuel: f32,
    /// Somebody uses it now, and who, if you may know.
    pub used: bool,
    pub user: Option<String>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct CompanyBase {
    pub id: u64,
    pub name: String,
    /// The moon it stands on.
    pub body: u16,
    /// The company calls this one its station.
    pub station: bool,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Colleague {
    pub who: Who,
    pub name: String,
    pub rank: u8,
    pub online: bool,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct RankCard {
    pub name: String,
    pub may: Vec<Right>,
    /// The most credits one person of this rank can take from the bank in a day.
    pub daily: i64,
}

/// What a rank in a company allows.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
pub enum Right {
    Invite,
    Dismiss,
    /// Move people between ranks below their own, and change those ranks.
    Ranks,
    /// Take money from the bank, up to the rank's daily limit.
    Spend,
    /// Fly the company's ships, and work in its bases.
    Use,
    /// Take ships and goods out of the company for good, also goods out of its bases.
    Remove,
    Paint,
    /// Claim bases for the company, build there, and give them up. Say which is its station.
    Station,
    /// Offer, sign and give up wars.
    War,
}

impl Right {
    pub const ALL: [Right; 9] = [Right::Invite, Right::Dismiss, Right::Ranks, Right::Spend, Right::Use, Right::Remove, Right::Paint, Right::Station, Right::War];
}
