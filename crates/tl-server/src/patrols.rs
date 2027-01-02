//! Patrol ships. They come for ships with an outlaw aboard, hail them, and fire if they will not stop.
//! Whoever holds still, pays, or is shot dead in space is dealt with; whoever gets away is looked for
//! again. Needs the law on foot (`fight`). `fight/ships.rs` knows who is wanted and what it costs.
//! Nothing is saved: after a restart they are simply sent again.

use super::*;
use crate::fight::ships::{Blow, Chased};
use tl_combat::{Happened, Patrol, Side};
use tl_law::spec::Patrol as Sort;
use tl_systems::Status;

/// Tags above this are patrols, below it jobs.
const TAGS: u64 = 1 << 62;
/// How far off they turn up, metres.
const FROM: f64 = 7_000.0;
/// They call from this near, and come aboard from this near, metres.
const HAIL: f64 = 4_500.0;
pub(super) const ABOARD: f64 = 2_500.0;
/// Further than this she has got away, metres.
pub(super) const LOST: f64 = 40_000.0;
/// Seconds to answer a hail.
const GRACE: u64 = 15;
/// Slower than this is holding still, metres a second.
pub(super) const STILL: f64 = 15.0;
/// Seconds of it before they say so, and before they are aboard.
const SEEN_STILL: u32 = 3;
const TAKEN: u32 = 20;
/// Seconds after her last shot in which nobody takes her to have given up.
const COOL: f64 = 3.0;
/// Seconds a ship has to be dead in space before they come aboard.
const DEAD: u32 = 5;
/// Seconds of firing after which one more ship comes to help, for somebody who is hard to catch.
const HELP: u32 = 75;
/// Patrols only start where they have this much air or space under them, metres.
const OPEN_SKY: f64 = 2_000.0;
/// Nor do they start this near the middle of Corrin Ring, metres.
const RING: f64 = 1_500.0;
/// Players' ships within this of a crime are witnesses, metres.
const SEES: f64 = 10_000.0;

#[derive(Default)]
pub(super) struct Patrols {
    /// By the ship they are after.
    chases: BTreeMap<EntityId, Chase>,
    /// When the next may be sent after a ship, Unix seconds.
    again: BTreeMap<EntityId, i64>,
    next: u64,
}

#[derive(Clone, Copy, Debug)]
struct Chase {
    tag: u64,
    what: Chased,
    hailed: Option<u64>,
    firing: bool,
    /// Seconds of it since the last of them came.
    fought: u32,
    still: u32,
    dead: u32,
}

impl Patrols {
    pub fn new_tag(&mut self) -> u64 {
        self.next += 1;
        TAGS + self.next
    }
    /// Whether any are after this ship, or will be again soon.
    pub fn after(&self, ship: EntityId) -> bool {
        self.chases.contains_key(&ship) || self.again.contains_key(&ship)
    }
}

/// Who comes, at each level of threat.
pub(super) fn flight(sort: Sort) -> &'static [&'static str] {
    match sort {
        Sort::OneSeat => &["picket"],
        Sort::Pairs => &["picket", "picket"],
        Sort::Gunships => &["gunship", "picket"],
        Sort::WarshipBoarding => &["warship", "gunship", "picket", "picket"],
    }
}

/// Who comes past on a round, and to help in a chase: nobody brings a second warship.
pub(super) fn light(sort: Sort) -> &'static [&'static str] {
    match sort {
        Sort::WarshipBoarding => &flight(sort)[1..3],
        _ => flight(sort),
    }
}

/// Who answers for a ship the computer flies.
fn master(ship: EntityId) -> AccountId {
    tl_ledger::npc_account(&format!("ship.{}", ship.0))
}

impl<S: Storage> Game<S> {
    /// Once a second.
    pub(super) fn step_patrols(&mut self) {
        let (Some(fight), Some(combat)) = (&self.fight, &mut self.combat) else { return };
        combat.mark_wanted(&fight.wanted_ships());
        let fight = self.fight.as_ref().expect("just seen");
        let chased: BTreeMap<EntityId, Chased> = fight.chased().into_iter().map(|c| (c.ship, c)).collect();
        let now = self.now as i64;
        // Once they are on to somebody they follow her out of their own area too, but not into the belt.
        let wanted = fight.wanted_ships();
        self.patrols.again.retain(|s, t| *t > now && wanted.contains(s));
        let lawless = |s: &EntityId| {
            let at = self.ships.get(s).map(|s| self.in_system(&s.state.pose));
            at.is_none_or(|at| self.world.belt().is_some_and(|b| b.law_area(at).is_some()))
        };
        let going = |s: &EntityId| wanted.contains(s) && !lawless(s);
        let word = |s: &EntityId| match () {
            _ if wanted.contains(s) => Some("Not in there. She is on her own now."),
            _ if fight.outlaws_aboard(*s).is_empty() => Some("That is settled, then. Fly safely."),
            _ => None,
        };
        let over: Vec<_> = self.patrols.chases.keys().filter(|s| !going(s)).map(|s| (*s, word(s))).collect();
        for (ship, word) in over {
            self.call_off(ship, word);
        }
        let on: Vec<_> = self.patrols.chases.values().map(|c| c.what).collect();
        on.iter().for_each(|c| self.chase(c));
        for c in chased.values().filter(|c| on.iter().all(|o| o.ship != c.ship)) {
            self.send_after(c);
        }
    }

    /// Patrols that were with this ship anyway are the first after her.
    pub(super) fn take_over(&mut self, c: Chased, tag: u64) {
        self.patrols.chases.insert(c.ship, Chase { tag, what: c, hailed: None, firing: false, fought: 0, still: 0, dead: 0 });
    }

    fn call_off(&mut self, ship: EntityId, word: Option<&str>) {
        let (Some(c), Some(combat)) = (self.patrols.chases.remove(&ship), &mut self.combat) else { return };
        let speaker = combat.patrols().find(|p| p.tag == c.tag && p.working).map(|p| p.id);
        if let (Some(id), Some(word), true) = (speaker, word, c.hailed.is_some()) {
            combat.say(id, word);
        }
        combat.recall_patrol(c.tag);
        self.tell_sides(ship);
    }

    /// Sends the first ones, or the next after she got away or beat the last.
    fn send_after(&mut self, c: &Chased) {
        let now = self.now as i64;
        if now - c.since < c.arrive || self.patrols.again.contains_key(&c.ship) {
            return;
        }
        let (Some(s), Some(combat)) = (self.ships.get(&c.ship), &self.combat) else { return };
        let Some(q) = combat.quarry(c.ship) else { return };
        if q.burning || s.state.is_down() || q.status != Status::Working {
            return;
        }
        let tag = self.patrols.new_tag();
        if self.dispatch(c, tag, flight(c.patrol)) {
            self.patrols.chases.insert(c.ship, Chase { tag, what: *c, hailed: None, firing: false, fought: 0, still: 0, dead: 0 });
        }
    }

    /// As many of these as the area can spare. Whether any came.
    pub(super) fn dispatch(&mut self, c: &Chased, tag: u64, kinds: &[&str]) -> bool {
        let (Some(s), Some(combat)) = (self.ships.get(&c.ship), &self.combat) else { return false };
        let chases = self.patrols.chases.values().map(|o| (o.what.area, o.tag));
        let busy: Vec<_> = chases.chain(self.rounds.out.values().map(|o| (o.what.area, o.tag))).filter(|o| o.0 == c.area).map(|o| o.1).collect();
        let out = combat.patrols().filter(|p| p.working && busy.contains(&p.tag)).count();
        let room = usize::try_from(c.most).unwrap_or(0).saturating_sub(out).min(kinds.len());
        let Some(at) = self.comes_from(&s.state).filter(|_| room > 0) else { return false };
        let vel = s.state.vel;
        let next = &mut self.next_id;
        let sent = self.combat.as_mut().expect("just seen").send_patrol(&self.world, tag, &kinds[..room], c.ship, &at, vel, &mut || {
            *next += 1;
            EntityId(*next - 1)
        });
        !sent.is_empty()
    }

    /// Somewhere a patrol could have flown in from: off to one side, and above the ground if there is any.
    fn comes_from(&self, s: &ShipState) -> Option<Pose> {
        let up = match s.pose.frame {
            FrameId::Body(b) if self.world.body(b).is_some_and(|b| b.ground.is_some()) => s.pose.pos.normalize_or(DVec3::Y),
            _ => s.pose.rot * DVec3::Y,
        };
        let turn = rand::random::<f64>() * std::f64::consts::TAU;
        for i in 0..8 {
            let side = DQuat::from_axis_angle(up, turn + f64::from(i) * 0.9) * up.any_orthonormal_vector();
            let pos = s.pose.pos + (side + up * 0.35).normalize() * FROM;
            let at = Pose { pos, rot: DQuat::from_rotation_arc(DVec3::NEG_Z, (s.pose.pos - pos).normalize()), ..s.pose };
            let clear = tl_sim::ground_under(&self.world, &at, self.tick).is_none_or(|g| g.height > OPEN_SKY);
            let alone = self.ships.values().all(|o| self.in_system(&o.state.pose).distance(self.in_system(&at)) > FROM / 2.0);
            let ring = self.in_system(&at).distance(self.world.body_pose(tl_world::body::CORRIN, self.tick).pos) < RING;
            if clear && alone && !ring {
                return Some(at);
            }
        }
        None
    }

    /// One second of a chase.
    fn chase(&mut self, c: &Chased) {
        let (Some(s), Some(combat)) = (self.ships.get(&c.ship), &self.combat) else { return };
        let (Some(q), Some(mut chase)) = (combat.quarry(c.ship), self.patrols.chases.get(&c.ship).copied()) else { return };
        let here = self.in_system(&s.state.pose);
        let near = combat.patrols().filter(|p| p.tag == chase.tag && p.working).map(|p: Patrol| (p.id, self.in_system(&p.pose).distance(here)));
        let Some((first, far)) = near.min_by(|a, b| a.1.total_cmp(&b.1)) else {
            // She beat them. The next will know better.
            return self.lose(c, None);
        };
        if q.burning || far > LOST {
            return self.lose(c, Some("She is away. Let them try landing somewhere."));
        }
        let quiet = s.state.vel.linear.length() < STILL && q.fired > COOL;
        chase.still = if quiet && q.status == Status::Working && chase.hailed.is_some() { chase.still + 1 } else { 0 };
        chase.dead = if q.status == Status::Working { 0 } else { chase.dead + 1 };
        let mut word = None;
        let firing = match chase.hailed {
            None if far < HAIL => {
                chase.hailed = Some(self.tick.0);
                let crime = self.fight.as_ref().and_then(|f| f.wanted_for(c.ship)).unwrap_or("a crime");
                word = Some(format!("This is the patrol. You are wanted for {crime}. Stop your ship and hold still, or we fire."));
                false
            }
            None => false,
            // Near a port every gun is locked, theirs too. They wait for her to come out.
            Some(at) => !q.held && chase.still < SEEN_STILL && self.tick.0 > at + GRACE * SECOND,
        };
        if chase.still == SEEN_STILL {
            word = Some("Good. Stay just like that. We are coming aboard.".into());
        } else if firing && !chase.firing {
            word = Some("You had your chance. Guns free.".into());
        }
        chase.fought += u32::from(firing);
        let help = chase.fought >= HELP;
        if help {
            chase.fought = 0;
        }
        let taken = far < ABOARD && (chase.still >= TAKEN || chase.dead >= DEAD);
        let turned = std::mem::replace(&mut chase.firing, firing) != firing;
        self.patrols.chases.insert(c.ship, chase);
        let combat = self.combat.as_mut().expect("just seen");
        combat.free_guns(chase.tag, firing);
        if let Some(word) = word {
            combat.say(first, &word);
        }
        if turned {
            self.tell_sides(c.ship);
        }
        if taken {
            self.patrol_takes(c.ship);
        } else if help {
            self.dispatch(c, chase.tag, &light(c.patrol)[..1]);
        }
    }

    fn lose(&mut self, c: &Chased, word: Option<&str>) {
        self.patrols.again.insert(c.ship, self.now as i64 + c.arrive);
        self.call_off(c.ship, word);
    }

    /// The outlaws aboard go to the mine, and the ship to Corrin, where her owner pays for the trouble.
    fn patrol_takes(&mut self, ship: EntityId) {
        if self.fight(|f, h| f.patrol_takes(h, ship)).unwrap_or(0) == 0 {
            return;
        }
        self.call_off(ship, None);
        self.impound(ship);
    }

    fn impound(&mut self, ship: EntityId) {
        if self.prizes.contains_key(&ship) {
            return;
        }
        let Some((owner, lent)) = self.ships.get(&ship).map(|s| (self.payer(s), s.lent)) else { return };
        self.bring_home(ship);
        if !lent {
            if let Err(e) = self.charge(owner, TxId(rand::random()), combat::RESCUE, Vec::new()) {
                eprintln!("a bill for an impounded ship: {e:?}");
            }
        }
    }

    /// The pilot of `ship` clamps on to an outlaw's ship that lies dead in space: an arrest. `None` if
    /// the one they have marked is no such ship.
    pub(super) fn arrest_ship(&mut self, ship: EntityId) -> Option<Result<(), Refusal>> {
        let (combat, me) = (self.combat.as_ref()?, self.ships.get(&ship)?);
        let target = combat.target_of(ship).filter(|t| combat.side_of(*t) == Some(Side::Wanted))?;
        let them = self.ships.get(&target)?;
        let by = me.pilot?;
        if combat.quarry(target)?.status == Status::Working {
            return Some(Err(Refusal::NotAllowed));
        }
        let (pose, vel) = self.world.change_frame(&them.state.pose, &them.state.vel, me.state.pose.frame, self.tick)?;
        let sizes = (self.specs[&me.model].size.length() + self.specs[&them.model].size.length()) / 2.0;
        if pose.pos.distance(me.state.pose.pos) > sizes + boarding::NEAR || vel.linear.distance(me.state.vel.linear) > boarding::SLOW {
            return Some(Err(Refusal::TooFar));
        }
        let done = self.fight(|f, h| f.hunter_takes(h, by, target, true))?;
        if done.is_ok() {
            self.call_off(target, None);
            self.impound(target);
        }
        Some(done)
    }

    /// What combat had to say that the law minds.
    pub(super) fn law_hears(&mut self, what: &Happened) {
        if self.fight.is_none() {
            return;
        }
        match what {
            Happened::Struck { by, victim, hull, .. } => self.wrong(*by, *victim, if *hull > 0.0 { Blow::Hull } else { Blow::Shield }, None),
            Happened::Down { ship, by } => {
                if let Some(by) = by.first() {
                    self.wrong(*by, *ship, Blow::Stopped, None);
                }
            }
            Happened::Stopped { ship, tag, by } | Happened::ConvoyLost { ship, tag, by } => {
                if let Some(by) = by.first() {
                    self.wrong(*by, *ship, Blow::Stopped, *tag);
                }
            }
            Happened::Beaten { ship, by, tag: Some(tag), .. } if *tag > TAGS => {
                let gone = self.combat.as_ref().is_none_or(|c| c.systems(*ship).is_none_or(|(s, spec)| s.status(spec) == Status::Destroyed));
                if let Some(by) = by.first() {
                    self.wrong(*by, *ship, if gone { Blow::Killed } else { Blow::Stopped }, None);
                }
            }
            _ => {}
        }
    }

    /// A player's ship did this to another ship. Raiders have no rights, and no record.
    fn wrong(&mut self, by: EntityId, on: EntityId, blow: Blow, tag: Option<u64>) {
        let Some(from) = self.ships.get(&by) else { return };
        let from = from.pilot.unwrap_or(from.owner);
        let theirs = self.ships.get(&on).filter(|_| !self.prizes.contains_key(&on)).and_then(|s| Some((self.who_flies(on)?, s.state.pose)));
        let (Some(combat), Some(fight)) = (&self.combat, &self.fight) else { return };
        let (victim, at) = match theirs {
            // An outlaw aboard makes her fair game, whoever flies her.
            Some((who, at)) => (fight.outlaws_aboard(on).first().copied().unwrap_or(who), at),
            None => match combat.side_of(on) {
                // A freighter that has given up counts as a prize for whoever aims, and still has her rights.
                Some(side) if !matches!(side, Side::Trader | Side::Patrol) && !combat.is_freighter(on) => return,
                _ => {
                    // One that has just blown up was last where the gunner is.
                    let at = combat.npc(on).map(|n| n.1.pose).unwrap_or(self.ships[&by].state.pose);
                    (master(on), at)
                }
            },
        };
        if victim == from {
            return;
        }
        let tag = tag.or_else(|| combat.tag_of(on));
        let jammed = tag.is_some_and(|t| self.jams(t, from)) && !self.seen_by_others(&at, by);
        self.fight(|f, h| f.ship_hit(h, from, on, victim, &at, blow, jammed));
    }

    /// Whether this is the freighter that somebody was hired to rob. Their client sees to it that she
    /// cannot call for help.
    fn jams(&self, job: u64, who: AccountId) -> bool {
        self.jobs.job(job).is_some_and(|j| j.has(who) && self.jobs.content().jobs.get(&j.def).is_some_and(|d| d.illegal))
    }

    fn seen_by_others(&self, at: &Pose, by: EntityId) -> bool {
        let there = self.in_system(at);
        let near = |p: &Pose| self.in_system(p).distance(there) < SEES;
        let crew = |ship: EntityId| self.people.values().any(|p| p.foot.frame == FrameId::Interior(ship) && p.gone.is_none());
        self.ships.iter().any(|(id, s)| *id != by && near(&s.state.pose) && crew(*id)) || self.combat.as_ref().is_some_and(|c| c.patrols().any(|p| p.working && near(&p.pose)))
    }

    /// What a patrol looks like to one player: a raider, if she fires on their ship.
    pub(super) fn side_for(&self, who: AccountId, tell: tl_combat::Tell) -> tl_combat::Tell {
        let (tl_combat::Tell::Contact(mut c), Some(combat)) = (tell.clone(), &self.combat) else { return tell };
        let mine = self.people.get(&who).and_then(|p| if let FrameId::Interior(s) = p.foot.frame { Some(s) } else { None });
        if c.side == Side::Patrol && mine.is_some_and(|m| combat.hunts(c.ship, m)) {
            c.side = Side::Raider;
        }
        tl_combat::Tell::Contact(c)
    }

    /// Those aboard hear which side each patrol they see is on now.
    pub(super) fn tell_sides(&mut self, ship: EntityId) {
        let Some(combat) = &self.combat else { return };
        let all: Vec<_> = combat.patrols().map(|p| p.id).collect();
        let mut out = Vec::new();
        for (who, p) in self.people.iter().filter(|(_, p)| p.foot.frame == FrameId::Interior(ship) && p.gone.is_none()) {
            for id in all.iter().filter(|id| p.known.binary_search(id).is_ok()) {
                out.extend(combat.introduce(*id).map(|t| (*who, tl_combat::encode(&self.side_for(*who, t)))));
            }
        }
        for (who, bytes) in out {
            self.send(who, ToClient::Combat(bytes));
        }
    }

    /// An outlaw's ship blew up. Gives whether the patrol has the outlaws now. If another player did it,
    /// they are paid what a dead outlaw is worth.
    pub(super) fn outlaw_lost(&mut self, ship: EntityId, by: Option<EntityId>) {
        let wanted = self.combat.as_ref().is_some_and(|c| c.side_of(ship) == Some(Side::Wanted));
        if !wanted {
            return;
        }
        let hunter = by.and_then(|b| self.ships.get(&b)).and_then(|s| s.pilot);
        if let Some(by) = hunter {
            let _ = self.fight(|f, h| f.hunter_takes(h, by, ship, false));
        } else if self.patrols.chases.get(&ship).is_some_and(|c| c.hailed.is_some()) {
            self.fight(|f, h| f.patrol_takes(h, ship));
            self.call_off(ship, None);
        }
    }
}
