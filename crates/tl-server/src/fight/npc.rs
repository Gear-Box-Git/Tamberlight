//! The computer's people: guards, townsfolk and robbers. They walk, look and shoot with the same
//! rules as players, and only know what they could see or hear.

use super::*;
use data::When;
use fighter::Doing;
use rand::RngCore;
use tactics::{Plan, Way};
use tl_core::fight::Work;
use tl_sim::step_person;

/// Each thinks this often, in ticks. They act on it every tick.
const THINK: u64 = 6;
/// Nobody at a post does a thing while no player is this near, metres. It is further than people can be
/// seen from, and than any of them looks.
const NEAR: f64 = 700.0;
/// How often that is looked at, in ticks.
const LOOK_UP: u64 = 15;
/// Radians a second they can turn.
const TURN: f64 = 5.0;
/// Lost from sight this long, someone is given up on.
const FORGET: u64 = 12 * SECOND;
/// Aim settles over about this long.
const SETTLE: f64 = 3.2;
const SPARE_MAGS: u32 = 3;

/// A place one of them holds, whoever fills it now.
pub struct Post {
    pub kind: String,
    pub key: String,
    pub name: String,
    pub pose: Pose,
    /// Where the building or town stands that the post is in.
    pub place: Pose,
    pub when: When,
    /// When the next one comes, once the last has gone.
    pub back: i64,
}

/// Where someone belongs.
#[derive(Clone, Copy, Debug)]
pub enum Of {
    /// Of `Fight::posts`. Another comes when they have gone.
    Post(usize),
    /// The crew of a ship, whom nobody replaces.
    Ship { ship: EntityId, n: usize },
    /// A patrol's officers, aboard for a search. `search.rs` tells them where to go.
    Search { ship: EntityId },
}

pub struct Mind {
    pub kind: String,
    pub of: Of,
    pub home: Pose,
    /// Who they are after, or running from.
    pub foe: Option<AccountId>,
    /// When they first saw this foe, and last.
    pub since: Tick,
    pub seen: Tick,
    /// Where they last saw them.
    pub last: Option<Pose>,
    pub in_sight: bool,
    /// How far up from their feet they can be seen, metres.
    high: f64,
    pub plan: Plan,
    goal: Option<Pose>,
    /// Their next idle walk or change of side.
    next: Tick,
    side: f64,
    stuck: u32,
    /// Where they last got on, and when. Held by something they still have speed, so only this tells.
    got_to: (DVec3, Tick),
    /// Corners to walk by first, in this frame, and until when.
    corners: Option<(FrameId, Vec<DVec3>, Tick)>,
    search: Option<detour::Search>,
    /// No player is anywhere near, so they wait.
    pub(super) rests: bool,
}

pub fn posts(data: &FightData) -> Vec<Post> {
    let mut out: Vec<Post> = Vec::new();
    let mut used: BTreeMap<&str, usize> = BTreeMap::new();
    for g in &data.groups {
        let kind = &data.kinds[&g.kind];
        for built in scene().iter().filter(|b| b.name == g.place) {
            let spots = g.spots.iter().filter_map(|s| built.place.spawn(s)).map(|s| built.out(s.at + DVec3::Y * 0.05, s.rot()));
            let marks = g.at.iter().map(|(x, y, z, yaw)| built.out(DVec3::new(*x, *y + 0.05, *z), DQuat::from_rotation_y(yaw.to_radians())));
            for pose in spots.chain(marks) {
                let n = used.entry(&g.kind).or_default();
                let name = kind.names[*n % kind.names.len()].clone();
                *n += 1;
                out.push(Post { kind: g.kind.clone(), key: format!("{}.{}.{}", g.place, g.kind, *n), name, pose, place: built.pose, when: g.when, back: 0 });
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
            if !self.may_come(h, &self.posts[i]) {
                continue;
            }
            let pose = self.posts[i].pose;
            let near = |f: &Fighter| !f.is_npc() && apart(h.around, &f.foot.pose(), &pose) < 60.0;
            if self.posts[i].back > 0 && self.fighters.values().any(near) {
                continue;
            }
            let (kind, name) = (self.posts[i].kind.clone(), self.posts[i].name.clone());
            self.arrive(h, who, &kind, name, pose, Of::Post(i));
            self.briefed(h, who, i);
        }
    }

    /// Someone of this kind stands here from now on.
    pub(super) fn arrive(&mut self, h: &mut Here, who: AccountId, kind: &str, name: String, pose: Pose, of: Of) {
            let spec = &self.data.kinds[kind];
            let mut kit = Kit { dressings: 1, ..Kit::default() };
            if let Some((maker, weight)) = spec.armour {
                kit.dress(&self.cat, maker, weight, &PieceSlot::ALL);
            }
            if let Some(gun) = &spec.gun {
                kit.arm(&self.cat, gun, SPARE_MAGS);
                kit.guns[0].mode = 0; // they are careful with their rounds, and players live longer
            }
            let mut foot = FootState::new(pose.frame, pose.pos, DVec3::Y, 0.0);
            foot.basis = pose.rot;
            let saved = SavedFighter { kit, air: 1.0, ..SavedFighter::default() };
            let mut f = Fighter::new(h.new_id(), name, foot, saved);
            let tick = h.tick();
            f.mind = Some(Box::new(Mind {
                kind: kind.into(),
                of,
                home: pose,
                foe: None,
                since: tick,
                seen: tick,
                last: None,
                in_sight: false,
                high: 1.1,
                plan: Plan::default(),
                goal: None,
                next: tick,
                side: 1.0,
                stuck: 0,
                got_to: (DVec3::ZERO, Tick(0)),
                corners: None,
                search: None,
                rests: false,
            }));
            self.fighters.insert(who, f);
    }

    /// One of them is gone for good: dead, or taken in.
    pub(super) fn leaves(&mut self, h: &Here, who: AccountId) {
        let Some(mind) = self.fighters.remove(&who).and_then(|f| f.mind) else { return };
        if let Of::Post(post) = mind.of {
            self.posts[post].back = h.now + self.guard_back(&self.posts[post], self.data.kinds[&mind.kind].back);
        }
    }

    pub(super) fn think(&mut self, h: &mut Here) {
        let tick = h.tick();
        if tick.0.is_multiple_of(SECOND) {
            self.take_heart(h);
        }
        self.watch(h);
        let between = self.move_officers(h);
        if tick.0.is_multiple_of(LOOK_UP) {
            self.rest_or_rouse(h);
        }
        let theirs: Vec<_> = self.fighters.iter().filter(|(_, f)| f.is_npc()).map(|(a, f)| (*a, f.id)).collect();
        for (who, id) in theirs.into_iter().filter(|(who, _)| !between.contains(who)) {
            let warder = self.fighters[&who].mind.as_ref().is_some_and(|m| m.kind == warder::KIND);
            // They stand where they were, on ground that does not move under them.
            if self.fighters[&who].mind.as_ref().is_some_and(|m| m.rests) {
                let f = self.fighters.get_mut(&who).expect("listed");
                f.input = still(&f.foot);
                (f.foot.vel, f.foot.landed_at) = (f.foot.floor_vel, 0.0);
                continue;
            }
            let haste = if warder { self.haste(who) } else { 1.0 };
            if !warder && self.fighters[&who].able(tick) {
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
            f.foot.speed_scale = if f.able(tick) { s.speed * haste } else { 0.0 };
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

    /// Whoever holds a post with no player near it, and nothing on their mind, rests until one comes.
    fn rest_or_rouse(&mut self, h: &Here) {
        let tick = h.tick();
        let outside = |f: &Fighter| {
            let pose = f.foot.pose();
            let pose = match pose.frame {
                FrameId::Beside(ship) => pose.out_of(&h.around.ships.iter().find(|s| s.id == ship)?.pose),
                _ => pose,
            };
            h.around.pose_in(&pose, FrameId::System).map(|p| p.pos)
        };
        // Of somebody whose place cannot be told, it is safer to think that they are near.
        let mut lost = false;
        let players: Vec<_> = self.fighters.values().filter(|f| !f.is_npc()).filter_map(|f| {
            let at = outside(f);
            lost |= at.is_none();
            at
        }).collect();
        let alone = |f: &Fighter| !lost && outside(f).is_some_and(|at| players.iter().all(|p| p.distance_squared(at) > NEAR * NEAR));
        let rests: Vec<_> = self.fighters.iter().filter_map(|(who, f)| {
            let m = f.mind.as_ref()?;
            let calm = matches!(m.of, Of::Post(_)) && m.foe.is_none() && f.foot.grounded && f.able(tick) && f.doing.is_none();
            Some((*who, calm && alone(f)))
        }).collect();
        for (who, rests) in rests {
            self.fighters.get_mut(&who).and_then(|f| f.mind.as_mut()).expect("listed").rests = rests;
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
            *a != who && f.body.is_up() && f.online && !f.given_up && !f.just_here && match side {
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
        let mut best: Option<(f64, AccountId, Pose, Option<f64>)> = None;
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
            let sight = if blind || smoky(here.pos, p.pos, here.frame) { None } else { sees(h.around, &me.foot, &f.foot) };
            if sight.is_none() && !heard && !known {
                continue;
            }
            let worth = least + if sight.is_some() { 0.0 } else { 40.0 };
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

        let off = self.off();
        let f = self.fighters.get_mut(&who).expect("just seen");
        let m = f.mind.as_mut().expect("just seen");
        let mut found = None;
        match best {
            Some((_, foe, pose, sight)) => {
                if m.foe != Some(foe) {
                    (m.foe, m.since) = (Some(foe), tick);
                    m.plan = Plan { off, rattled: m.plan.rattled, ..Plan::default() };
                    found = sight.map(|_| (foe, pose));
                }
                m.in_sight = sight.is_some();
                if let Some(high) = sight {
                    m.high = high;
                    (m.seen, m.last) = (tick, Some(pose));
                } else if m.last.is_none() {
                    m.last = Some(pose);
                }
                if tick.0 - m.seen.0 > FORGET && sight.is_none() {
                    (m.foe, m.last) = (None, None);
                }
            }
            None => (m.foe, m.in_sight, m.last) = (None, false, None),
        }
        if m.foe.is_none() {
            m.plan = Plan::default();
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
            if let Some((foe, at)) = found {
                self.call(h, who, foe, at);
            }
            self.tactics(h, who);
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
        if matches!(m.of, Of::Search { .. }) {
            let to = self.errand(who);
            self.fighters.get_mut(&who).and_then(|f| f.mind.as_mut()).expect("just seen").goal = to;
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
            _ if m.foe.is_some() => {
                let chest = |p: Pose, up: DVec3, high: f64| h.around.pose_in(&Pose { pos: p.pos + up * high, ..p }, me.foot.frame);
                let p = match foe {
                    Some(foe) => chest(foe.foot.pose(), foe.foot.up(), m.high.min(foe.foot.height)),
                    None => m.last.and_then(|p| chest(p, p.rot * DVec3::Y, m.high)),
                };
                if let Some(p) = p {
                    let up = me.foot.up();
                    let to = p.pos - eye;
                    let far = to.length();
                    // Their aim wanders, and the first shots go wide to one side. Whoever runs is harder to
                    // hit, and whoever has just been hit, or walks, shoots worse. It is the same rule for all.
                    let fresh = (1.0 - since / SETTLE).max(0.0);
                    let running = foe.map_or(1.0, |f| ((f.foot.vel - f.foot.floor_vel).length() / 4.0).min(1.2));
                    let shaken = if tick < m.plan.rattled { 1.7 } else { 1.0 };
                    let walking = if (me.foot.vel - me.foot.floor_vel).length() > 0.5 { 1.4 } else { 1.0 };
                    let wide = spec.miss * (1.0 + fresh) * (1.0 + 0.6 * running) * shaken * walking;
                    let t = tick.0 as f64 * TICK_DT + me.id.0 as f64;
                    let right = wide * ((t * 1.3).sin() + 0.5 * (t * 3.7).cos()) / 1.2 + m.plan.off.0 * spec.miss * 4.0 * fresh;
                    let above = wide * 0.6 * ((t * 1.9).cos() + 0.5 * (t * 2.9).sin()) / 1.2 + m.plan.off.1 * spec.miss * 2.2 * fresh;
                    let side = to.cross(up).normalize_or(DVec3::X);
                    look = Some(to + (side * right.to_radians().tan() + up * above.to_radians().tan()) * far);
                    let on = (me.foot.view_rot() * DVec3::NEG_Z).angle_between(to).to_degrees() < 2.0 + 60.0 / far.max(4.0) + 1.5 * wide + 4.0 * fresh * spec.miss;
                    let way = m.plan.way;
                    // Where they were a moment ago is worth a few shots, to keep their head down.
                    let there = foe.is_some() || way == Way::Out && tick.0 - m.seen.0 < 4 * SECOND;
                    input.gun = if far > 8.0 && there { GunHold::Aiming } else { GunHold::Ready };
                    let clear = || !self.friends(h.around, who, far).any(|(_, f)| {
                        let at = h.around.pose_in(&Pose { pos: f.foot.centre(), ..f.foot.pose() }, me.foot.frame);
                        at.is_some_and(|a| near_line(a.pos, eye, p.pos) < 0.7)
                    });
                    input.trigger = on && there && since > spec.react && bursts(me, tick) && clear();
                    let reach = me.stats.map_or(20.0, |s| s.near);
                    let flat = to.reject_from_normalized(up).normalize_or_zero();
                    match m.plan.cover.filter(|_| way != Way::Open) {
                        Some(c) => {
                            let to_it = apart(h.around, &c.at, &me.foot.pose());
                            goal = Some(if way == Way::Out { Pose { pos: c.at.pos + c.out, ..c.at } } else { c.at });
                            if way == Way::Going && to_it > 3.0 {
                                // Head down and off, without shooting.
                                (input.run, input.gun, input.trigger, look) = (true, GunHold::Lowered, false, None);
                            }
                            if way == Way::Hid && to_it < 1.5 {
                                (input.crouch, input.trigger, input.gun) = (true, false, GunHold::Ready);
                            }
                        }
                        None if foe.is_some() => {
                            let want = if far > reach.min(28.0) { flat } else if far < 6.0 { -flat } else { DVec3::ZERO };
                            goal = Some(Pose { pos: me.foot.pos + (want + side * m.side * 0.6) * 3.0, ..me.foot.pose() });
                            if me.kit.guns.first().is_some_and(|g| g.reloading()) {
                                (input.crouch, input.trigger) = (true, false);
                                goal = None;
                            }
                        }
                        // Out of sight: go and look, gun up.
                        None => goal = m.last,
                    }
                }
            }
            _ => {}
        }
        if busy {
            goal = None;
        }
        let foot = &me.foot;
        let mut stuck = m.stuck;
        let mut got_to = if foot.pos.distance(m.got_to.0) > 0.3 { (foot.pos, tick) } else { m.got_to };
        let (mut open, mut by_door) = (None, false);
        if let (Of::Ship { ship, .. } | Of::Search { ship }, Some(g)) = (m.of, goal.and_then(|g| h.around.pose_in(&g, foot.frame))) {
            match aboard::next_door(h.around, ship, foot.pos, g.pos) {
                aboard::Next::Here => {}
                aboard::Next::NoWay => goal = None,
                aboard::Next::Door { name, at, there, shut } => {
                    if shut && foot.pos.distance(there) < 1.8 {
                        open = Some((ship, name.to_owned()));
                    }
                    by_door = true;
                    goal = (!shut || foot.pos.distance(at) > 0.4).then_some(Pose { frame: foot.frame, pos: at, rot: g.rot });
                    look = look.or(Some((there - foot.pos).reject_from_normalized(foot.up())));
                }
            }
        }
        // A way round, while it lasts. Each corner goes once they are there. In a fight they know where to
        // stand, and only need one to get to where they last saw somebody.
        let free = m.foe.is_none() || spec.side == Side::Law && foe.is_none() && m.plan.cover.is_none();
        let mut corners = m.corners.clone().filter(|(f, _, until)| goal.is_some() && free && tick < *until && *f == foot.frame);
        if let Some(c) = &mut corners {
            if c.1.first().is_some_and(|p| p.distance(foot.pos) < 0.8) {
                c.1.remove(0);
            }
        }
        corners = corners.filter(|c| !c.1.is_empty());
        let mut search = m.search.clone().filter(|_| corners.is_none() && goal.is_some() && free);
        if search.is_none() && corners.is_none() && stuck == 21 && free && !matches!(m.of, Of::Ship { .. }) {
            let to = goal.and_then(|g| h.around.pose_in(&g, foot.frame)).map(|p| p.pos).filter(|p| p.distance(foot.pos) > 3.0);
            search = to.map(|to| detour::Search::new(foot.frame, foot.pos, to, foot.up()));
        }
        if let Some(way) = search.as_mut().and_then(|s| s.go_on(h.around)) {
            search = None;
            if !way.is_empty() {
                corners = Some((foot.frame, way, Tick(tick.0 + 60 * SECOND)));
                stuck = 0;
            }
        }
        goal = corners.as_ref().map(|c| Pose { frame: c.0, pos: c.1[0], rot: foot.basis }).or(goal);
        if let Some(to) = goal.and_then(|g| h.around.pose_in(&g, foot.frame)) {
            let way = (to.pos - foot.pos).reject_from_normalized(foot.up());
            // Nearer than they need to line up with a door, or they stand before it for good.
            let near = if by_door { 0.15 } else if m.foe.is_none() { 0.5 } else if m.plan.way == Way::Open { 1.0 } else { 0.3 };
            if way.length() > near {
                let mut way = way.normalize();
                if stuck > 20 {
                    // Something is in the way: along it for a while.
                    way = DQuat::from_axis_angle(foot.up(), 1.4 * m.side) * way;
                }
                let held = foot.vel.length() < 0.3 || tick.0 - got_to.1.0 > SECOND;
                stuck = if held { stuck + 1 } else if stuck > 60 { 0 } else { stuck + u32::from(stuck > 20) };
                let view = foot.basis * DQuat::from_rotation_y(foot.look_yaw);
                input.move_dir = view.inverse() * way;
                input.move_dir.y = 0.0;
                if m.foe.is_none() {
                    // A stroll about their post, and brisker to somebody who waits for them.
                    let brisk = matches!(m.of, Of::Search { .. });
                    input.move_dir *= if brisk || m.goal.is_some_and(|g| apart(h.around, &g, &m.home) > 4.0) { 0.9 } else { 0.55 };
                }
                look = look.or(Some(way));
            } else {
                got_to.1 = tick;
            }
        } else {
            stuck = 0;
            got_to.1 = tick;
        }
        if look.is_none() && m.foe.is_none() && spec.side == Side::Law && !busy {
            // Whoever they have stopped has their eye. Otherwise they look ahead and over each shoulder in
            // turn, so that nobody stands behind a guard for long without being seen.
            let held = self.stopped_by(who).or_else(|| self.watched_by(who)).and_then(|on| self.fighters.get(&on));
            let to = held.and_then(|f| h.around.pose_in(&f.foot.pose(), foot.frame)).map(|p| (p.pos - foot.pos).reject_from_normalized(foot.up()));
            look = to.or_else(|| {
                let turn = [0.0, 2.0, 0.0, -2.0][((tick.0 + me.id.0 * 37) / (3 * SECOND) % 4) as usize];
                let home = h.around.pose_in(&m.home, foot.frame)?;
                Some((home.rot * DQuat::from_rotation_y(turn) * DVec3::NEG_Z).reject_from_normalized(foot.up()))
            });
        }
        if let Some(dir) = look {
            face(&mut input, foot, dir);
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
        let m = f.mind.as_mut().expect("just seen");
        (m.stuck, m.got_to, m.corners, m.search) = (stuck, got_to, corners, search);
        self.opens.extend(open);
    }
}

/// Whether they hold the trigger now. How long a pull lasts goes by the gun, how long they wait goes
/// up and down, and a gun that wants a fresh pull for every shot gets one.
fn bursts(me: &Fighter, tick: Tick) -> bool {
    let long = match me.stats {
        Some(s) if s.weight_g > 6_000.0 => 24,
        Some(s) if s.length_mm < 700.0 => 13,
        _ => 8,
    };
    let round = long + 26;
    let at = tick.0 + me.id.0 * 17;
    let late = (at / round).wrapping_mul(0x9e37_79b9) >> 7 & 15;
    let at = at % round;
    at >= late && at < late + long && !(at - late).is_multiple_of(7)
}

pub(super) fn still(foot: &FootState) -> FootInput {
    FootInput { yaw: foot.last_input_yaw, pitch: foot.last_input_pitch, ..FootInput::default() }
}

/// Turns them towards this, as fast as they can.
pub(super) fn face(input: &mut FootInput, foot: &FootState, dir: DVec3) {
    let d = (foot.basis.inverse() * dir).normalize_or(DVec3::NEG_Z);
    let most = TURN * TICK_DT;
    let turn = |want: f64, have: f64| {
        let gap = (want - have + std::f64::consts::PI).rem_euclid(std::f64::consts::TAU) - std::f64::consts::PI;
        gap.clamp(-most, most)
    };
    input.yaw += turn((-d.x).atan2(-d.z), foot.look_yaw);
    input.pitch += turn(d.y.clamp(-1.0, 1.0).asin(), foot.look_pitch);
}

pub(super) fn near_line(p: DVec3, a: DVec3, b: DVec3) -> f64 {
    let along = b - a;
    let t = ((p - a).dot(along) / along.length_squared().max(1e-9)).clamp(0.0, 1.0);
    p.distance(a + along * t)
}
