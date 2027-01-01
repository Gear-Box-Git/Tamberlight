//! Events that grow from how the world is doing: what the shops run out of or cannot get rid of, how people
//! feel, and ships that never arrived. Everybody's help counts together, and how one ends stays with the
//! place. Kinds and numbers are in `data/events`. On with the residents, where there are shops.
//!
//! `Deals` owns this, because what is sold counts in the same transaction that sells it. So a request sent
//! twice counts once, and after a kill either both are there or neither.
//!
//! Why it cannot be farmed: nobody is paid for an event. Those who helped are trusted a little more, once each.
//! What counts is what stays: kilograms in less kilograms out again, over everybody, so selling the same crate
//! round and round adds nothing. What players carried off in the day before is added to the goal, so
//! making a shortage to end it is work for nothing. The job that comes with it is paid by its client, and is
//! there once for each player and event.

use crate::residents::Residents;
use serde::{Deserialize, Serialize};
use std::{collections::{BTreeMap, BTreeSet}, path::Path};
use tl_core::{event::{Counts, EventCard, EventNews}, AccountId, TxId};
use tl_jobs::{rush, Content, JobError, Jobs};
use tl_ledger::{derive_id, Entry, RecordChange, Storage};
use tl_market::{world, Market, MarketError};

pub const KIND_EVENTS: &str = "events";
const KEY: &str = "state";
/// Seconds between looks at the world.
pub const EVERY: u64 = 10;
/// Goods that players moved this long ago, in seconds, no longer matter to a goal.
const DAY: u64 = 86_400;
/// Whoever brought less than this, in kilograms, is not thanked by name.
const A_HAND: i64 = 1_000;
/// Losses are forgotten after this long, seconds.
const GRIEF: u64 = 3 * 3_600;

/// `data/events/events.ron`.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Rules {
    most: usize,
    rest_minutes: u64,
    same_minutes: u64,
    talked_of_minutes: u64,
    /// By place.
    voices: BTreeMap<String, String>,
    kinds: Vec<Kind>,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Kind {
    id: String,
    cause: Cause,
    goal: Goal,
    minutes: u32,
    /// Trust for each who helped, if it ends well.
    points: i32,
    mood: Mood,
    met: Vec<Effect>,
    missed: Vec<Effect>,
    title: String,
    helps: String,
    about: String,
    lines: Lines,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Mood {
    met: i32,
    missed: i32,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Lines {
    start: String,
    half: String,
    met: String,
    missed: String,
}

#[derive(Clone, Copy, Debug, Deserialize)]
enum Cause {
    /// A good is below half of normal here with nothing on its way, and another port has enough to help.
    Short,
    /// There is this many times the normal stock of something.
    TooMuch(f64),
    /// The average mood is below this, of 100.
    Unhappy(f64),
    /// This many ships bound for here were lost in the last three hours.
    Losses(usize),
}

/// A share of the normal stock, and the least and the most, in kilograms.
#[derive(Clone, Copy, Debug, Deserialize)]
enum Goal {
    Bring { share: f64, least: i64, most: i64 },
    CarryOff { share: f64, least: i64, most: i64 },
    Beat(i64),
}

/// What an ending does to the shop, in shares of its stock. All of it goes through the ledger.
#[derive(Clone, Copy, Debug, Deserialize)]
enum Effect {
    /// A freighter sets off with this share of the normal stock, from whoever has it to spare.
    Freighter(f64),
    /// People buy it up.
    RunDown(f64),
    Spoil(f64),
    /// This much of everything made here did not get made.
    Idle(f64),
    /// So many freighters on their way here are lost.
    Robbed(usize),
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Live {
    pub id: u64,
    pub kind: String,
    pub place: String,
    /// Empty if it is not about one.
    pub good: String,
    pub goal: i64,
    pub left_s: u32,
    /// The half-way line has been read.
    #[serde(default)]
    half: bool,
    /// What each player has brought, less what they took away.
    #[serde(default)]
    tally: BTreeMap<String, i64>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Over {
    pub kind: String,
    pub place: String,
    pub good: String,
    pub goal: i64,
    pub done: i64,
    pub met: bool,
    /// By [`State::clock`].
    at: u64,
}

#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
struct State {
    /// Seconds that somebody has been playing.
    clock: u64,
    begun: u64,
    live: Vec<Live>,
    #[serde(default)]
    over: Vec<Over>,
    /// What players sold, less what they bought: place, good, hour of the clock, kilograms.
    #[serde(default)]
    moved: Vec<(String, String, u64, i64)>,
    /// Ships lost on the way to a place, and when.
    #[serde(default)]
    losses: Vec<(String, u64)>,
}

pub struct Events {
    rules: Rules,
    state: State,
    /// Who has heard the first line of which event.
    told: BTreeSet<(AccountId, u64)>,
    /// What everyone was last told, without the time left.
    shown: Vec<EventCard>,
    pub(crate) out: Vec<(AccountId, EventNews)>,
    /// The boards have changed.
    pub(crate) boards: bool,
    /// Storage failed, so how people feel may have been saved without our hearing of it.
    unsure: bool,
}

/// Something about to happen. It is saved whole, then done.
struct Step {
    tx: TxId,
    state: State,
    market: Market,
    entries: Vec<Entry>,
    thanks: Vec<(AccountId, String, i32)>,
    mood: i32,
    place: String,
    says: String,
}

impl Live {
    pub fn done(&self) -> i64 {
        self.tally.values().sum::<i64>().max(0)
    }
}

fn hex(who: AccountId) -> String {
    format!("{:032x}", who.0)
}

fn bad(e: impl std::fmt::Display) -> String {
    format!("events: {e}")
}

impl Events {
    pub fn open<S: Storage>(jobs: &mut Jobs<S>, data: &Path) -> Result<Self, String> {
        let text = std::fs::read_to_string(data.join("events/events.ron")).map_err(bad)?;
        let rules: Rules = ron::from_str(&text).map_err(bad)?;
        rules.check(jobs.content())?;
        let state = Self::saved(jobs).map_err(bad)?;
        let e = Self { rules, state, told: BTreeSet::new(), shown: Vec::new(), out: Vec::new(), boards: false, unsure: false };
        jobs.set_rush(e.rush(jobs.content()));
        Ok(e)
    }

    fn saved<S: Storage>(jobs: &mut Jobs<S>) -> Result<State, JobError> {
        let row = jobs.ledger_mut().records(KIND_EVENTS)?.into_iter().find(|(k, _)| k == KEY);
        row.map_or(Ok(State::default()), |(_, v)| serde_json::from_slice(&v).map_err(|e| JobError::BadRecord(format!("{KIND_EVENTS}: {e}"))))
    }

    /// After a storage failure.
    pub fn reload<S: Storage>(&mut self, jobs: &mut Jobs<S>) -> Result<(), JobError> {
        self.state = Self::saved(jobs)?;
        jobs.set_rush(self.rush(jobs.content()));
        (self.boards, self.unsure) = (true, true);
        Ok(())
    }

    pub fn live(&self) -> &[Live] {
        &self.state.live
    }
    /// Newest last.
    pub fn over(&self) -> &[Over] {
        &self.state.over
    }
    /// The clock and the time left, which may go back a few seconds.
    pub fn record(&self) -> RecordChange {
        record(&self.state)
    }

    /// What residents have to say something about, as place and kind: `relief`, and for some hours after it
    /// `relief_met` or `relief_missed`.
    pub fn talk(&self) -> Vec<(String, String)> {
        let now = self.state.live.iter().map(|l| (l.place.clone(), l.kind.clone()));
        now.chain(self.talked_of().map(|o| (o.place.clone(), format!("{}_{}", o.kind, if o.met { "met" } else { "missed" })))).collect()
    }
    fn talked_of(&self) -> impl Iterator<Item = &Over> {
        self.state.over.iter().filter(|o| self.state.clock < o.at + self.rules.talked_of_minutes * 60)
    }

    fn rush(&self, content: &Content) -> BTreeMap<String, u64> {
        self.state.live.iter().map(|l| (rush::key(&l.kind, &l.place, &l.good), l.id)).filter(|(k, _)| content.rush.contains_key(k)).collect()
    }

    fn kind(&self, id: &str) -> Option<&Kind> {
        self.rules.kinds.iter().find(|k| k.id == id)
    }

    // Goods

    /// A player sold this much here, or bought it if it is below zero. Gives the record to save with the sale,
    /// and what to keep once it is saved.
    pub(crate) fn traded(&self, place: &str, good: &str, who: AccountId, kg: i64) -> Traded {
        let mut s = self.state.clone();
        let hour = s.clock / 3_600;
        match s.moved.iter_mut().find(|m| (m.0.as_str(), m.1.as_str(), m.2) == (place, good, hour)) {
            Some(m) => m.3 += kg,
            None => s.moved.push((place.into(), good.into(), hour, kg)),
        }
        let mut counted = None;
        for l in s.live.iter_mut().filter(|l| l.place == place && l.good == good) {
            let way = match self.rules.kinds.iter().find(|k| k.id == l.kind).map(|k| k.goal) {
                Some(Goal::Bring { .. }) => 1,
                Some(Goal::CarryOff { .. }) => -1,
                _ => continue,
            };
            *l.tally.entry(hex(who)).or_default() += way * kg;
            counted = (way * kg > 0).then_some(l.id);
        }
        Traded { record: record(&s), state: s, counted }
    }
    pub(crate) fn keep<S: Storage>(&mut self, jobs: &Jobs<S>, t: Traded, who: AccountId) {
        self.state = t.state;
        let news = self.state.live.iter().find(|l| Some(l.id) == t.counted).and_then(|l| {
            let c = self.card(jobs.content(), l)?;
            Some(EventNews::Counted { title: c.title, counts: c.counts, done: c.done, goal: c.goal })
        });
        if let Some(n) = news {
            // Several crates at once are one piece of news.
            self.out.retain(|(to, n)| *to != who || !matches!(n, EventNews::Counted { .. }));
            self.out.push((who, n));
        }
    }

    // Ships

    /// Someone beat raiders. `true` if it counted, and has to be saved.
    fn beaten(&mut self, crew: &[AccountId]) -> bool {
        let beat = |k: &str| self.rules.kinds.iter().any(|x| x.id == k && matches!(x.goal, Goal::Beat(_)));
        let Some(l) = self.state.live.iter_mut().find(|l| beat(&l.kind)) else { return false };
        for (i, who) in crew.iter().enumerate() {
            *l.tally.entry(hex(*who)).or_default() += i64::from(i == 0);
        }
        !crew.is_empty()
    }

    /// A freighter or a player's ship bound for a place was destroyed. What the market had on its way there
    /// is late for good.
    fn lost(&self, market: &Market, place: &str) -> Result<Step, MarketError> {
        let (mut state, mut market) = (self.state.clone(), market.clone());
        state.losses.push((place.into(), state.clock));
        let entries = rob(&mut market, place, 1)?;
        Ok(Step { tx: TxId(rand::random()), state, market, entries, thanks: vec![], mood: 0, place: String::new(), says: String::new() })
    }

    // Time

    /// The next thing that is due, if anything is.
    fn due(&self, c: &Content, market: &Market, mood: impl Fn(&str) -> Option<f64>) -> Option<Step> {
        if let Some(i) = self.state.live.iter().position(|l| l.done() >= l.goal || l.left_s == 0) {
            return self.end(c, market, i);
        }
        if self.state.live.len() >= self.rules.most {
            return None;
        }
        let since = |o: &Over| (self.state.clock - o.at) / 60;
        for p in &c.ports {
            let busy = self.state.live.iter().any(|l| l.place == p.place) || self.state.over.iter().any(|o| o.place == p.place && since(o) < self.rules.rest_minutes);
            if busy {
                continue;
            }
            for k in &self.rules.kinds {
                if self.state.over.iter().any(|o| o.place == p.place && o.kind == k.id && since(o) < self.rules.same_minutes) {
                    continue;
                }
                if let Some(good) = self.caused(c, market, &mood, k, &p.place) {
                    return Some(self.begin(c, self.state.clone(), market.clone(), vec![], k, &p.place, &good));
                }
            }
        }
        None
    }

    /// Whether what brings this about is so, and the good it is about.
    fn caused(&self, c: &Content, market: &Market, mood: &impl Fn(&str) -> Option<f64>, k: &Kind, place: &str) -> Option<String> {
        let goods = || c.rush.keys().filter_map(|key| key.strip_prefix(&rush::key(&k.id, place, "")));
        match k.cause {
            Cause::Short => market.shortages().into_iter().filter(|s| s.place == place && goods().any(|g| g == s.good)).find(|s| {
                let goal = self.goal(market, k, place, &s.good);
                c.ports.iter().any(|o| o.place != place && market.stock(&o.place, &s.good).is_some_and(|kg| kg >= goal))
            }).map(|s| s.good),
            Cause::TooMuch(times) => {
                let over = |g: &str| Some(market.stock(place, g)? as f64 / normal(market, place, g)? as f64);
                goods().filter_map(|g| Some((over(g)?, g))).filter(|(o, _)| *o >= times).max_by(|a, b| a.0.total_cmp(&b.0)).map(|(_, g)| g.to_owned())
            }
            Cause::Unhappy(below) => goods().next().filter(|_| mood(place).is_some_and(|m| m < below)).map(str::to_owned),
            Cause::Losses(n) => {
                let recent = self.state.losses.iter().filter(|(p, at)| p == place && self.state.clock < at + GRIEF).count();
                (recent >= n).then(String::new)
            }
        }
    }

    /// Goods that players moved the wrong way in the last day are asked for again, up to twice the goal.
    fn goal(&self, market: &Market, k: &Kind, place: &str, good: &str) -> i64 {
        let (share, least, most, way) = match k.goal {
            Goal::Bring { share, least, most } => (share, least, most, 1),
            Goal::CarryOff { share, least, most } => (share, least, most, -1),
            Goal::Beat(n) => return n,
        };
        let plain = ((normal(market, place, good).unwrap_or(0) as f64 * share) as i64 / 1000 * 1000).clamp(least, most);
        let recent = self.state.moved.iter().filter(|m| m.0 == place && m.1 == good && self.state.clock < (m.2 + 1) * 3_600 + DAY);
        plain + (-way * recent.map(|m| m.3).sum::<i64>()).clamp(0, 2 * plain)
    }

    #[allow(clippy::too_many_arguments)]
    fn begin(&self, c: &Content, mut state: State, market: Market, entries: Vec<Entry>, k: &Kind, place: &str, good: &str) -> Step {
        state.begun += 1;
        // A player may take their record to another copy of the system, so numbers must differ there.
        let id = u64::from(rand::random::<u32>()) << 20 | (state.begun & 0xf_ffff);
        let live = Live { id, kind: k.id.clone(), place: place.into(), good: good.into(), goal: self.goal(&market, k, place, good), left_s: k.minutes * 60, half: false, tally: BTreeMap::new() };
        let says = words(c, &k.lines.start, &live, k);
        if matches!(k.cause, Cause::Losses(_)) {
            state.losses.retain(|l| l.0 != place);
        }
        state.live.push(live);
        Step { tx: part("event.begin", id), state, market, entries, thanks: vec![], mood: 0, place: place.into(), says }
    }

    fn end(&self, c: &Content, market: &Market, i: usize) -> Option<Step> {
        let (mut state, mut next) = (self.state.clone(), market.clone());
        let l = state.live.remove(i);
        let done = l.done();
        let met = done >= l.goal;
        let over = Over { kind: l.kind.clone(), place: l.place.clone(), good: l.good.clone(), goal: l.goal, done, met, at: state.clock };
        let clock = state.clock;
        // Only as far back as anyone looks.
        state.over.retain(|o| clock < o.at + self.rules.same_minutes.max(self.rules.talked_of_minutes) * 60);
        state.over.push(over);
        state.moved.retain(|m| clock < (m.2 + 1) * 3_600 + DAY);
        state.losses.retain(|(_, at)| clock < at + GRIEF);
        let empty = || Step { tx: part("event.end", l.id), state: state.clone(), market: market.clone(), entries: vec![], thanks: vec![], mood: 0, place: l.place.clone(), says: String::new() };
        // A kind that is no longer in the data just stops.
        let Some(k) = self.kind(&l.kind) else { return Some(empty()) };
        let mut entries = vec![];
        for e in if met { &k.met } else { &k.missed } {
            match e.carry_out(&mut next, &l.place, &l.good) {
                Ok(moved) => entries.extend(moved),
                Err(e) => eprintln!("an event's end at {}: {e:?}", l.place),
            }
        }
        let client = c.ports.iter().find(|p| p.place == l.place).map(|p| p.client.clone());
        let least = if matches!(k.goal, Goal::Beat(_)) { 0 } else { A_HAND };
        let helped = l.tally.iter().filter(|(_, n)| met && **n >= least).filter_map(|(who, _)| u128::from_str_radix(who, 16).ok());
        let thanks = helped.filter_map(|who| Some((AccountId(who), client.clone()?, k.points))).collect();
        let (mood, line) = if met { (k.mood.met, &k.lines.met) } else { (k.mood.missed, &k.lines.missed) };
        Some(Step { entries, thanks, mood, market: next, says: words(c, line, &l, k), ..empty() })
    }

    /// Someone in a test world wants to see one now.
    fn on_request(&self, c: &Content, market: &Market, kind: &str, place: &str) -> Option<Result<Step, MarketError>> {
        let k = self.kind(kind)?;
        let mut state = self.state.clone();
        if let Some(i) = state.live.iter().position(|l| l.place == place) {
            if state.live[i].kind == kind {
                state.live[i].left_s = state.live[i].left_s.min(30);
                return Some(Ok(Step { tx: TxId(rand::random()), state, market: market.clone(), entries: vec![], thanks: vec![], mood: 0, place: String::new(), says: String::new() }));
            }
            // Another kind makes way for it, as if it had never been.
            state.live.remove(i);
        }
        // What a person can carry a little of: the one with the smallest goal.
        let goods = c.rush.keys().filter_map(|key| key.strip_prefix(&rush::key(kind, place, "")));
        let good = goods.min_by_key(|g| (self.goal(market, k, place, g), normal(market, place, g))).unwrap_or_default();
        let mut next = market.clone();
        let entries = match k.cause {
            Cause::Short => next.run_down(place, good, market.stock(place, good)? - normal(market, place, good)? / 4),
            _ => Ok(vec![]),
        };
        Some(entries.map(|entries| self.begin(c, state, next, entries, k, place, good)))
    }

    /// Every look at the world. Only the clock moves here; `half` lines are read from what it returns.
    fn tick(&mut self, c: &Content) -> Vec<(String, String)> {
        self.state.clock += EVERY;
        let mut says = vec![];
        for l in &mut self.state.live {
            l.left_s = l.left_s.saturating_sub(EVERY as u32);
            let Some(k) = self.rules.kinds.iter().find(|k| k.id == l.kind) else { continue };
            if !l.half && l.left_s <= k.minutes * 30 && l.left_s > 0 {
                l.half = true;
                says.push((l.place.clone(), words(c, &k.lines.half, l, k)));
            }
        }
        says
    }

    // Telling players

    fn say(&mut self, place: &str, text: &str, here: &[(AccountId, Option<&str>)]) {
        let who = self.rules.voices.get(place).map_or(place, String::as_str).to_owned();
        self.out.extend(here.iter().filter(|(_, at)| *at == Some(place)).map(|(a, _)| (*a, EventNews::Says { who: who.clone(), text: text.into() })));
    }

    /// Those who have come to a place since its event began hear of it too.
    fn greet(&mut self, c: &Content, here: &[(AccountId, Option<&str>)]) {
        let lines: Vec<_> = self.state.live.iter().filter_map(|l| {
            let k = self.kind(&l.kind)?;
            Some((l.id, l.place.clone(), words(c, if l.half { &k.lines.half } else { &k.lines.start }, l, k)))
        }).collect();
        for (id, place, text) in lines {
            let new: Vec<_> = here.iter().filter(|(a, at)| *at == Some(place.as_str()) && !self.told.contains(&(*a, id))).copied().collect();
            self.say(&place, &text, &new);
            self.told.extend(new.iter().map(|(a, _)| (*a, id)));
        }
        let live = &self.state.live;
        self.told.retain(|(_, id)| live.iter().any(|l| l.id == *id));
    }

    /// Everything that is on, and how the last ones ended.
    pub fn cards(&self, c: &Content) -> Vec<EventCard> {
        let live = self.state.live.iter().filter_map(|l| self.card(c, l));
        let over = self.talked_of().filter_map(|o| {
            let l = Live { id: 0, kind: o.kind.clone(), place: o.place.clone(), good: o.good.clone(), goal: o.goal, left_s: 0, half: true, tally: BTreeMap::new() };
            Some(EventCard { done: o.done.clamp(0, o.goal) as u32, seconds: (self.state.clock - o.at) as u32, ended: Some(o.met), ..self.card(c, &l)? })
        });
        let mut over: Vec<_> = over.collect();
        over.reverse();
        live.chain(over).collect()
    }

    fn card(&self, c: &Content, l: &Live) -> Option<EventCard> {
        let k = self.kind(&l.kind)?;
        let w = |t: &str| words(c, t, l, k);
        Some(EventCard {
            kind: l.kind.clone(),
            place: name_of(c, &l.place).into(),
            title: capital(w(&k.title)),
            about: w(&k.about),
            helps: w(&k.helps),
            counts: k.goal.counts(),
            done: l.done().min(l.goal) as u32,
            goal: l.goal as u32,
            seconds: l.left_s,
            ended: None,
        })
    }

    /// To everyone, if anything but the time has changed.
    fn show(&mut self, c: &Content, here: &[(AccountId, Option<&str>)]) {
        let cards = self.cards(c);
        let still: Vec<_> = cards.iter().cloned().map(|c| EventCard { seconds: 0, ..c }).collect();
        if still != self.shown {
            self.shown = still;
            self.out.extend(here.iter().map(|(a, _)| (*a, EventNews::All { events: cards.clone() })));
        }
    }

    /// Their client knows nothing yet. They hear what is going on where they are, too.
    pub(crate) fn joined(&mut self, c: &Content, who: AccountId) {
        self.told.retain(|(a, _)| *a != who);
        self.out.push((who, EventNews::All { events: self.cards(c) }));
    }
}

/// What a sale changes. See [`Events::traded`].
pub(crate) struct Traded {
    pub record: RecordChange,
    state: State,
    counted: Option<u64>,
}

fn record(s: &State) -> RecordChange {
    RecordChange::put(KIND_EVENTS, KEY, serde_json::to_vec(s).expect("plain data"))
}
fn part(name: &str, id: u64) -> TxId {
    TxId(derive_id(name, &[id.into()]))
}
fn normal(market: &Market, place: &str, good: &str) -> Option<i64> {
    market.spec().places.iter().find(|p| p.key == place)?.shelves.iter().find(|s| s.good == good).map(|s| s.stock)
}
fn name_of<'a>(c: &'a Content, place: &'a str) -> &'a str {
    c.ports.iter().find(|p| p.place == place).map_or(place, |p| &p.name)
}

/// Loses this many of the freighters on their way to a place, those nearest to arriving first.
fn rob(market: &mut Market, to: &str, n: usize) -> Result<Vec<Entry>, MarketError> {
    let mut bound: Vec<_> = market.shipments().iter().filter(|s| s.to == to).map(|s| (s.arrives, s.id)).collect();
    bound.sort_unstable();
    let mut out = vec![];
    for (_, id) in bound.into_iter().take(n) {
        out.extend(market.lose_shipment(id, world())?);
    }
    Ok(out)
}

fn capital(text: String) -> String {
    let mut c = text.chars();
    c.next().map_or_else(String::new, |f| f.to_uppercase().chain(c).collect())
}

fn words(c: &Content, text: &str, l: &Live, k: &Kind) -> String {
    let good = c.goods.get(&l.good).map_or(String::new(), |g| g.name.to_lowercase());
    let n = |n: i64| k.goal.counts().words(n);
    text.replace("{place}", name_of(c, &l.place)).replace("{good}", &good).replace("{goal}", &n(l.goal)).replace("{done}", &n(l.done())).replace("{left}", &n((l.goal - l.done()).max(0)))
}

trait Words {
    fn words(self, n: i64) -> String;
}
impl Words for Counts {
    fn words(self, n: i64) -> String {
        let (n, what) = match self {
            Counts::Kilograms => ((n as f64 / 100.0).round() / 10.0, "tonne"),
            Counts::Raiders => (n as f64, "raider"),
        };
        format!("{n} {what}{}", if n == 1.0 { "" } else { "s" })
    }
}

impl Goal {
    fn counts(self) -> Counts {
        if let Goal::Beat(_) = self { Counts::Raiders } else { Counts::Kilograms }
    }
}

impl Effect {
    fn carry_out(self, m: &mut Market, place: &str, good: &str) -> Result<Vec<Entry>, MarketError> {
        let part = |kg: i64, share: f64| (kg as f64 * share) as i64;
        match self {
            Effect::Freighter(share) => {
                let worst = || m.shortages().into_iter().find(|s| s.place == place).map(|s| s.good);
                let Some(good) = (if good.is_empty() { worst() } else { Some(good.to_owned()) }) else { return Ok(vec![]) };
                let kg = part(normal(m, place, &good).unwrap_or(0), share);
                Ok(m.send(place, &good, kg)?.unwrap_or_default())
            }
            Effect::RunDown(share) => m.run_down(place, good, part(m.stock(place, good).unwrap_or(0), share)),
            Effect::Spoil(share) => m.spoil(place, good, part(m.stock(place, good).unwrap_or(0), share)),
            Effect::Idle(share) => {
                let made: BTreeSet<String> = m.spec().places.iter().filter(|p| p.key == place).flat_map(|p| p.makes.iter().map(|f| &f.good).chain(p.works.iter().flat_map(|w| w.gives.iter().map(|g| &g.0)))).cloned().collect();
                let mut out = vec![];
                for g in made {
                    out.extend(m.spoil(place, &g, part(m.stock(place, &g).unwrap_or(0), share))?);
                }
                Ok(out)
            }
            Effect::Robbed(n) => rob(m, place, n),
        }
    }
}

impl Rules {
    fn check(&self, c: &Content) -> Result<(), String> {
        let unvoiced = c.ports.iter().find(|p| !self.voices.contains_key(&p.place));
        if let Some(p) = unvoiced {
            return Err(bad(format!("{} has nobody to read things out", p.place)));
        }
        for (i, k) in self.kinds.iter().enumerate() {
            let wrong = |what: &str| Err(bad(format!("{}: {what}", k.id)));
            if k.minutes == 0 || self.kinds[..i].iter().any(|o| o.id == k.id) {
                return wrong("takes no time, or is there twice");
            }
            if !matches!(k.goal, Goal::Beat(_)) && !c.ports.iter().all(|p| c.rush.keys().any(|key| key.starts_with(&rush::key(&k.id, &p.place, "")))) {
                return wrong("needs goods in jobs.ron");
            }
            let shares = k.met.iter().chain(&k.missed).all(|e| match e {
                Effect::Freighter(s) | Effect::RunDown(s) | Effect::Spoil(s) | Effect::Idle(s) => (0.0..=1.0).contains(s),
                Effect::Robbed(_) => true,
            });
            let goal = match k.goal {
                Goal::Bring { share, least, most } | Goal::CarryOff { share, least, most } => (0.0..=1.0).contains(&share) && 0 < least && least <= most,
                Goal::Beat(n) => n > 0,
            };
            if !shares || !goal {
                return wrong("has an impossible number");
            }
        }
        Ok(())
    }
}

/// The parts that need the shop, the ledger and the residents together.
impl crate::deals::Deals {
    /// Once both the shops and the residents are there.
    pub fn open_events<S: Storage>(&mut self, jobs: &mut Jobs<S>, data: &Path) -> Result<(), String> {
        self.events = Some(Events::open(jobs, data)?);
        Ok(())
    }
    pub fn events(&self) -> Option<&Events> {
        self.events.as_ref()
    }

    /// Every [`EVERY`] seconds. `here` is everyone who is playing, and the market of the port they are at.
    /// Nothing moves while nobody is, so that an empty server does not fail its people all night.
    pub(crate) fn step_events<S: Storage>(&mut self, jobs: &mut Jobs<S>, residents: &mut Residents, here: &[(AccountId, Option<&str>)], now: u64) -> Result<(), JobError> {
        if self.events.is_none() || here.is_empty() {
            return Ok(());
        }
        self.ready(jobs)?;
        let Some(e) = &mut self.events else { return Ok(()) };
        if e.unsure {
            residents.reload(jobs)?;
            e.unsure = false;
        }
        for (place, text) in e.tick(jobs.content()) {
            e.say(&place, &text, here);
            // Said to all who are here, so nobody needs to hear it again on arriving.
            let ids: Vec<_> = e.state.live.iter().filter(|l| l.place == place).map(|l| l.id).collect();
            e.told.extend(here.iter().filter(|(_, at)| *at == Some(place.as_str())).flat_map(|(a, _)| ids.iter().map(|id| (*a, *id))));
        }
        // One of each at most, and the rest at the next look.
        for _ in 0..e.rules.most {
            let Some(e) = &self.events else { break };
            let Some(step) = e.due(jobs.content(), &self.market, |p| residents.people().mood(residents.setting(), p)) else { break };
            self.carry_out(jobs, Some(&mut *residents), step, here, now)?;
        }
        if let Some(e) = &mut self.events {
            e.greet(jobs.content(), here);
            e.show(jobs.content(), here);
        }
        Ok(())
    }

    fn carry_out<S: Storage>(&mut self, jobs: &mut Jobs<S>, residents: Option<&mut Residents>, step: Step, here: &[(AccountId, Option<&str>)], now: u64) -> Result<(), JobError> {
        let mut ctx = tl_jobs::Ctx::new(step.tx, now);
        ctx.records = vec![record(&step.state), crate::deals::market_record(&step.market)];
        let felt = residents.filter(|_| step.mood != 0).map(|r| (r.cheered(&step.place, step.mood), r));
        if let Some(((_, saved), _)) = &felt {
            ctx.records.push(saved.clone());
        }
        // The same end cannot be saved twice: its id is the event's. What memory holds is read again then.
        if jobs.outcome(ctx, step.entries, &step.thanks)? != tl_ledger::Outcome::Applied {
            return self.events.as_mut().map_or(Ok(()), |e| e.reload(jobs));
        }
        if let Some(((people, _), r)) = felt {
            r.adopt(people);
        }
        self.market = step.market;
        if let Some(e) = &mut self.events {
            let begun = step.state.live.iter().find(|l| e.state.live.iter().all(|o| o.id != l.id)).map(|l| l.id);
            e.boards = e.boards || begun.is_some() || step.state.live.len() != e.state.live.len();
            e.state = step.state;
            if !step.says.is_empty() {
                e.say(&step.place, &step.says, here);
            }
            if let Some(id) = begun {
                e.told.extend(here.iter().filter(|(_, at)| *at == Some(step.place.as_str())).map(|(a, _)| (*a, id)));
            }
            jobs.set_rush(e.rush(jobs.content()));
        }
        Ok(())
    }

    /// Raiders were beaten by these people.
    pub(crate) fn raiders_beaten<S: Storage>(&mut self, jobs: &mut Jobs<S>, crew: &[AccountId]) -> Result<(), JobError> {
        self.ready(jobs)?;
        let Some(e) = &mut self.events else { return Ok(()) };
        if e.beaten(crew) {
            let records = vec![e.record()];
            jobs.ledger_mut().commit(tl_ledger::Batch { tx: TxId(rand::random()), entries: vec![], records })?;
        }
        Ok(())
    }

    /// A ship bound for this port was lost to raiders.
    pub(crate) fn ship_lost<S: Storage>(&mut self, jobs: &mut Jobs<S>, place: &str, now: u64) -> Result<(), JobError> {
        self.ready(jobs)?;
        let Some(e) = &self.events else { return Ok(()) };
        let step = e.lost(&self.market, place).map_err(crate::deals::why)?;
        self.carry_out(jobs, None, step, &[], now)
    }

    /// For test worlds: begins one now, or hurries it to its end. `false` if there is no such kind.
    pub(crate) fn want_event<S: Storage>(&mut self, jobs: &mut Jobs<S>, kind: &str, place: &str, here: &[(AccountId, Option<&str>)], now: u64) -> Result<bool, JobError> {
        self.ready(jobs)?;
        let Some(step) = self.events.as_ref().and_then(|e| e.on_request(jobs.content(), &self.market, kind, place)) else { return Ok(false) };
        self.carry_out(jobs, None, step.map_err(crate::deals::why)?, here, now)?;
        if let Some(e) = &mut self.events {
            // The time may be all that changed.
            e.shown.clear();
            e.show(jobs.content(), here);
        }
        Ok(true)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn every_line_fits_in_a_subtitle_with_the_longest_names() {
        let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
        let c = Content::load(&data).unwrap();
        let rules: Rules = ron::from_str(&std::fs::read_to_string(data.join("events/events.ron")).unwrap()).unwrap();
        rules.check(&c).unwrap();
        for k in &rules.kinds {
            for p in &c.ports {
                let goods: Vec<_> = c.rush.keys().filter_map(|key| key.strip_prefix(&rush::key(&k.id, &p.place, ""))).collect();
                for good in if goods.is_empty() { vec![""] } else { goods } {
                    let goal = if let Goal::Beat(n) = k.goal { n } else { 24_000 };
                    let l = Live { id: 1, kind: k.id.clone(), place: p.place.clone(), good: good.into(), goal, left_s: 1, half: false, tally: BTreeMap::new() };
                    for (text, most) in [(&k.title, 48), (&k.helps, 110), (&k.about, 160), (&k.lines.start, 230), (&k.lines.half, 230), (&k.lines.met, 230), (&k.lines.missed, 230)] {
                        let text = words(&c, text, &l, k);
                        assert!(text.chars().count() <= most && !text.contains(['{', '—', '–', ';', '!']), "{}: {} letters: {text}", k.id, text.chars().count());
                    }
                }
            }
        }
    }
}
