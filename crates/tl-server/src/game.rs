use crate::{
    animals::{Animals, Scanner, KIND_NOTES},
    cases::Cases,
    twists::Twists,
    fight::{care::air_at, Fight, Here, Say},
    circle::{self, Circles},
    deals::{Deals, Town},
    make::{Land, Making},
    marks::{Flown, Marks, Visitor},
    mining::{Mining, Worker},
    fleet::{self, Fleet},
    preview::Preview,
    save::{key, SavedPerson, SavedShip, KEY_TICK, KIND_PERSON, KIND_SHIP, KIND_WORLD},
    hear::Gunfire,
    sight::{self, Kind, Sight},
    stations::Station,
    residents::Residents,
    tales::{self, Tales},
    traffic::Traffic,
    old_power::{self, OldPower, KIND_OLD_POWER},
    wicks::{Wicks, KIND_WICK},
    work::{Hold, Work},
};
/// Ship combat, on in every game. It needs the private parts of `Game`, so it lives in here.
#[path = "combat.rs"]
mod combat;
/// Parts and guns bought and fitted. It changes money and ships together, so it lives in here too.
#[path = "refit.rs"]
mod refit;
/// Ships that jobs bring along. Next to combat, for the same reason.
#[path = "dampers.rs"]
mod dampers;
#[path = "shell.rs"]
mod shell;
#[path = "hired.rs"]
mod hired;
/// Bodyguards hired by the minute.
#[path = "wards.rs"]
pub(crate) mod wards;
/// Goods that the law takes from people.
#[path = "goods.rs"]
mod goods;
/// Ground vehicles.
#[path = "rovers.rs"]
mod rovers;
/// Ships for sale, and the ones their owners put away.
#[path = "begin.rs"]
mod begin;
#[path = "yard.rs"]
mod yard;

use glam::{DQuat, DVec3};
use rayon::prelude::*;
use std::{
    collections::{BTreeMap, HashMap, HashSet},
    fmt::Display,
};
use tl_core::{
    clothes::ClothesAction,
    deal::{DealAsk, DealNews, GearCard},
    look::Look,
    make::MakeAsk,
    msg::{Action, Channel, Coming, Control, EntityKind, EntityState, GameEvent, JobLoss, PlaceNow, Present, Refusal, Snapshot, SuitNews, ToClient, TowerLine, WickNews},
    person::{Outside, PersonVisible, Stance, ToolHead},
    ship::{FlightMode, PilotInput, ShipVisible},
    social::{Doing, SocialAsk, SocialNews},
    story::StoryAsk,
    AccountId, EntityId, FrameId, ItemId, Pose, Tick, TxId, Velocity, TICK_DT, TICK_HZ,
};
use tl_flight::{burn::PlotError, state::Load, wick, ShipSpec, ShipState};
use tl_foot::{FootInput, FootState, Ladder};
use tl_jobs::{Closed, Content, Ctx, Fact, ItemKind, JobError, Jobs, Landing, Notice};
use tl_net::voice::RANGE;
use tl_ledger::{Batch, Ledger, Outcome, RecordChange, Storage};
use tl_sim::{
    air::Air,
    bring_in,
    cabin::{cabin, cabin_file, ship_spec, Cabin, CabinDoors},
    clear_burn, coasting,
    place::{Block, Nearest},
    balls, bend_past, give_pad, is_round, keep_apart, make_room, mated, pad_frame, part_burns, plot_course, in_storm, ports, Other, pressure_at, scene, seat_pose, ship_in_way, step_person, step_ship, Aboard, AllDoors, Around, Built, Mated, Own, Port, Suit, Whereabouts,
};
use tl_world::{body, data::Kind as BodyKind, Environment, World};

/// Leaving for another server and arriving. It needs the private parts of `Game`.
#[path = "patrols.rs"]
mod patrols;
#[path = "rounds.rs"]
mod rounds;
#[path = "patrol_loans.rs"]
mod patrol_loans;
#[path = "boarding.rs"]
mod boarding;
#[path = "nets.rs"]
mod nets;
#[path = "wrecks.rs"]
mod wrecks;
#[path = "airlock.rs"]
mod airlock;
#[path = "hull_work.rs"]
mod hull_work;
#[path = "open_ground.rs"]
mod open_ground;
#[path = "notices.rs"]
mod notices;
#[path = "vault.rs"]
mod vault;
#[path = "depots.rs"]
mod depots;
/// The dock crews, who carry people's crates wherever there is a shop.
#[path = "loaders.rs"]
pub mod loaders;
#[path = "rescue.rs"]
mod rescue;
#[path = "workshop.rs"]
mod workshop;
/// Lent ships that do not come back.
#[path = "loans.rs"]
pub mod loans;
#[path = "rides.rs"]
mod rides;
/// Vantry's taxis.
#[path = "taxis.rs"]
mod taxis;
/// Animals among the people. The animals themselves are in `animals.rs`.
#[path = "wild.rs"]
mod wild;
/// Civil ships among the players. The ships themselves are in `traffic.rs`.
#[path = "traffic_calls.rs"]
mod traffic_calls;
#[path = "together.rs"]
mod together;
use together::Wide;
#[path = "travel.rs"]
mod travel;
/// What players look like.
#[path = "looks.rs"]
mod looks;
/// Everyday clothes, and the counters that sell them.
#[path = "clothes.rs"]
pub mod clothes;
/// A way out for people who are stuck.
#[path = "bring_back.rs"]
pub mod bring_back;
/// Saves from before the land or the buildings changed.
#[path = "resettle.rs"]
mod resettle;
/// Having a ship brought to where its owner is.
#[path = "calls.rs"]
pub mod calls;
/// Test worlds. It needs them too.
#[path = "testmode.rs"]
pub mod testmode;
/// Crowded halls, where not everybody sees everybody.
#[path = "copies.rs"]
pub mod copies;
/// Ships that are not out, and whose hangar is whose.
#[path = "store.rs"]
mod store;

/// The pilot's seat, as named in ship models.
pub const PILOT: &str = "seat_pilot";

const SECOND: u64 = TICK_HZ as u64;
/// Ships are saved this often. A crash can put a flying ship back this far, never lose it.
const SAVE_EVERY: u64 = 10 * SECOND;
/// Once a second, so many old changes give up their detail. 500 busy players make two or three.
const TIDY: usize = 50;
/// Days that the detail of who gave what to whom is kept, unless the server is told otherwise.
pub const HISTORY_DAYS: u32 = 30;
/// Someone who drops out keeps their body and place this long.
const LINGER: u64 = 5 * 60 * SECOND;
/// On a full server, only this long.
const BACK_SOON: u64 = 60 * SECOND;
/// Someone who leaves on purpose keeps them only this long.
const GOODBYE: u64 = 5 * SECOND;
const HEAR: f64 = 40.0;
/// The nearest this many voices reach someone. More at once is only noise.
const MOST_VOICES: usize = 12;
/// Metres past a door's own reach that still count, since the player may have moved a little.
const SLACK: f64 = 0.5;
/// Metres round the middle of a person that a door must not close on.
const GIRTH: f64 = 0.4;
/// The same in front of and behind the door of a lift to the hall: only whoever would be touched. Riders stand close
/// behind it, and one of them could keep the lift from ever leaving.
const LIFT_GIRTH: f64 = FootState::RADIUS - 0.01;
/// With more players than this, nobody is told about each one who comes or goes.
const SMALL: usize = 16;
/// A ship this far from its hangar no longer needs the door, metres.
const CLEAR: f64 = 200.0;
/// How far from a ship's outside door someone on the ground can call it, metres.
const RAMP: f64 = 7.5;
/// The hangar door, by its first leaf.
const MAIN_DOOR: &str = "door_main_1";
/// With less of its tank than this a ship is not sent down between walls.
const LOW: f64 = 0.05;
/// A person this near a pad is at that port, metres.
const PORT: f64 = 400.0;
/// What a tow costs, or all a player has if that is less.
const TOW_FEE: i64 = 150;
/// A towed ship has at least this much hull, and this share of its fuel: enough to get from home to
/// the other port with some to spare. With less, it would only run dry and be towed again.
const PATCHED: f64 = 0.5;
const TRIP_FUEL: f64 = 0.9;
/// A wreck goes to a port this near rather than home, metres.
const TOW_NEAR: f64 = 100_000.0;
/// A ship that still flies is only towed this near a port, standing still. Metres and m/s.
const TOW_STUCK: f64 = 2_000.0;
const STILL: f64 = 1.0;
/// Nobody stands this far below Vantry's port who came from there on foot, except by falling. Metres.
const VANTRY_LOW: f64 = -10.0;
/// How far from the middle of its main pad the port reaches, metres.
const VANTRY_REACH: f64 = 250.0;
/// Typed in chat, for a ship that is stuck.
const TOW_WORD: &str = "/tow";
/// Each accepted job and paid tow adds to the save for good, so they are limited: this many a minute.
const JOB_CALLS: usize = 12;
/// Buying, selling and making things a minute. People at a shop press quickly.
const DESK_CALLS: usize = 40;

/// Where someone starts the first time they join.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Start {
    /// In the flat beside their ship's hangar.
    #[default]
    Flat,
    /// At the controls of their ship.
    Seat,
    /// In the lodgings over Corrin's hall, with the gun wall and the wardrobe at hand.
    Lodgings,
    /// In Corrin's arrivals hall, without a ship: they choose a first job, and it brings them a small one.
    /// What everybody gets who plays. The others give a Tern at once, for tests and for trying things.
    Hall,
    /// On the land this many metres east and south of the middle of Vantry, for trying things out there.
    /// Their ship stays at Corrin.
    Vantry(i32, i32),
}

pub struct Game<S> {
    pub world: World,
    pub start: Start,
    jobs: Jobs<S>,
    specs: HashMap<String, ShipSpec>,
    stations: Vec<Station>,
    tick: Tick,
    /// Unix seconds, set by whoever runs the game.
    now: u64,
    next_id: u64,
    people: BTreeMap<AccountId, Person>,
    /// What each was last told of the places on the map.
    map_told: HashMap<AccountId, Vec<PlaceNow>>,
    ships: BTreeMap<EntityId, Ship>,
    /// One for each building in `scene()`, and its doors.
    buildings: Vec<EntityId>,
    doors: AllDoors,
    taxis: taxis::Taxis,
    /// Lifts to the arrivals hall that are on their way, by place in `tl_sim::ride::rides`.
    rides: BTreeMap<usize, rides::Ride>,
    old_power: OldPower,
    work: Work,
    /// Guns, injuries and the law, if switched on.
    fight: Option<Box<Fight>>,
    /// Crates that players have been told are strapped, in order, and the rover each is on.
    strapped: Vec<(EntityId, Option<EntityId>)>,
    /// The crates no longer match the books, because storage failed. Nobody may move one until they do.
    crates_lost: bool,
    /// The hardest knock each ship has had since crates last felt one, m/s.
    knocks: BTreeMap<EntityId, f64>,
    /// Cargo room by ship model.
    holds: HashMap<String, Hold>,
    /// Shops, contracts and trade. `None` unless switched on.
    deals: Option<Deals>,
    /// Workshops and bases. `None` unless switched on.
    making: Option<Making>,
    /// Seams of ore. Comes with trade.
    mining: Option<Mining>,
    vault: Option<vault::Vault>,
    depots: depots::Depots,
    loaders: loaders::Loaders,
    /// Gates to fly through and things to scan. Comes with trade.
    marks: Option<Marks>,
    /// Who did what, in investigations. Comes with trade.
    cases: Option<Cases>,
    /// Choices, care and eyes to stay out of. Comes with trade.
    twists: Option<Twists>,
    /// What the shops sell and make, for when trade is switched on.
    pub market: Option<tl_market::MarketSpec>,
    /// How long every change is kept in detail. Older ones become daily totals. `None` is for ever.
    pub history_days: Option<u32>,
    /// Friends, parties and companies. `None` unless switched on.
    circles: Option<Circles>,
    /// Since when somebody flies a ship whose owner wants it back, in Unix seconds.
    overdue: BTreeMap<EntityId, u64>,
    /// Their limits, for when they are switched on.
    pub social: Option<tl_social::Rules>,
    /// The written stories. `None` unless switched on.
    tales: Option<Tales>,
    residents: Option<Residents>,
    /// Ships that come and go at the ports. They come with the residents, who fly them.
    traffic: Option<Traffic>,
    /// Wild animals. `None` unless switched on.
    animals: Option<Animals>,
    /// Ground vehicles. `None` unless switched on.
    rovers: Option<rovers::Rovers>,
    /// Who has been heard since the animals last moved.
    loud: HashSet<EntityId>,
    /// The repository's `data` folder, for features that read it when they are switched on.
    pub data: Option<std::path::PathBuf>,
    sight: Sight,
    /// Wick drives. `None` until switched on.
    wicks: Option<Wicks>,
    dampers: dampers::Dampers,
    shells: shell::Shells,
    out: Vec<(AccountId, ToClient)>,
    combat: Option<tl_combat::Combat>,
    hired: hired::Hired,
    wards: wards::Wards,
    /// Names of the unfinished features that are on.
    previews: Vec<String>,
    /// What it has to say this tick, until everybody has been moved.
    tells: Vec<(tl_combat::To, tl_combat::Tell)>,
    /// `None` in every world but one for tests.
    test: Option<testmode::TestWorld>,
    backs: bring_back::Backs,
    calls: calls::Calls,
    store: store::Store,
    /// Ships on loan, when that is switched on.
    fleet: Option<Fleet>,
    /// Raiders that players have clamped on to.
    prizes: boarding::Prizes,
    nets: nets::Nets,
    /// Whether everything saved has been looked over, by `resettle`.
    settled: bool,
    /// Who was last aboard a ship, or owned one, when it took or gave a hit.
    trouble: BTreeMap<AccountId, Tick>,
    /// Who is in the other copies of this world, when there are any.
    abroad: BTreeMap<AccountId, circle::Abroad>,
    /// Another copy keeps the friends and companies, and this one only follows.
    follows: bool,
    menders: hull_work::Menders,
    copies: copies::Copies,
    patrols: patrols::Patrols,
    rounds: rounds::Rounds,
    patrol_loans: patrol_loans::Loans,
    /// Who put each player's ship out of action last.
    downed: BTreeMap<EntityId, EntityId>,
}

struct Person {
    id: EntityId,
    name: String,
    foot: FootState,
    seat: Option<Seat>,
    /// Where on the ship they stood when they sat down.
    back: Option<DVec3>,
    /// Not connected: when their body goes.
    gone: Option<Tick>,
    /// What this player has been sent a `Spawn` for.
    /// In order.
    known: Vec<EntityId>,
    /// How far off the last ship shown in full detail is, metres.
    detail: f64,
    job_calls: Vec<Tick>,
    desk_calls: Vec<Tick>,
    /// The ship they came out of while it was flying, and when.
    fell_from: Option<(EntityId, Tick)>,
    suit: Suit,
    /// None until they have been to the character creator.
    look: Option<Look>,
    clothes: clothes::Wardrobe,
    /// Asking to be flown home with no ship in reach: since when.
    astray: Option<Tick>,
    /// Flying home, since when.
    homing: Option<Tick>,
    /// Flying home and in an open doorway already, since when.
    at_door: Option<Tick>,
    /// On foot at Vantry, up at the port or not yet landed after leaving it.
    at_vantry: bool,
    /// The head of the tool in their hand, and whether it is working.
    tool: Option<(ToolHead, bool)>,
    /// Their slate is up for all to see.
    reading: bool,
    /// The air here without a helmet, looked at a few times a second.
    outside: Outside,
}

impl Person {
    fn pose(&self) -> Pose {
        self.foot.pose()
    }
}

/// Whether the left arm can hold a slate up.
fn has_arm_free(foot: &FootState) -> bool {
    foot.carrying.is_none() && !foot.holding && !matches!(foot.stance, Stance::Swim | Stance::Climb | Stance::Seated)
}

/// Players at a place are counted in so many at a time, for the map.
const CROWD: u16 = 5;
/// This near to the middle of the city is in it, metres.
const IN_TOWN: f64 = 1_500.0;

/// The outpost a ship stands at, if it is not one with a tower.
fn outpost_under(world: &World, ship: &Pose, tick: Tick) -> Option<&'static str> {
    tl_jobs::outposts::all().iter().find(|o| world.site(o.scene).is_some() && world.change_frame(ship, &Velocity::default(), FrameId::Body(o.id), tick).is_some_and(|(p, _)| p.pos.length() < o.reach + 30.0)).map(|o| o.scene)
}

/// From the feet to the eyes, metres. Near enough for pointing a tool.
const EYES: f64 = 1.6;

/// Someone standing at a pose, whichever way is up there.
fn standing(pose: &Pose) -> FootState {
    let mut foot = FootState::new(pose.frame, pose.pos, DVec3::Y, 0.0);
    foot.basis = pose.rot;
    foot
}

#[derive(Clone, PartialEq)]
struct Seat {
    ship: EntityId,
    name: String,
}

struct Ship {
    item: ItemId,
    owner: AccountId,
    model: String,
    state: ShipState,
    levers: PilotInput,
    /// The station whose pads this ship is among, by place in `stations`.
    at: Option<usize>,
    was: Was,
    doors: CabinDoors,
    air: Air,
    /// In flight when the server stopped, which forgets clearances: its next landing is free.
    excused: bool,
    /// Who last sat down to fly it, and answers for how it lands.
    pilot: Option<AccountId>,
    /// The pad it stands on, while the tower waits for the hangar door before letting it go.
    waiting: Option<u16>,
    /// The station whose queue it is in, by place in `stations`.
    queued: Option<usize>,
    /// In the store of this station, and not in the world. See `store.rs`.
    stowed: Option<u16>,
    /// Not in the books: never saved, and nothing to do with jobs.
    lent: bool,
    /// Taken by players from whoever had her. Lent as well, but saved, by `boarding.rs`.
    prize: bool,
    /// Its last long burn: where to, which place there it was given, and the tick it has left that by.
    lane: Option<(u16, u64, u64)>,
    /// The base its pilot has asked to be taken to.
    bound: Option<u64>,
    /// What to plot when the burn under way has taken it round a moon: where to, over which spot there, and
    /// where this burn ends.
    onward: Option<(u16, Option<DVec3>, (u16, DVec3))>,
    /// The course as it was last plotted. Not known after a restart.
    course: Option<shell::Plotted>,
    /// The ship beside which it burns, or waits to. See `shell.rs`.
    along: Option<ItemId>,
}

/// Seconds after a burn should have ended that nobody else is sent to the same place in the sky.
const LANE_CLEAR: f64 = 120.0;

impl Ship {
    /// Whether crates can be put down aboard. In one on loan they would go when she does.
    fn holds_crates(&self) -> bool {
        !self.lent || self.prize
    }
    /// Whether an outer door leads somewhere: the ground, or a station when it is on a port.
    fn may_open(&self, door: &str) -> bool {
        self.state.on_ground() || self.port().is_some_and(|m| m.door == door)
    }
    /// Whether a door to the outside is not quite shut.
    fn way_open(&self) -> bool {
        cabin(&self.model).is_some_and(|c| self.doors.not_shut().any(|(n, _)| c.door(n).is_some_and(|d| d.is_outer())))
    }
    fn port(&self) -> Option<Mated> {
        mated(&self.model, &self.state.pose).filter(|_| self.state.held)
    }
}

/// A ship on its legs that moves less than this has come to rest, m/s.
const AT_REST: f64 = 0.3;
/// Whoever has flown home this long and is still outside is brought in, seconds. A way in may be shut or blocked.
const HOME_LATEST: u64 = 75;

/// Facts already reported, so each is reported once when it starts.
#[derive(Default)]
struct Was {
    down: bool,
    /// On a station's port.
    docked: bool,
    burning: bool,
    in_air: bool,
}

/// The game as crates need to see it.
struct Near<'a> {
    world: &'a World,
    tick: Tick,
    people: &'a BTreeMap<AccountId, Person>,
    ships: &'a BTreeMap<EntityId, Ship>,
    holds: &'a HashMap<String, Hold>,
    specs: &'a HashMap<String, ShipSpec>,
    doors: &'a AllDoors,
    rovers: Option<&'a rovers::Rovers>,
}

impl Near<'_> {
    fn in_system(&self, pose: &Pose) -> DVec3 {
        let outside = match pose.frame {
            FrameId::Interior(ship) | FrameId::Beside(ship) => match self.ships.get(&ship) {
                Some(s) => pose.out_of(&s.state.pose),
                None => return DVec3::INFINITY,
            },
            _ => *pose,
        };
        self.world.change_frame(&outside, &Velocity::default(), FrameId::System, self.tick).map_or(DVec3::INFINITY, |(p, _)| p.pos)
    }
}

impl crate::work::Around for Near<'_> {
    fn ship(&self, item: ItemId) -> Option<EntityId> {
        self.ships.iter().find(|(_, s)| s.item == item).map(|(id, _)| *id)
    }
    fn ship_item(&self, ship: EntityId) -> Option<ItemId> {
        self.ships.get(&ship).filter(|s| s.holds_crates()).map(|s| s.item)
    }
    fn bed(&self, rover: ItemId) -> Option<(EntityId, Pose)> {
        self.rovers?.bed(rover)
    }
    fn hold(&self, ship: EntityId) -> Option<&Hold> {
        self.holds.get(&self.ships.get(&ship).filter(|s| s.holds_crates())?.model)
    }
    fn person(&self, who: AccountId) -> Option<Pose> {
        self.people.get(&who).map(|p| p.pose())
    }
    fn hands_free(&self, who: AccountId) -> bool {
        self.people.get(&who).is_some_and(|p| p.seat.is_none() && p.gone.is_none())
    }
    fn open(&self, place: &str, origin: &Pose, point: &str) -> Option<f64> {
        let (_, doors) = self.doors.buildings().find(|(b, _)| b.name == place && b.pose == *origin)?;
        Some(doors.open(point))
    }
    fn is_there(&self, frame: FrameId) -> bool {
        !matches!(frame, FrameId::Body(id) if self.world.body(id).is_none())
    }
    fn over_ground(&self, pose: &Pose) -> f64 {
        let FrameId::Body(mut id) = pose.frame else { return f64::INFINITY };
        let mut pose = *pose;
        // An outpost has no ground of its own: that is its moon's.
        if let Some(FrameId::Body(moon)) = self.world.anchor(id).map(|a| a.frame) {
            let Some((there, _)) = self.world.change_frame(&pose, &Velocity::default(), FrameId::Body(moon), self.tick) else { return f64::INFINITY };
            (id, pose) = (moon, there);
        }
        let ground = self.world.body(id).filter(|b| b.ground.is_some()).map(|b| b.radius + self.world.height(id, pose.pos.normalize()));
        ground.map_or(f64::INFINITY, |g| pose.pos.length() - g)
    }
    fn outside(&self, pose: &Pose) -> Pose {
        match pose.frame {
            FrameId::Interior(ship) | FrameId::Beside(ship) => self.ships.get(&ship).map_or(*pose, |s| pose.out_of(&s.state.pose)),
            _ => *pose,
        }
    }
    fn apart(&self, a: &Pose, b: &Pose) -> f64 {
        if a.frame == b.frame {
            return a.pos.distance(b.pos);
        }
        let far = self.in_system(a).distance(self.in_system(b));
        if far.is_finite() { far } else { f64::INFINITY }
    }
}

fn around<'a>(world: &'a World, doors: &'a AllDoors, ships: &'a BTreeMap<EntityId, Ship>, traffic: Option<&'a Traffic>, work: &Work, foam: Vec<(FrameId, Block)>, tick: Tick) -> Around<'a> {
    let ships = ships.iter().map(|(id, s)| Aboard { id: *id, model: &s.model, pose: s.state.pose, vel: s.state.vel, doors: &s.doors, air: Some(&s.air) }).chain(traffic_calls::aboard(traffic)).collect();
    Around { world, doors, ships, crates: work.solid().chain(foam).collect(), tick }
}

/// Ships that hit something, and how fast, m/s.
type Knocks = Vec<(EntityId, f64)>;

impl Near<'_> {
    /// The port this person is at, on foot or aboard a ship standing there.
    fn port(&self, stations: &[Station], who: AccountId) -> Option<&'static str> {
        let pose = self.people.get(&who).filter(|p| p.gone.is_none())?.pose();
        let pose = match pose.frame {
            FrameId::Interior(ship) => pose.out_of(&self.ships.get(&ship).filter(|s| s.state.is_down())?.state.pose),
            _ => pose,
        };
        let near = |s: &&Station| s.nearest(self.world, &pose, self.tick).is_some_and(|n| n.1 < PORT);
        stations.iter().find(near).map(|s| s.key)
    }
}

/// The game as trade needs to see it.
struct Streets<'a> {
    near: Near<'a>,
    stations: &'a [Station],
    work: &'a Work,
    /// Where made things come from. Not there while the workshop itself is asking.
    making: Option<&'a Making>,
    fight: Option<&'a Fight>,
    combat: Option<&'a tl_combat::Combat>,
}

impl Streets<'_> {
    fn here(&self, who: AccountId) -> Option<&Person> {
        self.near.people.get(&who).filter(|p| p.gone.is_none())
    }
}

impl Town for Streets<'_> {
    fn tax(&self, who: AccountId) -> i64 {
        self.fight.and_then(|f| f.area_tax(who)).unwrap_or_else(|| if self.here(who).is_some_and(|p| vault::is_lawless(&p.pose())) { 0 } else { crate::deals::CALM_TAX })
    }
    fn price_on(&self, who: AccountId) -> Option<i64> {
        self.fight.and_then(|f| f.price_on(who))
    }
    fn has_turret(&self, who: AccountId) -> bool {
        let turret = |id| self.combat.and_then(|c| c.systems(id)).is_some_and(|(_, spec)| spec.hardpoints.iter().any(|h| h.mount.is_turret()));
        self.near.ships.iter().any(|(id, s)| s.owner == who && !s.lent && turret(*id))
    }
    fn port(&self, who: AccountId) -> Option<&'static str> {
        self.near.port(self.stations, who).map(crate::stations::building).or_else(|| {
            let pose = self.here(who)?.pose();
            let pose = match pose.frame {
                FrameId::Interior(ship) => pose.out_of(&self.near.ships.get(&ship).filter(|s| s.state.is_down())?.state.pose),
                _ => pose,
            };
            outpost_under(self.near.world, &pose, self.near.tick)
        })
    }
    fn docked(&self, ship: ItemId) -> Option<(&'static str, Vec<f64>)> {
        let s = self.near.ships.values().find(|s| s.item == ship).filter(|s| s.state.is_down())?;
        let bays = self.near.holds.get(&s.model).map(|h| h.bays.iter().map(|b| b.size).collect());
        let at = s.at.map(|i| crate::stations::building(self.stations[i].key)).or_else(|| outpost_under(self.near.world, &s.state.pose, self.near.tick).filter(|_| !s.in_store()))?;
        Some((at, bays.unwrap_or_default()))
    }
    fn account(&self, id: EntityId) -> Option<AccountId> {
        self.near.people.iter().find(|(_, p)| p.id == id && p.gone.is_none()).map(|(a, _)| *a)
    }
    fn body(&self, who: AccountId) -> Option<EntityId> {
        self.here(who).map(|p| p.id)
    }
    fn name(&self, who: AccountId) -> Option<String> {
        self.here(who).map(|p| p.name.clone())
    }
    fn apart(&self, a: AccountId, b: AccountId) -> f64 {
        let (Some(a), Some(b)) = (self.here(a), self.here(b)) else { return f64::INFINITY };
        crate::work::Around::apart(&self.near, &a.pose(), &b.pose())
    }
    fn crate_away(&self, who: AccountId, item: ItemId) -> f64 {
        let at = self.work.crates().find(|(_, c)| c.item == item).and_then(|(id, _)| self.work.pose(id, &self.near));
        let (Some(me), Some(at)) = (self.here(who), at) else { return f64::INFINITY };
        crate::work::Around::apart(&self.near, &me.pose(), &at)
    }
    fn gear(&self, item: ItemId) -> Option<GearCard> {
        let w = self.making?.work_of(item)?;
        let used = self.fight.and_then(|f| f.put_away(item));
        let condition = used.map_or(1.0, |u| u.condition());
        // As good as it does, and no more for being old.
        let worth = w.design.price as f64 * tl_gear::made::performance(w.quality) * condition;
        Some(GearCard {
            item,
            design: w.design.key.clone(),
            quality: w.quality,
            maker: w.by.into(),
            condition: (condition * 1000.0).round() as u16,
            parts: used.map_or(Vec::new(), |u| u.parts().to_vec()),
            worth: worth.round() as i64,
        })
    }
}

impl Land for Streets<'_> {
    fn fitted(&self, gun: ItemId) -> Vec<String> {
        self.fight.and_then(|f| f.put_away(gun)).map_or(Vec::new(), |u| u.parts().to_vec())
    }
    fn heavy_things(&self, at: &Pose) -> Vec<(DVec3, f64)> {
        let local = |p: &Pose| {
            let (p, _) = self.near.world.change_frame(p, &Velocity::default(), at.frame, self.near.tick)?;
            Some((at.rot.inverse() * (p.pos - at.pos), at.rot.inverse() * p.rot))
        };
        let ships = self.near.ships.values().filter(|s| !matches!(s.state.pose.frame, FrameId::Interior(_)));
        let ships = ships.filter_map(|s| Some((local(&s.state.pose)?, balls(self.near.specs.get(&s.model)?))));
        let mut out: Vec<_> = ships.flat_map(|((pos, rot), outline)| outline.into_iter().map(move |(b, r)| (pos + rot * b, r))).collect();
        let loose = self.work.crates().filter(|(_, c)| c.held.is_none() && !matches!(c.pose.frame, FrameId::Interior(_)));
        out.extend(loose.filter_map(|(_, c)| Some((local(&c.pose)?.0, 0.6))));
        out
    }

    fn stands(&self, who: AccountId, body: u16) -> Option<DVec3> {
        let pose = self.here(who)?.pose();
        let pose = match pose.frame {
            FrameId::Interior(ship) => pose.out_of(&self.near.ships.get(&ship).filter(|s| s.state.on_ground())?.state.pose),
            _ => pose,
        };
        let (p, _) = self.near.world.change_frame(&pose, &Velocity::default(), FrameId::Body(body), self.near.tick)?;
        Some(p.pos)
    }
    fn ships(&self, who: AccountId) -> Vec<(ItemId, f64, Vec<f64>)> {
        let Some(me) = self.here(who) else { return vec![] };
        let down = self.near.ships.values().filter(|s| s.owner == who && !s.lent && s.state.on_ground());
        let bays = |s: &Ship| self.near.holds.get(&s.model).map(|h| h.bays.iter().map(|b| b.size).collect()).unwrap_or_default();
        down.map(|s| (s.item, crate::work::Around::apart(&self.near, &me.pose(), &s.state.pose), bays(s))).collect()
    }
}

impl circle::Town for Near<'_> {
    fn is_on(&self, who: AccountId) -> bool {
        self.body(who).is_some()
    }
    fn worlds_apart(&self, _: AccountId, _: AccountId) -> bool {
        false
    }
    fn abroad(&self, _: AccountId) -> Option<&circle::Abroad> {
        None
    }
    fn body(&self, who: AccountId) -> Option<EntityId> {
        self.people.get(&who).filter(|p| p.gone.is_none()).map(|p| p.id)
    }
    fn name(&self, who: AccountId) -> Option<String> {
        self.people.get(&who).map(|p| p.name.clone())
    }
    fn seen(&self, by: AccountId, body: EntityId) -> Option<AccountId> {
        self.people.get(&by)?.known.binary_search(&body).ok()?;
        self.people.iter().find(|(_, p)| p.id == body).map(|(a, _)| *a)
    }
    fn online(&self) -> Vec<AccountId> {
        self.people.iter().filter(|(_, p)| p.gone.is_none()).map(|(a, _)| *a).collect()
    }
    fn whereabouts(&self, who: AccountId) -> (Option<Pose>, Doing) {
        let Some(p) = self.people.get(&who).filter(|p| p.gone.is_none()) else { return (None, Doing::Offline) };
        if let FrameId::Beside(ship) = p.foot.frame {
            return (self.ships.get(&ship).map(|s| p.pose().out_of(&s.state.pose)), Doing::OnFoot);
        }
        let FrameId::Interior(ship) = p.foot.frame else { return (Some(p.pose()), Doing::OnFoot) };
        let flying = p.seat.as_ref().is_some_and(|s| s.name == PILOT);
        (self.ships.get(&ship).map(|s| s.state.pose), if flying { Doing::Flying } else { Doing::Aboard })
    }
    fn rides_with(&self, who: AccountId) -> Option<AccountId> {
        let here = |a: &AccountId| self.people.get(a).filter(|p| p.gone.is_none());
        let seat = here(&who)?.seat.as_ref().filter(|s| s.name != PILOT)?;
        let owner = self.ships.get(&seat.ship)?.owner;
        (owner != who && here(&owner)?.foot.frame == FrameId::Interior(seat.ship)).then_some(owner)
    }
    fn apart(&self, a: AccountId, b: AccountId) -> f64 {
        let outside = |w| circle::Town::whereabouts(self, w).0;
        let (Some(a), Some(b)) = (outside(a), outside(b)) else { return f64::INFINITY };
        crate::work::Around::apart(self, &a, &b)
    }
}

/// Notes a request that can add to the save, or refuses it if there were `most` in the last minute.
fn one_more(calls: &mut Vec<Tick>, most: usize, now: Tick) -> Result<(), Refusal> {
    calls.retain(|t| t.0 + 60 * SECOND > now.0);
    if calls.len() >= most {
        return Err(Refusal::Busy);
    }
    calls.push(now);
    Ok(())
}

fn log(what: &str, e: impl Display) {
    eprintln!("{what}: {e}");
}

/// What someone can see now, and how far off they are told details.
fn look_from(sight: &Sight, me: &Person) -> (Vec<EntityId>, f64) {
    let seen = sight.look(me.id, &me.known);
    let detail = sight.detail(me.id, &seen);
    (seen, detail)
}

/// How many make it worth sharing work between processors.
const WORTH_IT: usize = 32;

/// The same work for each of many, shared between processors once there are enough to be worth it.
/// Answers come in the same order either way.
pub(crate) fn side_by_side<T: Sync, R: Send>(all: &[T], work: impl Fn(&T) -> R + Sync) -> Vec<R> {
    if all.len() < WORTH_IT {
        return all.iter().map(work).collect();
    }
    all.par_iter().with_min_len(8).map(&work).collect()
}

/// [`side_by_side`] for work that changes what it is given.
fn each_side_by_side<T: Send, R: Send>(all: Vec<T>, work: impl Fn(T) -> R + Sync + Send) -> Vec<R> {
    if all.len() < WORTH_IT {
        return all.into_iter().map(work).collect();
    }
    all.into_par_iter().with_min_len(8).map(work).collect()
}

impl<S: Storage> Game<S> {
    pub fn open(storage: S, content: Content, specs: HashMap<String, ShipSpec>, now: u64) -> Result<Self, String> {
        let mut ledger = Ledger::open(storage).map_err(|e| e.to_string())?;
        let mut read = |kind| ledger.records(kind).map_err(|e| e.to_string());
        let saved: HashMap<String, Vec<u8>> = read(KIND_SHIP)?.into_iter().collect();
        let tick = match read(KIND_WORLD)?.into_iter().find(|(k, _)| k == KEY_TICK) {
            Some((_, v)) => Tick(serde_json::from_slice(&v).map_err(|e| format!("saved time: {e}"))?),
            None => Tick(0),
        };
        let jobs = Jobs::open(ledger, content).map_err(|e| e.to_string())?;
        let world = World::current();
        let places = scene().iter().map(|b| (b.place.clone(), b.pose)).collect();
        let work = Work::new(jobs.content(), places)?;
        let holds = specs.keys().filter_map(|m| Some((m.clone(), Hold::from_json(cabin_file(m)?).unwrap_or_else(|e| panic!("{m}.json: {e}"))))).collect();
        let mut game = Self {
            stations: Station::all(&world),
            world,
            start: Start::default(),
            jobs,
            specs,
            tick,
            now,
            next_id: 1,
            people: BTreeMap::new(),
            ships: BTreeMap::new(),
            buildings: Vec::new(),
            doors: AllDoors::default(),
            taxis: taxis::Taxis::default(),
            rides: BTreeMap::new(),
            old_power: OldPower::default(),
            work,
            fight: None,
            strapped: Vec::new(),
            map_told: HashMap::new(),
            crates_lost: false,
            knocks: BTreeMap::new(),
            holds,
            deals: None,
            making: None,
            mining: None,
            vault: None,
            depots: Default::default(),
            loaders: Default::default(),
            marks: None,
            cases: None,
            twists: None,
            market: None,
            circles: None,
            overdue: BTreeMap::new(),
            social: None,
            sight: Sight::default(),
            wicks: None,
            dampers: Default::default(),
            shells: Default::default(),
            out: Vec::new(),
            combat: None,
            tales: None,
            residents: None,
            traffic: None,
            rovers: None,
            animals: None,
            loud: HashSet::new(),
            history_days: Some(HISTORY_DAYS),
            data: None,
            hired: Default::default(),
            wards: Default::default(),
            previews: Vec::new(),
            tells: Vec::new(),
            test: None,
            backs: Default::default(),
            calls: Default::default(),
            store: Default::default(),
            fleet: None,
            prizes: Default::default(),
            nets: Default::default(),
            settled: false,
            trouble: BTreeMap::new(),
            abroad: BTreeMap::new(),
            follows: false,
            menders: Default::default(),
            copies: Default::default(),
            patrols: Default::default(),
            rounds: Default::default(),
            patrol_loans: Default::default(),
            downed: Default::default(),
        };
        let outposts = tl_jobs::outposts::all().iter().filter(|o| game.world.site(o.scene).is_some()).map(|o| o.scene);
        let ports: Vec<_> = game.stations.iter().map(|s| s.key).chain(outposts).collect();
        game.jobs.open_ports(&ports);
        game.buildings = scene().iter().map(|_| game.new_id()).collect();
        let mut items: Vec<ItemId> = game.jobs.ledger().items().map(|(i, _)| i).collect();
        items.sort_unstable(); // so that ids and berths do not change from run to run
        for item in items {
            game.add_ship(item, saved.get(&key(item)).map(Vec::as_slice))?;
        }
        let old = game.jobs.ledger_mut().records(KIND_OLD_POWER).map_err(|e| e.to_string())?;
        game.old_power = OldPower::open(old, &mut game.doors);
        game.free_caught_ships();
        game.open_prizes()?;
        game.open_nets()?;
        game.with_crates(|work, jobs, near, next_id| {
            work.reload(jobs, near, next_id)?;
            work.drop_all(jobs, near, now)
        })
        .map_err(|e| e.to_string())?;
        // A kill can come between a landing and its being told to the job. Telling it twice does
        // no harm.
        let parked: Vec<_> = game.ships.values().filter(|s| s.was.down).filter_map(|s| Some((s.item, s.at?))).collect();
        for (ship, i) in parked {
            game.report(Fact::Landed { ship, station: game.stations[i].key });
        }
        game.pass_on_notices();
        // On in every game. Still listed with the previews, which is how clients hear of it.
        game.start_combat()?;
        game.previews.push(Preview::Combat.name().into());
        Ok(game)
    }

    /// Switches on an unfinished feature. Call right after `open`, before anyone joins.
    pub fn turn_on(&mut self, preview: Preview) -> Result<(), String> {
        match preview {
            Preview::Fight => {
                let fight = self.here(Vec::new(), Fight::open)?;
                self.fight = Some(Box::new(fight));
            }
            // `open` has switched it on already: the name is still accepted, and does nothing.
            Preview::Combat => return Ok(()),
            Preview::Wick => {
                let mut wicks = Wicks::new(self.jobs.ledger_mut().records(KIND_WICK).map_err(|e| e.to_string())?);
                self.ships.iter().for_each(|(id, s)| wicks.add(*id, s.item, &s.model));
                self.wicks = Some(wicks);
            }
            Preview::Ships => self.fleet = Some(Fleet::default()),
            Preview::Trade => {
                let spec = self.market.take().ok_or("the market's data is missing")?;
                self.deals = Some(Deals::open(&mut self.jobs, spec).map_err(|e| e.to_string())?);
                self.loaders = loaders::Loaders::open(&mut self.jobs)?;
                self.jobs.offer_trials(true);
                self.marks = Some(Marks::open(&mut self.jobs).map_err(|e| e.to_string())?);
                self.cases = Some(Cases::open(&mut self.jobs).map_err(|e| e.to_string())?);
                self.twists = Some(Twists::open(&mut self.jobs).map_err(|e| e.to_string())?);
                self.mining = Some(Mining::open(&mut self.jobs, &self.buildings, scene(), self.now).map_err(|e| e.to_string())?);
            }
            // `Host::start` put them in the world, which has to be done before `open`.
            Preview::Outposts if tl_world::outposts_open() => self.vault = vault::Vault::open(&mut self.jobs)?,
            Preview::Outposts => return Err(format!("{} is not in this version yet", preview.name())),
            Preview::Craft | Preview::Bases => {
                // Bases bring workshops with them, whichever comes first.
                let things = preview == Preview::Craft || self.making.as_ref().is_some_and(|m| m.things);
                if self.making.is_none() || preview == Preview::Bases {
                    self.making = Some(Making::open(&mut self.jobs, self.now, self.tick, preview == Preview::Bases)?);
                }
                if let Some(m) = &mut self.making {
                    m.things = things;
                }
                // Before ships that stand on their pads can fall.
                self.stand_bases();
            }
            Preview::Social => {
                let rules = self.social.take().ok_or("the limits for parties are missing")?;
                self.circles = Some(Circles::open(&mut self.jobs, rules, self.now).map_err(|e| e.to_string())?);
            }
            Preview::Stories => {
                let data = self.data.as_ref().ok_or("the stories are missing")?;
                self.tales = Some(Tales::open(&mut self.jobs, data, &self.world)?);
            }
            Preview::Life => {
                let data = self.data.as_ref().ok_or("the residents are missing")?;
                self.residents = Some(Residents::open(&mut self.jobs, data, self.tick, self.now)?);
                let waiting: Vec<_> = (0..32).map(|n| self.outside(n).pos).collect();
                self.traffic = Some(Traffic::new(&self.world, &waiting));
            }
            Preview::Rovers => {
                let records = self.jobs.ledger_mut().records(rovers::KIND_ROVER).map_err(|e| e.to_string())?;
                self.rovers = Some(rovers::Rovers::open(records, &self.jobs.rovers()));
            }
            Preview::Animals => {
                let data = self.data.as_ref().ok_or("the animals are missing")?;
                let notes = self.jobs.ledger_mut().records(KIND_NOTES).map_err(|e| e.to_string())?;
                self.animals = Some(Animals::open(data, &self.world, notes)?);
            }
        }
        // Events need both the shops and the people, whichever comes first.
        if let (Some(d), Some(_), Some(data)) = (&mut self.deals, &self.residents, &self.data) {
            if d.events().is_none() {
                d.open_events(&mut self.jobs, data)?;
            }
        }
        self.previews.push(preview.name().into());
        Ok(())
    }

    /// For the features that hold a drive, for tests and for moderators' tools.
    pub fn wicks_mut(&mut self) -> Option<&mut Wicks> {
        self.wicks.as_mut()
    }

    fn near(&self) -> Near<'_> {
        Near { world: &self.world, tick: self.tick, people: &self.people, ships: &self.ships, holds: &self.holds, specs: &self.specs, doors: &self.doors, rovers: self.rovers.as_ref() }
    }
    fn around(&self) -> Around<'_> {
        around(&self.world, &self.doors, &self.ships, self.traffic.as_ref(), &self.work, self.foam(), self.tick)
    }
    /// What is solid besides buildings, ships and crates.
    fn foam(&self) -> Vec<(FrameId, Block)> {
        self.fight.iter().flat_map(|f| f.solid()).chain(self.rovers.iter().flat_map(|r| r.solid())).collect()
    }
    /// The game as fighting sees it.
    fn here<R>(&mut self, foam: Vec<(FrameId, Block)>, f: impl FnOnce(&mut Here) -> R) -> R {
        let around = around(&self.world, &self.doors, &self.ships, self.traffic.as_ref(), &self.work, foam, self.tick);
        let hull = |id| self.ships.get(&id).map(|s| s.item);
        let ties = |a, b| self.circles.as_ref().map_or_else(Default::default, |c| c.ties(a, b, self.now));
        f(&mut Here { around: &around, hull: &hull, ties: &ties, books: self.jobs.ledger_mut(), ids: &mut self.next_id, buildings: &self.buildings, now: self.now as i64, making: self.making.as_ref() })
    }
    /// Does something in the fight, if there is one, then passes on what came of it.
    fn fight<R>(&mut self, f: impl FnOnce(&mut Fight, &mut Here) -> R) -> Option<R> {
        let mut fight = self.fight.take()?;
        let solid = fight.solid().chain(self.rovers.iter().flat_map(|r| r.solid())).collect();
        let result = self.here(solid, |h| f(&mut fight, h));
        let (say, moves) = fight.take_out();
        let opens = fight.take_opens();
        self.fight = Some(fight);
        for (ship, door) in opens {
            self.crew_opens(ship, &door);
        }
        for (who, pose) in moves {
            self.drop_crate(who);
            self.move_person(who, pose);
            self.say_where_ships_are(who);
        }
        let mut to = self.who_hears(&say).into_iter();
        for s in say {
            match s {
                Say::Me(who, event) => self.send(who, ToClient::Event(event)),
                Say::Seen(about, event) => self.send_seen(about, event),
                Say::Near(_, _, event) => {
                    for who in to.next().unwrap_or_default() {
                        self.send(who, ToClient::Event(event.clone()));
                    }
                }
                Say::Shots(_, id, burst) => {
                    for who in to.next().unwrap_or_default() {
                        self.send(who, ToClient::Event(GameEvent::Fight(tl_core::fight::FightEvent::Shots { who: id, burst: burst.clone() })));
                    }
                }
            }
        }
        Some(result)
    }
    /// Who is told of each of the shots and small things among these, in order. Shooters know already.
    fn who_hears(&self, say: &[Say]) -> Vec<Vec<AccountId>> {
        let (mut shots, mut small, mut place) = ((Vec::new(), Vec::new()), (Vec::new(), Vec::new()), 0);
        for s in say {
            let (list, about, ways) = match s {
                Say::Shots(_, id, burst) => (&mut shots, *id, burst.shots.iter().map(|s| s.dir()).collect()),
                Say::Near(id, ..) => (&mut small, *id, Vec::new()),
                _ => continue,
            };
            list.0.push((about, ways));
            list.1.push((place, s));
            place += 1;
        }
        let mut to = vec![Vec::new(); place];
        if place == 0 {
            return to;
        }
        let lists = [shots, small].map(|(news, places)| (Gunfire::new(&self.sight, news, self.tick.0), places));
        let people: Vec<_> = self.people.iter().filter(|(_, p)| p.gone.is_none()).collect();
        let sight = &self.sight;
        let heard = side_by_side(&people, |(who, p)| {
            let mut told = Vec::new();
            for (all, places) in &lists {
                let hears = all.heard_by(sight, p.id, &p.known);
                told.extend(hears.iter().map(|i| &places[*i]).filter(|(_, s)| !matches!(s, Say::Shots(by, ..) if by == *who)).map(|(n, _)| *n));
                let mine = places.iter().enumerate().filter(|(i, (_, s))| matches!(s, Say::Near(id, Some(by), _) if by == *who && p.known.binary_search(id).is_ok()) && !hears.contains(i));
                told.extend(mine.map(|(_, (n, _))| *n));
            }
            told
        });
        for ((who, _), told) in people.iter().zip(heard) {
            for n in told {
                to[n].push(**who);
            }
        }
        to
    }
    /// What they carry stays where they are.
    fn drop_crate(&mut self, who: AccountId) {
        let ctx = Ctx::new(TxId(rand::random()), self.now);
        if let Err(e) = self.with_crates(|w, jobs, near, _| w.let_go(jobs, near, ctx, who)) {
            log("letting go of a crate", e);
        }
    }
    fn with_crates<R>(&mut self, f: impl FnOnce(&mut Work, &mut Jobs<S>, &Near, &mut u64) -> R) -> R {
        let near = Near { world: &self.world, tick: self.tick, people: &self.people, ships: &self.ships, holds: &self.holds, specs: &self.specs, doors: &self.doors, rovers: self.rovers.as_ref() };
        f(&mut self.work, &mut self.jobs, &near, &mut self.next_id)
    }

    pub fn deals(&self) -> Option<&Deals> {
        self.deals.as_ref()
    }
    /// One of the built places, by the name of its file.
    pub fn building_named(&self, name: &str) -> Option<EntityId> {
        scene().iter().zip(&self.buildings).find(|(b, _)| b.name == name).map(|(_, id)| *id)
    }
    /// One of the built places, by its place in `scene()`: Corrin has four hangars of one name.
    pub fn building_at(&self, built: usize) -> Option<EntityId> {
        self.buildings.get(built).copied()
    }
    pub fn mining(&mut self) -> Option<&mut Mining> {
        self.mining.as_mut()
    }
    /// Offers every job, open or not. For tests.
    pub fn offer_all_work(&mut self, yes: bool) {
        self.jobs.offer_all(yes);
    }
    /// Moves property by hand. For tests and moderators' tools.
    pub fn give(&mut self, tx: TxId, entries: &[tl_ledger::Entry]) {
        self.jobs.ledger_mut().apply(tx, entries).expect("balanced entries");
    }
    /// See [`Jobs::vouch`].
    pub fn vouch(&mut self, who: AccountId) {
        self.jobs.vouch(who).expect("someone who has joined");
    }
    fn streets(&self) -> Streets<'_> {
        Streets { near: self.near(), stations: &self.stations, work: &self.work, making: self.making.as_ref(), fight: self.fight.as_deref(), combat: self.combat.as_ref() }
    }
    fn with_deals<R>(&mut self, f: impl FnOnce(&mut Deals, &mut Jobs<S>, &Streets) -> R) -> Option<R> {
        let near = Near { world: &self.world, tick: self.tick, people: &self.people, ships: &self.ships, holds: &self.holds, specs: &self.specs, doors: &self.doors, rovers: self.rovers.as_ref() };
        let town = Streets { near, stations: &self.stations, work: &self.work, making: self.making.as_ref(), fight: self.fight.as_deref(), combat: self.combat.as_ref() };
        let deals = self.deals.as_mut()?;
        let r = f(deals, &mut self.jobs, &town);
        let world = deals.events.as_mut().map(|e| std::mem::take(&mut e.out)).unwrap_or_default();
        for (to, news) in deals.take_out() {
            self.send(to, ToClient::Event(GameEvent::Deal(news)));
        }
        for (to, news) in world {
            self.send(to, ToClient::Event(GameEvent::World(news)));
        }
        Some(r)
    }
    /// Everyone playing, and the market of the port they are at.
    fn at_markets(&self) -> Vec<(AccountId, Option<&'static str>)> {
        let town = self.streets();
        self.people.iter().filter(|(_, p)| p.gone.is_none()).map(|(a, _)| (*a, town.port(*a).and_then(crate::deals::market_of))).collect()
    }
    /// Looks at how the world is doing. `f` is what to do about it.
    fn with_events(&mut self, f: impl FnOnce(&mut Deals, &mut Jobs<S>, &mut Residents, &[(AccountId, Option<&str>)]) -> Result<(), JobError>) {
        if self.deals.as_ref().is_none_or(|d| d.events().is_none()) {
            return;
        }
        let here = self.at_markets();
        let Some(mut residents) = self.residents.take() else { return };
        let done = self.with_deals(|d, jobs, _| f(d, jobs, &mut residents, &here));
        self.residents = Some(residents);
        if let Some(Err(e)) = done {
            log("events", e);
        }
        if self.deals.as_mut().and_then(|d| d.events.as_mut()).is_some_and(|e| std::mem::take(&mut e.boards)) {
            for (who, _) in here {
                self.send_screen(who);
            }
        }
    }
    /// These three are for tests: what fighting and bad times do, without waiting for them.
    pub fn lose_a_ship(&mut self, place: &str) {
        let now = self.now;
        self.with_events(|d, jobs, _, _| d.ship_lost(jobs, place, now));
    }
    pub fn beat_a_raider(&mut self, crew: &[AccountId]) {
        self.with_events(|d, jobs, _, _| d.raiders_beaten(jobs, crew));
    }
    pub fn upset(&mut self, place: &str, by: i32) {
        if let Some(r) = &mut self.residents {
            let (people, _) = r.cheered(place, by);
            r.adopt(people);
        }
    }
    fn deal(&mut self, who: AccountId, ctx: Ctx, ask: DealAsk) -> Result<(), Refusal> {
        if self.deals.is_none() {
            return Err(Refusal::Invalid);
        }
        // Money moves only while crates and books agree.
        if self.crates_lost {
            return Err(Refusal::Busy);
        }
        // Someone who blocked them, or whom they blocked, is not there to trade with.
        if let DealAsk::Swap { with } = ask {
            if self.people.iter().any(|(a, p)| p.id == with && self.blocked(who, *a)) {
                return Err(Refusal::Gone);
            }
        }
        // A mentor takes nothing from a student, for some days after the lesson too.
        let apart = self.circles.as_ref().map(|c| c.social().hands_off(who, self.now)).unwrap_or_default();
        if Deals::saves(&ask) {
            self.desk_call(who)?;
        }
        if let DealAsk::Ships | DealAsk::BuyShip { .. } | DealAsk::BringShip { .. } | DealAsk::SellShip { .. } | DealAsk::BuyRover { .. } | DealAsk::BringRover { .. } | DealAsk::StoreRover { .. } | DealAsk::SellRover { .. } = ask {
            return self.at_the_yard(who, ctx, ask);
        }
        let ask = match ask {
            DealAsk::Shift { items, aboard } => self.ask_loaders(who, items, aboard)?,
            other => other,
        };
        let done = self.with_deals(|d, jobs, town| {
            d.hands_off = apart;
            d.ask(jobs, town, ctx, who, ask)
        }).unwrap_or(Err(Refusal::Invalid.into()));
        done.map_err(|e| refusal("deal", e))
    }

    pub fn making(&self) -> Option<&Making> {
        self.making.as_ref()
    }
    fn with_making<R>(&mut self, f: impl FnOnce(&mut Making, &mut Jobs<S>, &Streets, &World, Tick) -> R) -> Option<R> {
        let near = Near { world: &self.world, tick: self.tick, people: &self.people, ships: &self.ships, holds: &self.holds, specs: &self.specs, doors: &self.doors, rovers: self.rovers.as_ref() };
        let town = Streets { near, stations: &self.stations, work: &self.work, making: None, fight: self.fight.as_deref(), combat: self.combat.as_ref() };
        let making = self.making.as_mut()?;
        let r = f(making, &mut self.jobs, &town, &self.world, self.tick);
        let (news, moved) = (making.take_out(), making.take_moved());
        for n in moved {
            if let Err(e) = self.with_crates(|w, jobs, near, next_id| w.notice(&n, jobs, near, next_id)) {
                log("crates", e);
                self.crates_lost = true;
            }
        }
        for (to, news) in news {
            self.send(to, ToClient::Event(GameEvent::Make(news)));
        }
        Some(r)
    }
    /// Bases stand in the world as they are now, and everyone who sees one hears how it has changed.
    fn stand_bases(&mut self) {
        let Some(homes) = self.making.as_mut().and_then(|m| m.homes_mut()) else { return };
        let (changed, walls) = homes.stand(&self.world, &mut self.doors, &mut self.next_id);
        if walls {
            let world = &self.world;
            let above = |p: &Pose| {
                let FrameId::Body(body) = p.frame else { return None };
                Some(p.pos.length() - world.body(body)?.radius - world.height(body, p.pos.normalize()))
            };
            self.work.bases_are(self.doors.1.iter().map(|s| (&s.built.place, s.built.pose)), above);
        }
        for (id, modules) in changed {
            self.send_seen(id, GameEvent::BaseChanged { id, modules });
        }
    }
    fn make(&mut self, who: AccountId, ctx: Ctx, ask: MakeAsk) -> Result<(), Refusal> {
        if self.making.is_none() {
            return Err(Refusal::Invalid);
        }
        if let MakeAsk::Course { base } = ask {
            self.head_for(who, base)?;
            return self.make(who, ctx, MakeAsk::Mine); // which tells the screen that it is done
        }
        // Crates are opened and filled only while they agree with the books.
        if self.crates_lost {
            return Err(Refusal::Busy);
        }
        if Making::saves(&ask) {
            self.desk_call(who)?;
        }
        let apart = self.circles.as_ref().map(|c| c.social().hands_off(who, self.now)).unwrap_or_default();
        let before = self.jobs.ledger().credits(who);
        let done = self.with_making(|m, jobs, town, world, tick| {
            m.students = apart.1.iter().copied().collect();
            m.hands_off = apart.0.into_iter().chain(apart.1).collect();
            m.ask(jobs, town, world, tick, ctx, who, ask)
        }).unwrap_or(Err(Refusal::Invalid.into()));
        self.stand_bases();
        // Plans, makers' fees, ground and rent.
        let balance = self.jobs.ledger().credits(who);
        if balance != before {
            self.send(who, ToClient::Event(GameEvent::Paid { amount: balance - before, balance }));
        }
        done.map_err(|e| refusal("make", e))
    }

    fn with_circles<R>(&mut self, f: impl FnOnce(&mut Circles, &mut Jobs<S>, &Wide) -> R) -> Option<R> {
        let near = Near { world: &self.world, tick: self.tick, people: &self.people, ships: &self.ships, holds: &self.holds, specs: &self.specs, doors: &self.doors, rovers: self.rovers.as_ref() };
        let circles = self.circles.as_mut().filter(|_| !self.follows)?;
        let r = f(circles, &mut self.jobs, &Wide { near, abroad: &self.abroad });
        let seen = circles.take_seen();
        for (to, news) in circles.take_out() {
            self.send_anywhere(to, GameEvent::Social(news));
        }
        for (about, news) in seen {
            self.send_seen(about, GameEvent::Social(news));
        }
        Some(r)
    }

    fn social(&mut self, who: AccountId, tx: TxId, ask: SocialAsk) -> Result<(), Refusal> {
        if self.circles.is_none() {
            return Err(Refusal::Invalid);
        }
        if Circles::saves(&ask) {
            self.job_call(who)?;
        }
        self.social_ask(who, tx, ask)
    }
    fn social_ask(&mut self, who: AccountId, tx: TxId, ask: SocialAsk) -> Result<(), Refusal> {
        let ctx = tl_social::Ctx::new(tx, self.now);
        let pays = matches!(ask, SocialAsk::Found { .. } | SocialAsk::PayOut { .. } | SocialAsk::Disband);
        let had: Vec<_> = self.people.keys().filter(|_| pays).map(|a| (*a, self.jobs.ledger().credits(*a))).collect();
        let done = self.with_circles(|c, jobs, near| c.ask(jobs, near, ctx, who, ask)).unwrap_or(Err(Refusal::Invalid.into()));
        for (to, before) in had {
            let balance = self.jobs.ledger().credits(to);
            if balance != before {
                self.send(to, ToClient::Event(GameEvent::Paid { amount: balance - before, balance }));
            }
        }
        done.map_err(|e| match e {
            tl_social::SocialError::Refused(r) => r,
            e => {
                log("social", e);
                Refusal::Busy
            }
        })
    }

    /// Whether either of two people wants nothing to do with the other. Ask before passing on what one
    /// says to the other, in text or voice.
    pub fn blocked(&self, a: AccountId, b: AccountId) -> bool {
        self.circles.as_ref().is_some_and(|c| c.blocked(a, b))
    }
    /// Everyone in this person's party and those linked with it, themselves included.
    pub fn crew(&self, who: AccountId) -> Vec<AccountId> {
        self.circles.as_ref().map_or_else(|| vec![who], |c| c.crew(who))
    }
    /// False for a mentor and what belongs to their student.
    fn may_take(&self, taker: AccountId, owner: AccountId) -> bool {
        self.circles.as_ref().is_none_or(|c| c.social().may_take(taker, owner, self.now))
    }
    fn may_fly(&self, who: AccountId, owner: AccountId) -> bool {
        who == owner || self.circles.as_ref().is_some_and(|c| c.may_fly(who, owner, self.now))
    }

    /// The leader's part of a new job's pay, and the others who share it. Pay that comes out of nowhere
    /// is never shared, or throwaway accounts could earn it for someone.
    fn shares(&self, who: AccountId, offer: u64) -> (u16, Vec<tl_jobs::CrewMember>) {
        let Some(c) = &self.circles else { return (1, Vec::new()) };
        let minted = self.jobs.offers(who).iter().any(|o| o.id == offer && self.jobs.content().def(&o.def).is_some_and(|d| d.paid_by_mint));
        if minted { (1, Vec::new()) } else { c.split(who, &self.near(), self.now) }
    }

    /// Asks for a borrowed ship back once it is no longer lent. In flight the borrower lands first, unless
    /// the owner is aboard to take over.
    fn end_loans(&mut self) {
        if self.circles.is_none() {
            return;
        }
        let over = |(who, p): (&AccountId, &Person)| {
            let id = p.seat.as_ref().filter(|s| s.name == PILOT)?.ship;
            let ship = self.ships.get(&id)?;
            let owner_here = || self.people.get(&ship.owner).is_some_and(|o| o.gone.is_none() && o.pose().frame == FrameId::Interior(id));
            ((ship.state.on_ground() || owner_here()) && !self.may_fly(*who, ship.owner)).then_some(*who)
        };
        let over: Vec<_> = self.people.iter().filter_map(over).collect();
        for who in over {
            let _ = self.leave_seat(who); // tried again in a second if there is no room to stand
        }
        self.tow_in_loans();
    }

    pub fn tick(&self) -> Tick {
        self.tick
    }
    pub fn crates(&self) -> &Work {
        &self.work
    }
    pub fn jobs(&self) -> &Jobs<S> {
        &self.jobs
    }
    pub fn set_now(&mut self, unix_seconds: u64) {
        self.now = unix_seconds;
    }
    /// Players connected, and bodies waiting for one to come back.
    pub fn people(&self) -> usize {
        self.people.len()
    }
    /// Gives the place of whoever dropped out longest ago to someone new. False if everyone is here
    /// or may still be on their way back.
    pub fn free_a_place(&mut self) -> bool {
        let sure = Tick(self.tick.0 + LINGER - BACK_SOON);
        let gone = self.people.values_mut().filter(|p| p.gone.is_some_and(|until| until < sure));
        let Some(p) = gone.min_by_key(|p| p.gone.map(|t| t.0)) else { return false };
        p.gone = Some(Tick(0)); // saved and removed by the next step
        true
    }
    pub fn has(&self, who: AccountId) -> bool {
        self.people.contains_key(&who)
    }
    /// Every ship in the world that a player could sit in.
    #[doc(hidden)]
    pub fn hulls(&self) -> usize {
        self.ships.len()
    }
    /// The ship with this item id, and its state.
    pub fn ship(&self, item: ItemId) -> Option<(EntityId, &ShipState)> {
        self.ships.iter().find(|(_, s)| s.item == item).map(|(id, s)| (*id, &s.state))
    }
    /// For tests and moderators' tools.
    pub fn ship_mut(&mut self, item: ItemId) -> Option<&mut ShipState> {
        self.ships.values_mut().find(|s| s.item == item).map(|s| &mut s.state)
    }
    /// Reliable messages to send, in order.
    pub fn take_out(&mut self) -> Vec<(AccountId, ToClient)> {
        std::mem::take(&mut self.out)
    }

    fn new_id(&mut self) -> EntityId {
        self.next_id += 1;
        EntityId(self.next_id - 1)
    }

    /// Puts an owned ship in the world: where it was saved, or on a pad if it never moved.
    /// Does nothing for things that are not ships, or that are in the world already.
    fn add_ship(&mut self, item: ItemId, saved: Option<&[u8]>) -> Result<(), String> {
        let Some(ItemKind::Ship { model }) = self.jobs.item(item).map(|i| i.kind.clone()) else { return Ok(()) };
        if self.ships.values().any(|s| s.item == item) || self.jobs.in_store(item) {
            return Ok(());
        }
        let Some(owner) = self.jobs.ledger().holder(item).map(|h| h.owner) else { return Ok(()) };
        let spec = self.specs.get(&model).ok_or(format!("no ship data for {model}"))?;
        let saved = saved.and_then(|b| match serde_json::from_slice::<SavedShip>(b) {
            // One left at an outpost, in a world without them, goes back to a pad.
            Ok(s) => s.restore(spec).filter(|state| self.is_there(state.pose.frame)).map(|state| (s, state)),
            Err(e) => {
                log("saved ship unreadable, putting it back on a pad", e);
                None
            }
        });
        let (saved, state) = saved.map_or((None, None), |(s, state)| (Some(s), Some(state)));
        let spec = spec.clone();
        let spec = &spec;
        if state.is_none() && self.stations[0].takes(spec) && self.stand_on(0, item, spec).is_none() {
            let need = self.stations[0].need(spec, false);
            self.make_way(0, need);
        }
        let mut state = state.unwrap_or_else(|| ShipState::new(self.berth(item, spec), spec));
        // The books say which port a ship belongs to, so that one killed on its way out still
        // counts as leaving, and one killed on its way down as landing.
        let site = self.jobs.ledger().holder(item).map(|h| h.place.clone());
        let mut at = self.stations.iter().position(|s| site == Some(tl_ledger::Place::Site(s.site.into())));
        let pad = self.stations.iter().enumerate().find_map(|(i, s)| Some((i, s.pad_under(&self.world, &state.pose, self.tick)?)));
        if saved.is_none() {
            at = at.or(pad.map(|p| p.0));
        }
        let parked = pad.filter(|p| at == Some(p.0));
        if let Some((i, pad)) = parked {
            self.stations[i].park(item, pad);
        }
        // One that was docked is held again: the doors tell.
        if let (Some((i, pad)), Some(_)) = (parked, mated(&model, &state.pose)) {
            state.vel = Velocity::default();
            self.stations[i].point_out(pad, &mut state, spec);
            state.held = state.docking.is_some();
        }
        // Still cleared, and the autopilot still knows where to put it. Doors are shut after a restart.
        let mut comes_in = None;
        if let Some((station, pad)) = saved.as_ref().and_then(|s| s.pad).filter(|_| parked.is_none()) {
            if let Some((i, st)) = self.stations.iter_mut().enumerate().find(|(_, s)| s.id == station) {
                if st.tower.keep(item, pad, self.now) {
                    st.point_out(pad, &mut state, spec);
                    comes_in = Some((i, pad));
                }
            }
        }
        if let Some((i, pad)) = comes_in {
            self.main_door(i, pad, true);
        }
        let was = Was { down: parked.is_some(), ..Was::default() };
        let set = PilotInput { mode: state.visible.mode, gear_down: state.visible.gear > 0.5, ..PilotInput::default() };
        let levers = saved.as_ref().and_then(SavedShip::levers).unwrap_or(set);
        // No room for a new one. Saves from before there was a store have such ships lying outside.
        let full = saved.is_none() && parked.is_none() && self.stations[0].takes(spec);
        let stowed = saved.as_ref().and_then(|s| s.stowed).or(full.then_some(self.stations[0].id));
        let lane = saved.as_ref().and_then(|s| s.lane);
        let (along, onward) = saved.as_ref().map_or((None, None), |s| (s.along, s.onward));
        let air = airlock::filled(&model, saved.as_ref().map_or(&[], |s| &s.air));
        let id = self.new_id();
        if let Some(w) = &mut self.wicks {
            w.add(id, item, &model);
        }
        let shelved = stowed.and_then(|port| self.stations.iter().position(|s| s.id == port));
        self.ships.insert(
            id,
            Ship { item, owner, model, state, levers, at, was, doors: CabinDoors::default(), air, excused: saved.is_some(), pilot: saved.and_then(|s| s.borrower), waiting: None, queued: None, stowed: None, lent: false, prize: false, lane, bound: None, onward, course: None, along },
        );
        if let Some(i) = shelved {
            self.put_away(id, i);
        }
        Ok(())
    }

    /// A free hangar at Corrin, or a place to wait outside.
    fn berth(&self, item: ItemId, spec: &ShipSpec) -> Pose {
        self.stand_on(0, item, spec).unwrap_or_else(|| self.berth_outside(spec))
    }

    /// Standing on a pad of a station that no other ship is on or has been promised.
    fn stand_on(&self, station: usize, item: ItemId, spec: &ShipSpec) -> Option<Pose> {
        let st = &self.stations[station];
        if !st.takes(spec) {
            return None;
        }
        let taken: HashSet<u16> = self.taken(station, item);
        let own = st.tower.pad(item).filter(|p| !taken.contains(p));
        let p = own.or_else(|| st.free_pad(spec, |p| taken.contains(&p)))?;
        self.on_pad(station, p, spec)
    }

    /// The pads of a station with another ship on them, or promised to one.
    fn taken(&self, station: usize, item: ItemId) -> HashSet<u16> {
        let st = &self.stations[station];
        let others = || self.ships.values().filter(|s| s.item != item);
        let mut taken: HashSet<u16> = others().filter_map(|s| st.pad_under(&self.world, &s.state.pose, self.tick)).collect();
        taken.extend(others().filter_map(|s| st.tower.pad(s.item)));
        taken.extend(self.traffic.iter().flat_map(|t| t.pads(st.id)));
        taken
    }

    /// Every hangar at home is full: wait outside, out of each other's way.
    fn outside(&self, n: usize) -> Pose {
        let n = n as f64;
        let pos = DVec3::new(60.0 * (n % 8.0) - 210.0, 60.0 * (n / 8.0).floor(), 700.0);
        Pose { frame: FrameId::Body(self.stations[0].id), pos, rot: DQuat::IDENTITY }
    }

    // Players

    /// A player connected, or came back. Sends them everything from `Welcome` on.
    pub fn join(&mut self, who: AccountId, name: &str) -> Result<EntityId, Refusal> {
        self.resettle();
        let name = &self.circles.as_ref().map_or_else(|| name.to_string(), |c| c.name_for(who, name));
        let known = if self.start == Start::Hall { self.jobs.newcomer(who) } else { self.jobs.new_player(who) };
        let first = known.map_err(|e| refusal("new player", e))?;
        self.add_ship(first, None).map_err(|e| {
            log("new player's ship", e);
            Refusal::Invalid
        })?;
        let first = self.ship_out(who).unwrap_or(first);
        let was_here = self.people.get(&who).is_some_and(|p| p.gone.is_none());
        if let Some(p) = self.people.get_mut(&who) {
            p.gone = None;
            p.known.clear();
            p.name = name.into();
        } else {
            let clothes = self.saved_clothes(who)?;
            let id = self.new_id();
            let (foot, seat) = match self.remembered(who) {
                Some((foot, seat)) => match self.not_in_the_way(who, &foot) {
                    Some(hall) => (hall, None),
                    None => (foot, seat),
                },
                None if self.first_step(who, first).is_some() => (self.first_step(who, first).ok_or(Refusal::Gone)?, None),
                None => {
                    let ship = self.ship(first).map(|(id, _)| id).ok_or(Refusal::Gone)?;
                    let middle = Pose { frame: FrameId::Interior(ship), pos: DVec3::ZERO, rot: DQuat::IDENTITY };
                    (standing(&middle), Some(Seat { ship, name: PILOT.into() }))
                }
            };
            let person = Person { id, name: name.into(), foot, seat: None, back: None, gone: None, known: Vec::new(), detail: 0.0, job_calls: Vec::new(), desk_calls: Vec::new(), fell_from: None, at_vantry: false, suit: self.saved_suit(who), look: self.saved_look(who), clothes, astray: None, homing: None, at_door: None, tool: None, reading: false, outside: Outside::Safe };
            self.people.insert(who, person);
            if let Some(seat) = seat {
                // Taken by someone else: stay standing beside it.
                let _ = self.sit(who, seat.ship, &seat.name);
            }
        }
        let (you, foot) = (self.people[&who].id, self.people[&who].foot);
        if let Some(Err(e)) = self.fight(|f, h| f.join(h, who, you, name, &foot)) {
            log("joining a fight", e);
            self.people.remove(&who);
            return Err(Refusal::Busy);
        }
        self.map_told.remove(&who); // they begin with nothing
        self.send(who, ToClient::Welcome { you, tick: self.tick, previews: self.previews.clone() });
        self.tend_copies();
        self.sight = self.list();
        self.look_around(who);
        self.send_starts(who);
        self.send_screen(who);
        if self.deals.is_some() {
            self.send(who, ToClient::Event(GameEvent::Deal(DealNews::Open)));
        }
        self.send_wardrobe(who, None);
        if let Some(m) = &self.making {
            for news in m.hello(who, self.tick) {
                self.send(who, ToClient::Event(GameEvent::Make(news)));
            }
        }
        self.repeat_clearance(who);
        self.shells.forget(who);
        self.pass_on_notices();
        let ctx = tl_social::Ctx::new(TxId(rand::random()), self.now);
        if let Some(Err(e)) = self.with_circles(|c, jobs, near| c.joined(jobs, near, ctx, who)) {
            log("remembering a name", e);
        }
        if let Some(t) = &mut self.tales {
            t.joined(who);
        }
        if let Some(r) = &mut self.residents {
            r.left(who);
        }
        self.pass_on_stories();
        self.with_events(|d, jobs, _, _| {
            d.events.iter_mut().for_each(|e| e.joined(jobs.content(), who));
            Ok(())
        });
        self.tell_who_is_here(who, if was_here { Coming::Again } else { Coming::Joined });
        Ok(you)
    }

    /// Where a new player stands, unless they start at the controls.
    fn first_step(&self, who: AccountId, ship: ItemId) -> Option<FootState> {
        match self.start {
            Start::Seat | Start::Flat if self.ship(ship).is_some_and(|(id, _)| self.ships[&id].in_store()) => self.arrival(who, self.stations[0].id),
            Start::Seat => None,
            Start::Flat => self.home(who, ship),
            Start::Hall | Start::Lodgings => self.arrivals(who),
            Start::Vantry(east, south) => {
                let town = scene().iter().find(|b| b.place.name == "vantry")?;
                // From well above, down to the ground.
                let high = town.out(DVec3::new(east.into(), 300.0, south.into()), DQuat::IDENTITY);
                let ground = tl_sim::ground_under(&self.world, &high, self.tick)?;
                Some(standing(&Pose { pos: high.pos + DVec3::NEG_Y * (ground.height - 0.1), ..high }))
            }
        }
    }

    /// Standing in a free spot of the flat beside a ship's hangar, if that is where the ship is.
    fn home(&self, who: AccountId, ship: ItemId) -> Option<FootState> {
        let (_, s) = self.ship(ship)?;
        let Some(pad) = self.stations[0].pad_under(&self.world, &s.pose, self.tick) else { return self.arrival(who, self.stations[0].id) };
        self.free_mark(&scene()[self.bay(0, pad)?], "flat").or_else(|| self.arrival(who, self.stations[0].id))
    }

    /// The first of a place's marks `{mark}_1` to `{mark}_4` where nobody stands.
    fn free_mark(&self, built: &Built, mark: &str) -> Option<FootState> {
        let free = |at: &Pose| !self.people.values().any(|p| p.foot.frame == at.frame && p.foot.pos.distance(at.pos) < 1.0);
        let spots = (1..=4).filter_map(|i| built.place.spawn(&format!("{mark}_{i}"))).map(|p| built.out(p.at, p.rot()));
        spots.clone().find(free).or_else(|| spots.clone().next()).map(|p| standing(&p))
    }

    /// Whether a saved place is still in the world. Outposts can be switched off again.
    fn is_there(&self, frame: FrameId) -> bool {
        !matches!(frame, FrameId::Body(id) if self.world.body(id).is_none())
    }

    /// Where someone was when they left or the server stopped, if that place is still there.
    fn remembered(&mut self, who: AccountId) -> Option<(FootState, Option<Seat>)> {
        let rows = self.jobs.ledger_mut().records(KIND_PERSON).map_err(|e| log("reading where people were", e)).ok()?;
        let (_, row) = rows.into_iter().find(|(k, _)| *k == person_key(who))?;
        let saved: SavedPerson = serde_json::from_slice(&row).map_err(|e| log("saved person unreadable", e)).ok()?;
        if let Some((ship, _)) = saved.from.and_then(|item| self.ship(item)) {
            let mut foot = standing(&Pose { frame: FrameId::Interior(ship), pos: DVec3::ZERO, rot: DQuat::IDENTITY });
            if bring_in(&mut foot, ship, &self.around()) {
                return Some((foot, None));
            }
        }
        let sound = saved.pose.pos.is_finite() && saved.pose.rot.is_finite() && saved.pose.rot.length_squared() > 0.5;
        let ship = saved.aboard.and_then(|item| self.ship(item)).map(|(id, _)| id);
        let frame = match (saved.pose.frame, ship) {
            (FrameId::Interior(_), ship) => FrameId::Interior(ship?),
            // The ship they floated beside is not known by this number any more.
            (FrameId::Beside(_), _) => return None,
            (frame, _) => frame,
        };
        let pose = Pose { frame, pos: saved.pose.pos, rot: saved.pose.rot.normalize() };
        if !sound || !self.is_there(frame) {
            return None;
        }
        let seat = ship.zip(saved.seat).map(|(ship, name)| Seat { ship, name });
        let mut foot = standing(&pose);
        // The place may have been rebuilt since, with a wall where they stood, or the land moved.
        if seat.is_none() {
            self.back_to_the_land(&mut foot);
        }
        (seat.is_some() || make_room(&mut foot, &self.around())).then_some((foot, seat))
    }

    /// The air left in their suit when they were last here.
    fn saved_suit(&mut self, who: AccountId) -> Suit {
        let rows = self.jobs.ledger_mut().records(KIND_PERSON).unwrap_or_default();
        let row = rows.into_iter().find(|(k, _)| *k == person_key(who));
        row.and_then(|(_, row)| serde_json::from_slice::<SavedPerson>(&row).ok()).and_then(|s| s.suit).unwrap_or_default()
    }

    /// None while it is not known whether the clothes they last paid for were saved: this would write over them.
    fn person_record(&self, who: AccountId) -> Option<RecordChange> {
        let p = self.people.get(&who).filter(|p| p.clothes.is_sure())?;
        let aboard = if let FrameId::Interior(ship) = p.foot.frame { self.ships.get(&ship).map(|s| s.item) } else { None };
        // Out on a spacewalk: next time they are back in the ship they left.
        let walked = match p.foot.frame {
            FrameId::Beside(ship) => Some(ship),
            _ => p.fell_from.filter(|_| p.foot.stance == Stance::Float).map(|f| f.0),
        };
        let from = walked.and_then(|ship| self.ships.get(&ship)).map(|s| s.item);
        let pose = tl_sim::taxi::ashore(&p.pose(), &self.doors.3, self.tick).unwrap_or(p.pose());
        let saved = SavedPerson { pose, aboard, seat: p.seat.as_ref().filter(|s| self.ships.contains_key(&s.ship)).map(|s| s.name.clone()), from, suit: Some(p.suit), look: p.look.and_then(|l| serde_json::to_value(l).ok()), clothes: p.clothes.bought.clone(), outfit: p.clothes.outfit.as_ref().and_then(|o| serde_json::to_value(o).ok()) };
        Some(RecordChange::put(KIND_PERSON, person_key(who), serde_json::to_vec(&saved).expect("finite numbers")))
    }

    /// Someone who dropped out on the way in has to hear again which pad is theirs.
    fn repeat_clearance(&mut self, who: AccountId) {
        let Some(FrameId::Interior(ship)) = self.people.get(&who).map(|p| p.foot.frame) else { return };
        let Some(s) = self.ships.get(&ship) else { return };
        // A ship already standing there has landed; its pad is not news.
        let elsewhere = self.stations.iter().enumerate().filter(|(i, _)| s.at != Some(*i));
        let cleared = elsewhere.map(|(_, st)| st).find_map(|st| Some((st.id, st.tower.pad(s.item)?)));
        if let Some((station, pad)) = cleared {
            self.send(who, ToClient::Event(GameEvent::Tower { station, line: TowerLine::Cleared { pad } }));
        }
    }

    /// The connection dropped. Their body stays where it is for a while.
    pub fn leave(&mut self, who: AccountId) {
        if let Some(p) = self.people.get_mut(&who) {
            p.gone = Some(Tick(self.tick.0 + LINGER));
        }
        self.tell_who_is_here(who, Coming::Lost);
        self.with_circles(|c, _, _| c.left(who));
        if let Some(t) = &mut self.tales {
            t.left(who);
        }
        if let Some(r) = &mut self.residents {
            r.left(who);
        }
    }

    /// They chose to go, so their place is free for a friend after a few seconds. Nobody gets out of a
    /// fight or away from the law like that: then their body stays as long as if the line had dropped.
    pub fn quit(&mut self, who: AccountId) {
        let at_peace = self.fight.as_ref().is_none_or(|f| f.at_peace(who, self.now, self.tick));
        if let Some(p) = self.people.get_mut(&who) {
            p.gone = Some(Tick(self.tick.0 + if at_peace { GOODBYE } else { LINGER }));
        }
        self.tell_who_is_here(who, Coming::Left);
        self.with_circles(|c, _, _| c.left(who));
        if let Some(t) = &mut self.tales {
            t.left(who);
        }
        if let Some(r) = &mut self.residents {
            r.left(who);
        }
    }

    fn send(&mut self, to: AccountId, msg: ToClient) {
        if self.people.get(&to).is_some_and(|p| p.gone.is_none()) {
            self.out.push((to, msg));
        }
    }

    /// Also to someone in another copy of this world.
    fn send_anywhere(&mut self, to: AccountId, event: GameEvent) {
        if self.abroad.contains_key(&to) {
            self.out.push((to, ToClient::Event(event)));
        } else {
            self.send(to, ToClient::Event(event));
        }
    }

    /// Friends need to know that the other got in, and where to look for them.
    fn tell_who_is_here(&mut self, who: AccountId, change: Coming) {
        let mut here: Vec<_> = self.people.iter().filter(|(_, p)| p.gone.is_none()).map(|(a, p)| (*a, p.name.clone())).collect();
        here.sort_by(|a, b| a.1.cmp(&b.1));
        let Some(p) = self.people.get(&who).filter(|_| here.len() <= SMALL) else { return };
        let (about, name) = (p.id, p.name.clone());
        let hangar = |a: AccountId| self.ships.values().filter(|s| s.owner == a).find_map(|s| self.stations[0].pad_under(&self.world, &s.state.pose, self.tick));
        let players: Vec<_> = here.iter().map(|(a, name)| (*a, Present { name: name.clone(), hangar: hangar(*a) })).collect();
        for (a, _) in here.into_iter().filter(|(a, _)| change != Coming::Again || *a == who) {
            // Nobody hears from this that someone who blocked them is here.
            if self.blocked(a, who) {
                continue;
            }
            let players = players.iter().filter(|(b, _)| !self.blocked(a, *b)).map(|(_, p)| p.clone()).collect();
            self.send(a, ToClient::Event(GameEvent::Here { about, name: name.clone(), change, players }));
        }
    }

    /// To everyone who has been told about `about`.
    fn send_seen(&mut self, about: EntityId, event: GameEvent) {
        let to: Vec<_> = self.people.iter().filter(|(_, p)| p.known.binary_search(&about).is_ok()).map(|(a, _)| *a).collect();
        for a in to {
            self.send(a, ToClient::Event(event.clone()));
        }
    }

    // Requests

    /// Does what a player asks, or says why not. The same `tx` always names the same request.
    pub fn request(&mut self, who: AccountId, tx: TxId, action: Action) -> Result<(), Refusal> {
        if !self.people.contains_key(&who) {
            return Err(Refusal::Gone);
        }
        let ctx = Ctx::new(tx, self.now);
        let hands = matches!(action, Action::Interact { .. } | Action::PickUp { .. } | Action::Place { .. } | Action::PlotBurn { .. } | Action::FlyAlong { .. } | Action::Clothes(ClothesAction::Browse { .. } | ClothesAction::Buy { .. }));
        if hands && self.fight.as_ref().is_some_and(|f| !f.may_act(who, self.tick)) {
            return Err(Refusal::NotAllowed);
        }
        let result = match action {
            // A mentor does not search the pack of a student who died.
            Action::Fight(tl_core::fight::FightAction::Search { who: pack } | tl_core::fight::FightAction::Move { from: tl_core::fight::Nook::Pile(pack), .. }) if self.fight.as_ref().and_then(|f| f.pack_of(pack)).is_some_and(|owner| !self.may_take(who, owner)) => Err(Refusal::NotAllowed),
            Action::Fight(tl_core::fight::FightAction::Stop { who: on }) => {
                let hot = self.people.iter().find(|(_, p)| p.id == on).map(|(w, _)| self.hot_goods(*w, false)).unwrap_or_default();
                self.fight(|f, h| f.stop_over_goods(h, who, tx, on, hot)).unwrap_or(Err(Refusal::Invalid))
            }
            Action::Fight(tl_core::fight::FightAction::Borrow { model }) => self.borrow_patrol(who, &model),
            Action::Fight(a) => self.fight(|f, h| f.ask(h, who, tx, a)).unwrap_or(Err(Refusal::Invalid)),
            Action::PlotBurn { to } => self.plot(who, to),
            Action::FlyAlong { with } => self.fly_along(who, with),
            Action::PlotWick { to } => self.plot_wick(who, to),
            Action::Damp { on } => self.set_damper(who, on),
            Action::Interact { target, point } if self.rovers.as_ref().is_some_and(|r| r.has(target)) => self.use_rover(who, target, &point),
            Action::Interact { target, point } if point.starts_with("seat_") => self.take_seat(who, target, &point),
            Action::LeaveSeat => self.leave_seat(who),
            Action::Helmet { on } => {
                let worn = self.people.get_mut(&who).is_some_and(|p| p.suit.wear(on));
                if worn { Ok(()) } else { Err(Refusal::NotAllowed) }
            }
            Action::ListJobs => {
                self.send_screen(who);
                Ok(())
            }
            Action::AcceptJob { offer } => self.job_call(who).and_then(|()| self.take_job(who, ctx, offer)),
            Action::AbandonJob { job } => self.job_call(who).and_then(|()| done("abandon", self.jobs.abandon(ctx, who, job))),
            Action::HailTower { station } => self.hail(who, station),
            Action::Deal(ask) => self.deal(who, ctx, ask),
            Action::BringBack => self.ask_back(who),
            Action::Ships(ask) => self.ask_ships(who, ask),
            Action::Say { text, .. } if self.fleet.is_some() && text.split_whitespace().next() == Some(fleet::COMMAND) => {
                let mut words = text.split_whitespace().skip(1);
                let (model, fly) = (words.next().unwrap_or_default(), words.next() == Some(fleet::FLY));
                self.job_call(who).and_then(|()| self.lend(who, model, fly))
            }
            Action::Test(ask) => self.test_ask(who, ctx, ask),
            Action::Look(look) => self.change_look(who, tx, look),
            Action::Clothes(ask) => self.clothes_ask(who, tx, ask),
            Action::Make(ask) => self.make(who, ctx, ask),
            Action::Social(ask) => self.social(who, tx, ask),
            Action::Story(ask) => self.story(who, ctx, ask),
            Action::Greet(whom) => self.greet(who, whom),
            Action::Begin { start } => self.begin(who, ctx, &start),
            Action::Say { channel, text } => self.say(who, channel, text.trim()),
            Action::Combat(bytes) => self.combat_ask(who, tx, &bytes),
            Action::Interact { target, point } if self.is_combat_panel(target, &point) => self.use_panel(who, target, &point),
            Action::Interact { target, point } if point.starts_with("ladder_") => self.take_ladder(who, target, &point),
            Action::Interact { target, point } if self.ships.contains_key(&target) => {
                match tl_systems::HullJob::named(&point) {
                    Some(what) => self.mend_outside(who, target, what),
                    None => self.use_ship_door(who, target, &point),
                }
            }
            Action::Interact { target, point } if self.vault.as_ref().is_some_and(|v| v.has(self.building(target), &point)) => self.use_vault(who, &point),
            Action::Interact { target, point } if self.is_freight_desk(target, &point) => self.book_freight(who, target, &point),
            Action::Interact { target, point } if notices::tells(&point) => self.read_notice(who, target, &point),
            Action::Interact { target, point } if point.starts_with(taxis::NAMED) => self.use_taxi(who, tx, target, &point),
            Action::Interact { target, point } => self.use_point(who, target, &point),
            // Let go of out here, a crate would be gone for good.
            Action::Place { .. } if self.people.get(&who).is_some_and(|p| matches!(p.foot.frame, FrameId::Beside(_))) => Err(Refusal::NotAllowed),
            Action::PickUp { .. } | Action::Place { .. } if self.crates_lost => Err(Refusal::Busy),
            Action::PickUp { .. } if self.part_in_hands(who).is_some() => Err(Refusal::Busy),
            Action::PickUp { item } => self.with_crates(|w, jobs, near, _| w.pick_up(jobs, near, ctx, who, item)).map_err(|e| refusal("pick up", e)),
            Action::Place { pose, strap } => {
                let beds = self.beds_for(who);
                self.with_crates(|w, jobs, near, _| w.place(jobs, near, ctx, who, pose, strap, &beds)).map_err(|e| refusal("place", e))
            }
        };
        self.pass_on_notices();
        result
    }

    /// Takes the price of a tow, or what there is of it. Someone with nothing leaves nothing in the save.
    fn fee(&mut self, who: AccountId, price: i64, what: &str) {
        if self.jobs.ledger().credits(who) == 0 {
            return;
        }
        if let Err(e) = self.jobs.fine(Ctx::new(TxId(rand::random()), self.now), who, price) {
            log(what, e);
        }
    }

    fn job_call(&mut self, who: AccountId) -> Result<(), Refusal> {
        let p = self.people.get_mut(&who).ok_or(Refusal::Gone)?;
        one_more(&mut p.job_calls, JOB_CALLS, self.tick)
    }
    fn desk_call(&mut self, who: AccountId) -> Result<(), Refusal> {
        let p = self.people.get_mut(&who).ok_or(Refusal::Gone)?;
        one_more(&mut p.desk_calls, DESK_CALLS, self.tick)
    }

    fn take_job(&mut self, who: AccountId, ctx: Ctx, offer: u64) -> Result<(), Refusal> {
        // Refused before a deposit is held for a load that can never go aboard.
        let wanted = self.jobs.offers(who).into_iter().find(|o| o.id == offer).map(|o| o.def);
        if wanted.as_ref().is_some_and(|d| self.too_small(who, d).is_some()) {
            return Err(Refusal::NoSpace);
        }
        if wanted.is_some_and(|d| self.too_late(who, &d).is_some()) {
            return Err(Refusal::TooFar);
        }
        let (own, others) = self.shares(who, offer);
        done("accept", self.jobs.accept(ctx, who, offer, own, &others))?;
        // Taken while already at the controls: nobody will sit down to say which ship it is for.
        let seat = self.people.get(&who).and_then(|p| p.seat.as_ref()).filter(|s| s.name == PILOT);
        if let Some(ship) = seat.and_then(|s| self.ships.get(&s.ship)).map(|s| s.item) {
            self.report(Fact::Sat { who, ship });
        }
        Ok(())
    }

    fn take_seat(&mut self, who: AccountId, ship: EntityId, name: &str) -> Result<(), Refusal> {
        let person = &self.people[&who];
        if person.foot.frame != FrameId::Interior(ship) {
            return Err(Refusal::TooFar);
        }
        let place = self.cabin(ship).and_then(|c| c.seat(name)).ok_or(Refusal::Invalid)?.pos;
        if !Cabin::in_reach(person.foot.pos, place) {
            return Err(Refusal::TooFar);
        }
        if self.hands_full(who) {
            return Err(Refusal::Busy);
        }
        let from = (person.foot.stance != Stance::Float).then_some(person.foot.pos);
        let seated = person.seat.is_some();
        self.sit(who, ship, name)?;
        if let Some(p) = self.people.get_mut(&who).filter(|_| !seated) {
            p.back = from;
        }
        Ok(())
    }

    fn sit(&mut self, who: AccountId, ship: EntityId, name: &str) -> Result<(), Refusal> {
        let seat = Seat { ship, name: name.into() };
        let Some(s) = self.ships.get(&ship) else { return Err(Refusal::Gone) };
        let item = s.item;
        let pose = cabin(&s.model).and_then(|c| seat_pose(c, name, ship)).ok_or(Refusal::Invalid)?;
        if !self.prize_seat(ship)? && name == PILOT && !self.may_fly(who, s.owner) && !self.must_fly(who, ship) {
            return Err(Refusal::NotAllowed);
        }
        if self.people.iter().any(|(a, p)| *a != who && p.seat.as_ref() == Some(&seat)) {
            return Err(Refusal::Busy);
        }
        let p = self.people.get_mut(&who).ok_or(Refusal::Gone)?;
        if p.seat.as_ref() == Some(&seat) {
            return Ok(());
        }
        if p.seat.is_some() {
            return Err(Refusal::Busy);
        }
        tl_foot::sit(&mut p.foot, pose);
        p.seat = Some(seat);
        let id = p.id;
        self.send_seen(id, GameEvent::Seated { who: id, ship, seat: name.into() });
        if name == PILOT {
            self.ships.get_mut(&ship).expect("found above").pilot = Some(who);
            self.report(Fact::Sat { who, ship: item });
            self.take_prize(who, ship);
        }
        Ok(())
    }

    fn leave_seat(&mut self, who: AccountId) -> Result<(), Refusal> {
        let p = self.people.get(&who).ok_or(Refusal::Gone)?;
        let seat = p.seat.clone().ok_or(Refusal::Invalid)?;
        if self.rovers.as_ref().is_some_and(|r| r.has(seat.ship)) {
            return self.get_out(who, &seat);
        }
        let mut foot = p.foot;
        // Shut in, by a crate say: out by another seat.
        if !tl_sim::leave_seat(&mut foot, &self.around(), p.back) && !bring_in(&mut foot, seat.ship, &self.around()) {
            return Err(Refusal::NoSpace);
        }
        if let Some(p) = self.people.get_mut(&who) {
            p.foot = foot;
        }
        self.empty_seat(who);
        Ok(())
    }

    /// Someone is no longer in their seat, wherever they are now.
    fn empty_seat(&mut self, who: AccountId) {
        let Some(p) = self.people.get_mut(&who) else { return };
        let Some(seat) = p.seat.take() else { return };
        (p.back, p.foot.stance) = (None, if p.foot.stance == Stance::Seated { Stance::Stand } else { p.foot.stance });
        let id = p.id;
        if seat.name == PILOT {
            if let Some(s) = self.ships.get_mut(&seat.ship) {
                s.levers = coasting(&s.levers);
            }
        }
        self.send_seen(id, GameEvent::LeftSeat { who: id, ship: seat.ship, seat: seat.name });
    }

    /// The ship this player is flying.
    fn flying(&self, who: AccountId) -> Option<EntityId> {
        self.people.get(&who)?.seat.as_ref().filter(|s| s.name == PILOT).map(|s| s.ship)
    }

    fn plot(&mut self, who: AccountId, to: Option<u16>) -> Result<(), Refusal> {
        // Oru has one port, so that is where people going there want to be.
        self.plot_over(who, to.map(|to| if to == body::ORU { body::VANTRY } else { to }), None)
    }

    /// Plots a burn that ends over a base, and has "Land for me" go there. Already at its moon, only that.
    fn head_for(&mut self, who: AccountId, base: u64) -> Result<(), Refusal> {
        let ship = self.flying(who).ok_or(Refusal::NotAllowed)?;
        let (moon, at) = self.making.as_ref().and_then(|m| m.homes()).ok_or(Refusal::Invalid)?.way_to(base, who)?;
        let s = self.ships.get(&ship).ok_or(Refusal::Gone)?;
        if pad_frame(&self.world, &s.state.pose, self.tick) == Some(FrameId::Body(moon)) {
            if s.state.burn.is_some_and(|b| b.elapsed.is_some()) {
                return Err(Refusal::Busy);
            }
            self.plot_over(who, None, None)?;
        } else {
            self.plot_over(who, Some(moon), Some(at))?;
        }
        if let Some(s) = self.ships.get_mut(&ship) {
            s.bound = Some(base);
        }
        Ok(())
    }

    fn plot_over(&mut self, who: AccountId, to: Option<u16>, over: Option<DVec3>) -> Result<(), Refusal> {
        let ship = self.flying(who).ok_or(Refusal::NotAllowed)?;
        let s = self.ships.get_mut(&ship).ok_or(Refusal::Gone)?;
        if let Some(w) = &mut self.wicks {
            w.clear(ship); // one course at a time
        }
        let Some(to) = to else {
            clear_burn(&mut s.state);
            s.bound = None;
            self.part_from(ship);
            return Ok(());
        };
        if s.state.burn.is_some_and(|b| b.elapsed.is_some()) {
            return Err(Refusal::Busy); // drop out first
        }
        if s.state.held {
            return Err(Refusal::Busy); // push off first: plotting takes her out of the station's frame
        }
        self.plot_ship(ship, to, over)?;
        if let Some(s) = self.ships.get_mut(&ship) {
            s.bound = None;
        }
        self.part_from(ship);
        Ok(())
    }

    /// The second burn of a course that goes round a moon, as soon as the first is over.
    fn go_round(&mut self, ship: EntityId) {
        if self.goes_round_beside(ship) {
            return;
        }
        let Some(s) = self.ships.get_mut(&ship).filter(|s| s.onward.is_some() && s.state.burn.is_none()) else { return };
        let Some((to, over, round)) = s.onward.take() else { return };
        if is_round(&self.world, &s.state, round, self.tick) {
            _ = self.plot_ship(ship, to, over); // without fuel for it the pilot sees that there is no course
        }
    }

    /// The places over `to` that other ships have been given.
    fn lanes_taken(&self, ship: EntityId, to: u16) -> Vec<u64> {
        let now = self.tick.0;
        self.ships.iter().filter(|(id, _)| **id != ship).filter_map(|(_, o)| o.lane.filter(|l| l.0 == to && (l.2 > now || o.state.burn.is_some())).map(|l| l.1)).collect()
    }

    fn plot_ship(&mut self, ship: EntityId, to: u16, over: Option<DVec3>) -> Result<(), Refusal> {
        let now = self.tick.0;
        let taken = self.lanes_taken(ship, to);
        let lane = (0..).find(|n| !taken.contains(n)).unwrap_or(0);
        // Those who go along set the pace too.
        let speed = self.pace(ship);
        let s = self.ships.get_mut(&ship).ok_or(Refusal::Gone)?;
        let mut spec = self.specs[&s.model].clone();
        spec.drive.speed = speed;
        let course = plot_course(&self.world, &mut s.state, &spec, to, over, lane, self.tick).map_err(|e| match e {
            PlotError::TooClose => Refusal::Invalid,
            PlotError::Blocked(_) => Refusal::NoSpace,
            PlotError::NotEnoughFuel => Refusal::NotAllowed,
        })?;
        s.onward = course.round.map(|r| (to, over, r));
        let takes = course.seconds + LANE_CLEAR;
        s.lane = Some((to, lane, now + (takes * f64::from(tl_core::TICK_HZ)) as u64));
        s.course = Some(shell::Plotted { to, over, seconds: course.seconds, across: course.across, speed });
        if self.keep_clear_of_nets(ship) {
            self.tells.push((tl_combat::To::Crew(ship), tl_combat::Tell::RoundNet { ship }));
        }
        self.regroup(ship);
        Ok(())
    }

    fn plot_wick(&mut self, who: AccountId, to: Option<u16>) -> Result<(), Refusal> {
        let wicks = self.wicks.as_mut().ok_or(Refusal::Invalid)?;
        let ship = self.people.get(&who).and_then(|p| p.seat.as_ref()).filter(|s| s.name == PILOT).ok_or(Refusal::NotAllowed)?.ship;
        let s = self.ships.get_mut(&ship).ok_or(Refusal::Gone)?;
        let Some(to) = to else {
            wicks.clear(ship);
            return Ok(());
        };
        if s.state.burn.is_some_and(|b| b.elapsed.is_some()) {
            return Err(Refusal::Busy); // drop out first
        }
        if s.state.held {
            return Err(Refusal::Busy); // as for a burn: push off first
        }
        let plotted = wicks.plot(&self.world, ship, &mut s.state, &self.specs[&s.model], to, self.tick).ok_or(Refusal::Invalid)?;
        plotted.map_err(|e| match e {
            wick::PlotError::TooClose => Refusal::Invalid,
            wick::PlotError::Blocked(_) => Refusal::NoSpace,
            wick::PlotError::NotEnoughGlass => Refusal::NotAllowed,
        })?;
        s.state.landing = None; // it is off somewhere else
        self.part_from(ship);
        self.damper_off(ship);
        Ok(())
    }

    /// Tells those who can see the ship, and leaves the ember of one that has gone.
    fn wick_news(&mut self, ship: EntityId, what: wick::Event) {
        let (news, ember) = match what {
            wick::Event::Crossed(e) => (WickNews::Crossed, Some(e)),
            wick::Event::Short(e) => (WickNews::Short, Some(e)),
            wick::Event::Snuffed(Some(wick::Trouble::Damped)) => (WickNews::Damped, None),
            wick::Event::Snuffed(_) => (WickNews::Snuffed, None),
        };
        self.send_seen(ship, GameEvent::Wick { ship, news });
        if matches!(news, WickNews::Short | WickNews::Damped) {
            self.blame_dampers(ship);
        }
        let Some(ember) = ember else { return };
        let (id, tick) = (self.new_id(), self.tick);
        let Some(s) = self.ships.get_mut(&ship) else {
            // A raider's. They are wanted, every one, so theirs burns as long as it does for the wanted.
            if let Some(w) = &mut self.wicks {
                w.leave_ember(id, ember, AccountId(0), true, tick);
            }
            return;
        };
        s.state.landing = None; // the pad is a long way behind
        if let Some(w) = &mut self.wicks {
            // Nobody is wanted until the law is switched on.
            let wanted = self.fight.as_ref().is_some_and(|f| f.is_wanted(s.pilot.unwrap_or(s.owner)));
            w.leave_ember(id, ember, s.owner, wanted, tick);
        }
        // It does for a job what a long burn does.
        let item = s.item;
        if news == WickNews::Crossed {
            self.report(Fact::Burning { ship: item });
        }
    }

    /// Tells people which embers they have come close enough to read, and puts out old ones.
    fn tend_embers(&mut self) {
        let Some(w) = &mut self.wicks else { return };
        w.fade(self.tick);
        if w.embers().next().is_none() {
            return;
        }
        let here: Vec<_> = self.people.iter().filter(|(_, p)| p.gone.is_none()).map(|(a, p)| (*a, self.in_system(&p.pose()))).collect();
        for (who, at) in here {
            for (ember, e) in self.wicks.as_mut().map_or(Vec::new(), |w| w.read(who, at)) {
                let to = self.world.nearest_body(e.to, self.tick).unwrap_or(body::TAMBER);
                self.send(who, ToClient::Event(GameEvent::EmberRead { ember, to }));
            }
        }
    }

    fn hail(&mut self, who: AccountId, station: u16) -> Result<(), Refusal> {
        let i = self.stations.iter().position(|s| s.id == station).ok_or(Refusal::Invalid)?;
        let flying = self.flying(who);
        // A wreck, or one that a borrower left somewhere, needs a tow, wherever it is and whichever port is asked.
        let wreck = |id: &EntityId| self.ships[id].state.hull <= 0.0;
        if let Some(id) = flying.filter(wreck).or_else(|| self.own_ships(who).find(|id| flying.is_none() && (wreck(id) || self.left_by_another(*id)))) {
            return self.tow(who, id);
        }
        let ship = flying.ok_or(Refusal::NotAllowed)?;
        let item = self.ships[&ship].item;
        if !self.stations[i].takes(&self.specs[&self.ships[&ship].model]) {
            return Err(Refusal::NoSpace);
        }
        let spec = &self.specs[&self.ships[&ship].model];
        let mut need = self.stations[i].need(spec, false);
        // One that cannot hold itself up comes in on its wings, which takes a pad without walls.
        let st = &self.ships[&ship].state;
        let limps = st.condition.lift < 0.5 || st.fuel + st.reserve < spec.fuel_capacity * LOW;
        need.open = limps && self.stations[i].has_open(spec);
        let line = self.stations[i].tower.hail_for(item, need, self.now);
        self.tower_says(i, ship, line);
        Ok(())
    }

    fn own_ships(&self, who: AccountId) -> impl Iterator<Item = EntityId> + '_ {
        self.ships.iter().filter(move |(_, s)| s.owner == who && !s.lent).map(|(id, _)| *id)
    }

    /// Tells those on foot where they left their ship.
    fn tell_own_ships(&mut self) {
        let place = |p: &Pose| match p.frame {
            FrameId::Interior(ship) | FrameId::Beside(ship) => self.ships.get(&ship).map(|s| p.out_of(&s.state.pose)),
            _ => Some(*p),
        };
        let still = Velocity::default();
        let mut news = Vec::new();
        for (who, _) in self.people.iter().filter(|(_, p)| p.gone.is_none() && p.seat.is_none()) {
            let Some(me) = place(&self.people[who].foot.pose()) else { continue };
            let far = |id: &EntityId| Some(self.world.change_frame(&self.ships[id].state.pose, &still, me.frame, self.tick)?.0.pos.distance(me.pos));
            let nearest = self.own_ships(*who).filter_map(|id| Some((id, far(&id)?))).min_by(|a, b| a.1.total_cmp(&b.1));
            if let Some((ship, _)) = nearest {
                let s = &self.ships[&ship];
                news.push((*who, GameEvent::OwnShip { ship, model: s.model.clone(), pose: s.state.pose }));
            }
        }
        for (who, event) in news {
            self.send(who, ToClient::Event(event));
        }
    }

    /// Tells everybody how things are at the places on the map. Of strangers it says only about how many there
    /// are, in fives, and only where there is law.
    fn tell_map(&mut self) {
        let mut heads: HashMap<u16, u16> = HashMap::new();
        for p in self.people.values().filter(|p| p.gone.is_none()) {
            let at = crate::work::Around::outside(&self.near(), &p.pose());
            let FrameId::Body(mut b) = at.frame else { continue };
            // A ship on the city's pads is measured from the moon.
            let city = self.world.change_frame(&at, &Velocity::default(), FrameId::Body(body::VANTRY), self.tick);
            if b == body::ORU && city.is_some_and(|(p, _)| p.pos.length() < IN_TOWN) {
                b = body::VANTRY;
            }
            if !Fight::is_lawful(b) {
                continue;
            }
            let b = if b == body::CORRIN_RIM { body::CORRIN } else { b };
            *heads.entry(b).or_default() += 1;
            // Those in a town are also on its moon.
            if let Some(FrameId::Body(moon)) = self.world.anchor(b).map(|a| a.frame) {
                *heads.entry(moon).or_default() += 1;
            }
        }
        let now = self.now as i64;
        let mut all = Vec::new();
        for b in self.world.bodies().iter().filter(|b| matches!(b.kind, BodyKind::Moon | BodyKind::Station) && b.id != body::CORRIN_RIM || b.id == body::VANTRY) {
            let law = self.fight.as_mut().map(|f| f.watched(b.id, now));
            let people = heads.get(&b.id).map_or(0, |n| n / CROWD * CROWD);
            if people > 0 || law.is_some() {
                all.push(PlaceNow { body: b.id, people, law });
            }
        }
        self.map_told.retain(|who, _| self.people.get(who).is_some_and(|p| p.gone.is_none()));
        let online: Vec<_> = self.people.iter().filter(|(_, p)| p.gone.is_none()).map(|(a, _)| *a).collect();
        for who in online {
            if self.map_told.get(&who).map_or(&[][..], Vec::as_slice) != all {
                self.map_told.insert(who, all.clone());
                self.send(who, ToClient::Event(GameEvent::Map(all.clone())));
            }
        }
    }

    /// The port nearest to a ship, and how far.
    fn nearest_port(&self, pose: &Pose) -> Option<(usize, f64)> {
        let far = self.stations.iter().enumerate().filter_map(|(i, s)| Some((i, s.nearest(&self.world, pose, self.tick)?.1)));
        far.min_by(|a, b| a.1.total_cmp(&b.1))
    }

    /// Whether a ship may be towed: it is wrecked, has no fuel, was left somewhere by a borrower, or stands
    /// still by a port or an outpost, where it could be stuck.
    fn needs_tow(&self, id: EntityId) -> bool {
        let s = &self.ships[&id].state;
        if s.hull <= 0.0 || s.fuel <= 0.0 || self.left_by_another(id) {
            return true;
        }
        if self.by_an_outpost(s) {
            return true;
        }
        let Some((i, far)) = self.nearest_port(&s.pose) else { return false };
        let slow = self.world.change_frame(&s.pose, &s.vel, FrameId::Body(self.stations[i].id), self.tick).is_some_and(|(_, v)| v.linear.length() < STILL);
        far < TOW_STUCK && slow && s.burn.is_none_or(|b| b.elapsed.is_none())
    }

    fn ask_for_tow(&mut self, who: AccountId) -> Result<(), Refusal> {
        let mut own: Vec<_> = self.flying(who).into_iter().chain(self.own_ships(who)).collect();
        own.sort_by_key(|id| self.ships[id].state.hull > 0.0);
        let id = own.iter().copied().find(|id| self.needs_tow(*id)).ok_or(if own.is_empty() { Refusal::Gone } else { Refusal::NotAllowed })?;
        self.tow(who, id)
    }

    /// Puts a ship on a pad at the nearest port, or at home, patched up enough to fly. Everyone and
    /// everything aboard comes along.
    fn tow(&mut self, who: AccountId, id: EntityId) -> Result<(), Refusal> {
        let s = self.ships.get(&id).ok_or(Refusal::Gone)?;
        if s.lent {
            return Err(Refusal::NotAllowed); // another can be borrowed where they stand
        }
        self.job_call(who)?;
        let s = self.ships.get(&id).ok_or(Refusal::Gone)?;
        let (item, model, was_at) = (s.item, s.model.clone(), s.at);
        let spec = &self.specs[&model];
        let near = self.nearest_port(&s.state.pose).filter(|n| n.1 < TOW_NEAR).map(|n| n.0);
        // Further out she goes on to where her job does, if home is further.
        let far = |i: usize| self.stations[i].nearest(&self.world, &s.state.pose, self.tick).map_or(f64::MAX, |n| n.1);
        let bound = self.jobs.bound_for(item).filter_map(|key| self.stations.iter().position(|s| s.key == key)).find(|i| far(*i) < far(0));
        let spot = near.into_iter().chain(bound).chain([0]).find_map(|i| Some((i, self.stand_on(i, item, spec)?)));
        if spot.is_none() && s.in_store() {
            return Err(Refusal::NoSpace); // it is safe where it is
        }
        let (station, pose) = spot.unwrap_or_else(|| (0, self.berth_outside(spec)));
        let mut state = ShipState::new(pose, spec);
        // Weight on its legs: only just touching, a light ship would hang there on its thrusters.
        state.pose.pos -= pose.up() * 0.05;
        state.hull = s.state.hull.max(PATCHED);
        state.fuel = s.state.fuel.max(spec.fuel_capacity * TRIP_FUEL);
        // The fuel costs what it does at a pump, or running dry would be the cheapest way to fill up.
        let fee = TOW_FEE + ((state.fuel - s.state.fuel) / spec.fuel_capacity * rescue::TANK).ceil() as i64;
        state.cargo = s.state.cargo;
        let pad = self.stations[station].pad_under(&self.world, &pose, self.tick);

        for st in &mut self.stations {
            st.tower.left(item);
        }
        if let Some(i) = was_at.filter(|i| pad.is_none() || *i != station) {
            self.report(Fact::Left { ship: item, station: self.stations[i].key });
        }
        // With ship combat on, the insides decide what the hull is worth, and would wreck it again.
        if let Some(c) = self.combat.as_mut().filter(|c| c.systems(id).is_some_and(|(s, _)| s.hull <= 0.0)) {
            c.renew(id);
            if let Some(s) = c.systems_mut(id) {
                s.hull *= PATCHED;
            }
        }
        let s = self.ships.get_mut(&id).expect("just seen");
        s.levers = PilotInput { mode: state.visible.mode, gear_down: true, ..PilotInput::default() };
        s.state = state;
        s.at = pad.map(|_| station);
        s.was.down = pad.is_some();
        (s.excused, s.waiting, s.stowed) = (false, None, None);
        // Moved first and paid for after: a server that dies between the two costs nobody anything.
        self.record_place(id, pad.map(|_| station));
        self.fee(who, fee, "tow fee");
        if let Some(pad) = pad {
            self.stations[station].park(item, pad);
            self.main_door(station, pad, false);
            self.tower_says(station, id, TowerLine::Landed);
            self.report(Fact::Landed { ship: item, station: self.stations[station].key });
        }
        Ok(())
    }

    /// Ships whose hangar door is now fully open are told to go.
    fn let_out(&mut self) {
        let ready: Vec<_> = self.ships.iter().filter_map(|(id, s)| Some((*id, s.at?, s.waiting?))).filter(|(_, i, pad)| self.door_open(*i, *pad)).collect();
        for (id, station, pad) in ready {
            self.tower_says(station, id, TowerLine::Cleared { pad });
        }
    }

    /// Whether a pad has no hangar door, or one that is fully open.
    fn door_open(&self, station: usize, pad: u16) -> bool {
        let Some(i) = self.bay(station, pad) else { return true };
        let b = &scene()[i];
        b.place.point(MAIN_DOOR).is_none_or(|p| b.place.leaves(p).all(|l| self.doors.0[i].open(&l.name) >= 1.0))
    }

    fn tower_says(&mut self, station: usize, ship: EntityId, line: TowerLine) {
        let (id, key) = (self.stations[station].id, self.stations[station].key);
        let Some(s) = self.ships.get_mut(&ship) else { return };
        let item = s.item;
        s.queued = matches!(line, TowerLine::Queue { .. }).then_some(station);
        if let TowerLine::Cleared { pad } = line {
            self.main_door(station, pad, true);
            let shut = !self.door_open(station, pad);
            let Some(s) = self.ships.get_mut(&ship) else { return };
            s.waiting = (shut && s.at == Some(station)).then_some(pad);
            if s.waiting.is_some() {
                return; // `let_out` tells them when the way is clear
            }
            self.show_pad(station, ship, pad);
            self.report(Fact::Cleared { ship: item, station: key });
        }
        let crew: Vec<_> = self.people.iter().filter(|(_, p)| p.foot.frame == FrameId::Interior(ship)).map(|(a, _)| *a).collect();
        for who in crew {
            self.send(who, ToClient::Event(GameEvent::Tower { station: id, line }));
        }
    }

    /// Tells the autopilot where the pad is. Too far away that waits, and is tried again each second.
    fn show_pad(&mut self, station: usize, ship: EntityId, pad: u16) {
        let Some(s) = self.ships.get_mut(&ship) else { return };
        let plotted = self.wicks.as_ref().and_then(|w| w.get(ship)).is_some_and(|f| f.wick.crossing.is_some());
        let st = &self.stations[station];
        // A ship already standing here is cleared to go, not to land. One that has only just pushed
        // off from a port may want to go back.
        if plotted || s.at == Some(station) && st.port(pad).is_none() {
            return;
        }
        if st.port(pad).is_some() {
            st.point_out(pad, &mut s.state, &self.specs[&s.model]);
            return;
        }
        let shown = st.target(pad).is_some_and(|to| give_pad(&self.world, &mut s.state, to, st.target_frame(), self.tick));
        if !shown {
            s.state.landing = None;
        }
    }

    /// For ships that were cleared from far off, or that plotted a way elsewhere and thought again.
    fn show_pads(&mut self) {
        let lost = self.ships.iter().filter(|(_, s)| s.state.landing.is_none() && s.state.docking.is_none() && !s.state.is_down());
        let found = lost.filter_map(|(id, s)| {
            let mut all = self.stations.iter().enumerate().filter(|(i, _)| s.at != Some(*i));
            all.find_map(|(i, st)| Some((i, *id, st.tower.pad(s.item)?)))
        });
        for (station, ship, pad) in found.collect::<Vec<_>>() {
            self.show_pad(station, ship, pad);
        }
    }

    fn say(&mut self, who: AccountId, channel: Channel, text: &str) -> Result<(), Refusal> {
        if text.trim().eq_ignore_ascii_case(TOW_WORD) {
            return self.ask_for_tow(who);
        }
        if bring_back::WORDS.iter().any(|w| text.trim().eq_ignore_ascii_case(w)) {
            return self.ask_back(who);
        }
        let me = &self.people[&who];
        let (id, here) = (me.id, self.in_system(&me.pose()));
        let to: Vec<_> = match channel {
            Channel::Nearby => self.people.iter().filter(|(a, p)| self.in_system(&p.pose()).distance(here) < HEAR && !self.copies.apart(who, **a)).map(|(a, _)| *a).collect(),
            Channel::Radio(_) => self.people.keys().copied().collect(),
            Channel::Party if self.circles.is_some() => self.crew(who),
            Channel::Party => return Err(Refusal::Invalid),
        };
        let to: Vec<_> = to.into_iter().filter(|a| !self.blocked(who, *a)).collect();
        if channel == Channel::Party {
            self.say_abroad(who, &to, text);
        }
        for a in to {
            self.send(a, ToClient::Event(GameEvent::Said { who: id, channel, text: text.into() }));
        }
        Ok(())
    }

    // Ships on loan

    /// Puts a ship of this model on open ground, and this player at its door. It replaces the one
    /// they had, and `fly` puts them at its controls instead. An unknown name is answered with the
    /// ones there are.
    fn lend(&mut self, who: AccountId, model: &str, fly: bool) -> Result<(), Refusal> {
        let Some((spec, cabin)) = self.specs.get(model).zip(cabin(model)) else {
            let mut names: Vec<_> = self.specs.keys().map(String::as_str).collect();
            names.sort_unstable();
            let text = format!("{} and one of: {}", fleet::COMMAND, names.join(", "));
            let id = self.people[&who].id;
            self.send(who, ToClient::Event(GameEvent::Said { who: id, channel: Channel::Nearby, text }));
            return Ok(());
        };
        let old = self.fleet.as_ref().and_then(|f| f.0.get(&who)).copied();
        let aboard = |p: &Person| old.is_some_and(|o| p.foot.frame == FrameId::Interior(o));
        if self.hands_full(who) || self.people.iter().any(|(a, p)| *a != who && aboard(p)) {
            return Err(Refusal::Busy);
        }
        let others = self.ships.iter().filter(|(id, s)| Some(**id) != old && !s.in_store());
        let taken: Vec<_> = others.map(|(_, s)| (s.state.pose, fleet::reach(&self.specs[&s.model]))).collect();
        let pose = fleet::spot(&self.world, self.tick, spec, cabin, &taken).ok_or(Refusal::NoSpace)?;
        let step = fleet::doorstep(cabin).ok_or(Refusal::Invalid)?;
        let step = Pose { frame: pose.frame, pos: pose.pos + pose.rot * (step.pos + DVec3::Y * 0.1), rot: pose.rot * step.rot };
        let mut state = ShipState::new(pose, spec);
        state.visible.mode = FlightMode::Air; // which is how to leave from here
        // The view turns by the change in these, or they would face some other way.
        let looked = self.people.get(&who).map(|p| (p.foot.last_input_yaw, p.foot.last_input_pitch));
        self.move_person(who, step);
        if let (Some(p), Some(looked)) = (self.people.get_mut(&who), looked) {
            (p.foot.last_input_yaw, p.foot.last_input_pitch) = looked;
        }
        if let Some(old) = old {
            self.end_loan(old);
        }
        let id = self.new_id();
        if let Some(w) = &mut self.wicks {
            w.lend(id, fleet::item(who, id), model);
        }
        let levers = PilotInput { mode: state.visible.mode, gear_down: true, ..PilotInput::default() };
        let ship = Ship {
            item: fleet::item(who, id),
            owner: who,
            model: model.into(),
            state,
            levers,
            at: None,
            was: Was { down: true, ..Was::default() },
            doors: CabinDoors::default(),
            air: airlock::filled(model, &[]),
            lane: None,
            bound: None,
            onward: None,
            course: None,
            along: None,
            excused: true,
            lent: true,
            prize: false,
            pilot: None,
            waiting: None,
            queued: None,
            stowed: None,
        };
        self.ships.insert(id, ship);
        if let Some(f) = &mut self.fleet {
            f.0.insert(who, id);
        }
        if fly { self.sit(who, id, PILOT) } else { Ok(()) }
    }

    fn end_loan(&mut self, ship: EntityId) {
        if let Some(s) = self.ships.remove(&ship) {
            for st in &mut self.stations {
                st.tower.left(s.item);
            }
        }
        self.knocks.remove(&ship);
        if let Some(w) = &mut self.wicks {
            w.remove(ship);
        }
    }

    /// The ships of people who have gone, once nobody is in them.
    fn end_unused_loans(&mut self) {
        let Some(f) = &self.fleet else { return };
        let used = |ship: EntityId| self.people.values().any(|p| p.foot.frame == FrameId::Interior(ship));
        let done: Vec<_> = f.0.iter().filter(|(who, ship)| !self.people.contains_key(who) && !used(**ship)).map(|(w, s)| (*w, *s)).collect();
        for (who, ship) in done {
            self.end_loan(ship);
            if let Some(f) = &mut self.fleet {
                f.0.remove(&who);
            }
        }
    }

    // Ship doors

    fn cabin(&self, ship: EntityId) -> Option<&'static Cabin> {
        cabin(&self.ships.get(&ship)?.model)
    }

    /// Where a person is in a ship's own axes, inside it or out.
    fn aboard(&self, pose: &Pose, id: EntityId, ship: &Ship) -> Option<DVec3> {
        if [FrameId::Interior(id), FrameId::Beside(id)].contains(&pose.frame) {
            return Some(pose.pos);
        }
        // Somebody floating between two ships may be measured from the other one.
        let pose = &match pose.frame {
            FrameId::Beside(other) => pose.out_of(&self.ships.get(&other)?.state.pose),
            _ => *pose,
        };
        let to = ship.state.pose;
        let (p, _) = self.world.change_frame(pose, &Velocity::default(), to.frame, self.tick)?;
        Some(to.rot.inverse() * (p.pos - to.pos))
    }

    fn take_ladder(&mut self, who: AccountId, id: EntityId, name: &str) -> Result<(), Refusal> {
        let (me, ship) = (self.people[&who].pose(), self.ships.get(&id).ok_or(Refusal::Invalid)?);
        let rungs = cabin(&ship.model).and_then(|c| c.ladder(name)).ok_or(Refusal::Invalid)?;
        let at = self.aboard(&me, id, ship).ok_or(Refusal::TooFar)?;
        if !Cabin::in_reach(at, rungs.foot) && !Cabin::in_reach(at, rungs.top) {
            return Err(Refusal::TooFar);
        }
        let mut ladder = rungs.ladder();
        if me.frame != FrameId::Interior(id) {
            // Nobody climbs the outside of a ship that is flying.
            if !ship.state.on_ground() {
                return Err(Refusal::NotAllowed);
            }
            let base = Pose { frame: ship.state.pose.frame, pos: ship.state.pose.pos + ship.state.pose.rot * ladder.bottom, rot: ship.state.pose.rot };
            let (base, _) = self.world.change_frame(&base, &Velocity::default(), me.frame, self.tick).ok_or(Refusal::TooFar)?;
            ladder = Ladder { bottom: base.pos, up: base.rot * ladder.up, out: base.rot * ladder.out, ..ladder };
        }
        let p = self.people.get_mut(&who).ok_or(Refusal::Gone)?;
        if tl_foot::grab_ladder(&mut p.foot, ladder) { Ok(()) } else { Err(Refusal::Busy) }
    }

    fn use_ship_door(&mut self, who: AccountId, id: EntityId, name: &str) -> Result<(), Refusal> {
        let me = &self.people[&who];
        let ship = &self.ships[&id];
        let door = cabin(&ship.model).and_then(|c| c.door(name)).ok_or(Refusal::Invalid)?;
        if me.seat.is_some() {
            return Err(Refusal::Busy);
        }
        let at = self.aboard(&me.pose(), id, ship).ok_or(Refusal::TooFar)?;
        // From the ground, the foot of the ramp is well below and beyond the sill.
        let below = door.is_outer() && at.y < door.pos.y;
        let outside = below && (DVec3 { y: door.pos.y, ..at }.distance(door.pos) < RAMP || cabin(&ship.model).is_some_and(|c| c.at_foot(door, at)));
        // Someone floating may come at it any way up.
        let floats = me.foot.stance == Stance::Float && {
            let middle = Pose { pos: me.foot.centre(), ..me.pose() };
            self.aboard(&middle, id, ship).is_some_and(|at| Cabin::in_reach(at, door.middle()))
        };
        if !outside && !floats && !Cabin::in_reach(at, door.pos) {
            return Err(Refusal::TooFar);
        }
        self.ask_ship_door(who, id, door)
    }

    // Buildings

    /// A building's place in [`AllDoors::buildings`].
    fn building(&self, target: EntityId) -> Option<usize> {
        let base = || Some(self.buildings.len() + self.doors.1.iter().position(|b| b.id == target)?);
        self.buildings.iter().position(|b| *b == target).or_else(base)
    }

    fn use_point(&mut self, who: AccountId, target: EntityId, name: &str) -> Result<(), Refusal> {
        if rescue::is_pump(name) {
            return self.fill_up(who, target, name);
        }
        if name == workshop::DESK {
            return self.mend_at_desk(who, target);
        }
        let i = self.building(target).ok_or(Refusal::Invalid)?;
        let ((built, doors), me) = (self.doors.get(i).ok_or(Refusal::Invalid)?, &self.people[&who]);
        let point = built.place.point(name).filter(|p| p.moves()).ok_or(Refusal::Invalid)?;
        if me.seat.is_some() {
            return Err(Refusal::Busy);
        }
        let here = self.inside(built, &me.pose()).ok_or(Refusal::TooFar)?;
        // Riders reach the lift's own controls wherever it is.
        let riding = point.kind == "lift"
            && doors.parts(&built.place, point).any(|b| b.top(here.x, here.z).is_some_and(|y| (-SLACK..2.0).contains(&(here.y - y))));
        if !riding && here.distance(point.at) > point.radius + SLACK {
            return Err(Refusal::TooFar);
        }
        // A port's door opens from the inside only on to a ship. From the outside it always does, so
        // that nobody is left in the collar.
        if let Some(port) = ports().iter().find(|p| p.built == i && p.door == name) {
            let within = (here - point.at).dot(built.pose.rot.inverse() * port.pose.forward()) < 0.0;
            if within && self.doors.0[i].heading(name) == 0.0 && !self.at_port(port) {
                return Err(Refusal::NotAllowed);
            }
        }
        if self.making.as_ref().and_then(|m| m.homes()).is_some_and(|h| h.keeps_out(target, who, here, &built.place)) {
            return Err(Refusal::NotAllowed);
        }
        let pose = me.pose();
        if let Some(car) = self.ride_at(i, name) {
            if self.use_ride(who, car, name, &pose)? {
                return Ok(());
            }
        }
        let told = match self.doors.get_mut(i) {
            Some((built, doors)) if old_power::moves(&built.place, doors, name)? => doors.use_point(&built.place, name),
            _ => vec![],
        };
        self.tell_points(target, told);
        Ok(())
    }

    fn at_port(&self, port: &Port) -> bool {
        self.ships.values().filter_map(Ship::port).any(|m| std::ptr::eq(m.port, port))
    }

    /// Shuts a port's door when its ship lets go.
    fn shut_port(&mut self, station: usize, pad: u16) {
        let Some(port) = self.stations[station].port(pad) else { return };
        if !self.at_port(port) {
            let told = self.doors.0[port.built].set(&scene()[port.built].place, port.door, false);
            self.tell_points(self.buildings[port.built], told);
        }
    }

    /// Where a pose is in a building's own axes.
    fn inside(&self, built: &Built, pose: &Pose) -> Option<DVec3> {
        let (p, _) = self.world.change_frame(pose, &Velocity::default(), built.pose.frame, self.tick)?;
        Some(built.pose.rot.inverse() * (p.pos - built.pose.pos))
    }

    fn tell_points(&mut self, target: EntityId, names: Vec<String>) {
        let Some((_, doors)) = self.building(target).and_then(|i| self.doors.get(i)) else { return };
        let news: Vec<_> = names.into_iter().map(|point| GameEvent::PointChanged { target, open: doors.heading(&point) as f32, point }).collect();
        for n in news {
            self.send_seen(target, n);
        }
    }

    fn move_doors(&mut self) {
        let targets: Vec<_> = self.buildings.iter().copied().chain(self.doors.1.iter().map(|b| b.id)).collect();
        for (i, target) in targets.into_iter().enumerate() {
            let Some((built, doors)) = self.doors.get(i).filter(|(_, d)| !d.at_rest()) else { continue };
            let people: Vec<DVec3> = self.people.values().filter_map(|p| self.inside(built, &p.pose())).collect();
            // Whoever rides a lift may lean on its rails. Only someone under it is in its way.
            let under = |b: &Block| -> Vec<DVec3> {
                let lift = b.point.as_ref().and_then(|n| built.place.point(n)).filter(|p| p.kind == "lift");
                let parts: Vec<_> = lift.into_iter().flat_map(|p| doors.parts(&built.place, p)).collect();
                people.iter().copied().filter(|at| !parts.iter().any(|b| rides(b, *at))).collect()
            };
            let mut next = doors.clone();
            let told = next.step(&built.place, TICK_DT, |b| self.in_way(built, b, &under(b)));
            if let Some((_, d)) = self.doors.get_mut(i) {
                *d = next;
            }
            self.tell_points(target, told);
        }
    }

    fn in_way(&self, built: &Built, b: &Block, people: &[DVec3]) -> bool {
        let girth = if b.point.as_ref().is_some_and(|n| n.starts_with("door_ride_")) { LIFT_GIRTH } else { GIRTH };
        people.iter().any(|p| person_within(b, *p, girth))
            || self.crate_in_way(built.pose.frame, |c| built.pose.rot.inverse() * (c - built.pose.pos), b)
            || self.ships.values().any(|s| ship_in_way(&self.world, built, b, &s.state.pose, &self.specs[&s.model], self.tick))
    }

    /// Whether a crate or a rover is where a door is about to be. `local` turns the crate's frame into the door's.
    fn crate_in_way(&self, frame: FrameId, local: impl Fn(DVec3) -> DVec3, door: &Block) -> bool {
        let crates = self.work.solid().filter(|(f, _)| *f == frame).map(|(_, c)| (c.at, c.half.x * 0.9));
        crates.chain(self.rovers.iter().flat_map(|r| r.balls(frame))).any(|(at, r)| {
            let at = local(at);
            match door.nearest(at) {
                Nearest::Outside(p) => p.distance(at) < r,
                Nearest::Inside { .. } => true,
            }
        })
    }

    /// Doors are not saved and load shut. Any that would shut on a ship load open, and so does the
    /// main door of a hangar with a ship in the air in or near it.
    fn free_caught_ships(&mut self) {
        for (i, built) in scene().iter().enumerate() {
            let caught: Vec<_> = built.place.points.iter().filter(|p| p.moves() && self.doors.0[i].parts(&built.place, p).any(|b| self.in_way(built, &b, &[]))).collect();
            for p in caught {
                self.doors.0[i].put(&built.place, &p.name, true);
            }
            let Some((n, st)) = self.stations.iter().enumerate().find(|(_, s)| built.pose.frame == FrameId::Body(s.id)) else { continue };
            let in_air = self.ships.values().any(|s| {
                let Some((pad, far)) = st.nearest(&self.world, &s.state.pose, self.tick) else { return false };
                let Some((here, _)) = self.world.change_frame(&s.state.pose, &Velocity::default(), built.pose.frame, self.tick) else { return false };
                let floor = st.pads[usize::from(pad)];
                let height = (here.pos - floor.pos).dot(floor.up()) - self.specs[&s.model].standing_height();
                self.bay(n, pad) == Some(i) && far < CLEAR && height > 0.3
            });
            if in_air && built.place.point(MAIN_DOOR).is_some() {
                self.doors.0[i].put(&built.place, MAIN_DOOR, true);
            }
        }
    }

    /// The hangar a pad is in, by place in `scene()`.
    fn bay(&self, station: usize, pad: u16) -> Option<usize> {
        tl_sim::pad_list(self.stations[station].id).get(usize::from(pad))?.bay
    }

    /// The tower works the main doors of hangars.
    fn main_door(&mut self, station: usize, pad: u16, open: bool) {
        let Some(i) = self.bay(station, pad) else { return };
        let built = &scene()[i];
        let told = self.doors.0[i].set(&built.place, MAIN_DOOR, open);
        self.tell_points(self.buildings[i], told);
    }

    /// Once a hangar's ship is well clear and no other is on its way in.
    fn shut_empty_hangars(&mut self) {
        for i in 0..self.stations.len() {
            for pad in 0..self.stations[i].pads.len() as u16 {
                let st = &self.stations[i];
                let near = |s: &Ship| st.nearest(&self.world, &s.state.pose, self.tick).is_some_and(|(p, far)| p == pad && far < CLEAR);
                if !self.ships.values().any(|s| near(s) || st.tower.pad(s.item) == Some(pad) && !self.calls.waits(s.item)) {
                    self.main_door(i, pad, false);
                }
            }
        }
    }

    /// Insurance: nothing should push anyone out through the hull, but in flight nobody could get
    /// back in by themselves.
    fn bring_in_the_lost(&mut self) {
        let around = self.around();
        let mut back = Vec::new();
        for (who, p) in &self.people {
            let long = |since: Tick, seconds: u64| since.0 + seconds * SECOND <= self.tick.0;
            let fell = p.foot.stance != Stance::Float && p.fell_from.is_some_and(|(_, since)| long(since, 2));
            let helped = p.suit.blacked_out() || p.astray.is_some_and(|since| long(since, 5)) || p.homing.is_some_and(|since| long(since, HOME_LATEST));
            if !(fell || helped) {
                continue;
            }
            // The ship they left, else one of their own, else the flat they started from.
            let ships = p.fell_from.map(|f| f.0).into_iter().chain(self.own_ships(*who));
            let mut foot = p.foot;
            if let Some(ship) = ships.into_iter().find(|ship| bring_in(&mut foot, *ship, &around)) {
                log("brought someone back aboard ship", ship.0);
                back.push((*who, foot, helped));
            } else if helped {
                back.push((*who, standing(&self.outside(p.id.0 as usize % 64)), helped));
            }
        }
        for (who, foot, helped) in back {
            let Some(p) = self.people.get_mut(&who) else { continue };
            (p.foot, p.fell_from, p.astray, p.homing) = (foot, None, None, None);
            p.suit.revive();
            if helped {
                self.send(who, ToClient::Event(GameEvent::Suit(SuitNews::BroughtBack)));
            }
        }
        // The canyon wall under Vantry's pads is too steep to climb.
        let port = scene().iter().find(|b| b.name == "vantry");
        let fallen: Vec<_> = self.people.iter().filter(|(_, p)| p.at_vantry && p.foot.grounded && p.foot.pos.y < VANTRY_LOW).map(|(who, _)| *who).collect();
        for who in fallen {
            let Some(foot) = port.and_then(|b| self.free_mark(b, "arrive")) else { continue };
            let Some(p) = self.people.get_mut(&who) else { continue };
            (p.foot, p.at_vantry) = (foot, false);
        }
    }

    /// Someone's feet. For tests and moderators' tools.
    pub fn where_is(&self, who: AccountId) -> Option<Pose> {
        self.people.get(&who).map(Person::pose)
    }

    /// Puts someone somewhere, on their feet. For tests and moderators' tools.
    pub fn move_person(&mut self, who: AccountId, pose: Pose) {
        let _ = self.leave_seat(who);
        if let Some(p) = self.people.get_mut(&who) {
            p.seat = None;
            p.foot = standing(&pose);
        }
    }

    /// For tests: their first ship is out of the store and they are at her controls.
    pub fn put_at_controls(&mut self, who: AccountId) -> Result<(), Refusal> {
        let item = self.jobs.player(who).ok_or(Refusal::Gone)?.first_ship;
        self.take_out_of_store(item);
        let (ship, _) = self.ship(item).ok_or(Refusal::Gone)?;
        let _ = self.leave_seat(who);
        self.sit(who, ship, PILOT)
    }

    // Jobs

    /// For tests that do not fly.
    pub fn tell_jobs(&mut self, fact: Fact<'_>) {
        self.report(fact);
    }
    /// For tests of everything round a deed that has tests of its own, such as cracking a seam.
    pub fn tell_deed(&mut self, who: AccountId, job: u64, verb: tl_jobs::Verb, target: &str, n: u32) -> Result<(), String> {
        self.jobs.did(Ctx::new(TxId(rand::random()), self.now), who, Some(job), verb, target, n).map(drop).map_err(|e| e.to_string())
    }
    fn report(&mut self, fact: Fact<'_>) {
        let ship = match fact {
            Fact::Entered { .. } => None,
            Fact::Sat { ship, .. } | Fact::Cleared { ship, .. } | Fact::Left { ship, .. } | Fact::Burning { ship } | Fact::InAir { ship, .. } | Fact::Landed { ship, .. } | Fact::Near { ship, .. } => Some(ship),
        };
        if (self.fleet.is_some() || !self.prizes.is_empty()) && self.ships.values().any(|s| s.lent && Some(s.item) == ship) {
            return;
        }
        if let Err(e) = self.jobs.report(fact) {
            log("job progress", e);
        }
    }

    fn pass_on_notices(&mut self) {
        // These hold the new balance, so they go after the news of what was paid.
        let mut screens = std::collections::BTreeSet::new();
        for n in self.jobs.take_notices() {
            match self.with_crates(|w, jobs, near, next_id| w.notice(&n, jobs, near, next_id)) {
                Ok(Some((about, event))) => self.send_seen(about, event),
                Ok(None) => {}
                Err(e) => {
                    log("crates", e);
                    self.crates_lost = true;
                    self.find_crates();
                }
            }
            // Something found out: the card has a new note.
            if let Notice::JobChanged { to, job, .. } | Notice::JobCount { to, job, .. } = &n {
                if self.jobs.job(*job).is_some_and(|j| self.jobs.content().cases.contains_key(&j.def) || self.jobs.content().marks.contains_key(&j.def) || self.jobs.content().twists.contains_key(&j.def)) {
                    screens.insert(*to);
                }
            }
            let (to, event) = match n {
                Notice::JobChanged { to, job, stage } => (to, GameEvent::JobChanged { job, stage, done: false }),
                Notice::JobCount { to, job, stage, done } => (to, GameEvent::JobCount { job, stage, done }),
                Notice::JobClosed { to, job, stage, how } => {
                    screens.insert(to);
                    let why = match how {
                        Closed::Paid => None,
                        Closed::Abandoned => Some(JobLoss::GivenUp),
                        Closed::Expired => Some(JobLoss::TimeUp),
                        Closed::Failed | Closed::Gone => Some(JobLoss::Failed),
                        Closed::CargoLost => Some(JobLoss::CargoLost),
                    };
                    (to, why.map_or(GameEvent::JobChanged { job, stage, done: true }, |why| GameEvent::JobLost { job, why }))
                }
                Notice::Paid { to, amount, balance } => (to, GameEvent::Paid { amount, balance }),
                Notice::Say { to, line } => (to, GameEvent::Guide { line }),
                Notice::Reloaded => {
                    screens.extend(self.people.keys());
                    continue;
                }
                // Props are for jobs that are still switched off.
                Notice::Setup { .. } | Notice::CrateAppeared { .. } | Notice::CrateGone { .. } | Notice::CrateMoved { .. } | Notice::CrateDamaged { .. } => continue,
            };
            self.send(to, ToClient::Event(event));
        }
        for who in screens {
            self.send_screen(who);
        }
    }

    /// The job board as this player may see it.
    fn send_screen(&mut self, who: AccountId) {
        let mut screen = self.jobs.screen(who, self.now);
        if let Some(c) = &self.cases {
            c.add_notes(&self.jobs, &mut screen);
        }
        if let Some(t) = &self.twists {
            t.add_notes(&self.jobs, &mut screen);
        }
        self.add_ward_notes(&mut screen);
        self.add_room_notes(who, &mut screen);
        self.send(who, ToClient::Event(screen));
    }
    /// For tests.
    pub fn twists(&self) -> Option<&Twists> {
        self.twists.as_ref()
    }
    /// For tests.
    pub fn cases(&self) -> Option<&Cases> {
        self.cases.as_ref()
    }

    fn find_crates(&mut self) {
        if self.crates_lost {
            match self.with_crates(|w, jobs, near, next_id| w.reload(jobs, near, next_id)) {
                Ok(()) => self.crates_lost = false,
                Err(e) => log("reading crates again", e),
            }
        }
    }

    /// For tests and moderators' tools.
    pub fn with_fight<R>(&mut self, f: impl FnOnce(&mut Fight, &mut Here) -> R) -> Option<R> {
        self.fight(f)
    }
    pub fn fighting(&self) -> Option<&Fight> {
        self.fight.as_deref()
    }
    /// Whether nothing solid is between two points.
    #[doc(hidden)]
    pub fn is_clear(&self, frame: FrameId, from: DVec3, to: DVec3) -> bool {
        self.around().clear(frame, from, to)
    }
    /// Where each warder in the old workings of the mine stands and looks, and whether they run after someone.
    #[doc(hidden)]
    pub fn warders(&self) -> Vec<(DVec3, DVec3, bool)> {
        self.fight.as_ref().map_or_else(Vec::new, |f| f.warders(&self.around()))
    }

    // Time

    /// Moves the world on by one tick. `input` gives each connected player's controls.
    pub fn step(&mut self, mut input: impl FnMut(AccountId, Tick) -> Control) {
        self.resettle();
        self.tick.0 += 1;
        let tick = self.tick;
        let expired: Vec<_> = self.people.iter().filter(|(_, p)| p.gone.is_some_and(|until| until < tick)).map(|(a, _)| *a).collect();
        for who in expired {
            let _ = self.settle_clothes(who);
            let fighting = self.fight.iter().flat_map(|f| f.records());
            let records = self.person_record(who).into_iter().chain(fighting).collect();
            if let Err(e) = self.jobs.ledger_mut().commit(Batch { tx: TxId(rand::random()), entries: Vec::new(), records }) {
                log("saving where someone was", e);
            }
            // Without a search for somewhere to stand, since they are off.
            self.empty_seat(who);
            let ctx = Ctx::new(TxId(rand::random()), self.now);
            // Their body waits if the crate they hold cannot be saved yet.
            match self.with_crates(|w, jobs, near, _| w.let_go(jobs, near, ctx, who)) {
                Ok(()) => {
                    self.with_deals(|d, _, _| d.left(who));
                    self.people.remove(&who);
                    self.fight.iter_mut().for_each(|f| f.gone(who));
                }
                Err(e) => log("letting go of a crate", e),
            }
        }
        let online: Vec<_> = self.people.iter().filter(|(_, p)| p.gone.is_none()).map(|(a, _)| *a).collect();
        let mut flown = HashSet::new();
        let mut walks = HashMap::new();
        for who in online {
            // Always taken, so that late inputs are cleared whatever the player is doing.
            let control = input(who, tick);
            self.hands_on(who, &control);
            match (self.flying(who), control) {
                (Some(_), Control::Pilot(_)) if self.fight.as_ref().is_some_and(|f| !f.at_controls(who)) => {}
                (Some(ship), Control::Pilot(p)) => {
                    if let Some(s) = self.ships.get_mut(&ship) {
                        s.levers = p;
                        flown.insert(ship);
                    }
                }
                (None, Control::Drive(d)) => {
                    let able = self.fight.as_ref().is_none_or(|f| f.at_controls(who));
                    if let Some(rover) = self.driving(who).filter(|_| able) {
                        self.drive(rover, d);
                    }
                }
                (None, Control::Foot(f)) => drop(walks.insert(who, f)),
                _ => {}
            }
        }
        let (mut knocks, news) = self.fly_ships(&flown);
        part_burns(self.ships.values_mut().map(|s| &mut s.state));
        self.step_shells();
        knocks.extend(self.part_ships());
        knocks.extend(self.step_traffic());
        self.hold_prizes();
        self.step_nets();
        if let Some(c) = &mut self.combat {
            for (id, s) in &mut self.ships {
                c.after_flight(*id, &mut s.state);
            }
        }
        self.keep_safe();
        for (id, speed) in knocks {
            self.jolt(id, speed);
        }
        for (id, event) in news {
            self.wick_news(id, event);
        }
        self.move_doors();
        self.step_rides();
        self.step_taxis();
        self.leave_behind();
        self.let_home();
        self.move_ship_doors();
        self.step_rovers();
        self.step_backs(&walks);
        self.limit_people(&mut walks);
        self.move_people(&walks);
        self.raise_slates(&walks);
        self.show_beasts();
        if self.fight.is_some() {
            let feet: Vec<_> = self.people.iter().map(|(who, p)| (*who, p.foot)).collect();
            self.fight(|f, h| {
                feet.iter().for_each(|(who, foot)| f.moved(*who, foot));
                f.after(h);
            });
            if tick.0.is_multiple_of(SECOND) {
                self.show_goods();
            }
            let carriers: Vec<_> = self.work.crates().filter_map(|(_, c)| c.held).collect();
            for who in carriers {
                if self.fight.as_ref().is_some_and(|f| !f.at_controls(who)) {
                    self.drop_crate(who);
                }
            }
        }
        self.use_tools(&walks);
        self.step_vault();
        self.step_depots();
        self.step_loaders();
        self.step_animals();
        let ids: Vec<_> = self.ships.keys().copied().collect();
        for id in ids {
            self.watch_ship(id);
            self.go_round(id);
        }
        self.show_lights();
        self.step_combat();
        self.shots_at_traffic();
        self.step_dampers();
        self.step_menders();
        self.let_out();
        if tick.0.is_multiple_of(5) {
            self.clear_landings();
        }
        if tick.0.is_multiple_of(SECOND * 2) {
            self.tell_own_ships();
        }
        if tick.0.is_multiple_of(SECOND * 10) {
            self.tell_map();
        }
        if tick.0.is_multiple_of(SECOND) {
            self.spare_beginners();
            self.tell_repairs();
            self.step_hired();
            self.step_wards();
            self.step_patrols();
            self.step_rounds();
            self.step_patrol_loans();
            for i in 0..self.stations.len() {
                for (item, line) in self.stations[i].tower.update(self.now) {
                    // One that its owner has called is not in sight yet: `step_calls` goes on with it.
                    if let Some((ship, _)) = self.ship(item).filter(|_| !self.calls.waits(item)) {
                        self.tower_says(i, ship, line);
                    }
                }
            }
            self.help_arrivals();
            self.tend_store();
            self.step_calls();
            self.show_pads();
            self.find_open_ground();
            self.fill_on_pads();
            self.shut_empty_hangars();
            for (i, off) in self.old_power.step(&mut self.doors, self.tick) {
                self.tell_points(self.buildings[i], off);
            }
            self.tend_embers();
            self.end_unused_loans();
            self.step_wrecks();
            self.tend_prizes();
            self.net_wicks();
            self.bring_in_the_lost();
            if let Err(e) = self.jobs.update(self.now) {
                log("jobs", e);
            }
            if let Some(Err(e)) = self.with_deals(|d, jobs, town| d.step(jobs, town)) {
                log("the market", e);
            }
            let online: Vec<_> = self.people.iter().filter(|(_, p)| p.gone.is_none()).map(|(a, _)| *a).collect();
            if let Some(Err(e)) = self.with_making(|m, jobs, town, world, tick| {
                m.watch_bases(town, &online);
                m.step(jobs, world, tick)
            }) {
                log("workshops and bases", e);
            }
            self.stand_bases();
            let now = self.now;
            if let Some(Err(e)) = self.with_circles(|c, jobs, near| c.step(jobs, near, now)) {
                log("parties", e);
            }
            self.end_loans();
            if tick.0.is_multiple_of(crate::events::EVERY * SECOND) {
                self.with_events(|d, jobs, residents, here| d.step_events(jobs, residents, here, now));
            }
        }
        if tick.0.is_multiple_of(SECOND / 2) {
            self.find_crates();
            self.feel_knocks();
            self.weigh_cargo();
            self.weigh_prizes();
            let online: Vec<_> = self.people.iter().filter(|(_, p)| p.gone.is_none()).map(|(a, _)| *a).collect();
            if let Err(e) = self.with_crates(|w, jobs, near, _| w.watch(jobs, near, online)) {
                log("reaching a place", e);
            }
            self.with_crates(|w, jobs, near, _| w.follow(jobs, near));
        }
        self.tell_of_straps();
        self.tend_copies();
        self.sight = self.list();
        self.tell_combat();
        // Spread out, so that players do not all look round on the same tick.
        let looking: Vec<_> = self.people.iter().filter(|(_, p)| p.gone.is_none() && (p.id.0 + tick.0).is_multiple_of(sight::LOOK)).collect();
        let seen = side_by_side(&looking, |(who, p)| (**who, look_from(&self.sight, p)));
        for (who, (seen, detail)) in seen {
            self.saw(who, seen, detail);
        }
        self.pass_on_notices();
        if tick.0.is_multiple_of(SAVE_EVERY) && !self.people.is_empty() {
            self.save();
        }
        if (tick.0 + SECOND / 2).is_multiple_of(SECOND) {
            // Until a day that never comes, for one that keeps everything.
            let keep = self.history_days.map_or(i64::MAX / 2, i64::from);
            if let Err(e) = self.jobs.ledger_mut().tidy((self.now / 86_400) as i64, keep, TIDY) {
                log("adding up old trades", e);
            }
        }
    }

    /// Moves every ship for a tick. Gives which touched something and how hard, and what drives did.
    fn fly_ships(&mut self, flown: &HashSet<EntityId>) -> (Knocks, Vec<(EntityId, wick::Event)>) {
        let tick = self.tick;
        let left: HashSet<_> = self.people.values().filter_map(|p| if let FrameId::Beside(ship) = p.foot.frame { Some(ship) } else { None }).collect();
        let seen = self.ships_about();
        let mut drives = self.wicks.iter_mut().flat_map(|w| w.drives()).peekable();
        let ships: Vec<_> = self.ships.iter_mut().filter(|(_, s)| !s.in_store()).map(|(id, s)| {
            while drives.next_if(|d| d.0 < *id).is_some() {}
            (*id, s, drives.next_if(|d| d.0 == *id).map(|d| d.1))
        }).collect();
        self.doors.2 = seen;
        let (combat, specs, world, doors) = (&self.combat, &self.specs, &self.world, &self.doors);
        let felt = each_side_by_side(ships, |(id, s, drive)| {
            if !flown.contains(&id) {
                s.levers = coasting(&s.levers);
            }
            // With nobody at the controls she does not steady herself away from people outside, or on their way.
            let mut levers = s.levers;
            if !flown.contains(&id) && (left.contains(&id) || s.way_open()) && world.sample(&s.state.pose, tick).gravity.length() < 0.35 {
                levers.assists.hold_velocity = false;
            }
            if let Some(c) = combat {
                c.before_flight(id, &mut s.state);
            }
            let (vel, hull) = (s.state.vel.linear, s.state.hull);
            let spec = &specs[&s.model];
            let event = match drive {
                Some(d) => d.step(&mut s.state, &levers, spec, world, doors, tick),
                None => {
                    step_ship(&mut s.state, &levers, spec, world, doors, tick);
                    None
                }
            };
            // Landings are felt on touching down.
            let knock = (s.state.hull < hull && !s.state.on_ground()).then(|| vel.distance(s.state.vel.linear));
            (id, knock, event)
        });
        let knocks = felt.iter().filter_map(|(id, knock, _)| Some((*id, (*knock)?))).collect();
        let news = felt.into_iter().filter_map(|(id, _, event)| Some((id, event?))).collect();
        (knocks, news)
    }

    /// Every ship as it is before any has moved, for those that fly themselves to keep clear of.
    fn ships_about(&self) -> Vec<Other> {
        let burning = |s: &ShipState| s.burn.is_some_and(|b| b.elapsed.is_some());
        let own = self.ships.values().filter(|s| !burning(&s.state) && !s.in_store()).filter_map(|s| Some(Other { pose: s.state.pose, vel: s.state.vel, spec: ship_spec(&s.model)? }));
        own.chain(self.combat.iter().flat_map(|c| c.about())).collect()
    }

    /// Keeps ships out of each other. Gives those it hurt, and how hard they were thrown.
    fn part_ships(&mut self) -> Vec<(EntityId, f64)> {
        let mut knocks = Vec::new();
        let mut all: Vec<_> = self.ships.iter_mut().filter(|(_, s)| !s.in_store()).map(|(id, s)| (*id, &self.specs[&s.model], &mut s.state)).collect();
        // With hundreds of ships there are a great many pairs, and hardly any are close.
        let place = |s: &ShipState, spec| Whereabouts::of(&self.world, s, spec, self.tick);
        let mut places: Vec<_> = all.iter().map(|(_, spec, s)| place(s, spec)).collect();
        for i in 1..all.len() {
            let (before, rest) = all.split_at_mut(i);
            let (id, spec, b) = &mut rest[0];
            for (j, (other, sa, a)) in before.iter_mut().enumerate() {
                if let (Some(x), Some(y)) = (&places[j], &places[i]) {
                    if !x.may_meet(y) {
                        continue;
                    }
                }
                let was = (a.hull, a.vel.linear, b.hull, b.vel.linear);
                keep_apart(&self.world, &self.doors, (a, sa), (b, spec), self.tick);
                (places[j], places[i]) = (place(a, sa), place(b, spec));
                if a.hull < was.0 {
                    knocks.push((*other, was.1.distance(a.vel.linear)));
                }
                if b.hull < was.2 {
                    knocks.push((*id, was.3.distance(b.vel.linear)));
                }
            }
        }
        knocks
    }

    /// Holds back what injuries and armour do not allow.
    fn limit_people(&mut self, walks: &mut HashMap<AccountId, FootInput>) {
        let Some(fight) = &mut self.fight else { return };
        for (who, p) in &mut self.people {
            p.foot.speed_scale = fight.before(*who, &p.foot, p.seat.is_some(), p.gone.is_none(), walks.get_mut(who), self.tick);
        }
    }

    /// Shows the tools in people's hands and works the seams with them. Does nothing until mining,
    /// stories or animals are on.
    fn use_tools(&mut self, walks: &HashMap<AccountId, FootInput>) {
        if self.mining.is_none() && self.tales.is_none() && self.animals.is_none() {
            return;
        }
        let full: HashSet<AccountId> = self.work.crates().filter_map(|(_, c)| c.held).collect();
        let mut workers = Vec::new();
        for (who, p) in &mut self.people {
            let busy = self.fight.as_ref().is_some_and(|f| f.gun_out(*who) || !f.may_act(*who, self.tick));
            let input = walks.get(who).filter(|_| p.seat.is_none() && !full.contains(who) && !busy);
            p.tool = input.and_then(|f| Some((f.tool?, f.trigger)));
            if let Some((tool, true)) = p.tool {
                let pose = p.foot.pose();
                let eyes = Pose { pos: pose.pos + pose.up() * EYES, rot: p.foot.view_rot(), ..pose };
                workers.push(Worker { who: *who, tool, eyes });
            }
        }
        self.tell_stories(&workers);
        self.live_here();
        self.scan_animals(&workers);
        let near = Near { world: &self.world, tick: self.tick, people: &self.people, ships: &self.ships, holds: &self.holds, specs: &self.specs, doors: &self.doors, rovers: self.rovers.as_ref() };
        let Some(mining) = self.mining.as_mut() else { return };
        let news = mining.step(&mut self.jobs, &mut self.work, &near, &workers, self.tick.0, self.now, 1.0 / SECOND as f64);
        for (place, event) in news {
            self.send_seen(place, event);
        }
        self.visit_marks(&workers);
    }

    /// Job by job, the ships and tools that may be at the next point.
    fn visit_marks(&mut self, workers: &[Worker]) {
        let Some(marks) = self.marks.as_mut() else { return };
        let crews: HashSet<AccountId> = self.jobs.with_marks().chain(self.jobs.with_twists()).flat_map(|j| j.crew.iter().map(|c| c.who)).collect();
        let mut visitors = HashMap::new();
        // Aboard a ship of anybody who is on the same job.
        let mates: HashSet<(AccountId, AccountId)> = self.jobs.with_marks().chain(self.jobs.with_twists()).flat_map(|j| j.crew.iter().flat_map(|a| j.crew.iter().map(|b| (a.who, b.who)))).collect();
        let ours = |owner: AccountId, who: AccountId| owner == who || mates.contains(&(owner, who));
        for who in crews {
            let Some(p) = self.people.get(&who).filter(|p| p.gone.is_none()) else { continue };
            // Only the pilot: a gate counts once, however many are aboard.
            let ship = p.seat.as_ref().filter(|s| s.name == PILOT).and_then(|s| self.ships.get(&s.ship));
            let theirs = self.ships.values().filter(|s| s.owner == who && s.state.on_ground());
            let at = |s: &Ship| match s.at {
                Some(i) => Some(self.stations[i].key),
                None => outpost_under(&self.world, &s.state.pose, self.tick),
            };
            let inside = if let FrameId::Interior(id) = p.foot.frame { self.ships.get(&id) } else { None };
            visitors.insert(who, Visitor {
                ship: ship.map(|s| {
                    let (v, t) = (&s.state.visible, &s.state.telemetry);
                    Flown { pose: s.state.pose, vel: s.state.vel, quiet: v.throttle < 0.02 && v.lift < 0.02, skin: v.skin_temp.into(), felt: if s.state.burn.is_some() { 1.0 } else { t.felt_g.length() }, hull: s.state.hull }
                }),
                inside: inside.filter(|s| ours(s.owner, who)).map(|s| s.model.clone()),
                crouched: p.foot.stance == Stance::Crouch,
                works: workers.iter().find(|w| w.who == who).map(|w| (w.tool, w.eyes)),
                feet: p.seat.is_none().then(|| p.pose()),
                docked: theirs.filter_map(|s| Some((s.item, at(s)?))).collect(),
            });
        }
        let (world, tick) = (&self.world, self.tick);
        let into = |p: &Pose, frame| world.change_frame(p, &Velocity::default(), frame, tick).map(|(p, _)| p);
        let told = self.cases.as_mut().map(|c| c.step(&mut self.jobs, &visitors, into, self.now, 1.0 / SECOND as f64));
        let twisted = self.twists.as_mut().map(|t| t.step(&mut self.jobs, &visitors, into, tick.0 as f64 / SECOND as f64, self.now, 1.0 / SECOND as f64));
        let mut lost = marks.step(&mut self.jobs, &visitors, into, self.now, 1.0 / SECOND as f64);
        match twisted {
            Some(Ok(crew)) => lost.extend(crew),
            Some(Err(e)) => log("choices of jobs", e),
            None => {}
        }
        match told {
            Some(Ok(crew)) => lost.extend(crew),
            Some(Err(e)) => log("investigations", e),
            None => {}
        }
        lost.sort_unstable();
        lost.dedup();
        for who in lost {
            self.send_screen(who);
        }
    }

    /// Someone as the stories see them.
    fn visitor(&self, who: AccountId, workers: &[Worker]) -> Option<tales::Visitor> {
        let p = self.people.get(&who).filter(|p| p.gone.is_none())?;
        let (aboard, feet) = match p.foot.frame {
            FrameId::Interior(ship) => (Some(ship), p.pose().out_of(&self.ships.get(&ship)?.state.pose)),
            _ => (None, p.pose()),
        };
        let flies = p.seat.as_ref().filter(|s| s.name == PILOT).and_then(|s| self.ships.get(&s.ship)).map(|s| s.state.pose);
        let works = workers.iter().find(|w| w.who == who && aboard.is_none()).map(|w| (w.tool, w.eyes));
        Some(tales::Visitor { who, feet, aboard, flies, works, crew: self.crew(who) })
    }

    fn tell_stories(&mut self, workers: &[Worker]) {
        const EVERY: u64 = 3;
        if self.tales.is_none() || !self.tick.0.is_multiple_of(EVERY) {
            return;
        }
        let up = |who: &&AccountId| self.fight.as_ref().is_none_or(|f| f.may_act(**who, self.tick));
        let visitors: Vec<_> = self.people.keys().filter(up).filter_map(|who| self.visitor(*who, workers)).collect();
        let Some(tales) = self.tales.as_mut() else { return };
        tales.step(&mut self.jobs, &self.world, self.tick, self.now, EVERY as f64 / SECOND as f64, &visitors);
        if self.tick.0.is_multiple_of(SECOND / 2) && !self.crates_lost {
            let near = Near { world: &self.world, tick: self.tick, people: &self.people, ships: &self.ships, holds: &self.holds, specs: &self.specs, doors: &self.doors, rovers: self.rovers.as_ref() };
            tales.carry(&mut self.jobs, &mut self.work, &near, &self.world, self.tick, self.now, &visitors);
        }
        self.pass_on_stories();
    }

    fn pass_on_stories(&mut self) {
        for (to, news) in self.tales.iter_mut().flat_map(Tales::take_out).collect::<Vec<_>>() {
            self.send(to, ToClient::Event(GameEvent::Story(news)));
        }
    }

    /// The residents' lives go on, and players hear who is about.
    fn live_here(&mut self) {
        let Some(residents) = self.residents.as_mut() else { return };
        let ships = &self.ships;
        let outside = |p: &Person| match p.foot.frame {
            FrameId::Interior(ship) => Some(p.pose().out_of(&ships.get(&ship)?.state.pose)),
            _ => Some(p.pose()),
        };
        let players = self.people.iter().filter(|(_, p)| p.gone.is_none()).filter_map(|(who, p)| Some((*who, outside(p)?)));
        residents.step(&self.world, self.tick, self.now, self.deals.as_ref().map(Deals::market), players);
        self.pass_on_residents();
    }

    fn pass_on_residents(&mut self) {
        for (to, news) in self.residents.iter_mut().flat_map(Residents::take_out).collect::<Vec<_>>() {
            self.send(to, ToClient::Event(GameEvent::Local(news)));
        }
    }

    fn greet(&mut self, who: AccountId, whom: u32) -> Result<(), Refusal> {
        let v = self.visitor(who, &[]).ok_or(Refusal::Gone)?;
        let events = self.deals.as_ref().and_then(Deals::events).map(|e| e.talk()).unwrap_or_default();
        let residents = self.residents.as_mut().ok_or(Refusal::Invalid)?;
        residents.greet(&self.world, self.tick, &v, whom, &events)?;
        self.pass_on_residents();
        Ok(())
    }

    /// The civil ships about, if they are on.
    pub fn traffic(&self) -> Option<&Traffic> {
        self.traffic.as_ref()
    }

    /// The simulated residents, if they are on.
    pub fn residents(&self) -> Option<&Residents> {
        self.residents.as_ref()
    }

    fn story(&mut self, who: AccountId, ctx: Ctx, ask: StoryAsk) -> Result<(), Refusal> {
        if self.tales.is_none() {
            return Err(Refusal::Invalid);
        }
        if Tales::saves(&ask) {
            self.job_call(who)?;
        }
        let up = |who: AccountId| self.fight.as_ref().is_none_or(|f| f.may_act(who, self.tick));
        if !up(who) {
            return Err(Refusal::NotAllowed);
        }
        let v = self.visitor(who, &[]).ok_or(Refusal::Gone)?;
        // Only what is done by hand counts for friends as well.
        let all: Vec<_> = if ask == StoryAsk::Look { v.crew.iter().filter(|w| up(**w)).filter_map(|w| self.visitor(*w, &[])).collect() } else { Vec::new() };
        let tales = self.tales.as_mut().ok_or(Refusal::Invalid)?;
        let done = tales.ask(&mut self.jobs, &self.world, self.tick, ctx, &v, &all, ask);
        self.pass_on_stories();
        done.map_err(|e| refusal("story", e))
    }

    /// Every story that can be played: its key and title, its chapters in order, and its endings. For the
    /// test mode.
    pub fn stories(&self) -> Vec<(String, String, Vec<String>, Vec<String>)> {
        let playable = |t: &Tales| t.library.stories.values().filter(|s| t.stages.beats.contains_key(&s.id)).map(|s| (s.id.clone(), s.title.clone(), s.beats.iter().map(|b| b.id.clone()).collect(), s.endings.iter().map(|e| e.id.clone()).collect())).collect();
        self.tales.as_ref().map(playable).unwrap_or_default()
    }

    /// Puts someone at the start of a chapter of a story, or of the whole story for an empty one. Says
    /// where they should stand. For tests and the test mode.
    pub fn play_story(&mut self, who: AccountId, story: &str, chapter: &str) -> Result<Pose, Refusal> {
        let from = self.visitor(who, &[]).ok_or(Refusal::Gone)?.feet;
        let tales = self.tales.as_mut().ok_or(Refusal::Invalid)?;
        let spot = tales.play(&mut self.jobs, &self.world, self.tick, self.now, who, &from, story, chapter);
        self.pass_on_stories();
        spot.map_err(|e| refusal("play a story", e))
    }

    pub fn tales(&self) -> Option<&Tales> {
        self.tales.as_ref()
    }

    /// Who has their slate up, for the others. It takes a free left arm and someone on their feet.
    fn raise_slates(&mut self, walks: &HashMap<AccountId, FootInput>) {
        for (who, p) in &mut self.people {
            let able = p.seat.is_none() && has_arm_free(&p.foot) && !p.tool.is_some_and(|t| t.1)
                && self.fight.as_ref().is_none_or(|f| f.may_act(*who, self.tick) && !f.gun_out(*who));
            p.reading = able && p.gone.is_none() && walks.get(who).is_some_and(|f| f.reading);
        }
    }

    fn move_people(&mut self, walks: &HashMap<AccountId, FootInput>) {
        let around = self.around();
        let people: Vec<_> = self.people.iter().collect();
        let moved = side_by_side(&people, |(who, p)| {
            let mut foot = p.foot;
            // The view turns by the change in these, so someone who is not there keeps theirs.
            let still = FootInput { yaw: foot.last_input_yaw, pitch: foot.last_input_pitch, ..Default::default() };
            let input = walks.get(who).unwrap_or(&still);
            step_person(&mut foot, input, &around);
            let homing = input.home && foot.stance == Stance::Float;
            let lost = homing && around.home_away(&foot).is_none();
            let look = (self.tick.0 + p.id.0).is_multiple_of(10);
            let outside = if look { air_at(&around, &foot) } else { p.outside };
            let blown = in_storm(&around, &foot);
            (**who, foot, outside, (pressure_at(&around, &foot), blown || around.in_smoke(&foot)), blown || input.run, homing, lost)
        });
        let mut told = Vec::new();
        let aloft: HashSet<_> = self.ships.iter().filter(|(_, s)| !s.state.held && !self.can_leave(s)).map(|(id, _)| *id).collect();
        for (who, foot, outside, (pressure, foul), puffing, homing, lost) in moved {
            let held = self.work.carried_by(who).and_then(|id| Some((id, self.work.get(id)?)));
            let mass = held.and_then(|(_, c)| self.jobs.content().goods.get(&c.good)).map_or(0.0, |g| g.crate_mass_kg);
            let (held, mass) = held.map(|(id, _)| (id, mass)).or_else(|| self.part_in_hands(who)).unzip();
            let Some(p) = self.people.get_mut(&who) else { continue };
            told.extend(p.suit.step(pressure, foul, puffing).map(|news| (who, news)));
            p.homing = homing.then(|| p.homing.unwrap_or(self.tick));
            p.astray = lost.then(|| p.astray.unwrap_or(self.tick));
            match (p.foot.frame, foot.frame) {
                (_, FrameId::Interior(_)) => p.fell_from = None,
                (FrameId::Interior(ship), _) if aloft.contains(&ship) => p.fell_from = Some((ship, self.tick)),
                _ => {}
            }
            if foot.frame != FrameId::Body(body::VANTRY) {
                p.at_vantry = false;
            } else if foot.grounded && foot.pos.y > VANTRY_LOW {
                p.at_vantry = foot.pos.length() < VANTRY_REACH;
            }
            (p.foot, p.outside) = (foot, outside);
            if p.foot.carrying != held {
                match held {
                    Some(id) => tl_foot::pick_up(&mut p.foot, id, mass.unwrap_or(0.0)),
                    None => drop(tl_foot::put_down(&mut p.foot)),
                }
            }
        }
        for (who, news) in told {
            self.send(who, ToClient::Event(GameEvent::Suit(news)));
        }
    }

    /// Notices what a ship has just done: left, burned, met air, landed.
    fn watch_ship(&mut self, id: EntityId) {
        let Some(s) = self.ships.get_mut(&id).filter(|s| !s.in_store()) else { return };
        let (item, pose) = (s.item, s.state.pose);
        let burning = s.state.burn.as_ref().is_some_and(|b| b.elapsed.is_some());
        let started_burn = burning && !s.was.burning;
        s.was.burning = burning;
        // Only a ship on its legs or berthed is down.
        let down = s.state.is_down();
        let touched = down && !s.was.down;
        let lifted = !down && s.was.down;
        s.was.down = down;
        let (at, speed) = (s.at, s.state.telemetry.touchdown);
        let speed_over = s.state.vel.linear;
        let env = self.world.sample(&pose, self.tick);
        let in_air = env.air_density > 0.0;
        let entered = in_air && !s.was.in_air;
        s.was.in_air = in_air;

        if started_burn {
            self.report(Fact::Burning { ship: item });
        }
        if entered {
            let sys = self.in_system(&pose);
            if let Some(b) = self.world.nearest_body(sys, self.tick).and_then(|b| self.world.body(b)) {
                let name = b.name.to_lowercase();
                self.report(Fact::InAir { ship: item, body: &name });
            }
        }
        if at.is_none() && !burning && self.tick.0.is_multiple_of(30) {
            if let Some((i, _)) = self.nearest_port(&pose).filter(|n| n.1 < TOW_NEAR) {
                self.report(Fact::Near { ship: item, station: self.stations[i].key });
            }
        }
        if let Some(i) = at {
            if self.stations[i].is_away(&self.world, &pose, self.tick) {
                let s = self.ships.get_mut(&id).expect("just seen");
                s.at = None;
                // Gone before the door was fully open: it was still given leave.
                if s.waiting.take().is_some() {
                    self.report(Fact::Cleared { ship: item, station: self.stations[i].key });
                }
                self.stations[i].tower.left(item);
                self.report(Fact::Left { ship: item, station: self.stations[i].key });
                self.record_place(id, None);
            }
        }
        if let Some(i) = at.filter(|_| lifted) {
            if let Some(pad) = self.stations[i].pad_under(&self.world, &pose, self.tick) {
                self.shut_port(i, pad);
            }
        }
        if touched {
            self.jolt(id, speed);
        }
        // Or it slid on to its pad after touching the floor beside it, and has come to rest.
        let slid = down && self.ships[&id].at.is_none() && self.tick.0.is_multiple_of(10) && speed_over.distance(env.rest) < AT_REST;
        if touched || slid {
            let on = |s: &Station| s.pad_under(&self.world, &pose, self.tick).filter(|_| slid || at.is_some() || s.down_at_once(&self.world, &pose, self.tick));
            if let Some((i, pad)) = self.stations.iter().enumerate().find_map(|(i, s)| Some((i, on(s)?))) {
                self.touch_down(id, i, pad);
            }
        }
    }

    fn jolt(&mut self, ship: EntityId, speed: f64) {
        let hardest = self.knocks.entry(ship).or_default();
        *hardest = hardest.max(speed);
    }

    /// Each knock that hurts a crate is a save, so they are gathered up.
    fn feel_knocks(&mut self) {
        for (ship, speed) in std::mem::take(&mut self.knocks) {
            if let Err(e) = self.with_crates(|w, jobs, _, _| w.jolt(jobs, ship, speed)) {
                log("damage to crates", e);
            }
        }
    }

    /// Ships fly heavier with crates in the hold.
    fn weigh_cargo(&mut self) {
        let mut loads: BTreeMap<EntityId, Load> = BTreeMap::new();
        for (_, c) in self.work.crates().filter(|(_, c)| c.held.is_none()) {
            let FrameId::Interior(ship) = c.pose.frame else { continue };
            let Some(good) = self.jobs.content().goods.get(&c.good) else { continue };
            let load = loads.entry(ship).or_default();
            load.mass += good.crate_mass_kg;
            load.at += c.pose.pos * good.crate_mass_kg;
        }
        for (ship, mass, at) in self.rovers.iter().flat_map(|r| r.loads()) {
            let load = loads.entry(ship).or_default();
            load.mass += mass;
            load.at += at * mass;
        }
        for (id, s) in &mut self.ships {
            let load = loads.get(id).copied().unwrap_or_default();
            // Lighter parts than she was built with, or empty bays, count as less than nothing.
            let parts = self.combat.as_ref().map_or(0.0, |c| c.extra_mass(*id));
            let mass = load.mass + parts;
            s.state.cargo = Load { mass, at: if mass.abs() > 1.0 { load.at / mass } else { DVec3::ZERO } };
        }
    }

    fn touch_down(&mut self, id: EntityId, station: usize, pad: u16) {
        let s = self.ships.get_mut(&id).expect("caller has just seen it");
        let (item, last, back) = (s.item, s.pilot.unwrap_or(s.owner), s.at == Some(station));
        // No fines for trying one out.
        s.excused |= s.lent;
        let excused = std::mem::take(&mut s.excused);
        s.at = Some(station);
        s.state.landing = None;
        if let Some(w) = &mut self.wicks {
            w.landed(id);
        }
        let verdict = self.stations[station].tower.landed(item, pad);
        if back {
            return; // a hop on the same pad, perhaps on its way out: the door stays as it is
        }
        self.main_door(station, pad, false);
        if verdict == Landing::Unauthorised && !excused {
            let fine = self.jobs.content().new_player.landing_fine;
            let tx = TxId(rand::random());
            let pilot = self.people.iter().find(|(_, p)| p.seat.as_ref().is_some_and(|s| s.ship == id && s.name == PILOT)).map_or(last, |(a, _)| *a);
            if let Err(e) = self.jobs.fine(Ctx::new(tx, self.now), pilot, fine) {
                log("landing fine", e);
            }
        }
        self.tower_says(station, id, TowerLine::Landed);
        self.record_place(id, Some(station));
        self.report(Fact::Landed { ship: item, station: self.stations[station].key });
    }

    /// Saves where a ship now stands together with who owns it.
    fn record_place(&mut self, id: EntityId, station: Option<usize>) {
        let s = &self.ships[&id];
        if s.lent {
            return;
        }
        let mut ctx = Ctx::new(TxId(rand::random()), self.now);
        ctx.records.push(self.ship_record(s));
        // Together, or a kill after a crossing would put the glass back.
        ctx.records.extend(self.wicks.iter().flat_map(Wicks::records));
        // Her insides too, or a kill after a tow would bring the wreck back.
        let inside = self.combat.as_ref().and_then(|c| c.record(id));
        ctx.records.extend(inside.map(|r| RecordChange::put(crate::save::KIND_SYSTEMS, key(s.item), r)));
        let site = station.map(|i| self.stations[i].site);
        if let Err(e) = self.jobs.move_ship(ctx, s.item, site) {
            log("saving a ship's place", e);
        }
    }

    fn ship_record(&self, s: &Ship) -> RecordChange {
        RecordChange::put(KIND_SHIP, key(s.item), serde_json::to_vec(&self.saved_ship(s)).expect("finite numbers"))
    }
    fn saved_ship(&self, s: &Ship) -> SavedShip {
        let elsewhere = self.stations.iter().enumerate().filter(|(i, _)| s.at != Some(*i));
        let pad = elsewhere.map(|(_, st)| st).find_map(|st| Some((st.id, st.tower.pad(s.item)?)));
        let mut saved = SavedShip::of(&s.state, &s.levers, pad);
        saved.stowed = s.stowed;
        saved.lane = s.lane;
        (saved.along, saved.onward) = (s.along, s.onward);
        saved.borrower = s.pilot.filter(|p| *p != s.owner);
        saved.air = airlock::missing(s);
        saved
    }

    /// Saves the time and every ship. Called every few seconds and before stopping.
    pub fn save(&mut self) {
        self.settle_all_clothes();
        let mut records: Vec<_> = self.ships.values().filter(|s| !s.lent).map(|s| self.ship_record(s)).collect();
        records.extend(self.people.keys().filter_map(|who| self.person_record(*who)));
        records.extend(self.with_crates(|w, _, near, _| w.records(near)));
        records.extend(self.fight.iter().flat_map(|f| f.records()));
        records.extend(self.combat_records());
        records.extend(self.prize_records());
        records.extend(self.wicks.iter().flat_map(Wicks::records));
        records.extend(self.old_power.records(&self.doors));
        records.extend(self.tales.iter_mut().flat_map(Tales::records));
        records.extend(self.residents.as_mut().and_then(Residents::records));
        records.extend(self.deals.as_ref().and_then(Deals::events).map(|e| e.record()));
        records.extend(self.animals.iter_mut().flat_map(Animals::records));
        records.extend(self.rover_records());
        let now = self.now;
        records.extend(self.making.iter_mut().flat_map(|m| m.records(now)));
        records.push(RecordChange::put(KIND_WORLD, KEY_TICK, serde_json::to_vec(&self.tick.0).expect("a number")));
        let batch = Batch { tx: TxId(rand::random()), entries: Vec::new(), records };
        if let Err(e) = self.jobs.ledger_mut().commit(batch) {
            log("saving", e);
        }
    }

    // Seeing

    fn in_system(&self, pose: &Pose) -> DVec3 {
        self.near().in_system(pose)
    }

    /// Lists everything there is to see, as it is now. A new kind of thing is added here, with
    /// its `Spawn` in `look_around`; [`Sight`] does the rest.
    fn list(&self) -> Sight {
        let mut all = Sight::default();
        for (id, b) in self.buildings.iter().zip(scene()) {
            all.add(Kind::Place, sight::still(*id, b.pose));
        }
        for b in &self.doors.1 {
            all.add(Kind::Place, sight::still(b.id, b.built.pose));
        }
        for (id, s) in self.ships.iter().filter(|(_, s)| !s.in_store()) {
            let mut ajar = s.doors.not_shut().peekable();
            let open = ajar.peek().is_some() && cabin(&s.model).is_none_or(|c| ajar.any(|(n, _)| c.door(n).is_some_and(|d| d.is_outer())));
            all.add(Kind::Ship { open }, EntityState { id: *id, pose: s.state.pose, vel: s.state.vel, ship: Some(ShipVisible { dimmed: self.wicks.as_ref().map_or(0.0, |w| w.dimmed(*id)), ..s.state.visible }), person: None });
        }
        for (id, glow) in self.wicks.iter().flat_map(Wicks::embers) {
            all.add(Kind::Ember, sight::still(id, Pose { frame: FrameId::System, pos: glow.ember.at, rot: DQuat::IDENTITY }));
        }
        let held: HashMap<AccountId, EntityId> = self.work.crates().filter_map(|(id, c)| Some((c.held?, id))).collect();
        for (who, p) in &self.people {
            let helmet = p.suit.helmet || self.fight.as_ref().is_some_and(|f| f.helmet_on(*who));
            let person = PersonVisible { carrying: held.get(who).copied().or_else(|| self.part_in_hands(*who).map(|u| u.0)), tool: p.tool.map(|t| t.0), tool_on: p.tool.is_some_and(|t| t.1), reading: p.reading, ..p.foot.visible(helmet) };
            let at_glass = p.seat.as_ref().is_some_and(|s| s.name == PILOT);
            all.add_in(self.copies.of(*who), Kind::Person { at_glass }, EntityState { id: p.id, pose: p.pose(), vel: p.foot.velocity(), ship: None, person: Some(person) });
        }
        for (id, c) in self.work.crates() {
            if let Some(pose) = self.work.pose(id, &self.near()) {
                all.add_in(c.held.and_then(|who| self.copies.of(who)), Kind::Crate, sight::still(id, pose));
            }
        }
        for (id, _, pose, foot) in self.fight.iter().flat_map(|f| f.others()) {
            let kind = if foot.is_some() { Kind::Person { at_glass: false } } else { Kind::Crate };
            let vel = foot.map_or(Velocity::default(), |(f, _)| f.velocity());
            all.add(kind, EntityState { id, pose, vel, ship: None, person: foot.map(|(f, helmet)| f.visible(helmet)) });
        }
        for (id, pose, vel, person) in self.loaders.seen() {
            all.add(Kind::Person { at_glass: false }, EntityState { id, pose, vel, ship: None, person: Some(person) });
        }
        for (id, r) in self.rovers.iter().flat_map(|r| r.states()) {
            all.add(Kind::Rover, EntityState { id, pose: r.pose, vel: r.vel, ship: None, person: None });
        }
        for a in self.animals.iter().flat_map(Animals::shown) {
            all.add(Kind::Animal { reach: a.reach as u16 }, a.state.clone());
        }
        self.list_traffic(&mut all);
        self.list_combat(&mut all);
        all.finish(&self.world, &self.doors, self.tick);
        all.compare(&self.sight);
        all
    }

    fn tell_of_straps(&mut self) {
        let mut now: Vec<_> = self.work.crates().filter(|(_, c)| c.strapped).map(|(id, c)| (id, c.on.map(|o| o.0))).collect();
        now.sort_unstable();
        if now == self.strapped {
            return;
        }
        let was = std::mem::replace(&mut self.strapped, now);
        let new: Vec<_> = self.strapped.iter().filter(|id| was.binary_search(id).is_err()).map(|(id, on)| (*id, true, *on)).collect();
        let loose = was.into_iter().filter(|id| self.strapped.binary_search(id).is_err()).map(|(id, _)| (id, false, None));
        for (id, strapped, on) in loose.chain(new).collect::<Vec<_>>() {
            self.send_seen(id, GameEvent::CrateStrapped { id, strapped, on });
        }
    }

    /// Tells a player what has come into view and what has gone. Whatever is not in `known` is
    /// never sent, so [`Sight::look`] is the one place that decides what a player may know.
    fn look_around(&mut self, who: AccountId) {
        let Some(me) = self.people.get(&who) else { return };
        let (seen, detail) = look_from(&self.sight, me);
        self.saw(who, seen, detail);
    }

    fn saw(&mut self, who: AccountId, seen: Vec<EntityId>, detail: f64) {
        let Some(me) = self.people.get_mut(&who) else { return };
        me.detail = detail;
        if seen == me.known {
            return;
        }
        let was = std::mem::replace(&mut me.known, seen);
        let now = &me.known;
        let gone: Vec<_> = was.iter().copied().filter(|id| now.binary_search(id).is_err()).collect();
        let mut new: Vec<_> = now.iter().copied().filter(|id| was.binary_search(id).is_err()).collect();
        self.sight.in_order(&mut new);
        for id in gone {
            self.send(who, ToClient::Despawn { id });
        }
        for id in new {
            if let Some((b, doors)) = self.building(id).and_then(|i| self.doors.get(i)) {
                let base = || self.making.as_ref().and_then(|m| m.homes()?.looks(id));
                let kind = base().unwrap_or_else(|| EntityKind::Place { name: b.name.into() });
                let open: Vec<_> = doors.not_shut().map(|(n, h)| (n.to_owned(), h as f32)).collect();
                self.send(who, ToClient::Spawn { id, item: None, kind, pose: b.pose });
                for (point, open) in open {
                    self.send(who, ToClient::Event(GameEvent::PointChanged { target: id, point, open }));
                }
                self.tell_taxis(who, id);
                for seam in self.mining.as_ref().map_or(Vec::new(), |m| m.seams_of(id, self.now)) {
                    self.send(who, ToClient::Event(seam));
                }
            } else if let Some(s) = self.ships.get(&id) {
                let kind = EntityKind::Ship { model: s.model.clone() };
                self.send(who, ToClient::Spawn { id, item: Some(s.item), kind, pose: s.state.pose });
                if self.wicks.as_ref().is_some_and(|w| w.just_came(id)) {
                    self.send(who, ToClient::Event(GameEvent::Wick { ship: id, news: WickNews::Crossed }));
                }
                let mut open: Vec<_> = self.ships[&id].doors.not_shut().map(|(n, h)| (n.to_owned(), h as f32)).collect();
                open.extend(airlock::missing(&self.ships[&id]).into_iter().map(|(room, p)| (format!("air_{room}"), p as f32)));
                for (point, open) in open {
                    self.send(who, ToClient::Event(GameEvent::PointChanged { target: id, point, open }));
                }
            } else if let Some(c) = self.traffic.as_ref().and_then(|t| t.get(id)) {
                let (kind, pose) = (EntityKind::Ship { model: c.model.into() }, c.state().pose);
                self.send(who, ToClient::Spawn { id, item: None, kind, pose });
            } else if let Some((them, p)) = self.people.iter().find(|(_, p)| p.id == id) {
                let looks = self.circles.as_ref().and_then(|c| c.intro(*them, id));
                let spawn = ToClient::Spawn { id, item: None, kind: EntityKind::Person { name: p.name.clone(), player: true, look: p.look, outfit: p.clothes.outfit.clone() }, pose: p.pose() };
                let seat = p.seat.clone();
                self.send(who, spawn);
                if let Some(s) = seat {
                    self.send(who, ToClient::Event(GameEvent::Seated { who: id, ship: s.ship, seat: s.name }));
                }
                if let Some(news) = looks {
                    self.send(who, ToClient::Event(GameEvent::Social(news)));
                }
                self.introduce(who, id);
            } else if let (Some(c), Some(pose)) = (self.work.get(id), self.work.pose(id, &self.near())) {
                let (item, good) = (c.item, c.good.clone());
                self.send(who, ToClient::Spawn { id, item: Some(item), kind: EntityKind::Crate { good }, pose });
                let strapped = self.strapped.iter().find(|s| s.0 == id).map(|s| s.1);
                if let Some(on) = strapped {
                    self.send(who, ToClient::Event(GameEvent::CrateStrapped { id, strapped: true, on }));
                }
            } else if let Some((kind, pose)) = self.fight.as_ref().and_then(|f| f.other(id)) {
                self.send(who, ToClient::Spawn { id, item: None, kind, pose });
                self.introduce(who, id);
            } else if let Some((kind, pose)) = self.loaders.intro(id) {
                self.send(who, ToClient::Spawn { id, item: None, kind, pose });
            } else if let Some((kind, pose, does)) = self.animals.as_ref().and_then(|a| a.intro(id)) {
                self.send(who, ToClient::Spawn { id, item: None, kind, pose });
                self.send(who, ToClient::Event(does));
            } else if let Some((kind, pose, news)) = self.rovers.as_ref().and_then(|r| r.intro(id)) {
                self.send(who, ToClient::Spawn { id, item: None, kind, pose });
                self.send(who, ToClient::Event(news));
                let riders: Vec<_> = self.people.values().filter_map(|p| Some((p.id, p.seat.as_ref().filter(|s| s.ship == id)?.name.clone()))).collect();
                for (rider, seat) in riders {
                    self.send(who, ToClient::Event(GameEvent::Seated { who: rider, ship: id, seat }));
                }
            } else if let Some(glow) = self.wicks.as_ref().and_then(|w| w.ember(id)) {
                let kind = EntityKind::Ember { life: glow.life as f32 / TICK_HZ as f32, left: glow.left(self.tick) as f32 };
                let pose = Pose { frame: FrameId::System, pos: glow.ember.at, rot: DQuat::IDENTITY };
                self.send(who, ToClient::Spawn { id, item: None, kind, pose });
            }
            self.introduce_combat(who, id);
        }
    }

    fn introduce(&mut self, who: AccountId, about: EntityId) {
        for event in self.fight.as_ref().map(|f| f.intro(about)).unwrap_or_default() {
            self.send(who, ToClient::Event(event));
        }
    }

    /// What one player sees now, and the exact state of whatever they control. Lists everything
    /// afresh, so with many players [`Host`](crate::host::Host) shares one list instead.
    pub fn snapshot(&self, who: AccountId) -> Option<(Snapshot, Option<Own>)> {
        let (mut snap, own) = self.own_view(who)?;
        let (me, sight) = (self.people.get(&who)?, self.list());
        snap.entities = sight.states(&sight.pick(me.id, &me.known, self.tick)).cloned().collect();
        Some((snap, own))
    }

    /// Everything there is to see as of the last tick.
    pub fn sight(&self) -> &Sight {
        &self.sight
    }

    /// Which of those things go in the next snapshot of each of these players, as places in
    /// [`Sight::encode`].
    pub fn picked(&self, who: &[AccountId]) -> Vec<Vec<usize>> {
        let (people, sight, tick) = (&self.people, &self.sight, self.tick);
        side_by_side(who, |w| people.get(w).map_or(Vec::new(), |me| sight.pick(me.id, &me.known, tick)))
    }

    /// For each of these who are speaking: what they are in the world, and who hears them. Both
    /// must be able to see each other, so a voice never gives away someone hidden, and a hull
    /// keeps sound in both ways.
    pub fn hearing(&self, speaking: &[AccountId]) -> HashMap<AccountId, (EntityId, Vec<AccountId>)> {
        let here = |a: &AccountId| self.people.get(a).filter(|p| p.gone.is_none());
        let who: HashMap<EntityId, AccountId> = self.people.iter().filter(|(_, p)| p.gone.is_none()).map(|(a, p)| (p.id, *a)).collect();
        let mut out: HashMap<_, _> = speaking.iter().filter_map(|a| Some((*a, (here(a)?.id, Vec::new())))).collect();
        let mut heard: HashMap<AccountId, Vec<(f64, AccountId)>> = HashMap::new();
        for speaker in out.keys() {
            let me = &self.people[speaker];
            for (id, a) in me.known.iter().filter(|id| **id != me.id).filter_map(|id| Some((*id, *who.get(id)?))) {
                let far = self.sight.apart(me.id, id).unwrap_or(f64::INFINITY);
                if far < RANGE && self.people[&a].known.binary_search(&me.id).is_ok() && !self.blocked(*speaker, a) {
                    heard.entry(a).or_default().push((far, *speaker));
                }
            }
        }
        for (listener, mut near) in heard {
            near.sort_by(|a, b| a.0.total_cmp(&b.0));
            for (_, speaker) in near.into_iter().take(MOST_VOICES) {
                if let Some((_, to)) = out.get_mut(&speaker) {
                    to.push(listener);
                }
            }
        }
        out
    }

    /// A player's snapshot without the things round them.
    pub fn own_view(&self, who: AccountId) -> Option<(Snapshot, Option<Own>)> {
        let me = self.people.get(&who)?;
        let aboard = me.seat.as_ref().and_then(|s| self.ships.get(&s.ship));
        let own_ship = me.seat.as_ref().zip(aboard).map(|(seat, s)| {
            let heat = self.combat.as_ref().and_then(|c| c.systems(seat.ship)).map_or(0.0, |(s, _)| tl_systems::heat_share(s));
            tl_core::ship::ShipOwn { heat: heat as f32, ..s.state.own(&self.specs[&s.model]) }
        });
        let own = match self.flying(who) {
            Some(id) => {
                let wick = self.wicks.as_ref().and_then(|w| w.get(id)).map(|f| Box::new(*f));
                Own::Ship { id, state: Box::new(self.ships[&id].state.clone()), wick }
            }
            None if self.driving(who).is_some() => {
                let id = self.driving(who)?;
                Own::Rover { id, state: Box::new(self.rovers.as_ref()?.get(id)?.state) }
            }
            None => Own::Person { id: me.id, state: Box::new(me.foot) },
        };
        let mut own_person = me.suit.own();
        // Air can press well enough and still be bad to breathe.
        if own_person.outside == Outside::Safe {
            own_person.outside = me.outside;
        }
        if let Some(f) = &self.fight {
            let hurt = f.own(who);
            (own_person.limbs, own_person.suit_leak) = (hurt.limbs, hurt.suit_leak);
        }
        Some((Snapshot { tick: self.tick, acked_input: Tick(0), entities: Vec::new(), own_ship, own_person: Some(own_person) }, Some(own)))
    }
}

/// Whether someone standing at `feet` is where a box is.
fn person_in_way(b: &Block, feet: DVec3) -> bool {
    person_within(b, feet, GIRTH)
}

/// The same, with so many metres to spare before and behind the leaf. The way it slides, along its width, keeps `GIRTH`.
fn person_within(b: &Block, feet: DVec3, girth: f64) -> bool {
    let along = b.rot * DVec3::X;
    [GIRTH + 0.05, 1.3].into_iter().any(|up| match b.nearest(feet + DVec3::Y * up) {
        Nearest::Outside(p) => {
            let off = p - (feet + DVec3::Y * up);
            off.length() < GIRTH && off.reject_from_normalized(along).length() < girth
        }
        Nearest::Inside { .. } => true,
    })
}

/// Whether someone with their feet here stands on this part of a lift, or has jumped from it.
fn rides(part: &Block, feet: DVec3) -> bool {
    part.top(feet.x, feet.z).is_some_and(|top| (top - 0.2..top + 2.0).contains(&feet.y))
}

fn person_key(who: AccountId) -> String {
    format!("{:016x}", who.0)
}

fn done(what: &str, r: Result<Outcome, JobError>) -> Result<(), Refusal> {
    r.map(|_| ()).map_err(|e| refusal(what, e))
}

fn refusal(what: &str, e: JobError) -> Refusal {
    match e {
        JobError::Refused(r) => r,
        // Our fault, not the player's. They may try again.
        e => {
            log(what, e);
            Refusal::Busy
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_slate_takes_an_arm_that_does_nothing_else() {
        let free = standing(&Pose { frame: FrameId::Body(body::CORRIN), pos: DVec3::ZERO, rot: DQuat::IDENTITY });
        assert!(has_arm_free(&free));
        assert!(has_arm_free(&FootState { stance: Stance::Float, ..free }));
        for stance in [Stance::Swim, Stance::Climb, Stance::Seated] {
            assert!(!has_arm_free(&FootState { stance, ..free }), "{stance:?}");
        }
        assert!(!has_arm_free(&FootState { carrying: Some(EntityId(3)), ..free }));
        assert!(!has_arm_free(&FootState { stance: Stance::Float, holding: true, ..free }));
    }
}
