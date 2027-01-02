//! The Dray & Sons hand tool: one body, six heads.
//!
//! The caller finds what the nozzle points at and passes it as a [`Target`]. `step` checks
//! range, charge and head, keeps progress, and returns what happened. It never changes the
//! target itself: the server applies each [`ToolEvent`].

use serde::{Deserialize, Serialize};

const TOOL_RON: &str = include_str!("../../../data/gear/tool.ron");

#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub enum HeadKind {
    Beam,
    Patch,
    Scan,
    Cutter,
    Drill,
    Med,
}

/// The kind of work that brings a head into use.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
pub enum JobKind {
    Salvage,
    Mining,
    Medical,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ToolSpec {
    pub id: String,
    pub name: String,
    pub weight_g: i32,
    /// Seconds to turn the drum to another head.
    pub swap: f64,
    pub cell: f64,
    /// Charge per second while plugged in.
    pub recharge: f64,
    /// Patch cartridges held when full.
    pub filler: u32,
    /// Seconds for each new cartridge while plugged in.
    pub refill_s: f64,
    pub heads: Vec<HeadSpec>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct HeadSpec {
    pub kind: HeadKind,
    pub name: String,
    pub line: String,
    pub opens: Option<JobKind>,
    pub range: f64,
    /// Charge per second of use.
    pub drain: f64,
    pub work: Work,
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub enum Work {
    /// `force` in newtons. Limits are the heaviest thing it will grip, in kilograms,
    /// at 1 g and in free fall. `speed` is the fastest it steers a load, in m/s.
    Beam { force: f64, mass_1g: f64, mass_0g: f64, speed: f64 },
    Patch { suit_s: f64, hull_s: f64, filler_suit: u32, filler_hull: u32 },
    Scan { sweep_s: f64 },
    Cutter { mm_per_s: f64 },
    Drill { kg_per_s: f64 },
    /// `wound_s` is how long it takes to close a wound that bleeds, which comes first.
    Med { health_per_s: f64, wound_s: f64 },
}

impl ToolSpec {
    /// The tool as shipped in `data/gear/tool.ron`.
    pub fn builtin() -> Self {
        Self::parse(TOOL_RON).expect("data/gear/tool.ron is checked by tests")
    }

    /// Read another version of the file, such as a server's own.
    pub fn parse(text: &str) -> Result<Self, ron::de::SpannedError> {
        ron::from_str(text)
    }

    pub fn head(&self, kind: HeadKind) -> Option<&HeadSpec> {
        self.heads.iter().find(|h| h.kind == kind)
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub enum TargetKind {
    /// A crate, body or loose part that can move.
    Loose { mass_kg: f64 },
    SuitTear,
    HullHole,
    /// Can be scanned but not moved or mended.
    Fixed,
}

/// What the nozzle points at, as found by the caller's ray.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub struct Target {
    /// The entity's id, or any number that stays the same while it is the same tear or hole.
    pub id: u64,
    pub kind: TargetKind,
    pub distance: f64,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize, Deserialize)]
pub struct ToolInput {
    /// Trigger held.
    pub using: bool,
    /// Turn the drum to this head.
    pub select: Option<HeadKind>,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct ToolState {
    pub head: HeadKind,
    pub charge: f64,
    pub filler: u32,
    /// Seconds until the drum stops turning. The head works only at zero.
    pub swapping: f64,
    /// Target being worked on and seconds spent on it.
    pub job: Option<(u64, f64)>,
    /// The trigger must be let go before another patch or scan starts.
    pub spent: bool,
    /// Seconds towards the next cartridge.
    #[serde(default)]
    pub filling: f64,
}

impl ToolState {
    pub fn full(spec: &ToolSpec) -> Self {
        Self { head: HeadKind::Beam, charge: spec.cell, filler: spec.filler, swapping: 0.0, job: None, spent: false, filling: 0.0 }
    }

    /// Aboard a ship with power, or indoors.
    pub fn recharge(&mut self, spec: &ToolSpec, dt: f64) {
        self.charge = (self.charge + spec.recharge * dt).min(spec.cell);
        self.filling = if self.filler < spec.filler { self.filling + dt } else { 0.0 };
        while self.filling >= spec.refill_s && self.filler < spec.filler {
            self.filling -= spec.refill_s;
            self.filler += 1;
        }
    }

    /// One from a save, with numbers that this version of the tool can hold.
    pub fn sound(mut self, spec: &ToolSpec) -> Self {
        self.charge = if self.charge.is_finite() { self.charge.clamp(0.0, spec.cell) } else { spec.cell };
        self.filler = self.filler.min(spec.filler);
        (self.swapping, self.job, self.spent, self.filling) = (0.0, None, false, 0.0);
        self
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
pub enum ToolEvent {
    HeadTurning(HeadKind),
    HeadReady(HeadKind),
    /// The beam grips the target this tick. Pull it with at most `force`, no faster than `speed`.
    Hold { target: u64, force: f64, speed: f64 },
    /// Work so far, 0 to 1.
    Progress { target: u64, done: f64 },
    Patched { target: u64 },
    Scanned { target: u64 },
    Cut { target: u64, mm: f64 },
    Drilled { target: u64, kg: f64 },
    Healed { target: u64, health: f64 },
    Refused(ToolRefusal),
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum ToolRefusal {
    NothingThere,
    TooFar,
    TooHeavy,
    WrongHead,
    NoCharge,
    NoFiller,
    /// This head comes with a job type that is not open yet.
    NotOpen,
}

/// Advance the tool by `dt` seconds. `gravity` is in g. `open` lists the job types whose heads work.
pub fn step(
    spec: &ToolSpec,
    state: &mut ToolState,
    input: &ToolInput,
    target: Option<Target>,
    gravity: f64,
    open: &[JobKind],
    dt: f64,
) -> Vec<ToolEvent> {
    let mut out = Vec::new();
    if let Some(kind) = input.select {
        if kind != state.head && spec.head(kind).is_some() {
            state.head = kind;
            state.swapping = spec.swap;
            state.job = None;
            out.push(ToolEvent::HeadTurning(kind));
        }
    }
    if state.swapping > 0.0 {
        state.swapping = (state.swapping - dt).max(0.0);
        if state.swapping == 0.0 {
            out.push(ToolEvent::HeadReady(state.head));
        }
        return out;
    }
    if !input.using {
        state.job = None;
        state.spent = false;
        return out;
    }
    if state.spent {
        return out;
    }
    let Some(head) = spec.head(state.head) else { return out };
    match work(head, state, target, gravity, open, dt) {
        Ok(event) => {
            state.charge = (state.charge - head.drain * dt).max(0.0);
            out.push(event);
        }
        Err(why) => {
            state.job = None;
            out.push(ToolEvent::Refused(why));
        }
    }
    out
}

fn work(
    head: &HeadSpec,
    state: &mut ToolState,
    target: Option<Target>,
    gravity: f64,
    open: &[JobKind],
    dt: f64,
) -> Result<ToolEvent, ToolRefusal> {
    if head.opens.is_some_and(|job| !open.contains(&job)) {
        return Err(ToolRefusal::NotOpen);
    }
    if state.charge <= 0.0 {
        return Err(ToolRefusal::NoCharge);
    }
    let target = target.ok_or(ToolRefusal::NothingThere)?;
    // Written so that a forged NaN distance is refused too.
    if !(0.0..=head.range).contains(&target.distance) {
        return Err(ToolRefusal::TooFar);
    }
    let id = target.id;
    match (head.work, target.kind) {
        (Work::Beam { force, mass_1g, mass_0g, speed }, TargetKind::Loose { mass_kg }) => {
            // The limit falls from the free-fall figure to the 1 g figure, and on beyond it.
            let limit = 1.0 / (1.0 / mass_0g + gravity.max(0.0) * (1.0 / mass_1g - 1.0 / mass_0g));
            if mass_kg <= limit {
                Ok(ToolEvent::Hold { target: id, force, speed })
            } else {
                Err(ToolRefusal::TooHeavy)
            }
        }
        (Work::Patch { suit_s, filler_suit, .. }, TargetKind::SuitTear) => patch(state, id, suit_s, filler_suit, dt),
        (Work::Patch { hull_s, filler_hull, .. }, TargetKind::HullHole) => patch(state, id, hull_s, filler_hull, dt),
        (Work::Scan { sweep_s }, _) => Ok(timed(state, id, sweep_s, dt, ToolEvent::Scanned { target: id })),
        (Work::Cutter { mm_per_s }, TargetKind::Fixed | TargetKind::Loose { .. }) => {
            Ok(ToolEvent::Cut { target: id, mm: mm_per_s * dt })
        }
        (Work::Drill { kg_per_s }, TargetKind::Fixed) => Ok(ToolEvent::Drilled { target: id, kg: kg_per_s * dt }),
        (Work::Med { health_per_s, .. }, TargetKind::Loose { .. }) => {
            Ok(ToolEvent::Healed { target: id, health: health_per_s * dt })
        }
        _ => Err(ToolRefusal::WrongHead),
    }
}

fn patch(state: &mut ToolState, id: u64, seconds: f64, filler: u32, dt: f64) -> Result<ToolEvent, ToolRefusal> {
    if state.filler < filler {
        return Err(ToolRefusal::NoFiller);
    }
    let event = timed(state, id, seconds, dt, ToolEvent::Patched { target: id });
    if matches!(event, ToolEvent::Patched { .. }) {
        state.filler -= filler;
    }
    Ok(event)
}

/// Count time on one target. Looking at a different target starts again.
fn timed(state: &mut ToolState, id: u64, seconds: f64, dt: f64, finished: ToolEvent) -> ToolEvent {
    let before = state.job.filter(|(t, _)| *t == id).map_or(0.0, |(_, s)| s);
    let spent = before + dt;
    // Half a microsecond of slack, so adding up ticks cannot cost an extra one.
    if spent + 5e-7 >= seconds {
        state.job = None;
        state.spent = true;
        finished
    } else {
        state.job = Some((id, spent));
        ToolEvent::Progress { target: id, done: spent / seconds }
    }
}
