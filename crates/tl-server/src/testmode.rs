//! Test worlds: going anywhere at once, any ship, repairs, money, crates and the time of day.
//!
//! Only a server started with `--test` has this, and only on a save begun that way. Everywhere else
//! `Game::test` is `None` and all of it is refused.

use super::*;
use tl_core::test::{Hour, LawScene, TestAsk};
use tl_jobs::{marks::{next, By}, Goal, Verb};
use tl_sim::spots::{anywhere, find_spot, upright, Berth};

/// The name that `Welcome` lists among the unfinished features, so that the client shows its menu.
pub const NAME: &str = "test";
/// The most credits in one go.
const GRANT: i64 = 10_000_000;
/// The place that stands for wherever the player's story goes on.
const NEXT: &str = "story";
/// The place that stands for wherever the step in hand of the player's job is done.
const POINT: &str = "job";
/// Beside a raider of this kind, a name in `data/combat/raiders.ron`, who is beaten already.
const BEATEN: &str = "beaten/";
/// How far ahead a raider who runs is put, metres.
const AHEAD: f64 = 8_000.0;
/// Square metres of a hole that the hand tool can shut.
const TEAR: f64 = 0.004;
/// Steps in which the sun is looked for, seconds.
const LOOK: u64 = 15;

#[derive(Default)]
pub(super) struct TestWorld {
    safe: bool,
    /// Time has jumped, so every client has to join again to hear of it.
    jumped: bool,
}

impl<S: Storage> Game<S> {
    /// Makes this a test world. Call right after `open`, before anyone joins.
    pub fn allow_tests(&mut self) {
        self.test = Some(TestWorld::default());
        self.previews.push(NAME.into());
    }

    /// Whether time has just jumped. [`Host`](crate::host::Host) then drops every connection, and the
    /// clients come back by themselves.
    pub fn take_jump(&mut self) -> bool {
        self.test.as_mut().is_some_and(|t| std::mem::take(&mut t.jumped))
    }

    pub(super) fn test_ask(&mut self, who: AccountId, ctx: Ctx, ask: TestAsk) -> Result<(), Refusal> {
        let test = self.test.as_mut().ok_or(Refusal::NotAllowed)?;
        match ask {
            TestAsk::Go { to, ship } => {
                self.go(who, &to, ship)?;
                if let Some(f) = &mut self.fight {
                    f.clean_slate(who, false, self.now as i64);
                }
                Ok(())
            }
            TestAsk::Ship { model } => self.swap_ship(who, ctx, &model),
            TestAsk::Event { kind } => {
                let place = self.streets().port(who).and_then(crate::deals::market_of).unwrap_or("vantry");
                let (now, mut begun) = (self.now, false);
                self.with_events(|d, jobs, _, here| {
                    begun = d.want_event(jobs, &kind, place, here, now)?;
                    Ok(())
                });
                if begun { Ok(()) } else { Err(Refusal::Invalid) }
            }
            TestAsk::Mend => {
                if let Some(f) = &mut self.fight {
                    f.clean_slate(who, true, self.now as i64);
                }
                let id = self.own_ship(who).ok_or(Refusal::Gone)?;
                let s = self.ships.get_mut(&id).ok_or(Refusal::Gone)?;
                mend(&mut s.state, &self.specs[&s.model]);
                if let Some(c) = &mut self.combat {
                    c.renew(id);
                }
                if let Some(w) = &mut self.wicks {
                    w.refill(id);
                }
                Ok(())
            }
            TestAsk::Upright => {
                let s = self.own_ship(who).and_then(|id| self.ships.get_mut(&id)).ok_or(Refusal::Gone)?;
                upright(&self.world, &mut s.state, &self.specs[&s.model], self.tick);
                Ok(())
            }
            TestAsk::Rover { model, load } => {
                self.bring_rover(who, ctx, &model)?;
                load.map_or(Ok(()), |good| self.load_rover(who, &good))
            }
            TestAsk::Scar => self.fight.as_mut().ok_or(Refusal::NotAllowed)?.scar(who),
            TestAsk::Wear => {
                let needs = self.fight.as_mut().filter(|f| f.survival).and_then(|f| f.needs_mut(who)).ok_or(Refusal::NotAllowed)?;
                (needs.food, needs.water, needs.stamina, needs.dose, needs.fed) = (0.08, 0.05, 0.3, 0.5, 0.0);
                Ok(())
            }
            TestAsk::Tear => {
                let id = self.own_ship(who).ok_or(Refusal::Gone)?;
                let (Some(c), Some(f)) = (&mut self.combat, &mut self.fight) else { return Err(Refusal::NotAllowed) };
                let hold = c.systems(id).and_then(|(_, spec)| spec.rooms.iter().position(|r| r.name == "hold")).ok_or(Refusal::Invalid)?;
                c.systems_mut(id).ok_or(Refusal::Gone)?.rooms[hold].breach = TEAR;
                f.tear(who);
                let room = self.ships.get(&id).and_then(|s| cabin(&s.model)).and_then(|c| c.rooms.iter().find(|r| r.name == "hold")).ok_or(Refusal::Invalid)?;
                let pos = DVec3::new(0.0, room.min.y, (room.min.z + room.max.z) * 0.5);
                self.stand_up(who);
                let me = self.people.get_mut(&who).ok_or(Refusal::Gone)?;
                (me.foot, me.fell_from) = (standing(&Pose { frame: FrameId::Interior(id), pos, rot: DQuat::IDENTITY }), None);
                Ok(())
            }
            TestAsk::Arm { guns } => self.fight(|f, h| f.outfit(h, who, ctx.tx, &guns)).unwrap_or(Err(Refusal::NotAllowed)),
            TestAsk::Jail { at } => {
                self.stand_up(who);
                self.fight(|f, h| f.jail_at(h, who, &at)).unwrap_or(Err(Refusal::NotAllowed))
            }
            TestAsk::Law(scene) => {
                if scene == LawScene::Checkpoint {
                    self.round_now(who);
                }
                // They may have been moved here in this very tick.
                let p = self.people.get(&who).ok_or(Refusal::Gone)?;
                let (foot, air) = (p.foot, f64::from(p.suit.air));
                self.fight(|f, h| {
                    f.moved(who, &foot, air);
                    f.law_scene(h, who, scene)
                }).unwrap_or(Err(Refusal::NotAllowed))
            }
            TestAsk::Money { amount } if amount > GRANT => Err(Refusal::Invalid),
            TestAsk::Money { amount } => {
                done("test money", self.jobs.grant(ctx, who, amount))?;
                // To try out contracts and trade with others, without a first job done for it.
                self.jobs.vouch(who).map_err(|e| refusal("test trade", e))
            }
            TestAsk::Crates { good, count } => {
                let s = self.own_ship(who).map(|id| &self.ships[&id]).ok_or(Refusal::Gone)?;
                let edge = self.jobs.content().goods.get(&good).ok_or(Refusal::Invalid)?.crate_edge_m;
                let bays = self.holds.get(&s.model).map_or(0, |h| h.bays.iter().filter(|b| b.size >= edge).count());
                done("test crates", self.jobs.stock(ctx, who, &good, count, s.item, bays))
            }
            TestAsk::EmptyHold => {
                let ship = self.own_ship(who).map(|id| self.ships[&id].item).ok_or(Refusal::Gone)?;
                let aboard: Vec<ItemId> = self.jobs.ledger().items_at(&tl_ledger::Place::Ship(ship)).collect();
                aboard.into_iter().try_for_each(|item| done("test hold", self.jobs.destroy(Ctx::new(TxId(rand::random()), self.now), item)))
            }
            TestAsk::Story { story, chapter } => {
                let at = self.play_story(who, &story, &chapter)?;
                self.stand_up(who);
                let me = self.people.get_mut(&who).ok_or(Refusal::Gone)?;
                (me.foot, me.fell_from) = (standing(&at), None);
                Ok(())
            }
            TestAsk::Job { key } => {
                self.clear_jobs(who)?;
                done("test job", self.jobs.start(ctx, who, &key))
            }
            TestAsk::Skip => {
                let job = self.jobs.jobs_of(who).next().ok_or(Refusal::Gone)?;
                let (id, def) = (job.id, self.jobs.content().def(&job.def).ok_or(Refusal::Gone)?);
                let goal = def.steps.get(usize::from(job.stage)).map(|s| &s.goal);
                if let Some(to) = goal.and_then(|g| after(&self.world, g)) {
                    self.go(who, &to, true)?;
                }
                done("test skip", self.jobs.skip(ctx, id))
            }
            TestAsk::Begin => {
                let at = self.arrivals(who).ok_or(Refusal::Gone)?;
                let id = self.own_ship(who).ok_or(Refusal::Gone)?;
                let item = self.ships[&id].item;
                if self.jobs.ledger().items_at(&tl_ledger::Place::Ship(item)).next().is_some() {
                    return Err(Refusal::Busy);
                }
                self.clear_jobs(who)?;
                done("test beginning", self.jobs.choose_again(ctx, who))?;
                self.stand_up(who);
                let me = self.people.get_mut(&who).ok_or(Refusal::Gone)?;
                (me.foot, me.fell_from) = (at, None);
                self.send_starts(who);
                self.send_screen(who);
                Ok(())
            }
            TestAsk::Hour(hour) => self.wait_until(who, hour),
            TestAsk::Interdict { runaway } => {
                let id = self.own_ship(who).ok_or(Refusal::Gone)?;
                let (Some(c), Some(s)) = (&mut self.combat, self.ships.get(&id)) else { return Err(Refusal::Invalid) };
                if !runaway {
                    c.expect_raiders(id);
                    return Ok(());
                }
                let at = Pose { pos: s.state.pose.pos + s.state.pose.forward() * AHEAD, ..s.state.pose };
                let next = &mut self.next_id;
                c.runaway(&self.world, &at, &mut || {
                    *next += 1;
                    EntityId(*next - 1)
                }).ok_or(Refusal::Invalid)?;
                Ok(())
            }
            TestAsk::Safe { on } => {
                test.safe = on;
                Ok(())
            }
        }
    }

    /// Undoes this tick's damage and fuel use, if the world is set so.
    pub(super) fn keep_safe(&mut self) {
        if self.test.as_ref().is_some_and(|t| t.safe) {
            for (id, s) in &mut self.ships {
                mend(&mut s.state, &self.specs[&s.model]);
                // Systems last longer than a third of a second.
                if let Some(c) = self.combat.as_mut().filter(|_| self.tick.0.is_multiple_of(10)) {
                    c.keep_whole(*id);
                }
            }
        }
    }

    fn clear_jobs(&mut self, who: AccountId) -> Result<(), Refusal> {
        let led: Vec<u64> = self.jobs.jobs_of(who).filter(|j| j.leader == who).map(|j| j.id).collect();
        led.into_iter().try_for_each(|job| done("test job", self.jobs.abandon(Ctx::new(TxId(rand::random()), self.now), who, job)))
    }

    fn own_ship(&self, who: AccountId) -> Option<EntityId> {
        self.ship(self.ship_out(who)?).map(|(id, _)| id)
    }

    fn go(&mut self, who: AccountId, to: &str, by_ship: bool) -> Result<(), Refusal> {
        if to == NEXT {
            return self.go_on(who);
        }
        if to == POINT {
            return self.go_to_work(who);
        }
        if let Some(kind) = to.strip_prefix(BEATEN) {
            return self.go_to_beaten(who, kind);
        }
        let (foot, ship) = match to.strip_prefix("animal/") {
            Some(kind) => self.animals.as_ref().and_then(|a| a.meet(&self.world, self.tick, kind)),
            None => find_spot(&self.world, to).or_else(|| anywhere(&self.world, self.tick, to)).map(|s| (s.foot, s.ship)),
        }.ok_or(Refusal::Invalid)?;
        if !by_ship {
            let foot = foot.ok_or(Refusal::Invalid)?;
            self.stand_up(who);
            let me = self.people.get_mut(&who).ok_or(Refusal::Gone)?;
            (me.foot, me.fell_from) = (standing(&foot), None);
            return Ok(());
        }
        let id = self.own_ship(who).ok_or(Refusal::Gone)?;
        self.put_ship(id, ship.ok_or(Refusal::Invalid)?)?;
        self.at_the_controls(who, id)
    }

    /// To open space off Corrin, with a raider shot to a standstill within reach of the clamps.
    fn go_to_beaten(&mut self, who: AccountId, kind: &str) -> Result<(), Refusal> {
        let id = self.own_ship(who).ok_or(Refusal::Gone)?;
        let c = self.combat.as_ref().ok_or(Refusal::NotAllowed)?;
        // Away from whoever is still there from last time.
        let others: Vec<DVec3> = self.ships.iter().filter(|(s, _)| **s != id).map(|(_, s)| &s.state.pose).chain(c.npcs().map(|n| &n.2.pose)).map(|p| self.in_system(p)).collect();
        let here = |n: u32| Pose { frame: FrameId::Body(tl_world::body::CORRIN), pos: DVec3::new(f64::from(n) * 5_000.0, 30_000.0, -60_000.0), rot: DQuat::IDENTITY };
        let at = (0..50).map(here).find(|p| others.iter().all(|o| o.distance(self.in_system(p)) > 4_000.0)).ok_or(Refusal::NoSpace)?;
        self.put_ship(id, Berth::There(at))?;
        self.at_the_controls(who, id)?;
        let hers = Pose { pos: at.pos + DVec3::new(50.0, 8.0, -20.0), rot: DQuat::from_euler(glam::EulerRot::XYZ, 0.3, 2.0, -0.5), ..at };
        let (c, next) = (self.combat.as_mut().expect("just seen"), &mut self.next_id);
        let mut new_id = || {
            *next += 1;
            EntityId(*next - 1)
        };
        let her = c.raider(&self.world, kind, &hers, Velocity::default(), &mut new_id).ok_or(Refusal::Invalid)?;
        for _ in 0..2_000 {
            if c.systems(her).is_none_or(|(s, spec)| s.status(spec) != tl_systems::Status::Working) {
                break;
            }
            c.harm(id, her, 5.0);
        }
        Ok(())
    }

    /// To wherever the story in hand goes on.
    fn go_on(&mut self, who: AccountId) -> Result<(), Refusal> {
        let from = self.visitor(who, &[]).ok_or(Refusal::Gone)?.feet;
        let full = self.work.carried_by(who).is_some();
        let next = self.tales.as_ref().and_then(|t| t.next(&self.work, &self.world, self.tick, who, &from, full)).ok_or(Refusal::Invalid)?;
        let (at, within, person) = match next {
            tales::Next::Walk { at, within, person } => (at, within, person),
            tales::Next::Fly(at, way) => {
                let up = if matches!(at.frame, FrameId::Body(b) if self.world.body(b).is_some_and(|b| b.ground.is_some())) { at.pos.normalize() } else { DVec3::Y };
                let id = self.own_ship(who).ok_or(Refusal::Gone)?;
                self.put_ship(id, Berth::There(Pose { rot: tl_flight::state::level(way, up), ..at }))?;
                return self.at_the_controls(who, id);
            }
            tales::Next::Board => {
                let id = self.own_ship(who).ok_or(Refusal::Gone)?;
                return self.at_the_controls(who, id);
            }
        };
        let foot = self.room_beside(&at, within, person).ok_or(Refusal::NoSpace)?;
        self.stand_at(who, foot)
    }

    fn stand_at(&mut self, who: AccountId, foot: FootState) -> Result<(), Refusal> {
        self.stand_up(who);
        let me = self.people.get_mut(&who).ok_or(Refusal::Gone)?;
        let carrying = (me.foot.carrying, me.foot.speed_scale);
        (me.foot, me.fell_from) = (foot, None);
        (me.foot.carrying, me.foot.speed_scale) = carrying;
        Ok(())
    }

    /// To where the step in hand of their job is done, with their ship: just short of a gate, down on the pad of the
    /// place, or on foot beside the next thing to do. The work itself is left to them.
    fn go_to_work(&mut self, who: AccountId) -> Result<(), Refusal> {
        let job = self.jobs.jobs_of(who).next().ok_or(Refusal::Gone)?;
        let content = self.jobs.content();
        let def = content.def(&job.def).ok_or(Refusal::Gone)?;
        let goal = &def.steps.get(usize::from(job.stage)).ok_or(Refusal::Gone)?.goal;
        let marks = content.marks.get(&job.def).map_or(&[][..], Vec::as_slice);
        let choice = || content.twists.get(&job.def)?.choices.iter().find(|c| c.step == job.stage)?.mark(0);
        let mark = next(marks, job.stage, job.count_at(job.stage)).map(|n| n.0.clone()).or_else(choice);
        let port = match goal {
            Goal::Load | Goal::Do(Verb::Buy | Verb::Sample | Verb::Crack, ..) => Some(&def.from),
            Goal::Deliver | Goal::Do(..) => Some(&def.to),
            _ => None,
        };
        let port = port.and_then(|site| content.sites.get(site)).map(|s| s.station.clone());
        let id = self.own_ship(who).ok_or(Refusal::Gone)?;
        let Some(mark) = mark else {
            let station = match port.as_deref().ok_or(Refusal::Invalid)? {
                "corrin" => body::CORRIN,
                "vantry" => body::VANTRY,
                other => tl_jobs::outposts::named(other).ok_or(Refusal::Invalid)?.id,
            };
            return self.stand_by_the_ship(who, id, station);
        };
        if let Some(spot) = mark.near.aboard() {
            let inside = cabin(&self.ships[&id].model).ok_or(Refusal::Invalid)?;
            let (words, seat) = spot.find();
            let at = Pose { frame: FrameId::Interior(id), pos: inside.spot(words, seat) + DVec3::from(mark.at) - DVec3::Y * 1.2, rot: DQuat::IDENTITY };
            let foot = self.room_beside(&at, mark.radius, false).ok_or(Refusal::NoSpace)?;
            return self.stand_at(who, foot);
        }
        let at = mark.pose();
        if mark.by == By::Ship {
            let back = at.rot * DVec3::Z * (mark.radius * 4.0).clamp(150.0, 1_500.0);
            // Hills may stand in the way in, so higher up if need be.
            let clear = |up: f64| {
                let p = Pose { pos: at.pos + back + at.up() * up, ..at };
                (tl_sim::ground_under(&self.world, &p, self.tick).is_none_or(|g| g.height > 60.0)).then_some(p)
            };
            let p = [0.0, 150.0, 400.0, 1_000.0].into_iter().find_map(clear).ok_or(Refusal::NoSpace)?;
            self.put_ship(id, Berth::There(p))?;
            return self.at_the_controls(who, id);
        }
        let station = if mark.near.body() == body::CORRIN_RIM { body::CORRIN } else { mark.near.body() };
        if mark.by == By::Landed {
            self.put_ship(id, Berth::Pad { station, pad: 0 })?;
            return self.at_the_controls(who, id);
        }
        let near = |w: &World, tick, pose: &Pose| w.change_frame(pose, &Velocity::default(), at.frame, tick).is_some_and(|(p, _)| p.pos.distance(at.pos) < 1_000.0);
        if !near(&self.world, self.tick, &self.ships[&id].state.pose) {
            self.put_ship(id, Berth::Pad { station, pad: 0 })?;
        }
        match self.room_beside(&at, mark.radius, mark.by == By::Foot) {
            Some(foot) => self.stand_at(who, foot),
            None => self.stand_by_the_ship(who, id, station),
        }
    }

    /// On foot beside their ship, which is brought to a pad of this place unless it stands there.
    fn stand_by_the_ship(&mut self, who: AccountId, id: EntityId, station: u16) -> Result<(), Refusal> {
        let pads = tl_sim::pads(station);
        let on = |g: &Self, p: &Pose| g.world.change_frame(&g.ships[&id].state.pose, &Velocity::default(), p.frame, g.tick).is_some_and(|(at, _)| at.pos.distance(p.pos) < 25.0);
        if !pads.iter().any(|p| on(self, p)) {
            self.put_ship(id, Berth::Pad { station, pad: 0 })?;
        }
        let pad = *pads.iter().find(|p| on(self, p)).ok_or(Refusal::Gone)?;
        let beside = [14.0, -14.0, 17.0, -17.0, 20.0, -20.0].into_iter().find_map(|x| self.room_beside(&Pose { pos: pad.pos + pad.rot * DVec3::X * x, ..pad }, 3.0, false));
        self.stand_at(who, beside.ok_or(Refusal::NoSpace)?)
    }

    /// Somewhere to stand on a floor near `at`, looking at it, with nothing between.
    fn room_beside(&self, at: &Pose, within: f64, person: bool) -> Option<FootState> {
        let around = self.around();
        // A person looks out along their own -Z. A thing is best seen from the front, too.
        let front = if person { std::f64::consts::PI } else { 0.0 };
        let turns = [0.0, 1.0, -1.0, 2.0, -2.0, 3.0, -3.0, 4.0].map(|n| front + n * std::f64::consts::FRAC_PI_4);
        let offs = [1.3, 0.9, 1.8, 2.4].map(|o: f64| o.min(within * 0.8));
        let try_at = |off: f64, turn: f64| {
            let rot = at.rot * DQuat::from_rotation_y(turn);
            let start = Pose { pos: at.pos + rot * DVec3::Z * off + at.up() * 0.3, rot, ..*at };
            let mut foot = standing(&start);
            for _ in 0..2 * SECOND {
                step_person(&mut foot, &FootInput::default(), &around);
            }
            let slid = foot.pose().pos - start.pos;
            let eyes = Pose { pos: foot.pos + foot.up() * 1.5, ..foot.pose() };
            // Over low things, as it is walls that matter.
            let aim = at.pos + at.up() * (1.2 - (at.pos - foot.pos).dot(at.up())).max(0.0);
            let open = tl_sim::first_hit(&around, &eyes, (aim - eyes.pos) * 0.8, 0.0).is_none();
            let good = foot.frame == at.frame && foot.grounded && (slid - at.up() * slid.dot(at.up())).length() < 0.3 && foot.pos.distance(at.pos) < within && open;
            good.then_some(foot)
        };
        offs.into_iter().flat_map(|off| turns.map(|t| (off, t))).find_map(|(off, turn)| try_at(off, turn))
    }

    /// Moves a ship at once, with everyone and everything aboard, as if it had always been there.
    fn put_ship(&mut self, id: EntityId, berth: Berth) -> Result<(), Refusal> {
        let berth = self.free_berth(id, berth).ok_or(Refusal::NoSpace)?;
        let ship = self.ships.get_mut(&id).ok_or(Refusal::Gone)?;
        if !berth.fits(&self.specs[&ship.model]) {
            return Err(Refusal::NoSpace);
        }
        let state = berth.ship(&self.world, &self.specs[&ship.model], self.tick).ok_or(Refusal::Invalid)?;
        let v = state.visible;
        ship.levers = PilotInput { mode: v.mode, gear_down: v.gear > 0.5, throttle: v.throttle.into(), ..PilotInput::default() };
        ship.state = ShipState { fuel: ship.state.fuel, hull: ship.state.hull, faults: ship.state.faults, condition: ship.state.condition, cargo: ship.state.cargo, ..state };
        (ship.excused, ship.stowed) = (false, None);
        if let Some(w) = &mut self.wicks {
            w.clear(id);
        }
        let (item, pad) = (ship.item, if let Berth::Pad { station, pad } = berth { Some((station, pad)) } else { None });
        for st in &mut self.stations {
            st.tower.left(item);
        }
        // Only ports with a tower keep count of their pads.
        let at = pad.and_then(|(station, pad)| Some((self.stations.iter().position(|s| s.id == station)?, pad)));
        if let Some((i, pad)) = at {
            self.stations[i].park(item, pad);
        }
        let in_air = self.world.sample(&self.ships[&id].state.pose, self.tick).air_density > 0.0;
        let ship = self.ships.get_mut(&id).expect("just seen");
        ship.at = at.map(|a| a.0);
        ship.was = Was { down: pad.is_some(), burning: false, in_air, docked: false };
        self.record_place(id, at.map(|a| a.0));
        Ok(())
    }

    /// The berth asked for, or the next pad there that no other ship stands on.
    fn free_berth(&self, id: EntityId, berth: Berth) -> Option<Berth> {
        let Berth::Pad { station, pad } = berth else { return Some(berth) };
        let (pads, spec) = (tl_sim::pads(station), &self.specs[&self.ships.get(&id)?.model]);
        let taken = |p: &Pose| {
            self.ships.iter().filter(|(other, _)| **other != id).any(|(_, s)| {
                self.world.change_frame(&s.state.pose, &Velocity::default(), p.frame, self.tick).is_some_and(|(at, _)| at.pos.distance(p.pos) < 25.0)
            })
        };
        let n = pads.len();
        (0..n).map(|i| (usize::from(pad) + i) % n).find(|i| tl_sim::fits(station, *i as u16, spec) && !taken(&pads[*i])).map(|i| Berth::Pad { station, pad: i as u16 })
    }

    fn stand_up(&mut self, who: AccountId) {
        let Some(me) = self.people.get_mut(&who) else { return };
        let (id, Some(seat)) = (me.id, me.seat.take()) else { return };
        if let Some(s) = self.ships.get_mut(&seat.ship).filter(|_| seat.name == PILOT) {
            s.levers = coasting(&s.levers);
        }
        self.send_seen(id, GameEvent::LeftSeat { who: id, ship: seat.ship, seat: seat.name });
    }

    fn at_the_controls(&mut self, who: AccountId, ship: EntityId) -> Result<(), Refusal> {
        if self.flying(who) == Some(ship) {
            return Ok(());
        }
        if self.ships.get(&ship).is_some_and(Ship::in_store) {
            self.put_ship(ship, Berth::Pad { station: body::CORRIN, pad: 0 }).or_else(|_| self.put_ship(ship, Berth::NearRing(3_000.0)))?;
        }
        // Hands are needed for flying, so whatever they carry stays where they were.
        let ctx = Ctx::new(TxId(rand::random()), self.now);
        self.with_crates(|w, jobs, near, _| w.let_go(jobs, near, ctx, who)).map_err(|e| refusal("letting go", e))?;
        self.stand_up(who);
        let me = self.people.get_mut(&who).ok_or(Refusal::Gone)?;
        (me.foot, me.fell_from) = (standing(&Pose { frame: FrameId::Interior(ship), pos: DVec3::ZERO, rot: DQuat::IDENTITY }), None);
        self.sit(who, ship, PILOT)
    }

    fn swap_ship(&mut self, who: AccountId, ctx: Ctx, model: &str) -> Result<(), Refusal> {
        let old = self.own_ship(who).ok_or(Refusal::Gone)?;
        // Only ships whose inside is known can be sat in.
        let spec = self.specs.get(model).filter(|_| cabin(model).is_some_and(|c| c.seat(PILOT).is_some())).ok_or(Refusal::Invalid)?.clone();
        if self.ships[&old].model != model {
            let item = self.ships[&old].item;
            if self.people.iter().any(|(a, p)| *a != who && p.foot.frame == FrameId::Interior(old)) {
                return Err(Refusal::Busy);
            }
            self.jobs.remodel(ctx, item, model).map_err(|e| refusal("another ship", e))?;
            self.stand_up(who);
            let mut ship = self.ships.remove(&old).expect("just seen");
            // Legs differ in length, so one that stands somewhere has to stand there again.
            let lift = if ship.in_store() { 0.0 } else if ship.state.on_ground() { spec.standing_height() - self.specs[&ship.model].standing_height() } else { 0.0 };
            let was = ship.state.clone();
            let pose = Pose { pos: was.pose.pos + was.pose.up() * lift, ..was.pose };
            ship.state = ShipState { vel: was.vel, visible: was.visible, on_wings: was.on_wings, mode_wanted: was.mode_wanted, ..ShipState::new(pose, &spec) };
            ship.model = model.into();
            (ship.doors, ship.air) = (CabinDoors::default(), airlock::filled(model, &[]));
            // A new body, because the client builds a ship once, when it first hears of it.
            let id = self.new_id();
            // Combat finds the new one by itself.
            if let Some(w) = &mut self.wicks {
                w.remove(old);
                w.add(id, item, model);
            }
            self.ships.insert(id, ship);
            self.record_place(id, self.ships[&id].at);
            // Too large for the hangar it would stand in: outside instead.
            let pad = Berth::Pad { station: body::CORRIN, pad: 0 };
            if self.ships[&id].at.is_some_and(|i| self.stations[i].id == body::CORRIN) && !pad.fits(&spec) {
                self.put_ship(id, Berth::NearRing(3_000.0))?;
            }
            return self.at_the_controls(who, id);
        }
        self.at_the_controls(who, old)
    }

    /// The ship they have becomes the one that comes with this beginning, and stands at Corrin. They stay where they are.
    pub(super) fn change_first_ship(&mut self, who: AccountId, start: &str) -> Result<(), Refusal> {
        let model = self.jobs.content().starts.iter().find(|s| s.key == start).map(|s| s.ship.clone()).ok_or(Refusal::Invalid)?;
        let foot = self.people.get(&who).ok_or(Refusal::Gone)?.foot;
        self.swap_ship(who, Ctx::new(TxId(rand::random()), self.now), &model)?;
        self.stand_up(who);
        let me = self.people.get_mut(&who).ok_or(Refusal::Gone)?;
        (me.foot, me.fell_from) = (foot, None);
        let id = self.own_ship(who).ok_or(Refusal::Gone)?;
        let item = self.ships[&id].item;
        if self.store_ship(item, body::CORRIN) { Ok(()) } else { Err(Refusal::Busy) }
    }

    /// Time only ever goes on, so this skips to the next time the sun stands right.
    fn wait_until(&mut self, who: AccountId, hour: Hour) -> Result<(), Refusal> {
        let here = self.in_system(&self.people.get(&who).ok_or(Refusal::Gone)?.pose());
        let moon = self.world.nearest_body(here, self.tick).filter(|b| self.world.body(*b).is_some_and(|b| b.day > 0.0)).ok_or(Refusal::Invalid)?;
        let still = Velocity::default();
        let at = Pose { frame: FrameId::System, pos: here, rot: DQuat::IDENTITY };
        let (spot, _) = self.world.change_frame(&at, &still, FrameId::Body(moon), self.tick).ok_or(Refusal::Invalid)?;
        let up = spot.pos.normalize_or(DVec3::Y);
        // How high the sun stands, as a sine. The star is the system's origin.
        let sun = |tick: u64| {
            let body = self.world.body_pose(moon, Tick(tick));
            (body.rot * up).dot(-body.pos.normalize())
        };
        let day = (self.world.body(moon).ok_or(Refusal::Invalid)?.day / LOOK as f64).ceil() as u64;
        let times: Vec<(u64, f64)> = (0..=day).map(|i| self.tick.0 + (i * LOOK + 1) * SECOND).map(|t| (t, sun(t))).collect();
        let (low, high) = times.iter().fold((f64::MAX, f64::MIN), |(l, h), (_, s)| (l.min(*s), h.max(*s)));
        // A quarter of the way up the sky that this place gets.
        let quarter = low.max(0.0) + (high - low.max(0.0)) * 0.25;
        let found = match hour {
            Hour::Noon => times.iter().max_by(|a, b| a.1.total_cmp(&b.1)),
            Hour::Night => times.iter().min_by(|a, b| a.1.total_cmp(&b.1)),
            Hour::Morning => times.windows(2).find(|w| w[0].1 < quarter && w[1].1 >= quarter).map(|w| &w[1]),
            Hour::Evening => times.windows(2).find(|w| w[0].1 > quarter && w[1].1 <= quarter).map(|w| &w[1]),
        };
        self.tick = Tick(found.ok_or(Refusal::Invalid)?.0);
        self.test.as_mut().ok_or(Refusal::NotAllowed)?.jumped = true;
        Ok(())
    }
}

fn mend(s: &mut ShipState, spec: &ShipSpec) {
    let new = ShipState::new(s.pose, spec);
    (s.hull, s.faults, s.condition, s.fuel, s.reserve) = (new.hull, new.faults, new.condition, new.fuel, new.reserve);
}

/// Where a ship is once this step of a job is over, as [`TestAsk::Go`] takes it. None where a step does not
/// say, or where no ship of this size can stand.
fn after(world: &World, goal: &Goal) -> Option<String> {
    let to = match goal {
        Goal::Leave(s) if s == "corrin" => "flight/near",
        Goal::Leave(s) if s == "vantry" => "flight/vantry",
        Goal::Land(s) if s == "corrin" => "pad/5/0",
        Goal::Land(s) if s == "vantry" => "pad/7/0",
        Goal::Land(s) => s,
        _ => return None,
    };
    find_spot(world, to).filter(|s| s.ship.is_some()).map(|s| s.id)
}

#[cfg(test)]
mod tests {
    use super::*;

    /// "Skip" past the flight to an outpost left the ship at Corrin, so its crates could never be delivered.
    #[test]
    fn skipping_a_flight_ends_at_every_place_that_jobs_fly_to() {
        tl_world::set_outposts(true);
        let world = World::current();
        // A whole moon or the clouds of Ondra are not a berth, and neither are places without a pad.
        for to in ["corrin", "vantry", "ostrell_picket", "harrow_refinery", "first_landing"] {
            let id = after(&world, &Goal::Land(to.into()));
            assert!(id.is_some(), "{to}");
        }
        assert_eq!(after(&world, &Goal::Land("ondra_clouds".into())), None);
        assert_eq!(after(&world, &Goal::Leave("corrin".into())).as_deref(), Some("flight/near"));
    }
}
