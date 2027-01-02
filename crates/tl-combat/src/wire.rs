use serde::{de::DeserializeOwned, Deserialize, Serialize};
use tl_core::{EntityId, Pose};
use tl_systems::{dock::Quote, guns::FireEvent, missiles::Decoy, spec::Gun, Damage, Event, Order, Refit, Status, Systems};

/// What somebody aboard may ask for. The server checks every one against their seat and room.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub enum Ask {
    /// Power, shields, doors, venting, hand repairs. Seats go by the ordinary requests.
    Order(Order),
    /// Do the most pressing job in the room they are standing in.
    FixHere,
    /// Marks a ship for the sights and the missile seekers. The pilot's and gunners' to choose.
    Target(Option<EntityId>),
    /// Needs a full lock.
    Missile,
    Decoy(Decoy),
    /// Pay for full repair and restocking at a port.
    Repair,
    /// Pay to be brought home when she cannot get there herself.
    Tow,
    /// Fires a loaded tube at the marked ship. Needs a full lock of its own.
    Torpedo,
    /// Hold on to the raider this ship has marked, once she is beaten. The pilot's to ask.
    Clamp,
    /// Let go of her again.
    LetGo,
    /// Buys, sells or fits a part or gun at a port. The owner's to ask.
    Refit(Refit),
    /// From here on for people who float outside: spread the net in their arms where they are.
    LayNet,
    /// Cut the net whose hub they are at. It takes a while, and they have to stay.
    CutNet,
}

/// What people are told. Never says anything about a ship they have not been shown.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum Tell {
    Contact(Contact),
    /// One burst. Everybody draws the same rounds from it.
    Fired(FireEvent),
    /// `at` in the struck ship's axes.
    Hit { ship: EntityId, at: [f32; 3], kind: Damage, on: Struck, damage: f32 },
    Happened { ship: EntityId, what: Event },
    /// Sent when it has changed enough to see, at most once a second.
    Look { ship: EntityId, look: Look },
    /// A raider on the open radio.
    Says { ship: EntityId, text: String },
    /// A raider turned and ran.
    Runs { ship: EntityId },
    /// A raider got clean away. `share` is what each ship that hurt her is paid for seeing her off.
    Away { name: String, share: i64 },
    Decoy { ship: EntityId, kind: Decoy },
    /// Where each manned turret points, ship axes, in the order of the ship's hardpoints. Zero for
    /// other guns.
    Aims { ship: EntityId, aims: Vec<[f32; 3]> },
    /// A missile burst where it was, or ran out.
    MissileGone { id: EntityId, burst: bool },
    /// A beaten raider that players have clamped on to. `held` is the ship that has her now, and
    /// `taken` is set once somebody of theirs has her controls. `locked` while her crew keep them out.
    Prize { ship: EntityId, held: Option<EntityId>, taken: bool, locked: bool },
    /// The harbour has bought a prize. `share` is what each of the crew gets.
    Sold { name: String, share: i64 },
    /// To whoever stands at a repair desk: what it would cost to mend their ship, or nothing if none of theirs is near.
    Workshop(Option<Docked>),
    /// To the crew only, five times a second.
    Report(Box<Report>),
    /// A pirate net somebody can see, `mine` if they spread it. `cut` is how far somebody has cut it, 0 to 1.
    Net { id: EntityId, at: Pose, mine: bool, cut: f32 },
    NetGone { id: EntityId },
    /// To her crew, and to whoever spread it: a net has stopped this ship.
    Netted { ship: EntityId, net: EntityId },
    /// To her crew: the course she has plotted goes round a net.
    RoundNet { ship: EntityId },
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Struck {
    Shield,
    Armour,
    Hull,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Side {
    Player,
    Raider,
    /// A freighter with a computer-run crew, minding her own business.
    Trader,
    /// Was a raider, and has boarders alongside or aboard.
    Prize,
    /// The police. Whoever they fire on is told that they are raiders, for that is how they fight.
    Patrol,
    /// A player's ship with an outlaw aboard. Anyone may fire on her, and clamp on to take them in.
    Wanted,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Contact {
    pub ship: EntityId,
    pub name: String,
    pub model: String,
    pub side: Side,
    pub status: Status,
    /// A raider who has had enough and is making off.
    pub running: bool,
    pub look: Look,
    /// The gun on each mount, if they are not all her model's own. Otherwise empty.
    pub guns: Vec<Option<Gun>>,
}

/// What the damage on a ship looks like from outside. The same marks for everybody.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct Look {
    /// Hull left, in hundredths.
    pub hull: u8,
    pub marks: Vec<Mark>,
    /// Armour plates that are gone, a bit for each in the order of her layout.
    pub bare: u64,
    /// Work for somebody outside: a bit for each of `tl_systems::HullJob::ALL`.
    pub mend: u8,
}

/// A scorched place on the outside.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Mark {
    /// Ship axes, as a part of half her size, in 127ths.
    pub at: [i8; 3],
    /// Across, in tenths of a metre.
    pub size: u8,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Report {
    pub ship: EntityId,
    pub systems: Systems,
    pub target: Option<EntityId>,
    /// 0 to 1, where 1 is locked.
    pub lock: f32,
    /// The same for the torpedo tubes.
    pub tube_lock: f32,
    pub incoming: Vec<Incoming>,
    /// Too near a port to fire.
    pub held: bool,
    /// At a port, where she can be mended.
    pub docked: Option<Docked>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Incoming {
    pub id: EntityId,
    pub model: String,
    /// Metres.
    pub far: f32,
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Docked {
    /// To put everything right and fill every rack.
    pub quote: Quote,
    /// Seconds of work left, once paid for.
    pub left: Option<f32>,
}

/// Who should hear something.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum To {
    /// Everybody inside this ship.
    Crew(EntityId),
    /// Everybody who has been shown this ship.
    Seers(EntityId),
}

pub fn encode<T: Serialize>(value: &T) -> Vec<u8> {
    postcard::to_stdvec(value).expect("plain data always encodes")
}

/// Several of them one after another, as [`encode`] made each. Nothing at all if any is rubbish.
pub fn decode_all<T: DeserializeOwned>(mut bytes: &[u8]) -> Option<Vec<T>> {
    let mut all = Vec::new();
    while !bytes.is_empty() {
        let (one, rest) = postcard::take_from_bytes(bytes).ok().filter(|(_, rest)| rest.len() < bytes.len())?;
        all.push(one);
        bytes = rest;
    }
    Some(all)
}

/// Refuses leftovers, so every message has one valid form. Never panics, whatever the bytes.
pub fn decode<T: DeserializeOwned>(bytes: &[u8]) -> Option<T> {
    postcard::take_from_bytes(bytes).ok().filter(|(_, rest)| rest.is_empty()).map(|(v, _)| v)
}
