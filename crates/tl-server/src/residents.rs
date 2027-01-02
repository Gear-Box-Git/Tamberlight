//! The 5,000 simulated residents (`tl_residents`). Where each of them is follows from the towns' clock. Once
//! in each of its minutes, buildings with a player near let a few of those who are there be seen, and everyone near is told
//! who. They are only for show: not solid, and not in the snapshots. Once a real day their moods change with
//! what the shops ran short of, and that is all that is saved.

use crate::tales::Visitor;
use glam::DVec3;
use serde::{Deserialize, Serialize};
use std::{
    collections::{BTreeMap, HashMap},
    path::Path,
};
use tl_core::{
    msg::Refusal,
    story::{Local, LocalNews, Said},
    AccountId, Pose, Tick, Velocity,
};
use tl_jobs::{JobError, Jobs};
use tl_ledger::{RecordChange, Storage};
use tl_market::Market;
use tl_residents::{
    clock,
    crowd::{Awake, Crowd},
    residents::{SavedPopulation, Supply, Talk, DAY},
    stage::{Near, TALK},
    Library, Population, Setting,
};
use tl_sim::Built;
use tl_world::World;

pub const KIND_RESIDENTS: &str = "residents";
const KEY: &str = "all";
/// A place that keeps this share of its usual stock has all it needs of something.
const ENOUGH: f64 = 0.5;
/// Players this near to where people stand hear who is there, metres, and are forgotten a little further on.
const NEAR: f64 = 120.0;
const FAR: f64 = 140.0;
/// Each player is looked at this often, in ticks, a few in every tick.
const LOOK: u64 = 30;

#[derive(Serialize, Deserialize)]
struct Saved {
    day: u64,
    people: SavedPopulation,
}

/// A building where residents stand.
struct Hall {
    built: &'static Built,
    /// Built alike, this is number `which` of `of`.
    which: u32,
    of: u32,
    spots: Vec<u16>,
    /// The middle of them, in the building's own axes, and how far they reach.
    middle: DVec3,
    reach: f64,
    crowd: Crowd,
    /// Where each was last seen, so that someone about to go still answers.
    seen: BTreeMap<u32, u16>,
    /// The town's minute the crowd is of. `None` while no player is near.
    minute: Option<u64>,
    /// Changes whenever the crowd does.
    version: u64,
}

pub struct Residents {
    setting: Setting,
    people: Population,
    supply: Supply,
    awake: Awake,
    /// Of the town's clock.
    minute: u64,
    /// The last real day whose shortages have been felt.
    day: u64,
    changed: bool,
    halls: Vec<Hall>,
    /// What each player was last told: which hall, and its version then.
    told: HashMap<AccountId, (usize, u64)>,
    versions: u64,
    out: Vec<(AccountId, LocalNews)>,
}

fn refused(e: impl std::fmt::Display) -> String {
    format!("residents: {e}")
}

impl Residents {
    /// `now` is in seconds.
    pub fn open<S: Storage>(jobs: &mut Jobs<S>, data: &Path, tick: Tick, now: u64) -> Result<Self, String> {
        let setting = Library::load(data).map_err(|e| e.to_string())?.setting;
        let saved = jobs.ledger_mut().records(KIND_RESIDENTS).map_err(refused)?.into_iter().next();
        let saved: Option<Saved> = saved.map(|(_, bytes)| serde_json::from_slice(&bytes)).transpose().map_err(refused)?;
        let (minute, today) = (clock::minute(tick), now / 60 / DAY);
        let (people, day) = saved.map_or_else(|| (Population::new(&setting, rand::random()), today), |s| (Population::load(&setting, &s.people), s.day));
        let halls = halls(&setting);
        Ok(Self { awake: Awake::at(&people, &setting, minute), setting, people, supply: Supply::default(), minute, day, changed: true, halls, told: HashMap::new(), versions: 0, out: Vec::new() })
    }

    pub fn people(&self) -> &Population {
        &self.people
    }

    pub fn setting(&self) -> &Setting {
        &self.setting
    }

    pub fn take_out(&mut self) -> Vec<(AccountId, LocalNews)> {
        std::mem::take(&mut self.out)
    }

    pub fn left(&mut self, who: AccountId) {
        self.told.remove(&who);
    }

    /// What has changed since the last save: a few tens of kilobytes, once a day.
    pub fn records(&mut self) -> Option<RecordChange> {
        let saved = || Saved { day: self.day, people: self.people.save(&self.setting) };
        std::mem::take(&mut self.changed).then(|| RecordChange::put(KIND_RESIDENTS, KEY, serde_json::to_vec(&saved()).expect("plain data")))
    }

    /// Everyone at these places as they will feel after some news, and the record of it. Save that, then
    /// [`adopt`](Self::adopt) them.
    pub fn cheered(&self, places: &[String], by: i32) -> (Population, RecordChange) {
        let mut people = self.people.clone();
        places.iter().for_each(|p| people.cheer(&self.setting, p, by));
        let saved = Saved { day: self.day, people: people.save(&self.setting) };
        (people, RecordChange::put(KIND_RESIDENTS, KEY, serde_json::to_vec(&saved).expect("plain data")))
    }
    /// Reads them again after storage failed. A day felt but not saved is felt again at the next minute.
    pub fn reload<S: Storage>(&mut self, jobs: &mut Jobs<S>) -> Result<(), JobError> {
        let row = jobs.ledger_mut().records(KIND_RESIDENTS)?.into_iter().next();
        if let Some((_, bytes)) = row {
            let s: Saved = serde_json::from_slice(&bytes).map_err(|e| JobError::BadRecord(refused(e)))?;
            (self.people, self.day) = (Population::load(&self.setting, &s.people), s.day);
        }
        Ok(())
    }
    pub fn adopt(&mut self, people: Population) {
        self.people = people;
    }

    /// `players` are all who are here and where they stand or fly.
    pub fn step(&mut self, world: &World, tick: Tick, now: u64, market: Option<&Market>, players: impl Iterator<Item = (AccountId, Pose)>) {
        let minute = clock::minute(tick);
        if minute != self.minute {
            self.minute = minute;
            self.supply = market.map(|m| supply(&self.setting, m)).unwrap_or_default();
            self.pass_days(now / 60 / DAY);
            self.awake = Awake::at(&self.people, &self.setting, minute);
            // Halls with nobody near empty out until someone comes.
            let mut used = vec![false; self.halls.len()];
            self.told.values().for_each(|(h, _)| used[*h] = true);
            for (h, used) in self.halls.iter_mut().zip(used) {
                if used { h.refresh(&self.setting, &self.awake, minute, &mut self.versions) } else { h.minute = None }
            }
        }
        for (who, pose) in players {
            if tick.0.wrapping_add(who.0 as u64).is_multiple_of(LOOK) {
                self.look(world, tick, who, &pose);
            }
        }
    }

    /// Several at once after the server was off, but no more than a week of them.
    fn pass_days(&mut self, today: u64) {
        for day in self.day.max(today.saturating_sub(7))..today {
            self.people.day(&self.setting, day as u32, &self.supply);
            self.changed = true;
        }
        self.day = today;
    }

    fn look(&mut self, world: &World, tick: Tick, who: AccountId, pose: &Pose) {
        let before = self.told.get(&who).copied();
        let away = |h: &Hall| h.away(world, tick, pose);
        let nearest = self.halls.iter().enumerate().map(|(i, h)| (i, away(h))).min_by(|a, b| a.1.total_cmp(&b.1));
        let Some((i, _)) = nearest.filter(|(_, d)| *d < if before.is_some() { FAR } else { NEAR }) else {
            if before.is_some() {
                self.told.remove(&who);
                self.out.push((who, LocalNews::Here { people: Vec::new() }));
            }
            return;
        };
        let hall = &mut self.halls[i];
        if hall.minute != Some(self.minute) {
            hall.refresh(&self.setting, &self.awake, self.minute, &mut self.versions);
        }
        if before == Some((i, hall.version)) {
            return;
        }
        self.told.insert(who, (i, hall.version));
        let person = |(spot, id): (u16, u32)| Some(Local { id, name: self.people.name(&self.setting, self.people.get(id)?), spot });
        self.out.push((who, LocalNews::Here { people: hall.crowd.iter().filter_map(person).collect() }));
    }

    /// A word with one of those the player was told of. `events` are places and kinds, from `Events::talk`.
    pub fn greet(&mut self, world: &World, tick: Tick, v: &Visitor, id: u32, events: &[(String, String)]) -> Result<(), Refusal> {
        let (hall, _) = *self.told.get(&v.who).ok_or(Refusal::TooFar)?;
        let hall = &self.halls[hall];
        let stand = &self.setting.stands[usize::from(*hall.seen.get(&id).ok_or(Refusal::Gone)?)];
        let there = hall.built.out(DVec3::from(stand.spot.at), glam::DQuat::IDENTITY);
        let away = world.change_frame(&v.feet, &Velocity::default(), there.frame, tick).map_or(f64::INFINITY, |(p, _)| p.pos.distance(there.pos));
        if v.aboard.is_some() || away > TALK {
            return Err(Refusal::TooFar);
        }
        let who = self.people.get(id).ok_or(Refusal::Gone)?;
        let line = self.people.small_talk(&self.setting, who, &Talk { minute: self.minute, at: &stand.address, supply: &self.supply, events });
        let line = Said { id: line.id.clone(), who: line.who.clone(), text: line.text.clone() };
        self.out.push((v.who, LocalNews::Says { name: self.people.name(&self.setting, who), line }));
        Ok(())
    }
}

impl Hall {
    fn away(&self, world: &World, tick: Tick, from: &Pose) -> f64 {
        let middle = self.built.out(self.middle, glam::DQuat::IDENTITY);
        world.change_frame(from, &Velocity::default(), middle.frame, tick).map_or(f64::INFINITY, |(p, _)| p.pos.distance(middle.pos) - self.reach)
    }

    fn refresh(&mut self, setting: &Setting, awake: &Awake, minute: u64, versions: &mut u64) {
        if self.minute.is_none() {
            self.seen.clear();
            self.crowd = Crowd::default();
        }
        let before = self.crowd.clone();
        self.crowd.refresh(setting, awake, &self.spots, self.which, self.of, minute);
        self.seen.extend(self.crowd.iter().map(|(s, r)| (r, s)));
        if self.minute.is_none() || before != self.crowd {
            *versions += 1;
            self.version = *versions;
        }
        self.minute = Some(minute);
    }
}

/// Every building of this world that has spots.
fn halls(setting: &Setting) -> Vec<Hall> {
    let mut named: BTreeMap<&str, Vec<u16>> = BTreeMap::new();
    for (i, s) in (0u16..).zip(&setting.stands) {
        if let Near::Place(name) = &s.spot.near {
            named.entry(name).or_default().push(i);
        }
    }
    let mut out = Vec::new();
    for (name, spots) in named {
        let at = |s: &u16| DVec3::from(setting.stands[usize::from(*s)].spot.at);
        let middle = spots.iter().map(at).sum::<DVec3>() / spots.len() as f64;
        let reach = spots.iter().map(|s| at(s).distance(middle)).fold(0.0, f64::max);
        let alike: Vec<_> = tl_sim::scene().iter().filter(|b| b.name == name).collect();
        let of = alike.len() as u32;
        out.extend((0..).zip(alike).map(|(which, built)| Hall { built, which, of, spots: spots.clone(), middle, reach, crowd: Crowd::default(), seen: BTreeMap::new(), minute: None, version: 0 }));
    }
    out
}

/// How well each place is stocked with what its people need. Places without shops of their own live off
/// what the ships bring, and want for nothing.
fn supply(setting: &Setting, market: &Market) -> Supply {
    let mut out = Supply::default();
    for place in market.spec().places.iter().filter(|p| setting.home(&p.key).is_some()) {
        for need in &setting.rules.needs {
            let Some(shelf) = place.shelves.iter().find(|s| s.good == need.good) else { continue };
            let have = market.stock(&place.key, &need.good).unwrap_or(0);
            out.set(&place.key, &need.good, have as f64 / (shelf.stock as f64 * ENOUGH));
        }
    }
    out
}
