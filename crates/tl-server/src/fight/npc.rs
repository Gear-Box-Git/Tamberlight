//! The computer's people: guards, townsfolk and robbers. They walk, look and shoot with the same
//! rules as players, and only know what they could see or hear.

use super::*;
use fighter::Doing;
use rand::RngCore;
use tl_core::fight::Work;
use tl_sim::step_person;

/// Each thinks this often, in ticks. They act on it every tick.
const THINK: u64 = 6;
/// Radians a second they can turn.
const TURN: f64 = 5.0;
/// Lost from sight this long, someone is given up on.
const FORGET: u64 = 12 * SECOND;
/// Aim settles over about this long.
const SETTLE: f64 = 1.6;
const SPARE_MAGS: u32 = 3;

/// A place one of them holds, whoever fills it now.
pub struct Post {
    pub kind: String,
    pub key: String,
    pub name: String,
    pub pose: Pose,
    /// When the next one comes, once the last has gone.
    pub back: i64,
}

pub struct Mind {
    pub kind: String,
    pub post: usize,
    home: Pose,
    /// Who they are after, or running from.
    pub foe: Option<AccountId>,
    /// When they first saw this foe, and last.
    since: Tick,
    seen: Tick,
    /// Where they last saw them.
    last: Option<Pose>,
    in_sight: bool,
    goal: Option<Pose>,
    /// Their next idle walk or change of side.
    next: Tick,
    side: f64,
    stuck: u32,
}

pub fn posts(h: &Here, data: &FightData) -> Vec<Post> {
    let mut out: Vec<Post> = Vec::new();
    let mut used: BTreeMap<&str, usize> = BTreeMap::new();
    for g in &data.groups {
        let kind = &data.kinds[&g.kind];
        for built in scene().iter().filter(|b| b.name == g.place) {
            let spots = g.spots.iter().filter_map(|s| built.place.spawn(s)).map(|s| built.out(s.at + DVec3::Y * 0.05, s.rot()));
            let camp = g.camp.iter().filter_map(|(x, z)| {
                // From well above, down to the land.
                let high = built.out(DVec3::new(*x, 300.0, *z), DQuat::IDENTITY);
                let ground = tl_sim::ground_under(h.around.world, &high, h.tick())?;
                Some(Pose { pos: high.pos + DVec3::NEG_Y * (ground.height - 0.1), ..high })
            });
            for pose in spots.chain(camp).collect::<Vec<_>>() {
                let n = used.entry(&g.kind).or_default();
                let name = kind.names[*n % kind.names.len()].clone();
                *n += 1;
                out.push(Post { kind: g.kind.clone(), key: format!("{}.{}.{}", g.place, g.kind, *n), name, pose, back: 0 });
            }
        }
    }
    out
}

impl Fight {
    /// Someone new takes every empty post whose time has come, unless a player would see it happen.
    pub(super) fn fill_posts(&mut self, h: &mut Here) {
        for i in 0..self.posts.len() {
            let who = npc_account(&self.posts[i].key);
            if self.posts[i].back > h.now || self.fighters.contains_key(&who) {
                continue;
            }
            let pose = self.posts[i].pose;
            let near = |f: &Fighter| !f.is_npc() && apart(h.around, &f.foot.pose(), &pose) < 60.0;
            if self.posts[i].back > 0 && self.fighters.values().any(near) {
                continue;
            }
            let p = &self.posts[i];
            let spec = &self.data.kinds[&p.kind];
            let mut kit = Kit { dressings: 1, ..Kit::default() };
            if let Some((maker, weight)) = spec.armour {
                kit.dress(&self.cat, maker, weight, &PieceSlot::ALL);
            }
            if let Some(gun) = &spec.gun {
                kit.arm(&self.cat, gun, SPARE_MAGS);
            }
            let mut foot = FootState::new(pose.frame, pose.pos, DVec3::Y, 0.0);
            foot.basis = pose.rot;
            let saved = SavedFighter { kit, air: 1.0, ..SavedFighter::default() };
            let mut f = Fighter::new(h.new_id(), p.name.clone(), foot, saved);
            let tick = h.tick();
            f.mind = Some(Box::new(Mind {
                kind: p.kind.clone(),
                post: i,
                home: pose,
                foe: None,
                since: tick,
                seen: tick,
                last: None,
                in_sight: false,
                goal: None,
                next: tick,
                side: 1.0,
                stuck: 0,
            }));
            self.fighters.insert(who, f);
        }
    }

    /// One of them is gone for good: dead, or taken in.
    pub(super) fn leaves(&mut self, h: &Here, who: AccountId) {
        let Some(mind) = self.fighters.remove(&who).and_then(|f| f.mind) else { return };
        self.posts[mind.post].back = h.now + self.data.kinds[&mind.kind].back;
    }

    pub(super) fn think(&mut self, h: &mut Here) {
        let tick = h.tick();
        let theirs: Vec<_> = self.fighters.iter().filter(|(_, f)| f.is_npc()).map(|(a, f)| (*a, f.id)).collect();
        for (who, id) in theirs {
            if self.fighters[&who].able(tick) {
                if (tick.0 + id.0).is_multiple_of(THINK) {
                    self.decide(h, who);
                }
                self.act(h, who);
            }
            let f = self.fighters.get_mut(&who).expect("listed");
            if !f.able(tick) {
                f.input = still(&f.foot);
            }
            let s = f.body.symptoms(&self.body);
            f.foot.speed_scale = if f.able(tick) { s.speed } else { 0.0 };
            // Most stand still most of the time, and need no more than a look at the floor now and then.
            let idle = f.foot.grounded && f.input.move_dir == DVec3::ZERO && f.foot.vel.length() < 0.01 && f.input.yaw == f.foot.last_input_yaw && f.input.pitch == f.foot.last_input_pitch;
            if idle && !(tick.0 + id.0).is_multiple_of(10) {
                f.foot.landed_at = 0.0;
                continue;
            }
            let input = f.input;
            step_person(&mut f.foot, &input, h.around);
        }
    }

    /// Whom to mind, and where to go.
    fn decide(&mut self, h: &mut Here, who: AccountId) {
        let tick = h.tick();
        let me = &self.fighters[&who];
        let mind = me.mind.as_ref().expect("asked of the computer's people");
        let spec = &self.data.kinds[&mind.kind];
        let side = spec.side;
        // Whom this side cares about.
        let minds = |a: &AccountId, f: &Fighter| {
            let theirs = f.mind.as_ref().map(|m| self.data.kinds[&m.kind].side);
            let bad = theirs == Some(Side::Outlaw) || self.law.book.is_outlaw(*a) || self.alarm.get(a).is_some_and(|t| *t > tick);
            *a != who && f.body.is_up() && f.online && !f.given_up && match side {
                Side::Law => bad,
                Side::Outlaw => theirs != Some(Side::Outlaw) && theirs != Some(Side::Folk) && self.law.prison.left(*a, h.now).is_none(),
                // Folk only run from whoever is shooting.
                Side::Folk => self.noises.iter().any(|n| n.by == *a) || mind.foe == Some(*a) && tick.0 - mind.seen.0 < FORGET / 2,
            }
        };
        let here = me.foot.pose();
        let facing = me.foot.view_rot() * DVec3::NEG_Z;
        let smoky = |a: DVec3, b: DVec3, frame: FrameId| self.smoke.iter().any(|s| s.frame == frame && near_line(s.pos, a, b) < s.radius);
        let blind = tick < me.blind;
        let mut best: Option<(f64, AccountId, Pose, bool)> = None;
        for (a, f) in self.fighters.iter().filter(|(a, f)| minds(a, f)) {
            let Some(p) = h.around.pose_in(&f.foot.pose(), here.frame) else { continue };
            let to = p.pos - here.pos;
            let far = to.length();
            let heard = self.noises.iter().any(|n| n.by == *a && apart(h.around, &n.at, &here) < n.reach);
            let known = mind.foe == Some(*a);
            // Behind them, only what is close or loud is noticed.
            let noticed = known || heard || (far < spec.sees && (facing.dot(to.normalize_or_zero()) > 0.3 || far < 4.0));
            if !noticed || (far > spec.sees * 1.5 && !heard) || (known && far > spec.sees * 3.0) {
                continue;
            }
            let least = far - if known { 8.0 } else { 0.0 };
            // Looking is slow, and whoever is further than the best so far cannot be better.
            if best.as_ref().is_some_and(|b| least >= b.0) {
                continue;
            }
            let sight = !blind && !smoky(here.pos, p.pos, here.frame) && in_view(h.around, &me.foot, &f.foot);
            if !sight && !heard && !known {
                continue;
            }
            let worth = least + if sight { 0.0 } else { 40.0 };
            if best.as_ref().is_none_or(|b| worth < b.0) {
                best = Some((worth, *a, f.foot.pose(), sight));
            }
        }
        // Someone lying hurt, for the medic, and someone to take in, for the guards.
        let down = |f: &Fighter| match f.body.life {
            Life::Down { .. } => true,
            Life::Out { .. } => side == Side::Law,
            _ => f.given_up && side == Side::Law,
        };
        let helps = mind.kind == "medic" || side == Side::Law;
        let helpless = self.fighters.iter().filter(|(a, f)| {
            let wanted = !f.is_npc() && self.law.book.sentence(**a) > 0;
            **a != who && down(f) && if side == Side::Law { wanted } else { !f.is_npc() }
        });
        let helpless = helpless.map(|(a, f)| (*a, f.id, f.foot.pose(), apart(h.around, &f.foot.pose(), &here)));
        let helpless = helpless.filter(|x| helps && x.3 < 40.0).min_by(|a, b| a.3.total_cmp(&b.3));

        let f = self.fighters.get_mut(&who).expect("just seen");
        let m = f.mind.as_mut().expect("just seen");
        match best {
            Some((_, foe, pose, sight)) => {
                if m.foe != Some(foe) {
                    (m.foe, m.since) = (Some(foe), tick);
                }
                m.in_sight = sight;
                if sight {
                    (m.seen, m.last) = (tick, Some(pose));
                } else if m.last.is_none() {
                    m.last = Some(pose);
                }
                if tick.0 - m.seen.0 > FORGET && !sight {
                    (m.foe, m.last) = (None, None);
                }
            }
            None => (m.foe, m.in_sight, m.last) = (None, false, None),
        }
        let armed = !f.kit.guns.is_empty();
        if (m.foe.is_some() && armed) != f.in_hand.is_some() {
            let gun = (m.foe.is_some() && armed).then_some(0);
            f.draw(&self.cat, gun);
        }
        let f = self.fighters.get_mut(&who).expect("just seen");
        let m = f.mind.as_mut().expect("just seen");
        if m.foe.is_some() {
            if tick >= m.next {
                m.side = if self.rng.next_u32().is_multiple_of(2) { 1.0 } else { -1.0 };
                m.next = Tick(tick.0 + SECOND + u64::from(self.rng.next_u32() % 60));
            }
            return;
        }
        if let Some((on, id, pose, far)) = helpless {
            m.goal = Some(pose);
            if far < REACH - 0.4 {
                m.goal = None;
                if side == Side::Law {
                    self.take_in(h, on);
                } else if f.doing.is_none() {
                    let _ = self.treat(h, who, id);
                }
            }
            return;
        }
        // Nothing going on: a few steps round their post now and then.
        if tick >= m.next {
            let r = |n: u32| f64::from(n % 1000) / 1000.0;
            let (turn, far) = (r(self.rng.next_u32()) * std::f64::consts::TAU, r(self.rng.next_u32()) * 2.5);
            m.goal = Some(Pose { pos: m.home.pos + m.home.rot * DVec3::new(turn.cos() * far, 0.0, turn.sin() * far), ..m.home });
            m.next = Tick(tick.0 + 5 * SECOND + u64::from(self.rng.next_u32() % 400));
        }
    }

    /// Turns, walks and shoots towards what was decided.
    fn act(&mut self, h: &Here, who: AccountId) {
        let tick = h.tick();
        let me = &self.fighters[&who];
        let m = me.mind.as_ref().expect("asked of the computer's people");
        let spec = &self.data.kinds[&m.kind];
        let eye = me.eye();
        let foe = m.foe.and_then(|a| self.fighters.get(&a)).filter(|_| m.in_sight);
        let mut input = still(&me.foot);
        let mut look = None;
        let mut goal = m.goal.filter(|_| m.foe.is_none());
        let since = (tick.0 - m.since.0) as f64 * TICK_DT;
        let busy = matches!(me.doing, Some(Doing { work: Work::Dressing | Work::HelpingUp, .. }));
        match (foe, spec.side) {
            (_, Side::Folk) if m.foe.is_some() => {
                // Away from the shooting, bent low.
                let from = m.last.and_then(|p| h.around.pose_in(&p, me.foot.frame)).map_or(DVec3::ZERO, |p| me.foot.pos - p.pos);
                let away = from.reject_from_normalized(me.foot.up()).normalize_or(DVec3::X);
                look = Some(away);
                goal = Some(Pose { pos: me.foot.pos + away * 5.0, ..me.foot.pose() });
                input.run = true;
            }
            (Some(foe), _) => {
                let p = h.around.pose_in(&Pose { pos: foe.foot.pos + foe.foot.up() * (foe.foot.height * 0.62), ..foe.foot.pose() }, me.foot.frame);
                if let Some(p) = p {
                    let to = p.pos - eye;
                    let far = to.length();
                    // Their aim wanders, widely at first. It is the same rule for every one of them.
                    let wide = spec.miss * (1.0 + 2.0 * (1.0 - since / SETTLE).max(0.0));
                    let t = tick.0 as f64 * TICK_DT + me.id.0 as f64;
                    let (right, up) = (wide * ((t * 1.3).sin() + 0.5 * (t * 3.7).cos()) / 1.2, wide * 0.6 * ((t * 1.9).cos() + 0.5 * (t * 2.9).sin()) / 1.2);
                    let side = to.cross(me.foot.up()).normalize_or(DVec3::X);
                    look = Some(to + (side * right.to_radians().tan() + me.foot.up() * up.to_radians().tan()) * far);
                    let on = (me.foot.view_rot() * DVec3::NEG_Z).angle_between(to).to_degrees() < 2.0 + 60.0 / far.max(4.0);
                    input.gun = if far > 8.0 { GunHold::Aiming } else { GunHold::Ready };
                    // Short bursts with a pause, and a fresh pull for guns that need one.
                    let beat = (tick.0 + me.id.0 * 7) % 42;
                    input.trigger = on && since > spec.react && beat < 14 && (beat % 7) < 5;
                    let reach = me.stats.map_or(20.0, |s| s.near);
                    let flat = to.reject_from_normalized(me.foot.up()).normalize_or_zero();
                    let want = if far > reach.min(28.0) { flat } else if far < 6.0 { -flat } else { DVec3::ZERO };
                    goal = Some(Pose { pos: me.foot.pos + (want + side * m.side * 0.6) * 3.0, ..me.foot.pose() });
                    let loading = me.kit.guns.first().is_some_and(|g| g.reloading());
                    if loading {
                        (input.crouch, input.trigger) = (true, false);
                        goal = None;
                    }
                }
            }
            (None, _) if m.foe.is_some() => {
                // Out of sight: go and look, gun up.
                goal = m.last;
                input.gun = GunHold::Ready;
            }
            _ => {}
        }
        if busy {
            goal = None;
        }
        let foot = &me.foot;
        let mut stuck = m.stuck;
        if let Some(to) = goal.and_then(|g| h.around.pose_in(&g, foot.frame)) {
            let way = (to.pos - foot.pos).reject_from_normalized(foot.up());
            let near = if m.foe.is_some() { 1.0 } else { 0.5 };
            if way.length() > near {
                let mut way = way.normalize();
                if stuck > 20 {
                    // Something is in the way: along it for a while.
                    way = DQuat::from_axis_angle(foot.up(), 1.4 * m.side) * way;
                }
                stuck = if foot.vel.length() < 0.3 { stuck + 1 } else if stuck > 60 { 0 } else { stuck + u32::from(stuck > 20) };
                let view = foot.basis * DQuat::from_rotation_y(foot.look_yaw);
                input.move_dir = view.inverse() * way;
                input.move_dir.y = 0.0;
                if m.foe.is_none() {
                    input.move_dir *= 0.55; // a stroll
                }
                look = look.or(Some(way));
            }
        } else {
            stuck = 0;
        }
        if let Some(dir) = look {
            let d = (foot.basis.inverse() * dir).normalize_or(DVec3::NEG_Z);
            let most = TURN * TICK_DT;
            let turn = |want: f64, have: f64| {
                let gap = (want - have + std::f64::consts::PI).rem_euclid(std::f64::consts::TAU) - std::f64::consts::PI;
                gap.clamp(-most, most)
            };
            input.yaw += turn((-d.x).atan2(-d.z), foot.look_yaw);
            input.pitch += turn(d.y.clamp(-1.0, 1.0).asin(), foot.look_pitch);
        }
        let f = self.fighters.get_mut(&who).expect("just seen");
        let empty = f.in_hand.is_some() && f.kit.guns[0].loaded() == 0 && !f.kit.guns[0].reloading();
        if empty {
            f.press.reload = Some(Round::Standard);
            // They never run dry. None of it can be taken from them.
            if let Some(spec) = self.cat.gun(&f.kit.guns[0].spec) {
                if f.kit.pouch.rounds(spec.ammo) == 0 {
                    f.kit.pouch = gun::Pouch::default();
                    f.kit.pouch.belt.push(fighter::full(spec));
                }
            }
        }
        f.press.clear = f.kit.guns.first().is_some_and(|g| g.jammed);
        f.input = input;
        f.mind.as_mut().expect("just seen").stuck = stuck;
    }
}

fn still(foot: &FootState) -> FootInput {
    FootInput { yaw: foot.last_input_yaw, pitch: foot.last_input_pitch, ..FootInput::default() }
}

pub(super) fn near_line(p: DVec3, a: DVec3, b: DVec3) -> f64 {
    let along = b - a;
    let t = ((p - a).dot(along) / along.length_squared().max(1e-9)).clamp(0.0, 1.0);
    p.distance(a + along * t)
}
