//! A gun in use: trigger, fire modes, heat, dirt, jams and reloading.
//!
//! Rounds are never made or lost. They sit in the gun, in a magazine or loose in the pouch,
//! and every move takes from one place and adds to another in the same step, so stopping a
//! reload at any moment leaves the count right.

use std::collections::BTreeMap;

use serde::{Deserialize, Serialize};

use crate::{
    catalogue::{Ammo, Feed, FireMode, GunSpec, Kind, Maker},
    chance::unit,
    feel::ON_SIGHTS,
    made::Made,
    stats::{kick_now, Stats},
};

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum Round {
    #[default]
    Standard,
    /// Goes through light and medium armour, does less to bare skin.
    HardTip,
    /// Burns, but stops sooner and is louder.
    Hot,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Magazine {
    pub maker: Maker,
    pub ammo: Ammo,
    pub round: Round,
    pub count: u32,
    pub capacity: u32,
}

/// Ammunition a person carries.
#[derive(Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct Pouch {
    /// On the chest, quick to reach.
    pub belt: Vec<Magazine>,
    /// In the backpack, slow to reach.
    pub pack: Vec<Magazine>,
    pub loose: BTreeMap<(Ammo, Round), u32>,
}

impl Pouch {
    pub fn rounds(&self, ammo: Ammo) -> u32 {
        let held = self.belt.iter().chain(&self.pack).filter(|m| m.ammo == ammo).map(|m| m.count);
        held.sum::<u32>() + self.loose.iter().filter(|((a, _), _)| *a == ammo).map(|(_, n)| n).sum::<u32>()
    }

    /// Fill a magazine by hand from loose rounds, on a bench. Returns rounds moved.
    /// A magazine holds one type at a time, so another type goes in only when it is empty.
    pub fn refill(&mut self, mag: &mut Magazine, round: Round) -> u32 {
        if mag.count > 0 && mag.round != round {
            return 0;
        }
        let Some(have) = self.loose.get_mut(&(mag.ammo, round)) else { return 0 };
        let moved = (*have).min(mag.capacity.saturating_sub(mag.count));
        if moved > 0 {
            *have -= moved;
            mag.count += moved;
            mag.round = round;
        }
        moved
    }

    /// Fullest magazine that fits, belt first. Prefers the asked round type.
    fn find(&self, gun: &GunSpec, want: Round) -> Option<(bool, usize)> {
        let best = |list: &[Magazine], strict: bool| {
            list.iter()
                .enumerate()
                .filter(|(_, m)| m.maker == gun.maker && m.ammo == gun.ammo && m.count > 0)
                .filter(|(_, m)| !strict || m.round == want)
                .max_by_key(|(_, m)| m.count)
                .map(|(i, _)| i)
        };
        [true, false].into_iter().find_map(|strict| {
            best(&self.belt, strict).map(|i| (false, i)).or_else(|| best(&self.pack, strict).map(|i| (true, i)))
        })
    }

    fn find_loose(&self, ammo: Ammo, want: Round) -> Option<Round> {
        let has = |r: Round| self.loose.get(&(ammo, r)).is_some_and(|n| *n > 0);
        [want, Round::Standard, Round::HardTip, Round::Hot].into_iter().find(|r| has(*r))
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
struct Reload {
    want: Round,
    /// 0 to 1 through the whole action, or through the current round for a tube.
    at: f64,
    from_pack: bool,
    empty: bool,
    stage: u8,
}

/// One gun, as saved.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Gun {
    pub spec: String,
    pub parts: Vec<String>,
    pub seed: u64,
    /// `None` for one from a shop.
    #[serde(default)]
    pub made: Option<Made>,
    /// What is in it. Tube and break guns use one that never leaves.
    pub mag: Option<Magazine>,
    pub mode: usize,
    pub shots: u64,
    /// 0 cool to 1 locked.
    pub heat: f64,
    /// 0 clean to 1 caked.
    pub dirt: f64,
    /// 1 new to 0 worn out.
    pub condition: f64,
    pub jammed: bool,
    /// Shots fired since it began to sound rough.
    warned: u32,
    #[serde(skip)]
    busy: Busy,
}

/// Things that last less than a few seconds and are not worth saving.
#[derive(Clone, Debug, Default, PartialEq)]
struct Busy {
    cooldown: f64,
    /// A pull that stopped the loading of a tube counts once the action has been worked.
    owed: bool,
    burst: u32,
    charge: f64,
    held: bool,
    too_hot: bool,
    lever: Option<(usize, f64)>,
    clearing: f64,
    reload: Option<Reload>,
    /// Degrees that the last shots have added to the cone.
    bloom: f64,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct GunInput {
    pub trigger: bool,
    pub reload: Option<Round>,
    pub next_mode: bool,
    pub clear: bool,
    /// Nothing is heard from whoever holds it. The trigger counts as let go, but when they are heard again
    /// still holding it, that is not a new pull.
    pub unheard: bool,
}

/// Where the gun is being used.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Around {
    /// In g.
    pub gravity: f64,
    /// Dust or ice in the air, 0 to 1.
    pub dust: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum GunEvent {
    /// Everything a client needs to draw the shot. The spread comes from `seed`.
    Shot { seed: u64, round: Round, kick: f64 },
    /// The action worked by itself or by hand, ready for the next shot.
    Cycled,
    Empty,
    TooHot,
    /// Rail charge, 0 to 1.
    Charging(f64),
    /// The lever moves first; the mode changes when it stops.
    LeverMoving(usize),
    ModeReady(usize),
    /// It sounds rough: clean it soon.
    Rough,
    Jammed,
    Cleared,
    /// `empty`: nothing was left in it, so the bolt has to be worked before it can fire.
    ReloadStarted { from_pack: bool, empty: bool },
    MagazineOut,
    MagazineIn,
    Opened,
    RoundIn,
    Closed,
    /// The bolt, slide, pump or lever that puts the first round in the chamber of a gun that was empty.
    Worked,
    ReloadDone,
    NothingToLoad,
}

pub const LEVER_S: f64 = 0.18;
pub const CLEAR_S: f64 = 0.8;
/// Dirt at which it begins to sound rough, and at which it can first jam.
pub const ROUGH_AT: f64 = 0.6;
pub const JAM_AT: f64 = 0.8;
/// Shots of warning before the first jam is possible.
pub const WARNING_SHOTS: u32 = 12;
/// Searching the backpack takes this much longer.
pub const PACK_RELOAD: f64 = 1.9;
/// Shares of a whole load at which a bolt is worked, and at which a gun that was not empty is ready.
pub const WORKED: f64 = 0.9;
pub const STILL_LOADED: f64 = 0.86;
/// Seconds to work a pump or a lever.
pub const WORK_S: f64 = 0.45;
const COOLS_PER_S: f64 = 0.10;
/// Share of a gun's price that taking all the wear off it costs.
pub const REPAIR_SHARE: f64 = 0.4;

/// Credits to take the wear off a gun that costs `price` new. Nothing for wear too small to see.
pub fn repair_price(condition: f64, price: i64) -> i64 {
    let worn = 1.0 - condition;
    if worn < 0.01 { 0 } else { (worn * price as f64 * REPAIR_SHARE).ceil() as i64 }
}

impl Gun {
    pub fn new(spec: &GunSpec, seed: u64) -> Self {
        let fixed = (spec.feed != Feed::Magazine).then_some(Magazine {
            maker: spec.maker,
            ammo: spec.ammo,
            round: Round::Standard,
            count: 0,
            capacity: spec.capacity,
        });
        Self {
            spec: spec.id.clone(),
            parts: Vec::new(),
            seed,
            made: None,
            mag: fixed,
            // Whoever holds the trigger down expects it to go on firing.
            mode: spec.modes.iter().position(|m| *m == FireMode::Auto).unwrap_or(0),
            shots: 0,
            heat: 0.0,
            dirt: 0.0,
            condition: 1.0,
            jammed: false,
            warned: 0,
            busy: Busy::default(),
        }
    }

    pub fn loaded(&self) -> u32 {
        self.mag.as_ref().map_or(0, |m| m.count)
    }

    pub fn reloading(&self) -> bool {
        self.busy.reload.is_some()
    }

    /// Put away or knocked from the hand: whatever was going on stops where it was.
    pub fn interrupt(&mut self) {
        self.busy = Busy { cooldown: self.busy.cooldown, too_hot: self.busy.too_hot, ..Busy::default() };
    }

    pub fn clean(&mut self) {
        self.dirt = 0.0;
        self.warned = 0;
    }

    /// What it does for itself while nobody is using it.
    pub fn rest(&mut self, spec: &GunSpec, seconds: f64) {
        self.condition = (self.condition + spec.maker.mends_per_s() * seconds).min(1.0);
    }

    /// Mend it. Without a bench each maker has a limit; Harrow's is the highest.
    pub fn repair(&mut self, spec: &GunSpec, bench: bool) {
        let limit = if bench { 1.0 } else { spec.maker.field_repair() };
        self.condition = self.condition.max(limit);
    }

    /// Half angle of the shot cone in degrees. `aimed` is 0 from the hip to 1 on the sights.
    pub fn cone(&self, stats: &Stats, aimed: f64) -> f64 {
        let a = aimed.clamp(0.0, 1.0);
        let base = stats.hip + (stats.spread - stats.hip) * a * a;
        base * (1.0 + 0.5 * self.heat) * (1.0 + 0.5 * (1.0 - self.condition)) + self.busy.bloom * (1.0 - (1.0 - ON_SIGHTS) * a)
    }

    /// Advance by `dt` seconds.
    pub fn step(
        &mut self,
        spec: &GunSpec,
        stats: &Stats,
        input: &GunInput,
        pouch: &mut Pouch,
        around: &Around,
        dt: f64,
    ) -> Vec<GunEvent> {
        let mut out = Vec::new();
        let pressed = input.trigger && !self.busy.held;
        self.busy.held = if input.unheard { self.busy.held } else { input.trigger };

        self.heat = (self.heat - COOLS_PER_S * dt).max(0.0);
        if self.heat < 0.5 {
            self.busy.too_hot = false;
        }
        self.busy.bloom = (self.busy.bloom - spec.kind.feel().calm * dt).max(0.0);
        self.dirt = (self.dirt + around.dust * 0.0004 * stats.dirt * dt).min(1.0);
        if !input.trigger {
            self.condition = (self.condition + spec.maker.mends_per_s() * dt).min(1.0);
        }

        if self.lever(spec, input, dt, &mut out) || self.jam(input, dt, &mut out) {
            return out;
        }
        self.start_reload(spec, stats, input, pouch, &mut out);
        // Pulling the trigger stops loading a tube, so a half full gun can still fight.
        if spec.feed == Feed::Tube && pressed && self.loaded() > 0 {
            if let Some(r) = self.busy.reload.take() {
                self.shut_tube(spec, r.empty, &mut out);
                self.busy.owed = true;
            }
        }
        if self.busy.reload.is_some() {
            self.busy.cooldown = (self.busy.cooldown - dt).max(0.0);
            self.reload(spec, stats, pouch, dt, &mut out);
            return out;
        }
        self.fire(spec, stats, input, pressed, around, dt, &mut out);
        out
    }

    fn lever(&mut self, spec: &GunSpec, input: &GunInput, dt: f64, out: &mut Vec<GunEvent>) -> bool {
        if input.next_mode && self.busy.lever.is_none() && spec.modes.len() > 1 {
            let next = (self.mode + 1) % spec.modes.len();
            self.busy.lever = Some((next, LEVER_S));
            self.busy.burst = 0;
            out.push(GunEvent::LeverMoving(next));
            return true;
        }
        let Some((next, left)) = self.busy.lever else { return false };
        if left > dt {
            self.busy.lever = Some((next, left - dt));
        } else {
            self.busy.lever = None;
            self.mode = next;
            out.push(GunEvent::ModeReady(next));
        }
        true
    }

    fn jam(&mut self, input: &GunInput, dt: f64, out: &mut Vec<GunEvent>) -> bool {
        if !self.jammed {
            return false;
        }
        if input.clear || self.busy.clearing > 0.0 {
            self.busy.clearing += dt;
            if self.busy.clearing + 1e-9 >= CLEAR_S {
                self.busy.clearing = 0.0;
                self.jammed = false;
                // Clearing shakes some of the dirt out, so one jam does not lead straight to another.
                self.dirt = self.dirt.min(JAM_AT - 0.05);
                out.push(GunEvent::Cleared);
            }
        }
        true
    }

    fn start_reload(
        &mut self,
        spec: &GunSpec,
        stats: &Stats,
        input: &GunInput,
        pouch: &Pouch,
        out: &mut Vec<GunEvent>,
    ) {
        let Some(want) = input.reload else { return };
        if self.busy.reload.is_some() {
            return;
        }
        let from_pack = if spec.feed == Feed::Magazine {
            pouch.find(spec, want).map(|(pack, _)| pack)
        } else {
            let round = pouch.find_loose(spec.ammo, want);
            let full = self.mag.as_ref().is_some_and(|m| m.count >= stats.capacity && Some(m.round) == round);
            round.filter(|_| !full).map(|_| false)
        };
        match from_pack {
            Some(from_pack) => {
                let empty = self.loaded() == 0;
                self.busy.reload = Some(Reload { want, at: 0.0, from_pack, empty, stage: 0 });
                self.busy.burst = 0;
                self.busy.charge = 0.0;
                out.push(GunEvent::ReloadStarted { from_pack, empty });
            }
            None => out.push(GunEvent::NothingToLoad),
        }
    }

    fn reload(&mut self, spec: &GunSpec, stats: &Stats, pouch: &mut Pouch, dt: f64, out: &mut Vec<GunEvent>) {
        let Some(mut r) = self.busy.reload.take() else { return };
        let slow = (1.0 + 0.25 * self.dirt) * if r.from_pack { PACK_RELOAD } else { 1.0 };
        r.at += dt / (stats.reload * slow);
        match spec.feed {
            Feed::Magazine => {
                if r.stage == 0 && r.at >= 0.3 {
                    r.stage = 1;
                    if let Some(old) = self.mag.take() {
                        // The old one goes back where there is room to find it again.
                        pouch.belt.push(old);
                        out.push(GunEvent::MagazineOut);
                    }
                }
                if r.stage == 1 && r.at >= 0.7 {
                    r.stage = 2;
                    if let Some((in_pack, i)) = pouch.find(spec, r.want) {
                        self.mag = Some(if in_pack { pouch.pack.remove(i) } else { pouch.belt.remove(i) });
                        out.push(GunEvent::MagazineIn);
                    }
                }
                if r.stage == 2 && r.empty && r.at >= WORKED {
                    r.stage = 3;
                    out.push(GunEvent::Worked);
                }
                // With a round still in the chamber there is no bolt to work.
                if r.at >= if r.empty { 1.0 } else { STILL_LOADED } {
                    out.push(GunEvent::ReloadDone);
                    return;
                }
            }
            Feed::Tube => {
                if r.at >= 1.0 {
                    r.at -= 1.0;
                    let moved = self.load_loose(spec, stats, pouch, r.want, 1);
                    if moved > 0 {
                        out.push(GunEvent::RoundIn);
                    }
                    if moved == 0 || self.loaded() >= stats.capacity {
                        self.shut_tube(spec, r.empty, out);
                        return;
                    }
                }
            }
            Feed::Break => {
                if r.stage == 0 && r.at >= 0.25 {
                    r.stage = 1;
                    out.push(GunEvent::Opened);
                }
                if r.stage == 1 && r.at >= 0.75 {
                    r.stage = 2;
                    if self.load_loose(spec, stats, pouch, r.want, stats.capacity) > 0 {
                        out.push(GunEvent::RoundIn);
                    }
                }
                if r.at >= 1.0 {
                    out.push(GunEvent::Closed);
                    out.push(GunEvent::ReloadDone);
                    return;
                }
            }
        }
        self.busy.reload = Some(r);
    }

    /// The last round is in a tube. One that was empty has its action worked before it can fire.
    fn shut_tube(&mut self, spec: &GunSpec, empty: bool, out: &mut Vec<GunEvent>) {
        if empty && spec.kind != Kind::Pistol {
            self.busy.cooldown = self.busy.cooldown.max(WORK_S);
            out.push(GunEvent::Worked);
        }
        out.push(GunEvent::ReloadDone);
    }

    /// Move up to `most` loose rounds into a gun that has no loose magazine.
    fn load_loose(&mut self, spec: &GunSpec, stats: &Stats, pouch: &mut Pouch, want: Round, most: u32) -> u32 {
        let (Some(round), Some(mag)) = (pouch.find_loose(spec.ammo, want), self.mag.as_mut()) else { return 0 };
        if mag.count > 0 && mag.round != round {
            // One type at a time: the others come out first.
            *pouch.loose.entry((mag.ammo, mag.round)).or_default() += mag.count;
            mag.count = 0;
        }
        mag.capacity = stats.capacity;
        let have = pouch.loose.entry((spec.ammo, round)).or_default();
        let moved = most.min(*have).min(mag.capacity.saturating_sub(mag.count));
        *have -= moved;
        mag.count += moved;
        mag.round = round;
        moved
    }

    #[allow(clippy::too_many_arguments)]
    fn fire(
        &mut self,
        spec: &GunSpec,
        stats: &Stats,
        input: &GunInput,
        pressed: bool,
        around: &Around,
        dt: f64,
        out: &mut Vec<GunEvent>,
    ) {
        let was_waiting = self.busy.cooldown > 0.0;
        self.busy.cooldown -= dt;
        self.busy.owed &= input.trigger;
        let pressed = pressed || self.busy.owed;
        self.busy.owed &= self.busy.cooldown > 1e-9;
        if was_waiting && self.busy.cooldown <= 0.0 {
            out.push(GunEvent::Cycled);
        }
        let mode = spec.modes[self.mode.min(spec.modes.len() - 1)];
        let mut wants = match mode {
            FireMode::Single | FireMode::Pump | FireMode::Lever | FireMode::Bolt => pressed,
            FireMode::Auto | FireMode::Hold => input.trigger,
            FireMode::Burst(n) => {
                if pressed && self.busy.burst == 0 && self.busy.cooldown <= 0.0 {
                    self.busy.burst = n;
                }
                self.busy.burst > 0
            }
            FireMode::Charge(seconds) => {
                if !input.trigger || self.busy.cooldown > 0.0 || self.loaded() == 0 || self.busy.too_hot {
                    self.busy.charge = 0.0;
                    pressed && self.busy.cooldown <= 0.0
                } else {
                    self.busy.charge += dt / seconds;
                    out.push(GunEvent::Charging(self.busy.charge.min(1.0)));
                    self.busy.charge >= 1.0
                }
            }
        };
        let gap = 60.0 / spec.rpm * (1.0 + 0.25 * self.dirt);
        // A fast gun can fire more than once in one tick.
        while wants && self.busy.cooldown <= 1e-9 {
            if self.busy.too_hot {
                if pressed {
                    out.push(GunEvent::TooHot);
                }
                self.busy.burst = 0;
                break;
            }
            let Some(mag) = self.mag.as_mut().filter(|m| m.count > 0) else {
                if pressed {
                    out.push(GunEvent::Empty);
                }
                self.busy.burst = 0;
                break;
            };
            mag.count -= 1;
            let round = mag.round;
            self.shots += 1;
            let seed = crate::chance::mix(self.seed ^ self.shots.rotate_left(32));
            out.push(GunEvent::Shot { seed, round, kick: kick_now(spec, stats, around.gravity) });
            // Time owed carries over only while fire goes on, so a rested gun never fires a double.
            self.busy.cooldown = gap + if was_waiting { self.busy.cooldown } else { 0.0 };
            self.busy.charge = 0.0;
            self.after_shot(spec, stats, round, around, seed, out);
            wants = match mode {
                FireMode::Auto | FireMode::Hold => !self.jammed,
                FireMode::Burst(_) => {
                    // A jam has already ended the burst.
                    self.busy.burst = self.busy.burst.saturating_sub(1);
                    self.busy.burst > 0 && !self.jammed
                }
                _ => false,
            };
        }
        self.busy.cooldown = self.busy.cooldown.max(-dt);
    }

    fn after_shot(&mut self, spec: &GunSpec, stats: &Stats, round: Round, around: &Around, seed: u64, out: &mut Vec<GunEvent>) {
        let hot = if round == Round::Hot { 1.5 } else { 1.0 };
        let feel = spec.kind.feel();
        self.busy.bloom = (self.busy.bloom + feel.bloom).min(feel.most);
        self.heat = (self.heat + stats.heat * hot).min(1.0);
        if self.heat >= 1.0 {
            self.busy.too_hot = true;
            out.push(GunEvent::TooHot);
        }
        self.condition = (self.condition - 0.00003 * hot).max(0.0);
        self.dirt = (self.dirt + (0.0003 + 0.004 * around.dust) * stats.dirt * hot).min(1.0);
        if self.dirt < ROUGH_AT {
            return;
        }
        if self.warned.is_multiple_of(4) {
            out.push(GunEvent::Rough);
        }
        self.warned += 1;
        let risk = (self.dirt - JAM_AT) * 0.25;
        if !spec.maker.never_jams() && self.warned > WARNING_SHOTS && unit(seed, 99) < risk {
            self.jammed = true;
            self.busy.burst = 0;
            out.push(GunEvent::Jammed);
        }
    }
}

/// Where each pellet of a shot goes: angles in degrees right and up of the barrel line.
pub fn pellets(seed: u64, count: u32, cone: f64) -> Vec<(f64, f64)> {
    (0..count as u64)
        .map(|i| {
            let r = cone * unit(seed, i * 2).sqrt();
            let a = std::f64::consts::TAU * unit(seed, i * 2 + 1);
            (r * a.cos(), r * a.sin())
        })
        .collect()
}
