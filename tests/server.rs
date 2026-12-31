//! Bots on the real server's game (`tl_server::game::Game`), over a simulated bad line. The server
//! runs in this process and faster than life, so there is no real network and no save file:
//! `crates/tl-server/tests/online.rs` covers those.
//!
//! Each bot plays the whole first delivery: starts in the flat, walks to its crate, straps it in, flies to Vantry and
//! carries it to the clinic. Nothing is moved by hand.

use std::{collections::HashMap, path::Path};
use tl_bots::{link::Incoming, pilot::{Pilot, Stage}, sim_link::{Quality, Rng, SimLink, Wire}};
use tl_core::{msg::*, AccountId, TxId};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::{derive_id, MemoryStorage, Place};
use tl_server::game::{Game, Start};

#[derive(Clone, Copy, Debug)]
struct Case {
    players: usize,
    line: Quality,
    cut_every_s: f64,
    /// Kill the server without a last save, this often.
    kill_every_s: Option<u64>,
    seed: u64,
}

const BAD: Quality = Quality { delay_ms: 150.0, jitter_ms: 30.0, loss: 0.03 };
const WORSE: Quality = Quality { delay_ms: 200.0, jitter_ms: 60.0, loss: 0.05 };

fn open(disk: &MemoryStorage) -> Game<MemoryStorage> {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut game = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_800_000_000).unwrap();
    game.start = Start::Flat;
    game
}
fn audit(disk: &MemoryStorage) -> Result<(), String> {
    tl_ledger::Ledger::open(disk.clone()).unwrap().audit().map(|_| ())
}
fn account(slot: usize) -> AccountId {
    AccountId(1000 + slot as u128)
}

fn play(c: Case) -> Vec<String> {
    let disk = MemoryStorage::new();
    let mut game = open(&disk);
    let mut rng = Rng(c.seed);
    let mut wires: Vec<Wire> = (0..c.players).map(|_| Wire::new(c.line, rng.bits())).collect();
    let mut seqs = vec![0; c.players];
    let mut pilots: Vec<Pilot> = (0..c.players).map(|_| Pilot::default()).collect();
    let nothing = InputFrame { tick: tl_core::Tick(0), control: Control::None };
    let mut held = vec![nothing.clone(); c.players];
    let mut faults = vec![];
    let mut now = 0;
    while now < 30 * 3600 && !pilots.iter().all(|p| p.stage == Stage::Paid) {
        now += 1;
        if c.kill_every_s.is_some_and(|s| now % (s * 30) == 0) {
            game = open(&disk);
            if let Err(e) = audit(&disk) {
                faults.push(format!("after a kill: {e}"));
            }
            wires.iter_mut().for_each(Wire::cut);
        }
        for slot in 0..c.players {
            let mut joined = false;
            let was_up = wires[slot].up;
            pilots[slot].step(now, &mut SimLink { now, wire: &mut wires[slot], seq: &mut seqs[slot], joined: &mut joined });
            if joined && !was_up {
                // What a player did before the line was cut is gone, as it is on the real network.
                held[slot] = nothing.clone();
                game.join(account(slot), &format!("Bot {slot}")).unwrap();
            }
            let (inputs, requests) = wires[slot].at_server(now);
            if let Some(i) = inputs.into_iter().filter(|i| i.tick > held[slot].tick).max_by_key(|i| i.tick) {
                held[slot] = i;
            }
            for r in requests {
                let tx = TxId(derive_id("request", &[account(slot).0, r.seq.into()]));
                let result = game.request(account(slot), tx, r.action);
                wires[slot].to_client(now, Incoming::Msg(ToClient::Reply { seq: r.seq, result }));
            }
        }
        game.step(|who, _| {
            let i = &held[(who.0 - 1000) as usize];
            if i.tick.0 + 30 > now { i.control.clone() } else { Control::None }
        });
        for (who, m) in game.take_out() {
            let w = &mut wires[(who.0 - 1000) as usize];
            if w.up {
                w.to_client(now, Incoming::Msg(m));
            }
        }
        for (slot, w) in wires.iter_mut().enumerate() {
            if now % 2 == 0 && w.up {
                if let Some((snap, _)) = game.snapshot(account(slot)) {
                    w.to_client(now, Incoming::Snapshot(snap));
                }
            }
            if c.cut_every_s > 0.0 && w.up && rng.unit() < 1.0 / (c.cut_every_s * 30.0) {
                w.cut();
                game.leave(account(slot));
            }
        }
    }
    let content = game.jobs().content().new_player.clone();
    let pay = game.jobs().content().jobs["first_delivery"].pay;
    println!("{:.0} s, {} saves, refused {:?}", f64::from(now as u32) / 30.0, disk.commits(), pilots.iter().map(|p| &p.refusals).collect::<Vec<_>>());
    for (slot, p) in pilots.iter().enumerate() {
        faults.extend(p.faults.iter().map(|f| format!("bot {slot}: {f}")));
        let item = game.jobs().player(account(slot)).unwrap().first_ship;
        let ship = game.ship(item).unwrap().1;
        if p.stage != Stage::Paid {
            let at = p.position();
            faults.push(format!("bot {slot}: stuck {:?}, job step {:?}, at {at:?}, ship {:?}; refused {:?}", p.stage, p.job_stage, ship.pose, p.refusals));
            continue;
        }
        if ship.hull < 1.0 {
            faults.push(format!("bot {slot}: hull {:.2}", ship.hull));
        }
        let place = game.jobs().ledger().holder(item).map(|h| h.place.clone());
        if place != Some(Place::Site("vantry.pad".into())) {
            faults.push(format!("bot {slot}: ship is on the books at {place:?}"));
        }
        let credits = game.jobs().ledger().credits(account(slot));
        let due = content.credits + pay;
        if credits != due {
            faults.push(format!("bot {slot}: has {credits} credits, not {due}"));
        }
    }
    drop(game);
    if let Err(e) = audit(&disk) {
        faults.push(format!("at the end: {e}"));
    }
    faults
}

#[test]
fn four_players_deliver_their_first_crate() {
    assert_eq!(play(Case { players: 4, line: Quality::GOOD, cut_every_s: 0.0, kill_every_s: None, seed: 1 }), Vec::<String>::new());
}

#[test]
fn they_still_deliver_on_a_worse_line_that_keeps_dropping() {
    assert_eq!(play(Case { players: 4, line: WORSE, cut_every_s: 60.0, kill_every_s: None, seed: 2 }), Vec::<String>::new());
}

#[test]
fn they_still_deliver_when_the_server_is_killed_again_and_again() {
    assert_eq!(play(Case { players: 4, line: BAD, cut_every_s: 0.0, kill_every_s: Some(47), seed: 3 }), Vec::<String>::new());
}

/// Everything in an optimised build, and a sample in a debug one, which takes ten times as long.
fn some_of(all: u64) -> std::ops::Range<u64> {
    0..if cfg!(debug_assertions) { 1 } else { all }
}

/// Runs cases on every core and gathers what went wrong.
fn play_all(cases: Vec<Case>) -> Vec<String> {
    let next = std::sync::Mutex::new(cases.into_iter());
    let worker = || {
        let mut faults = vec![];
        loop {
            let Some(c) = next.lock().unwrap().next() else { return faults };
            faults.extend(play(c).into_iter().map(|f| format!("seed {}: {f}", c.seed)));
        }
    };
    std::thread::scope(|s| {
        let all: Vec<_> = (0..std::thread::available_parallelism().map_or(2, |n| n.get())).map(|_| s.spawn(worker)).collect();
        all.into_iter().flat_map(|w| w.join().unwrap()).collect()
    })
}

#[test]
fn new_players_deliver_at_150_ms_and_3_percent_loss() {
    let cases = some_of(25).map(|n| Case { players: 4, line: BAD, cut_every_s: 0.0, kill_every_s: None, seed: 100 + n });
    assert_eq!(play_all(cases.collect()), Vec::<String>::new());
}

#[test]
fn kills_at_other_moments_with_the_line_dropping_too() {
    let cases = some_of(24).map(|n| Case { players: 4, line: BAD, cut_every_s: if n % 2 == 0 { 90.0 } else { 0.0 }, kill_every_s: Some(47 + 7 * n), seed: 200 + n });
    assert_eq!(play_all(cases.collect()), Vec::<String>::new());
}
