//! Simulated battles with bots, to balance ships and to test everything together. Systems, guns,
//! missiles and crew are the real thing. Movement comes from whoever sets the battle up, because
//! this crate may not use tl-flight: `tests/flight` holds the bot pilot that flies the real model.

use crate::{
    bots::Crew,
    guns::{self, swing, try_fire},
    missiles::{self, InFlight},
    rng,
    spec::Mount,
    state::Status,
    *,
};
use glam::{DQuat, DVec3};
use tl_core::{EntityId, Tick, TICK_DT};

/// How far off a good gunner's aim wanders, radians.
const AIM_ERROR: f64 = 0.007;
/// Seconds out of action that count as beaten.
const BEATEN: f64 = 12.0;
pub const TIME_LIMIT: f64 = 420.0;

/// Where a ship is and how it moves.
#[derive(Clone, Copy, Debug, Default)]
pub struct Motion {
    pub pos: DVec3,
    pub vel: DVec3,
    pub rot: DQuat,
    /// m/s², from its own engines.
    pub push: DVec3,
}

/// What the pilot is trying to do.
#[derive(Clone, Copy, Debug)]
pub struct Want {
    /// Where the nose should point.
    pub nose: DVec3,
    /// Which way to go. Its length is the share of the ship's fighting speed.
    pub vel: DVec3,
}

/// Moves the ships in a battle.
pub trait Flight {
    /// A ship joins, by the name in its spec. They are numbered in order from 0.
    fn join(&mut self, name: &str, start: Motion);
    /// One tick. `want` is `None` with nobody at the controls.
    fn fly(&mut self, ship: usize, want: Option<Want>, condition: &Condition) -> Motion;
}

#[derive(Clone, Debug)]
pub struct Fighter {
    pub spec: SystemsSpec,
    pub sys: Systems,
    pub team: u8,
    pub now: Motion,
    id: EntityId,
    crew: Crew,
    out_for: f64,
    was_disabled: bool,
    beaten: bool,
    /// Multiplies damage dealt, and divides damage taken: 0.4 is four tenths of a ship.
    worth: f64,
    target: Option<usize>,
    lock: f64,
    weave: f64,
}

/// What came of a battle.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Outcome {
    /// Winning team, `None` for a draw.
    pub winner: Option<u8>,
    pub seconds: f64,
    pub lost: u32,
    /// Of those, how many went through being dead in space.
    pub disabled_first: u32,
    /// And how many blew up, before or after that.
    pub exploded: u32,
}

pub struct Arena {
    pub ships: Vec<Fighter>,
    pub missiles: Vec<InFlight>,
    pub tick: u64,
    flight: Box<dyn Flight>,
    outcome: Outcome,
    seed: u64,
}

impl Arena {
    pub fn new(flight: Box<dyn Flight>, seed: u64) -> Self {
        Self { flight, ships: Vec::new(), missiles: Vec::new(), tick: 0, outcome: Outcome::default(), seed }
    }

    /// `crew` people take the first seats in the spec's order.
    pub fn add(&mut self, spec: &SystemsSpec, team: u8, crew: usize, worth: f64) {
        let id = EntityId(1000 * (self.ships.len() as u64 + 1));
        let mut sys = Systems::new(spec, rng::next(&mut self.seed));
        sys.use_preset(spec, Preset::Fight);
        let ids = (1..=crew as u64).map(|n| EntityId(id.0 + n));
        let crew = Crew::board(&mut sys, spec, ids);
        let mates = self.ships.iter().filter(|f| f.team == team).count() as f64;
        let way = if team == 0 { 1.0 } else { -1.0 };
        let scatter = rng::cube(&mut self.seed) * DVec3::new(60.0, 60.0, 150.0);
        let now = Motion {
            pos: DVec3::new((mates - 1.0) * 120.0, 0.0, way * 1200.0) + scatter,
            rot: if team == 0 { DQuat::IDENTITY } else { DQuat::from_rotation_y(std::f64::consts::PI) },
            ..Default::default()
        };
        self.flight.join(&spec.name, now);
        self.ships.push(Fighter {
            spec: spec.clone(),
            sys,
            team,
            now,
            id,
            crew,
            out_for: 0.0,
            was_disabled: false,
            beaten: false,
            worth,
            target: None,
            lock: 0.0,
            weave: rng::unit(&mut self.seed) * 100.0,
        });
    }

    pub fn run(mut self) -> Outcome {
        while !self.step() {}
        self.outcome
    }

    /// One tick. `true` once it is decided.
    pub fn step(&mut self) -> bool {
        self.tick += 1;
        for i in 0..self.ships.len() {
            self.choose_target(i);
            self.fly(i);
        }
        for i in 0..self.ships.len() {
            if !self.ships[i].beaten {
                self.shoot(i);
            }
        }
        self.fly_missiles();
        for f in &mut self.ships {
            let mut events = Vec::new();
            step(&mut f.sys, &f.spec, &Outside::default(), TICK_DT, &mut events);
            f.crew.hurt(&events);
            f.crew.step(&mut f.sys, &f.spec, TICK_DT);
            if f.beaten {
                continue;
            }
            match f.sys.status(&f.spec) {
                Status::Working if f.crew.alive() => f.out_for = 0.0,
                Status::Destroyed => f.out_for = BEATEN + 1.0,
                _ => {
                    f.out_for += TICK_DT;
                    f.was_disabled = true;
                }
            }
            if f.out_for > BEATEN {
                f.beaten = true;
                self.outcome.lost += 1;
                self.outcome.disabled_first += f.was_disabled as u32;
                self.outcome.exploded += (f.sys.status(&f.spec) == Status::Destroyed) as u32;
            }
        }
        self.outcome.seconds = self.tick as f64 * TICK_DT;
        let alive = |team| self.ships.iter().any(|f| f.team == team && !f.beaten);
        let (a, b) = (alive(0), alive(1));
        if a && b && self.outcome.seconds < TIME_LIMIT {
            return false;
        }
        self.outcome.winner = match (a, b) {
            (true, false) => Some(0),
            (false, true) => Some(1),
            _ => None,
        };
        true
    }

    /// Nearest enemy, sticking with the present one unless another is much closer.
    fn choose_target(&mut self, i: usize) {
        let me = &self.ships[i];
        let score = |j: usize| {
            let far = self.ships[j].now.pos.distance(me.now.pos);
            if me.target == Some(j) { far * 0.6 } else { far }
        };
        let best = (0..self.ships.len())
            .filter(|&j| self.ships[j].team != me.team && self.ships[j].fighting())
            .min_by(|&a, &b| score(a).total_cmp(&score(b)));
        if best != me.target {
            self.ships[i].lock = 0.0;
        }
        self.ships[i].target = best;
    }

    fn fly(&mut self, i: usize) {
        let goal = self.ships[i].target.map(|t| (self.ships[t].now, self.ships[t].spec.half.z));
        let f = &mut self.ships[i];
        let condition = f.sys.condition(&f.spec);
        let flown = f.sys.manned(&f.spec, Role::Pilot);
        let want = goal.filter(|_| flown).map(|(them, length)| {
            let gap = them.pos - f.now.pos;
            let ahead = gap.normalize_or(DVec3::NEG_Z);
            // Weave round the target at fighting distance, changing direction now and then.
            f.weave += TICK_DT;
            let phase = (f.weave / 3.5).floor();
            let around = DQuat::from_axis_angle(ahead, phase * 2.4) * ahead.any_orthonormal_vector();
            let near = 450.0 + length + f.spec.half.z;
            let closing = ((gap.length() - near) / 300.0).clamp(-1.0, 1.0);
            let vel = (ahead * closing + around * (1.0 - 0.7 * closing.abs())).normalize_or(ahead);
            Want { nose: gap + (them.vel - f.now.vel) * (gap.length() / 1300.0), vel }
        });
        f.now = self.flight.fly(i, want, &condition);
    }

    fn shoot(&mut self, i: usize) {
        let Some(t) = self.ships[i].target else { return };
        for h in 0..self.ships[i].spec.hardpoints.len() {
            self.work_gun(i, t, h);
        }
        self.launch(i, t);
    }

    fn work_gun(&mut self, i: usize, t: usize, h: usize) {
        let me = &self.ships[i];
        let point = &me.spec.hardpoints[h];
        let Some(gun) = guns::stats(point) else { return };
        let who = me.crew.ids().find(|&id| guns::may_use(&me.sys, &me.spec, id, h).is_ok());
        let guard = point.mount == Mount::PointDefence;
        if who.is_none() && !guard {
            return;
        }
        let incoming = if guard {
            let mine = |m: &InFlight| m.target == Some(me.id) && m.pos.distance(me.now.pos) < gun.range;
            let Some(m) = self.missiles.iter().position(mine) else { return };
            Some(m)
        } else {
            None
        };
        let at = |j: usize| (self.ships[j].now.pos, self.ships[j].now.vel, self.ships[j].now.push);
        // Turrets look after themselves: whichever enemy they can reach best.
        let best = if point.mount.is_turret() && !guard {
            let inv = me.now.rot.inverse();
            let reach = |j: usize| {
                let gap = at(j).0 - me.now.pos;
                let off = (point.facing.angle_between(inv * gap) - point.arc).max(0.0);
                gap.length() + off * 2000.0
            };
            (0..self.ships.len())
                .filter(|&j| self.ships[j].team != me.team && self.ships[j].fighting())
                .min_by(|&a, &b| reach(a).total_cmp(&reach(b)))
                .unwrap_or(t)
        } else {
            t
        };
        let (pos, vel, push, size) = match incoming {
            Some(m) => (self.missiles[m].pos, self.missiles[m].vel, DVec3::ZERO, 1.2),
            None => {
                let s = self.ships[best].spec.half;
                let (p, v, a) = at(best);
                (p, v, a, (s.x * s.y * s.z).cbrt())
            }
        };
        let gap = pos - me.now.pos;
        let far = gap.length().max(1.0);
        let time = if gun.speed > 0.0 { far / gun.speed } else { 0.0 };
        let lead = me.now.rot.inverse() * (gap + (vel - me.now.vel) * time);
        let weak_spots = me.sys.manned(&me.spec, Role::Scanner);
        let wander = AIM_ERROR * guns::wander(&me.sys, &me.spec);
        let (id, worth, shooter) = (me.id, me.worth, me.now.pos);

        let me = &mut self.ships[i];
        let on = swing(&mut me.sys, &me.spec, h, lead, TICK_DT);
        if far > gun.range || !on {
            return;
        }
        let Ok(shot) = try_fire(&mut me.sys, &me.spec, id, who, h, Tick(self.tick)) else { return };
        // The chance that a round lands: the cone of fire, the gunner's hand, and the target jinking
        // while the round is on its way, against the size of the target.
        let jink = push.length() * time * time * 0.5 / far;
        let error = (gun.spread.powi(2) + wander.powi(2) + jink.powi(2)).sqrt();
        let p = 1.0 - (-(size / (far * error)).powi(2) / 2.0).exp();
        let hits = (0..shot.rounds).filter(|_| rng::chance(&mut self.seed, p)).count();
        if hits == 0 {
            return;
        }
        let damage = gun.damage * hits as f64 * worth;
        if let Some(m) = incoming {
            self.missiles[m].hp -= damage;
            return;
        }
        self.strike(best, shooter, damage, gun.kind, weak_spots);
    }

    fn strike(&mut self, target: usize, from: DVec3, damage: f64, kind: Damage, weak_spots: bool) {
        let f = &mut self.ships[target];
        let toward = (f.now.rot.inverse() * (from - f.now.pos)).normalize_or(DVec3::NEG_Z);
        let wobble = rng::cube(&mut self.seed) * 0.35;
        let at = ((toward / f.spec.half).normalize() + wobble).normalize() * f.spec.half;
        let h = Hit { at, dir: -toward + wobble * 0.3, damage: damage / f.worth, kind, weak_spots };
        let mut events = Vec::new();
        hit(&mut f.sys, &f.spec, &h, &mut events);
        f.crew.hurt(&events);
    }

    fn launch(&mut self, i: usize, t: usize) {
        let cat = guns::Catalogue::builtin();
        let them = &self.ships[t];
        let sig = them.sys.signature(&them.spec, 0.7, 1.0);
        let me = &mut self.ships[i];
        if !me.sys.manned(&me.spec, Role::Pilot) || me.sys.supply(&me.spec) <= 0.0 {
            return;
        }
        let Some(rack) = me.sys.racks.iter().position(|&n| n > 0) else { return };
        let m = cat.missile(&me.spec.racks[rack].missile).expect("checked");
        let gap = self.ships[t].now.pos - self.ships[i].now.pos;
        let me = &mut self.ships[i];
        let nose = me.now.rot * DVec3::NEG_Z;
        if nose.angle_between(gap) > 0.35 {
            me.lock = 0.0;
            return;
        }
        me.lock += missiles::lock_rate(m, &sig, gap.length()) * TICK_DT;
        if me.lock < 1.0 {
            return;
        }
        // Reaching for the next one takes time.
        me.lock = -2.0;
        if missiles::launch_rack(&mut me.sys, rack) {
            let (from, pos, vel) = (me.id, me.now.pos, me.now.vel + nose * m.speed * 0.3);
            let target = Some(self.ships[t].id);
            self.missiles.push(InFlight { model: m.name.clone(), from, target, pos, vel, base: DVec3::ZERO, hp: m.hp, left: m.burn });
        }
    }

    fn fly_missiles(&mut self) {
        let cat = guns::Catalogue::builtin();
        let mut flying = std::mem::take(&mut self.missiles);
        flying.retain_mut(|f| {
            let m = cat.missile(&f.model).expect("checked");
            let t = self.ships.iter().position(|s| Some(s.id) == f.target);
            let (mut goal, mut reach) = (None, 0.0);
            if let Some(t) = t {
                let s = &mut self.ships[t];
                goal = Some((s.now.pos, s.now.vel));
                reach = s.spec.half.y + 3.0;
                // One decoy, about a second out.
                let far = s.now.pos.distance(f.pos);
                let was = far + m.speed * TICK_DT;
                let mark = m.speed;
                if far < mark && was >= mark && s.sys.manned(&s.spec, Role::Pilot) {
                    let good = missiles::decoy(&mut s.sys, &s.spec, m.lock.answer(), m);
                    if good {
                        f.target = None;
                    }
                }
            }
            if f.hp <= 0.0 {
                return false;
            }
            if missiles::fly(f, m, goal, reach, TICK_DT) {
                let worth = self.ships.iter().find(|s| s.id == f.from).map_or(1.0, |s| s.worth);
                self.strike(t.expect("it had a goal"), f.pos - f.vel, m.damage * worth, Damage::Blast, false);
                return false;
            }
            f.left > 0.0
        });
        flying.append(&mut self.missiles);
        self.missiles = flying;
    }
}

impl Fighter {
    /// Bots hold fire on a ship that is dead in space, until somebody aboard gets it going again.
    fn fighting(&self) -> bool {
        !self.beaten && self.sys.status(&self.spec) == Status::Working && self.sys.people.iter().any(|p| p.able)
    }
}

/// One battle: one ship with `crew` aboard against `worth` one-seaters. A part ship at the end has
/// that share of a gun and hull: 2.4 is two ships and one with four tenths of each.
pub fn duel(flight: Box<dyn Flight>, ship: &SystemsSpec, crew: usize, yardstick: &SystemsSpec, worth: f64, seed: u64) -> Outcome {
    let mut a = Arena::new(flight, seed);
    a.add(ship, 0, crew, 1.0);
    let mut left = worth;
    while left > 0.02 {
        a.add(yardstick, 1, 1, left.min(1.0));
        left -= 1.0;
    }
    a.run()
}
