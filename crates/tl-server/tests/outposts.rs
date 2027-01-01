//! The world with outposts and then without. A file of its own, because the switch is for the whole program.

use glam::DVec3;
use std::{collections::HashMap, path::Path};
use tl_core::{
    msg::{Control, ToClient},
    AccountId, FrameId};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::{
    game::{Game, Start},
    preview::Preview,
};

const ANN: AccountId = AccountId(1000);

fn open(disk: &MemoryStorage, outposts: bool) -> Game<MemoryStorage> {
    tl_world::set_outposts(outposts);
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
    let mut game = Game::open(disk.clone(), Content::load(&data).unwrap(), ships, 1_000).unwrap();
    game.start = Start::Seat;
    game
}

/// What the client is told is switched on.
fn told(game: &mut Game<MemoryStorage>) -> Vec<String> {
    match game.take_out().remove(0).1 {
        ToClient::Welcome { previews, .. } => previews,
        other => panic!("{other:?} came before the welcome"),
    }
}

#[test]
fn a_ship_left_at_an_outpost_is_back_on_a_pad_when_outposts_are_off_again() {
    let disk = MemoryStorage::new();
    let mut game = open(&disk, true);
    game.turn_on(Preview::Outposts).unwrap();
    game.join(ANN, "Ann").unwrap();
    assert_eq!(told(&mut game), ["combat", "outposts"], "the client was not told of the outposts");
    let ship = game.jobs().player(ANN).unwrap().first_ship;
    let station = tl_world::World::with_sites().site("burrow_old_four").unwrap().id;
    let state = game.ship_mut(ship).unwrap();
    (state.pose.frame, state.pose.pos) = (FrameId::Body(station), DVec3::new(0.0, 0.0, 700.0));
    game.step(|_, _| Control::Pilot(Default::default()));
    game.save();
    drop(game);

    // Still there while outposts are on.
    let mut game = open(&disk, true);
    assert_eq!(game.ship_mut(ship).unwrap().pose.frame, FrameId::Body(station));
    drop(game);

    let mut game = open(&disk, false);
    assert!(game.turn_on(Preview::Outposts).is_err(), "they have to be there before the game opens");
    assert_eq!(game.ship_mut(ship).unwrap().pose.frame, FrameId::Body(tl_world::body::CORRIN));
    game.join(ANN, "Ann").unwrap();
    assert_eq!(told(&mut game), ["combat"]);
    game.step(|_, _| Control::Pilot(Default::default()));
}
