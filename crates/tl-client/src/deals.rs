//! Turns the server's shop, contract and trade news into what the screens show. The words come from
//! `data/`. Scripts ask for deals with ordinary requests; crates are named by their id as text.

use serde_json::{json, Value};
use std::path::Path;
use tl_core::deal::*;
use tl_jobs::{Content, MOST_SWAPPED};
use tl_market::{
    refine::{methods, Method},
    MarketSpec,
};

#[derive(Default)]
pub struct Deals {
    content: Content,
    market: Option<MarketSpec>,
    methods: Vec<Method>,
    /// The `deals` key of the interface's state. Empty until the server says trade is open.
    shown: Value,
}

impl Deals {
    pub fn load(data: &Path) -> Result<Self, String> {
        let content = Content::load(data).map_err(|e| e.to_string())?;
        let path = data.join("market/places.ron");
        let text = std::fs::read_to_string(&path).map_err(|e| format!("{}: {e}", path.display()))?;
        Ok(Self { content, market: Some(MarketSpec::from_ron(&text)?), methods: methods(), shown: json!({}) })
    }

    /// Forget the last server.
    pub fn clear(&mut self) {
        self.shown = json!({});
    }

    pub fn shown(&self) -> &Value {
        &self.shown
    }

    /// Returns what to tell scripts at once, if anything. Everything else is in `shown`.
    pub fn hear(&mut self, news: &DealNews) -> Option<Value> {
        match news {
            DealNews::Open => self.shown["open"] = true.into(),
            DealNews::Shop(s) => self.shown["shop"] = self.shop(s),
            DealNews::Stalls { place, listings, orders, stored, gear } => {
                // Scripts know the names of designs.
                let made = |g: &GearCard| json!({ "item": g.item, "design": g.design, "quality": g.quality, "maker": g.maker, "condition": part(g.condition), "parts": g.parts, "worth": g.worth });
                let listings: Vec<_> = listings.iter().map(|l| json!({ "id": l.id, "name": self.good(&l.good), "condition": part(l.condition), "price": l.price, "seller": l.seller, "mine": l.mine, "good": l.good, "gear": l.gear.as_ref().map(made) })).collect();
                let orders: Vec<_> = orders.iter().map(|o| json!({ "id": o.id, "good": o.good, "name": self.good(&o.good), "price": o.price, "left": o.left, "buyer": o.buyer, "mine": o.mine, "ends": o.ends })).collect();
                self.shown["stalls"] = json!({ "place": self.place(place), "listings": listings, "orders": orders, "stored": self.crates(stored), "gear": gear.iter().map(made).collect::<Vec<_>>() });
            }
            DealNews::Contracts { open, sites, wanted } => {
                let open: Vec<_> = open.iter().map(|c| self.contract(c)).collect();
                let sites: Vec<_> = sites.iter().map(|s| json!({ "key": s, "name": self.site(s) })).collect();
                self.shown["contracts"] = json!({ "open": open, "sites": sites, "wanted": wanted });
            }
            DealNews::Works(w) => self.shown["works"] = self.works(w),
            DealNews::Ships { for_sale, mine, rovers, my_rovers } => {
                let for_sale: Vec<_> = for_sale.iter().map(|r| { let mut s = ship(&r.model); s["price"] = r.price.into(); s }).collect();
                let mine: Vec<_> = mine.iter().map(|o| { let mut s = ship(&o.model); (s["ship"], s["in_store"], s["back"]) = (json!(o.ship), o.in_store.into(), json!(o.back)); s }).collect();
                let rovers: Vec<_> = rovers.iter().map(|r| { let mut s = rover(&r.model); s["price"] = r.price.into(); s }).collect();
                let my_rovers: Vec<_> = my_rovers.iter().map(|o| {
                    let mut s = rover(&o.model);
                    (s["rover"], s["in_store"], s["back"], s["fetch"], s["loaded"]) = (json!(o.rover), o.in_store.into(), o.back.into(), o.fetch.into(), o.loaded.into());
                    s
                }).collect();
                self.shown["ships"] = json!({ "for_sale": for_sale, "mine": mine, "rovers": rovers, "my_rovers": my_rovers });
            }
            DealNews::SwapAsked { by } => return Some(json!({ "type": "SwapAsked", "by": by.0 })),
            DealNews::Swap(s) => {
                let side = |s: &SwapSide| json!({ "credits": s.credits, "crates": self.crates(&s.crates), "agreed": s.agreed });
                let (mine, theirs) = (side(&s.mine), side(&s.theirs));
                self.shown["swap"] = json!({ "with": s.with.0, "rev": s.rev, "mine": mine, "theirs": theirs, "can_offer": self.crates(&s.can_offer) });
            }
            DealNews::SwapOver { done } => {
                self.shown["swap"] = json!({});
                return Some(json!({ "type": "SwapOver", "done": done }));
            }
        }
        None
    }

    fn good(&self, key: &str) -> String {
        self.content.goods.get(key).map_or_else(|| key.to_owned(), |g| g.name.clone())
    }
    fn place(&self, key: &str) -> String {
        let known = self.market.iter().flat_map(|m| &m.places).find(|p| p.key == key);
        known.map_or_else(|| key.to_owned(), |p| p.name.clone())
    }
    fn site(&self, key: &str) -> String {
        self.content.sites.get(key).map_or_else(|| key.to_owned(), |s| s.name.clone())
    }

    fn crates(&self, all: &[OwnCrate]) -> Vec<Value> {
        let show = |c: &OwnCrate| {
            let by_hand = self.content.goods.get(&c.good).is_none_or(|g| g.by_hand);
            json!({
                "item": c.item,
                "good": self.content.traded(&c.good),
                "kind": c.good,
                "name": self.good(&c.good),
                "condition": part(c.condition),
                "aboard": c.aboard,
                "worth": c.worth,
                "by_hand": by_hand,
            })
        };
        all.iter().map(show).collect()
    }

    /// The best that can be made with a good between this shop and one that was seen: bought here and sold there, or the
    /// other way round. By the prices and stocks as they were seen, so it is only as true as they still are.
    /// `costs` and `takes` are for one crate, two and so on. Nothing where every way loses.
    fn trip(&self, s: &Shop, r: &ShelfRow) -> Option<Value> {
        let shelf = |place: &str| self.market.as_ref()?.places.iter().find(|p| p.key == place)?.shelves.iter().find(|x| x.good == r.good);
        let here = shelf(&s.place)?;
        let taxed = |gross: i64| gross - (gross * s.tax_bp + 9_999) / 10_000;
        let mut best: Option<(i64, Value)> = None;
        for x in s.seen.iter().filter(|x| x.good == r.good && x.place != s.place) {
            let Some(there) = shelf(&x.place) else { continue };
            for out in [true, false] {
                let pair = |n: usize| {
                    let kg = r.crate_kg * n as i64;
                    Some(if out { (*r.buy.get(n - 1)?, taxed(there.pays(x.stock_kg, kg)?)) } else { (there.costs(x.stock_kg, kg)?, taxed(here.pays(r.stock_kg, kg)?)) })
                };
                let all: Vec<(i64, i64)> = (1..=MOST_SWAPPED).map_while(pair).collect();
                let gain = all.iter().map(|(cost, take)| take - cost).max().unwrap_or(0);
                if gain > best.as_ref().map_or(0, |b| b.0) {
                    let (costs, takes): (Vec<i64>, Vec<i64>) = all.into_iter().unzip();
                    best = Some((gain, json!({ "out": out, "key": x.place, "name": self.place(&x.place), "age": x.age, "costs": costs, "takes": takes })));
                }
            }
        }
        best.map(|b| b.1)
    }

    fn shop(&self, s: &Shop) -> Value {
        let shelves: Vec<_> = s
            .shelves
            .iter()
            .map(|r| {
                // Every place that trades in it, so that a price nobody has looked at yet shows as unknown.
                let elsewhere = self.market.iter().flat_map(|m| &m.places).filter(|p| p.key != s.place && p.shelves.iter().any(|x| x.good == r.good));
                let mut places = vec![json!({ "name": self.place(&s.place), "price": r.price, "stock": r.stock_kg, "age": 0, "here": true, "open": true })];
                places.extend(elsewhere.map(|p| {
                    let seen = s.seen.iter().find(|x| x.place == p.key && x.good == r.good);
                    json!({ "name": p.name, "price": seen.map(|x| x.price), "stock": seen.map(|x| x.stock_kg), "age": seen.map(|x| x.age), "here": false, "open": s.ports.contains(&p.key) })
                }));
                json!({
                    "good": r.good,
                    "kind": r.sold_as,
                    "name": self.good(&r.good),
                    "crate_kg": r.crate_kg,
                    "stock": r.stock_kg,
                    "room": r.room_kg,
                    "price": r.price,
                    "buy": r.buy,
                    "sell": r.sell,
                    "bring": r.bring,
                    "places": places,
                    "past": r.past,
                    "trip": self.trip(s, r),
                })
            })
            .collect();
        json!({ "place": self.place(&s.place), "outpost": s.outpost.as_deref().map(|o| self.site(o)), "tax": s.tax_bp as f64 / 10_000.0, "furnace": s.furnace, "ships": s.place == "corrin_ring" && s.outpost.is_none(), "shelves": shelves, "crates": self.crates(&s.crates), "cargo": self.crates(&s.cargo) })
    }

    fn works(&self, w: &Works) -> Value {
        let method = |key: &str| self.methods.iter().find(|m| m.key == key).map_or(key, |m| m.name.as_str()).to_owned();
        // Rods come 40 kg to a crate, so the kilograms alone do not say how many there will be.
        let crate_kg = |good: &str| self.content.goods.get(self.content.freight(good)).map_or(1, |g| (g.crate_mass_kg.round() as i64).max(1));
        let melts: Vec<_> = w
            .melts
            .iter()
            .map(|m| {
                let how = self.methods.iter().find(|x| x.key == m.method);
                let kept = w.kept.iter().find(|(g, _)| *g == m.gives).map_or(0, |k| k.1);
                json!({
                    "key": format!("{}:{}", m.good, m.method), "method": m.method, "name": method(&m.method),
                    "good": m.good, "from": self.good(&m.good), "gives": self.good(&m.gives),
                    "recovery": how.map_or(0.0, |x| x.recovery as f64 / 1000.0), "per_tonne": m.per_tonne,
                    "crate_kg": crate_kg(&m.gives), "kept": kept, "fee": m.fee, "kg": m.kg, "minutes": m.minutes,
                })
            })
            .collect();
        let batches: Vec<_> = w.batches.iter().map(|b| json!({ "id": b.id, "method": method(&b.method), "gives": self.good(&b.gives), "kg": b.kg, "more_kg": b.more_kg, "wants": b.wants, "left": b.left, "takes": b.takes })).collect();
        json!({ "place": self.place(&w.place), "melts": melts, "crates": self.crates(&w.crates), "batches": batches })
    }

    fn contract(&self, c: &ContractCard) -> Value {
        let def = self.content.contracts.get(&c.form.kind);
        let mut goods: Vec<(String, usize)> = vec![];
        for g in &c.goods {
            let name = self.good(g);
            match goods.iter_mut().find(|(n, _)| *n == name) {
                Some((_, n)) => *n += 1,
                None => goods.push((name, 1)),
            }
        }
        json!({
            "id": c.id,
            "title": def.map_or(c.form.kind.as_str(), |d| d.title.as_str()),
            "summary": def.map_or("", |d| d.summary.as_str()),
            "about": c.form.about,
            "poster": c.poster,
            "mine": c.mine,
            "ends": c.ends,
            "from": self.site(&c.form.from),
            "to": self.site(&c.form.to),
            "pay": c.form.flat,
            "share": f64::from(c.form.share_bp) / 10_000.0,
            "least_share": c.form.least_share,
            "costs": c.form.costs,
            "bond": c.form.bond,
            "hours": c.form.hours,
            "kind": c.form.kind,
            "count": c.form.count,
            "goods": goods.into_iter().map(|(name, n)| json!({ "name": name, "count": n })).collect::<Vec<_>>(),
        })
    }
}

/// What a buyer wants to know about a model.
fn ship(model: &str) -> Value {
    let about = tl_market::ships::ships().into_iter().find(|s| s.model == model).map_or(String::new(), |s| s.about);
    let cabin = tl_sim::cabin::cabin(model);
    let pull = |s: &tl_flight::ShipSpec| s.main.thrust / (s.dry_mass + s.fuel_capacity) / 9.806_65;
    let (name, maker, length, pull) = tl_sim::cabin::ship_spec(model).map_or((model, "", 0.0, 0.0), |s| (s.name.as_str(), s.maker.as_str(), s.size.x, pull(s)));
    json!({
        "model": model, "name": name, "maker": maker, "about": about, "length": length, "pull": pull,
        "crates": cabin.map_or(0, |c| c.crates.len()), "seats": cabin.map_or(0, |c| c.seats.len()),
    })
}

/// The same for a rover. `speed` is in km/h.
fn rover(model: &str) -> Value {
    let about = tl_market::ships::rovers().into_iter().find(|s| s.model == model).map_or(String::new(), |s| s.about);
    let Some(s) = tl_sim::rover::rover_spec(model) else { return json!({ "model": model, "name": model, "about": about }) };
    json!({
        "model": model, "name": s.shape.name, "maker": s.shape.maker, "about": about, "length": s.length(), "mass": s.drive.mass,
        "speed": s.drive.top_speed * 3.6, "crates": 1, "seats": s.shape.seats.len(), "crate_size": s.shape.bed.size,
    })
}

/// Thousandths as 0 to 1.
fn part(condition: u16) -> f64 {
    f64::from(condition) / 1000.0
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::wire;
    use tl_core::{msg::Action, ItemId};

    const BIG: ItemId = ItemId(u128::MAX - 5);

    fn deals() -> Deals {
        Deals::load(Path::new(concat!(env!("CARGO_MANIFEST_DIR"), "/../../data"))).unwrap()
    }
    fn tea() -> OwnCrate {
        OwnCrate { item: BIG, good: "tea_and_coffee_tonne".into(), condition: 900, aboard: true, worth: Some(50) }
    }

    #[test]
    fn ships_for_sale_say_what_they_carry() {
        let mut d = deals();
        let own = OwnShip { ship: BIG, model: "tern".into(), in_store: false, back: None };
        d.hear(&DealNews::Ships { for_sale: vec![ShipRow { model: "wren".into(), price: 46_000 }], mine: vec![own], rovers: vec![ShipRow { model: "cob".into(), price: 12_000 }], my_rovers: vec![OwnRover { rover: BIG, model: "cob".into(), in_store: true, back: 7_200, fetch: 0, loaded: false }] });
        let s = &d.shown()["ships"];
        let wren = &s["for_sale"][0];
        assert_eq!((&wren["name"], &wren["price"], &wren["crates"], &wren["seats"]), (&json!("Wren"), &json!(46_000), &json!(2), &json!(2)));
        assert_eq!((&s["mine"][0]["name"], &s["mine"][0]["back"]), (&json!("Tern"), &Value::Null));
        let bring = wire::from_script::<Action>(json!({ "type": "Deal", "value": { "type": "BringShip", "ship": s["mine"][0]["ship"] } })).unwrap();
        assert_eq!(bring, Action::Deal(DealAsk::BringShip { ship: BIG }));
        assert_eq!((&s["rovers"][0]["name"], &s["rovers"][0]["price"], &s["rovers"][0]["seats"]), (&json!("Cob"), &json!(12_000), &json!(2)));
        let bring = wire::from_script::<Action>(json!({ "type": "Deal", "value": { "type": "BringRover", "rover": s["my_rovers"][0]["rover"] } })).unwrap();
        assert_eq!(bring, Action::Deal(DealAsk::BringRover { rover: BIG }));
        let tend = wire::from_script::<Action>(json!({ "type": "Deal", "value": { "type": "Tend", "id": 9, "hotter": true } })).unwrap();
        assert_eq!(tend, Action::Deal(DealAsk::Tend { id: 9, hotter: true }));
    }

    #[test]
    fn a_shop_reads_well_and_its_crates_can_be_sold() {
        let mut d = deals();
        let row = ShelfRow { good: "tea_and_coffee".into(), sold_as: "tea_and_coffee_tonne".into(), crate_kg: 1000, stock_kg: 720_000, room_kg: 1_200_000, price: 61, buy: vec![61, 123], sell: Some(59), bring: vec![53], past: vec![58, 60] };
        let seen = SeenPrice { place: "vantry".into(), good: row.good.clone(), price: 88, stock_kg: 150_000, age: 12 };
        assert_eq!(d.hear(&DealNews::Shop(Shop { place: "corrin_ring".into(), outpost: None, minute: 20, tax_bp: 200, furnace: false, shelves: vec![row], crates: vec![tea()], cargo: vec![], ports: vec!["corrin_ring".into(), "vantry".into()], seen: vec![seen] })), None);
        let shop = &d.shown()["shop"];
        assert_eq!((&shop["place"], &shop["tax"]), (&json!("Corrin Ring"), &json!(0.02)));
        let places = shop["shelves"][0]["places"].as_array().unwrap();
        assert_eq!((&places[0]["name"], &places[0]["here"]), (&json!("Corrin Ring"), &json!(true)));
        let vantry = places.iter().find(|p| p["name"] == "Vantry").unwrap();
        assert_eq!((&vantry["price"], &vantry["age"]), (&json!(88), &json!(12)));
        assert!(places.iter().any(|p| p["price"].is_null()), "places not seen yet are listed without a price");
        let yards = places.iter().find(|p| p["name"] == "Corrin Yards").unwrap();
        assert_eq!((&vantry["open"], &yards["open"]), (&json!(true), &json!(false)), "and it is known where nobody can walk in");
        let row = &shop["shelves"][0];
        assert_eq!(row["past"], json!([58, 60]));
        let trip = &row["trip"];
        assert_eq!((&trip["out"], &trip["key"], &trip["name"], &trip["age"]), (&json!(true), &json!("vantry"), &json!("Vantry"), &json!(12)), "cheap here and dear there");
        assert_eq!((trip["costs"].as_array().unwrap().len(), &trip["costs"][1]), (2, &json!(123)), "as many as the shop sells");
        assert!((84..88).contains(&trip["takes"][0].as_i64().unwrap()), "a tonne at 88 less tax and the fall in price: {trip}");
        let mine = &shop["crates"][0];
        assert_eq!((&mine["good"], &mine["by_hand"], &mine["condition"]), (&json!("tea_and_coffee"), &json!(false), &json!(0.9)));

        let read = |v: Value| wire::from_script::<Action>(v).unwrap();
        let sell = read(json!({ "type": "Deal", "value": { "type": "Sell", "items": [mine["item"]], "at_least": 53 } }));
        assert_eq!(sell, Action::Deal(DealAsk::Sell { items: vec![BIG], at_least: 53 }));
        assert_eq!(read(json!({ "type": "Deal", "value": "Shop" })), Action::Deal(DealAsk::Shop));
    }

    #[test]
    fn a_furnace_reads_well() {
        let mut d = deals();
        let row = MeltRow { method: "slow_leach".into(), good: "lampstone".into(), gives: "lampglass".into(), per_tonne: 166, fee: vec![26], kg: vec![11], minutes: vec![93] };
        let batch = BatchCard { id: 9, method: "rush".into(), gives: "lampglass".into(), kg: 80, more_kg: 2, wants: Some(true), left: 3, takes: 7 };
        d.hear(&DealNews::Works(Works { place: "vantry".into(), melts: vec![row], crates: vec![], batches: vec![batch], kept: vec![("lampglass".into(), 30)] }));
        let w = &d.shown()["works"];
        let m = &w["melts"][0];
        assert_eq!((&m["name"], &m["from"], &m["gives"]), (&json!("Slow leach"), &json!("Lampstone"), &json!("Lampglass rods")));
        assert_eq!((&m["crate_kg"], &m["kept"], &w["batches"][0]["method"]), (&json!(40), &json!(30), &json!("Rush")));
        let pour = wire::from_script::<Action>(json!({ "type": "Deal", "value": { "type": "Pour", "id": 9, "aboard": true } })).unwrap();
        assert_eq!(pour, Action::Deal(DealAsk::Pour { id: 9, aboard: true }));
    }

    #[test]
    fn a_swap_comes_and_goes() {
        let mut d = deals();
        assert_eq!(d.shown(), &json!({}));
        let side = |credits| SwapSide { credits, crates: vec![tea()], agreed: false };
        d.hear(&DealNews::Swap(SwapView { with: tl_core::EntityId(7), rev: 3, mine: side(5), theirs: side(0), can_offer: vec![tea()] }));
        let swap = d.shown()["swap"].clone();
        assert_eq!((&swap["with"], &swap["mine"]["crates"][0]["item"]), (&json!(7), &swap["can_offer"][0]["item"]));
        assert_eq!(d.hear(&DealNews::SwapOver { done: true }), Some(json!({ "type": "SwapOver", "done": true })));
        assert_eq!(d.shown()["swap"], json!({}));
    }

    #[test]
    fn a_contract_reads_well() {
        let mut d = deals();
        let form = ContractForm { kind: "contract_haul".into(), about: "Mind the wind".into(), count: 0, from: "corrin.freight".into(), to: "vantry.pad".into(), crates: vec![BIG, BIG], flat: 900, share_bp: 0, least_share: 0, costs: 0, bond: 100, hours: 24 };
        let goods = vec!["food_tonne".to_owned(); 2];
        d.hear(&DealNews::Contracts { open: vec![ContractCard { id: 4, poster: "Bob".into(), mine: false, ends: 9, form, goods }], sites: vec!["vantry.pad".into()], wanted: vec![] });
        let c = &d.shown()["contracts"]["open"][0];
        assert_eq!((&c["title"], &c["goods"][0]["count"]), (&json!("Haul crates"), &json!(2)));
        for words in [&c["from"], &c["to"], &d.shown()["contracts"]["sites"][0]["name"]] {
            assert!(words.as_str().unwrap().starts_with(char::is_uppercase), "{words}");
        }
    }

    #[test]
    fn the_signer_is_told_every_term_of_a_share() {
        let mut d = deals();
        let form = ContractForm { kind: "contract_haul".into(), about: String::new(), count: 2, from: "corrin.freight".into(), to: "vantry.pad".into(), crates: vec![BIG], flat: 0, share_bp: 2_500, least_share: 120, costs: 40, bond: 0, hours: 24 };
        d.hear(&DealNews::Contracts { open: vec![ContractCard { id: 5, poster: "Bob".into(), mine: false, ends: 9, form, goods: vec![] }], sites: vec![], wanted: vec![] });
        let c = &d.shown()["contracts"]["open"][0];
        assert_eq!((&c["pay"], &c["share"], &c["least_share"], &c["costs"]), (&json!(0), &json!(0.25), &json!(120), &json!(40)));
    }
}
