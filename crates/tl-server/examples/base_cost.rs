//! What bases cost the server, with someone standing at each.
//!
//! `cargo run --release -p tl-server --example base_cost -- 100`
//!
//! Builds that many bases of eleven modules on Oru, then times the same save with bases off and on.

use glam::DVec3;
use std::{collections::HashMap, path::Path, time::{Duration, Instant}};
use tl_bases::{Spot, Survey};
use tl_core::{make::MakeAsk, msg::*, AccountId, FrameId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::{Asset, Entry, Holder, MemoryStorage, MINT};
use tl_server::{game::Game, preview::Preview};
use tl_world::{body, World};

const MODULES: [(&str, i32, i32); 11] = [
    ("living", 6, 5), ("workshop", 9, 5), ("store", 6, 6), ("greenhouse", 0, 3), ("drill", 13, 5), ("wind_tower", 2, 9),
    ("wind_tower", 6, 10), ("water_works", 12, 8), ("generator", 5, 9), ("tent", 1, 1), ("tent", 3, 1),
];

fn main() {
    let n: usize = std::env::args().nth(1).and_then(|a| a.parse().ok()).unwrap_or(100);
    let disk = MemoryStorage::new();
    let content = Content::load(&Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")).unwrap();
    let mut now = 1_000;
    let open = |now: u64, on: bool| {
        let mut g = Game::open(disk.clone(), content.clone(), HashMap::from([("tern".to_string(), ShipSpec::tern())]), now).unwrap();
        if on {
            g.turn_on(Preview::Bases).unwrap();
        }
        g
    };
    let world = World::tamber();
    let r = tl_bases::Rules::standard();
    let s = Survey { world: &world, belt: None };
    let spots = (0..720).map(|k| Spot::Moon { body: body::ORU, lat: -57.0 + f64::from(k % 20) * 6.0, lon: f64::from(k / 20) * 10.0, heading: 0.0 });
    let flat = |p: &Spot| s.depths(p, s.level(p, r.base.plot_cells).unwrap(), (0, 0), r.base.plot_cells).unwrap().into_iter().fold(0.0, f64::max) < 6.0;
    let at: Vec<Pose> = spots.filter(|p| s.to_places(p) > 4_000.0 && flat(p)).take(n).map(|p| {
        let feet = Survey::place(&p, s.level(&p, r.base.plot_cells).unwrap(), DVec3::ZERO);
        Pose { frame: FrameId::Body(body::ORU), pos: feet, rot: p.turn() }
    }).collect();
    let who = |i: usize| AccountId(1_000 + i as u128);
    let everyone = |g: &mut Game<MemoryStorage>| {
        for (i, p) in at.iter().enumerate() {
            g.join(who(i), "Bot").unwrap();
            g.move_person(who(i), *p);
        }
    };

    let mut g = open(now, true);
    everyone(&mut g);
    let (mut built, mut refused) = (0, HashMap::<String, u32>::new());
    for i in 0..at.len() {
        g.give(TxId(rand::random()), &Entry::credits(Holder::wallet(MINT), Holder::wallet(who(i)), 100_000));
        if let Err(e) = g.request(who(i), TxId(rand::random()), Action::Make(MakeAsk::Claim { name: "Home".into(), heading: 0.0, company: false })) {
            *refused.entry(format!("claim {e:?}")).or_default() += 1;
            continue;
        }
        let homes = g.making().unwrap().homes().unwrap().bases();
        let id = homes.bases().find(|(_, b)| b.owner == tl_bases::Owner::Person(who(i))).unwrap().0;
        let yard = homes.yard(id).unwrap();
        for (good, kg) in [("hull_plate", 26_000), ("fine_steel", 4_000), ("copper_wire", 3_000), ("suit_cloth", 1_500), ("resin", 3_000), ("ceramic", 1_500), ("lampglass", 1_500), ("ondra_fuel", 2_000)] {
            g.give(TxId(rand::random()), &Entry::transfer(Holder::wallet(MINT), yard.clone(), Asset::Bulk(good.into()), kg));
        }
        for (module, x, z) in MODULES {
            match g.request(who(i), TxId(rand::random()), Action::Make(MakeAsk::Place { module: module.into(), x, z, turn: 0 })) {
                Ok(()) => built += 1,
                Err(e) => *refused.entry(format!("{module} {e:?}")).or_default() += 1,
            }
        }
    }
    println!("{} players, {built} modules, refused {refused:?}", at.len());
    for _ in 0..2 {
        g.save();
        drop(g);
        now += 86_400;
        g = open(now, true);
        (0..600).for_each(|_| g.step(|_, _| Control::None));
    }
    g.save();
    drop(g);

    for on in [false, true, false, true] {
        let mut g = open(now, on);
        everyone(&mut g);
        // Everyone hears of everything first.
        (0..150).for_each(|_| g.step(|_, _| Control::None));
        g.take_out();
        let mut took: Vec<Duration> = (0..900).map(|_| {
            let t = Instant::now();
            g.step(|_, _| Control::None);
            t.elapsed()
        }).collect();
        let mean = took.iter().sum::<Duration>() / took.len() as u32;
        took.sort_unstable();
        println!("bases {}: mean {mean:?}, 99 in 100 within {:?}, most {:?}", if on { "on " } else { "off" }, took[took.len() * 99 / 100], took[took.len() - 1]);
    }
}
