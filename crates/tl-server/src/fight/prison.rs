//! Fines, arrests, marshals, and time in the Hale mine.

use super::*;
use tl_core::fight::Work;
use tl_gear::{armour::Weight, catalogue::Maker};
use tl_law::{
    marshal::Cause as StopCause,
    prison::{Chore, BLOCKS, MOST_CARRIED_KG},
    MINUTE,
};
use tl_ledger::{Holder, MINT};

/// The building, once it stands in `scene()`. Until then nobody can be sent there.
const PLACE: &str = "hale_prison";
/// Grams of ore from one spell of digging.
const SPELL: i64 = 10_000;
const DIG_S: f64 = 6.0;
const MEND_S: f64 = 5.0;
const COOK_S: f64 = 5.0;
/// Working the loose vent open, and finding that another will not move.
const CRAWL_S: f64 = 12.0;
const TUG_S: f64 = 3.0;
/// Inmates this far from the prison, metres, have been taken out of it.
const GROUNDS: f64 = 150.0;
/// Marshals on shift are paid this often.
const PAY_EVERY: i64 = 5 * MINUTE;

pub(super) fn jail() -> Option<(usize, &'static tl_sim::Built)> {
    scene().iter().enumerate().find(|(_, b)| b.name == PLACE)
}

pub(super) fn cell(built: &tl_sim::Built, block: u8) -> Option<Pose> {
    built.place.spawn(&format!("cell_{}", block + 1)).or(built.place.spawns.first()).map(|s| built.out(s.at, s.rot()))
}

impl Fight {
    pub(super) fn every_second(&mut self, h: &mut Here) {
        self.lost_with_ships(h.around);
        self.fill_posts(h);
        self.tend_range(h);
        self.clear_away(h.now);
        let tick = h.tick();
        self.alarm.retain(|_, until| *until > tick);
        for who in self.law.prison.release(h.now, |w| self.fighters.contains_key(&w)) {
            self.law.unsaved = true;
            self.set_free(h, who);
        }
        let players: Vec<_> = self.fighters.iter().filter(|(_, f)| !f.is_npc()).map(|(a, _)| *a).collect();
        for who in players {
            let f = &self.fighters[&who];
            let area = law::area(h.around.outside_frame(&outside(h.around, &f.foot.pose())));
            let (threat, tax) = self.law.threat(area, h.now);
            let left = self.law.prison.left(who, h.now);
            let f = self.fighters.get_mut(&who).expect("just seen");
            let news = f.told.area != Some((area, threat, tax));
            f.told.area = Some((area, threat, tax));
            let was = std::mem::replace(&mut f.told.prison, left);
            let ore = f.ore;
            if news {
                self.me(who, FightEvent::Area { name: law::area_name(area).into(), threat, tax_bp: tax });
            }
            // The client counts the seconds; it is told when they jump, and now and then anyway.
            if left != was && (left.is_none() || was.is_none() || tick.0.is_multiple_of(5 * SECOND) || was.zip(left).is_some_and(|(a, b)| a - b > 2)) {
                let dug = (0..BLOCKS).map(|b| self.law.prison.board(b)).collect();
                self.me(who, FightEvent::Prison { left, block: self.law.prison.block(who).unwrap_or(0), dug, ore });
            }
            self.patrol(h, who, area);
            self.fetch_back(h, who);
            if (tick.0 / SECOND).is_multiple_of(3) && self.law.prison.block(who).is_some() {
                self.draught(h, who);
            }
            // Whoever stays in the game need not leave it to get back what they cannot reach.
            if (tick.0 / SECOND).is_multiple_of(60) {
                self.give_back(h, who);
            }
        }
        if h.now % 60 == 0 {
            self.law.tidy(h.now);
        }
        if std::mem::take(&mut self.law.unsaved) {
            let records = vec![self.law_record()];
            if let Err(e) = h.books.commit(Batch { tx: TxId(rand::random()), entries: Vec::new(), records }) {
                self.law.unsaved = true;
                log("the law's book", e);
            }
        }
    }

    /// Pays marshals for the minutes in which they moved about their area on foot.
    fn patrol(&mut self, h: &mut Here, who: AccountId, area: &str) {
        if !self.law.office.on_shift(who) {
            return;
        }
        let f = &self.fighters[&who];
        if f.online && f.able(h.tick()) && !f.seated && f.foot.vel.length() > 1.0 {
            self.law.acts.entry(who).or_default().push(h.now);
        }
        let first = self.law.acts.get(&who).and_then(|a| a.first().copied());
        if first.is_none_or(|t| h.now - t < PAY_EVERY) {
            return;
        }
        let minutes = self.law.take_minutes(who);
        if let Ok(entries) = self.law.office.pay_shift(who, area, minutes, &mut self.law.book, h.now) {
            let _ = self.pay(h, who, TxId(rand::random()), entries);
        }
    }

    /// Money that goes with a change to the law's book, in one save. The book has changed already,
    /// so a failure puts it back.
    fn pay(&mut self, h: &mut Here, who: AccountId, tx: TxId, entries: Vec<Entry>) -> Result<(), Refusal> {
        let kit = self.fighters.get(&who).ok_or(Refusal::Gone)?.kit.clone();
        let law = self.law_record();
        self.change(h, who, tx, kit, entries, vec![law])
    }

    /// Does something to the law's book and saves it with the money it moves, or not at all.
    fn settle<T>(&mut self, h: &mut Here, who: AccountId, tx: TxId, f: impl FnOnce(&mut Law, i64) -> Option<(Vec<Entry>, T)>) -> Result<T, Refusal> {
        let (book, office, paid) = (self.law.book.clone(), self.law.office.clone(), self.law.paid.clone());
        let done = f(&mut self.law, h.now).ok_or(Refusal::NotAllowed);
        let result = done.and_then(|(entries, out)| {
            let owed: i64 = entries.iter().filter(|e| e.holder.owner == who).map(|e| -e.amount).sum();
            if h.books.credits(who) < owed {
                return Err(Refusal::NotEnoughMoney);
            }
            self.pay(h, who, tx, entries).map(|()| out)
        });
        if result.is_err() {
            (self.law.book, self.law.office, self.law.paid) = (book, office, paid);
        }
        result
    }

    pub(super) fn pay_fines(&mut self, h: &mut Here, who: AccountId, tx: TxId) -> Result<(), Refusal> {
        self.settle(h, who, tx, |law, _| law.book.pay(who).ok().map(|e| (e, ())))?;
        self.alarm.remove(&who);
        self.answered(who);
        Ok(())
    }

    /// Their record is settled, so whoever later dies of wounds they gave before that is no new crime.
    fn answered(&mut self, who: AccountId) {
        self.fighters.values_mut().filter(|f| f.hurt_by.is_some_and(|(by, _)| by == who)).for_each(|f| f.hurt_by = None);
    }

    pub(super) fn join_marshals(&mut self, h: &mut Here, who: AccountId) -> Result<(), Refusal> {
        let near = |f: &Fighter| f.mind.as_ref().is_some_and(|m| self.data.kinds[&m.kind].side == Side::Law) && f.body.is_up() && apart(h.around, &f.foot.pose(), &self.fighters[&who].foot.pose()) < 4.0;
        if self.law.prison.block(who).is_some() {
            return Err(Refusal::NotAllowed);
        }
        if !self.fighters.values().any(near) {
            return Err(Refusal::TooFar);
        }
        self.law.office.join(who, &mut self.law.book, h.now).map_err(|_| Refusal::NotAllowed)?;
        self.law.unsaved = true;
        Ok(())
    }

    pub(super) fn stop(&mut self, h: &mut Here, who: AccountId, on: EntityId) -> Result<(), Refusal> {
        let hot = self.scan == Some(on);
        let on = self.who(on)?;
        let (me, them) = (&self.fighters[&who], &self.fighters[&on]);
        if on == who || them.is_npc() || apart(h.around, &me.foot.pose(), &them.foot.pose()) > 15.0 {
            return Err(Refusal::TooFar);
        }
        let area = law::area(h.around.outside_frame(&outside(h.around, &them.foot.pose())));
        let cause = if self.law.book.is_outlaw(on) {
            Some(StopCause::Wanted)
        } else if self.alarm.contains_key(&on) {
            Some(StopCause::FitsReport)
        } else {
            hot.then_some(StopCause::ScanHit)
        };
        self.law.unsaved = true;
        let by = me.id;
        self.law.office.stop(who, on, cause, area, &mut self.law.book, h.now).map_err(|_| Refusal::NotAllowed)?;
        self.law.acts.entry(who).or_default().push(h.now);
        self.me(on, FightEvent::Stopped { by });
        Ok(())
    }

    pub(super) fn arrest(&mut self, h: &mut Here, who: AccountId, tx: TxId, on: EntityId) -> Result<(), Refusal> {
        let on = self.in_reach(h, who, on)?;
        let f = &self.fighters[&on];
        if on == who || (f.body.is_up() && !f.given_up) {
            return Err(Refusal::NotAllowed);
        }
        let alive = !f.body.is_dead();
        let area = law::area(h.around.outside_frame(&outside(h.around, &f.foot.pose())));
        if let Some(m) = &f.mind {
            let (kind, post) = (&self.data.kinds[&m.kind], match m.of {
                npc::Of::Post(i) => self.posts[i].key.clone(),
                npc::Of::Ship { n, .. } => format!("aboard.{n}"),
            });
            if kind.side != Side::Outlaw || self.law.book.is_outlaw(who) {
                return Err(Refusal::NotAllowed);
            }
            let share = if alive { 100 } else { self.data.dead_percent };
            let (reward, again) = (kind.bounty * share / 100, self.data.again);
            self.settle(h, who, tx, |law, now| {
                let last = law.paid.entry(who).or_default();
                let due = last.get(&post).is_none_or(|t| now - t >= again);
                let mut entries = Vec::new();
                if due {
                    last.insert(post, now);
                    entries.extend(Entry::credits(Holder::wallet(MINT), Holder::wallet(who), reward));
                }
                Some((entries, ()))
            })?;
            self.leaves(h, on);
            return Ok(());
        }
        if jail().is_none() && alive {
            return Err(Refusal::NotAllowed);
        }
        let made = self.settle(h, who, tx, |law, now| {
            let Law { book, office, .. } = law;
            let made = if office.on_shift(who) {
                office.arrest(who, on, alive, tl_law::Relation::Strangers, area, book, now)
            } else {
                book.arrest(who, on, alive, tl_law::Relation::Strangers, area, now)
            };
            made.ok().map(|a| (a.entries, a.sentence))
        })?;
        if alive {
            self.lock_up(h, on, made);
            self.brought_in.push((who, on));
        }
        Ok(())
    }

    /// One of the computer's guards brings a player in. Nobody is paid.
    pub(super) fn take_in(&mut self, h: &mut Here, on: AccountId) {
        if jail().is_none() {
            return;
        }
        if let Ok(sentence) = self.law.book.detain(on, "vantry", h.now) {
            self.lock_up(h, on, sentence);
        }
    }

    fn lock_up(&mut self, h: &mut Here, who: AccountId, sentence: i64) {
        let Some((_, built)) = jail() else { return };
        let block = self.law.prison.admit(who, sentence, h.now);
        self.beat.stir(h.now as u64 ^ h.tick().0 ^ who.0 as u64);
        self.law.unsaved = true;
        self.alarm.remove(&who);
        self.answered(who);
        if let Some(f) = self.fighters.get_mut(&who) {
            // The infirmary sees to them on the way in, and sends nobody to the mine with a sore chest.
            f.wake(&self.body, tl_body::Grade::Hospital);
        }
        self.moves.extend(cell(built, block).map(|p| (who, p)));
    }

    /// For test worlds: a sentence to serve, from this mark in the mine on.
    pub fn jail_at(&mut self, h: &mut Here, who: AccountId, at: &str) -> Result<(), Refusal> {
        let (_, built) = jail().ok_or(Refusal::NotAllowed)?;
        self.fighters.get(&who).ok_or(Refusal::Gone)?;
        self.law.prison.pardon(who);
        self.lock_up(h, who, 15 * MINUTE);
        if let Some(s) = built.place.spawn(at) {
            self.moves.push((who, built.out(s.at, s.rot())));
        }
        // The lamps first: they say that this is another sentence, and so that the vent is worth telling again.
        self.tell_lamps(who);
        if let Some(point) = self.loose(who) {
            self.me(who, FightEvent::Draught { point });
        }
        Ok(())
    }

    /// An inmate who is not at the prison, because the server stopped before it saved where they
    /// were, or a friend carried them off, is brought back. The vent is the way out.
    fn fetch_back(&mut self, h: &Here, who: AccountId) {
        let (Some(block), Some((_, built))) = (self.law.prison.block(who), jail()) else { return };
        let f = &self.fighters[&who];
        if !f.body.is_dead() && apart(h.around, &outside(h.around, &f.foot.pose()), &built.pose) > GROUNDS {
            self.moves.extend(cell(built, block).map(|p| (who, p)));
        }
    }

    /// Where an inmate wakes after dying: in their cell, seen to by the infirmary.
    pub(super) fn cell_of(&self, who: AccountId) -> Option<Pose> {
        cell(jail()?.1, self.law.prison.block(who)?)
    }

    /// For test worlds: heals someone, frees them and forgets their crimes. Without `anyway`, only for
    /// those who are down or in prison, who could not get on with anything else.
    pub fn clean_slate(&mut self, who: AccountId, anyway: bool) {
        let Some(f) = self.fighters.get_mut(&who) else { return };
        f.just_here = true;
        if !anyway && f.body.is_up() && self.law.prison.block(who).is_none() {
            return;
        }
        f.wake(&self.body, tl_body::Grade::Hospital);
        self.law.prison.pardon(who);
        self.law.book.wipe(who);
        self.law.unsaved = true;
        self.alarm.remove(&who);
        self.answered(who);
    }

    /// For test worlds: these guns in good order with plenty to fire and throw, a suit to match, and the
    /// computer's people as they were at first.
    pub fn outfit(&mut self, h: &mut Here, who: AccountId, tx: TxId, guns: &[String]) -> Result<(), Refusal> {
        if guns.is_empty() || guns.iter().any(|g| self.cat.gun(g).is_none()) {
            return Err(Refusal::Invalid);
        }
        let old = &self.fighters.get(&who).ok_or(Refusal::Gone)?.kit;
        let mut kit = Kit { stored: old.stored.clone(), paint: old.paint, blade: old.blade.clone(), supplies: old.supplies, dressings: 5, kept: old.kept.clone(), ..Kit::default() };
        for g in guns {
            kit.arm(&self.cat, g, 7);
        }
        kit.dress(&self.cat, Maker::Ostrell, Weight::Medium, &PieceSlot::ALL);
        kit.thrown.extend([("ostrell_frag".into(), 3), ("dray_smoke".into(), 2)]);
        // What a player made goes to the locker in the books. The rest is put away here, but not what the
        // last time gave them, or the locker would fill up.
        let worn: Vec<_> = kit.worn.pieces.iter().map(|p| p.id()).collect();
        kit.stored.extend(old.guns.iter().filter(|g| g.made.is_none() && !guns.contains(&g.spec)).cloned().map(Stored::Gun));
        kit.stored.extend(old.worn.pieces.iter().filter(|p| p.made.is_none() && !worn.contains(&p.id())).cloned().map(Stored::Piece));
        kit.stored.extend(old.bag.iter().filter(|s| s.item().is_none()).cloned());
        self.change(h, who, tx, kit, Vec::new(), Vec::new())?;
        self.fighters.get_mut(&who).expect("just seen").draw(&self.cat, None);
        // Those of a post come back by themselves. Whoever holds a ship stays.
        self.fighters.retain(|_, f| f.mind.as_ref().is_none_or(|m| matches!(m.of, npc::Of::Ship { .. })));
        self.posts.iter_mut().for_each(|p| p.back = 0);
        Ok(())
    }

    /// Time served: the transport takes them home.
    fn set_free(&mut self, _: &Here, who: AccountId) {
        let Some(f) = self.fighters.get_mut(&who) else { return };
        f.ore = 0;
        let home = f.home;
        let flat = scene().iter().filter(|b| b.name == "corrin_hangar").nth(home).or_else(|| scene().first());
        if let Some((b, s)) = flat.and_then(|b| Some((b, b.place.spawn("flat_2")?))) {
            self.moves.push((who, b.out(s.at, s.rot())));
        }
    }

    // Work

    pub(super) fn labour(&mut self, h: &mut Here, who: AccountId, target: EntityId, point: &str) -> Result<(), Refusal> {
        let i = self.at_point(h, who, target, point)?;
        if scene()[i].name != PLACE || self.law.prison.left(who, h.now).is_none() {
            return Err(Refusal::NotAllowed);
        }
        let f = &self.fighters[&who];
        if f.doing.is_some() {
            return Err(Refusal::Busy);
        }
        let (work, seconds) = match point.split('_').next() {
            Some("ore") if f.ore + SPELL > MOST_CARRIED_KG * 1000 => return Err(Refusal::NoSpace),
            Some("ore") => (Work::Digging, DIG_S),
            Some("mend") => (Work::Mending, MEND_S),
            Some("cook") => (Work::Cooking, COOK_S),
            Some("vent") => (Work::Digging, if self.loose(who).as_deref() == Some(point) { CRAWL_S } else { TUG_S }),
            Some("weigh") => {
                self.law.prison.weigh(who, f.ore).map_err(|_| Refusal::Invalid)?;
                self.law.unsaved = true;
                let f = self.fighters.get_mut(&who).expect("just seen");
                f.ore = 0;
                f.told.prison = None;
                return Ok(());
            }
            _ => return Err(Refusal::Invalid),
        };
        self.start(who, who, work, seconds);
        Ok(())
    }

    pub(super) fn labour_done(&mut self, h: &mut Here, who: AccountId, work: Work) {
        let Some((i, built)) = jail() else { return };
        let vent = |p: &&tl_sim::place::Point| p.name.starts_with("vent_");
        let at_vent = built.place.points.iter().filter(vent).find(|p| self.at_point(h, who, h.buildings[i], &p.name).is_ok());
        self.law.unsaved = true;
        match work {
            Work::Digging if at_vent.is_some_and(|p| self.loose(who).as_ref() != Some(&p.name)) => self.me(who, FightEvent::Fast),
            Work::Digging if at_vent.is_some() => {
                let law = &mut self.law;
                if law.prison.escape(who, &mut law.book, "hale", h.now).is_ok() {
                    // A hauler that asks no questions drops them outside Vantry.
                    let out = scene().iter().find(|b| b.name == "vantry").and_then(|b| Some(b.out(b.place.spawn("npc_port_3")?.at, DQuat::IDENTITY)));
                    self.moves.extend(out.map(|p| (who, p)));
                }
            }
            Work::Digging => {
                if let Some(f) = self.fighters.get_mut(&who) {
                    f.ore += SPELL;
                    f.told.prison = None;
                }
            }
            Work::Mending => drop(self.law.prison.chore(who, Chore::Repair, h.now)),
            Work::Cooking => drop(self.law.prison.chore(who, Chore::Cook, h.now)),
            _ => {}
        }
    }
}
