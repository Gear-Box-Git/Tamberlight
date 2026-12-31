//! Runs bots against the stand-in, with a bad line and a server that can be killed.

use crate::{
    bot::{Bot, Habit},
    link::{Incoming, Link},
    sim_link::{Quality, Rng, Wire},
    stand_in::{account, Bug, Server},
};
use std::{path::Path, sync::{Arc, LazyLock}};
use tl_core::{msg::{Action, InputFrame, Request}, TICK_HZ};
use tl_jobs::Content;
use tl_ledger::{Fault, MemoryStorage};

static CONTENT: LazyLock<Arc<Content>> = LazyLock::new(|| {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    Arc::new(Content::load(&data).expect("the repository's data loads"))
});

#[derive(Clone, Copy, Debug)]
pub struct Scenario {
    pub players: usize,
    /// Jobs each player does, one after another. The first is the guided delivery.
    pub jobs_each: u64,
    pub habit: Habit,
    pub line: Quality,
    /// Average seconds between cuts of each player's line. 0 is never.
    pub cut_every_s: f64,
    /// The disk fails at the n-th save. After every fault but `LostReply` the server restarts.
    pub disk_fault: Option<(u64, Fault)>,
    /// Pull the plug at this tick, between saves.
    pub kill_tick: Option<u64>,
    pub bug: Bug,
    pub seed: u64,
}

impl Default for Scenario {
    fn default() -> Self {
        Self { players: 1, jobs_each: 1, habit: Habit::DoesAsTold, line: Quality::GOOD, cut_every_s: 0.0, disk_fault: None, kill_tick: None, bug: Bug::None, seed: 1 }
    }
}

#[derive(Debug, Default)]
pub struct Report {
    pub jobs: u64,
    /// Game time.
    pub seconds: f64,
    pub cuts: u32,
    pub crashes: u32,
    pub saves: u64,
    pub refusals: u32,
    pub faults: Vec<String>,
}

/// Longest a job and the trip back may take, in game seconds, on any line tested.
const LIMIT_S: u64 = 3600;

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
    let disk = MemoryStorage::new();
    if let Some((n, fault)) = s.disk_fault {
        disk.fail_after(n, fault);
    }
    let start = |now| Server::start(&disk, &CONTENT, s.players, s.bug, now).ok();
    // None while it is down.
    let mut server = start(1);
    let mut rng = Rng(s.seed);
    let mut wires: Vec<Wire> = (0..s.players).map(|_| Wire::new(s.line, rng.bits())).collect();
    let mut seqs = vec![0; s.players];
    let mut bots: Vec<Bot> = (0..s.players).map(|i| Bot::new(i, CONTENT.clone(), s.habit)).collect();
    let mut report = Report::default();
    let limit = LIMIT_S * TICK_HZ as u64 * s.jobs_each;
    let (mut now, mut back_at, mut stop_at) = (0, 0, limit);
    while now < stop_at {
        now += 1;
        let Some(live) = &mut server else {
            if back_at == 0 {
                report.crashes += 1;
                back_at = now + 2 * TICK_HZ as u64;
                wires.iter_mut().for_each(Wire::cut);
            }
            if now == back_at {
                back_at = 0;
                disk.restart();
                server = start(now);
                if let Some(s) = &mut server {
                    audit(s, "after the crash", &mut report);
                }
            }
            continue;
        };
        for (slot, bot) in bots.iter_mut().enumerate() {
            let mut joined = false;
            bot.step(now, &mut End { now, wire: &mut wires[slot], seq: &mut seqs[slot], joined: &mut joined });
            if joined {
                live.join(slot);
            }
            bot.finished = jobs_done(live, slot) >= s.jobs_each;
        }
        let inbox = wires.iter_mut().map(|w| w.at_server(now)).collect();
        let died = live.step(now, inbox).is_err() || s.kill_tick == Some(now);
        for (slot, m) in live.take_output() {
            if wires[slot].up {
                wires[slot].to_client(now, m);
            }
        }
        if died {
            server = None;
            stop_at = limit;
            continue;
        }
        let finished = bots.iter().all(|b| b.finished);
        for w in &mut wires {
            if !finished && s.cut_every_s > 0.0 && w.up && rng.unit() < 1.0 / (s.cut_every_s * TICK_HZ as f64) {
                w.cut();
                report.cuts += 1;
            }
        }
        if finished && stop_at == limit {
            stop_at = now + 5 * TICK_HZ as u64; // let the last messages arrive
        }
    }
    report.seconds = now as f64 / TICK_HZ as f64;
    report.saves = disk.commits();
    let Some(server) = &mut server else {
        report.faults.push("the server is down at the end".into());
        return report;
    };
    audit(server, "at the end", &mut report);
    for (slot, bot) in bots.iter().enumerate() {
        report.refusals += bot.refusals.values().sum::<u32>();
        report.faults.extend(bot.faults.iter().map(|f| format!("bot {slot}: {f}")));
        let done = jobs_done(server, slot);
        report.jobs += done;
        if !bot.finished {
            report.faults.push(format!(
                "bot {slot}: stuck {} at {:?} after {done} of {} jobs; refusals {:?}",
                bot.doing, bot.position(), s.jobs_each, bot.refusals
            ));
        }
        let paid = server.jobs.ledger().credits(account(slot));
        let player = server.jobs.player(account(slot)).expect("set up at the start");
        let earned: i64 = player.done.iter().map(|(job, n)| CONTENT.jobs[job].pay * i64::from(*n)).sum();
        let due = CONTENT.new_player.credits + earned;
        if bot.finished && paid != due {
            report.faults.push(format!("bot {slot}: has {paid} credits where its jobs come to {due}"));
        }
        if bot.finished && bot.balance() != paid {
            report.faults.push(format!("bot {slot}: is shown {} credits but has {paid}", bot.balance()));
        }
    }
    report
}

fn jobs_done(server: &Server, slot: usize) -> u64 {
    server.jobs.player(account(slot)).map_or(0, |p| p.done.values().map(|n| u64::from(*n)).sum())
}

fn audit(server: &mut Server, when: &str, report: &mut Report) {
    if let Err(e) = server.jobs.ledger_mut().audit() {
        report.faults.push(format!("{when}: {e}"));
    }
}
