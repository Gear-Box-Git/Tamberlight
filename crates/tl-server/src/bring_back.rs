//! "Bring me back": a way out for someone on foot who is stuck, asked for from the menu or with
//! `/back` in chat.
//!
//! They stop for ten seconds, then stand at the nearest way in of a built place, or in their ship if
//! that is nearer. Far from both they are fetched home, for the price of a tow. So that it is no way
//! to travel or to get out of trouble, moving or being hurt stops it, it is refused in a fight, to
//! the wanted and to prisoners, and it can only be had again after a while. A crate in their hands
//! comes along on the short way and stays behind on the long one.

use super::*;
use tl_core::msg::BackNews;
use tl_sim::first_hit;

/// Typed in chat.
pub(super) const WORD: &str = "/back";
/// Seconds of standing still first.
pub const WAIT: u64 = 10;
/// Seconds until it can be had again.
pub const AGAIN: u64 = 5 * 60;
/// Metres to a place or a ship they can still be said to be at.
const NEAR: f64 = 2_000.0;
/// This close to a building they are put back there, even with a ship closer.
const AT_PLACE: f64 = 300.0;
/// Metres a second between them and a ship they are put into.
const ALONGSIDE: f64 = 50.0;

#[derive(Default)]
pub(super) struct Backs {
    /// Who waits, and when it is time.
    waiting: BTreeMap<AccountId, Tick>,
    /// When it can be had again. Kept here, or joining anew would be a way round it.
    again: BTreeMap<AccountId, Tick>,
    /// The ship each was last in.
    aboard: BTreeMap<AccountId, EntityId>,
}

/// Where someone is put.
enum To {
    Place(FootState),
    /// Home, from too far out to walk.
    Home(FootState),
}

impl<S: Storage> Game<S> {
    /// Sent twice, it is still one wait.
    pub(super) fn ask_back(&mut self, who: AccountId) -> Result<(), Refusal> {
        if self.backs.waiting.contains_key(&who) {
            return Ok(());
        }
        self.may_go_back(who)?;
        if self.backs.again.get(&who).is_some_and(|t| *t > self.tick) {
            return Err(Refusal::Busy);
        }
        self.backs.waiting.insert(who, Tick(self.tick.0 + WAIT * SECOND));
        self.send(who, ToClient::Event(GameEvent::Back(BackNews::Wait { seconds: WAIT as u32 })));
        Ok(())
    }

    fn may_go_back(&self, who: AccountId) -> Result<(), Refusal> {
        let me = self.people.get(&who).ok_or(Refusal::Gone)?;
        let free = me.seat.is_none() && self.fight.as_ref().is_none_or(|f| f.at_peace(who, self.now, self.tick));
        if free { Ok(()) } else { Err(Refusal::NotAllowed) }
    }

    /// Every tick, before people move.
    pub(super) fn step_backs(&mut self, walks: &HashMap<AccountId, FootInput>) {
        for (who, p) in &self.people {
            if let FrameId::Interior(ship) = p.foot.frame {
                self.backs.aboard.insert(*who, ship);
            }
        }
        let waiting: Vec<_> = self.backs.waiting.iter().map(|(who, at)| (*who, *at)).collect();
        for (who, at) in waiting {
            let moves = walks.get(&who).is_some_and(|i| i.jump || i.move_dir.length() > 0.3);
            let here = self.people.get(&who).is_some_and(|p| p.gone.is_none());
            let news = if moves || !here || self.may_go_back(who).is_err() {
                Some(BackNews::Stopped)
            } else if at <= self.tick {
                Some(self.bring_back(who).unwrap_or(BackNews::Stopped))
            } else {
                None
            };
            if let Some(news) = news {
                self.backs.waiting.remove(&who);
                self.send(who, ToClient::Event(GameEvent::Back(news)));
            }
        }
    }

    fn bring_back(&mut self, who: AccountId) -> Option<BackNews> {
        let (mut foot, far) = match self.way_back(who)? {
            To::Place(f) => (f, false),
            To::Home(f) => (f, true),
        };
        let mut fee = 0;
        if far {
            let ctx = Ctx::new(TxId(rand::random()), self.now);
            self.with_crates(|w, jobs, near, _| w.let_go(jobs, near, ctx, who)).map_err(|e| log("letting go before going home", e)).ok()?;
            let had = self.jobs.ledger().credits(who);
            if let Err(e) = self.jobs.fine(Ctx::new(TxId(rand::random()), self.now), who, TOW_FEE) {
                log("fee for being fetched", e);
            }
            fee = had - self.jobs.ledger().credits(who);
        }
        let me = self.people.get_mut(&who)?;
        // The view goes on turning from where the player's own controls are.
        (foot.last_input_yaw, foot.last_input_pitch) = (me.foot.last_input_yaw, me.foot.last_input_pitch);
        (foot.carrying, foot.speed_scale) = if far { (None, 1.0) } else { (me.foot.carrying, me.foot.speed_scale) };
        (me.foot, me.fell_from) = (foot, None);
        self.backs.again.insert(who, Tick(self.tick.0 + AGAIN * SECOND));
        Some(BackNews::Done { fee })
    }

    fn way_back(&self, who: AccountId) -> Option<To> {
        let me = self.people.get(&who)?;
        let around = self.around();
        let into = |ship: EntityId| {
            let mut foot = me.foot;
            bring_in(&mut foot, ship, &around).then_some(foot)
        };
        // Caught inside a ship: another place in it, wherever it flies.
        if let FrameId::Interior(ship) = me.foot.frame {
            return into(ship).map(To::Place);
        }
        let here = me.pose();
        let far = |p: &Pose| self.world.change_frame(p, &Velocity::default(), here.frame, self.tick).map(|(p, _)| p.pos.distance(here.pos));
        let mut places: Vec<_> = tl_sim::spots::ways_in().into_iter().filter_map(|p| Some((far(&p).filter(|d| *d < NEAR)?, p))).collect();
        places.sort_by(|a, b| a.0.total_cmp(&b.0));
        // One that has something standing on it is no way in just now.
        let place = |within: f64| {
            places.iter().take_while(|(d, _)| *d < within).find_map(|(_, p)| {
                let knees = Pose { pos: p.pos + p.up() * 0.4, ..*p };
                first_hit(&around, &knees, p.up() * 1.1, 0.3).is_none().then(|| standing(p))
            })
        };
        let last = self.backs.aboard.get(&who).copied();
        let ship = || {
            let mut near: Vec<_> = self.ships.iter().filter(|(id, s)| s.owner == who || last == Some(**id)).filter_map(|(id, s)| {
                let (at, vel) = self.world.change_frame(&s.state.pose, &s.state.vel, here.frame, self.tick)?;
                let d = at.pos.distance(here.pos);
                (d < NEAR && vel.linear.distance(me.foot.vel) < ALONGSIDE).then_some((d, *id))
            }).collect();
            near.sort_by(|a, b| a.0.total_cmp(&b.0));
            near.into_iter().find_map(|(_, id)| into(id))
        };
        if let Some(foot) = place(AT_PLACE).or_else(ship).or_else(|| place(NEAR)) {
            return Some(To::Place(foot));
        }
        let own = self.jobs.player(who).and_then(|p| self.home(p.first_ship));
        own.or_else(|| Some(standing(&tl_sim::spots::find_spot(&self.world, "corrin_hangar/flat_1")?.foot?))).map(To::Home)
    }
}
