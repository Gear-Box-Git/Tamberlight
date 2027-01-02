//! Patrols on their rounds. Now and then one comes by a ship in flight where there is law, and looks her
//! over with its scanner. If something in the hold shows, or a checkpoint is out, she is told to hold
//! still: her pilot pays, talks, hides the goods or runs, as on foot, and the patrol comes alongside. A
//! ship that runs is shot at until she is caught or away. `patrols.rs` is for ships with an outlaw aboard.

use super::{patrols::{light, ABOARD, LOST, STILL}, *};
use crate::fight::{ships::Chased, Searching, ShipStop};
use tl_core::fight::{StopEnd, StopWhy};
use tl_law::{stop::Load, Level};
use tl_systems::Status;

/// They scan from this near, metres, and it takes this long, seconds.
const SCANS: f64 = 4_500.0;
const SCANNING: u32 = 8;
/// They go on with their round if they could not catch up with her in this long, seconds.
const GIVES_UP: u32 = 180;
/// Seconds a ship has to slow down before she is running.
const TO_SLOW: u32 = 45;
/// Seconds of holding still before they are alongside, and then done.
const ALONGSIDE: u32 = 8;
/// Seconds a ship that ran has to hold still, or lie dead, before they have her.
const CAUGHT: u32 = 15;
const DEAD: u32 = 5;
/// They chase nobody for longer than this over what may be in a hold, seconds.
const CHASE: u32 = 420;
/// They wait no longer than this for their officers, seconds.
const WAITS: u32 = 100;
/// Nobody is looked over within this long of a shot, seconds.
const PEACE: f64 = 30.0;
/// A ship that cannot be looked over when her turn comes is tried again after this long, seconds.
const LATER: i64 = 45;

/// By ship.
#[derive(Default)]
pub(super) struct Rounds {
    /// When a patrol next comes by, Unix seconds.
    due: BTreeMap<EntityId, i64>,
    pub out: BTreeMap<EntityId, Round>,
    /// Ships with a patrol's collar on an outer door, which keeps their air in: her item, and the door.
    pub collars: BTreeMap<EntityId, (ItemId, String)>,
}

#[derive(Clone, Copy)]
pub(super) struct Round {
    pub tag: u64,
    pub what: Chased,
    stage: Stage,
    /// Seconds of this stage.
    gone: u32,
    still: u32,
    dead: u32,
    /// Officers have been sent aboard.
    boarded: bool,
}

#[derive(Clone, Copy, PartialEq)]
enum Stage {
    /// On the way, and then scanning for this many seconds.
    Scans(u32),
    Stopped,
    /// It is over, and they wait for their officers.
    Leaves,
    Runs,
}

impl<S: Storage> Game<S> {
    /// Once a second, after the patrols that are after somebody.
    pub(super) fn step_rounds(&mut self) {
        self.step_collars();
        if self.fight.is_none() || self.combat.is_none() {
            return;
        }
        let all: Vec<_> = self.rounds.out.keys().copied().collect();
        for ship in all {
            self.fly_round(ship);
        }
        let now = self.now as i64;
        let ships = &self.ships;
        self.rounds.due.retain(|s, _| ships.contains_key(s));
        for (ship, at, who) in self.in_flight() {
            let Some((c, every, _)) = self.fight(|f, h| f.round(h, ship, &at)).flatten() else { continue };
            let next = |from: i64| from + (every as f64 * (0.5 + rand::random::<f64>())) as i64;
            let due = *self.rounds.due.entry(ship).or_insert_with(|| next(now));
            if due > now || every <= 0 {
                continue;
            }
            let came = self.may_be_looked_over(ship, who) && self.send_round(&c);
            self.rounds.due.insert(ship, if came { next(now) } else { now + LATER });
        }
    }

    /// Ships in flight with somebody at the controls.
    fn in_flight(&self) -> Vec<(EntityId, Pose, AccountId)> {
        let flown = |(who, p): (&AccountId, &Person)| {
            let ship = p.seat.as_ref().filter(|s| s.name == PILOT && p.gone.is_none())?.ship;
            let s = self.ships.get(&ship).filter(|s| !s.state.is_down() && !s.in_store())?;
            Some((ship, s.state.pose, *who))
        };
        self.people.iter().filter_map(flown).collect()
    }

    fn may_be_looked_over(&self, ship: EntityId, who: AccountId) -> bool {
        let (Some(fight), Some(q)) = (&self.fight, self.combat.as_ref().and_then(|c| c.quarry(ship))) else { return false };
        // Near a port the guards on foot do it, and near the ground nobody can hold still.
        let calm = !q.burning && !q.held && q.fired > PEACE && q.status == Status::Working;
        calm && !self.rounds.out.contains_key(&ship) && !self.patrols.after(ship) && !fight.wanted_ships().contains(&ship) && fight.may_look(who)
    }

    /// Sends a patrol past this ship. Whether one could be spared.
    pub(super) fn send_round(&mut self, c: &Chased) -> bool {
        let tag = self.patrols.new_tag();
        let sent = self.dispatch(c, tag, light(c.patrol));
        if sent {
            self.rounds.out.insert(c.ship, Round { tag, what: *c, stage: Stage::Scans(0), gone: 0, still: 0, dead: 0, boarded: false });
        }
        sent
    }

    /// For tests and test worlds: the next round comes by this player's ship.
    pub fn round_now(&mut self, who: AccountId) {
        if let Some((ship, ..)) = self.in_flight().into_iter().find(|f| f.2 == who) {
            self.rounds.due.insert(ship, 0);
        }
    }

    /// One second of a round.
    fn fly_round(&mut self, ship: EntityId) {
        let Some(mut r) = self.rounds.out.get(&ship).copied() else { return };
        let (Some(s), Some(combat), Some(fight)) = (self.ships.get(&ship), &self.combat, &self.fight) else { return self.round_over(ship, None) };
        if fight.wanted_ships().contains(&ship) {
            // Somebody else's business now, and these know where she is.
            self.leave_to_chase(ship, r);
            return;
        }
        let pilot = self.in_flight().into_iter().find(|f| f.0 == ship).map(|f| f.2);
        let who = pilot.or(s.pilot).unwrap_or(s.owner);
        let Some(q) = combat.quarry(ship) else { return self.round_over(ship, None) };
        let at = s.state.pose;
        let here = self.in_system(&at);
        let near = combat.patrols().filter(|p| p.tag == r.tag && p.working).map(|p| (p.id, self.in_system(&p.pose).distance(here)));
        let Some((first, far)) = near.min_by(|a, b| a.1.total_cmp(&b.1)) else { return self.round_over(ship, None) };
        r.gone += 1;
        r.still = if s.state.vel.linear.length() < STILL { r.still + 1 } else { 0 };
        r.dead = if q.status == Status::Working { 0 } else { r.dead + 1 };
        let down = s.state.is_down();
        let away = q.burning || far > LOST;
        match r.stage {
            Stage::Scans(_) if away || down || r.gone > GIVES_UP || q.fired < PEACE => return self.round_over(ship, None),
            Stage::Scans(n) if far < SCANS => {
                r.stage = Stage::Scans(n + 1);
                if n == 0 {
                    self.patrol_says(first, "Patrol, coming past. We are scanning you. Hold your course.");
                } else if n >= SCANNING {
                    let load = self.load_of(ship, who);
                    let level = self.fight(|f, h| f.round(h, ship, &at)).flatten().map_or(Level::Calm, |l| l.2);
                    let shows = self.fight(|f, _| f.look_through(&load, level)).unwrap_or(false);
                    let why = if shows {
                        StopWhy::Goods
                    } else if level >= Level::Crackdown {
                        StopWhy::Checkpoint
                    } else {
                        return self.round_over(ship, Some("All in order. Fly safely."));
                    };
                    self.fight(|f, h| f.stop_ship(h, ship, who, first, why, load));
                    self.patrol_says(first, match why {
                        StopWhy::Goods => "Something in your hold is not on your papers. Stop your ship and hold still.",
                        _ => "This is a checkpoint. Stop your ship and hold still while we look her over.",
                    });
                    (r.stage, r.gone, r.still) = (Stage::Stopped, 0, 0);
                }
            }
            Stage::Scans(_) => r.stage = Stage::Scans(0),
            Stage::Stopped => {
                let stop = fight.ship_stop(ship, self.tick);
                match stop {
                    ShipStop::Over(StopEnd::Ran) => {
                        self.patrol_says(first, "She is running. Guns free.");
                        (r.stage, r.gone, r.still) = (Stage::Runs, 0, 0);
                    }
                    ShipStop::Over(how) => {
                        let word = match how {
                            StopEnd::Waved => Some("All in order. Sorry to hold you up."),
                            StopEnd::Fined => Some("Paid, and we take the goods. Nothing goes on record."),
                            StopEnd::Caught => Some("We take what we found, and it goes on your record."),
                            _ => None,
                        };
                        if fight.searching(ship, self.tick) == Searching::No {
                            return self.round_over(ship, word);
                        }
                        word.into_iter().for_each(|w| self.patrol_says(first, w));
                        (r.stage, r.gone) = (Stage::Leaves, 0);
                    }
                    // Flying on, or landing with it, is an answer too.
                    _ if away || down || r.gone > TO_SLOW && r.still == 0 => {
                        self.fight(|f, h| f.ship_runs(h, ship));
                    }
                    ShipStop::Board if far < ABOARD && r.still == ALONGSIDE / 2 => self.patrol_says(first, "Stay just like that. We are coming alongside."),
                    ShipStop::Board if far < ABOARD && r.still > ALONGSIDE => {
                        let locked = self.fight(|f, h| f.round(h, ship, &at)).flatten().is_some_and(|l| l.2 >= Level::Lockdown);
                        match self.fight.as_ref().map_or(Searching::No, |f| f.searching(ship, self.tick)) {
                            Searching::Looks => {}
                            Searching::No if locked && !r.boarded && self.fight(|f, h| f.search_ship(h, ship)) == Some(true) => {
                                r.boarded = true;
                                self.patrol_says(first, "Two of ours are coming aboard. Keep her still while they look round.");
                            }
                            _ => {
                                self.fight(|f, h| f.board_ship(h, ship));
                            }
                        }
                    }
                    _ => {}
                }
            }
            Stage::Leaves if away || down || r.gone > WAITS || fight.searching(ship, self.tick) == Searching::No => return self.round_over(ship, None),
            Stage::Leaves => {}
            Stage::Runs if away || down || r.gone > CHASE => return self.round_over(ship, Some("She is away. Her name is on the list.")),
            Stage::Runs => {
                let caught = far < ABOARD && (r.dead >= DEAD || r.still >= CAUGHT && q.fired > PEACE.min(3.0));
                if caught {
                    let load = self.load_of(ship, who);
                    self.fight(|f, h| f.caught_running(h, who, &load));
                    return self.round_over(ship, Some("That was foolish. What you owe is on your record."));
                }
                let firing = !q.held && r.still < 3 && r.dead == 0;
                self.combat.as_mut().expect("just seen").free_guns(r.tag, firing);
                self.tell_sides(ship);
            }
        }
        self.rounds.out.insert(ship, r);
    }

    fn patrol_says(&mut self, patrol: EntityId, text: &str) {
        if let Some(c) = &mut self.combat {
            c.say(patrol, text);
        }
    }

    /// What is in her that should not be, as a scanner sees it: hot engines draw the eye.
    fn load_of(&self, ship: EntityId, who: AccountId) -> Load {
        let heat = self.combat.as_ref().and_then(|c| c.systems(ship)).map_or(0.0, |(s, _)| s.heat());
        Load { heat: (heat.clamp(0.0, 1.0) * 1000.0) as i64, ..self.hot_goods(who, false) }
    }

    fn round_over(&mut self, ship: EntityId, word: Option<&str>) {
        let Some(r) = self.rounds.out.remove(&ship) else { return };
        self.fight(|f, h| f.let_ship_go(h, ship));
        let speaker = self.combat.as_ref().and_then(|c| c.patrols().find(|p| p.tag == r.tag && p.working).map(|p| p.id));
        if let (Some(id), Some(word)) = (speaker, word) {
            self.patrol_says(id, word);
        }
        if let Some(c) = &mut self.combat {
            c.free_guns(r.tag, false);
            c.recall_patrol(r.tag);
        }
        self.tell_sides(ship);
    }

    /// An outlaw came aboard, or her pilot became one.
    fn leave_to_chase(&mut self, ship: EntityId, r: Round) {
        self.rounds.out.remove(&ship);
        self.fight(|f, h| f.let_ship_go(h, ship));
        let c = self.fight.as_ref().and_then(|f| f.chased().into_iter().find(|c| c.ship == ship)).unwrap_or(r.what);
        self.combat.as_mut().expect("just seen").free_guns(r.tag, false);
        self.take_over(c, r.tag);
        self.tell_sides(ship);
    }
}
