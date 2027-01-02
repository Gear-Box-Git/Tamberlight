//! The hand tool at work on crates, people, suits and hulls: finds what the nozzle points at, lets
//! `tl_gear::tool` decide, and carries that out. Rocks, animals and the points of jobs are in
//! `mining.rs`, `wild.rs` and `marks.rs`. Those need no charge, so an empty cell never strands a job.

use super::*;
use crate::work::Floating;
use std::sync::OnceLock;
use tl_core::tool::{Reading, ToolAt, ToolNews, ToolNo, Whose};
use tl_gear::tool::{step, HeadKind, JobKind, Target, TargetKind, ToolEvent, ToolInput, ToolRefusal, ToolSpec, ToolState, Work as Does};
use tl_sim::{first_hit, place::crate_block, through};
use tl_systems::PartKind;

/// From the eyes to the nozzle, metres. Ranges in the data count from there.
const NOZZLE: f64 = 0.5;
/// How far past a person's middle the nozzle may point and still mean them, and one who lies down.
const ACROSS: f64 = 0.45;
const ACROSS_LYING: f64 = 0.9;
/// The same for a part of a ship.
const ACROSS_PART: f64 = 0.8;
/// Half the width of a person whom a crate in a beam may not touch.
const GIRTH: f64 = 0.35;
/// A crate this much further off than the beam reaches is lost to it, and one out of sight this long.
const STRETCH: f64 = 1.0;
const HIDDEN: f64 = 0.4;
/// The beam pulls a crate to where it is wanted this fast for each metre that is missing.
const KEEN: f64 = 4.0;
/// However strong the beam, a light crate gathers speed no faster than this, m/s2, and a heavy one no slower.
const SPRINGY: (f64, f64) = (0.5, 12.0);
/// A beam goes along with a ship that moves slower than this, and one faster leaves what is outside her behind.
const PARKED: f64 = 0.5;
/// Ticks between two looks at what is in front while the trigger is up, and between two fillings.
const LOOK: u64 = 4;
const FILL: u64 = SECOND / 2;

fn spec() -> &'static ToolSpec {
    static SPEC: OnceLock<ToolSpec> = OnceLock::new();
    SPEC.get_or_init(ToolSpec::builtin)
}

fn kind(h: ToolHead) -> HeadKind {
    match h {
        ToolHead::Beam => HeadKind::Beam,
        ToolHead::Patch => HeadKind::Patch,
        ToolHead::Scan => HeadKind::Scan,
        ToolHead::Cutter => HeadKind::Cutter,
        ToolHead::Drill => HeadKind::Drill,
        ToolHead::Med => HeadKind::Med,
    }
}

/// One person's tool.
pub(super) struct Held {
    state: ToolState,
    /// From the eyes to the middle of the crate in the beam, as it was taken, metres.
    reach: f64,
    /// Seconds that crate has been out of sight.
    hidden: f64,
    /// Everybody near has been told that their beam holds something.
    beaming: bool,
    /// Whose wound is being closed, and for how long.
    closing: Option<(EntityId, f64)>,
    /// What they were last told.
    cell: Option<(u8, u32)>,
    aim: Option<(Option<ToolAt>, Option<ToolNo>)>,
    done: Option<u8>,
    refused: Option<ToolNo>,
}

impl Held {
    fn new(state: ToolState) -> Self {
        Self { state, reach: 0.0, hidden: 0.0, beaming: false, closing: None, cell: None, aim: None, done: None, refused: None }
    }
    pub(super) fn saved(&self) -> Option<serde_json::Value> {
        serde_json::to_value(&self.state).ok()
    }
}

/// What the nozzle points at.
struct Found {
    at: ToolAt,
    target: Target,
    /// Why not, where `tl_gear` cannot know.
    no: Option<ToolNo>,
}

/// What one person's tool could do this tick, worked out before anything changes.
struct Turn {
    who: AccountId,
    head: HeadKind,
    on: bool,
    /// `None` when nobody looked.
    found: Option<Option<Found>>,
    gravity: f64,
    /// Where the crate in the beam gets to. `None` when it is lost.
    moved: Option<(Floating, f64)>,
}

fn eyes(p: &Person) -> Pose {
    let pose = p.foot.pose();
    Pose { pos: pose.pos + pose.up() * EYES, rot: p.foot.view_rot(), ..pose }
}

/// A pose measured in another frame, whichever of the two are in or beside a ship.
fn seen_from(around: &Around, pose: &Pose, frame: FrameId) -> Option<Pose> {
    if pose.frame == frame {
        return Some(*pose);
    }
    let ship = |id| around.ships.iter().find(|s| s.id == id).map(|s| s.pose);
    let out = match pose.frame {
        FrameId::Interior(id) | FrameId::Beside(id) => pose.out_of(&ship(id)?),
        _ => *pose,
    };
    let to = |frame| around.world.change_frame(&out, &Velocity::default(), frame, around.tick).map(|(p, _)| p);
    match frame {
        FrameId::Interior(id) | FrameId::Beside(id) => {
            let ship = ship(id)?;
            Some(to(ship.frame)?.into_frame(&ship, frame))
        }
        _ => to(frame),
    }
}

/// How far along a line the first solid thing is, 0 to 1, or 1.
fn wall(around: &Around, from: &Pose, along: DVec3) -> f64 {
    let hit = match from.frame {
        // Beside a ship there is everything that is round her.
        FrameId::Beside(id) => around.ships.iter().find(|s| s.id == id).and_then(|s| {
            let out = from.out_of(&s.pose);
            around.struck(out.frame, out.pos, s.pose.rot * along)
        }),
        frame => around.struck(frame, from.pos, along),
    };
    hit.map_or(1.0, |s| s.part)
}

/// Someone's spine, from the knees to the neck.
fn spine(foot: &Pose) -> (DVec3, DVec3) {
    (foot.pos + foot.up() * 0.35, foot.pos + foot.up() * 1.45)
}
fn from_spine((a, b): (DVec3, DVec3), at: DVec3) -> DVec3 {
    let along = b - a;
    at - (a + along * ((at - a).dot(along) / along.length_squared().max(1e-9)).clamp(0.0, 1.0))
}

fn why(r: ToolRefusal) -> Option<ToolNo> {
    Some(match r {
        // The screen shows that by itself, and a job point looks the same from here.
        ToolRefusal::NothingThere | ToolRefusal::WrongHead => return None,
        ToolRefusal::TooFar => ToolNo::TooFar,
        ToolRefusal::TooHeavy => ToolNo::TooHeavy,
        ToolRefusal::NoCharge => ToolNo::NoCharge,
        ToolRefusal::NoFiller => ToolNo::NoFiller,
        ToolRefusal::NotOpen => ToolNo::NotOpen,
    })
}

impl<S: Storage> Game<S> {
    /// What was left in their tool when they were last here.
    pub(super) fn saved_tool(&mut self, who: AccountId) -> Held {
        let rows = self.jobs.ledger_mut().records(KIND_PERSON).unwrap_or_default();
        let row = rows.into_iter().find(|(k, _)| *k == person_key(who));
        let saved = row.and_then(|(_, row)| serde_json::from_slice::<SavedPerson>(&row).ok()).and_then(|s| serde_json::from_value::<ToolState>(s.tool?).ok());
        Held::new(saved.map_or_else(|| ToolState::full(spec()), |s| s.sound(spec())))
    }

    /// For tests.
    pub fn hand_tool(&mut self, who: AccountId) -> Option<&mut ToolState> {
        self.people.get_mut(&who).map(|p| &mut p.kit.state)
    }

    /// Every tick, once everyone has moved.
    pub(super) fn step_hand_tools(&mut self) {
        self.work.tidy_beams();
        let tick = self.tick.0;
        let fills: Vec<_> = self.people.iter().filter(|(_, p)| (p.id.0 + tick).is_multiple_of(FILL) && (p.kit.state.charge < spec().cell || p.kit.state.filler < spec().filler)).map(|(w, _)| *w).collect();
        for who in fills.into_iter().filter(|w| self.has_sockets(*w)).collect::<Vec<_>>() {
            if let Some(p) = self.people.get_mut(&who) {
                p.kit.state.recharge(spec(), FILL as f64 * TICK_DT);
            }
        }
        // The head in hand is the one their own input names, so putting it away is the same as letting go.
        for turn in self.turns() {
            self.take_turn(turn);
        }
        let away: Vec<_> = self.people.iter().filter(|(_, p)| p.tool.is_none() && p.kit.cell.is_some()).map(|(w, _)| *w).collect();
        for who in away {
            self.drop_beamed(who);
        }
        // Something else may have put a crate down, such as its holder falling.
        let ended: Vec<_> = self.people.iter().filter(|(w, p)| p.kit.beaming && self.work.beamed_by(**w).is_none()).map(|(w, _)| *w).collect();
        for who in ended {
            self.beam_ends(who);
        }
        for who in self.people.iter().filter(|(_, p)| p.tool.is_none() && p.kit.cell.is_some()).map(|(w, _)| *w).collect::<Vec<_>>() {
            if let Some(p) = self.people.get_mut(&who) {
                let mut state = p.kit.state.clone();
                (state.job, state.spent) = (None, false);
                p.kit = Held::new(state);
            }
        }
    }

    /// Whether the tool fills itself here: in a ship whose reactor works, and in any building.
    fn has_sockets(&self, who: AccountId) -> bool {
        let Some(p) = self.people.get(&who) else { return false };
        if let FrameId::Interior(ship) = p.foot.frame {
            return self.combat.as_ref().and_then(|c| c.systems(ship)).is_none_or(|(s, spec)| s.supply(spec) > 0.0);
        }
        let here = p.foot.centre();
        let bases = self.doors.1.iter().map(|b| &*b.built);
        scene().iter().chain(bases).filter(|b| b.pose.frame == p.foot.frame).any(|b| {
            let at = b.pose.rot.inverse() * (here - b.pose.pos);
            b.place.volumes("interior").any(|v| v.holds(at))
        })
    }

    fn turns(&self) -> Vec<Turn> {
        let out: Vec<_> = self.people.iter().filter_map(|(who, p)| Some((*who, p, p.tool?))).collect();
        if out.is_empty() {
            return Vec::new();
        }
        let mut around = self.around();
        out.into_iter()
            .map(|(who, p, (head, on))| {
                let head = kind(head);
                let held = self.work.beamed_by(who).filter(|_| head == HeadKind::Beam && on);
                let mut turn = Turn { who, head, on, found: None, gravity: 0.0, moved: None };
                if let Some(id) = held {
                    // It is not in its own way.
                    let own = self.work.floating(id).map(|f| crate_block(&f.pose, self.edge(id)).at);
                    let own = own.and_then(|at| around.crates.iter().position(|(_, b)| b.at == at)).map(|i| around.crates.swap_remove(i));
                    turn.moved = self.drift(&around, p, id);
                    around.crates.extend(own);
                    turn.gravity = self.gravity(&around, self.work.floating(id).map_or(p.pose(), |f| f.pose));
                    let target = Target { id: id.0, kind: TargetKind::Loose { mass_kg: self.mass(id) }, distance: 0.0 };
                    turn.found = Some(Some(Found { at: ToolAt::Crate(id), target, no: None }));
                } else if on || (p.id.0 + self.tick.0).is_multiple_of(LOOK) {
                    let found = self.point_at(&around, who, p, head);
                    if let Some(Found { at: ToolAt::Crate(id), .. }) = &found {
                        turn.gravity = self.work.get(*id).map_or(1.0, |c| self.gravity(&around, c.pose));
                    }
                    turn.found = Some(found);
                }
                turn
            })
            .collect()
    }

    fn edge(&self, id: EntityId) -> f64 {
        self.work.get(id).map_or(0.6, |c| self.jobs.content().crate_edge(&c.good))
    }
    fn mass(&self, id: EntityId) -> f64 {
        self.work.get(id).and_then(|c| self.jobs.content().goods.get(&c.good)).map_or(f64::INFINITY, |g| g.crate_mass_kg)
    }
    /// How hard things fall here, in g.
    fn gravity(&self, around: &Around, at: Pose) -> f64 {
        let at = match at.frame {
            FrameId::Beside(id) => around.ships.iter().find(|s| s.id == id).map_or(at, |s| at.out_of(&s.pose)),
            _ => at,
        };
        around.weight(at.frame, at.pos).length() / 9.81
    }

    // What is in front

    fn point_at(&self, around: &Around, who: AccountId, p: &Person, head: HeadKind) -> Option<Found> {
        let eyes = eyes(p);
        let range = spec().head(head)?.range + NOZZLE;
        // A little further, so that what is just out of reach can be told from nothing at all.
        let far = range + 1.0;
        let ahead = eyes.rot * DVec3::NEG_Z;
        let along = ahead * far;
        let found = |at, id, kind, away: f64| Found { at, target: Target { id, kind, distance: (away - NOZZLE).max(0.0) }, no: None };
        let me = found(ToolAt::Person(p.id), p.id.0, TargetKind::SuitTear, 0.0);
        let fight = self.fight.as_ref();
        match head {
            HeadKind::Beam => {
                let (id, away) = self.crate_ahead(around, p, &eyes, along, wall(around, &eyes, along) * far)?;
                let mut f = found(ToolAt::Crate(id), id.0, TargetKind::Loose { mass_kg: self.mass(id) }, away);
                f.no = if self.crates_lost { Some(ToolNo::InUse) } else { self.work.no_beam(&self.jobs, who, id) };
                Some(f)
            }
            HeadKind::Patch => {
                let wall = wall(around, &eyes, along) * far;
                if let Some((on, away)) = self.body_ahead(around, p, &eyes, wall, far, |id| fight.is_some_and(|f| f.is_torn(id))) {
                    return Some(found(ToolAt::Person(on), on.0, TargetKind::SuitTear, away));
                }
                if let (FrameId::Interior(ship), true) = (p.foot.frame, wall < range) {
                    if let Some(room) = self.holed_room(ship, p) {
                        return Some(found(ToolAt::Hole(ship), ship.0 ^ (room as u64 + 1) << 48, TargetKind::HullHole, wall));
                    }
                }
                fight.is_some_and(|f| f.is_torn(p.id)).then_some(me)
            }
            HeadKind::Med => {
                let wall = wall(around, &eyes, along) * far;
                let hurt = |id| fight.is_some_and(|f| f.can_mend(id).is_some());
                let on = self.body_ahead(around, p, &eyes, wall, far, hurt).or_else(|| hurt(p.id).then_some((p.id, 0.0)));
                let (on, away) = on?;
                let mut f = found(ToolAt::Person(on), on.0, TargetKind::Loose { mass_kg: 90.0 }, away);
                f.no = fight.and_then(|f| f.can_mend(on)).is_some_and(|more| !more).then_some(ToolNo::NeedsBed);
                Some(f)
            }
            HeadKind::Scan => self.scan_ahead(around, who, p, &eyes, ahead * range, range),
            // The rest of what they do is in `mining.rs` and `marks.rs`.
            HeadKind::Cutter | HeadKind::Drill => {
                self.rock_ahead(who, &eyes).map(|_| found(ToolAt::Rock, 1, TargetKind::Fixed, 0.0))
            }
        }
    }

    fn rock_ahead(&self, who: AccountId, eyes: &Pose) -> Option<tl_core::msg::SeamState> {
        self.mining.as_ref()?.seam_at(&Worker { who, tool: ToolHead::Scan, eyes: *eyes }, self.now)
    }

    /// The room somebody is in, if there is a hole in its wall.
    fn holed_room(&self, ship: EntityId, p: &Person) -> Option<usize> {
        let (sys, _) = self.combat.as_ref()?.systems(ship)?;
        let room = sys.person(p.id)?.room;
        (sys.rooms.get(room)?.breach > 0.0).then_some(room)
    }

    /// The nearest crate on a line, and how far it is. `wall` is where the line ends, which may be at that crate.
    fn crate_ahead(&self, around: &Around, p: &Person, eyes: &Pose, along: DVec3, wall: f64) -> Option<(EntityId, f64)> {
        let far = along.length();
        let near = self.work.crates().filter(|(id, c)| c.held.is_none() && p.known.binary_search(id).is_ok());
        let hit = near.filter_map(|(id, c)| {
            if c.pose.frame != eyes.frame && !matches!((c.pose.frame, eyes.frame), (FrameId::Interior(_) | FrameId::Beside(_), _) | (_, FrameId::Interior(_) | FrameId::Beside(_))) {
                return None;
            }
            let pose = seen_from(around, &c.pose, eyes.frame)?;
            if pose.pos.distance(eyes.pos) > far + 3.0 {
                return None;
            }
            let mut block = crate_block(&pose, self.edge(id));
            block.half += 0.05;
            Some((id, through(&block, eyes.pos, along)?.part * far))
        });
        hit.min_by(|a, b| a.1.total_cmp(&b.1)).filter(|(_, away)| *away < wall + 0.2)
    }

    /// The person nearest to the middle of a line, among those who are `meant`.
    fn body_ahead(&self, around: &Around, p: &Person, eyes: &Pose, wall: f64, far: f64, meant: impl Fn(EntityId) -> bool) -> Option<(EntityId, f64)> {
        let ahead = eyes.rot * DVec3::NEG_Z;
        let all = self.fight.as_ref()?.bodies().filter(|(id, _)| *id != p.id && p.known.binary_search(id).is_ok());
        let hit = all.filter_map(|(id, foot)| {
            let at = seen_from(around, &foot.pose(), eyes.frame).filter(|at| at.pos.distance(eyes.pos) < far + 2.0)?;
            let miss = |high: f64| {
                let to = at.pos + at.up() * high - eyes.pos;
                let along = to.dot(ahead);
                (along, (to - ahead * along).length())
            };
            let standing = [0.3, 0.6, 0.9, 1.2, 1.5, 1.7].map(|h| (miss(h), ACROSS));
            let all = standing.into_iter().chain([(miss(0.2), ACROSS_LYING)]);
            let best = all.filter(|((along, miss), across)| *along > 0.0 && miss < across).min_by(|a, b| a.0 .1.total_cmp(&b.0 .1))?;
            let away = (best.0 .0 - GIRTH).max(0.0);
            (away < far && away < wall + 0.1 && meant(id)).then_some((id, away, best.0 .1))
        });
        hit.min_by(|a, b| a.2.total_cmp(&b.2)).map(|h| (h.0, h.1))
    }

    /// Whatever the scanner would read: the first thing in front of it.
    fn scan_ahead(&self, around: &Around, who: AccountId, p: &Person, eyes: &Pose, along: DVec3, range: f64) -> Option<Found> {
        let wall = wall(around, eyes, along) * range;
        let found = |at, id, away| Found { at, target: Target { id, kind: TargetKind::Fixed, distance: f64::max(away - NOZZLE, 0.0) }, no: None };
        let body = self.body_ahead(around, p, eyes, wall, range, |_| true).map(|(id, away)| found(ToolAt::Person(id), id.0, away));
        let load = self.crate_ahead(around, p, eyes, along, wall).map(|(id, away)| found(ToolAt::Crate(id), id.0, away));
        let first = [body, load].into_iter().flatten().min_by(|a, b| a.target.distance.total_cmp(&b.target.distance));
        if first.is_some() {
            return first;
        }
        if self.rock_ahead(who, eyes).is_some() {
            return Some(found(ToolAt::Rock, 1, 0.0));
        }
        if let FrameId::Interior(ship) = p.foot.frame {
            let (_, spec) = self.combat.as_ref()?.systems(ship)?;
            let ahead = along / range;
            let near = spec.bays.iter().filter_map(|b| {
                let to = b.at - eyes.pos;
                let along = to.dot(ahead);
                let miss = (to - ahead * along).length();
                // Many are behind a panel in the wall.
                (along > 0.0 && along < wall + ACROSS_PART && miss < ACROSS_PART).then_some((miss, b.part, along))
            });
            let part = near.min_by(|a, b| a.0.total_cmp(&b.0));
            return (wall < range).then(|| match part {
                Some((_, part, along)) => found(ToolAt::Part(format!("{part:?}")), u64::MAX - part as u64, along),
                None => found(ToolAt::Ship(ship), ship.0, 0.0),
            });
        }
        let hull = self.ships.iter().filter(|(id, s)| !s.in_store() && p.known.binary_search(id).is_ok()).filter_map(|(id, s)| {
            let c = cabin(&s.model)?;
            let at = seen_from(around, &s.state.pose, eyes.frame).filter(|at| at.pos.distance(eyes.pos) < range + c.reach)?;
            let turn = at.rot.inverse();
            let (from, way) = (turn * (eyes.pos - at.pos), turn * along);
            let part = c.solid_docked(&s.doors, None).filter_map(|b| through(&b, from, way)).map(|h| h.part).min_by(f64::total_cmp)?;
            Some((*id, part * range))
        });
        let (id, away) = hull.min_by(|a, b| a.1.total_cmp(&b.1)).filter(|(_, away)| *away < wall + 0.1)?;
        Some(found(ToolAt::Ship(id), id.0, away))
    }

    // The beam

    /// Where the crate in this person's beam gets to in a tick, and how long it has been out of sight.
    /// `None` if the beam loses it.
    fn drift(&self, around: &Around, p: &Person, id: EntityId) -> Option<(Floating, f64)> {
        let Does::Beam { force, speed, .. } = spec().head(HeadKind::Beam)?.work else { return None };
        let range = spec().head(HeadKind::Beam)?.range + NOZZLE;
        let (f, edge, mass) = (self.work.floating(id)?, self.edge(id), self.mass(id));
        let half = edge * 0.5;
        // In the holder's frame, unless they are in a ship and it is not.
        let mut frame = p.foot.frame;
        let mut at = seen_from(around, &f.pose, frame)?;
        if let FrameId::Interior(ship) = frame {
            let s = around.ships.iter().find(|s| s.id == ship)?;
            if cabin(s.model)?.room(at.pos + at.up() * half).is_none() {
                if s.vel.linear.length() > PARKED {
                    return None;
                }
                frame = s.pose.frame;
                at = seen_from(around, &f.pose, frame)?;
            }
        }
        let (eyes, body) = (seen_from(around, &eyes(p), frame)?, seen_from(around, &p.pose(), frame)?);
        let turned = |v: DVec3, from: &Pose, to: &Pose| to.rot * (from.rot.inverse() * v);
        let mut vel = turned(f.vel, &f.pose, &at);
        let middle = at.pos + at.up() * half;
        let along = middle - eyes.pos;
        if along.length() > range + half + STRETCH {
            return None;
        }
        let hidden = if wall(around, &eyes, along) < 1.0 { p.kit.hidden + TICK_DT } else { 0.0 };
        if hidden > HIDDEN {
            return None;
        }

        // Towards the middle of the view, no harder than the beam can pull.
        let goal = eyes.pos + eyes.rot * DVec3::NEG_Z * p.kit.reach;
        let carried = turned(if p.foot.stance == Stance::Float { p.foot.vel } else { p.foot.floor_vel }, &p.pose(), &body);
        let want = carried + ((goal - middle) * KEEN).clamp_length_max(speed);
        let weight = self.gravity(around, Pose { frame, ..at }) * 9.81;
        let pull = (force / mass - weight).clamp(SPRINGY.0, SPRINGY.1);
        vel += (want - vel).clamp_length_max(pull * TICK_DT);

        // Never against anybody, its holder too.
        let room = half * 1.15 + GIRTH;
        let feet = self.people.values().map(|p| p.pose()).chain(self.fight.iter().flat_map(|f| f.bodies()).map(|(_, foot)| foot.pose()));
        for who in feet {
            let same = who.frame == frame || who.frame == p.foot.frame || matches!(who.frame, FrameId::Interior(_) | FrameId::Beside(_));
            let Some(who) = same.then_some(who).and_then(|w| seen_from(around, &w, frame)).filter(|w| w.pos.distance(middle) < 4.0) else { continue };
            let off = from_spine(spine(&who), middle);
            let next = from_spine(spine(&who), middle + vel * TICK_DT);
            if next.length() < room && next.length() < off.length() {
                let out = off.normalize_or(at.up());
                vel -= out * vel.dot(out).min(0.0);
            }
        }

        // Never through anything solid. What it meets it slides along.
        let mut middle = middle;
        let mut left = vel * TICK_DT;
        for _ in 0..3 {
            let long = left.length();
            if long < 1e-6 {
                break;
            }
            let from = Pose { frame, pos: middle, rot: at.rot };
            let Some(hit) = first_hit(around, &from, left, half - 0.005) else {
                middle += left;
                break;
            };
            let part = (hit.fraction - 0.002 / long).clamp(0.0, 1.0);
            middle += left * part;
            left *= 1.0 - part;
            left -= hit.normal * left.dot(hit.normal).min(0.0);
            vel -= hit.normal * (vel - hit.surface_velocity).dot(hit.normal).min(0.0);
        }

        // It turns to face as its holder does, by the shortest way for a box.
        let quarter = (0..4).map(|i| body.rot * DQuat::from_rotation_y(f64::from(i) * std::f64::consts::FRAC_PI_2));
        let square = quarter.max_by(|a, b| a.dot(at.rot).abs().total_cmp(&b.dot(at.rot).abs()))?;
        let rot = at.rot.slerp(square, 0.1).normalize();
        let pose = Pose { frame, pos: middle - rot * DVec3::Y * half, rot };
        pose.pos.is_finite().then_some((Floating { pose, vel }, hidden))
    }

    /// Lets go of whatever is in their beam. What cannot rest where it is goes into their arms, so nothing is ever lost.
    fn drop_beamed(&mut self, who: AccountId) {
        let Some(id) = self.work.beamed_by(who) else { return };
        let adrift = self.work.floating(id).is_some_and(|f| matches!(f.pose.frame, FrameId::System | FrameId::Beside(_)));
        let ctx = Ctx::new(TxId(rand::random()), self.now);
        if adrift || self.crates_lost || self.with_crates(|w, jobs, near, _| w.unbeam(jobs, near, ctx, who, false)).is_err() {
            self.work.into_arms(id);
        }
        self.beam_ends(who);
    }

    fn beam_ends(&mut self, who: AccountId) {
        let Some(p) = self.people.get_mut(&who) else { return };
        p.kit.state.spent = true;
        p.kit.beaming = false;
        let me = p.id;
        self.tell_beam(who, me, None);
    }

    /// Somebody puts down or straps in what is in their beam.
    pub(super) fn place_beamed(&mut self, who: AccountId, ctx: Ctx, strap: bool) -> Result<(), Refusal> {
        let id = self.work.beamed_by(who).ok_or(Refusal::Invalid)?;
        if self.crates_lost {
            return Err(Refusal::Busy);
        }
        if self.work.floating(id).is_some_and(|f| matches!(f.pose.frame, FrameId::System | FrameId::Beside(_))) {
            return Err(Refusal::NotAllowed);
        }
        self.with_crates(|w, jobs, near, _| w.unbeam(jobs, near, ctx, who, strap)).map_err(|e| refusal("place", e))?;
        self.beam_ends(who);
        Ok(())
    }

    /// Whose beam has hold of something, for somebody who has just caught sight of them.
    pub(super) fn beam_of(&self, about: EntityId) -> Option<GameEvent> {
        let (who, _) = self.people.iter().find(|(_, p)| p.id == about)?;
        self.work.beamed_by(*who).map(|on| GameEvent::Tool(ToolNews::Beam { who: about, on: Some(on) }))
    }

    // Doing it

    fn tool_says(&mut self, who: AccountId, news: ToolNews) {
        self.send(who, ToClient::Event(GameEvent::Tool(news)));
    }

    fn take_turn(&mut self, turn: Turn) {
        let who = turn.who;
        let open: &[JobKind] = if self.deals.is_some() { &[JobKind::Salvage, JobKind::Mining, JobKind::Medical] } else { &[] };
        let Some(p) = self.people.get_mut(&who) else { return };
        let kit = &mut p.kit;
        if !turn.on {
            kit.refused = None;
        }
        let looked = turn.found.is_some();
        let found = turn.found.flatten();
        let target = found.as_ref().map(|f| f.target);
        // Rocks are worked in `mining.rs`, which asks for no charge.
        let no = found.as_ref().filter(|f| f.at != ToolAt::Rock || turn.head == HeadKind::Scan).and_then(|f| {
            f.no.or_else(|| {
                // What pulling the trigger would come to, tried on a copy.
                let mut trial = ToolState { head: turn.head, swapping: 0.0, spent: false, ..kit.state.clone() };
                let said = step(spec(), &mut trial, &ToolInput { using: true, select: None }, target, turn.gravity, open, 0.0);
                said.into_iter().find_map(|e| if let ToolEvent::Refused(r) = e { why(r) } else { None })
            })
        });
        let was = kit.state.job;
        let blocked = found.as_ref().is_some_and(|f| f.no.is_some());
        let input = ToolInput { using: turn.on && !blocked, select: Some(turn.head) };
        let events = step(spec(), &mut kit.state, &input, target, turn.gravity, open, TICK_DT);
        let mut news = Vec::new();
        if looked {
            let aim = (found.as_ref().map(|f| f.at.clone()), no);
            if kit.aim.as_ref() != Some(&aim) {
                news.push(ToolNews::Aim { on: aim.0.clone(), no });
                kit.aim = Some(aim);
            }
        }
        if let Some(no) = no.filter(|_| turn.on && kit.refused.is_none() && kit.state.swapping == 0.0 && !kit.state.spent) {
            kit.refused = Some(no);
            news.push(ToolNews::Refused { why: no });
        }
        let mut beams = false;
        let mut doing = None;
        let mut heals = false;
        for e in events {
            match (e, found.as_ref().map(|f| &f.at)) {
                (ToolEvent::Hold { .. }, Some(ToolAt::Crate(id))) => beams = self.hold(who, *id, turn.moved),
                (ToolEvent::Progress { done, .. }, _) => doing = Some((done * 20.0) as u8),
                (ToolEvent::Patched { .. }, Some(at)) => {
                    self.seal(who, at);
                    news.push(ToolNews::Sealed { on: at.clone() });
                }
                (ToolEvent::Scanned { .. }, Some(at)) => news.extend(self.read(who, at).map(ToolNews::Read)),
                (ToolEvent::Healed { health, .. }, Some(ToolAt::Person(on))) => {
                    self.treat_with_tool(who, *on, health);
                    heals = true;
                }
                _ => {}
            }
        }
        if !beams {
            self.drop_beamed(who);
        }
        let Some(p) = self.people.get_mut(&who) else { return };
        let (kit, me) = (&mut p.kit, p.id);
        if !heals {
            kit.closing = None;
        }
        // A wound closes bit by bit, and then the part of the body that is worst off mends.
        let closing = kit.closing;
        if heals {
            if let (Some(Does::Med { wound_s, .. }), Some(ToolAt::Person(on))) = (spec().head(HeadKind::Med).map(|h| h.work), found.as_ref().map(|f| &f.at)) {
                let well = || self.fight.as_ref().and_then(|f| f.reading(*on, me)).map(|r| if let Reading::Person { worst, .. } = r { worst.map_or(1.0, |w| f64::from(w.1)) } else { 1.0 });
                doing = closing.map(|c| c.1 / wound_s).or_else(well).map(|d| (d * 20.0) as u8);
            }
        }
        let Some(p) = self.people.get_mut(&who) else { return };
        let kit = &mut p.kit;
        if kit.done != doing && (doing.is_some() || was.is_some() || kit.done.is_some()) {
            kit.done = doing;
            news.push(ToolNews::Working { done: doing.map(|d| f32::from(d) / 20.0) });
        }
        let cell = ((kit.state.charge / spec().cell * 50.0).ceil() as u8, kit.state.filler);
        if kit.cell != Some(cell) {
            kit.cell = Some(cell);
            news.push(ToolNews::Cell { charge: f32::from(cell.0) / 50.0, filler: cell.1 });
        }
        for n in news {
            self.tool_says(who, n);
        }
    }

    /// Goes on holding a crate, or takes hold of it. False if it is lost.
    fn hold(&mut self, who: AccountId, id: EntityId, moved: Option<(Floating, f64)>) -> bool {
        if self.work.beamed_by(who) == Some(id) {
            let Some((to, hidden)) = moved else { return false };
            self.work.float(id, to);
            if let Some(p) = self.people.get_mut(&who) {
                p.kit.hidden = hidden;
            }
            return true;
        }
        let ctx = Ctx::new(TxId(rand::random()), self.now);
        if let Err(e) = self.with_crates(|w, jobs, near, _| w.lift(jobs, near, ctx, who, id)) {
            let why = if let JobError::Refused(Refusal::NotAllowed) = e { ToolNo::NotYours } else { ToolNo::InUse };
            self.tool_says(who, ToolNews::Refused { why });
            if let Some(p) = self.people.get_mut(&who) {
                p.kit.state.spent = true;
            }
            return false;
        }
        let (edge, around) = (self.edge(id), self.around());
        let away = self.people.get(&who).zip(self.work.floating(id)).and_then(|(p, f)| {
            let (eyes, at) = (eyes(p), seen_from(&around, &f.pose, p.foot.frame)?);
            Some(eyes.pos.distance(at.pos + at.up() * edge * 0.5))
        });
        let range = spec().head(HeadKind::Beam).map_or(0.0, |h| h.range) + NOZZLE;
        drop(around);
        let Some(p) = self.people.get_mut(&who) else { return false };
        // Near enough to see round it, and not so near that it pushes its holder.
        p.kit.reach = away.unwrap_or(range).clamp(edge * 0.6 + GIRTH + 0.5, range);
        (p.kit.hidden, p.kit.beaming) = (0.0, true);
        let me = p.id;
        self.tell_beam(who, me, Some(id));
        true
    }

    /// Nobody is in their own list of who they see.
    fn tell_beam(&mut self, who: AccountId, me: EntityId, on: Option<EntityId>) {
        let news = ToolNews::Beam { who: me, on };
        if self.people.get(&who).is_some_and(|p| p.known.binary_search(&me).is_err()) {
            self.tool_says(who, news.clone());
        }
        self.send_seen(me, GameEvent::Tool(news));
    }

    fn seal(&mut self, who: AccountId, at: &ToolAt) {
        match at {
            ToolAt::Person(on) => {
                if let Some(f) = &mut self.fight {
                    f.seal(*on);
                }
            }
            ToolAt::Hole(ship) => {
                let room = self.people.get(&who).and_then(|p| self.holed_room(*ship, p));
                if let Some((s, room)) = self.combat.as_mut().and_then(|c| c.systems_mut(*ship)).zip(room) {
                    s.rooms[room].breach = 0.0;
                }
            }
            _ => {}
        }
    }

    /// Wounds that bleed come first, each after a while. Then the worst part mends, as far as it can outside a bed.
    fn treat_with_tool(&mut self, who: AccountId, on: EntityId, health: f64) {
        let Some(Does::Med { wound_s, .. }) = spec().head(HeadKind::Med).map(|h| h.work) else { return };
        let (Some(p), Some(f)) = (self.people.get_mut(&who), &mut self.fight) else { return };
        if !f.bleeds(on) {
            p.kit.closing = None;
            f.heal(on, health);
            return;
        }
        let spent = p.kit.closing.filter(|c| c.0 == on).map_or(0.0, |c| c.1) + TICK_DT;
        p.kit.closing = Some((on, spent));
        if spent + 1e-6 >= wound_s {
            f.close_wound(on);
            p.kit.closing = None;
        }
    }

    // Reading

    fn read(&self, who: AccountId, at: &ToolAt) -> Option<Reading> {
        let me = self.people.get(&who)?;
        match at {
            ToolAt::Crate(id) => {
                let c = self.work.get(*id)?;
                let info = self.jobs.item(c.item)?;
                let ItemKind::Crate { job, .. } = &info.kind else { return None };
                let owner = self.jobs.ledger().holder(c.item).map(|h| h.owner);
                let whose = match job.and_then(|j| self.jobs.job(j)) {
                    Some(j) if j.has(who) => Whose::YourJob(self.jobs.content().def(&j.def).map_or_else(String::new, |d| d.title.clone())),
                    Some(_) => Whose::AJob,
                    None if owner == Some(who) => Whose::Yours,
                    None => owner.and_then(|o| self.people.get(&o)).map_or(Whose::Somebody, |p| Whose::Player(p.name.clone())),
                };
                // The goods are what anybody who sees the crate knows of it already.
                Some(Reading::Crate { good: c.good.clone(), kg: self.mass(*id) as f32, condition: f32::from(info.condition) / 1000.0, strapped: c.strapped, whose })
            }
            ToolAt::Person(on) => self.fight.as_ref()?.reading(*on, me.id),
            ToolAt::Ship(id) | ToolAt::Hole(id) => {
                let (name, (sys, spec)) = (self.ship_name(self.ships.get(id)?), self.combat.as_ref()?.systems(*id)?);
                let holes = sys.rooms.iter().filter(|r| r.breach > 0.0).count() as u8;
                let gone = tl_systems::HullJob::LayTiles.needed(sys);
                Some(Reading::Ship { name, hull: (sys.hull / spec.hull).clamp(0.0, 1.0) as f32, holes, flaps_jammed: sys.flap_jam.iter().any(Option::is_some), tiles_gone: gone })
            }
            ToolAt::Part(name) => {
                let FrameId::Interior(ship) = me.foot.frame else { return None };
                let (sys, _) = self.combat.as_ref()?.systems(ship)?;
                let p = sys.part(PartKind::ALL.into_iter().find(|k| format!("{k:?}") == *name)?);
                Some(Reading::Part { name: name.clone(), health: p.health as f32, dead_fuses: p.fuses.count_zeros() as u8, patched: p.patched, spent: p.spent })
            }
            ToolAt::Rock => self.rock_ahead(who, &eyes(me)).map(Reading::Rock),
        }
    }
}
