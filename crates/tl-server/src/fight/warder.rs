//! The warders of the Hale mine. They carry no guns. In the old workings, where no inmate may be,
//! they walk rounds that are never the same twice, go and look at whatever they hear, and bring
//! back whoever they lay a hand on. They know only what they see and hear.

use super::prison::jail;
use super::*;
use tl_sim::Built;

pub(super) const KIND: &str = "warder";
/// Where they may walk: marks in the building that start with this.
const MARK: &str = "watch_q";
/// Marks no further apart than this, metres, with nothing between, are joined.
const LEG: f64 = 16.0;
/// Each looks round this often, in ticks.
const THINK: u64 = 6;
/// How far they see someone who stands, and someone who crouches.
const SIGHT: (f64, f64) = (24.0, 9.0);
/// Of that, for someone who crouches where no lamp on a wall or a brow falls on them.
const SHADE: f64 = 0.4;
/// And of that, for someone who also keeps still, a lamp on a brow or not: whoever does so at the wall
/// of a dark lane is walked past.
const STILL: f64 = 0.3;
/// The cosine of half the cone their own lamp lights.
const BEAM: f64 = 0.87;
/// A lamp of the old workings, marked with this and a number, lights the ground this far round it, metres.
const LAMP: &str = "lamp_";
const GLOW: f64 = 6.0;
/// So many of them burn, and never the one where the only way in comes out: nobody could get past it unseen.
const BURN: usize = 4;
const DEAD: u8 = 4;
/// Someone this near a hatch feels the air that comes through it, metres, and this near a vent.
const AT_HATCH: f64 = 5.0;
const AT_VENT: f64 = 18.0;
/// The cosine of half their view.
const VIEW: f64 = 0.5;
/// How far a runner, a walker and someone at work is heard.
const LOUD: [f64; 3] = [15.0, 5.5, 11.0];
/// They reach this far, metres.
const GRAB: f64 = 1.5;
/// Ticks before they give up on someone who got out of sight, and before they stop looking about.
const LOSE: u64 = 5 * SECOND;
const SEARCH: u64 = 5 * SECOND;
/// A little slower than an inmate with nothing on their back, so whoever gets round a corner can lose them.
const FAST: f64 = 0.97;
/// They stand at a crossing for this many seconds, and up to so many more.
const STAND: (u64, usize) = (10, 14);
/// Seconds more for being caught where nobody may be.
const MORE: i64 = 60;

/// What one of them is doing.
#[derive(Clone, Copy, Debug, PartialEq)]
enum Doing {
    /// On their round, to this mark.
    Round,
    /// Standing at a mark until then, looking about.
    Stand(Tick),
    /// Something moved or made a noise there. They stop and turn to it, then go.
    Wonder(DVec3, Tick),
    Look(DVec3),
    After(AccountId),
    /// Looking about where they lost someone.
    Search(Tick),
    /// Back the way they came.
    Return,
}

/// One of them. Places are in the building's own frame.
pub(super) struct Warder {
    /// The mark they are at or making for, and the one before.
    to: usize,
    from: usize,
    does: Doing,
    /// Marks still to go on the way to a noise.
    way: Vec<usize>,
    /// Where they walked since they left their round.
    trail: Vec<DVec3>,
    seen: Tick,
    last: DVec3,
    /// Which way whoever they lost was going.
    heading: DVec3,
    /// How sure they are of each inmate they see something of, 0 to 1.
    sure: BTreeMap<AccountId, f64>,
    face: DVec3,
    /// How far they turn off the straight way to get round something, radians.
    round: f64,
    stuck: u32,
    /// Where they last got on from. Held by rock they still have speed, so only this tells.
    got_to: DVec3,
}

/// Where they walk.
#[derive(Default)]
pub(super) struct Beat {
    marks: Vec<DVec3>,
    joined: Vec<Vec<usize>>,
    warders: BTreeMap<AccountId, Warder>,
    /// Lamps by number, with where they hang over the floor, and the numbers of those that burn.
    lamps: Vec<(u8, DVec3)>,
    lit: Vec<u8>,
    /// Inmates who know which those are.
    shown: BTreeMap<AccountId, Vec<u8>>,
    /// What each inmate was last told of who watches them.
    told: BTreeMap<AccountId, (EntityId, u8)>,
    /// What their choices come from. Each new inmate stirs it, so no two sentences are alike.
    dice: u64,
}

/// Where nobody may be: the old workings, and the ways out of them.
fn forbidden(built: &Built, at: DVec3) -> bool {
    let by_vent = built.place.points.iter().any(|p| p.name.starts_with("vent_") && p.at.distance(at) < 16.0);
    (at.y < -2.0 && at.x < -37.0) || by_vent
}

fn inside(around: &Around, built: &Built, pose: &Pose) -> Option<DVec3> {
    let p = around.pose_in(pose, built.pose.frame)?;
    Some(built.pose.rot.inverse() * (p.pos - built.pose.pos))
}

/// The smallest turn off this way that is free for a step and a half, on the side they already go if any.
fn round(around: &Around, foot: &FootState, way: DVec3, was: f64) -> f64 {
    let free = |turn: f64| {
        let way = DQuat::from_axis_angle(foot.up(), turn) * way;
        let side = way.cross(foot.up()) * 0.3;
        [0.45, 1.1].into_iter().all(|up| [side, -side].into_iter().all(|s| {
            let from = foot.pos + foot.up() * up + s;
            around.clear(foot.frame, from, from + way * 1.3)
        }))
    };
    let first = if was < 0.0 { -1.0 } else { 1.0 };
    [0.0, 0.4, 0.8, 1.2, 1.6].into_iter().flat_map(|t| [t * first, -t * first]).find(|t| free(*t)).unwrap_or(0.0)
}

impl Beat {
    fn lay(around: &Around, built: &Built) -> Self {
        let marks: Vec<DVec3> = built.place.spawns.iter().filter(|s| s.name.starts_with(MARK)).map(|s| s.at).collect();
        let high = |p: DVec3| built.out(p + DVec3::Y * 1.0, DQuat::IDENTITY).pos;
        let near = |a: usize, b: usize| a != b && marks[a].distance(marks[b]) < LEG && around.clear(built.pose.frame, high(marks[a]), high(marks[b]));
        let joined = (0..marks.len()).map(|a| (0..marks.len()).filter(|b| near(a, *b)).collect()).collect();
        let lamps = built.place.spawns.iter().filter_map(|s| Some((s.name.strip_prefix(LAMP)?.parse().ok()?, s.at))).collect();
        Self { marks, joined, lamps, ..Self::default() }
    }

    /// A new inmate: other rounds, and other lamps that burn.
    pub(super) fn stir(&mut self, with: u64) {
        self.dice ^= with.wrapping_mul(0x9e37_79b9_7f4a_7c15);
        self.lit.clear();
    }

    fn light(&mut self) {
        let mut all: Vec<u8> = self.lamps.iter().map(|l| l.0).filter(|n| *n != DEAD).collect();
        while self.lit.len() < BURN && !all.is_empty() {
            let one = self.roll(all.len());
            self.lit.push(all.swap_remove(one));
        }
        self.lit.sort_unstable();
    }

    fn is_lit(&self, at: DVec3) -> bool {
        self.lamps.iter().any(|(n, l)| self.lit.contains(n) && l.distance(at) < GLOW)
    }

    fn roll(&mut self, sides: usize) -> usize {
        self.dice = self.dice.wrapping_add(0x9e37_79b9_7f4a_7c15);
        let z = (self.dice ^ (self.dice >> 30)).wrapping_mul(0xbf58_476d_1ce4_e5b9);
        ((z ^ (z >> 27)) >> 33) as usize % sides.max(1)
    }

    fn nearest(&self, at: DVec3) -> usize {
        (0..self.marks.len()).min_by(|a, b| self.marks[*a].distance(at).total_cmp(&self.marks[*b].distance(at))).unwrap_or(0)
    }

    /// Marks from one to another by the fewest legs, the last first.
    fn route(&self, from: usize, to: usize) -> Vec<usize> {
        let mut back = vec![usize::MAX; self.marks.len()];
        let mut edge = std::collections::VecDeque::from([from]);
        back[from] = from;
        while let Some(at) = edge.pop_front() {
            for &n in &self.joined[at] {
                if back[n] == usize::MAX {
                    back[n] = at;
                    edge.push_back(n);
                }
            }
        }
        let mut out = Vec::new();
        let mut at = to;
        while back[at] != usize::MAX && at != from {
            out.push(at);
            at = back[at];
        }
        out
    }
}

impl Fight {
    /// Every tick, before anyone moves. Gives each warder something to do and the steps for it.
    pub(super) fn watch(&mut self, h: &mut Here) {
        let Some((_, built)) = jail() else { return };
        let tick = h.tick();
        if self.beat.marks.is_empty() {
            self.beat = Beat { dice: self.beat.dice, ..Beat::lay(h.around, built) };
        }
        if self.beat.lit.is_empty() {
            self.beat.light();
        }
        let theirs: Vec<_> = self.fighters.iter().filter(|(_, f)| f.mind.as_ref().is_some_and(|m| m.kind == KIND)).map(|(a, f)| (*a, f.id)).collect();
        self.beat.warders.retain(|a, _| theirs.iter().any(|t| t.0 == *a));
        // With no inmate about they stand where they are.
        let inmates: Vec<_> = self.fighters.iter().filter(|(a, f)| !f.is_npc() && f.online && f.body.is_up() && self.law.prison.block(**a).is_some()).map(|(a, _)| *a).collect();
        for (who, id) in theirs {
            if self.fighters[&who].able(tick) && !inmates.is_empty() {
                if (tick.0 + id.0).is_multiple_of(THINK) {
                    self.mind_inmates(h, built, who, &inmates);
                }
                self.walk(h, built, who);
            } else if let Some(f) = self.fighters.get_mut(&who) {
                f.input = npc::still(&f.foot);
            }
        }
        if tick.0.is_multiple_of(THINK) {
            self.tell_watched(&inmates);
        }
    }

    pub(super) fn tell_lamps(&mut self, who: AccountId) {
        self.beat.light();
        let lit = self.beat.lit.clone();
        self.beat.shown.insert(who, lit.clone());
        self.me(who, FightEvent::Lamps { lit });
    }

    /// Tells each inmate who is nearest to finding them, as it changes.
    fn tell_watched(&mut self, inmates: &[AccountId]) {
        self.beat.told.retain(|a, _| inmates.contains(a));
        self.beat.shown.retain(|a, _| inmates.contains(a));
        for who in inmates {
            if self.beat.shown.get(who) != Some(&self.beat.lit) {
                self.tell_lamps(*who);
            }
            let sure = |w: &Warder| if w.does == Doing::After(*who) { 101.0 } else { w.sure.get(who).map_or(0.0, |s| (s * 10.0).ceil() * 10.0) };
            let most = self.beat.warders.iter().map(|(a, w)| (sure(w), *a)).max_by(|a, b| a.0.total_cmp(&b.0));
            let now = most.filter(|m| m.0 > 0.0).and_then(|(how, a)| Some((self.fighters.get(&a)?.id, how as u8)));
            let was = self.beat.told.get(who).copied();
            if now == was {
                continue;
            }
            match now {
                Some(n) => drop(self.beat.told.insert(*who, n)),
                None => drop(self.beat.told.remove(who)),
            }
            if let Some((by, how)) = now.or(was.map(|w| (w.0, 0))) {
                self.me(*who, FightEvent::Watched { by, how: f32::from(how.min(100)) / 100.0, after: how > 100 });
            }
        }
    }

    fn mind_inmates(&mut self, h: &mut Here, built: &Built, who: AccountId, inmates: &[AccountId]) {
        let tick = h.tick();
        let me = &self.fighters[&who];
        let Some(here) = inside(h.around, built, &me.foot.pose()) else { return };
        let facing = built.pose.rot.inverse() * (me.foot.view_rot() * DVec3::NEG_Z);
        let nearest = self.beat.nearest(here);
        let first = || Warder { to: nearest, from: nearest, does: Doing::Round, way: Vec::new(), trail: Vec::new(), seen: tick, last: here, heading: DVec3::ZERO, sure: BTreeMap::new(), face: facing, round: 0.0, stuck: 0, got_to: here };
        let mut w = self.beat.warders.remove(&who).unwrap_or_else(first);
        let hunts = matches!(w.does, Doing::After(_) | Doing::Search(_));
        let step = THINK as f64 * TICK_DT;
        let mut heard: Option<(f64, DVec3)> = None;
        let mut caught = None;
        let mut say = None;
        for on in inmates {
            let f = &self.fighters[on];
            let Some(at) = inside(h.around, built, &f.foot.pose()) else { continue };
            let after = w.does == Doing::After(*on);
            if !after && !forbidden(built, at) {
                w.sure.remove(on);
                continue;
            }
            let to = at - here;
            let far = to.length();
            let low = f.input.crouch;
            let vel = f.foot.vel - f.foot.floor_vel;
            let speed = vel.length();
            let ahead = facing.dot(to.normalize_or_zero());
            // Their own lamp gives away whoever stands. Whoever crouches covers it, and is hard to see in the dark.
            let dark = low && !self.beat.is_lit(at);
            let shade = dark && ahead < BEAM;
            let reach = if low { SIGHT.1 } else { SIGHT.0 } * if hunts { 1.25 } else { 1.0 } * if shade { SHADE } else { 1.0 } * if dark && speed < 0.3 && !hunts { STILL } else { 1.0 };
            // Someone right behind them is noticed, unless they creep.
            let noticed = after || (far < reach && ahead > VIEW) || (far < if low { 1.2 } else { 2.5 });
            let sight = noticed && sees(h.around, &me.foot, &f.foot).is_some();
            let sure = w.sure.entry(*on).or_default();
            if sight {
                let fast = (0.35 + 7.0 / far.max(2.0)) * if low { 0.2 } else { 1.0 } * if speed > 3.0 { 1.5 } else { 1.0 } * if hunts { 2.0 } else { 1.0 };
                *sure = (*sure + fast * step).min(1.0);
                if after {
                    (w.seen, w.last, w.heading) = (tick, at, built.pose.rot.inverse() * vel);
                    if far < GRAB {
                        caught = Some(*on);
                    }
                }
            } else if !after {
                *sure = (*sure - 0.22 * step).max(0.0);
            }
            let sure = *sure;
            if after {
                continue;
            }
            if sight && sure >= 1.0 && !matches!(w.does, Doing::After(_)) {
                w.does = Doing::After(*on);
                (w.seen, w.last) = (tick, at);
                say = Some(Shout::Halt);
                continue;
            }
            let noise = if f.doing.is_some() { LOUD[2] } else if speed > 3.0 { LOUD[0] } else if speed > 0.5 && !low { LOUD[1] } else { 0.0 };
            // Rock between them takes half of it.
            let noise = if sight || far > noise || h.around.clear(me.foot.frame, me.eye(), f.eye()) { noise } else { noise * 0.6 };
            if far < noise || (sight && sure > 0.6) {
                let worth = if sight { 0.0 } else { far };
                if heard.is_none_or(|(b, _)| worth < b) {
                    heard = Some((worth, at));
                }
            }
        }
        w.sure.retain(|a, s| *s > 0.0 && inmates.contains(a));
        match w.does {
            Doing::After(on) => {
                w.sure.insert(on, 1.0);
                if !inmates.contains(&on) {
                    w.does = Doing::Return;
                } else if tick.0 - w.seen.0 > LOSE || (tick.0 - w.seen.0 > SECOND / 2 && here.distance(w.last) < 1.2) {
                    // A few steps on the way they were going, then look about.
                    let on_way = w.heading.with_y(0.0).normalize_or_zero() * 4.0;
                    w.sure.insert(on, 0.6);
                    if on_way != DVec3::ZERO && tick.0 - w.seen.0 <= LOSE && h.around.clear(built.pose.frame, built.out(here + DVec3::Y, DQuat::IDENTITY).pos, built.out(here + on_way + DVec3::Y, DQuat::IDENTITY).pos) {
                        (w.last, w.heading) = (here + on_way, DVec3::ZERO);
                    } else {
                        w.does = Doing::Search(Tick(tick.0 + SEARCH));
                        say = Some(Shout::Lost);
                    }
                }
            }
            _ => {
                if let Some((_, at)) = heard {
                    match w.does {
                        // Another sound only moves the place.
                        Doing::Wonder(_, until) => w.does = Doing::Wonder(at, until),
                        Doing::Look(_) => w.does = Doing::Look(at),
                        _ => {
                            w.does = Doing::Wonder(at, Tick(tick.0 + 2 * SECOND));
                            say = Some(Shout::Who);
                        }
                    }
                    w.way = self.beat.route(w.to, self.beat.nearest(at));
                }
            }
        }
        self.beat.warders.insert(who, w);
        if let Some(what) = say {
            self.shout(tick, who, what, true);
        }
        if let Some(on) = caught {
            self.bring_back(h, on);
        }
    }

    /// Caught where nobody may be: back to the block, with a little more to serve.
    fn bring_back(&mut self, h: &Here, on: AccountId) {
        self.law.prison.add(on, MORE, h.now);
        self.law.unsaved = true;
        let to = self.cell_of(on);
        if let Some(f) = self.fighters.get_mut(&on) {
            f.doing = None;
            f.told.prison = None;
        }
        self.me(on, FightEvent::Doing { work: None, seconds: 0.0 });
        self.me(on, FightEvent::Caught { more: MORE });
        self.moves.extend(to.map(|p| (on, p)));
        for w in self.beat.warders.values_mut() {
            w.sure.remove(&on);
            if w.does == Doing::After(on) {
                w.does = Doing::Return;
            }
        }
    }

    /// The steps for what they are doing.
    fn walk(&mut self, h: &Here, built: &Built, who: AccountId) {
        let tick = h.tick();
        let Some(mut w) = self.beat.warders.remove(&who) else { return };
        let me = &self.fighters[&who];
        let Some(here) = inside(h.around, built, &me.foot.pose()) else { return };
        let t = tick.0 as f64 * TICK_DT + me.id.0 as f64;
        let flat = |to: DVec3| (to - here).with_y(0.0);
        let mut goal = None;
        let mut look = None;
        let mut pace: f64 = 0.75;
        let off_round = !matches!(w.does, Doing::Round | Doing::Stand(_) | Doing::Return);
        if off_round && w.trail.last().is_none_or(|l| l.distance(here) > 1.0) {
            w.trail.push(here);
        }
        match w.does {
            Doing::Round => {
                let to = self.beat.marks[w.to];
                if flat(to).length() < 0.6 {
                    let long = STAND.0 + self.beat.roll(STAND.1) as u64;
                    w.does = Doing::Stand(Tick(tick.0 + long * SECOND));
                    w.face = flat(to).normalize_or(w.face);
                } else {
                    goal = Some(to);
                }
            }
            Doing::Stand(until) => {
                look = Some(DQuat::from_rotation_y((t * 0.9).sin() * 1.3) * w.face);
                if tick >= until {
                    let taken: Vec<usize> = self.beat.warders.values().map(|o| o.to).collect();
                    let ways: Vec<usize> = self.beat.joined[w.to].iter().copied().filter(|n| *n != w.from && !taken.contains(n)).collect();
                    // Now and then they turn back, so nobody can count on their backs.
                    let turn = ways.is_empty() || self.beat.roll(5) == 0;
                    let any = self.beat.roll(1 << 20);
                    let pick = |of: &[usize]| of.get(any % of.len().max(1)).copied();
                    let next = if turn { w.from } else { pick(&ways).unwrap_or(w.from) };
                    let next = if next == w.to { pick(&self.beat.joined[w.to]).unwrap_or(w.to) } else { next };
                    (w.from, w.to) = (w.to, next);
                    w.does = if w.from == w.to { Doing::Stand(Tick(tick.0 + 4 * SECOND)) } else { Doing::Round };
                }
            }
            Doing::Wonder(at, until) => {
                look = Some(flat(at));
                if tick >= until {
                    w.does = Doing::Look(at);
                }
            }
            Doing::Look(at) => {
                pace = 1.2;
                let straight = h.around.clear(built.pose.frame, built.out(here + DVec3::Y * 0.9, DQuat::IDENTITY).pos, built.out(at + DVec3::Y * 0.9, DQuat::IDENTITY).pos);
                let next = if straight { None } else { w.way.last().map(|m| self.beat.marks[*m]) };
                let to = next.unwrap_or(at);
                if flat(to).length() < 1.0 || (next.is_none() && !straight) {
                    if next.is_some() {
                        w.way.pop();
                    } else {
                        w.does = Doing::Search(Tick(tick.0 + SEARCH));
                        w.face = flat(at).normalize_or(w.face);
                    }
                } else {
                    goal = Some(to);
                }
            }
            Doing::After(_) => {
                goal = Some(w.last);
                look = Some(flat(w.last));
                pace = 0.0;
            }
            Doing::Search(until) => {
                look = Some(DQuat::from_rotation_y(t * 1.4) * w.face);
                if tick >= until {
                    w.does = Doing::Return;
                }
            }
            Doing::Return => {
                pace = 0.9;
                // Straight there as soon as nothing is between.
                let back = self.beat.marks[w.to];
                let clear = |to: DVec3| h.around.clear(built.pose.frame, built.out(here + DVec3::Y * 0.6, DQuat::IDENTITY).pos, built.out(to + DVec3::Y * 0.6, DQuat::IDENTITY).pos);
                if (tick.0 + me.id.0).is_multiple_of(SECOND) && clear(back) {
                    w.trail.clear();
                }
                while w.trail.last().is_some_and(|l| flat(*l).length() < 0.5) {
                    w.trail.pop();
                }
                goal = w.trail.last().copied().or(Some(back));
                if w.trail.is_empty() {
                    w.does = Doing::Round;
                }
            }
        }
        let foot = &me.foot;
        let mut input = npc::still(foot);
        if let Some(way) = goal.map(flat).filter(|g| g.length() > 0.2) {
            let mut way = built.pose.rot * way.normalize();
            if here.distance(w.got_to) > 0.5 {
                (w.got_to, w.stuck) = (here, 0);
            } else {
                w.stuck += 1;
            }
            if (tick.0 + me.id.0).is_multiple_of(4) {
                w.round = round(h.around, foot, way, w.round);
            }
            // Round what is in the way, or, caught on something, off to one side and then the other.
            let turn = if w.stuck > 30 { if w.stuck / 45 % 2 == 0 { 2.0 } else { -2.0 } } else { w.round };
            way = DQuat::from_axis_angle(foot.up(), turn) * way;
            let view = foot.basis * DQuat::from_rotation_y(foot.look_yaw);
            input.move_dir = view.inverse() * way.reject_from_normalized(foot.up());
            input.move_dir.y = 0.0;
            if pace > 0.0 {
                input.move_dir *= pace.min(1.0);
            }
            input.run = pace == 0.0;
            look = look.or(Some(built.pose.rot.inverse() * way));
        } else {
            (w.got_to, w.stuck) = (here, 0);
        }
        if let Some(l) = look.filter(|l| l.length() > 0.05) {
            // Their lamp is on their brow, so they look a little down.
            npc::face(&mut input, foot, built.pose.rot * (l.normalize() - DVec3::Y * 0.06));
        }
        self.beat.warders.insert(who, w);
        self.fighters.get_mut(&who).expect("just seen").input = input;
    }

    /// How much quicker than an inmate this one goes now.
    pub(super) fn haste(&self, who: AccountId) -> f64 {
        if self.beat.warders.get(&who).is_some_and(|w| matches!(w.does, Doing::After(_))) { FAST } else { 1.0 }
    }

    // The way out

    /// Which vent will come away for this inmate. It goes by the sentence, so it is another one next time.
    pub(super) fn loose(&self, who: AccountId) -> Option<String> {
        let (_, built) = jail()?;
        let vents: Vec<_> = built.place.points.iter().filter(|p| p.name.starts_with("vent_")).collect();
        let since = self.law.prison.since(who)?;
        let mixed = ((who.0 as u64) ^ (who.0 >> 64) as u64 ^ since as u64).wrapping_mul(0x9e37_79b9_7f4a_7c15) >> 33;
        vents.get(mixed as usize % vents.len().max(1)).map(|p| p.name.clone())
    }

    /// Air moves at the one that is loose, and a little of it at the hatch that leads there. Whoever comes
    /// near can hear it, and see the dust.
    pub(super) fn draught(&mut self, h: &Here, who: AccountId) {
        let Some(vent) = self.loose(who) else { return };
        let Some((_, built)) = jail() else { return };
        let hatch = vent.replace("vent_", "door_hatch_");
        for (point, far) in [(vent, AT_VENT), (hatch, AT_HATCH)] {
            let near = built.place.point(&point).zip(self.fighters.get(&who)).is_some_and(|(p, f)| apart(h.around, &f.foot.pose(), &built.out(p.at, DQuat::IDENTITY)) < far);
            if near {
                self.me(who, FightEvent::Draught { point });
                return;
            }
        }
    }

    /// The lamps of the old workings, and whether each burns.
    #[doc(hidden)]
    pub fn mine_lamps(&self) -> Vec<(u8, DVec3, bool)> {
        self.beat.lamps.iter().map(|(n, at)| (*n, *at, self.beat.lit.contains(n))).collect()
    }

    /// Where each warder in the old workings stands and looks, in the building's own frame.
    #[doc(hidden)]
    pub fn warders(&self, around: &Around) -> Vec<(DVec3, DVec3, bool)> {
        let Some((_, built)) = jail() else { return Vec::new() };
        let one = |(a, w): (&AccountId, &Warder)| {
            let foot = &self.fighters.get(a)?.foot;
            Some((inside(around, built, &foot.pose())?, built.pose.rot.inverse() * (foot.view_rot() * DVec3::NEG_Z), matches!(w.does, Doing::After(_))))
        };
        self.beat.warders.iter().filter_map(one).collect()
    }

    #[doc(hidden)]
    pub fn way_out(&self, who: AccountId) -> Option<String> {
        self.loose(who)
    }
}
