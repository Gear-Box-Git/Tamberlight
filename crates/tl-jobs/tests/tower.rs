mod common;
use std::collections::{BTreeMap, BTreeSet};
use tl_core::{msg::TowerLine::{self, *}, ItemId};
use tl_jobs::*;

const A: ItemId = ItemId(1);
const B: ItemId = ItemId(2);
const C: ItemId = ItemId(3);

#[test]
fn clears_queues_and_moves_the_queue_up() {
    let mut t = Tower::new(1);
    assert_eq!(t.hail(A, 0), Cleared { pad: 0 });
    assert_eq!(t.hail(A, 0), Cleared { pad: 0 });
    assert_eq!(t.hail(B, 0), Queue { place: 1 });
    assert_eq!(t.hail(C, 0), Queue { place: 2 });
    assert_eq!(t.hail(B, 0), Queue { place: 1 });
    assert_eq!(t.landed(A, 0), Landing::Cleared);
    assert_eq!(t.landed(A, 0), Landing::Cleared, "a bounce is not a second landing");
    assert_eq!(t.update(HOLD_SECONDS * 9), [], "a ship on the pad keeps it");
    t.left(A);
    assert_eq!(t.update(5), [(B, Cleared { pad: 0 }), (C, Queue { place: 1 })]);
    // B is slow, so C gets the pad, and B is told.
    assert_eq!(t.update(4 + HOLD_SECONDS), []);
    assert_eq!(t.update(5 + HOLD_SECONDS), [(B, Queue { place: 1 }), (C, Cleared { pad: 0 })]);
    // With nobody waiting, a slow ship keeps its pad.
    t.left(B);
    assert_eq!(t.update(HOLD_SECONDS * 9), []);
    assert_eq!(t.landed(C, 0), Landing::Cleared);
}

#[test]
fn says_which_pads_are_free_and_how_many_wait() {
    let mut t = Tower::new(2);
    assert_eq!((t.pads(), t.is_free(0), t.is_free(1), t.is_free(2)), (2, true, true, false));
    t.hail(A, 0);
    t.parked(B, 1);
    assert_eq!((t.is_free(0), t.is_free(1), t.waiting()), (false, false, 0));
    t.hail(C, 0);
    assert_eq!(t.waiting(), 1);
    t.left(B);
    assert!(t.is_free(1));
}

#[test]
fn everyone_moved_by_someone_else_is_told() {
    let mut t = Tower::new(1);
    t.hail(A, 0);
    t.hail(B, 0);
    t.hail(C, 0);
    // The ship in front gives up.
    t.left(B);
    assert_eq!(t.update(1), [(C, Queue { place: 1 })]);
    // A pad freed and given away during another ship's call.
    t.left(A);
    assert_eq!(t.hail(B, 2), Queue { place: 1 });
    assert_eq!(t.update(2), [(C, Cleared { pad: 0 })]);
    // Robbed of its pad.
    assert_eq!(t.landed(A, 0), Landing::Unauthorised);
    assert_eq!(t.update(3), [(B, Queue { place: 2 }), (C, Queue { place: 1 })]);
}

#[test]
fn no_one_is_cleared_onto_a_ship_that_landed_without_asking() {
    let mut t = Tower::new(1);
    t.hail(A, 0);
    t.landed(A, 0);
    assert_eq!(t.landed(B, 0), Landing::Unauthorised);
    t.left(A);
    assert_eq!(t.hail(C, 1), Queue { place: 1 });
    t.left(B);
    assert_eq!(t.update(2), [(C, Cleared { pad: 0 })]);
    assert_eq!(t.landed(A, 9), Landing::Unauthorised, "a pad that does not exist");
}

#[test]
fn two_ships_never_get_one_pad() {
    let mut rng = 88172645463325252u64;
    let mut roll = |n: u64| {
        rng ^= rng << 13;
        rng ^= rng >> 7;
        rng ^= rng << 17;
        rng % n
    };
    let mut t = Tower::new(3);
    let mut standing: BTreeMap<ItemId, u16> = BTreeMap::new();
    let mut heard: BTreeMap<ItemId, TowerLine> = BTreeMap::new();
    for now in 0..50_000 {
        let ship = ItemId(u128::from(roll(8)));
        match roll(5) {
            0 | 1 => drop(heard.insert(ship, t.hail(ship, now))),
            2 => {
                t.left(ship);
                standing.remove(&ship);
                heard.remove(&ship);
            }
            3 if !standing.contains_key(&ship) => {
                let pad = t.pad(ship).filter(|_| roll(4) > 0);
                let at = pad.unwrap_or(roll(3) as u16);
                let cleared = t.pad(ship) == Some(at);
                assert_eq!(t.landed(ship, at) == Landing::Cleared, cleared);
                standing.insert(ship, at);
                heard.remove(&ship);
            }
            _ => heard.extend(t.update(now)),
        }
        heard.extend(t.update(now));
        // Everyone in the air who was cleared has an empty pad to themselves.
        let cleared: Vec<u16> = heard.iter().filter(|(s, _)| !standing.contains_key(s)).filter_map(|(_, l)| if let Cleared { pad } = l { Some(*pad) } else { None }).collect();
        assert_eq!(cleared.len(), cleared.iter().collect::<BTreeSet<_>>().len());
        assert!(standing.values().all(|p| !cleared.contains(p)));
    }
}

#[test]
fn each_tower_has_its_own_words() {
    let c = common::content();
    let (line, words) = c.tower_words("vantry", &Cleared { pad: 3 }).unwrap();
    assert_eq!(line.who, "yusuf");
    assert!(words.contains("pad 3"), "{words}");
    assert!(c.tower_words("corrin", &Queue { place: 2 }).unwrap().1.contains("number 2"));
    assert!(c.tower_words("moon", &Landed).is_none());
    for l in c.lines.values().filter(|l| !l.id.starts_with("tower_")) {
        assert!(!l.text.contains('{'), "{}", l.id);
    }
}

#[test]
fn each_ship_gets_the_smallest_hangar_it_fits() {
    let room = |size, shut| Room { size, shut, by_hand: false };
    let need = |size| Need { size, shut: true, open: false };
    let (d, e, f) = (ItemId(4), ItemId(5), ItemId(6));
    // An open pad, two small hangars, a medium one and a large one.
    let mut t = Tower::with(vec![room(1, false), room(0, true), room(0, true), room(1, true), room(2, true)]);
    assert_eq!(t.hail_for(A, need(0), 0), Cleared { pad: 1 });
    assert_eq!(t.hail_for(B, need(0), 0), Cleared { pad: 2 });
    // The small ones are taken: one size up, but not two, and not the open pad.
    assert_eq!(t.hail_for(C, need(0), 0), Cleared { pad: 3 });
    assert_eq!(t.hail_for(d, need(0), 0), Queue { place: 1 });
    // Someone who waits for a medium one takes the large one, since nobody waits for that.
    assert_eq!(t.hail_for(e, need(1), 0), Cleared { pad: 4 });
    assert_eq!(t.hail_for(f, need(2), 0), Queue { place: 1 }, "the small ship waits for something else");
    // A ship that only wants to land may have the open pad.
    assert_eq!(t.hail(ItemId(7), 0), Cleared { pad: 0 });
    // A large hangar goes to the large ship though a small one asked first.
    t.left(e);
    assert_eq!(t.update(1), [(f, Cleared { pad: 4 })]);
    t.left(B);
    assert_eq!(t.update(1), [(d, Cleared { pad: 2 })]);
}

/// A medium ship does not take the last large hangar from a large one that waits.
#[test]
fn nobody_is_pushed_out_of_the_queue_by_smaller_ships() {
    let need = |size| Need { size, shut: true, open: false };
    let mut t = Tower::with(vec![Room { size: 1, shut: true, by_hand: false }, Room { size: 2, shut: true, by_hand: false }]);
    assert_eq!(t.hail_for(A, need(1), 0), Cleared { pad: 0 });
    assert_eq!(t.hail_for(B, need(2), 0), Cleared { pad: 1 });
    assert_eq!(t.hail_for(ItemId(4), need(1), 0), Queue { place: 1 });
    assert_eq!(t.hail_for(C, need(2), 0), Queue { place: 2 }, "both could use the large one");
    t.left(B);
    assert_eq!(t.update(1), [(C, Cleared { pad: 1 })]);
}
