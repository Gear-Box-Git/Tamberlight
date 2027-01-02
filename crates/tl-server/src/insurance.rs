//! What happens when a player's ship is destroyed, and the insurance sold at the yard. The rules are in docs/HANGARS.md.
//!
//! She is put in the store at Corrin at once, whole, in the same save as the claim on her (`tl_jobs::Loss`). Her owner
//! settles it from wherever they are, now or next week: by paying to have all that was in her, as it was before there
//! was insurance, or by waiting for what is insured. Nothing is scrapped before that, and then in one save.

use super::*;
use crate::save::KIND_SYSTEMS;
use tl_core::calls::{Call, Claim, Cover, ShipAsk, ShipAt, ShipCard, ShipNews};
use tl_jobs::{Loss, Settled};
use tl_market::{cover::Covers, ships::Fits};

/// The port that lost ships come back to, by its place in `stations`.
const HERE: usize = 0;
/// The wait in a test world, seconds.
const WAIT_TEST: u32 = 5;

/// Ships with an open claim, and whether their owner has been told that the wait is over.
#[derive(Default)]
pub(super) struct Losses(BTreeMap<ItemId, bool>);

impl<S: Storage> Game<S> {
    /// Called for every item that comes into this world.
    pub(super) fn know_loss(&mut self, item: ItemId) {
        if self.jobs.loss_of(item).is_some() {
            self.losses.0.insert(item, false);
        }
    }

    fn length(&self, model: &str) -> f64 {
        self.specs.get(model).map_or(0.0, |s| s.size.x)
    }

    /// Seconds until another ship of this model comes, if this one is destroyed.
    pub(super) fn wait_for(&self, model: &str) -> u32 {
        if self.test.is_some() { WAIT_TEST } else { Covers::standard().wait(self.length(model)) }
    }

    /// The better levels this ship can have, and what each costs now.
    pub(super) fn covers_for(&self, ship: ItemId, model: &str) -> Vec<(Cover, i64)> {
        let (covers, now, long) = (Covers::standard(), self.jobs.cover_of(ship), self.length(model));
        let holds = self.holds.get(model).is_some_and(|h| !h.bays.is_empty());
        [Cover::Parts, Cover::Cargo].into_iter().filter(|c| *c != Cover::Cargo || holds).filter_map(|c| Some((c, covers.change(now, c, long)?))).collect()
    }

    /// At the yard's desk. Nothing can be insured while it is out, where its owner may know what is coming.
    pub(super) fn insure(&mut self, who: AccountId, ctx: Ctx, item: ItemId, cover: Cover, at_most: i64) -> Result<(), Refusal> {
        let (_, model) = self.jobs.ships_of(who).into_iter().find(|s| s.0 == item).ok_or(Refusal::Gone)?;
        if self.jobs.loss_of(item).is_some() {
            return Err(Refusal::Busy);
        }
        if self.ship(item).is_some_and(|(id, _)| !self.is_at_the_yard(id)) {
            return Err(Refusal::NotAllowed);
        }
        let price = self.covers_for(item, &model).into_iter().find(|c| c.0 == cover).ok_or(Refusal::Invalid)?.1;
        if price > at_most {
            return Err(Refusal::PriceMoved);
        }
        self.jobs.insure_ship(ctx, who, item, cover, price).map(drop).map_err(|e| refusal("insuring a ship", e))
    }

    /// A player's ship was destroyed. False if there is nothing for her owner to decide, or it could not be saved: then
    /// she comes home whole at once, for what it costs.
    pub(super) fn open_claim(&mut self, id: EntityId, owner: AccountId) -> bool {
        let whole = combat::RESCUE.min(self.jobs.ledger().credits(owner));
        let Some((insides, owed, by)) = self.combat.as_ref().and_then(|c| Some((c.record(id)?, c.owed(id), c.worst_enemy(id)))) else { return false };
        // Shot down by her owner, their crew or their own other ship: no claim.
        let friends = self.crew(owner);
        let staged = by.filter(|b| *b != id).and_then(|b| self.ships.get(&b)).is_some_and(|s| friends.contains(&s.owner) || s.pilot.is_some_and(|p| friends.contains(&p)));
        if whole <= 0 || staged {
            return false;
        }
        let s = &self.ships[&id];
        let (item, model, was_at) = (s.item, s.model.clone(), s.at);
        let (at, ready) = (self.now, self.now + u64::from(self.wait_for(&model)));
        let loss = Loss { at, ready, owed: owed.clamp(0, combat::RESCUE), whole, insides: String::from_utf8(insides).unwrap_or_default() };

        self.bring_crew_home(id, owner, &model);
        self.forget_call(item);
        if let Some(c) = &mut self.combat {
            c.renew(id);
        }
        let spec = &self.specs[&model];
        let s = self.ships.get_mut(&id).expect("just seen");
        let mut state = ShipState::new(s.state.pose, spec);
        state.fuel = s.state.fuel.max(spec.fuel_capacity * combat::TOPPED);
        state.cargo = s.state.cargo;
        // Whoever flew her has nothing to answer for any more.
        (s.state, s.pilot, s.excused, s.bound, s.onward, s.lane) = (state, None, false, None, None, None);
        s.air = airlock::filled(&model, &[]);
        self.shelve(id, HERE);
        // The claim, the place and her new insides in one save.
        let ctx = Ctx { records: self.place_records(id), ..Ctx::new(TxId(rand::random()), self.now) };
        if let Err(e) = self.jobs.lose_ship(ctx, item, loss, self.stations[HERE].site) {
            log("a claim for a ship", e);
            return false;
        }
        if let Some(i) = was_at {
            self.report(Fact::Left { ship: item, station: self.stations[i].key });
        }
        self.losses.0.insert(item, false);
        self.tell_ships(owner, true);
        true
    }

    /// Everybody in her or beside her stands in the hall at Corrin, with what they had in their hands.
    fn bring_crew_home(&mut self, id: EntityId, owner: AccountId, model: &str) {
        let with = |f: FrameId| f == FrameId::Interior(id) || f == FrameId::Beside(id);
        let crew: Vec<_> = self.people.iter().filter(|(_, p)| with(p.foot.frame)).map(|(a, _)| *a).collect();
        for who in crew {
            self.empty_seat(who);
            let Some(mut foot) = self.arrival(self.stations[HERE].id) else { continue };
            let Some(me) = self.people.get_mut(&who) else { continue };
            (foot.last_input_yaw, foot.last_input_pitch) = (me.foot.last_input_yaw, me.foot.last_input_pitch);
            (foot.carrying, foot.laden, foot.speed_scale) = (me.foot.carrying, me.foot.laden, me.foot.speed_scale);
            (me.foot, me.fell_from, me.astray, me.homing) = (foot, None, None, None);
            if who != owner {
                self.send(who, ToClient::Event(GameEvent::Ships(ShipNews::Saved { model: model.into() })));
            }
        }
    }

    /// The open claim on a ship of theirs, as it stands now.
    pub(super) fn claim_on(&self, who: AccountId, item: ItemId) -> Option<Claim> {
        let (loss, cover) = (self.jobs.loss_of(item)?, self.jobs.cover_of(item));
        let ItemKind::Ship { model } = &self.jobs.item(item)?.kind else { return None };
        let bare = cover < Cover::Parts;
        Some(Claim {
            cover,
            // No longer than was said, even if the clock was put back.
            seconds: loss.ready.saturating_sub(self.now).min(loss.ready.saturating_sub(loss.at)) as u32,
            fee: loss.owed.min(self.jobs.ledger().credits(who)),
            whole: loss.whole,
            fit: bare && as_built(model) != *model,
            shells: bare && tl_combat::is_armed(loss.insides.as_bytes(), model),
            crates: if cover < Cover::Cargo { self.jobs.cargo_at_stake(who, item).len() as u32 } else { 0 },
        })
    }

    pub(super) fn settle(&mut self, who: AccountId, ctx: Ctx, item: ItemId, whole: bool, at_most: i64) -> Result<(), Refusal> {
        if self.jobs.ledger_mut().applied(ctx.tx).map_err(|e| refusal("a claim", e.into()))?.is_some() {
            return Ok(());
        }
        self.desk_call(who)?;
        let (_, model) = self.jobs.ships_of(who).into_iter().find(|s| s.0 == item).ok_or(Refusal::Gone)?;
        let claim = self.claim_on(who, item).ok_or(Refusal::Gone)?;
        let price = if whole { claim.whole } else { claim.fee };
        if price > at_most {
            return Err(Refusal::PriceMoved);
        }
        // Crates are scrapped only while the world and the books agree on where they are.
        if !whole && (claim.seconds > 0 || self.crates_lost) {
            return Err(Refusal::Busy);
        }
        let keeps = |c: Cover| whole || claim.cover >= c;
        self.end_claim(who, ctx, item, &model, Settled { price, model: &if keeps(Cover::Parts) { model.clone() } else { as_built(&model) }, cargo: keeps(Cover::Cargo), claimed: !whole }, whole)
    }

    fn end_claim(&mut self, who: AccountId, ctx: Ctx, item: ItemId, model: &str, how: Settled<'_>, whole: bool) -> Result<(), Refusal> {
        let to = how.model.to_owned();
        let spec = self.specs.get(&to).cloned().ok_or(Refusal::Invalid)?;
        // Paid for in full she is as she stands in the store already: whole, and with full racks.
        let insides = self.jobs.loss_of(item).filter(|_| !whole).and_then(|l| tl_combat::replaced(l.insides.as_bytes(), model, &to, self.jobs.cover_of(item) >= Cover::Parts));
        let mut ctx = ctx;
        ctx.records.extend(insides.iter().map(|b| RecordChange::put(KIND_SYSTEMS, key(item), b.clone())));
        self.jobs.settle_loss(ctx, who, item, how).map_err(|e| refusal("a claim", e))?;
        // The books have changed. From here on nothing may fail.
        self.losses.0.remove(&item);
        self.pass_on_notices();
        let Some((mut id, _)) = self.ship(item) else { return Ok(()) }; // in the seller's store, to be brought out there
        if to != model {
            id = self.rebuild(id, &to, &spec);
        }
        let name = self.ship_name(&self.ships[&id]);
        if let (Some(bytes), Some(c)) = (insides, self.combat.as_mut()) {
            c.add(id, &name, &to, Some(&bytes));
        }
        self.record_place(id, Some(HERE));
        self.report(Fact::Landed { ship: item, station: self.stations[HERE].key });
        // Up into a hangar by herself, for whoever is there. From anywhere else she is called like any other.
        if let Call::Can { fee: 0, .. } = self.may_call(who, id) {
            let _ = self.ask_ships(who, Ctx::new(TxId(rand::random()), self.now), ShipAsk::Call { ship: item, at_most: 0 });
        }
        Ok(())
    }

    /// In a test world: as if it had not happened.
    pub(super) fn forgive_loss(&mut self, who: AccountId) -> Result<(), Refusal> {
        let lost: Vec<_> = self.jobs.ships_of(who).into_iter().filter(|s| self.jobs.loss_of(s.0).is_some()).collect();
        lost.into_iter().try_for_each(|(item, model)| self.end_claim(who, Ctx::new(TxId(rand::random()), self.now), item, &model, Settled { price: 0, model: &model, cargo: true, claimed: false }, true))
    }

    /// To someone who has just come back, and whose ship was destroyed without their having settled it.
    pub(super) fn say_what_was_lost(&mut self, who: AccountId) {
        let theirs = |i: &ItemId| self.jobs.ledger().holder(*i).is_some_and(|h| h.owner == who);
        if self.losses.0.keys().any(theirs) {
            self.tell_ships(who, true);
        }
    }

    /// Cards for those that were put in the seller's store for another.
    pub(super) fn lost_in_store(&self, who: AccountId) -> Vec<ShipCard> {
        let theirs = self.jobs.ships_of(who).into_iter().filter(|(i, _)| self.ship(*i).is_none());
        let card = |(ship, model): (ItemId, String)| {
            let call = Call::Lost(self.claim_on(who, ship)?);
            Some(ShipCard { ship, at: ShipAt::Store { station: self.stations[HERE].id }, hull: 1.0, fuel: 1.0, crates: 0, cover: self.jobs.cover_of(ship), wait: self.wait_for(&model), call, model })
        };
        theirs.filter_map(card).collect()
    }

    /// Once a second: says when a wait is over, to owners who are here to hear it.
    pub(super) fn step_losses(&mut self) {
        let mut over = Vec::new();
        for (item, told) in &mut self.losses.0 {
            let Some(loss) = self.jobs.loss_of(*item) else { continue };
            let owner = self.jobs.ledger().holder(*item).map(|h| h.owner);
            let Some(owner) = owner.filter(|o| self.people.get(o).is_some_and(|p| p.gone.is_none())) else { continue };
            if !*told && loss.ready <= self.now {
                *told = true;
                over.push((owner, *item));
            }
        }
        for (owner, item) in over {
            let Some(ItemKind::Ship { model }) = self.jobs.item(item).map(|i| i.kind.clone()) else { continue };
            self.send(owner, ToClient::Event(GameEvent::Ships(ShipNews::Rebuilt { model })));
            self.tell_ships(owner, false);
        }
    }
}

/// A ship as her maker builds her, without what the yard fitted.
fn as_built(model: &str) -> String {
    Fits::standard().of(model).map_or(model, |f| f.0).to_owned()
}
