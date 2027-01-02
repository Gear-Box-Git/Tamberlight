//! NET-007: a hall that is full opens a copy of itself, and parties are never split.

use glam::{DQuat, DVec3};
use std::{collections::{BTreeMap, BTreeSet, HashMap}, path::Path};
use tl_core::{fight::*, msg::*, social::*, AccountId, EntityId, Pose, TxId};
use tl_foot::{FootInput, FootState};
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_sim::{scene, Own};

type G = Game<MemoryStorage>;

/// Players in Corrin's hall, and whom each of them has been shown.
struct Hall {
    g: G,
    bodies: BTreeMap<EntityId, AccountId>,
    shown: BTreeMap<AccountId, BTreeSet<EntityId>>,
    said: BTreeMap<AccountId, Vec<String>>,
    circles: HashMap<AccountId, Circle>,
}

fn who(i: usize) -> AccountId {
    AccountId(3000 + i as u128)
}
fn foot(g: &G, a: AccountId) -> FootState {
    match g.own_view(a).unwrap().1 {
        Some(Own::Person { state, .. }) => *state,
        other => panic!("{other:?}"),
    }
}

impl Hall {
    fn new(most: usize, on: &[Preview]) -> Self {
        let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
        let content = Content::load(&data).unwrap();
        let ships = content.starts.iter().map(|s| s.ship.clone()).chain(["tern".into()]).map(|m| (m.clone(), tl_sim::cabin::ship_spec(&m).unwrap().clone())).collect();
        let mut g = Game::open(MemoryStorage::new(), content, ships, 1_000_000).unwrap();
        g.start = Start::Hall;
        g.social = Some(tl_social::Rules::load(&data).unwrap());
        on.iter().for_each(|p| g.turn_on(*p).unwrap());
        g.hall_holds(most);
        Self { g, bodies: BTreeMap::new(), shown: BTreeMap::new(), said: BTreeMap::new(), circles: HashMap::new() }
    }
    fn join(&mut self, i: usize) {
        let id = self.g.join(who(i), &format!("Guest {i}")).unwrap();
        self.bodies.insert(id, who(i));
        self.shown.insert(who(i), BTreeSet::new());
        self.listen();
    }
    fn listen(&mut self) {
        for (to, m) in self.g.take_out() {
            match m {
                ToClient::Spawn { id, .. } => drop(self.shown.get_mut(&to).unwrap().insert(id)),
                ToClient::Despawn { id } => drop(self.shown.get_mut(&to).unwrap().remove(&id)),
                ToClient::Event(GameEvent::Said { text, .. }) => self.said.entry(to).or_default().push(text),
                ToClient::Event(GameEvent::Social(SocialNews::Circle(c))) => drop(self.circles.insert(to, *c)),
                _ => {}
            }
        }
        // Whatever happens, nobody is ever told of anybody in another copy of the hall they are in.
        for (a, ids) in &self.shown {
            for b in ids.iter().filter_map(|id| self.bodies.get(id)) {
                let (x, y) = (self.g.copy_of(*a), self.g.copy_of(*b));
                let just_moved = x.is_some() && y.is_some() && x != y;
                assert!(!just_moved || self.stale(*a, *b), "{a:?} in {x:?} was shown {b:?} in {y:?}");
            }
        }
    }
    /// Players look round every few ticks, so someone who has just been parted from them may not be gone yet.
    fn stale(&self, a: AccountId, b: AccountId) -> bool {
        let id = self.bodies.iter().find(|x| *x.1 == b).unwrap().0;
        let me = self.bodies.iter().find(|x| *x.1 == a).unwrap().0;
        !self.g.sight().look(*me, &[]).contains(id)
    }
    fn wait(&mut self, ticks: usize) {
        for _ in 0..ticks {
            self.g.step(|_, _| Control::None);
            self.listen();
        }
    }
    fn sees(&self, i: usize) -> BTreeSet<AccountId> {
        self.shown[&who(i)].iter().filter_map(|id| self.bodies.get(id)).copied().filter(|a| *a != who(i)).collect()
    }
    fn copies(&self, n: usize) -> Vec<usize> {
        (0..n).map(|i| self.g.copy_of(who(i)).expect("in the hall").1).collect()
    }
    fn party(&mut self, a: usize, b: usize) {
        self.g.request(who(a), TxId(rand::random()), Action::Social(SocialAsk::Invite(Whom::Named(format!("Guest {b}"))))).unwrap();
        self.wait(40);
        let party = self.circles[&who(b)].invites[0].id;
        self.g.request(who(b), TxId(rand::random()), Action::Social(SocialAsk::AnswerParty { party, yes: true })).unwrap();
        self.wait(2);
    }
    fn outside(&self) -> Pose {
        scene()[0].out(DVec3::new(-15.0, 0.02, 8.0), DQuat::IDENTITY)
    }
}

#[test]
fn the_101st_player_is_in_a_copy_and_finds_free_floor_there() {
    let mut h = Hall::new(100, &[]);
    (0..103).for_each(|i| h.join(i));
    h.wait(12);
    let copies = h.copies(103);
    assert!(copies[..100].iter().all(|c| *c == 0) && copies[100..].iter().all(|c| *c == 1), "{copies:?}");
    assert_eq!(h.sees(100), BTreeSet::from([who(101), who(102)]));
    assert!(h.sees(0).len() > 20 && h.sees(0).iter().all(|a| *a < who(100)));
    // They stand where the first guests stood, and nobody of their own copy is in the way.
    let at: Vec<_> = (0..103).map(|i| foot(&h.g, who(i)).pos).collect();
    for c in [0..100, 100..103] {
        for i in c.clone() {
            assert!(c.clone().all(|j| i == j || at[i].distance(at[j]) > 1.0), "{i} stands in somebody");
        }
    }
    assert!(at[100].distance(at[0]) < 0.1);
}

#[test]
fn people_in_two_copies_neither_see_nor_hear_each_other_until_they_step_out() {
    let mut h = Hall::new(2, &[]);
    (0..4).for_each(|i| h.join(i));
    h.wait(12);
    assert_eq!(h.copies(4), [0, 0, 1, 1]);
    assert_eq!(h.sees(0), BTreeSet::from([who(1)]));
    let heard = h.g.hearing(&[who(0), who(2)]);
    assert_eq!((&heard[&who(0)].1, &heard[&who(2)].1), (&vec![who(1)], &vec![who(3)]));
    h.g.request(who(0), TxId(1), Action::Say { channel: Channel::Nearby, text: "Hello".into() }).unwrap();
    h.listen();
    assert_eq!(h.said.keys().copied().collect::<Vec<_>>(), [who(0), who(1)]);
    // Two of them, one from each, go to a hangar.
    let out = h.outside();
    h.g.move_person(who(0), out);
    h.g.move_person(who(2), Pose { pos: out.pos + out.rot * DVec3::X * 2.0, ..out });
    h.wait(12);
    assert_eq!((h.g.copy_of(who(0)), h.g.copy_of(who(2))), (None, None));
    assert!(h.sees(0).contains(&who(2)) && h.sees(2).contains(&who(0)));
    // Their places are kept for a moment, so a new guest does not get one; and then they are not.
    h.join(4);
    assert_eq!(h.g.copy_of(who(4)).unwrap().1, 2);
    h.wait(31 * 30);
    h.join(5);
    assert!(h.g.copy_of(who(5)).unwrap().1 < 2);
}

#[test]
fn a_party_is_never_split() {
    let mut h = Hall::new(3, &[Preview::Social]);
    (0..5).for_each(|i| h.join(i));
    assert_eq!(h.copies(5), [0, 0, 0, 1, 1]);
    h.g.move_person(who(4), h.outside());
    h.wait(2);
    h.party(0, 4);
    // Their friend's copy is full, so both go where there is room for two.
    h.wait(31 * 30);
    let back = foot(&h.g, who(3)).pose();
    h.g.move_person(who(4), Pose { pos: back.pos + back.rot * DVec3::X * 1.5, ..back });
    h.wait(12);
    assert_eq!(h.copies(5), [1, 0, 0, 1, 1]);
    assert!(h.sees(0).contains(&who(4)) && h.sees(4).contains(&who(0)) && !h.sees(0).contains(&who(1)));
}

#[test]
fn people_who_become_a_party_in_two_copies_come_together() {
    let mut h = Hall::new(3, &[Preview::Social]);
    (0..5).for_each(|i| h.join(i));
    assert_eq!(h.copies(5), [0, 0, 0, 1, 1]);
    h.party(0, 3);
    h.wait(40);
    assert_eq!(h.copies(5), [1, 0, 0, 1, 1]);
    assert!(h.sees(0).contains(&who(3)) && !h.sees(0).contains(&who(1)) && !h.sees(1).contains(&who(0)));
}

/// Points at somebody and holds the trigger.
fn shoot(h: &mut Hall, a: AccountId, b: AccountId, ticks: u32) {
    for i in 0..ticks {
        let (me, at) = (foot(&h.g, a), foot(&h.g, b));
        let d = (me.basis.inverse() * (at.pos + at.up() * 1.2 - me.pos - me.up() * (me.height - 0.12))).normalize();
        let (yaw, pitch) = ((-d.x).atan2(-d.z), d.y.asin());
        let aim = FootInput { yaw: me.last_input_yaw + yaw - me.look_yaw, pitch: me.last_input_pitch + pitch - me.look_pitch, gun: GunHold::Aiming, trigger: i > 25 && i % 8 < 4, ..Default::default() };
        h.g.step(|w, _| if w == a { Control::Foot(aim.clone()) } else { Control::None });
        h.listen();
    }
}

#[test]
fn nobody_is_shot_from_another_copy_and_nobody_gets_away_into_one() {
    let mut h = Hall::new(1, &[Preview::Fight]);
    (0..2).for_each(|i| h.join(i));
    let a = foot(&h.g, who(0)).pose();
    h.g.move_person(who(1), Pose { pos: a.pos + a.rot * DVec3::NEG_Z * 4.0, ..a });
    h.wait(12);
    assert_eq!(h.copies(2), [0, 1]);
    h.g.request(who(0), TxId(5), Action::Fight(FightAction::Draw { gun: Some(0) })).unwrap();
    h.wait(40);
    let unhurt = |h: &Hall| {
        let b = h.g.fighting().unwrap().body_of(who(1)).unwrap();
        b.is_up() && b.bleed_rate() == 0.0 && b.harm(tl_core::person::Limb::Chest) == 0.0
    };
    shoot(&mut h, who(0), who(1), 90);
    assert!(unhurt(&h));
    // Out in a hangar they meet, and the same gun hits.
    let out = h.outside();
    h.g.move_person(who(0), out);
    h.g.move_person(who(1), Pose { pos: out.pos + out.rot * DVec3::NEG_Z * 4.0, ..out });
    h.wait(12);
    shoot(&mut h, who(0), who(1), 90);
    assert!(!unhurt(&h));
    // Whoever was hit runs into the hall. The one after them comes to the same copy, full or not.
    h.g.move_person(who(1), a);
    h.wait(2);
    h.g.move_person(who(0), Pose { pos: a.pos + a.rot * DVec3::X * 2.0, ..a });
    h.wait(2);
    let copies = h.copies(2);
    assert_eq!(copies[0], copies[1]);
}
