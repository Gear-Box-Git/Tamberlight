use rand::{rngs::StdRng, Rng, SeedableRng};
use std::collections::{BTreeMap, BTreeSet, HashMap, HashSet};
use tl_core::AccountId;
use tl_match::*;

#[derive(Default)]
struct Town {
    ties: HashMap<(u128, u128), Tie>,
    company: HashMap<u128, u32>,
    blocks: HashSet<(u128, u128)>,
    held: BTreeMap<u128, Why>,
    busy: BTreeSet<u128>,
}
fn pair(a: u128, b: u128) -> (u128, u128) {
    (a.min(b), a.max(b))
}
impl Town {
    fn tied(mut self, a: u128, b: u128, t: Tie) -> Self {
        self.ties.insert(pair(a, b), t);
        self
    }
}
impl Ties for Town {
    fn tie(&self, a: AccountId, b: AccountId) -> Option<Tie> {
        self.ties.get(&pair(a.0, b.0)).copied().or(self.same_company(a, b).then_some(Tie::Company))
    }
    fn blocked(&self, a: AccountId, b: AccountId) -> bool {
        self.blocks.contains(&pair(a.0, b.0))
    }
    fn same_company(&self, a: AccountId, b: AccountId) -> bool {
        self.company.get(&a.0).is_some_and(|c| self.company.get(&b.0) == Some(c))
    }
}
impl Standing for Town {
    fn held(&self, who: AccountId, _: u64) -> Option<Why> {
        self.held.get(&who.0).copied()
    }
    fn settled(&self, who: AccountId) -> bool {
        !self.busy.contains(&who.0)
    }
}

const A: ShardId = ShardId(1);
const B: ShardId = ShardId(2);
fn id(n: u128) -> AccountId {
    AccountId(n)
}
fn ids(n: std::ops::Range<u128>) -> Vec<AccountId> {
    n.map(AccountId).collect()
}
fn small() -> Limits {
    Limits { players: 10, spare: 2, strangers: 3, over: 2, keep: 300 }
}
/// Two shards with one person each, 101 on A and 102 on B, then as many more on A as asked.
fn two(more: u128) -> Shards {
    let (mut s, none) = (Shards::new(small()), Town::default());
    s.open(A);
    s.place(&[id(101)], &none, 0).unwrap();
    // Friends of 101, since strangers may not take the last places.
    for i in 200..200 + more {
        s.place(&[id(i)], &Town::default().tied(i, 101, Tie::Friend), 0).unwrap();
    }
    s.open(B);
    s.closing(A);
    s.place(&[id(102)], &none, 0).unwrap();
    s.open(A);
    s
}

#[test]
fn closer_ties_win_in_the_promised_order() {
    let order = [Tie::Group, Tie::Friend, Tie::Company, Tie::Contact, Tie::Seen];
    for w in order.windows(2) {
        // The weaker tie on the busier shard, and more of them.
        let mut town = Town::default().tied(1, 102, w[0]);
        for other in 200..204 {
            town = town.tied(1, other, w[1]);
        }
        assert_eq!(two(4).place(&[id(1)], &town, 0), Ok(B), "{w:?}");
    }
    assert_eq!(two(4).place(&[id(1)], &Town::default(), 0), Ok(A), "the busier one");
}

#[test]
fn blocked_people_are_kept_apart_while_there_is_room() {
    let mut town = Town::default().tied(1, 200, Tie::Friend);
    town.blocks.insert(pair(1, 101));
    let mut s = two(4);
    assert_eq!(s.place(&[id(1)], &town, 0), Ok(B));
    assert_eq!(s.switch(id(1), A, &town, 0), Err(Refused::Blocked));
}

#[test]
fn nobody_leaves_a_fight_a_theft_or_a_bounty_behind() {
    for why in [Why::Fighting, Why::StolenCargo, Why::Bounty] {
        let mut town = Town::default().tied(101, 102, Tie::Group);
        town.held.insert(101, why);
        let mut s = two(9); // A is full
        let held = Refused::Held { who: id(101), why, shard: A };
        assert_eq!(s.switch(id(101), B, &town, 0), Err(held));
        // Leaving and coming back, even days later with friends elsewhere, is no way out.
        s.left(id(101), 0);
        s.tidy(&town, 1_000_000);
        s.place(&[id(300)], &Town::default().tied(300, 200, Tie::Friend), 1_000_000).unwrap();
        assert_eq!(s.players(A), 10);
        assert_eq!(s.place(&[id(101)], &town, 1_000_000), Ok(A));
        // Nor is being called away by a leader.
        let (_, calls) = s.reunite(id(102), &[id(101)], &town, 1_000_000);
        assert!(calls.contains(&(id(101), Call::Wait(held))));
        assert_eq!(s.shard_of(id(101)), Some(A));
        // Once it is over they are free.
        town.held.clear();
        assert_eq!(s.switch(id(101), B, &town, 1_000_000), Ok(()));
        assert_eq!((s.players(A), s.players(B)), (10, 2));
    }
}

#[test]
fn a_dropped_connection_keeps_its_place() {
    let (mut s, town) = (two(7), Town::default());
    s.left(id(101), 100);
    // Eight there or kept, and the last two places are for friends.
    assert_eq!(s.place(&[id(1)], &town, 101), Ok(B));
    assert_eq!(s.place(&[id(101)], &town, 399), Ok(A));
    s.left(id(101), 400);
    s.tidy(&town, 701);
    assert_eq!(s.place(&[id(3)], &town, 701), Ok(A), "given away after five minutes");
}

#[test]
fn a_leader_gathers_everyone_who_can_come() {
    let mut town = Town::default().tied(101, 102, Tie::Group);
    let mut s = two(0);
    town.busy.insert(102);
    let wait = (id(102), Call::Wait(Refused::Unsettled { who: id(102) }));
    assert_eq!(s.reunite(id(101), &[id(102)], &town, 0), (Some(A), vec![(id(101), Call::Here), wait]));
    town.busy.clear();
    assert_eq!(s.reunite(id(101), &[id(102)], &town, 0), (Some(A), vec![(id(101), Call::Here), (id(102), Call::Move)]));

    // The leader's shard is full, so both go to one that fits.
    let mut s = two(9);
    s.open(ShardId(3));
    let (to, calls) = s.reunite(id(101), &[id(102)], &town, 0);
    assert_eq!(to, Some(B));
    assert_eq!(calls, [(id(101), Call::Move), (id(102), Call::Here)]);

    // One of them is held, so the leader comes to them.
    let mut s = two(0);
    town.held.insert(102, Why::Bounty);
    assert_eq!(s.reunite(id(101), &[id(102)], &town, 0).0, Some(B));
}

#[test]
fn one_company_never_fills_a_shard() {
    let mut town = Town::default();
    town.company.extend((1..=40).map(|i| (i, 7)));
    let mut s = Shards::new(small());
    s.open(A);
    let placed = (1..=40).filter(|i| s.place(&[id(*i)], &town, 0).is_ok()).count();
    assert_eq!(placed, 7);
    assert_eq!(s.place(&[id(50)], &town, 0), Ok(A), "a stranger still fits");
}

#[test]
fn random_crowds_never_split_groups_or_overfill() {
    let mut rng = StdRng::seed_from_u64(3);
    let (mut town, limits) = (Town::default(), Limits::default());
    let mut groups: Vec<Vec<AccountId>> = Vec::new();
    let mut next = 1;
    while next < 3000 {
        let n = rng.random_range(1..=8);
        groups.push(ids(next..next + n));
        next += n;
    }
    for _ in 0..3000 {
        let kind = [Tie::Friend, Tie::Contact, Tie::Seen][rng.random_range(0..3)];
        town.ties.insert(pair(rng.random_range(1..next), rng.random_range(1..next)), kind);
    }
    let mut s = Shards::new(limits);
    let mut open = 0;
    for g in &groups {
        let at = s.place(g, &town, 0).unwrap_or_else(|e| {
            assert_eq!(e, Refused::Full);
            open += 1;
            s.open(ShardId(open));
            s.place(g, &town, 0).unwrap()
        });
        assert!(g.iter().all(|w| s.shard_of(*w) == Some(at)));
        assert!(s.players(at) <= limits.players);
    }
    let total: usize = (1..=open).map(|i| s.players(ShardId(i))).sum();
    assert_eq!(total as u128, next - 1);
    assert!(open <= 8, "{open} shards for {total}");

    // People come and go, about two thirds of them on at any time.
    for now in 0..10_000 {
        let g = &groups[rng.random_range(0..groups.len())];
        if s.shard_of(g[0]).is_some() {
            if rng.random_bool(0.5) {
                g.iter().for_each(|w| s.left(*w, now));
            }
        } else {
            s.place(g, &town, now).unwrap();
        }
        if now % 60 == 0 {
            s.tidy(&town, now);
        }
    }
    let on = |a: &u128| s.shard_of(id(*a));
    let friends: Vec<_> = town.ties.iter().filter(|(_, t)| **t == Tie::Friend).filter_map(|((a, b), _)| Some((on(a)?, on(b)?))).collect();
    let together = friends.iter().filter(|(a, b)| a == b).count();
    println!("{together} of {} pairs of friends online are together, on {open} shards", friends.len());
    assert!(together * 2 > friends.len(), "{together} of {}", friends.len());
}

#[test]
fn the_101st_guest_gets_a_copy_and_groups_stay_whole() {
    let (mut halls, mut town) = (Halls::new(100), Town::default());
    for i in 0..98 {
        assert_eq!(halls.enter(&[id(i)], &town), 0);
    }
    assert_eq!(halls.enter(&ids(200..204), &town), 1, "four do not fit, so all four go on");
    assert_eq!(halls.enter(&[id(98)], &town), 0);
    assert_eq!(halls.enter(&[id(99)], &town), 0);
    assert_eq!(halls.enter(&[id(100)], &town), 1);
    // A friend's copy is chosen over the fuller one.
    halls.leave(id(0));
    town.ties.insert(pair(300, 200), Tie::Friend);
    assert_eq!(halls.enter(&[id(300)], &town), 1);
    // A member inside brings the rest to them.
    assert_eq!(halls.enter(&[id(200), id(400)], &town), 1);
    // If their hall is full, all move together.
    assert_eq!(halls.enter(&[id(301)], &town), 0);
    let to = halls.enter(&[id(5), id(500)], &town);
    assert_eq!((to, halls.copy_of(id(5)), halls.copy_of(id(500))), (1, Some(1), Some(1)));
}
