//! People outside their ships in space, as the server runs it.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{
    msg::*,
    person::{Outside, Stance},
    ship::PilotInput,
    AccountId, EntityId, FrameId, Pose, TxId,
};
use tl_flight::ShipSpec;
use tl_foot::FootState;
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::game::{Game, Start};
use tl_sim::Own;

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
/// Beside the airlock's door, in the ship's axes.
const PORCH: DVec3 = DVec3::new(5.0, -2.0, -15.2);

fn open(disk: &MemoryStorage) -> Game<MemoryStorage> {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut game = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_000).unwrap();
    game.start = Start::Seat;
    game
}

/// Ann outside her ship, at rest in deep space.
fn outside(disk: &MemoryStorage) -> (Game<MemoryStorage>, EntityId) {
    let mut game = open(disk);
    game.join(ANN, "Ann").unwrap();
    let item = game.jobs().player(ANN).unwrap().first_ship;
    let ship = game.ship(item).unwrap().0;
    let s = game.ship_mut(item).unwrap();
    s.pose = Pose { frame: FrameId::System, pos: DVec3::new(2.0e10, 3.0e9, 1.0e9), rot: DQuat::from_rotation_y(0.6) };
    s.vel = Default::default();
    game.move_person(ANN, Pose { frame: FrameId::Interior(ship), pos: DVec3::new(0.0, -2.05, -9.0), rot: DQuat::IDENTITY });
    walk(&mut game, 30, FootInput::default());
    assert!(!seen(&game, ship).1, "no helmet indoors");
    game.move_person(ANN, Pose { frame: FrameId::Beside(ship), pos: PORCH, rot: DQuat::IDENTITY });
    (game, ship)
}

fn walk(game: &mut Game<MemoryStorage>, ticks: u32, input: FootInput) {
    (0..ticks).for_each(|_| game.step(|_, _| Control::Foot(input)));
}

fn person(game: &Game<MemoryStorage>, who: AccountId) -> FootState {
    let Some(Own::Person { state, .. }) = game.snapshot(who).unwrap().1 else { panic!("not on foot: {:?}", game.snapshot(who).unwrap().1) };
    *state
}

/// How far from the ship's middle, and whether the helmet is on, as others see it.
fn seen(game: &Game<MemoryStorage>, _ship: EntityId) -> (f64, bool) {
    let snap = game.snapshot(ANN).unwrap().0;
    let me = snap.entities.iter().find_map(|e| e.person.map(|p| (e.pose.pos.length(), p.helmet_on)));
    me.unwrap()
}

fn suit_news(game: &mut Game<MemoryStorage>) -> Vec<SuitNews> {
    let news = |m| if let ToClient::Event(GameEvent::Suit(n)) = m { Some(n) } else { None };
    game.take_out().into_iter().filter(|(a, _)| *a == ANN).filter_map(|(_, m)| news(m)).collect()
}

#[test]
fn outside_the_helmet_shuts_and_she_stays_beside_the_ship() {
    let (mut game, ship) = outside(&MemoryStorage::new());
    walk(&mut game, 30 * 20, FootInput::default());
    let me = person(&game, ANN);
    assert_eq!((me.frame, me.stance), (FrameId::Beside(ship), Stance::Float));
    assert!(me.pos.distance(PORCH) < 1.0, "{}", me.pos);
    assert!(seen(&game, ship).1, "helmet on");
    let own = game.snapshot(ANN).unwrap().0.own_person.unwrap();
    assert_eq!(own.outside, Outside::None);
    assert!((0.95..1.0).contains(&own.air), "{}", own.air);
    let off = game.request(ANN, TxId(1), Action::Helmet { on: false });
    assert_eq!(off, Err(Refusal::NotAllowed));
}

#[test]
fn a_ship_that_burns_away_leaves_her_behind_and_she_is_fetched() {
    let (mut game, ship) = outside(&MemoryStorage::new());
    walk(&mut game, 30, FootInput::default());
    game.join(BOB, "Bob").unwrap();
    // Away from her, so that no wing takes her along. Nobody flies it here: it is given its speed by hand, as a hard burn would.
    let item = game.jobs().player(ANN).unwrap().first_ship;
    for _ in 0..30 * 40 {
        let s = game.ship_mut(item).unwrap();
        s.vel.linear += s.pose.rot * DVec3::NEG_X;
        game.step(|_, _| Control::Foot(FootInput::default()));
    }
    let me = person(&game, ANN);
    assert_eq!(me.frame, FrameId::System, "left behind at {}", me.pos);
    // Nobody in reach to fly home to: she is picked up.
    suit_news(&mut game);
    walk(&mut game, 30 * 8, FootInput { home: true, ..Default::default() });
    assert_eq!(person(&game, ANN).frame, FrameId::Interior(ship));
    assert_eq!(suit_news(&mut game), [SuitNews::BroughtBack]);
}

#[test]
fn air_runs_out_with_warnings_and_she_wakes_aboard() {
    let (mut game, ship) = outside(&MemoryStorage::new());
    walk(&mut game, 30 * 850, FootInput::default());
    assert_eq!(suit_news(&mut game), [SuitNews::AirLow]);
    assert_eq!(person(&game, ANN).frame, FrameId::Beside(ship));
    walk(&mut game, 30 * 90, FootInput::default());
    assert_eq!(suit_news(&mut game), [SuitNews::AirGone, SuitNews::BroughtBack]);
    assert_eq!(person(&game, ANN).frame, FrameId::Interior(ship));
    walk(&mut game, 30 * 25, FootInput::default());
    let own = game.snapshot(ANN).unwrap().0.own_person.unwrap();
    assert_eq!((own.air, own.outside, own.limbs), (1.0, Outside::Safe, [1.0; 6]));
    assert!(!seen(&game, ship).1, "helmet off indoors");
}

#[test]
fn dropping_out_on_a_spacewalk_or_a_restart_ends_aboard() {
    for restart in [false, true] {
        let disk = MemoryStorage::new();
        let (mut game, _) = outside(&disk);
        // Out through the door, so the server knows which ship she left.
        walk(&mut game, 30 * 60, FootInput::default());
        if restart {
            game.save();
            drop(game);
            game = open(&disk);
        } else {
            game.quit(ANN);
            for _ in 0..30 * 10 {
                game.step(|_, _| Control::Pilot(PilotInput::default()));
            }
            assert!(!game.has(ANN));
        }
        game.join(ANN, "Ann").unwrap();
        let me = person(&game, ANN);
        assert!(matches!(me.frame, FrameId::Interior(_)), "{:?}", me.frame);
        let air = game.snapshot(ANN).unwrap().0.own_person.unwrap().air;
        assert!(air < 0.95, "the suit was used: {air}");
    }
}
