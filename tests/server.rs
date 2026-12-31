//! Bots on the real server's game (`tl_server::game::Game`), over a simulated bad line. The server
//! runs in this process and faster than life, so there is no real network and no save file:
//! `crates/tl-server/tests/online.rs` covers those.
//!
//! They play the first delivery from waking up in the flat to being paid at the clinic.

use std::{collections::HashMap, path::Path};
use tl_bots::{link::Incoming, courier::Courier, sim_link::{Quality, Rng, SimLink, Wire}};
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

fn open(disk: &MemoryStorage, start: Start) -> Game<MemoryStorage> {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut game = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_800_000_000).unwrap();
    game.start = start;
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
    let mut game = open(&disk, Start::Flat);
    let mut rng = Rng(c.seed);
    let mut wires: Vec<Wire> = (0..c.players).map(|_| Wire::new(c.line, rng.bits())).collect();
    let mut seqs = vec![0; c.players];
    let mut bots: Vec<Courier> = (0..c.players as u64).map(Courier::new).collect();
    let mut held: Vec<InputFrame> = vec![InputFrame { tick: tl_core::Tick(0), control: Control::None }; c.players];
    let mut faults = vec![];
    let mut now = 0;
    while now < 30 * 2400 && !bots.iter().all(|b| b.done) {
        now += 1;
        if c.kill_every_s.is_some_and(|s| now % (s * 30) == 0) {
            game = open(&disk, Start::Flat);
            if let Err(e) = audit(&disk) {
                faults.push(format!("after a kill: {e}"));
            }
            wires.iter_mut().for_each(Wire::cut);
        }
        for slot in 0..c.players {
            let mut joined = false;
            let was_up = wires[slot].up;
            bots[slot].step(now, &mut SimLink { now, wire: &mut wires[slot], seq: &mut seqs[slot], joined: &mut joined });
            if joined && !was_up {
                // The server forgets the inputs of a connection that is gone.
                held[slot].control = Control::None;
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
    let (pay, steps) = (game.jobs().content().jobs["first_delivery"].pay, &game.jobs().content().jobs["first_delivery"].steps);
    println!("{:.0} s, {} saves, stages {:?} of {}", f64::from(now as u32) / 30.0, disk.commits(), bots.iter().map(|b| b.pilot.job_stage).collect::<Vec<_>>(), steps.len());
    for (slot, b) in bots.iter().enumerate() {
        faults.extend(b.pilot.faults.iter().map(|f| format!("bot {slot}: {f}")));
        let item = game.jobs().player(account(slot)).unwrap().first_ship;
        let ship = game.ship(item).unwrap().1;
        if !b.done {
            faults.push(format!("bot {slot}: stuck {}; last refused {:?}", b.state(), b.pilot.refusals.iter().rev().take(3).collect::<Vec<_>>()));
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
        if credits != content.credits + pay {
            faults.push(format!("bot {slot}: has {credits} credits, not {}", content.credits + pay));
        }
    }
    drop(game);
    if let Err(e) = audit(&disk) {
        faults.push(format!("at the end: {e}"));
    }
    faults
}

#[test]
fn four_players_each_deliver_a_crate_and_are_paid() {
    for line in [Quality::GOOD, BAD] {
        assert_eq!(play(Case { players: 4, line, cut_every_s: 0.0, kill_every_s: None, seed: 1 }), Vec::<String>::new());
    }
}

#[test]
fn they_still_deliver_on_a_worse_line_that_keeps_dropping() {
    assert_eq!(play(Case { players: 4, line: WORSE, cut_every_s: 60.0, kill_every_s: None, seed: 2 }), Vec::<String>::new());
}

#[test]
fn they_still_deliver_when_the_server_is_killed_again_and_again() {
    assert_eq!(play(Case { players: 4, line: BAD, cut_every_s: 0.0, kill_every_s: Some(47), seed: 3 }), Vec::<String>::new());
}

/// The milestone's own test. Takes about ten minutes, so it is for the nightly run:
/// `cargo test -p tl-bots --test server -- --ignored`
#[test]
#[ignore = "takes about ten minutes"]
fn a_hundred_deliveries_in_a_row() {
    let next = std::sync::atomic::AtomicU64::new(0);
    let failed = std::sync::Mutex::new(vec![]);
    std::thread::scope(|s| {
        for _ in 0..std::thread::available_parallelism().map_or(2, |n| n.get()) {
            s.spawn(|| loop {
                let seed = next.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                if seed >= 100 {
                    break;
                }
                let c = Case { players: 1, line: BAD, cut_every_s: 0.0, kill_every_s: None, seed: seed + 100 };
                let c = match seed % 4 {
                    0 => Case { line: Quality::GOOD, ..c },
                    1 => c,
                    2 => Case { line: WORSE, cut_every_s: 60.0, ..c },
                    // A different interval each time, so that the kills fall at different moments.
                    _ => Case { kill_every_s: Some(37 + seed % 61), ..c },
                };
                let faults = play(c);
                if !faults.is_empty() {
                    failed.lock().unwrap().push((c, faults));
                }
            });
        }
    });
    let failed = failed.into_inner().unwrap();
    assert!(failed.is_empty(), "{} of 100 failed: {failed:#?}", failed.len());
}
