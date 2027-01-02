//! Joins `tl-combat` to the game: whose hands are on what, who sees and hears it, money and saves.
//! `Game::open` switches it on in every game.

use std::collections::BTreeSet;
use super::*;
use crate::save::KIND_SYSTEMS;
use crate::hear::{Noise, Noises, Reach};
use tl_combat::{decode, encode, Ask, Bill, Combat, Happened, RaiderData, ShipNow, Tell, To};
use tl_ledger::parcel::Parcel;

/// What being fetched costs a crew whose ship blew up, credits. Never more than they have.
pub(super) const RESCUE: i64 = 400;
/// The least fuel a ship comes home with, as a part of its tanks.
const TOPPED: f64 = 0.25;

impl<S: Storage> Game<S> {
    pub(super) fn start_combat(&mut self) -> Result<(), String> {
        let saved: HashMap<String, Vec<u8>> = self.jobs.ledger_mut().records(KIND_SYSTEMS).map_err(|e| e.to_string())?.into_iter().collect();
        let mut combat = Combat::new(self.specs.clone(), RaiderData::builtin(), rand::random());
        let names: Vec<_> = self.ships.iter().map(|(id, s)| self.prizes.get(id).map_or_else(|| self.ship_name(s), |p| p.name.clone())).collect();
        for ((id, s), name) in self.ships.iter_mut().zip(names) {
            let inside = saved.get(&key(s.item));
            if combat.add(*id, &name, &s.model, inside.map(Vec::as_slice)) && inside.is_none() {
                // Saved before there was ship combat: what she had been through counts as if it had just happened.
                combat.after_flight(*id, &mut s.state);
            }
        }
        for (id, p) in &self.prizes {
            combat.prize_again(*id, &p.name, p.job);
        }
        self.combat = Some(combat);
        self.jobs.offer_fights(true);
        Ok(())
    }

    /// Ships from another server arrive as damaged as they left.
    pub(super) fn take_in_damage(&mut self, parcel: &Parcel) {
        let Some(mut combat) = self.combat.take() else { return };
        for (_, k, bytes) in parcel.records.iter().filter(|r| r.0 == KIND_SYSTEMS) {
            if let Some((id, s)) = self.ships.iter().find(|(_, s)| key(s.item) == *k) {
                combat.add(*id, &self.ship_name(s), &s.model, Some(bytes));
            }
        }
        self.combat = Some(combat);
    }

    pub(super) fn ship_name(&self, s: &Ship) -> String {
        let model = self.specs.get(&s.model).map_or(s.model.as_str(), |m| &m.name);
        let owner = self.people.get(&s.owner).map(|p| &p.name).or_else(|| self.firm_of(s).map(|(_, x)| &x.name));
        owner.map_or(model.into(), |name| format!("{name}'s {model}"))
    }

    /// Whoever sits in a ship may be working a gun in it, whether or not they fly.
    pub(super) fn hands_on(&mut self, who: AccountId, control: &Control) {
        let (Some(combat), Control::Pilot(p)) = (&mut self.combat, control) else { return };
        let Some(me) = self.people.get(&who) else { return };
        if let Some(seat) = &me.seat {
            combat.control(seat.ship, me.id, p);
        } else if let FrameId::Interior(ship) = me.foot.frame {
            combat.control(ship, me.id, p);
        }
    }

    // Requests

    pub(super) fn is_combat_panel(&self, target: EntityId, point: &str) -> bool {
        self.combat.is_some() && point.starts_with("term_") && self.ships.contains_key(&target)
    }

    pub(super) fn use_panel(&mut self, who: AccountId, ship: EntityId, name: &str) -> Result<(), Refusal> {
        let me = &self.people[&who];
        if me.foot.frame != FrameId::Interior(ship) {
            return Err(Refusal::TooFar);
        }
        if me.seat.is_some() || self.hands_full(who) {
            return Err(Refusal::Busy);
        }
        let combat = self.combat.as_mut().ok_or(Refusal::Invalid)?;
        combat.use_panel(ship, me.id, me.foot.pos, name)?.then_some(()).ok_or(Refusal::Invalid)
    }

    pub(super) fn combat_ask(&mut self, who: AccountId, tx: TxId, bytes: &[u8]) -> Result<(), Refusal> {
        if self.combat.is_none() {
            return Err(Refusal::Invalid);
        }
        let ask: Ask = decode(bytes).ok_or(Refusal::Invalid)?;
        match ask {
            Ask::LayNet => return self.lay_net(who, tx),
            Ask::CutNet => return self.cut_net(who),
            _ => {}
        }
        let me = &self.people[&who];
        let FrameId::Interior(ship) = me.foot.frame else { return Err(Refusal::TooFar) };
        match ask {
            Ask::Target(Some(t)) if !me.known.contains(&t) => return Err(Refusal::Gone),
            Ask::Order(tl_systems::Order::Start(_) | tl_systems::Order::Take(_)) | Ask::FixHere if self.work.carried_by(who).is_some() => return Err(Refusal::Busy),
            Ask::Order(tl_systems::Order::Start(_) | tl_systems::Order::Take(_)) | Ask::FixHere if self.fight.as_ref().is_some_and(|f| !f.may_act(who, self.tick)) => return Err(Refusal::NotAllowed),
            _ => {}
        }
        let (lent, owner) = self.ships.get(&ship).map(|s| (s.lent, s.owner)).ok_or(Refusal::Gone)?;
        // A student does not pay the bills of their mentor's ship.
        if matches!(ask, Ask::Repair | Ask::Tow) && !self.may_take(owner, who) {
            return Err(Refusal::NotAllowed);
        }
        if let Ask::Refit(_) = ask {
            // Or a guest could sell her bare and keep the money.
            if lent || owner != who {
                return Err(Refusal::NotAllowed);
            }
            // Asked for twice, it is done once.
            if self.jobs.ledger_mut().applied(tx).map_err(|_| Refusal::Busy)?.is_some() {
                return Ok(());
            }
        }
        if matches!(ask, Ask::Tow) {
            self.job_call(who)?;
        }
        let combat = self.combat.as_mut().ok_or(Refusal::Invalid)?;
        let me = &self.people[&who];
        let bill = combat.ask(ship, me.id, ask)?;
        match ask {
            Ask::Order(tl_systems::Order::Vent { room, open: true }) => self.shut_off(ship, room),
            Ask::Clamp => return self.arrest_ship(ship).unwrap_or_else(|| self.clamp(ship)),
            Ask::LetGo => return self.let_go(ship),
            _ => {}
        }
        match bill {
            // Nobody pays for wear on a ship they only borrowed.
            Some(bill @ Bill::Repair { .. }) if lent => {
                if let Some(c) = &mut self.combat {
                    c.paid(bill);
                }
                Ok(())
            }
            Some(Bill::Tow { .. }) if lent => {
                self.bring_home(ship);
                Ok(())
            }
            None => Ok(()),
            Some(bill @ Bill::Repair { price, .. }) => self.repair(who, tx, ship, bill, price),
            Some(bill @ Bill::Refit { price, .. }) => self.refit(who, tx, ship, bill, price),
            Some(Bill::Tow { price, .. }) => {
                // Moved first: a server that dies in between has towed for nothing, not charged for it.
                self.bring_home(ship);
                if self.jobs.ledger().credits(who) > 0 {
                    self.charge(who, tx, price, Vec::new())?;
                }
                Ok(())
            }
        }
    }

    /// Shuts the doors of a room that is about to be vented, so that only its own air goes.
    fn shut_off(&mut self, ship: EntityId, room: usize) {
        let Some(name) = self.combat.as_ref().and_then(|c| c.systems(ship)).and_then(|(_, spec)| spec.rooms.get(room)).map(|r| &r.name) else { return };
        let Some(cabin) = cabin(&self.ships[&ship].model) else { return };
        let shut: Vec<_> = cabin.doors.iter().filter(|d| d.joins.contains(name)).map(|d| d.name.clone()).collect();
        let was = self.ship_doors(ship);
        let doors = &mut self.ships.get_mut(&ship).expect("just seen").doors;
        shut.iter().for_each(|d| doors.set(d, false));
        self.tell_ship_doors(ship, was);
    }

    pub(super) fn repair(&mut self, who: AccountId, tx: TxId, ship: EntityId, bill: Bill, price: i64) -> Result<(), Refusal> {
        let combat = self.combat.as_ref().ok_or(Refusal::Invalid)?;
        // Someone who cannot pay it all gets it for what they have, but only if she cannot fly:
        // nobody is ever stuck.
        let (sys, spec) = combat.systems(ship).ok_or(Refusal::Gone)?;
        if self.jobs.ledger().credits(who) < price {
            // Taking the reactor out does not count.
            let mut all_in = sys.clone();
            tl_systems::dock::fill(&mut all_in, spec);
            if all_in.status(spec) == tl_systems::Status::Working {
                return Err(Refusal::NotAllowed);
            }
        }
        let record = combat.record_mended(ship).map(|r| RecordChange::put(KIND_SYSTEMS, key(self.ships[&ship].item), r));
        self.charge(who, tx, price, record.into_iter().collect())?;
        if let Some(c) = &mut self.combat {
            c.paid(bill);
        }
        Ok(())
    }

    pub(super) fn charge(&mut self, who: AccountId, tx: TxId, price: i64, records: Vec<RecordChange>) -> Result<i64, Refusal> {
        let mut ctx = Ctx::new(tx, self.now);
        ctx.records = records;
        self.jobs.fine(ctx, who, price).map_err(|e| refusal("a combat bill", e))
    }

    /// Whole again in a hangar at Corrin, with everybody and everything still inside.
    pub(super) fn bring_home(&mut self, id: EntityId) {
        let Some(s) = self.ships.get(&id) else { return };
        let (item, was_at) = (s.item, s.at);
        if let Some(i) = was_at {
            self.stations[i].tower.left(item);
            self.report(Fact::Left { ship: item, station: self.stations[i].key });
        }
        if let Some(c) = &mut self.combat {
            c.renew(id);
        }
        let s = &self.ships[&id];
        let spec = &self.specs[&s.model];
        let mut state = ShipState::new(self.berth(item, spec), spec);
        state.fuel = s.state.fuel.max(spec.fuel_capacity * TOPPED);
        state.cargo = s.state.cargo;
        let pad = self.stations[0].pad_under(&self.world, &state.pose, self.tick);
        if let Some(pad) = pad {
            self.stations[0].park(item, pad);
        }
        let levers = PilotInput { mode: state.visible.mode, gear_down: true, ..PilotInput::default() };
        let s = self.ships.get_mut(&id).expect("just seen");
        (s.state, s.levers, s.at) = (state, levers, pad.map(|_| 0));
        s.was = Was { down: pad.is_some(), ..Was::default() };
        self.record_place(id, pad.map(|_| 0));
        if pad.is_some() {
            self.tower_says(0, id, TowerLine::Landed);
            self.report(Fact::Landed { ship: item, station: self.stations[0].key });
        }
    }

    // Time

    /// Once a second: nobody is ambushed before they have finished a first job, unless they are in the
    /// test world, where people go to be.
    pub(super) fn spare_beginners(&mut self) {
        let Some(combat) = &mut self.combat else { return };
        let old = |who: &AccountId| self.test.is_some() || self.jobs.player(*who).is_some_and(|p| !p.done.is_empty());
        let met: HashSet<EntityId> = self.people.iter().filter(|(who, _)| old(who)).filter_map(|(_, p)| if let FrameId::Interior(ship) = p.foot.frame { Some(ship) } else { None }).collect();
        combat.spare(self.ships.keys().copied().filter(|id| !met.contains(id)));
    }

    pub(super) fn step_combat(&mut self) {
        let Some(mut combat) = self.combat.take() else { return };
        // Between rooms with no door in the model, the way is always open.
        let opens: Vec<_> = self
            .ships
            .values()
            .filter(|s| !s.in_store())
            .map(|s| {
                move |a: &str, b: &str| {
                    let joins = |d: &&tl_sim::cabin::CabinDoor| d.joins.iter().any(|r| r == a) && d.joins.iter().any(|r| r == b);
                    let door = cabin(&s.model).and_then(|c| c.doors.iter().find(joins));
                    door.is_none_or(|d| s.doors.open(&d.name) > 0.05)
                }
            })
            .collect();
        let out: Vec<_> = self.ships.values().filter(|s| !s.in_store()).collect();
        let (world, tick) = (&self.world, self.tick);
        let airs = side_by_side(&out, |s| {
            let rooms: HashMap<&str, f64> = cabin(&s.model).map(|c| s.air.rooms(c).collect()).unwrap_or_default();
            (move |room: &str| rooms.get(room).copied().unwrap_or(1.0), s.air_beyond(world, tick))
        });
        let names: Vec<_> = self.ships.iter().filter(|(_, s)| !s.in_store()).map(|(id, s)| self.prizes.get(id).map_or_else(|| self.ship_name(s), |p| p.name.clone())).collect();
        let ships: Vec<_> = self
            .ships
            .iter()
            .filter(|(_, s)| !s.in_store())
            .zip(&opens)
            .zip(&names)
            .zip(&airs)
            .map(|((((id, s), open), name), (room, beyond))| ShipNow { id: *id, model: &s.model, name, state: &s.state, docked: (s.at.is_some() && s.was.down) || self.at_a_workshop(s), dark: self.wicks.as_ref().and_then(|w| w.get(*id)).map_or(0.0, |f| f.wick.dark), open: Some(open), air: Some(tl_combat::AirNow { room, beyond: *beyond }) })
            .collect();
        let aboard = |p: &'_ Person| match p.foot.frame {
            FrameId::Interior(ship) => Some((ship, p.foot.pos)),
            _ => None,
        };
        // Hands hold one thing: a part makes way for a crate that somebody handed them.
        for who in self.work.crates().filter_map(|(_, c)| c.held) {
            if let Some((ship, _)) = self.people.get(&who).and_then(aboard) {
                combat.drop_part(ship, self.people[&who].id);
            }
        }
        let people: Vec<_> = self
            .people
            .iter()
            .filter_map(|(who, p)| {
                let (ship, at) = aboard(p)?;
                Some(tl_combat::Aboard { who: p.id, ship, at, seat: p.seat.as_ref().map(|s| s.name.as_str()), able: p.gone.is_none() && self.fight.as_ref().is_none_or(|f| f.at_controls(*who)) })
            })
            .collect();
        let next = &mut self.next_id;
        combat.step(&self.world, &self.doors, self.tick, &ships, &people, &mut || {
            *next += 1;
            EntityId(*next - 1)
        });
        let (told, happened) = (combat.take_out(), combat.take_happened());
        let mut solid: Vec<_> = self.ships.iter_mut().map(|(id, s)| (*id, &self.specs[&s.model], &mut s.state)).collect();
        let knocks = combat.part_ships(&self.world, &self.doors, &mut solid);
        self.breathe_out(&combat);
        self.combat = Some(combat);
        for (id, speed) in knocks {
            self.jolt(id, speed);
        }
        self.tells.extend(told);
        for h in happened {
            self.act_on(h);
        }
    }

    /// Holes, vents, fire and the air plant change the air that people aboard breathe.
    fn breathe_out(&mut self, combat: &Combat) {
        let ids: Vec<_> = self.ships.keys().copied().collect();
        for id in ids {
            let s = &self.ships[&id];
            let Some(cabin) = cabin(&s.model) else { continue };
            let changed = |(r, (_, was)): (tl_combat::RoomAir, (&str, f64))| (r.air - was).abs() > 1.0e-9;
            let moved = combat.airs(id).zip(s.air.rooms(cabin)).any(changed);
            let was = if moved { self.ship_doors(id) } else { BTreeMap::new() };
            let air = &mut self.ships.get_mut(&id).expect("just seen").air;
            for r in combat.airs(id) {
                air.work(cabin, r.room, r.air, r.leaks, r.smoke);
            }
            if moved {
                self.tell_ship_doors(id, was);
            }
        }
    }

    /// Passes on what combat had to say. Everybody hears of their own ship, and of others as
    /// [`crate::hear`] says, in one message each.
    pub(super) fn tell_combat(&mut self) {
        let Some(combat) = &self.combat else { return };
        let tells = std::mem::take(&mut self.tells);
        if tells.is_empty() {
            return;
        }
        let mut crews: HashMap<EntityId, Vec<usize>> = HashMap::new();
        let (mut public, mut noises) = (Vec::new(), Vec::new());
        for (i, (to, tell)) in tells.iter().enumerate() {
            match to {
                To::Crew(ship) => crews.entry(*ship).or_default().push(i),
                To::Seers(ship) => {
                    public.push(i);
                    noises.push(Noise { ship: *ship, also: None, reach: reach(combat, tell) });
                }
            }
        }
        let noises = Noises::new(&self.sight, noises, self.tick.0);
        let bytes: Vec<_> = tells.iter().map(|(_, t)| encode(t)).collect();
        let mut out = Vec::new();
        for (who, p) in self.people.iter().filter(|(_, p)| p.gone.is_none()) {
            let crew = match p.foot.frame {
                FrameId::Interior(ship) => crews.get(&ship).map_or(&[][..], Vec::as_slice),
                _ => &[],
            };
            // In the order they happened.
            let mut hears: Vec<_> = noises.heard_by(&self.sight, p.id, &p.known, p.detail).map(|i| public[i]).chain(crew.iter().copied()).collect();
            hears.sort_unstable();
            if !hears.is_empty() {
                out.push((*who, ToClient::Combat(hears.into_iter().flat_map(|i| &bytes[i]).copied().collect())));
            }
        }
        for (who, m) in out {
            self.send(who, m);
        }
    }

    pub(super) fn act_on(&mut self, what: Happened) {
        self.hired_news(&what);
        if let Happened::Struck { by, victim, .. } = &what {
            self.in_trouble([*by, *victim]);
        }
        self.law_hears(&what);
        if let (Happened::Struck { by, victim, .. }, Some(w)) = (&what, &mut self.wicks) {
            // Nobody crosses away from a fight, on either side of it.
            w.hit(*by, self.tick);
            w.hit(*victim, self.tick);
        }
        if let Happened::Struck { victim, .. } = &what {
            self.damper_struck(*victim);
        }
        self.war_news(&what);
        match what {
            Happened::Beaten { bounty, by, tag, .. } | Happened::Away { bounty, by, tag, .. } => {
                let mut crew: Vec<_> = self.people.iter().filter(|(_, p)| matches!(p.foot.frame, FrameId::Interior(s) if by.contains(&s))).map(|(a, _)| *a).collect();
                if crew.is_empty() {
                    return;
                }
                self.beat_one(&crew, tag);
                self.without_mentors(&mut crew, &by);
                let share = bounty / (crew.len() as i64).max(1);
                if crew.is_empty() || share <= 0 {
                    return;
                }
                let shares: Vec<_> = crew.into_iter().map(|a| (a, share)).collect();
                if let Err(e) = self.jobs.reward(Ctx::new(TxId(rand::random()), self.now), &shares) {
                    log("a bounty", e);
                }
            }
            Happened::Adrift { ship } => self.leave_wreck(ship),
            Happened::Lost { ship } if self.prizes.contains_key(&ship) => self.prize_lost(ship),
            Happened::Lost { ship } => {
                let sunk = self.cargo_lost(ship);
                let near = self.ships.get(&ship).and_then(|s| self.nearest_port(&s.state.pose)).map(|(i, _)| self.stations[i].key);
                self.ship_lost(near);
                let Some(owner) = self.ships.get(&ship).map(|s| (!s.lent).then(|| self.payer(s)).or(self.lent_to(ship))) else { return };
                let by = self.downed.remove(&ship);
                self.outlaw_lost(ship, by);
                self.bring_home(ship);
                // Once she is saved as back, so that a crash in between counts nothing twice.
                self.count_cargo(sunk);
                let Some(owner) = owner else { return };
                if let Err(e) = self.charge(owner, TxId(rand::random()), RESCUE, Vec::new()) {
                    eprintln!("a rescue bill: {e:?}");
                }
            }
            Happened::Mended { ship } => {
                if let Some(s) = self.ships.get_mut(&ship) {
                    s.state.faults = Default::default();
                }
            }
            // For the jobs that asked for them, above.
            Happened::Arrived { .. } | Happened::Stopped { .. } | Happened::ConvoyLost { .. } => {}
            // Her own ship, and the same news as of anyone's. Without the Wick nobody has one.
            Happened::Wick { ship, what } => self.wick_news(ship, what),
            // These do nothing unless fighting on foot is on as well.
            Happened::Hurt { who, damage, burnt } => {
                self.fight(|f, h| f.hurt_aboard(h, who, damage, burnt));
            }
            Happened::Struck { .. } => {}
            Happened::Down { ship, by } => {
                if let Some(by) = by.first() {
                    self.downed.insert(ship, *by);
                }
            }
        }
    }

    /// The port it was bound for has one ship fewer coming.
    pub(super) fn ship_lost(&mut self, station: Option<&str>) {
        if let Some(place) = station.and_then(crate::deals::market_of) {
            self.lose_a_ship(place);
        }
    }

    pub(super) fn combat_records(&self) -> Vec<RecordChange> {
        let Some(c) = &self.combat else { return Vec::new() };
        self.ships.iter().filter(|(_, s)| !s.lent || s.prize).filter_map(|(id, s)| Some(RecordChange::put(KIND_SYSTEMS, key(s.item), c.record(*id)?))).collect()
    }

    // Seeing

    /// Computer-run ships and missiles. A raider is listed only for the ships and the people on foot
    /// that have found her.
    pub(super) fn list_combat(&self, all: &mut Sight) {
        let Some(c) = &self.combat else { return };
        for (id, _, p) in c.missiles() {
            all.add(Kind::Ship { open: false }, EntityState { id, pose: p.pose, vel: p.vel, ship: None, person: None });
        }
        if c.npcs().next().is_none() {
            return;
        }
        let eyes: Vec<_> = self.people.values().map(|p| (p, self.in_system(&p.pose()))).collect();
        // A Wick that burns and a damper that draws can be seen by anyone, as far off as any damper reaches.
        const GLOW: f64 = 30_000.0;
        let burning: Vec<_> = c.warming_raiders().map(|(id, ..)| id).collect();
        let npcs: Vec<_> = c.npcs().collect();
        // With many people and many raiders there are a great many pairs.
        let (near, dampers) = (self.near(), &self.dampers);
        let found = side_by_side(&npcs, |(id, _, s)| {
            let id = *id;
            let Some(spots) = c.spotting(id) else { return Vec::new() };
            let glows = burning.contains(&id) || dampers.is_drawing(id);
            let there = near.in_system(&s.pose);
            let mut to = BTreeSet::new();
            for (p, here) in &eyes {
                // A little further to lose her than to find her.
                let far = there.distance(*here) / if p.known.binary_search(&id).is_ok() { 1.1 } else { 1.0 };
                let ship = match p.foot.frame {
                    FrameId::Interior(s) => Some(s),
                    _ => None,
                };
                let finder = ship.unwrap_or(p.id);
                if !to.contains(&finder) && (spots(ship, far) || glows && far < GLOW) {
                    to.insert(finder);
                }
            }
            to.into_iter().collect()
        });
        for ((id, _, s), to) in npcs.into_iter().zip(found) {
            let state = EntityState { id, pose: s.pose, vel: s.vel, ship: Some(s.visible), person: None };
            all.add_hidden(Kind::Ship { open: false }, state, to);
        }
    }

    /// The `Spawn` of anything of ours, and who a ship is.
    pub(super) fn introduce_combat(&mut self, who: AccountId, id: EntityId) {
        // A ship that came this very tick is shown before the fighting has heard of her.
        let new = self.ships.get(&id).filter(|_| self.combat.as_ref().is_some_and(|c| c.systems(id).is_none()));
        if let Some((name, model)) = new.map(|s| (self.ship_name(s), s.model.clone())) {
            self.combat.as_mut().expect("just looked").add(id, &name, &model, None);
        }
        let Some(c) = &self.combat else { return };
        let npc = c.npc(id).map(|(model, s)| (EntityKind::Ship { model: model.into() }, s.pose));
        let missile = || c.missiles().find(|m| m.0 == id).map(|(_, model, p)| (EntityKind::Missile { model: model.into() }, p.pose));
        let spawn = npc.or_else(missile);
        let contact = c.introduce(id).map(|t| encode(&self.side_for(who, t)));
        if let Some((kind, pose)) = spawn {
            self.send(who, ToClient::Spawn { id, item: None, kind, pose });
        }
        let prize = self.prize_news(id).map(|t| encode(&t));
        for bytes in contact.into_iter().chain(prize) {
            self.send(who, ToClient::Combat(bytes));
        }
    }

    /// Every player's ship, for rehearsals and tests that need them somewhere else.
    pub fn ships_mut(&mut self) -> impl Iterator<Item = (EntityId, &mut ShipState)> {
        self.ships.iter_mut().map(|(id, s)| (*id, &mut s.state))
    }

    /// For tests and moderators' tools.
    pub fn combat_mut(&mut self) -> Option<&mut Combat> {
        self.combat.as_mut()
    }
}

fn reach(combat: &Combat, tell: &Tell) -> Reach {
    match tell {
        Tell::Fired(f) => {
            let gun = combat.systems(f.ship).and_then(|(_, spec)| tl_systems::guns::stats(spec.hardpoints.get(usize::from(f.hardpoint))?));
            Reach::Shot(f.aim * gun.map_or(0.0, |g| g.range))
        }
        Tell::Hit { .. } => Reach::Near,
        Tell::Aims { .. } => Reach::Fine,
        _ => Reach::All,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{game::Start, preview::Preview};
    use tl_flight::ShipSpec;
    use tl_jobs::Content;
    use tl_ledger::MemoryStorage;

    #[test]
    fn ship_hits_hurt_the_crew_and_go_on_the_pilots_record() {
        let data = std::path::Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
        let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
        let mut g = Game::open(MemoryStorage::new(), Content::load(&data).unwrap(), ships, 1_000_000).unwrap();
        g.start = Start::Flat;
        g.turn_on(Preview::Combat).unwrap();
        g.turn_on(Preview::Fight).unwrap();
        let (ann, bob) = (AccountId(2000), AccountId(2001));
        g.join(ann, "Ann").unwrap();
        g.join(bob, "Bob").unwrap();
        let ship = |g: &Game<MemoryStorage>, who| g.ships.iter().find(|(_, s)| s.owner == who).map(|(id, _)| *id).unwrap();
        let (hers, his) = (ship(&g, ann), ship(&g, bob));
        // His shield took it whole, once: that is forgiven.
        g.act_on(Happened::Struck { by: hers, victim: his, shield: 40.0, hull: 0.0 });
        assert!(g.fighting().unwrap().record_of(ann).crimes.is_empty());
        // Her ship, but a borrowed one: whoever flies it answers.
        g.ships.get_mut(&hers).unwrap().pilot = Some(ann);
        g.act_on(Happened::Struck { by: hers, victim: his, shield: 0.0, hull: 25.0 });
        assert!(!g.fighting().unwrap().record_of(ann).crimes.is_empty());
        assert!(g.fighting().unwrap().record_of(bob).crimes.is_empty());
        let body = g.people[&bob].id;
        let sound = g.fighting().unwrap().body_of(bob).unwrap().health();
        g.act_on(Happened::Hurt { who: body, damage: 30.0, burnt: false });
        assert_ne!(g.fighting().unwrap().body_of(bob).unwrap().health(), sound);
    }
}
