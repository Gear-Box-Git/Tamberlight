use tl_core::{AccountId, ItemId};
use tl_market::craft::{self, Knowledge, Material};
use tl_market::refine::{self, Ore};
use tl_market::seen::PriceBook;
use tl_market::*;
use tl_ledger::{Asset, Holder, Place};

const ME: AccountId = AccountId(100);

fn hold() -> Holder {
    Holder::new(ME, Place::Ship(ItemId(1)))
}

fn market() -> Market {
    Market::new(MarketSpec::standard())
}

/// Every figure on the artifact's trade screen (`li_trade`): price, then tonnes.
#[test]
fn opening_prices_match_the_trade_screen() {
    let m = market();
    let places = ["vantry", "corrin_ring", "corrin_yards", "sill_camp"];
    type Row = (&'static str, [Option<(i64, i64)>; 4]);
    let rows: [Row; 7] = [
        ("drinking_water", [Some((18, 940)), Some((64, 22)), Some((41, 310)), Some((9, 2400))]),
        ("core_ice", [Some((112, 60)), Some((96, 180)), Some((104, 35)), Some((38, 1150))]),
        ("cold_medicine", [Some((410, 25)), Some((385, 140)), Some((520, 4)), Some((560, 2))]),
        ("hull_plate", [Some((240, 410)), Some((262, 95)), Some((148, 1900)), Some((290, 20))]),
        ("ondra_fuel", [Some((74, 3100)), Some((81, 1200)), Some((92, 640)), Some((133, 85))]),
        ("salvaged_circuits", [Some((330, 18)), Some((352, 12)), Some((298, 70)), None]),
        ("tea_and_coffee", [Some((88, 150)), Some((61, 720)), Some((126, 9)), Some((131, 6))]),
    ];
    for (good, cells) in rows {
        for (place, cell) in places.iter().zip(cells) {
            let got = m.price(place, good).map(|p| (p, m.stock(place, good).unwrap() / 1000));
            assert_eq!(got, cell, "{good} at {place}");
        }
    }
    // "Price drops as you sell: about 3 for each 10 t."
    let q = m.quote_sell("vantry", "core_ice", 10_000, Condition::Clean, 200).unwrap();
    assert_eq!(q.price_before - q.price_after, 3);
}

#[test]
fn trades_are_refused_for_the_right_reason() {
    let mut m = market();
    let before = m.clone();
    let sell = |m: &mut Market, place: &str, good: &str, kg| m.sell(ME, hold(), place, good, kg, Condition::Clean, 200, 0).unwrap_err();
    assert_eq!(m.buy(ME, hold(), "nowhere", "food", 1, 9).unwrap_err(), MarketError::UnknownPlace);
    assert_eq!(m.buy(ME, hold(), "sill_camp", "salvaged_circuits", 1, 9).unwrap_err(), MarketError::NotTraded);
    assert_eq!(sell(&mut m, "corrin_ring", "spirits", 100), MarketError::Banned);
    assert_eq!(m.buy(ME, hold(), "sill_camp", "cold_medicine", 2_001, i64::MAX).unwrap_err(), MarketError::NotEnoughStock);
    assert_eq!(m.buy(ME, hold(), "sill_camp", "core_ice", 20_000, 700).unwrap_err(), MarketError::PriceMoved);
    assert_eq!(sell(&mut m, "sill_camp", "cold_medicine", 6_001), MarketError::WarehouseFull);
    for bad in [0, -5, i64::MIN] {
        assert_eq!(m.buy(ME, hold(), "vantry", "food", bad, i64::MAX).unwrap_err(), MarketError::BadAmount);
        assert_eq!(sell(&mut m, "vantry", "food", bad), MarketError::BadAmount);
    }
    assert_eq!(m, before);
}

#[test]
fn stolen_goods_sell_for_half_and_tax_comes_off() {
    let m = market();
    let clean = m.quote_sell("vantry", "core_ice", 20_000, Condition::Clean, 1000).unwrap();
    let stolen = m.quote_sell("vantry", "core_ice", 20_000, Condition::Stolen, 1000).unwrap();
    assert_eq!(stolen.gross, clean.gross / 2);
    assert_eq!(clean.tax, (clean.gross + 9) / 10);
    assert_eq!(clean.net + clean.tax, clean.gross);
}

#[test]
fn lampstone_is_contraband_on_the_ring_and_stolen_rods_everywhere() {
    let m = market();
    let bad = |place, good, c| m.is_contraband(place, good, c).unwrap();
    assert!(bad("corrin_ring", "lampstone", Condition::Clean));
    assert!(!bad("vantry", "lampstone", Condition::Clean));
    assert!(!bad("corrin_ring", "lampglass", Condition::Clean));
    assert!(bad("corrin_ring", "lampglass", Condition::Stolen));
    // The Grindstone asks fewer questions, but stolen rods still fetch less than honest ones do at home.
    let sell = |place, c| m.quote_sell(place, "lampglass", 100, c, 0).unwrap().gross;
    assert!(sell("grindstone_station", Condition::Stolen) > sell("sill_camp", Condition::Stolen));
    assert!(sell("grindstone_station", Condition::Stolen) < sell("harrow_refinery", Condition::Clean));
}

#[test]
fn a_refused_commit_changes_nothing() {
    let mut m = market();
    let before = m.clone();
    let out: Result<Receipt, MarketError> = m.transact(|m| m.buy(ME, hold(), "vantry", "food", 500, i64::MAX), |_| Err(MarketError::NotReady));
    assert!(out.is_err());
    assert_eq!(m, before);
}

#[test]
fn an_empty_shelf_becomes_a_shortage() {
    let mut m = market();
    assert!(m.shortages().is_empty());
    m.buy(ME, hold(), "vantry", "core_ice", 60_000, i64::MAX).unwrap();
    let s = &m.shortages()[0];
    assert_eq!((s.place.as_str(), s.good.as_str(), s.short_kg, s.urgency), ("vantry", "core_ice", 60_000, 100));
}

#[test]
fn price_book_keeps_the_newest_and_shows_age() {
    let mut m = market();
    let (mut mine, mut friend) = (PriceBook::default(), PriceBook::default());
    mine.look(&m, "vantry");
    assert!(mine.get("sill_camp", "core_ice").is_none());
    m.buy(ME, hold(), "vantry", "core_ice", 30_000, i64::MAX).unwrap();
    m.step(60);
    friend.look(&m, "vantry");
    friend.look(&m, "sill_camp");
    let old = mine.clone();
    mine.share(&friend);
    assert_eq!(mine.get("vantry", "core_ice").unwrap().minute, 60);
    mine.share(&old);
    assert_eq!(mine.get("vantry", "core_ice").unwrap().minute, 60);
    assert_eq!(mine.compare("core_ice").len(), 2);
}

#[test]
fn bad_market_data_is_refused() {
    let ok = MarketSpec::standard();
    let breaks: [fn(&mut MarketSpec); 5] = [
        |s| s.places[0].works[0].gives[0].1 = 1_001,
        |s| s.places[0].shelves[0].room = i64::MAX,
        |s| s.places[0].shelves[0].empty_price = 1,
        |s| s.places[1].banned.push("food".into()),
        |s| s.places[1].key = "vantry".into(),
    ];
    for b in breaks {
        let mut s = ok.clone();
        b(&mut s);
        assert!(s.check().is_err());
    }
}

fn ore(kg: i64) -> Ore {
    Ore { good: "metal_ore".into(), kg, grade: 600, quality: 500 }
}

#[test]
fn no_refining_method_beats_another_outright() {
    let all = refine::methods();
    assert_eq!(all.len(), 4);
    for a in &all {
        for b in all.iter().filter(|b| b.key != a.key) {
            let time = |m: &refine::Method, t: i64| m.base_minutes + m.minutes_per_tonne * t;
            for t in [1, 50] {
                assert!(!(a.recovery >= b.recovery && a.cost <= b.cost && time(a, t) <= time(b, t)), "{} beats {}", a.key, b.key);
            }
        }
    }
    let rush = all.iter().find(|m| m.key == "rush").unwrap();
    assert!(all.iter().all(|m| rush.cost >= m.cost && rush.recovery <= m.recovery), "a rushed batch costs more and wastes more");
}

#[test]
fn refining_gives_the_published_yield_and_a_little_for_care() {
    for m in refine::methods() {
        let (mut batch, _) = m.start(ME, hold(), &ore(10_000), "hull_plate", 0).unwrap();
        let ready = batch.ready;
        batch.tend(5_000, 1);
        let (batch, why) = batch.collect(hold(), ready - 1).unwrap_err();
        assert_eq!(why, MarketError::NotReady);
        let mut idle = batch.clone();
        idle.tending = 0;
        idle.tend(1000, ready); // too late to help
        assert_eq!(idle.collect(hold(), ready).unwrap().0, 6 * m.recovery);
        assert_eq!(batch.collect(hold(), ready).unwrap().0, 6 * (m.recovery + refine::HAND_BONUS).min(1000));
    }
    let steady = &refine::methods()[1];
    // Splitting a load gains nothing.
    let whole = steady.start(ME, hold(), &ore(1_001), "hull_plate", 0).unwrap().0.kg;
    let halves = steady.start(ME, hold(), &ore(500), "hull_plate", 0).unwrap().0.kg + steady.start(ME, hold(), &ore(501), "hull_plate", 0).unwrap().0.kg;
    assert!(halves <= whole);
    assert_eq!(steady.start(ME, hold(), &ore(1), "hull_plate", 0).unwrap_err(), MarketError::BadAmount);
}

#[test]
fn better_material_makes_a_better_item() {
    let plan = &craft::plans()[0];
    let bench = |q| plan.takes.iter().map(|(g, kg)| Material { good: g.clone(), kg: *kg, quality: q }).collect::<Vec<_>>();
    let mut known = Knowledge::default();
    assert_eq!(plan.make(ME, &hold(), &known, &bench(500), 0).unwrap_err(), MarketError::NotLearned);
    known.earn(&plan.item, 100);
    let make = |q| plan.make(ME, &hold(), &known, &bench(q), 0).unwrap().0;
    assert!(craft::performance(make(900).quality) > craft::performance(make(400).quality));
    assert_eq!(make(900).creator, ME);
    let mut wrong = bench(500);
    wrong[0].kg -= 1;
    assert_eq!(plan.make(ME, &hold(), &known, &wrong, 0).unwrap_err(), MarketError::WrongMaterial);
}

#[test]
fn taking_apart_teaches_once_and_never_profits() {
    for plan in craft::plans() {
        let mut known = Knowledge::default();
        let back = plan.take_apart(&hold(), ItemId(7), &mut known);
        plan.take_apart(&hold(), ItemId(7), &mut known);
        assert_eq!(known.of(&plan.item), plan.teaches);
        for (good, kg) in &plan.takes {
            let got: i64 = back.iter().filter(|m| m.asset == Asset::Bulk(good.clone()) && m.amount > 0 && m.holder == hold()).map(|m| m.amount).sum();
            assert!(got < *kg);
        }
        for n in 0..20 {
            plan.take_apart(&hold(), ItemId(100 + n), &mut known);
        }
        assert_eq!(known.of(&plan.item), craft::FULL_PLAN);
    }
}

#[test]
fn a_saved_market_opens_with_new_data_and_the_books_still_agree() {
    let mut books: std::collections::BTreeMap<(Holder, Asset), i64> = Default::default();
    let mut m = market();
    let mut enter = |entries: Vec<tl_ledger::Entry>| {
        for e in entries {
            *books.entry((e.holder, e.asset)).or_default() += e.amount;
        }
        books.clone()
    };
    enter(m.opening());
    for _ in 0..60 {
        enter(m.step(10));
    }
    assert!(!m.shipments().is_empty());
    assert_eq!(Market::resume(m.spec().clone(), m.state()), (m.clone(), vec![]), "the same data changes nothing");

    let mut spec = m.spec().clone();
    let gone = m.shipments()[0].to.clone();
    let moved = spec.places.iter().position(|p| p.key != gone && p.key != "vantry").unwrap();
    // One place closes, one opens under another name, one drops a shelf and shrinks another.
    spec.places[moved].key = "somewhere_new".into();
    spec.places.retain(|p| p.key != gone);
    let vantry = spec.places.iter_mut().find(|p| p.key == "vantry").unwrap();
    vantry.shelves.retain(|s| s.good != "salvaged_circuits");
    vantry.uses.retain(|s| s.good != "salvaged_circuits");
    let water = vantry.shelves.iter_mut().find(|s| s.good == "drinking_water").unwrap();
    (water.stock, water.room) = (150_000, 200_000);
    spec.check().unwrap();
    let (mut m, entries) = Market::resume(spec, m.state());
    let mut now = enter(entries);
    for day in 0..2 {
        for p in &m.spec().places {
            assert_eq!(now[&(till(&p.key), Asset::Credits)], m.till(&p.key).unwrap(), "{} on day {day}", p.key);
            for s in &p.shelves {
                let held = now.get(&(warehouse(&p.key), Asset::Bulk(s.good.clone()))).copied().unwrap_or(0);
                assert_eq!(held, m.stock(&p.key, &s.good).unwrap(), "{} at {}", s.good, p.key);
                assert!(held <= s.room);
            }
        }
        let shops = |h: &Holder| h.owner == till(&gone).owner || h.owner == till("harrow_refinery").owner && m.till("harrow_refinery").is_none();
        assert!(now.iter().all(|((h, _), n)| *n == 0 || !shops(h)), "nothing is left in a shop that closed");
        for _ in 0..144 {
            now = enter(m.step(10));
        }
    }
}

/// The line on the trade screen: a price for every full hour, twelve at most, and still there after a restart.
#[test]
fn a_shop_remembers_its_prices_of_the_last_hours() {
    let mut m = market();
    assert!(m.past("vantry", "core_ice").is_empty());
    m.step(50);
    assert!(m.past("vantry", "core_ice").is_empty(), "no full hour yet");
    m.step(10);
    assert_eq!(m.past("vantry", "core_ice"), [m.price("vantry", "core_ice").unwrap()]);
    for _ in 0..120 {
        m.step(10);
    }
    let past = m.past("vantry", "core_ice").to_vec();
    assert_eq!((past.len(), past[11]), (12, m.price("vantry", "core_ice").unwrap()));
    assert!(m.past("vantry", "no_such_good").is_empty() && m.past("nowhere", "core_ice").is_empty());
    let (again, _) = Market::resume(MarketSpec::standard(), m.state());
    assert_eq!(again.past("vantry", "core_ice"), past);
    // A world saved before there was any.
    let mut old = serde_json::to_value(m.state()).unwrap();
    for p in old["places"].as_object_mut().unwrap().values_mut() {
        p.as_object_mut().unwrap().remove("past");
    }
    let (again, out) = Market::resume(MarketSpec::standard(), serde_json::from_value(old).unwrap());
    assert!(again.past("vantry", "core_ice").is_empty() && out.is_empty());
}
