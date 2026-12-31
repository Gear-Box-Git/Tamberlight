use crate::drive::flat;
use crate::{mind, Act, Catalogue, Habitat, Kind, Presence, Rng, Spec};
use glam::{DMat3, DQuat, DVec3};
use serde::{Deserialize, Serialize};
use tl_core::{EntityId, FrameId, Pose};

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub struct AnimalId(pub u32);

#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub struct GroupId(pub u32);

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Animal {
    pub id: AnimalId,
    pub group: GroupId,
    pub kind: Kind,
    /// Feet on the ground, or the middle of the body for eels and drifters.
    pub pos: DVec3,
    /// Level direction the nose points, length 1.
    pub heading: DVec3,
    /// Along the heading, m/s. Never negative: nothing here walks backwards.
    pub speed: f64,
    /// To the right, m/s. Only crabs use it.
    pub slip: f64,
    pub climb: f64,
    /// rad/s, + left.
    pub turn: f64,
    pub act: Act,
    /// Seconds spent in this act.
    pub act_for: f64,
    /// What to do once the present act lets go.
    pub next: Option<Act>,
    pub health: f64,
    /// Where it is heading when nothing presses.
    pub goal: DVec3,
    /// Seconds until it thinks about a new goal; meaning is up to each mind.
    pub timer: f64,
    pub walked: f64,
    pub blocked: bool,
    pub(crate) hit_done: bool,
    pub rng: Rng,
}

/// What a group is up to.
#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize, Deserialize)]
pub enum Mode {
    #[default]
    Calm,
    /// Running from this point.
    Flee(DVec3),
    Stalk(AnimalId),
    Hunt(AnimalId),
    Eat(DVec3),
    /// Facing down a person or ship.
    Warn(EntityId),
    Attack(EntityId),
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Group {
    pub id: GroupId,
    pub kind: Kind,
    pub home: DVec3,
    pub range: f64,
    /// Size it grows back to.
    pub full: u32,
    pub regrow_hours: f64,
    pub regrow: f64,
    pub mode: Mode,
    pub mode_for: f64,
    /// Where the group is drifting.
    pub goal: DVec3,
    pub hunger: f64,
    /// Geysers and the like, visited in turn.
    pub stops: Vec<DVec3>,
    pub stop: usize,
    pub rng: Rng,
}

impl Group {
    pub fn set(&mut self, mode: Mode) {
        if std::mem::discriminant(&self.mode) != std::mem::discriminant(&mode) {
            self.mode_for = 0.0;
        }
        self.mode = mode;
    }
}

/// The part of an animal that nearby clients are sent.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Visible {
    pub kind: Kind,
    pub act: Act,
    /// Seconds into the act, so late arrivals join a clip in the right place.
    pub act_for: f32,
    pub speed: f32,
    pub slip: f32,
    pub climb: f32,
    pub turn: f32,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Event {
    /// The server applies the harm.
    Struck { by: AnimalId, target: EntityId, damage: f64 },
    /// A giant's foot came down. Anyone inside `radius` is hurt; everyone near feels it.
    Footfall { by: AnimalId, at: DVec3, radius: f64, damage: f64 },
    /// A drifter dumped its gas: thick fog that burns if lit.
    Gas { by: AnimalId, at: DVec3 },
    IceFell { by: AnimalId, at: DVec3 },
    Voice { by: AnimalId, act: Act },
    Died { id: AnimalId, kind: Kind, at: DVec3 },
}

/// Every living animal on one body.
#[derive(Clone, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct Wildlife {
    pub animals: Vec<Animal>,
    pub groups: Vec<Group>,
    next_id: u32,
}

/// Bodies lie for five minutes, long enough to scan.
const BODY_SECONDS: f64 = 300.0;

impl Animal {
    pub(crate) fn set(&mut self, act: Act) {
        if self.act != act {
            self.act = act;
            self.act_for = 0.0;
            self.hit_done = false;
        }
    }

    /// Ask for an act. It starts now if the body allows, or after getting up, lifting the head
    /// and so on. True once the animal is really doing it.
    pub fn request(&mut self, act: Act) -> bool {
        if self.act == act {
            return true;
        }
        if self.act == Act::Dead || self.act.then().is_some() {
            return false; // let it finish
        }
        if let Some(out) = self.act.way_out() {
            self.set(out);
            return false;
        }
        if !act.is_moving() && act != Act::Stand && (self.speed > 0.3 || self.slip.abs() > 0.3) && !matches!(self.kind, Kind::IceEel | Kind::GasDrifter) {
            return false; // brake first
        }
        if !act.is_moving() {
            self.set(act.way_in());
        }
        self.act == act
    }

    pub fn alive(&self) -> bool {
        self.act != Act::Dead
    }

    /// Free to walk off this instant.
    pub fn ready(&self) -> bool {
        self.act == Act::Stand || self.act.is_moving()
    }

    /// Start moving, getting up first if need be.
    pub fn rouse(&mut self) -> bool {
        self.ready() || self.request(Act::Stand)
    }

    pub fn velocity(&self, up: DVec3) -> DVec3 {
        self.heading * self.speed + self.heading.cross(up) * self.slip + up * self.climb
    }

    pub fn visible(&self) -> Visible {
        Visible {
            kind: self.kind,
            act: self.act,
            act_for: self.act_for as f32,
            speed: self.speed as f32,
            slip: self.slip as f32,
            climb: self.climb as f32,
            turn: self.turn as f32,
        }
    }

    /// Nose along -Z, standing square to the slope for low animals and upright for tall ones.
    pub fn pose(&self, body: u16, hab: &dyn Habitat) -> Pose {
        let up = hab.up(self.pos);
        let lean = match self.kind {
            Kind::CaveCrab => 1.0,
            Kind::PackHunter => 0.7,
            Kind::DuneGrazer => 0.4,
            _ => 0.0,
        };
        let y = hab.ground(self.pos).filter(|_| lean > 0.0).map_or(up, |g| up.lerp(g.normal, lean).normalize());
        let f = flat(self.heading, y).try_normalize().unwrap_or_else(|| y.any_orthonormal_vector());
        let rot = DQuat::from_mat3(&DMat3::from_cols(f.cross(y), y, -f)).normalize();
        Pose { frame: FrameId::Body(body), pos: self.pos, rot }
    }
}

/// Copy of everyone at the start of a step, so order never matters.
pub(crate) struct View<'a> {
    pub all: &'a [Animal],
    pub around: &'a [Presence],
    pub hab: &'a dyn Habitat,
    pub dt: f64,
}

impl Wildlife {
    /// Fills the world from the plan. `place` turns a site into a home and its stops (geysers).
    /// Places nothing while the plan is switched off.
    pub fn populate(cat: &Catalogue, body: &str, hab: &dyn Habitat, seed: u64, mut place: impl FnMut(&crate::Site) -> Option<(DVec3, Vec<DVec3>)>) -> Self {
        let mut w = Self::default();
        if !cat.plan.enabled {
            return w;
        }
        for (i, s) in cat.plan.sites.iter().enumerate().filter(|(_, s)| s.body == body) {
            if let Some((home, stops)) = place(s) {
                let mut rng = Rng(seed ^ ((i as u64 + 1) << 32));
                let n = rng.range(s.count.0 as f64, s.count.1 as f64 + 0.999) as u32;
                let g = w.add_group(cat, hab, s.kind, home, s.range, n, rng.next_u64(), stops);
                w.groups[g.0 as usize].regrow_hours = s.regrow_hours;
            }
        }
        w
    }

    #[allow(clippy::too_many_arguments)]
    pub fn add_group(&mut self, cat: &Catalogue, hab: &dyn Habitat, kind: Kind, home: DVec3, range: f64, count: u32, seed: u64, stops: Vec<DVec3>) -> GroupId {
        let id = GroupId(self.groups.len() as u32);
        let mut rng = Rng(seed);
        self.groups.push(Group {
            id,
            kind,
            home,
            range,
            full: count,
            regrow_hours: 1.0,
            regrow: 0.0,
            mode: Mode::Calm,
            mode_for: 0.0,
            goal: home,
            hunger: rng.unit() * 0.5,
            stops,
            stop: 0,
            rng,
        });
        for _ in 0..count {
            self.birth(cat, hab, id);
        }
        id
    }

    fn birth(&mut self, cat: &Catalogue, hab: &dyn Habitat, group: GroupId) {
        let g = &mut self.groups[group.0 as usize];
        let spec = cat.get(g.kind);
        let up = hab.up(g.home);
        let side = up.any_orthonormal_vector();
        let mut pos = g.home;
        if g.full > 1 {
            // a few tries for a free spot near home
            for _ in 0..12 {
                let a = g.rng.unit() * std::f64::consts::TAU;
                let r = spec.radius * 2.0 + g.rng.unit().sqrt() * spec.radius * 3.5 * (g.full as f64).sqrt();
                let mut p = g.home + DQuat::from_axis_angle(up, a) * side * r;
                if let Some(s) = on_solid(g.kind).then(|| hab.ground(p)).flatten() {
                    p = s.point;
                }
                if hab.allowed(g.kind, p) {
                    pos = p;
                    if self.animals.iter().all(|a| a.pos.distance(p) > spec.radius * 1.8) {
                        break;
                    }
                }
            }
        } else if let Some(s) = on_solid(g.kind).then(|| hab.ground(pos)).flatten() {
            pos = s.point;
        }
        let heading = DQuat::from_axis_angle(up, g.rng.unit() * std::f64::consts::TAU) * side;
        let rng = Rng(g.rng.next_u64());
        self.animals.push(Animal {
            id: AnimalId(self.next_id),
            group,
            kind: g.kind,
            pos,
            heading,
            speed: 0.0,
            slip: 0.0,
            climb: 0.0,
            turn: 0.0,
            act: Act::Stand,
            act_for: 0.0,
            next: None,
            health: spec.health.unwrap_or(f64::INFINITY),
            goal: pos,
            timer: 0.0,
            walked: 0.0,
            blocked: false,
            hit_done: false,
            rng,
        });
        self.next_id += 1;
    }

    pub fn get(&self, id: AnimalId) -> Option<&Animal> {
        self.animals.iter().find(|a| a.id == id)
    }

    /// Harm from a person or ship. `from` is where it came from.
    pub fn hurt(&mut self, cat: &Catalogue, id: AnimalId, damage: f64, from: DVec3, by: Option<EntityId>, events: &mut Vec<Event>) {
        let Some(i) = self.animals.iter().position(|a| a.id == id && a.alive()) else { return };
        if damage.is_nan() || damage <= 0.0 {
            return;
        }
        let spec = cat.get(self.animals[i].kind);
        harm(&mut self.animals[i], spec, damage, events);
        let (kind, gid) = (self.animals[i].kind, self.animals[i].group);
        let g = &mut self.groups[gid.0 as usize];
        match (kind, by) {
            (Kind::PackHunter | Kind::IceEel, Some(by)) if self.animals[i].alive() && !matches!(g.mode, Mode::Flee(_)) => g.set(Mode::Attack(by)),
            (Kind::SillGiant | Kind::CaveCrab, _) => {}
            _ => g.set(Mode::Flee(from)),
        }
    }

    pub fn step(&mut self, cat: &Catalogue, hab: &dyn Habitat, around: &[Presence], dt: f64, events: &mut Vec<Event>) {
        let before = self.animals.clone();
        let view = View { all: &before, around, hab, dt };
        let wake = cat.plan.wake_range;
        let mut bites = Vec::new();
        for g in &mut self.groups {
            let members: Vec<usize> = (0..before.len()).filter(|&i| before[i].group == g.id && before[i].alive()).collect();
            // hunger and births go on whether or not anyone watches
            g.hunger = (g.hunger + dt / 2400.0).min(1.0);
            g.regrow = if (members.len() as u32) < g.full { g.regrow + dt / 3600.0 } else { 0.0 };
            let near = |p: DVec3| around.iter().any(|x| x.pos.distance(p) < wake);
            let awake = near(g.home) || members.iter().any(|&i| near(before[i].pos));
            if !awake || members.is_empty() {
                continue;
            }
            g.mode_for += dt;
            let spec = cat.get(g.kind);
            mind::group(g, spec, &view, &members);
            for (rank, &i) in members.iter().enumerate() {
                let a = &mut self.animals[i];
                a.blocked = false;
                mind::one(a, rank, members.len(), g, spec, &view, &mut bites, events);
            }
        }
        for a in &mut self.animals {
            let spec = cat.get(a.kind);
            a.act_for += dt;
            if let (Some(len), Some(then)) = (spec.act_seconds(a.act), a.act.then()) {
                if a.act_for >= len {
                    a.set(then);
                }
            }
        }
        // bites between animals land after everyone has moved
        for (prey, damage) in bites {
            if let Some(i) = self.animals.iter().position(|a| a.id == prey && a.alive()) {
                let spec = cat.get(self.animals[i].kind);
                harm(&mut self.animals[i], spec, damage, events);
            }
        }
        self.animals.retain(|a| a.alive() || a.act_for < BODY_SECONDS);
        // a lost animal is replaced at home, but only out of everyone's sight
        for i in 0..self.groups.len() {
            let g = &self.groups[i];
            if g.regrow >= g.regrow_hours && !around.iter().any(|x| x.pos.distance(g.home) < wake) {
                let (id, hours) = (g.id, g.regrow_hours);
                self.groups[i].regrow -= hours;
                self.birth(cat, hab, id);
            }
        }
    }
}

pub(crate) fn on_solid(kind: Kind) -> bool {
    !matches!(kind, Kind::IceEel | Kind::GasDrifter)
}

fn harm(a: &mut Animal, spec: &Spec, damage: f64, events: &mut Vec<Event>) {
    if spec.health.is_none() {
        // the giant only shakes itself
        if a.ready() && a.speed < 0.3 {
            a.set(Act::Shake);
            events.push(Event::IceFell { by: a.id, at: a.pos });
        }
        return;
    }
    a.health -= damage;
    if a.health <= 0.0 {
        a.health = 0.0;
        a.speed = 0.0;
        a.slip = 0.0;
        a.climb = 0.0;
        a.turn = 0.0;
        a.set(Act::Dead);
        events.push(Event::Died { id: a.id, kind: a.kind, at: a.pos });
    } else if a.act == Act::Stand && damage > spec.health.unwrap_or(1.0) * 0.08 {
        a.set(Act::Hurt);
    }
}
