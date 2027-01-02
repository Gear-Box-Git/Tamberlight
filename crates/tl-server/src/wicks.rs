//! Which ships carry a Wick drive, and the embers they leave. The drive itself is in
//! `tl_flight::wick`, how it works in the star system in `tl_sim::wick`, and the design in
//! `docs/WICK_DRIVE.md`. Off unless the server is started with `--preview wick`.

use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet, HashMap};
use tl_core::{ship::PilotInput, AccountId, EntityId, ItemId, Tick, TICK_HZ};
use tl_flight::{
    flame::Pull,
    wick::{fight_hold, fits, Ember, Event, Hold, PlotError, Wick, WickSpec},
    ShipSpec, ShipState,
};
use tl_ledger::RecordChange;
use tl_sim::{wick, wick::Fitted, AllDoors};
use tl_world::World;

use crate::save::key;

/// One record for each ship with a drive.
pub const KIND_WICK: &str = "ship_wick";
/// Metres within which people see an ember, and within which they can read where it leads.
pub const SEE_EMBER: f64 = 100_000.0;
pub const READ_EMBER: f64 = 5_000.0;

const SECOND: u64 = TICK_HZ as u64;

/// What a crossing left behind.
#[derive(Clone, Debug)]
pub struct Glow {
    pub ember: Ember,
    /// Who was flying.
    pub who: AccountId,
    pub lit: Tick,
    /// Ticks it lasts from then.
    pub life: u64,
    /// Who has been told where it leads, so each is told once.
    read: BTreeSet<AccountId>,
}

impl Glow {
    /// Seconds left.
    pub fn left(&self, now: Tick) -> f64 {
        (self.lit.0 + self.life).saturating_sub(now.0) as f64 / SECOND as f64
    }
}

pub struct Aboard {
    item: ItemId,
    /// On loan, so never saved.
    lent: bool,
    fitted: Fitted,
    hit: Option<Tick>,
    /// A net or a tether, for as long as whoever set it says so.
    caught: Option<Hold>,
}

impl Aboard {
    /// Flies the ship this drive is in for one tick, in place of `step_ship`.
    pub fn step(&mut self, state: &mut ShipState, levers: &PilotInput, spec: &ShipSpec, world: &World, doors: &AllDoors, now: Tick) -> Option<Event> {
        let since = self.hit.map(|t| now.0.saturating_sub(t.0) as f64 / SECOND as f64);
        self.fitted.hold = fight_hold(since).or(self.caught);
        wick::step_fitted(state, &mut self.fitted, levers, spec, world, doors, now)
    }
}

#[derive(Default)]
pub struct Wicks {
    fits: BTreeMap<String, WickSpec>,
    aboard: BTreeMap<EntityId, Aboard>,
    embers: BTreeMap<EntityId, Glow>,
    saved: HashMap<String, Wick>,
}

/// What is saved of a drive. A plotted crossing is not: the pilot plots again.
#[derive(Serialize, Deserialize)]
struct Saved {
    glass: f64,
    #[serde(default)]
    rest: f64,
}

fn read((k, v): (String, Vec<u8>)) -> Option<(String, Wick)> {
    match serde_json::from_slice::<Saved>(&v) {
        Ok(s) if s.glass.is_finite() && s.rest.is_finite() => Some((k, Wick { glass: s.glass.max(0.0), rest: s.rest.max(0.0), ..Wick::default() })),
        _ => {
            eprintln!("saved drive {k} unreadable, filling it");
            None
        }
    }
}

impl Wicks {
    /// `records` are the saved ones of [`KIND_WICK`].
    pub fn new(records: Vec<(String, Vec<u8>)>) -> Self {
        Self { fits: fits(), saved: records.into_iter().filter_map(read).collect(), ..Self::default() }
    }

    /// How a ship's drive was when it left another server. Call before [`Wicks::add`].
    pub fn moved_in(&mut self, records: Vec<(String, Vec<u8>)>) {
        self.saved.extend(records.into_iter().filter_map(read));
    }

    /// Gives a ship its drive, if its kind can carry one. Until shops sell drives and lampglass,
    /// everyone has theirs, with a full rack to begin with.
    pub fn add(&mut self, ship: EntityId, item: ItemId, model: &str) {
        let Some(drive) = self.fits.get(model).copied() else { return };
        let mut wick = self.saved.remove(&key(item)).unwrap_or(Wick::full(&drive));
        wick.glass = wick.glass.min(drive.glass);
        wick.rest = wick.rest.min(drive.rest);
        self.aboard.insert(ship, Aboard { item, lent: false, fitted: Fitted { drive, wick, hold: None, damp: None }, hit: None, caught: None });
    }

    /// The drive of a ship on loan, which is never saved.
    pub fn lend(&mut self, ship: EntityId, item: ItemId, model: &str) {
        self.add(ship, item, model);
        if let Some(a) = self.aboard.get_mut(&ship) {
            a.lent = true;
        }
    }

    pub fn remove(&mut self, ship: EntityId) {
        // Remembered in case it comes out of store again.
        if let Some(a) = self.aboard.remove(&ship).filter(|a| !a.lent) {
            self.saved.insert(key(a.item), a.fitted.wick);
        }
    }

    /// Fresh rods and no rest to wait for.
    pub fn refill(&mut self, ship: EntityId) {
        if let Some(f) = self.get_mut(ship) {
            (f.wick.glass, f.wick.rest) = (f.drive.glass, 0.0);
        }
    }

    pub fn get(&self, ship: EntityId) -> Option<&Fitted> {
        self.aboard.get(&ship).map(|a| &a.fitted)
    }

    /// For tests and moderators' tools.
    pub fn get_mut(&mut self, ship: EntityId) -> Option<&mut Fitted> {
        self.aboard.get_mut(&ship).map(|a| &mut a.fitted)
    }

    /// Every ship with a drive.
    pub fn fitted(&self) -> impl Iterator<Item = EntityId> + '_ {
        self.aboard.keys().copied()
    }

    /// How many of a ship's lights are out, 0..=1.
    pub fn dimmed(&self, ship: EntityId) -> f32 {
        self.get(ship).map_or(0.0, Fitted::dimmed)
    }

    /// The ship came out of a crossing within the last second, so whoever first sees it now saw it come.
    pub fn just_came(&self, ship: EntityId) -> bool {
        self.get(ship).is_some_and(|f| f.wick.rest > 0.0 && f.wick.came < 1.0)
    }

    /// The ship gave or took a hit, shields included. Holds the drive for a while.
    pub fn hit(&mut self, ship: EntityId, now: Tick) {
        if let Some(a) = self.aboard.get_mut(&ship) {
            a.hit = Some(now);
        }
    }

    /// A net or tether is on the ship, or is no longer.
    pub fn catch(&mut self, ship: EntityId, by: Option<Hold>) {
        if let Some(a) = self.aboard.get_mut(&ship) {
            a.caught = by;
        }
    }

    /// Fresh rods, until shops sell them.
    pub fn landed(&mut self, ship: EntityId) {
        if let Some(f) = self.get_mut(ship) {
            f.wick.glass = f.drive.glass;
        }
    }

    /// What the dampers out there do to each ship this tick. To those not named, nothing.
    pub fn damp(&mut self, pulls: &BTreeMap<EntityId, Pull>) {
        for (id, a) in &mut self.aboard {
            a.fitted.damp = pulls.get(id).copied();
        }
    }

    pub fn clear(&mut self, ship: EntityId) {
        if let Some(f) = self.get_mut(ship) {
            f.wick.crossing = None;
        }
    }

    /// `None` if the ship has no drive.
    pub fn plot(&mut self, world: &World, ship: EntityId, state: &mut ShipState, spec: &ShipSpec, to: u16, now: Tick) -> Option<Result<(), PlotError>> {
        let f = self.get_mut(ship)?;
        let scatter = [roll(now.0, ship.0), roll(ship.0, now.0)];
        Some(wick::plot_crossing(world, state, spec, f, to, scatter, now))
    }

    /// Every drive there is, in order of the ships' ids.
    pub fn drives(&mut self) -> impl Iterator<Item = (EntityId, &mut Aboard)> {
        self.aboard.iter_mut().map(|(id, a)| (*id, a))
    }

    pub fn leave_ember(&mut self, id: EntityId, ember: Ember, who: AccountId, wanted: bool, now: Tick) {
        let life = (Ember::seconds(wanted) * SECOND as f64) as u64;
        // Whoever flew it knows where they went.
        self.embers.insert(id, Glow { ember, who, lit: now, life, read: BTreeSet::from([who]) });
    }

    pub fn embers(&self) -> impl Iterator<Item = (EntityId, &Glow)> {
        self.embers.iter().map(|(id, g)| (*id, g))
    }

    pub fn ember(&self, id: EntityId) -> Option<&Glow> {
        self.embers.get(&id)
    }

    /// Puts out the old ones.
    pub fn fade(&mut self, now: Tick) {
        self.embers.retain(|_, g| now.0 < g.lit.0 + g.life);
    }

    /// Embers this person has just come close enough to read.
    pub fn read(&mut self, who: AccountId, at: glam::DVec3) -> Vec<(EntityId, Ember)> {
        let near = self.embers.iter_mut().filter(|(_, g)| g.ember.at.distance(at) < READ_EMBER);
        near.filter_map(|(id, g)| g.read.insert(who).then_some((*id, g.ember))).collect()
    }

    pub fn records(&self) -> Vec<RecordChange> {
        let one = |a: &Aboard| {
            let w = a.fitted.wick;
            RecordChange::put(KIND_WICK, key(a.item), serde_json::to_vec(&Saved { glass: w.glass, rest: w.rest }).expect("finite numbers"))
        };
        self.aboard.values().filter(|a| !a.lent).map(one).collect()
    }
}

/// A number from -1 to 1 that differs from tick to tick and ship to ship.
fn roll(a: u64, b: u64) -> f64 {
    let mut x = a.wrapping_mul(0x9E37_79B9_7F4A_7C15) ^ b.rotate_left(32);
    x = (x ^ (x >> 30)).wrapping_mul(0xBF58_476D_1CE4_E5B9);
    x = (x ^ (x >> 27)).wrapping_mul(0x94D0_49BB_1331_11EB);
    (x ^ (x >> 31)) as f64 / u64::MAX as f64 * 2.0 - 1.0
}
