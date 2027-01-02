//! The 5,000 residents. Each has a home, a job and a boss or a ship.
//!
//! Where somebody is at any minute is worked out from who they are and the clock, never stored
//! or stepped, so residents nobody is near cost nothing. Once a day [`Population::day`] looks at
//! what each place ran short of, changes moods and lets people move away.

use crate::{
    crowd::SHIP_HALL,
    mix,
    setting::{Home, Job, Place, When},
    Line, Setting,
};
use serde::{Deserialize, Serialize};
use std::{cmp::Reverse, collections::BTreeMap};

pub const DAY: u64 = 24 * 60;
const FIRST_MOOD: u8 = 70;
const CONTENT_FROM: u8 = 75;
const UNHAPPY_BELOW: u8 = 40;
/// Below this share of a need met, a place is very short of it.
const VERY_SHORT: f64 = 0.5;
const WELL_SUPPLIED: f64 = 0.9;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Resident {
    pub id: u32,
    /// Position in `Setting::places`.
    place: u16,
    /// Position in that home's jobs.
    job: u16,
    pub mood: u8,
    /// Days in a row of being very short of something that matters.
    pub hard_days: u8,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Doing {
    Asleep,
    AtHome,
    Working,
    Out,
}

#[derive(Clone, Debug, PartialEq)]
pub enum Where<'a> {
    At { place: &'a str, spot: &'a str, doing: Doing },
    /// `along` runs from 0 leaving `from` to 1 reaching `to`.
    Flying { from: &'a str, to: &'a str, along: f64, ship: &'a str },
}

/// How much of each need a place met since yesterday, 0 to 1. Anything left out was met in full.
#[derive(Clone, Debug, Default)]
pub struct Supply(BTreeMap<(String, String), f64>);

impl Supply {
    pub fn set(&mut self, place: &str, good: &str, met: f64) {
        let met = if met.is_finite() { met.clamp(0.0, 1.0) } else { 0.0 };
        self.0.insert((place.into(), good.into()), met);
    }

    pub fn met(&self, place: &str, good: &str) -> f64 {
        self.0.get(&(place.into(), good.into())).copied().unwrap_or(1.0)
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Move {
    pub resident: u32,
    pub from: String,
    pub to: String,
}

#[derive(Clone, Debug)]
pub struct Population {
    seed: u64,
    people: Vec<Resident>,
}

/// Uses names, not positions, so editing the data files does not scramble a save.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct SavedPopulation {
    seed: u64,
    jobs: Vec<String>,
    /// Job (which also says where they live), mood, hard days. The order is the resident's number.
    people: Vec<(u16, u8, u8)>,
}

impl Population {
    /// The same seed and data always make the same people.
    pub fn new(setting: &Setting, seed: u64) -> Self {
        let mut people = Vec::new();
        for (place, home) in homes(setting) {
            for _ in 0..home.residents {
                let id = people.len() as u32;
                let job = pick_job(home, mix(seed ^ mix(u64::from(id))));
                people.push(Resident { id, place, job, mood: FIRST_MOOD, hard_days: 0 });
            }
        }
        Population { seed, people }
    }

    pub fn people(&self) -> &[Resident] {
        &self.people
    }

    pub fn save(&self, setting: &Setting) -> SavedPopulation {
        let mut jobs = Vec::new();
        let mut index = BTreeMap::new();
        let people = self.people.iter().map(|r| {
            let id = &r.job(setting).id;
            let at = *index.entry(id).or_insert_with(|| {
                jobs.push(id.clone());
                (jobs.len() - 1) as u16
            });
            (at, r.mood, r.hard_days)
        });
        let people = people.collect();
        SavedPopulation { seed: self.seed, jobs, people }
    }

    /// Anybody whose job no longer exists starts again as a new game would have them.
    pub fn load(setting: &Setting, saved: &SavedPopulation) -> Self {
        let mut found = BTreeMap::new();
        for (place, home) in homes(setting) {
            for (job, j) in home.jobs.iter().enumerate() {
                found.insert(j.id.as_str(), (place, job as u16));
            }
        }
        let mut population = Population::new(setting, saved.seed);
        for (person, &(job, mood, hard_days)) in population.people.iter_mut().zip(&saved.people) {
            let place = saved.jobs.get(usize::from(job)).and_then(|id| found.get(id.as_str()));
            if let Some(&(place, job)) = place {
                *person = Resident { place, job, mood: mood.min(100), hard_days, ..*person };
            }
        }
        population.settle(setting, &saved.jobs);
        population
    }

    /// A home that is newer than the save, or that everybody had left, gets its people from wherever more
    /// live than the data say, so that an old world has them too.
    fn settle(&mut self, setting: &Setting, known: &[String]) {
        let mut over: Vec<i64> = vec![0; setting.places.len()];
        for r in &self.people {
            over[usize::from(r.place)] += 1;
        }
        for (place, home) in homes(setting) {
            over[usize::from(place)] -= i64::from(home.residents);
        }
        for (place, home) in homes(setting).filter(|(_, h)| h.jobs.iter().all(|j| !known.contains(&j.id))) {
            for _ in 0..(-over[usize::from(place)]).max(0) {
                let from = (0..over.len()).max_by_key(|i| (over[*i], Reverse(*i))).expect("there are places");
                let Some(r) = self.people.iter_mut().rev().find(|r| usize::from(r.place) == from).filter(|_| over[from] > 0) else { return };
                let job = pick_job(home, mix(self.seed ^ mix(u64::from(r.id))));
                *r = Resident { place, job, hard_days: 0, ..*r };
                over[from] -= 1;
                over[usize::from(place)] += 1;
            }
        }
    }

    /// Residents a player at this place could meet, for giving bodies to. `spot` narrows it.
    /// The same people come back while they stay, so nobody flickers in and out.
    pub fn near<'a>(
        &'a self,
        setting: &'a Setting,
        place: &'a str,
        spot: Option<&'a str>,
        minute: u64,
        limit: usize,
    ) -> impl Iterator<Item = (&'a Resident, Doing)> + 'a {
        let matches = move |r: &'a Resident| match r.whereabouts(setting, self.seed, minute) {
            Where::At { doing: Doing::Asleep, .. } => None,
            Where::At { place: p, spot: s, doing } if p == place && spot.is_none_or(|x| x == s) => Some((r, doing)),
            _ => None,
        };
        self.people.iter().filter_map(matches).take(limit)
    }

    /// Everyone who is up and not in a ship, with their "place/spot".
    pub fn awake<'a>(&'a self, setting: &'a Setting, minute: u64) -> impl Iterator<Item = (&'a Resident, String)> + 'a {
        self.people.iter().filter_map(move |r| match r.whereabouts(setting, self.seed, minute) {
            Where::Flying { .. } | Where::At { doing: Doing::Asleep, .. } => None,
            Where::At { place, spot, .. } => Some((r, format!("{place}/{spot}"))),
        })
    }

    pub fn whereabouts<'a>(&self, setting: &'a Setting, resident: &Resident, minute: u64) -> Where<'a> {
        resident.whereabouts(setting, self.seed, minute)
    }

    pub fn name(&self, setting: &Setting, resident: &Resident) -> String {
        let roll = mix(self.seed ^ mix(u64::from(resident.id) + 0x6e61_6d65));
        let (first, last) = (&setting.rules.first_names, &setting.rules.last_names);
        let first = &first[roll as usize % first.len()];
        let last = &last[(roll >> 32) as usize % last.len()];
        format!("{first} {last}")
    }

    pub fn count_at(&self, setting: &Setting, place: &str) -> u32 {
        self.people.iter().filter(|r| r.place(setting).id == place).count() as u32
    }

    /// Kilograms a day this place buys through shops, by good.
    pub fn demand(&self, setting: &Setting, place: &str) -> Vec<(String, f64)> {
        let rules = &setting.rules;
        let people = f64::from(self.count_at(setting, place) * rules.stands_for);
        rules.needs.iter().map(|n| (n.good.clone(), people * n.kg_per_day * rules.shop_share)).collect()
    }

    /// How well a job is being done, for scaling what it makes: 1 is fully staffed and settled,
    /// 0 is nobody there. Unhappy people get half as much done.
    pub fn output(&self, setting: &Setting, job: &str) -> f64 {
        let Some((home, wanted)) = homes(setting).find_map(|(_, h)| Some((h, h.jobs.iter().find(|j| j.id == job)?))) else {
            return 0.0;
        };
        let shares: u32 = home.jobs.iter().map(|j| j.share).sum();
        let posts = f64::from(home.residents) * f64::from(wanted.share) / f64::from(shares);
        let effort = |r: &Resident| 0.5 + 0.5 * (f64::from(r.mood) / f64::from(FIRST_MOOD)).min(1.0);
        let work: f64 = self.people.iter().filter(|r| r.job(setting).id == job).map(effort).sum();
        (work / posts).min(1.0)
    }

    /// The average mood at a place, 0 to 100. `None` where nobody lives.
    pub fn mood(&self, setting: &Setting, place: &str) -> Option<f64> {
        let (sum, n) = self.people.iter().filter(|r| r.place(setting).id == place).fold((0u32, 0u32), |(s, n), r| (s + u32::from(r.mood), n + 1));
        (n > 0).then(|| f64::from(sum) / f64::from(n))
    }

    /// Something happened that everyone at a place is glad or sorry about.
    pub fn cheer(&mut self, setting: &Setting, place: &str, by: i32) {
        for r in self.people.iter_mut().filter(|r| r.place(setting).id == place) {
            r.mood = (i32::from(r.mood) + by).clamp(0, 100) as u8;
        }
    }

    /// One day passes. Calling it twice for the same day would age people twice, so the caller
    /// saves the day it last ran along with the result.
    pub fn day(&mut self, setting: &Setting, day: u32, supply: &Supply) -> Vec<Move> {
        let rules = &setting.rules;
        // Worst essential, and the average over everything, for each place.
        let state: Vec<(f64, f64)> = setting
            .places
            .iter()
            .map(|p| {
                let met = |n: &crate::setting::Need| supply.met(&p.id, &n.good);
                let worst = rules.needs.iter().filter(|n| !n.luxury).map(met).fold(1.0, f64::min);
                (worst, rules.needs.iter().map(met).sum::<f64>() / rules.needs.len() as f64)
            })
            .collect();
        let mut living = vec![0u32; setting.places.len()];
        for r in &self.people {
            living[usize::from(r.place)] += 1;
        }

        let mut moves = Vec::new();
        for r in &mut self.people {
            let (worst, average) = state[usize::from(r.place)];
            let change = if worst < VERY_SHORT {
                rules.mood.very_short
            } else if average < WELL_SUPPLIED {
                rules.mood.short
            } else {
                rules.mood.well_supplied
            };
            r.mood = (i32::from(r.mood) + change).clamp(0, 100) as u8;
            r.hard_days = if worst < VERY_SHORT { r.hard_days.saturating_add(1) } else { 0 };

            let roll = mix(self.seed ^ mix(u64::from(r.id) << 32 | u64::from(day)));
            let chance = (roll >> 11) as f64 / (1u64 << 53) as f64;
            if u32::from(r.hard_days) <= rules.patience_days || chance >= rules.leave_chance {
                continue;
            }
            // Whichever well-supplied place has the largest share of its room empty.
            let empty = |place: u16, home: &Home| 1.0 - f64::from(living[usize::from(place)]) / f64::from(home.room);
            let best = homes(setting)
                .filter(|(place, home)| {
                    *place != r.place
                        && living[usize::from(*place)] < home.room
                        && state[usize::from(*place)].0 >= WELL_SUPPLIED
                })
                .max_by(|(a, x), (b, y)| empty(*a, x).total_cmp(&empty(*b, y)));
            let Some((place, home)) = best else { continue };
            living[usize::from(r.place)] -= 1;
            living[usize::from(place)] += 1;
            moves.push(Move {
                resident: r.id,
                from: r.place(setting).id.clone(),
                to: setting.places[usize::from(place)].id.clone(),
            });
            *r = Resident { place, job: pick_job(home, mix(roll)), hard_days: 0, ..*r };
        }
        moves
    }

    /// Something to say if a player stops them. What their town goes short of or through comes up first.
    pub fn small_talk<'a>(&self, setting: &'a Setting, resident: &Resident, now: &Talk) -> &'a Line {
        let place = &resident.place(setting).id;
        let hour = (now.minute / 60 % 24) as u32;
        let applies = |when: &When| match when {
            When::Any => false,
            When::Content => resident.mood >= CONTENT_FROM,
            When::Unhappy => resident.mood < UNHAPPY_BELOW,
            When::Short(good) => now.supply.met(place, good) < VERY_SHORT,
            When::Job(id) => resident.job(setting).id == *id,
            When::At(at) => now.at == at || now.at.strip_prefix(at.as_str()).is_some_and(|rest| rest.starts_with('/')),
            When::Hours(from, to) => (hour + 24 - from) % 24 < (to + 24 - from) % 24,
            When::Event(kind) => now.events.iter().any(|(there, k)| there == place && k == kind),
        };
        let pressing = |when: &When| matches!(when, When::Short(_) | When::Event(_));
        let roll = mix(u64::from(resident.id) ^ mix(now.minute / 60));
        let lines = |wanted: &dyn Fn(&When) -> bool| -> Vec<&'a Line> { setting.rules.small_talk.iter().filter(|t| wanted(&t.when)).flat_map(|t| &t.lines).collect() };
        // Even now and then, people talk about nothing much.
        let tries: [&dyn Fn(&When) -> bool; 2] = [&|w| pressing(w) && applies(w), &|w| !pressing(w) && applies(w)];
        let first = match roll % 8 {
            0 => 2,
            1 | 2 => 1,
            _ => 0,
        };
        let found = tries.iter().skip(first).map(|t| lines(*t)).find(|l| !l.is_empty());
        let found = found.unwrap_or_else(|| lines(&|w| *w == When::Any));
        found[(roll >> 8) as usize % found.len()]
    }
}

/// What there is to talk about.
#[derive(Clone, Copy, Debug)]
pub struct Talk<'a> {
    /// Of the town's clock.
    pub minute: u64,
    /// "place/spot" where they stand.
    pub at: &'a str,
    pub supply: &'a Supply,
    /// Events, by the place they are at and their kind.
    pub events: &'a [(String, String)],
}

impl Resident {
    pub fn place<'a>(&self, setting: &'a Setting) -> &'a Place {
        &setting.places[usize::from(self.place)]
    }

    pub fn job<'a>(&self, setting: &'a Setting) -> &'a Job {
        &self.home(setting).jobs[usize::from(self.job)]
    }

    fn home<'a>(&self, setting: &'a Setting) -> &'a Home {
        self.place(setting).home.as_ref().expect("residents only live in homes")
    }

    /// For people who fly for themselves.
    pub fn ship<'a>(&self, setting: &'a Setting) -> Option<&'a str> {
        let ships = &self.job(setting).ships;
        if ships.is_empty() { None } else { Some(&ships[mix(u64::from(self.id)) as usize % ships.len()]) }
    }

    fn whereabouts<'a>(&self, setting: &'a Setting, seed: u64, minute: u64) -> Where<'a> {
        let (place, home, job) = (self.place(setting), self.home(setting), self.job(setting));
        let own = mix(seed ^ mix(u64::from(self.id) + 0x7368_6966));
        let turn = if job.rounds { own % 3 * 8 * 60 } else { 0 };
        let start = u64::from(job.start) * 60 + turn + (own >> 8) % 40;
        // Their own day begins when their shift does.
        let since = minute + DAY - start % DAY;
        let (today, t) = (since / DAY, since % DAY);
        let work = u64::from(job.hours) * 60;
        let day_off = (today + (own >> 16)).is_multiple_of(7);

        let at = |spot: &'a str, doing| Where::At { place: &place.id, spot, doing };
        if t < work && !day_off {
            let Some(ship) = self.ship(setting) else { return at(&job.at, Doing::Working) };
            let others: Vec<&Place> = setting.places.iter().filter(|p| p.home.is_some() && p.id != place.id).collect();
            let Some(there) = others.get(mix(own ^ today) as usize % others.len().max(1)) else {
                return at(&job.at, Doing::Working);
            };
            // Out, an unhurried while on the pad, and back.
            let done = t as f64 / work as f64;
            return match done {
                d if d < 0.4 => Where::Flying { from: &place.id, to: &there.id, along: d / 0.4, ship },
                d if d < 0.6 => {
                    // In the ship hall, where there is one.
                    let hall = there.spots.iter().find(|s| *s == &SHIP_HALL[1..]);
                    let spot = hall.or_else(|| there.home.as_ref().map(|h| &h.jobs[0].at)).map_or("", String::as_str);
                    Where::At { place: &there.id, spot, doing: Doing::Working }
                }
                d => Where::Flying { from: &there.id, to: &place.id, along: (d - 0.6) / 0.4, ship },
            };
        }
        let sleep = DAY - 9 * 60;
        let evening = &home.evenings[mix(own ^ today ^ 0x6576) as usize % home.evenings.len()];
        match t {
            t if (sleep..sleep + 8 * 60).contains(&t) => at(&home.beds, Doing::Asleep),
            t if t < sleep && t >= work.min(sleep) && t - work.min(sleep) < 150 => at(evening, Doing::Out),
            // Days off are spent out and about in the afternoon.
            t if day_off && (120..420).contains(&t) => at(evening, Doing::Out),
            _ => at(&home.beds, Doing::AtHome),
        }
    }
}

fn homes(setting: &Setting) -> impl Iterator<Item = (u16, &Home)> {
    setting.places.iter().enumerate().filter_map(|(i, p)| Some((i as u16, p.home.as_ref()?)))
}

fn pick_job(home: &Home, roll: u64) -> u16 {
    let total: u64 = home.jobs.iter().map(|j| u64::from(j.share)).sum();
    let mut left = roll % total.max(1);
    for (i, job) in home.jobs.iter().enumerate() {
        if left < u64::from(job.share) {
            return i as u16;
        }
        left -= u64::from(job.share);
    }
    0
}
