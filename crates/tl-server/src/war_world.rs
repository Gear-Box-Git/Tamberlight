//! What companies at war do to each other in the world: who stands at a place that is fought over, whose
//! cargo goes up with a ship, and whom everyone may fire on. `wars.rs` keeps the score and tells people.

use super::*;
use tl_combat::Happened;
use tl_core::{social::SocialNews, war::{WarNews, WarSite}};
use tl_ledger::Place;

/// Outposts that companies can fight over: forts, mines, wrecks and empty places. Never a port, a town, a
/// clinic, a shelter, a shop, a place where players begin or one that a story needs.
const PLACES: [&str; 18] = [
    "ostrell_canyon_fort", "ostrell_high_watch", "ostrell_cold_battery", "ostrell_motor_pool", "reefwright_spire", "reefwright_urchin", "reefwright_husk", "harrow_pithead", "stack_pound",
    "stack_pithead", "stack_breakers", "burrow_cellars", "burrow_through", "picked_clean", "tall_story", "burrow_prospect", "burrow_listener", "burrow_old_four",
];
/// People further off than this are not marked, metres.
const FAR: f64 = 150.0;
/// Damage this long ago has nothing to do with the loss of a ship, seconds.
const OLD: u64 = 600;

/// Those that are in this world.
pub(super) fn sites(world: &World) -> Vec<WarSite> {
    let mut all: Vec<_> = PLACES.iter().filter_map(|key| Some(WarSite { key: (*key).into(), name: world.site(key)?.name.clone() })).collect();
    all.sort_by(|a, b| a.name.cmp(&b.name));
    all
}

/// Cargo lost with a ship: who destroyed her, who flew her, and the kilograms aboard.
pub type Sunk = (AccountId, AccountId, u64);

#[derive(Default)]
pub(super) struct Front {
    /// Who stands at which of the places that are fought over now, alive.
    standing: BTreeMap<AccountId, String>,
    /// Damage to each ship since she was last whole, by who did it. `None` is anyone but a player.
    wounds: BTreeMap<EntityId, BTreeMap<Option<AccountId>, (f64, Tick)>>,
    /// For the copy of the world that keeps the score.
    sunk: Vec<Sunk>,
    /// Whom each player was last told they may fire on.
    foes: BTreeMap<AccountId, Vec<EntityId>>,
}

impl Front {
    pub fn place_of(&self, who: AccountId) -> Option<String> {
        self.standing.get(&who).cloned()
    }
    /// Someone who has just joined knows nothing yet.
    pub fn forget(&mut self, who: AccountId) {
        self.foes.remove(&who);
    }
}

impl<S: Storage> Game<S> {
    fn at_war(&self, a: AccountId, b: AccountId) -> bool {
        self.circles.as_ref().is_some_and(|c| c.social().may_fight(a, b, self.now))
    }

    /// Whoever is at the controls of a ship, or else her owner. A war is with them, whoever she belongs to.
    pub(super) fn who_flies(&self, ship: EntityId) -> Option<AccountId> {
        let owner = self.ships.get(&ship)?.owner;
        let pilot = self.people.iter().find(|(_, p)| p.seat.as_ref().is_some_and(|s| s.ship == ship && s.name == PILOT));
        Some(pilot.map_or(owner, |p| *p.0))
    }

    /// Who answers to the law's question of whom `by` has hit: the owner, unless a war makes a difference
    /// between them and whoever flies her.
    pub(super) fn struck(&self, by: AccountId, ship: EntityId) -> Option<AccountId> {
        let (owner, flies) = (self.ships.get(&ship)?.owner, self.who_flies(ship)?);
        Some(if self.at_war(by, owner) == self.at_war(by, flies) { owner } else { flies })
    }

    pub(super) fn war_news(&mut self, what: &Happened) {
        if self.circles.is_none() {
            return;
        }
        match what {
            Happened::Struck { by, victim, hull, .. } if *hull > 0.0 && self.ships.contains_key(victim) => {
                let by = self.ships.get(by).map(|_| *by).and_then(|s| self.who_flies(s));
                let w = self.front.wounds.entry(*victim).or_default().entry(by).or_insert((0.0, self.tick));
                *w = (w.0 + hull, self.tick);
            }
            Happened::Mended { ship } => drop(self.front.wounds.remove(ship)),
            _ => {}
        }
    }

    /// A ship blows up. Whoever did most of the damage has sunk what she carries.
    pub(super) fn cargo_lost(&mut self, ship: EntityId) -> Option<Sunk> {
        let wounds = self.front.wounds.remove(&ship)?;
        let (by, _) = wounds.into_iter().filter(|(_, w)| self.tick.0 < w.1 .0 + OLD * SECOND).max_by(|a, b| a.1 .0.total_cmp(&b.1 .0))?;
        let on = self.who_flies(ship)?;
        let kg = self.ships.get(&ship)?.state.cargo.mass;
        Some((by?, on, kg.max(0.0) as u64)).filter(|s| s.2 > 0 && self.at_war(s.0, s.1))
    }

    pub(super) fn count_cargo(&mut self, sunk: Option<Sunk>) {
        if self.follows {
            self.front.sunk.extend(sunk);
        } else {
            self.hear_sunk(sunk);
        }
    }
    /// What was sunk here, for the copy of the world that keeps the score.
    pub fn take_sunk(&mut self) -> Vec<Sunk> {
        std::mem::take(&mut self.front.sunk)
    }
    pub fn hear_sunk(&mut self, all: impl IntoIterator<Item = Sunk>) {
        let now = self.now;
        for (by, on, kg) in all {
            if let Some(Err(e)) = self.with_circles(|c, jobs, _| c.cargo_sunk(jobs, now, by, on, kg)) {
                log("the score of a war", e);
            }
        }
    }

    /// Once a second.
    pub(super) fn step_war(&mut self) {
        let Some(c) = &self.circles else { return };
        let places = c.contested(self.now);
        self.front.standing = self.stand_at(&places);
        let (ships, tick) = (&self.ships, self.tick);
        self.front.wounds.retain(|id, w| {
            w.retain(|_, x| tick.0 < x.1 .0 + OLD * SECOND);
            ships.contains_key(id) && !w.is_empty()
        });
        if !self.follows {
            let mut standing = self.front.standing.clone();
            standing.extend(self.abroad.iter().filter_map(|(a, x)| Some((*a, x.holds.clone()?))));
            let now = self.now;
            if let Some(Err(e)) = self.with_circles(|c, jobs, near| c.step_wars(jobs, near, now, &standing)) {
                log("wars", e);
            }
            self.move_won_ships();
        }
        self.show_foes();
    }

    /// Everyone connected and on their feet at one of these places, or aboard a ship there.
    fn stand_at(&self, places: &std::collections::BTreeSet<String>) -> BTreeMap<AccountId, String> {
        let sites: Vec<_> = places.iter().filter_map(|key| Some((key, self.world.site(key)?))).collect();
        let near = self.near();
        let up = |who| self.fight.as_ref().and_then(|f| f.body_of(who)).is_none_or(|b| b.is_up());
        let at = |who: AccountId| {
            let pose = circle::Town::whereabouts(&near, who).0?;
            let here = |b: &tl_world::data::Body| self.world.change_frame(&pose, &Velocity::default(), FrameId::Body(b.id), self.tick).is_some_and(|(p, _)| p.pos.length() <= b.radius);
            sites.iter().find(|(_, b)| here(b)).map(|(key, _)| (*key).clone())
        };
        self.people.keys().filter(|_| !sites.is_empty()).filter(|a| up(**a)).filter_map(|a| Some((*a, at(*a)?))).collect()
    }

    /// Ships that were staked or won and do not wait in a store: the world has them as the books do.
    fn move_won_ships(&mut self) {
        for item in self.circles.as_mut().map(Circles::take_moved).unwrap_or_default() {
            let Some(at) = self.jobs.ledger().holder(item).cloned() else { continue };
            let stored = matches!(at.place, Place::Store(_));
            match self.ships.iter_mut().find(|(_, s)| s.item == item) {
                Some((id, s)) if !stored => {
                    s.owner = at.owner;
                    self.front.wounds.remove(id);
                }
                Some((id, _)) => {
                    let id = *id;
                    if self.with_people(id) {
                        // Nobody is left in empty space. She goes once they are out.
                        self.circles.iter_mut().for_each(|c| c.moved_later(item));
                        continue;
                    }
                    self.end_loan(id);
                }
                None if !stored => {
                    let Some(ItemKind::Ship { model }) = self.jobs.item(item).map(|i| i.kind.clone()) else { continue };
                    let Some(spec) = self.specs.get(&model).cloned() else { continue };
                    if let Err(e) = self.add_ship(item, None) {
                        log("a ship that was at stake", e);
                    }
                    self.as_it_was(item, &spec);
                }
                None => {}
            }
        }
    }

    /// Tells everyone in a war which of the people and ships they see they may fire on.
    fn show_foes(&mut self) {
        let Some(c) = &self.circles else { return };
        self.front.foes.retain(|a, _| self.people.contains_key(a));
        let any = c.social().wars().any(|(_, w)| w.runs(self.now));
        if !any && self.front.foes.is_empty() {
            return;
        }
        let bodies: BTreeMap<EntityId, AccountId> = self.people.iter().map(|(a, p)| (p.id, *a)).collect();
        let pilots: BTreeMap<EntityId, AccountId> = self.people.iter().filter_map(|(a, p)| Some((p.seat.as_ref().filter(|s| s.name == PILOT)?.ship, *a))).collect();
        let whose = |id: &EntityId| bodies.get(id).or_else(|| pilots.get(id)).copied().or_else(|| self.ships.get(id).map(|s| s.owner));
        // Somebody behind a wall is not in sight, and a mark would give them away.
        let around = self.around();
        let sees = |p: &Person, id: &EntityId| {
            let Some(them) = bodies.get(id).and_then(|a| self.people.get(a)) else { return true };
            crate::work::Around::apart(&self.near(), &p.pose(), &them.pose()) < FAR && crate::fight::in_view(&around, &p.foot, &them.foot)
        };
        let mut news = Vec::new();
        for (me, p) in self.people.iter().filter(|(_, p)| p.gone.is_none()) {
            let foes: Vec<_> = p.known.iter().filter(|id| any && whose(id).is_some_and(|a| a != *me && self.at_war(*me, a)) && sees(p, id)).copied().collect();
            if self.front.foes.get(me).map_or(!foes.is_empty(), |was| *was != foes) {
                news.push((*me, foes));
            }
        }
        for (me, foes) in news {
            self.send(me, ToClient::Event(GameEvent::Social(SocialNews::War(WarNews::Foes(foes.clone())))));
            if foes.is_empty() { self.front.foes.remove(&me); } else { self.front.foes.insert(me, foes); }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{game::Start, preview::Preview};
    use tl_flight::ShipSpec;
    use tl_jobs::Content;
    use tl_ledger::{Entry, Holder, MemoryStorage, MINT};

    const ANN: AccountId = AccountId(2000);
    const BOB: AccountId = AccountId(2001);
    const CAT: AccountId = AccountId(2002);

    /// Ann and Bob each have a company, and the two are at war over cargo. Cat is in neither.
    fn at_war() -> (Game<MemoryStorage>, u64) {
        let data = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
        let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
        let mut g = Game::open(MemoryStorage::new(), Content::load(&data).unwrap(), ships, 1_000_000).unwrap();
        g.start = Start::Flat;
        g.social = Some(tl_social::Rules::load(&data).unwrap());
        for p in [Preview::Combat, Preview::Fight, Preview::Social] {
            g.turn_on(p).unwrap();
        }
        for (who, name) in [(ANN, "Ann"), (BOB, "Bob"), (CAT, "Cat")] {
            g.join(who, name).unwrap();
            g.give(TxId(who.0), &Entry::credits(Holder::wallet(MINT), Holder::wallet(who), 50_000));
        }
        // The rules by themselves, since new accounts may not start a company in the game.
        let (Some(c), l) = (&mut g.circles, g.jobs.ledger_mut()) else { panic!() };
        let ctx = |n| tl_social::Ctx::new(TxId(n), 1_000_000);
        let s = c.social_mut();
        s.found(l, ctx(1), ANN, "Heron", "HER").unwrap();
        s.found(l, ctx(2), BOB, "Night", "NIG").unwrap();
        let night = s.company_of(BOB).unwrap().0;
        let none = tl_social::Stake::default();
        let t = tl_social::Terms { goal: tl_social::Goal::SinkCargo, hours: 48, allies: 0, stakes: [none.clone(), none] };
        s.offer_war(l, ctx(3), ANN, night, t.clone()).unwrap();
        let war = s.wars().next().unwrap().0;
        s.sign_war(l, ctx(4), BOB, war, &t).unwrap();
        g.now += 1800;
        (g, war)
    }
    fn ship(g: &Game<MemoryStorage>, of: AccountId) -> EntityId {
        g.ships.iter().find(|(_, s)| s.owner == of).map(|(id, _)| *id).unwrap()
    }
    fn hit(g: &mut Game<MemoryStorage>, by: EntityId, victim: EntityId, hull: f64) {
        g.act_on(Happened::Struck { by, victim, shield: 0.0, hull });
    }
    fn crimes(g: &Game<MemoryStorage>, of: AccountId) -> usize {
        g.fighting().unwrap().record_of(of).crimes.len()
    }
    fn score(g: &Game<MemoryStorage>, war: u64) -> [u64; 2] {
        let w = g.friends().unwrap().war(war).unwrap();
        [w.sides[0].score, w.sides[1].score]
    }

    #[test]
    fn a_shot_at_an_enemys_ship_is_allowed_and_one_at_a_bystander_aboard_her_is_not() {
        let (mut g, _) = at_war();
        let (hers, his, cats) = (ship(&g, ANN), ship(&g, BOB), ship(&g, CAT));
        hit(&mut g, hers, his, 25.0);
        assert_eq!(crimes(&g, ANN), 0);
        // Bob flies Cat's ship: it is him that they fight.
        g.people.get_mut(&BOB).unwrap().seat = Some(Seat { ship: cats, name: PILOT.into() });
        hit(&mut g, hers, cats, 25.0);
        assert_eq!(crimes(&g, ANN), 0);
        // Cat flies Bob's.
        g.people.get_mut(&BOB).unwrap().seat = None;
        g.people.get_mut(&CAT).unwrap().seat = Some(Seat { ship: his, name: PILOT.into() });
        hit(&mut g, hers, his, 25.0);
        assert!(crimes(&g, ANN) > 0);
        g.people.get_mut(&CAT).unwrap().seat = None;
        // In sight, those one may fire on are told apart.
        let mut seen = vec![his, cats];
        seen.sort();
        g.people.get_mut(&ANN).unwrap().known = seen;
        g.show_foes();
        assert_eq!(g.front.foes[&ANN], [his]);
    }

    #[test]
    fn cargo_counts_for_whoever_did_most_to_the_ship_and_only_in_the_war() {
        let (mut g, war) = at_war();
        let (hers, his, cats) = (ship(&g, ANN), ship(&g, BOB), ship(&g, CAT));
        let load = |g: &mut Game<MemoryStorage>, id| g.ships.get_mut(&id).unwrap().state.cargo.mass = 1_250.7;
        load(&mut g, his);
        g.act_on(Happened::Lost { ship: his });
        assert_eq!(score(&g, war), [0, 0], "nobody did it");
        load(&mut g, his);
        hit(&mut g, hers, his, 60.0);
        hit(&mut g, EntityId(999_999), his, 20.0);
        g.act_on(Happened::Lost { ship: his });
        assert_eq!(score(&g, war), [1_250, 0]);
        load(&mut g, his);
        hit(&mut g, hers, his, 20.0);
        hit(&mut g, cats, his, 60.0);
        g.act_on(Happened::Lost { ship: his });
        assert_eq!(score(&g, war), [1_250, 0], "Cat did it");
        load(&mut g, cats);
        hit(&mut g, hers, cats, 60.0);
        g.act_on(Happened::Lost { ship: cats });
        assert_eq!(score(&g, war), [1_250, 0], "a bystander's");
        // Repaired in between.
        load(&mut g, his);
        hit(&mut g, hers, his, 60.0);
        g.act_on(Happened::Mended { ship: his });
        g.act_on(Happened::Lost { ship: his });
        assert_eq!(score(&g, war), [1_250, 0]);

        // A copy that only follows leaves it to the other.
        g.follow_friends();
        load(&mut g, hers);
        hit(&mut g, his, hers, 60.0);
        g.act_on(Happened::Lost { ship: hers });
        assert_eq!(score(&g, war), [1_250, 0]);
        let sunk = g.take_sunk();
        assert_eq!(sunk, [(BOB, ANN, 1_250)]);
        g.follows = false;
        g.hear_sunk(sunk);
        assert_eq!(score(&g, war), [1_250, 1_250]);
    }

    #[test]
    fn every_place_that_can_be_fought_over_exists_and_none_is_in_a_story() {
        let world = World::with_sites();
        assert_eq!(sites(&world).len(), PLACES.len());
        assert!(sites(&World::tamber()).is_empty(), "without outposts there are none");
        let mut files = vec![std::path::PathBuf::from(concat!(env!("CARGO_MANIFEST_DIR"), "/../../data/stories"))];
        let mut read = 0;
        while let Some(f) = files.pop() {
            if f.is_dir() {
                files.extend(std::fs::read_dir(&f).unwrap().map(|e| e.unwrap().path()));
            } else if let Ok(text) = std::fs::read_to_string(&f) {
                read += 1;
                PLACES.iter().for_each(|p| assert!(!text.contains(p), "{p} is in {f:?}"));
            }
        }
        assert!(read > 0);
    }
}
