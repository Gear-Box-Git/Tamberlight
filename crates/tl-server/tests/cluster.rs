//! Several shards in one program, with no network.

use std::{
    time::{Duration, Instant},
    collections::{BTreeSet, HashMap},
    path::Path,
};
use tl_core::{msg::*, ship::PilotInput, AccountId, TxId};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::{Behind, Fault, Ledger, MemoryStorage, Storage};
use tl_match::{Call, Limits, ShardId, Tie, Ties, Why};
use tl_server::{
    cluster::{Cluster, People},
    game::{Game, Start},
};

const A: ShardId = ShardId(0);
const B: ShardId = ShardId(1);
const LIMITS: Limits = Limits { players: 4, spare: 1, strangers: 1, over: 1, keep: 300 };

#[derive(Default)]
struct Town {
    friends: BTreeSet<(u128, u128)>,
    wanted: BTreeSet<u128>,
}
impl Ties for Town {
    fn tie(&self, a: AccountId, b: AccountId) -> Option<Tie> {
        self.friends.contains(&(a.0.min(b.0), a.0.max(b.0))).then_some(Tie::Friend)
    }
    fn blocked(&self, _: AccountId, _: AccountId) -> bool {
        false
    }
}
impl People for Town {
    fn held(&self, who: AccountId, _: u64) -> Option<Why> {
        self.wanted.contains(&who.0).then_some(Why::Bounty)
    }
}

fn start(disks: &[MemoryStorage]) -> Cluster<Behind<MemoryStorage>> {
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let game = |d: &MemoryStorage| {
        // As the real server does, so that the first to come back need not wait for it.
        let mut disk = Behind::new(d.clone()).unwrap();
        disk.records("person").unwrap();
        let ships = HashMap::from([("tern".to_string(), ShipSpec::tern())]);
        let mut g = Game::open(disk, Content::load(&data).unwrap(), ships, 1_000).unwrap();
        g.start = Start::Seat;
        g
    };
    let mut c = Cluster::new(disks.iter().map(game).collect(), LIMITS);
    c.set_now(1_000);
    c
}
/// Waits until all that was done is on the disks.
fn settle(c: &Cluster<Behind<MemoryStorage>>) {
    while c.written() != c.queued() {
        std::thread::sleep(std::time::Duration::from_millis(1));
    }
}
fn wait(c: &mut Cluster<Behind<MemoryStorage>>, ticks: u32) {
    for _ in 0..ticks {
        c.step(|_, _| Control::Pilot(PilotInput { gear_down: true, ..Default::default() }));
    }
}
fn who(n: u128) -> AccountId {
    AccountId(1_000 + n)
}
fn group(n: &[u128]) -> Vec<(AccountId, String)> {
    n.iter().map(|n| (who(*n), format!("P{n}"))).collect()
}
/// Everybody is on one shard, and nothing was lost or made.
fn check(c: &Cluster<Behind<MemoryStorage>>, disks: &[MemoryStorage], players: u128) {
    settle(c);
    for n in 0..players {
        let homes = c.games().filter(|(_, g)| g.jobs().player(who(n)).is_some()).count();
        let ships = c.games().filter(|(_, g)| g.jobs().ledger().items().any(|(_, h)| h.owner == who(n))).count();
        assert_eq!((homes, ships), (1, 1), "player {n}");
    }
    let audits = disks.iter().map(|d| Ledger::open(d.clone()).unwrap().audit().unwrap().items);
    assert_eq!(audits.sum::<usize>(), players as usize);
}

#[test]
fn strangers_fill_one_shard_then_the_next_and_the_leader_brings_a_friend_over() {
    let disks = [MemoryStorage::new(), MemoryStorage::new()];
    let mut c = start(&disks);
    let mut town = Town::default();
    let on: Vec<_> = (0..5).map(|n| c.join(who(n), "P", &town).unwrap()).collect();
    assert_eq!(on, [A, A, A, B, B], "one place on A is kept for friends");
    wait(&mut c, 60);
    c.take_out();

    town.friends.insert((who(0).0, who(4).0));
    let calls = c.reunite(who(0), &group(&[0, 4]), &town);
    assert_eq!(calls, [(who(0), Call::Here), (who(4), Call::Move)]);
    assert_eq!(c.home(who(4)), Some(A));
    let told: Vec<_> = c.take_out().into_iter().filter(|m| m.0 == who(4)).collect();
    assert!(matches!(told[0].1, ToClient::Welcome { .. }), "their world starts afresh");
    check(&c, &disks, 5);

    wait(&mut c, 30);
    let calls = c.reunite(who(0), &group(&[0, 3]), &town);
    assert_eq!(calls[1].0, who(3));
    check(&c, &disks, 5);
}

#[test]
fn nobody_wanted_or_flying_is_moved() {
    let disks = [MemoryStorage::new(), MemoryStorage::new()];
    let mut c = start(&disks);
    let mut town = Town::default();
    for n in 0..5 {
        c.join(who(n), "P", &town).unwrap();
    }
    wait(&mut c, 60);
    town.friends.extend([(who(0).0, who(4).0)]);
    town.wanted.insert(who(4).0);
    // The leader is not held, so the way to be together is to go to the one who is.
    let calls = c.reunite(who(0), &group(&[0, 4]), &town);
    assert_eq!(calls, [(who(0), Call::Move), (who(4), Call::Here)]);
    // Leaving and coming back does not get anyone away either, whoever their friends are with.
    town.friends.insert((who(1).0, who(4).0));
    c.leave(who(4), true);
    assert_eq!(c.join(who(4), "P4", &town), Ok(B));

    let ship = c.game(A).unwrap().jobs().player(who(1)).unwrap().first_ship;
    let state = c.game_mut(A).unwrap().ship_mut(ship).unwrap();
    state.pose.pos.y += 4_000.0;
    wait(&mut c, 2);
    let calls = c.reunite(who(4), &group(&[1, 4]), &town);
    assert!(matches!(calls[0], (w, Call::Wait(_)) if w == who(1)), "{calls:?}");
    check(&c, &disks, 5);
}

/// Found with two copies open: whoever should have moved, and could not, was sent every building twice.
#[test]
fn whoever_cannot_be_moved_is_sent_the_world_once() {
    let disks = [MemoryStorage::new(), MemoryStorage::new()];
    let mut c = start(&disks);
    let mut town = Town::default();
    for n in 0..5 {
        c.join(who(n), "P", &town).unwrap();
    }
    wait(&mut c, 60);
    // Nobody is moved in mid-flight, and a ship stays in the air while her owner is away.
    let ship = c.game(B).unwrap().jobs().player(who(4)).unwrap().first_ship;
    c.game_mut(B).unwrap().ship_mut(ship).unwrap().pose.pos.y += 4_000.0;
    wait(&mut c, 2);
    c.save();
    let mut c = start(&disks);
    wait(&mut c, 30);
    town.friends.insert((who(1).0, who(4).0));
    assert_eq!(c.join(who(1), "P1", &town), Ok(A));
    c.take_out();
    assert_eq!(c.join(who(4), "P4", &town), Ok(B), "stays where the ship is");
    wait(&mut c, 2);
    let told = c.take_out();
    let worlds = told.iter().filter(|m| m.0 == who(4) && matches!(m.1, ToClient::Welcome { .. })).count();
    assert_eq!(worlds, 1);
    check(&c, &disks, 5);
}

#[test]
fn someone_who_comes_back_goes_to_their_friends_with_their_ship() {
    let disks = [MemoryStorage::new(), MemoryStorage::new()];
    let mut c = start(&disks);
    let mut town = Town::default();
    for n in 0..5 {
        c.join(who(n), "P", &town).unwrap();
    }
    wait(&mut c, 60);
    c.leave(who(1), true);
    wait(&mut c, 300);
    c.save();
    // Another day.
    let mut c = start(&disks);
    wait(&mut c, 30);
    town.friends.insert((who(1).0, who(4).0));
    c.join(who(0), "P0", &town).unwrap();
    assert_eq!(c.home(who(4)), Some(B));
    // Nobody is on yet but one stranger on A: the friend is offline, so everyone meets there.
    assert_eq!(c.join(who(4), "P4", &town), Ok(A));
    assert_eq!(c.join(who(1), "P1", &town), Ok(A));
    check(&c, &disks, 5);
}

/// The world goes on while the disk takes its time, and nobody is told that something is saved before it is.
#[test]
fn a_slow_disk_holds_nobody_up() {
    let each = Duration::from_secs(4);
    let disks = [MemoryStorage::new()];
    let mut c = start(&disks);
    let people = Town::default();
    c.join(who(0), "P0", &people).unwrap();
    wait(&mut c, 60);
    settle(&c);
    disks[0].slow(each);
    let mut longest = Duration::ZERO;
    let mut timed = |what: &mut dyn FnMut()| {
        let start = Instant::now();
        what();
        longest = longest.max(start.elapsed());
    };
    let (began, before) = (Instant::now(), c.queued());
    timed(&mut || { let _ = c.join(who(1), "P1", &people).unwrap(); });
    for n in 0..330 {
        timed(&mut || wait(&mut c, 1));
        if n % 30 == 0 {
            timed(&mut || { let _ = c.request(who(1), TxId(n), Action::ListJobs); });
        }
    }
    timed(&mut || c.leave(who(1), true));
    timed(&mut || { let _ = c.join(who(1), "P1", &people).unwrap(); });
    let took = began.elapsed();
    assert!(c.queued()[0] >= before[0] + 2, "someone new and a save of the world: {before:?} {:?}", c.queued());
    assert!(c.written()[0] - before[0] <= took.as_secs() / each.as_secs(), "called written before it was");
    assert!(longest < each / 2, "something waited for the disk: {longest:?}");
    disks[0].slow(Duration::ZERO);
    c.flush().unwrap();
    check(&c, &disks, 2);
}

#[test]
fn a_disk_that_fails_during_a_move_loses_nobody() {
    for fault in [Fault::BeforeCommit, Fault::AfterCommit, Fault::LostReply] {
        for broken in 0..2 {
            for step in 0..4 {
                let disks = [MemoryStorage::new(), MemoryStorage::new()];
                let mut c = start(&disks);
                let mut town = Town::default();
                for n in 0..5 {
                    c.join(who(n), "P", &town).unwrap();
                }
                wait(&mut c, 60);
                town.friends.insert((who(0).0, who(4).0));
                settle(&c);
                disks[broken].fail_after(step, fault);
                c.reunite(who(0), &group(&[0, 4]), &town);
                drop(c);
                disks.iter().for_each(MemoryStorage::restart);
                let mut c = start(&disks);
                check(&c, &disks, 5);
                assert!(c.join(who(4), "P4", &town).is_ok(), "{fault:?} at {step} on {broken}");
                assert!(c.request(who(4), TxId(1), Action::ListJobs).is_ok());
                check(&c, &disks, 5);
            }
        }
    }
}

#[test]
fn a_full_shard_makes_room_by_letting_go_of_who_dropped_out_longest_ago() {
    let disks = [MemoryStorage::new()];
    let mut c = start(&disks);
    let people = Town::default();
    for n in 0..3 {
        c.join(who(n), "Someone", &people).unwrap();
    }
    c.leave(who(1), false);
    wait(&mut c, 30 * 30);
    c.set_now(1_030);
    c.leave(who(2), false);
    assert_eq!(c.join(who(3), "Someone", &people), Err(Refusal::NoSpace), "they may be right back");
    wait(&mut c, 40 * 30);
    c.set_now(1_070);
    assert_eq!(c.join(who(3), "Someone", &people), Ok(A));
    wait(&mut c, 1);
    let g = c.game(A).unwrap();
    assert!(!g.has(who(1)) && [0, 2, 3].iter().all(|n| g.has(who(*n))));
    assert_eq!(c.join(who(1), "Someone", &people), Err(Refusal::NoSpace));
    c.leave(who(0), true);
    assert_eq!(c.join(who(1), "Someone", &people), Ok(A), "and their ship is still there");
    check(&c, &disks, 4);
}
