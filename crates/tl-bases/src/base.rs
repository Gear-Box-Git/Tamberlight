//! One base, and what happens to it as time passes.

use crate::ground::{Sky, Spot, Under, Weather, CELL};
use crate::rules::{From, Level, ModuleSpec, Power, Rules, FUEL, ICE, PLATE};
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};
use tl_core::AccountId;
use tl_ledger::derive_id;

/// Minutes in one step of the simulation.
pub const STEP: i64 = 10;
pub(crate) const DAY: i64 = 24 * 60;
/// Drones stay in when a storm is stronger than this, in thousandths.
const DRONE_STORM: i64 = 500;

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
pub enum Owner {
    Person(AccountId),
    Company(u64),
}

/// What a guest may do. Each step includes the one before.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
pub enum Role {
    /// Doors open and guns hold their fire.
    Visitor,
    /// Uses benches and puts goods in.
    Helper,
    /// Also takes goods out.
    Keeper,
    /// Also builds and takes down.
    Builder,
}

/// Cells of 5 m, counted from the corner of the first plot. +x is right and +z is back.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
pub struct Cell {
    pub x: i32,
    pub z: i32,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Module {
    pub kind: String,
    /// Its corner with the least x and z.
    pub at: Cell,
    /// Quarter turns, anticlockwise from above.
    pub turn: u8,
    /// 0 until the drones finish it.
    pub level: u8,
    /// Hundredths of a point of damage it can still take.
    pub hp: i64,
    pub on: bool,
    /// Whether it ran in the last step.
    pub running: bool,
}

/// Work for the drones: a new module or its next level.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Build {
    pub module: u32,
    pub level: u8,
    pub minutes_left: i64,
    pub begun: bool,
    /// What was taken for it, with its quality, for giving back.
    pub took: Vec<(String, i64, i64)>,
}

/// A doorway between two sealed modules, in metres from the middle of the first plot.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Link {
    pub a: u32,
    pub b: u32,
    pub x: f64,
    pub z: f64,
    /// True if you walk through it along x.
    pub along_x: bool,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Trouble {
    NoPower,
    NoFuel,
    NoWater,
    StoreFull,
    OreGone,
    NoPlate,
}

/// What to tell the owner.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum News {
    Built { module: u32, level: u8 },
    Broken { module: u32 },
    Trouble(Trouble),
    /// Raiders are near a base with people in it. The server flies them in.
    RaidersComing { strength: i64 },
    /// Raiders came while everyone was away.
    Raid { held: bool, strength: i64, guard: i64, taken: Vec<(String, i64)> },
    RentDue { days: i64 },
}

/// What a stretch of time did to the goods in the ledger.
#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub struct Tally {
    /// Kilograms made less kilograms used, by good.
    pub goods: BTreeMap<String, i64>,
    /// Kilograms raiders carried off.
    pub taken: BTreeMap<String, i64>,
    pub news: Vec<News>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Base {
    pub owner: Owner,
    pub name: String,
    pub spot: Spot,
    /// Height of its floor from the middle of the moon or rock.
    pub level: f64,
    pub plots: BTreeSet<(i32, i32)>,
    pub guests: BTreeMap<AccountId, Role>,
    pub modules: BTreeMap<u32, Module>,
    pub queue: Vec<Build>,
    pub next: u32,
    pub claimed: i64,
    /// The rent is paid up to this minute.
    pub paid: i64,
    /// Everything up to this minute has happened.
    pub at: i64,
    /// Minutes since `at` that the drones have already put into the first thing in the queue.
    #[serde(default)]
    pub worked: i64,
    /// Watt minutes in the batteries.
    pub charge: i64,
    /// Goods too little to be a whole kilogram yet, in grams.
    pub grams: BTreeMap<String, i64>,
    /// Raiders took something last at this minute.
    pub raided: Option<i64>,
    pub troubles: BTreeSet<TroubleKey>,
}

/// [`Trouble`] as saved, so each is told once until it clears.
pub type TroubleKey = u8;

/// How a job on the power screen is doing, for the interface.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Job {
    pub made: i64,
    pub used: i64,
    pub wanted: i64,
    pub charge: i64,
    pub battery: i64,
}

impl Module {
    pub fn spec<'a>(&self, rules: &'a Rules) -> &'a ModuleSpec {
        &rules.modules[&self.kind]
    }
    /// Its numbers now. `None` until it is built.
    pub fn now<'a>(&self, rules: &'a Rules) -> Option<&'a Level> {
        self.spec(rules).levels.get(usize::from(self.level).checked_sub(1)?)
    }
    /// Cells across and deep as it stands.
    pub fn size(&self, rules: &Rules) -> (i32, i32) {
        let (w, d) = self.spec(rules).size;
        if self.turn.is_multiple_of(2) { (w, d) } else { (d, w) }
    }
    fn full(&self, rules: &Rules) -> i64 {
        self.now(rules).map_or(0, |l| l.hp * 100)
    }
    /// Built, switched on and not too badly damaged. It may still lack power.
    pub fn fit(&self, rules: &Rules) -> bool {
        self.level > 0 && self.on && self.hp * 100 >= self.full(rules) * rules.base.broken
    }
    /// Hundredths of full strength.
    pub fn strength(&self, rules: &Rules) -> i64 {
        match self.full(rules) {
            0 => 0,
            full => self.hp * 100 / full,
        }
    }
    /// Damage in points. Something is always left standing.
    pub(crate) fn hurt(&mut self, rules: &Rules, hundredths: i64) {
        let least = self.full(rules) * rules.base.ruin / 100;
        self.hp = self.hp.min((self.hp - hundredths.max(0)).max(least));
    }
}

/// How two modules' cells meet: the middle of the shared edge.
fn meet(a: (Cell, (i32, i32)), b: (Cell, (i32, i32))) -> Option<(f64, f64, bool)> {
    let span = |p: i32, n: i32, q: i32, m: i32| (p.max(q), (p + n).min(q + m));
    let ((pa, sa), (pb, sb)) = (a, b);
    let middle = |(lo, hi): (i32, i32)| f64::from(lo + (hi - lo - 1) / 2) + 0.5;
    if pa.x + sa.0 == pb.x || pb.x + sb.0 == pa.x {
        let s = span(pa.z, sa.1, pb.z, sb.1);
        if s.1 > s.0 {
            return Some((f64::from(pa.x.max(pb.x)), middle(s), true));
        }
    }
    if pa.z + sa.1 == pb.z || pb.z + sb.1 == pa.z {
        let s = span(pa.x, sa.0, pb.x, sb.0);
        if s.1 > s.0 {
            return Some((middle(s), f64::from(pa.z.max(pb.z)), false));
        }
    }
    None
}

impl Base {
    pub fn new(owner: Owner, name: &str, spot: Spot, level: f64, now: i64, free_days: i64) -> Self {
        Self {
            owner,
            name: name.into(),
            spot,
            level,
            plots: BTreeSet::from([(0, 0)]),
            guests: BTreeMap::new(),
            modules: BTreeMap::new(),
            queue: Vec::new(),
            worked: 0,
            next: 1,
            claimed: now,
            paid: now + free_days * DAY,
            at: now,
            charge: 0,
            grams: BTreeMap::new(),
            raided: None,
            troubles: BTreeSet::new(),
        }
    }

    /// Metres from the middle of the first plot, for a place counted in cells.
    pub fn metres(rules: &Rules, x: f64, z: f64) -> (f64, f64) {
        let half = f64::from(rules.base.plot_cells) / 2.0;
        ((x - half) * CELL, (z - half) * CELL)
    }

    pub(crate) fn cells(at: Cell, size: (i32, i32)) -> impl Iterator<Item = Cell> {
        (0..size.0 * size.1).map(move |k| Cell { x: at.x + k % size.0, z: at.z + k / size.0 })
    }

    pub fn plot_of(rules: &Rules, c: Cell) -> (i32, i32) {
        (c.x.div_euclid(rules.base.plot_cells), c.z.div_euclid(rules.base.plot_cells))
    }

    /// Doorways between sealed modules that stand side by side.
    pub fn links(&self, rules: &Rules) -> Vec<Link> {
        let sealed: Vec<_> = self.modules.iter().filter(|(_, m)| m.level > 0 && m.spec(rules).sealed).collect();
        let mut out = Vec::new();
        for (i, (a, m)) in sealed.iter().enumerate() {
            for (b, n) in &sealed[i + 1..] {
                if let Some((x, z, along_x)) = meet((m.at, m.size(rules)), (n.at, n.size(rules))) {
                    let (x, z) = Self::metres(rules, x, z);
                    out.push(Link { a: **a, b: **b, x, z, along_x });
                }
            }
        }
        out
    }

    fn built<'a>(&'a self, rules: &'a Rules) -> impl Iterator<Item = (u32, &'a Module, &'a Level)> + 'a {
        self.modules.iter().filter_map(|(id, m)| Some((*id, m, m.now(rules)?)))
    }
    /// Kilograms of loose goods it has room for. Damage never shrinks a store.
    pub fn room(&self, rules: &Rules) -> i64 {
        self.built(rules).map(|(_, _, l)| l.store).sum()
    }
    pub fn racks(&self, rules: &Rules) -> usize {
        self.built(rules).map(|(_, _, l)| l.racks).sum()
    }
    /// The best bench that has power, 0 if there is none.
    pub fn bench(&self, rules: &Rules) -> u8 {
        self.built(rules).filter(|(_, m, _)| m.running).map(|(_, _, l)| l.bench).max().unwrap_or(0)
    }
    fn battery(&self, rules: &Rules) -> i64 {
        self.built(rules).filter(|(_, m, _)| m.fit(rules)).map(|(_, _, l)| l.battery * 60).sum()
    }
    /// Strength against raiders now.
    pub fn guard(&self, rules: &Rules) -> i64 {
        self.built(rules).filter(|(_, m, _)| m.running).map(|(_, m, l)| l.guard * m.strength(rules) / 100).sum()
    }
    /// Hundredths of damage kept off by the best shield mast that has power.
    pub fn shelter(&self, rules: &Rules) -> i64 {
        self.built(rules).filter(|(_, m, _)| m.running).map(|(_, _, l)| l.shelter).max().unwrap_or(0)
    }
    /// The rent has run out: everything is off and the drones are parked.
    pub fn dormant(&self, now: i64) -> bool {
        now >= self.paid
    }

    /// Power made, used and wanted at this moment, for the interface.
    pub fn power(&self, rules: &Rules, sky: Sky) -> Job {
        let mut j = Job { charge: self.charge / 60, battery: self.battery(rules) / 60, ..Job::default() };
        for (_, m, l) in self.built(rules).filter(|(_, m, _)| m.fit(rules)) {
            j.wanted += l.uses;
            j.used += if m.running { l.uses } else { 0 };
            j.made += match l.power {
                Power::None => 0,
                Power::Wind(w) => w * sky.wind / 1000,
                Power::Sun(w) => w * sky.sun / 1000,
                Power::Fuel(w, _) => if m.running { w } else { 0 },
            };
        }
        j
    }

    /// Runs time on to `now`, or for one day if that comes first. `stock` is what the ledger holds
    /// here in kilograms, `dug` how much ore this ground has given up so far, `secret` a number only
    /// the server knows, and `watched` whether any of its people are there.
    #[allow(clippy::too_many_arguments)]
    pub fn advance(&mut self, rules: &Rules, under: &Under, sky: &dyn Weather, stock: &BTreeMap<String, i64>, dug: &mut i64, secret: u128, watched: bool, now: i64) -> Tally {
        let mut tally = Tally::default();
        // Everything in grams from here on.
        let mut have: BTreeMap<String, i64> = stock.iter().map(|(g, kg)| (g.clone(), kg * 1000)).collect();
        for (g, n) in std::mem::take(&mut self.grams) {
            *have.entry(g).or_default() += n;
        }
        let until = now.min(self.at + DAY);
        while self.at + STEP <= until {
            let minute = self.at;
            if self.dormant(self.at) {
                for m in self.modules.values_mut() {
                    m.running = false;
                }
                // Weather does not wait for the rent, but raiders and drones do.
                self.wear(rules, sky.sky(&self.spot, minute), &mut tally);
            } else {
                let air = sky.sky(&self.spot, minute);
                let mut seen = BTreeSet::new();
                self.run(rules, under, air, &mut have, dug, &mut seen);
                self.wear(rules, air, &mut tally);
                self.drones(rules, air, &mut have, &mut seen, &mut tally);
                self.worked = 0;
                if self.at / DAY != (self.at + STEP) / DAY {
                    self.midnight(rules, under, &mut have, secret, watched, &mut tally);
                }
                for t in seen.iter().filter(|t| !self.troubles.contains(*t)) {
                    tally.news.push(News::Trouble(TROUBLES[usize::from(*t)]));
                }
                self.troubles = seen;
            }
            self.at += STEP;
        }
        for (g, n) in have {
            let kg = n.div_euclid(1000);
            let change = kg - stock.get(&g).copied().unwrap_or(0) + tally.taken.get(&g).copied().unwrap_or(0);
            if change != 0 {
                tally.goods.insert(g.clone(), change);
            }
            if n % 1000 != 0 {
                self.grams.insert(g, n.rem_euclid(1000));
            }
        }
        tally
    }

    /// Power, water, food and ore for one step.
    fn run(&mut self, rules: &Rules, under: &Under, air: Sky, have: &mut BTreeMap<String, i64>, dug: &mut i64, seen: &mut BTreeSet<TroubleKey>) {
        let room = self.room(rules) * 1000;
        let mut held: i64 = have.values().sum();
        let take = |have: &mut BTreeMap<String, i64>, held: &mut i64, good: &str, n: i64| {
            let h = have.entry(good.into()).or_default();
            if *h < n {
                return false;
            }
            *h -= n;
            *held -= n;
            true
        };
        let per_step = |hour: i64| hour * STEP / 60;

        let battery = self.battery(rules);
        let mut supply = 0;
        let mut demand = 0;
        for (_, m, l) in self.built(rules).filter(|(_, m, _)| m.fit(rules)) {
            supply += match l.power {
                Power::Wind(w) => w * air.wind / 1000 * STEP,
                Power::Sun(w) => w * air.sun / 1000 * STEP,
                _ => 0,
            };
            demand += l.uses * STEP;
            let _ = m;
        }
        let mut order: Vec<(u8, u32)> = self.modules.iter().map(|(id, m)| (m.spec(rules).order, *id)).collect();
        order.sort_unstable();
        self.charge = self.charge.min(battery) + supply;
        for m in self.modules.values_mut() {
            m.running = m.fit(rules) && m.now(rules).is_some_and(|l| l.uses == 0);
        }
        // Generators only start when wind, sun and batteries will not do.
        for (_, id) in &order {
            let m = self.modules.get_mut(id).expect("ordered from the same list");
            let Some(l) = m.now(rules) else { continue };
            if let Power::Fuel(w, grams) = l.power {
                m.running = false;
                if m.fit(rules) && self.charge < demand {
                    if take(have, &mut held, FUEL, per_step(grams)) {
                        self.charge += w * STEP;
                        m.running = true;
                    } else {
                        seen.insert(Trouble::NoFuel as u8);
                    }
                }
            }
        }
        for (_, id) in &order {
            let m = self.modules.get_mut(id).expect("ordered from the same list");
            let Some(l) = m.now(rules) else { continue };
            if l.uses == 0 || !m.fit(rules) {
                continue;
            }
            if self.charge < l.uses * STEP {
                seen.insert(Trouble::NoPower as u8);
                continue;
            }
            if let Some((good, hourly, from)) = &l.gives {
                let mut made = per_step(*hourly);
                let mut feeds: Vec<(&str, i64)> = l.feeds.iter().map(|(g, n)| (g.as_str(), per_step(*n))).collect();
                match from {
                    From::Nothing => {}
                    From::Water if under.water > 0 => made = made * under.water / 100,
                    From::Water => feeds.push((ICE, made)),
                    From::Ore => {
                        made = (made * under.ore / 100).min(under.reserve * 1000 - *dug);
                        if made <= 0 {
                            seen.insert(Trouble::OreGone as u8);
                            continue;
                        }
                    }
                }
                let used: i64 = feeds.iter().map(|f| f.1).sum();
                if held - used + made > room {
                    seen.insert(Trouble::StoreFull as u8);
                    continue;
                }
                if feeds.iter().any(|(g, n)| have.get(*g).copied().unwrap_or(0) < *n) {
                    seen.insert(Trouble::NoWater as u8);
                    continue;
                }
                for (g, n) in feeds {
                    take(have, &mut held, g, n);
                }
                *have.entry(good.clone()).or_default() += made;
                held += made;
                if *from == From::Ore {
                    *dug += made;
                }
            }
            self.charge -= l.uses * STEP;
            m.running = true;
        }
        self.charge = self.charge.min(battery);
    }

    /// Dust, ice and time.
    fn wear(&mut self, rules: &Rules, air: Sky, tally: &mut Tally) {
        let shelter = self.shelter(rules);
        let b = &rules.base;
        // Hundredths of full strength in a day, times 1000.
        let daily = b.calm_wear * 1000 + b.storm_wear * air.storm * (100 - shelter) / 100;
        for (id, m) in &mut self.modules {
            let full = m.full(rules);
            let was = m.fit(rules);
            m.hurt(rules, full * daily / 100_000 * STEP / DAY);
            if was && !m.fit(rules) {
                tally.news.push(News::Broken { module: *id });
            }
        }
    }

    /// How many drones are at work here. There is always one.
    pub fn drones_out(&self, rules: &Rules) -> i64 {
        1 + self.built(rules).filter(|(_, m, _)| m.running).map(|(_, _, l)| i64::from(l.drones)).max().unwrap_or(0)
    }

    /// The module in the worst state, and how strong it still is.
    fn worst(&self, rules: &Rules) -> Option<(i64, u32)> {
        self.modules.iter().filter(|(_, m)| m.level > 0).map(|(id, m)| (m.strength(rules), *id)).min()
    }

    /// Whether something is so near breaking that the drones mend it before they build.
    fn urgent(&self, rules: &Rules) -> bool {
        self.worst(rules).is_some_and(|(s, _)| s < rules.base.broken * 2)
    }

    /// Work done on the queue since it was last written down: the whole base moves on in steps of
    /// [`STEP`], but nobody should wait ten minutes for a five minute tent.
    fn unsaid(&self, rules: &Rules, sky: &dyn Weather, now: i64) -> i64 {
        let since = (now - self.at).min(STEP) - self.worked;
        let idle = self.queue.is_empty() || since <= 0 || self.dormant(self.at) || self.urgent(rules);
        if idle || sky.sky(&self.spot, self.at).storm > DRONE_STORM { 0 } else { since }
    }

    /// Whether the first thing in the queue is finished by now.
    pub fn finished(&self, rules: &Rules, sky: &dyn Weather, now: i64) -> bool {
        // The weather is asked last, as this is looked at for every base every second.
        let most = (now - self.at).min(STEP) * self.drones_out(rules);
        self.queue.first().is_some_and(|b| b.minutes_left <= most) && self.queue[0].minutes_left <= self.unsaid(rules, sky, now) * self.drones_out(rules)
    }

    /// Writes down what the drones have built since the last step. Done before anything here is changed.
    pub fn catch_up(&mut self, rules: &Rules, sky: &dyn Weather, now: i64) -> Vec<News> {
        let mut news = Vec::new();
        let since = self.unsaid(rules, sky, now);
        if since > 0 {
            self.build(rules, since * self.drones_out(rules), &mut news);
            self.worked += since;
        }
        if self.queue.is_empty() {
            // Drones with nothing to do get no head start on what is ordered next.
            self.worked = (now - self.at).clamp(0, STEP);
        }
        news
    }

    /// Minutes until each thing in the queue is done once the drones get to it, and how long it takes in all.
    pub fn waits(&self, rules: &Rules, sky: &dyn Weather, now: i64) -> Vec<(i64, i64)> {
        let drones = self.drones_out(rules);
        let mut done = self.unsaid(rules, sky, now) * drones;
        let up = |minutes: i64| (minutes + drones - 1) / drones;
        let wait = |b: &Build| {
            let left = (b.minutes_left - done).max(0);
            done -= b.minutes_left - left;
            let all = self.modules.get(&b.module).map_or(b.minutes_left, |m| m.spec(rules).levels[usize::from(b.level) - 1].minutes);
            (up(left), up(all))
        };
        self.queue.iter().map(wait).collect()
    }

    /// Puts so many minutes of one drone's work into the queue, the first thing first.
    fn build(&mut self, rules: &Rules, mut minutes: i64, news: &mut Vec<News>) {
        while minutes > 0 && !self.queue.is_empty() {
            let b = &mut self.queue[0];
            b.begun = true;
            let spent = minutes.min(b.minutes_left);
            b.minutes_left -= spent;
            minutes -= spent;
            if b.minutes_left > 0 {
                return;
            }
            let b = self.queue.remove(0);
            if let Some(m) = self.modules.get_mut(&b.module) {
                let missing = m.full(rules) - m.hp;
                m.level = b.level;
                // New work is sound; old damage stays until it is mended.
                m.hp = m.full(rules) - missing;
                news.push(News::Built { module: b.module, level: b.level });
            }
        }
    }

    /// Drones mend what is broken, then build, then mend the rest.
    fn drones(&mut self, rules: &Rules, air: Sky, have: &mut BTreeMap<String, i64>, seen: &mut BTreeSet<TroubleKey>, tally: &mut Tally) {
        if air.storm > DRONE_STORM {
            return;
        }
        for _ in 0..self.drones_out(rules) {
            let worst = self.worst(rules);
            if !self.urgent(rules) && !self.queue.is_empty() {
                self.build(rules, STEP - self.worked, &mut tally.news);
            } else if let Some((_, id)) = worst.filter(|(s, _)| *s < 95) {
                let grams = rules.base.mend * rules.base.mend_plate * STEP / 60;
                let plate = have.entry(PLATE.into()).or_default();
                if *plate < grams {
                    seen.insert(Trouble::NoPlate as u8);
                    continue;
                }
                *plate -= grams;
                let m = self.modules.get_mut(&id).expect("found above");
                m.hp = (m.hp + rules.base.mend * 100 * STEP / 60).min(m.full(rules));
            }
        }
    }

    /// Once a day: rent, and perhaps raiders.
    fn midnight(&mut self, rules: &Rules, under: &Under, have: &mut BTreeMap<String, i64>, secret: u128, watched: bool, tally: &mut Tally) {
        let left = (self.paid - self.at) / DAY;
        if left <= 3 {
            tally.news.push(News::RentDue { days: left });
        }
        let r = &rules.base.raids;
        let roll = derive_id("base.raid", &[secret, self.claimed as u128, (self.at / DAY) as u128, self.level.to_bits().into()]);
        let quiet = self.raided.is_some_and(|t| self.at - t < r.quiet_days * DAY);
        if i64::from((roll >> 64) as u32 % 1000) >= under.danger || self.at - self.claimed < r.settled_days * DAY || quiet {
            return;
        }
        let strength = r.strength.0 + i64::from((roll >> 32) as u32 % 1001) * (r.strength.1 - r.strength.0) / 1000;
        if watched {
            tally.news.push(News::RaidersComing { strength });
            return;
        }
        let guard = self.guard(rules);
        let held = guard >= strength;
        let mut taken = Vec::new();
        if !held {
            self.raided = Some(self.at);
            // The better the guard, the less they get.
            let short = (strength - guard) * 100 / strength;
            for (g, n) in have.iter_mut() {
                let kg = *n / 1000 * r.most_taken * short / 10_000;
                if kg > 0 {
                    *n -= kg * 1000;
                    *tally.taken.entry(g.clone()).or_default() += kg;
                    taken.push((g.clone(), kg));
                }
            }
            let shelter = self.shelter(rules);
            let ids: Vec<u32> = self.modules.keys().copied().collect();
            for k in 0..3u32 {
                let Some(id) = ids.get((roll >> (k * 8)) as usize % ids.len().max(1)) else { break };
                let m = self.modules.get_mut(id).expect("from the same list");
                m.hurt(rules, m.full(rules) * r.damage / 100 * short / 100 * (100 - shelter) / 100);
            }
        }
        tally.news.push(News::Raid { held, strength, guard, taken });
    }
}

const TROUBLES: [Trouble; 6] = [Trouble::NoPower, Trouble::NoFuel, Trouble::NoWater, Trouble::StoreFull, Trouble::OreGone, Trouble::NoPlate];
