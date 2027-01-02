//! Players who try everything at once, on the real server's game with its unfinished features on, one at
//! a time and all together: every request there is, sensible or not, in every state, sent twice, over
//! dropped lines and killed servers. Nothing may crash, hang, or make money or goods out of nothing.

use glam::{DQuat, DVec3};
use std::{
    collections::{BTreeMap, HashMap},
    panic::{catch_unwind, AssertUnwindSafe},
    path::{Path, PathBuf},
    sync::OnceLock,
    time::Instant,
};
use tl_bots::{link::Incoming, pilot::{Pilot, Stage}, sim_link::{Quality, Rng, SimLink, Wire}};
use tl_combat::Ask;
use tl_core::{deal::*, fight::{FightAction, RoundKind}, make::*, msg::*, person::ToolHead, ship::{FlightMode, PilotInput}, social::*, story::StoryAsk, test::*, AccountId, EntityId, FrameId, ItemId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_bases::{Spot, Survey};
use tl_jobs::{Content, Ctx, Jobs};
use tl_ledger::{derive_id, Asset, Batch, Entry, Holder, Ledger, Place, MemoryStorage, RecordChange, AWAY, MINT, SCRAP};
use tl_market::MarketSpec;
use tl_server::{game::{Game, Start}, preview::Preview};
use tl_systems::{Consumer, Job, Order, PartKind, Preset};
use tl_world::{body, World};

type G = Game<MemoryStorage>;

/// Everything that can be switched on in a `Game`. `Fight` has nothing behind it yet.
const ALL: [Preview; 7] = [Preview::Trade, Preview::Combat, Preview::Outposts, Preview::Wick, Preview::Craft, Preview::Bases, Preview::Social];

fn data() -> PathBuf {
    Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")
}
fn specs() -> &'static HashMap<String, ShipSpec> {
    static S: OnceLock<HashMap<String, ShipSpec>> = OnceLock::new();
    S.get_or_init(|| {
        let files = std::fs::read_dir(data().join("ships")).unwrap().map(|f| f.unwrap().path()).filter(|p| p.extension().is_some_and(|e| e == "ron"));
        files.map(|p| (p.file_stem().unwrap().to_string_lossy().into_owned(), ShipSpec::from_ron(&std::fs::read_to_string(&p).unwrap()).unwrap())).collect()
    })
}

fn open(disk: &MemoryStorage, on: &[Preview], clock: u64, testing: bool) -> G {
    // The buildings are read once for the whole program, so every world here has the outposts.
    tl_world::set_outposts(true);
    let mut g = Game::open(disk.clone(), Content::load(&data()).unwrap(), specs().clone(), clock).unwrap();
    g.start = Start::Flat;
    g.data = Some(data());
    g.market = Some(MarketSpec::standard());
    g.social = Some(tl_social::Rules::load(&data()).unwrap());
    on.iter().for_each(|p| g.turn_on(*p).unwrap());
    if testing {
        g.allow_tests();
    }
    g
}

/// What everybody but the world itself owns: credits, things, and kilograms of loose goods.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
struct Wealth(i64, i64, i64);

fn wealth(g: &G) -> Wealth {
    let mut w = Wealth::default();
    for (_, a, n) in g.jobs().ledger().holdings().filter(|(h, ..)| ![MINT, SCRAP, AWAY].contains(&h.owner)) {
        match a {
            Asset::Credits => w.0 += n,
            Asset::Item(_) => w.1 += n,
            Asset::Bulk(_) => w.2 += n,
        }
    }
    w
}

fn who(i: usize) -> AccountId {
    AccountId(1000 + i as u128)
}

fn designs() -> &'static [String] {
    static D: OnceLock<Vec<String>> = OnceLock::new();
    D.get_or_init(|| {
        let mut all: Vec<String> = tl_craft::Rules::standard().designs.keys().cloned().collect();
        all.sort();
        all.extend(["tool".to_string(), "nothing".into()]);
        all
    })
}

fn remember(l: &mut Vec<u64>, n: u64) {
    l.retain(|m| *m != n);
    l.push(n);
}

/// Money, goods at the freight lift, and goods in the ship.
fn stock(disk: &MemoryStorage, me: AccountId) {
    let mut j = Jobs::open(Ledger::open(disk.clone()).unwrap(), Content::load(&data()).unwrap()).unwrap();
    j.new_player(me).unwrap();
    let ship = j.player(me).unwrap().first_ship;
    let id = |what: &str, n: u32| TxId(derive_id(what, &[me.0, n.into()]));
    j.ledger_mut().apply(id("money", 0), &Entry::credits(Holder::wallet(MINT), Holder::wallet(me), 300_000)).unwrap();
    let port = Place::Site("corrin.freight".into());
    for (k, (good, at)) in [("scrap", &port), ("copper_wire", &port), ("hull_plate_tonne", &Place::Ship(ship)), ("suit_cloth", &Place::Ship(ship)), ("copper_wire", &Place::Ship(ship)), ("fine_steel", &Place::Ship(ship)), ("resin", &Place::Ship(ship))].into_iter().enumerate() {
        let (kg, k) = (j.crate_kg(good).unwrap(), k as u32);
        let loose = Entry::transfer(Holder::wallet(MINT), Holder::new(me, at.clone()), Asset::Bulk(j.content().traded(good).into()), kg);
        j.ledger_mut().apply(id("loose", k), &loose).unwrap();
        j.fill_crate(Ctx::new(id("crate", k), 1_000), me, good, Holder::new(me, at.clone()), at.clone()).unwrap();
    }
    if me == who(2) {
        return; // stays a new player, who may not do everything yet
    }
    drop(j);
    let mut l = Ledger::open(disk.clone()).unwrap();
    let mut crafts = tl_craft::Crafts::open(&mut l, tl_craft::Rules::standard()).unwrap();
    for (n, design) in designs().iter().filter(|d| d.contains('.')).step_by(5).enumerate() {
        crafts.teach(&mut l, id("plan", n as u32), me, design, 100).unwrap();
    }
    let (key, row) = l.records(tl_jobs::KIND_PLAYER).unwrap().into_iter().find(|(_, r)| String::from_utf8_lossy(r).contains(&ship.0.to_string())).unwrap();
    let mut player: serde_json::Value = serde_json::from_slice(&row).unwrap();
    player["done"] = serde_json::json!({ "courier_cake_for_pim": tl_jobs::SETTLED_AFTER_JOBS });
    let records = vec![RecordChange::put(tl_jobs::KIND_PLAYER, key, serde_json::to_vec(&player).unwrap())];
    l.commit(Batch { tx: id("settled", 0), entries: vec![], records }).unwrap();
}

/// Flat places on Oru, as in `makers.rs`.
fn plots() -> &'static [Pose] {
    static P: OnceLock<Vec<Pose>> = OnceLock::new();
    P.get_or_init(|| {
        let (world, r) = (World::current(), tl_bases::Rules::standard());
        let s = Survey { world: &world, belt: None };
        let spots = (0..60).map(|k| Spot::Moon { body: body::ORU, lat: -50.0 + f64::from(k % 10) * 10.0, lon: f64::from(k / 10) * 57.0 + 3.0, heading: 0.0 });
        let steep = |p: &Spot| s.depths(p, s.level(p, r.base.plot_cells).unwrap(), (0, 0), r.base.plot_cells).unwrap().into_iter().fold(0.0, f64::max);
        let mut all: Vec<_> = spots.filter(|p| s.to_places(p) > r.base.from_places).map(|p| (steep(&p), p)).collect();
        all.sort_by(|a, b| a.0.total_cmp(&b.0));
        all.iter().take(3).map(|(_, p)| Pose { frame: FrameId::Body(body::ORU), pos: Survey::place(p, s.level(p, r.base.plot_cells).unwrap(), DVec3::ZERO), rot: p.turn() }).collect()
    })
}

/// The names of the files in a folder of the game's data.
fn names(folder: &str) -> Vec<String> {
    let mut all: Vec<_> = std::fs::read_dir(data().join(folder)).unwrap().map(|f| f.unwrap().path()).filter(|p| p.extension().is_some_and(|e| e == "ron")).map(|p| p.file_stem().unwrap().to_string_lossy().into_owned()).collect();
    all.sort();
    all
}

/// Every word in the lists of guns, armour and what goes with them, most of which are things to buy.
fn gear() -> &'static [String] {
    static G: OnceLock<Vec<String>> = OnceLock::new();
    G.get_or_init(|| {
        let text: String = names("gear").iter().map(|n| std::fs::read_to_string(data().join("gear").join(format!("{n}.ron"))).unwrap()).collect();
        let mut all: Vec<_> = text.split('"').skip(1).step_by(2).filter(|w| w.contains('_') && w.chars().all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || c == '_')).map(String::from).collect();
        all.sort();
        all.dedup();
        all
    })
}

struct Fuzz {
    on: Vec<Preview>,
    testing: bool,
    disk: MemoryStorage,
    game: G,
    rng: Rng,
    clock: u64,
    now: u64,
    seq: u64,
    players: usize,
    online: Vec<bool>,
    held: HashMap<AccountId, Control>,
    /// Numbers the server has told of, the newest last, to ask about again.
    ids: Vec<u64>,
    /// The same by what they number, such as `Who` or `Invite`.
    named: HashMap<String, Vec<u64>>,
    bodies: Vec<EntityId>,
    log: Vec<String>,
    faults: Vec<String>,
    /// The most each kind of request has added to what players own.
    gains: BTreeMap<String, Wealth>,
    /// What the players are busy with: 0 to 5, as in `action`.
    theme: usize,
    /// The crate everybody is after, in theme 6.
    focus: Option<ItemId>,
    /// Whether a server comes back at once.
    clock_stands: bool,
    oks: BTreeMap<String, (u32, u32)>,
    whys: BTreeMap<String, u32>,
    slow: BTreeMap<String, f64>,
}

fn kind(a: &Action) -> String {
    let s = if let Action::Combat(b) = a { format!("Combat({:?}", tl_combat::decode::<Ask>(b)) } else { format!("{a:?}") };
    let mut out = String::new();
    for c in s.chars() {
        if c.is_alphanumeric() {
            out.push(c);
        } else if c == '(' && !out.contains("Pay") && out.matches('.').count() < 2 {
            out.push('.');
        } else {
            break;
        }
    }
    out
}

impl Fuzz {
    fn new(on: &[Preview], testing: bool, players: usize, seed: u64) -> Self {
        let disk = MemoryStorage::new();
        let clock = 1_800_000_000;
        (0..players).for_each(|i| stock(&disk, who(i)));
        let game = open(&disk, on, clock, testing);
        let mut f = Self { on: on.into(), testing, disk, game, rng: Rng(seed), clock, now: 0, seq: seed << 32, players, online: vec![false; players], held: HashMap::new(), ids: vec![0, 1], named: HashMap::new(), bodies: vec![EntityId(0); players], log: vec![], faults: vec![], gains: BTreeMap::new(), theme: 0, focus: None, clock_stands: false, oks: BTreeMap::new(), whys: BTreeMap::new(), slow: BTreeMap::new() };
        (0..players).for_each(|i| {
            f.join(i);
            // Otherwise everything they try with each other would be refused.
            f.game.vouch(who(i));
        });
        f
    }
    fn n(&mut self, n: usize) -> usize {
        (self.rng.unit() * n as f64) as usize % n.max(1)
    }
    fn chance(&mut self, p: f64) -> bool {
        self.rng.unit() < p
    }
    fn pick<T: Clone>(&mut self, all: &[T]) -> T {
        let i = self.n(all.len());
        all[i].clone()
    }
    fn join(&mut self, i: usize) {
        self.bodies[i] = self.game.join(who(i), &format!("Bot {i}")).unwrap();
        self.online[i] = true;
        self.log.push(format!("{}: join {i}", self.now));
    }
    fn body(&mut self) -> EntityId {
        self.pick(&self.bodies.clone())
    }
    /// A number that names one of these, most of the time.
    fn of(&mut self, kinds: &[&str]) -> u64 {
        let k = self.pick(kinds);
        match self.named.get(k).filter(|l| !l.is_empty()).cloned() {
            Some(l) if self.chance(0.95) => {
                let near = l.len() - l.len().saturating_sub(8);
                l[l.len() - 1 - self.n(near)]
            }
            _ => self.id(),
        }
    }
    fn item(&mut self, i: usize) -> ItemId {
        if let Some(f) = self.focus.filter(|_| self.theme == 6) {
            if self.chance(0.85) {
                return f;
            }
        }
        let mine = self.chance(0.8);
        let all: Vec<ItemId> = self.game.jobs().ledger().items().filter(|(_, h)| !mine || h.owner == who(i)).map(|(i, _)| i).collect();
        if all.is_empty() { ItemId(77) } else { let k = self.n(all.len()); all[k] }
    }
    fn items(&mut self, i: usize) -> Vec<ItemId> {
        let n = self.pick(&[0, 1, 1, 1, 2, 3]);
        (0..n).map(|_| self.item(i)).collect()
    }
    fn id(&mut self) -> u64 {
        let far = self.pick(&[3, 12, 60]).min(self.ids.len());
        let k = self.n(far);
        self.ids[self.ids.len() - 1 - k]
    }
    fn money(&mut self) -> i64 {
        if self.chance(0.85) { self.pick(&[1, 10, 100, 1_000, 5_000]) } else { self.pick(&[0, -1, -1_000, i64::MAX, i64::MIN, i64::MAX / 2]) }
    }
    fn float(&mut self) -> f64 {
        self.pick(&[0.0, 1.0, -1.0, 0.3, 45.0, 1e9, f64::NAN, f64::INFINITY, -1e300])
    }
    fn good(&mut self) -> String {
        let keys: Vec<String> = self.game.jobs().content().goods.keys().cloned().collect();
        if self.chance(0.05) { self.pick(&["".to_string(), "nothing".into()]) } else { self.pick(&keys) }
    }
    fn text(&mut self) -> String {
        self.pick(&["Bot 0", "Bot 1", "Bot 2", "", " ", "Nobody", "ABC", "\u{202e}x\0\n", "éé日本", "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA"]).into()
    }
    fn known(&mut self) -> Who {
        Who(self.of(&["Who"]))
    }
    fn whom(&mut self) -> Whom {
        match self.n(3) {
            0 => Whom::Known(self.known()),
            1 => Whom::Near(self.body()),
            _ if self.chance(0.7) => Whom::Named(format!("Bot {}", self.n(3))),
            _ => Whom::Named(self.text()),
        }
    }
    fn deal(&mut self, i: usize) -> DealAsk {
        use DealAsk::*;
        let (item, aboard) = (self.item(i), self.chance(0.5));
        match self.n(32) {
            0 => Shop,
            28 => BuyRover { model: self.pick(&["cob", "cob", "tern", ""]).into(), at_most: self.money() },
            29 => BringRover { rover: item },
            30 => StoreRover { rover: item, at_most: self.pick(&[0, 600, i64::MAX, -1]) },
            31 => SellRover { rover: item, at_least: self.pick(&[0, 7_200, -1, i64::MAX]) },
            1..=3 => Buy { good: self.good(), crates: self.pick(&[1, 1, 1, 2, 5, 0, u32::MAX]), at_most: self.pick(&[i64::MAX, i64::MAX, 100_000, 0]), aboard },
            4 | 5 => Sell { items: self.items(i), at_least: self.pick(&[0, 0, 1, -1000, i64::MIN]) },
            6 => Shift { items: self.items(i), aboard },
            7 => Stalls,
            8 => List { item, price: self.money() },
            9 => BuyListed { id: self.of(&["ListingCard"]) },
            10 => Unlist { id: self.of(&["ListingCard"]) },
            11 => Fetch { item },
            12 => Order { good: self.good(), price: self.money(), crates: self.pick(&[1, 2, 0, u32::MAX]), hours: self.pick(&[1, 24, 24, 0, u32::MAX]) },
            13 => Fill { id: self.of(&["OrderCard"]), item },
            14 => CancelOrder { id: self.of(&["OrderCard"]) },
            15 => Contracts,
            16 | 17 => {
                let kinds: Vec<String> = self.game.jobs().content().contracts.keys().cloned().collect();
                let sites: Vec<String> = self.game.jobs().content().sites.keys().cloned().collect();
                Post(ContractForm {
                    kind: self.pick(&kinds),
                    about: if aboard { self.good() } else { self.text() },
                    count: self.pick(&[0, 0, 1, 1, 2, u32::MAX]),
                    from: self.pick(&sites),
                    to: self.pick(&sites),
                    crates: self.items(i),
                    flat: self.money(),
                    share_bp: self.pick(&[0, 0, 0, 0, 100, 10_000, u16::MAX]),
                    least_share: self.pick(&[0, 0, 0, 0, 1, -1]),
                    costs: self.pick(&[0, 0, 0, 0, 10, -10, i64::MAX]),
                    bond: self.pick(&[0, 0, 0, 0, 10, -10, i64::MAX]),
                    hours: self.pick(&[1, 24, 24, 0, u32::MAX]),
                })
            }
            18 => Unpost { id: self.of(&["ContractCard"]) },
            19 => Sign { id: self.of(&["ContractCard"]) },
            20 => Pay { to: self.body(), amount: self.money() },
            21 | 22 => Swap { with: self.body() },
            23 => Offer { credits: self.money(), items: self.items(i) },
            24 => Agree { rev: self.pick(&[0, 1, 2, 3, 4, u32::MAX]) },
            25 => EndSwap,
            26 => Works,
            _ if aboard => Melt { method: self.pick(&["slow_leach", "steady_melt", "cold_crush", "rush", ""]).into(), items: self.items(i) },
            _ => Pour { id: self.of(&["BatchCard"]), aboard },
        }
    }
    fn make(&mut self, i: usize) -> MakeAsk {
        use MakeAsk::*;
        let (item, on) = (self.item(i), self.chance(0.5));
        let (x, z) = (self.pick(&[0, 1, 2, 3, 5, -1, -4, i32::MAX, i32::MIN]), self.pick(&[0, 1, 2, 3, 5, -1, -4, i32::MAX, i32::MIN]));
        let design = self.pick(designs());
        let part = self.pick(&[0u32, 1, 2, 3, 4, 5, 6, u32::MAX]);
        match self.n(34) {
            0 => Bench,
            1 | 2 => Bring { items: self.items(i) },
            3 | 4 => Pack { crate_of: self.good(), aboard: on },
            5 => Make { design },
            6 | 7 => Refine { process: self.pick(&["mill_plate", "fine_steel", "ceramic", "resin", "suit_cloth", "copper_wire", "circuits", "no"]).into(), batches: self.pick(&[1, 1, 2, 0, 100_000, u32::MAX]) },
            8 => Collect { order: self.of(&["OrderView"]) },
            9 => Stop { order: self.of(&["OrderView"]) },
            10 => BuyPlan { design },
            11 => TakeApart { item },
            12 => Reclaim,
            13 => Mine,
            14 => Base,
            15 => Ground,
            16 => Survey { heading: self.float() as f32, company: on },
            17 | 18 => Claim { name: if on { "Home".into() } else { self.text() }, heading: if on { 0.0 } else { self.float() as f32 }, company: self.chance(0.3) },
            19 => Extend { x, z },
            20 => PayRent { base: self.of(&["BaseCard"]), days: self.pick(&[1, 7, 0, u32::MAX]) },
            21 => Rename { name: self.text() },
            22 => Admit { who: self.body(), role: self.pick(&[GuestRole::Visitor, GuestRole::Helper, GuestRole::Keeper, GuestRole::Builder]) },
            23 => Dismiss { guest: self.of(&["GuestCard"]) },
            24..=26 => {
                let modules = ["tent", "living", "wind_tower", "sun_field", "generator", "water_works", "greenhouse", "drill", "store", "workshop", "rover_bay", "landing_pad", "watch_mast", "gun_post", "shield", ""];
                Place { module: self.pick(&modules).into(), x, z, turn: self.pick(&[0, 1, 2, 3, 4, 255]) }
            }
            27 => Upgrade { id: part },
            28 => CancelBuild { id: part },
            29 => TakeDown { id: part },
            30 => Switch { id: part, on },
            31 => Rack { item },
            32 => Unrack { item },
            _ if self.chance(0.3) => Abandon,
            _ => Base,
        }
    }
    fn social(&mut self) -> SocialAsk {
        use SocialAsk::*;
        let (id, yes) = (self.id(), self.chance(0.8));
        let rank = self.pick(&[0u8, 1, 2, 3, 255]);
        match self.n(29) {
            0 => ShowCompany,
            1 | 2 => Befriend(self.whom()),
            3 => Unfriend(self.known()),
            4 => Block { who: self.whom(), yes: !yes },
            5 => Lend(yes),
            6 | 7 => Invite(self.whom()),
            8 | 9 => AnswerParty { party: self.of(&["Invite"]), yes },
            10 => LeaveParty,
            11 => Kick(self.known()),
            12 => Lead(self.known()),
            13 => Split((0..self.n(4)).map(|_| (self.known(), self.pick(&[0, 1, 50, u16::MAX]))).collect()),
            14 => {
                let at = Pose { frame: self.pick(&[FrameId::System, FrameId::Body(9999), FrameId::Body(2), FrameId::Interior(EntityId(0))]), pos: DVec3::splat(self.float()), rot: DQuat::from_xyzw(0.0, 0.0, 0.0, self.float()) };
                let label = self.text();
                Mark(yes.then_some(Marked { at, label }))
            }
            15 => Link(self.whom()),
            16 => AnswerLink(yes),
            17 => Unlink(if yes { None } else { Some(id) }),
            18 => Found { name: if yes { format!("Haulers {}", self.n(5)) } else { self.text() }, tag: self.pick(&["ABC", "XYZ", "QQQ", "", "TOOLONGTAG", "éé"]).into() },
            19 => Recruit(self.whom()),
            20 => AnswerCompany { company: self.of(&["Invite"]), yes },
            21 => self.pick(&[LeaveCompany, Disband]),
            22 => Dismiss(self.known()),
            23 => SetRank { who: self.known(), rank },
            24 => EditRank { rank: yes.then_some(rank % 4), to: RankCard { name: self.text(), may: Right::ALL[..self.n(10)].to_vec(), daily: self.money() } },
            25 => PayIn(self.money()),
            26 => SetPaint(yes.then(|| self.text())),
            27 => SetStation(yes.then(|| self.of(&["BaseCard", "Invite"]))),
            _ => PayOut { to: self.known(), amount: self.money() },
        }
    }
    fn combat(&mut self) -> Vec<u8> {
        if self.chance(0.02) {
            return (0..self.n(40)).map(|_| self.rng.bits() as u8).collect();
        }
        let n = self.pick(&[0, 1, 2, 3, 7, usize::MAX]);
        let (part, some) = (self.pick(&PartKind::ALL), self.chance(0.6));
        let ask = match self.n(24) {
            0 => Ask::FixHere,
            1 => Ask::Target(some.then(|| self.body())),
            2 => {
                let k = self.n(self.players);
                Ask::Target(Some(self.ship(k)))
            }
            3 => Ask::Missile,
            4 => Ask::Decoy(self.pick(&[tl_systems::missiles::Decoy::Flare, tl_systems::missiles::Decoy::Chaff, tl_systems::missiles::Decoy::Blinder])),
            5 => Ask::Repair,
            6 => Ask::Tow,
            k => Ask::Order(match k {
                7 => Order::Sit(n),
                8 => Order::Stand,
                9 => Order::Turret(some.then_some(n)),
                10 => Order::Preset(self.pick(&[Preset::Fight, Preset::Run, Preset::Work, Preset::Hide])),
                11 | 12 => Order::MoveBlock { from: some.then(|| self.pick(&Consumer::ALL)), to: self.chance(0.7).then(|| self.pick(&Consumer::ALL)) },
                13 => Order::ShiftShield { from: n, to: self.pick(&[0, 1, 2, 3, usize::MAX]), amount: self.float() },
                14 => Order::FocusShield(some.then_some(n)),
                15 => Order::Door { door: n, open: some },
                16 => Order::Vent { room: n, open: some },
                17 => Order::Trim(DVec3::splat(self.float())),
                18 => Order::Stop,
                19 => Order::Start(self.pick(&[Job::SwapFuse(part), Job::PatchPart(part)])),
                _ => Order::Start(self.pick(&[Job::Extinguish, Job::SealBreach, Job::RaiseShields, Job::LoadTube(n), Job::StopReactor, Job::BraceHull])),
            }),
        };
        tl_combat::encode(&ask)
    }
    fn test(&mut self) -> TestAsk {
        static SPOTS: OnceLock<Vec<String>> = OnceLock::new();
        let spots = SPOTS.get_or_init(|| tl_sim::spots::spots(&World::current()).into_iter().map(|s| s.id).collect());
        match self.n(14) {
            0..=4 => TestAsk::Go { to: self.pick(spots), ship: self.chance(0.6) },
            5 => {
                let models: Vec<String> = specs().keys().cloned().collect();
                TestAsk::Ship { model: self.pick(&models) }
            }
            6 => TestAsk::Mend,
            7 => TestAsk::Upright,
            8 => TestAsk::Money { amount: self.money() },
            9 | 10 => TestAsk::Crates { good: self.good(), count: self.pick(&[0, 1, 3, 255]) },
            11 => TestAsk::EmptyHold,
            12 => TestAsk::Hour(self.pick(&[Hour::Morning, Hour::Noon, Hour::Evening, Hour::Night])),
            _ => TestAsk::Safe { on: self.chance(0.3) },
        }
    }
    fn base(&mut self, i: usize) -> Action {
        let ship = self.ship(i);
        let ports = [body::CORRIN, body::VANTRY, body::ORU, 0, 9, 21, 9999];
        match self.n(16) {
            0 | 1 => Action::Interact { target: ship, point: self.pick(&["seat_pilot", "seat_copilot", "door_side", "door_cargo", "door_cockpit", "seat_", ""]).into() },
            2 => Action::LeaveSeat,
            3 | 4 => {
                let near = self.game.crates().crates().map(|(id, _)| id).collect::<Vec<_>>();
                Action::PickUp { item: if near.is_empty() { EntityId(5) } else { self.pick(&near) } }
            }
            5 | 6 => {
                let at = self.game.own_view(who(i)).and_then(|(_, own)| own).map_or(Pose { frame: FrameId::System, pos: DVec3::ZERO, rot: DQuat::IDENTITY }, |o| match o {
                    tl_sim::Own::Person { state, .. } => state.pose(),
                    tl_sim::Own::Rover { state, .. } => state.pose,
                    tl_sim::Own::Ship { .. } => Pose { frame: FrameId::Interior(ship), pos: DVec3::ZERO, rot: DQuat::IDENTITY },
                });
                let to = DVec3::new(self.rng.unit() * 3.0 - 1.5, 0.0, self.rng.unit() * 3.0 - 1.5);
                Action::Place { pose: Pose { pos: at.pos + at.rot * to, ..at }, strap: self.chance(0.4) }
            }
            7 => Action::ListJobs,
            8 => Action::AcceptJob { offer: self.of(&["JobCard"]) },
            9 if self.chance(0.4) => Action::AbandonJob { job: self.of(&["JobCard"]) },
            10 => Action::HailTower { station: self.pick(&ports) },
            11 => Action::PlotBurn { to: self.pick(&ports.map(Some)) },
            12 | 13 => Action::PlotWick { to: if self.chance(0.2) { None } else { self.pick(&ports.map(Some)) } },
            14 => Action::Say { channel: self.pick(&[Channel::Nearby, Channel::Party, Channel::Radio(1)]), text: self.pick(&["hello", "", "/tow", "/x"]).into() },
            _ => {
                let k = self.n(tl_sim::scene().len());
                let names: Vec<String> = tl_sim::scene()[k].place.points.iter().map(|p| p.name.clone()).collect();
                Action::Interact { target: self.game.building_named(tl_sim::scene()[k].name).unwrap_or(EntityId(1)), point: if names.is_empty() { "".into() } else { self.pick(&names) } }
            }
        }
    }
    fn ship(&self, i: usize) -> EntityId {
        self.game.jobs().player(who(i)).and_then(|p| self.game.ship(p.first_ship)).map_or(EntityId(0), |s| s.0)
    }
    /// Everything that can be done with one crate, by every feature.
    fn crate_ask(&mut self, i: usize) -> Action {
        let item = self.item(i);
        let more = self.items(i);
        let items = if self.chance(0.8) { vec![item] } else { more };
        let aboard = self.chance(0.5);
        let price = self.pick(&[1, 100, 5_000]);
        match self.n(22) {
            0 => Action::Deal(DealAsk::List { item, price }),
            1 => Action::Deal(DealAsk::Unlist { id: self.of(&["ListingCard"]) }),
            2 => Action::Deal(DealAsk::BuyListed { id: self.of(&["ListingCard"]) }),
            3 => Action::Deal(DealAsk::Fetch { item }),
            4 => Action::Deal(DealAsk::Sell { items, at_least: 0 }),
            5 => Action::Deal(DealAsk::Shift { items, aboard }),
            6 => {
                let k = (i + 1) % self.players;
                Action::Deal(DealAsk::Swap { with: self.bodies[k] })
            }
            7 | 8 => Action::Deal(DealAsk::Offer { credits: price, items }),
            9 | 10 => Action::Deal(DealAsk::Agree { rev: self.pick(&[1, 2, 3, 4, 5, 6]) }),
            11 => Action::Deal(DealAsk::Melt { method: self.pick(&["steady_melt", "rush"]).into(), items }),
            12 => Action::Deal(DealAsk::Pour { id: self.of(&["BatchCard"]), aboard }),
            13 => Action::Make(MakeAsk::Bring { items }),
            14 => Action::Make(MakeAsk::Pack { crate_of: self.pick(&["scrap", "copper_wire"]).into(), aboard }),
            15 => Action::Make(MakeAsk::Refine { process: self.pick(&["copper_wire", "circuits"]).into(), batches: 1 }),
            16 => Action::Make(MakeAsk::Stop { order: self.of(&["OrderView"]) }),
            17 => Action::Make(MakeAsk::TakeApart { item }),
            18 | 19 => {
                let there = self.game.crates().crates().find(|(_, c)| c.item == item).map(|(id, c)| (id, c.pose));
                match there {
                Some((id, at)) => {
                    let near = Pose { pos: at.pos + at.rot * DVec3::X * 1.2, ..at };
                    self.game.move_person(who(i), near);
                    Action::PickUp { item: id }
                }
                None => Action::PickUp { item: EntityId(9) },
                }
            }
            20 => self.base(i),
            _ => {
                let good = self.good();
                Action::Deal(DealAsk::Fill { id: self.of(&["OrderCard"]), item: if good.is_empty() { ItemId(1) } else { item } })
            }
        }
    }
    fn action(&mut self, i: usize) -> Action {
        let mut kinds = vec![0, 0];
        for p in &self.on {
            kinds.extend(match p {
                Preview::Trade => vec![1, 1],
                Preview::Craft | Preview::Bases => vec![2, 2],
                Preview::Social => vec![3, 3],
                Preview::Combat => vec![4, 4],
                Preview::Fight => vec![7, 7],
                Preview::Stories => vec![8],
                _ => vec![0],
            });
        }
        if self.testing {
            kinds.push(5);
        }
        if self.theme == 6 && self.chance(0.85) {
            return self.crate_ask(i);
        }
        let k = if kinds.contains(&self.theme) && self.chance(0.8) { self.theme } else { self.pick(&kinds) };
        match k {
            1 => Action::Deal(self.deal(i)),
            2 => Action::Make(self.make(i)),
            3 => Action::Social(self.social()),
            4 => Action::Combat(self.combat()),
            5 => Action::Test(self.test()),
            7 => Action::Fight(self.fight(i)),
            8 => Action::Story(self.story()),
            _ => self.base(i),
        }
    }
    fn fight(&mut self, i: usize) -> FightAction {
        let who = if self.chance(0.4) { self.bodies[i] } else { self.body() };
        let point = self.pick(&["term_guns", "term_wardrobe", "term_gunsmith", "term_outfitter", "term_clinic", "bed_2", "bed_clinic", "ore_1", "weigh_1", "cook_1", "mend_1", "vent_1", ""]).to_string();
        let place = self.pick(&["corrin_hall", "vantry", "hale_prison"]);
        let target = self.game.building_named(place).unwrap_or(EntityId(1));
        let (gun, n) = (self.n(4) as u8, self.n(60));
        let id = self.pick(gear());
        match self.n(34) {
            0..=2 => FightAction::Draw { gun: self.pick(&[None, Some(0), Some(0), Some(1), Some(255)]) },
            3 => FightAction::Reload { round: self.pick(&[RoundKind::Standard, RoundKind::HardTip, RoundKind::Hot]) },
            4 => FightAction::NextMode,
            5 => FightAction::Clear,
            6 | 7 => FightAction::Strike { alive: self.chance(0.5) },
            8 => FightAction::Throw { kind: id, dir: DVec3::new(self.float(), 0.3, 1.0) },
            9 => FightAction::Press { on: self.chance(0.7) },
            10 => FightAction::Flare,
            11 => FightAction::LetGo,
            12 => FightAction::Treat { who },
            13 => FightAction::PatchSuit { who },
            14 => FightAction::Search { who },
            15 => FightAction::Rest { target, point },
            16 => FightAction::Browse { target, point },
            17..=20 => FightAction::Buy { target, point, id, count: self.pick(&[0, 1, 1, 1, 3, u32::MAX]) },
            21 => FightAction::Take { stored: n as u16 },
            22 => FightAction::TakeMade { item: self.item(i) },
            23 => FightAction::Store { gun },
            24 => FightAction::FitPart { gun, part: id },
            25 => FightAction::TakeOff { slot: self.pick(&["chest", "helmet", "arms", "legs", ""]).into() },
            26 => FightAction::RemovePart { gun, part: id },
            27 => FightAction::Arrest { who },
            28 => FightAction::GiveUp,
            29 => FightAction::PayFines,
            30 => self.pick(&[FightAction::JoinMarshals, FightAction::Shift { on: true }, FightAction::Shift { on: false }]),
            31 => FightAction::Stop { who },
            32 => FightAction::Labour { target, point },
            _ => FightAction::Favour { to: who, seconds: self.pick(&[0, 60, u32::MAX]) },
        }
    }
    fn story(&mut self) -> StoryAsk {
        let word = |f: &mut Self, all: &[String]| f.pick(all);
        match self.n(8) {
            0 | 1 => StoryAsk::Talk { who: word(self, &names("characters")) },
            2 | 3 => StoryAsk::Choose { option: self.pick(&["pay", "refuse", "yes", "no", "tell", "keep", ""]).into() },
            4 | 5 => StoryAsk::Follow { story: word(self, &names("stories")) },
            _ => StoryAsk::Look,
        }
    }
    fn control(&mut self, i: usize) -> Control {
        let flying = matches!(self.game.own_view(who(i)), Some((_, Some(tl_sim::Own::Ship { .. }))));
        let v = |f: &mut Self| DVec3::new(f.pick(&[-1.0, 0.0, 0.0, 1.0]), f.pick(&[-1.0, 0.0, 0.0, 1.0]), f.pick(&[-1.0, 0.0, 0.0, 1.0]));
        tl_net::clean_control(if flying {
            Control::Pilot(PilotInput {
                translate: v(self),
                rotate: v(self) * 0.3,
                throttle: self.rng.unit(),
                mode: self.pick(&[FlightMode::Work, FlightMode::Travel, FlightMode::Air]),
                gear_down: self.chance(0.7),
                lift_engines: self.chance(0.7),
                boost: self.chance(0.3),
                aim: v(self),
                trigger: self.pick(&[0, 1, 2, 3, 255]),
                seen: self.pick(&[0, 5, 255]),
                ..Default::default()
            })
        } else {
            Control::Foot(FootInput {
                move_dir: v(self),
                yaw: self.rng.unit() * 6.0,
                pitch: self.rng.unit() * 2.0 - 1.0,
                run: self.chance(0.5),
                crouch: self.chance(0.2),
                jump: self.chance(0.3),
                tool: self.pick(&[None, Some(ToolHead::Beam), Some(ToolHead::Patch), Some(ToolHead::Scan), Some(ToolHead::Cutter), Some(ToolHead::Drill), Some(ToolHead::Med)]),
                trigger: self.chance(0.6),
                ..Default::default()
            })
        })
    }

    fn time(&mut self, what: String, from: Instant) {
        let ms = from.elapsed().as_secs_f64() * 1e3;
        let worst = self.slow.entry(what).or_default();
        *worst = worst.max(ms);
    }
    fn ask(&mut self, i: usize, a: Action) -> Result<(), Refusal> {
        self.seq += 1;
        let tx = TxId(derive_id("fuzz", &[who(i).0, self.seq.into()]));
        let k = kind(&a);
        if !tl_net::check_action(&a) {
            return Err(Refusal::Invalid);
        }
        let shown = if let Action::Combat(b) = &a { format!("{:?}", tl_combat::decode::<Ask>(b)) } else { format!("{a:?}") };
        self.log.push(format!("{}: {i} asks {shown}", self.now));
        let was = wealth(&self.game);
        let from = Instant::now();
        let r = self.game.request(who(i), tx, a.clone());
        self.time(format!("ask {k}"), from);
        self.log.push(format!("   {r:?}"));
        let is = wealth(&self.game);
        let got = Wealth(is.0 - was.0, is.1 - was.1, is.2 - was.2);
        if r.is_err() && got != Wealth::default() {
            self.faults.push(format!("{shown} was refused {r:?} but changed the books by {got:?}"));
        }
        let most = self.gains.entry(k.clone()).or_default();
        *most = Wealth(most.0.max(got.0), most.1.max(got.1), most.2.max(got.2));
        let t = self.oks.entry(k.clone()).or_default();
        if r.is_ok() { t.0 += 1 } else { t.1 += 1 }
        if let Err(e) = &r {
            *self.whys.entry(format!("{k} {e:?}")).or_default() += 1;
        }
        // A line that drops makes the client ask again, under the same name.
        if self.chance(0.15) {
            let again = self.game.request(who(i), tx, a);
            let now = wealth(&self.game);
            if now != is {
                self.faults.push(format!("asked twice under one name, {shown} changed the books again: {is:?} to {now:?}; answers {r:?}, {again:?}"));
            }
        }
        r
    }
    fn step(&mut self) {
        self.now += 1;
        let held = &self.held;
        let from = Instant::now();
        self.game.step(|w, _| held.get(&w).cloned().unwrap_or(Control::None));
        self.time("tick".into(), from);
        for (_, m) in self.game.take_out() {
            if matches!(&m, ToClient::Spawn { .. } | ToClient::Combat(_)) {
                continue;
            }
            let s = format!("{m:?}");
            for key in ["ListingCard", "OrderCard", "ContractCard", "BatchCard", "OrderView", "GuestCard", "Invite", "PartyCard", "CompanyTag", "JobCard", "BaseCard"] {
                for (at, _) in s.match_indices(key).take(40) {
                    let after = &s[at + key.len()..(at + key.len() + 60).min(s.len())];
                    if let Some(n) = after.split_once("id: ").or(after.split_once("base: ")).and_then(|(_, n)| n.split(|c: char| !c.is_ascii_digit()).next()?.parse().ok()) {
                        remember(self.named.entry(key.into()).or_default(), n);
                        self.ids.push(n);
                    }
                }
            }
            for (at, _) in s.match_indices("Who(").take(40) {
                if let Some(n) = s[at + 4..].split(')').next().and_then(|n| n.parse().ok()) {
                    remember(self.named.entry("Who".into()).or_default(), n);
                }
            }
        }
        if self.ids.len() > 4000 {
            self.ids.drain(..2000);
        }
        self.game.take_jump();
        if self.now.is_multiple_of(3) {
            for i in 0..self.players {
                let _ = self.game.snapshot(who(i));
            }
        }
    }
    fn wait(&mut self, ticks: u32) {
        (0..ticks).for_each(|_| self.step());
    }
    fn audit(&mut self, when: &str) {
        if let Err(e) = Ledger::open(self.disk.clone()).unwrap().audit() {
            self.faults.push(format!("{when}: {e}"));
        }
    }
    fn kill(&mut self, on: &[Preview]) {
        self.log.push(format!("{}: server killed, back with {on:?}", self.now));
        self.clock += if self.clock_stands { 5 } else { self.pick(&[5, 600, 90_000, 2_000_000]) };
        self.game = open(&self.disk, on, self.clock, self.testing);
        self.online.fill(false);
        self.held.clear();
        self.audit("after a kill");
    }
    /// Every crate has one body, but for those put away in a store.
    fn books(&mut self) {
        let jobs = self.game.jobs();
        let bodies: Vec<ItemId> = self.game.crates().crates().map(|(_, c)| c.item).collect();
        let mut wrong = vec![];
        for (item, h) in jobs.ledger().items() {
            if jobs.item(item).is_some_and(|i| matches!(i.kind, tl_jobs::ItemKind::Crate { .. })) {
                let n = bodies.iter().filter(|b| **b == item).count();
                let stored = matches!(h.place, Place::Store(_));
                if n != usize::from(!stored) {
                    wrong.push(format!("crate {item:?} at {h:?} has {n} bodies"));
                }
            }
        }
        self.faults.extend(wrong);
    }
    /// Everybody stops, and has to get a metre away somewhere, asking to be brought back if need be.
    fn free(&mut self) {
        self.held.clear();
        for i in 0..self.players {
            if !self.online[i] {
                self.join(i);
            }
        }
        self.wait(30);
        for i in 0..self.players {
            let mut said = vec![];
            let mut free = false;
            for go in 0..4 {
                if go > 0 {
                    said.push(format!("up {:?}", self.ask(i, Action::LeaveSeat)));
                    said.push(format!("let go {:?}", self.ask(i, Action::Fight(FightAction::LetGo))));
                    let (me, tick) = (who(i), self.game.tick());
                    let state = |f: &Self| f.game.fighting().map(|x| (x.may_act(me, tick), x.is_wanted(me), x.gun_out(me), x.body_of(me).map(|b| b.life), x.kit_of(me).map(|k| k.worn.can_walk())));
                    said.push(format!("(able, wanted, gun, life, can walk in that) {:?}", state(self)));
                    // Hands up are taken down by asking the same again.
                    if state(self).is_some_and(|s| !s.0) {
                        let seq = (self.seq, self.seq += 1).0;
                        let r = self.game.request(me, TxId(derive_id("hands", &[me.0, seq.into()])), Action::Fight(FightAction::GiveUp));
                        said.push(format!("give up {r:?}"));
                    }
                    said.push(format!("back {:?}", self.ask(i, Action::BringBack)));
                    self.wait(30 * 75);
                }
                let at = |f: &Self| match f.game.own_view(who(i)) {
                    Some((_, Some(tl_sim::Own::Person { state, .. }))) => Some((state.frame, state.pos, state.stance, state.speed_scale)),
                    _ => None,
                };
                let Some(from) = at(self) else { continue };
                for k in 0..8 {
                    let way = FootInput { move_dir: DQuat::from_rotation_y(f64::from(k) * std::f64::consts::FRAC_PI_4) * DVec3::NEG_Z, jump: k % 2 == 1, ..Default::default() };
                    self.held.insert(who(i), Control::Foot(way));
                    self.wait(45);
                    // Whoever is badly hurt or overloaded gets away slowly.
                    free |= at(self).is_some_and(|now| now.0 != from.0 || now.1.distance(from.1) > now.3.clamp(0.05, 1.0));
                }
                self.held.clear();
                said.push(format!("{from:?}"));
                if free {
                    break;
                }
            }
            if !free {
                self.faults.push(format!("player {i} cannot get away: {}\n      {}", said.join("\n      "), self.log[self.log.len().saturating_sub(12)..].join("\n      ")));
            }
        }
    }
    /// Puts someone in front of something to use, or in their ship.
    fn wander(&mut self, i: usize) {
        let bases = self.on.contains(&Preview::Bases) && self.theme == 2;
        let aboard = [0.4, 0.05, 0.05, 0.2, 0.95, 0.3][self.theme % 6];
        let at = if self.chance(aboard) {
            let mut spots = vec![DVec3::new(0.0, 1.15, -16.4), DVec3::new(-1.2, -2.05, -9.0)];
            spots.extend(tl_sim::cabin::cabin("tern").unwrap().rooms.iter().map(|r| ((r.min + r.max) / 2.0).with_y(r.min.y + 0.05)));
            let whose = if self.chance(0.7) { 0 } else { i };
            Pose { frame: FrameId::Interior(self.ship(whose)), pos: self.pick(&spots), rot: DQuat::IDENTITY }
        } else if bases && self.chance(0.6) {
            let plot = self.pick(plots());
            if let Some(ship) = self.game.jobs().player(who(i)).map(|p| p.first_ship) {
                if let Some(s) = self.game.ship_mut(ship) {
                    let aside = DVec3::new(75.0, 3.0, 40.0 * i as f64);
                    (s.pose, s.vel, s.visible.mode, s.visible.gear, s.burn) = (Pose { pos: plot.pos + plot.rot * aside, ..plot }, Default::default(), FlightMode::Air, 1.0, None);
                }
            }
            plot
        } else {
            let desks = ["term", "work", "seam", "npc", "pad_", "arrive"];
            let k = if self.chance(0.4) { 0 } else if self.chance(0.8) { tl_sim::scene().iter().position(|b| b.name == "vantry").unwrap() } else { self.n(tl_sim::scene().len()) };
            let b = &tl_sim::scene()[k];
            let mut spots: Vec<DVec3> = b.place.points.iter().filter(|p| desks.iter().any(|d| p.name.starts_with(d))).map(|p| p.at).collect();
            spots.extend(b.place.spawns.iter().filter(|p| desks.iter().any(|d| p.name.starts_with(d))).map(|p| p.at));
            spots.extend([DVec3::new(18.0, 0.0, 3.0); 6]);
            b.out(self.pick(&spots), DQuat::IDENTITY)
        };
        // By the bench, the shop and the freight lift of the first hangar.
        let at = if self.theme == 6 { tl_sim::scene()[0].out(DVec3::new(18.0, 0.0, 3.0), DQuat::IDENTITY) } else { at };
        let all = self.theme == 6 || self.chance(0.5);
        for k in (0..self.players).filter(|k| all || *k == i) {
            self.log.push(format!("{}: {k} is put at {at:?}", self.now));
            let beside = Pose { pos: at.pos + at.rot * DVec3::X * 0.7 * if matches!(at.frame, FrameId::Interior(_)) { 0.0 } else { k as f64 }, ..at };
            self.game.move_person(who(k), beside);
        }
    }

    /// The newest number of this kind that anybody was told of.
    fn latest(&self, kind: &str) -> u64 {
        self.named.get(kind).and_then(|l| l.last()).copied().unwrap_or(0)
    }
    /// One step of a story: whoever does it stands where it can be done, and now and then the line
    /// drops, the server dies, somebody else meddles, or everything is saved first.
    fn act(&mut self, i: usize, at: Pose, a: Action) -> Result<(), Refusal> {
        match self.n(30) {
            0 | 1 => {
                self.clock_stands = true;
                let on = self.on.clone();
                self.kill(&on);
                self.clock_stands = false;
            }
            2 => self.game.save(),
            3 => {
                self.game.quit(who(i));
                self.online[i] = false;
                self.wait(5);
            }
            4..=6 => {
                let k = self.n(self.players);
                let a = self.action(k);
                let _ = self.ask(k, a);
            }
            _ => {}
        }
        for k in 0..self.players {
            if !self.online[k] {
                self.join(k);
            }
        }
        // Ships have new numbers after a restart.
        let at = if matches!(at.frame, FrameId::Interior(_)) { Pose { frame: FrameId::Interior(self.ship(i)), ..at } } else { at };
        self.game.move_person(who(i), at);
        self.wait(3);
        let r = self.ask(i, a);
        // Nobody may save more than a dozen things a minute.
        self.wait(150);
        r
    }
    fn me(k: usize) -> Who {
        Who((derive_id("who", &[who(k).0]) as u64) >> 1)
    }
    /// Friends, a party, its pay and marks, a second party that follows, and a company with ranks.
    fn social_story(&mut self) {
        use SocialAsk::*;
        let at = tl_sim::scene()[0].out(DVec3::new(18.0, 0.0, 3.0), DQuat::IDENTITY);
        let a = self.n(self.players);
        let (b, c, d) = ((a + 1) % self.players, (a + 2) % self.players, (a + 3) % self.players);
        let near = |f: &Self, k: usize| Whom::Near(f.bodies[k]);
        for k in 0..self.players {
            let _ = self.act(k, at, Action::Social(LeaveParty));
        }
        let _ = self.act(a, at, Action::Social(Befriend(near(self, b))));
        let _ = self.act(b, at, Action::Social(Befriend(near(self, a))));
        let _ = self.act(a, at, Action::Social(Invite(near(self, b))));
        let id = self.latest("Invite");
        let _ = self.act(b, at, Action::Social(AnswerParty { party: id, yes: true }));
        let _ = self.act(c, at, Action::Social(Invite(near(self, d))));
        let id = self.latest("Invite");
        let _ = self.act(d, at, Action::Social(AnswerParty { party: id, yes: true }));
        let _ = self.act(a, at, Action::Social(Split(vec![(Self::me(a), 1), (Self::me(b), 3)])));
        let _ = self.act(b, at, Action::Social(Mark(Some(Marked { at, label: "here".into() }))));
        let _ = self.act(a, at, Action::Social(Lend(true)));
        let _ = self.act(a, at, Action::Social(Link(near(self, c))));
        let _ = self.act(c, at, Action::Social(AnswerLink(true)));
        let _ = self.act(a, at, Action::Social(Unlink(None)));
        let _ = self.act(a, at, Action::Social(Lead(Self::me(b))));
        let _ = self.act(b, at, Action::Social(Kick(Self::me(a))));

        let name = format!("Haulers {}", self.seq);
        let tag = format!("T{}", self.seq % 97);
        let _ = self.act(a, at, Action::Social(Found { name, tag }));
        for k in [b, c] {
            let _ = self.act(a, at, Action::Social(Recruit(near(self, k))));
            let id = self.latest("Invite");
            let _ = self.act(k, at, Action::Social(AnswerCompany { company: id, yes: true }));
        }
        let _ = self.act(a, at, Action::Social(EditRank { rank: None, to: RankCard { name: "Mate".into(), may: Right::ALL.to_vec(), daily: 500 } }));
        let _ = self.act(a, at, Action::Social(SetRank { who: Self::me(b), rank: 1 }));
        let _ = self.act(a, at, Action::Social(PayIn(3_000)));
        for _ in 0..3 {
            let _ = self.act(b, at, Action::Social(PayOut { to: Self::me(b), amount: 400 }));
        }
        let _ = self.act(b, at, Action::Social(Dismiss(Self::me(c))));
        let _ = self.act(b, at, Action::Social(LeaveCompany));
        if self.chance(0.5) {
            let _ = self.act(a, at, Action::Social(LeaveCompany));
        }
        let _ = self.act(a, at, Action::Social(Disband));
    }
    /// Things a player owns at a place, as the books say.
    fn owned(&self, i: usize, there: impl Fn(&Place) -> bool) -> Vec<ItemId> {
        self.game.jobs().ledger().items().filter(|(_, h)| h.owner == who(i) && there(&h.place)).map(|(i, _)| i).collect()
    }
    /// Orders, stalls, contracts and the furnace, with somebody to take them up.
    fn deal_story(&mut self) {
        use DealAsk::*;
        let at = tl_sim::scene()[0].out(DVec3::new(18.0, 0.0, 3.0), DQuat::IDENTITY);
        let a = self.n(self.players);
        let b = (a + 1) % self.players;
        let ashore = |p: &Place| matches!(p, Place::Site(s) if s.starts_with("corrin"));
        for (k, good) in [(a, "tea_and_coffee"), (b, "tea_and_coffee"), (b, "scrap")] {
            let _ = self.act(k, at, Action::Deal(Buy { good: good.into(), crates: 1, at_most: i64::MAX, aboard: false }));
        }
        for good in ["tea_and_coffee_tonne", "scrap"] {
            let _ = self.act(a, at, Action::Deal(Order { good: good.into(), price: 400, crates: 1, hours: 24 }));
        }
        let _ = self.act(b, at, Action::Deal(Stalls));
        let orders = self.named.get("OrderCard").cloned().unwrap_or_default();
        for item in self.owned(b, ashore).into_iter().take(3) {
            for id in orders.iter().rev().take(2) {
                let _ = self.act(b, at, Action::Deal(Fill { id: *id, item }));
            }
        }
        for item in self.owned(a, |p| matches!(p, Place::Store(_))).into_iter().take(3) {
            let _ = self.act(a, at, Action::Deal(Fetch { item }));
        }
        if let Some(item) = self.owned(b, ashore).first().copied() {
            let _ = self.act(b, at, Action::Deal(List { item, price: 40 }));
            let _ = self.act(a, at, Action::Deal(Stalls));
            let id = self.latest("ListingCard");
            let _ = self.act(a, at, Action::Deal(BuyListed { id }));
        }
        for item in self.owned(a, ashore).into_iter().take(3) {
            let form = ContractForm { kind: "contract_haul".into(), about: "tea".into(), count: 1, from: String::new(), to: "vantry.pad".into(), crates: vec![item], flat: 200, share_bp: 0, least_share: 0, costs: 0, bond: self.pick(&[0, 50]), hours: 2 };
            let _ = self.act(a, at, Action::Deal(Post(form)));
            let _ = self.act(b, at, Action::Deal(Contracts));
            let id = self.latest("ContractCard");
            let _ = self.act(b, at, Action::Deal(Sign { id }));
            let _ = self.act(b, at, Action::Deal(Shift { items: vec![item], aboard: true }));
        }
        self.rover_story(a, at);
        let vantry = tl_sim::scene().iter().position(|b| b.name == "vantry").unwrap();
        let works = tl_sim::scene()[vantry].place.points.iter().find(|p| p.name.starts_with("term_port") || p.name.starts_with("term_shop")).map_or(DVec3::ZERO, |p| p.at);
        let at = tl_sim::scene()[vantry].out(works, DQuat::IDENTITY);
        let _ = self.act(a, at, Action::Deal(Buy { good: "lampstone".into(), crates: 2, at_most: i64::MAX, aboard: false }));
        let _ = self.act(a, at, Action::Deal(Works));
        let stone = self.owned(a, |p| matches!(p, Place::Site(s) if s.starts_with("vantry")));
        let method = self.pick(&["slow_leach", "steady_melt", "rush"]);
        let _ = self.act(a, at, Action::Deal(Melt { method: method.into(), items: stone }));
        self.later(3 * 86_400);
        let _ = self.act(a, at, Action::Deal(Works));
        for aboard in [true, false] {
            let id = self.latest("BatchCard");
            let _ = self.act(a, at, Action::Deal(Pour { id, aboard }));
        }
    }
    /// A rover bought, brought, loaded, put away too early, emptied and sold.
    fn rover_story(&mut self, a: usize, at: Pose) {
        let rovers = |f: &Self| f.game.jobs().rovers().into_iter().filter(|r| r.1.owner == who(a)).map(|r| r.0).collect::<Vec<_>>();
        let _ = self.act(a, at, Action::Deal(DealAsk::BuyRover { model: "cob".into(), at_most: i64::MAX }));
        for rover in rovers(self) {
            let _ = self.act(a, at, Action::Deal(DealAsk::BringRover { rover }));
        }
        self.wait(40);
        let loose = self.game.crates().crates().find(|(_, c)| c.held.is_none() && c.on.is_none() && self.game.jobs().ledger().holder(c.item).is_some_and(|h| h.owner == who(a)));
        let bed = self.game.rover(who(a)).map(|r| tl_sim::rover::rover_spec("cob").unwrap().bed(&r.1.pose));
        if let (Some((item, near)), Some(bed)) = (loose.map(|(id, c)| (id, c.pose)), bed) {
            let by = |p: &Pose, far: f64| Pose { pos: p.pos + p.rot * DVec3::new(0.0, 0.05, far), ..*p };
            let _ = self.act(a, by(&near, 1.2), Action::PickUp { item });
            let _ = self.act(a, by(&bed, 1.3), Action::Place { pose: bed, strap: true });
            self.wait(5);
        }
        for rover in rovers(self) {
            let _ = self.act(a, at, Action::Deal(DealAsk::StoreRover { rover, at_most: i64::MAX }));
            if self.chance(0.5) {
                let _ = self.act(a, at, Action::Deal(DealAsk::SellRover { rover, at_least: 0 }));
            }
        }
    }
    fn later(&mut self, secs: u64) {
        self.clock += secs;
        self.game.set_now(self.clock);
        self.wait(100);
    }
    /// A plan learned and used, a base claimed, built, let to a guest, filled, robbed of its floor and given up.
    fn make_story(&mut self) {
        use MakeAsk::*;
        let at = tl_sim::scene()[0].out(DVec3::new(18.0, 0.0, 3.0), DQuat::IDENTITY);
        let a = self.n(self.players);
        let b = (a + 1) % self.players;
        let _ = self.ask(a, Action::Test(TestAsk::Go { to: format!("pad/{}/0", body::CORRIN), ship: true }));
        self.wait(200);
        for good in ["fine_steel", "hull_plate", "ceramic", "salvaged_circuits", "suit_cloth", "copper_wire", "resin"] {
            let _ = self.act(a, at, Action::Test(TestAsk::Crates { good: good.into(), count: 1 }));
        }
        let near = self.owned(a, |p| matches!(p, tl_ledger::Place::Ship(_)));
        let _ = self.act(a, at, Action::Make(Bring { items: near }));
        for design in designs().iter().filter(|d| d.contains('.')).step_by(5) {
            if self.chance(0.4) {
                let _ = self.act(a, at, Action::Make(BuyPlan { design: design.clone() }));
                let _ = self.act(a, at, Action::Make(Make { design: design.clone() }));
            }
        }
        let _ = self.act(a, at, Action::Make(Refine { process: "copper_wire".into(), batches: 1 }));
        self.later(40 * 86_400);
        let _ = self.act(a, at, Action::Make(Bench));
        for _ in 0..3 {
            let order = self.latest("OrderView");
            let _ = self.act(a, at, Action::Make(Collect { order }));
        }
        for item in self.owned(a, |p| matches!(p, tl_ledger::Place::Store(_))).into_iter().take(2) {
            let _ = self.act(a, at, Action::Make(TakeApart { item }));
        }
        if !self.on.contains(&Preview::Bases) {
            return;
        }
        let plot = self.pick(plots());
        if let Some(s) = self.game.jobs().player(who(a)).map(|p| p.first_ship).and_then(|p| self.game.ship_mut(p)) {
            (s.pose, s.vel, s.visible.mode, s.visible.gear, s.burn) = (Pose { pos: plot.pos + plot.rot * DVec3::new(75.0, 3.0, 0.0), ..plot }, Default::default(), FlightMode::Air, 1.0, None);
        }
        self.wait(60);
        let _ = self.act(a, plot, Action::Make(Survey { heading: 0.0, company: false }));
        let _ = self.act(a, plot, Action::Make(Claim { name: "Home".into(), heading: 0.0, company: false }));
        let _ = self.act(a, plot, Action::Make(Base));
        for (good, count) in [("hull_plate_tonne", 4), ("suit_cloth", 2), ("copper_wire", 4), ("resin", 2)] {
            let _ = self.act(a, plot, Action::Test(TestAsk::Crates { good: good.into(), count }));
        }
        let aboard = self.owned(a, |p| matches!(p, tl_ledger::Place::Ship(_)));
        let _ = self.act(a, plot, Action::Make(Bring { items: aboard }));
        for (module, x, z) in [("tent", 8, 8), ("wind_tower", 5, 8), ("store", 10, 8), ("generator", 5, 11)] {
            let _ = self.act(a, plot, Action::Make(MakeAsk::Place { module: module.into(), x, z, turn: 0 }));
        }
        self.game.move_person(who(b), plot);
        let _ = self.act(a, plot, Action::Make(Admit { who: self.bodies[b], role: GuestRole::Builder }));
        let _ = self.act(a, plot, Action::Make(CancelBuild { id: 4 }));
        self.later(4 * 86_400);
        let _ = self.act(b, plot, Action::Make(Base));
        for k in [a, b] {
            let _ = self.act(k, plot, Action::Make(Upgrade { id: 1 }));
            let _ = self.act(k, plot, Action::Make(Extend { x: 1, z: 0 }));
            let _ = self.act(k, plot, Action::Make(Pack { crate_of: "copper_wire".into(), aboard: false }));
            for item in self.owned(a, |p| matches!(p, tl_ledger::Place::Hands(_))) {
                let _ = self.act(k, plot, Action::Make(Rack { item }));
                let _ = self.act(b, plot, Action::Make(Unrack { item }));
                let _ = self.act(a, plot, Action::Make(Unrack { item }));
            }
        }
        let guest = self.latest("GuestCard");
        let _ = self.act(a, plot, Action::Make(Dismiss { guest }));
        let _ = self.act(a, plot, Action::Make(TakeDown { id: 3 }));
        // Twice, because the first may be lost with the line.
        for _ in 0..2 {
            let _ = self.act(a, plot, Action::Make(Abandon));
        }
        let _ = self.act(a, at, Action::Make(Reclaim));
    }
    /// Two ships face to face: locks, missiles, damage, repairs under way and in port, and a tow.
    fn fight_story(&mut self) {
        let (a, b) = (0, 1);
        let model = self.pick(&["mastiff", "stoat", "evensong"]);
        let cabin = tl_sim::cabin::cabin(model).unwrap();
        let chair = cabin.seat("seat_pilot").unwrap().clone();
        let seat = |f: &Self, k: usize| Pose { frame: FrameId::Interior(f.ship(k)), pos: chair.pos, rot: DQuat::IDENTITY };
        for i in 0..self.players {
            self.game.move_person(who(i), tl_sim::scene()[0].out(DVec3::new(18.0, 0.0, 3.0), DQuat::IDENTITY));
        }
        for k in [a, b] {
            self.wait(400);
            let _ = self.ask(k, Action::Test(TestAsk::EmptyHold));
            let _ = self.ask(k, Action::Test(TestAsk::Ship { model: model.into() }));
            if let Some(s) = self.game.jobs().player(who(k)).map(|p| p.first_ship).and_then(|p| self.game.ship_mut(p)) {
                let rot = if k == 0 { DQuat::IDENTITY } else { DQuat::from_rotation_y(std::f64::consts::PI) };
                (s.pose, s.vel, s.burn) = (Pose { frame: FrameId::System, pos: DVec3::new(1.0e8, 2.0e7, 5.0e7 - 700.0 * k as f64), rot }, Default::default(), None);
                s.hull = 1.0;
            }
            let trigger = u8::from(self.chance(0.5));
            self.held.insert(who(k), Control::Pilot(PilotInput { mode: FlightMode::Work, trigger, aim: DVec3::NEG_Z, ..Default::default() }));
        }
        // Until each has seen the other.
        self.wait(90);
        for (k, on) in [(a, b), (b, a)] {
            let on = self.ship(on);
            let _ = self.ask(k, Action::Combat(tl_combat::encode(&Ask::Target(Some(on)))));
        }
        for _ in 0..6 {
            self.wait(300);
            for k in [a, b] {
                let _ = self.ask(k, Action::Combat(tl_combat::encode(&Ask::Missile)));
                let _ = self.ask(k, Action::Combat(tl_combat::encode(&Ask::Torpedo)));
            }
        }
        for k in [a, b] {
            let _ = self.ask(k, Action::LeaveSeat);
            let rooms: Vec<DVec3> = tl_sim::cabin::cabin(model).unwrap().rooms.iter().map(|r| ((r.min + r.max) / 2.0).with_y(r.min.y + 0.05)).collect();
            for pos in rooms {
                let at = Pose { pos, ..seat(self, k) };
                let _ = self.act(k, at, Action::Combat(tl_combat::encode(&Ask::FixHere)));
            }
        }
        self.held.clear();
        self.wait(400);
        for k in [a, b] {
            let ship = self.ship(k);
            let dead = self.chance(0.5);
            if let Some(s) = self.game.combat_mut().and_then(|c| c.systems_mut(ship)) {
                s.hull *= if dead { 0.0 } else { 0.5 };
            }
        }
        self.wait(320);
        for k in [a, b] {
            let _ = self.act(k, seat(self, k), Action::Combat(tl_combat::encode(&Ask::Tow)));
            let _ = self.act(k, seat(self, k), Action::Combat(tl_combat::encode(&Ask::Repair)));
            let _ = self.act(k, seat(self, k), Action::Say { channel: Channel::Nearby, text: "/tow".into() });
            let _ = self.act(k, seat(self, k), Action::Combat(tl_combat::encode(&Ask::Repair)));
        }
    }
    /// The stories of whatever is switched on, each a few times over.
    fn stories(&mut self, times: u32) {
        for _ in 0..times {
            for p in self.on.clone() {
                match p {
                    Preview::Trade => self.deal_story(),
                    Preview::Bases => self.make_story(),
                    Preview::Craft if !self.on.contains(&Preview::Bases) => self.make_story(),
                    Preview::Social => self.social_story(),
                    Preview::Combat => self.fight_story(),
                    _ => {}
                }
                self.audit(&format!("after a story of {p:?}"));
            }
        }
        self.game.save();
        self.audit("at the end");
    }

    /// Asks for the lists that name things to ask about.
    fn look(&mut self, i: usize) {
        for a in [Action::Deal(DealAsk::Stalls), Action::Deal(DealAsk::Contracts), Action::Deal(DealAsk::Works), Action::Make(MakeAsk::Bench), Action::Make(MakeAsk::Mine), Action::Make(MakeAsk::Base)] {
            let _ = self.ask(i, a);
        }
    }

    fn run(&mut self, turns: u32) {
        if self.testing {
            for i in 0..self.players {
                let _ = self.ask(i, Action::Test(TestAsk::Money { amount: 100_000 }));
            }
        }
        for turn in 0..turns {
            let i = self.n(self.players);
            if turn % 20 == 0 {
                let near: Vec<ItemId> = self.game.crates().crates().map(|(_, c)| c.item).collect();
                self.focus = (!near.is_empty()).then(|| self.pick(&near));
                if self.theme == 6 {
                    self.look(i);
                }
            }
            if turn % 80 == 0 {
                self.theme = [0, 1, 2, 3, 4, 5, 6, 6, 7, 8][self.n(if self.on.contains(&Preview::Fight) { 10 } else { 8 })];
                self.wander(i);
                for k in 0..self.players {
                    if !self.online[k] {
                        self.join(k);
                    }
                }
                // Off the ground, for whatever needs that.
                if self.theme == 4 || self.theme == 0 && self.chance(0.5) {
                    for k in 0..self.players {
                        if let Some(s) = self.game.jobs().player(who(k)).map(|p| p.first_ship).and_then(|p| self.game.ship_mut(p)) {
                            s.pose = Pose { frame: FrameId::Body(body::CORRIN), pos: DVec3::new(300.0 * k as f64, 0.0, 6_000.0), rot: DQuat::IDENTITY };
                            s.vel = Default::default();
                        }
                    }
                    self.wait(30);
                    for k in 0..self.players {
                        let ship = self.ship(k);
                        self.game.move_person(who(k), Pose { frame: FrameId::Interior(ship), pos: DVec3::new(0.0, 1.15, -16.4), rot: DQuat::IDENTITY });
                        if self.theme == 0 || k == 0 {
                            let _ = self.ask(k, Action::Interact { target: ship, point: "seat_pilot".into() });
                        }
                    }
                }
            }
            match self.n(60) {
                0 if self.chance(0.3) => {
                    let mut on = self.on.clone();
                    if self.chance(0.3) {
                        on.remove(self.rng.bits() as usize % on.len());
                        self.kill(&on);
                        self.wait(5);
                        let all = self.on.clone();
                        self.kill(&all);
                    } else {
                        self.kill(&on);
                    }
                }
                1 => {
                    self.game.leave(who(i));
                    self.online[i] = false;
                }
                2 => self.wander(i),
                4 => self.look(i),
                5 => {
                    self.clock += self.pick(&[1, 60, 3600, 90_000]);
                    self.game.set_now(self.clock);
                }
                6 if self.chance(0.3) => self.game.save(),
                7 if self.chance(0.2) => {
                    let hull = self.pick(&[0.0, 0.3, 1.0]);
                    if let Some(p) = self.game.jobs().player(who(i)).map(|p| p.first_ship) {
                        if let Some(id) = self.game.ship(p).map(|s| s.0) {
                            // Through the ship's systems: they say what the hull is worth.
                            if let Some(c) = self.game.combat_mut() {
                                let full = c.systems(id).map(|s| s.1.hull);
                                if let Some((sys, full)) = c.systems_mut(id).zip(full) {
                                    sys.hull = full * hull;
                                }
                            }
                            self.game.ship_mut(p).expect("just seen").hull = hull;
                        }
                    }
                }
                _ => {
                    if !self.online[i] {
                        self.join(i);
                    }
                    if self.chance(0.4) {
                        let c = self.control(i);
                        self.held.insert(who(i), c);
                    }
                    let a = self.action(i);
                    let _ = self.ask(i, a);
                }
            }
            // A player gets a dozen requests a minute that are saved.
            let ticks = self.pick(&[1, 5, 30, 90]);
            self.wait(ticks);
        }
        self.game.save();
        self.audit("at the end");
    }
}

/// Runs one seed and gives its faults, with what led to a crash.
fn fuzz(on: &[Preview], testing: bool, seed: u64, turns: u32) -> (Vec<String>, Fuzz) {
    // Two parties take four.
    let mut f = Fuzz::new(on, testing, if turns < 10 { 4 } else { 3 }, seed);
    let end = catch_unwind(AssertUnwindSafe(|| if turns < 10 { f.stories(turns) } else { f.run(turns) }));
    let mut faults = std::mem::take(&mut f.faults);
    if let Err(e) = end {
        let why = e.downcast_ref::<String>().cloned().or(e.downcast_ref::<&str>().map(|s| (*s).to_string())).unwrap_or_default();
        let tail = f.log[f.log.len().saturating_sub(12)..].join("\n      ");
        faults.push(format!("crashed: {why}\n      {tail}"));
    }
    (faults, f)
}

/// Many seeds on every core. Prints what is worth reading, and gives the faults.
fn many(on: &[Preview], testing: bool, seeds: std::ops::Range<u64>, turns: u32) -> Vec<String> {
    let next = std::sync::atomic::AtomicU64::new(seeds.start);
    let all = std::sync::Mutex::new((Vec::new(), BTreeMap::<String, Wealth>::new(), BTreeMap::<String, (u32, u32)>::new(), BTreeMap::<String, f64>::new(), BTreeMap::<String, u32>::new()));
    std::thread::scope(|s| {
        for _ in 0..std::thread::available_parallelism().map_or(2, |n| n.get()) {
            s.spawn(|| loop {
                let seed = next.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                if seed >= seeds.end {
                    return;
                }
                let (faults, f) = fuzz(on, testing, seed, turns);
                let mut a = all.lock().unwrap();
                a.0.extend(faults.into_iter().map(|w| format!("seed {seed}: {w}")));
                for (k, g) in f.gains {
                    let m = a.1.entry(k).or_default();
                    *m = Wealth(m.0.max(g.0), m.1.max(g.1), m.2.max(g.2));
                }
                for (k, (y, n)) in f.oks {
                    let m = a.2.entry(k).or_default();
                    *m = (m.0 + y, m.1 + n);
                }
                for (k, n) in f.whys {
                    *a.4.entry(k).or_default() += n;
                }
                for (k, t) in f.slow {
                    let m = a.3.entry(k).or_default();
                    *m = m.max(t);
                }
            });
        }
    });
    let (faults, gains, oks, slow, whys) = all.into_inner().unwrap();
    println!("== {on:?}");
    for (k, (y, n)) in &oks {
        println!("{k:32} yes {y:5} no {n:5}  gains {:?}  {:.1} ms", gains[k], slow.get(&format!("ask {k}")).copied().unwrap_or(0.0));
    }
    println!("refused: {whys:?}");
    println!("slowest tick {:.1} ms", slow.get("tick").copied().unwrap_or(0.0));
    faults
}

/// Few in debug builds, which are slow.
fn size(seeds: u64) -> (u64, u32) {
    let get = |k: &str, d: u64| std::env::var(k).ok().and_then(|v| v.parse().ok()).unwrap_or(d);
    if cfg!(debug_assertions) { (1, 60) } else { (get("SEEDS", seeds), get("TURNS", 320) as u32) }
}

#[test]
fn every_feature_alone_survives_everything() {
    let (seeds, turns) = size(8);
    let faults: Vec<String> = ALL.iter().flat_map(|p| many(&[*p], false, 0..seeds, turns)).collect();
    assert!(faults.is_empty(), "{} faults:\n{}", faults.len(), faults.join("\n"));
}

#[test]
fn all_features_together_survive_everything() {
    let (seeds, turns) = size(24);
    let faults = many(&ALL, false, 100..100 + seeds, turns);
    assert!(faults.is_empty(), "{} faults:\n{}", faults.len(), faults.join("\n"));
}

#[test]
fn a_test_world_survives_everything() {
    let (seeds, turns) = size(24);
    let faults = many(&ALL, true, 200..200 + seeds, turns);
    assert!(faults.is_empty(), "{} faults:\n{}", faults.len(), faults.join("\n"));
}

/// What random play hardly ever gets to: whole stories of each feature, with everything that can go
/// wrong between their steps.
#[test]
fn whole_stories_survive_meddling() {
    let seeds = if cfg!(debug_assertions) { 1 } else { size(12).0 };
    let faults = many(&ALL, true, 300..300 + seeds, 1);
    assert!(faults.is_empty(), "{} faults:\n{}", faults.len(), faults.join("\n"));
}

/// The first delivery with everything on, over a good line and a bad one.
#[test]
fn the_first_delivery_still_works_with_everything_on() {
    let lines = [Quality::GOOD, Quality { delay_ms: 150.0, jitter_ms: 30.0, loss: 0.03 }];
    for line in lines.into_iter().take(if cfg!(debug_assertions) { 1 } else { 2 }) {
        for testing in [false, true] {
            let disk = MemoryStorage::new();
            let mut g = open(&disk, &ALL, 1_800_000_000, testing);
            let (mut pilot, mut wire, mut seq, mut held) = (Pilot::default(), Wire::new(line, 5), 0, Control::None);
            let mut now = 0;
            while pilot.stage != Stage::Paid {
                now += 1;
                assert!(now < 30 * 2400, "stuck {:?}, test world {testing}, refused {:?}", pilot.stage, pilot.refusals);
                let (mut joined, was_up) = (false, wire.up);
                pilot.step(now, &mut SimLink { now, wire: &mut wire, seq: &mut seq, joined: &mut joined });
                if joined && !was_up {
                    g.join(who(0), "Bot").unwrap();
                }
                let (inputs, requests) = wire.at_server(now);
                if let Some(i) = inputs.into_iter().max_by_key(|i| i.tick) {
                    held = i.control;
                }
                for r in requests {
                    let result = g.request(who(0), TxId(derive_id("request", &[r.seq.into()])), r.action);
                    wire.to_client(now, Incoming::Msg(ToClient::Reply { seq: r.seq, result }));
                }
                g.step(|_, _| held.clone());
                for (_, m) in g.take_out() {
                    wire.to_client(now, Incoming::Msg(m));
                }
                if now % 2 == 0 {
                    if let Some((snap, _)) = g.snapshot(who(0)) {
                        wire.to_client(now, Incoming::Snapshot(snap));
                    }
                }
            }
            assert!(pilot.faults.is_empty(), "{:?}", pilot.faults);
        }
    }
}

/// One world for hours, with everything there is switched on. Counts what is in it as it goes on, and
/// makes sure that everybody can still walk about.
///
///     SEED=1 MINUTES=60 cargo test --release -p tl-bots --test previews one_world -- --ignored --nocapture
#[test]
#[ignore = "as long as you like, by hand"]
fn one_world_for_hours() {
    let get = |k: &str, d: u64| std::env::var(k).ok().and_then(|v| v.parse().ok()).unwrap_or(d);
    let begun = Instant::now();
    let mut f = Fuzz::new(&Preview::ALL, false, 6, get("SEED", 1));
    let (mut round, mut bad) = (0, vec![]);
    while begun.elapsed().as_secs() < get("MINUTES", 1) * 60 {
        round += 1;
        let from = (Instant::now(), f.now);
        let end = catch_unwind(AssertUnwindSafe(|| {
            f.run(400);
            f.books();
            f.free();
        }));
        if let Err(e) = end {
            let why = e.downcast_ref::<String>().cloned().or(e.downcast_ref::<&str>().map(|s| (*s).to_string())).unwrap_or_default();
            f.faults.push(format!("crashed: {why}\n      {}", f.log[f.log.len().saturating_sub(12)..].join("\n      ")));
            f.kill(&Preview::ALL);
        }
        for w in std::mem::take(&mut f.faults) {
            println!("FAULT round {round}: {w}");
            bad.push(w);
        }
        if round % 10 == 1 {
            let l = f.game.jobs().ledger();
            let kinds = (l.items().count(), l.holdings().count(), f.game.crates().crates().count(), f.game.people());
            println!("round {round}, {} s, {} MB, items/holdings/crates/people {kinds:?}, {:.2} ms a tick, worst {:.0} ms", begun.elapsed().as_secs(), memory(), from.0.elapsed().as_secs_f64() * 1e3 / (f.now - from.1) as f64, f.slow.remove("tick").unwrap_or(0.0));
        }
        let old = f.log.len().saturating_sub(4_000);
        f.log.drain(..old);
    }
    for (k, (y, n)) in &f.oks {
        println!("{k:32} yes {y:6} no {n:6} gains {:?} {:.1} ms", f.gains[k], f.slow.get(&format!("ask {k}")).copied().unwrap_or(0.0));
    }
    assert!(bad.is_empty(), "{} faults", bad.len());
}

/// Megabytes this program holds. Only known on Linux.
fn memory() -> u64 {
    let text = std::fs::read_to_string("/proc/self/status").unwrap_or_default();
    text.lines().find_map(|l| l.strip_prefix("VmRSS:")?.trim().strip_suffix(" kB")?.trim().parse::<u64>().ok()).unwrap_or(0) / 1024
}

/// Two people swap a crate for money, and one tries to sell the crate or take it apart in between.
#[test]
fn a_swap_moves_each_thing_once() {
    for trick in 0..5 {
        let mut f = Fuzz::new(&ALL, false, 2, 7 + trick);
        f.wait(30);
        let crates: Vec<(ItemId, Pose)> = f.game.crates().crates().map(|(_, c)| (c.item, c.pose)).collect();
        let deal = |f: &mut Fuzz, i: usize, a: DealAsk| f.ask(i, Action::Deal(a));
        let mut mine = None;
        for (item, at) in crates {
            for i in 0..2 {
                f.game.move_person(who(i), Pose { pos: at.pos + at.rot * DVec3::X * (1.2 - 2.4 * i as f64), ..at });
            }
            f.wait(5);
            let (a, b) = (f.bodies[0], f.bodies[1]);
            let _ = (deal(&mut f, 0, DealAsk::Swap { with: b }), deal(&mut f, 1, DealAsk::Swap { with: a }));
            if deal(&mut f, 0, DealAsk::Offer { credits: 0, items: vec![item] }).is_ok() {
                mine = Some(item);
                break;
            }
            let _ = deal(&mut f, 0, DealAsk::EndSwap);
            f.wait(1200);
        }
        let item = mine.expect("no crate could be offered");
        let before = (f.game.jobs().ledger().credits(who(0)), f.game.jobs().ledger().credits(who(1)), wealth(&f.game).1);
        deal(&mut f, 1, DealAsk::Offer { credits: 500, items: vec![] }).unwrap();
        let first = (0..9).find(|&rev| deal(&mut f, 0, DealAsk::Agree { rev }).is_ok());
        assert!(first.is_some(), "no version of the swap could be agreed: {:?}", f.whys);
        let did = match trick {
            1 => deal(&mut f, 0, DealAsk::Sell { items: vec![item], at_least: 0 }),
            2 => f.ask(0, Action::Make(MakeAsk::Bring { items: vec![item] })),
            3 => f.ask(0, Action::Make(MakeAsk::TakeApart { item })),
            4 => deal(&mut f, 0, DealAsk::Offer { credits: 0, items: vec![] }),
            _ => Err(Refusal::Gone),
        };
        let second = deal(&mut f, 1, DealAsk::Agree { rev: first.unwrap() });
        let again = deal(&mut f, 1, DealAsk::Agree { rev: first.unwrap() });
        println!("trick {trick}: {did:?}, then {second:?}, then {again:?}");
        assert!(trick != 0 || second.is_ok(), "a plain swap was refused: {second:?}");
        assert!(again.is_err(), "trick {trick} was agreed twice");
        let l = f.game.jobs().ledger();
        let paid = before.1 - l.credits(who(1));
        assert_eq!(paid, if second.is_ok() { 500 } else { 0 }, "trick {trick}");
        assert!(did.is_err() || second.is_err(), "trick {trick}: the crate was used and swapped");
        assert!(wealth(&f.game).1 <= before.2, "trick {trick} copied a crate");
        f.audit("after the swap");
        assert!(f.faults.is_empty(), "{:?}", f.faults);
    }
}

/// A powered suit hardly moves until it is complete, which the locker says. Whoever leaves the locker with
/// one piece on anyhow, by asking to be brought back or by dying, must still get back to a locker.
#[test]
fn part_of_a_powered_suit_does_not_nail_a_player_down() {
    let mut f = Fuzz::new(&[Preview::Fight], false, 1, 5);
    f.wait(60);
    let hangar = tl_sim::scene().iter().position(|b| b.name == "corrin_hall" && b.place.point("term_wardrobe").is_some()).unwrap();
    let target = f.game.building_named("corrin_hall").unwrap();
    let at = tl_sim::scene()[hangar].out(tl_sim::scene()[hangar].place.point("term_wardrobe").unwrap().at, DQuat::IDENTITY);
    f.game.move_person(who(0), at);
    f.wait(5);
    f.ask(0, Action::Fight(FightAction::Buy { target, point: "term_wardrobe".into(), id: "ostrell_powered_helmet".into(), count: 1 })).unwrap();
    f.ask(0, Action::BringBack).unwrap();
    f.wait(600);
    f.free();
    assert!(f.faults.is_empty(), "{}", f.faults.join("\n"));
}
