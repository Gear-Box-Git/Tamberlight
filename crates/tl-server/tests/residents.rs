//! The simulated residents in the running game, without a network.

use glam::DVec3;
use std::{collections::HashMap, path::{Path, PathBuf}, sync::LazyLock};
use tl_core::{msg::*, story::*, AccountId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::MemoryStorage;
use tl_server::{game::{Game, Start}, preview::Preview};

const ANN: AccountId = AccountId(1000);
const START: u64 = 1_800_000_000;

fn data() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")
}
static CONTENT: LazyLock<Content> = LazyLock::new(|| {
    tl_world::set_outposts(true);
    Content::load(&data()).unwrap()
});

struct Visit {
    g: Game<MemoryStorage>,
    here: Vec<Local>,
    told: usize,
    said: Vec<(String, Said)>,
}

fn open(disk: &MemoryStorage, now: u64) -> Visit {
    let mut g = Game::open(disk.clone(), CONTENT.clone(), HashMap::from([("tern".to_string(), ShipSpec::tern())]), now).unwrap();
    g.start = Start::Seat;
    g.data = Some(data());
    g.market = Some(tl_market::MarketSpec::standard());
    g.turn_on(Preview::Outposts).unwrap();
    g.turn_on(Preview::Trade).unwrap();
    g.turn_on(Preview::Stories).unwrap_or_else(|e| panic!("{e}"));
    g.join(ANN, "Ann").unwrap();
    Visit { g, here: vec![], told: 0, said: vec![] }
}

impl Visit {
    fn run(&mut self, ticks: u32) {
        for _ in 0..ticks {
            self.g.step(|_, _| Control::None);
            self.listen();
        }
    }
    fn listen(&mut self) {
        for (_, m) in self.g.take_out() {
            match m {
                ToClient::Event(GameEvent::Local(LocalNews::Here { people })) => (self.here, self.told) = (people, self.told + 1),
                ToClient::Event(GameEvent::Local(LocalNews::Says { name, line })) => self.said.push((name, line)),
                _ => {}
            }
        }
    }
    /// The first spot of an address, for someone at this end of the world.
    fn spot(&self, address: &str) -> Pose {
        let all = &self.g.residents().unwrap().setting().stands;
        let stand = all.iter().find(|s| s.address == address).unwrap();
        stand.spot.pose(&self.g.world, &self.g.where_is(ANN).unwrap(), self.g.tick()).unwrap()
    }
    fn go(&mut self, at: Pose) {
        self.g.move_person(ANN, at);
        self.run(40);
    }
    fn greet(&mut self, id: u32) -> Result<(), Refusal> {
        let r = self.g.request(ANN, TxId(rand::random()), Action::Greet(id));
        self.listen();
        r
    }
}

#[test]
fn only_those_near_are_told_of_and_they_answer() {
    let mut v = open(&MemoryStorage::new(), START);
    assert_eq!(v.greet(1), Err(Refusal::TooFar));
    let bar = v.spot("vantry/ice_bar");
    v.go(bar);
    let stands = v.g.residents().unwrap().setting().stands.clone();
    assert!(v.here.len() > 10, "{:?}", v.here);
    assert!(v.here.iter().all(|l| stands[usize::from(l.spot)].address.starts_with("vantry/")));
    // Nothing more is said until somebody comes or goes.
    let told = v.told;
    v.run(90);
    assert_eq!(v.told, told);
    let away = |l: &Local| DVec3::from(stands[usize::from(l.spot)].spot.at).distance(bar.pos);
    let near = v.here.iter().min_by(|a, b| away(a).total_cmp(&away(b))).unwrap().clone();
    let far = v.here.iter().max_by(|a, b| away(a).total_cmp(&away(b))).unwrap().clone();
    v.greet(near.id).unwrap();
    assert_eq!(v.said[0].0, near.name);
    assert!(!v.said[0].1.text.is_empty());
    assert_eq!(v.greet(far.id), Err(Refusal::TooFar));
    let someone_else = (0..5000).find(|i| v.here.iter().all(|l| l.id != *i)).unwrap();
    assert_eq!(v.greet(someone_else), Err(Refusal::Gone));
    // Out in the open there is nobody.
    v.go(Pose { pos: bar.pos + DVec3::Y * 2_000.0, ..bar });
    assert!(v.here.is_empty());
}

#[test]
fn people_come_and_go_with_the_clock() {
    let mut v = open(&MemoryStorage::new(), START);
    let bar = v.spot("vantry/ice_bar");
    v.go(bar);
    let before = v.here.clone();
    let mut news = 0;
    for hour in 1..=8 {
        let told = v.told;
        v.g.set_now(START + hour * 3600);
        v.run(40);
        news += v.told - told;
    }
    assert_ne!(v.here, before);
    // Told once an hour here, whenever it changed.
    assert!((3..=8).contains(&news), "{news}");
}

#[test]
fn a_day_without_water_is_remembered_after_a_restart() {
    let disk = MemoryStorage::new();
    let mut v = open(&disk, START);
    v.run(2);
    let moods = |v: &Visit| v.g.residents().unwrap().people().people().iter().map(|r| u64::from(r.mood)).sum::<u64>();
    let names = |v: &Visit| { let r = v.g.residents().unwrap(); r.people().people().iter().take(50).map(|p| r.people().name(r.setting(), p)).collect::<Vec<_>>() };
    let (first, who) = (moods(&v), names(&v));
    v.g.set_now(START + 86_400);
    v.run(2);
    let second = moods(&v);
    assert_ne!(first, second);
    v.g.save();
    drop(v);
    let mut v = open(&disk, START + 86_400);
    v.run(2);
    assert_eq!((moods(&v), names(&v)), (second, who));
}
