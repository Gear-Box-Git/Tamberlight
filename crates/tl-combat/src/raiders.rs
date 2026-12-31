//! Ships run by the computer. They fly the same flight model with the same controls, sit in the same
//! seats and mend by the same rules as players. Never aboard a player's ship.

use crate::{after_flight, before_flight, man, shots::{reach, time_to_meet, wander, Pull}, space::{apart, held}, Combat, Happened, Hull, Side};
use glam::{DQuat, DVec3};
use serde::Deserialize;
use std::collections::{BTreeMap, HashMap};
use tl_core::{
    ship::{Assists, FlightMode, PilotInput},
    EntityId, FrameId, Pose, Tick, Velocity, TICK_DT, TICK_HZ,
};
use tl_flight::{ShipSpec, ShipState};
use tl_sim::AllDoors;
use tl_systems::{bots::Crew, guns, Preset, Role, Status, Systems, SystemsSpec};
use tl_world::World;

const SECOND: u64 = TICK_HZ as u64;
/// Seconds out of action that count as beaten.
const BEATEN: f64 = 12.0;
/// A wreck nobody is near is cleared away after this long, seconds.
const WRECK: f64 = 600.0;
/// A lair's raiders start at least this far from every player, metres.
const ROOM: f64 = 5_000.0;
/// Raiders further than this from every player go home, metres.
const LOST: f64 = 40_000.0;
/// Hull left at which they run.
const COWED: f64 = 0.3;

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct RaiderData {
    kinds: HashMap<String, Kind>,
    gangs: Vec<Gang>,
    pub lairs: Vec<Lair>,
    ambush: Ambush,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Kind {
    model: String,
    names: Vec<String>,
    crew: usize,
    hand: f64,
    bounty: i64,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Gang {
    from: usize,
    kinds: Vec<String>,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Lair {
    pub name: String,
    pub body: u16,
    pub at: DVec3,
    /// How near a player has to come.
    pub wakes: f64,
    /// Seconds before it fills up again.
    pub again: f64,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Ambush {
    /// Seconds loitering before anybody takes an interest.
    after: f64,
    /// Seconds between, about.
    every: f64,
    /// Metres away they turn up.
    from: f64,
}

impl RaiderData {
    pub fn from_ron(text: &str) -> Result<Self, String> {
        let d: Self = ron::from_str(text).map_err(|e| e.to_string())?;
        for (name, k) in &d.kinds {
            let spec = SystemsSpec::named(&k.model).ok_or(format!("{name}: no ship called {}", k.model))?;
            if k.crew == 0 || k.crew > spec.seats.len() || k.names.is_empty() {
                return Err(format!("{name}: {} seats and {} names", spec.seats.len(), k.names.len()));
            }
        }
        if !d.gangs.iter().any(|g| g.from <= 1) || d.gangs.iter().any(|g| g.kinds.iter().any(|k| !d.kinds.contains_key(k))) {
            return Err("every gang needs known kinds, and one must suit a lone player".into());
        }
        Ok(d)
    }
    pub fn builtin() -> Self {
        Self::from_ron(include_str!("../../../data/combat/raiders.ron")).expect("raiders.ron")
    }
}

/// One raider: the ship and the people in it.
pub struct Npc {
    pub state: ShipState,
    pub crew: Crew,
    flight: ShipSpec,
    hand: f64,
    bounty: i64,
    /// Aim error of the moment.
    drift: DVec3,
    weave: f64,
    /// Seconds out of action.
    out_for: f64,
    beaten: bool,
    /// Had enough, or done what they came for.
    leaving: bool,
    /// Seconds with nobody to fight.
    idle: f64,
    grudge: Option<EntityId>,
}

impl Npc {
    pub fn provoked_by(&mut self, by: EntityId) {
        self.grudge = Some(by);
    }
}

pub struct Raiders {
    data: RaiderData,
    /// Tick at which each lair fills up again.
    asleep: Vec<Tick>,
    /// Seconds each ship has been loitering.
    loitering: BTreeMap<EntityId, f64>,
}

impl Raiders {
    pub fn new(data: RaiderData) -> Self {
        Self { asleep: vec![Tick(0); data.lairs.len()], data, loitering: BTreeMap::new() }
    }
}

/// Notices a raider being out of the fight, once.
pub fn judge(id: EntityId, h: &mut Hull, happened: &mut Vec<Happened>) {
    let status = h.status();
    let npc = h.npc.as_mut().expect("only raiders are judged");
    if status == Status::Working && npc.crew.alive() {
        npc.out_for = 0.0;
        return;
    }
    npc.out_for += TICK_DT;
    if npc.beaten || (npc.out_for < BEATEN && status != Status::Destroyed) {
        return;
    }
    npc.beaten = true;
    let mut by: Vec<_> = h.hurt_by.iter().map(|(i, d)| (*i, *d)).collect();
    by.sort_by(|a, b| b.1.total_cmp(&a.1));
    happened.push(Happened::Beaten { ship: id, model: h.model.clone(), bounty: npc.bounty, by: by.into_iter().map(|b| b.0).collect() });
}

impl Combat {
    pub(crate) fn run_raiders(&mut self, world: &World, doors: &AllDoors, next_id: &mut impl FnMut() -> EntityId) {
        let ids: Vec<_> = self.ships.iter().filter(|(_, h)| h.npc.is_some()).map(|(id, _)| *id).collect();
        if self.tick.0.is_multiple_of(SECOND) {
            for id in &ids {
                self.reconsider(world, *id);
            }
            self.wake_lairs(world, next_id);
            self.plan_ambush(world, next_id);
        }
        for id in ids {
            self.fly_raider(world, doors, id);
        }
    }

    /// Players' ships that are worth a raider's while.
    fn prey(&self) -> impl Iterator<Item = (&EntityId, &Hull)> {
        self.ships.iter().filter(|(_, h)| h.npc.is_none() && !h.track.held && !h.track.burning && !h.docked && h.status() == Status::Working)
    }

    fn reconsider(&mut self, world: &World, id: EntityId) {
        let Some(h) = self.ships.get(&id) else { return };
        let Some(me) = h.track.now().copied() else { return };
        let far = |o: &Hull| o.track.now().map_or(f64::INFINITY, |p| apart(world, &me.pose, &p.pose, self.tick));
        let nearest = self.ships.values().filter(|o| o.npc.is_none()).map(far).fold(f64::INFINITY, f64::min);
        let npc = h.npc.as_ref().expect("a raider");
        let score = |(i, o): &(&EntityId, &Hull)| {
            let liked = if h.target == Some(**i) { 0.6 } else { 1.0 };
            let owed = if npc.grudge == Some(**i) { 0.5 } else { 1.0 };
            far(o) * liked * owed
        };
        let best = self.prey().filter(|(_, o)| far(o) < h.spec.scan_range.max(12_000.0)).min_by(|a, b| score(a).total_cmp(&score(b))).map(|(i, _)| *i);
        let hurt = h.sys.hull < h.spec.hull * COWED;
        let port = held(world, &me.pose, self.tick);
        let h = self.ships.get_mut(&id).expect("just read");
        if h.target != best {
            (h.target, h.lock, h.tube_lock) = (best, 0.0, 0.0);
        }
        let npc = h.npc.as_mut().expect("a raider");
        npc.idle = if best.is_some() { 0.0 } else { npc.idle + 1.0 };
        // Once they have stopped you there is nothing more to gain from killing you.
        npc.leaving |= hurt || port || npc.idle > 20.0;
        let done = if npc.beaten { npc.out_for > WRECK && nearest > 3_000.0 } else { npc.leaving && nearest > 15_000.0 };
        if done || nearest > LOST {
            self.ships.remove(&id);
        }
    }

    fn fly_raider(&mut self, world: &World, doors: &AllDoors, id: EntityId) {
        let Some(h) = self.ships.get(&id) else { return };
        let seen = |t: EntityId| {
            let o = self.ships.get(&t)?;
            Some((o.track.now()?.seen_from(world, h.npc.as_ref()?.state.pose.frame, self.tick)?, o.spec.half.z))
        };
        let goal = h.target.and_then(seen);
        let h = self.ships.get_mut(&id).expect("just read");
        let range = reach(h);
        let flown = h.sys.manned(&h.spec, Role::Pilot);
        let npc = h.npc.as_mut().expect("a raider");
        let s = &mut npc.state;
        let assists = Assists { hold_velocity: false, landing: false, limit_g: true, ..Assists::default() };
        let idle = PilotInput { panels_open: true, assists, ..PilotInput::default() };
        npc.weave += TICK_DT;
        let input = match goal {
            _ if !flown => idle,
            Some((them, length)) => {
                let gap = them.pose.pos - s.pose.pos;
                let ahead = gap.normalize_or(DVec3::NEG_Z);
                let drift = them.vel.linear - s.vel.linear;
                let phase = (npc.weave / 3.5).floor();
                let around = DQuat::from_axis_angle(ahead, phase * 2.4) * ahead.any_orthonormal_vector();
                let near = (range * 0.2).clamp(140.0, 320.0) + length + h.spec.half.z;
                let closing = ((gap.length() - near) / 300.0).clamp(-1.0, 1.0);
                let want = if npc.leaving { -ahead } else { (ahead * closing + around * (1.0 - 0.7 * closing.abs())).normalize_or(ahead) };
                let nose = if npc.leaving { -ahead } else { gap + drift * time_to_meet(gap, drift, 1300.0) };
                // Coming in from far off they hurry.
                let hurry = if npc.leaving { 4.0 } else { 1.0 + (gap.length() / 3_000.0).min(3.0) };
                PilotInput { panels_open: true, ..steer(s, &npc.flight, nose, want, them.vel.linear, hurry, assists) }
            }
            // Nobody about: away along the nose.
            None if npc.leaving => PilotInput { throttle: 0.6, ..idle },
            None => idle,
        };
        before_flight(&h.sys, &h.spec, s);
        // Raiders refuel where nobody looks.
        s.fuel = s.fuel.max(npc.flight.fuel_capacity * 0.3);
        tl_sim::step_ship(s, &input, &npc.flight, world, doors, self.tick);
        after_flight(&mut h.sys, &h.spec, s);
        let port = held(world, &s.pose, self.tick);
        h.track.push(self.tick, s, port);
    }

    /// What each of a raider's gunners does this tick.
    pub(crate) fn raider_pulls(&self, world: &World, id: EntityId) -> Vec<Pull> {
        let h = &self.ships[&id];
        let npc = h.npc.as_ref().expect("a raider");
        let (Some(me), false) = (h.track.now(), npc.leaving && h.quiet > 5.0) else { return Vec::new() };
        let them = h.target.and_then(|t| self.ships.get(&t)).and_then(|o| Some((o.track.now()?.seen_from(world, me.pose.frame, self.tick)?, o.status())));
        let Some((them, Status::Working)) = them else { return Vec::new() };
        let gap = them.pose.pos - me.pose.pos;
        let drift = them.vel.linear - me.vel.linear;
        let inv = me.pose.rot.inverse();
        let mut out = Vec::new();
        for (i, point) in h.spec.hardpoints.iter().enumerate() {
            let Some(gun) = guns::stats(point) else { continue };
            let Some(who) = npc.crew.ids().find(|w| guns::may_use(&h.sys, &h.spec, *w, i).is_ok()) else { continue };
            let lead = inv * (gap + drift * time_to_meet(gap, drift, gun.speed)) - point.at;
            let aim = lead.normalize_or(point.facing);
            let aim = aim + npc.drift * guns::wander(&h.sys, &h.spec);
            // Bursts, with a breath between, so that there is a moment to answer in.
            let burst = (npc.weave + i as f64 * 0.7) % 2.6 < 1.5;
            let on = h.sys.guns[i].aim.angle_between(aim) < 0.03;
            out.push(Pull { hardpoint: i, who: Some(who), aim, fire: burst && on && gap.length() < gun.range * 0.9, lag: 0 });
        }
        out
    }

    pub(crate) fn shake_hands(&mut self) {
        for h in self.ships.values_mut() {
            if let Some(npc) = &mut h.npc {
                wander(&mut self.dice, &mut npc.drift, npc.hand * 3.0);
            }
        }
    }

    fn crowd(&self, world: &World, at: &Pose, within: f64) -> usize {
        let near = |h: &&Hull| h.npc.is_none() && h.track.now().is_some_and(|p| apart(world, at, &p.pose, self.tick) < within);
        self.ships.values().filter(near).map(|h| h.sys.people.len()).sum()
    }

    fn wake_lairs(&mut self, world: &World, next_id: &mut impl FnMut() -> EntityId) {
        for i in 0..self.raiders.data.lairs.len() {
            let lair = self.raiders.data.lairs[i].clone();
            if self.raiders.asleep[i] > self.tick {
                continue;
            }
            let at = Pose { frame: FrameId::Body(lair.body), pos: lair.at, rot: DQuat::IDENTITY };
            let near = |h: &Hull| h.track.now().is_some_and(|p| apart(world, &at, &p.pose, self.tick) < lair.wakes);
            if !self.prey().any(|(_, h)| near(h)) {
                continue;
            }
            // The last lot are still about.
            if self.ships.values().any(|h| h.npc.is_some() && near(h)) {
                continue;
            }
            let crowd = self.crowd(world, &at, lair.wakes);
            // They come from a way off, never out of nowhere beside somebody who is already here.
            let clear = |at: &Pose, s: &Self| s.prey().all(|(_, h)| h.track.now().is_none_or(|p| apart(world, at, &p.pose, s.tick) > ROOM));
            let mut from = at;
            for far in 1..=16 {
                if clear(&from, self) {
                    break;
                }
                from.pos = lair.at + self.dice.way() * ROOM * (1.0 + 0.2 * far as f64);
            }
            if !clear(&from, self) {
                continue;
            }
            self.raiders.asleep[i] = Tick(self.tick.0 + (lair.again * SECOND as f64) as u64);
            self.gang(world, &from, Velocity::default(), crowd, next_id);
        }
    }

    fn plan_ambush(&mut self, world: &World, next_id: &mut impl FnMut() -> EntityId) {
        let Ambush { after, every, from } = self.raiders.data.ambush.clone();
        let out_there: Vec<_> = self.prey().filter(|(_, h)| !h.sys.people.is_empty()).filter_map(|(id, h)| Some((*id, *h.track.now()?))).collect();
        self.raiders.loitering.retain(|id, _| out_there.iter().any(|(o, _)| o == id));
        for (id, p) in out_there {
            // Only in open space, and one gang at a time.
            let sys = world.change_frame(&p.pose, &p.vel, FrameId::System, self.tick).map(|(s, _)| s.pos);
            let open = p.pose.frame == FrameId::System && sys.is_some_and(|s| world.nearest_body(s, self.tick).is_none());
            let busy = self.ships.values().any(|h| h.npc.is_some() && h.track.now().is_some_and(|n| apart(world, &p.pose, &n.pose, self.tick) < LOST));
            let waited = self.raiders.loitering.entry(id).or_default();
            if !open || busy {
                *waited = 0.0;
                continue;
            }
            *waited += 1.0;
            if *waited < after || !self.dice.chance(1.0 / every) {
                continue;
            }
            *waited = 0.0;
            let at = Pose { pos: p.pose.pos + self.dice.way() * from, ..p.pose };
            let crowd = self.crowd(world, &p.pose, 5_000.0);
            self.gang(world, &at, p.vel, crowd, next_id);
        }
    }

    fn gang(&mut self, world: &World, at: &Pose, vel: Velocity, crowd: usize, next_id: &mut impl FnMut() -> EntityId) {
        let crowd = crowd.max(1);
        let gangs = &self.raiders.data.gangs;
        // The hardest that suits them, or the one below.
        let top = gangs.iter().map(|g| g.from).filter(|f| *f <= crowd).max().unwrap_or(1);
        let fit: Vec<_> = gangs.iter().filter(|g| g.from <= crowd && g.from + 1 >= top).cloned().collect();
        let pick = fit[(self.dice.next() % fit.len() as u64) as usize].clone();
        for (n, kind) in pick.kinds.iter().enumerate() {
            let pose = Pose { pos: at.pos + DVec3::X * 180.0 * n as f64, ..*at };
            self.raider(world, kind, &pose, vel, next_id);
        }
    }

    /// Puts one raider in the world. `kind` is a name in `data/combat/raiders.ron`.
    pub fn raider(&mut self, world: &World, kind: &str, at: &Pose, vel: Velocity, next_id: &mut impl FnMut() -> EntityId) -> Option<EntityId> {
        let k = self.raiders.data.kinds.get(kind)?.clone();
        let (spec, flight) = (SystemsSpec::named(&k.model)?, self.flight.get(&k.model)?.clone());
        let mut state = ShipState::new(*at, &flight);
        state.vel.linear = vel.linear;
        state.visible.mode = FlightMode::Work;
        (state.visible.gear, state.visible.panels) = (0.0, 1.0);
        let mut sys = Systems::new(&spec, self.dice.next());
        sys.use_preset(&spec, Preset::Fight);
        let crew = man(&mut sys, &spec, next_id, k.crew);
        let id = next_id();
        let name = &k.names[(self.dice.next() % k.names.len() as u64) as usize];
        let mut h = Hull::new(name, &k.model, spec, sys);
        h.track.push(self.tick, &state, held(world, at, self.tick));
        h.npc = Some(Box::new(Npc {
            state,
            crew,
            flight,
            hand: k.hand,
            bounty: k.bounty,
            drift: DVec3::ZERO,
            weave: self.dice.unit() * 100.0,
            out_for: 0.0,
            beaten: false,
            leaving: false,
            idle: 0.0,
            grudge: None,
        }));
        debug_assert_eq!(h.side(), Side::Raider);
        self.ships.insert(id, h);
        Some(id)
    }
}

/// Keeps the nose where it is wanted and moves with main engines and thrusters, using only the
/// controls a player has. `want` is a direction to go, `with` the velocity to go relative to.
fn steer(s: &ShipState, spec: &ShipSpec, nose: DVec3, want: DVec3, with: DVec3, hurry: f64, assists: Assists) -> PilotInput {
    let (inv, mass) = (s.pose.rot.inverse(), s.mass(spec));
    let side = spec.thrusters.push / mass;
    // What six seconds of thrusters can build up, so that every ship can change its mind.
    let fast = (side.x * 6.0).clamp(15.0, 190.0) * hurry;
    let push = inv * (want * fast + with - s.vel.linear) * 2.0;
    let main = spec.main.thrust / mass;
    let ahead = -push.z - side.z;

    let nose = (inv * nose).normalize_or(DVec3::NEG_Z);
    let (axis, angle) = DQuat::from_rotation_arc(DVec3::NEG_Z, nose).to_axis_angle();
    let off = axis * angle;
    // As fast as the ship can still stop in time.
    let brake = spec.thrusters.torque / (spec.gyration * spec.gyration * mass);
    let rate = off.signum() * (off.abs() * brake * 1.4).map(f64::sqrt).min(off.abs() * 4.0);
    PilotInput {
        translate: (push / side).clamp(DVec3::NEG_ONE, DVec3::ONE),
        rotate: (rate / spec.limits.turn_rate).clamp(DVec3::NEG_ONE, DVec3::ONE),
        throttle: (ahead / main).clamp(0.0, 1.0),
        boost: ahead > main * 1.5,
        assists,
        ..Default::default()
    }
}
