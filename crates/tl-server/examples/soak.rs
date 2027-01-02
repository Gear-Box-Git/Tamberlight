//! Looks for slow growth: many players do everything there is, much faster than people would.
//!
//! `cargo run --release -p tl-server --example soak -- 500 [minutes of game time]`
//!
//! A fifth of the players trade, craft, take jobs and form parties at the ports, a fifth fight in
//! ships, a fifth fight on foot on Oru in groups of twenty, a fifth walk about at Vantry and take part in
//! the stories, and the rest cruise. Each port player asks for something every three seconds, and somebody leaves
//! or comes back every second. Every feature that can be switched on is. The world is saved to disk
//! as the server does. One line is printed for each twentieth of the run, and then what grew.

use glam::{DQuat, DVec3};
use rand::{rngs::StdRng, seq::IndexedRandom, Rng, SeedableRng};
use std::{collections::{BTreeMap, HashMap}, path::Path, time::Instant};
use tl_core::{deal::*, make::*, msg::*, ship::PilotInput, fight::{FightAction, FightEvent, GunHold, RoundKind}, social::*, story::StoryAsk, AccountId, EntityId, FrameId, Pose, Tick, TxId};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::{Batch, Entry, Holder, RecordChange, Storage, MINT};
use tl_market::MarketSpec;
use tl_server::{game::Game, preview::Preview};
use tl_store::SqliteStore;
use tl_world::body;

type G = Game<SqliteStore>;
/// Unix seconds, long after the players first came.
const START: u64 = 10_000_000;

#[derive(Default)]
struct Player {
    body: Option<EntityId>,
    here: bool,
    shop: Option<Shop>,
    stalls: Vec<ListingCard>,
    orders: Vec<OrderCard>,
    contracts: Vec<ContractCard>,
    offers: Vec<u64>,
    active: Vec<u64>,
    bench: Option<BenchView>,
    circle: Option<Box<Circle>>,
    swap: Option<SwapView>,
}

fn name(i: usize) -> String {
    format!("Player {i}")
}
/// By the freight lift of one of Corrin's hangars, or at Vantry's.
fn stand(i: usize) -> Pose {
    let row = DVec3::new((i / 5 % 4) as f64 * 1.2, 0.0, (i / 20) as f64 * 1.2);
    match i % 5 {
        4 => Pose { frame: FrameId::Body(body::VANTRY), pos: DVec3::new(18.0, 0.0, 10.0) + row, rot: DQuat::IDENTITY },
        n => tl_sim::scene()[n].out(DVec3::new(14.0, 0.0, 3.0) + row, DQuat::IDENTITY),
    }
}

fn action(p: &Player, i: usize, ports: usize, bodies: &[Option<EntityId>], rng: &mut StdRng) -> (&'static str, Action) {
    // Someone at the same port.
    let other = (rng.random_range(0..ports / 5) * 5 + i % 5).min(ports - 1);
    let near = bodies[other].unwrap_or(EntityId(0));
    let crates = p.shop.as_ref().map(|s| s.crates.iter().map(|c| c.item).collect::<Vec<_>>()).unwrap_or_default();
    let one = crates.choose(rng).copied();
    let deal = |what, a| (what, Action::Deal(a));
    let make = |what, a| (what, Action::Make(a));
    let social = |what, a| (what, Action::Social(a));
    match rng.random_range(0..34) {
        0 | 1 => deal("look in shop", DealAsk::Shop),
        2..=4 if crates.len() < 6 => {
            let shelves = p.shop.iter().flat_map(|s| &s.shelves).filter(|s| !s.buy.is_empty() && s.crate_kg <= 1_000).collect::<Vec<_>>();
            // Scrap half of the time, for the workshops.
            let scrap = shelves.iter().find(|s| s.good == "scrap" && rng.random_bool(0.5));
            match scrap.or(shelves.choose(rng)) {
                Some(s) => deal("buy", DealAsk::Buy { good: s.good.clone(), crates: 1, at_most: 1_000_000, aboard: false }),
                None => deal("look in shop", DealAsk::Shop),
            }
        }
        2..=5 if crates.is_empty() => deal("look in shop", DealAsk::Shop),
        2..=5 => deal("sell", DealAsk::Sell { items: crates.into_iter().take(3).collect(), at_least: 0 }),
        6 => deal("look at stalls", DealAsk::Stalls),
        7 | 8 if one.is_some() => deal("list", DealAsk::List { item: one.unwrap(), price: 50 }),
        7..=9 => match p.stalls.choose(rng) {
            Some(c) if c.mine => deal("unlist", DealAsk::Unlist { id: c.id }),
            Some(c) => deal("buy listed", DealAsk::BuyListed { id: c.id }),
            None => deal("look at stalls", DealAsk::Stalls),
        },
        10 => deal("order", DealAsk::Order { good: "tea_and_coffee".into(), price: 100, crates: 1, hours: 1 }),
        11 => match p.orders.choose(rng) {
            Some(o) if o.mine => deal("cancel order", DealAsk::CancelOrder { id: o.id }),
            Some(o) if p.shop.iter().any(|s| s.crates.iter().any(|c| c.good == o.good)) => {
                let item = p.shop.as_ref().and_then(|s| s.crates.iter().find(|c| c.good == o.good)).unwrap().item;
                deal("fill order", DealAsk::Fill { id: o.id, item })
            }
            _ => deal("look at stalls", DealAsk::Stalls),
        },
        12 => deal("look at contracts", DealAsk::Contracts),
        13 => match p.contracts.choose(rng) {
            Some(c) if c.mine => deal("unpost", DealAsk::Unpost { id: c.id }),
            Some(c) => deal("sign", DealAsk::Sign { id: c.id }),
            None => deal("look at contracts", DealAsk::Contracts),
        },
        14 if one.is_some() => {
            let (from, to) = if i % 5 == 4 { ("vantry.pad", "corrin.freight") } else { ("corrin.freight", "vantry.pad") };
            let form = ContractForm { kind: "contract_haul".into(), about: "Soon, please".into(), count: 1, from: from.into(), to: to.into(), crates: vec![one.unwrap()], flat: 100, share_bp: 0, least_share: 0, costs: 0, bond: 0, hours: 1 };
            deal("post", DealAsk::Post(form))
        }
        15 => deal("pay", DealAsk::Pay { to: near, amount: 1 }),
        16 => deal("swap", DealAsk::Swap { with: near }),
        17 => match &p.swap {
            Some(s) if s.mine.credits == 0 => deal("offer", DealAsk::Offer { credits: 5, items: vec![] }),
            Some(s) => deal("agree", DealAsk::Agree { rev: s.rev }),
            None => deal("end swap", DealAsk::EndSwap),
        },
        18 => ("list jobs", Action::ListJobs),
        19 | 20 if p.active.is_empty() && !p.offers.is_empty() => ("accept job", Action::AcceptJob { offer: *p.offers.choose(rng).unwrap() }),
        19..=21 if !p.active.is_empty() => ("abandon job", Action::AbandonJob { job: p.active[0] }),
        22 => make("bench", MakeAsk::Bench),
        23 if one.is_some() => make("bring", MakeAsk::Bring { items: crates }),
        24 => {
            let have = |good: &str| p.bench.as_ref().is_some_and(|b| b.goods.iter().any(|h| h.good == good && h.kg >= 100));
            let process = [("scrap", "copper_wire"), ("metal_ore", "mill_plate"), ("resin", "suit_cloth")].into_iter().find(|p| have(p.0));
            match process {
                Some((_, process)) => make("refine", MakeAsk::Refine { process: process.into(), batches: 1 }),
                None => make("bench", MakeAsk::Bench),
            }
        }
        25 => match p.bench.as_ref().and_then(|b| b.orders.choose(rng)) {
            Some(o) if o.left == 0 => make("collect", MakeAsk::Collect { order: o.id }),
            Some(o) => make("stop", MakeAsk::Stop { order: o.id }),
            None => make("bench", MakeAsk::Bench),
        },
        26 => social("befriend", SocialAsk::Befriend(Whom::Near(near))),
        27 => match p.circle.as_ref().and_then(|c| c.friends.choose(rng)) {
            Some(f) => social("unfriend", SocialAsk::Unfriend(f.who)),
            None => social("befriend", SocialAsk::Befriend(Whom::Near(near))),
        },
        28 => social("invite", SocialAsk::Invite(Whom::Near(near))),
        29 => match p.circle.as_ref().and_then(|c| c.invites.first()) {
            Some(v) => social("join party", SocialAsk::AnswerParty { party: v.id, yes: true }),
            None => social("invite", SocialAsk::Invite(Whom::Near(near))),
        },
        30 => social("leave party", SocialAsk::LeaveParty),
        31 => social("found", SocialAsk::Found { name: format!("Company {i} {}", rng.random_range(0..1000)), tag: format!("C{:03}", rng.random_range(0..999)) }),
        32 => social("disband", SocialAsk::Disband),
        _ => ("say", Action::Say { channel: Channel::Nearby, text: "Anyone going to Vantry?".into() }),
    }
}

fn hear(p: &mut Player, m: ToClient) {
    let ToClient::Event(e) = m else {
        if let ToClient::Welcome { you, .. } = m {
            p.body = Some(you);
        }
        return;
    };
    match e {
        GameEvent::Jobs { offers, active, .. } => {
            p.offers = offers.iter().map(|o| o.id).collect();
            p.active = active.iter().map(|o| o.id).collect();
        }
        GameEvent::Deal(DealNews::Shop(s)) => p.shop = Some(s),
        GameEvent::Deal(DealNews::Stalls { listings, orders, .. }) => (p.stalls, p.orders) = (listings, orders),
        GameEvent::Deal(DealNews::Contracts { open, .. }) => p.contracts = open,
        GameEvent::Deal(DealNews::Swap(s)) => p.swap = Some(s),
        GameEvent::Deal(DealNews::SwapOver { .. }) => p.swap = None,
        GameEvent::Make(MakeNews::Bench(b)) => p.bench = Some(b),
        GameEvent::Social(SocialNews::Circle(c)) => p.circle = Some(c),
        _ => {}
    }
}

/// Gives everyone enough finished jobs, since new accounts may not do everything.
fn settle(file: &Path) {
    let mut store = SqliteStore::open(file).unwrap();
    let kind = tl_jobs::KIND_PLAYER;
    let records = store.records(kind).unwrap().into_iter().map(|(key, was)| {
        let mut player: serde_json::Value = serde_json::from_slice(&was).unwrap();
        player["done"] = serde_json::json!({ "courier_cake_for_pim": tl_jobs::SETTLED_AFTER_JOBS });
        RecordChange::put(kind, key, serde_json::to_vec(&player).unwrap())
    });
    let batch = Batch { tx: TxId(1 << 100), entries: vec![], records: records.collect() };
    store.commit(&batch).unwrap();
}

fn memory_mb() -> f64 {
    let statm = std::fs::read_to_string("/proc/self/statm").unwrap_or_default();
    statm.split(' ').nth(1).and_then(|v| v.parse::<f64>().ok()).unwrap_or(0.0) * 4096.0 / 1.0e6
}

/// How many saved rows there are of each kind, from a copy, since the game holds the save.
fn saved(folder: &Path) -> BTreeMap<String, i64> {
    let copy = folder.join("copy");
    std::fs::create_dir_all(&copy).unwrap();
    for f in ["world.tlsave", "world.tlsave-wal"] {
        let _ = std::fs::copy(folder.join(f), copy.join(f));
    }
    let db = rusqlite::Connection::open(copy.join("world.tlsave")).unwrap();
    let mut q = db.prepare("SELECT kind, count(*) FROM record GROUP BY kind UNION ALL SELECT '(tx)', count(*) FROM tx UNION ALL SELECT '(entry)', count(*) FROM entry UNION ALL SELECT '(day_total)', count(*) FROM day_total UNION ALL SELECT '(balance)', count(*) FROM balance").unwrap();
    let rows = q.query_map([], |r| Ok((r.get(0)?, r.get(1)?))).unwrap().map(Result::unwrap).collect();
    let _ = std::fs::remove_dir_all(copy);
    rows
}

fn main() {
    let arg = |n: usize, or: u64| std::env::args().nth(n).map_or(or, |v| v.parse().expect("a number"));
    let (players, minutes) = (arg(1, 500) as usize, arg(2, 60));
    // Over how many days the clock runs meanwhile, keeping one of them in detail. 0 is as long as it takes.
    let days = arg(3, 0);
    let folder = std::env::temp_dir().join(format!("tl-soak-{:016x}", rand::random::<u64>()));
    std::fs::create_dir_all(&folder).unwrap();
    let file = folder.join("world.tlsave");
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let who: Vec<_> = (0..players).map(|i| AccountId(1_000 + i as u128)).collect();
    tl_world::set_outposts(true);
    let open = |now: u64| -> G { Game::open(SqliteStore::open(&file).unwrap(), Content::load(&data).unwrap(), HashMap::from([("tern".to_string(), ShipSpec::tern())]), now).unwrap() };
    {
        let mut game = open(1_000);
        for (i, a) in who.iter().enumerate() {
            game.join(*a, &name(i)).unwrap();
            game.give(TxId(1 + i as u128), &Entry::credits(Holder::wallet(MINT), Holder::wallet(*a), 1_000_000));
        }
        game.save();
    }
    settle(&file);
    let mut game = open(START);
    game.market = Some(MarketSpec::standard());
    game.history_days = Some(if days > 0 { 1 } else { tl_server::game::HISTORY_DAYS });
    game.data = Some(data.clone());
    game.social = Some(tl_social::Rules::load(&data).unwrap());
    for p in Preview::ALL {
        if let Err(why) = game.turn_on(p) {
            println!("  {why}");
        }
    }
    let mut rng = StdRng::seed_from_u64(1);
    let index: HashMap<_, _> = who.iter().enumerate().map(|(i, a)| (*a, i)).collect();
    let (ports, fighters) = (players / 5, players / 5);
    let (gunmen, walkers) = (ports + fighters..ports + 2 * fighters, ports + 2 * fighters..ports + 3 * fighters);
    let mut all: Vec<Player> = who.iter().map(|_| Player { here: true, ..Default::default() }).collect();
    for (i, a) in who.iter().enumerate() {
        game.join(*a, &name(i)).unwrap();
        if i < ports {
            game.move_person(*a, stand(i));
            continue;
        }
        if gunmen.contains(&i) {
            let world = tl_world::World::tamber();
            let up = tl_world::ground::direction((i / 20) as f64 * 2.0 - 25.0, 0.3);
            let (east, north) = tl_world::ground::compass(up);
            let r = world.body(body::ORU).unwrap().radius;
            let up = (up * r + east * (i % 5) as f64 * 6.0 + north * (i % 20 / 5) as f64 * 6.0).normalize();
            let ground = world.surface(body::ORU, up * r).unwrap().0;
            game.move_person(*a, Pose { frame: FrameId::Body(body::ORU), pos: up * (r + ground + 0.05), rot: DQuat::from_rotation_arc(DVec3::Y, up) });
            continue;
        }
        if walkers.contains(&i) {
            let pad = tl_sim::scene().iter().find(|b| b.name == "vantry").unwrap();
            game.move_person(*a, pad.out(DVec3::new((i % 10) as f64 * 1.5 - 7.0, 0.05, (i / 10 % 10) as f64 * 1.5 - 7.0), DQuat::IDENTITY));
            continue;
        }
        let spread = |rng: &mut StdRng, r: f64| DVec3::new(rng.random_range(-r..r), rng.random_range(-r..r), rng.random_range(-r..r));
        let pos = if i < ports + fighters { DVec3::NEG_Z * 20_000.0 + spread(&mut rng, 2_000.0) } else { DVec3::X * 60_000.0 + spread(&mut rng, 20_000.0) };
        let item = game.jobs().player(*a).unwrap().first_ship;
        game.put_at_controls(*a).unwrap();
        game.ship_mut(item).unwrap().pose = Pose { frame: FrameId::Body(body::CORRIN), pos, rot: DQuat::IDENTITY };
    }
    let control = |a: AccountId, t: Tick| {
        let i = index[&a];
        if i < ports {
            return Control::Foot(FootInput::default());
        }
        let fires = (t.0 + i as u64) % 8 < 4;
        let t = t.0 as f64 / 30.0 + i as f64;
        let yaw = (t * 0.3).sin() * 3.0;
        if gunmen.contains(&i) {
            let pitch = if i.is_multiple_of(4) { 0.0 } else { 0.6 };
            return Control::Foot(FootInput { yaw, pitch, gun: GunHold::Aiming, trigger: fires, ..Default::default() });
        }
        if walkers.contains(&i) {
            return Control::Foot(FootInput { move_dir: DVec3::NEG_Z, yaw, ..Default::default() });
        }
        // Round in circles, so that nobody gets far.
        Control::Pilot(PilotInput { throttle: 0.0, rotate: DVec3::new((t * 0.7).sin(), 0.5, 0.0), aim: DVec3::NEG_Z, trigger: u8::from(i < ports + fighters), seen: 4, ..Default::default() })
    };
    let ticks = minutes * 1800;
    let mut done: BTreeMap<&str, (u64, u64)> = BTreeMap::new();
    let mut refused = BTreeMap::new();
    let (mut first, mut away) = (BTreeMap::new(), Vec::new());
    let (mut ms, mut sent, mut news, mut slow) = (Vec::with_capacity(ticks as usize / 20 + 1), 0usize, 0usize, 0.0f64);
    let mut shots = 0u64;
    println!("  minute   memory MB   save MB   tick ms: middle   99%   worst   slowest ask   news kbit/s   places and movement kbit/s, each player");
    for n in 0..ticks {
        game.set_now(START + if days > 0 { n * days * 86_400 / ticks } else { n / 30 });
        if n % 30 == 0 {
            // Somebody comes back, and somebody else goes.
            if away.len() > players / 20 {
                let i: usize = away.remove(0);
                game.join(who[i], &name(i)).unwrap();
                all[i] = Player { here: true, ..Default::default() };
                if i < ports {
                    game.move_person(who[i], stand(i));
                }
            }
            let i = rng.random_range(0..players);
            if all[i].here {
                all[i].here = false;
                away.push(i);
                if n % 60 == 0 { game.quit(who[i]) } else { game.leave(who[i]) }
            }
        }
        // Every gun is drawn once, and loaded again every few seconds.
        for i in gunmen.clone().filter(|i| all[*i].here) {
            let ask = match (n + i as u64) % 150 {
                0 => FightAction::Reload { round: RoundKind::default() },
                75 => FightAction::Draw { gun: Some(0) },
                _ => continue,
            };
            let _ = game.request(who[i], TxId(rng.random()), Action::Fight(ask));
        }
        let bodies: Vec<_> = all[..ports].iter().map(|p| p.body.filter(|_| p.here)).collect();
        for i in (n as usize % 90..ports).step_by(90) {
            if !all[i].here {
                continue;
            }
            let (what, ask) = action(&all[i], i, ports, &bodies, &mut rng);
            let t = Instant::now();
            let answer = game.request(who[i], TxId(rng.random()), ask);
            let ok = answer.is_ok();
            if let Err(why) = answer {
                *refused.entry(format!("{what} {why:?}")).or_insert(0u64) += 1;
            }
            slow = slow.max(t.elapsed().as_secs_f64() * 1000.0);
            let d = done.entry(what).or_default();
            *(if ok { &mut d.0 } else { &mut d.1 }) += 1;
        }
        // The stories: whoever walks starts one, and talks to and looks at whatever is there.
        for i in walkers.clone().skip(n as usize % 90).step_by(90).filter(|i| all[*i].here) {
            let ask = match rng.random_range(0..3) {
                0 => StoryAsk::Follow { story: ["cold_hands", "dace_orrin", "lights_on", "marrow", "second_place", "slow_lorry"][i % 6].into() },
                1 => StoryAsk::Look,
                _ => StoryAsk::Talk { who: "oda".into() },
            };
            let answer = game.request(who[i], TxId(rng.random()), Action::Story(ask));
            let ok = answer.is_ok();
            if let Err(why) = answer {
                *refused.entry(format!("story {why:?}")).or_insert(0u64) += 1;
            }
            let d = done.entry("story").or_default();
            *(if ok { &mut d.0 } else { &mut d.1 }) += 1;
        }
        let t = Instant::now();
        game.step(control);
        let out = game.take_out();
        let mut spent = t.elapsed().as_secs_f64();
        for (to, m) in out {
            shots += u64::from(matches!(m, ToClient::Event(GameEvent::Fight(FightEvent::Shots { .. }))));
            news += postcard::to_allocvec(&m).map_or(0, |b| b.len());
            hear(&mut all[index[&to]], m);
        }
        if n % 2 == 0 {
            let t = Instant::now();
            let packed = game.sight().encode();
            let here: Vec<_> = who.iter().zip(&all).filter(|(_, p)| p.here).map(|(a, _)| *a).collect();
            for (a, picked) in here.iter().zip(game.picked(&here)) {
                let Some((head, own)) = game.own_view(*a) else { continue };
                let things: Vec<_> = picked.into_iter().filter_map(|i| packed[i].as_ref()).collect();
                sent += tl_net::packed_size(&head, &things, own.map(|o| o.to_bytes()).as_deref(), 1_150).1;
            }
            spent += t.elapsed().as_secs_f64();
        }
        ms.push(spent * 1000.0);
        let part = ticks / 20;
        if (n + 1) % part == 0 {
            ms.sort_by(f64::total_cmp);
            let at = |q: f64| ms[((ms.len() - 1) as f64 * q) as usize];
            let kbit = |b: usize| b as f64 * 8.0 / 1000.0 / (part as f64 / 30.0) / players as f64;
            let size: u64 = std::fs::read_dir(&folder).unwrap().filter_map(|f| f.ok()?.metadata().ok()).map(|m| m.len()).sum();
            println!("  {:6.1}   {:9.1}   {:7.1}   {:15.2}   {:5.2}   {:5.1}   {:11.2}   {:11.1}   {:10.1}", (n + 1) as f64 / 1800.0, memory_mb(), size as f64 / 1.0e6, at(0.5), at(0.99), at(1.0), slow, kbit(news), kbit(sent));
            ms.clear();
            (sent, news, slow) = (0, 0, 0.0);
            if n + 1 == part * 4 {
                game.save();
                first = saved(&folder);
            }
        }
    }
    println!("asks: done, refused");
    done.iter().for_each(|(k, (a, b))| println!("  {k:<18} {a:7} {b:7}"));
    game.save();
    let mut why: Vec<_> = refused.into_iter().collect();
    why.sort_by_key(|w| std::cmp::Reverse(w.1));
    println!("commonest refusals: {:?}", &why[..why.len().min(12)]);
    println!("shots on foot heard, by all players: {shots}");
    println!("saved rows: after a fifth of the run, at the end");
    saved(&folder).iter().for_each(|(k, n)| println!("  {k:<18} {:7} {n:7}", first.get(k).copied().unwrap_or(0)));
    drop(game);
    let _ = std::fs::remove_dir_all(folder);
}
