//! Turns the server's shop, contract and trade news into what the screens show. The words come from
//! `data/`. Scripts ask for deals with ordinary requests; crates are named by their id as text.

use serde_json::{json, Value};
use std::path::Path;
use tl_core::deal::*;
use tl_jobs::Content;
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
            DealNews::Ships { for_sale, mine, colours } => {
                let for_sale: Vec<_> = for_sale.iter().map(|r| { let mut s = ship(&r.model); s["price"] = r.price.into(); s }).collect();
                let mine: Vec<_> = mine.iter().map(|o| { let mut s = ship(&o.model); (s["ship"], s["in_store"], s["back"]) = (json!(o.ship), o.in_store.into(), json!(o.back)); (s["paint"], s["paint_price"]) = (crate::livery::told(&o.paint), o.paint_price.into());
                    (s["cover"], s["wait"], s["lost"]) = (json!(o.cover), o.wait.into(), json!(o.lost));
                    s["covers"] = o.covers.iter().map(|(c, price)| json!({ "cover": c, "price": price })).collect::<Vec<_>>().into();
                    s["fits"] = o.fits.iter().map(|f| { let mut s = ship(&f.model); s["price"] = f.price.into(); s }).collect::<Vec<_>>().into();
                    s }).collect();
                self.shown["ships"] = json!({ "for_sale": for_sale, "mine": mine, "colours": crate::livery::colours(colours) });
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

    fn shop(&self, s: &Shop) -> Value {
        let shelves: Vec<_> = s
            .shelves
            .iter()
            .map(|r| {
                // Every place that trades in it, so that a price nobody has looked at yet shows as unknown.
                let elsewhere = self.market.iter().flat_map(|m| &m.places).filter(|p| p.key != s.place && p.shelves.iter().any(|x| x.good == r.good));
                let mut places = vec![json!({ "name": self.place(&s.place), "price": r.price, "stock": r.stock_kg, "age": 0, "here": true })];
                places.extend(elsewhere.map(|p| {
                    let seen = s.seen.iter().find(|x| x.place == p.key && x.good == r.good);
                    json!({ "name": p.name, "price": seen.map(|x| x.price), "stock": seen.map(|x| x.stock_kg), "age": seen.map(|x| x.age), "here": false })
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
    let about = tl_market::ships::ships().into_iter().find(|s| s.model == model).map(|s| s.about);
    let fits = tl_market::ships::Fits::standard();
    // What the yard says of a fit says more than what the seller says of the ship, but only the yard sells those.
    let about = about.or_else(|| fits.get(model).map(|f| f.about.clone())).unwrap_or_default();
    let fit = fits.get(model).map_or(String::new(), |f| f.about.clone());
    let cabin = tl_sim::cabin::cabin(model);
    let pull = |s: &tl_flight::ShipSpec| s.main.thrust / (s.dry_mass + s.fuel_capacity) / 9.806_65;
    let (name, maker, length, pull) = tl_sim::cabin::ship_spec(model).map_or((model, "", 0.0, 0.0), |s| (s.name.as_str(), s.maker.as_str(), s.size.x, pull(s)));
    json!({
        "model": model, "name": name, "maker": maker, "about": about, "fit": fit, "length": length, "pull": pull, "flies": flies(model),
        "crates": cabin.map_or(0, |c| c.crates.len()), "seats": cabin.map_or(0, |c| c.seats.len()),
    })
}

/// What changes when the yard fits her out: tonnes, degrees a second, blocks and hit points.
fn flies(model: &str) -> Value {
    let (Some(s), Some(inside)) = (tl_sim::cabin::ship_spec(model), tl_systems::SystemsSpec::named(model)) else { return Value::Null };
    let armour: f32 = inside.plates.iter().map(|p| p.hp as f32).sum();
    json!({
        "empty": s.dry_mass / 1000.0, "full": (s.dry_mass + s.fuel_capacity + s.cargo_capacity) / 1000.0, "load": s.cargo_capacity / 1000.0,
        "power": inside.power.normal.iter().map(|b| u32::from(*b)).sum::<u32>(), "blocks": inside.power.blocks,
        "turn": s.limits.turn_rate.x.to_degrees(), "armour": armour, "drag": s.hull.drag_front,
        "guns": inside.hardpoints.iter().filter(|h| h.fitted.is_some()).count(), "missiles": inside.racks.iter().map(|r| r.count as u32).sum::<u32>(),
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
    use tl_core::{calls::{Claim, Cover}, msg::Action, ItemId};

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
        let own = OwnShip { ship: BIG, model: "tern".into(), in_store: false, back: None, paint: Default::default(), paint_price: 600, fits: vec![ShipRow { model: "tern_escort".into(), price: 61_500 }],
            cover: Cover::Hull, wait: 220, covers: vec![(Cover::Parts, 130)], lost: Some(Claim { cover: Cover::Hull, seconds: 9, fee: 0, whole: 400, fit: true, shells: false, crates: 2 }) };
        d.hear(&DealNews::Ships { for_sale: vec![ShipRow { model: "wren".into(), price: 46_000 }], mine: vec![own], colours: vec![] });
        let s = &d.shown()["ships"];
        let wren = &s["for_sale"][0];
        assert_eq!((&wren["name"], &wren["price"], &wren["crates"], &wren["seats"]), (&json!("Wren"), &json!(46_000), &json!(2), &json!(2)));
        assert_eq!((&s["mine"][0]["name"], &s["mine"][0]["back"]), (&json!("Tern"), &Value::Null));
        let (now, escort) = (&s["mine"][0]["flies"], &s["mine"][0]["fits"][0]);
        assert_eq!((&escort["price"], &escort["crates"], &escort["flies"]["guns"], &escort["flies"]["missiles"]), (&json!(61_500), &json!(8), &json!(3), &json!(4)));
        let times = |k: &str| escort["flies"][k].as_f64().unwrap() / now[k].as_f64().unwrap();
        assert!((times("armour") - 1.6).abs() < 0.01 && (times("turn") - 0.86).abs() < 0.001 && times("full") > 0.9, "{escort}");
        assert!(escort["fit"].as_str().unwrap().contains("Two turrets"));
        let mine = &s["mine"][0];
        assert_eq!((&mine["cover"], &mine["wait"], &mine["covers"], &mine["lost"]["whole"]), (&json!("Hull"), &json!(220), &json!([{ "cover": "Parts", "price": 130 }]), &json!(400)));
        let insure = wire::from_script::<Action>(json!({ "type": "Deal", "value": { "type": "Insure", "ship": mine["ship"], "cover": "Parts", "at_most": 130 } })).unwrap();
        assert_eq!(insure, Action::Deal(DealAsk::Insure { ship: BIG, cover: Cover::Parts, at_most: 130 }));
        let settle = wire::from_script::<Action>(json!({ "type": "Ships", "value": { "type": "Settle", "ship": mine["ship"], "whole": true, "at_most": 400 } })).unwrap();
        assert_eq!(settle, Action::Ships(tl_core::calls::ShipAsk::Settle { ship: BIG, whole: true, at_most: 400 }));
        let refit = wire::from_script::<Action>(json!({ "type": "Deal", "value": { "type": "Refit", "ship": s["mine"][0]["ship"], "model": "tern_escort", "at_most": 61_500 } })).unwrap();
        assert_eq!(refit, Action::Deal(DealAsk::Refit { ship: BIG, model: "tern_escort".into(), at_most: 61_500 }));
        let bring = wire::from_script::<Action>(json!({ "type": "Deal", "value": { "type": "BringShip", "ship": s["mine"][0]["ship"] } })).unwrap();
        assert_eq!(bring, Action::Deal(DealAsk::BringShip { ship: BIG }));
        let tend = wire::from_script::<Action>(json!({ "type": "Deal", "value": { "type": "Tend", "id": 9, "hotter": true } })).unwrap();
        assert_eq!(tend, Action::Deal(DealAsk::Tend { id: 9, hotter: true }));
    }

    #[test]
    fn a_shop_reads_well_and_its_crates_can_be_sold() {
        let mut d = deals();
        let row = ShelfRow { good: "tea_and_coffee".into(), sold_as: "tea_and_coffee_tonne".into(), crate_kg: 1000, stock_kg: 720_000, room_kg: 1_200_000, price: 61, buy: vec![61, 123], sell: Some(59), bring: vec![53] };
        let seen = SeenPrice { place: "vantry".into(), good: row.good.clone(), price: 88, stock_kg: 150_000, age: 12 };
        assert_eq!(d.hear(&DealNews::Shop(Shop { place: "corrin_ring".into(), outpost: None, minute: 20, tax_bp: 200, furnace: false, shelves: vec![row], crates: vec![tea()], cargo: vec![], seen: vec![seen] })), None);
        let shop = &d.shown()["shop"];
        assert_eq!((&shop["place"], &shop["tax"]), (&json!("Corrin Ring"), &json!(0.02)));
        let places = shop["shelves"][0]["places"].as_array().unwrap();
        assert_eq!((&places[0]["name"], &places[0]["here"]), (&json!("Corrin Ring"), &json!(true)));
        let vantry = places.iter().find(|p| p["name"] == "Vantry").unwrap();
        assert_eq!((&vantry["price"], &vantry["age"]), (&json!(88), &json!(12)));
        assert!(places.iter().any(|p| p["price"].is_null()), "places not seen yet are listed without a price");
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
}
