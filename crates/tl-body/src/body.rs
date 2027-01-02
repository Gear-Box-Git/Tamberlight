use crate::{BodySpec, Grade, LIMBS};
use serde::{Deserialize, Serialize};
use tl_core::person::Limb;

/// How badly one part is hurt.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
pub enum Step {
    #[default]
    Fine,
    Hurt,
    Bad,
    Useless,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize, Deserialize)]
struct Part {
    /// 0 to 100. The head and chest may go beyond.
    harm: f64,
    /// Share of all blood lost each second.
    bleed: f64,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Serialize, Deserialize)]
pub enum Life {
    #[default]
    Up,
    /// On the ground, awake and dying. `left` seconds without help.
    Down { left: f64 },
    /// Knocked out, but alive.
    Out { left: f64 },
    Dead,
}

/// What hurt someone, for the words on the screen and for the law.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Cause {
    Shot,
    Blast,
    Blade,
    Fall,
    Burn,
    Bleeding,
    Air,
    /// Heat, cold or a dose.
    Weather,
}

impl Cause {
    fn bleeds(self) -> f64 {
        match self {
            Cause::Shot | Cause::Blade => 1.0,
            Cause::Blast => 0.6,
            _ => 0.0,
        }
    }
}

/// What a moment did to someone.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Hurt {
    /// Worse, but still in the same state.
    Harmed,
    WentDown,
    Died,
    /// Woke from being knocked out.
    Woke,
}

/// What injuries do to someone right now.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Symptoms {
    /// Share of walking speed left.
    pub speed: f64,
    pub can_run: bool,
    pub can_climb: bool,
    /// Extra shake of the hands, 0 none.
    pub shake: f64,
    /// Raising, aiming and reloading take this much longer.
    pub slow_hands: f64,
    /// Can hold a gun that needs both hands.
    pub two_hands: bool,
    pub can_hold: bool,
    /// Blurred and narrowed sight, 0 to 1.
    pub blur: f64,
    /// Air used, against normal.
    pub breath: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub struct Body {
    parts: [Part; 6],
    /// 1 full to 0.
    pub blood: f64,
    pub life: Life,
    /// Harm still to come from burning, in the chest.
    burning: f64,
    /// A hand is on the worst wound.
    #[serde(skip)]
    pub pressing: bool,
}

impl Default for Body {
    fn default() -> Self {
        Self { parts: Default::default(), blood: 1.0, life: Life::Up, burning: 0.0, pressing: false }
    }
}

const BURN_PER_S: f64 = 8.0;

impl Body {
    pub fn harm(&self, limb: Limb) -> f64 {
        self.parts[limb as usize].harm
    }
    /// 1 healthy to 0 useless, for the figure on the screen.
    pub fn health(&self) -> [f32; 6] {
        self.parts.map(|p| (1.0 - p.harm / 100.0).clamp(0.0, 1.0) as f32)
    }
    pub fn bleeding(&self) -> [bool; 6] {
        self.parts.map(|p| p.bleed > 0.0)
    }
    /// Share of all blood lost each second now.
    pub fn bleed_rate(&self) -> f64 {
        self.parts.iter().map(|p| p.bleed).sum()
    }
    pub fn is_up(&self) -> bool {
        self.life == Life::Up
    }
    pub fn is_dead(&self) -> bool {
        self.life == Life::Dead
    }
    /// The part that bleeds most.
    pub fn worst_wound(&self) -> Option<Limb> {
        let worst = LIMBS.into_iter().max_by(|a, b| self.parts[*a as usize].bleed.total_cmp(&self.parts[*b as usize].bleed))?;
        (self.parts[worst as usize].bleed > 0.0).then_some(worst)
    }

    pub fn step_of(&self, spec: &BodySpec, limb: Limb) -> Step {
        match self.harm(limb) {
            h if h >= spec.steps.2 => Step::Useless,
            h if h >= spec.steps.1 => Step::Bad,
            h if h >= spec.steps.0 => Step::Hurt,
            _ => Step::Fine,
        }
    }

    /// Something reached this part. `burn` is harm that follows over the next seconds.
    pub fn harm_by(&mut self, spec: &BodySpec, limb: Limb, amount: f64, burn: f64, cause: Cause) -> Hurt {
        if self.is_dead() {
            return Hurt::Harmed;
        }
        let amount = amount.max(0.0);
        let vital = matches!(limb, Limb::Head | Limb::Chest);
        let p = &mut self.parts[limb as usize];
        p.bleed += amount * spec.bleed * cause.bleeds();
        p.harm += amount;
        if !vital && p.harm > 100.0 {
            // A ruined arm or leg still costs the rest of the body something.
            let over = (p.harm - 100.0) * 0.5;
            p.harm = 100.0;
            self.parts[Limb::Chest as usize].harm += over;
        }
        self.burning += burn.max(0.0);
        // Being hit while down brings the end closer.
        if let Life::Down { left } = &mut self.life {
            *left -= amount;
        }
        self.settle(spec)
    }

    /// Landing on the feet at this speed.
    pub fn land(&mut self, spec: &BodySpec, speed: f64) -> Option<Hurt> {
        let harm = (speed - spec.fall_from) * spec.fall_harm;
        if harm <= 0.0 {
            return None;
        }
        let first = self.harm_by(spec, Limb::LeftLeg, harm, 0.0, Cause::Fall);
        let then = self.harm_by(spec, Limb::RightLeg, harm, 0.0, Cause::Fall);
        Some(if then == Hurt::Harmed { first } else { then })
    }

    pub fn knock_out(&mut self, seconds: f64) {
        if self.is_up() {
            self.life = Life::Out { left: seconds };
        }
    }

    /// Time passes. Says what changed, if anything did.
    pub fn step(&mut self, spec: &BodySpec, dt: f64) -> Option<Hurt> {
        if self.is_dead() {
            return None;
        }
        let ease = if self.pressing { spec.pressed } else { 1.0 };
        let rate = self.bleed_rate();
        if rate > 0.0 {
            self.blood = (self.blood - rate * ease * dt).max(0.0);
        } else {
            self.blood = (self.blood + spec.refill * dt).min(1.0);
        }
        if self.burning > 0.0 {
            let now = (BURN_PER_S * dt).min(self.burning);
            self.burning -= now;
            self.parts[Limb::Chest as usize].harm += now;
        }
        match &mut self.life {
            Life::Down { left } => *left -= ease * dt,
            Life::Out { left } => {
                *left -= dt;
                if *left <= 0.0 {
                    self.life = Life::Up;
                    return Some(match self.settle(spec) {
                        Hurt::Harmed => Hurt::Woke,
                        worse => worse,
                    });
                }
            }
            _ => {}
        }
        Some(self.settle(spec)).filter(|h| *h != Hurt::Harmed)
    }

    fn settle(&mut self, spec: &BodySpec) -> Hurt {
        let vital = self.harm(Limb::Head).max(self.harm(Limb::Chest));
        let over = matches!(self.life, Life::Down { left } if left <= 0.0);
        if vital >= spec.kill || self.blood <= spec.dead_at || over {
            self.life = Life::Dead;
            return Hurt::Died;
        }
        if (vital >= 100.0 || self.blood <= spec.faint_at) && !matches!(self.life, Life::Down { .. }) {
            self.life = Life::Down { left: spec.down };
            return Hurt::WentDown;
        }
        Hurt::Harmed
    }

    /// Ties a wound off. The caller has made sure of the time it takes and the dressing it uses.
    pub fn dress(&mut self, limb: Limb) -> bool {
        std::mem::take(&mut self.parts[limb as usize].bleed) > 0.0
    }

    /// Someone helps a person who is down, or knocked out, to their feet. Refused while they still bleed.
    pub fn revive(&mut self, spec: &BodySpec) -> bool {
        if !matches!(self.life, Life::Down { .. } | Life::Out { .. }) || self.bleed_rate() > 0.0 {
            return false;
        }
        for limb in [Limb::Head, Limb::Chest] {
            let p = &mut self.parts[limb as usize];
            p.harm = p.harm.min(spec.revived);
        }
        self.blood = self.blood.max(spec.faint_at + 0.1);
        self.life = Life::Up;
        self.pressing = false;
        true
    }

    /// Mends one part by up to `amount`, never below `limit` harm. Returns what it mended.
    pub fn mend(&mut self, limb: Limb, amount: f64, limit: f64) -> f64 {
        let p = &mut self.parts[limb as usize];
        let done = amount.min(p.harm - limit).max(0.0);
        p.harm -= done;
        done
    }

    /// Lying in a bed for a moment: it closes wounds and mends the worst part first.
    pub fn rest(&mut self, spec: &BodySpec, grade: Grade, dt: f64) {
        if self.is_dead() {
            return;
        }
        let bed = spec.bed(grade);
        for p in &mut self.parts {
            p.bleed = 0.0;
        }
        self.burning = 0.0;
        self.blood = (self.blood + 0.01 * bed.heals * dt).min(1.0);
        if let Some(worst) = LIMBS.into_iter().max_by(|a, b| self.harm(*a).total_cmp(&self.harm(*b))) {
            self.mend(worst, bed.heals * dt, bed.limit);
        }
        if !self.is_up() {
            self.revive(spec);
        }
    }

    /// Waking in a bed after death: whole, but for what that grade of bed cannot mend.
    pub fn wake(spec: &BodySpec, grade: Grade) -> Self {
        let sore = spec.bed(grade).limit;
        let mut b = Self::default();
        b.parts[Limb::Chest as usize].harm = sore;
        b
    }

    pub fn symptoms(&self, spec: &BodySpec) -> Symptoms {
        let s = |l| self.step_of(spec, l);
        let (head, chest) = (s(Limb::Head), s(Limb::Chest));
        let legs = [s(Limb::LeftLeg), s(Limb::RightLeg)];
        let (good, bad) = (legs[0].min(legs[1]), legs[0].max(legs[1]));
        let arms = [s(Limb::LeftArm), s(Limb::RightArm)];
        let worse_arm = arms[0].max(arms[1]);
        let by = |s: Step, v: [f64; 4]| v[s as usize];
        let leg_speed = by(bad, [1.0, 0.88, 0.65, 0.42]) * by(good, [1.0, 0.95, 0.8, 0.5]);
        let weak = ((0.8 - self.blood) / 0.35).clamp(0.0, 1.0);
        Symptoms {
            speed: if self.is_up() { leg_speed * by(chest, [1.0, 1.0, 0.9, 0.75]) * (1.0 - 0.25 * weak) } else { 0.0 },
            can_run: self.is_up() && bad < Step::Bad && chest < Step::Useless,
            can_climb: self.is_up() && worse_arm < Step::Useless && good < Step::Useless,
            shake: by(worse_arm, [0.0, 0.35, 1.0, 2.0]) + by(head, [0.0, 0.2, 0.6, 1.2]) + 0.8 * weak,
            slow_hands: by(arms[0], [1.0, 1.15, 1.5, 2.2]) * by(arms[1], [1.0, 1.15, 1.5, 2.2]),
            two_hands: self.is_up() && worse_arm < Step::Useless,
            can_hold: self.is_up() && arms.iter().any(|a| *a < Step::Useless),
            blur: (by(head, [0.0, 0.2, 0.55, 0.9]) + 0.5 * weak).min(1.0),
            breath: by(chest, [1.0, 1.2, 1.6, 2.2]),
        }
    }
}
