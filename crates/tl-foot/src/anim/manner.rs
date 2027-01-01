//! What people do with themselves while they stand: weight on one leg and then the other, feet put down
//! somewhere easier, a look round, folded arms, hands that talk. Nobody who is alive is ever quite still.
//!
//! Each person has their own dice, so that no two in a room move together.

use super::ik::{ease, gentle, ramp};
use glam::Vec3;
use std::f32::consts::TAU;

/// What somebody is busy with where they stand. All but `Nothing` also look about them by themselves.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub enum Doing {
    /// Somebody a player moves: alive, but the arms and the head are theirs.
    #[default]
    Nothing,
    /// Waiting: arms folded, a hand on a hip, a hand to the chin.
    Wait,
    /// Talking to somebody in front of them.
    Speak,
    /// Being talked to.
    Listen,
    /// Working on a slate held in the left hand.
    Read,
    /// A mug in the right hand.
    Drink,
    /// Both hands at something in front of them, a metre high.
    Work,
    /// Back against a wall, `WALL` behind them.
    Lean,
    /// Talking, with a mug in the right hand.
    Toast,
}

impl Doing {
    pub const ALL: [Self; 9] = [
        Self::Nothing,
        Self::Wait,
        Self::Speak,
        Self::Listen,
        Self::Read,
        Self::Drink,
        Self::Work,
        Self::Lean,
        Self::Toast,
    ];
}

/// From the middle of the feet back to the wall that somebody leans on, metres.
pub const WALL: f32 = 0.36;

#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct Manner {
    pub seed: u32,
    pub doing: Doing,
    /// How much of it there is, 0..1 taken from 1: a steady body for whoever looks through its eyes.
    pub calm: f32,
}

/// Where the arms go.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub(super) enum Arms {
    #[default]
    Hang,
    Folded,
    Hips,
    /// One hand on a hip.
    Hip,
    Clasped,
    Chin,
    Talk,
    Tap,
    Mug,
    Bench,
}

/// Something that goes to where it is wanted the way a weight does, and a little past it.
#[derive(Clone, Copy, Debug, Default)]
pub(super) struct Spring {
    pub at: f32,
    speed: f32,
    want: f32,
}

impl Spring {
    fn step(&mut self, stiff: f32, damp: f32, dt: f32) {
        // Small steps, so that it stays calm at low frame rates.
        let n = (dt / 0.017).ceil().max(1.0);
        for _ in 0..n as u32 {
            self.speed += (stiff * (self.want - self.at) - damp * self.speed) * dt / n;
            self.at += self.speed * dt / n;
        }
    }
}

#[derive(Clone, Debug, Default)]
pub(super) struct Idle {
    dice: u32,
    doing: Doing,
    clock: f32,
    /// How much of all this shows, 0..1: nothing while walking.
    pub at: f32,
    calm: f32,
    /// -1 on the left leg, 1 on the right.
    weight: Spring,
    /// The hand they use when one will do.
    pub handed: usize,
    shift_in: f32,
    /// Where each foot would rather be: out to its side, ahead, and turned out.
    pub feet: [Vec3; 2],
    next_foot: Option<(usize, Vec3)>,
    /// A look at something: from, to, and how far it has got.
    glance: [(f32, f32); 2],
    went: f32,
    takes: f32,
    look_in: f32,
    /// The arms before and the arms now, and how far each is there.
    pub arms: [(Arms, f32); 2],
    arms_in: f32,
    /// How much each hand is saying, and the head.
    pub says: [Spring2; 2],
    says_in: f32,
    nod: f32,
    sip: f32,
    lean: f32,
    /// Out of breath, 0..1.
    pub puffed: f32,
    breath: f32,
}

/// A hand's place while it talks: it goes from one to the next and rests there.
#[derive(Clone, Copy, Debug, Default)]
pub(super) struct Spring2 {
    x: Spring,
    y: Spring,
    z: Spring,
    pub much: Spring,
}

impl Spring2 {
    pub fn at(&self) -> Vec3 {
        Vec3::new(self.x.at, self.y.at, self.z.at)
    }
}

/// Seconds the arms take from one place to the next.
const ARMS: f32 = 0.85;

impl Idle {
    pub fn new(m: &Manner) -> Self {
        let mut it = Self {
            dice: m.seed.wrapping_mul(0x9e37_79b9) ^ 0x5bd1_e995,
            doing: m.doing,
            calm: m.calm,
            takes: 1.0,
            went: 9.0,
            ..Self::default()
        };
        it.clock = it.roll() * 60.0;
        it.handed = usize::from(it.roll() < 0.7);
        it.breath = it.roll() * TAU;
        it.weight.want = if it.roll() < 0.5 { -0.8 } else { 0.8 };
        it.weight.at = it.weight.want;
        it.shift_in = it.within(1.0, 7.0);
        it.look_in = it.within(0.3, 3.0);
        it.sip = it.within(-9.0, -2.0);
        // In the middle of it from the start: nobody takes up their pose as you come in.
        it.choose_arms();
        it.arms = [(Arms::Hang, 0.0), (it.arms[1].0, 1.0)];
        it.at = 1.0;
        it
    }

    fn roll(&mut self) -> f32 {
        self.dice = self.dice.wrapping_mul(1_664_525).wrapping_add(1_013_904_223);
        ((self.dice ^ self.dice >> 15) & 0xffff) as f32 / 65536.0
    }

    fn within(&mut self, a: f32, b: f32) -> f32 {
        a + (b - a) * self.roll()
    }

    /// `still`: on their feet and going nowhere. `free`: hands empty.
    pub fn step(&mut self, m: &Manner, still: bool, free: bool, pace: f32, dt: f32) {
        self.clock += dt;
        self.calm += (m.calm - self.calm) * ease(0.3, dt);
        if m.doing != self.doing {
            self.doing = m.doing;
            self.arms_in = 0.0;
            self.look_in = self.look_in.min(0.2);
        }
        self.at = (self.at + if still { dt / 0.9 } else { -dt / 0.6 }).clamp(0.0, 1.0);
        let tired = ramp(3.0, 5.0, pace);
        let tau = if tired > self.puffed { 14.0 } else { 9.0 };
        self.puffed += (tired - self.puffed) * ease(tau, dt);
        self.breath = (self.breath + dt * (1.45 + 1.9 * self.puffed)) % TAU;

        self.shift(dt);
        self.look_about(dt);
        if still || self.doing == Doing::Nothing {
            self.arms_in -= dt;
        }
        if self.arms_in <= 0.0 && self.arms[0].1 < 0.02 {
            self.choose_arms();
        }
        let on = free && still;
        self.arms[0].1 = (self.arms[0].1 - dt / ARMS).max(0.0);
        self.arms[1].1 = (self.arms[1].1 + if on { dt / ARMS } else { -dt / 0.4 }).clamp(0.0, 1.0);
        self.talk(dt);
        self.sip += dt;
        // Nobody drinks and talks at once.
        if self.doing == Doing::Toast && self.sip < 0.0 {
            self.sip = self.sip.min(-1.2);
        }
        if self.sip > 3.4 {
            self.sip = self.within(-15.0, -5.0);
        }
        let to = if self.doing == Doing::Lean && still { 1.0 } else { 0.0 };
        self.lean += (to - self.lean).clamp(-dt / 0.9, dt / 0.9);
    }

    fn shift(&mut self, dt: f32) {
        self.shift_in -= dt;
        if self.shift_in <= 0.0 {
            self.shift_in = self.within(3.5, 11.0);
            let (roll, much) = (self.roll(), self.within(0.55, 1.0));
            // Mostly over to the other leg, now and then onto both.
            self.weight.want = match () {
                () if roll < 0.18 => self.within(-0.2, 0.2),
                () if self.weight.want > 0.0 => -much,
                () => much,
            };
            // The leg left with nothing to do goes somewhere easier, once the weight is off it.
            if self.roll() < 0.5 {
                let i = usize::from(self.weight.want < 0.0);
                let to = Vec3::new(self.within(0.0, 0.08), self.within(-0.07, 0.13), self.within(0.0, 0.3));
                self.next_foot = Some((i, to));
            }
        }
        self.weight.step(11.0, 5.2, dt);
        if let Some((i, to)) = self.next_foot {
            // Only on the floor: afloat or on a ladder there is nowhere to put it.
            if self.at >= 1.0 && (self.weight.at - self.weight.want).abs() < 0.3 {
                self.feet[i] = if self.calm < 0.5 { to } else { Vec3::ZERO };
                self.next_foot = None;
            }
        }
    }

    fn look_about(&mut self, dt: f32) {
        self.look_in -= dt;
        self.went += dt / self.takes;
        if self.look_in > 0.0 {
            return;
        }
        let now = self.glance();
        let (far, high) = match self.doing {
            Doing::Nothing => (0.0, (0.0, 0.0)),
            Doing::Wait | Doing::Lean => (0.95, (-0.2, 0.1)),
            Doing::Speak | Doing::Toast => (0.3, (-0.18, 0.08)),
            Doing::Listen => (0.16, (-0.1, 0.05)),
            Doing::Drink => (0.7, (-0.25, 0.05)),
            Doing::Read | Doing::Work => (0.12, (-0.1, 0.05)),
        };
        let roll = self.roll();
        let to = match self.doing {
            Doing::Nothing => (0.0, 0.0),
            // Up from the work, at whoever is about.
            Doing::Read | Doing::Work if roll < 0.25 => (self.within(-0.8, 0.8), self.within(0.25, 0.45)),
            _ => (self.within(-far, far), self.within(high.0, high.1)),
        };
        // Back to the work soon, and a longer look at most things.
        let short = self.roll() < 0.3;
        self.look_in = match self.doing {
            Doing::Speak | Doing::Toast | Doing::Listen => self.within(0.8, 3.2),
            Doing::Read | Doing::Work if roll < 0.25 => self.within(0.9, 2.2),
            _ if short => self.within(0.5, 1.2),
            _ => self.within(1.6, 5.5),
        };
        let far = (to.0 - now.0).hypot(to.1 - now.1);
        self.takes = 0.24 + 0.42 * far;
        (self.glance, self.went) = ([now, to], 0.0);
    }

    fn choose_arms(&mut self) {
        use Arms::*;
        let roll = self.roll();
        let pick = |all: &[(f32, Arms)]| all.iter().find(|a| roll < a.0).map_or(Hang, |a| a.1);
        let next = match self.doing {
            Doing::Nothing => Hang,
            Doing::Wait => pick(&[(0.26, Folded), (0.38, Hips), (0.54, Hip), (0.70, Clasped), (0.8, Chin)]),
            Doing::Lean => pick(&[(0.6, Folded), (0.72, Clasped), (0.8, Chin)]),
            Doing::Speak => Talk,
            Doing::Listen => pick(&[(0.34, Folded), (0.5, Hip), (0.7, Clasped), (0.8, Chin)]),
            Doing::Read => Tap,
            Doing::Drink | Doing::Toast => Mug,
            Doing::Work => Bench,
        };
        self.arms_in = match next {
            Chin => self.within(4.0, 8.0),
            _ => self.within(5.0, 16.0),
        };
        if next != self.arms[1].0 {
            self.arms = [self.arms[1], (next, 0.0)];
        }
    }

    fn talk(&mut self, dt: f32) {
        self.says_in -= dt;
        self.nod = (self.nod - dt).max(0.0);
        if self.says_in <= 0.0 {
            // One beat of talk: a hand goes somewhere new, and rests.
            self.says_in = self.within(0.35, 1.3);
            let both = self.roll() < 0.35;
            let one = usize::from(self.roll() < 0.68);
            // One hand has the mug, so the other talks, now and then.
            let (both, one) = if self.doing == Doing::Toast { (false, usize::from(!both)) } else { (both, one) };
            let quiet = self.doing == Doing::Drink;
            for i in 0..2 {
                let speaks = (both || i == one) && !quiet;
                self.says[i].much.want = if speaks { self.within(0.7, 1.0) } else if self.roll() < 0.5 || quiet { 0.0 } else { self.says[i].much.want };
                if speaks {
                    self.says[i].x.want = self.within(-0.07, 0.09);
                    self.says[i].y.want = self.within(-0.04, 0.13);
                    self.says[i].z.want = self.within(-0.08, 0.06);
                }
            }
            if self.roll() < 0.3 {
                self.nod = 0.9;
            }
        }
        for s in &mut self.says {
            for axis in [&mut s.x, &mut s.y, &mut s.z] {
                axis.step(70.0, 12.0, dt);
            }
            s.much.step(22.0, 9.4, dt);
        }
    }

    /// Weight on the right leg, -1..1.
    pub fn weight(&self) -> f32 {
        let live = (self.clock * 0.83).sin() * 0.05 + (self.clock * 0.37).sin() * 0.05;
        (self.weight.at * (1.0 - self.lean) + live) * gentle(self.at) * (1.0 - 0.75 * self.calm)
    }

    /// The same for somebody sitting: over to one side of the seat, then the other.
    pub fn loll(&self) -> f32 {
        self.weight.at * (1.0 - 0.85 * self.calm)
    }

    /// Where the eyes went by themselves: left and up.
    pub fn glance(&self) -> (f32, f32) {
        let u = gentle(self.went);
        let [a, b] = self.glance;
        // The eyes never rest quite still on a thing.
        let live = if self.doing == Doing::Nothing { 0.0 } else { 0.012 };
        let w = |r: f32| (self.clock * r).sin() * live;
        (a.0 + (b.0 - a.0) * u + w(1.3), a.1 + (b.1 - a.1) * u + w(0.9) + self.nodding())
    }

    /// Down and up again, twice.
    fn nodding(&self) -> f32 {
        match self.doing {
            Doing::Speak | Doing::Toast | Doing::Listen => {
                let t = self.nod / 0.9;
                -0.09 * (t * TAU).sin().powi(2) * ramp(0.0, 0.2, t)
            }
            _ => 0.0,
        }
    }

    /// The head goes down to what the hands are doing.
    pub fn down(&self) -> f32 {
        -0.42 * self.share(Arms::Tap) - 0.55 * self.share(Arms::Bench)
    }

    /// Ribs out, 0..1 and back.
    pub fn breath(&self) -> f32 {
        // In is quicker than out.
        (self.breath + 0.35 * self.breath.sin()).sin() * (1.0 + 1.3 * self.puffed)
    }

    pub fn leaning(&self) -> f32 {
        gentle(self.lean)
    }

    /// Wants the slate in front of the eyes.
    pub fn reads(&self) -> bool {
        self.doing == Doing::Read
    }

    /// The mug is at the lips, 0..1, and how far it is tipped.
    pub fn sip(&self) -> (f32, f32) {
        let t = self.sip.max(0.0);
        (ramp(0.0, 0.9, t) * ramp(3.3, 2.3, t), ramp(0.8, 1.4, t) * ramp(2.5, 2.0, t))
    }

    /// Slow circles for hands at work: where each is from its usual place.
    pub fn busy(&self, i: usize) -> Vec3 {
        let t = self.clock + i as f32 * 1.9;
        let burst = ramp(-0.2, 0.5, (t * 0.7).sin());
        Vec3::new(0.05 * (t * 0.9).sin(), 0.02 * (t * 5.3).sin().max(0.0) * burst, 0.05 * (t * 1.3).cos())
    }

    /// A finger on a screen: how far off it is.
    pub fn tap(&self) -> (Vec3, f32) {
        let t = self.clock;
        let burst = ramp(-0.1, 0.4, (t * 0.55).sin());
        let at = Vec3::new(0.03 * (t * 1.7).sin(), 0.03 * (t * 1.1).cos(), 0.0);
        (at, 0.012 + 0.02 * (1.0 - (t * 6.1).sin().max(0.0) * burst))
    }

    /// How much the arms are at this.
    pub fn share(&self, of: Arms) -> f32 {
        self.arms.iter().map(|a| if a.0 == of { gentle(a.1) } else { 0.0 }).fold(0.0, f32::max)
    }

    /// Where an elbow points in the chest's axes, and how surely. `side`: -1 left, 1 right.
    pub fn elbow(&self, i: usize, side: f32) -> Option<(Vec3, f32)> {
        let mut out: Option<(Vec3, f32)> = None;
        for (arms, w) in self.arms {
            let way = match arms {
                Arms::Hips => Vec3::new(side, -0.1, 0.45),
                Arms::Hip if i == self.handed => Vec3::new(side, -0.1, 0.45),
                Arms::Folded => Vec3::new(side * 0.8, -0.8, 0.1),
                Arms::Chin if i == 1 => Vec3::new(0.25, -1.0, -0.2),
                Arms::Chin => Vec3::new(side * 0.8, -0.8, 0.1),
                Arms::Mug if i == 1 => Vec3::new(0.7, -0.7, 0.1),
                _ => continue,
            };
            let w = gentle(w);
            out = Some(out.map_or((way, w), |(was, k)| (was.lerp(way, w), k.max(w))));
        }
        out
    }
}
