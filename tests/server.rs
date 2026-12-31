//! Bots on the real server's game (`tl_server::game::Game`), over a simulated bad line. The server
//! runs in this process and faster than life, so there is no real network and no save file:
//! `crates/tl-server/tests/online.rs` covers those.
//!
//! Covers what the server hosts so far: from the hangar at Corrin to the pad at Vantry.

use std::{collections::HashMap, path::Path};
use tl_bots::{link::Incoming, pilot::{Pilot, Stage}, sim_link::{Quality, Rng, SimLink, Wire}, trader::{self, Trader}};
use tl_core::{msg::*, AccountId, TxId};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::{derive_id, MemoryStorage, Place};
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_world::body;

#[derive(Clone, Copy, Debug)]
struct Case {
    players: usize,
    line: Quality,
    cut_every_s: f64,
    /// Kill the server without a last save, this often.
    kill_every_s: Option<u64>,
    seed: u64,
    /// Carry freight: buy it at Corrin and sell it at Vantry.
    trade: bool,
}

const BAD: Quality = Quality { delay_ms: 150.0, jitter_ms: 30.0, loss: 0.03 };
const WORSE: Quality = Quality { delay_ms: 200.0, jitter_ms: 60.0, loss: 0.05 };

fn open(disk: &MemoryStorage, trade: bool) -> Game<MemoryStorage> {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut game = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_800_000_000).unwrap();
    game.start = Start::Seat;
    if trade {
        game.market = Some(tl_market::MarketSpec::standard());
        game.turn_on(Preview::Trade).unwrap();
    }
    game
}
fn audit(disk: &MemoryStorage) -> Result<(), String> {
    tl_ledger::Ledger::open(disk.clone()).unwrap().audit().map(|_| ())
}
fn account(slot: usize) -> AccountId {
    AccountId(1000 + slot as u128)
}

/// Vantry has three pads. With more ships than that, the last is told to wait above.
fn done(pilots: &[Pilot]) -> bool {
    let landed = pilots.iter().filter(|p| p.stage == Stage::Landed).count();
    let waiting = pilots.iter().filter(|p| p.stage == Stage::Queueing).count();
    landed == pilots.len().min(tl_sim::pads(body::VANTRY).len()) && landed + waiting == pilots.len()
}

fn play(c: Case) -> Vec<String> {
    let disk = MemoryStorage::new();
    let mut game = open(&disk, c.trade);
    let mut traders: Vec<Trader> = (0..c.players).map(|_| Trader::default()).collect();
    let mut rng = Rng(c.seed);
    let mut wires: Vec<Wire> = (0..c.players).map(|_| Wire::new(c.line, rng.bits())).collect();
    let mut seqs = vec![0; c.players];
    let mut pilots: Vec<Pilot> = (0..c.players).map(|_| Pilot::default()).collect();
    let mut held: Vec<InputFrame> = vec![InputFrame { tick: tl_core::Tick(0), control: Control::None }; c.players];
    let mut faults = vec![];
    let mut now = 0;
    while now < 30 * 2400 && !(done(&pilots) && (!c.trade || traders.iter().zip(&pilots).all(|(t, p)| t.brought.is_some() || p.stage == Stage::Queueing))) {
        now += 1;
        if c.kill_every_s.is_some_and(|s| now % (s * 30) == 0) {
            game = open(&disk, c.trade);
            if let Err(e) = audit(&disk) {
                faults.push(format!("after a kill: {e}"));
            }
            wires.iter_mut().for_each(Wire::cut);
        }
        for slot in 0..c.players {
            let mut joined = false;
            let was_up = wires[slot].up;
            let mut link = SimLink { now, wire: &mut wires[slot], seq: &mut seqs[slot], joined: &mut joined };
            if c.trade {
                traders[slot].step(&mut pilots[slot], now, &mut link);
            } else {
                pilots[slot].step(now, &mut link);
            }
            if joined && !was_up {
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
    let steps = &game.jobs().content().jobs["first_delivery"].steps;
    println!("{:.0} s, {} saves, stages {:?} of {}", f64::from(now as u32) / 30.0, disk.commits(), pilots.iter().map(|p| p.job_stage).collect::<Vec<_>>(), steps.len());
    for (slot, p) in pilots.iter().enumerate() {
        faults.extend(p.faults.iter().map(|f| format!("bot {slot}: {f}")));
        let item = game.jobs().player(account(slot)).unwrap().first_ship;
        let ship = game.ship(item).unwrap().1;
        if p.stage == Stage::Queueing && done(&pilots) {
            continue;
        }
        if p.stage != Stage::Landed {
            faults.push(format!("bot {slot}: stuck {:?} at {:?}; refused {:?}", p.stage, ship.pose, p.refusals));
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
        let t = &traders[slot];
        faults.extend(t.faults.iter().map(|f| format!("trader {slot}: {f}")));
        let mut gain = t.brought.unwrap_or(0) - t.cost.unwrap_or(0);
        if c.trade && gain < 50 {
            faults.push(format!("trader {slot}: a load that cost {:?} brought {:?}; refused {:?}", t.cost, t.brought, t.refusals));
        }
        if c.trade {
            gain += game.jobs().content().jobs[trader::JOB].pay;
        }
        if credits != content.credits + gain {
            faults.push(format!("bot {slot}: has {credits} credits, not {}", content.credits + gain));
        }
    }
    drop(game);
    if let Err(e) = audit(&disk) {
        faults.push(format!("at the end: {e}"));
    }
    faults
}

#[test]
fn four_players_leave_corrin_and_land_at_vantry() {
    for line in [Quality::GOOD, BAD] {
        assert_eq!(play(Case { players: 4, line, cut_every_s: 0.0, kill_every_s: None, seed: 1, trade: false }), Vec::<String>::new());
    }
}

#[test]
fn they_still_land_on_a_worse_line_that_keeps_dropping() {
    assert_eq!(play(Case { players: 4, line: WORSE, cut_every_s: 60.0, kill_every_s: None, seed: 2, trade: false }), Vec::<String>::new());
}

#[test]
fn they_still_land_when_the_server_is_killed_again_and_again() {
    assert_eq!(play(Case { players: 4, line: BAD, cut_every_s: 0.0, kill_every_s: Some(47), seed: 3, trade: false }), Vec::<String>::new());
}

/// Ten tonnes each, bought before leaving, carried through the air and sold for more than they cost.
#[test]
fn traders_carry_freight_to_vantry_and_come_out_ahead() {
    assert_eq!(play(Case { players: 3, line: BAD, cut_every_s: 0.0, kill_every_s: None, seed: 4, trade: true }), Vec::<String>::new());
}

#[test]
fn traders_lose_nothing_when_the_line_drops_and_the_server_is_killed() {
    assert_eq!(play(Case { players: 3, line: WORSE, cut_every_s: 60.0, kill_every_s: Some(47), seed: 5, trade: true }), Vec::<String>::new());
}
