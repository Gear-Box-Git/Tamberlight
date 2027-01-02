//! Friends who fly a long burn together, inside one shell. FLT-008.

use glam::{DQuat, DVec3};
use std::{collections::{HashMap, HashSet}, path::Path};
use tl_core::{
    msg::*,
    shell::{Mate, ShellEnd, ShellNews},
    ship::{FlightMode, PilotInput},
    social::{SocialAsk, Whom},
    test::TestAsk,
    AccountId, EntityId, FrameId, Pose, TxId,
};
use tl_flight::{ShipSpec, ShipState};
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_world::{body, Environment, World};

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
const CAT: AccountId = AccountId(1002);
type World_ = Game<MemoryStorage>;
type Told = Vec<(AccountId, ShellNews)>;

fn go() -> PilotInput {
    PilotInput { mode: FlightMode::Travel, throttle: 1.0, panels_open: true, ..Default::default() }
}
/// In travel mode with the lever shut: what somebody does who leaves the burn to the other.
fn wait() -> PilotInput {
    PilotInput { throttle: 0.0, ..go() }
}

fn open(disk: &MemoryStorage) -> World_ {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let mut ships = HashMap::new();
    for f in std::fs::read_dir(data.join("ships")).unwrap().map(|f| f.unwrap().path()).filter(|p| p.extension().is_some_and(|e| e == "ron")) {
        ships.insert(f.file_stem().unwrap().to_string_lossy().into_owned(), ShipSpec::from_ron(&std::fs::read_to_string(&f).unwrap()).unwrap());
    }
    let mut game = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_000).unwrap();
    game.start = Start::Seat;
    game.allow_tests();
    game.social = Some(tl_social::Rules::load(&data).unwrap());
    game.turn_on(Preview::Social).unwrap();
    game
}

fn item(game: &World_, who: AccountId) -> tl_core::ItemId {
    game.jobs().player(who).unwrap().first_ship
}
fn id(game: &World_, who: AccountId) -> EntityId {
    game.ship(item(game, who)).unwrap().0
}
fn ship(game: &World_, who: AccountId) -> &ShipState {
    game.ship(item(game, who)).unwrap().1
}
fn ask(game: &mut World_, who: AccountId, action: Action) -> Result<(), Refusal> {
    game.request(who, TxId(rand::random()), action)
}
fn plot(game: &mut World_, who: AccountId, to: Option<u16>) {
    ask(game, who, Action::PlotBurn { to }).unwrap();
}
fn along(game: &mut World_, who: AccountId, with: AccountId) -> Result<(), Refusal> {
    let with = id(game, with);
    ask(game, who, Action::FlyAlong { with })
}
fn lit(game: &World_, who: AccountId) -> bool {
    ship(game, who).burn.is_some_and(|b| b.elapsed.is_some())
}
fn in_system(game: &World_, who: AccountId) -> DVec3 {
    let s = ship(game, who);
    game.world.change_frame(&s.pose, &s.vel, FrameId::System, game.tick()).unwrap().0.pos
}
fn apart(game: &World_, a: AccountId, b: AccountId) -> f64 {
    in_system(game, a).distance(in_system(game, b))
}

fn put(game: &mut World_, who: AccountId, pos: DVec3) {
    let item = item(game, who);
    let s = game.ship_mut(item).unwrap();
    s.pose = Pose { frame: FrameId::System, pos, rot: DQuat::IDENTITY };
    s.vel = Default::default();
}

/// In open space off the Ring.
fn off_corrin(game: &World_) -> DVec3 {
    World::tamber().body_pose(body::CORRIN, game.tick()).pos + DVec3::Z * 60_000.0
}

fn step(game: &mut World_, hands: impl Fn(AccountId) -> PilotInput) -> Told {
    game.step(|who, _| Control::Pilot(hands(who)));
    game.take_out().into_iter().filter_map(|(a, m)| if let ToClient::Event(GameEvent::Shell(n)) = m { Some((a, n)) } else { None }).collect()
}
fn run(game: &mut World_, ticks: u32, hands: impl Fn(AccountId) -> PilotInput) -> Told {
    (0..ticks).flat_map(|_| step(game, &hands)).collect()
}
/// Ann's lever is open, and nobody else touches theirs.
fn ann_goes(who: AccountId) -> PilotInput {
    if who == ANN { go() } else { wait() }
}

fn befriend(game: &mut World_, a: (AccountId, &str), b: (AccountId, &str)) {
    for (me, them) in [(a, b), (b, a)] {
        ask(game, me.0, Action::Social(SocialAsk::Befriend(Whom::Named(them.1.into())))).unwrap();
    }
}

/// Ann and Bob are friends and Cat knows nobody, each at the controls of their own ship off the Ring.
fn three(disk: &MemoryStorage) -> World_ {
    let mut game = open(disk);
    for (who, name) in [(ANN, "Ann"), (BOB, "Bob"), (CAT, "Cat")] {
        game.join(who, name).unwrap();
    }
    befriend(&mut game, (ANN, "Ann"), (BOB, "Bob"));
    let at = off_corrin(&game);
    for (who, off) in [(ANN, DVec3::ZERO), (BOB, DVec3::new(500.0, 200.0, 300.0)), (CAT, DVec3::new(-900.0, 0.0, 0.0))] {
        put(&mut game, who, at + off);
    }
    // Long enough to see each other, and for the heat panels to open.
    run(&mut game, 30 * 12, |_| wait());
    game
}

/// Until Ann is under way.
fn light(game: &mut World_, hands: impl Fn(AccountId) -> PilotInput) -> Told {
    let mut told = Vec::new();
    for _ in 0..30 * 90 {
        if lit(game, ANN) {
            return told;
        }
        told.extend(step(game, &hands));
    }
    panic!("never lit");
}

fn left(told: &Told, who: AccountId) -> Vec<(Option<String>, ShellEnd)> {
    told.iter().filter_map(|(a, n)| match n { ShellNews::Left { who: about, why } if *a == who => Some((about.clone(), *why)), _ => None }).collect()
}
/// The last that somebody was told of who flies with them, whether they lead, and who they could go along with.
fn now(told: &Told, who: AccountId) -> Option<(Vec<String>, bool, Vec<String>)> {
    let names = |m: &[Mate]| m.iter().map(|m| m.name.clone()).collect::<Vec<_>>();
    told.iter().rev().find_map(|(a, n)| match n { ShellNews::Now { with, leads, offers } if *a == who => Some((names(with), *leads, names(offers))), _ => None })
}

/// The line's own "Accept".
#[test]
fn two_friends_burn_together_and_arrive_within_a_kilometre() {
    let mut game = three(&MemoryStorage::new());
    plot(&mut game, ANN, Some(body::VANTRY));
    let told = run(&mut game, 31, |_| wait());
    assert_eq!(now(&told, BOB), Some((vec![], false, vec!["Ann".into()])), "Bob hears that he could go along");
    assert_eq!(now(&told, CAT), None, "a stranger is told nothing");
    along(&mut game, BOB, ANN).unwrap();
    along(&mut game, BOB, ANN).unwrap();
    let told = run(&mut game, 1, |_| wait());
    assert_eq!(now(&told, BOB), Some((vec!["Ann".into()], false, vec![])));
    assert_eq!(now(&told, ANN), Some((vec!["Bob".into()], true, vec![])));
    // Bob's lever does nothing by itself.
    run(&mut game, 30 * 40, |who| if who == BOB { go() } else { wait() });
    assert!(!lit(&game, BOB) && !lit(&game, ANN));

    let fuel = [ANN, BOB].map(|w| ship(&game, w).fuel);
    light(&mut game, ann_goes);
    assert!(lit(&game, BOB), "both on the same tick");
    let (a, b) = (ship(&game, ANN).burn.unwrap(), ship(&game, BOB).burn.unwrap());
    assert_eq!((a.duration, a.elapsed, a.bend), (b.duration, b.elapsed, b.bend));
    let (mut nearest, mut farthest, mut ticks) = (f64::INFINITY, 0.0f64, 0);
    while lit(&game, ANN) || lit(&game, BOB) {
        assert_eq!(lit(&game, ANN), lit(&game, BOB), "they arrive together");
        let gap = apart(&game, ANN, BOB);
        (nearest, farthest, ticks) = (nearest.min(gap), farthest.max(gap), ticks + 1);
        let told = step(&mut game, ann_goes);
        assert!(left(&told, ANN).is_empty() && left(&told, BOB).is_empty(), "{told:?}");
    }
    assert!(ticks > 30 * 119, "a whole burn");
    assert!(nearest > 140.0 && farthest < 1_000.0, "{nearest:.0} to {farthest:.0} m apart on the way");
    let end = apart(&game, ANN, BOB);
    assert!((140.0..1_000.0).contains(&end), "arrived {end:.0} m apart");
    for (who, before) in [ANN, BOB].into_iter().zip(fuel) {
        let s = ship(&game, who);
        assert_eq!(s.pose.frame, FrameId::Body(body::ORU));
        assert!(s.hull > 0.999);
        let used = before - s.fuel;
        assert!((used / a.fuel(&ShipSpec::tern()) - 1.0).abs() < 0.05, "each pays for itself: {used}");
    }
    let told = run(&mut game, 31, |_| wait());
    assert_eq!(now(&told, BOB), None, "nothing more to say");
}

#[test]
fn only_a_friend_near_by_with_a_course_can_be_joined() {
    let mut game = three(&MemoryStorage::new());
    assert_eq!(along(&mut game, BOB, ANN), Err(Refusal::Invalid), "she has no course");
    assert_eq!(along(&mut game, BOB, BOB), Err(Refusal::Invalid));
    plot(&mut game, ANN, Some(body::VANTRY));
    let before = ship(&game, CAT).clone();
    assert_eq!(along(&mut game, CAT, ANN), Err(Refusal::NotAllowed), "a stranger");
    assert_eq!(*ship(&game, CAT), before);
    assert_eq!(ask(&mut game, BOB, Action::FlyAlong { with: EntityId(987_654) }), Err(Refusal::Gone));

    // Blocked counts as strangers again.
    ask(&mut game, ANN, Action::Social(SocialAsk::Block { who: Whom::Named("Bob".into()), yes: true })).unwrap();
    assert_eq!(along(&mut game, BOB, ANN), Err(Refusal::NotAllowed));
    ask(&mut game, ANN, Action::Social(SocialAsk::Block { who: Whom::Named("Bob".into()), yes: false })).unwrap();
    befriend(&mut game, (ANN, "Ann"), (BOB, "Bob"));

    let at = in_system(&game, ANN);
    put(&mut game, BOB, at + DVec3::Y * 2_500.0);
    assert_eq!(along(&mut game, BOB, ANN), Err(Refusal::TooFar));
    // Out of sight is the same as not there, whoever it is.
    put(&mut game, BOB, at + DVec3::Y * 400_000.0);
    run(&mut game, 30, |_| wait());
    assert_eq!(along(&mut game, BOB, ANN), Err(Refusal::Gone));

    put(&mut game, BOB, at + DVec3::Y * 500.0);
    run(&mut game, 30, |_| wait());
    let tank = item(&game, BOB);
    let full = std::mem::replace(&mut game.ship_mut(tank).unwrap().fuel, 20.0);
    assert_eq!(along(&mut game, BOB, ANN), Err(Refusal::NoFuel));
    assert!(ship(&game, BOB).burn.is_none());
    game.ship_mut(tank).unwrap().fuel = full;
    light(&mut game, ann_goes);
    assert_eq!(along(&mut game, BOB, ANN), Err(Refusal::Busy), "she has left");
}

#[test]
fn either_can_drop_out_and_the_other_goes_on() {
    for (drops, goes) in [(BOB, ANN), (ANN, BOB)] {
        let mut game = three(&MemoryStorage::new());
        plot(&mut game, ANN, Some(body::VANTRY));
        along(&mut game, BOB, ANN).unwrap();
        light(&mut game, ann_goes);
        run(&mut game, 30 * 60, ann_goes);
        assert!(lit(&game, ANN) && lit(&game, BOB));
        // Out of travel mode, as from any burn.
        let stop = |who| if who == drops { PilotInput { mode: FlightMode::Work, ..wait() } } else { ann_goes(who) };
        let told = run(&mut game, 30, stop);
        assert!(ship(&game, drops).burn.is_none() && lit(&game, goes), "{drops:?} drops out");
        assert!(ship(&game, drops).vel.linear.length() < 3_000.0, "at its ordinary speed");
        assert_eq!(left(&told, BOB), if drops == ANN { vec![(None, ShellEnd::OnAlone)] } else { vec![] });
        assert_eq!(now(&told, goes), Some((vec![], false, vec![])), "flying alone");
        let end = ship(&game, goes).burn.unwrap().to;
        while lit(&game, goes) {
            step(&mut game, stop);
        }
        assert!(in_system(&game, goes).distance(end) < 50.0, "and arrives");
        assert_eq!(ship(&game, goes).pose.frame, FrameId::Body(body::ORU));
    }
}

#[test]
fn whoever_is_not_ready_is_left_behind_and_told() {
    let work = PilotInput { mode: FlightMode::Work, ..wait() };
    for (what, bob, left_in_tank, far, why) in [
        ("short of fuel", wait(), 1_000.0, 0.0, ShellEnd::Fuel),
        ("out of fuel", wait(), 0.0, 0.0, ShellEnd::Fuel),
        ("panels shut", wait(), 1.0e9, 0.0, ShellEnd::NotReady),
        ("in work mode", work, 1.0e9, 0.0, ShellEnd::NotReady),
        ("drifted off", wait(), 1.0e9, 6_000.0, ShellEnd::Apart),
    ] {
        let mut game = three(&MemoryStorage::new());
        plot(&mut game, ANN, Some(body::VANTRY));
        along(&mut game, BOB, ANN).unwrap();
        let item = item(&game, BOB);
        let s = game.ship_mut(item).unwrap();
        s.fuel = s.fuel.min(left_in_tank);
        s.pose.pos += DVec3::Y * far;
        let hands = |who| if who == BOB { bob } else { ann_goes(who) };
        let mut told = Told::new();
        while !lit(&game, ANN) {
            if what == "panels shut" {
                // They open by themselves in travel mode, but he was late for that.
                game.ship_mut(item).unwrap().visible.panels = 0.5;
            }
            told.extend(step(&mut game, hands));
        }
        assert!(ship(&game, BOB).burn.is_none(), "{what}: he stays");
        assert_eq!(left(&told, BOB), [(None, why)], "{what}");
        assert_eq!(left(&told, ANN), [(Some("Bob".into()), why)], "{what}");
        run(&mut game, 30 * 20, hands);
        assert!(lit(&game, ANN), "{what}: she goes on");
        assert!(apart(&game, ANN, BOB) > 10_000.0);
    }
}

#[test]
fn a_course_given_up_ends_it_for_both_and_a_new_one_is_followed() {
    let mut game = three(&MemoryStorage::new());
    plot(&mut game, ANN, Some(body::VANTRY));
    along(&mut game, BOB, ANN).unwrap();
    plot(&mut game, ANN, Some(body::SILL));
    let told = run(&mut game, 2, |_| wait());
    assert!(left(&told, BOB).is_empty());
    let (a, b) = (ship(&game, ANN).burn.unwrap(), ship(&game, BOB).burn.unwrap());
    assert!(a.to.distance(b.to) < 1_000.0, "he follows her to the new place");
    plot(&mut game, ANN, None);
    let told = run(&mut game, 2, |_| wait());
    assert_eq!(left(&told, BOB), [(None, ShellEnd::CalledOff)]);
    assert!(ship(&game, BOB).burn.is_none());

    // And the other way: he may leave before she lights.
    plot(&mut game, ANN, Some(body::VANTRY));
    along(&mut game, BOB, ANN).unwrap();
    plot(&mut game, BOB, None);
    assert!(ship(&game, BOB).burn.is_none() && ship(&game, ANN).burn.is_some());
    light(&mut game, ann_goes);
    assert!(!lit(&game, BOB));
}

#[test]
fn two_drives_go_at_the_pace_of_the_slower() {
    let mut game = three(&MemoryStorage::new());
    for (who, model) in [(ANN, "relay"), (BOB, "stray")] {
        ask(&mut game, who, Action::Test(TestAsk::Ship { model: model.into() })).unwrap();
    }
    let at = off_corrin(&game);
    put(&mut game, ANN, at);
    put(&mut game, BOB, at + DVec3::X * 400.0);
    run(&mut game, 30 * 12, |_| wait());
    let time = |g: &World_, who| ship(g, who).burn.unwrap().duration;
    plot(&mut game, ANN, Some(body::VANTRY));
    let quick = time(&game, ANN);
    along(&mut game, BOB, ANN).unwrap();
    let slow = time(&game, ANN);
    assert!(slow > quick * 1.3, "{quick} s alone, {slow} s together");
    assert_eq!(slow, time(&game, BOB));
    plot(&mut game, BOB, None);
    assert!((time(&game, ANN) - quick).abs() < 1.0, "her own pace again");
    along(&mut game, BOB, ANN).unwrap();
    light(&mut game, ann_goes);
    assert!(lit(&game, BOB));
    while lit(&game, ANN) {
        step(&mut game, ann_goes);
    }
    let end = apart(&game, ANN, BOB);
    assert!(!lit(&game, BOB) && end < 1_000.0, "{end} m");
}

/// From behind Oru the way to the Ring takes two burns. Halfway, the server is killed.
#[test]
fn a_route_round_a_moon_is_flown_together_and_outlives_a_restart() {
    let disk = MemoryStorage::new();
    let mut game = three(&disk);
    let world = World::tamber();
    let oru = world.body_pose(body::ORU, game.tick()).pos;
    let behind = oru + (oru - world.body_pose(body::CORRIN, game.tick()).pos).normalize() * 295_000.0;
    put(&mut game, ANN, behind);
    put(&mut game, BOB, behind + DVec3::Y * 400.0);
    run(&mut game, 30, |_| wait());
    plot(&mut game, ANN, Some(body::CORRIN));
    along(&mut game, BOB, ANN).unwrap();
    light(&mut game, ann_goes);
    run(&mut game, 30 * 20, ann_goes);
    assert!(lit(&game, BOB));
    game.save();
    drop(game);

    let mut game = open(&disk);
    game.join(ANN, "Ann").unwrap();
    game.join(BOB, "Bob").unwrap();
    game.take_out();
    let told = run(&mut game, 5, ann_goes);
    assert_eq!(now(&told, BOB), Some((vec!["Ann".into()], false, vec![])), "still together, and told so");
    while lit(&game, ANN) || lit(&game, BOB) {
        step(&mut game, ann_goes);
    }
    let (a, b) = (ship(&game, ANN).burn.expect("her next burn"), ship(&game, BOB).burn.expect("and his"));
    assert!(!a.waits && b.waits && a.to.distance(b.to) < 1_000.0);
    light(&mut game, ann_goes);
    assert!(lit(&game, BOB), "the second as well");
    while lit(&game, ANN) {
        step(&mut game, ann_goes);
    }
    let end = apart(&game, ANN, BOB);
    assert!(!lit(&game, BOB) && end < 1_000.0, "{end} m");
    let ring = World::tamber().body_pose(body::CORRIN, game.tick()).pos;
    assert!(in_system(&game, BOB).distance(ring) < 20_000.0);
}

/// Anyone who waits when the server stops is still waiting when it is back.
#[test]
fn a_ship_that_waits_outlives_a_restart() {
    let disk = MemoryStorage::new();
    let mut game = three(&disk);
    plot(&mut game, ANN, Some(body::VANTRY));
    along(&mut game, BOB, ANN).unwrap();
    run(&mut game, 30, |_| wait());
    game.save();
    drop(game);
    let mut game = open(&disk);
    game.join(ANN, "Ann").unwrap();
    game.join(BOB, "Bob").unwrap();
    light(&mut game, ann_goes);
    assert!(lit(&game, BOB));
    while lit(&game, ANN) {
        step(&mut game, ann_goes);
    }
    assert!(apart(&game, ANN, BOB) < 1_000.0);
}

/// Three in one shell, two of them close together, and nobody meets anybody.
#[test]
fn three_in_a_shell_keep_clear_of_each_other() {
    let mut game = three(&MemoryStorage::new());
    befriend(&mut game, (ANN, "Ann"), (CAT, "Cat"));
    let at = in_system(&game, ANN);
    put(&mut game, CAT, at + DVec3::new(500.0, 200.0, 150.0));
    put(&mut game, BOB, at + DVec3::new(500.0, 200.0, 300.0));
    plot(&mut game, ANN, Some(body::VANTRY));
    along(&mut game, BOB, ANN).unwrap();
    along(&mut game, CAT, ANN).unwrap();
    light(&mut game, ann_goes);
    assert!(lit(&game, BOB) && lit(&game, CAT));
    let pairs = [(ANN, BOB), (ANN, CAT), (BOB, CAT)];
    let mut nearest = f64::INFINITY;
    while lit(&game, ANN) {
        nearest = pairs.iter().map(|(a, b)| apart(&game, *a, *b)).fold(nearest, f64::min);
        step(&mut game, ann_goes);
    }
    assert!(nearest > 100.0, "{nearest:.0} m");
    let ends: HashSet<_> = pairs.iter().map(|(a, b)| apart(&game, *a, *b) as u64).collect();
    assert!(ends.iter().all(|e| (200..1_700).contains(e)), "{ends:?}");
    assert!(apart(&game, ANN, BOB) < 1_000.0 && apart(&game, ANN, CAT) < 1_000.0);
}
