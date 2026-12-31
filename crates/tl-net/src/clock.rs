//! Keeping time with the server without ever asking what time it is.

use std::collections::VecDeque;
use tl_core::{Tick, TICK_HZ};

/// Runs the client's own simulation slightly ahead of the server, so each input arrives just
/// before the server needs it. The server reports how early inputs arrive (`margin`), and the
/// clock runs up to 10% fast or slow to keep the worst recent one near two ticks.
#[derive(Clone, Debug)]
pub struct InputClock {
    time: f64,
    next: u64,
    /// First tick sent since the last jump. Reports from before it are about the old time.
    since_jump: u64,
    speed: f64,
    recent: VecDeque<(u64, i32)>,
}

const WANTED: f64 = 2.0;
/// Further out than this and it is quicker to jump than to drift.
const JUMP: i32 = 20;
/// This many reports in a row of late inputs, and it jumps however small the error. Early inputs
/// only cost a little delay, but late ones are thrown away: the player's controls do nothing.
const LATE: usize = 3;
/// Never run more than this many ticks for one frame, however long the frame took.
const MOST_PER_FRAME: u64 = 8;

impl InputClock {
    /// `tick` is the server's tick when it said hello, `rtt` the round trip in seconds.
    pub fn new(tick: Tick, rtt: f64) -> Self {
        let time = tick.0 as f64 + rtt * TICK_HZ as f64 + WANTED;
        let next = time as u64 + 1;
        Self { time, next, since_jump: next, speed: 1.0, recent: VecDeque::new() }
    }

    /// Call once a frame with the real seconds passed. Simulate and send every tick returned.
    pub fn advance(&mut self, dt: f64) -> impl Iterator<Item = Tick> {
        self.time += dt.max(0.0) * TICK_HZ as f64 * self.speed;
        let until = self.time as u64 + 1;
        let from = self.next.max(until.saturating_sub(MOST_PER_FRAME));
        self.next = self.next.max(until);
        (from..until).map(Tick)
    }

    /// How far between the last simulated tick and the next we are, 0..1, for smooth drawing.
    pub fn fraction(&self) -> f64 {
        self.time.fract()
    }

    /// The tick that `advance` returns next.
    pub fn next(&self) -> Tick {
        Tick(self.next)
    }

    /// Feed in `margin` from each snapshot.
    pub fn feedback(&mut self, server_tick: Tick, margin: i32) {
        // The newest input the server had when it wrote this.
        if (server_tick.0 as i64 + margin as i64) < self.since_jump as i64 {
            return;
        }
        self.recent.push_back((server_tick.0, margin));
        while self.recent.front().is_some_and(|(t, _)| t + (TICK_HZ as u64) < server_tick.0) {
            self.recent.pop_front();
        }
        let worst = self.recent.iter().map(|(_, m)| *m).min().unwrap_or(margin);
        let best = self.recent.iter().map(|(_, m)| *m).max().unwrap_or(margin);
        let ignored = self.recent.len() >= LATE && self.recent.iter().rev().take(LATE).all(|(_, m)| *m < 0);
        if best < -JUMP || worst > JUMP || ignored {
            // Forward jumps skip ticks. Backward ones just pause, so no tick is simulated twice.
            self.time += WANTED - margin as f64;
            self.recent.clear();
            self.speed = 1.0;
            self.since_jump = self.next.max(self.time as u64 + 1);
        } else {
            self.speed = 1.0 + ((WANTED - worst as f64) * 0.015).clamp(-0.1, 0.1);
        }
    }
}

/// Picks the moment at which to draw everyone else: a little in the past, so there is nearly
/// always a snapshot on both sides to blend between. The delay grows on a jittery connection.
#[derive(Clone, Debug, Default)]
pub struct ViewClock {
    time: Option<f64>,
    /// Seconds since the newest snapshot arrived.
    newest: f64,
    jitter: f64,
    since: f64,
}

impl ViewClock {
    pub fn received(&mut self, tick: Tick) {
        let t = tick.0 as f64;
        if self.time.is_none() {
            self.time = Some(t - 4.0);
            self.newest = t;
        } else if t > self.newest {
            let late = (self.since * TICK_HZ as f64 - (t - self.newest)).abs();
            // Quick to grow, slow to shrink.
            self.jitter = if late > self.jitter { self.jitter + (late - self.jitter) * 0.3 } else { self.jitter * 0.99 };
            self.newest = t;
        } else {
            return;
        }
        self.since = 0.0;
    }

    /// Call once a frame; returns the (fractional) tick to draw, never running backwards.
    pub fn advance(&mut self, dt: f64) -> Option<f64> {
        let hz = TICK_HZ as f64;
        self.since += dt;
        let time = self.time.as_mut()?;
        let wanted = self.newest + self.since.min(0.5) * hz - (4.0 + (2.0 * self.jitter).min(12.0));
        let error = wanted - *time;
        if error > hz {
            *time = wanted;
        } else {
            *time += dt * hz * (1.0 + (error * 0.05).clamp(-0.1, 0.1));
        }
        Some(*time)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Plays a whole conversation with delays and returns how many inputs came too late in the
    /// second half, how many ticks passed before they first came in time, and the final margin.
    fn converge(start_error: i64, delay_ticks: u64, jitter: u64) -> (u32, u64, i32) {
        let mut clock = InputClock::new(Tick((1000 + start_error) as u64), 0.0);
        let mut to_server: Vec<(u64, u64)> = vec![];
        let mut to_client: Vec<(u64, u64, i32)> = vec![];
        let (mut newest, mut late, mut margin, mut in_time) = (0u64, 0, 0, None);
        for now in 1000u64..3000 {
            let wobble = (now * 7919 % 13) % (jitter + 1);
            for t in clock.advance(1.0 / 30.0) {
                to_server.push((now + delay_ticks + wobble, t.0));
            }
            to_server.retain(|(at, t)| {
                if *at <= now {
                    newest = newest.max(*t);
                }
                *at > now
            });
            margin = (newest as i64 - now as i64) as i32;
            if margin >= 0 {
                in_time.get_or_insert(now - 1000);
            }
            if now > 2000 && margin < 0 {
                late += 1;
            }
            if now % 2 == 0 {
                to_client.push((now + delay_ticks + wobble, now, margin));
            }
            to_client.retain(|(at, t, m)| {
                if *at <= now {
                    clock.feedback(Tick(*t), *m);
                }
                *at > now
            });
        }
        (late, in_time.unwrap_or(u64::MAX), margin)
    }

    #[test]
    fn inputs_arrive_just_in_time_from_any_start() {
        for (start, delay, jitter) in [(0, 1, 0), (0, 5, 2), (-15, 5, 0), (12, 3, 3), (-300, 4, 1), (300, 4, 1)] {
            let (late, _, margin) = converge(start, delay, jitter);
            assert!(late <= 2, "start {start} delay {delay} jitter {jitter}: {late} late");
            assert!((0..=9).contains(&margin), "start {start} delay {delay}: margin {margin}");
        }
    }

    /// Drifting alone once left a player's controls dead for over two seconds after joining.
    #[test]
    fn controls_work_within_a_second_of_a_late_start() {
        for start in [-5, -10, -15, -19, -25] {
            for (delay, jitter) in [(1, 0), (3, 1), (5, 2)] {
                let (_, in_time, _) = converge(start, delay, jitter);
                assert!(in_time < TICK_HZ as u64, "start {start} delay {delay}: {in_time} ticks");
            }
        }
    }

    #[test]
    fn no_tick_is_repeated_and_a_long_frame_is_capped() {
        let mut clock = InputClock::new(Tick(10), 0.1);
        let mut last = 0;
        for i in 0..500 {
            if i % 50 == 0 {
                clock.feedback(Tick(i), 60);
            }
            for t in clock.advance(if i == 100 { 4.0 } else { 0.016 }) {
                assert!(t.0 > last);
                last = t.0;
            }
        }
        assert!(clock.advance(10.0).count() <= 8);
    }

    #[test]
    fn view_time_never_goes_back() {
        let mut view = ViewClock::default();
        assert_eq!(view.advance(0.1), None);
        let mut last = f64::MIN;
        for frame in 0..2000u64 {
            if frame % 4 == 0 && !(600..700).contains(&frame) {
                view.received(Tick(frame / 2));
            }
            let t = view.advance(1.0 / 60.0).unwrap_or(last);
            assert!(t >= last);
            last = t;
        }
        assert!((990.0..=999.0).contains(&last), "{last}");
    }
}
