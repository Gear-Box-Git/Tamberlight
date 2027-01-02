//! What a company owns in the running game: ships that its people call and fly as they do their own, and the
//! bases it has claimed. The rules of ranks are in `tl-social`, those of bases in `tl-bases`.
//!
//! A company's ships stand in the store of Corrin until somebody calls one, and wherever they were left after
//! that. One person uses a ship at a time, from when they call it or sit down at its controls until it is put
//! away, they take another, or they leave. Whoever flies pays: fees, fuel, repairs, tows and the rescue of a
//! ship that is lost. The ship itself is never lost, as a player's own is not.
//!
//! All of it is in the copy of the world that keeps the friends and companies.

use super::*;
use crate::bases::Firms;
use tl_bases::{By, Owner, Spot};
use tl_core::{
    calls::{CompanyShip, NoCall, ShipAt, ShipNews},
    social::{CompanyBase, CompanyCard, HangarShip, Right},
    war::WarAsk,
};
use tl_jobs::SHIP_STORE;
use tl_ledger::Place;
use tl_social::{company_account, Company};

/// Where a company's ships are kept until somebody calls one, by its place in `stations`.
const HOME: usize = 0;

/// For where the rest of the game is borrowed.
pub(super) fn of(circles: &Option<Circles>, follows: bool) -> Firms<'_> {
    Firms { social: circles.as_ref().map(Circles::social), elsewhere: follows }
}

impl<S: Storage> Game<S> {
    pub(super) fn firms(&self) -> Firms<'_> {
        of(&self.circles, self.follows)
    }
    pub(super) fn by(&self, who: AccountId) -> By<'_> {
        self.firms().by(who)
    }

    /// The company that owns a ship, if one does.
    pub(super) fn firm_of(&self, s: &Ship) -> Option<(u64, &Company)> {
        self.circles.as_ref()?.social().company_with(s.owner)
    }
    /// Staked in a war. It is about to leave the world, and nobody may fly off with it.
    pub(super) fn at_stake(&self, ship: ItemId) -> bool {
        self.jobs.ledger().holder(ship).is_some_and(|h| matches!(&h.place, Place::Store(s) if s.starts_with("war.")))
    }
    /// As [`Game::may_fly`], for one ship.
    pub(super) fn may_fly_her(&self, who: AccountId, s: &Ship) -> bool {
        self.may_fly(who, s.owner) && (s.owner == who || self.firm_of(s).is_none() || !self.at_stake(s.item))
    }
    /// The ships of this person's company that they may fly.
    pub(super) fn firm_ships(&self, who: AccountId) -> Vec<EntityId> {
        let Some((id, _)) = self.friends().and_then(|s| s.company_of(who)) else { return Vec::new() };
        let account = company_account(id);
        self.ships.iter().filter(|(_, s)| s.owner == account && !s.lent && self.may_fly_her(who, s)).map(|(id, _)| *id).collect()
    }
    /// Their own ships, and the one of their company that they use.
    pub(super) fn ships_at_hand(&self, who: AccountId) -> Vec<EntityId> {
        let used = self.using.get(&who).and_then(|i| self.ship(*i)).map(|s| s.0);
        self.own_ships(who).chain(used).collect()
    }
    /// Who else uses a ship of a company now.
    pub(super) fn used_by(&self, ship: ItemId, but: Option<AccountId>) -> Option<AccountId> {
        let here = |a: &AccountId| self.people.get(a).is_some_and(|p| p.gone.is_none());
        self.using.iter().find(|(a, i)| **i == ship && Some(**a) != but && here(a)).map(|(a, _)| *a)
    }

    /// Who answers for a ship that nobody flies: her owner, or the head of the company.
    pub(super) fn keeper(&self, s: &Ship) -> AccountId {
        self.firm_of(s).and_then(|(_, x)| x.head()).unwrap_or(s.owner)
    }
    /// Who pays for what becomes of a ship: her owner, or whoever flew a company's last.
    pub(super) fn payer(&self, s: &Ship) -> AccountId {
        s.pilot.filter(|_| self.firm_of(s).is_some()).unwrap_or(s.owner)
    }

    /// Someone has called a ship, or sat down at her controls. They let go of any other of the company's.
    pub(super) fn take_up(&mut self, who: AccountId, ship: ItemId) {
        let firm = self.ship(ship).and_then(|(id, _)| self.firm_of(&self.ships[&id])).is_some();
        if firm {
            self.using.retain(|a, i| *a == who || *i != ship);
        }
        let before = if firm { self.using.insert(who, ship) } else { self.using.remove(&who) };
        if before != firm.then_some(ship) {
            self.called_ship(who, ship);
            self.card_changed(who);
        }
    }
    /// Whoever has the company's page open sees it afresh.
    fn card_changed(&mut self, member: AccountId) {
        self.circles.iter_mut().for_each(|c| c.card_changed(member));
    }

    /// After a restart: the ship of the company that they flew last, if it still stands where they left it.
    pub(super) fn find_firm_ship(&mut self, who: AccountId) {
        if self.using.contains_key(&who) {
            return;
        }
        let aboard = self.people.get(&who).map(|p| p.foot.frame);
        let left = |id: &EntityId| {
            let s = &self.ships[id];
            s.pilot == Some(who) && !s.in_store() && self.used_by(s.item, None).is_none()
        };
        let all: Vec<_> = self.firm_ships(who).into_iter().filter(left).collect();
        let ship = all.iter().find(|id| aboard == Some(FrameId::Interior(**id))).or(all.first());
        if let Some(item) = ship.map(|id| self.ships[id].item) {
            self.using.insert(who, item);
        }
    }

    /// Once a second: who has stopped using a ship, and ships that have just come to a company.
    pub(super) fn tend_firms(&mut self) {
        let over = |(who, item): (&AccountId, &ItemId)| {
            let s = self.ship(*item).map(|(id, _)| &self.ships[&id]);
            let fine = self.people.contains_key(who) && s.is_some_and(|s| (!s.in_store() || self.calls.waits(*item)) && self.may_fly_her(*who, s));
            (!fine).then_some(*who)
        };
        let over: Vec<_> = self.using.iter().filter_map(over).collect();
        for who in over {
            self.using.remove(&who);
            self.card_changed(who);
        }
        if self.follows || std::mem::replace(&mut self.firms_docked, true) {
            return;
        }
        // The world has just been opened: one that was given as it stopped still waits at the seller's.
        let Some(c) = &mut self.circles else { return };
        let accounts: Vec<_> = c.social().company_ids().map(company_account).collect();
        let waiting: Vec<_> = accounts.into_iter().flat_map(|a| self.jobs.ships_of(a)).filter(|s| self.jobs.in_store(s.0)).collect();
        waiting.into_iter().for_each(|(item, _)| c.moved_later(item));
    }

    /// Takes a ship that a company has been given, or won, from the seller's store to that of the port, where
    /// its people can call it. Whether it was such a ship.
    pub(super) fn dock(&mut self, item: ItemId) -> bool {
        let Some(at) = self.jobs.ledger().holder(item).filter(|h| h.place == Place::Store(SHIP_STORE.into())) else { return false };
        let Some(member) = self.friends().and_then(|s| s.company_with(at.owner)).and_then(|(_, x)| x.head()) else { return false };
        let Some(ItemKind::Ship { model }) = self.jobs.item(item).map(|i| i.kind.clone()) else { return false };
        let Some(spec) = self.specs.get(&model).cloned() else { return false };
        if let Err(e) = self.jobs.move_ship(Ctx::new(TxId(rand::random()), self.now), item, Some(self.stations[HOME].site)) {
            log("a ship for a company", e);
            return true;
        }
        self.store_ship(item, self.stations[HOME].id);
        self.as_it_was(item, &spec);
        self.card_changed(member);
        true
    }

    // Crates

    /// Whether a crate in a company's ship is this person's to take along.
    fn may_haul(&self, who: AccountId, item: ItemId) -> bool {
        let job = match self.jobs.item(item).map(|i| &i.kind) {
            Some(ItemKind::Crate { job: Some(job), .. }) => self.jobs.job(*job),
            _ => None,
        };
        job.map_or_else(|| self.jobs.ledger().holder(item).is_some_and(|h| h.owner == who), |j| j.has(who))
    }
    fn others_crates(&self, who: AccountId, s: &Ship) -> Vec<ItemId> {
        if self.firm_of(s).is_none() {
            return Vec::new();
        }
        self.jobs.ledger().items_at(&Place::Ship(s.item)).filter(|i| !self.may_haul(who, *i)).collect()
    }
    /// Crates that come along when they call a ship.
    pub(super) fn crates_of(&self, who: AccountId, s: &Ship) -> u32 {
        self.crates_aboard(s.item) - self.others_crates(who, s).len() as u32
    }
    /// Why a ship of the company cannot come to this person, whatever port they are at.
    pub(super) fn firm_says_no(&self, who: AccountId, s: &Ship) -> Option<NoCall> {
        self.firm_of(s)?;
        if self.calls.of_another(s.item, who) || (!s.in_store() && self.used_by(s.item, Some(who)).is_some()) {
            return Some(NoCall::InUse);
        }
        let aboard = self.ship(s.item).is_some_and(|(id, _)| self.people.values().any(|p| p.foot.frame == FrameId::Interior(id)));
        if aboard && self.using.get(&who) != Some(&s.item) {
            return Some(NoCall::Aboard);
        }
        (!self.others_crates(who, s).is_empty() && s.at.is_none() && !s.in_store()).then_some(NoCall::Loaded)
    }
    /// A ship of the company that stands at this port with nobody using it, for one who is there too.
    pub(super) fn stands_free(&self, who: AccountId, id: EntityId, station: usize) -> bool {
        let s = &self.ships[&id];
        self.firm_of(s).is_some() && s.at == Some(station) && s.was.down && self.using.get(&who) != Some(&s.item) && !self.with_people(id)
    }
    /// Puts down what belongs to others of the company at the port where the ship stands. False if something
    /// could not be.
    pub(super) fn put_off_crates(&mut self, who: AccountId, id: EntityId) -> bool {
        let all = self.others_crates(who, &self.ships[&id]);
        if all.is_empty() {
            return true;
        }
        let s = &self.ships[&id];
        let Some(st) = s.at.map(|i| &self.stations[i]).or_else(|| self.stations.iter().find(|p| Some(p.id) == s.stowed)) else { return false };
        let site = crate::deals::port_named(st.key).map_or(st.site, |p| p.freight);
        for item in all {
            // In the name of whoever may carry it.
            let job = match self.jobs.item(item).map(|i| &i.kind) {
                Some(ItemKind::Crate { job: Some(job), .. }) => self.jobs.job(*job).map(|j| j.leader),
                _ => None,
            };
            let Some(theirs) = job.or_else(|| self.jobs.ledger().holder(item).map(|h| h.owner)) else { continue };
            if let Err(e) = self.jobs.shift(Ctx::new(TxId(rand::random()), self.now), theirs, item, None, site) {
                log("putting down a crate of somebody else", e);
            }
        }
        self.pass_on_notices();
        self.others_crates(who, &self.ships[&id]).is_empty()
    }

    // Requests

    /// They take over a ship of the company that stands here already.
    pub(super) fn take_firm_ship(&mut self, who: AccountId, id: EntityId, station: usize) -> Result<(), Refusal> {
        if !self.put_off_crates(who, id) {
            return Err(Refusal::Busy);
        }
        let s = &self.ships[&id];
        let (item, model, st) = (s.item, s.model.clone(), &self.stations[station]);
        let pad = st.pad_under(&self.world, &s.state.pose, self.tick).ok_or(Refusal::Gone)?;
        let news = ShipNews::Here { model, station: st.id, pad };
        self.take_up(who, item);
        self.send(who, ToClient::Event(GameEvent::Ships(news)));
        Ok(())
    }

    /// Whether they may have it taken below, at the port where they are.
    fn may_put_away(&self, who: AccountId, id: EntityId, port: Option<usize>) -> Result<usize, Refusal> {
        let s = &self.ships[&id];
        self.firm_of(s).ok_or(Refusal::Invalid)?;
        let station = s.at.filter(|i| Some(*i) == port && s.was.down).ok_or(Refusal::TooFar)?;
        if self.with_people(id) || self.calls.coming(s.item) || self.calls.waits(s.item) || self.used_by(s.item, Some(who)).is_some() {
            return Err(Refusal::Busy);
        }
        Ok(station)
    }
    pub(super) fn put_firm_ship_away(&mut self, who: AccountId, id: EntityId, port: Option<usize>) -> Result<(), Refusal> {
        let station = self.may_put_away(who, id, port)?;
        let item = self.ships[&id].item;
        if !self.put_away(id, station) {
            return Err(Refusal::Busy);
        }
        self.using.retain(|_, i| *i != item);
        self.card_changed(who);
        Ok(())
    }

    pub(super) fn company_ship(&self, who: AccountId, id: EntityId, port: Option<usize>) -> Option<CompanyShip> {
        let s = &self.ships[&id];
        let (_, x) = self.firm_of(s)?;
        Some(CompanyShip {
            name: x.name.clone(),
            yours: self.using.get(&who) == Some(&s.item),
            user: self.used_by(s.item, Some(who)).and_then(|a| self.name_for(who, a)),
            put_away: self.may_put_away(who, id, port).is_ok(),
        })
    }
    /// Somebody's name, unless they have blocked whoever asks.
    fn name_for(&self, asks: AccountId, who: AccountId) -> Option<String> {
        self.people.get(&who).filter(|_| !self.blocked(asks, who)).map(|p| p.name.clone())
    }

    /// What the rules of companies cannot see for themselves. Only for a request that has not been done yet.
    pub(super) fn firm_allows(&mut self, who: AccountId, ask: &SocialAsk) -> Result<(), Refusal> {
        let Some((id, x)) = self.friends().and_then(|s| s.company_of(who)) else { return Ok(()) };
        let owns = |base: Option<u64>| self.making.as_ref().and_then(Making::homes).is_some_and(|h| h.bases().bases().any(|(n, b)| b.owner == Owner::Company(id) && base.is_none_or(|x| x == n)));
        match ask {
            SocialAsk::SetStation(Some(base)) if x.may(who, Right::Station) && !owns(Some(*base)) => Err(Refusal::Gone),
            SocialAsk::Disband if x.head() == Some(who) && owns(None) => Err(Refusal::Busy),
            SocialAsk::War(WarAsk::TakeShip(ship)) if x.may(who, Right::Remove) => {
                let Some((ship, _)) = self.ship(*ship).filter(|s| self.ships[&s.0].owner == company_account(id)) else { return Ok(()) };
                let s = &self.ships[&ship];
                if self.with_people(ship) || self.calls.coming(s.item) || self.used_by(s.item, Some(who)).is_some() {
                    return Err(Refusal::Busy);
                }
                // As it is now, since it leaves the world before the next save.
                if let Some(station) = s.at.or_else(|| self.stations.iter().position(|p| Some(p.id) == s.stowed)) {
                    self.record_place(ship, Some(station));
                }
                Ok(())
            }
            _ => Ok(()),
        }
    }

    // Showing

    /// Adds what stands in the world to a company's page.
    pub(super) fn fill_card(&self, to: AccountId, card: &mut CompanyCard) {
        let id = card.company.id;
        let Some(x) = self.friends().and_then(|s| s.company(id)) else { return };
        card.here = !self.abroad.contains_key(&to);
        let ships = self.jobs.ships_of(company_account(id)).into_iter().map(|(ship, model)| {
            let s = self.ship(ship).map(|(id, _)| &self.ships[&id]).filter(|_| !self.at_stake(ship));
            let user = self.used_by(ship, None);
            HangarShip {
                at: s.map(|s| self.whereabouts_of(s)).or_else(|| self.jobs.in_store(ship).then_some(ShipAt::Store { station: self.stations[HOME].id })),
                hull: s.map_or(1.0, |s| s.state.hull as f32),
                fuel: s.map_or(1.0, |s| (s.state.fuel / self.specs[&s.model].fuel_capacity) as f32),
                used: user.is_some(),
                user: user.and_then(|a| self.name_for(to, a)),
                ship,
                model,
            }
        });
        card.ships = ships.collect();
        let homes = self.making.as_ref().and_then(Making::homes);
        let mine = homes.into_iter().flat_map(|h| h.bases().bases()).filter(|(_, b)| b.owner == Owner::Company(id));
        card.bases = mine.filter_map(|(n, b)| {
            let Spot::Moon { body, .. } = b.spot else { return None };
            Some(CompanyBase { id: n, name: b.name.clone(), body, station: x.station == Some(n.to_string()) })
        }).collect();
        card.bases.sort_by_key(|b| (!b.station, b.id));
    }

    /// A base of the company was claimed, renamed or given up.
    pub(super) fn bases_changed(&mut self, who: AccountId, ask: &tl_core::make::MakeAsk) {
        use tl_core::make::MakeAsk as A;
        if matches!(ask, A::Claim { .. } | A::Rename { .. } | A::Abandon) {
            self.card_changed(who);
        }
    }
}
