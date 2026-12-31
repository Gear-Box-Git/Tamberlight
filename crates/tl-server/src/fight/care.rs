//! Staying alive: dressings, help from others, air, beds, dying and waking up.

use super::*;
use fighter::{Bed, Doing};
use tl_body::Grade;
use tl_core::fight::Work;

/// Seconds to seal a suit by hand.
const PATCH: f64 = 3.0;
/// The dead who were nobody's player lie this long.
const LIES: u64 = 60 * SECOND;
/// Seconds in which a torn suit loses all its air, and in which a pack fills in good air.
const LEAK: f64 = 90.0;
const FILL: f64 = 20.0;
/// Harm to the chest each second without air, or in thin or bad air.
const CHOKE: f64 = 8.0;
const THIN: f64 = 1.0;
/// Someone hurt this lately before dying was killed by whoever did it.
const ANSWERS: u64 = 300 * SECOND;

impl Fight {
    pub(super) fn treat(&mut self, h: &mut Here, who: AccountId, on: EntityId) -> Result<(), Refusal> {
        let on = self.in_reach(h, who, on)?;
        let b = &self.fighters[&on].body;
        let (work, seconds) = if b.bleed_rate() > 0.0 {
            if self.fighters[&who].kit.dressings == 0 {
                return Err(Refusal::Gone);
            }
            (Work::Dressing, self.body.dress)
        } else if on != who && matches!(b.life, Life::Down { .. } | Life::Out { .. }) {
            (Work::HelpingUp, self.body.revive)
        } else {
            return Err(Refusal::Invalid);
        };
        self.start(who, on, work, seconds);
        Ok(())
    }

    pub(super) fn patch(&mut self, h: &mut Here, who: AccountId, on: EntityId) -> Result<(), Refusal> {
        let on = self.in_reach(h, who, on)?;
        if !self.fighters[&on].torn {
            return Err(Refusal::Invalid);
        }
        self.start(who, on, Work::PatchingSuit, PATCH);
        Ok(())
    }

    pub(super) fn in_reach(&self, h: &Here, who: AccountId, on: EntityId) -> Result<AccountId, Refusal> {
        let on = self.who(on)?;
        let (a, b) = (self.fighters.get(&who).ok_or(Refusal::Gone)?, &self.fighters[&on]);
        if apart(h.around, &a.foot.pose(), &b.foot.pose()) > REACH { Err(Refusal::TooFar) } else { Ok(on) }
    }

    pub(super) fn start(&mut self, who: AccountId, on: AccountId, work: Work, seconds: f64) {
        let Some(f) = self.fighters.get_mut(&who) else { return };
        f.draw(&self.cat, None);
        f.doing = Some(Doing { work, on, left: seconds });
        self.me(who, FightEvent::Doing { work: Some(work), seconds: seconds as f32 });
    }

    /// Time passes for every body.
    pub(super) fn live(&mut self, h: &mut Here) {
        let tick = h.tick();
        let all: Vec<_> = self.fighters.keys().copied().collect();
        for who in all {
            self.go_on(h, who);
            let Some(f) = self.fighters.get_mut(&who) else { continue };
            if f.body.is_dead() {
                self.after_death(h, who);
                continue;
            }
            if (tick.0 + f.id.0).is_multiple_of(10) {
                f.outside = air_at(h.around, &f.foot);
            }
            if let Some(grade) = f.resting {
                f.body.rest(&self.body, grade, TICK_DT);
            }
            let effort = f.body.symptoms(&self.body).breath;
            let choke = breathe(f, &self.data, effort);
            let mut then = f.body.step(&self.body, TICK_DT);
            if choke > 0.0 && then != Some(Hurt::Died) {
                let worse = f.body.harm_by(&self.body, Limb::Chest, choke * TICK_DT, 0.0, Cause::Air);
                then = Some(worse).filter(|w| *w != Hurt::Harmed).or(then);
            }
            match then {
                Some(Hurt::WentDown) => self.falls(who),
                Some(Hurt::Woke) => f.up_at = Tick(tick.0 + GET_UP),
                Some(Hurt::Died) => {
                    // Whoever left them to bleed answers for it.
                    if let Some((by, _)) = f.hurt_by.filter(|(_, at)| tick.0 - at.0 < ANSWERS) {
                        self.judge(h, by, who, true, true);
                    }
                    self.dies(h, who);
                }
                _ => {}
            }
        }
    }

    /// Carries on with whatever someone is busy with, and finishes it.
    fn go_on(&mut self, h: &mut Here, who: AccountId) {
        let tick = h.tick();
        let Some(f) = self.fighters.get(&who) else { return };
        let Some(mut d) = f.doing else { return };
        let near = self.fighters.get(&d.on).is_some_and(|o| apart(h.around, &f.foot.pose(), &o.foot.pose()) < REACH + 0.3);
        // Walking off to do something else ends it.
        let still = (f.foot.vel - f.foot.floor_vel).length() < 1.0;
        if !near || !still || !f.able(tick) {
            return self.stop_doing(who);
        }
        d.left -= TICK_DT * if d.work == Work::Digging { 1.0 } else { 1.0 / f.body.symptoms(&self.body).slow_hands };
        self.fighters.get_mut(&who).expect("just seen").doing = Some(d);
        if d.left > 0.0 {
            return;
        }
        self.stop_doing(who);
        match d.work {
            Work::Dressing => {
                let me = self.fighters.get_mut(&who).expect("just seen");
                if me.kit.dressings == 0 {
                    return;
                }
                me.kit.dressings -= 1;
                me.untold = true;
                let on = self.fighters.get_mut(&d.on).expect("near");
                if let Some(worst) = on.body.worst_wound() {
                    on.body.dress(worst);
                }
                // One dressing for each wound, until none bleed. Then help them up.
                let on = on.id;
                let _ = self.treat(h, who, on);
            }
            Work::HelpingUp => {
                let on = self.fighters.get_mut(&d.on).expect("near");
                if on.body.revive(&self.body) {
                    on.up_at = Tick(tick.0 + GET_UP);
                }
            }
            Work::PatchingSuit => self.fighters.get_mut(&d.on).expect("near").torn = false,
            Work::Digging | Work::Mending | Work::Cooking => self.labour_done(h, who, d.work),
        }
    }

    fn stop_doing(&mut self, who: AccountId) {
        if let Some(f) = self.fighters.get_mut(&who) {
            f.doing = None;
            self.me(who, FightEvent::Doing { work: None, seconds: 0.0 });
        }
    }

    // Beds

    pub(super) fn rest(&mut self, h: &mut Here, who: AccountId, target: EntityId, point: &str) -> Result<(), Refusal> {
        let i = self.at_point(h, who, target, point)?;
        let place = scene()[i].name;
        let bed = self.data.beds.iter().find(|b| b.place == place && b.point == point).ok_or(Refusal::Invalid)?;
        let grade = bed.grade;
        let f = self.fighters.get_mut(&who).expect("at the point");
        f.draw(&self.cat, None);
        f.resting = Some(grade);
        f.bed = Some(Bed { place: place.into(), nth: nth(i), point: point.into() });
        Ok(())
    }

    /// Checks that someone stands at a point of a building, and says which building.
    pub(super) fn at_point(&self, h: &Here, who: AccountId, target: EntityId, point: &str) -> Result<usize, Refusal> {
        let i = h.buildings.iter().position(|b| *b == target).ok_or(Refusal::Invalid)?;
        let built = &scene()[i];
        let p = built.place.point(point).ok_or(Refusal::Invalid)?;
        let me = self.fighters.get(&who).ok_or(Refusal::Gone)?;
        if apart(h.around, &me.foot.pose(), &built.out(p.at, DQuat::IDENTITY)) > p.radius + 0.7 { Err(Refusal::TooFar) } else { Ok(i) }
    }

    // Dying

    /// The body has died: the pack stays where it falls and everything is saved at once.
    pub(super) fn dies(&mut self, h: &mut Here, who: AccountId) {
        self.falls(who);
        let tick = h.tick();
        let Some(f) = self.fighters.get_mut(&who) else { return };
        if f.died_at.replace(tick).is_some() {
            return;
        }
        let by = f.hurt_by.and_then(|(by, _)| self.fighters.get(&by)).map(|b| b.id);
        let f = self.fighters.get_mut(&who).expect("just seen");
        let pack = f.kit.die();
        let left = Remains { entity: h.new_id(), owner: who, name: f.name.clone(), pose: f.foot.pose(), since: h.now, pack };
        f.untold = true;
        if f.is_npc() {
            if !left.pack.is_empty() {
                self.remains.push(left);
            }
            return;
        }
        let mut records = vec![fighter_record(who, f)];
        if !left.pack.is_empty() {
            records.push(remains_record(&left));
            self.remains.push(left);
        }
        if let Err(e) = h.books.commit(Batch { tx: TxId(rand::random()), entries: Vec::new(), records }) {
            // It stands in memory. The next save tries the person again, and a server killed
            // before then goes back to before the death.
            log("a death", e);
        }
        let wait = self.bed_for(h, who).2;
        self.me(who, FightEvent::Died { by, wakes_in: wait as f32 });
    }

    fn after_death(&mut self, h: &mut Here, who: AccountId) {
        let tick = h.tick();
        let f = &self.fighters[&who];
        let since = tick.0 - f.died_at.unwrap_or(tick).0;
        if f.is_npc() {
            if since > LIES {
                self.leaves(h, who);
            }
            return;
        }
        let (pose, name, wait, grade) = self.bed_for(h, who);
        // Nobody wakes while they are away.
        if !f.online || since < (wait * f64::from(TICK_HZ)) as u64 {
            return;
        }
        let f = self.fighters.get_mut(&who).expect("just seen");
        f.wake(&self.body, grade);
        self.moves.push((who, pose));
        self.me(who, FightEvent::Woke { place: name });
        let record = fighter_record(who, &self.fighters[&who]);
        if let Err(e) = h.books.commit(Batch { tx: TxId(rand::random()), entries: Vec::new(), records: vec![record] }) {
            log("waking", e);
        }
    }

    /// Where they wake: the bed they chose if it reaches this far, else the best that does, else
    /// home, whatever the distance.
    fn bed_for(&self, h: &Here, who: AccountId) -> (Pose, String, f64, Grade) {
        let f = &self.fighters[&who];
        let here = outside(h.around, &f.foot.pose());
        let all = scene().iter().enumerate().flat_map(|(i, b)| self.data.beds.iter().filter(|p| p.place == b.name).map(move |p| (i, b, p)));
        let mine = |(i, _, p): &(usize, &tl_sim::Built, &data::BedPoint)| f.bed.as_ref().is_some_and(|b| b.place == p.place && b.point == p.point && b.nth == nth(*i));
        // Other people's flats are not open to them.
        let open = all.filter(|x| mine(x) || x.2.grade > Grade::Cot || nth(x.0) == f.home);
        let open: Vec<_> = open.map(|x| (apart(h.around, &here, &x.1.pose), x)).collect();
        let reached = || open.iter().filter(|(far, x)| *far < self.body.bed(x.2.grade).reach);
        let best = reached().find(|(_, x)| mine(x));
        let best = best.or_else(|| reached().max_by(|a, b| a.1 .2.grade.cmp(&b.1 .2.grade).then(b.0.total_cmp(&a.0))));
        let (_, (_, built, bed)) = best.or_else(|| open.iter().find(|(_, x)| x.2.grade == Grade::Cot)).expect("everyone has a flat");
        let p = built.place.point(&bed.point).expect("checked when loaded");
        (built.out(p.at, DQuat::from_rotation_y(p.yaw.to_radians())), bed.name.clone(), self.body.bed(bed.grade).wait, bed.grade)
    }
}

/// Which of the buildings of its own name this is.
fn nth(i: usize) -> usize {
    scene()[..i].iter().filter(|b| b.name == scene()[i].name).count()
}

/// The air round someone who has no helmet on.
fn air_at(around: &Around, foot: &FootState) -> Outside {
    let FrameId::Body(id) = foot.frame else {
        return if matches!(foot.frame, FrameId::Interior(_)) { Outside::Safe } else { Outside::None };
    };
    // Stations hold their air where they hold people down.
    let here = foot.centre();
    let indoors = scene().iter().filter(|b| b.pose.frame == foot.frame).any(|b| {
        let at = b.pose.rot.inverse() * (here - b.pose.pos);
        b.place.volumes("interior").any(|v| v.holds(at))
    });
    if indoors || around.in_collar(foot.frame, here) {
        return Outside::Safe;
    }
    let air = around.world.sample(&foot.pose(), around.tick).air_density;
    match air {
        a if a <= 0.0 => Outside::None,
        _ if id == body::HALE || air < 0.2 => Outside::Bad,
        _ if id == body::SILL || air < 0.8 => Outside::Thin,
        _ => Outside::Safe,
    }
}

/// Uses or fills the suit's air. Returns harm a second from having none.
fn breathe(f: &mut Fighter, data: &FightData, effort: f64) -> f64 {
    let suited = f.kit.worn.get(PieceSlot::Pressure).is_some() && f.kit.worn.get(PieceSlot::Helmet).is_some();
    if f.outside == Outside::Safe {
        f.air = (f.air + TICK_DT / FILL).min(1.0);
        return 0.0;
    }
    if suited {
        let litres = if f.hold.holding { tl_gear::hold::AIR_HELD } else { tl_gear::hold::AIR_CALM } * effort;
        let leak = if f.torn { 1.0 / LEAK } else { 0.0 };
        f.air = (f.air - TICK_DT * (litres / data.air + leak)).max(0.0);
        if f.air > 0.0 {
            return 0.0;
        }
    }
    if f.outside == Outside::Thin { THIN } else { CHOKE }
}
