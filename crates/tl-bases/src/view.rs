//! What the base and workbench screens need to know about the rules, as one plain table. It is written
//! to `client/assets/bases/catalogue.json` by `cargo run -p tl-bases --example catalogue`, and a test
//! fails if that file is out of date. What a player has, and what stands where, comes from the server.

use crate::ground::CELL;
use crate::rules::{From, Level, Power, Rules};
use serde_json::{json, Map, Value};
use std::collections::BTreeMap;
use tl_craft::design::Class;
use tl_jobs::Good;
use tl_market::craft::performance;

fn group(c: Class) -> &'static str {
    match c {
        Class::Gun => "Guns",
        Class::GunPart | Class::GunOptic => "Gun parts",
        Class::Blade => "Blades",
        Class::Thrown => "Grenades",
        Class::Tool => "Tools",
        Class::Suit => "Suits",
        Class::Armour => "Armour",
        Class::ShipPart => "Ship parts",
    }
}

/// Watts in words.
fn power(watts: i64) -> String {
    if watts >= 1000 {
        let kw = watts as f64 / 1000.0;
        if watts % 1000 == 0 { format!("{kw:.0} kW") } else { format!("{kw:.1} kW") }
    } else {
        format!("{watts} W")
    }
}

fn weight(kg: i64) -> String {
    if kg >= 1000 { format!("{} t", kg as f64 / 1000.0) } else { format!("{kg} kg") }
}

/// What a level of a module does, as short pairs. Two levels list the same names, so a screen can compare.
fn does(l: &Level, names: &BTreeMap<String, String>) -> Vec<(String, String)> {
    let mut out: Vec<(String, String)> = Vec::new();
    let mut say = |a: &str, b: String| out.push((a.into(), b));
    match l.power {
        Power::None => {}
        Power::Wind(w) => say("Power in a fresh wind", power(w)),
        Power::Sun(w) => say("Power at noon", power(w)),
        Power::Fuel(w, g) => {
            say("Power", power(w));
            say("Burns in an hour", format!("{} kg of Ondra fuel", g as f64 / 1000.0));
        }
    }
    if l.battery > 0 {
        say("Battery", format!("{} kWh", l.battery / 1000));
    }
    if let Some((good, grams, from)) = &l.gives {
        let name = names.get(good).unwrap_or(good);
        let best = if *from == From::Nothing { "" } else { " at best" };
        say(&format!("{name} in an hour"), format!("{}{best}", weight(grams / 1000)));
    }
    for (good, grams) in &l.feeds {
        say(&format!("Needs {} in an hour", names.get(good).unwrap_or(good).to_lowercase()), weight(grams / 1000));
    }
    if l.store > 0 {
        say("Holds loose goods", weight(l.store));
    }
    if l.racks > 0 {
        say("Holds crates and gear", l.racks.to_string());
    }
    if l.beds > 0 {
        say("Beds", l.beds.to_string());
    }
    if l.bench > 0 {
        say("Bench level", l.bench.to_string());
    }
    if l.drones > 0 {
        say("Extra building drones", l.drones.to_string());
    }
    if l.vehicles > 0 {
        say("Room for vehicles", l.vehicles.to_string());
    }
    if l.pads > 0 {
        say("Ships", l.pads.to_string());
    }
    if l.refuels {
        say("Refuels ships", "Yes".into());
    }
    if l.guard > 0 {
        say("Guard strength", l.guard.to_string());
    }
    if l.sees > 0 {
        say("Sees ships at", format!("{} km", l.sees / 1000));
    }
    if let Some(g) = l.gun {
        say("Fires", format!("{} shots a minute, to {:.1} km", g.per_minute, g.reach as f64 / 1000.0));
    }
    if l.shelter > 0 {
        say("Damage kept off the base", format!("{}%", l.shelter));
    }
    say("Uses", if l.uses > 0 { power(l.uses) } else { "No power".into() });
    say("Strength", l.hp.to_string());
    out
}

pub fn catalogue(rules: &Rules, craft: &tl_craft::Rules, goods: &[&str]) -> Value {
    let mut names = BTreeMap::new();
    let mut shelf = Map::new();
    for text in goods {
        let table: BTreeMap<String, Good> = ron::from_str(text).unwrap_or_default();
        for (key, g) in table {
            shelf.insert(key.clone(), json!({ "name": g.name, "value": g.value, "crate_kg": g.crate_mass_kg }));
            names.insert(key, g.name);
        }
    }
    let modules: Map<String, Value> = rules
        .modules
        .iter()
        .map(|(key, m)| {
            let levels: Vec<_> = m.levels.iter().map(|l| json!({ "cost": l.cost, "minutes": l.minutes, "hp": l.hp, "does": does(l, &names) })).collect();
            (key.clone(), json!({ "name": m.name, "line": m.line, "size": m.size, "most": m.most, "sealed": m.sealed, "levels": levels }))
        })
        .collect();
    let designs: Map<String, Value> = craft
        .designs
        .iter()
        .map(|(key, m)| {
            let d = &m.design;
            let minutes: Vec<i64> = (1..=3).map(|b| craft.minutes(m.plan.minutes, b)).collect();
            let entry = json!({
                "name": d.name, "group": group(d.class), "maker": d.maker.map(|k| k.name()), "weight_g": d.weight_g, "price": d.price,
                "takes": m.plan.takes, "minutes": minutes, "bench": m.bench, "trust": m.trust, "plan_price": m.plan_price,
                "licence": m.licence_at(500, craft.grades), "teaches": m.plan.teaches,
            });
            (key.clone(), entry)
        })
        .collect();
    let processes: Map<String, Value> = craft
        .processes
        .iter()
        .map(|(key, p)| (key.clone(), json!({ "name": p.name, "bench": p.bench, "takes": p.takes, "gives": p.gives, "minutes": p.minutes })))
        .collect();
    let b = &rules.base;
    json!({
        "goods": shelf, "modules": modules, "designs": designs, "processes": processes,
        "grades": craft.grades,
        // How well a thing works, in thousandths of the shop's, made from material of quality 0, 100, 200 and so on.
        "performance": (0..=10).map(|q| performance(q * 100)).collect::<Vec<_>>(),
        "base": {
            "cell_m": CELL, "plot_cells": b.plot_cells, "legs_m": b.legs, "claim_fee": b.claim_fee, "rent": b.rent,
            "days_ahead": b.most_days_ahead, "grace_days": b.grace_days, "returns": b.returns, "broken": b.broken,
        },
    })
}

/// The table for the rules that ship with the game, as saved for the client.
pub fn standard() -> String {
    let goods = [
        include_str!("../../../data/goods/goods.ron"),
        include_str!("../../../data/goods/market.ron"),
        include_str!("../../../data/goods/materials.ron"),
    ];
    let table = catalogue(&Rules::standard(), &tl_craft::Rules::standard(), &goods);
    let mut text = serde_json::to_string_pretty(&table).unwrap_or_default();
    text.push('\n');
    text
}
