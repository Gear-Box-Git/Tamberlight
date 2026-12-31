//! A bad line in memory, with a seed, so a failure can be replayed exactly.

use crate::link::{Incoming, Link};
use tl_core::{msg::{Action, InputFrame, Request}, TICK_HZ};

/// SplitMix64.
#[derive(Clone, Debug)]
pub struct Rng(pub u64);

impl Rng {
    pub fn bits(&mut self) -> u64 {
        self.0 = self.0.wrapping_add(0x9e37_79b9_7f4a_7c15);
        let mut z = self.0;
        z = (z ^ (z >> 30)).wrapping_mul(0xbf58_476d_1ce4_e5b9);
        z = (z ^ (z >> 27)).wrapping_mul(0x94d0_49bb_1331_11eb);
        z ^ (z >> 31)
    }
    /// 0..1
    pub fn unit(&mut self) -> f64 {
        (self.bits() >> 11) as f64 / (1u64 << 53) as f64
    }
}

#[derive(Clone, Copy, Debug)]
pub struct Quality {
    /// Each way, so the round trip is twice this.
    pub delay_ms: f64,
    /// Extra random delay, which also reorders datagrams.
    pub jitter_ms: f64,
    /// 0..1, each way.
    pub loss: f64,
}

impl Quality {
    pub const GOOD: Self = Self { delay_ms: 10.0, jitter_ms: 2.0, loss: 0.0 };
}

struct Pipe<T> {
    queue: Vec<(u64, T)>,
    reliable: bool,
    last_due: u64,
}

impl<T: Clone> Pipe<T> {
    fn new(reliable: bool) -> Self {
        Self { queue: Vec::new(), reliable, last_due: 0 }
    }
    fn send(&mut self, now: u64, item: T, q: &Quality, rng: &mut Rng) {
        let ticks = |ms: f64| (ms * TICK_HZ as f64 / 1000.0).ceil() as u64;
        let mut due = now + ticks(q.delay_ms + q.jitter_ms * rng.unit()).max(1);
        if self.reliable {
            // Each lost copy costs a round trip and a bit before the next, and holds up all behind it.
            while rng.unit() < q.loss {
                due += ticks(2.5 * q.delay_ms) + 1;
            }
            due = due.max(self.last_due);
            self.last_due = due;
        } else {
            if rng.unit() < q.loss {
                return;
            }
            if rng.unit() < 0.01 {
                self.queue.push((due + 2, item.clone()));
            }
        }
        self.queue.push((due, item));
    }
    fn receive(&mut self, now: u64) -> Vec<T> {
        let mut out: Vec<(u64, T)> = self.queue.extract_if(.., |(due, _)| *due <= now).collect();
        out.sort_by_key(|(due, _)| *due); // stable, so equal times keep their order
        out.into_iter().map(|(_, item)| item).collect()
    }
}

/// Both directions of one player's connection.
pub struct Wire {
    pub quality: Quality,
    pub up: bool,
    rng: Rng,
    inputs: Pipe<InputFrame>,
    requests: Pipe<Request>,
    snapshots: Pipe<Incoming>,
    messages: Pipe<Incoming>,
}

impl Wire {
    pub fn new(quality: Quality, seed: u64) -> Self {
        Self {
            quality,
            up: false,
            rng: Rng(seed),
            inputs: Pipe::new(false),
            requests: Pipe::new(true),
            snapshots: Pipe::new(false),
            messages: Pipe::new(true),
        }
    }
    /// Everything on the way is lost.
    pub fn cut(&mut self) {
        let rng = self.rng.clone();
        *self = Self { rng, ..Self::new(self.quality, 0) };
    }
    pub fn send_input(&mut self, now: u64, input: InputFrame) {
        self.inputs.send(now, input, &self.quality, &mut self.rng);
    }
    pub fn send_request(&mut self, now: u64, request: Request) {
        self.requests.send(now, request, &self.quality, &mut self.rng);
    }
    pub fn to_client(&mut self, now: u64, item: Incoming) {
        let pipe = if matches!(item, Incoming::Snapshot(_)) { &mut self.snapshots } else { &mut self.messages };
        pipe.send(now, item, &self.quality, &mut self.rng);
    }
    pub fn at_server(&mut self, now: u64) -> (Vec<InputFrame>, Vec<Request>) {
        (self.inputs.receive(now), self.requests.receive(now))
    }
    pub fn at_client(&mut self, now: u64) -> Vec<Incoming> {
        let mut all = self.messages.receive(now);
        all.extend(self.snapshots.receive(now));
        all
    }
}

/// The player's end of a [`Wire`], for one tick.
pub struct SimLink<'a> {
    pub now: u64,
    pub wire: &'a mut Wire,
    pub seq: &'a mut u32,
    /// Set when the player connects, so that the server can be told.
    pub joined: &'a mut bool,
}

impl Link for SimLink<'_> {
    fn connected(&self) -> bool {
        self.wire.up
    }
    fn connect(&mut self) {
        self.wire.up = true;
        *self.joined = true;
    }
    fn send_input(&mut self, input: InputFrame) {
        self.wire.send_input(self.now, input);
    }
    fn request(&mut self, action: Action) -> u32 {
        *self.seq += 1;
        self.wire.send_request(self.now, Request { seq: *self.seq, action });
        *self.seq
    }
    fn poll(&mut self) -> Vec<Incoming> {
        self.wire.at_client(self.now)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn requests_arrive_once_in_order_and_inputs_do_get_lost() {
        let mut wire = Wire::new(Quality { delay_ms: 150.0, jitter_ms: 60.0, loss: 0.2 }, 1);
        let (mut inputs, mut requests) = (0, Vec::new());
        for now in 0..2000 {
            if now < 1000 {
                wire.send_input(now, InputFrame { tick: tl_core::Tick(now), control: tl_core::msg::Control::None });
                wire.send_request(now, Request { seq: now as u32, action: tl_core::msg::Action::LeaveSeat });
            }
            let (i, r) = wire.at_server(now);
            assert!(now >= 5 || r.is_empty(), "nothing arrives before 150 ms");
            inputs += i.len();
            requests.extend(r.iter().map(|r| r.seq));
        }
        assert!((750..870).contains(&inputs), "{inputs} of 1000 at 20% loss");
        assert_eq!(requests, (0..1000).collect::<Vec<_>>());
    }
}
