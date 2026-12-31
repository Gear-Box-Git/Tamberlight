//! When a person's eyes shut: every few seconds, now and then twice in a row.

const CLOSE: f32 = 0.07;
const HOLD: f32 = 0.04;
const OPEN: f32 = 0.16;

#[derive(Clone, Debug)]
pub struct Blink {
    seed: u32,
    /// Seconds since this blink began; below zero while waiting for it.
    t: f32,
    shut: f32,
}

impl Blink {
    pub fn new(seed: u32) -> Self {
        let mut b = Self {
            seed: seed.wrapping_mul(2_654_435_761) | 1,
            t: 0.0,
            shut: 0.0,
        };
        b.t = -4.0 * b.random();
        b
    }

    /// How far the lids are down, 0 to 1. `out`: they stay down, as whoever it is has passed out or died.
    pub fn step(&mut self, out: bool, dt: f32) -> f32 {
        if out {
            self.t = CLOSE + HOLD;
            self.shut = (self.shut + dt / 0.5).min(1.0);
            return self.shut;
        }
        self.t += dt;
        let t = self.t;
        self.shut = if t < CLOSE {
            (t / CLOSE).max(0.0)
        } else {
            (1.0 - (t - CLOSE - HOLD).max(0.0) / OPEN).max(0.0)
        };
        if t > CLOSE + HOLD + OPEN {
            let again = self.random() < 0.12;
            self.t = -if again {
                0.08
            } else {
                1.5 + 5.0 * self.random()
            };
        }
        self.shut
    }

    fn random(&mut self) -> f32 {
        self.seed ^= self.seed << 13;
        self.seed ^= self.seed >> 17;
        self.seed ^= self.seed << 5;
        (self.seed >> 8) as f32 / (1 << 24) as f32
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn people_blink_every_few_seconds_each_in_their_own_time() {
        let run = |seed| {
            let mut b = Blink::new(seed);
            let shut: Vec<f32> = (0..60 * 60).map(|_| b.step(false, 1.0 / 60.0)).collect();
            assert!(shut.iter().all(|s| (0.0..=1.0).contains(s)));
            let starts: Vec<usize> = (1..shut.len())
                .filter(|&i| shut[i] > 0.0 && shut[i - 1] == 0.0)
                .collect();
            let open = shut.iter().filter(|s| **s == 0.0).count();
            assert!((8..30).contains(&starts.len()), "{} a minute", starts.len());
            assert!(open * 10 > shut.len() * 8);
            assert!(shut.iter().any(|s| *s > 0.95));
            starts
        };
        assert_ne!(run(1), run(2));
    }

    #[test]
    fn eyes_stay_shut_while_out_and_open_again_after() {
        let mut b = Blink::new(3);
        for _ in 0..120 {
            b.step(true, 1.0 / 60.0);
        }
        assert_eq!(b.step(true, 1.0 / 60.0), 1.0);
        for _ in 0..15 {
            b.step(false, 1.0 / 60.0);
        }
        assert_eq!(b.step(false, 1.0 / 60.0), 0.0);
    }
}
