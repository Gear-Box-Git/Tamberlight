//! What crosses the network. The client only asks; the server decides.

use crate::rover::DriveInput;
use crate::{animal::AnimalNews, calls::{ShipAsk, ShipNews}, deal::{DealAsk, DealNews}, fight::{FightAction, FightEvent, GunHold}, make::{MakeAsk, MakeNews, ModuleLook}, person::{PersonOwn, PersonVisible, ToolHead}, ship::{PilotInput, ShipOwn, ShipVisible}, social::{SocialAsk, SocialNews}, story::{LocalNews, StoryAsk, StoryNews}, test::TestAsk, tool::ToolNews, EntityId, ItemId, Pose, Tick, Velocity};
use crate::event::EventNews;
use glam::DVec3;
use serde::{Deserialize, Serialize};
use crate::{clothes::{ClothesAction, ClothesRow, Outfit}, look::Look};

/// Bump on any change to this file. Client and server must match.
pub const PROTOCOL: u32 = 57;

/// Sent every tick, unreliably, with the last few repeated to cover loss.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct InputFrame {
    pub tick: Tick,
    pub control: Control,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum Control {
    Foot(FootInput),
    Pilot(PilotInput),
    Drive(DriveInput),
    None,
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct FootInput {
    /// Local axes, length at most 1: +X right, +Y up (swim, zero-g), -Z forward.
    pub move_dir: DVec3,
    /// View angles in radians, unbounded. With weight, yaw turns the body about the local up;
    /// when floating, each tick's change in yaw and pitch turns the whole body.
    pub yaw: f64,
    pub pitch: f64,
    /// Floating only, -1..=1: positive rolls left, about +Z.
    pub roll: f64,
    /// Floating only: come to rest beside the nearest ship or station when not pushing. Off, the
    /// person keeps drifting. On unless the player switches it off.
    pub dampeners: bool,
    /// Floating only: hold on to whatever is within arm's reach, and be carried with it.
    pub hold: bool,
    /// Floating only: let the suit's jets fly back to the door of the nearest ship.
    pub home: bool,
    pub run: bool,
    pub crouch: bool,
    pub jump: bool,
    /// Head turned to the front of the hand tool, or `None` with the tool put away.
    pub tool: Option<ToolHead>,
    /// Trigger held, of the tool or of a gun in hand.
    pub trigger: bool,
    pub gun: GunHold,
    /// Holding their breath to aim.
    pub breath: bool,
    /// The slate on the forearm is up, for others to see.
    pub reading: bool,
    /// Server time of the picture the player is looking at, so that shots are judged by what they saw.
    pub seen: Tick,
}

impl Default for FootInput {
    fn default() -> Self {
        Self {
            move_dir: DVec3::ZERO,
            yaw: 0.0,
            pitch: 0.0,
            roll: 0.0,
            dampeners: true,
            hold: false,
            home: false,
            run: false,
            crouch: false,
            jump: false,
            tool: None,
            trigger: false,
            gun: GunHold::default(),
            breath: false,
            reading: false,
            seen: Tick(0),
        }
    }
}

/// One-off requests. Reliable and ordered; each gets a `Reply` with the same `seq`.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Request {
    pub seq: u32,
    pub action: Action,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum Action {
    /// Doors, lifts, seats, ladders, switches, terminals. `point` is the name in the model.
    Interact { target: EntityId, point: String },
    LeaveSeat,
    /// Helmet on or off by hand. It cannot come off where the air is bad.
    Helmet { on: bool },
    PickUp { item: EntityId },
    /// Put down or strap the held crate.
    Place { pose: Pose, strap: bool },
    /// Answered with `GameEvent::Jobs`.
    ListJobs,
    AcceptJob { offer: u64 },
    AbandonJob { job: u64 },
    HailTower { station: u16 },
    /// Plot a long burn to a body or station listed in `data/world`. `None` clears it.
    PlotBurn { to: Option<u16> },
    /// Plot a crossing with the Wick drive instead, for ships that carry one. `None` clears it.
    PlotWick { to: Option<u16> },
    /// Turn the damper of the ship you fly on or off. It works on a ship that is warming its Wick, ahead
    /// of the nose and within reach.
    Damp { on: bool },
    Say { channel: Channel, text: String },
    Fight(FightAction),
    /// Trade and contracts.
    Deal(DealAsk),
    /// Stuck on foot: back to the nearest place to stand, after a wait. Answered with [`GameEvent::Back`].
    BringBack,
    /// Where your ships are, and having one brought to you. Answered with [`GameEvent::Ships`].
    Ships(ShipAsk),
    /// Only for test worlds, where someone looks for faults.
    Test(TestAsk),
    /// Ship combat and crew work: a `tl_combat::Ask`. Refused when the server has combat off.
    Combat(Vec<u8>),
    /// How this player looks from now on. Answered with [`GameEvent::Look`].
    Look(Look),
    /// Everyday clothes: buying and wearing them.
    Clothes(ClothesAction),
    /// Workshops and bases.
    Make(MakeAsk),
    /// Friends, parties and companies.
    Social(SocialAsk),
    Story(StoryAsk),
    /// Stop one of the residents near you for a word, by their number in [`LocalNews::Here`].
    Greet(u32),
    /// A new player's choice of first job, by its key in `data/jobs/starts.ron`. It brings their first ship.
    Begin { start: String },
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Channel {
    Nearby,
    Party,
    Radio(u16),
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum ToClient {
    /// Always first. `you` is the body this player controls; its `Spawn` follows.
    Welcome {
        you: EntityId,
        tick: Tick,
        /// Unfinished features that are on here, by the names given to `--preview`. Both sides
        /// must agree on what changes how things move, such as the outposts' walls.
        previews: Vec<String>,
    },
    Reply { seq: u32, result: Result<(), Refusal> },
    Spawn { id: EntityId, item: Option<ItemId>, kind: EntityKind, pose: Pose },
    Despawn { id: EntityId },
    Event(GameEvent),
    /// Everything new about combat this tick, at most one a tick: read it with `tl_combat::decode_all`.
    Combat(Vec<u8>),
}

/// What anyone looking at a seam can see of it.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct SeamState {
    /// 0 is cold. At 1 it bursts.
    pub heat: f32,
    /// Key of the good inside, once somebody has tested it.
    pub tested: Option<String>,
    /// How far the drill has got, 0 to 1.
    pub drilled: f32,
    /// Hot enough to crack, and not too hot.
    pub ready: bool,
    /// Worked out. It grows back later.
    pub gone: bool,
    /// Seconds until then, when this was sent.
    pub back_s: u16,
    /// Crates left in it, once it is tested. 0 before.
    pub left: u8,
    /// It has been far too hot, so it no longer breaks clean.
    pub scorched: bool,
    /// A clean break has left one more crate in it already. It gives no second.
    pub held: bool,
    /// How many people are working on it now.
    pub hands: u8,
}

/// How a seam gave way.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Broke {
    /// Hot all through, so the rock round it held, and there is one more crate in it than there was.
    Clean,
    Plain,
    /// Ruined, and nothing came of it.
    Shattered,
}

/// Why the server said no. The interface turns these into words.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Refusal {
    TooFar,
    Busy,
    NotAllowed,
    NotEnoughMoney,
    NoSpace,
    Gone,
    Invalid,
    /// The price is no longer within the limit you gave.
    PriceMoved,
    /// Nobody in the lift has a ship in a hangar here. It has to be called at a desk first.
    NoHangar,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum EntityKind {
    /// `player` is false for townspeople, guards and others the server plays.
    /// `look` is what a player made in the character creator, if they have been there yet.
    /// `outfit` is their everyday clothes, if they have ever chosen any.
    Person { name: String, player: bool, look: Option<Look>, outfit: Option<Outfit> },
    /// Key into `data/ships`.
    Ship { model: String },
    /// Key into `data/goods`.
    Crate { good: String },
    /// What someone who died was carrying.
    Pack { name: String },
    /// Something thrown that stayed where it landed, a key into `data/gear/thrown.ron`. The pose is
    /// the middle of its underside. Foam is a solid box of this size, metres; a light has none.
    Stuck { kind: String, size: [f32; 3] },
    /// Built places with doors, lifts and desks. A file name in `client/assets/places`.
    /// Its `Spawn` is followed by a `PointChanged` for every point that is not shut.
    Place { name: String },
    /// In flight. A name in `data/systems/guns.ron`.
    Missile { model: String },
    /// The glow a ship leaves where its Wick drive took it away. Seconds it lasts, and has left.
    Ember { life: f32, left: f32 },
    /// A player's base, with its doors told as for a place. Its pose is the middle of the first plot, at
    /// floor height.
    Base { name: String, modules: Vec<ModuleLook> },
    /// Key into `data/animals`. Its `Spawn` is followed by what it is doing, and its velocity says
    /// how it walks and turns.
    Animal { kind: String },
    /// Key into `data/vehicles`. Its seats are used like those of a ship, but people in them are measured
    /// from whatever the rover is. Its `Spawn` is followed by [`GameEvent::Rover`].
    Rover { model: String },
}

/// Unreliable. Only ever holds things this player is allowed to know about.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct Snapshot {
    pub tick: Tick,
    /// Last input the server has used, for client prediction.
    pub acked_input: Tick,
    pub entities: Vec<EntityState>,
    /// Instruments of the ship this player is seated in.
    pub own_ship: Option<ShipOwn>,
    /// This player's own health and air.
    pub own_person: Option<PersonOwn>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct EntityState {
    pub id: EntityId,
    pub pose: Pose,
    pub vel: Velocity,
    pub ship: Option<ShipVisible>,
    pub person: Option<PersonVisible>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct JobCard {
    /// The offer to accept, or the job once accepted. Fits in 63 bits.
    pub id: u64,
    /// File name in `data/jobs/board`, which holds the words, route, penalties and steps.
    pub key: String,
    pub stage: u8,
    /// How many of what this stage asks for are done, if it counts.
    pub done: u32,
    pub pay: i64,
    /// Seconds until it pays less, as this is sent. Below 0 once it is late. `None` for an offer.
    pub late_in: Option<i64>,
    /// Seconds until it is over and unpaid.
    pub ends_in: Option<i64>,
    /// Still to be handed over. Empty for an offer.
    pub crates: Vec<ItemId>,
    /// What the crew has found out so far, and how much of the pay is lost.
    pub notes: Vec<String>,
    /// Who hired them as a bodyguard, while that person is in the world.
    pub guard: Option<EntityId>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum GameEvent {
    /// Sent once, when a door or lift starts to move. `open` is where it is heading, 0 or 1.
    /// The client moves it there over the point's `seconds` from the places file.
    PointChanged { target: EntityId, point: String, open: f32 },
    Seated { who: EntityId, ship: EntityId, seat: String },
    LeftSeat { who: EntityId, ship: EntityId, seat: String },
    Said { who: EntityId, channel: Channel, text: String },
    Tower { station: u16, line: TowerLine },
    /// Everything on the jobs screen. Sent on joining, on `ListJobs` and when a job closes.
    Jobs { offers: Vec<JobCard>, active: Vec<JobCard>, balance: i64 },
    /// Play a guide line: an id in `data/dialogue`.
    Guide { line: String },
    JobChanged { job: u64, stage: u8, done: bool },
    /// It is over without being done. Sent before the jobs screen that no longer has it.
    JobLost { job: u64, why: JobLoss },
    /// So many of what this stage asks for are done, such as gates or kilograms.
    JobCount { job: u64, stage: u8, done: u32 },
    /// Where the ships of a job are, about once a second while they matter.
    JobSpot { job: u64, name: String, pose: Pose },
    Paid { amount: i64, balance: i64 },
    CrateDamaged { id: EntityId, condition: f32 },
    /// Sent when a crate is strapped down or let go, and after the spawn of each one that is strapped.
    CrateStrapped { id: EntityId, strapped: bool, on: Option<EntityId> },
    Fight(FightEvent),
    Deal(DealNews),
    /// Sent to everyone who sees the ship, and again to those who see it arrive.
    Wick { ship: EntityId, news: WickNews },
    /// A ship's damper has taken hold of another, or let go.
    Damper { by: EntityId, on: Option<EntityId> },
    /// To whoever works a damper, twice a second: what it has hold of, how far off she is and how much
    /// of her grip is left, 0..=1. `None` while it finds nothing.
    Damping { on: Option<EntityId>, far: f32, grip: f32 },
    /// This player came close enough to an ember to read which body or station it leads to.
    EmberRead { ember: EntityId, to: u16 },
    Make(MakeNews),
    /// A base looks different now. Doors that are still there stay as they were.
    BaseChanged { id: EntityId, modules: Vec<ModuleLook> },
    /// Someone in sight, or this player themselves, has changed how they look.
    Look { who: EntityId, look: Look },
    /// Someone in sight, or this player themselves, has changed their everyday clothes.
    Clothes { who: EntityId, outfit: Outfit },
    /// To the owner only: every piece of clothing they own, and what the counter they are at sells. Nothing is
    /// for sale in the one sent on joining.
    Wardrobe { owned: Vec<String>, rows: Vec<ClothesRow> },
    /// A seam of ore in the wall of a built place: `point` is its name there.
    Seam { target: EntityId, point: String, state: SeamState },
    /// The moment it cracks. Comes just before the `Seam` that says what is left.
    SeamBroke { target: EntityId, point: String, how: Broke },
    Social(SocialNews),
    Story(StoryNews),
    Local(LocalNews),
    Back(BackNews),
    Ships(ShipNews),
    /// Shortages, strikes and the like, which everyone has a part in.
    World(EventNews),
    /// To the wearer only.
    Suit(SuitNews),
    /// Someone came or went. For everyone on a small server, the one who came too.
    Here { about: EntityId, name: String, change: Coming, players: Vec<Present> },
    /// Where your nearest own ship stands, however far, for the marker back to it. Every two seconds while you
    /// are on foot.
    OwnShip { ship: EntityId, model: String, pose: Pose },
    Animal(AnimalNews),
    /// Which lamps of a rover are on, as in `DriveInput`, and percent of its battery left.
    Rover { id: EntityId, lamps: u8, charge: u8, cargo: u32 },
    /// What a new player can begin as, by key. Empty once they have chosen.
    Begin { starts: Vec<String> },
    Tool(ToolNews),
    /// How things are at the places on the map. Looked at every ten seconds, and sent when it has changed.
    Map(Vec<PlaceNow>),
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct PlaceNow {
    /// A moon, a station or Vantry.
    pub body: u16,
    /// At least so many players are there: in fives, and 0 for fewer. Always 0 where there is no law, so that
    /// nobody is hunted by the map.
    pub people: u16,
    /// `None` while the law is switched off.
    pub law: Option<Watched>,
}

/// How closely the law watches a place.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Watched {
    Never,
    At(crate::fight::Threat),
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum JobLoss {
    GivenUp,
    TimeUp,
    /// What it was about was lost, such as a ship to guard.
    Failed,
    CargoLost,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum SuitNews {
    /// A quarter of the suit's air is left.
    AirLow,
    /// None is left. Seconds until the wearer blacks out are few.
    AirGone,
    /// They blacked out or were left behind, and someone brought them in.
    BroughtBack,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Coming {
    Joined,
    /// On a new connection before the old one was missed. Only they are told.
    Again,
    Left,
    /// Their connection dropped. They may be back.
    Lost,
}

/// Someone who is playing now.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Present {
    pub name: String,
    /// Where a ship of theirs stands at Corrin Ring, counted from 0. Their flat is beside it.
    pub hangar: Option<u16>,
}

/// About being brought back, for whoever asked.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum BackNews {
    /// Stay still this long.
    Wait { seconds: u32 },
    /// They moved, were hurt or got into trouble.
    Stopped,
    /// `fee` is 0 for the short way.
    Done { fee: i64 },
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum WickNews {
    /// Went out while warming.
    Snuffed,
    /// The same, because of somebody's damper.
    Damped,
    /// Left here, or came out here.
    Crossed,
    /// The same, but a damper pulled it short, so it came out somewhere on the way.
    Short,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum TowerLine {
    Cleared { pad: u16 },
    Queue { place: u16 },
    TooFast,
    Landed,
}
