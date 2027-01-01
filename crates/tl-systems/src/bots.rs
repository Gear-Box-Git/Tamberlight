//! People run by the computer, for pirates and for simulated battles. They use the same orders,
//! seats and walking distances as players, so they are no better at mending than a person could be.

use crate::{
    crew::{fix_first, Fix},
    *,
};
use tl_core::EntityId;

/// Seconds one takes to notice trouble aboard and get going.
const NOTICE: f64 = 1.5;
const WALK: f64 = 2.5;

#[derive(Clone, Debug)]
struct Bot {
    id: EntityId,
    seat: usize,
    hp: f64,
    /// Seconds until they reach the room, and the job there.
    walking: Option<(f64, usize, Job)>,
    notice: f64,
}

/// Everybody aboard one ship. Flying and shooting are up to the caller; this keeps the ship going.
#[derive(Clone, Debug)]
pub struct Crew(Vec<Bot>);

impl Crew {
    /// Puts people in the first seats in the spec's order, each at a turret if there is one to work.
    /// Stops when the seats run out. Those seats must be empty.
    pub fn board(sys: &mut Systems, spec: &SystemsSpec, ids: impl IntoIterator<Item = EntityId>) -> Self {
        let mut bots = Vec::new();
        for (seat, id) in (0..spec.seats.len()).zip(ids) {
            sys.board(id, spec.seats[seat].room);
            order(sys, spec, id, Order::Sit(seat)).expect("empty seat");
            take_turret(sys, spec, id);
            bots.push(Bot { id, seat, hp: 100.0, walking: None, notice: NOTICE });
        }
        Self(bots)
    }

    pub fn ids(&self) -> impl Iterator<Item = EntityId> + '_ {
        self.0.iter().map(|b| b.id)
    }

    pub fn alive(&self) -> bool {
        self.0.iter().any(|b| b.hp > 0.0)
    }

    /// Call with everything [`step`] and [`hit`] report.
    pub fn hurt(&mut self, events: &[Event]) {
        for e in events {
            if let Event::PersonHit { who, damage } = e {
                if let Some(b) = self.0.iter_mut().find(|b| b.id == *who) {
                    // Suits and seats take some of it.
                    b.hp -= damage * 0.6;
                }
            }
        }
    }

    /// What they do about the state of the ship. Call after [`step`], with the same `dt`.
    pub fn step(&mut self, sys: &mut Systems, spec: &SystemsSpec, dt: f64) {
        self.work(sys, spec, dt, false);
    }

    /// The same for people who have had enough: they see to fire and to a reactor about to go, and leave
    /// everything else as it is.
    pub fn lie_low(&mut self, sys: &mut Systems, spec: &SystemsSpec, dt: f64) {
        let drop: Vec<_> = sys.people.iter().filter(|p| p.task().is_some_and(|(j, _)| !urgent(j))).map(|p| p.id).collect();
        for id in drop.into_iter().filter(|id| self.0.iter().any(|b| b.id == *id)) {
            let _ = order(sys, spec, id, Order::Stop);
        }
        self.0.iter_mut().filter(|b| b.walking.is_some_and(|w| !urgent(w.2))).for_each(|b| b.walking = None);
        self.work(sys, spec, dt, true);
    }

    fn work(&mut self, sys: &mut Systems, spec: &SystemsSpec, dt: f64, low: bool) {
        let dead = sys.status(spec) != Status::Working;
        for b in 0..self.0.len() {
            let Bot { id, seat, .. } = self.0[b];
            self.0[b].notice -= dt;
            let Some(room) = sys.person(id).map(|p| p.room) else { continue };
            // Everybody fights in a sealed helmet, so only the fire itself hurts.
            self.0[b].hp -= sys.hazard(room).fire * 5.0 * dt;
            if self.0[b].hp <= 0.0 {
                // The job they were on their way to is free for somebody else.
                self.0[b].walking = None;
                if let Some(p) = sys.person_mut(id) {
                    p.able = false;
                }
                continue;
            }
            let engineer = spec.seats[seat].role == Role::Engineer;
            if engineer {
                balance_power(sys, spec, id, dt);
            }
            // The engineer goes to trouble. Others leave their seats only when the ship is dead.
            self.mend(sys, spec, b, engineer || dead, low, dt);
        }
    }

    fn mend(&mut self, sys: &mut Systems, spec: &SystemsSpec, b: usize, may_leave: bool, low: bool, dt: f64) {
        let id = self.0[b].id;
        if let Some((left, room, job)) = self.0[b].walking {
            let left = left - dt;
            if left > 0.0 {
                self.0[b].walking = Some((left, room, job));
            } else {
                self.0[b].walking = None;
                sys.moved(id, room);
                let _ = order(sys, spec, id, Order::Stand);
                let _ = order(sys, spec, id, Order::Start(job));
            }
            return;
        }
        let me = sys.person(id).expect("aboard");
        if me.task().is_some() {
            return;
        }
        let (room, seated) = (me.room, me.seat().is_some());
        let taken = |f: &Fix| {
            sys.people.iter().any(|p| p.id != id && p.task().is_some_and(|(j, _)| j == f.job) && p.room == f.room)
                || self.0.iter().any(|o| o.id != id && o.walking.is_some_and(|w| w.2 == f.job && w.1 == f.room))
        };
        let fix = if may_leave && self.0[b].notice <= 0.0 {
            fix_first(sys, spec, room).into_iter().find(|f| f.urgency >= 28.0 && (!low || urgent(f.job)) && !taken(f))
        } else {
            None
        };
        match fix {
            Some(f) => {
                self.0[b].notice = NOTICE;
                // Within reach of the engineer's seat.
                if f.room == room && order(sys, spec, id, Order::Start(f.job)).is_ok() {
                    return;
                }
                // Getting up, and through the doors.
                let time = f.distance / WALK + if seated { 1.0 } else { 0.0 };
                self.0[b].walking = Some((time, f.room, f.job));
                let _ = order(sys, spec, id, Order::Stand);
            }
            None if !seated => {
                let seat = self.0[b].seat;
                let home = spec.seats[seat].room;
                if home == room {
                    let _ = order(sys, spec, id, Order::Sit(seat));
                    take_turret(sys, spec, id);
                } else {
                    // Walking back is not a job, so it is timed as time to notice.
                    self.0[b].notice = spec.walk(room, home).unwrap_or(0.0) / WALK;
                    sys.moved(id, home);
                }
            }
            None => {}
        }
    }
}

fn urgent(job: Job) -> bool {
    matches!(job, Job::Extinguish | Job::StopReactor)
}

fn balance_power(sys: &mut Systems, spec: &SystemsSpec, id: EntityId, dt: f64) {
    let sides = sys.shield.sides.clone();
    let order_by = |a: &usize, b: &usize| sides[*a].total_cmp(&sides[*b]);
    let low = (0..sides.len()).filter(|&i| sys.shield.down[i] <= 0.0).min_by(order_by);
    let high = (0..sides.len()).max_by(order_by);
    let _ = order(sys, spec, id, Order::FocusShield(low));
    if let (Some(low), Some(high)) = (low, high) {
        if sides[low] < spec.shield.strength * 0.5 && sides[high] > sides[low] + 20.0 {
            let amount = 200.0 * dt;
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

fn take_turret(sys: &mut Systems, spec: &SystemsSpec, who: EntityId) {
    for h in 0..spec.hardpoints.len() {
        if order(sys, spec, who, Order::Turret(Some(h))).is_ok() {
            return;
        }
    }
}
