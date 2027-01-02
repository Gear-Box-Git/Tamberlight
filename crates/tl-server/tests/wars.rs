//! Wars between companies on the real server, without a network.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_core::{deal::DealAsk, msg::*, person::Limb, social::*, war::*, AccountId, EntityId, FrameId, ItemId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_jobs::{Content, ItemKind};
use tl_ledger::{Batch, Behind, Entry, Holder, Ledger, MemoryStorage, Place, RecordChange, Storage, MINT};
use tl_match::{Limits, ShardId};
use tl_server::{cluster::{Cluster, Strangers}, game::{Game, Start}, preview::Preview};
use tl_social::company_account;

const ANN: AccountId = AccountId(1_000);
const BOB: AccountId = AccountId(1_001);
const CAT: AccountId = AccountId(1_002);
const DAN: AccountId = AccountId(1_003);
const EVE: AccountId = AccountId(1_004);
const ALL: [(AccountId, &str); 5] = [(ANN, "Ann"), (BOB, "Bob"), (CAT, "Cat"), (DAN, "Dan"), (EVE, "Eve")];
const T0: u64 = 1_000_000;
const HOUR: u64 = 3600;
const DAY: u64 = 24 * HOUR;
const FORT: &str = "ostrell_canyon_fort";

struct Play {
    game: Game<MemoryStorage>,
    disk: MemoryStorage,
    now: u64,
    boards: HashMap<AccountId, WarBoard>,
    circles: HashMap<AccountId, Circle>,
    foes: HashMap<AccountId, Vec<EntityId>>,
    log: Vec<(AccountId, SocialNews)>,
}

fn world<S: Storage>(disk: S, now: u64, social: bool) -> Game<S> {
    tl_world::set_outposts(true);
    let data = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data");
    let files = std::fs::read_dir(data.join("ships")).unwrap().map(|f| f.unwrap().path()).filter(|p| p.extension().is_some_and(|e| e == "ron"));
    let ships: HashMap<_, _> = files.map(|p| (p.file_stem().unwrap().to_string_lossy().into_owned(), ShipSpec::from_ron(&std::fs::read_to_string(&p).unwrap()).unwrap())).collect();
    let mut game = Game::open(disk, Content::load(&data).unwrap(), ships, now).unwrap();
    game.start = Start::Flat;
    game.market = Some(tl_market::MarketSpec::standard());
    game.turn_on(Preview::Trade).unwrap();
    game.turn_on(Preview::Fight).unwrap();
    if social {
        game.social = Some(tl_social::Rules::load(&data).unwrap());
        game.turn_on(Preview::Social).unwrap();
    }
    game
}
fn open(disk: &MemoryStorage, now: u64, social: bool) -> Play {
    let game = world(disk.clone(), now, social);
    let mut p = Play { game, disk: disk.clone(), now, boards: HashMap::new(), circles: HashMap::new(), foes: HashMap::new(), log: Vec::new() };
    for (who, name) in ALL {
        p.game.join(who, name).unwrap();
    }
    p.secs(1);
    p
}

/// Nobody is new any more.
fn settle_everyone(disk: &MemoryStorage) {
    let mut l = Ledger::open(disk.clone()).unwrap();
    let mut records = Vec::new();
    for (key, was) in l.records(tl_jobs::KIND_PLAYER).unwrap() {
        let mut player: serde_json::Value = serde_json::from_slice(&was).unwrap();
        player["done"] = serde_json::json!({ "courier_cake_for_pim": tl_jobs::SETTLED_AFTER_JOBS });
        records.push(RecordChange::put(tl_jobs::KIND_PLAYER, key, serde_json::to_vec(&player).unwrap()));
    }
    l.commit(Batch { tx: TxId(79), entries: vec![], records }).unwrap();
}

/// Two companies with money, Heron of Ann and Bob and Night of Dan and Eve. Cat is in neither.
fn two_companies() -> Play {
    let disk = MemoryStorage::new();
    let mut p = open(&disk, T0, true);
    for (n, (who, _)) in ALL.into_iter().enumerate() {
        p.game.give(TxId(70 + n as u128), &Entry::credits(Holder::wallet(MINT), Holder::wallet(who), 200_000));
    }
    p.game.save();
    drop(p);
    settle_everyone(&disk);
    let mut p = open(&disk, T0, true);
    for (head, other, name, called) in [(ANN, BOB, "Heron", "Bob"), (DAN, EVE, "Night", "Eve")] {
        p.social(head, SocialAsk::Found { name: name.into(), tag: name[..3].to_uppercase() }).unwrap();
        p.social(head, SocialAsk::Recruit(Whom::Named(called.into()))).unwrap();
        p.secs(1);
        let company = p.circles[&other].offers[0].id;
        p.social(other, SocialAsk::AnswerCompany { company, yes: true }).unwrap();
        p.social(head, SocialAsk::PayIn(10_000)).unwrap();
    }
    p.secs(1);
    p.log.clear();
    p
}

fn terms(goal: WarGoal, mine: i64, theirs: i64) -> WarTerms {
    let stake = |credits| WarStake { credits, ships: vec![] };
    WarTerms { goal, hours: 48, allies: 1, yours: stake(mine), theirs: stake(theirs) }
}

impl Play {
    fn listen(&mut self) {
        for (to, m) in self.game.take_out() {
            let ToClient::Event(GameEvent::Social(e)) = m else { continue };
            match &e {
                SocialNews::Circle(c) => drop(self.circles.insert(to, (**c).clone())),
                SocialNews::War(WarNews::Board(b)) => drop(self.boards.insert(to, (**b).clone())),
                SocialNews::War(WarNews::Foes(f)) => drop(self.foes.insert(to, f.clone())),
                _ => {}
            }
            self.log.push((to, e));
        }
    }
    /// The clock and the world go on together.
    fn secs(&mut self, n: u64) {
        for _ in 0..n {
            self.now += 1;
            self.game.set_now(self.now);
            (0..30).for_each(|_| self.game.step(|_, _| Control::None));
        }
        self.listen();
    }
    /// The same, but the world does only a fifth of its work.
    fn minutes(&mut self, n: u64) {
        for _ in 0..n * 12 + 1 {
            self.now += 4;
            self.secs(1);
        }
    }
    fn skip_to(&mut self, now: u64) {
        self.now = now - 1;
        self.secs(1);
    }
    fn social_as(&mut self, who: AccountId, tx: u128, ask: SocialAsk) -> Result<(), Refusal> {
        let r = self.game.request(who, TxId(tx), Action::Social(ask));
        self.listen();
        r
    }
    fn social(&mut self, who: AccountId, ask: SocialAsk) -> Result<(), Refusal> {
        self.social_as(who, rand::random(), ask)
    }
    fn ask(&mut self, who: AccountId, ask: WarAsk) -> Result<(), Refusal> {
        self.social(who, SocialAsk::War(ask))
    }
    fn company(&self, of: AccountId) -> u64 {
        self.game.friends().unwrap().company_of(of).unwrap().0
    }
    fn bank(&self, of: AccountId) -> i64 {
        self.game.credits(company_account(self.company(of)))
    }
    fn card(&self, who: AccountId) -> &WarCard {
        &self.boards[&who].wars[0]
    }
    fn told(&self, who: AccountId, what: &WarTold) -> usize {
        self.log.iter().filter(|(a, e)| *a == who && matches!(e, SocialNews::War(WarNews::Told { what: w, .. }) if w == what)).count()
    }
    /// Ann offers, Dan signs what he reads, and the notice passes.
    fn war(&mut self, goal: WarGoal) -> u64 {
        self.ask(ANN, WarAsk::Offer { against: self.company(DAN), terms: terms(goal, 4_000, 3_000) }).unwrap();
        self.secs(1);
        let c = self.card(DAN).clone();
        self.ask(DAN, WarAsk::Sign { war: c.id, terms: c.terms }).unwrap();
        let start = self.now + 30 * 60;
        self.skip_to(start);
        c.id
    }
    fn put(&mut self, who: AccountId, site: &str, x: f64) {
        let id = self.game.world.site(site).unwrap().id;
        self.game.move_person(who, Pose { frame: FrameId::Body(id), pos: DVec3::new(x, 3.0, 0.0), rot: DQuat::IDENTITY });
    }
    fn home(&mut self, who: AccountId) {
        let hangar = &tl_sim::scene()[0];
        self.game.move_person(who, hangar.out(DVec3::new(18.0, 0.0, 3.0), DQuat::IDENTITY));
    }
    /// What it adds to the fines on their record.
    fn hit(&mut self, by: AccountId, on: AccountId) -> i64 {
        let fines = |p: &Self| p.game.fighting().unwrap().record_of(by).fines;
        let before = fines(self);
        self.game.with_fight(|f, h| f.harm_for_test(h, on, Some(by), Limb::LeftArm, 5.0));
        fines(self) - before
    }
}

fn hold() -> WarGoal {
    WarGoal::HoldPlace { site: FORT.into() }
}

#[test]
fn two_companies_agree_fight_and_the_winner_gets_what_was_staked() {
    let mut p = two_companies();
    p.ask(ANN, WarAsk::List { find: String::new() }).unwrap();
    let others = p.log.iter().find_map(|(a, e)| if let (true, SocialNews::War(WarNews::Companies(c))) = (*a == ANN, e) { Some(c.clone()) } else { None }).unwrap();
    assert_eq!(others.iter().map(|c| c.name.as_str()).collect::<Vec<_>>(), ["Night"]);
    assert!(p.boards[&ANN].sites.iter().any(|s| s.key == FORT && s.name == "Rimwatch"));
    assert_eq!(p.ask(ANN, WarAsk::List { find: String::new() }), Err(Refusal::Busy), "once a second");

    let night = p.company(DAN);
    assert_eq!(p.ask(BOB, WarAsk::Offer { against: night, terms: terms(hold(), 0, 0) }), Err(Refusal::NotAllowed), "his rank");
    let town = WarGoal::HoldPlace { site: "vantry".into() };
    assert_eq!(p.ask(ANN, WarAsk::Offer { against: night, terms: terms(town, 0, 0) }), Err(Refusal::Invalid), "a town");
    p.ask(ANN, WarAsk::Offer { against: night, terms: terms(hold(), 4_000, 3_000) }).unwrap();
    p.secs(1);
    assert_eq!((p.told(DAN, &WarTold::Offered), p.told(EVE, &WarTold::Offered)), (1, 0), "only those who may answer");
    let c = p.card(DAN).clone();
    assert!(matches!(c.phase, WarPhase::Offered { yours: true, .. }));
    assert_eq!((c.terms.yours.credits, c.terms.theirs.credits), (3_000, 4_000), "his own side first");
    // He asks for more, and Ann signs that.
    p.ask(DAN, WarAsk::Change { war: c.id, terms: terms(hold(), 3_000, 5_000) }).unwrap();
    assert_eq!(p.told(ANN, &WarTold::Changed), 1);
    p.secs(1);
    assert_eq!(p.ask(ANN, WarAsk::Sign { war: c.id, terms: terms(hold(), 4_000, 3_000) }), Err(Refusal::Invalid), "not what is there");
    let now = p.card(ANN).terms.clone();
    p.ask(ANN, WarAsk::Sign { war: c.id, terms: now }).unwrap();
    assert_eq!((p.bank(ANN), p.bank(DAN)), (10_000, 12_000));
    let signed = WarTold::Signed { starts_in: 1800 };
    assert_eq!((p.told(BOB, &signed), p.told(EVE, &signed)), (1, 1));
    let start = p.now + 1800;
    p.skip_to(start - 300);
    assert_eq!(p.told(EVE, &WarTold::StartsIn { seconds: 300 }), 1);
    p.skip_to(start);
    assert_eq!(p.told(EVE, &WarTold::Begun), 1);

    // Bob alone for two minutes, both for one, and then Dan alone for one.
    p.put(BOB, FORT, 0.0);
    p.minutes(2);
    assert_eq!((p.card(DAN).score, p.card(BOB).score), ([0, 2], [2, 0]));
    assert!(p.card(DAN).holder.is_some_and(|h| !h.yours));
    p.put(DAN, FORT, 4.0);
    p.minutes(1);
    assert_eq!(p.card(DAN).score, [0, 2], "nobody is alone");
    p.home(BOB);
    p.minutes(1);
    assert_eq!(p.card(DAN).score, [1, 2]);
    // The dead hold nothing.
    p.game.with_fight(|f, h| f.harm_for_test(h, DAN, None, Limb::Chest, 5_000.0));
    p.minutes(1);
    assert_eq!(p.card(DAN).score, [1, 2]);

    p.skip_to(start - 1800 + 48 * HOUR + 5);
    assert_eq!((p.told(ANN, &WarTold::Won), p.told(EVE, &WarTold::Lost)), (1, 1));
    assert_eq!((p.bank(ANN), p.bank(DAN)), (18_000, 12_000), "both stakes");
    assert!(p.boards[&ANN].wars.is_empty() && p.boards[&EVE].wars.is_empty());
}

#[test]
fn enemies_may_be_hit_bystanders_not_and_quitters_for_a_day() {
    let mut p = two_companies();
    assert!(p.hit(BOB, EVE) > 0, "no war yet");
    let war = p.war(WarGoal::SinkCargo);
    assert_eq!(p.hit(ANN, EVE), 0, "an enemy");
    assert!(p.hit(ANN, CAT) > 0, "a bystander");
    // Whom one sees and may fire on.
    for (who, x) in [(ANN, 0.0), (CAT, 2.0), (DAN, 4.0), (EVE, 6.0)] {
        p.put(who, FORT, x);
    }
    p.secs(3);
    let body = |p: &Play, who| p.game.fighting().unwrap().fighter(who).unwrap().id;
    let (cat, dan, eve) = (body(&p, CAT), body(&p, DAN), body(&p, EVE));
    assert!(p.foes[&ANN].contains(&dan) && p.foes[&ANN].contains(&eve) && !p.foes[&ANN].contains(&cat));
    assert!(!p.foes.contains_key(&CAT));

    // Cat is hired, and then she is a target.
    p.ask(DAN, WarAsk::AskAlly { war, whom: Whom::Near(cat) }).unwrap();
    p.secs(1);
    assert_eq!(p.card(CAT).part, WarPart::Asked);
    let night = p.company(DAN);
    p.ask(CAT, WarAsk::Join { war, company: night }).unwrap();
    assert_eq!(p.told(ANN, &WarTold::Joined { who: "Cat".into(), yours: false }), 1);
    p.secs(1);
    assert!(p.foes[&ANN].contains(&cat));
    assert_eq!(p.hit(CAT, BOB), 0);

    // Eve leaves the company.
    p.social(EVE, SocialAsk::LeaveCompany).unwrap();
    let left = p.now;
    p.secs(1);
    assert!(matches!(p.card(EVE).part, WarPart::Left { seconds } if seconds > 86_000));
    assert!(p.card(ANN).others[1].iter().any(|o| o.name == "Eve" && o.left.is_some()));
    assert!(p.foes[&ANN].contains(&eve));
    p.skip_to(left + DAY - 2);
    assert_eq!(p.hit(ANN, EVE), 0, "for a day");
    p.skip_to(left + DAY);
    p.secs(1);
    assert!(!p.foes[&ANN].contains(&eve) && p.foes[&ANN].contains(&dan));
    p.home(ANN); // where there is law
    p.home(EVE);
    p.secs(1);
    assert!(p.hit(ANN, EVE) > 0, "and then no more");
}

#[test]
fn a_restart_keeps_the_war_and_the_time_it_took_wins_nothing() {
    let mut p = two_companies();
    let goal = WarGoal::TakeStation { site: FORT.into(), hours: 1 };
    let war = p.war(goal);
    p.put(DAN, FORT, 0.0);
    p.secs(3);
    let holder = |p: &Play| p.game.friends().unwrap().war(war).unwrap().holder;
    let (side, since) = holder(&p).unwrap();
    assert_eq!(side, 1);
    p.minutes(2);
    p.game.save();
    let (disk, now) = (p.disk.clone(), p.now);
    drop(p);
    // Two hours with no server are more than it takes to win.
    let mut p = open(&disk, now + 2 * HOUR, true);
    assert_eq!(p.told(DAN, &WarTold::Runs), 1);
    p.secs(3);
    let (_, later) = holder(&p).expect("nobody took it from him");
    assert!((2 * HOUR - 5..2 * HOUR + 120).contains(&(later - since)), "{}", later - since);
    p.secs(2);
    assert_eq!(p.card(ANN).score, [0, 0]);
    // He gives up the place, and it is no longer his.
    p.home(DAN);
    p.skip_to(now + 2 * HOUR + 400);
    p.secs(1);
    assert_eq!(holder(&p), None);
    // And when he keeps it for an hour he wins at once.
    p.put(DAN, FORT, 0.0);
    p.secs(2);
    p.minutes(1);
    // Most of an hour later, as the books would have it.
    p.game.save();
    let now = p.now;
    drop(p);
    let mut l = Ledger::open(disk.clone()).unwrap();
    let (key, was) = l.records(tl_social::KIND_WAR).unwrap().remove(0);
    let mut w: serde_json::Value = serde_json::from_slice(&was).unwrap();
    let since = w["holder"][1].as_u64().unwrap();
    w["holder"][1] = (since - HOUR + 90).into();
    l.commit(Batch { tx: TxId(951), entries: vec![], records: vec![RecordChange::put(tl_social::KIND_WAR, key, serde_json::to_vec(&w).unwrap())] }).unwrap();
    drop(l);
    let mut p = open(&disk, now, true);
    assert!(p.card(DAN).holder.is_some_and(|h| h.yours && h.seconds > 3500));
    p.minutes(1);
    assert_eq!((p.told(DAN, &WarTold::Won), p.told(BOB, &WarTold::Lost)), (1, 1));
    assert_eq!((p.bank(ANN), p.bank(DAN)), (11_000, 19_000));
}

#[test]
fn a_repeated_request_does_it_once_and_signing_needs_the_money() {
    let mut p = two_companies();
    let offer = SocialAsk::War(WarAsk::Offer { against: p.company(DAN), terms: terms(WarGoal::SinkCargo, 4_000, 3_000) });
    p.social_as(ANN, 500, offer.clone()).unwrap();
    p.social_as(ANN, 500, offer.clone()).unwrap();
    assert_eq!(p.social(ANN, offer), Err(Refusal::Busy), "one war at a time between the two");
    assert_eq!(p.told(DAN, &WarTold::Offered), 1);
    p.secs(1);
    let c = p.card(DAN).clone();
    let sign = SocialAsk::War(WarAsk::Sign { war: c.id, terms: c.terms });
    p.social_as(DAN, 501, sign.clone()).unwrap();
    p.social_as(DAN, 501, sign).unwrap();
    assert_eq!((p.bank(ANN), p.bank(DAN)), (11_000, 12_000));
    assert_eq!(p.ask(BOB, WarAsk::GiveUp { war: c.id }), Err(Refusal::NotAllowed));
    p.social_as(ANN, 502, SocialAsk::War(WarAsk::GiveUp { war: c.id })).unwrap();
    p.social_as(ANN, 502, SocialAsk::War(WarAsk::GiveUp { war: c.id })).unwrap();
    assert_eq!((p.bank(ANN), p.bank(DAN)), (11_000, 19_000));
    assert_eq!(p.told(EVE, &WarTold::Won), 1);

    // What the others have is theirs to tell.
    p.ask(ANN, WarAsk::Offer { against: p.company(DAN), terms: terms(WarGoal::SinkCargo, 90_000, 0) }).unwrap();
    p.secs(1);
    let c = p.card(DAN).clone();
    assert_eq!(p.ask(DAN, WarAsk::Sign { war: c.id, terms: c.terms }), Err(Refusal::Gone));
    p.ask(DAN, WarAsk::Refuse { war: c.id }).unwrap();
    assert_eq!(p.told(ANN, &WarTold::Refused), 1);
}

#[test]
fn a_ship_is_given_staked_won_and_taken_home() {
    let mut p = two_companies();
    let ship = tl_jobs::ship_id(TxId(900));
    p.game.request(ANN, TxId(900), Action::Deal(DealAsk::BuyShip { model: "wren".into(), at_most: 200_000 })).unwrap();
    let first = p.game.jobs().player(ANN).unwrap().first_ship;
    assert_eq!(p.ask(ANN, WarAsk::GiveShip(first)), Err(Refusal::NotAllowed), "the first is for life");
    assert_eq!(p.ask(BOB, WarAsk::GiveShip(ship)), Err(Refusal::NotAllowed), "not his");
    p.ask(ANN, WarAsk::GiveShip(ship)).unwrap();
    assert_eq!(p.boards[&ANN].hold, [WarShip { ship, model: "wren".into() }]);
    assert!(p.boards[&ANN].own.is_empty());
    assert_eq!(p.ask(BOB, WarAsk::TakeShip(ship)), Err(Refusal::NotAllowed));

    let mut t = terms(WarGoal::SinkCargo, 0, 0);
    t.yours.ships = vec![ship];
    p.ask(ANN, WarAsk::Offer { against: p.company(DAN), terms: t }).unwrap();
    p.secs(1);
    let c = p.card(DAN).clone();
    assert_eq!((c.ships.as_slice(), c.terms.theirs.ships.as_slice()), ([WarShip { ship, model: "wren".into() }].as_slice(), [ship].as_slice()));
    p.ask(DAN, WarAsk::Sign { war: c.id, terms: c.terms }).unwrap();
    p.secs(1);
    assert_eq!(p.ask(ANN, WarAsk::TakeShip(ship)), Err(Refusal::Busy), "at stake");
    // A start must not set a ship on a pad that is at stake.
    p.game.save();
    let (disk, now) = (p.disk.clone(), p.now);
    drop(p);
    let mut p = open(&disk, now, true);
    assert!(p.game.ship(ship).is_none());
    p.ask(ANN, WarAsk::GiveUp { war: c.id }).unwrap();
    p.secs(1);
    p.ask(DAN, WarAsk::TakeShip(ship)).unwrap();
    assert_eq!(p.game.jobs().ledger().holder(ship), Some(&Holder::new(DAN, Place::Store("ships".into()))));
    assert!(p.game.ship(ship).is_none() && p.boards[&DAN].hold.is_empty());
    p.game.request(DAN, TxId(901), Action::Deal(DealAsk::BringShip { ship })).unwrap();
    assert!(p.game.ship(ship).is_some());
}

/// The books can also have a company's ship stand at a port.
#[test]
fn a_parked_ship_leaves_the_world_while_it_is_at_stake() {
    let mut p = two_companies();
    let ship: ItemId = p.game.jobs().player(CAT).unwrap().first_ship;
    let (at, bank) = (p.game.jobs().ledger().holder(ship).unwrap().clone(), company_account(p.company(ANN)));
    p.home(CAT);
    p.game.give(TxId(950), &Entry::item(at.clone(), Holder::new(bank, at.place.clone()), ship));
    let mut t = terms(WarGoal::SinkCargo, 0, 0);
    t.yours.ships = vec![ship];
    p.ask(ANN, WarAsk::Offer { against: p.company(DAN), terms: t }).unwrap();
    p.secs(1);
    let c = p.card(DAN).clone();
    p.ask(DAN, WarAsk::Sign { war: c.id, terms: c.terms }).unwrap();
    p.secs(1);
    assert!(p.game.ship(ship).is_none(), "gone from the pad");
    p.ask(ANN, WarAsk::GiveUp { war: c.id }).unwrap();
    p.secs(1);
    assert!(p.game.ship(ship).is_some(), "and back");
    assert_eq!(p.game.jobs().ledger().holder(ship).unwrap(), &Holder::new(company_account(p.company(DAN)), at.place));
    assert!(matches!(p.game.jobs().item(ship).unwrap().kind, ItemKind::Ship { .. }));
}

#[test]
fn without_the_preview_there_are_no_wars() {
    let mut p = open(&MemoryStorage::new(), T0, false);
    for ask in [WarAsk::List { find: String::new() }, WarAsk::Offer { against: 1, terms: terms(hold(), 0, 0) }] {
        assert_eq!(p.ask(ANN, ask), Err(Refusal::Invalid));
    }
    p.secs(2);
    assert!(p.log.is_empty());
}

/// Ann and Dan play in the first copy of the world, Bob and Eve in the second.
#[test]
fn a_war_goes_on_in_every_copy_of_the_world() {
    const LIMITS: Limits = Limits { players: 3, spare: 1, strangers: 1, over: 1, keep: 300 };
    let disks = [MemoryStorage::new(), MemoryStorage::new()];
    let start = |now| {
        let games = disks.iter().map(|d| world(Behind::new(d.clone()).unwrap(), now, true)).collect();
        let mut c = Cluster::new(games, LIMITS);
        c.set_now(now);
        for (n, (who, name)) in [(ANN, "Ann"), (DAN, "Dan"), (BOB, "Bob"), (EVE, "Eve")].into_iter().enumerate() {
            assert_eq!(c.join(who, name, &Strangers), Ok(ShardId(n as u32 / 2)));
        }
        c
    };
    let mut c = start(T0);
    (0..30).for_each(|_| c.step(|_, _| Control::None));
    c.save();
    drop(c);
    disks.iter().for_each(settle_everyone);
    let mut c = start(T0);
    for who in [ANN, DAN] {
        c.game_mut(ShardId(0)).unwrap().give(TxId(rand::random()), &Entry::credits(Holder::wallet(MINT), Holder::wallet(who), 50_000));
    }
    let secs = |c: &mut Cluster<Behind<MemoryStorage>>, from: u64, n: u64| {
        for t in 1..=n {
            c.set_now(from + t * 4);
            (0..30).for_each(|_| c.step(|_, _| Control::None));
        }
        c.take_out().into_iter().filter_map(|(a, m)| if let ToClient::Event(GameEvent::Social(n)) = m { Some((a, n)) } else { None }).collect::<Vec<_>>()
    };
    let ask = |c: &mut Cluster<Behind<MemoryStorage>>, who, ask| c.request(who, TxId(rand::random()), Action::Social(ask));
    for (head, other, name) in [(ANN, "Bob", "Heron"), (DAN, "Eve", "Night")] {
        ask(&mut c, head, SocialAsk::Found { name: name.into(), tag: name[..3].to_uppercase() }).unwrap();
        ask(&mut c, head, SocialAsk::Recruit(Whom::Named(other.into()))).unwrap();
    }
    let company = |c: &Cluster<Behind<MemoryStorage>>, who| c.game(ShardId(0)).unwrap().friends().unwrap().company_of(who).unwrap().0;
    for (other, head) in [(BOB, ANN), (EVE, DAN)] {
        let company = company(&c, head);
        ask(&mut c, other, SocialAsk::AnswerCompany { company, yes: true }).unwrap();
    }
    let crimes = |c: &mut Cluster<Behind<MemoryStorage>>| {
        let g = c.game_mut(ShardId(1)).unwrap();
        let before = g.fighting().unwrap().record_of(BOB).crimes.len();
        g.with_fight(|f, h| f.harm_for_test(h, EVE, Some(BOB), Limb::LeftArm, 5.0));
        g.fighting().unwrap().record_of(BOB).crimes.len() - before
    };
    assert!(crimes(&mut c) > 0);
    let (night, t) = (company(&c, DAN), terms(hold(), 0, 0));
    ask(&mut c, ANN, SocialAsk::War(WarAsk::Offer { against: night, terms: t.clone() })).unwrap();
    let war = c.game(ShardId(0)).unwrap().friends().unwrap().wars().next().unwrap().0;
    ask(&mut c, DAN, SocialAsk::War(WarAsk::Sign { war, terms: t })).unwrap();
    let heard = secs(&mut c, T0, 2);
    let board = |heard: &[(AccountId, SocialNews)], who| heard.iter().rev().find_map(|(a, n)| if let (true, SocialNews::War(WarNews::Board(b))) = (*a == who, n) { Some(b.wars[0].clone()) } else { None }).unwrap();
    assert!(matches!(board(&heard, EVE).phase, WarPhase::Notice { .. }), "told in the other copy");
    secs(&mut c, T0 + 1810, 1);
    assert_eq!(crimes(&mut c), 0, "the second copy knows of the war");
    // Bob holds the place in his copy, and that counts too.
    let g = c.game_mut(ShardId(1)).unwrap();
    let id = g.world.site(FORT).unwrap().id;
    g.move_person(BOB, Pose { frame: FrameId::Body(id), pos: DVec3::new(0.0, 3.0, 0.0), rot: DQuat::IDENTITY });
    let heard = secs(&mut c, T0 + 1812, 18);
    assert_eq!(board(&heard, DAN).score, [0, 1]);
}
