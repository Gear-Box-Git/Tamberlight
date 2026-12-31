use std::collections::BTreeMap;
use tl_core::{AccountId, ItemId, TxId};
use tl_craft::*;
use tl_ledger::{Asset, Batch, Entry, Fault as Bad, Holder, Ledger, MemoryStorage, Outcome, Place};
use tl_market::{world, MarketSpec};
use tl_systems::Grade;

const ANN: AccountId = AccountId(100);
const BOB: AccountId = AccountId(200);
const BENCH: Bench = Bench { key: "corrin.works", level: 3 };
const RIFLE: &str = "gun.ostrell_p9";

struct Rig {
    l: Ledger<MemoryStorage>,
    c: Crafts,
    tx: u128,
    disk: MemoryStorage,
}

fn yard(who: AccountId) -> Holder {
    Holder::new(who, Place::Store("corrin.works".into()))
}

impl Rig {
    fn new() -> Self {
        let disk = MemoryStorage::new();
        let mut l = Ledger::open(disk.clone()).unwrap();
        let c = Crafts::open(&mut l, Rules::standard()).unwrap();
        let mut r = Self { l, c, tx: 0, disk };
        for who in [ANN, BOB] {
            let tx = r.tx();
            r.l.apply(tx, &Entry::credits(world(), Holder::wallet(who), 10_000_000)).unwrap();
        }
        r
    }
    /// The machine dies and comes back with only what was on the disk.
    fn reopen(&mut self) {
        self.disk.restart();
        self.l = Ledger::open(self.disk.clone()).unwrap();
        self.c = Crafts::open(&mut self.l, Rules::standard()).unwrap();
    }
    fn tx(&mut self) -> TxId {
        self.tx += 1;
        TxId(self.tx)
    }
    /// Goods out of the ground.
    fn dig(&mut self, who: AccountId, good: &str, kg: i64, quality: i64) {
        let tx = self.tx();
        let entries = Entry::transfer(world(), yard(who), Asset::Bulk(good.into()), kg).to_vec();
        self.c.commit(&mut self.l, Batch { tx, entries, records: vec![] }, &BTreeMap::from([(good.into(), quality)])).unwrap();
    }
    fn stock(&mut self, who: AccountId, key: &str, quality: i64) {
        for (g, kg) in self.c.rules().designs[key].plan.takes.clone() {
            self.dig(who, &g, kg, quality);
        }
    }
    fn learn(&mut self, who: AccountId, key: &str) {
        let tx = self.tx();
        self.c.teach(&mut self.l, tx, who, key, 100).unwrap();
    }
    fn make(&mut self, who: AccountId, key: &str, now: i64) -> Result<u64, Fault> {
        let tx = self.tx();
        let goods = yard(who);
        self.c.make(&mut self.l, Ctx { tx, now }, Maker { who, goods: &goods }, BENCH, key)?;
        Ok(Crafts::order_of(tx))
    }
    fn collect(&mut self, who: AccountId, order: u64, now: i64) -> Result<Outcome, Fault> {
        let tx = self.tx();
        self.c.collect(&mut self.l, Ctx { tx, now }, who, order, &yard(who))
    }
    fn kg(&self, who: AccountId, good: &str) -> i64 {
        self.l.balance(&yard(who), &Asset::Bulk(good.into()))
    }
}

fn no<T: std::fmt::Debug>(r: Result<T, Fault>) -> CraftError {
    match r {
        Err(Fault::No(e)) => e,
        other => panic!("expected a refusal, got {other:?}"),
    }
}

/// Dearest price per tonne any shop asks when half stocked.
fn price(good: &str) -> i64 {
    let shops = MarketSpec::standard();
    shops.places.iter().flat_map(|p| &p.shelves).filter(|s| s.good == good).map(|s| s.empty_price).max().unwrap_or(0)
}

#[test]
fn everything_in_the_game_has_a_plan_that_can_be_made() {
    let r = Rules::standard();
    let of = |c: Class| r.designs.values().filter(|d| d.design.class == c).count();
    assert_eq!(of(Class::Gun), 28);
    assert_eq!(of(Class::GunPart) + of(Class::GunOptic), 44);
    assert_eq!(of(Class::Suit), 10);
    assert_eq!(of(Class::ShipPart), 8 * 7 * 5);
    let shops = MarketSpec::standard();
    let sold = |g: &str| shops.places.iter().any(|p| p.shelves.iter().any(|s| s.good == g));
    for d in r.designs.values() {
        let kg: i64 = d.plan.takes.iter().map(|t| t.1).sum();
        assert!(kg * 1000 >= d.design.weight_g, "{} weighs more than its material", d.design.key);
        assert!((1..=3).contains(&d.bench) && (1..=5).contains(&d.trust) && d.plan.minutes > 0, "{}", d.design.key);
        for (g, _) in &d.plan.takes {
            assert!(sold(g) || r.processes.values().any(|p| p.gives.0 == *g), "{} needs {g}, which nobody makes", d.design.key);
        }
    }
    for p in r.processes.values() {
        for (g, _) in &p.takes {
            assert!(sold(g) || r.processes.values().any(|q| q.gives.0 == *g), "{} needs {g}", p.key);
        }
    }
}

#[test]
fn new_goods_can_be_crated() {
    let goods: BTreeMap<String, tl_jobs::Good> = ron::from_str(include_str!("../../../data/goods/materials.ron")).unwrap();
    let r = Rules::standard();
    for p in r.processes.values().filter(|p| price(&p.gives.0) == 0) {
        assert!(goods.contains_key(&p.gives.0), "{} has no crate", p.gives.0);
    }
    for (k, g) in &goods {
        assert!(!g.name.is_empty() && g.crate_mass_kg > 0.0 && g.ruin_knock > g.safe_knock, "{k}");
        assert_eq!(price(k), 0, "{k} has reached the shops: move it to data/goods");
    }
}

/// Making things yourself saves money and never prints it.
#[test]
fn crafting_saves_money_but_is_no_money_pump() {
    let r = Rules::standard();
    let dear = |g: &str| match price(g) {
        // Made goods cost what went into them.
        0 => r.processes.values().filter(|p| p.gives.0 == g).map(|p| p.takes.iter().map(|(t, kg)| price(t).max(500) * kg).sum::<i64>() / p.gives.1).min().unwrap(),
        p => p,
    };
    for d in r.designs.values() {
        for quality in [0, 500, 1000] {
            let new = d.price_at(quality, r.grades);
            let cost = d.licence_at(quality, r.grades) + d.plan.takes.iter().map(|(g, kg)| dear(g) * kg / 1000).sum::<i64>();
            assert!(cost * 100 >= new * 40, "{} costs {cost} to make and {new} to buy", d.design.key);
            assert!(cost < new, "{} costs {cost} to make and only {new} to buy", d.design.key);
        }
    }
}

#[test]
fn better_ore_makes_a_better_gun_with_the_makers_name_on_it() {
    let mut r = Rig::new();
    r.learn(ANN, RIFLE);
    let cat = tl_gear::catalogue::Catalogue::builtin();
    let base = tl_gear::stats::fit(&cat, cat.gun("ostrell_p9").unwrap(), &[], 0).unwrap();
    let mut spreads = vec![];
    for quality in [200, 500, 900] {
        r.stock(ANN, RIFLE, quality);
        let id = r.make(ANN, RIFLE, 0).unwrap();
        assert_eq!(no(r.collect(ANN, id, 5)), CraftError::NotReady);
        assert_eq!(no(r.collect(BOB, id, 9999)), CraftError::UnknownOrder);
        r.collect(ANN, id, 9999).unwrap();
        let item = Crafts::item_of(id);
        assert_eq!(r.l.holder(item), Some(&yard(ANN)));
        assert_eq!(r.c.made(item).unwrap().quality, quality);
        spreads.push(effect::gun(base, quality).spread);
        assert_eq!(effect::gun(base, quality).damage, base.damage);
        // The name stays when it changes hands.
        let tx = r.tx();
        r.l.apply(tx, &Entry::item(yard(ANN), yard(BOB), item)).unwrap();
        assert_eq!(r.c.made(item).unwrap().creator, ANN);
        assert_eq!(r.c.blueprint(item), Some(&Blueprint::Gun("ostrell_p9".into())));
        assert_eq!(no(r.collect(ANN, id, 9999)), CraftError::UnknownOrder);
    }
    assert!(spreads[0] > spreads[1] && spreads[1] > spreads[2]);
    assert_eq!(effect::gun(base, STANDARD), base);
    r.l.audit().unwrap();
}

#[test]
fn ore_keeps_its_quality_all_the_way_to_the_gun() {
    let mut r = Rig::new();
    r.dig(ANN, "metal_ore", 1000, 900);
    let goods = yard(ANN);
    let by = Maker { who: ANN, goods: &goods };
    let tx = r.tx();
    r.c.process(&mut r.l, Ctx { tx, now: 0 }, by, BENCH, "mill_plate", 10).unwrap();
    r.collect(ANN, Crafts::order_of(tx), 999).unwrap();
    assert_eq!(r.kg(ANN, "hull_plate"), 500);
    assert_eq!(r.c.quality(&r.l, &goods, "hull_plate"), 900);
    // Poured into poor plate, it is the average.
    r.dig(ANN, "hull_plate", 500, 100);
    assert_eq!(r.c.quality(&r.l, &goods, "hull_plate"), 500);
}

#[test]
fn moving_goods_about_never_makes_them_better() {
    let mut r = Rig::new();
    let q = |r: &Rig, h: &Holder| i128::from(r.c.quality(&r.l, h, "hull_plate"));
    r.dig(ANN, "hull_plate", 997, 731);
    r.dig(BOB, "hull_plate", 13, 12);
    let start = 997 * 731 + 13 * 12;
    let mut seed = 7u64;
    for _ in 0..500 {
        seed = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        let (from, to) = if seed >> 40 & 1 == 0 { (ANN, BOB) } else { (BOB, ANN) };
        let kg = 1 + (seed >> 33) as i64 % 60;
        let tx = r.tx();
        let entries = Entry::transfer(yard(from), yard(to), Asset::Bulk("hull_plate".into()), kg).to_vec();
        let _ = r.c.commit(&mut r.l, Batch { tx, entries, records: vec![] }, &BTreeMap::new());
        let sum = i128::from(r.kg(ANN, "hull_plate")) * q(&r, &yard(ANN)) + i128::from(r.kg(BOB, "hull_plate")) * q(&r, &yard(BOB));
        assert!(sum <= start, "{sum} from {start}");
    }
    // Reading rounds down by less than one step for each kilogram, and nothing more is lost.
    let sum = i128::from(r.kg(ANN, "hull_plate")) * (q(&r, &yard(ANN)) + 1) + i128::from(r.kg(BOB, "hull_plate")) * (q(&r, &yard(BOB)) + 1);
    assert!(sum >= start);
}

#[test]
fn goods_moved_behind_our_back_do_no_harm() {
    let mut r = Rig::new();
    r.dig(ANN, "hull_plate", 100, 1000);
    let tx = r.tx();
    r.l.apply(tx, &Entry::transfer(yard(ANN), yard(BOB), Asset::Bulk("hull_plate".into()), 50)).unwrap();
    assert_eq!(r.c.quality(&r.l, &yard(BOB), "hull_plate"), STANDARD);
    assert_eq!(r.c.quality(&r.l, &yard(ANN), "hull_plate"), 1000);
    let tx = r.tx();
    r.l.apply(tx, &Entry::transfer(world(), yard(ANN), Asset::Bulk("hull_plate".into()), 100)).unwrap();
    let q = r.c.quality(&r.l, &yard(ANN), "hull_plate");
    assert!((STANDARD..1000).contains(&q), "{q}");
}

#[test]
fn refusals_take_nothing() {
    let mut r = Rig::new();
    r.stock(ANN, RIFLE, 500);
    let before = r.l.audit().unwrap();
    assert_eq!(no(r.make(ANN, RIFLE, 0)), CraftError::NotLearned);
    assert_eq!(no(r.make(ANN, "gun.nonsense", 0)), CraftError::UnknownPlan);
    r.learn(ANN, RIFLE);
    r.learn(BOB, RIFLE);
    assert_eq!(no(r.make(BOB, RIFLE, 0)), CraftError::NotEnoughGoods);
    let goods = yard(ANN);
    let by = Maker { who: ANN, goods: &goods };
    let tx = r.tx();
    assert_eq!(no(r.c.make(&mut r.l, Ctx { tx, now: 0 }, by, Bench { level: 1, ..BENCH }, RIFLE)), CraftError::BenchTooSmall);
    for batches in [0, -5, i64::MAX] {
        let tx = r.tx();
        assert_eq!(no(r.c.process(&mut r.l, Ctx { tx, now: 0 }, by, BENCH, "resin", batches)), CraftError::BadAmount);
    }
    // No money for the licence.
    let tx = r.tx();
    let all = r.l.credits(ANN);
    r.l.apply(tx, &Entry::credits(Holder::wallet(ANN), Holder::wallet(BOB), all)).unwrap();
    assert_eq!(no(r.make(ANN, RIFLE, 0)), CraftError::NotEnoughMoney);
    assert_eq!(r.c.orders_of(ANN).count(), 0);
    assert_eq!(r.l.audit().unwrap(), before);
}

#[test]
fn orders_queue_and_can_be_stopped() {
    let mut r = Rig::new();
    r.learn(ANN, RIFLE);
    for _ in 0..2 {
        r.stock(ANN, RIFLE, 700);
    }
    let money = r.l.credits(ANN);
    let steel = r.kg(ANN, "fine_steel");
    let first = r.make(ANN, RIFLE, 0).unwrap();
    let paid = money - r.l.credits(ANN);
    assert!(paid > 0);
    let second = r.make(ANN, RIFLE, 0).unwrap();
    assert_eq!(r.c.order(first).unwrap().ready, r.c.order(second).unwrap().begins);
    let stop = |r: &mut Rig, id, now| {
        let tx = r.tx();
        r.c.stop(&mut r.l, Ctx { tx, now }, ANN, id)
    };
    // Not begun: everything comes back, quality and all.
    stop(&mut r, second, 1).unwrap();
    assert_eq!(r.l.credits(ANN), money - paid);
    assert_eq!(r.kg(ANN, "fine_steel"), steel / 2);
    assert_eq!(r.c.quality(&r.l, &yard(ANN), "fine_steel"), 700);
    assert_eq!(no(stop(&mut r, second, 1)), CraftError::UnknownOrder);
    // Begun: some material, no licence.
    stop(&mut r, first, 1).unwrap();
    assert_eq!(r.l.credits(ANN), money - paid);
    assert!(r.kg(ANN, "fine_steel") < steel);
    // Finished: too late.
    r.stock(ANN, RIFLE, 700);
    let third = r.make(ANN, RIFLE, 10).unwrap();
    let ready = r.c.order(third).unwrap().ready;
    assert_eq!(no(stop(&mut r, third, ready)), CraftError::Finished);
}

#[test]
fn a_bench_holds_only_so_many_orders_from_one_person() {
    let mut r = Rig::new();
    r.dig(ANN, "ondra_gas", 5000, 500);
    let goods = yard(ANN);
    let by = Maker { who: ANN, goods: &goods };
    let most = r.c.rules().most_orders;
    for i in 0..=most {
        let tx = r.tx();
        let got = r.c.process(&mut r.l, Ctx { tx, now: 0 }, by, BENCH, "resin", 1);
        if i < most { assert_eq!(got.unwrap(), Outcome::Applied) } else { assert_eq!(no(got), CraftError::BenchFull) }
    }
}

#[test]
fn work_by_hand_helps_a_little_and_not_past_a_grade() {
    let mut r = Rig::new();
    let part = "ship.cooler.harrow.1";
    for key in [RIFLE, part] {
        r.learn(ANN, key);
        r.stock(ANN, key, 630);
    }
    let gun = r.make(ANN, RIFLE, 0).unwrap();
    let cooler = r.make(ANN, part, 0).unwrap();
    let work = |r: &mut Rig, id, score, now| {
        let tx = r.tx();
        r.c.work_on(&mut r.l, Ctx { tx, now }, ANN, id, score)
    };
    assert_eq!(no(work(&mut r, cooler, 1000, 0)), CraftError::NotReady);
    work(&mut r, gun, i64::MAX, 0).unwrap();
    work(&mut r, gun, 3, 0).unwrap();
    let ready = r.c.order(gun).unwrap().ready;
    assert_eq!(no(work(&mut r, gun, 1000, ready)), CraftError::Finished);
    work(&mut r, cooler, 1000, ready).unwrap();
    for id in [gun, cooler] {
        r.collect(ANN, id, 9999).unwrap();
    }
    assert_eq!(r.c.made(Crafts::item_of(gun)).unwrap().quality, 680);
    let q = r.c.made(Crafts::item_of(cooler)).unwrap().quality;
    assert_eq!((q, effect::ship_grade(q, r.c.rules().grades)), (649, Grade::C));
}

#[test]
fn taking_things_apart_teaches_and_never_pays() {
    let mut r = Rig::new();
    let steel = |r: &Rig| r.kg(BOB, "hull_plate");
    let needed = r.c.rules().designs[RIFLE].plan.teaches;
    let mut taken = 0;
    while r.c.knows(BOB, RIFLE) < 100 {
        let tx = r.tx();
        let gun = ItemId(tx.0);
        r.l.apply(tx, &Entry::item(world(), yard(BOB), gun)).unwrap();
        let goods = yard(BOB);
        let mine = Maker { who: BOB, goods: &goods };
        let tx = r.tx();
        assert_eq!(no(r.c.take_apart(&mut r.l, tx, Maker { who: ANN, ..mine }, gun, RIFLE)), CraftError::NotYours);
        let tx = r.tx();
        r.c.take_apart(&mut r.l, tx, mine, gun, RIFLE).unwrap();
        let tx = r.tx();
        assert_eq!(no(r.c.take_apart(&mut r.l, tx, mine, gun, RIFLE)), CraftError::NotYours);
        taken += 1;
    }
    assert_eq!(taken, 100u32.div_ceil(needed));
    let takes = r.c.rules().designs[RIFLE].plan.takes.iter().find(|t| t.0 == "hull_plate").unwrap().1;
    assert!(steel(&r) < takes * i64::from(taken));
    // A crafted gun cannot be passed off as something else.
    r.stock(BOB, RIFLE, 500);
    let id = r.make(BOB, RIFLE, 0).unwrap();
    r.collect(BOB, id, 9999).unwrap();
    let goods = yard(BOB);
    let tx = r.tx();
    let got = r.c.take_apart(&mut r.l, tx, Maker { who: BOB, goods: &goods }, Crafts::item_of(id), "gun.ostrell_lr9");
    assert_eq!(no(got), CraftError::NotYours);
    r.l.audit().unwrap();
}

#[test]
fn plans_need_trust_and_cost_less_once_half_known() {
    let mut r = Rig::new();
    let need = r.c.rules().designs[RIFLE].trust;
    let full = r.c.rules().designs[RIFLE].plan_price;
    let tx = r.tx();
    assert_eq!(no(r.c.buy_plan(&mut r.l, tx, ANN, RIFLE, need - 1)), CraftError::NotTrusted);
    let tx = r.tx();
    r.c.teach(&mut r.l, tx, ANN, RIFLE, 50).unwrap();
    let before = r.l.credits(ANN);
    let tx = r.tx();
    r.c.buy_plan(&mut r.l, tx, ANN, RIFLE, need).unwrap();
    assert_eq!(before - r.l.credits(ANN), full / 2);
    // Sent twice by a bad connection: paid once.
    r.c.buy_plan(&mut r.l, tx, ANN, RIFLE, need).unwrap();
    assert_eq!(before - r.l.credits(ANN), full / 2);
    let tx = r.tx();
    assert_eq!(no(r.c.buy_plan(&mut r.l, tx, ANN, RIFLE, need)), CraftError::AlreadyKnown);
}

/// Crash at every save, before and after it reaches the disk, then carry on.
#[test]
fn a_crash_at_any_moment_loses_and_copies_nothing() {
    for fault in [Bad::BeforeCommit, Bad::AfterCommit, Bad::LostReply] {
        let mut r = Rig::new();
        r.learn(ANN, RIFLE);
        r.stock(ANN, RIFLE, 800);
        let make = r.tx();
        let goods = yard(ANN);
        let by = Maker { who: ANN, goods: &goods };
        let id = Crafts::order_of(make);
        let hurt = |r: &mut Rig| r.c.make(&mut r.l, Ctx { tx: make, now: 0 }, by, BENCH, RIFLE);
        r.disk.fail_after(0, fault);
        let _ = hurt(&mut r);
        r.reopen();
        hurt(&mut r).unwrap();
        assert_eq!(r.c.orders_of(ANN).count(), 1);
        assert_eq!(r.kg(ANN, "fine_steel"), 0);
        let take = r.tx();
        r.disk.fail_after(0, fault);
        let _ = r.c.collect(&mut r.l, Ctx { tx: take, now: 9999 }, ANN, id, &goods);
        r.reopen();
        r.c.collect(&mut r.l, Ctx { tx: take, now: 9999 }, ANN, id, &goods).unwrap();
        assert_eq!(r.c.made(Crafts::item_of(id)).unwrap().quality, 800);
        assert_eq!(r.c.orders_of(ANN).count(), 0);
        assert_eq!(r.l.items().count(), 1);
        r.l.audit().unwrap();
    }
}

#[test]
fn a_crate_keeps_the_quality_of_what_is_in_it() {
    let mut l = Ledger::open(MemoryStorage::new()).unwrap();
    let mut c = Crafts::open(&mut l, Rules::standard()).unwrap();
    let shelf = Holder::new(AccountId(7), Place::Store("works.corrin".into()));
    let good = "fine_steel";
    let move_all = |c: &mut Crafts, l: &mut Ledger<MemoryStorage>, tx: u128, p: tl_craft::Packed, entries: Vec<Entry>| {
        l.commit(Batch { tx: TxId(tx), entries, records: p.records() }).unwrap();
        c.packed(p);
    };
    let fine = BTreeMap::from([(good.to_string(), 900)]);
    let dug = Entry::transfer(world(), shelf.clone(), Asset::Bulk(good.into()), 400).to_vec();
    c.commit(&mut l, Batch { tx: TxId(1), entries: dug, records: vec![] }, &fine).unwrap();
    let item = ItemId(99);
    let p = c.filling(&mut l, item, good, 400, &shelf).unwrap();
    move_all(&mut c, &mut l, 2, p, Entry::transfer(shelf.clone(), world(), Asset::Bulk(good.into()), 400).to_vec());
    // Read back from the save, as after a restart.
    let mut c = Crafts::open(&mut l, Rules::standard()).unwrap();
    assert_eq!((c.crate_quality(item), c.crate_quality(ItemId(1))), (900, tl_craft::STANDARD));
    let p = c.opening(&mut l, item, good, 380, &shelf).unwrap();
    move_all(&mut c, &mut l, 3, p, Entry::transfer(world(), shelf.clone(), Asset::Bulk(good.into()), 380).to_vec());
    assert_eq!((c.quality(&l, &shelf, good), c.crate_quality(item)), (900, tl_craft::STANDARD));
}
