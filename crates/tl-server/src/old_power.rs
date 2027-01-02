//! Old places that somebody can bring back to life, such as the ruins of First Landing. Their switches are thrown
//! first, then the generator starts, and then their old doors can be opened. The sand puts the power out again after
//! some hours, but whoever comes next finds the doors as the last crew left them, and so does a server that starts again.
//!
//! A place has all this if it has a point `term_start` that moves. Its switches are `term_power_*`, its doors `door_old_*`.

use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};
use tl_core::{msg::Refusal, Tick, TICK_HZ};
use tl_ledger::RecordChange;
use tl_sim::{
    place::{Doors, Place},
    scene, AllDoors,
};

pub const KIND_OLD_POWER: &str = "old_power";
/// How long a generator runs before its intakes are choked with sand.
pub const RUNS: u64 = 2 * 3600 * TICK_HZ as u64;
const START: &str = "term_start";
const SWITCH: &str = "term_power_";
const DOOR: &str = "door_old_";

/// When each generator stops, by place in `scene()`.
#[derive(Default)]
pub struct OldPower(BTreeMap<usize, Tick>);

#[derive(Serialize, Deserialize)]
struct Saved {
    /// Switches that are on and doors that stand open.
    on: BTreeSet<String>,
    /// 0 if it was started in the second before the save.
    #[serde(default)]
    stops: u64,
}

fn has(place: &Place) -> bool {
    place.point(START).is_some_and(|p| p.moves())
}

/// Whether using this point moves it. What has been opened or switched on stays so.
pub fn moves(place: &Place, doors: &Doors, point: &str) -> Result<bool, Refusal> {
    let door = point.starts_with(DOOR);
    if !has(place) || !(door || point == START || point.starts_with(SWITCH)) {
        return Ok(true);
    }
    if doors.heading(point) > 0.0 {
        return Ok(false);
    }
    let on = |name: &str| doors.heading(name) > 0.0;
    let ready = if door { on(START) } else { point != START || switches(place).all(on) };
    ready.then_some(true).ok_or(Refusal::NotAllowed)
}

fn switches(place: &Place) -> impl Iterator<Item = &str> {
    place.points.iter().map(|p| p.name.as_str()).filter(|n| n.starts_with(SWITCH))
}

impl OldPower {
    /// Puts everything back as it was saved. Places and points that are gone are left out.
    pub fn open(records: Vec<(String, Vec<u8>)>, doors: &mut AllDoors) -> Self {
        let mut all = Self::default();
        for (name, v) in records {
            let Some(i) = scene().iter().position(|b| b.name == name && has(&b.place)) else { continue };
            let Ok(saved) = serde_json::from_slice::<Saved>(&v) else {
                eprintln!("the old power of {name} is unreadable, and starts again from nothing");
                continue;
            };
            let place = &scene()[i].place;
            for point in saved.on.iter().filter(|p| *p == START || p.starts_with(SWITCH) || p.starts_with(DOOR)) {
                doors.0[i].put(place, point, true);
            }
            if doors.0[i].heading(START) > 0.0 && saved.stops > 0 {
                all.0.insert(i, Tick(saved.stops));
            }
        }
        all
    }

    /// Once a second. Returns what has gone off, by place in `scene()`.
    pub fn step(&mut self, doors: &mut AllDoors, tick: Tick) -> Vec<(usize, Vec<String>)> {
        let mut told = Vec::new();
        for (i, b) in scene().iter().enumerate().filter(|(_, b)| has(&b.place)) {
            if doors.0[i].heading(START) == 0.0 {
                continue;
            }
            // Never longer than it runs, whatever a save says.
            let stops = self.0.entry(i).or_insert(Tick(tick.0 + RUNS));
            stops.0 = stops.0.min(tick.0 + RUNS);
            if tick.0 < stops.0 {
                continue;
            }
            self.0.remove(&i);
            let off = switches(&b.place).chain([START]).flat_map(|p| doors.0[i].set(&b.place, p, false)).collect();
            told.push((i, off));
        }
        told
    }

    pub fn records<'a>(&'a self, doors: &'a AllDoors) -> impl Iterator<Item = RecordChange> + 'a {
        scene().iter().enumerate().filter(|(_, b)| has(&b.place)).map(|(i, b)| {
            let on = doors.0[i].not_shut().filter(|(_, heading)| *heading > 0.0).map(|(n, _)| n.to_owned()).collect();
            let saved = Saved { on, stops: self.0.get(&i).map_or(0, |t| t.0) };
            RecordChange::put(KIND_OLD_POWER, b.name, serde_json::to_vec(&saved).expect("plain names and a number"))
        })
    }
}
