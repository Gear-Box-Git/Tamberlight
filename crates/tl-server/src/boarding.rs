//! Raiders that players take: clamping on to one that is beaten, cutting her door, taking her
//! controls, and bringing her to a port for the prize money.
//!
//! A raider is a ship of `tl-combat`'s until somebody clamps on to her. Then she becomes a [`Ship`]
//! like any other, with the same id, so that her rooms, doors and air work as they do everywhere else.
//! She is never in the books: nobody can keep her. She is saved by herself until she is sold or left,
//! with the crates in her hold, which are in the books and belong to whoever picks them up.
//!
//! A freighter that stopped for players is boarded in the same way. Her crew let them in and stay out
//! of their way, but the ship stays theirs: only what is in her hold can be taken.
//!
//! Players hear of cutting as `PointChanged` on the ship: `cut_<door>`, from 0 to 1.

use super::*;
use crate::{fight::aboard::Holds, save::{KIND_PRIZE, KIND_SYSTEMS}};
use serde::{Deserialize, Serialize};
use tl_combat::{Tell, To};
use tl_sim::{alongside, cabin::CabinDoor, Alongside};

/// Room between the two hulls, about, and how fast they may pass each other, to clamp on: metres and m/s.
pub(super) const NEAR: f64 = 80.0;
pub(super) const SLOW: f64 = 30.0;
/// The clamps draw a ship in at about this speed, m/s, and never in less than this many seconds.
const DRAW: f64 = 12.0;
const LEAST: f64 = 4.0;
/// Seconds to cut through a door.
const CUT: f64 = 15.0;
/// How fast she drifts off when she is let go, m/s.
const PUSH: f64 = 0.6;
/// The harbour pays this much of the bounty again for a ship without a scratch, and this part of it
/// for one with no hull left.
const PRICE: f64 = 1.5;
const SCRAP: f64 = 0.3;
/// Nobody aboard, beside her or near her for this long, seconds, and she is given up. Near is in metres.
const LEFT: u64 = 600;
const ABOUT: f64 = 3_000.0;
/// From then on she is a wreck, for this long, seconds of the clock on the wall.
const WRECKED: u64 = 24 * 3600;
/// The most wrecks there are at once. The oldest go first.
const WRECKS: usize = 20;
/// What blowing up does to people aboard, where 100 is about a life.
const BLAST: f64 = 60.0;
/// What her crew are, in turn, by their kinds in `data/fight/fight.ron`: one alone is no soldier.
const CREW: [&str; 4] = ["raider_hand", "raider", "raider_shotgun", "raider_hand"];
/// Nobody. Raiders' ships are theirs until they are taken.
const NOBODY: AccountId = AccountId(u128::MAX);

pub(super) type Prizes = BTreeMap<EntityId, Prize>;

pub(super) struct Prize {
    pub name: String,
    bounty: i64,
    /// Her crew, who are still aboard.
    crew: usize,
    /// They stand in her rooms with guns. Otherwise they give up to the first who gets in.
    manned: bool,
    /// They have been told to. Not yet, after a restart.
    called: bool,
    /// A freighter. Her crew keep her.
    freighter: bool,
    /// The job that sent for her.
    pub job: Option<u64>,
    hold: Option<Hold>,
    /// Doors somebody has begun to cut.
    cuts: BTreeMap<String, Cut>,
    taken: bool,
    sold: bool,
    /// When somebody was last near.
    seen: Tick,
    /// A wreck, and when she is cleared away, in Unix seconds.
    until: Option<u64>,
    /// Where she lies still, until somebody takes hold of her.
    lies: Option<Pose>,
}

/// The ship that holds her, and how.
struct Hold {
    by: EntityId,
    to: Alongside,
    /// Where she was when the clamps caught her, in the axes of the ship that holds her.
    from: (DVec3, DQuat),
    since: Tick,
    seconds: f64,
}

/// A prize between one run of the server and the next.
#[derive(Serialize, Deserialize)]
struct Saved {
    name: String,
    model: String,
    ship: SavedShip,
    bounty: i64,
    /// How many of her crew still fought.
    crew: usize,
    #[serde(default)]
    freighter: bool,
    #[serde(default)]
    job: Option<u64>,
    /// Who sat down at her controls.
    #[serde(default)]
    taken: Option<AccountId>,
    #[serde(default)]
    sold: bool,
    /// The ship that had her on its clamps.
    #[serde(default)]
    held: Option<ItemId>,
    /// How far each door was cut.
    #[serde(default)]
    cuts: BTreeMap<String, f64>,
    #[serde(default)]
    until: Option<u64>,
}

struct Cut {
    by: AccountId,
    done: f64,
}

impl Hold {
    /// Where she is now, in the axes of the ship that holds her: round her, never through her.
    fn now(&self, tick: Tick) -> (DVec3, DQuat) {
        let t = ((tick.0.saturating_sub(self.since.0)) as f64 * TICK_DT / self.seconds).min(1.0);
        let t = t * t * (3.0 - 2.0 * t);
        let (a, b) = (self.from.0, self.to.pos);
        let way = DQuat::IDENTITY.slerp(DQuat::from_rotation_arc(a.normalize_or(DVec3::X), b.normalize_or(DVec3::X)), t) * a.normalize_or(DVec3::X);
        (way * (a.length() + (b.length() - a.length()) * t), self.from.1.slerp(self.to.rot, t))
    }
}

impl<S: Storage> Game<S> {
    // Asking

    /// The pilot of `ship` clamps on to the raider she has marked.
    pub(super) fn clamp(&mut self, ship: EntityId) -> Result<(), Refusal> {
        let combat = self.combat.as_ref().ok_or(Refusal::Invalid)?;
        if self.prizes.values().any(|p| p.hold.as_ref().is_some_and(|h| h.by == ship)) || self.prizes.get(&ship).is_some_and(|p| p.hold.is_some()) {
            return Err(Refusal::Busy);
        }
        let target = combat.target_of(ship).ok_or(Refusal::Gone)?;
        let me = self.ships.get(&ship).ok_or(Refusal::Gone)?;
        let old = self.prizes.get(&target);
        let new = old.is_none();
        let (state, model) = match (self.ships.get(&target), old) {
            // Let go of before, or drifting since.
            (Some(s), Some(p)) if p.hold.is_none() && !p.sold => (&s.state, s.model.clone()),
            (Some(_), _) => return Err(Refusal::NotAllowed),
            _ => (combat.may_board(target)?, combat.npc(target).ok_or(Refusal::Gone)?.0.to_string()),
        };
        if state.is_down() || !self.may_hold(&me.state) {
            return Err(Refusal::NotAllowed);
        }
        let (spec, hers) = (&self.specs[&me.model], self.specs.get(&model).ok_or(Refusal::Invalid)?);
        let to = alongside((&me.model, spec), (&model, hers)).ok_or(Refusal::Invalid)?;
        let (pose, vel) = self.world.change_frame(&state.pose, &state.vel, me.state.pose.frame, self.tick).ok_or(Refusal::TooFar)?;
        let off = pose.pos - me.state.pose.pos;
        if off.length() > (spec.size.length() + hers.size.length()) / 2.0 + NEAR || vel.linear.distance(me.state.vel.linear) > SLOW {
            return Err(Refusal::TooFar);
        }
        let turn = me.state.pose.rot.inverse();
        let from = (turn * off, turn * pose.rot);
        let hold = Hold { by: ship, seconds: (from.0.distance(to.pos) / DRAW).max(LEAST), to, from, since: self.tick };
        if new {
            self.take_beaten(target)?;
        }
        if let Some(p) = self.prizes.get_mut(&target) {
            p.hold = Some(hold);
        }
        if new {
            self.man_prize(target);
        }
        self.tell_prize(target);
        Ok(())
    }

    /// A beaten ship of `tl-combat`'s becomes one of ours.
    fn take_beaten(&mut self, target: EntityId) -> Result<(), Refusal> {
        let got = self.combat.as_mut().ok_or(Refusal::Invalid)?.hand_over(target)?;
        let lent = Ship {
            // Numbers of ships come round again after a restart, and this one may be saved.
            item: ItemId(rand::random()),
            owner: NOBODY,
            levers: PilotInput { mode: got.state.visible.mode, ..PilotInput::default() },
            state: got.state,
            at: None,
            was: Was::default(),
            doors: CabinDoors::default(),
            air: airlock::filled(&got.model, &[]),
            model: got.model,
            excused: true,
            lent: true,
            prize: true,
            pilot: None,
            waiting: None,
            queued: None,
            stowed: None,
            lane: None, bound: None, onward: None, course: None, along: None,
        };
        let item = lent.item;
        self.ships.insert(target, lent);
        self.prizes.insert(target, Prize { name: got.name, bounty: got.bounty, crew: got.crew, manned: false, called: false, freighter: got.freighter, job: got.tag.filter(|_| got.freighter), hold: None, cuts: BTreeMap::new(), taken: false, sold: false, seen: self.tick, until: None, lies: None });
        self.jobs.know_prize(item, true);
        self.fill_hold(target, got.hold);
        Ok(())
    }

    /// The pilot of either ship lets go.
    pub(super) fn let_go(&mut self, ship: EntityId) -> Result<(), Refusal> {
        let held = |(id, p): (&EntityId, &Prize)| p.hold.as_ref().filter(|h| h.by == ship || *id == ship).map(|_| *id);
        let id = self.prizes.iter().find_map(held).ok_or(Refusal::Gone)?;
        self.part(id);
        Ok(())
    }

    /// Whether a ship may have another on her clamps where she is: in space, and free.
    fn may_hold(&self, s: &ShipState) -> bool {
        !s.is_down() && self.world.sample(&s.pose, self.tick).air_density <= 0.0
    }

    fn part(&mut self, id: EntityId) {
        let Some(hold) = self.prizes.get_mut(&id).and_then(|p| p.hold.take()) else { return };
        if let Some(s) = self.ships.get_mut(&id) {
            // Away from whoever held her.
            let out = s.state.pose.rot * (hold.to.rot.inverse() * hold.to.pos.normalize_or(DVec3::X));
            s.state.vel.linear += out * PUSH;
            s.state.vel.angular = DVec3::ZERO;
        }
        self.tell_prize(id);
    }

    fn tell_prize(&mut self, id: EntityId) {
        self.tells.extend(self.prize_news(id).map(|t| (To::Seers(id), t)));
    }

    /// What anybody who sees a ship should know of her, if she is a prize.
    pub(super) fn prize_news(&self, id: EntityId) -> Option<Tell> {
        let p = self.prizes.get(&id)?;
        Some(Tell::Prize { ship: id, held: p.hold.as_ref().map(|h| h.by), taken: p.taken, locked: self.crew_fights(id) })
    }

    /// Where any ship is. For tests and moderators' tools.
    pub fn ship_pose(&self, id: EntityId) -> Option<Pose> {
        self.ships.get(&id).map(|s| s.state.pose)
    }

    // Doors

    /// Whether using this door does something else than open or shut it: her crew keep her doors
    /// locked, so somebody outside has to cut, and a door that was cut never shuts again.
    pub(super) fn cut_door(&mut self, who: AccountId, id: EntityId, door: &CabinDoor) -> Option<Result<(), Refusal>> {
        let outside = self.people.get(&who)?.foot.frame != FrameId::Interior(id);
        let locked = self.crew_fights(id);
        let p = self.prizes.get_mut(&id).filter(|_| door.is_outer())?;
        match p.cuts.get_mut(&door.name) {
            Some(c) if c.done >= 1.0 => Some(Err(Refusal::NotAllowed)),
            // Somebody else goes on where the last one stopped.
            Some(c) => {
                c.by = who;
                Some(Ok(()))
            }
            None if outside && locked && self.ships.get(&id)?.doors.heading(&door.name) == 0.0 => {
                p.cuts.insert(door.name.clone(), Cut { by: who, done: 0.0 });
                Some(Ok(()))
            }
            None => None,
        }
    }

    /// Whether any of her own crew are still fighting for her.
    pub(super) fn crew_fights(&self, id: EntityId) -> bool {
        self.prizes.get(&id).is_some_and(|p| !p.taken && p.crew > 0)
    }

    /// Her crew take up arms, where fighting on foot is on. Those who find no room do not count.
    fn man_prize(&mut self, id: EntityId) {
        let Some(crew) = self.prizes.get(&id).map(|p| p.crew) else { return };
        if let (Some(p), true) = (self.prizes.get_mut(&id), self.fight.is_some()) {
            p.called = true;
        }
        let kinds: Vec<_> = CREW.into_iter().cycle().take(crew).collect();
        let Some(there) = self.fight(|f, h| f.man(h, id, &kinds)).filter(|n| *n > 0) else { return };
        if let Some(p) = self.prizes.get_mut(&id) {
            (p.crew, p.manned) = (there, true);
        }
    }

    /// Notices that the last of a prize's crew is out of the fight.
    fn watch_crews(&mut self) {
        let Some(f) = &self.fight else { return };
        let beaten: Vec<_> = self.prizes.iter().filter(|(id, p)| p.manned && p.crew > 0 && f.holds(**id) != Holds::Crew).map(|(id, _)| *id).collect();
        for id in beaten {
            self.beat_crew(id);
        }
    }

    /// Her crew are dead, out cold, or have given up.
    pub(super) fn beat_crew(&mut self, id: EntityId) {
        if let Some(p) = self.prizes.get_mut(&id) {
            p.crew = 0;
            self.tell_prize(id);
        }
    }

    /// Whether somebody is still by the door, with nothing else in their hands.
    fn is_cutting(&self, who: AccountId, id: EntityId, door: &CabinDoor) -> bool {
        let (Some(p), Some(s)) = (self.people.get(&who), self.ships.get(&id)) else { return false };
        let middle = Pose { pos: p.foot.centre(), ..p.pose() };
        p.gone.is_none() && p.seat.is_none() && p.foot.carrying.is_none() && self.aboard(&middle, id, s).is_some_and(|at| Cabin::in_reach(at, door.middle()))
    }

    fn step_cuts(&mut self) {
        let mut news = Vec::new();
        let mut prizes = std::mem::take(&mut self.prizes);
        for (id, p) in &mut prizes {
            let Some(cabin) = self.ships.get(id).and_then(|s| cabin(&s.model)) else { continue };
            for (name, cut) in &mut p.cuts {
                let Some(door) = cabin.door(name) else { continue };
                if cut.done < 1.0 {
                    if !self.is_cutting(cut.by, *id, door) {
                        continue;
                    }
                    let was = cut.done;
                    cut.done = (cut.done + TICK_DT / CUT).min(1.0);
                    // Told in twentieths.
                    if (was * 20.0).floor() != (cut.done * 20.0).floor() || was == 0.0 {
                        news.push((*id, GameEvent::PointChanged { target: *id, point: format!("cut_{name}"), open: cut.done as f32 }));
                    }
                }
                if cut.done >= 1.0 && self.ships[id].doors.heading(name) < 1.0 {
                    let was = self.ship_doors(*id);
                    if let Some(s) = self.ships.get_mut(id) {
                        s.air.forget(name);
                        s.doors.set(name, true);
                    }
                    self.tell_ship_doors(*id, was);
                }
            }
        }
        self.prizes = prizes;
        for (id, event) in news {
            self.send_seen(id, event);
        }
    }

    // Her controls

    /// Whether a seat aboard may be taken, as far as being a prize goes. `true` if she is there for the taking.
    pub(super) fn prize_seat(&self, ship: EntityId) -> Result<bool, Refusal> {
        match self.prizes.get(&ship) {
            Some(p) if p.sold || p.freighter || self.crew_fights(ship) => Err(Refusal::NotAllowed),
            Some(p) => Ok(!p.taken),
            None => Ok(false),
        }
    }

    /// Somebody sat down at her controls.
    pub(super) fn take_prize(&mut self, who: AccountId, ship: EntityId) {
        let Some(p) = self.prizes.get_mut(&ship).filter(|p| !p.taken) else { return };
        p.taken = true;
        if let Some(s) = self.ships.get_mut(&ship) {
            s.owner = who;
        }
        self.tell_prize(ship);
    }

    // Time

    /// Keeps every prize that is held where she is held. Call when all ships have moved, before people do.
    pub(super) fn hold_prizes(&mut self) {
        // In a day a wreck would drift anywhere, or fall on a moon. So she lies still until somebody takes hold of her.
        for (id, p) in self.prizes.iter_mut().filter(|(_, p)| p.until.is_some()) {
            let Some(s) = self.ships.get_mut(id) else { continue };
            let about = p.seen.0 + 2 * SECOND > self.tick.0;
            if p.hold.is_some() || about && (p.taken || p.lies.is_none()) {
                p.lies = None;
                continue;
            }
            (s.state.pose, s.state.vel) = (*p.lies.get_or_insert(s.state.pose), Velocity::default());
        }
        let mut loose = Vec::new();
        for (id, p) in &self.prizes {
            let Some(hold) = &p.hold else { continue };
            let Some(by) = self.ships.get(&hold.by).map(|s| s.state.clone()).filter(|s| self.may_hold(s)) else {
                loose.push(*id);
                continue;
            };
            let Some(s) = self.ships.get(id) else { continue };
            // A ship that is suddenly somewhere else went without her.
            let was = self.world.change_frame(&s.state.pose, &s.state.vel, by.pose.frame, self.tick);
            let far = hold.from.0.length().max(hold.to.pos.length()) + 100.0 + by.vel.linear.length() * TICK_DT * 4.0;
            if was.is_none_or(|(w, _)| w.pos.distance(by.pose.pos) > far) {
                loose.push(*id);
                continue;
            }
            let (pos, rot) = hold.now(self.tick);
            let s = self.ships.get_mut(id).expect("just seen");
            let spin = by.pose.rot * by.vel.angular;
            let off = by.pose.rot * pos;
            s.state.pose = Pose { frame: by.pose.frame, pos: by.pose.pos + off, rot: (by.pose.rot * rot).normalize() };
            s.state.vel = Velocity { linear: by.vel.linear + spin.cross(off), angular: s.state.pose.rot.inverse() * spin };
        }
        for id in loose {
            self.part(id);
        }
        self.step_cuts();
        self.watch_crews();
    }

    /// A ship with another on her clamps is as heavy as both. Call when cargo has been weighed.
    pub(super) fn weigh_prizes(&mut self) {
        for (id, p) in &self.prizes {
            let Some(hold) = &p.hold else { continue };
            let Some(more) = self.ships.get(id).map(|s| s.state.mass(&self.specs[&s.model])) else { continue };
            if let Some(by) = self.ships.get_mut(&hold.by) {
                let load = &mut by.state.cargo;
                let all = load.mass + more;
                (load.at, load.mass) = (load.at * (load.mass / all), all);
            }
        }
    }

    /// Once a second: sells those that got to a port, and clears away those nobody wants.
    pub(super) fn tend_prizes(&mut self) {
        let ids: Vec<_> = self.prizes.keys().copied().collect();
        for id in ids {
            let (Some(s), Some(p)) = (self.ships.get(&id), self.prizes.get(&id)) else {
                self.prizes.remove(&id);
                continue;
            };
            let at_port = s.at.is_some() && s.was.down || p.hold.is_some() && self.combat.as_ref().is_some_and(|c| c.near_port(id));
            if p.taken && !p.sold && at_port {
                self.sell_prize(id);
            }
            let there = self.in_system(&self.ships[&id].state.pose);
            let inside = |f: FrameId| f == FrameId::Interior(id) || f == FrameId::Beside(id);
            let used = self.people.values().any(|p| inside(p.foot.frame));
            // They were aboard when the server stopped.
            if self.fight.is_some() && !self.prizes[&id].called && self.crew_fights(id) {
                self.man_prize(id);
            }
            // Without fighting on foot, her crew give up to the first who gets in.
            if !self.prizes[&id].manned && self.crew_fights(id) && self.people.values().any(|p| p.foot.frame == FrameId::Interior(id)) {
                self.beat_crew(id);
            }
            let near = used || self.people.values().any(|p| self.in_system(&p.pose()).distance(there) < ABOUT);
            let (tick, may_lie) = (self.tick, self.may_lie(id));
            let Some(p) = self.prizes.get_mut(&id) else { continue };
            if near {
                p.seen = tick;
            }
            let given_up = p.seen.0 + LEFT * SECOND < tick.0;
            match p.until {
                _ if used || near && !p.sold => {}
                Some(until) if !p.sold && self.now < until => {}
                None if !p.sold && !given_up => {}
                None if !p.sold && !p.freighter && may_lie => self.make_wreck(id),
                _ => self.remove_prize(id, false),
            }
        }
        let mut wrecks: Vec<_> = self.prizes.iter().filter_map(|(id, p)| Some((p.until?, *id))).filter(|(_, id)| !self.about(*id)).collect();
        wrecks.sort();
        let over = self.prizes.values().filter(|p| p.until.is_some()).count().saturating_sub(WRECKS);
        for (_, id) in wrecks.into_iter().take(over) {
            self.remove_prize(id, false);
        }
    }

    // Wrecks

    /// Those nobody has taken, each with when she is cleared away.
    pub(super) fn untaken_wrecks(&self) -> impl Iterator<Item = (EntityId, u64)> + '_ {
        self.prizes.iter().filter(|(_, p)| !p.taken && !p.sold).filter_map(|(id, p)| Some((*id, p.until?)))
    }
    pub(super) fn holder_of(&self, id: EntityId) -> Option<EntityId> {
        self.prizes.get(&id)?.hold.as_ref().map(|h| h.by)
    }
    pub(super) fn is_sold(&self, id: EntityId) -> bool {
        self.prizes.get(&id).is_some_and(|p| p.sold)
    }
    pub(super) fn prize_name(&self, id: EntityId) -> Option<String> {
        self.prizes.get(&id).map(|p| p.name.clone())
    }

    /// Whether anybody was near in the last two seconds.
    fn about(&self, id: EntityId) -> bool {
        self.prizes.get(&id).is_some_and(|p| p.seen.0 + 2 * SECOND > self.tick.0)
    }

    /// Whether she can drift where she is for a day: in space, and on nobody's clamps.
    fn may_lie(&self, id: EntityId) -> bool {
        self.ships.get(&id).is_some_and(|s| self.may_hold(&s.state)) && self.prizes.get(&id).is_some_and(|p| p.hold.is_none())
    }

    /// A beaten raider nobody came for. She lies there for a day, for whoever finds her.
    pub(super) fn leave_wreck(&mut self, id: EntityId) {
        let free = self.combat.as_ref().and_then(|c| c.may_board(id).ok()).is_some_and(|s| self.may_hold(s));
        if free && self.take_beaten(id).is_ok() {
            self.make_wreck(id);
        }
    }

    /// Her crew have been fetched, and what players left in her is brought in. All else stays as it is.
    fn make_wreck(&mut self, id: EntityId) {
        self.beat_crew(id);
        self.fight(|f, _| f.forget_crew(id));
        let Some((item, pose)) = self.ships.get(&id).map(|s| (s.item, s.state.pose)) else { return };
        if let Some(p) = self.prizes.get_mut(&id) {
            p.lies = Some(pose);
        }
        self.bring_in_crates(item, &pose, |owner| owner != tl_jobs::finders_keepers());
        if let Some(p) = self.prizes.get_mut(&id) {
            (p.until, p.manned, p.called) = (Some(self.now + WRECKED), false, true);
        }
        if let Some(r) = self.prize_record(id, false) {
            if let Err(e) = self.jobs.ledger_mut().commit(Batch { tx: TxId(rand::random()), entries: Vec::new(), records: vec![r] }) {
                log("a wreck", e);
            }
        }
    }

    /// Brings the crates of some owners out of a hold to the port nearest to here.
    fn bring_in_crates(&mut self, ship: ItemId, pose: &Pose, whose: impl Fn(AccountId) -> bool) {
        let site = crate::deals::freight_site(self.nearest_port(pose).map(|(i, _)| self.stations[i].key));
        let ledger = self.jobs.ledger();
        let crates: Vec<_> = ledger.items_at(&tl_ledger::Place::Ship(ship)).filter(|i| ledger.holder(*i).is_some_and(|h| whose(h.owner))).collect();
        for c in crates {
            if let Err(e) = self.jobs.bring_ashore(Ctx::new(TxId(rand::random()), self.now), c, site) {
                log("a crate in a prize", e);
            }
        }
    }

    /// Pays everybody in either ship the same.
    fn sell_prize(&mut self, id: EntityId) {
        let Some(p) = self.prizes.get(&id) else { return };
        let by = p.hold.as_ref().map(|h| h.by);
        let aboard = |f: FrameId| matches!(f, FrameId::Interior(s) | FrameId::Beside(s) if s == id || Some(s) == by);
        let crew: Vec<_> = self.people.iter().filter(|(_, p)| p.gone.is_none() && aboard(p.foot.frame)).map(|(a, _)| *a).collect();
        let hull = self.combat.as_ref().map_or(0.0, |c| c.hull_left(id));
        let price = (p.bounty as f64 * PRICE * (SCRAP + (1.0 - SCRAP) * hull)) as i64;
        let share = price / (crew.len() as i64).max(1);
        if crew.is_empty() || share <= 0 {
            return; // when somebody is here to be paid
        }
        let shares: Vec<_> = crew.iter().map(|a| (*a, share)).collect();
        // Together, or a server that stops here would sell her again.
        let mut ctx = Ctx::new(TxId(rand::random()), self.now);
        ctx.records.extend(self.prize_record(id, true));
        if let Err(e) = self.jobs.reward(ctx, &shares) {
            return log("prize money", e);
        }
        let news = tl_combat::encode(&Tell::Sold { name: p.name.clone(), share });
        for a in crew {
            self.send(a, ToClient::Combat(news.clone()));
        }
        if let Some(p) = self.prizes.get_mut(&id) {
            p.sold = true;
        }
        if let Some(s) = self.ships.get_mut(&id) {
            s.owner = NOBODY;
        }
        self.wreck_sold(id);
        // Her new crew are on their way.
        let seated: Vec<_> = self.people.iter().filter(|(_, p)| p.seat.as_ref().is_some_and(|s| s.ship == id)).map(|(a, _)| *a).collect();
        for a in seated {
            let _ = self.leave_seat(a); // they may stay sitting if there is nowhere to stand
        }
    }

    /// She is gone: blown up, or sold or left. Then the harbour's tugs bring in what players left aboard.
    fn remove_prize(&mut self, id: EntityId, blown_up: bool) {
        if let Some((item, pose)) = self.ships.get(&id).map(|s| (s.item, s.state.pose)) {
            let port = self.nearest_port(&pose).map(|(i, _)| self.stations[i].key);
            self.clear_hold(item, if blown_up { None } else { Some(crate::deals::freight_site(port)) });
            self.jobs.know_prize(item, false);
            let records = [KIND_PRIZE, KIND_SYSTEMS].map(|kind| RecordChange::delete(kind, key(item))).into();
            if let Err(e) = self.jobs.ledger_mut().commit(Batch { tx: TxId(rand::random()), entries: Vec::new(), records }) {
                log("forgetting a prize", e);
            }
        }
        self.prizes.remove(&id);
        self.end_loan(id);
    }

    /// Prizes stay behind when people go to another server: theirs are given up, and the crates they have
    /// in anybody's are brought in, where the move finds them.
    pub(super) fn leave_prizes(&mut self, who: &[AccountId]) {
        let all: Vec<_> = self.prizes.iter().filter_map(|(id, p)| Some((*id, p.taken, self.ships.get(id)?))).map(|(id, taken, s)| (id, taken && who.contains(&s.owner), s.item, s.state.pose)).collect();
        for (id, theirs, item, pose) in all {
            if theirs {
                self.remove_prize(id, false);
                self.combat.iter_mut().for_each(|c| c.remove(id));
                continue;
            }
            self.bring_in_crates(item, &pose, |owner| who.contains(&owner));
        }
        self.pass_on_notices();
    }

    /// Empties a hold: what nobody has picked up is gone, and players' crates go to this site, or with the ship.
    fn clear_hold(&mut self, ship: ItemId, site: Option<&str>) {
        let aboard: Vec<_> = self.jobs.ledger().items_at(&tl_ledger::Place::Ship(ship)).collect();
        for item in aboard {
            let found = self.jobs.ledger().holder(item).is_some_and(|h| h.owner == tl_jobs::finders_keepers());
            let ctx = Ctx::new(TxId(rand::random()), self.now);
            let done = match site.filter(|_| !found) {
                Some(site) => self.jobs.bring_ashore(ctx, item, site),
                None => self.jobs.destroy(ctx, item),
            };
            if let Err(e) = done {
                log("a crate in a prize", e);
            }
        }
        self.pass_on_notices();
    }

    // Her hold, and saving her

    /// The ship that has this job's freighter on its clamps.
    pub(super) fn holder_for(&self, job: u64) -> Option<EntityId> {
        self.prizes.values().find(|p| p.job == Some(job))?.hold.as_ref().map(|h| h.by)
    }

    fn fill_hold(&mut self, id: EntityId, goods: Vec<String>) {
        let Some(item) = self.ships.get(&id).map(|s| s.item) else { return };
        let mut ctx = Ctx::new(TxId(rand::random()), self.now);
        ctx.records.extend(self.prize_record(id, false));
        ctx.records.extend(self.combat.as_ref().and_then(|c| c.record(id)).map(|r| RecordChange::put(KIND_SYSTEMS, key(item), r)));
        if let Err(e) = self.jobs.stock_prize(ctx, item, &goods) {
            log("the hold of a prize", e);
        }
        self.pass_on_notices();
    }

    fn prize_record(&self, id: EntityId, sold: bool) -> Option<RecordChange> {
        let (p, s) = (self.prizes.get(&id)?, self.ships.get(&id)?);
        let crew = if p.taken { 0 } else { self.fight.as_ref().filter(|_| p.manned).map_or(p.crew, |f| f.fighting(id).min(p.crew)) };
        let saved = Saved {
            name: p.name.clone(),
            model: s.model.clone(),
            ship: self.saved_ship(s),
            bounty: p.bounty,
            crew,
            freighter: p.freighter,
            job: p.job,
            taken: p.taken.then_some(s.owner),
            sold: sold || p.sold,
            held: p.hold.as_ref().and_then(|h| self.ships.get(&h.by)).map(|s| s.item),
            cuts: p.cuts.iter().map(|(door, c)| (door.clone(), c.done)).collect(),
            until: p.until,
        };
        Some(RecordChange::put(KIND_PRIZE, key(s.item), serde_json::to_vec(&saved).expect("finite numbers")))
    }

    pub(super) fn prize_records(&self) -> Vec<RecordChange> {
        self.prizes.keys().filter_map(|id| self.prize_record(*id, false)).collect()
    }

    /// Puts the prizes of the last run back, before the crates and the people in them, and before combat.
    pub(super) fn open_prizes(&mut self) -> Result<(), String> {
        let rows = self.jobs.ledger_mut().records(KIND_PRIZE).map_err(|e| e.to_string())?;
        let mut held = Vec::new();
        for (k, row) in rows {
            let Ok(item) = u128::from_str_radix(&k, 16).map(ItemId) else { continue };
            self.jobs.know_prize(item, true);
            let saved = serde_json::from_slice::<Saved>(&row).map_err(|e| log("a saved prize is unreadable", e)).ok();
            let back = saved.and_then(|p| p.ship.restore(self.specs.get(&p.model)?).filter(|s| self.is_there(s.pose.frame)).map(|s| (p, s)));
            let Some((p, state)) = back else {
                self.clear_hold(item, Some(crate::deals::freight_site(None)));
                self.jobs.know_prize(item, false);
                continue;
            };
            let id = self.new_id();
            let levers = p.ship.levers().unwrap_or(PilotInput { mode: state.visible.mode, ..PilotInput::default() });
            let ship = Ship {
                item,
                owner: p.taken.filter(|_| !p.sold).unwrap_or(NOBODY),
                levers,
                state,
                at: None,
                was: Was::default(),
                doors: CabinDoors::default(),
                air: airlock::filled(&p.model, &p.ship.air),
                model: p.model,
                excused: true,
                lent: true,
                prize: true,
                pilot: None,
                waiting: None,
                queued: None,
                stowed: None,
                lane: None, bound: None, onward: None, course: None, along: None,
            };
            let lies = ship.state.pose;
            self.ships.insert(id, ship);
            held.extend(p.held.map(|by| (id, by)));
            let cuts = p.cuts.into_iter().map(|(door, done)| (door, Cut { by: NOBODY, done })).collect();
            self.prizes.insert(id, Prize { name: p.name, bounty: p.bounty, crew: p.crew, manned: false, called: false, freighter: p.freighter, job: p.job, hold: None, cuts, taken: p.taken.is_some(), sold: p.sold, seen: self.tick, lies: p.until.map(|_| lies), until: p.until });
        }
        for (id, by) in held {
            let hold = self.held_again(id, by);
            if let Some(p) = self.prizes.get_mut(&id) {
                p.hold = hold;
            }
        }
        Ok(())
    }

    /// The clamps as they were, if the two ships still lie together.
    fn held_again(&self, id: EntityId, by: ItemId) -> Option<Hold> {
        let (by, me) = self.ships.iter().find(|(_, s)| s.item == by)?;
        let her = self.ships.get(&id)?;
        let to = alongside((&me.model, &self.specs[&me.model]), (&her.model, &self.specs[&her.model]))?;
        let (pose, _) = self.world.change_frame(&her.state.pose, &her.state.vel, me.state.pose.frame, self.tick)?;
        let turn = me.state.pose.rot.inverse();
        let from = (turn * (pose.pos - me.state.pose.pos), turn * pose.rot);
        (from.0.length() < to.pos.length() + NEAR).then(|| Hold { by: *by, seconds: (from.0.distance(to.pos) / DRAW).max(LEAST), to, from, since: self.tick })
    }

    /// She blew up. Whoever was in her or beside her is hurt, and is in the ship that held her, or out in the open.
    pub(super) fn prize_lost(&mut self, id: EntityId) {
        let by = self.prizes.get(&id).and_then(|p| p.hold.as_ref()).map(|h| h.by);
        let job = self.prizes.get(&id).and_then(|p| p.job);
        let Some(state) = self.ships.get(&id).map(|s| s.state.clone()) else { return };
        let caught = |f: FrameId| f == FrameId::Interior(id) || f == FrameId::Beside(id);
        let there: Vec<_> = self.people.iter().filter(|(_, p)| caught(p.foot.frame)).map(|(a, p)| (*a, p.id, p.pose())).collect();
        for (who, body, pose) in there {
            self.empty_seat(who);
            let mut foot = standing(&pose.out_of(&state.pose));
            foot.vel = state.vel.linear;
            if let Some(by) = by {
                bring_in(&mut foot, by, &self.around());
            }
            if let Some(p) = self.people.get_mut(&who) {
                (foot.last_input_yaw, foot.last_input_pitch) = (p.foot.last_input_yaw, p.foot.last_input_pitch);
                (p.foot, p.fell_from) = (foot, by.map(|b| (b, self.tick)));
            }
            self.fight(|f, h| f.hurt_aboard(h, body, BLAST, true));
        }
        self.remove_prize(id, true);
        if let Some(tag) = job {
            self.hired_news(&tl_combat::Happened::ConvoyLost { ship: id, tag: Some(tag), by: Vec::new() });
        }
    }
}
