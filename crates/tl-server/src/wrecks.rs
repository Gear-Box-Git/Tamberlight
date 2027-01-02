//! The small wrecks: old ships that lie about the moons or drift between them, for anybody who goes to look. The last log of
//! each can be read, and the register pays each player once for the news of where she lies. Her cases hold a crate each.
//! Whoever opens one has the crate in their hands, and it is empty until a day has gone by and nobody is near.
//!
//! What they say and hold is in data/world/wrecks.ron. Their points are `term_log` and `term_find_*`: art/places/kits/wrecks.py.

use super::*;
use serde::Deserialize;
use std::{collections::BTreeSet, sync::LazyLock};
use tl_core::story::{LocalNews, Said};

/// When each case of a wreck was emptied, by the wreck's name.
pub(super) const KIND_WRECK: &str = "wreck";
/// Which logs an account was paid for.
pub(super) const KIND_LOGS: &str = "wreck_logs";
/// How long a case stays empty, seconds.
const FILLS_AFTER: u64 = 24 * 3600;
/// Nobody this near sees a case fill, metres.
const OUT_OF_SIGHT: f64 = 400.0;
const LOG: &str = "term_log";
const FIND: &str = "term_find_";

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Wreck {
    pays: i64,
    /// A good for each case, `term_find_1` first.
    finds: Vec<String>,
    log: String,
}

static ALL: LazyLock<BTreeMap<String, Wreck>> =
    LazyLock::new(|| ron::from_str(include_str!("../../../data/world/wrecks.ron")).unwrap_or_else(|e| panic!("data/world/wrecks.ron: {e}")));

#[derive(Default)]
pub(super) struct Wrecks {
    /// The second each open case was emptied, by wreck and point.
    empty: BTreeMap<String, BTreeMap<String, u64>>,
    /// The logs each account was paid for, by the wreck's name.
    read: BTreeMap<String, BTreeSet<String>>,
}

pub(super) fn has(point: &str) -> bool {
    point == LOG || point.starts_with(FIND)
}

fn emptied(name: &str, cases: &BTreeMap<String, u64>) -> RecordChange {
    RecordChange::put(KIND_WRECK, name, serde_json::to_vec(cases).expect("plain names and numbers"))
}

impl Wrecks {
    /// Opens the cases that were empty when the server stopped. `logs` are the records of who has read what.
    pub(super) fn open(records: Vec<(String, Vec<u8>)>, logs: Vec<(String, Vec<u8>)>, doors: &mut AllDoors) -> Result<Self, String> {
        // Unreadable, these must not be lost: everybody would be paid again.
        let read = logs.into_iter().map(|(who, v)| Ok((who, serde_json::from_slice(&v)?))).collect::<Result<_, serde_json::Error>>();
        let mut all = Self { read: read.map_err(|e| format!("who has read the logs of the wrecks: {e}"))?, ..Self::default() };
        for (name, v) in records {
            let Some(i) = scene().iter().position(|b| b.name == name) else { continue };
            let Ok(mut cases) = serde_json::from_slice::<BTreeMap<String, u64>>(&v) else {
                eprintln!("the cases of {name} are unreadable, and are full again");
                continue;
            };
            cases.retain(|p, _| p.starts_with(FIND) && scene()[i].place.point(p).is_some());
            for point in cases.keys() {
                doors.0[i].put(&scene()[i].place, point, true);
            }
            all.empty.insert(name, cases);
        }
        Ok(all)
    }
}

impl<S: Storage> Game<S> {
    pub(super) fn search_wreck(&mut self, who: AccountId, ctx: Ctx, target: EntityId, point: &str) -> Result<(), Refusal> {
        let i = self.building(target).ok_or(Refusal::Invalid)?;
        let built = scene().get(i).ok_or(Refusal::Invalid)?;
        let wreck = ALL.get(built.name).ok_or(Refusal::Invalid)?;
        let p = built.place.point(point).ok_or(Refusal::Invalid)?;
        let me = self.people.get(&who).ok_or(Refusal::Gone)?;
        if me.seat.is_some() {
            return Err(Refusal::Busy);
        }
        if self.inside(built, &me.pose()).ok_or(Refusal::TooFar)?.distance(p.at) > p.radius + SLACK {
            return Err(Refusal::TooFar);
        }
        if point == LOG { self.read_log(who, ctx, built.name, wreck) } else { self.open_case(who, ctx, i, wreck, point) }
    }

    fn read_log(&mut self, who: AccountId, ctx: Ctx, name: &str, wreck: &Wreck) -> Result<(), Refusal> {
        let account = format!("{:032x}", who.0);
        let mut read = self.wrecks.read.get(&account).cloned().unwrap_or_default();
        let mut text = wreck.log.clone();
        if read.insert(name.to_owned()) {
            let found = read.iter().filter(|n| ALL.contains_key(*n)).count();
            let record = RecordChange::put(KIND_LOGS, &account, serde_json::to_vec(&read).expect("plain names"));
            self.jobs.reward(Ctx { records: vec![record], ..ctx }, &[(who, wreck.pays)]).map_err(|e| refusal("a wreck's log", e))?;
            self.wrecks.read.insert(account, read);
            text += &format!(" (Wreck {found} of {}. The register pays {} credits to know where she lies.)", ALL.len(), wreck.pays);
        }
        let line = Said { id: format!("log_{name}"), who: "resident".into(), text };
        self.send(who, ToClient::Event(GameEvent::Local(LocalNews::Says { name: "Ship's log".into(), line })));
        Ok(())
    }

    fn open_case(&mut self, who: AccountId, ctx: Ctx, i: usize, wreck: &Wreck, point: &str) -> Result<(), Refusal> {
        let b = &scene()[i];
        let n: usize = point.trim_start_matches(FIND).parse().map_err(|_| Refusal::Invalid)?;
        let good = n.checked_sub(1).and_then(|n| wreck.finds.get(n)).ok_or(Refusal::Invalid)?;
        let mut cases = self.wrecks.empty.get(b.name).cloned().unwrap_or_default();
        if cases.contains_key(point) {
            return Err(Refusal::Gone);
        }
        cases.insert(point.to_owned(), ctx.now);
        self.jobs.found(Ctx { records: vec![emptied(b.name, &cases)], ..ctx }, who, good).map_err(|e| refusal("a case in a wreck", e))?;
        self.wrecks.empty.insert(b.name.to_owned(), cases);
        let told = self.doors.0[i].set(&b.place, point, true);
        self.tell_points(self.buildings[i], told);
        Ok(())
    }

    /// Once a second: fills the cases that have been empty for a day, where nobody would see it.
    pub(super) fn fill_cases(&mut self) {
        let due = |t: &u64, now: u64| now.saturating_sub(*t) >= FILLS_AFTER || *t > now;
        let names: Vec<String> = self.wrecks.empty.iter().filter(|(_, c)| c.values().any(|t| due(t, self.now))).map(|(n, _)| n.clone()).collect();
        for name in names {
            let Some(i) = scene().iter().position(|b| b.name == name) else { continue };
            let b = &scene()[i];
            if self.people.values().any(|p| self.inside(b, &p.pose()).is_some_and(|at| at.length() < OUT_OF_SIGHT)) {
                continue;
            }
            let mut cases = self.wrecks.empty.remove(&name).unwrap_or_default();
            let full: Vec<String> = cases.iter().filter(|(_, t)| due(t, self.now)).map(|(p, _)| p.clone()).collect();
            for point in full {
                cases.remove(&point);
                let told = self.doors.0[i].set(&b.place, &point, false);
                self.tell_points(self.buildings[i], told);
            }
            self.wrecks.empty.insert(name, cases);
        }
    }

    pub(super) fn wreck_records(&self) -> impl Iterator<Item = RecordChange> + '_ {
        self.wrecks.empty.iter().map(|(name, cases)| emptied(name, cases))
    }
}
