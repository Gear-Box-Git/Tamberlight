//! How a new player begins: in the arrivals hall, with no ship until they have chosen a first job.

use glam::{DQuat, DVec3};
use std::path::Path;
use tl_core::{msg::*, ship::{FlightMode, PilotInput}, AccountId, FrameId, Pose, TxId};
use tl_jobs::{Content, Fact, ItemKind};
use tl_ledger::MemoryStorage;
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_world::body;

const ANN: AccountId = AccountId(1000);
type G = Game<MemoryStorage>;

fn content() -> Content {
    Content::load(&Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")).unwrap()
}
fn open(disk: &MemoryStorage, fights: bool) -> G {
    let ships = content().starts.iter().map(|s| s.ship.clone()).chain(["tern".into()]).map(|m| (m.clone(), tl_sim::cabin::ship_spec(&m).unwrap().clone())).collect();
    let mut g = Game::open(disk.clone(), content(), ships, 1_000).unwrap();
    g.start = Start::Hall;
    g.market = Some(tl_market::MarketSpec::standard());
    g.turn_on(Preview::Trade).unwrap();
    if fights {
        g.turn_on(Preview::Combat).unwrap();
    }
    g
}
fn begin(g: &mut G, who: AccountId, start: &str) -> Result<(), Refusal> {
    g.request(who, TxId(rand::random()), Action::Begin { start: start.into() })
}
/// Calls their ship up from the store under Corrin, for nothing, and waits for her.
fn call(g: &mut G, who: AccountId) {
    let ship = g.jobs().player(who).unwrap().first_ship;
    g.request(who, TxId(rand::random()), Action::Ships(tl_core::calls::ShipAsk::Call { ship, at_most: 0 })).unwrap();
    (0..8 * 30).for_each(|_| g.step(|_, _| Control::None));
}
fn in_a_hangar(g: &G, who: AccountId) -> bool {
    let (_, s) = g.ship(g.jobs().player(who).unwrap().first_ship).unwrap();
    tl_sim::pads(body::CORRIN).iter().any(|p| p.pos.distance(s.pose.pos) < 6.0) && g.bay_of(who).is_some()
}
/// What they were last told they can choose from.
fn starts(g: &mut G, who: AccountId) -> Option<Vec<String>> {
    g.take_out().into_iter().filter_map(|(w, m)| if let ToClient::Event(GameEvent::Begin { starts }) = m { (w == who).then_some(starts) } else { None }).next_back()
}
fn foot(g: &G, who: AccountId) -> Option<tl_foot::FootState> {
    match g.own_view(who)?.1 {
        Some(tl_sim::Own::Person { state, .. }) => Some(*state),
        _ => None,
    }
}
fn offers(g: &G, who: AccountId) -> Vec<String> {
    g.jobs().offers(who).into_iter().map(|o| o.def).collect()
}

#[test]
fn a_new_player_wakes_in_the_hall_and_owns_nothing_that_flies() {
    let mut g = open(&MemoryStorage::new(), false);
    g.join(ANN, "Ann").unwrap();
    let woke = foot(&g, ANN).unwrap();
    assert_eq!(woke.frame, FrameId::Body(body::CORRIN_RIM));
    assert!(g.jobs().ships_of(ANN).is_empty() && offers(&g, ANN).is_empty());
    let can = starts(&mut g, ANN).unwrap();
    assert_eq!(can, ["courier", "miner", "repairer", "surveyor", "racer", "pilot"], "no hunters where nobody fights");
    // They stay on their feet as the wheel turns.
    for _ in 0..300 {
        g.step(|_, _| Control::None);
    }
    assert!(foot(&g, ANN).unwrap().pos.distance(woke.pos) < 0.3);
    assert_eq!(begin(&mut g, ANN, "hunter"), Err(Refusal::Invalid));
    assert_eq!(begin(&mut g, ANN, "admiral"), Err(Refusal::Invalid));
    assert!(g.jobs().ships_of(ANN).is_empty());
}

#[test]
fn every_choice_brings_its_ship_and_its_job_once_whenever_the_server_dies() {
    for s in content().starts {
        let disk = MemoryStorage::new();
        let mut g = open(&disk, true);
        g.join(ANN, "Ann").unwrap();
        // Killed before choosing: still to choose, and standing where they were.
        drop(g);
        let mut g = open(&disk, true);
        g.join(ANN, "Ann").unwrap();
        assert_eq!(starts(&mut g, ANN).unwrap().len(), 7);
        begin(&mut g, ANN, &s.key).unwrap();
        assert_eq!(starts(&mut g, ANN), Some(vec![]));
        let credits = g.jobs().ledger().credits(ANN);
        // Asked again, or for another one too.
        begin(&mut g, ANN, &s.key).unwrap();
        let other = if s.key == "racer" { "miner" } else { "racer" };
        assert_eq!(begin(&mut g, ANN, other), Err(Refusal::NotAllowed));
        for again in 0..3 {
            let ship = g.jobs().player(ANN).unwrap().first_ship;
            assert_eq!(g.jobs().ships_of(ANN), [(ship, s.ship.clone())], "{}", s.key);
            // In the store until she is called, also through a restart.
            assert_eq!(in_a_hangar(&g, ANN), again == 2, "{}", s.key);
            if again == 1 {
                call(&mut g, ANN);
                assert!(in_a_hangar(&g, ANN), "{}", s.key);
            }
            assert_eq!(g.jobs().jobs_of(ANN).map(|j| j.def.as_str()).collect::<Vec<_>>(), [s.job.as_str()]);
            assert_eq!(g.jobs().ledger().credits(ANN), credits);
            g.save();
            drop(g);
            g = open(&disk, true);
            g.join(ANN, "Ann").unwrap();
            assert_eq!(starts(&mut g, ANN), Some(vec![]));
        }
    }
}

/// The rest of the board opens once it is done: see tests/begin.rs in tl-jobs.
#[test]
fn only_their_own_first_job_is_offered_and_again_if_given_up() {
    let all = content();
    let waits: Vec<_> = all.jobs.iter().filter(|(_, d)| d.trial && d.after.as_deref() == Some("first_delivery")).map(|(k, _)| k.clone()).collect();
    assert!(waits.len() > 5);
    for s in &all.starts {
        let mut g = open(&MemoryStorage::new(), true);
        g.join(ANN, "Ann").unwrap();
        begin(&mut g, ANN, &s.key).unwrap();
        let job = g.jobs().jobs_of(ANN).next().unwrap().id;
        g.request(ANN, TxId(rand::random()), Action::AbandonJob { job }).unwrap();
        let open = offers(&g, ANN);
        assert!(open.contains(&s.job), "{}: given up, it can be taken again", s.key);
        assert!(!all.starts.iter().any(|o| o.job != s.job && open.contains(&o.job)) && !waits.iter().any(|w| open.contains(w)), "{}: {open:?}", s.key);
    }
}

/// Worlds from before this keep their Tern and are asked nothing.
#[test]
fn whoever_has_a_tern_keeps_her() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk, false);
    g.start = Start::Flat;
    g.join(ANN, "Ann").unwrap();
    g.step(|_, _| Control::None);
    g.save();
    let old = foot(&g, ANN).unwrap();
    drop(g);
    let mut g = open(&disk, false);
    g.join(ANN, "Ann").unwrap();
    assert_eq!(starts(&mut g, ANN), Some(vec![]));
    let ship = g.jobs().player(ANN).unwrap().first_ship;
    assert!(matches!(&g.jobs().item(ship).unwrap().kind, ItemKind::Ship { model } if model == "tern"));
    assert!(foot(&g, ANN).unwrap().pos.distance(old.pos) < 0.5);
    assert!(offers(&g, ANN).contains(&"first_delivery".to_string()) && !offers(&g, ANN).contains(&"first_race".to_string()));
    assert_eq!(begin(&mut g, ANN, "racer"), Err(Refusal::NotAllowed));
    assert!(begin(&mut g, ANN, "").is_err() || g.jobs().ships_of(ANN).len() == 1);
}

#[test]
fn forty_who_come_at_once_stand_apart_on_the_floor() {
    let mut g = open(&MemoryStorage::new(), false);
    let all: Vec<_> = (0..40).map(|i| AccountId(2000 + i)).collect();
    for who in &all {
        g.join(*who, "Somebody").unwrap();
    }
    for _ in 0..60 {
        g.step(|_, _| Control::None);
    }
    let at: Vec<_> = all.iter().map(|w| foot(&g, *w).unwrap()).collect();
    for (i, a) in at.iter().enumerate() {
        assert_eq!(a.frame, FrameId::Body(body::CORRIN_RIM));
        for b in &at[..i] {
            assert!(a.pos.distance(b.pos) > 1.0, "{:?} and {:?}", a.pos, b.pos);
        }
        assert!(at.iter().all(|b| (b.up().dot(a.pos) - b.up().dot(b.pos)).abs() < 12.0));
    }
}

/// Round the gates on the small engines alone, in the racer, without a scratch.
#[test]
fn a_new_racer_gets_round_their_first_lap() {
    let mut g = open(&MemoryStorage::new(), false);
    g.join(ANN, "Ann").unwrap();
    begin(&mut g, ANN, "racer").unwrap();
    call(&mut g, ANN);
    let ship = g.jobs().player(ANN).unwrap().first_ship;
    let id = g.ship(ship).unwrap().0;
    let seat = tl_sim::cabin::cabin("arc_44").unwrap().seat("seat_pilot").unwrap().pos;
    g.move_person(ANN, Pose { frame: FrameId::Interior(id), pos: seat, rot: DQuat::IDENTITY });
    g.request(ANN, TxId(5), Action::Interact { target: id, point: "seat_pilot".into() }).unwrap();
    g.tell_jobs(Fact::Left { ship, station: "corrin" });
    let job = g.jobs().jobs_of(ANN).next().unwrap().id;
    let points = content().marks["first_race"].clone();
    let s = g.ship_mut(ship).unwrap();
    (s.pose.pos, s.vel, s.visible.gear, s.held) = (DVec3::new(0.0, -20.0, -600.0), Default::default(), 0.0, false);
    s.visible.mode = FlightMode::Work;
    let before = g.jobs().ledger().credits(ANN);
    for tick in 0.. {
        let Some(j) = g.jobs().job(job) else { break };
        let (mark, ..) = tl_jobs::marks::next(&points, j.stage, j.count()).unwrap();
        let s = g.ship(ship).unwrap().1;
        let (at, vel) = g.world.change_frame(&s.pose, &s.vel, mark.pose().frame, g.tick()).unwrap();
        let to = mark.pose().pos - at.pos;
        assert!(tick < 30 * 600, "still at gate {}, {:.0} m away", j.count(), to.length());
        let want = to.normalize_or_zero() * 45.0 - vel.linear;
        let input = PilotInput { translate: (at.rot.inverse() * want * 0.5).clamp_length_max(1.0), mode: FlightMode::Work, ..Default::default() };
        g.step(|_, _| Control::Pilot(input));
    }
    assert_eq!(g.ship(ship).unwrap().1.hull, 1.0);
    assert_eq!(g.jobs().ledger().credits(ANN) - before, content().jobs["first_race"].pay, "no clock, so the whole pay");
}
