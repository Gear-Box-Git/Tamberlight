//! Messages about fighting on foot, injuries and the law. All of them travel inside
//! `Action::Fight` and `GameEvent::Fight`, and a server without `--fighting` refuses them.
//!
//! Guns, parts, armour and thrown things go by their names in `data/gear`.

use crate::{person::Limb, EntityId, Pose};
use glam::DVec3;
use serde::{Deserialize, Serialize};

/// How a player holds what is in their hands, sent with every input.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub enum GunHold {
    #[default]
    Lowered,
    Ready,
    Aiming,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub enum RoundKind {
    #[default]
    Standard,
    HardTip,
    Hot,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum FightAction {
    /// Take a gun in hand, by its place in `FightEvent::Kit`, or put it away.
    Draw { gun: Option<u8> },
    Reload { round: RoundKind },
    NextMode,
    /// Free a jammed gun.
    Clear,
    /// A swing of the blade. From behind someone who has not noticed it takes them down: dead, or
    /// out cold but alive.
    Strike { alive: bool },
    Throw { kind: String, dir: DVec3 },
    /// Press the wound that bleeds most, or stop. For someone who is down.
    Press { on: bool },
    /// A light that everyone near can see and that shows on friends' maps. For someone who is down.
    Flare,
    /// Stop waiting for help.
    LetGo,
    /// Dress wounds, then help up. The person themselves, or someone within reach.
    Treat { who: EntityId },
    /// Seal a torn suit by hand.
    PatchSuit { who: EntityId },
    /// Take what lies with a body.
    Search { who: EntityId },
    /// Lie down in a bed: it mends, and it is where they wake after dying.
    Rest { target: EntityId, point: String },
    /// Ask what a locker or counter holds. Answered with `FightEvent::Shelf`.
    Browse { target: EntityId, point: String },
    Buy { target: EntityId, point: String, id: String, count: u32 },
    /// Wear or put away a stored piece, or carry or store a gun, by its place in `Shelf::stored`.
    Take { stored: u16 },
    Store { gun: u8 },
    FitPart { gun: u8, part: String },
    /// Bring in someone who is wanted and helpless or has given up.
    Arrest { who: EntityId },
    GiveUp,
    PayFines,
    Forgive { crime: u64 },
    JoinMarshals,
    Shift { on: bool },
    /// Stop someone as a marshal. The server looks for the cause itself.
    Stop { who: EntityId },
    /// In the Hale mine: dig, weigh, mend, cook, or try the way out, at a point there.
    Labour { target: EntityId, point: String },
    Favour { to: EntityId, seconds: u32 },
}

/// How someone looks to everyone near.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub enum Fettle {
    #[default]
    Up,
    Down,
    /// Down, with a hand on the wound.
    Pressing,
    /// Out cold or dead: nobody can tell from a distance.
    Still,
    GivenUp,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct GunCard {
    pub id: String,
    pub name: String,
    pub parts: Vec<String>,
    pub loaded: u32,
    pub capacity: u32,
    /// Rounds that fit it, on the belt, in the pack and loose.
    pub spare: u32,
    pub mode: u8,
    pub modes: u8,
    /// 0 to 1.
    pub condition: f32,
    pub dirt: f32,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct PieceCard {
    /// Such as `ostrell_medium_chest`: maker, weight and place.
    pub id: String,
    pub name: String,
    /// What is left of each side, 0 to 1.
    pub sides: [f32; 4],
}

/// Everything on the player's own person.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct KitCard {
    pub guns: Vec<GunCard>,
    pub in_hand: Option<u8>,
    pub worn: Vec<PieceCard>,
    pub blade: Option<String>,
    pub thrown: Vec<(String, u32)>,
    pub dressings: u32,
    pub weight_kg: f32,
    pub limit_kg: f32,
}

/// The gun in hand at this moment, for the crosshair and the counter.
#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct Hands {
    pub raised: f32,
    pub aimed: f32,
    /// Degrees either side that the sights wander.
    pub sway: f32,
    /// Half angle of the shot cone, degrees.
    pub cone: f32,
    pub heat: f32,
    pub loaded: u32,
    pub spare: u32,
    pub jammed: bool,
    pub reloading: bool,
    /// Breath spent, 0 to 1.
    pub winded: f32,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct ShelfRow {
    pub id: String,
    pub name: String,
    /// `gun`, `part`, `armour`, `ammo`, `thrown`, `blade` or `care`.
    pub kind: String,
    pub price: i64,
    pub line: String,
}

/// One small thing a gun did, by its name in `tl-gear`'s `GunEvent`.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub enum GunMoment {
    /// `from` and `dir` are in the shooter's own frame. Pellets and spread follow from `seed`.
    Shot { seed: u64, round: RoundKind, kick: f32, cone: f32, from: DVec3, dir: DVec3 },
    Empty,
    TooHot,
    LeverMoving(u8),
    Rough,
    Jammed,
    Cleared,
    ReloadStarted { from_pack: bool },
    MagazineOut,
    MagazineIn,
    Opened,
    RoundIn,
    Closed,
    ReloadDone,
    NothingToLoad,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Work {
    Dressing,
    HelpingUp,
    PatchingSuit,
    Digging,
    Mending,
    Cooking,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Threat {
    Calm,
    Watch,
    Crackdown,
    Lockdown,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct CrimeCard {
    pub id: u64,
    /// As in `tl-law`, such as `Murder`.
    pub crime: String,
}

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct RecordCard {
    pub wanted: bool,
    pub crimes: Vec<CrimeCard>,
    pub fines: i64,
    pub bounty: i64,
    /// Seconds in the Hale mine if caught now.
    pub sentence: i64,
    /// `None` without a badge.
    pub rank: Option<String>,
    pub on_shift: bool,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum FightEvent {
    // About the player themselves.
    Kit(KitCard),
    Hands(Hands),
    /// Injuries beyond `PersonOwn::limbs`. `left` is how long someone down still has, in seconds.
    Hurt { bleeding: [bool; 6], blood: f32, blur: f32, left: Option<f32> },
    /// Something that takes time has started, or `None` when it stops or is done.
    Doing { work: Option<Work>, seconds: f32 },
    /// Waking in a bed after this many seconds.
    Died { by: Option<EntityId>, wakes_in: f32 },
    Woke { place: String },
    /// What a locker or counter sells, and what is stored there.
    Shelf { rows: Vec<ShelfRow>, stored: Vec<String> },
    Record(RecordCard),
    /// A shot that did no lasting harm hit someone it should not have.
    Warning,
    /// A marshal has stopped the player.
    Stopped { by: EntityId },
    /// This crime against the player can be forgiven.
    Wronged { by: String, crime: u64 },
    /// The law where the player is now. `None` where there is none.
    Area { name: String, threat: Option<Threat>, tax_bp: i64 },
    /// Seconds left in the Hale mine and grams dug by each block. `None` on walking free.
    Prison { left: Option<i64>, block: u8, dug: Vec<i64> },
    // About someone in sight.
    Holding { who: EntityId, gun: Option<(String, Vec<String>)>, hold: GunHold },
    Wearing { who: EntityId, pieces: Vec<String> },
    Fettle { who: EntityId, how: Fettle },
    Gun { who: EntityId, what: GunMoment },
    /// A shot or blow landed. `plate`: armour took most of it.
    Struck { who: EntityId, limb: Limb, plate: bool },
    Swung { who: EntityId },
    /// Wanted for a serious crime, or no longer.
    Wanted { who: EntityId, wanted: bool },
    /// Something thrown, flare included. It flies by the rules in `tl-gear`.
    Thrown { id: u64, kind: String, at: Pose, vel: DVec3 },
    /// It went off, or came to rest.
    Went { id: u64, kind: String, at: Pose },
}
