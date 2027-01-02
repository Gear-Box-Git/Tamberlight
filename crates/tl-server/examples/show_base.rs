//! Gives the one player of a stopped server's save a finished base on Oru, and stands them in front of it, for
//! pictures and for trying things out. Never point it at a save that matters.
//!
//! cargo run -p tl-server --example show_base -- <save folder>

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_bases::{Spot, Survey};
use tl_core::{make::MakeAsk, msg::{Action, Control}, AccountId, FrameId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_jobs::{Content, ItemKind};
use tl_ledger::{Asset, Entry, Holder, MINT};
use tl_market::MarketSpec;
use tl_server::{game::Game, preview::Preview};
use tl_store::SqliteStore;
use tl_world::{body, Environment, World};

const PLAN: [(&str, i32, i32, u8); 12] = [
    ("living", 6, 5, 1),
    ("living", 5, 4, 0),
    ("greenhouse", 0, 3, 0),
    ("workshop", 9, 5, 1),
    ("store", 6, 6, 1),
    ("drill", 13, 5, 0),
    ("wind_tower", 2, 9, 0),
    ("wind_tower", 6, 10, 0),
    ("water_works", 12, 8, 0),
    ("generator", 5, 9, 0),
    ("tent", 10, 1, 0),
    ("watch_mast", 3, 8, 0),
];

fn main() {
    let folder = std::env::args().nth(1).expect("a save folder");
    let root = Path::new(env!("CARGO_MANIFEST_DIR")).join("../..");
    let read = |p: &str| std::fs::read_to_string(root.join(p)).unwrap();
    let open = |now: u64| {
        let store = SqliteStore::open(Path::new(&folder).join("world.tlsave")).unwrap();
        let ships = HashMap::from([("tern".to_owned(), ShipSpec::from_ron(&read("data/ships/tern.ron")).unwrap())]);
        let mut g = Game::open(store, Content::load(&root.join("data")).unwrap(), ships, now).unwrap();
        g.market = Some(MarketSpec::from_ron(&read("data/market/places.ron")).unwrap());
        g.turn_on(Preview::Trade).unwrap();
        g.turn_on(Preview::Bases).unwrap();
        g
    };
    let mut now = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap().as_secs();
    let mut g = open(now);
    let who = owner(&g);
    let tx = || TxId(rand::random());
    let step = |g: &mut Game<SqliteStore>, n: u32| (0..n).for_each(|_| g.step(|_, _| Control::None));

    let (world, r) = (World::tamber(), tl_bases::Rules::standard());
    let s = Survey { world: &world, belt: None };
    // The sun is high, the ground is flat, and no port is near.
    let sun = world.body_pose(body::ORU, g.tick());
    let spots = (0..400).map(|k| Spot::Moon { body: body::ORU, lat: -40.0 + f64::from(k % 20) * 4.0, lon: f64::from(k / 20) * 18.0, heading: 0.0 });
    let lit = |p: &Spot| (sun.rot * p.turn() * DVec3::Y).dot(-sun.pos.normalize());
    let steep = |p: &Spot| s.depths(p, s.level(p, r.base.plot_cells).unwrap(), (0, 0), r.base.plot_cells).unwrap().into_iter().fold(0.0, f64::max);
    let best = spots.filter(|p| (0.4..0.8).contains(&lit(p)) && s.to_places(p) > 4000.0).map(|p| (steep(&p), p)).min_by(|a, b| a.0.total_cmp(&b.0)).unwrap().1;
    let level = s.level(&best, r.base.plot_cells).unwrap();
    let at = |x: f64, z: f64| {
        let p = Survey::place(&best, level, DVec3::new(x, 0.0, z));
        let up = p.normalize();
        let ground = world.body(body::ORU).unwrap().radius + world.height(body::ORU, up);
        Pose { frame: FrameId::Body(body::ORU), pos: up * (ground + 0.1), rot: best.turn() }
    };
    g.give(tx(), &Entry::credits(Holder::wallet(MINT), Holder::wallet(who), 100_000));
    g.join(who, "Sam").unwrap();
    g.move_person(who, at(0.0, 0.0));
    step(&mut g, 5);
    g.request(who, tx(), Action::Make(MakeAsk::Claim { name: "Dust & Tea".into(), heading: 0.0, company: false })).unwrap();
    let (id, b) = g.making().unwrap().homes().unwrap().bases().bases().next().map(|(id, b)| (id, b.spot)).unwrap();
    println!("claimed {id} at {b:?}");
    let yard = g.making().unwrap().homes().unwrap().bases().yard(id).unwrap();
    for (good, kg) in [("hull_plate", 26_000), ("fine_steel", 4_000), ("copper_wire", 3_000), ("suit_cloth", 1_500), ("resin", 3_000), ("ceramic", 1_500), ("lampglass", 1_500), ("ondra_fuel", 2_000), ("salvaged_circuits", 200)] {
        g.give(tx(), &Entry::transfer(Holder::wallet(MINT), yard.clone(), Asset::Bulk(good.into()), kg));
    }
    for (module, x, z, turn) in PLAN {
        let r = g.request(who, tx(), Action::Make(MakeAsk::Place { module: module.into(), x, z, turn }));
        println!("{module}: {r:?}");
        // Only so many requests a minute add to the save.
        step(&mut g, 300);
    }
    let ship = g.jobs().player(who).unwrap().first_ship;
    for _ in 0..2 {
        g.save();
        drop(g);
        now += 86_400;
        g = open(now);
        g.join(who, "Sam").unwrap();
        g.move_person(who, at(-16.0, -48.0));
        step(&mut g, 300);
    }
    let s = g.ship_mut(ship).unwrap();
    let mut beside = at(75.0, -20.0);
    beside.pos += beside.pos.normalize() * 3.0;
    (s.pose, s.vel, s.visible.mode, s.visible.gear) = (beside, Default::default(), tl_core::ship::FlightMode::Air, 1.0);
    step(&mut g, 400);
    // Looking at it: -z is the front, so turn round.
    let mut me = at(-16.0, -48.0);
    me.rot *= DQuat::from_rotation_y(std::f64::consts::PI);
    g.move_person(who, me);
    step(&mut g, 30);
    let b = g.making().unwrap().homes().unwrap().bases().base(id).unwrap();
    println!("{} of {} built, ship on the ground: {}", b.modules.values().filter(|m| m.level > 0).count(), b.modules.len(), g.ship(ship).unwrap().1.on_ground());
    g.save();
}

fn owner(g: &Game<SqliteStore>) -> AccountId {
    let l = g.jobs().ledger();
    l.items().find(|(i, _)| matches!(g.jobs().item(*i).map(|x| &x.kind), Some(ItemKind::Ship { .. }))).map(|(_, h)| h.owner).expect("someone has played on this save")
}
