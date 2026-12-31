//! Runs bots against the stand-in, with a bad line and a server that can be killed.

use crate::{
    bot::Bot,
    books,
    link::{Incoming, Link},
    sim_link::{Quality, Rng, Wire},
    stand_in::{Bug, CrashAt, Disk, Server, PAY},
};
use tl_core::{msg::{Action, InputFrame, Request}, TICK_HZ};

#[derive(Clone, Copy, Debug)]
pub struct Scenario {
    pub players: usize,
    /// One after another, on one server.
    pub deliveries_each: u64,
    pub line: Quality,
    /// Average seconds between cuts of each player's line. 0 is never.
    pub cut_every_s: f64,
    pub crash_at: Option<CrashAt>,
    /// Pull the plug at this tick, between saves.
    pub kill_tick: Option<u64>,
    pub bug: Bug,
    pub seed: u64,
}

impl Default for Scenario {
    fn default() -> Self {
        Self { players: 1, deliveries_each: 1, line: Quality::GOOD, cut_every_s: 0.0, crash_at: None, kill_tick: None, bug: Bug::None, seed: 1 }
    }
}

#[derive(Debug, Default)]
pub struct Report {
    pub deliveries: u64,
    /// Game time.
    pub seconds: f64,
    pub cuts: u32,
    pub crashes: u32,
    pub saves: u64,
    pub refusals: u32,
    pub faults: Vec<String>,
}

/// Longest a delivery and the trip back may take, in game seconds, on any line tested.
const LIMIT_S: u64 = 1500;

struct End<'a> {
    now: u64,
    wire: &'a mut Wire,
    seq: &'a mut u32,
    joined: &'a mut bool,
}

impl Link for End<'_> {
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

pub fn run(s: &Scenario) -> Report {
    let mut disk = Disk::new(s.players, s.bug);
    disk.crash_at = s.crash_at;
    let mut server = Server::start(&disk, 1);
    let mut rng = Rng(s.seed);
    let mut wires: Vec<Wire> = (0..s.players).map(|_| Wire::new(s.line, rng.bits())).collect();
    let mut seqs = vec![0; s.players];
    let mut bots: Vec<Bot> = (0..s.players).map(|i| Bot::new(i, s.deliveries_each)).collect();
    let mut report = Report::default();
    let mut back_at = 0;
    let limit = LIMIT_S * TICK_HZ as u64 * s.deliveries_each;
    let mut now = 0;
    while now < limit && !bots.iter().all(Bot::finished) {
        now += 1;
        if now < back_at {
            continue;
        }
        for (slot, bot) in bots.iter_mut().enumerate() {
            let mut joined = false;
            bot.step(now, &mut End { now, wire: &mut wires[slot], seq: &mut seqs[slot], joined: &mut joined });
            if joined {
                server.join(slot, &disk);
            }
        }
        let inbox = wires.iter_mut().map(|w| w.at_server(now)).collect();
        let died = server.step(now, inbox, &mut disk).is_err() || s.kill_tick == Some(now);
        for (slot, m) in server.take_output() {
            if wires[slot].up {
                wires[slot].to_client(now, m);
            }
        }
        if died {
            report.crashes += 1;
            report.faults.extend(check(&disk, "after the crash"));
            back_at = now + 2 * TICK_HZ as u64;
            server = Server::start(&disk, back_at);
            wires.iter_mut().for_each(Wire::cut);
        }
        for w in &mut wires {
            if s.cut_every_s > 0.0 && w.up && rng.unit() < 1.0 / (s.cut_every_s * TICK_HZ as f64) {
                w.cut();
                report.cuts += 1;
            }
        }
    }
    report.seconds = now as f64 / TICK_HZ as f64;
    report.saves = disk.saves;
    report.faults.extend(check(&disk, "at the end"));
    for (slot, bot) in bots.iter().enumerate() {
        report.refusals += bot.refusals.values().sum::<u32>();
        report.faults.extend(bot.faults.iter().map(|f| format!("bot {slot}: {f}")));
        if !bot.finished() {
            report.faults.push(format!(
                "bot {slot}: stuck {} at {:?} after {} of {} deliveries; refusals {:?}",
                bot.doing, bot.position(), bot.done, s.deliveries_each, bot.refusals
            ));
        }
        let (done, paid) = (disk.jobs_done(slot) as u64, disk.balance(slot));
        report.deliveries += done;
        if paid != done as i64 * PAY {
            report.faults.push(format!("bot {slot}: has {paid} credits for {done} deliveries at {PAY}"));
        }
    }
    report
}

fn check(disk: &Disk, when: &str) -> Vec<String> {
    let (books, expected) = disk.books();
    books::faults(&books, &expected).into_iter().map(|f| format!("{when}: {f}")).collect()
}
