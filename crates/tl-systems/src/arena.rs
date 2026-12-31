//! Simulated battles with bots, to balance ships and to test everything together. Movement here is
//! deliberately rough: points with a facing. Systems, guns, missiles and crew are the real thing.

use crate::{
    crew::{fix_first, Fix},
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
/// Seconds a bot takes to notice trouble aboard and get going.
const NOTICE: f64 = 1.5;
const WALK: f64 = 2.5;
/// Seconds out of action that count as beaten.
const BEATEN: f64 = 12.0;
pub const TIME_LIMIT: f64 = 420.0;

#[derive(Clone, Debug)]
struct Bot {
    id: EntityId,
    seat: usize,
    hp: f64,
    /// Seconds until they reach the room, and the job there.
    walking: Option<(f64, usize, Job)>,
    notice: f64,
}

#[derive(Clone, Debug)]
pub struct Fighter {
    pub spec: SystemsSpec,
    pub sys: Systems,
    pub team: u8,
    pub pos: DVec3,
    pub vel: DVec3,
    pub rot: DQuat,
    id: EntityId,
    bots: Vec<Bot>,
    out_for: f64,
    was_disabled: bool,
    beaten: bool,
    /// Multiplies damage dealt, and divides damage taken: 0.4 is four tenths of a ship.
    worth: f64,
    target: Option<usize>,
    lock: f64,
    weave: f64,
    push: DVec3,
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
    outcome: Outcome,
    seed: u64,
}

impl Arena {
    pub fn new(seed: u64) -> Self {
        Self { ships: Vec::new(), missiles: Vec::new(), tick: 0, outcome: Outcome::default(), seed }
    }

    /// `crew` people take the first seats in the spec's order.
    pub fn add(&mut self, spec: &SystemsSpec, team: u8, crew: usize, worth: f64) {
        let id = EntityId(1000 * (self.ships.len() as u64 + 1));
        let mut sys = Systems::new(spec, rng::next(&mut self.seed));
        sys.use_preset(spec, Preset::Fight);
        let mut bots = Vec::new();
        for seat in 0..crew.min(spec.seats.len()) {
            let who = EntityId(id.0 + 1 + seat as u64);
            sys.board(who, spec.seats[seat].room);
            order(&mut sys, spec, who, Order::Sit(seat)).expect("empty seat");
            take_turret(&mut sys, spec, who);
            bots.push(Bot { id: who, seat, hp: 100.0, walking: None, notice: NOTICE });
        }
        let mates = self.ships.iter().filter(|f| f.team == team).count() as f64;
        let way = if team == 0 { 1.0 } else { -1.0 };
        let scatter = rng::cube(&mut self.seed) * DVec3::new(60.0, 60.0, 150.0);
        self.ships.push(Fighter {
            spec: spec.clone(),
            sys,
            team,
            pos: DVec3::new((mates - 1.0) * 120.0, 0.0, way * 1200.0) + scatter,
            vel: DVec3::ZERO,
            rot: if team == 0 { DQuat::IDENTITY } else { DQuat::from_rotation_y(std::f64::consts::PI) },
            id,
            bots,
            out_for: 0.0,
            was_disabled: false,
            beaten: false,
            worth,
            target: None,
            lock: 0.0,
            weave: rng::unit(&mut self.seed) * 100.0,
            push: DVec3::ZERO,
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
            f.aboard();
            if f.beaten {
                continue;
            }
            match f.sys.status(&f.spec) {
                Status::Working if f.bots.iter().any(|b| b.hp > 0.0) => f.out_for = 0.0,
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
            let far = self.ships[j].pos.distance(me.pos);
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
        let goal = self.ships[i].target.map(|t| (self.ships[t].pos, self.ships[t].vel));
        let f = &mut self.ships[i];
        let push = f.sys.condition(&f.spec).main;
        let flown = f.sys.manned(&f.spec, Role::Pilot);
        if let (Some((pos, vel)), true) = (goal.filter(|_| push > 0.0), flown) {
            let (gap, h) = (pos - f.pos, &f.spec.handling);
            let ahead = gap.normalize_or(DVec3::NEG_Z);
            // Weave round the target at fighting distance, changing direction now and then.
            f.weave += TICK_DT;
            let phase = (f.weave / 3.5).floor();
            let side = ahead.any_orthonormal_vector();
            let around = DQuat::from_axis_angle(ahead, phase * 2.4) * side;
            let closing = ((gap.length() - 450.0) / 300.0).clamp(-1.0, 1.0);
            let want = (ahead * closing + around * (1.0 - 0.7 * closing.abs())).normalize_or(ahead) * h.speed;
            f.push = (want - f.vel).clamp_length_max(h.push * push * TICK_DT) / TICK_DT;
            f.vel += f.push * TICK_DT;
            let lead = gap + (vel - f.vel) * (gap.length() / 1300.0);
            let nose = f.rot * DVec3::NEG_Z;
            let lead = lead.normalize_or(nose);
            let angle = nose.angle_between(lead);
            let most = h.turn * push.min(1.0) * TICK_DT;
            let axis = nose.cross(lead).try_normalize().unwrap_or_else(|| nose.any_orthonormal_vector());
            f.rot = (DQuat::from_axis_angle(axis, angle.min(most)) * f.rot).normalize();
        } else {
            f.push = DVec3::ZERO;
        }
        f.pos += f.vel * TICK_DT;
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
        let who = me.bots.iter().map(|b| b.id).find(|&id| guns::may_use(&me.sys, &me.spec, id, h).is_ok());
        let guard = point.mount == Mount::PointDefence;
        if who.is_none() && !guard {
            return;
        }
        let incoming = if guard {
            let mine = |m: &InFlight| m.target == Some(me.id) && m.pos.distance(me.pos) < gun.range;
            let Some(m) = self.missiles.iter().position(mine) else { return };
            Some(m)
        } else {
            None
        };
        let at = |j: usize| (self.ships[j].pos, self.ships[j].vel, self.ships[j].push);
        // Turrets look after themselves: whichever enemy they can reach best.
        let best = if point.mount.is_turret() && !guard {
            let inv = me.rot.inverse();
            let reach = |j: usize| {
                let gap = at(j).0 - me.pos;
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
        let gap = pos - me.pos;
        let far = gap.length().max(1.0);
        let time = if gun.speed > 0.0 { far / gun.speed } else { 0.0 };
        let lead = me.rot.inverse() * (gap + (vel - me.vel) * time);
        let weak_spots = me.sys.manned(&me.spec, Role::Scanner);
        let wander = AIM_ERROR * guns::wander(&me.sys, &me.spec);
        let (id, worth, shooter) = (me.id, me.worth, me.pos);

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
        let toward = (f.rot.inverse() * (from - f.pos)).normalize_or(DVec3::NEG_Z);
        let wobble = rng::cube(&mut self.seed) * 0.35;
        let at = ((toward / f.spec.half).normalize() + wobble).normalize() * f.spec.half;
        let h = Hit { at, dir: -toward + wobble * 0.3, damage: damage / f.worth, kind, weak_spots };
        let mut events = Vec::new();
        hit(&mut f.sys, &f.spec, &h, &mut events);
        f.hear(&events);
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
        let gap = self.ships[t].pos - self.ships[i].pos;
        let me = &mut self.ships[i];
        let nose = me.rot * DVec3::NEG_Z;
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
            let (from, pos, vel) = (me.id, me.pos, me.vel + nose * m.speed * 0.3);
            let target = Some(self.ships[t].id);
            self.missiles.push(InFlight { model: m.name.clone(), from, target, pos, vel, hp: m.hp, left: m.burn });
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
                goal = Some((s.pos, s.vel));
                reach = s.spec.half.y + 3.0;
                // One decoy, about a second out.
                let far = s.pos.distance(f.pos);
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

    fn hear(&mut self, events: &[Event]) {
        for e in events {
            if let Event::PersonHit { who, damage } = e {
                if let Some(b) = self.bots.iter_mut().find(|b| b.id == *who) {
                    // Suits and seats take some of it.
                    b.hp -= damage * 0.6;
                }
            }
        }
    }

    /// Systems, and what the crew does about them.
    fn aboard(&mut self) {
        let mut events = Vec::new();
        step(&mut self.sys, &self.spec, &Outside::default(), TICK_DT, &mut events);
        self.hear(&events);
        let dead = self.sys.status(&self.spec) != Status::Working;
        for b in 0..self.bots.len() {
            let Bot { id, seat, .. } = self.bots[b];
            self.bots[b].notice -= TICK_DT;
            let Some(room) = self.sys.person(id).map(|p| p.room) else { continue };
            // Everybody fights in a sealed helmet, so only the fire itself hurts.
            self.bots[b].hp -= self.sys.hazard(room).fire * 5.0 * TICK_DT;
            if self.bots[b].hp <= 0.0 {
                if let Some(p) = self.sys.person_mut(id) {
                    p.able = false;
                }
                continue;
            }
            let role = self.spec.seats[seat].role;
            if role == Role::Engineer {
                self.balance_power(id);
            }
            // The engineer goes to trouble. Others leave their seats only when the ship is dead.
            self.mend(b, role == Role::Engineer || dead);
        }
    }

    fn balance_power(&mut self, id: EntityId) {
        let (sys, spec) = (&mut self.sys, &self.spec);
        let sides = sys.shield.sides.clone();
        let order_by = |a: &usize, b: &usize| sides[*a].total_cmp(&sides[*b]);
        let low = (0..sides.len()).filter(|&i| sys.shield.down[i] <= 0.0).min_by(order_by);
        let high = (0..sides.len()).max_by(order_by);
        let _ = order(sys, spec, id, Order::FocusShield(low));
        if let (Some(low), Some(high)) = (low, high) {
            if sides[low] < spec.shield.strength * 0.5 && sides[high] > sides[low] + 20.0 {
                let amount = 200.0 * TICK_DT;
                let _ = order(sys, spec, id, Order::ShiftShield { from: high, to: low, amount });
            }
        }
        // Spend the spare blocks on whatever is short.
        for to in [Consumer::Cooling, Consumer::Shield, Consumer::Guns] {
            let _ = order(sys, spec, id, Order::MoveBlock { from: None, to: Some(to) });
        }
        let hot = sys.parts.iter().any(|p| p.temp > step::FUSE_TEMP - 15.0);
        let cooling = sys.blocks[Consumer::Cooling as usize];
        if hot && cooling < spec.power.most[Consumer::Cooling as usize] {
            let from = [None, Some(Consumer::Shield), Some(Consumer::Guns)];
            for from in from {
                if order(sys, spec, id, Order::MoveBlock { from, to: Some(Consumer::Cooling) }).is_ok() {
                    break;
                }
            }
        }
    }

    fn mend(&mut self, b: usize, may_leave: bool) {
        let id = self.bots[b].id;
        if let Some((left, room, job)) = self.bots[b].walking {
            let left = left - TICK_DT;
            if left > 0.0 {
                self.bots[b].walking = Some((left, room, job));
            } else {
                self.bots[b].walking = None;
                self.sys.moved(id, room);
                let _ = order(&mut self.sys, &self.spec, id, Order::Stand);
                let _ = order(&mut self.sys, &self.spec, id, Order::Start(job));
            }
            return;
        }
        let me = self.sys.person(id).expect("aboard");
        if me.task().is_some() {
            return;
        }
        let (room, seated) = (me.room, me.seat().is_some());
        let taken = |f: &Fix| {
            self.sys.people.iter().any(|p| p.id != id && p.task().is_some_and(|(j, _)| j == f.job) && p.room == f.room)
                || self.bots.iter().any(|o| o.id != id && o.walking.is_some_and(|w| w.2 == f.job && w.1 == f.room))
        };
        let fix = if may_leave && self.bots[b].notice <= 0.0 {
            fix_first(&self.sys, &self.spec, room).into_iter().find(|f| f.urgency >= 28.0 && !taken(f))
        } else {
            None
        };
        match fix {
            Some(f) => {
                self.bots[b].notice = NOTICE;
                // Within reach of the engineer's seat.
                if f.room == room && order(&mut self.sys, &self.spec, id, Order::Start(f.job)).is_ok() {
                    return;
                }
                // Getting up, and through the doors.
                let time = f.distance / WALK + if seated { 1.0 } else { 0.0 };
                self.bots[b].walking = Some((time, f.room, f.job));
                let _ = order(&mut self.sys, &self.spec, id, Order::Stand);
            }
            None if !seated => {
                let seat = self.bots[b].seat;
                let home = self.spec.seats[seat].room;
                if home == room {
                    let _ = order(&mut self.sys, &self.spec, id, Order::Sit(seat));
                    take_turret(&mut self.sys, &self.spec, id);
                } else {
                    // Walking back is not a job, so it is timed as time to notice.
                    self.bots[b].notice = self.spec.walk(room, home).unwrap_or(0.0) / WALK;
                    self.sys.moved(id, home);
                }
            }
            None => {}
        }
    }
}

fn take_turret(sys: &mut Systems, spec: &SystemsSpec, who: EntityId) {
    for h in 0..spec.hardpoints.len() {
        if order(sys, spec, who, Order::Turret(Some(h))).is_ok() {
            return;
        }
    }
}

/// One battle: one ship with `crew` aboard against `worth` one-seaters. A part ship at the end has
/// that share of a gun and hull: 2.4 is two ships and one with four tenths of each.
pub fn duel(ship: &SystemsSpec, crew: usize, yardstick: &SystemsSpec, worth: f64, seed: u64) -> Outcome {
    let mut a = Arena::new(seed);
    a.add(ship, 0, crew, 1.0);
    let mut left = worth;
    while left > 0.02 {
        a.add(yardstick, 1, 1, left.min(1.0));
        left -= 1.0;
    }
    a.run()
}

/// Share of `fights` won, a draw counting half.
pub fn win_share(ship: &SystemsSpec, crew: usize, yardstick: &SystemsSpec, worth: f64, fights: u64, seed: u64) -> f64 {
    let won: f64 = (0..fights)
        .map(|i| match duel(ship, crew, yardstick, worth, seed.wrapping_add(i * 7919)).winner {
            Some(0) => 1.0,
            None => 0.5,
            _ => 0.0,
        })
        .sum();
    won / fights as f64
}

/// How many one-seaters make an even fight with this ship and crew.
pub fn strength(ship: &SystemsSpec, crew: usize, yardstick: &SystemsSpec, fights: u64, seed: u64) -> f64 {
    let (mut low, mut high) = (0.3, 7.7);
    for _ in 0..8 {
        let mid = (low + high) / 2.0;
        if win_share(ship, crew, yardstick, mid, fights, seed) > 0.5 {
            low = mid;
        } else {
            high = mid;
        }
    }
    (low + high) / 2.0
}
