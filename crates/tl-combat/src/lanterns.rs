//! Ships whose lights are going out because their Wick warms, and what raiders make of it. They come to
//! one they can see, hold off and damp her instead of shooting. A raider with a Wick of her own, who has
//! had enough, tries to cross away by the same rules as anyone. The rules are in `tl_flight::wick`,
//! `flame` and `damper`, and the design in `docs/WICK_DRIVE.md`.

use crate::{raiders::Npc, space::apart, Combat, Hull};
use glam::DVec3;
use serde::Deserialize;
use std::collections::{BTreeMap, BTreeSet};
use tl_core::{ship::{FlightMode, PilotInput}, EntityId, Pose, Tick, Velocity, TICK_DT, TICK_HZ};
use tl_flight::{damper::{self, DamperSpec}, flame::Pull, wick::{Event, Wick, FIGHT_SECONDS}};
use tl_sim::wick::{plot_crossing, Fitted};
use tl_systems::{Role, Status};
use tl_world::{body, World};

/// Nobody lights a Wick with an enemy nearer than this, metres.
const ALONE: f64 = 5_000.0;
/// Seconds a raider gives a crossing that will not light.
const PATIENCE: f64 = 150.0;
/// Seconds a raider stays where she crossed to, so that whoever reads her ember can find her.
const WAITS: f64 = 600.0;
/// Nearer than this a raider would sooner shoot than damp, metres.
const GUNS: f64 = 3_500.0;
/// Where the cautious go, in no particular order.
const AWAY: [u16; 4] = [body::SILL, body::HALE, body::ORU, body::ONDRA];

/// For ships that warm a Wick in open space.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct Drawn {
    /// How likely it is that raiders see it.
    chance: f64,
    /// Seconds from the first lamp to their coming.
    after: f64,
    /// Seconds before the same ship draws any more.
    again: f64,
    /// Metres away they turn up.
    from: f64,
}

#[derive(Default)]
pub(crate) struct Lanterns {
    /// Players' ships that are warming, and for how many seconds. `None` once raiders have been decided on.
    warming: BTreeMap<EntityId, Option<f64>>,
    /// When each ship may draw raiders again.
    left_alone: BTreeMap<EntityId, Tick>,
    /// Ships that are sure to draw them.
    sure: BTreeSet<EntityId>,
    by_chance: bool,
}

impl Lanterns {
    pub fn is_warming(&self, ship: EntityId) -> bool {
        self.warming.contains_key(&ship)
    }
}

/// What a raider has for getting away, and for keeping others from it.
pub(crate) struct Kit {
    pub drive: Option<Fitted>,
    pub damper: Option<DamperSpec>,
    /// Seconds since she decided to cross.
    lighting: Option<f64>,
    /// It did not work, and she will not try again.
    failed: bool,
    crossed: Option<Tick>,
}

impl Kit {
    pub fn of(model: &str) -> Self {
        let drive = tl_flight::wick::fits().get(model).map(|d| Fitted { drive: *d, wick: Wick::full(d), hold: None, damp: None });
        Self { drive, damper: damper::fits().get(model).copied(), lighting: None, failed: false, crossed: None }
    }
    /// Means to get away with it, is at it, or has just done it, and so is not gone yet.
    pub fn busy(&self, now: Tick) -> bool {
        match self.crossed {
            Some(t) => (now.0.saturating_sub(t.0) as f64) < WAITS * f64::from(TICK_HZ),
            None => self.drive.is_some() && !self.failed,
        }
    }
    pub fn crossed(&self) -> bool {
        self.crossed.is_some()
    }
    pub fn lighting(&self) -> bool {
        self.lighting.is_some()
    }
}

impl Combat {
    /// Tells which players' ships are warming a Wick, and whether raiders may come by chance or only to those
    /// they are expected at. Call before [`Combat::step`].
    pub fn set_warming(&mut self, ships: &[EntityId], by_chance: bool) {
        let l = &mut self.raiders.lanterns;
        l.by_chance = by_chance;
        l.warming.retain(|id, _| ships.contains(id));
        for id in ships {
            l.warming.entry(*id).or_insert(Some(0.0));
        }
    }

    /// Raiders are sure to come the next time this ship warms in open space. For test worlds.
    pub fn expect_raiders(&mut self, ship: EntityId) {
        self.raiders.lanterns.sure.insert(ship);
    }

    /// Every raider who would damp somebody now: her damper and where she is.
    pub fn dampers(&self) -> impl Iterator<Item = (EntityId, DamperSpec, &Pose)> {
        self.ships.iter().filter(|(_, h)| h.raider() && h.status() == Status::Working && h.sys.manned(&h.spec, Role::Pilot)).filter_map(|(id, h)| {
            let npc = h.npc.as_ref().filter(|n| !n.running())?;
            Some((*id, npc.kit.damper?, &npc.state.pose))
        })
    }

    /// Every raider with a Wick that is warming.
    pub fn warming_raiders(&self) -> impl Iterator<Item = (EntityId, &Pose, &Fitted)> {
        let warm = |f: &&Fitted| f.wick.crossing.is_some_and(|c| c.warmed > 0.0);
        self.ships.iter().filter_map(move |(id, h)| Some((*id, h.npc.as_ref()?))).filter_map(move |(id, n)| Some((id, &n.state.pose, n.kit.drive.as_ref().filter(warm)?)))
    }

    /// What dampers do to each raider this tick. To those not named, nothing.
    pub fn damp_raiders(&mut self, pulls: &BTreeMap<EntityId, Pull>) {
        for (id, h) in &mut self.ships {
            if let Some(f) = h.npc.as_mut().and_then(|n| n.kit.drive.as_mut()) {
                f.damp = pulls.get(id).copied();
            }
        }
    }

    /// A raider who has had enough and is about to cross away. For test worlds.
    pub fn runaway(&mut self, world: &World, at: &Pose, next_id: &mut impl FnMut() -> EntityId) -> Option<EntityId> {
        let id = self.raider(world, "magpie", at, Velocity::default(), next_id)?;
        let h = self.ships.get_mut(&id)?;
        h.quiet = FIGHT_SECONDS;
        h.npc.as_mut()?.give_up();
        Some(id)
    }

    /// Once a second: whether somebody has seen a ship's lights going out.
    pub(crate) fn draw_raiders(&mut self, world: &World, next_id: &mut impl FnMut() -> EntityId) {
        let Drawn { chance, after, again, from } = self.raiders.data.drawn.clone();
        let now = self.tick;
        self.raiders.lanterns.left_alone.retain(|_, t| now < *t);
        let ids: Vec<_> = self.raiders.lanterns.warming.keys().copied().collect();
        for id in ids {
            let waited = self.raiders.lanterns.warming.get_mut(&id).expect("just listed");
            let Some(seconds) = waited else { continue };
            *seconds += 1.0;
            if *seconds < after {
                continue;
            }
            *waited = None;
            let Some(p) = self.ships.get(&id).filter(|h| h.npc.is_none()).and_then(|h| h.track.now()).copied() else { continue };
            let busy = self.ships.values().any(|h| h.raider() && h.track.now().is_some_and(|n| apart(world, &p.pose, &n.pose, self.tick) < 3.0 * from));
            let lucky = !self.raiders.lanterns.by_chance || self.raiders.lanterns.left_alone.contains_key(&id) || self.is_spared(id) || !self.dice.chance(chance);
            let sure = self.raiders.lanterns.sure.contains(&id);
            if busy || !self.in_the_open(world, &p.pose) || self.spoken_for(world, &p.pose) || lucky && !sure {
                continue;
            }
            self.raiders.lanterns.sure.remove(&id);
            self.raiders.lanterns.left_alone.insert(id, Tick(now.0 + (again * f64::from(TICK_HZ)) as u64));
            let at = Pose { pos: p.pose.pos + self.dice.way() * from, ..p.pose };
            // They were lying there with their own lights out, so they are pointed the right way.
            let at = Pose { rot: glam::DQuat::from_rotation_arc(DVec3::NEG_Z, (p.pose.pos - at.pos).normalize()), ..at };
            let crowd = self.crowd(world, &p.pose, 5_000.0);
            self.fit_gang(world, &at, p.vel, crowd, next_id);
        }
    }

    /// Whether this raider should hold off and damp whoever she is after.
    pub(crate) fn holds_off(&self, h: &Hull) -> bool {
        let Some(npc) = h.npc.as_ref().filter(|n| n.kit.damper.is_some() && !n.running()) else { return false };
        // Under fire she has other things to think about.
        h.target.is_some_and(|t| self.raiders.lanterns.warming.contains_key(&t)) && h.quiet > 5.0 && !npc.beaten
    }
}

impl Kit {
    /// Where to keep while damping somebody at `gap`: far enough off to be no easy mark, and nose on.
    /// Gives the way to go and how hard, or nothing when guns would do better.
    pub fn stand_off(&self, gap: DVec3) -> Option<DVec3> {
        let reach = self.damper?.range * 0.5;
        (gap.length() > GUNS).then(|| gap.normalize() * ((gap.length() - reach) / 1_500.0).clamp(-1.0, 1.0))
    }
}

impl Npc {
    /// Once a second, while she runs: whether to light her Wick. `quiet` is seconds since she last shot or
    /// was hit, and `nearest` the metres to anybody who might mind.
    pub(crate) fn think_of_crossing(&mut self, quiet: f64, nearest: f64) -> bool {
        let k = &mut self.kit;
        if k.failed || k.crossed.is_some() || k.drive.is_none() || k.lighting.is_some() || quiet < FIGHT_SECONDS || nearest < ALONE {
            return false;
        }
        k.lighting = Some(0.0);
        true
    }

    /// What she does with the controls while she lights it, or `None` if she is not.
    pub(crate) fn cross(&mut self, world: &World, tick: Tick, id: EntityId) -> Option<PilotInput> {
        let skill = self.tending();
        let Kit { drive: Some(f), lighting, failed, .. } = &mut self.kit else { return None };
        let waited = lighting.as_mut()?;
        *waited += TICK_DT;
        if f.wick.crossing.is_none() {
            // The one that happens to suit her, and the next best if something is in the way.
            let plotted = (0..AWAY.len()).any(|n| {
                let to = AWAY[(id.0 as usize + n) % AWAY.len()];
                plot_crossing(world, &mut self.state, &self.flight, f, to, [0.3, -0.4], tick).is_ok()
            });
            if !plotted {
                *failed = true;
            }
        }
        if *failed || *waited > PATIENCE {
            (*failed, *lighting, f.wick.crossing) = (true, None, None);
            return None;
        }
        let stick = f.wick.crossing.and_then(|c| c.flame).map_or(glam::DVec2::ZERO, |l| l.tend(f.drive.temper, f.damp, skill));
        Some(PilotInput { mode: FlightMode::Travel, throttle: 1.0, panels_open: true, rotate: DVec3::new(stick.y, -stick.x, 0.0), ..PilotInput::default() })
    }

    /// Her Wick did something.
    pub(crate) fn after_wick(&mut self, event: &Event, tick: Tick) {
        self.kit.lighting = None;
        match event {
            Event::Snuffed(_) => self.kit.failed = true,
            Event::Crossed(_) | Event::Short(_) => self.kit.crossed = Some(tick),
        }
    }
}
