//! Races and surveys in the running game, without a network.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{msg::*, person::ToolHead, ship::{FlightMode, PilotInput}, AccountId, FrameId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_foot::FootInput;
use tl_jobs::{marks::{By, Mark}, Content, Fact};
use tl_ledger::MemoryStorage;
use tl_server::{game::Game, preview::Preview};
use tl_world::World;

const ANN: AccountId = AccountId(1000);
type G = Game<MemoryStorage>;

fn content() -> Content {
    let mut c = Content::load(&Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")).unwrap();
    // Offered at once, not after other work.
    c.jobs.values_mut().filter(|d| d.trial).for_each(|d| d.after = None);
    c
}
fn open(disk: &MemoryStorage, now: u64) -> G {
    let mut g = Game::open(disk.clone(), content(), HashMap::from([("tern".to_string(), ShipSpec::tern())]), now).unwrap();
    g.start = tl_server::game::Start::Seat;
    g.market = Some(tl_market::MarketSpec::standard());
    g.turn_on(Preview::Trade).unwrap();
    g.offer_all_work(true);
    g
}
fn accept(g: &mut G, def: &str) -> u64 {
    let offer = g.jobs().offers(ANN).into_iter().find(|o| o.def == def).unwrap().id;
    g.request(ANN, TxId(rand::random()), Action::AcceptJob { offer }).unwrap();
    offer
}
fn marks(def: &str) -> Vec<Mark> {
    content().marks[def].clone()
}
/// Puts Ann's ship at a pose for a tick. How it is flown there is up to the pilot.
fn fly_to(g: &mut G, at: Pose) {
    let ship = g.jobs().player(ANN).unwrap().first_ship;
    let s = g.ship_mut(ship).unwrap();
    (s.pose, s.vel) = (at, Default::default());
    g.step(|_, _| Control::None);
}
fn counts(g: &mut G) -> Vec<u32> {
    g.take_out().into_iter().filter_map(|(_, m)| if let ToClient::Event(GameEvent::JobCount { done, .. }) = m { Some(done) } else { None }).collect()
}

/// No gate is inside a building or the ground, and none is out of a ship's reach of the last.
#[test]
fn every_point_is_in_the_clear() {
    let world = World::tamber();
    for (key, marks) in &content().marks {
        for (i, m) in marks.iter().enumerate() {
            let at = m.pose();
            let ground = tl_sim::ground_under(&world, &at, tl_core::Tick(0));
            match m.by {
                By::Ship => {
                    let far = tl_sim::scene().iter().filter(|b| b.pose.frame == at.frame && b.name != "vantry" && !b.name.starts_with("pit_")).map(|b| b.pose.pos.distance(at.pos)).fold(f64::INFINITY, f64::min);
                    assert!(far > 280.0 + m.radius, "{key} {i}: {far} m from a building");
                    // The port's own hangars line the canyon that the race goes down.
                    let pit = tl_sim::scene().iter().filter(|b| b.pose.frame == at.frame && b.name.starts_with("pit_")).map(|b| b.pose.pos.distance(at.pos)).fold(f64::INFINITY, f64::min);
                    assert!(pit > 200.0 + m.radius, "{key} {i}: {pit} m from a hangar");
                    assert!(ground.is_none_or(|g| g.height > m.radius + 40.0), "{key} {i}: {ground:?}");
                    assert!(m.under.is_none_or(|y| y > at.pos.y + m.radius), "{key} {i}: seen while going through it");
                    if let Some(o) = marks[..i].last().filter(|o| o.step == m.step) {
                        let apart = o.pose().pos.distance(at.pos);
                        assert!((m.radius * 2.0..1_600.0).contains(&apart), "{key} {i}: {apart} m from the last");
                    }
                }
                By::Tool(_) => assert!(ground.is_some_and(|g| g.height < 3.0), "{key} {i}: nobody can stand by it, {ground:?}"),
                By::Foot | By::Boarding => assert!(ground.is_some_and(|g| g.height.abs() < 0.6), "{key} {i}: not on the floor, {ground:?}"),
                By::Landed => {}
            }
        }
    }
}

#[test]
fn a_race_counts_gates_in_order_and_pays_by_the_clock() {
    let def = "racing_round_the_ring";
    for (seconds, percent) in [(70, 100), (100, 85), (1_000, 50)] {
        let disk = MemoryStorage::new();
        let mut g = open(&disk, 1_000);
        g.join(ANN, "Ann").unwrap();
        g.step(|_, _| Control::None);
        let job = accept(&mut g, def);
        let gates = marks(def);
        let ship = g.jobs().player(ANN).unwrap().first_ship;
        g.tell_jobs(Fact::Left { ship, station: "corrin" });
        assert_eq!(g.jobs().job(job).unwrap().stage, 2);
        g.take_out();
        fly_to(&mut g, gates[3].pose());
        assert!(counts(&mut g).is_empty(), "the fourth gate first is no use");
        for m in &gates[..4] {
            fly_to(&mut g, m.pose());
        }
        assert_eq!(counts(&mut g), [1, 2, 3, 4]);
        // Killed half way round: the gates and the clock are kept.
        drop(g);
        let mut g = open(&disk, 1_000 + seconds);
        g.join(ANN, "Ann").unwrap();
        let seated = g.request(ANN, TxId(rand::random()), Action::ListJobs);
        assert!(seated.is_ok());
        let card = g.take_out().into_iter().find_map(|(_, m)| if let ToClient::Event(GameEvent::Jobs { active, .. }) = m { active.into_iter().next() } else { None }).unwrap();
        assert_eq!((card.stage, card.done), (2, 4));
        let before = g.jobs().ledger().credits(ANN);
        for m in &gates[4..] {
            fly_to(&mut g, m.pose());
        }
        assert!(g.jobs().job(job).is_none());
        assert_eq!(g.jobs().ledger().credits(ANN) - before, g.jobs().content().jobs[def].pay * percent / 100, "after {seconds} s");
    }
}

/// A layer of air adds many kilograms at once, and the next one is found from the kilograms so far.
#[test]
fn scooping_counts_kilograms_and_pays() {
    let def = "fuel_skimming_a_breath_for_the_ring";
    let mut g = open(&MemoryStorage::new(), 1_000);
    g.join(ANN, "Ann").unwrap();
    g.step(|_, _| Control::None);
    accept(&mut g, def);
    let ship = g.jobs().player(ANN).unwrap().first_ship;
    g.tell_jobs(Fact::Left { ship, station: "vantry" });
    let before = g.jobs().ledger().credits(ANN);
    g.take_out();
    let points = marks(def);
    for m in &points[..3] {
        for _ in 0..310 {
            fly_to(&mut g, m.pose());
        }
    }
    assert_eq!(counts(&mut g), [200, 400]);
    assert_eq!(g.jobs().ledger().credits(ANN), before, "the Ring has to get its air first");
    sit_down(&mut g, ship);
    land(&mut g, ship, tl_world::body::CORRIN);
    wait(&mut g, 6);
    let fine = g.jobs().content().new_player.landing_fine; // nobody called the tower here
    assert_eq!(g.jobs().ledger().credits(ANN) - before, g.jobs().content().jobs[def].pay - fine);
}

#[test]
fn a_ship_has_to_stay_for_a_survey() {
    let def = "surveying_the_ring_from_outside";
    let mut g = open(&MemoryStorage::new(), 1_000);
    g.join(ANN, "Ann").unwrap();
    g.step(|_, _| Control::None);
    accept(&mut g, def);
    let ship = g.jobs().player(ANN).unwrap().first_ship;
    g.tell_jobs(Fact::Left { ship, station: "corrin" });
    g.take_out();
    let at = marks(def)[0].pose();
    let away = Pose { pos: at.pos * 2.0, ..at };
    for _ in 0..200 {
        fly_to(&mut g, at);
    }
    fly_to(&mut g, away);
    for _ in 0..200 {
        fly_to(&mut g, at);
    }
    assert!(counts(&mut g).is_empty(), "twice six seconds is not eight");
    for _ in 0..50 {
        fly_to(&mut g, at);
    }
    assert_eq!(counts(&mut g), [1]);
}

/// Every job done with the hand tool, from the board to the pay, each point from a spot where a person
/// can stand, and never with the wrong tool.
#[test]
fn work_with_the_hand_tool_is_done_point_by_point() {
    let all = content();
    let by_hand = all.marks.iter().filter(|(k, m)| m.iter().all(|m| matches!(m.by, By::Tool(_) | By::Foot)) && !all.cases.contains_key(*k) && all.jobs[*k].crates == 0);
    let mut played = 0;
    for (def, marks) in by_hand {
        let mut g = open(&MemoryStorage::new(), 1_000);
        g.join(ANN, "Ann").unwrap();
        g.step(|_, _| Control::None);
        g.move_person(ANN, marks[0].pose()); // a job in a hurry is taken where it starts
        let job = accept(&mut g, def);
        // A new player's first job begins with the flight there.
        if g.jobs().content().begun_with(def).is_some() {
            let ship = g.jobs().player(ANN).unwrap().first_ship;
            g.tell_jobs(Fact::Sat { who: ANN, ship });
            g.tell_jobs(Fact::Landed { ship, station: "vantry" });
        }
        let before = g.jobs().ledger().credits(ANN);
        for (i, m) in marks.iter().enumerate() {
            let there = m.pose();
            let n = marks[..i].iter().filter(|o| o.step == m.step).count() as u32;
            let state = |g: &G| g.jobs().job(job).map(|j| (j.stage, j.count()));
            assert_eq!(state(&g), Some((m.step, n)), "{def} {i}");
            let By::Tool(head) = m.by else {
                g.move_person(ANN, there);
                for _ in 0..((m.seconds + 1.0) * 30.0) as u32 {
                    g.step(|_, _| Control::Foot(FootInput::default()));
                }
                assert_ne!(state(&g), Some((m.step, n)), "{def} {i}: nobody can walk to it");
                continue;
            };
            let work = |g: &mut G, tool, side: DVec3| {
                let feet = Pose { frame: there.frame, pos: (there.pos + side * 1.8).with_y(0.35), rot: DQuat::IDENTITY };
                g.move_person(ANN, feet);
                let look = m.aim().pos - (feet.pos + DVec3::Y * 1.4);
                let input = FootInput { tool: Some(tool), trigger: true, yaw: (-look.x).atan2(-look.z), pitch: (look.y / look.length()).asin(), ..Default::default() };
                for _ in 0..((m.seconds + 1.0) * 30.0) as u32 {
                    g.step(|_, _| Control::Foot(input));
                }
            };
            work(&mut g, if head == ToolHead::Med { ToolHead::Scan } else { ToolHead::Med }, DVec3::X);
            assert_eq!(state(&g), Some((m.step, n)), "{def} {i}: the wrong tool did it");
            let done = [DVec3::X, DVec3::NEG_X, DVec3::Z, DVec3::NEG_Z].into_iter().any(|side| {
                work(&mut g, head, side);
                state(&g) != Some((m.step, n))
            });
            assert!(done, "{def} {i}: nobody can reach it");
        }
        assert_eq!(g.jobs().jobs_of(ANN).count(), 0, "{def}");
        assert_eq!(g.jobs().ledger().credits(ANN) - before, all.jobs[def].pay, "{def}");
        played += 1;
    }
    assert!(played >= 9);
}

/// Sets a ship down on a port's first pad, as if it had come from far away.
fn land(g: &mut G, ship: tl_core::ItemId, port: u16) {
    let ground = port == tl_world::body::VANTRY;
    let pad = tl_sim::pads(port)[0];
    let above = Pose { pos: pad.pos + DVec3::Y * if ground { 30.0 } else { 4.0 }, ..pad };
    let home = FrameId::Body(if ground { tl_world::body::ORU } else { port });
    let (above, _) = g.world.change_frame(&above, &Default::default(), home, g.tick()).unwrap();
    // Clear of the ground first, or the server never sees it leave.
    let mode = if ground { FlightMode::Air } else { FlightMode::Work };
    g.ship_mut(ship).unwrap().pose = Pose { pos: above.pos + above.rot * DVec3::Y * 1_000.0, ..above };
    g.step(|_, _| Control::Pilot(PilotInput { mode, ..Default::default() }));
    let s = g.ship_mut(ship).unwrap();
    (s.pose, s.vel, s.visible.panels) = (above, Default::default(), 0.0);
    s.visible.mode = mode;
    let down = PilotInput { translate: if ground { DVec3::NEG_Y * 0.4 } else { DVec3::ZERO }, lift_engines: ground, gear_down: true, mode, ..Default::default() };
    for _ in 0..1_800 {
        g.step(|_, _| Control::Pilot(down));
        if g.ship(ship).unwrap().1.on_ground() {
            return;
        }
    }
    let s = g.ship(ship).unwrap().1;
    panic!("never came down at {port}: {:?} {:?}, pad {pad:?}", s.pose, s.vel);
}
/// Into the pilot's seat.
fn sit_down(g: &mut G, ship: tl_core::ItemId) {
    let id = g.ship(ship).unwrap().0;
    let seat = tl_sim::cabin::cabin("tern").unwrap().seat("seat_pilot").unwrap().pos;
    g.move_person(ANN, Pose { frame: FrameId::Interior(id), pos: seat, rot: DQuat::IDENTITY });
    g.request(ANN, TxId(rand::random()), Action::Interact { target: id, point: "seat_pilot".into() }).unwrap();
}
fn stage(g: &G, job: u64) -> Option<(u8, u32)> {
    g.jobs().job(job).map(|j| (j.stage, j.count()))
}
fn wait(g: &mut G, seconds: u32) {
    for _ in 0..seconds * 30 {
        g.step(|_, _| Control::None);
    }
}

#[test]
fn passengers_come_aboard_and_are_set_down() {
    use tl_world::body::{CORRIN, VANTRY};
    // Home from Vantry: nobody boards until a ship stands there, nor gets off anywhere else.
    let mut g = open(&MemoryStorage::new(), 1_000);
    g.join(ANN, "Ann").unwrap();
    g.step(|_, _| Control::None);
    let ship = g.jobs().player(ANN).unwrap().first_ship;
    let def = "passengers_the_late_shift";
    let job = accept(&mut g, def);
    let points = marks(def);
    g.move_person(ANN, points[0].pose());
    wait(&mut g, 4);
    assert_eq!(stage(&g, job), Some((0, 0)), "aboard what?");
    sit_down(&mut g, ship);
    land(&mut g, ship, VANTRY);
    for m in &points[..3] {
        g.move_person(ANN, m.pose());
        wait(&mut g, 3);
    }
    assert_eq!(stage(&g, job).unwrap().0, 1);
    for fact in [Fact::Sat { who: ANN, ship }, Fact::Cleared { ship, station: "vantry" }, Fact::Left { ship, station: "vantry" }, Fact::Burning { ship }] {
        g.tell_jobs(fact);
    }
    wait(&mut g, 4);
    assert_eq!(stage(&g, job), Some((4, 0)), "still at Vantry");
    let before = g.jobs().ledger().credits(ANN);
    sit_down(&mut g, ship);
    land(&mut g, ship, CORRIN);
    wait(&mut g, 4);
    assert_eq!(stage(&g, job), None);
    assert!(g.jobs().ledger().credits(ANN) > before);

    // Down from Corrin, and on foot to the street.
    let mut g = open(&MemoryStorage::new(), 1_000);
    g.join(ANN, "Ann").unwrap();
    g.step(|_, _| Control::None);
    let ship = g.jobs().player(ANN).unwrap().first_ship;
    let def = "passengers_first_time_down";
    let job = accept(&mut g, def);
    wait(&mut g, 8);
    assert_eq!(stage(&g, job).unwrap().0, 1);
    for fact in [Fact::Left { ship, station: "corrin" }, Fact::Burning { ship }, Fact::InAir { ship, body: "oru" }, Fact::Landed { ship, station: "vantry" }] {
        g.tell_jobs(fact);
    }
    assert_eq!(stage(&g, job).unwrap().0, 5);
    g.move_person(ANN, marks(def)[1].pose());
    wait(&mut g, 3);
    assert_eq!(stage(&g, job), None);
}

/// Every course flown on the ship's own controls by a careful pilot who uses only the small engines,
/// or the lift engines in air. They must get round without a scratch, for more than the least pay and
/// less than the best.
#[test]
fn a_careful_pilot_gets_round_every_course() {
    for (def, station) in [("racing_round_the_ring", "corrin"), ("racing_up_and_over", "corrin"), ("racing_down_the_canyon", "vantry"), ("surveying_the_ring_from_outside", "corrin"), ("fuel_skimming_a_breath_for_the_ring", "vantry")] {
        let mut g = open(&MemoryStorage::new(), 1_000);
        g.join(ANN, "Ann").unwrap();
        g.step(|_, _| Control::None);
        let job = accept(&mut g, def);
        let ship = g.jobs().player(ANN).unwrap().first_ship;
        g.tell_jobs(Fact::Left { ship, station });
        let points = marks(def);
        let first = points[0].pose();
        let back = (first.pos - points[1].pose().pos).normalize() * 300.0;
        let start = Pose { pos: first.pos + back.with_y(0.0), ..first };
        let ground = station == "vantry";
        let home = FrameId::Body(if ground { tl_world::body::ORU } else { tl_world::body::CORRIN });
        let (start, _) = g.world.change_frame(&start, &Default::default(), home, g.tick()).unwrap();
        let s = g.ship_mut(ship).unwrap();
        (s.pose, s.vel, s.visible.gear) = (start, Default::default(), 0.0);
        s.visible.mode = if ground { FlightMode::Air } else { FlightMode::Work };
        let mut ticks = 0;
        let mut clock = 0;
        while let Some(j) = g.jobs().job(job) {
            let Some((mark, n, _)) = tl_jobs::marks::next(&points, j.stage, j.count()) else { break };
            clock += u32::from(n > 0);
            let s = g.ship(ship).unwrap().1;
            let (at, vel) = g.world.change_frame(&s.pose, &s.vel, first.frame, g.tick()).unwrap();
            let to = mark.pose().pos - at.pos;
            // Slow enough to stop at a point that has to be held.
            let most = if mark.seconds > 0.0 { (to.length() * 0.12).min(40.0) } else { 45.0 };
            let want = to.normalize_or_zero() * most - vel.linear;
            let input = PilotInput { translate: (at.rot.inverse() * want * 0.5).clamp_length_max(1.0), mode: s.visible.mode, lift_engines: ground, ..Default::default() };
            g.step(|_, _| Control::Pilot(input));
            ticks += 1;
            assert!(ticks < 30 * 900, "{def}: still at point {n}, {:.0} m away at {:.0} m/s", to.length(), vel.linear.length());
        }
        assert_eq!(g.ship(ship).unwrap().1.hull, 1.0, "{def}");
        let seconds = clock / 30;
        if let Some(score) = &g.jobs().content().jobs[def].score {
            let percent = score.percent(Some(seconds));
            assert!(percent > score.otherwise && percent < 100, "{def}: {seconds} s earns {percent} percent");
        }
    }
}

/// Every case solved by reading the notes, with one wrong name on the way, and a restart in the middle.
#[test]
fn a_case_is_solved_from_what_was_found_out() {
    let all = content();
    let mut picked = std::collections::BTreeSet::new();
    for (def, case) in all.cases.iter().flat_map(|c| [c; 6]) {
        let disk = MemoryStorage::new();
        let mut g = open(&disk, 1_000);
        g.join(ANN, "Ann").unwrap();
        g.step(|_, _| Control::None);
        let job = accept(&mut g, def);
        let before = g.jobs().ledger().credits(ANN);
        let hold_from = |g: &mut G, m: &Mark, seconds: f64, side: DVec3| {
            let feet = Pose { frame: m.pose().frame, pos: (m.pose().pos + side * 1.8).with_y(0.35), rot: DQuat::IDENTITY };
            g.move_person(ANN, feet);
            let look = m.aim().pos - (feet.pos + DVec3::Y * 1.4);
            let input = FootInput { tool: Some(ToolHead::Scan), trigger: true, yaw: (-look.x).atan2(-look.z), pitch: (look.y / look.length()).asin(), ..Default::default() };
            for _ in 0..(seconds * 30.0) as u32 {
                g.step(|_, _| Control::Foot(input));
            }
        };
        let hold = |g: &mut G, m: &Mark, seconds: f64| hold_from(g, m, seconds, DVec3::X);
        // From whichever side has room to stand.
        let scan = |g: &mut G, m: &Mark, seconds: f64| {
            let before = stage(g, job);
            assert!([DVec3::X, DVec3::NEG_X, DVec3::Z, DVec3::NEG_Z].into_iter().any(|side| {
                hold_from(g, m, seconds, side);
                stage(g, job) != before
            }), "{def}: cannot scan {m:?}");
        };
        let notes = |g: &mut G| {
            g.take_out().into_iter().filter_map(|(_, m)| if let ToClient::Event(GameEvent::Jobs { active, .. }) = m { active.into_iter().next() } else { None }).next_back().map(|c| c.notes)
        };
        for m in &all.marks[def][..case.clues.len()] {
            scan(&mut g, m, 3.5);
        }
        assert_eq!(notes(&mut g).unwrap().len(), case.clues.len(), "{def}: the clues and nothing else");
        drop(g);
        let mut g = open(&disk, 1_000);
        g.join(ANN, "Ann").unwrap();
        for m in &all.marks[def][case.clues.len()..] {
            scan(&mut g, m, 2.5);
        }
        // Work it out as a player does, from the words alone.
        let known = notes(&mut g).unwrap();
        let (clues, people) = known.split_at(case.clues.len());
        let found: Vec<&str> = clues.iter().map(|c| c.split_once(": ").unwrap().1.trim_end_matches('.')).collect();
        let fits: Vec<usize> = (0..people.len()).filter(|i| found.iter().all(|f| people[*i].contains(f))).collect();
        let [culprit] = fits[..] else { panic!("{def}: {known:?} fits {fits:?}") };
        assert_eq!(g.cases().unwrap().culprit(job), Some(culprit));
        picked.insert((def, culprit));

        let at: Vec<Mark> = case.people(2, 5.0).collect();
        let wrong = (culprit + 1) % at.len();
        hold(&mut g, &at[wrong], 4.0);
        assert_eq!(g.jobs().job(job).unwrap().lost, 0, "only a look");
        hold(&mut g, &at[wrong], 12.0);
        let loses = all.jobs[def].mishaps[0].loses;
        assert_eq!(g.jobs().job(job).unwrap().lost, loses, "{def}: once for each person");
        let known = notes(&mut g).unwrap();
        assert!(known.iter().any(|n| *n == format!("It was not {}.", case.suspects[wrong].name)) && known.last().unwrap().contains(&format!("lost {loses} percent")), "{known:?}");
        hold(&mut g, &at[culprit], 5.5);
        assert!(g.jobs().job(job).is_none(), "{def}");
        assert_eq!(g.jobs().ledger().credits(ANN) - before, all.jobs[def].pay * i64::from(100 - loses) / 100);
    }
    assert!(picked.len() > 2, "the same one every time: {picked:?}");
}

/// Whoever runs out of time hears so, before the job goes from their list.
#[test]
fn a_job_out_of_time_says_why_it_is_over() {
    let disk = MemoryStorage::new();
    let mut g = open(&disk, 1_000);
    g.join(ANN, "Ann").unwrap();
    g.step(|_, _| Control::None);
    let job = accept(&mut g, "courier_blood_run");
    let card = |g: &mut G| {
        g.take_out();
        g.request(ANN, TxId(rand::random()), Action::ListJobs).unwrap();
        g.take_out().into_iter().find_map(|(_, m)| if let ToClient::Event(GameEvent::Jobs { active, .. }) = m { active.into_iter().next() } else { None }).unwrap()
    };
    let first = card(&mut g);
    assert_eq!((first.late_in, first.ends_in), (None, Some(32 * 60)));
    g.set_now(1_000 + 31 * 60);
    assert_eq!(card(&mut g).ends_in, Some(60));
    g.set_now(1_000 + 32 * 60);
    for _ in 0..300 {
        g.step(|_, _| Control::None);
    }
    let said: Vec<_> = g.take_out().into_iter().filter_map(|(_, m)| if let ToClient::Event(e @ (GameEvent::JobLost { .. } | GameEvent::Jobs { .. })) = m { Some(e) } else { None }).collect();
    assert_eq!(said[0], GameEvent::JobLost { job, why: tl_core::msg::JobLoss::TimeUp });
    assert!(matches!(&said[1], GameEvent::Jobs { active, .. } if active.is_empty()));
}
