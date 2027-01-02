//! Messages about fighting on foot, injuries and the law. All of them travel inside
//! `Action::Fight` and `GameEvent::Fight`, and a server without `--fighting` refuses them.
//!
//! Guns, parts, armour and thrown things go by their names in `data/gear`.

use crate::{person::Limb, EntityId, ItemId, Pose};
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
    /// Something hot to eat, where there is a kitchen: a point of a building, or in a ship its stove or, in one
    /// without, the room people live in.
    Eat { target: EntityId, point: String },
    /// Take what lies with a body.
    Search { who: EntityId },
    /// Lie down in a bed: it mends, and it is where they wake after dying.
    Rest { target: EntityId, point: String },
    /// Ask what a locker or counter holds. Answered with `FightEvent::Shelf`.
    Browse { target: EntityId, point: String },
    Buy { target: EntityId, point: String, id: String, count: u32 },
    /// Wear or put away a stored piece, or carry or store a gun, by its place in `Shelf::stored`.
    Take { stored: u16 },
    /// The same for something a player made, which is not in that order but known by its item.
    TakeMade { item: ItemId },
    Store { gun: u8 },
    FitPart { gun: u8, part: String },
    /// Take off a worn piece by its place, such as `chest`, with whatever hangs from it. Stored.
    TakeOff { slot: String },
    RemovePart { gun: u8, part: String },
    /// Put a gun together at a counter with exactly these parts. What the player owns is used first,
    /// the counter sells the rest, and it is all paid for at once. What comes off is stored. Refused
    /// when it would cost more than `at_most`, the price the player was shown.
    Build { target: EntityId, point: String, from: BuildFrom, parts: Vec<String>, at_most: i64 },
    /// Paint what is worn. Each piece uses the colours it has a place for.
    Paint { paint: Paint },
    /// Save the party's paint scheme, or the company's, or with `None` drop it. Its number is not used.
    CrewScheme { company: bool, paint: Option<Paint> },
    /// Wear the crew's paint over one's own, which is the way of it, or not.
    WearScheme { on: bool },
    /// Bring in someone who is wanted and helpless or has given up.
    Arrest { who: EntityId },
    GiveUp,
    PayFines,
    Forgive { crime: u64 },
    JoinMarshals,
    Shift { on: bool },
    /// On shift and at a port: one of the patrol ships in `RecordCard::ships`, for as long as the shift lasts.
    Borrow { model: String },
    /// Stop someone as a marshal. The server looks for the cause itself.
    Stop { who: EntityId },
    /// What to do about being stopped.
    Answer { how: StopAnswer },
    /// In the Hale mine: dig, weigh, mend, cook, or try the way out, at a point there.
    Labour { target: EntityId, point: String },
    Favour { to: EntityId, seconds: u32 },
    /// Go to the firing range from a counter that sells guns, a locker, or the range's own door, or
    /// change guns while there. `gun`: a lent one of this kind, or else copies of those they carry.
    Range { target: EntityId, point: String, gun: Option<Lent> },
    /// Back to where they came from.
    LeaveRange,
    /// Ask what is in reach besides what is carried. Answered with `FightEvent::Near`.
    Rummage,
    /// Move something between what is worn, the belt, the backpack, a locker and the ground.
    /// `count` is for things that come in numbers. `onto` is the gun to trade a gun for, or to fit a part to.
    Move { what: Held, from: Nook, to: Nook, count: u32, onto: Option<u8> },
    /// Fill as many magazines as possible from those that are part empty.
    Repack,
}

/// A gun to try at the range. It costs nothing and never leaves it.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Lent {
    pub id: String,
    pub parts: Vec<String>,
    /// As in `KitCard`, which scripts cannot read as an unsigned number.
    pub seed: i64,
    /// As in `MadeCard::quality`; 500 is what shops sell.
    pub quality: i64,
}

/// What someone does who has been stopped. Walking away is the same as `Run`.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum StopAnswer {
    /// Pay the fine now and lose the goods.
    Pay,
    /// Show papers and keep calm.
    Talk,
    /// Say nothing and hope that the search finds nothing.
    Hide,
    Run,
}

/// Why the law looks at someone.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum StopWhy {
    /// Wanted for a serious crime.
    Wanted,
    /// Has a sentence to serve or was reported a moment ago.
    Report,
    /// The scanner shows goods that are not theirs to have.
    Goods,
    Checkpoint,
}

/// How a stop ended.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum StopEnd {
    Waved,
    /// Paid on the spot, goods gone, nothing on record.
    Fined,
    /// Goods gone, and smuggling on record.
    Caught,
    Ran,
    /// Whoever stopped them has gone.
    Off,
}

/// Where something is kept.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Nook {
    /// On the body, or slung from it: armour, guns and the blade.
    Worn,
    /// Magazines on the chest, quick to reach.
    Belt,
    Bag,
    /// The one locker that opens wherever there is a shelf.
    Locker,
    /// What someone left behind, by its entity.
    Pile(EntityId),
    /// Put down here. Joins what the player already put down within reach.
    Ground,
}

/// One thing in a [`Nook`]. Places in a list come with a name, so that a list which has changed
/// since cannot give the wrong one.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Held {
    /// A gun that is carried to hand, by its place in `KitCard::guns`.
    Gun { at: u8, id: String },
    /// A worn piece, such as `chest`, with whatever hangs from it.
    Piece { slot: String },
    Blade,
    /// A part fitted to a gun that is carried to hand.
    Fitted { gun: u8, part: String },
    /// By its place in `BagCard::gear`.
    Gear { at: u16, id: String },
    /// Something that a player made, wherever it is but on the body.
    Made { item: ItemId },
    /// By its place in `KitCard::belt` or `BagCard::magazines`, and what is in it.
    Magazine { at: u16, count: u32 },
    Loose { ammo: String, round: RoundKind },
    Thrown { id: String },
    Dressings,
    Supplies,
}

/// The gun that [`FightAction::Build`] begins with.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum BuildFrom {
    /// Carried, by its place in `KitCard::guns`.
    Carried(u8),
    /// By its place in `FightEvent::Shelf::stored`. Not for those a player made, which are taken out first.
    Stored(u16),
    /// A new one from the counter.
    New(String),
}

/// What injuries left on a face, each from 0 to 100: through the brow, across the cheek, on the lip. They are
/// kept apart from the scars somebody chose in the creator, so that a clinic can take only these away.
pub type Scars = [u8; 3];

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

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub struct Paint {
    /// Main, second and trim, as red, green and blue. `None` leaves the maker's own colour.
    pub colours: [Option<[u8; 3]>; 3],
    /// Painted on the chest, shoulders and pack. Up to `Paint::HIGHEST`.
    pub number: Option<u16>,
    /// How worn the paint looks, 0 new to `MOST_WEAR`. Only looks: nothing is damaged.
    #[serde(default)]
    pub wear: u8,
}

/// Crew paint as it stands for one player.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct CrewCard {
    /// The colours and wear of their party, or else their company, if one is saved.
    pub scheme: Option<Paint>,
    /// It is the company's.
    pub company: bool,
    /// They wear it over their own.
    pub on: bool,
    pub party_has: bool,
    pub company_has: bool,
    /// May save the party's.
    pub leads: bool,
    /// May save the company's.
    pub may: bool,
}

impl Paint {
    pub const HIGHEST: u16 = 999;
    pub const MOST_WEAR: u8 = 100;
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
    /// Some makers' guns each differ a little, by this number.
    pub seed: i64,
    pub made: Option<MadeCard>,
}

/// What is known of a gun or a piece that a player made. `None` in its place means one from a shop.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct MadeCard {
    pub item: ItemId,
    /// 500 is as good as from a shop, 1000 the best there is.
    pub quality: i64,
    pub by: String,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct PieceCard {
    /// Such as `ostrell_medium_chest`: maker, weight and place.
    pub id: String,
    pub name: String,
    /// What is left of each side, 0 to 1.
    pub sides: [f32; 4],
    pub made: Option<MadeCard>,
}

/// Everything on the player's own person.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct KitCard {
    pub guns: Vec<GunCard>,
    pub in_hand: Option<u8>,
    pub worn: Vec<PieceCard>,
    pub paint: Paint,
    pub blade: Option<String>,
    pub thrown: Vec<(String, u32)>,
    pub dressings: u32,
    /// Medical supplies, for a ship's sick bay.
    pub supplies: u32,
    pub weight_kg: f32,
    pub limit_kg: f32,
    /// Magazines on the chest, and how many it has places for.
    pub belt: Vec<MagazineCard>,
    pub loops: u32,
    /// The backpack, and pockets. `thrown`, `dressings` and `supplies` above are in it too, and are not said again.
    pub bag: BagCard,
    /// Litres taken, and litres there are.
    pub litres: f32,
    pub room: f32,
    pub crew: Option<CrewCard>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct MagazineCard {
    /// A gun it fits, by its name in `data/gear`.
    pub gun: String,
    pub ammo: String,
    pub round: RoundKind,
    pub count: u32,
    pub capacity: u32,
}

/// What is in a backpack, a locker or something left on the ground.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct BagCard {
    pub gear: Vec<StoredCard>,
    pub magazines: Vec<MagazineCard>,
    /// Loose rounds: of what size, what kind, and how many.
    pub loose: Vec<(String, RoundKind, u32)>,
    pub thrown: Vec<(String, u32)>,
    pub dressings: u32,
    pub supplies: u32,
}

/// Something in reach that holds things. `who` is `None` for the player's own locker.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct PileCard {
    pub who: Option<EntityId>,
    pub name: String,
    pub inside: BagCard,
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
    /// The gun lies on something, which steadies it.
    pub rested: bool,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct ShelfRow {
    pub id: String,
    pub name: String,
    /// `gun`, `part`, `armour`, `ammo`, `thrown`, `blade` or `care`.
    pub kind: String,
    pub price: i64,
    pub line: String,
    /// `None` where it never runs out.
    pub left: Option<u32>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct StoredCard {
    pub id: String,
    /// What is left of each side of an armour piece, 0 to 1.
    pub sides: Option<[f32; 4]>,
    /// The parts on a gun.
    pub parts: Vec<String>,
    /// As for `GunCard::seed`.
    pub seed: i64,
    /// Of a gun, 0 to 1, and the rounds in it.
    pub condition: f32,
    pub loaded: u32,
    pub made: Option<MadeCard>,
}

/// One small thing a gun did, by its name in `tl-gear`'s `GunEvent`.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub enum GunMoment {
    Empty,
    TooHot,
    LeverMoving(u8),
    Rough,
    Jammed,
    Cleared,
    ReloadStarted { from_pack: bool, empty: bool },
    MagazineOut,
    MagazineIn,
    Opened,
    RoundIn,
    Closed,
    Worked,
    ReloadDone,
    NothingToLoad,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub enum Shout {
    /// They have seen someone to fight.
    Found,
    Hurt,
    Loading,
    /// Making for cover further back.
    Back,
    /// Going round, or forward.
    Forward,
    GiveUp,
    /// A warder has seen an inmate where none may be, has heard something, or has lost them again.
    Halt,
    Who,
    Lost,
}

/// One shot of a [`Burst`].
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Fired {
    /// Ticks since the first shot of its burst.
    pub after: u8,
    dir: [i16; 3],
}

impl Fired {
    pub fn new(after: u8, dir: DVec3) -> Self {
        Self { after, dir: (dir.normalize_or(DVec3::NEG_Z) * f64::from(i16::MAX)).round().as_i16vec3().to_array() }
    }
    /// Where it went, in the shooter's own frame: within 3 cm at a kilometre of what was asked.
    /// The server judges hits by this too, so that what is drawn is what hits.
    pub fn dir(&self) -> DVec3 {
        DVec3::from(self.dir.map(f64::from)).normalize_or(DVec3::NEG_Z)
    }
}

/// Shots told of together, while someone keeps firing.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Burst {
    pub round: RoundKind,
    pub kick: f32,
    /// Degrees by which pellets stray.
    pub cone: f32,
    pub seed: u64,
    /// The shooter's eye at the first of them, in their own frame.
    pub from: DVec3,
    pub shots: Vec<Fired>,
}

impl Burst {
    /// The pellets and spread of the shot in this place follow from this.
    pub fn seed(&self, place: usize) -> u64 {
        self.seed.wrapping_add((place as u64).wrapping_mul(0x9e37_79b9_7f4a_7c15))
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Work {
    Dressing,
    HelpingUp,
    PatchingSuit,
    Eating,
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
    /// Where it was reported, and the fine for it.
    pub area: String,
    pub fine: i64,
}

/// Someone on the wanted list who is in the world now.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct WantedRow {
    pub name: String,
    pub bounty: i64,
    /// Their latest crime, where it was reported and how long ago.
    pub crime: String,
    pub area: String,
    pub minutes: u32,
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
    /// The patrol ships a marshal of this rank can borrow.
    pub ships: Vec<String>,
}

/// Warmth, dose, food and breath. Shares go from 0 to 100, in steps, so that this is sent only now and then.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct NeedsCard {
    /// Whether any of it matters in this world. `cell` always does.
    pub on: bool,
    /// Degrees C as it feels here. `None` in vacuum.
    pub felt: Option<i16>,
    /// What the suit stands.
    pub coldest: i16,
    pub hottest: i16,
    /// -100 frozen through, 0 right, 100 overheated.
    pub core: i8,
    pub dose: i8,
    /// It is rising here.
    pub dosing: bool,
    pub food: i8,
    pub water: i8,
    /// Minutes that the last hot meal still does good.
    pub fed: u8,
    pub breath: i8,
    /// How near blacking out in a hard turn.
    pub grey: i8,
    /// Charge of a powered suit.
    pub cell: Option<i8>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum FightEvent {
    // About the player themselves.
    Kit(Box<KitCard>),
    Hands(Hands),
    /// Injuries beyond `PersonOwn::limbs`. `left` is how long someone down still has, in seconds.
    Needs(NeedsCard),
    Hurt { bleeding: [bool; 6], blood: f32, blur: f32, can_run: bool, left: Option<f32> },
    /// Something that takes time has started, or `None` when it stops or is done.
    Doing { work: Option<Work>, seconds: f32 },
    /// Waking in a bed after this many seconds.
    Died { by: Option<EntityId>, wakes_in: f32 },
    Woke { place: String },
    /// Lying down in a bed: how many can still wake there, and how many it holds. None for a bed
    /// that never runs out.
    Bed { place: String, left: Option<(u32, u32)> },
    /// What a locker or counter sells, and what is stored there.
    Shelf { rows: Vec<ShelfRow>, stored: Vec<StoredCard> },
    Record(RecordCard),
    /// A patrol ship stands ready for this marshal on that pad.
    Lent { model: String, pad: u16 },
    /// Another inmate gave the player this many seconds of the time they had worked off.
    Favour { by: EntityId, seconds: u32 },
    /// A shot that did no lasting harm hit someone it should not have.
    Warning,
    /// A guard or marshal has stopped the player, who has this long to answer. `fine` is what paying
    /// on the spot costs.
    Stopped { by: EntityId, why: StopWhy, seconds: f32, fine: i64 },
    StopOver { how: StopEnd },
    /// For a marshal on shift: why this person near them may be stopped, or `None` once they may not.
    Suspect { who: EntityId, why: Option<StopWhy> },
    /// For marshals on shift: a crime was reported here a moment ago.
    Call { id: u64, crime: String, by: String, area: String, at: Pose, seconds: f32 },
    /// The marshal got to where a call came from.
    Answered { id: u64 },
    /// Someone who is down or lost lit a flare, which `by` names. For those about and their party.
    Flare { id: u64, by: String, at: Pose, seconds: f32 },
    /// For everyone with a badge: this area is in Lockdown, and shifts there pay double.
    CalledUp { area: String },
    WantedList(Vec<WantedRow>),
    /// Time served, and brought to this place.
    Freed { place: String },
    /// This crime against the player can be forgiven.
    Wronged { by: String, crime: u64 },
    /// The law where the player is now. `None` where there is none.
    Area { name: String, threat: Option<Threat>, tax_bp: i64 },
    /// Seconds left in the Hale mine, grams dug by each block, and grams the player carries. `left` is
    /// `None` on walking free.
    Prison { left: Option<i64>, block: u8, dug: Vec<i64>, ore: i64 },
    /// How sure a warder is, 0 to 1, that the player is where no inmate may be. `after`: they are running after them.
    Watched { by: EntityId, how: f32, after: bool },
    /// A warder has brought the player back to their cell, for this many seconds more.
    Caught { more: i64 },
    /// Air moves at this point of the mine. Told every few seconds to whoever is near.
    Draught { point: String },
    /// What the player pulled at will not move.
    Fast,
    /// Which lamps burn in the old workings, by the number of their mark. It changes with every new inmate.
    Lamps { lit: Vec<u8> },
    /// The lane of the firing range that is theirs, counted from 0. `None` on leaving.
    Range { lane: Option<u8> },
    // About someone in sight.
    Holding { who: EntityId, gun: Option<(String, Vec<String>)>, hold: GunHold },
    /// Each piece with how worn it is, in tenths.
    Wearing { who: EntityId, pieces: Vec<(String, u8)>, paint: Paint, scars: Scars },
    /// Guns they carry and do not hold, with their parts.
    Slung { who: EntityId, guns: Vec<(String, Vec<String>)> },
    /// What hangs in the loops of their chest plate, one name for each loop filled, in order: `mag:` and a
    /// gun it fits, a thrown thing, or `dressing`.
    Chest { who: EntityId, loops: Vec<String> },
    Fettle { who: EntityId, how: Fettle },
    Gun { who: EntityId, what: GunMoment },
    /// The shooter hears of each shot at once, and everyone else of a few at a time.
    Shots { who: EntityId, burst: Burst },
    /// A shot or blow landed. `plate`: armour took most of it.
    Struck { who: EntityId, limb: Limb, plate: bool },
    /// The player's own shot or blow landed on someone. Several at once are told of as one. `fell`:
    /// that put them down.
    Hit { who: EntityId, limb: Limb, plate: bool, fell: bool },
    /// The player was hit from there, and how hard, 0 to 1.
    Stung { from: Pose, hard: f32 },
    /// One of the computer's people calls out to the others.
    Shout { who: EntityId, what: Shout },
    Swung { who: EntityId },
    /// Wanted for a serious crime, or no longer.
    Wanted { who: EntityId, wanted: bool },
    /// Something thrown, flare included. It flies by the rules in `tl-gear`.
    Thrown { id: u64, kind: String, at: Pose, vel: DVec3 },
    /// It went off, or came to rest.
    Went { id: u64, kind: String, at: Pose },
    /// What is in reach, nearest first. Sent when asked for and after every move.
    Near { piles: Vec<PileCard> },
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_shot_keeps_its_direction_when_sent() {
        for i in 0..500 {
            let (a, b) = (f64::from(i) * 0.37, f64::from(i) * 0.11);
            let dir = DVec3::new(a.sin() * b.cos(), b.sin(), a.cos() * b.cos());
            let off = Fired::new(0, dir).dir() - dir;
            assert!(off.length() * 1000.0 < 0.035, "{} m at a kilometre", off.length() * 1000.0);
        }
    }
}
