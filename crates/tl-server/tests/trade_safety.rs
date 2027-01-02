//! ECO-009: every way players trade, cut at every step. Either person drops and their body is taken
//! away, or the disk fails at every save in turn. Afterwards no credit and no item is lost, doubled or
//! left on a table that is gone, and a request sent again with the same id does nothing twice.

use glam::{DQuat, DVec3};
use std::{collections::{BTreeMap, HashMap}, path::Path};
use tl_core::{deal::*, msg::*, AccountId, EntityId, FrameId, ItemId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_jobs::{bought_id, deal_id, Content};
use tl_ledger::{Asset, Fault, Holder, MemoryStorage, Place};
use tl_market::MarketSpec;
use tl_server::{game::Game, preview::Preview};
use tl_world::body;

const ANN: AccountId = AccountId(1000);
const BOB: AccountId = AccountId(1001);
const PAIR: [(AccountId, &str); 2] = [(ANN, "Ann"), (BOB, "Bob")];

fn open(disk: &MemoryStorage) -> Game<MemoryStorage> {
    static CONTENT: std::sync::OnceLock<Content> = std::sync::OnceLock::new();
    let content = CONTENT.get_or_init(|| Content::load(&Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")).unwrap()).clone();
    let mut g = Game::open(disk.clone(), content, HashMap::from([("tern".to_string(), ShipSpec::tern())]), 1_000).unwrap();
    g.market = Some(MarketSpec::standard());
    g.turn_on(Preview::Trade).unwrap();
    g
}
fn tx(name: &str) -> TxId {
    TxId(tl_ledger::derive_id(name, &[]))
}
fn hangar(aside: f64) -> Pose {
    tl_sim::scene()[0].out(DVec3::new(18.0 + aside, 0.0, 3.0), DQuat::IDENTITY)
}
fn vantry() -> Pose {
    Pose { frame: FrameId::Body(body::VANTRY), pos: DVec3::new(18.0, 0.0, 10.0), rot: DQuat::IDENTITY }
}
/// The crate of tea that Ann starts with.
fn tea() -> ItemId {
    bought_id(tx("tea"), 0)
}

/// How things stand: Ann's money, Bob's, and who owns what and where.
type Stand = (i64, i64, BTreeMap<ItemId, (AccountId, String)>);

struct World {
    g: Game<MemoryStorage>,
    disk: MemoryStorage,
    ids: HashMap<AccountId, EntityId>,
    /// Where each stands for the next step.
    at: HashMap<AccountId, Pose>,
}

impl World {
    /// Ann and Bob by the same freight lift, and a crate of tea of Ann's beside them.
    fn new() -> Self {
        let disk = MemoryStorage::new();
        let mut w = Self { g: open(&disk), disk, ids: HashMap::new(), at: HashMap::from([(ANN, hangar(0.0)), (BOB, hangar(1.5))]) };
        PAIR.iter().for_each(|(who, _)| w.join(*who));
        PAIR.iter().for_each(|(who, _)| w.g.vouch(*who));
        w.g.request(ANN, tx("tea"), Action::Deal(DealAsk::Buy { good: "tea_and_coffee".into(), crates: 1, at_most: 1_000_000, aboard: false })).unwrap();
        w
    }
    fn join(&mut self, who: AccountId) {
        let name = PAIR.iter().find(|p| p.0 == who).unwrap().1;
        let id = self.g.join(who, name).unwrap();
        self.ids.insert(who, id);
        self.g.move_person(who, self.at[&who]);
        self.tick(1);
    }
    fn tick(&mut self, ticks: u32) {
        (0..ticks).for_each(|_| self.g.step(|_, _| Control::None));
        self.g.take_out();
    }
    /// The server stops, dead or not, and starts again.
    fn reboot(&mut self) {
        self.disk.restart();
        self.g = open(&self.disk);
        PAIR.iter().for_each(|(who, _)| self.join(*who));
    }
    /// Their line drops, and after a while their body is taken away.
    fn remove(&mut self, who: AccountId) {
        // Only one who has been gone a minute gives up their place early.
        self.tick(60 * 30 + 1);
        assert!(self.g.free_a_place());
        self.tick(2);
        assert!(!self.g.has(who), "the body is gone");
    }
    fn credits(&self, who: AccountId) -> i64 {
        self.g.jobs().ledger().credits(who)
    }
    /// All the money of the two: in their wallets, locked for postings and orders, and with the port,
    /// which fines a ship that lands without asking, as the hauler's does here.
    fn money(&self) -> i64 {
        let l = self.g.jobs().ledger();
        let locked = |who| ["post", "order"].iter().map(|n| l.balance(&Holder::new(who, Place::Escrow(deal_id(tx(n)))), &Asset::Credits)).sum::<i64>();
        PAIR.iter().map(|(who, _)| l.credits(*who) + locked(*who)).sum::<i64>() + self.fines()
    }
    fn fines(&self) -> i64 {
        self.g.jobs().ledger().credits(tl_ledger::npc_account("corrin.port"))
    }
    /// Who owns what, and where it is.
    fn goods(&self) -> BTreeMap<ItemId, (AccountId, String)> {
        let all = self.g.jobs().ledger().items().filter(|(_, h)| h.owner == ANN || h.owner == BOB);
        all.map(|(i, h)| (i, (h.owner, format!("{:?}", h.place)))).collect()
    }
    /// Bob's money is counted with the landing fine, which only he pays: one that could not be saved
    /// as the disk died is let off, and that is no part of the trade.
    fn purses(&self) -> (i64, i64) {
        (self.credits(ANN), self.credits(BOB) + self.fines())
    }
    fn state(&self) -> Stand {
        let (ann, bob) = self.purses();
        (ann, bob, self.goods())
    }
    /// Nothing lost, nothing doubled, nothing stuck: the same money and the same things, each crate
    /// that lies or stands somewhere once in the world, and none in the hands of someone gone.
    fn check(&self, money: i64, things: &[ItemId], when: &str) {
        assert_eq!(self.money(), money, "{when}: money");
        let goods = self.goods();
        assert_eq!(goods.keys().copied().collect::<Vec<_>>(), things, "{when}: things");
        for (item, (_, place)) in &goods {
            let ship = PAIR.iter().any(|(who, _)| self.g.jobs().player(*who).is_some_and(|p| p.first_ship == *item));
            if ship {
                continue;
            }
            let seen = self.g.crates().crates().filter(|(_, c)| c.item == *item).count();
            if place.starts_with("Ship") {
                // Only dock hands can strap it, so it must never be left loose.
                assert!(self.g.crates().crates().all(|(_, c)| c.item != *item || c.strapped), "{when}: loose freight aboard");
            }
            let behind_a_counter = place.starts_with("Store");
            assert_eq!(seen, usize::from(!behind_a_counter), "{when}: {place}");
            assert!(!place.starts_with("Hands"), "{when}: {place}");
        }
    }
}

struct Step {
    who: AccountId,
    name: &'static str,
    ask: fn(&World) -> DealAsk,
    /// Where they have to be for it, and whether the hauler has flown there first.
    at: Option<fn() -> Pose>,
    flown: bool,
}
fn step(who: AccountId, name: &'static str, ask: fn(&World) -> DealAsk) -> Step {
    Step { who, name, ask, at: None, flown: false }
}

/// Sets a ship down at Vantry with its owner in it. How it is flown is tested elsewhere.
fn fly_to_vantry(w: &mut World, who: AccountId) {
    let item = w.g.jobs().player(who).unwrap().first_ship;
    if !w.g.ship(item).unwrap().1.on_ground() || w.g.ship(item).unwrap().1.pose.frame != FrameId::Body(body::VANTRY) {
        let above = Pose { frame: FrameId::Body(body::VANTRY), pos: DVec3::Y * 8.0, rot: DQuat::IDENTITY };
        let (above, _) = tl_world::World::with_sites().change_frame(&above, &Default::default(), FrameId::Body(body::ORU), w.g.tick()).unwrap();
        let s = w.g.ship_mut(item).unwrap();
        (s.pose, s.vel, s.visible.mode, s.visible.gear) = (above, Default::default(), tl_core::ship::FlightMode::Air, 1.0);
    }
    let there = w.g.ship(item).unwrap().0;
    w.g.move_person(who, Pose { frame: FrameId::Interior(there), pos: DVec3::new(0.0, 0.3, 0.0), rot: DQuat::IDENTITY });
    w.tick(900);
}

fn send(w: &mut World, s: &Step, name: &str) -> Result<(), Refusal> {
    if !w.g.has(s.who) {
        return Err(Refusal::Gone);
    }
    if let Some(at) = s.at {
        w.at.insert(s.who, at());
        w.g.move_person(s.who, at());
        w.tick(1);
    }
    if s.flown {
        fly_to_vantry(w, s.who);
    }
    let ask = (s.ask)(w);
    let done = w.g.request(s.who, tx(name), Action::Deal(ask));
    w.g.take_out();
    done
}

struct Way {
    name: &'static str,
    steps: fn() -> Vec<Step>,
    /// A table is only in memory: once it is gone, both lay it again.
    table: bool,
}

/// Each does what is left to be done. What was done already is asked again with the same id.
fn finish(w: &mut World, way: &Way, want: &Stand) {
    let steps = (way.steps)();
    for s in &steps {
        let done = send(w, s, s.name);
        // The server restarted while a crate was being shifted, and put it down: it says no, and a new
        // request moves it. (`Jobs::shift`.)
        if done.is_err() && matches!((s.ask)(w), DealAsk::Shift { .. }) && w.goods() != want.2 {
            let _ = send(w, s, &format!("{} anew", s.name));
        }
    }
    if way.table && w.state() != *want {
        // Whatever was laid half way is cleared first, as someone would who sees it.
        let _ = w.g.request(ANN, tx("clear"), Action::Deal(DealAsk::EndSwap));
        for s in &steps {
            let _ = send(w, s, &format!("{} anew", s.name));
        }
    }
}

fn things(w: &World) -> Vec<ItemId> {
    w.goods().into_keys().collect()
}

/// Runs a way undisturbed, checking as it goes. Gives how it ends and how many saves it took.
fn calm(way: &Way) -> (Stand, u64) {
    let mut w = World::new();
    let (money, had) = (w.money(), things(&w));
    let first = w.disk.commits();
    for s in (way.steps)() {
        send(&mut w, &s, s.name).unwrap_or_else(|e| panic!("{}: {}: {e:?}", way.name, s.name));
        w.check(money, &had, &format!("{}: after {}", way.name, s.name));
    }
    (w.state(), w.disk.commits() - first)
}

/// Either of the two drops before or after any step, their body goes, and they come back.
fn drops_at_every_step(way: &Way) {
    let (want, _) = calm(way);
    let count = (way.steps)().len();
    for at in 0..=count {
        for (gone, name) in PAIR {
            let when = format!("{}: {name} drops before step {at}", way.name);
            let mut w = World::new();
            let (money, had) = (w.money(), things(&w));
            let steps = (way.steps)();
            for s in &steps[..at] {
                send(&mut w, s, s.name).unwrap_or_else(|e| panic!("{when}: {}: {e:?}", s.name));
            }
            w.g.leave(gone);
            // The other does not know yet, and goes on. Whether that works or not, nothing goes astray.
            if let Some(s) = steps.get(at).filter(|s| s.who != gone) {
                let _ = send(&mut w, s, s.name);
            }
            w.check(money, &had, &format!("{when}, body still there"));
            w.remove(gone);
            w.check(money, &had, &format!("{when}, body gone"));
            w.join(gone);
            // Whatever was done is asked once more with the same id.
            let before = w.state();
            for s in &steps[..at] {
                let _ = send(&mut w, s, s.name);
                assert_eq!(w.purses(), (before.0, before.1), "{when}: {} again paid twice", s.name);
                assert_eq!(things(&w), had, "{when}: {} again", s.name);
            }
            finish(&mut w, way, &want);
            w.check(money, &had, &when);
            assert_eq!(w.state(), want, "{when}");
        }
    }
}

/// The disk fails at every save in turn, in each way it can.
fn killed_at_every_save(way: &Way) {
    let (want, saves) = calm(way);
    for fault in [Fault::BeforeCommit, Fault::AfterCommit, Fault::LostReply] {
        for n in 0..saves {
            let when = format!("{}: {fault:?} at save {n} of {saves}", way.name);
            let mut w = World::new();
            let (money, had) = (w.money(), things(&w));
            w.disk.fail_after(n, fault);
            for s in (way.steps)() {
                let _ = send(&mut w, &s, s.name);
            }
            // A lost reply leaves the server running. The others kill it.
            if fault == Fault::LostReply {
                w.disk.restart();
            } else {
                w.reboot();
                w.check(money, &had, &format!("{when}, started again"));
            }
            finish(&mut w, way, &want);
            w.check(money, &had, &when);
            assert_eq!(w.state(), want, "{when}");
            // And once more from the disk, with every request sent again.
            w.reboot();
            for s in (way.steps)() {
                let _ = send(&mut w, &s, s.name);
            }
            w.check(money, &had, &format!("{when}, asked again after a restart"));
            assert_eq!(w.purses(), (want.0, want.1), "{when}: asked again");
        }
    }
}

// Send money

const PAY: Way = Way { name: "pay", table: false, steps: || vec![step(ANN, "pay", |w| DealAsk::Pay { to: w.ids[&BOB], amount: 50 })] };

// Face to face

const SWAP: Way = Way {
    name: "swap",
    table: true,
    steps: || {
        vec![
            step(ANN, "ask", |w| DealAsk::Swap { with: w.ids[&BOB] }),
            step(BOB, "yes", |w| DealAsk::Swap { with: w.ids[&ANN] }),
            step(ANN, "lay out", |_| DealAsk::Offer { credits: 0, items: vec![tea()] }),
            step(BOB, "put down", |_| DealAsk::Offer { credits: 40, items: vec![] }),
            step(ANN, "agree", |_| DealAsk::Agree { rev: 2 }),
            step(BOB, "agree too", |_| DealAsk::Agree { rev: 2 }),
        ]
    },
};

// Stalls

const STALL_SALE: Way = Way {
    name: "a stall sale",
    table: false,
    steps: || vec![step(ANN, "list", |_| DealAsk::List { item: tea(), price: 25 }), step(BOB, "buy", |_| DealAsk::BuyListed { id: deal_id(tx("list")) })],
};
const STALL_TAKEN_BACK: Way = Way {
    name: "a stall taken back",
    table: false,
    steps: || vec![step(ANN, "list", |_| DealAsk::List { item: tea(), price: 25 }), step(ANN, "unlist", |_| DealAsk::Unlist { id: deal_id(tx("list")) })],
};

// Standing orders

fn order(_: &World) -> DealAsk {
    DealAsk::Order { good: "tea_and_coffee_tonne".into(), price: 60, crates: 2, hours: 48 }
}
const ORDER: Way = Way {
    name: "a standing order",
    table: false,
    steps: || {
        vec![
            step(BOB, "order", order),
            step(ANN, "fill", |_| DealAsk::Fill { id: deal_id(tx("order")), item: tea() }),
            step(BOB, "cancel", |_| DealAsk::CancelOrder { id: deal_id(tx("order")) }),
            step(BOB, "fetch", |_| DealAsk::Fetch { item: tea() }),
        ]
    },
};

// Hired haulers

fn post(_: &World) -> DealAsk {
    let none = String::new;
    DealAsk::Post(ContractForm { kind: "contract_haul".into(), about: "tea".into(), count: 1, from: none(), to: "vantry.pad".into(), crates: vec![tea()], flat: 200, share_bp: 0, least_share: 0, costs: 0, bond: 0, hours: 2 })
}
const HAULER: Way = Way {
    name: "a hired hauler",
    table: false,
    steps: || {
        vec![
            step(ANN, "post", post),
            step(BOB, "sign", |_| DealAsk::Sign { id: deal_id(tx("post")) }),
            step(BOB, "load", |_| DealAsk::Shift { items: vec![tea()], aboard: true }),
            Step { flown: true, ..step(BOB, "unload", |_| DealAsk::Shift { items: vec![tea()], aboard: false }) },
            Step { at: Some(vantry), ..step(ANN, "fetch", |_| DealAsk::Fetch { item: tea() }) },
        ]
    },
};
const HAULER_NOT_WANTED: Way = Way {
    name: "a posting taken back",
    table: false,
    steps: || vec![step(ANN, "post", post), step(ANN, "unpost", |_| DealAsk::Unpost { id: deal_id(tx("post")) })],
};

#[test]
fn sent_money_survives_a_drop() {
    drops_at_every_step(&PAY);
}
#[test]
fn sent_money_survives_a_dead_server() {
    killed_at_every_save(&PAY);
}
#[test]
fn a_swap_survives_a_drop() {
    drops_at_every_step(&SWAP);
}
#[test]
fn a_swap_survives_a_dead_server() {
    killed_at_every_save(&SWAP);
}
#[test]
fn a_stall_survives_a_drop() {
    drops_at_every_step(&STALL_SALE);
    drops_at_every_step(&STALL_TAKEN_BACK);
}
#[test]
fn a_stall_survives_a_dead_server() {
    killed_at_every_save(&STALL_SALE);
    killed_at_every_save(&STALL_TAKEN_BACK);
}
#[test]
fn a_standing_order_survives_a_drop() {
    drops_at_every_step(&ORDER);
}
#[test]
fn a_standing_order_survives_a_dead_server() {
    killed_at_every_save(&ORDER);
}
#[test]
fn a_hired_haul_survives_a_drop() {
    drops_at_every_step(&HAULER);
    drops_at_every_step(&HAULER_NOT_WANTED);
}
#[test]
fn a_hired_haul_survives_a_dead_server() {
    killed_at_every_save(&HAULER);
    killed_at_every_save(&HAULER_NOT_WANTED);
}
