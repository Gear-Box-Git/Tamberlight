//! How the computer's fighters use the ground: cover, falling back, going forward, giving up, and
//! what they call out to each other. All of it comes from what they saw or heard.

use super::*;
use rand::RngCore;

/// Rays sent out to look for something to hide behind, and how far, metres.
const LOOKS: u32 = 16;
const FAR: f64 = 14.0;
/// Something to hide behind may be this thick.
const THICK: f64 = 3.2;
/// How far from the thing they stand, metres.
const OFF: f64 = 0.6;
/// They go no further from their post than this.
const LEASH: f64 = 45.0;
/// Those within this many metres hear a robber call. Guards have radios.
const CALL: (f64, f64) = (60.0, 150.0);
/// Ticks between two things one of them says.
const SAY_AGAIN: u64 = 3 * SECOND;

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Way {
    /// Nothing to hide behind has been found.
    #[default]
    Open,
    Going,
    Hid,
    /// Up or round the side, to shoot.
    Out,
}

#[derive(Clone, Copy, Debug)]
pub struct Cover {
    pub at: Pose,
    /// From there to where they shoot from. Nothing means that they stand up and shoot over it.
    pub out: DVec3,
}

#[derive(Clone, Copy, Debug, Default)]
pub struct Plan {
    pub way: Way,
    /// When this way ends.
    pub until: Tick,
    pub cover: Option<Cover>,
    pub look_again: Tick,
    /// A place they could not get to.
    pub bad: Option<Pose>,
    /// Hit or nearly so: their hands shake until then.
    pub rattled: Tick,
    pub said: Tick,
    /// Which side of someone their first shots go.
    pub off: (f64, f64),
}

#[derive(Clone, Copy, PartialEq)]
enum Wish {
    Near,
    Back,
    Forward,
}

impl Fight {
    /// Somewhere to be that whoever is at `foe` cannot shoot at, but from where they can be shot at.
    fn find_cover(&self, h: &Here, who: AccountId, foe: &Pose, wish: Wish) -> Option<Cover> {
        let around = h.around;
        let me = &self.fighters[&who];
        let mind = me.mind.as_ref()?;
        let frame = around.open_frame(&me.foot.pose());
        let my = around.pose_in(&Pose { rot: me.foot.basis, ..me.foot.pose() }, frame)?;
        let foe = around.pose_in(foe, frame)?;
        let home = around.pose_in(&mind.home, frame)?;
        let up = my.rot * DVec3::Y;
        let eye = foe.pos + up * 1.55;
        let taken: Vec<DVec3> = self.fighters.iter().filter(|(a, _)| **a != who)
            .filter_map(|(_, f)| f.mind.as_ref()?.plan.cover).filter_map(|c| around.pose_in(&c.at, frame)).map(|p| p.pos).chain(mind.plan.bad.and_then(|b| around.pose_in(&b, frame)).map(|p| p.pos)).collect();
        let want = me.stats.map_or(20.0, |s| s.near).clamp(10.0, 28.0);
        let mut best: Option<(f64, Cover)> = None;
        for i in 0..LOOKS {
            let dir = my.rot * DQuat::from_rotation_y(f64::from(i) / f64::from(LOOKS) * std::f64::consts::TAU) * DVec3::NEG_Z;
            let low = my.pos + up * 0.5;
            let Some(hit) = around.struck(frame, low, dir * FAR) else { continue };
            let met = low + dir * FAR * hit.part;
            // The side of it that faces away from them.
            let away = (met - foe.pos).reject_from_normalized(up).normalize_or(dir);
            let start = met + away * THICK;
            let Some(back) = around.struck(frame, start, -away * THICK).filter(|s| s.part > 0.02 && s.normal.dot(away) > 0.3) else { continue };
            let spot = start - away * (THICK * back.part - OFF);
            let Some(floor) = around.struck(frame, spot + up * 0.6, -up * 2.4).filter(|s| s.part > 0.0 && s.normal.dot(up) > 0.7) else { continue };
            let at = spot + up * (0.6 - 2.4 * floor.part);
            let (walk, gap) = (at.distance(my.pos), at.distance(foe.pos));
            if gap < 5.0 || at.distance(home.pos) > LEASH || taken.iter().any(|t| t.distance(at) < 1.3) {
                continue;
            }
            let worth = walk + match wish {
                Wish::Near => (gap - want).abs() * 0.3,
                Wish::Back => -gap * 0.8,
                Wish::Forward => gap * 0.8,
            };
            if best.as_ref().is_some_and(|b| worth >= b.0) || wish == Wish::Forward && gap > my.pos.distance(foe.pos) - 2.0 {
                continue;
            }
            if around.struck(frame, at + up * 0.95, -away * 1.5).is_none() {
                continue; // too low even to crouch behind
            }
            let aside = away.cross(up) * 1.1;
            let round = |out: &DVec3| around.clear(frame, at + *out + up * 1.4, eye) && around.clear(frame, at + up * 0.8, at + *out + up * 0.8);
            let out = if around.clear(frame, at + up * 1.6, eye) { Some(DVec3::ZERO) } else { [aside, -aside].into_iter().find(round) };
            let Some(out) = out.or((wish == Wish::Back).then_some(aside)) else { continue };
            let worth = worth + if around.clear(frame, low, at + up * 0.5) { 0.0 } else { 5.0 };
            if best.as_ref().is_none_or(|b| worth < b.0) {
                best = Some((worth, Cover { at: Pose { pos: at, ..my }, out }));
            }
        }
        best.map(|b| b.1)
    }

    /// What to do about the one they are after. Called a few times a second.
    pub(super) fn tactics(&mut self, h: &mut Here, who: AccountId) {
        let tick = h.tick();
        let me = &self.fighters[&who];
        let (m, id) = (me.mind.as_ref().expect("asked of the computer's people"), me.id);
        let side = self.data.kinds[&m.kind].side;
        let (Some(last), false) = (m.last, side == Side::Folk) else { return };
        let here = me.foot.pose();
        let far = apart(h.around, &here, &last);
        let health = me.body.health();
        let hurt = me.body.blood < 0.75 || health[0].min(health[1]) < 0.55;
        let friends = self.friends(h.around, who, 40.0).count();
        let loading = me.kit.guns.first().is_some_and(gun::Gun::reloading);
        let (plan, seen, in_sight) = (m.plan, m.seen, m.in_sight);
        let at_cover = plan.cover.is_some_and(|c| apart(h.around, &here, &c.at) < 0.8);
        let bleeds = me.body.bleed_rate() > 0.0 && me.kit.dressings > 0 && me.doing.is_none();
        let busy = loading || me.doing.is_some();
        let mut dice = |from: f64, to: f64| Tick(tick.0 + ((from + (to - from) * f64::from(self.rng.next_u32() % 1000) / 1000.0) * f64::from(TICK_HZ)) as u64);
        let (short, long, look, soon) = (dice(0.7, 2.0), dice(1.6, 3.2), dice(1.2, 2.0), dice(0.3, 0.9));
        // Alone, badly hurt and looked in the eye: that is enough for a robber.
        if side == Side::Outlaw && hurt && friends == 0 && in_sight && far < 18.0 && self.rng.next_u32().is_multiple_of(8) {
            self.shout(tick, who, Shout::GiveUp, true);
            let f = self.fighters.get_mut(&who).expect("just seen");
            f.given_up = true;
            f.draw(&self.cat, None);
            return;
        }
        let mut next = plan;
        let mut say = None;
        match plan.way {
            Way::Open if tick >= plan.look_again => {
                next.look_again = look;
                let lost = !in_sight && tick.0 - seen.0 > 2 * SECOND;
                let wish = if hurt { Wish::Back } else if lost { Wish::Forward } else { Wish::Near };
                if let Some(c) = self.find_cover(h, who, &last, wish) {
                    (next.cover, next.way, next.until) = (Some(c), Way::Going, Tick(tick.0 + 6 * SECOND));
                    say = [None, Some(Shout::Back), Some(Shout::Forward)][wish as usize];
                }
            }
            Way::Open => {}
            Way::Going if at_cover => (next.way, next.until) = (Way::Hid, soon),
            Way::Going if tick > plan.until => (next.way, next.cover, next.bad) = (Way::Open, None, plan.cover.map(|c| c.at)),
            Way::Going => {}
            // Seen while crouched there: someone has come round.
            Way::Hid if in_sight && at_cover && tick.0 > plan.until.0.saturating_sub(10) && self.fighters[&who].foot.height < 1.4 => {
                (next.way, next.cover, next.look_again) = (Way::Open, None, tick);
            }
            Way::Hid if bleeds && hurt => {
                let _ = self.treat(h, who, id);
            }
            Way::Hid if !busy && tick >= plan.until => (next.way, next.until) = (Way::Out, long),
            Way::Hid => {}
            Way::Out if loading || tick >= plan.until => {
                (next.way, next.until) = (Way::Hid, short);
                if loading {
                    say = Some(Shout::Loading);
                }
                // Nobody there any more: one goes to look while the others watch.
                let lost = !in_sight && tick.0 - seen.0 > 4 * SECOND;
                if !loading && (hurt || lost && self.rng.next_u32().is_multiple_of(2)) {
                    (next.way, next.cover, next.look_again) = (Way::Open, None, tick);
                }
            }
            Way::Out => {}
        }
        self.fighters.get_mut(&who).and_then(|f| f.mind.as_mut()).expect("just seen").plan = next;
        if let Some(what) = say.filter(|_| friends > 0) {
            self.shout(tick, who, what, false);
        }
    }

    /// Others of the same side near them who can fight.
    pub(super) fn friends<'a>(&'a self, around: &'a Around, who: AccountId, within: f64) -> impl Iterator<Item = (AccountId, &'a Fighter)> + 'a {
        let side = self.side(who);
        let here = self.fighters[&who].foot.pose();
        let same = move |a: &AccountId, f: &Fighter| *a != who && f.able(around.tick) && f.mind.as_ref().is_some_and(|m| Some(self.data.kinds[&m.kind].side) == side);
        self.fighters.iter().filter(move |(a, f)| same(a, f) && apart(around, &f.foot.pose(), &here) < within).map(|(a, f)| (*a, f))
    }

    /// They have just seen someone to fight, and tell the others where.
    pub(super) fn call(&mut self, h: &Here, who: AccountId, foe: AccountId, at: Pose) {
        let tick = h.tick();
        let side = self.side(who);
        if side == Some(Side::Folk) {
            return;
        }
        let within = if side == Some(Side::Law) { CALL.1 } else { CALL.0 };
        let hear: Vec<_> = self.friends(h.around, who, within).filter(|(_, f)| f.mind.as_ref().is_some_and(|m| m.foe.is_none() && !f.kit.guns.is_empty())).map(|(a, _)| a).collect();
        for a in hear {
            let off = self.off();
            let m = self.fighters.get_mut(&a).and_then(|f| f.mind.as_mut()).expect("just seen");
            (m.foe, m.since, m.seen, m.last, m.in_sight) = (Some(foe), tick, tick, Some(at), false);
            m.plan = Plan { off, said: m.plan.said, ..Plan::default() };
        }
        self.shout(tick, who, Shout::Found, false);
    }

    /// Which side of someone the first shots go.
    pub(super) fn off(&mut self) -> (f64, f64) {
        let r = f64::from(self.rng.next_u32() % 1000) / 1000.0;
        (if self.rng.next_u32().is_multiple_of(2) { 1.0 } else { -1.0 }, r * 1.4 - 0.4)
    }

    pub(super) fn shout(&mut self, tick: Tick, who: AccountId, what: Shout, anyway: bool) {
        let Some(f) = self.fighters.get_mut(&who) else { return };
        let (id, Some(m)) = (f.id, f.mind.as_mut()) else { return };
        if anyway || tick.0 >= m.plan.said.0 + SAY_AGAIN || m.plan.said.0 == 0 {
            m.plan.said = tick;
            self.say.push(Say::Near(id, None, GameEvent::Fight(FightEvent::Shout { who: id, what })));
        }
    }

    /// One of them was hit: it spoils their aim, and they get down and turn to whoever did it.
    pub(super) fn minds_a_hit(&mut self, around: &Around, on: AccountId, by: Option<AccountId>) {
        let tick = around.tick;
        let sides = (self.side(on), by.and_then(|b| self.side(b)));
        if !matches!(sides.0, Some(Side::Law | Side::Outlaw)) || !self.fighters[&on].able(tick) {
            return;
        }
        let off = self.off();
        let from = by.filter(|b| *b != on && sides.0 != sides.1).and_then(|b| Some((b, self.fighters.get(&b)?.foot.pose())));
        let m = self.fighters.get_mut(&on).and_then(|f| f.mind.as_mut()).expect("has a side");
        m.plan.rattled = Tick(tick.0 + SECOND + SECOND / 3);
        match m.plan.way {
            Way::Out => m.plan.until = tick,
            Way::Open => m.plan.look_again = tick,
            _ => {}
        }
        if let (None, Some((by, at))) = (m.foe, from) {
            (m.foe, m.since, m.seen, m.last) = (Some(by), tick, tick, Some(at));
            m.plan.off = off;
        }
        self.shout(tick, on, Shout::Hurt, false);
    }

    /// Those with their hands up go back to what they were doing once nobody is there to take them in.
    pub(super) fn take_heart(&mut self, h: &Here) {
        let players: Vec<Pose> = self.fighters.values().filter(|f| !f.is_npc() && f.online).map(|f| f.foot.pose()).collect();
        for f in self.fighters.values_mut().filter(|f| f.given_up) {
            let here = f.foot.pose();
            let Some(m) = f.mind.as_mut() else { continue };
            if matches!(m.of, npc::Of::Post(_)) && !players.iter().any(|p| apart(h.around, p, &here) < 60.0) {
                f.given_up = false;
                (m.foe, m.plan) = (None, Plan::default());
            }
        }
    }
}
