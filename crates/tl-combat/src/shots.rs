//! Guns, rounds and missiles. Every round is its own small thing on the server, but only the burst
//! crosses the network.

use crate::{crew::missiles_model, space::{apart, ground_between, Place, Track}, Combat, Dice, Happened, Hull, Side, Struck, Tell, To};
use glam::{DQuat, DVec3};
use std::collections::BTreeMap;
use tl_core::{EntityId, FrameId, Pose, Tick, Velocity, TICK_DT};
use tl_systems::{
    guns::{self, may_use, swing, try_fire},
    missiles::{self, InFlight},
    spec::Mount,
    Damage, Event, Hit, HitResult, Role, Status,
};
use tl_world::World;

/// Guns cross this far out when nothing is marked, metres.
const CROSS: f64 = 800.0;
/// How far a player's gun leans by itself from where they aim toward where the marked ship will be,
/// radians. A steady hand needs none of it. Without it a beginner never hits anything.
const HELP: f64 = 0.02;
/// How much more of it a ship gets for each point its record is below even.
const MORE: f64 = 0.75;
/// The share of a ship's firepower that is most of it.
const MOST: f64 = 0.7;
/// Trigger bits.
const GUNS: u8 = 1;
const STUNNERS: u8 = 2;
/// Seconds before the next missile can start to lock.
const READY: f64 = 2.0;
/// How far off the nose a target can be and still be locked, radians.
const CONE: f64 = 0.35;
/// How near a round must pass to spoil a missile, metres.
const MISSILE: f64 = 3.0;

#[derive(Clone, Debug)]
pub struct Round {
    by: EntityId,
    side: Side,
    /// The shooter's frame when it was fired.
    frame: FrameId,
    from: DVec3,
    pos: DVec3,
    vel: DVec3,
    /// Seconds.
    left: f64,
    /// How many ticks behind the shooter saw its targets. It meets them where they were then.
    lag: u8,
    damage: f64,
    kind: Damage,
    weak_spots: bool,
}

#[derive(Clone, Debug)]
pub struct Flying {
    pub frame: FrameId,
    pub fly: InFlight,
    /// Seconds until it arrives, about.
    pub eta: f64,
    side: Side,
}

impl Flying {
    pub fn place(&self) -> Place {
        let rot = DQuat::from_rotation_arc(DVec3::NEG_Z, self.fly.vel.normalize_or(DVec3::NEG_Z));
        Place { pose: Pose { frame: self.frame, pos: self.fly.pos, rot }, vel: Velocity { linear: self.fly.vel, angular: DVec3::ZERO } }
    }
    pub fn distance(&self, world: &World, to: &Track, tick: Tick) -> Option<f64> {
        Some(apart(world, &self.place().pose, &to.now()?.pose, tick))
    }
}

/// Every ship that can be hit, as a shooter saw them, in order along one axis. In a big fight a
/// round then meets a few of them instead of all.
pub struct Near {
    ships: Vec<(EntityId, Place)>,
    /// The most any of them can add to a round's reach.
    reach: f64,
}

impl Near {
    fn new(ships: &BTreeMap<EntityId, Hull>, world: &World, frame: FrameId, lag: u8, tick: Tick) -> Self {
        let mut reach = 0.0f64;
        let mut all: Vec<_> = ships
            .iter()
            .filter(|(_, h)| !h.track.held)
            .filter_map(|(id, h)| {
                let at = h.track.back(lag)?.seen_from(world, frame, tick)?;
                reach = reach.max(h.spec.half.length() + at.vel.linear.length() * TICK_DT + 1.0);
                Some((*id, at))
            })
            .collect();
        all.sort_by(|a, b| a.1.pose.pos.x.total_cmp(&b.1.pose.pos.x));
        Self { ships: all, reach }
    }
    fn beside(&self, at: DVec3, step: f64) -> impl Iterator<Item = &(EntityId, Place)> {
        let far = self.reach + step;
        let first = self.ships.partition_point(|s| s.1.pose.pos.x < at.x - far);
        self.ships[first..].iter().take_while(move |s| s.1.pose.pos.x <= at.x + far)
    }
}

/// Where a line in the ship's own axes first meets its hull, 0..=1 along it.
fn meets(from: DVec3, to: DVec3, half: DVec3) -> Option<f64> {
    // Hulls fill about this much of an egg as long, high and wide as they are.
    let size = half * 0.95 + DVec3::splat(0.3);
    let (a, d) = (from / size, (to - from) / size);
    let (qa, qb, qc) = (d.length_squared(), a.dot(d), a.length_squared() - 1.0);
    if qc <= 0.0 {
        return Some(0.0);
    }
    let disc = qb * qb - qa * qc;
    if qa <= 0.0 || disc < 0.0 {
        return None;
    }
    let t = (-qb - disc.sqrt()) / qa;
    (0.0..=1.0).contains(&t).then_some(t)
}

/// Seconds for a round to meet something `gap` away and drifting at `drift`. `speed` 0 is at once.
pub fn time_to_meet(gap: DVec3, drift: DVec3, speed: f64) -> f64 {
    if speed <= 0.0 {
        return 0.0;
    }
    let a = drift.length_squared() - speed * speed;
    let b = gap.dot(drift);
    let disc = b * b - a * gap.length_squared();
    if a >= -1.0e-6 || disc < 0.0 {
        return gap.length() / speed;
    }
    (-b - disc.sqrt()) / a
}

/// One gun's order this tick: aim there in ship axes, and whether to pull the trigger.
pub struct Pull {
    pub hardpoint: usize,
    /// `None` for point defence.
    pub who: Option<EntityId>,
    pub aim: DVec3,
    pub fire: bool,
    pub lag: u8,
}

impl Combat {
    pub(crate) fn shoot(&mut self, world: &World) {
        let ids: Vec<_> = self.ships.keys().copied().collect();
        for id in ids {
            let pulls = self.pulls(world, id);
            for p in pulls {
                self.pull(world, id, &p);
            }
            self.guard(id);
            self.ships.get_mut(&id).expect("listed").hands.clear();
        }
    }

    fn pulls(&self, world: &World, id: EntityId) -> Vec<Pull> {
        let h = &self.ships[&id];
        if h.npc.is_some() {
            return self.raider_pulls(world, id);
        }
        // Guns on either side of the ship meet at the target, or some way out.
        let mark = h.target.and_then(|t| Some(apart(world, &h.track.now()?.pose, &self.ships.get(&t)?.track.now()?.pose, self.tick)));
        let cross = mark.filter(|far| (50.0..6_000.0).contains(far)).unwrap_or(CROSS);
        // More of it against raiders for a ship that is new to this. Never against other players.
        let raider = h.target.and_then(|t| self.ships.get(&t)).is_some_and(Hull::raider);
        let help = if raider { HELP * (1.0 + MORE * self.need(id)) } else { HELP };
        let mut out = Vec::new();
        for (i, point) in h.spec.hardpoints.iter().enumerate() {
            let user = h.hands.iter().find(|(who, _)| may_use(&h.sys, &h.spec, **who, i).is_ok());
            let (Some((who, hands)), Some(gun)) = (user, guns::stats(point)) else { continue };
            let way = hands.aim.try_normalize().unwrap_or(DVec3::NEG_Z);
            let bit = if gun.kind == Damage::Stunner { STUNNERS } else { GUNS };
            // A gunner looks from the turret, which on a big ship is a long way from the middle.
            let eye = guns::eye(&h.sys, &h.spec, *who);
            let aim = eye + way * cross - point.at;
            let lead = self.lead(world, h, hands.seen, gun.speed).filter(|l| l.length() < gun.range).map(|l| l - point.at);
            let aim = lead.filter(|l| l.angle_between(aim) < help * 2.0).map_or(aim, |l| guns::toward(aim, l, help));
            out.push(Pull { hardpoint: i, who: Some(*who), aim, fire: hands.trigger & bit != 0, lag: hands.seen });
        }
        out
    }

    /// Where to aim to hit the marked ship, in the ship's axes, as somebody `lag` ticks behind sees it.
    fn lead(&self, world: &World, h: &Hull, lag: u8, speed: f64) -> Option<DVec3> {
        let me = h.track.now()?;
        let them = self.ships.get(&h.target?)?.track.back(lag)?.seen_from(world, me.pose.frame, self.tick)?;
        let (gap, drift) = (them.pose.pos - me.pose.pos, them.vel.linear - me.vel.linear);
        Some(me.pose.rot.inverse() * (gap + drift * time_to_meet(gap, drift, speed)))
    }

    fn pull(&mut self, world: &World, id: EntityId, p: &Pull) {
        let h = self.ships.get_mut(&id).expect("listed");
        swing(&mut h.sys, &h.spec, p.hardpoint, p.aim, TICK_DT);
        if !p.fire || h.track.held || h.track.burning {
            return;
        }
        let Ok(shot) = try_fire(&mut h.sys, &h.spec, id, p.who, p.hardpoint, self.tick) else { return };
        let point = &h.spec.hardpoints[p.hardpoint];
        let gun = guns::stats(point).expect("it fired");
        (h.quiet, h.fired) = (0.0, 0.0);
        // A pilot's own ship is drawn as it is now. Everybody else sees even their own ship late.
        let pilot = p.who.is_some_and(|w| h.sys.person(w).and_then(|m| m.working_seat()).is_some_and(|s| h.spec.seats[s].role == Role::Pilot));
        let own = if pilot { 0 } else { p.lag };
        let Some(ship) = h.track.back(own).copied() else { return };
        let weak_spots = h.sys.manned(&h.spec, Role::Scanner);
        let muzzle = ship.pose.pos + ship.pose.rot * point.at;
        let side = h.side();
        for i in 0..shot.rounds {
            let way = ship.pose.rot * shot.direction(i, gun.spread);
            let mut r = Round {
                by: id,
                side,
                frame: ship.pose.frame,
                from: muzzle,
                pos: muzzle,
                vel: ship.vel.linear + way * gun.speed,
                left: if gun.speed > 0.0 { gun.range / gun.speed } else { 0.0 },
                lag: p.lag,
                damage: gun.damage,
                kind: gun.kind,
                weak_spots,
            };
            if gun.speed > 0.0 {
                self.rounds.push(r);
            } else {
                // Light arrives at once: one long step.
                r.vel = DVec3::ZERO;
                self.carry(world, &mut r, way * gun.range);
            }
        }
        self.out.push((To::Seers(id), Tell::Fired(shot)));
    }

    /// Point defence, which looks after itself.
    fn guard(&mut self, id: EntityId) {
        let h = &self.ships[&id];
        let points: Vec<_> = (0..h.spec.hardpoints.len()).filter(|i| h.spec.hardpoints[*i].mount == Mount::PointDefence).collect();
        let Some(me) = h.track.now().copied().filter(|_| !points.is_empty()) else { return };
        for i in points {
            let h = self.ships.get_mut(&id).expect("listed");
            let Some(gun) = guns::stats(&h.spec.hardpoints[i]) else { continue };
            let near = |m: &&mut Flying| m.fly.target == Some(id) && m.fly.pos.distance(me.pose.pos) < gun.range && m.frame == me.pose.frame;
            let Some(m) = self.missiles.values_mut().filter(near).min_by(|a, b| a.eta.total_cmp(&b.eta)) else { continue };
            let (gap, drift) = (m.fly.pos - me.pose.pos, m.fly.vel - me.vel.linear);
            let far = gap.length();
            let lead = me.pose.rot.inverse() * (gap + drift * time_to_meet(gap, drift, gun.speed));
            if !swing(&mut h.sys, &h.spec, i, lead, TICK_DT) {
                continue;
            }
            let Ok(shot) = try_fire(&mut h.sys, &h.spec, id, None, i, self.tick) else { continue };
            // Rounds and missile are both too quick to step through, so its hits are a matter of odds.
            let miss = (gun.spread.powi(2) + 0.007f64.powi(2)).sqrt() * far;
            let p = 1.0 - (-(1.2 / miss).powi(2) / 2.0).exp();
            let hits = (0..shot.rounds).filter(|_| self.dice.chance(p)).count();
            m.fly.hp -= gun.damage * hits as f64;
            self.out.push((To::Seers(id), Tell::Fired(shot)));
        }
    }

    pub(crate) fn move_rounds(&mut self, world: &World) {
        let mut flying = std::mem::take(&mut self.rounds);
        flying.retain_mut(|r| {
            r.left -= TICK_DT;
            let step = r.vel * TICK_DT;
            !self.carry(world, r, step) && r.left > 0.0
        });
        self.rounds = flying;
    }

    /// Moves a round by `step` and lands it on whatever it meets first. `true` once it is spent.
    fn carry(&mut self, world: &World, r: &mut Round, step: DVec3) -> bool {
        let (from, to) = (r.pos, r.pos + step);
        r.pos = to;
        let quick = r.vel == DVec3::ZERO;
        let mut first: Option<(f64, EntityId, DVec3, DVec3)> = None;
        let near = self.near.entry((r.frame, r.lag)).or_insert_with(|| Near::new(&self.ships, world, r.frame, r.lag, self.tick));
        for (id, t) in near.beside(from, step.length()) {
            let h = &self.ships[id];
            // Raiders look where they shoot.
            if *id == r.by || (r.side == Side::Raider && h.raider()) {
                continue;
            }
            let drift = if quick { DVec3::ZERO } else { t.vel.linear * TICK_DT };
            let reach = h.spec.half.length() + step.length() + drift.length() + 1.0;
            if t.pose.pos.distance_squared(from) > reach * reach {
                continue;
            }
            let inv = t.pose.rot.inverse();
            let (a, b) = (inv * (from - (t.pose.pos - drift)), inv * (to - t.pose.pos));
            if let Some(k) = meets(a, b, h.spec.half).filter(|k| first.is_none_or(|f| (*k, *id) < (f.0, f.1))) {
                first = Some((k, *id, a.lerp(b, k), b - a));
            }
        }
        // A beam is one long step, so what it meets first stops it.
        let upto = first.filter(|_| quick).map_or(1.0, |f| f.0);
        if self.spoil_missile(r, from, to, upto) {
            return true;
        }
        let Some((k, id, at, way)) = first else { return false };
        if ground_between(world, r.frame, r.from, from.lerp(to, k), self.tick) {
            return true;
        }
        self.strike(r.by, id, &Hit { at, dir: way.normalize_or(DVec3::NEG_Z), damage: r.damage, kind: r.kind, weak_spots: r.weak_spots });
        true
    }

    /// Anybody's guns can spoil a missile, as they can hit a ship: only not the one who sent it, and
    /// raiders not each other's. `upto` is how far along the step the round gets.
    fn spoil_missile(&mut self, r: &Round, from: DVec3, to: DVec3, upto: f64) -> bool {
        let fair = |m: &&mut Flying| m.frame == r.frame && m.fly.from != r.by && !(m.side == Side::Raider && r.side == Side::Raider);
        for m in self.missiles.values_mut().filter(fair) {
            // A beam is there at once, so the missile has no time to move.
            let drift = if r.vel == DVec3::ZERO { DVec3::ZERO } else { m.fly.vel * TICK_DT };
            let (a, d) = (from - (m.fly.pos - drift), (to - from) - drift);
            let k = (-a.dot(d) / d.length_squared().max(1.0e-9)).clamp(0.0, upto);
            if (a + d * k).length() < MISSILE {
                m.fly.hp -= r.damage;
                return true;
            }
        }
        false
    }

    pub(crate) fn strike(&mut self, by: EntityId, id: EntityId, hit: &Hit) {
        let from = self.ships.get(&by).map_or(1.0, |h| h.worth);
        let Some(h) = self.ships.get_mut(&id) else { return };
        let hit = &Hit { damage: hit.damage * from / h.worth, ..*hit };
        let before = h.status();
        let mut events: Vec<Event> = Vec::new();
        let done: HitResult = tl_systems::hit(&mut h.sys, &h.spec, hit, &mut events);
        h.quiet = 0.0;
        if before == Status::Working {
            *h.hurt_by.entry(by).or_default() += done.shield + done.plate + done.hull;
        }
        if done.hull + done.plate > 0.0 && hit.kind != Damage::Stunner {
            h.scorch(hit.at, done.hull + done.plate);
        }
        let on = if done.hull > 0.0 {
            Struck::Hull
        } else if done.plate > 0.0 {
            Struck::Armour
        } else {
            Struck::Shield
        };
        self.out.push((To::Seers(id), Tell::Hit { ship: id, at: hit.at.as_vec3().to_array(), kind: hit.kind, on, damage: hit.damage as f32 }));
        if let Some(npc) = &mut h.npc {
            npc.crew.hurt(&events);
            npc.provoked_by(by);
            if let Some(b) = &mut npc.beat {
                b.hit_by(by, self.tick);
            }
        }
        self.happened.push(Happened::Struck { by, victim: id, shield: done.shield, hull: done.plate + done.hull });
        crate::tell_events(id, h, events, &mut self.out, &mut self.happened);
    }

    pub(crate) fn launch_missiles(&mut self, world: &World, next_id: &mut impl FnMut() -> EntityId) {
        let raiders: Vec<_> = self.ships.iter().filter(|(_, h)| h.raider()).map(|(id, _)| *id).collect();
        let ids: Vec<_> = self.ships.keys().copied().collect();
        for id in ids {
            let h = &self.ships[&id];
            let rack = h.sys.racks.iter().position(|n| *n > 0);
            let tube = h.sys.tubes.iter().position(|t| t.loaded);
            let rate = rack.and_then(|r| self.lock_rate(world, id, &h.spec.racks[r].missile, &[Role::Pilot]));
            let tube_rate = tube.and_then(|t| self.lock_rate(world, id, &h.spec.tubes[t].torpedo, &[Role::Pilot, Role::Loader]));
            let h = self.ships.get_mut(&id).expect("listed");
            build(&mut h.lock, rate);
            build(&mut h.tube_lock, tube_rate);
            let target = h.target;
            let auto = h.npc.as_ref().is_some_and(|n| n.beat.as_ref().is_none_or(|b| target.is_some_and(|t| b.may_fire(t, raiders.contains(&t)))));
            let go = std::mem::take(&mut h.launch) || auto;
            let go_tube = std::mem::take(&mut h.launch_tube) || auto;
            if let Some(r) = rack.filter(|_| go && h.lock >= 1.0) {
                if missiles::launch_rack(&mut h.sys, r) {
                    h.lock = -READY;
                    let (model, at) = (h.spec.racks[r].missile.clone(), h.spec.racks[r].at - DVec3::Y * h.spec.half.y);
                    self.let_go(world, id, &model, at, next_id());
                }
            }
            let h = self.ships.get_mut(&id).expect("listed");
            if let Some(t) = tube.filter(|_| go_tube && h.tube_lock >= 1.0) {
                if missiles::launch_tube(&mut h.sys, t) {
                    h.tube_lock = -READY;
                    let (model, at) = (h.spec.tubes[t].torpedo.clone(), DVec3::NEG_Z * (h.spec.half.z + 4.0));
                    self.let_go(world, id, &model, at, next_id());
                }
            }
        }
    }

    /// Puts a missile out of the ship at `at`, ship axes, on its way to the marked ship.
    fn let_go(&mut self, world: &World, id: EntityId, model: &str, at: DVec3, new: EntityId) {
        // A decoy thrown at once still has to know how near it is.
        let prey = self.ships[&id].target.and_then(|t| self.ships.get(&t)?.track.now());
        let far = self.ships[&id].track.now().zip(prey).map_or(f64::INFINITY, |(a, b)| apart(world, &a.pose, &b.pose, self.tick));
        let h = self.ships.get_mut(&id).expect("listed");
        let Some(ship) = h.track.now().copied() else { return };
        (h.quiet, h.fired) = (0.0, 0.0);
        let m = missiles_model(model);
        let base = ship.vel.linear;
        let vel = base + ship.pose.forward() * m.speed * 0.3;
        let fly = InFlight { model: m.name.clone(), from: id, target: h.target, pos: ship.pose.pos + ship.pose.rot * at, vel, base, hp: m.hp, left: m.burn };
        let side = h.side();
        self.missiles.insert(new, Flying { frame: ship.pose.frame, fly, eta: far / m.speed, side });
    }

    /// How fast this missile's seeker locks on to the marked ship, with somebody at one of the
    /// `stations` that work it. `None` while it cannot.
    fn lock_rate(&self, world: &World, id: EntityId, model: &str, stations: &[Role]) -> Option<f64> {
        let h = &self.ships[&id];
        let ready = stations.iter().any(|r| h.sys.manned(&h.spec, *r)) && h.sys.supply(&h.spec) > 0.0 && !h.track.held && !h.track.burning;
        let t = self.ships.get(&h.target.filter(|_| ready)?).filter(|t| !t.track.held && t.status() != Status::Destroyed)?;
        let me = h.track.now()?;
        let gap = t.track.now()?.seen_from(world, me.pose.frame, self.tick)?.pose.pos - me.pose.pos;
        if me.pose.forward().angle_between(gap) > CONE {
            return None;
        }
        let sig = t.sys.signature(&t.spec, t.track.throttle, t.track.panels);
        // In a storm everything seems further off to a seeker.
        Some(missiles::lock_rate(missiles_model(model), &sig, gap.length() / h.track.clear_to(&t.track))).filter(|r| *r > 0.0)
    }

    pub(crate) fn move_missiles(&mut self, world: &World) {
        let ids: Vec<_> = self.missiles.keys().copied().collect();
        for id in ids {
            let mut f = self.missiles.remove(&id).expect("listed");
            let m = missiles_model(&f.fly.model);
            let target = f.fly.target.and_then(|t| Some((t, self.ships.get(&t).filter(|h| !h.track.held)?)));
            // The missile has still to make this tick's move, and the ships have made theirs.
            let goal = target.and_then(|(t, h)| Some((t, h.track.now()?.seen_from(world, f.frame, self.tick)?.a_tick_ago(), h.spec.half)));
            if goal.is_none() {
                f.fly.target = None;
            }
            let was = f.fly.pos;
            let reach = goal.map_or(0.0, |(_, _, half)| half.y + 3.0);
            let arrived = f.fly.hp > 0.0 && missiles::fly(&mut f.fly, m, goal.map(|(_, p, _)| (p.pose.pos, p.vel.linear)), reach, TICK_DT);
            if let (true, Some((t, p, half))) = (arrived, goal) {
                let inv = p.pose.rot.inverse();
                let way = inv * (f.fly.vel - p.vel.linear);
                let near = inv * (was - p.pose.pos);
                let at = near.try_normalize().map_or(DVec3::Z * half.z, |n| n / (n / half).length());
                self.strike(f.fly.from, t, &Hit { at, dir: way.normalize_or(-at), damage: m.damage, kind: Damage::Blast, weak_spots: false });
                self.gone(id, true);
                continue;
            }
            if f.fly.hp <= 0.0 || f.fly.left <= 0.0 {
                self.gone(id, f.fly.hp <= 0.0);
                continue;
            }
            if let Some((t, p, _)) = goal {
                f.eta = f.fly.pos.distance(p.pose.pos) / m.speed;
                self.raider_decoy(t, &mut f, m);
            }
            self.missiles.insert(id, f);
        }
    }

    fn gone(&mut self, id: EntityId, burst: bool) {
        self.out.push((To::Seers(id), Tell::MissileGone { id, burst }));
    }

    /// Raiders throw one decoy, about a second out.
    fn raider_decoy(&mut self, target: EntityId, f: &mut Flying, m: &missiles::Missile) {
        let was = f.eta + TICK_DT;
        let Some(h) = self.ships.get_mut(&target).filter(|h| h.npc.is_some() && f.eta < 1.0 && was >= 1.0) else { return };
        if h.sys.manned(&h.spec, Role::Pilot) && h.sys.decoys[m.lock.answer() as usize] > 0 {
            if missiles::decoy(&mut h.sys, &h.spec, m.lock.answer(), m) {
                f.fly.target = None;
            }
            self.out.push((To::Seers(target), Tell::Decoy { ship: target, kind: m.lock.answer() }));
        }
    }
}

/// Moves a lock on by a tick. Below 0 the next missile is still being readied, whatever the nose does.
fn build(lock: &mut f64, rate: Option<f64>) {
    *lock = match rate {
        Some(r) => (*lock + r * TICK_DT).min(1.0),
        None if *lock < 0.0 => (*lock + TICK_DT).min(0.0),
        None => 0.0,
    };
}

/// A hand that wanders: a slow drift round the point meant, radians.
pub(crate) fn wander(dice: &mut Dice, hand: &mut DVec3, size: f64) -> DVec3 {
    let toward = dice.way() * size;
    *hand += (toward - *hand) * 0.12;
    *hand
}

/// How near she has to be for most of her firepower to count, metres. Only guns somebody is at: a pilot
/// alone who keeps to the reach of an empty turret never fires a shot.
pub(crate) fn reach(h: &Hull) -> f64 {
    let manned = |i: &usize| h.sys.people.iter().any(|p| guns::may_use(&h.sys, &h.spec, p.id, *i).is_ok());
    let mut guns: Vec<_> = (0..h.spec.hardpoints.len())
        .filter(manned)
        .filter_map(|i| guns::stats(&h.spec.hardpoints[i]))
        .map(|g| (g.range, g.damage * g.rate * f64::from(g.pellets.max(1))))
        .collect();
    guns.sort_by(|a, b| b.0.total_cmp(&a.0));
    let all: f64 = guns.iter().map(|g| g.1).sum();
    let mut sum = 0.0;
    let far = guns.iter().find(|g| {
        sum += g.1;
        sum >= all * MOST
    });
    far.map_or(0.0, |g| g.0).max(300.0)
}
