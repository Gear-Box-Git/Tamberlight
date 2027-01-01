//! Long simulated runs: does the economy stay in its band, and can anyone cheat it?

use std::collections::BTreeMap;
use tl_core::{AccountId, ItemId, TxId};
use tl_ledger::{Asset, Entry, Holder, Ledger, LedgerError, MemoryStorage, Place};
use tl_market::*;

/// Counts every credit and kilogram. Only the world may go below zero.
#[derive(Default)]
struct Books(BTreeMap<(Holder, Asset), i64>);

/// Players are numbered from 100: the ledger keeps the lowest accounts for itself.
fn who(n: u128) -> AccountId {
    AccountId(100 + n)
}

/// Player `n`'s hold.
fn hold(n: u128) -> Holder {
    Holder::new(who(n), Place::Ship(ItemId(n)))
}

impl Books {
    fn apply(&mut self, entries: &[Entry]) {
        assert_eq!(entries.iter().map(|e| e.amount as i128).sum::<i128>(), 0);
        for e in entries {
            let have = self.0.entry((e.holder.clone(), e.asset.clone())).or_default();
            *have += e.amount;
            assert!(e.holder == world() || *have >= 0, "overdrawn by {e:?}");
        }
    }
    fn get(&self, h: Holder, a: Asset) -> i64 {
        self.0.get(&(h, a)).copied().unwrap_or(0)
    }
    fn credits(&self, n: u128) -> i64 {
        self.get(Holder::wallet(who(n)), Asset::Credits)
    }
    fn goods(&self, n: u128) -> Vec<(String, i64)> {
        let me = hold(n);
        self.0
            .iter()
            .filter_map(|((h, a), kg)| match a {
                Asset::Bulk(g) if *h == me && *kg > 0 => Some((g.clone(), *kg)),
                _ => None,
            })
            .collect()
    }
    /// The market's own copy must match the books exactly.
    fn check(&self, m: &Market) {
        for p in &m.spec().places {
            assert_eq!(self.get(till(&p.key), Asset::Credits), m.till(&p.key).unwrap(), "{} till", p.key);
            for s in &p.shelves {
                let kg = m.stock(&p.key, &s.good).unwrap();
                assert!((0..=s.room).contains(&kg), "{} {} {kg}", p.key, s.good);
                assert_eq!(self.get(warehouse(&p.key), Asset::Bulk(s.good.clone())), kg, "{} {}", p.key, s.good);
            }
        }
        let mut aboard: BTreeMap<&str, i64> = BTreeMap::new();
        for s in m.shipments() {
            *aboard.entry(&s.good).or_default() += s.kg;
        }
        for (g, kg) in aboard {
            assert_eq!(self.get(freight(), Asset::Bulk(g.into())), kg, "{g} aboard freighters");
        }
    }
}

struct Rng(u64);
impl Rng {
    fn below(&mut self, n: u64) -> u64 {
        self.0 ^= self.0 << 13;
        self.0 ^= self.0 >> 7;
        self.0 ^= self.0 << 17;
        self.0 % n
    }
}

fn start() -> (Market, Books) {
    let m = Market::new(MarketSpec::standard());
    let mut b = Books::default();
    b.apply(&m.opening());
    (m, b)
}

fn fund(b: &mut Books, n: u128, credits: i64) {
    b.apply(&Entry::credits(world(), Holder::wallet(who(n)), credits));
}

/// Best trip for a 24-tonne hold, buying what the wallet allows: (good, from, to, kg).
fn best_trip(m: &Market, wallet: i64, tax: i64) -> Option<(String, String, String, i64)> {
    let mut best = (0, None);
    for a in &m.spec().places {
        for s in &a.shelves {
            let stock = m.stock(&a.key, &s.good).unwrap();
            // At worst they pay the empty-shelf price, so this much is always affordable.
            let kg = 24_000.min(stock).min(wallet * 1000 / s.empty_price);
            let Ok(buy) = m.quote_buy(&a.key, &s.good, kg) else { continue };
            for b in &m.spec().places {
                let Ok(sell) = m.quote_sell(&b.key, &s.good, kg, Condition::Clean, tax) else { continue };
                // Fuel and docking for one trip, from the trade screen.
                let profit = sell.net - buy.gross - 190;
                if profit > best.0 {
                    best = (profit, Some((s.good.clone(), a.key.clone(), b.key.clone(), kg)));
                }
            }
        }
    }
    best.1
}

fn best_buyer(m: &Market, good: &str, kg: i64, tax: i64) -> Option<String> {
    let offer = |p: &str| m.quote_sell(p, good, kg, Condition::Clean, tax).ok().map(|q| q.net);
    m.spec().places.iter().filter_map(|p| Some((offer(&p.key)?, p.key.clone()))).max().map(|x| x.1)
}

struct Run {
    lowest: i64,
    highest: i64,
    end: i64,
    earned: Vec<i64>,
    /// Steps each shelf, by place and good, stood empty.
    bare: BTreeMap<(String, String), i64>,
}

/// `traders` fly the best trip they can find, each taking 30 minutes, day and night. `raids` is the
/// chance in 1000 that a freighter is lost each step.
fn simulate(days: i64, traders: usize, raids: u64, tax: i64) -> Run {
    let (mut m, mut b) = start();
    let mut rng = Rng(7);
    let mut holds: Vec<Option<(String, String, i64)>> = vec![None; traders];
    for n in 0..traders {
        fund(&mut b, n as u128, 8_450);
    }
    let mut run = Run { lowest: 1000, highest: 1000, end: 0, earned: vec![], bare: BTreeMap::new() };
    for step in 0..days * 144 {
        b.apply(&m.step(10));
        for s in m.shipments().to_vec() {
            if rng.below(1000) < raids {
                b.apply(&m.lose_shipment(s.id, world()).unwrap());
            }
        }
        for (n, load) in holds.iter_mut().enumerate() {
            if step as usize % 3 != n % 3 {
                continue;
            }
            let me = who(n as u128);
            if let Some((good, to, kg)) = load.take() {
                // Someone may have got there first; then try whoever pays best now.
                let to = match m.quote_sell(&to, &good, kg, Condition::Clean, tax) {
                    Ok(_) => Some(to),
                    Err(_) => best_buyer(&m, &good, kg, tax),
                };
                match to {
                    Some(to) => b.apply(&m.sell(me, hold(n as u128), &to, &good, kg, Condition::Clean, tax, 0).unwrap().entries),
                    None => *load = Some((good, String::new(), kg)),
                }
            } else if step > days * 144 - 36 {
                // Finish with an empty hold, so the wallet tells the whole story.
            } else if let Some((good, from, to, kg)) = best_trip(&m, b.credits(n as u128), tax) {
                let r = m.buy(me, hold(n as u128), &from, &good, kg, i64::MAX).unwrap();
                b.apply(&r.entries);
                *load = Some((good, to, kg));
            }
        }
        if step % 144 == 0 {
            b.check(&m);
        }
        let ix = m.price_index();
        run.lowest = run.lowest.min(ix);
        run.highest = run.highest.max(ix);
        for p in &m.spec().places {
            for s in p.shelves.iter().filter(|s| m.stock(&p.key, &s.good) == Some(0)) {
                *run.bare.entry((p.key.clone(), s.good.clone())).or_default() += 1;
            }
        }
    }
    b.check(&m);
    run.end = m.price_index();
    run.earned = (0..traders).map(|n| b.credits(n as u128) - 8_450).collect();
    println!(
        "{days} days, {traders} traders, raids {raids}: index {}..{} end {}, traders earn {:?}..{:?} a day",
        run.lowest,
        run.highest,
        run.end,
        run.earned.iter().min().map(|e| e / days),
        run.earned.iter().max().map(|e| e / days)
    );
    for p in &m.spec().places {
        let row: Vec<_> = p.shelves.iter().map(|s| format!("{} {}/{}", s.good, m.price(&p.key, &s.good).unwrap(), s.price)).collect();
        println!("  {} till {}: {}", p.key, m.till(&p.key).unwrap(), row.join(", "));
    }
    run
}

/// The set band: a month never moves the average price by more than a quarter.
const BAND: std::ops::RangeInclusive<i64> = 750..=1250;

fn in_band(r: &Run) {
    assert!(BAND.contains(&r.lowest) && BAND.contains(&r.highest), "index {}..{}", r.lowest, r.highest);
}

#[test]
fn quiet_month_stays_in_band() {
    in_band(&simulate(30, 0, 0, 200));
}

#[test]
fn busy_month_stays_in_band() {
    let r = simulate(30, 40, 2, 200);
    in_band(&r);
    assert!(r.earned.iter().all(|e| *e > 0), "an honest trader lost money");
}

#[test]
fn a_year_does_not_drift() {
    let month = simulate(30, 10, 2, 200);
    let year = simulate(365, 10, 2, 200);
    in_band(&year);
    assert!((year.end - month.end).abs() < 100, "drifted from {} to {}", month.end, year.end);
}

#[test]
fn raids_make_shortages_but_not_a_runaway() {
    let calm = simulate(30, 0, 0, 200);
    let raided = simulate(30, 0, 15, 1000);
    assert!(raided.end > calm.end, "raids should cost everyone");
    in_band(&raided);
}

/// With no raids, no shop stands empty for more than a fifth of the time, whoever else is trading.
#[test]
fn quiet_shops_stay_stocked() {
    for traders in [0, 10] {
        let bare = simulate(30, traders, 0, 200).bare;
        let short: Vec<_> = bare.iter().filter(|(_, steps)| **steps > 30 * 144 / 5).collect();
        assert!(short.is_empty(), "{traders} traders, empty steps of {}: {short:?}", 30 * 144);
    }
}

/// More traders share the same gaps, so income per head falls instead of money piling up.
#[test]
fn crowding_lowers_income() {
    let total = |r: &Run| r.earned.iter().sum::<i64>();
    let (few, many) = (simulate(30, 5, 0, 200), simulate(30, 60, 0, 200));
    assert!(total(&many) / 60 < total(&few) / 5);
}

/// Any order of buying and selling at a standstill, split any way, at no tax, never makes a credit.
#[test]
fn churning_one_shop_never_pays() {
    let mut rng = Rng(99);
    for round in 0..200 {
        let (mut m, mut b) = start();
        let place = m.spec().places[rng.below(6) as usize].key.clone();
        fund(&mut b, 1, 10_000_000);
        for _ in 0..60 {
            let p = m.spec().places.iter().find(|p| p.key == place).unwrap();
            let good = p.shelves[rng.below(p.shelves.len() as u64) as usize].good.clone();
            let kg = 1 + rng.below(if round % 2 == 0 { 30 } else { 200_000 }) as i64;
            let done = if rng.below(2) == 0 {
                m.buy(who(1), hold(1), &place, &good, kg, i64::MAX)
            } else {
                let mine = b.goods(1).iter().find(|g| g.0 == good).map_or(0, |g| g.1);
                m.sell(who(1), hold(1), &place, &good, kg.min(mine), Condition::Clean, 0, 0)
            };
            if let Ok(r) = done {
                b.apply(&r.entries);
            }
        }
        for (good, kg) in b.goods(1) {
            // The till is capped, so sell back in small lots.
            let mut left = kg;
            while left > 0 {
                let lot = left.min(1 + rng.below(20_000) as i64);
                match m.sell(who(1), hold(1), &place, &good, lot, Condition::Clean, 0, 0) {
                    Ok(r) => b.apply(&r.entries),
                    Err(_) => break,
                }
                left -= lot;
            }
        }
        assert!(b.credits(1) <= 10_000_000, "made {} from nothing", b.credits(1) - 10_000_000);
        b.check(&m);
    }
}

/// Buying a town's whole shelf, sitting on it for a day and selling back should not beat honest hauling.
#[test]
fn cornering_a_shelf_is_a_poor_living() {
    let honest = *simulate(30, 40, 0, 200).earned.iter().max().unwrap() / 30;
    for place in MarketSpec::standard().places {
        for s in &place.shelves {
            let (mut m, mut b) = start();
            for _ in 0..144 {
                b.apply(&m.step(10));
            }
            fund(&mut b, 1, 100_000_000);
            for _ in 0..10 {
                let kg = m.stock(&place.key, &s.good).unwrap();
                b.apply(&m.buy(who(1), hold(1), &place.key, &s.good, kg, i64::MAX).unwrap().entries);
                for _ in 0..144 {
                    b.apply(&m.step(10));
                }
                for (good, mut kg) in b.goods(1) {
                    while kg > 0 {
                        let lot = kg.min(5_000);
                        let Ok(r) = m.sell(who(1), hold(1), &place.key, &good, lot, Condition::Clean, 200, 0) else { break };
                        b.apply(&r.entries);
                        kg -= lot;
                    }
                }
            }
            let profit = (b.credits(1) - 100_000_000) / 10;
            assert!(profit < honest, "{} {}: {profit} a day against {honest} honest", place.key, s.good);
        }
    }
}

/// Someone who only buys lampstone, melts it at the refinery and sells the rods, day and night, with
/// every batch perfectly tended. It should pay, but not so well that nobody does anything else.
#[test]
fn melting_lampstone_is_a_living_not_a_gold_mine() {
    for (place, method) in ["harrow_refinery", "vantry"].into_iter().flat_map(|p| tl_market::refine::methods_at(p, "lampstone").into_iter().map(move |m| (p, m))) {
        let (mut m, mut b) = start();
        fund(&mut b, 1, 1_000_000);
        let days = 10;
        let mut furnace: Option<tl_market::refine::Batch> = None;
        for step in 0..days * 144 {
            b.apply(&m.step(10));
            let now = m.minute();
            match furnace.take() {
                Some(batch) if now < batch.ready + 60 => furnace = Some(batch),
                Some(batch) => {
                    let (kg, e) = batch.collect(hold(1), now).unwrap();
                    b.apply(&e);
                    // An hour of flying there and back is in the wait above.
                    if let Some(to) = best_buyer(&m, "lampglass", kg, 200) {
                        b.apply(&m.sell(who(1), hold(1), &to, "lampglass", kg, Condition::Clean, 200, 0).unwrap().entries);
                    }
                }
                None if step < days * 144 - 36 => {
                    let Ok(r) = m.buy(who(1), hold(1), place, "lampstone", 24_000, i64::MAX) else { continue };
                    b.apply(&r.entries);
                    let ore = tl_market::refine::Ore { good: "lampstone".into(), kg: 24_000, grade: 12, quality: 500 };
                    let (mut batch, e) = method.start(who(1), hold(1), &ore, "lampglass", now).unwrap();
                    batch.tend(1000, now);
                    b.apply(&e);
                    furnace = Some(batch);
                }
                None => {}
            }
        }
        b.check(&m);
        let profit = (b.credits(1) - 1_000_000) / days;
        println!("{place}, {}: {profit} a day", method.key);
        assert!(profit < 30_000, "{place}, {}: {profit} a day", method.key);
        assert!(method.key != "steady_melt" || profit > 5_000, "{profit} a day is not worth the trouble");
    }
}

/// Everyone wants to cross on the same day. Rods get dear, and then come back down.
#[test]
fn a_rush_on_rods_passes() {
    let (mut m, mut b) = start();
    fund(&mut b, 1, 1_000_000_000);
    let mut dearest = 0;
    let mut turned_away = 0;
    for step in 0..20 * 144 {
        b.apply(&m.step(10));
        // Ten days in, one day of 48 Terns an hour filling up for a crossing, wherever there is most.
        if (1440..1584).contains(&step) {
            for _ in 0..8 {
                let at = m.spec().places.iter().map(|p| p.key.clone()).max_by_key(|p| m.stock(p, "lampglass")).unwrap();
                match m.buy(who(1), hold(1), &at, "lampglass", 28, i64::MAX) {
                    Ok(r) => b.apply(&r.entries),
                    Err(_) => turned_away += 1,
                }
            }
            dearest = dearest.max(m.price("vantry", "lampglass").unwrap());
        }
    }
    b.check(&m);
    let end = m.price("vantry", "lampglass").unwrap();
    println!("rods in Vantry: {dearest} at worst, {end} ten days on, {turned_away} buyers of 1152 turned away");
    assert!(dearest > 50_000 && (35_000..55_000).contains(&end));
    assert!(turned_away < 1152 / 4);
}

/// Stolen goods can be dumped at half price until the shop is full or broke, and then no more.
#[test]
fn dumping_stolen_goods_runs_dry() {
    let (mut m, mut b) = start();
    b.apply(&Entry::transfer(world(), hold(1), Asset::Bulk("hull_plate".into()), 100_000_000));
    let mut paid = 0;
    for _ in 0..144 {
        b.apply(&m.step(10));
        while let Ok(r) = m.sell(who(1), hold(1), "vantry", "hull_plate", 5_000, Condition::Stolen, 200, 0) {
            paid += r.quote.net;
            b.apply(&r.entries);
        }
    }
    let shelf = MarketSpec::standard().places[0].shelves.iter().find(|s| s.good == "hull_plate").unwrap().clone();
    assert!(paid < shelf.price * shelf.room / 1000 / 2, "paid {paid}");
    b.check(&m);
}

/// The same trades through the real ledger, with a player who cannot always afford them.
#[test]
fn the_real_ledger_agrees() {
    #[derive(Debug)]
    enum Failed {
        Market(MarketError),
        Ledger(LedgerError),
    }
    impl From<MarketError> for Failed {
        fn from(e: MarketError) -> Self {
            Self::Market(e)
        }
    }
    let mut m = Market::new(MarketSpec::standard());
    let mut l = Ledger::open(MemoryStorage::new()).unwrap();
    let me = who(50);
    let mut tx = 0;
    let mut next = || {
        tx += 1;
        TxId(tx)
    };
    l.apply(next(), &m.opening()).unwrap();
    l.apply(next(), &Entry::credits(world(), Holder::wallet(me), 2_000)).unwrap();
    let mut rng = Rng(5);
    let (mut done, mut broke) = (0, 0);
    for _ in 0..1_000 {
        let e = m.step(10);
        l.apply(next(), &e).unwrap();
        let kg = 1 + rng.below(9_000) as i64;
        let selling = rng.below(2) == 0;
        let id = next();
        let r: Result<Receipt, Failed> = m.transact(
            |m| match selling {
                true => m.sell(me, hold(50), "vantry", "food", kg, Condition::Clean, 200, 0),
                false => m.buy(me, hold(50), "vantry", "food", kg, i64::MAX),
            },
            |r| l.apply(id, &r.entries).map_err(Failed::Ledger),
        );
        match r {
            Ok(_) => done += 1,
            Err(Failed::Ledger(LedgerError::NotHeld { .. })) => broke += 1,
            Err(Failed::Market(MarketError::WarehouseFull | MarketError::ShopOutOfMoney)) => {}
            Err(e) => panic!("{e:?}"),
        }
        for p in &m.spec().places {
            assert_eq!(l.balance(&till(&p.key), &Asset::Credits), m.till(&p.key).unwrap());
            for s in &p.shelves {
                assert_eq!(l.balance(&warehouse(&p.key), &Asset::Bulk(s.good.clone())), m.stock(&p.key, &s.good).unwrap());
            }
        }
    }
    assert!(done > 50 && broke > 50, "{done} done, {broke} refused");
    l.audit().unwrap();
}
