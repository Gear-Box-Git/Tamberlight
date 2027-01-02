//! SOC-002: what each right of a rank opens on the real server, and to nobody else. And the ships and bases
//! that a company owns: who may use them, who pays, and what a crash or a repeated request does to them.

use glam::{DQuat, DVec3};
use std::{collections::HashMap, path::Path};
use tl_bases::Owner;
use tl_core::{calls::*, deal::DealAsk, make::*, msg::*, social::*, war::*, AccountId, EntityId, FrameId, ItemId, Pose, TxId};
use tl_flight::ShipSpec;
use tl_jobs::Content;
use tl_ledger::{Batch, Behind, Entry, Holder, Ledger, MemoryStorage, Place, RecordChange, Storage, MINT};
use tl_match::{Limits, ShardId};
use tl_server::{
    cluster::{Cluster, Strangers},
    game::{loans::LAND_BY, Game, Start, PILOT},
    preview::Preview,
};
use tl_social::company_account;
use tl_world::{body, World};

/// The head of Heron, then somebody of the rank that is tested, one of the same rank and one below.
const ANN: AccountId = AccountId(1_000);
const BOB: AccountId = AccountId(1_001);
const CAT: AccountId = AccountId(1_002);
const DAN: AccountId = AccountId(1_003);
/// The head of Night, who has every right there and none in Heron.
const EVE: AccountId = AccountId(1_004);
/// In no company.
const FAY: AccountId = AccountId(1_005);
const ALL: [(AccountId, &str); 6] = [(ANN, "Ann"), (BOB, "Bob"), (CAT, "Cat"), (DAN, "Dan"), (EVE, "Eve"), (FAY, "Fay")];
const T0: u64 = 1_000_000;
const DAY: u64 = 86_400;
const MOST_ASKED: usize = 12;
const RIGHTS: [Right; 9] = [Right::Invite, Right::Dismiss, Right::Ranks, Right::Spend, Right::Use, Right::Remove, Right::Paint, Right::Station, Right::War];

fn data() -> &'static Path {
    Path::new(concat!(env!("CARGO_MANIFEST_DIR"), "/../../data"))
}
fn world<S: Storage>(disk: S, now: u64) -> Game<S> {
    tl_world::set_outposts(true);
    let files = std::fs::read_dir(data().join("ships")).unwrap().map(|f| f.unwrap().path()).filter(|p| p.extension().is_some_and(|e| e == "ron"));
    let ships: HashMap<_, _> = files.map(|p| (p.file_stem().unwrap().to_string_lossy().into_owned(), ShipSpec::from_ron(&std::fs::read_to_string(&p).unwrap()).unwrap())).collect();
    let mut game = Game::open(disk, Content::load(data()).unwrap(), ships, now).unwrap();
    game.start = Start::Flat;
    game.market = Some(tl_market::MarketSpec::standard());
    game.social = Some(tl_social::Rules::load(data()).unwrap());
    for p in [Preview::Trade, Preview::Fight, Preview::Bases, Preview::Craft, Preview::Social] {
        game.turn_on(p).unwrap();
    }
    game
}

/// Nobody is new any more, but those in `new`.
fn settle(disk: &MemoryStorage, new: &[AccountId]) {
    let mut l = Ledger::open(disk.clone()).unwrap();
    let mut records = Vec::new();
    for (key, was) in l.records(tl_jobs::KIND_PLAYER).unwrap() {
        if new.iter().any(|a| u128::from_str_radix(&key, 16) == Ok(a.0)) {
            continue;
        }
        let mut player: serde_json::Value = serde_json::from_slice(&was).unwrap();
        player["done"] = serde_json::json!({ "courier_cake_for_pim": tl_jobs::SETTLED_AFTER_JOBS });
        records.push(RecordChange::put(tl_jobs::KIND_PLAYER, key, serde_json::to_vec(&player).unwrap()));
    }
    l.commit(Batch { tx: TxId(79), entries: vec![], records }).unwrap();
}

struct Play {
    game: Game<MemoryStorage>,
    disk: MemoryStorage,
    now: u64,
    ids: HashMap<AccountId, EntityId>,
    circles: HashMap<AccountId, Circle>,
    cards: HashMap<AccountId, CompanyCard>,
    fleets: HashMap<AccountId, Vec<ShipCard>>,
    surveys: HashMap<AccountId, SurveyView>,
    landed: Vec<(AccountId, String)>,
    loans: Vec<(AccountId, LoanNews)>,
    /// Requests of each since the last quiet minute. The server takes only so many in one.
    asked: HashMap<AccountId, usize>,
}

fn open(disk: &MemoryStorage, now: u64) -> Play {
    let game = world(disk.clone(), now);
    let mut p = Play { game, disk: disk.clone(), now, ids: HashMap::new(), circles: HashMap::new(), cards: HashMap::new(), fleets: HashMap::new(), surveys: HashMap::new(), landed: vec![], loans: vec![], asked: HashMap::new() };
    for (i, (who, name)) in ALL.into_iter().enumerate() {
        p.ids.insert(who, p.game.join(who, name).unwrap());
        p.home(who, i as f64 * 0.7);
    }
    p.secs(1);
    p
}

/// Heron is Ann's, with Bob and Cat of one rank and Dan below. It has 20 000 credits. Night is Eve's.
fn heron() -> Play {
    heron_with(&[])
}
fn heron_with(new: &[AccountId]) -> Play {
    let disk = MemoryStorage::new();
    let mut p = open(&disk, T0);
    for (n, (who, _)) in ALL.into_iter().enumerate() {
        p.game.give(TxId(70 + n as u128), &Entry::credits(Holder::wallet(MINT), Holder::wallet(who), 900_000));
    }
    p.game.save();
    drop(p);
    settle(&disk, new);
    let mut p = open(&disk, T0);
    for (head, name) in [(ANN, "Heron"), (EVE, "Night")] {
        p.social(head, SocialAsk::Found { name: name.into(), tag: name[..3].to_uppercase() }).unwrap();
        p.social(head, SocialAsk::PayIn(15_000)).unwrap();
    }
    for (who, name) in [(BOB, "Bob"), (CAT, "Cat"), (DAN, "Dan")] {
        p.recruit(who, name);
    }
    // A new rank goes in above the lowest, which everyone else is in until they are moved.
    for (rank, name) in [(None, "Tested"), (Some(2), "Low")] {
        p.social(ANN, SocialAsk::EditRank { rank, to: RankCard { name: name.into(), may: vec![], daily: 0 } }).unwrap();
    }
    for who in [BOB, CAT] {
        let who = p.who(who);
        p.social(ANN, SocialAsk::SetRank { who, rank: 1 }).unwrap();
    }
    p.rights(&[]);
    p.secs(1);
    p
}

fn oru() -> DVec3 {
    use tl_bases::{Spot, Survey};
    let world = World::tamber();
    let r = tl_bases::Rules::standard();
    let s = Survey { world: &world, belt: None };
    let spots = (0..60).map(|k| Spot::Moon { body: body::ORU, lat: -50.0 + f64::from(k % 10) * 10.0, lon: f64::from(k / 10) * 57.0 + 3.0, heading: 0.0 });
    let steep = |spot: &Spot| s.depths(spot, s.level(spot, r.base.plot_cells).unwrap(), (0, 0), r.base.plot_cells).unwrap().into_iter().fold(0.0, f64::max);
    let open = spots.filter(|p| s.to_places(p) > r.base.from_places);
    let best = open.map(|p| (steep(&p), p)).min_by(|a, b| a.0.total_cmp(&b.0)).unwrap().1;
    Survey::place(&best, s.level(&best, r.base.plot_cells).unwrap(), DVec3::ZERO)
}

impl Play {
    fn listen(&mut self) {
        for (to, m) in self.game.take_out() {
            let ToClient::Event(e) = m else { continue };
            match e {
                GameEvent::Social(SocialNews::Circle(c)) => drop(self.circles.insert(to, *c)),
                GameEvent::Social(SocialNews::Company(Some(c))) => drop(self.cards.insert(to, *c)),
                GameEvent::Social(SocialNews::Loan(l)) => self.loans.push((to, l)),
                GameEvent::Ships(ShipNews::Yours { ships, .. }) => drop(self.fleets.insert(to, ships)),
                GameEvent::Ships(ShipNews::Here { model, .. }) => self.landed.push((to, model)),
                GameEvent::Make(MakeNews::Survey(s)) => drop(self.surveys.insert(to, s)),
                _ => {}
            }
        }
    }
    fn secs(&mut self, n: u64) {
        for _ in 0..n {
            self.now += 1;
            self.game.set_now(self.now);
            (0..30).for_each(|_| self.game.step(|_, _| Control::None));
        }
        self.listen();
    }
    fn skip(&mut self, seconds: u64) {
        self.now += seconds;
        self.secs(1);
    }
    /// A crash right after a save: only what was written is left.
    fn crash(self) -> Play {
        let (disk, now) = (self.disk.clone(), self.now);
        drop(self);
        open(&disk, now)
    }
    fn act_as(&mut self, who: AccountId, tx: u128, a: Action) -> Result<(), Refusal> {
        let n = self.asked.entry(who).or_default();
        *n += 1;
        if *n > MOST_ASKED {
            self.asked.clear();
            self.secs(61);
            self.asked.insert(who, 1);
        }
        let r = self.game.request(who, TxId(tx), a);
        self.listen();
        r
    }
    fn act(&mut self, who: AccountId, a: Action) -> Result<(), Refusal> {
        self.act_as(who, rand::random(), a)
    }
    fn social(&mut self, who: AccountId, a: SocialAsk) -> Result<(), Refusal> {
        self.act(who, Action::Social(a))
    }
    fn ships(&mut self, who: AccountId, a: ShipAsk) -> Result<(), Refusal> {
        self.act(who, Action::Ships(a))
    }
    fn make(&mut self, who: AccountId, a: MakeAsk) -> Result<(), Refusal> {
        self.act(who, Action::Make(a))
    }
    fn who(&self, of: AccountId) -> Who {
        self.circles[&of].you
    }
    fn company(&self, of: AccountId) -> u64 {
        self.game.friends().unwrap().company_of(of).unwrap().0
    }
    fn owner(&self, item: ItemId) -> AccountId {
        self.game.jobs().ledger().holder(item).unwrap().owner
    }
    fn heron(&self) -> AccountId {
        company_account(self.company(ANN))
    }
    fn money(&self, of: AccountId) -> i64 {
        self.game.credits(of)
    }
    fn recruit(&mut self, who: AccountId, name: &str) {
        self.social(ANN, SocialAsk::Recruit(Whom::Named(name.into()))).unwrap();
        self.secs(1);
        let company = self.company(ANN);
        self.social(who, SocialAsk::AnswerCompany { company, yes: true }).unwrap();
        self.secs(1);
    }
    /// What the rank of Bob and Cat may do from now on.
    fn rights(&mut self, may: &[Right]) {
        let to = RankCard { name: "Tested".into(), may: may.to_vec(), daily: 1_000 };
        self.social(ANN, SocialAsk::EditRank { rank: Some(1), to }).unwrap();
    }
    fn home(&mut self, who: AccountId, aside: f64) {
        let _ = self.game.request(who, TxId(rand::random()), Action::LeaveSeat);
        self.game.move_person(who, tl_sim::scene()[0].out(DVec3::new(18.0 + aside, 0.0, 3.0), DQuat::IDENTITY));
    }
    fn on_oru(&mut self, who: AccountId, spot: DVec3, aside: f64) {
        let up = spot.normalize();
        let _ = self.game.request(who, TxId(rand::random()), Action::LeaveSeat);
        self.game.move_person(who, Pose { frame: FrameId::Body(body::ORU), pos: spot + DVec3::Y.cross(up).normalize() * aside, rot: DQuat::from_rotation_arc(DVec3::Y, up) });
    }
    /// A ship that Ann buys and gives to the company.
    fn given(&mut self, tx: u128, model: &str) -> ItemId {
        self.act_as(ANN, tx, Action::Deal(DealAsk::BuyShip { model: model.into(), at_most: 900_000 })).unwrap();
        let ship = tl_jobs::ship_id(TxId(tx));
        self.social(ANN, SocialAsk::War(WarAsk::GiveShip(ship))).unwrap();
        self.secs(1);
        ship
    }
    fn fleet(&mut self, who: AccountId) -> Vec<ShipCard> {
        self.ships(who, ShipAsk::List).unwrap();
        self.fleets[&who].clone()
    }
    fn fleet_card(&mut self, who: AccountId, ship: ItemId) -> Option<ShipCard> {
        self.fleet(who).into_iter().find(|c| c.ship == ship)
    }
    /// The company's page, as this member sees it.
    fn page(&mut self, who: AccountId) -> CompanyCard {
        self.secs(1);
        self.social(who, SocialAsk::ShowCompany).unwrap();
        self.secs(1);
        self.cards[&who].clone()
    }
    fn on_page(&mut self, who: AccountId, ship: ItemId) -> HangarShip {
        self.page(who).ships.into_iter().find(|s| s.ship == ship).unwrap()
    }
    fn call(&mut self, who: AccountId, ship: ItemId) -> Result<(), Refusal> {
        self.ships(who, ShipAsk::Call { ship, at_most: 1_000_000 })
    }
    /// Calls a ship and waits until it stands here.
    fn fetch(&mut self, who: AccountId, ship: ItemId) {
        self.landed.clear();
        self.call(who, ship).unwrap();
        for _ in 0..240 {
            if self.landed.iter().any(|l| l.0 == who) {
                self.secs(3);
                return;
            }
            self.secs(1);
        }
        panic!("it never came: {:?}", self.fleet_card(who, ship));
    }
    fn board(&mut self, who: AccountId, ship: ItemId) -> EntityId {
        let (id, _) = self.game.ship(ship).unwrap();
        let model = self.game.jobs().ships_of(self.owner(ship)).into_iter().find(|s| s.0 == ship).unwrap().1;
        let seat = tl_sim::cabin::cabin(&model).unwrap().seat(PILOT).unwrap().pos;
        self.game.move_person(who, Pose { frame: FrameId::Interior(id), pos: seat, rot: DQuat::IDENTITY });
        id
    }
    fn sit(&mut self, who: AccountId, ship: ItemId) -> Result<(), Refusal> {
        let target = self.board(who, ship);
        self.act(who, Action::Interact { target, point: PILOT.into() })
    }
    fn bases(&self) -> Vec<(u64, Owner)> {
        self.game.making().unwrap().homes().unwrap().bases().bases().map(|(id, b)| (id, b.owner)).collect()
    }
    fn claim(&mut self, who: AccountId, tx: u128) -> Result<(), Refusal> {
        self.act_as(who, tx, Action::Make(MakeAsk::Claim { name: "Lamp House".into(), heading: 0.0, company: true }))
    }

    /// Runs `ask` as an outsider and as Bob with every right but this one, which must both fail and change
    /// nothing, and then as Bob with this right alone.
    fn only(&mut self, right: Right, what: &str, ask: impl Fn(&mut Play, AccountId) -> Result<(), Refusal>) {
        self.only_by(right, what, ask, BOB);
    }
    fn only_by(&mut self, right: Right, what: &str, ask: impl Fn(&mut Play, AccountId) -> Result<(), Refusal>, bob: AccountId) {
        let others: Vec<_> = RIGHTS.into_iter().filter(|r| *r != right).collect();
        self.rights(&RIGHTS);
        assert!(ask(self, FAY).is_err(), "{what}: somebody in no company did it");
        // Eve may do it in her own company, and not in this one.
        let all = |p: &Play| {
            let (id, heron) = (p.company(ANN), p.heron());
            (format!("{:?}", p.game.friends().unwrap().company(id)), p.money(heron), p.game.jobs().ships_of(heron), p.bases().into_iter().filter(|b| b.1 == Owner::Company(id)).count())
        };
        let before = all(self);
        let _ = ask(self, EVE);
        assert_eq!(all(self), before, "{what}: the head of another company did it");
        self.rights(&others);
        assert_eq!(ask(self, bob), Err(Refusal::NotAllowed), "{what}: every right but {right:?}");
        self.rights(&[right]);
        assert_eq!(ask(self, bob), Ok(()), "{what}: {right:?} is enough");
        self.secs(1);
    }
}

/// The table: every request about people, money and names that a right opens.
#[test]
fn each_right_opens_its_own_requests_and_no_others() {
    let mut p = heron();
    let (ann, bob, cat, dan) = (p.who(ANN), p.who(BOB), p.who(CAT), p.who(DAN));
    let fay = p.who(FAY);
    let low = |name: &str| RankCard { name: name.into(), may: vec![], daily: 0 };
    let heron = p.heron();

    p.only(Right::Ranks, "editing a rank", |p, w| p.social(w, SocialAsk::EditRank { rank: Some(2), to: low("Hand") }));
    p.only(Right::Ranks, "adding a rank", |p, w| p.social(w, SocialAsk::EditRank { rank: None, to: low("New") }));
    p.only(Right::Ranks, "moving somebody", |p, w| p.social(w, SocialAsk::SetRank { who: dan, rank: 2 }));
    let (bank, had) = (p.money(heron), p.money(BOB));
    p.only(Right::Spend, "taking money", |p, w| p.social(w, SocialAsk::PayOut { to: bob, amount: 100 }));
    // Eve's own company pays him as well.
    assert_eq!((p.money(heron), p.money(BOB)), (bank - 100, had + 200), "once, and only by the right rank");
    p.only(Right::Spend, "paying somebody", |p, w| p.social(w, SocialAsk::PayOut { to: dan, amount: 100 }));
    p.only(Right::Paint, "choosing the paint", |p, w| p.social(w, SocialAsk::SetPaint(Some("amber_bands".into()))));
    assert_eq!(p.page(DAN).paint.as_deref(), Some("amber_bands"), "everyone sees it");
    p.only(Right::Paint, "taking it off", |p, w| p.social(w, SocialAsk::SetPaint(None)));
    assert_eq!(p.page(DAN).paint, None);

    // Nobody acts on somebody of their own rank or above, with every right there is.
    p.rights(&RIGHTS);
    for (whom, name) in [(cat, "an equal"), (ann, "the head"), (bob, "themselves")] {
        assert_eq!(p.social(BOB, SocialAsk::Dismiss(whom)), Err(Refusal::NotAllowed), "dismissing {name}");
        for rank in [0, 1, 2] {
            assert!(p.social(BOB, SocialAsk::SetRank { who: whom, rank }).is_err(), "moving {name} to {rank}");
        }
    }
    for rank in [0, 1] {
        assert_eq!(p.social(BOB, SocialAsk::EditRank { rank: Some(rank), to: low("Mine") }), Err(Refusal::NotAllowed), "editing rank {rank}");
        assert!(p.social(BOB, SocialAsk::SetRank { who: dan, rank }).is_err(), "raising somebody to {rank}");
    }
    assert_eq!(p.social(BOB, SocialAsk::Disband), Err(Refusal::NotAllowed), "only the head ends it");
    // Nor do they give what they do not have themselves.
    p.rights(&[Right::Ranks]);
    let more = RankCard { name: "Hand".into(), may: vec![Right::Spend], daily: 1 };
    assert_eq!(p.social(BOB, SocialAsk::EditRank { rank: Some(2), to: more }), Err(Refusal::NotAllowed));

    p.only(Right::Dismiss, "sending somebody away", |p, w| p.social(w, SocialAsk::Dismiss(dan)));
    assert!(p.game.friends().unwrap().company_of(DAN).is_none());
    // Inviting: an outsider with a company of their own invites to that one, so they are not in this row.
    p.rights(&RIGHTS.into_iter().filter(|r| *r != Right::Invite).collect::<Vec<_>>());
    assert_eq!(p.social(BOB, SocialAsk::Recruit(Whom::Known(fay))), Err(Refusal::NotAllowed));
    assert_eq!(p.social(BOB, SocialAsk::Recruit(Whom::Named("Fay".into()))), Err(Refusal::NotAllowed));
    p.rights(&[Right::Invite]);
    p.social(BOB, SocialAsk::Recruit(Whom::Named("Fay".into()))).unwrap();
    p.secs(1);
    assert_eq!(p.circles[&FAY].offers.len(), 1);
}

#[test]
fn only_the_war_right_speaks_for_the_company_in_a_war() {
    let mut p = heron();
    let night = p.company(EVE);
    let terms = || WarTerms { goal: WarGoal::SinkCargo, hours: 48, allies: 1, yours: WarStake::default(), theirs: WarStake::default() };
    let war = |p: &Play| p.game.friends().unwrap().wars().next().map(|w| w.0);
    let ask = |p: &mut Play, w, a| p.social(w, SocialAsk::War(a));
    p.only(Right::War, "offering a war", |p, w| ask(p, w, WarAsk::Offer { against: night, terms: terms() }));
    let id = war(&p).unwrap();
    // Eve is the other side here, so the outsiders are only those of no company.
    let others: Vec<_> = RIGHTS.into_iter().filter(|r| *r != Right::War).collect();
    let step = |p: &mut Play, what: &str, a: WarAsk| {
        assert!(ask(p, FAY, a.clone()).is_err(), "{what}: an outsider");
        p.rights(&others);
        assert_eq!(ask(p, BOB, a.clone()), Err(Refusal::NotAllowed), "{what}");
        p.rights(&[Right::War]);
        assert_eq!(ask(p, BOB, a), Ok(()), "{what}");
        p.secs(1);
    };
    ask(&mut p, EVE, WarAsk::Change { war: id, terms: WarTerms { hours: 24, ..terms() } }).unwrap();
    step(&mut p, "asking for other terms", WarAsk::Change { war: id, terms: terms() });
    ask(&mut p, EVE, WarAsk::Change { war: id, terms: WarTerms { hours: 24, ..terms() } }).unwrap();
    step(&mut p, "saying no", WarAsk::Refuse { war: id });
    assert_eq!(war(&p), None);
}

/// A ship of the company: called, flown, put away and taken out.
#[test]
fn a_company_ship_is_used_by_those_who_may_and_stays_the_companys() {
    let mut p = heron();
    let ship = p.given(900, "wren");
    let heron = p.heron();
    assert_eq!(p.owner(ship), heron);
    p.rights(&RIGHTS.into_iter().filter(|r| *r != Right::Use).collect::<Vec<_>>());
    assert_eq!(p.fleet_card(BOB, ship), None, "not on the list of somebody who may not fly it");
    assert!(p.fleet_card(EVE, ship).is_none() && p.fleet_card(FAY, ship).is_none());
    for w in [BOB, EVE, FAY] {
        assert_eq!(p.call(w, ship), Err(Refusal::Gone));
    }
    assert_eq!(p.page(DAN).ships.len(), 1, "all its people see it on the page");

    p.rights(&[Right::Use]);
    let card = p.fleet_card(BOB, ship).unwrap();
    assert_eq!(card.company, Some(CompanyShip { name: "Heron".into(), yours: false, user: None, put_away: false }));
    let (bank, had) = (p.money(heron), p.money(BOB));
    let Call::Can { fee, .. } = card.call else { panic!("{card:?}") };
    p.fetch(BOB, ship);
    assert_eq!((p.money(heron), p.money(BOB)), (bank, had - fee), "whoever calls it pays");
    assert_eq!(p.owner(ship), heron);

    // It is Bob's to use until he is done.
    assert!(p.fleet_card(BOB, ship).unwrap().company.unwrap().yours);
    let cats = p.fleet_card(CAT, ship).unwrap();
    assert_eq!((cats.call, cats.company.unwrap().user.as_deref()), (Call::Not(NoCall::InUse), Some("Bob")));
    assert_eq!(p.call(CAT, ship), Err(Refusal::Busy));
    assert_eq!(p.ships(CAT, ShipAsk::PutAway { ship }), Err(Refusal::Busy));
    let seen = p.on_page(DAN, ship);
    assert_eq!((seen.used, seen.user.as_deref(), seen.at), (true, Some("Bob"), Some(ShipAt::Pad { station: body::CORRIN })));

    // At the controls.
    for w in [EVE, FAY, DAN] {
        assert_eq!(p.sit(w, ship), Err(Refusal::NotAllowed), "{w:?}");
        p.home(w, 1.0);
    }
    p.sit(BOB, ship).unwrap();
    p.game.ship_mut(ship).unwrap().fuel *= 0.5;
    let fuel = p.game.ship(ship).unwrap().1.fuel;
    let id = p.game.ship(ship).unwrap().0;
    p.game.combat_mut().unwrap().systems_mut(id).unwrap().hull *= 0.8;
    assert_eq!(p.ships(BOB, ShipAsk::PutAway { ship }), Err(Refusal::Busy), "not with him in it");
    p.home(BOB, 0.0);
    p.secs(1);
    let tx = 555;
    p.act_as(BOB, tx, Action::Ships(ShipAsk::PutAway { ship })).unwrap();
    assert!(p.act_as(BOB, tx, Action::Ships(ShipAsk::PutAway { ship })).is_err(), "it is away already");
    let seen = p.on_page(DAN, ship);
    assert_eq!((seen.used, seen.at), (false, Some(ShipAt::Store { station: body::CORRIN })));

    // The next one finds it as he left it, also after a crash.
    p.game.save();
    let mut p = p.crash();
    p.fetch(CAT, ship);
    let now = p.game.ship(ship).unwrap().1;
    assert!((now.hull - 0.8).abs() < 0.02 && (now.fuel - fuel).abs() < fuel * 0.02, "hull {} fuel {} of {fuel}", now.hull, now.fuel);
    assert_eq!(p.owner(ship), heron);
}

#[test]
fn only_the_remove_right_takes_a_ship_out_and_anyone_in_it_may_give_one() {
    let mut p = heron();
    let ship = p.given(900, "wren");
    let heron = p.heron();
    // The lowest rank gives one too. It is given once, however often it is asked.
    p.act_as(DAN, 901, Action::Deal(DealAsk::BuyShip { model: "wren".into(), at_most: 900_000 })).unwrap();
    let dans = tl_jobs::ship_id(TxId(901));
    let give = Action::Social(SocialAsk::War(WarAsk::GiveShip(dans)));
    p.act_as(DAN, 41, give.clone()).unwrap();
    p.act_as(DAN, 41, give).unwrap();
    p.secs(1);
    assert_eq!(p.owner(dans), heron);
    assert_eq!(p.page(DAN).ships.len(), 2);
    assert!(p.game.ship(dans).is_some(), "it can be called");

    // Not while somebody uses it.
    p.rights(&[Right::Use]);
    p.fetch(CAT, ship);
    p.rights(&[Right::Use, Right::Remove]);
    let take = |ship| SocialAsk::War(WarAsk::TakeShip(ship));
    assert_eq!(p.social(BOB, take(ship)), Err(Refusal::Busy));
    p.ships(CAT, ShipAsk::PutAway { ship }).unwrap();

    p.only(Right::Remove, "taking a ship", |p, w| p.social(w, take(ship)));
    assert_eq!(p.owner(ship), BOB);
    assert!(p.fleet_card(CAT, ship).is_none());
    p.rights(&[Right::Remove]);
    let again = Action::Social(take(dans));
    p.act_as(BOB, 42, again.clone()).unwrap();
    assert!(p.game.ship(dans).is_none(), "gone at once, before anybody else can call it");
    p.act_as(BOB, 42, again.clone()).unwrap();
    p.game.save();
    let mut p = p.crash();
    p.act_as(BOB, 42, again).unwrap();
    assert_eq!(p.game.jobs().ledger().holder(dans), Some(&Holder::new(BOB, Place::Store("ships".into()))));
    assert!(p.page(ANN).ships.is_empty());
}

/// Each request that moves money or property, sent twice, and a third time after a crash.
#[test]
fn a_repeated_request_moves_money_and_property_once() {
    let mut p = heron();
    p.rights(&[Right::Spend, Right::Station]);
    let spot = oru();
    p.on_oru(BOB, spot, 0.0);
    p.secs(1);
    let (bob, heron) = (p.who(BOB), p.heron());
    let asks = [
        (BOB, 1_001, Action::Social(SocialAsk::PayIn(700))),
        (BOB, 1_002, Action::Social(SocialAsk::PayOut { to: bob, amount: 300 })),
        (BOB, 1_003, Action::Make(MakeAsk::Claim { name: "Lamp House".into(), heading: 0.0, company: true })),
        (BOB, 1_004, Action::Make(MakeAsk::Abandon)),
        (ANN, 1_005, Action::Social(SocialAsk::Disband)),
    ];
    for (who, tx, a) in asks {
        let all = |p: &Play| (p.money(heron), p.money(ANN), p.money(BOB), p.bases());
        let before = all(&p);
        p.act_as(who, tx, a.clone()).unwrap();
        let once = all(&p);
        assert_ne!(once, before, "{a:?}");
        p.act_as(who, tx, a.clone()).unwrap();
        assert_eq!(all(&p), once, "{a:?} twice");
        p.game.save();
        p = p.crash();
        p.on_oru(BOB, spot, 0.0);
        p.secs(1);
        let _ = p.act_as(who, tx, a.clone());
        assert_eq!(all(&p), once, "{a:?} after a crash");
    }
}

/// Killed at many moments on the way, it is one ship, the company's, and paid for at most once.
#[test]
fn a_crash_while_a_company_ship_is_called_loses_and_doubles_nothing() {
    let mut p = heron();
    p.rights(&[Right::Use]);
    let ship = p.given(900, "wren");
    p.game.save();
    for (n, wait) in [0, 20, 39, 41, 45, 60, 100].into_iter().enumerate() {
        // It stands at Vantry, and the rest is as it was after the last crash.
        p.game.take_out_of_store(ship);
        let s = p.game.ship_mut(ship).unwrap();
        (s.pose, s.vel) = (tl_sim::berths(body::VANTRY)[0], Default::default());
        p.secs(3);
        p.game.save();
        let had = p.money(BOB);
        let Call::Can { fee, .. } = p.fleet_card(BOB, ship).unwrap().call else { panic!("after crash {n}: {:?}", p.fleet_card(BOB, ship)) };
        assert!(fee > 0, "{:?}", p.fleet_card(BOB, ship));
        p.call(BOB, ship).unwrap();
        p.call(BOB, ship).unwrap();
        p.secs(wait);
        p = p.crash();
        assert_eq!(p.owner(ship), p.heron());
        assert!(p.money(BOB) == had || p.money(BOB) == had - fee, "{wait} s: {had} to {}", p.money(BOB));
        assert_eq!(p.page(ANN).ships.iter().filter(|s| s.ship == ship && s.at.is_some()).count(), 1);
    }
}

#[test]
fn somebody_sent_away_in_the_air_has_to_land_and_is_then_towed_in() {
    let mut p = heron();
    let ship = p.given(900, "wren");
    p.rights(&[Right::Use]);
    p.fetch(BOB, ship);
    p.sit(BOB, ship).unwrap();
    p.game.ship_mut(ship).unwrap().pose.pos += DVec3::Y * 3_000.0;
    p.secs(2);
    assert!(!p.game.ship(ship).unwrap().1.on_ground());
    let bob = p.who(BOB);
    p.social(ANN, SocialAsk::Dismiss(bob)).unwrap();
    p.secs(2);
    assert_eq!(p.loans, [(BOB, LoanNews::Over { owner: "Heron".into(), minutes: 10 })]);
    assert_eq!(p.call(CAT, ship), Err(Refusal::Busy), "nobody else gets it from under him");
    let (had, bank) = (p.money(BOB), p.money(p.heron()));
    p.skip(LAND_BY);
    p.secs(3);
    assert!(p.game.ship(ship).unwrap().1.on_ground());
    assert!(p.loans.contains(&(BOB, LoanNews::Towed { owner: "Heron".into(), yours: false })));
    assert!(p.loans.contains(&(ANN, LoanNews::Towed { owner: "Heron".into(), yours: true })));
    assert!(p.money(BOB) < had && p.money(p.heron()) == bank, "who kept it pays");
    assert_eq!(p.sit(BOB, ship), Err(Refusal::NotAllowed));
    p.home(BOB, 0.0);
    p.secs(2);
    assert!(p.on_page(ANN, ship).user.is_none(), "and it is free again");
    assert_eq!(p.owner(ship), p.heron());
}

/// Called by somebody who loses the right before it comes: it does not come, and nothing is paid.
#[test]
fn a_call_ends_with_the_right_to_it() {
    let mut p = heron();
    let ship = p.given(900, "wren");
    p.rights(&[Right::Use]);
    let had = p.money(BOB);
    p.call(BOB, ship).unwrap();
    p.rights(&[]);
    p.secs(120);
    assert!(p.landed.is_empty() && p.money(BOB) == had);
    p.rights(&[Right::Use]);
    p.fetch(CAT, ship);
}

#[test]
fn a_ship_at_stake_cannot_be_called() {
    let mut p = heron();
    let ship = p.given(900, "wren");
    p.rights(&[Right::Use, Right::Remove]);
    let (heron, night) = (p.company(ANN), p.company(EVE));
    let terms = WarTerms { goal: WarGoal::SinkCargo, hours: 48, allies: 0, yours: WarStake { credits: 0, ships: vec![ship] }, theirs: WarStake::default() };
    p.social(ANN, SocialAsk::War(WarAsk::Offer { against: night, terms })).unwrap();
    p.secs(1);
    let (war, w) = p.game.friends().unwrap().wars().next().map(|(id, w)| (id, w.clone())).unwrap();
    let _ = (w, heron);
    let theirs = WarTerms { goal: WarGoal::SinkCargo, hours: 48, allies: 0, yours: WarStake::default(), theirs: WarStake { credits: 0, ships: vec![ship] } };
    p.social(EVE, SocialAsk::War(WarAsk::Sign { war, terms: theirs })).unwrap();
    p.secs(1);
    assert!(p.fleet_card(BOB, ship).is_none());
    assert_eq!(p.call(BOB, ship), Err(Refusal::Gone));
    assert_eq!(p.social(BOB, SocialAsk::War(WarAsk::TakeShip(ship))), Err(Refusal::Busy));
    assert_eq!(p.on_page(DAN, ship).at, None, "the page says that it is nowhere");
    // Night wins it, and its people can call it.
    p.social(ANN, SocialAsk::War(WarAsk::GiveUp { war })).unwrap();
    p.secs(2);
    assert_eq!(p.owner(ship), company_account(night));
    assert!(p.fleet_card(BOB, ship).is_none());
    p.fetch(EVE, ship);
}

/// Crates that somebody left aboard are put down for them, and do not go with the next one.
#[test]
fn what_others_left_in_a_company_ship_stays_theirs() {
    let mut p = heron();
    let ship = p.given(900, "wren");
    p.rights(&[Right::Use]);
    p.fetch(BOB, ship);
    let tx = TxId(77_000);
    p.game.request(BOB, tx, Action::Deal(DealAsk::Buy { good: "tea_and_coffee".into(), crates: 1, at_most: 100_000, aboard: false })).unwrap();
    let tea = p.game.jobs().ledger().items().find(|(i, h)| h.owner == BOB && matches!(p.game.jobs().item(*i).map(|i| &i.kind), Some(tl_jobs::ItemKind::Crate { good, .. }) if good.contains("tea"))).unwrap().0;
    let at = p.game.jobs().ledger().holder(tea).unwrap().clone();
    p.game.give(TxId(77_001), &Entry::item(at, Holder::new(BOB, Place::Ship(ship)), tea));
    p.ships(BOB, ShipAsk::PutAway { ship }).unwrap();
    assert_eq!(p.fleet_card(CAT, ship).unwrap().crates, 0, "she is not told of his crates as hers");
    p.fetch(CAT, ship);
    let tea_at = p.game.jobs().ledger().holder(tea).unwrap();
    assert!(tea_at.owner == BOB && matches!(tea_at.place, Place::Site(_)), "{tea_at:?}");
}

/// Dan is new and learns from Bob, and both are in the company. Cat teaches nobody.
#[test]
fn a_mentor_gets_nothing_out_of_their_students_company() {
    let mut p = heron_with(&[DAN]);
    let ship = p.given(900, "wren");
    p.rights(&RIGHTS);
    p.social(DAN, SocialAsk::AskMentor(true)).unwrap();
    p.social(BOB, SocialAsk::Teach(true)).unwrap();
    let first = p.game.jobs().player(DAN).unwrap().first_ship;
    let cabin = tl_sim::cabin::cabin("tern").unwrap();
    let spare = cabin.seats.iter().find(|s| s.name != PILOT).unwrap();
    let id = p.board(DAN, first);
    p.game.move_person(BOB, Pose { frame: FrameId::Interior(id), pos: spare.pos, rot: DQuat::IDENTITY });
    p.act(BOB, Action::Interact { target: id, point: spare.name.clone() }).unwrap();
    p.secs(2);
    assert!(!p.game.friends().unwrap().may_take(BOB, DAN, p.now), "the lesson has begun");
    p.home(BOB, 0.0);
    p.home(DAN, 1.0);
    p.secs(1);

    let bob = p.who(BOB);
    let before = (p.money(p.heron()), p.money(BOB));
    for (what, a) in [("money", SocialAsk::PayOut { to: bob, amount: 10 }), ("the ship", SocialAsk::War(WarAsk::TakeShip(ship)))] {
        assert_eq!(p.social(BOB, a), Err(Refusal::NotAllowed), "{what}");
    }
    assert_eq!(p.call(BOB, ship), Err(Refusal::Gone), "nor the use of a ship that Dan may have paid for");
    assert_eq!(p.social(DAN, SocialAsk::PayIn(10)), Err(Refusal::NotAllowed), "and Dan puts nothing in");
    assert_eq!((p.money(p.heron()), p.money(BOB)), before);
    assert_eq!(p.owner(ship), p.heron());
    p.fetch(CAT, ship);
    p.ships(CAT, ShipAsk::PutAway { ship }).unwrap();

    // A base of the company is Bob's to look at and no more.
    let spot = oru();
    for (w, x) in [(CAT, 0.0), (BOB, 1.0)] {
        p.on_oru(w, spot, x);
    }
    p.claim(CAT, 600).unwrap();
    assert_eq!(p.make(BOB, MakeAsk::Abandon), Err(Refusal::NotAllowed));
    assert_eq!(p.make(BOB, MakeAsk::Pack { crate_of: "copper_wire".into(), aboard: false }), Err(Refusal::NotAllowed));
    p.social(BOB, SocialAsk::EndLesson).unwrap();
    assert_eq!(p.call(BOB, ship), Err(Refusal::Gone), "nor in the week after");
    p.skip(8 * DAY);
    p.home(BOB, 0.0);
    p.secs(1);
    p.fetch(BOB, ship);
}

/// A base of the company, from the claim to the end.
#[test]
fn a_company_base_is_claimed_run_and_given_up_by_rank() {
    let mut p = heron();
    let spot = oru();
    let all = [(ANN, 0.0), (BOB, 1.0), (CAT, 2.0), (DAN, -1.0), (EVE, -2.0), (FAY, -3.0)];
    all.into_iter().for_each(|(w, x)| p.on_oru(w, spot, x));
    p.secs(1);
    let company = p.company(ANN);
    let (bank, had) = (p.money(p.heron()), p.money(BOB));
    // Eve could claim for her own company, so the outsider is Fay.
    assert!(p.claim(FAY, 600).is_err());
    p.rights(&RIGHTS.into_iter().filter(|r| *r != Right::Station).collect::<Vec<_>>());
    p.make(BOB, MakeAsk::Survey { heading: 0.0, company: true }).unwrap();
    assert_eq!(p.surveys[&BOB].why_not, Some(NoClaim::Rank));
    assert_eq!(p.claim(BOB, 601), Err(Refusal::NotAllowed));
    p.rights(&[Right::Station]);
    p.make(BOB, MakeAsk::Survey { heading: 0.0, company: true }).unwrap();
    let fee = p.surveys[&BOB].fee;
    assert!(p.surveys[&BOB].fit && fee > 0);
    p.claim(BOB, 602).unwrap();
    p.claim(BOB, 602).unwrap();
    assert_eq!(p.bases().iter().map(|b| b.1).collect::<Vec<_>>(), [Owner::Company(company)], "one, and the company's");
    assert_eq!((p.money(p.heron()), p.money(BOB)), (bank, had - fee), "whoever claims it pays, once");
    let base = p.bases()[0].0;

    // Everyone in it has the run of the place. Work, goods and building go by rank.
    let may = |p: &Play, w: AccountId| {
        use tl_bases::{By, Need};
        let b = p.game.making().unwrap().homes().unwrap().bases();
        let by = By { who: w, social: p.game.friends() };
        (b.friend(base, by), [Need::Use, Need::Take, Need::Build, Need::Own].map(|n| b.may(base, by, n)))
    };
    for (rights, want) in [(vec![], [false; 4]), (vec![Right::Use], [true, false, false, false]), (vec![Right::Remove], [false, true, false, false]), (vec![Right::Station], [false, false, true, true])] {
        p.rights(&rights);
        assert_eq!(may(&p, BOB), (true, want), "{rights:?}");
    }
    assert_eq!(may(&p, EVE), (false, [false; 4]));
    assert_eq!(may(&p, FAY), (false, [false; 4]));

    p.only(Right::Station, "naming the station", |p, w| p.social(w, SocialAsk::SetStation(Some(base))));
    assert!(p.page(DAN).bases[0].station);
    assert_eq!(p.social(BOB, SocialAsk::SetStation(Some(base + 1))), Err(Refusal::Gone), "a base it does not have");
    p.only(Right::Station, "naming none", |p, w| p.social(w, SocialAsk::SetStation(None)));
    assert!(!p.page(DAN).bases[0].station);
    p.only(Right::Station, "renaming it", |p, w| p.make(w, MakeAsk::Rename { name: "Lamp Row".into() }));
    assert_eq!(p.page(DAN).bases[0].name, "Lamp Row");
    p.only(Right::Station, "claiming more ground", |p, w| p.make(w, MakeAsk::Extend { x: 1, z: 0 }));
    assert_eq!(p.social(ANN, SocialAsk::Disband), Err(Refusal::Busy), "not while it has a base");

    // Saved, it is still theirs after a crash, and whoever has left is out of it.
    p.game.save();
    let mut p = p.crash();
    all.into_iter().for_each(|(w, x)| p.on_oru(w, spot, x));
    p.secs(1);
    assert_eq!(p.bases(), [(base, Owner::Company(company))]);
    let cat = p.who(CAT);
    p.rights(&RIGHTS);
    p.social(ANN, SocialAsk::Dismiss(cat)).unwrap();
    assert_eq!(may(&p, CAT), (false, [false; 4]));
    assert_eq!(p.make(CAT, MakeAsk::Rename { name: "Mine".into() }), Err(Refusal::NotAllowed));

    p.only(Right::Station, "giving it up", |p, w| p.make(w, MakeAsk::Abandon));
    assert!(p.bases().is_empty() && p.page(DAN).bases.is_empty());
    let (bank, had) = (p.money(p.heron()), p.money(ANN));
    p.act_as(ANN, 603, Action::Social(SocialAsk::Disband)).unwrap();
    p.act_as(ANN, 603, Action::Social(SocialAsk::Disband)).unwrap();
    assert_eq!(p.money(ANN), had + bank);
}

/// Ann is in the first copy of the world, Bob in the second.
#[test]
fn from_another_copy_of_the_world_the_page_works_and_the_ships_wait() {
    const LIMITS: Limits = Limits { players: 3, spare: 1, strangers: 1, over: 1, keep: 300 };
    type Two = Cluster<Behind<MemoryStorage>>;
    let disks = [MemoryStorage::new(), MemoryStorage::new()];
    let start = || {
        let mut c: Two = Cluster::new(disks.iter().map(|d| world(Behind::new(d.clone()).unwrap(), T0)).collect(), LIMITS);
        c.set_now(T0);
        for (n, (who, name)) in [(ANN, "Ann"), (EVE, "Eve"), (BOB, "Bob")].into_iter().enumerate() {
            assert_eq!(c.join(who, name, &Strangers), Ok(ShardId(n as u32 / 2)));
        }
        c
    };
    let run = |c: &mut Two, n: u64| {
        for t in 1..=n {
            c.set_now(T0 + t);
            (0..30).for_each(|_| c.step(|_, _| Control::None));
        }
        c.take_out()
    };
    let mut c = start();
    run(&mut c, 1);
    c.save();
    drop(c);
    disks.iter().for_each(|d| settle(d, &[]));
    let mut c = start();
    c.game_mut(ShardId(0)).unwrap().give(TxId(5), &Entry::credits(Holder::wallet(MINT), Holder::wallet(ANN), 900_000));
    let ask = |c: &mut Two, who, tx: u128, a| c.request(who, TxId(tx), a);
    let social = |c: &mut Two, who, a| ask(c, who, rand::random(), Action::Social(a));
    social(&mut c, ANN, SocialAsk::Found { name: "Heron".into(), tag: "HER".into() }).unwrap();
    social(&mut c, ANN, SocialAsk::Recruit(Whom::Named("Bob".into()))).unwrap();
    let company = c.game(ShardId(0)).unwrap().friends().unwrap().company_of(ANN).unwrap().0;
    social(&mut c, BOB, SocialAsk::AnswerCompany { company, yes: true }).unwrap();
    let to = RankCard { name: "All".into(), may: RIGHTS.to_vec(), daily: 500 };
    social(&mut c, ANN, SocialAsk::EditRank { rank: Some(1), to }).unwrap();
    ask(&mut c, ANN, 900, Action::Deal(DealAsk::BuyShip { model: "wren".into(), at_most: 900_000 })).unwrap();
    let ship = tl_jobs::ship_id(TxId(900));
    social(&mut c, ANN, SocialAsk::War(WarAsk::GiveShip(ship))).unwrap();
    run(&mut c, 2);

    // Bob sees the ship on the page, which says that it is elsewhere.
    social(&mut c, BOB, SocialAsk::ShowCompany).unwrap();
    let heard = run(&mut c, 2);
    let card = heard.into_iter().rev().find_map(|(a, m)| match m { ToClient::Event(GameEvent::Social(SocialNews::Company(Some(x)))) if a == BOB => Some(x), _ => None }).unwrap();
    assert!(!card.here && card.ships.len() == 1);
    // The paint is the company's wherever he is.
    social(&mut c, BOB, SocialAsk::SetPaint(Some("amber_bands".into()))).unwrap();
    assert_eq!(c.game(ShardId(0)).unwrap().friends().unwrap().company(company).unwrap().paint.as_deref(), Some("amber_bands"));
    // He can neither call nor take it, and his company claims no ground there.
    assert!(ask(&mut c, BOB, 1, Action::Ships(ShipAsk::Call { ship, at_most: 1_000_000 })).is_err());
    assert!(social(&mut c, BOB, SocialAsk::War(WarAsk::TakeShip(ship))).is_err());
    let g = c.game_mut(ShardId(1)).unwrap();
    let spot = oru();
    g.move_person(BOB, Pose { frame: FrameId::Body(body::ORU), pos: spot, rot: DQuat::from_rotation_arc(DVec3::Y, spot.normalize()) });
    assert_eq!(ask(&mut c, BOB, 2, Action::Make(MakeAsk::Claim { name: "Far".into(), heading: 0.0, company: true })), Err(Refusal::TooFar));
    let holder = c.game(ShardId(0)).unwrap().jobs().ledger().holder(ship).cloned().unwrap();
    assert_eq!(holder.owner, company_account(company));
}
