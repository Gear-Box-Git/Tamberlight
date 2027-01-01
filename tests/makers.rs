//! Bots at workshops and bases, on the real server's game over a simulated bad line, as in `server.rs`.
//! The server is killed again and again without a last save, and some time passes before it is back.
//! Both are previews that are off by default, so these runs switch them on.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_bases::{Spot, Survey};
use tl_bots::{link::Incoming, maker::{Maker, Trade, PLAN, WIRE}, sim_link::{Quality, Rng, SimLink, Wire}};
use tl_core::{msg::*, ship::FlightMode, AccountId, FrameId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_jobs::{Content, Ctx, Jobs};
use tl_ledger::{derive_id, Asset, Entry, Holder, Ledger, MemoryStorage, Place, MINT};
use tl_server::{game::Game, preview::Preview};
use tl_world::{body, World};

const WORSE: Quality = Quality { delay_ms: 200.0, jitter_ms: 60.0, loss: 0.05 };
const PURSE: i64 = 50_000;
/// How long the server is away after each kill, seconds.
const AWAY: u64 = 240;
type G = Game<MemoryStorage>;

fn content() -> Content {
    Content::load(&Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")).unwrap()
}
fn account(slot: usize) -> AccountId {
    AccountId(1000 + slot as u128)
}

/// A new player with money, and with crates by the freight lift or in the ship.
fn stock(disk: &MemoryStorage, who: AccountId, crates: &[(&str, u32)], aboard: bool) {
    let mut j = Jobs::open(Ledger::open(disk.clone()).unwrap(), content()).unwrap();
    j.new_player(who).unwrap();
    let ship = j.player(who).unwrap().first_ship;
    let at = if aboard { Place::Ship(ship) } else { Place::Site("corrin.freight".into()) };
    let id = |what: &str, n: u32| TxId(derive_id(what, &[who.0, n.into()]));
    j.ledger_mut().apply(id("money", 0), &Entry::credits(Holder::wallet(MINT), Holder::wallet(who), PURSE)).unwrap();
    for (good, n) in crates {
        let kg = j.crate_kg(good).unwrap() * i64::from(*n);
        let loose = Entry::transfer(Holder::wallet(MINT), Holder::new(who, at.clone()), Asset::Bulk(j.content().traded(good).into()), kg);
        j.ledger_mut().apply(id(good, 1_000), &loose).unwrap();
        for k in 0..*n {
            j.fill_crate(Ctx::new(id(good, k), 1_000), who, good, Holder::new(who, at.clone()), at.clone()).unwrap();
        }
    }
}

/// Flat places on Oru, far apart, a little above the ground.
fn plots(n: usize) -> Vec<Pose> {
    let (world, r) = (World::tamber(), tl_bases::Rules::standard());
    let s = Survey { world: &world, belt: None };
    let spots = (0..60).map(|k| Spot::Moon { body: body::ORU, lat: -50.0 + f64::from(k % 10) * 10.0, lon: f64::from(k / 10) * 57.0 + 3.0, heading: 0.0 });
    let steep = |p: &Spot| s.depths(p, s.level(p, r.base.plot_cells).unwrap(), (0, 0), r.base.plot_cells).unwrap().into_iter().fold(0.0, f64::max);
    let mut all: Vec<_> = spots.filter(|p| s.to_places(p) > r.base.from_places).map(|p| (steep(&p), p)).collect();
    all.sort_by(|a, b| a.0.total_cmp(&b.0));
    all.iter().take(n).map(|(_, p)| Pose { frame: FrameId::Body(body::ORU), pos: Survey::place(p, s.level(p, r.base.plot_cells).unwrap(), DVec3::ZERO), rot: p.turn() }).collect()
}

fn play(trade: Trade, players: usize, cut_every_s: f64, kill_every_s: u64, seed: u64) -> Vec<String> {
    let disk = MemoryStorage::new();
    let mut clock = 1_800_000_000;
    let open = |clock: u64| -> G {
        let mut g = Game::open(disk.clone(), content(), HashMap::from([("tern".to_string(), ShipSpec::tern())]), clock).unwrap();
        g.turn_on(Preview::Bases).unwrap();
        g.turn_on(Preview::Craft).unwrap();
        g
    };
    let at: Vec<Pose> = match trade {
        Trade::Bench => vec![tl_sim::scene()[0].out(DVec3::new(18.0, 0.0, 3.0), DQuat::IDENTITY); players],
        Trade::Base => plots(players),
    };
    for slot in 0..players {
        match trade {
            Trade::Bench => stock(&disk, account(slot), &[("scrap", 2)], false),
            Trade::Base => stock(&disk, account(slot), &[("hull_plate_tonne", 2), ("suit_cloth", 1), ("copper_wire", 3), ("fine_steel", 1), ("resin", 1)], true),
        }
    }
    let mut game = open(clock);
    if trade == Trade::Base {
        for (slot, at) in at.iter().enumerate() {
            game.join(account(slot), "Bot").unwrap();
            let ship = game.jobs().player(account(slot)).unwrap().first_ship;
            let s = game.ship_mut(ship).unwrap();
            let beside = Pose { pos: at.pos + at.rot * DVec3::new(75.0, 3.0, 0.0), ..*at };
            (s.pose, s.vel, s.visible.mode, s.visible.gear) = (beside, Default::default(), FlightMode::Air, 1.0);
            game.move_person(account(slot), *at);
        }
        for _ in 0..600 {
            game.step(|_, _| Control::None);
        }
        game.save();
        (0..players).for_each(|slot| game.leave(account(slot)));
        game.take_out();
    }

    let mut rng = Rng(seed);
    let mut wires: Vec<Wire> = (0..players).map(|_| Wire::new(WORSE, rng.bits())).collect();
    let mut bots: Vec<Maker> = (0..players).map(|_| Maker::new(trade)).collect();
    let mut seqs = vec![0; players];
    let mut faults = vec![];
    let mut now = 0;
    while now < 30 * 1500 && !bots.iter().all(|b| b.done) {
        now += 1;
        if now % (kill_every_s * 30) == 0 {
            clock += kill_every_s + AWAY;
            game = open(clock);
            if let Err(e) = Ledger::open(disk.clone()).unwrap().audit() {
                faults.push(format!("after a kill: {e}"));
            }
            wires.iter_mut().for_each(Wire::cut);
        }
        for slot in 0..players {
            let mut joined = false;
            bots[slot].step(now, &mut SimLink { now, wire: &mut wires[slot], seq: &mut seqs[slot], joined: &mut joined });
            if joined {
                game.join(account(slot), &format!("Bot {slot}")).unwrap();
                game.move_person(account(slot), at[slot]);
            }
            for r in wires[slot].at_server(now).1 {
                let tx = TxId(derive_id("request", &[account(slot).0, r.seq.into()]));
                let result = game.request(account(slot), tx, r.action);
                wires[slot].to_client(now, Incoming::Msg(ToClient::Reply { seq: r.seq, result }));
            }
        }
        game.step(|_, _| Control::None);
        for (who, m) in game.take_out() {
            let w = &mut wires[(who.0 - 1000) as usize];
            if w.up {
                w.to_client(now, Incoming::Msg(m));
            }
        }
        for (slot, w) in wires.iter_mut().enumerate() {
            if w.up && rng.unit() < 1.0 / (cut_every_s * 30.0) {
                w.cut();
                game.leave(account(slot));
            }
        }
    }
    println!("{:.0} s, {} saves", f64::from(now as u32) / 30.0, disk.commits());

    let fee = tl_bases::Rules::standard().base.claim_fee;
    let begin = game.jobs().content().new_player.credits + PURSE;
    for (slot, bot) in bots.iter().enumerate() {
        let who = account(slot);
        faults.extend(bot.faults.iter().map(|f| format!("bot {slot}: {f}")));
        if !bot.done {
            faults.push(format!("bot {slot}: not done in time"));
        }
        let ledger = game.jobs().ledger();
        let spent = begin - ledger.credits(who);
        match trade {
            Trade::Bench => {
                let ship = game.jobs().player(who).unwrap().first_ship;
                let loose = |good: &str| ledger.balance(&Holder::new(who, Place::Store("works.corrin".into())), &Asset::Bulk(good.into()));
                // 600 kg of scrap, in two orders of six batches, is 264 kg of wire: two crates and a bit.
                let got = (loose("scrap"), loose(WIRE), ledger.items_at(&Place::Ship(ship)).count(), spent);
                if got != (0, 24, 2, 0) {
                    faults.push(format!("bot {slot}: scrap, wire, crates and credits spent are {got:?}"));
                }
            }
            Trade::Base => {
                let homes = game.making().unwrap().homes().unwrap().bases();
                let mine: Vec<_> = homes.bases().filter(|(_, b)| b.owner == tl_bases::Owner::Person(who)).collect();
                let built = mine.iter().flat_map(|(_, b)| b.modules.values()).filter(|m| m.level == 1).count();
                if (mine.len(), built, spent) != (1, PLAN.len(), fee) {
                    faults.push(format!("bot {slot}: {} bases with {built} modules for {spent}", mine.len()));
                    continue;
                }
                let id = mine[0].0;
                let yard = homes.yard(id).unwrap();
                let plate = ledger.balance(&yard, &Asset::Bulk("hull_plate".into())) + homes.stock(ledger, id).get("hull_plate").copied().unwrap_or(0);
                // Drones may have used a little for mending.
                if !(1_050..=1_060).contains(&plate) {
                    faults.push(format!("bot {slot}: {plate} kg of plate left"));
                }
            }
        }
    }
    drop(game);
    if let Err(e) = Ledger::open(disk).unwrap().audit() {
        faults.push(format!("at the end: {e}"));
    }
    faults
}

#[test]
fn makers_lose_and_gain_nothing_when_the_line_drops_and_the_server_is_killed() {
    // Three pads at Corrin, so three ships that can be loaded.
    assert_eq!(play(Trade::Bench, 3, 30.0, 47, 6), Vec::<String>::new());
}

#[test]
fn bases_are_paid_for_once_when_the_line_drops_and_the_server_is_killed() {
    assert_eq!(play(Trade::Base, 3, 30.0, 47, 7), Vec::<String>::new());
}
