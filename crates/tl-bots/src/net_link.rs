//! A bot on a real server, over the same connection as the game's client.

use crate::{link::{Incoming, Link}, pilot::Pilot};
use tl_core::{msg::{Action, InputFrame}, Tick, TICK_DT};
use tl_net::{Client, ClientEvent, ConnectOptions, InputClock, NetError};

pub struct NetLink {
    client: Client,
    clock: Option<InputClock>,
    tick: Tick,
    /// Set by a drop or a new connection, until the bot has noticed.
    news: bool,
    inbox: Vec<Incoming>,
    last: u32,
    /// Requests from before a drop are still answered, but a bot starts afresh.
    old: u32,
    pub joins: u32,
    pub ended: Option<String>,
}

impl NetLink {
    pub fn new(options: ConnectOptions) -> Result<Self, NetError> {
        let client = Client::connect(options)?;
        Ok(Self { client, clock: None, tick: Tick(0), news: true, inbox: vec![], last: 0, old: 0, joins: 0, ended: None })
    }

    fn listen(&mut self) {
        while let Some(e) = self.client.poll() {
            match e {
                ClientEvent::Connected { tick, rtt, .. } => {
                    self.clock = Some(InputClock::new(tick, rtt.as_secs_f64()));
                    self.start_again();
                    self.joins += 1;
                }
                ClientEvent::Lost => {
                    self.clock = None;
                    self.start_again();
                }
                ClientEvent::Ended(why) => {
                    self.clock = None;
                    self.ended = Some(format!("{why:?}"));
                }
                ClientEvent::Message(m) => self.inbox.push(Incoming::Msg(m)),
                ClientEvent::Snapshot { snap, margin, .. } => {
                    if let Some(c) = &mut self.clock {
                        c.feedback(snap.tick, margin);
                    }
                    self.inbox.push(Incoming::Snapshot(snap));
                }
            }
        }
    }

    fn start_again(&mut self) {
        self.inbox.clear();
        (self.news, self.old) = (true, self.last);
    }
}

impl Link for NetLink {
    fn connected(&self) -> bool {
        self.clock.is_some() && !self.news
    }
    fn connect(&mut self) {
        // The client reconnects by itself.
        self.news = false;
    }
    fn send_input(&mut self, input: InputFrame) {
        self.client.send_input(InputFrame { tick: self.tick, ..input });
    }
    fn request(&mut self, action: Action) -> u32 {
        // With 64 unanswered it is not sent, and the bot reports that no answer came.
        self.last = self.client.request(action).unwrap_or(u32::MAX);
        self.last
    }
    fn poll(&mut self) -> Vec<Incoming> {
        let old = self.old;
        let answers_old = |m: &Incoming| matches!(m, Incoming::Msg(tl_core::msg::ToClient::Reply { seq, .. }) if *seq <= old);
        std::mem::take(&mut self.inbox).into_iter().filter(|m| !answers_old(m)).collect()
    }
}

/// A bot playing the first delivery on a real server.
pub struct NetBot {
    pub link: NetLink,
    pub pilot: Pilot,
    now: u64,
}

impl NetBot {
    pub fn new(options: ConnectOptions) -> Result<Self, NetError> {
        Ok(Self { link: NetLink::new(options)?, pilot: Pilot::default(), now: 0 })
    }
    /// Call often, with the seconds since the last call.
    pub fn frame(&mut self, dt: f64) {
        self.link.listen();
        let ticks: Vec<Tick> = self.link.clock.as_mut().map(|c| c.advance(dt).collect()).unwrap_or_default();
        if !self.link.connected() {
            self.pilot.step(self.now, &mut self.link);
            return;
        }
        for t in ticks {
            self.now += 1;
            self.link.tick = t;
            self.pilot.step(self.now, &mut self.link);
        }
    }
    pub fn seconds(&self) -> f64 {
        self.now as f64 * TICK_DT
    }
}
