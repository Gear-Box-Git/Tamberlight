//! Warmth, dose, food, breath and hard turns: what is round each player, what it does to them, and what
//! they are told of it. The rules are in `tl_body::needs`, the numbers in `data/body/needs.ron`.
//!
//! Air, tears and the charge of powered suits are part of `fight`. The rest is `survival`, on in every game.

use super::*;
use tl_body::Surroundings;
use tl_core::fight::{NeedsCard, Work};
use tl_flight::Env;
use tl_ledger::Holder;
use tl_sim::cabin::cabin;
use tl_world::Environment;

/// Ticks between two looks at what is round somebody.
const LOOK: u64 = 15;
/// Seconds to eat.
const EAT: f64 = 5.0;
/// Another meal is refused while the last still does this share of its good.
const STUFFED: f64 = 0.9;
/// Charge a second that a powered suit takes up where the air is good.
const CHARGE: f64 = 12.0;
/// Share of a suit's air that a tear lets out each second.
const TEAR: f64 = 1.0 / 90.0;
/// Air thinner than this, in Pa, neither warms nor cools.
const THIN: f64 = 1_500.0;
/// Air at least this thick, in Pa, holds all the warmth that the star gives.
const THICK: f64 = 70_000.0;
/// Somewhere this far under the ground is out of the light, and milder, metres.
const UNDER: f64 = 4.0;
/// From the middle of Ondra, in its own radii: the middle of the belt, and how far it goes either way.
const BELT: (f64, f64) = (1.6, 0.9);
/// Metres of open sky towards the star that count.
const SHADE: f64 = 60.0;

/// What somebody does to the air of their suit.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Breath {
    /// Against breathing calmly.
    pub uses: f32,
    /// Share of a full suit lost each second.
    pub leaks: f32,
}

impl Fight {
    /// How this person breathes, for the suit that the game keeps.
    pub fn breath(&self, who: AccountId) -> Breath {
        use tl_gear::hold::{AIR_CALM, AIR_HELD};
        let Some(f) = self.fighters.get(&who) else { return Breath { uses: 1.0, leaks: 0.0 } };
        let held = if f.hold.holding { AIR_HELD / AIR_CALM } else { 1.0 };
        Breath { uses: (held * f.body.symptoms(&self.body).breath) as f32, leaks: if f.torn { TEAR as f32 } else { 0.0 } }
    }

    /// Puts someone at the controls through this many g.
    pub fn strain(&mut self, who: AccountId, g: f64) {
        let Some(f) = self.fighters.get_mut(&who).filter(|_| self.survival) else { return };
        let turn = f.kit.worn.totals(&self.cat.armour, 0.0).turn;
        if f.body.is_up() && f.needs.strain(&self.needs, g, self.needs.turning + turn, TICK_DT) {
            f.body.knock_out(self.needs.out_s);
        }
    }

    /// A tick of everything slow. Returns harm a second to the chest.
    pub(super) fn survive(&mut self, h: &Here, who: AccountId) -> f64 {
        let tick = h.tick();
        let Some(f) = self.fighters.get_mut(&who).filter(|f| !f.is_npc()) else { return 0.0 };
        let moving = (f.foot.vel - f.foot.floor_vel).length() > 0.4 && !f.seated;
        let had = f.kit.worn.can_walk();
        if f.outside == Outside::Safe {
            let most = self.cat.armour.powered.cell;
            if f.kit.worn.powered() {
                f.kit.worn.cell = (f.kit.worn.cell + CHARGE * TICK_DT).min(most);
            }
        } else {
            f.kit.worn.drain(&self.cat.armour, moving, TICK_DT);
        }
        f.untold |= had != f.kit.worn.can_walk();
        if !self.survival {
            return 0.0;
        }
        if (tick.0 + f.id.0).is_multiple_of(LOOK) {
            f.round = round(h.around, &f.foot, &self.needs);
        }
        if let Some(grade) = f.resting {
            f.needs.rest(&self.needs, grade, TICK_DT);
        }
        let t = f.kit.worn.totals(&self.cat.armour, 0.0);
        f.needs.step(&self.needs, f.round, (t.coldest, t.hottest), TICK_DT)
    }

    /// Breath while running and at rest.
    pub(super) fn pant(f: &mut Fighter, spec: &tl_body::NeedsSpec, survival: bool) {
        let running = f.input.run && f.foot.grounded && f.input.move_dir != DVec3::ZERO;
        if survival {
            f.needs.breathe(spec, running, f.load, TICK_DT);
        } else {
            f.needs.stamina = (f.needs.stamina + if running { -TICK_DT / 40.0 } else { TICK_DT / 15.0 }).clamp(0.0, 1.0);
        }
    }

    pub(super) fn needs_card(f: &Fighter, cat: &Catalogue, survival: bool) -> NeedsCard {
        let t = f.kit.worn.totals(&cat.armour, 0.0);
        let share = |x: f64| (x * 50.0).round() as i8 * 2;
        NeedsCard {
            on: survival,
            felt: f.round.felt.map(|t| t.round() as i16),
            coldest: t.coldest.round() as i16,
            hottest: t.hottest.round() as i16,
            core: share(f.needs.core),
            dose: share(f.needs.dose),
            dosing: f.round.dose > 0.0,
            food: share((f.needs.food * 10.0).ceil() / 10.0),
            water: share((f.needs.water * 10.0).ceil() / 10.0),
            fed: (f.needs.fed / 60.0).ceil() as u8,
            breath: share((f.needs.stamina * 10.0).ceil() / 10.0),
            grey: share((f.needs.grey * 10.0).round() / 10.0),
            cell: f.kit.worn.powered().then(|| share((f.kit.worn.cell / cat.armour.powered.cell).clamp(0.0, 1.0))),
        }
    }

    pub(super) fn eat(&mut self, h: &mut Here, who: AccountId, target: EntityId, point: &str) -> Result<(), Refusal> {
        if !self.survival {
            return Err(Refusal::Invalid);
        }
        let price = if (h.hull)(target).is_some() {
            let me = &self.fighters[&who].foot;
            let ship = h.around.ships.iter().find(|s| s.id == target).ok_or(Refusal::Gone)?;
            let (at, reach) = kitchen(ship.model, point, &self.needs.kitchens).ok_or(Refusal::Invalid)?;
            let to = at - me.pos;
            if me.frame != FrameId::Interior(target) || to.x.hypot(to.z) > reach || to.y.abs() > 2.5 {
                return Err(Refusal::TooFar);
            }
            0
        } else {
            if !self.needs.kitchens.iter().any(|k| k == point) {
                return Err(Refusal::Invalid);
            }
            self.at_point(h, who, target, point)?;
            self.needs.meal_price
        };
        if self.fighters[&who].needs.fed > STUFFED * self.needs.meal_s {
            return Err(Refusal::NotAllowed);
        }
        if h.books.credits(who) < price {
            return Err(Refusal::NotEnoughMoney);
        }
        self.start(who, who, Work::Eating, EAT);
        self.fighters.get_mut(&who).expect("at the point").bill = price;
        Ok(())
    }

    /// The plate is empty. It is paid for now, so whoever walked off owes nothing.
    pub(super) fn eaten(&mut self, h: &mut Here, who: AccountId) {
        let f = &self.fighters[&who];
        let entries = if f.bill > 0 { Entry::credits(Holder::wallet(who), Holder::wallet(npc_account("kitchens")), f.bill).into() } else { Vec::new() };
        let kit = f.kit.clone();
        if !entries.is_empty() && self.change(h, who, TxId(rand::random()), kit, entries, Vec::new()).is_err() {
            return;
        }
        let f = self.fighters.get_mut(&who).expect("still here");
        f.needs.eat(&self.needs);
        f.unsaved = true;
    }

    /// For tests and the test world.
    pub fn needs_mut(&mut self, who: AccountId) -> Option<&mut tl_body::Needs> {
        self.fighters.get_mut(&who).map(|f| &mut f.needs)
    }
}

/// Where a ship has something hot to eat, and from how far. Without a stove of its own, it is in the
/// middle of the room people live in. client/fight/fight.gd offers the same, by `FightWords.STOVES` and `FightWords.TABLES`.
fn kitchen(model: &str, point: &str, stoves: &[String]) -> Option<(DVec3, f64)> {
    let c = cabin(model)?;
    let mut all = c.terms.iter().filter(|t| stoves.contains(&t.name)).peekable();
    if all.peek().is_some() {
        return all.find(|t| t.name == point).map(|t| (t.pos, t.reach + 0.7));
    }
    let room = ["galley", "mess", "dining", "cabin", "bunk", "crew_room", "ready_room"].into_iter().find_map(|n| c.rooms.iter().find(|r| r.name == n))?;
    (room.name == point).then(|| ((room.min + room.max) / 2.0, 2.0))
}

/// What is round somebody.
fn round(around: &Around, foot: &FootState, spec: &tl_body::NeedsSpec) -> Surroundings {
    let hour = 3600.0;
    let centre = foot.centre();
    let whole = match foot.frame {
        FrameId::Interior(id) | FrameId::Beside(id) => around.ships.iter().find(|s| s.id == id).and_then(|s| around.pose_in(&s.pose, FrameId::System)),
        _ => around.pose_in(&foot.pose(), FrameId::System),
    };
    let ondra = around.world.body_pose(body::ONDRA, around.tick).pos;
    let radii = whole.map_or(f64::INFINITY, |p| p.pos.distance(ondra) / around.world.body(body::ONDRA).map_or(1.0, |b| b.radius));
    let belt = (1.0 - ((radii - BELT.0) / BELT.1).powi(2)).max(0.0) / (spec.dose_belt * hour);
    let space = 1.0 / (spec.dose_space * hour) + belt;
    if let FrameId::Interior(id) = foot.frame {
        // A ship that stands on a moon has that moon's air over it.
        let out = around.ships.iter().find(|s| s.id == id).map_or(0.0, |s| around.world.calm(&s.pose, around.tick).pressure);
        let dose = if out > THIN { 0.0 } else { space * spec.hull };
        return Surroundings { felt: (around.cabin_air(id, centre) >= 0.2).then_some(spec.room), dose };
    }
    let FrameId::Body(_) = foot.frame else { return Surroundings { felt: None, dose: space } };
    let indoors = |b: &tl_sim::Built| b.pose.frame == foot.frame && {
        let at = b.pose.rot.inverse() * (centre - b.pose.pos);
        b.place.keeps_air(at)
    };
    if scene().iter().chain(around.doors.1.iter().map(|b| &*b.built)).any(indoors) || around.in_collar(foot.frame, centre) {
        return Surroundings { felt: Some(spec.room), dose: 0.0 };
    }
    // Sites are measured from themselves. The light and the ground belong to the moon they stand on.
    let Env { pressure, temperature, .. } = around.world.calm(&foot.pose(), around.tick);
    let moon = whole.and_then(|p| around.world.nearest_body(p.pos, around.tick));
    let here = moon.and_then(|m| Some((m, around.pose_in(&foot.pose(), FrameId::Body(m))?.pos)));
    let under = here.is_some_and(|(m, at)| {
        let b = around.world.body(m);
        b.is_some_and(|b| b.ground.is_some() && at.length() < b.radius + around.world.height(m, at.normalize_or(DVec3::Y)) - UNDER)
    });
    let bare = if pressure < 20_000.0 && !under { (-pressure / 10_000.0).exp() / (spec.dose_bare * hour) } else { 0.0 };
    let dose = if moon.is_none() || pressure <= 0.0 { space } else { bare };
    if pressure < THIN {
        return Surroundings { felt: None, dose };
    }
    let air = temperature - 273.15;
    if under {
        // Rock holds the heat of the day and the cold of the night about even.
        return Surroundings { felt: Some((air + spec.room) / 2.0), dose };
    }
    let sunny = here.is_some_and(|(m, at)| {
        let sun = around.world.sun_direction(m, around.tick);
        let up = at.normalize_or(DVec3::Y);
        let to = around.pose_in(&Pose { frame: FrameId::Body(m), pos: at + sun * SHADE, rot: DQuat::IDENTITY }, foot.frame);
        up.dot(sun) > 0.05 && to.is_some_and(|p| around.clear(foot.frame, centre, p.pos))
    });
    Surroundings { felt: Some(air + if sunny { spec.sunlight * (pressure / THICK).min(1.0) } else { 0.0 }), dose }
}

/// Uses nobody's suit but that of the computer's people: players breathe from the one the game keeps.
/// Returns harm a second from having no air.
pub(super) fn choke(f: &mut Fighter, data: &FightData, effort: f64) -> f64 {
    /// Harm to the chest each second in no air or bad air, in thin air, and for a player whose suit has run
    /// out: somebody comes to fetch them, and finds them hurt but alive.
    const NONE: f64 = 8.0;
    const THIN: f64 = 1.0;
    const SPENT: f64 = 3.0;
    /// Seconds in which a suit fills in good air.
    const FILL: f64 = 20.0;
    let suited = f.kit.worn.get(PieceSlot::Pressure).is_some() && f.kit.worn.get(PieceSlot::Helmet).is_some();
    if f.outside == Outside::Safe {
        if f.is_npc() {
            f.air = (f.air + TICK_DT / FILL).min(1.0);
        }
        return 0.0;
    }
    if suited {
        if f.is_npc() {
            let leak = if f.torn { TEAR } else { 0.0 };
            f.air = (f.air - TICK_DT * (tl_gear::hold::AIR_CALM * effort / data.air + leak)).max(0.0);
        }
        if f.air > 0.0 {
            return 0.0;
        }
    }
    match f.outside {
        Outside::Thin => THIN,
        _ if suited && !f.is_npc() => SPENT,
        _ => NONE,
    }
}
