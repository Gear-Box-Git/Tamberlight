//! Workshops and bases as they cross the network. All of it is behind the server's `--preview craft` and
//! `--preview bases`: with those off, every ask is refused as `Invalid` and no news is ever sent.
//!
//! Goods, designs, processes and modules are keys into `data/`, so the words stay with the client.
//! Kilograms, credits, whole minutes, quality from 0 to 1000, and health in thousandths.

use crate::{EntityId, ItemId};
use serde::{Deserialize, Serialize};

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
pub enum GuestRole {
    /// Walks in and out.
    Visitor,
    /// Refines, and brings goods.
    Helper,
    /// Takes goods, and makes things from them.
    Keeper,
    /// Builds.
    Builder,
}

/// Everything but `Mine`, `PayRent`, `Claim` and `Course` is about the workshop or base where you stand.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum MakeAsk {
    /// The bench here. Answered with [`MakeNews::Bench`].
    Bench,
    /// Empties crates of yours that stand near, or are in your hands or your ship, into the store here.
    Bring { items: Vec<ItemId> },
    /// Fills one crate from the store here. `crate_of` is the kind of crate. It goes into your ship standing
    /// here, or else by the freight lift of a port, or into your hands at a base.
    Pack { crate_of: String, aboard: bool },
    Make { design: String },
    Refine { process: String, batches: u32 },
    Collect { order: u64 },
    Stop { order: u64 },
    BuyPlan { design: String },
    TakeApart { item: ItemId },
    /// At a port: everything left over from a base of yours that is gone.
    Reclaim,

    /// Where your bases are, from anywhere. Answered with [`MakeNews::Bases`].
    Mine,
    /// The base here. Answered with [`MakeNews::Base`].
    Base,
    /// How the ground lies under every plot. Answered with [`MakeNews::Ground`].
    Ground,
    /// Whether you could claim the ground you stand on. Answered with [`MakeNews::Survey`].
    /// `company`: for your company instead of for yourself.
    Survey { heading: f32, company: bool },
    /// Claims it, with you in the middle.
    Claim { name: String, heading: f32, company: bool },
    Extend { x: i32, z: i32 },
    /// From anywhere, for anyone's base.
    PayRent { base: u64, days: u32 },
    Rename { name: String },
    /// From the pilot's seat: the next burn to that moon ends over the base, and "Land for me" goes there.
    Course { base: u64 },
    /// Gives someone standing near a role here.
    Admit { who: EntityId, role: GuestRole },
    /// `guest` is from [`GuestCard::id`].
    Dismiss { guest: u64 },
    Place { module: String, x: i32, z: i32, turn: u8 },
    Upgrade { id: u32 },
    CancelBuild { id: u32 },
    TakeDown { id: u32 },
    Switch { id: u32, on: bool },
    /// Puts a crate or a thing on the racks. It is then the owner's.
    Rack { item: ItemId },
    Unrack { item: ItemId },
    /// Gives the base up. What was in it waits at any port.
    Abandon,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum MakeNews {
    /// Workshops are switched on here, and perhaps bases. `things`: guns, suits and ship parts can be made too,
    /// not only materials. Sent on joining.
    Open { bases: bool, things: bool },
    Bench(BenchView),
    /// An order of yours is ready at this bench.
    Ready { bench: String, what: String },
    Bases(Vec<BaseCard>),
    Base(Box<BaseView>),
    /// Heights in centimetres from the floor down to the ground, row by row along x.
    Ground { base: u64, plots: Vec<(i32, i32, Vec<i16>)> },
    Survey(SurveyView),
    /// Something happened at a base you belong to.
    Happened { base: u64, name: String, what: Happening },
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Heap {
    pub good: String,
    pub kg: i64,
    pub quality: i64,
    /// The crates it can go into.
    pub crates: Vec<CrateSize>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct CrateSize {
    /// Key into `data/goods`, for `MakeAsk::Pack`.
    pub kind: String,
    pub kg: i64,
    pub by_hand: bool,
}

/// A crate of yours that could be emptied here.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct NearCrate {
    pub item: ItemId,
    pub good: String,
    pub kg: i64,
    pub quality: i64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Thing {
    pub item: ItemId,
    /// A design, or the kind of crate.
    pub what: String,
    pub quality: i64,
    /// Who made it, if anyone did.
    pub maker: Option<String>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct OrderView {
    pub id: u64,
    /// A design, or a process.
    pub what: String,
    /// How many kilograms it gives, for a process.
    pub kg: i64,
    pub quality: i64,
    /// Until it starts, and until it is done.
    pub waits: i64,
    pub left: i64,
    pub minutes: i64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct BenchView {
    /// Names the bench for good. A port's is `works.<port>`.
    pub bench: String,
    /// 1 to 3, or 0 while it has no power.
    pub level: u8,
    pub goods: Vec<Heap>,
    /// Kilograms that still fit in.
    pub room: i64,
    pub crates: Vec<NearCrate>,
    pub orders: Vec<OrderView>,
    /// How much of each plan you know, 1 to 100.
    pub known: Vec<(String, u32)>,
    /// How far each maker trusts you, 0 to 5.
    pub trust: Vec<(String, u8)>,
    /// What you own and have made or put away.
    pub things: Vec<Thing>,
    /// Something of yours waits at the port, from a base that is gone.
    pub unclaimed: bool,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct BaseCard {
    pub id: u64,
    pub name: String,
    pub body: u16,
    pub lat: f64,
    pub lon: f64,
    /// The name of the company it belongs to, if it is one's.
    pub company: Option<String>,
    pub rent_minutes: i64,
    pub last: Option<(i64, Happening)>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct ModuleView {
    pub id: u32,
    pub kind: String,
    pub x: i32,
    pub z: i32,
    pub turn: u8,
    /// 0 until it is first built.
    pub level: u8,
    pub on: bool,
    pub running: bool,
    pub health: u16,
}

/// A module as anyone passing by sees it.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct ModuleLook {
    pub id: u32,
    pub kind: String,
    pub x: i32,
    pub z: i32,
    pub turn: u8,
    pub level: u8,
    pub running: bool,
    /// Tenths.
    pub health: u8,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct BuildView {
    pub module: u32,
    pub level: u8,
    pub left: i64,
    pub minutes: i64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct GuestCard {
    pub id: u64,
    pub name: String,
    pub role: GuestRole,
}

/// What you may do at a base.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct Leave {
    pub work: bool,
    pub take: bool,
    pub build: bool,
    pub own: bool,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct BaseView {
    pub card: BaseCard,
    pub may: Leave,
    pub plots: Vec<(i32, i32)>,
    pub modules: Vec<ModuleView>,
    pub queue: Vec<BuildView>,
    /// Watts made, used and wanted, and watt hours held and at most.
    pub power: [i64; 5],
    /// False where a wind tower would do nothing.
    pub air: bool,
    pub goods: Vec<Heap>,
    pub room: i64,
    /// Waiting outside for the drones, or for room.
    pub yard: Vec<Heap>,
    pub yard_room: i64,
    pub racks: u32,
    pub things: Vec<Thing>,
    pub crates: Vec<NearCrate>,
    pub guests: Vec<GuestCard>,
    /// Kilograms of ore still in the ground here.
    pub ore_left: i64,
    /// Newest first, with how many minutes ago.
    pub log: Vec<(i64, Happening)>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct SurveyView {
    pub fit: bool,
    pub why_not: Option<NoClaim>,
    pub fee: i64,
    /// Hundredths of a full flow and of a full rate, and the quality of the ore.
    pub water: i64,
    pub ore: i64,
    pub quality: i64,
    /// Chance of raiders in a day, in thousandths.
    pub danger: i64,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum NoClaim {
    TooMany,
    BadGround,
    TooSteep,
    TooNear,
    /// For a company: your rank does not allow it.
    Rank,
    /// For a company: its bases stand in the first copy of the world, and this is another.
    Elsewhere,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Happening {
    Built { module: String, level: u8 },
    Broken { module: String },
    NoPower,
    NoFuel,
    NoWater,
    StoreFull,
    OreGone,
    NoPlate,
    RaidersHeld,
    Raided { taken: Vec<(String, i64)> },
    RentDue { days: i64 },
    /// A landing pad filled up a ship, with this many kilograms of Ondra fuel from the store.
    Refuelled { kg: i64 },
    /// The rent ran out long ago and the plot was cleared.
    Cleared,
}
