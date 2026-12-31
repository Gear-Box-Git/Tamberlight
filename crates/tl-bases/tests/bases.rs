use std::collections::{BTreeMap, BTreeSet};
use std::sync::OnceLock;
use tl_bases::*;
use tl_core::{AccountId, ItemId, TxId};
use tl_craft::Crafts;
use tl_ledger::{Asset, Batch, Entry, Fault as Bad, Holder, Ledger, MemoryStorage, Outcome, Place};
use tl_market::world as mint;
use tl_world::belt::Belt;
use tl_world::{body, World};

const ANN: AccountId = AccountId(100);
const BOB: AccountId = AccountId(200);
const DAY: i64 = 1440;

fn the_world() -> &'static World {
    static W: OnceLock<World> = OnceLock::new();
    W.get_or_init(World::tamber)
}
fn the_belt() -> &'static Belt {
    static B: OnceLock<Belt> = OnceLock::new();
    B.get_or_init(|| Belt::grindstone(the_world()))
}
fn survey() -> &'static Survey<'static> {
    static S: OnceLock<Survey<'static>> = OnceLock::new();
    S.get_or_init(|| Survey { world: the_world(), belt: Some(the_belt()) })
}

struct Fixed(Sky);
impl Weather for Fixed {
    fn sky(&self, _: &Spot, _: i64) -> Sky {
        self.0
    }
}
const FAIR: Fixed = Fixed(Sky { wind: 700, sun: 500, storm: 0 });
const STILL: Fixed = Fixed(Sky { wind: 0, sun: 0, storm: 0 });
const STORM: Fixed = Fixed(Sky { wind: 1000, sun: 0, storm: 1000 });

/// The flattest of a few dozen places on a moon, so that tests about other things do not hang on
/// one hillside.
fn flat(on: u16) -> Spot {
    static F: OnceLock<BTreeMap<u16, Spot>> = OnceLock::new();
    F.get_or_init(|| {
        let r = Rules::standard();
        [body::ORU, body::SILL, body::HALE]
            .into_iter()
            .map(|b| {
                let spots = (0..60).map(|k| Spot::Moon { body: b, lat: -50.0 + f64::from(k % 10) * 10.0, lon: f64::from(k / 10) * 57.0 + 3.0, heading: 0.0 });
                let steep = |s: &Spot| {
                    let level = survey().level(s, r.base.plot_cells).unwrap();
                    survey().depths(s, level, (0, 0), r.base.plot_cells).unwrap().into_iter().fold(0.0, f64::max)
                };
                let open = spots.filter(|s| survey().to_places(s) > r.base.from_places);
                (b, open.map(|s| (steep(&s), s)).min_by(|a, b| a.0.total_cmp(&b.0)).unwrap().1)
            })
            .collect()
    })[&on]
}

struct Rig {
    l: Ledger<MemoryStorage>,
    c: Crafts,
    b: Bases,
    disk: MemoryStorage,
    tx: u128,
}

fn hold(who: AccountId) -> Holder {
    Holder::new(who, Place::Ship(ItemId(who.0)))
}
fn by(who: AccountId) -> By<'static> {
    By { who, social: None }
}
fn no<T: std::fmt::Debug>(r: Result<T, Fault>) -> BaseError {
    match r {
        Err(Fault::No(e)) => e,
        other => panic!("expected a refusal, got {other:?}"),
    }
}
fn at(x: i32, z: i32) -> Cell {
    Cell { x, z }
}

macro_rules! ask {
    ($r:expr, $now:expr, $sky:expr, $what:ident($($arg:expr),*)) => {{
        let tx = $r.tx();
        $r.b.$what(&mut $r.l, &mut $r.c, Ctx { tx, now: $now, survey: survey(), weather: &$sky }, $($arg),*)
    }};
}

impl Rig {
    fn new() -> Self {
        let disk = MemoryStorage::new();
        let mut l = Ledger::open(disk.clone()).unwrap();
        let c = Crafts::open(&mut l, tl_craft::Rules::standard()).unwrap();
        let b = Bases::open(&mut l, Rules::standard(), 7).unwrap();
        let mut r = Self { l, c, b, disk, tx: 0 };
        for who in [ANN, BOB] {
            let tx = r.tx();
            r.l.apply(tx, &Entry::credits(mint(), Holder::wallet(who), 1_000_000)).unwrap();
        }
        r
    }
    fn reopen(&mut self) {
        self.disk.restart();
        self.l = Ledger::open(self.disk.clone()).unwrap();
        self.c = Crafts::open(&mut self.l, tl_craft::Rules::standard()).unwrap();
        self.b = Bases::open(&mut self.l, Rules::standard(), 7).unwrap();
    }
    fn tx(&mut self) -> TxId {
        self.tx += 1;
        TxId(self.tx)
    }
    fn give(&mut self, to: &Holder, good: &str, kg: i64) {
        let tx = self.tx();
        self.l.apply(tx, &Entry::transfer(mint(), to.clone(), Asset::Bulk(good.into()), kg)).unwrap();
    }
    fn kg(&self, h: &Holder, good: &str) -> i64 {
        self.l.balance(h, &Asset::Bulk(good.into()))
    }
    /// Ann's base, at minute 0.
    fn base(&mut self, spot: Spot) -> u64 {
        let tx = self.tx();
        let ctx = Ctx { tx, now: 0, survey: survey(), weather: &FAIR };
        self.b.claim(&mut self.l, &mut self.c, ctx, by(ANN), Owner::Person(ANN), "Dust & Tea", spot).unwrap();
        Bases::id_of(tx)
    }
    /// Orders a module with goods Ann happens to have aboard.
    fn order(&mut self, id: u64, kind: &str, cell: Cell, now: i64) -> u32 {
        for (g, kg) in self.b.rules().modules[kind].levels[0].cost.clone() {
            self.give(&hold(ANN), &g, kg);
        }
        let module = self.b.base(id).unwrap().next;
        ask!(self, now, FAIR, place(by(ANN), id, kind, cell, 0, &hold(ANN))).unwrap();
        module
    }
    fn wait(&mut self, id: u64, now: i64, sky: &dyn Weather) {
        let ctx = Ctx { tx: TxId(0), now, survey: survey(), weather: sky };
        while self.b.pass(&mut self.l, &mut self.c, ctx, id).unwrap() {}
    }
    /// Every module in the list, finished, with rent paid far ahead. Returns the time.
    fn town(&mut self, id: u64, list: &[(&str, Cell)]) -> i64 {
        for (kind, cell) in list {
            self.order(id, kind, *cell, 0);
        }
        ask!(self, 0, FAIR, pay_rent(by(ANN), id, 50)).unwrap();
        let mut now = 0;
        while !self.b.base(id).unwrap().queue.is_empty() {
            now += 60;
            self.wait(id, now, &FAIR);
        }
        self.b.take_news();
        now
    }
}

#[test]
fn a_first_base_grows_from_a_tent() {
    let mut r = Rig::new();
    let money = r.l.credits(ANN);
    let id = r.base(flat(body::ORU));
    assert_eq!(money - r.l.credits(ANN), 5000);
    let tent = r.order(id, "tent", at(2, 2), 0);
    let wind = r.order(id, "wind_tower", at(6, 2), 0);
    let home = r.order(id, "living", at(4, 4), 0);
    let base = r.b.base(id).unwrap();
    assert_eq!((base.queue.len(), base.room(r.b.rules())), (3, 0));
    // Drones work while everyone is away, one thing after another.
    r.wait(id, 10, &FAIR);
    assert_eq!(r.b.base(id).unwrap().modules[&tent].level, 1);
    assert_eq!(r.b.base(id).unwrap().modules[&home].level, 0);
    r.wait(id, 400, &FAIR);
    let base = r.b.base(id).unwrap();
    assert!(base.queue.is_empty());
    assert!([tent, wind, home].iter().all(|m| base.modules[m].level == 1 && base.modules[m].running));
    let built = r.b.take_news().iter().filter(|(_, n)| matches!(n, News::Built { .. })).count();
    assert_eq!(built, 3);
    // The tent's corner touches nothing; put a store against the drum and a door appears.
    assert!(r.b.base(id).unwrap().links(r.b.rules()).is_empty());
    let shop = r.order(id, "store", at(5, 4), 400);
    r.wait(id, 600, &FAIR);
    let links = r.b.base(id).unwrap().links(r.b.rules());
    assert_eq!(links.len(), 1);
    assert_eq!((links[0].a, links[0].b, links[0].along_x), (home, shop, true));
    assert_eq!((links[0].x, links[0].z), (-15.0, -12.5));
    r.l.audit().unwrap();
}

#[test]
fn ground_is_checked() {
    let mut r = Rig::new();
    let id = r.base(flat(body::HALE));
    r.order(id, "store", at(3, 3), 0);
    let put = |r: &Rig, kind, cell, turn| r.b.fits(r.b.base(id).unwrap(), survey(), kind, cell, turn);
    assert_eq!(put(&r, "living", at(4, 5), 0), Err(BaseError::Taken));
    assert_eq!(put(&r, "living", at(5, 3), 0), Ok(()));
    assert_eq!(put(&r, "living", at(16, 3), 0), Err(BaseError::OffPlot));
    assert_eq!(put(&r, "living", at(-1, 3), 0), Err(BaseError::OffPlot));
    // Two across and four deep, until it is turned.
    assert_eq!(put(&r, "greenhouse", at(8, 14), 0), Err(BaseError::OffPlot));
    assert_eq!(put(&r, "greenhouse", at(8, 14), 1), Ok(()));
    assert_eq!(put(&r, "greenhouse", at(8, 14), 7), Err(BaseError::OffPlot));
    assert_eq!(put(&r, "living", at(i32::MAX, i32::MIN), 0), Err(BaseError::OffPlot));
    assert_eq!(put(&r, "palace", at(8, 8), 0), Err(BaseError::Unknown));

    let claim = |r: &mut Rig, who, spot| {
        let tx = r.tx();
        let ctx = Ctx { tx, now: 0, survey: survey(), weather: &FAIR };
        no(r.b.claim(&mut r.l, &mut r.c, ctx, by(who), Owner::Person(who), "Second", spot))
    };
    assert_eq!(claim(&mut r, ANN, flat(body::ORU)), BaseError::TooMany);
    assert_eq!(claim(&mut r, BOB, flat(body::HALE)), BaseError::TooNear);
    let moon = |body, lat, lon| Spot::Moon { body, lat, lon, heading: 0.0 };
    assert_eq!(claim(&mut r, BOB, moon(body::ONDRA, 0.0, 0.0)), BaseError::BadGround);
    assert_eq!(claim(&mut r, BOB, moon(999, 0.0, 0.0)), BaseError::BadGround);
    assert_eq!(claim(&mut r, BOB, moon(body::ORU, f64::NAN, 0.0)), BaseError::BadGround);
    assert_eq!(claim(&mut r, BOB, moon(body::ORU, 90.0, 0.0)), BaseError::BadGround);
    assert_eq!(claim(&mut r, BOB, Spot::Rock { id: 1, out: (0.0, 0.0, 1.0), heading: 0.0 }), BaseError::BadGround);
    let tl_world::data::Place::Ground { body: on, lat, lon, .. } = the_world().body(body::VANTRY).unwrap().place else { panic!() };
    assert_eq!(claim(&mut r, BOB, moon(on, lat, lon)), BaseError::TooNear);
    // Someone else's name on the claim.
    let tx = r.tx();
    let ctx = Ctx { tx, now: 0, survey: survey(), weather: &FAIR };
    assert_eq!(no(r.b.claim(&mut r.l, &mut r.c, ctx, by(BOB), Owner::Person(ANN), "Mine", flat(body::SILL))), BaseError::NotAllowed);
}

/// Players should not have to hunt for hours to find a plot.
#[test]
fn every_moon_has_plenty_of_room() {
    let r = Rules::standard();
    for on in [body::ORU, body::SILL, body::HALE] {
        let good = (0..60)
            .filter(|k| {
                let s = Spot::Moon { body: on, lat: f64::from(k % 6) * 13.0 - 35.0, lon: f64::from(k / 6) * 36.0 + 5.0, heading: 0.0 };
                let level = survey().level(&s, r.base.plot_cells).unwrap();
                let depths = survey().depths(&s, level, (0, 0), r.base.plot_cells).unwrap();
                assert!(depths.iter().all(|d| *d >= 0.0), "floor under the ground");
                depths.iter().filter(|d| **d <= r.base.legs).count() * 2 >= depths.len()
            })
            .count();
        println!("body {on}: {good} of 60 places will hold a base");
        // Hale is half eaten by mines, so it takes a few tries there.
        assert!(good >= 10, "body {on}: only {good} of 60 places will hold a base");
    }
}

#[test]
fn a_rock_in_the_belt_holds_a_base_but_no_wind_tower() {
    let mut r = Rig::new();
    let (station, clear) = the_belt().station();
    let rocks = the_belt().rocks_near(station, clear + 40_000.0, 400.0);
    let up = [(0.0, 0.0, 1.0), (1.0, 0.0, 0.0), (0.0, 0.0, -1.0), (-1.0, 0.0, 0.0), (0.6, 0.0, 0.8), (-0.6, 0.0, 0.8)];
    let spots = rocks.iter().flat_map(|k| up.map(|out| Spot::Rock { id: k.id.0, out, heading: 0.0 }));
    let mut found = None;
    for spot in spots {
        let tx = r.tx();
        let ctx = Ctx { tx, now: 0, survey: survey(), weather: survey() };
        if r.b.claim(&mut r.l, &mut r.c, ctx, by(ANN), Owner::Person(ANN), "Far Lamp", spot).is_ok() {
            found = Some(Bases::id_of(tx));
            break;
        }
    }
    let id = found.expect("some big rock near the station has a flat side");
    let base = r.b.base(id).unwrap();
    assert_eq!(r.b.fits(base, survey(), "wind_tower", at(10, 10), 0), Err(BaseError::NoAir));
    let room = |kind| (0..256).any(|k| r.b.fits(base, survey(), kind, at(k % 16, k / 16), 0).is_ok());
    assert!(room("living") && room("drill"), "no level corner on the rock");
    let (under, _) = r.b.ore_left(id, survey()).unwrap();
    assert!(under.quality > 450 && under.danger > 30);
    // Nobody can claim there while the belt is switched off.
    let shut = Survey { world: the_world(), belt: None };
    assert!(!shut.holds(r.b.rules(), &base.spot));
    // Out here anyone may attack, except friends.
    assert!(r.b.fair_game(id, by(BOB), survey(), 0));
    assert!(!r.b.fair_game(id, by(ANN), survey(), 0));
    ask!(r, 0, FAIR, set_guest(by(ANN), id, BOB, Some(Role::Visitor))).unwrap();
    assert!(!r.b.fair_game(id, by(BOB), survey(), 0));
}

const FARM: [(&str, Cell); 7] = [
    ("store", Cell { x: 0, z: 0 }),
    ("wind_tower", Cell { x: 4, z: 0 }),
    ("wind_tower", Cell { x: 6, z: 0 }),
    ("wind_tower", Cell { x: 8, z: 0 }),
    ("water_works", Cell { x: 0, z: 4 }),
    ("greenhouse", Cell { x: 4, z: 4 }),
    ("drill", Cell { x: 10, z: 4 }),
];

#[test]
fn power_water_and_food_run_while_you_are_away() {
    let mut r = Rig::new();
    let id = r.base(flat(body::SILL));
    let now = r.town(id, &FARM);
    r.wait(id, now + 600, &FAIR);
    let stock = r.b.stock(&r.l, id);
    // 21 kW of wind runs all of it. Ten hours: the drill gives 450 kg an hour at 30%.
    let (under, left) = r.b.ore_left(id, survey()).unwrap();
    assert!(stock["food"] >= 119 && stock["drinking_water"] > 200 && stock["metal_ore"] >= 1349, "{stock:?}");
    assert_eq!(r.c.quality(&r.l, &r.b.holder(id).unwrap(), "metal_ore"), under.quality);
    assert!(left < under.reserve);
    // No wind: batteries run down, then what matters least stops first.
    r.b.take_news();
    let mut stopped = vec![];
    let kinds = |r: &Rig| -> BTreeSet<String> { r.b.base(id).unwrap().modules.values().filter(|m| m.running).map(|m| m.kind.clone()).collect() };
    let mut t = now + 600;
    while t < now + 1200 {
        t += 10;
        let before = kinds(&r);
        r.wait(id, t, &STILL);
        stopped.extend(before.difference(&kinds(&r)).cloned());
    }
    assert!(stopped.contains(&"drill".into()) && kinds(&r) == BTreeSet::from(["wind_tower".into()]), "{stopped:?}");
    let told = r.b.take_news().into_iter().filter(|(_, n)| *n == News::Trouble(Trouble::NoPower)).count();
    assert!((1..=4).contains(&told), "told {told} times");
}

#[test]
fn a_month_away_is_the_same_as_a_month_of_visits() {
    let run = |steps: i64| {
        let mut r = Rig::new();
        let id = r.base(flat(body::SILL));
        let now = r.town(id, &FARM);
        for k in 1..=steps {
            r.wait(id, now + 30 * DAY * k / steps, &FAIR);
        }
        r.l.audit().unwrap();
        (r.b.base(id).unwrap().clone(), r.b.stock(&r.l, id))
    };
    let (one, two) = (run(1), run(720));
    assert_eq!(one, two);
    // A full store stops the drill: nobody comes home to a mountain.
    let held: i64 = one.1.values().sum();
    assert!((19_000..=20_000).contains(&held), "{held}");
}

#[test]
fn fuel_and_ice_are_burned_and_melted() {
    let mut r = Rig::new();
    let id = r.base(flat(body::HALE));
    let now = r.town(id, &[("store", at(0, 0)), ("generator", at(4, 0)), ("water_works", at(0, 4))]);
    for g in ["ondra_fuel", "core_ice"] {
        r.give(&hold(ANN), g, 1000);
        ask!(r, now, STILL, put(by(ANN), id, &hold(ANN), g, 1000)).unwrap();
    }
    r.wait(id, now + 300, &STILL);
    let s = r.b.stock(&r.l, id);
    assert_eq!(s["core_ice"] + s["drinking_water"], 1000);
    assert!(s["drinking_water"] >= 290 && s["ondra_fuel"] < 1000, "{s:?}");
    r.wait(id, now + 5 * DAY, &STILL);
    let news = r.b.take_news();
    assert!(news.iter().any(|(_, n)| *n == News::Trouble(Trouble::NoWater)), "{news:?}");
}

#[test]
fn storms_wear_a_base_down_and_drones_mend_it() {
    let mut r = Rig::new();
    let id = r.base(flat(body::ORU));
    let now = r.town(id, &[("store", at(0, 0)), ("wind_tower", at(4, 0)), ("living", at(0, 4))]);
    let least = |r: &Rig| r.b.base(id).unwrap().modules.values().map(|m| m.strength(r.b.rules())).min().unwrap();
    r.wait(id, now + 5 * DAY, &STORM);
    assert_eq!(least(&r), 10, "never flat");
    assert_eq!(r.b.base(id).unwrap().bench(r.b.rules()), 0);
    let news = r.b.take_news();
    assert_eq!(news.iter().filter(|(_, n)| matches!(n, News::Broken { .. })).count(), 3);
    // Without plate they can do nothing. With it they put everything right. The store still works.
    r.wait(id, now + 6 * DAY, &FAIR);
    assert!(least(&r) <= 10);
    r.give(&hold(ANN), "hull_plate", 2000);
    ask!(r, now + 6 * DAY, FAIR, put(by(ANN), id, &hold(ANN), "hull_plate", 2000)).unwrap();
    r.wait(id, now + 9 * DAY, &FAIR);
    assert!(least(&r) >= 90, "{}", least(&r));
    assert!(r.b.stock(&r.l, id)["hull_plate"] < 2000);
}

#[test]
fn stores_have_limits_and_leave() {
    let mut r = Rig::new();
    let id = r.base(flat(body::ORU));
    let now = r.town(id, &[("store", at(0, 0)), ("tent", at(4, 0))]);
    r.give(&hold(ANN), "food", 30_000);
    r.give(&hold(BOB), "food", 100);
    let put = |r: &mut Rig, who, from: &Holder, kg| ask!(r, now, FAIR, put(by(who), id, from, "food", kg));
    let take = |r: &mut Rig, who, to: &Holder, kg| ask!(r, now, FAIR, take(by(who), id, to, "food", kg));
    assert_eq!(no(put(&mut r, ANN, &hold(ANN), 20_501)), BaseError::NoRoom);
    assert_eq!(no(put(&mut r, ANN, &hold(ANN), i64::MAX)), BaseError::NoRoom);
    assert_eq!(no(put(&mut r, ANN, &hold(ANN), -5)), BaseError::BadAmount);
    assert_eq!(no(put(&mut r, ANN, &hold(BOB), 5)), BaseError::BadAmount);
    put(&mut r, ANN, &hold(ANN), 20_500).unwrap();
    assert_eq!(no(take(&mut r, BOB, &hold(BOB), 5)), BaseError::NotAllowed);
    ask!(r, now, FAIR, set_guest(by(ANN), id, BOB, Some(Role::Helper))).unwrap();
    assert_eq!(no(take(&mut r, BOB, &hold(BOB), 5)), BaseError::NotAllowed);
    assert_eq!(no(ask!(r, now, FAIR, set_guest(by(BOB), id, BOB, Some(Role::Builder)))), BaseError::NotAllowed);
    ask!(r, now, FAIR, set_guest(by(ANN), id, BOB, Some(Role::Keeper))).unwrap();
    take(&mut r, BOB, &hold(BOB), 5).unwrap();
    assert_eq!(no(take(&mut r, ANN, &hold(ANN), 20_496)), BaseError::NotEnoughGoods);
    // The store cannot come down with goods in it.
    assert_eq!(no(ask!(r, now, FAIR, take_down(by(ANN), id, 1))), BaseError::NoRoom);
    // Things go on racks.
    let gun = ItemId(99);
    let tx = r.tx();
    r.l.apply(tx, &Entry::item(mint(), hold(BOB), gun)).unwrap();
    assert_eq!(no(ask!(r, now, FAIR, rack(by(ANN), id, gun))), BaseError::NotEnoughGoods);
    ask!(r, now, FAIR, rack(by(BOB), id, gun)).unwrap();
    assert_eq!(r.l.holder(gun), r.b.holder(id).as_ref());
    assert_eq!(no(ask!(r, now, FAIR, unrack(by(ANN), id, gun, &hold(BOB)))), BaseError::BadAmount);
    ask!(r, now, FAIR, unrack(by(ANN), id, gun, &hold(ANN))).unwrap();
    r.l.audit().unwrap();
}

#[test]
fn a_build_counts_down_and_ends_on_time() {
    let mut r = Rig::new();
    let id = r.base(flat(body::ORU));
    ask!(r, 0, FAIR, pay_rent(by(ANN), id, 50)).unwrap();
    // Ordered part of the way through a step, with nothing under way: no head start.
    let tent = r.order(id, "tent", at(2, 2), 13);
    let wind = r.order(id, "wind_tower", at(6, 2), 13);
    let waits = |r: &Rig, now| r.b.base(id).unwrap().waits(r.b.rules(), &FAIR, now);
    let (first, second) = (waits(&r, 13)[0].1, waits(&r, 13)[1].1);
    let mut changes = 0;
    for m in 0..=first + second {
        let was = r.b.base(id).unwrap().clone();
        r.wait(id, 13 + m, &FAIR);
        changes += i32::from(&was != r.b.base(id).unwrap());
        let level = |module| r.b.base(id).unwrap().modules[&module].level;
        assert_eq!((level(tent), level(wind)), (u8::from(m >= first), u8::from(m >= first + second)), "minute {m}");
        let left: Vec<i64> = waits(&r, 13 + m).iter().map(|w| w.0).collect();
        let want: Vec<i64> = [(first - m), (first + second - m).min(second)].into_iter().filter(|l| *l > 0).collect();
        assert_eq!(left, want, "minute {m}");
    }
    // Written down at each step and each ending, not every minute.
    assert!(i64::from(changes) <= (first + second) / 10 + 3, "{changes}");
    let built = r.b.take_news().iter().filter(|(_, n)| matches!(n, News::Built { .. })).count();
    assert_eq!(built, 2);

    // Looked at every minute or not at all, a base comes out the same.
    let run = |every: usize| {
        let mut r = Rig::new();
        let id = r.base(flat(body::ORU));
        r.order(id, "tent", at(2, 2), 0);
        r.order(id, "wind_tower", at(6, 2), 0);
        r.order(id, "living", at(4, 4), 0);
        for now in (0..=600).step_by(every) {
            r.wait(id, now, &FAIR);
        }
        r.b.base(id).unwrap().clone()
    };
    assert_eq!(run(1), run(600));
}

#[test]
fn building_can_be_stopped_raised_and_undone() {
    let mut r = Rig::new();
    let id = r.base(flat(body::ORU));
    r.town(id, &[("store", at(0, 0))]);
    let now = 200;
    let home = r.b.holder(id).unwrap();
    let a = r.order(id, "drill", at(4, 0), now);
    let b = r.order(id, "living", at(8, 0), now);
    let ship = r.kg(&hold(ANN), "hull_plate");
    assert_eq!(ship, 0);
    // The first is under way after ten minutes; the second has not begun.
    r.wait(id, now + 10, &FAIR);
    ask!(r, now + 10, FAIR, cancel(by(ANN), id, b)).unwrap();
    assert_eq!(r.kg(&home, "hull_plate"), 2600);
    ask!(r, now + 10, FAIR, cancel(by(ANN), id, a)).unwrap();
    assert_eq!(r.kg(&home, "hull_plate"), 2600 + 2200 * 40 / 100);
    assert_eq!(no(ask!(r, now + 10, FAIR, cancel(by(ANN), id, a))), BaseError::Unknown);
    assert_eq!(r.b.base(id).unwrap().modules.len(), 1);
    // Upgrades use the base's own store too.
    assert_eq!(no(ask!(r, now + 10, FAIR, upgrade(by(ANN), id, 1, &home))), BaseError::NotEnoughGoods);
    r.give(&home, "fine_steel", 5000);
    r.give(&home, "ceramic", 500);
    ask!(r, now + 10, FAIR, upgrade(by(ANN), id, 1, &home)).unwrap();
    assert_eq!(no(ask!(r, now + 10, FAIR, upgrade(by(ANN), id, 1, &home))), BaseError::Busy);
    assert_eq!(no(ask!(r, now + 10, FAIR, take_down(by(ANN), id, 1))), BaseError::Busy);
    r.wait(id, now + 1000, &FAIR);
    assert_eq!(r.b.base(id).unwrap().room(r.b.rules()), 45_000);
    ask!(r, now + 1000, FAIR, upgrade(by(ANN), id, 1, &home)).unwrap();
    r.wait(id, now + 2000, &FAIR);
    assert_eq!(no(ask!(r, now + 2000, FAIR, upgrade(by(ANN), id, 1, &home))), BaseError::TopLevel);
    // Bob cannot build here, or pay with Ann's goods.
    assert_eq!(no(ask!(r, now + 2000, FAIR, place(by(BOB), id, "tent", at(8, 8), 0, &hold(ANN)))), BaseError::NotAllowed);
    r.l.audit().unwrap();
}

#[test]
fn plots_join_and_rent_runs_out_kindly() {
    let mut r = Rig::new();
    let id = r.base(flat(body::ORU));
    r.town(id, &[("store", at(0, 0))]);
    let now = 200;
    assert_eq!(no(ask!(r, now, FAIR, extend(by(ANN), id, (3, 0)))), BaseError::OffPlot);
    assert_eq!(no(ask!(r, now, FAIR, extend(by(ANN), id, (i32::MAX, 0)))), BaseError::OffPlot);
    assert_eq!(no(ask!(r, now, FAIR, extend(by(ANN), id, (0, 0)))), BaseError::Taken);
    let days = r.b.base(id).unwrap().paid - now;
    let sides = [(1, 0), (-1, 0), (0, 1), (0, -1)];
    let plot = *sides.iter().find(|p| ask!(r, now, FAIR, extend(by(ANN), id, **p)).is_ok()).expect("one side is level enough");
    assert_eq!(r.b.base(id).unwrap().paid - now, days / 2);
    let next = at(plot.0 * 16 + 5, plot.1 * 16 + 5);
    let free = (0..100).map(|k| at(next.x + k % 10, next.z + k / 10)).find(|c| r.b.fits(r.b.base(id).unwrap(), survey(), "tent", *c, 0).is_ok());
    r.order(id, "tent", free.unwrap(), now);
    assert_eq!(no(ask!(r, now, FAIR, pay_rent(by(ANN), id, 60))), BaseError::BadAmount);
    assert_eq!(no(ask!(r, now, FAIR, pay_rent(by(ANN), id, -3))), BaseError::BadAmount);

    r.give(&hold(ANN), "food", 777);
    ask!(r, now, FAIR, put(by(ANN), id, &hold(ANN), "food", 777)).unwrap();
    let end = r.b.base(id).unwrap().paid;
    let late = end + 2 * DAY;
    r.wait(id, late, &FAIR);
    assert!(r.b.base(id).unwrap().modules.values().all(|m| !m.running));
    assert_eq!(no(ask!(r, late, FAIR, place(by(ANN), id, "tent", at(9, 9), 0, &hold(ANN)))), BaseError::RentOwed);
    ask!(r, late, FAIR, take(by(ANN), id, &hold(ANN), "food", 77)).unwrap();
    // Bob is kind.
    ask!(r, late, FAIR, pay_rent(by(BOB), id, 1)).unwrap();
    r.wait(id, late + 10, &FAIR);
    assert!(r.b.base(id).unwrap().modules.values().any(|m| m.running));
    // Nobody comes back. Everything waits at the port.
    let gone = r.b.base(id).unwrap().paid + 21 * DAY;
    let sweep = |r: &mut Rig, now| ask!(r, now, FAIR, sweep()).unwrap();
    assert!(sweep(&mut r, gone - 1).is_empty());
    assert_eq!(sweep(&mut r, gone), [id]);
    assert!(r.b.base(id).is_none());
    let lost = Bases::lost(Owner::Person(ANN));
    // Raiders may have had a little of it.
    assert_eq!(r.kg(&lost, "food") + r.kg(&raiders(), "food"), 700);
    assert!(r.kg(&lost, "hull_plate") >= 2400 * 40 / 100);
    r.l.audit().unwrap();
}

#[test]
fn claiming_again_does_not_put_the_ore_back() {
    let mut r = Rig::new();
    let spot = flat(body::HALE);
    let id = r.base(spot);
    let now = r.town(id, &[("store", at(0, 0)), ("wind_tower", at(4, 0)), ("wind_tower", at(6, 0)), ("wind_tower", at(8, 0)), ("drill", at(4, 4))]);
    r.wait(id, now + DAY, &FAIR);
    let (_, left) = r.b.ore_left(id, survey()).unwrap();
    ask!(r, now + DAY, FAIR, leave(by(ANN), id)).unwrap();
    let id = r.base(spot);
    assert_eq!(r.b.ore_left(id, survey()).unwrap().1, left);
}

/// Thirty bases for sixty days each, in the most dangerous place there is.
#[test]
fn raids_are_rare_small_and_stopped_by_guns() {
    let rules = Rules::standard();
    let under = Under { water: 0, ore: 100, reserve: 1, quality: 500, danger: rules.base.belt.danger };
    let stock = BTreeMap::from([("fine_steel".to_owned(), 10_000), ("food".to_owned(), 9), ("hull_plate".to_owned(), 5_000)]);
    let run = |guards: usize| {
        let (mut came, mut lost, mut worst) = (0, 0, 0);
        for k in 0..30u128 {
            let mut b = Base::new(Owner::Person(ANN), "Lamp", Spot::Rock { id: 1, out: (1.0, 0.0, 0.0), heading: 0.0 }, 500.0, 0, 100);
            let mut add = |kind: &str, level: u8, x| {
                let hp = rules.modules[kind].levels[usize::from(level) - 1].hp * 100;
                b.modules.insert(b.next, Module { kind: kind.into(), at: at(x, 0), turn: 0, level, hp, on: true, running: true });
                b.next += 1;
            };
            add("store", 1, 0);
            for g in 0..guards {
                add("gun_post", 3, 5 + g as i32);
                add("wind_tower", 3, 15 + g as i32);
            }
            let mut last = -DAY * 9;
            for day in 1..=60 {
                let t = b.advance(&rules, &under, &FAIR, &stock, &mut 0, k * 1_000_003, false, day * DAY);
                assert!(t.taken.values().sum::<i64>() <= 1500, "never more than a tenth");
                for n in t.news {
                    let News::Raid { held, taken, .. } = n else { continue };
                    came += 1;
                    assert!(day > 7, "peace for new bases");
                    if !held {
                        assert!(day * DAY - last >= 3 * DAY);
                        last = day * DAY;
                        lost += 1;
                        worst = worst.max(taken.iter().map(|x| x.1).sum::<i64>());
                    }
                }
                assert!(b.modules.values().all(|m| m.strength(&rules) >= 10));
            }
        }
        println!("{guards} posts: {came} raids, {lost} lost, worst {worst} kg of 15009");
        (came, lost)
    };
    let (open, guarded) = (run(0), run(4));
    assert!(open.0 > 60 && open.0 == open.1);
    assert_eq!(guarded.1, 0, "four of the best posts hold off anyone");
}

#[test]
fn players_can_rob_only_where_the_law_ends_and_only_a_little() {
    let mut r = Rig::new();
    let id = r.base(flat(body::ORU));
    r.town(id, &[("store", at(0, 0))]);
    r.give(&hold(ANN), "food", 1000);
    ask!(r, 100, FAIR, put(by(ANN), id, &hold(ANN), "food", 1000)).unwrap();
    let goods = [("food".to_owned(), 50)];
    assert_eq!(no(ask!(r, 20 * DAY, FAIR, rob(by(BOB), id, 0, &goods, &hold(BOB)))), BaseError::NotAllowed);
    // The same store out in the lawless belt.
    let (heart, clear) = the_belt().station();
    let rock = the_belt().rocks_near(heart, clear + 40_000.0, 150.0)[0].id.0;
    let mut b = r.b.base(id).unwrap().clone();
    b.spot = Spot::Rock { id: rock, out: (0.0, 0.0, 1.0), heading: 0.0 };
    let record = tl_ledger::RecordChange::put("base", id.to_string(), serde_json::to_vec(&b).unwrap());
    let tx = r.tx();
    r.l.commit(Batch { tx, entries: vec![], records: vec![record] }).unwrap();
    r.reopen();
    r.tx = 10_000;
    let rob = |r: &mut Rig, day: i64, goods: &[(String, i64)]| ask!(r, day * DAY, FAIR, rob(by(BOB), id, 0, goods, &hold(BOB)));
    assert_eq!(no(rob(&mut r, 2, &goods)), BaseError::Guarded);
    let day = (8..40).find(|d| r.b.base(id).unwrap().raided.is_none_or(|t| d * DAY - t > 4 * DAY) && rob(&mut r, *d, &goods).is_ok()).expect("a quiet day");
    assert_eq!(no(rob(&mut r, day + 1, &goods)), BaseError::Guarded);
    assert_eq!(r.kg(&hold(BOB), "food"), 50);
    for bad in [vec![], vec![("food".to_owned(), 900)], vec![("food".to_owned(), 5), ("food".to_owned(), 5)], vec![("food".to_owned(), -5)]] {
        assert!(rob(&mut r, day + 5, &bad).is_err());
    }
    r.l.audit().unwrap();
}

#[test]
fn guns_need_power_and_hits_break_them() {
    let mut r = Rig::new();
    let id = r.base(flat(body::ORU));
    let now = r.town(id, &[("wind_tower", at(0, 0)), ("gun_post", at(4, 0))]);
    r.wait(id, now + 10, &FAIR);
    let guns = r.b.guns(id);
    assert_eq!((guns.len(), guns[0].1.y, guns[0].2.reach), (1, 4.5, 1200));
    for bad in [f64::NAN, f64::INFINITY, -1.0] {
        assert_eq!(no(ask!(r, now + 10, FAIR, hit(id, 2, bad))), BaseError::BadAmount);
    }
    ask!(r, now + 10, FAIR, hit(id, 2, 100.0)).unwrap();
    assert_eq!(r.b.guns(id).len(), 1);
    ask!(r, now + 10, FAIR, hit(id, 2, 1e300)).unwrap();
    assert!(r.b.guns(id).is_empty());
    assert_eq!(r.b.base(id).unwrap().modules[&2].strength(r.b.rules()), 10);
}

#[test]
fn a_company_base_follows_its_ranks() {
    use tl_social::{company_account, Rank, Right, Social};
    let mut r = Rig::new();
    let mut social = Social::open(&mut r.l, tl_social::Rules::load(std::path::Path::new(concat!(env!("CARGO_MANIFEST_DIR"), "/../../data"))).unwrap()).unwrap();
    let mut n = 1_000_000;
    let mut ctx = || {
        n += 1;
        tl_social::Ctx::new(TxId(n), 1)
    };
    let c = ctx();
    let firm = c.id();
    social.found(&mut r.l, c, ANN, "Lamp & Lantern", "LAMP").unwrap();
    social.recruit(&mut r.l, ctx(), ANN, BOB).unwrap();
    social.join_company(&mut r.l, ctx(), BOB, firm, true).unwrap();
    let tx = r.tx();
    let spot = flat(body::ORU);
    let us = |who| By { who, social: Some(&social) };
    let when = |tx| Ctx { tx, now: 0, survey: survey(), weather: &FAIR };
    assert_eq!(no(r.b.claim(&mut r.l, &mut r.c, when(tx), us(BOB), Owner::Company(firm), "Yard", spot)), BaseError::NotAllowed);
    r.b.claim(&mut r.l, &mut r.c, when(tx), us(ANN), Owner::Company(firm), "Yard", spot).unwrap();
    let id = Bases::id_of(tx);
    assert_eq!(r.b.holder(id).unwrap().owner, company_account(firm));
    assert!(r.b.may(id, us(BOB), Need::Use) && !r.b.may(id, us(BOB), Need::Take) && !r.b.may(id, us(BOB), Need::Build));
    assert!(r.b.friend(id, us(BOB)) && !r.b.friend(id, us(AccountId(300))));
    let rank = Rank { name: "Keeper".into(), may: [Right::Remove, Right::Station].into(), daily: 0 };
    social.edit_rank(&mut r.l, ctx(), ANN, Some(1), rank).unwrap();
    let us = |who| By { who, social: Some(&social) };
    assert!(r.b.may(id, us(BOB), Need::Take) && r.b.may(id, us(BOB), Need::Build));
}

/// Crash at every save, before and after it reaches the disk, then carry on.
#[test]
fn a_crash_at_any_moment_loses_and_copies_nothing() {
    let clean = {
        let mut r = Rig::new();
        story(&mut r, None);
        (r.l.audit().unwrap(), r.b.bases().map(|(_, b)| b.clone()).collect::<Vec<_>>())
    };
    for fault in [Bad::BeforeCommit, Bad::AfterCommit, Bad::LostReply] {
        for n in 0..6 {
            let mut r = Rig::new();
            story(&mut r, Some((n, fault)));
            assert_eq!((r.l.audit().unwrap(), r.b.bases().map(|(_, b)| b.clone()).collect::<Vec<_>>()), clean, "{fault:?} at save {n}");
        }
    }
}

fn story(r: &mut Rig, fault: Option<(u64, Bad)>) {
    for g in ["hull_plate", "fine_steel"] {
        r.give(&hold(ANN), g, 9000);
    }
    let first = TxId(500);
    let id = Bases::id_of(first);
    if let Some((n, f)) = fault {
        r.disk.fail_after(n, f);
    }
    // Asks again after each crash, with the same ids, as the server would.
    let mut keep = |ask: &mut dyn FnMut(&mut Rig) -> Result<(), Fault>| {
        for _ in 0..4 {
            match ask(r) {
                Ok(()) => return,
                Err(Fault::No(e)) => panic!("{e:?}"),
                Err(_) => r.reopen(),
            }
        }
        panic!("never recovered");
    };
    let ctx = |tx, now| Ctx { tx: TxId(tx), now, survey: survey(), weather: &FAIR };
    keep(&mut |r| r.b.claim(&mut r.l, &mut r.c, ctx(500, 0), by(ANN), Owner::Person(ANN), "Lamp", flat(body::ORU)).map(drop));
    keep(&mut |r| r.b.place(&mut r.l, &mut r.c, ctx(501, 0), by(ANN), id, "store", at(0, 0), 0, &hold(ANN)).map(drop));
    keep(&mut |r| r.b.put(&mut r.l, &mut r.c, ctx(502, 200), by(ANN), id, &hold(ANN), "fine_steel", 5000).map(drop));
    keep(&mut |r| r.b.take_down(&mut r.l, &mut r.c, ctx(503, 200), by(ANN), id, 1).map(drop).or_else(|e| if matches!(e, Fault::No(BaseError::NoRoom)) { Ok(()) } else { Err(e) }));
    keep(&mut |r| r.b.leave(&mut r.l, &mut r.c, ctx(504, 300), by(ANN), id).map(drop));
}

#[test]
fn repeated_requests_do_nothing_twice() {
    let mut r = Rig::new();
    let id = r.base(flat(body::ORU));
    r.town(id, &[("store", at(0, 0))]);
    r.give(&hold(ANN), "food", 500);
    let ctx = Ctx { tx: TxId(9999), now: 100, survey: survey(), weather: &FAIR };
    let mut send = || r.b.put(&mut r.l, &mut r.c, ctx, by(ANN), id, &hold(ANN), "food", 100).unwrap();
    assert_eq!((send(), send()), (Outcome::Applied, Outcome::AlreadyApplied));
    assert_eq!(r.kg(&hold(ANN), "food"), 400);
}

/// A base should be worth having and never beat flying. Costs and earnings at shop prices.
#[test]
fn a_mine_pays_for_itself_slowly() {
    let rules = Rules::standard();
    let shops = tl_market::MarketSpec::standard();
    let price = |g: &str| shops.places.iter().flat_map(|p| &p.shelves).filter(|s| s.good == g).map(|s| s.price).max().unwrap_or(400);
    let cost = |kind: &str| rules.modules[kind].levels[0].cost.iter().map(|(g, kg)| price(g) * kg / 1000).sum::<i64>();
    let whole = rules.base.claim_fee + cost("store") + 3 * cost("wind_tower") + cost("drill");
    let ore = |per_hour: i64| per_hour * 24 * price("metal_ore") / 1000;
    let best = ore(450) - rules.base.rent;
    println!("first mine costs {whole}, earns {best} a day at best, and holds {} kg", 20_000);
    assert!(best > 0 && whole / best >= 7, "{whole} back in {} days", whole / best);
}

#[test]
fn the_real_weather_moves_the_power() {
    let mut seen = vec![];
    for on in [body::ORU, body::SILL, body::HALE] {
        let spot = flat(on);
        let day: Vec<Sky> = (0..96).map(|k| survey().sky(&spot, k * 15)).collect();
        let mean = |f: fn(&Sky) -> i64| day.iter().map(f).sum::<i64>() / 96;
        println!("body {on}: wind {} sun {} of 1000", mean(|s| s.wind), mean(|s| s.sun));
        assert!(day.iter().any(|s| s.sun > 400) && day.iter().any(|s| s.sun == 0));
        seen.push(mean(|s| s.wind));
    }
    assert!(seen[0] > 300 && seen[1] > 300, "wind towers must be worth building on Oru and Sill: {seen:?}");
    assert!(seen[2] < 50, "Hale has hardly any air: {seen:?}");
}

#[test]
fn the_screens_show_the_real_rules() {
    let saved = include_str!("../../../client/assets/bases/catalogue.json").replace("\r\n", "\n");
    assert!(saved == tl_bases::view::standard(), "run: cargo run -p tl-bases --example catalogue");
}

#[test]
fn the_yard_takes_what_the_store_cannot_and_empties_into_it() {
    let mut r = Rig::new();
    let id = r.base(flat(body::ORU));
    let from = hold(ANN);
    for (good, kg) in [("suit_cloth", 60), ("hull_plate", 5000)] {
        r.give(&from, good, kg);
        ask!(r, 0, STILL, bring(by(ANN), id, &from, good, kg)).unwrap();
    }
    assert_eq!((r.b.stock(&r.l, id).len(), r.b.in_yard(&r.l, id)["hull_plate"]), (0, 5000), "nothing to put it in yet");
    // The drones take what they need straight from the yard.
    let home = r.b.holder(id).unwrap();
    ask!(r, 0, STILL, place(by(ANN), id, "tent", at(8, 8), 0, &home)).unwrap();
    r.wait(id, 60, &STILL);
    let room = r.b.base(id).unwrap().room(r.b.rules());
    assert_eq!(r.b.stock(&r.l, id)["hull_plate"], room, "the tent is full");
    assert_eq!(r.b.in_yard(&r.l, id)["hull_plate"], 5000 - 40 - room);
    r.give(&from, "food", 20_000);
    assert_eq!(no(ask!(r, 60, STILL, bring(by(ANN), id, &from, "food", 20_000))), BaseError::NoRoom);
    ask!(r, 60, STILL, take(by(ANN), id, &from, "hull_plate", 4000)).unwrap();
    ask!(r, 60, STILL, leave(by(ANN), id)).unwrap();
    assert_eq!(r.kg(&Bases::lost(Owner::Person(ANN)), "hull_plate"), 5000 - 40 - 4000 + 40 * 40 / 100);
    r.l.audit().unwrap();
}

/// Shots, robbers, raiders and storms, while the owner builds, fetches and takes down, and the disk fails now and then.
#[test]
fn a_base_under_attack_never_loses_or_doubles_anything() {
    const GOODS: [&str; 4] = ["fine_steel", "copper_wire", "ceramic", "food"];
    let (mut robbed, mut raided, mut broke, mut full, mut fell) = (0, 0, 0, 0, 0);
    // CROWD=12 plays many more, by hand.
    let seeds = std::env::var("CROWD").ok().and_then(|n| n.parse().ok()).unwrap_or(2);
    for seed in 0..seeds {
        let mut n = 0u128;
        let mut roll = |most: u128| {
            n += 1;
            tl_ledger::derive_id("dice", &[seed, n]) % most
        };
        let mut r = Rig::new();
        let id = r.base(flat(body::ORU));
        r.town(id, &[("store", at(0, 0)), ("wind_tower", at(5, 0)), ("gun_post", at(8, 0))]);
        // Out where the law ends.
        let (heart, clear) = the_belt().station();
        let rock = the_belt().rocks_near(heart, clear + 40_000.0, 150.0)[0].id.0;
        let mut b = r.b.base(id).unwrap().clone();
        b.spot = Spot::Rock { id: rock, out: (0.0, 0.0, 1.0), heading: 0.0 };
        let record = tl_ledger::RecordChange::put("base", id.to_string(), serde_json::to_vec(&b).unwrap());
        let tx = r.tx();
        r.l.commit(Batch { tx, entries: vec![], records: vec![record] }).unwrap();
        r.reopen();
        r.tx = 10_000;
        for g in GOODS.iter().chain(&["hull_plate"]) {
            r.give(&hold(ANN), g, 9_000);
        }
        // What the owner, the robber and the raiders have, and what is built or being built.
        let everywhere = |r: &Rig, good: &str| -> i64 {
            let had: i64 = r.l.holdings().filter(|(h, a, _)| *a == Asset::Bulk(good.into()) && ([ANN, BOB].contains(&h.owner) || **h == tl_bases::raiders())).map(|h| h.2).sum();
            let b = r.b.base(id).unwrap();
            let queued: i64 = b.queue.iter().flat_map(|q| &q.took).filter(|t| t.0 == good).map(|t| t.1).sum();
            let levels = b.modules.values().flat_map(|m| &r.b.rules().modules[&m.kind].levels[..usize::from(m.level)]);
            had + queued + levels.flat_map(|l| &l.cost).filter(|c| c.0 == good).map(|c| c.1).sum::<i64>()
        };
        let mut now = 9 * DAY;
        r.wait(id, now, &FAIR);
        let mut had: Vec<i64> = GOODS.iter().map(|g| everywhere(&r, g)).collect();
        for turn in 0..120 {
            now += [0, 0, 3, 40, DAY / 2][roll(5) as usize];
            let sky: &dyn Weather = if roll(4) == 0 { &STORM } else { &FAIR };
            let modules: Vec<u32> = r.b.base(id).unwrap().modules.keys().copied().chain([99]).collect();
            let module = modules[roll(modules.len() as u128) as usize];
            let (good, kg) = (GOODS[roll(4) as usize], 1 + roll(1500) as i64);
            let ctx = Ctx { tx: r.tx(), now, survey: survey(), weather: sky };
            let fails = roll(8) == 0;
            if fails {
                r.disk.fail_after(roll(3) as u64, [Bad::BeforeCommit, Bad::AfterCommit, Bad::LostReply][roll(3) as usize]);
            }
            let what = roll(9);
            let spot = at(roll(14) as i32, 5 + roll(9) as i32);
            let act = |r: &mut Rig| {
                let (l, c) = (&mut r.l, &mut r.c);
                let home = r.b.holder(id).unwrap();
                match what {
                    0 => r.b.put(l, c, ctx, by(ANN), id, &hold(ANN), good, kg),
                    1 => r.b.take(l, c, ctx, by(ANN), id, &hold(ANN), good, kg),
                    2 => r.b.place(l, c, ctx, by(ANN), id, ["generator", "sun_field", "living"][kg as usize % 3], spot, 0, &home),
                    3 => r.b.upgrade(l, c, ctx, by(ANN), id, module, &hold(ANN)),
                    4 => r.b.cancel(l, c, ctx, by(ANN), id, module),
                    5 => r.b.take_down(l, c, ctx, by(ANN), id, module),
                    6 => r.b.bring(l, c, ctx, by(ANN), id, &hold(ANN), good, kg * 5),
                    7 => r.b.hit(l, c, ctx, id, module, 60.0 + kg as f64 / 4.0),
                    _ => r.b.rob(l, c, ctx, by(BOB), id, 0, &[(good.into(), 1 + kg / 20)], &hold(BOB)),
                }
            };
            let mut got = act(&mut r);
            if fails {
                fell += 1;
                r.reopen();
                // Asked again with the same number, as the server would.
                got = act(&mut r);
            }
            let twice = act(&mut r);
            let done = got.is_ok();
            assert!(!done || matches!(twice, Ok(Outcome::AlreadyApplied)), "seed {seed}, turn {turn}: {what} again gave {twice:?}");
            robbed += i32::from(what == 8 && done);
            full += i32::from(matches!(got, Err(Fault::No(BaseError::NoRoom))));
            for (_, n) in r.b.take_news() {
                raided += i32::from(matches!(n, News::Raid { held: false, .. }));
                broke += i32::from(matches!(n, News::Broken { .. }));
            }
            let is: Vec<i64> = GOODS.iter().map(|g| everywhere(&r, g)).collect();
            let wastes = matches!(what, 4 | 5);
            for (k, g) in GOODS.iter().enumerate() {
                assert!(is[k] <= had[k] && (wastes || is[k] == had[k]), "seed {seed}, turn {turn}, {what} on {module}: {g} went from {} to {}", had[k], is[k]);
            }
            had = is;
            r.l.audit().unwrap();
            assert!(r.l.holdings().all(|(h, _, n)| n >= 0 || ![ANN, BOB].contains(&h.owner)));
        }
    }
    println!("{robbed} robberies, {raided} raids, {broke} things broken, {full} times no room, {fell} failures of the disk");
    assert!(robbed > 0 && raided > 0 && broke > 1 && full > 1 && fell > 20);
}
