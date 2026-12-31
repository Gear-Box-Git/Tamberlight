//! Turns `data/craft` into one plan for every design.

use crate::design::{all, ship_part, Blueprint, Class, Design, ShipPartKg};
use crate::effect::ship_grade;
use serde::Deserialize;
use std::collections::{BTreeMap, BTreeSet};
use tl_gear::catalogue::{Catalogue, Maker};
use tl_market::craft::{Plan, FULL_PLAN};
use tl_market::refine::MAX_QUALITY;

pub type GradeSteps = (i64, i64, i64);

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Data {
    recipes: Vec<Recipe>,
    makers: Vec<MakerRule>,
    any_maker_licence: i64,
    trust_steps: Vec<i64>,
    bench_steps: Vec<i64>,
    plan_price: i64,
    take_apart_at_least: u32,
    ship_part_kg: ShipPartKg,
    bench_speed: [i64; 3],
    hand_bonus: i64,
    grades: GradeSteps,
    most_orders: usize,
    stopped_returns: i64,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct Recipe {
    class: Class,
    waste: i64,
    minutes: (i64, i64),
    takes: Vec<(Stuff, i64)>,
}

#[derive(Clone, Debug, Deserialize)]
enum Stuff {
    Body,
    Good(String),
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct MakerRule {
    maker: Maker,
    body: String,
    licence: i64,
}

/// Goods into better goods, at a workshop.
#[derive(Clone, Debug, PartialEq, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Process {
    pub key: String,
    pub name: String,
    pub bench: u8,
    pub takes: Vec<(String, i64)>,
    pub gives: (String, i64),
    pub minutes: i64,
}

/// A design with what it takes to make one.
#[derive(Clone, Debug, PartialEq)]
pub struct Made {
    pub design: Design,
    pub plan: Plan,
    /// Bench level needed, 1 to 3.
    pub bench: u8,
    /// How far the maker must trust you before it sells you the plan, 1 to 5.
    pub trust: u8,
    /// Hundredths of the price new, paid to the maker for each one.
    pub licence: i64,
    /// What the maker asks for the plan outright.
    pub plan_price: i64,
}

#[derive(Clone, Debug)]
pub struct Rules {
    pub designs: BTreeMap<String, Made>,
    pub processes: BTreeMap<String, Process>,
    pub hand_bonus: i64,
    pub grades: GradeSteps,
    pub most_orders: usize,
    pub stopped_returns: i64,
    bench_speed: [i64; 3],
}

/// Which step of a rising list a price is on, from 1.
fn step(steps: &[i64], price: i64) -> u8 {
    1 + steps.iter().filter(|s| price > **s).count() as u8
}

impl Rules {
    /// The rules that ship with the game.
    pub fn standard() -> Self {
        let recipes = include_str!("../../../data/craft/recipes.ron");
        let processes = include_str!("../../../data/craft/processes.ron");
        Self::new(recipes, processes, &Catalogue::builtin()).unwrap_or_else(|e| panic!("data/craft: {e}"))
    }

    pub fn new(recipes: &str, processes: &str, gear: &Catalogue) -> Result<Self, String> {
        let d: Data = ron::from_str(recipes).map_err(|e| format!("recipes.ron: {e}"))?;
        let list: Vec<Process> = ron::from_str(processes).map_err(|e| format!("processes.ron: {e}"))?;
        if !(0..=100).contains(&d.stopped_returns) || !(0..=MAX_QUALITY).contains(&d.hand_bonus) || d.bench_speed.iter().any(|s| *s <= 0) || d.take_apart_at_least == 0 {
            return Err("a number is out of range".into());
        }
        if !(d.grades.0 > d.grades.1 && d.grades.1 > d.grades.2 && d.grades.2 > 0) {
            return Err("grades must fall from A to C".into());
        }
        let mut designs = BTreeMap::new();
        for design in all(gear, &d.ship_part_kg) {
            let made = d.made(design)?;
            if let Some(old) = designs.insert(made.design.key.clone(), made) {
                return Err(format!("{} is listed twice", old.design.key));
            }
        }
        let mut names = BTreeSet::new();
        for p in &list {
            let took: i64 = p.takes.iter().map(|t| t.1).sum();
            if !names.insert(&p.key) || p.takes.iter().any(|t| t.1 <= 0) || p.gives.1 <= 0 || p.gives.1 > took || p.minutes <= 0 || !(1..=3).contains(&p.bench) {
                return Err(format!("process {}: listed twice, or impossible numbers", p.key));
            }
        }
        Ok(Self {
            designs,
            processes: list.into_iter().map(|p| (p.key.clone(), p)).collect(),
            hand_bonus: d.hand_bonus,
            grades: d.grades,
            most_orders: d.most_orders,
            stopped_returns: d.stopped_returns,
            bench_speed: d.bench_speed,
        })
    }

    /// Minutes for work of this length at a bench of this level.
    pub fn minutes(&self, work: i64, bench: u8) -> i64 {
        let percent = self.bench_speed[usize::from(bench.clamp(1, 3)) - 1];
        ((work * percent + 99) / 100).max(1)
    }

    /// The most careful work can reach. A ship part stays in the grade its material earned.
    pub fn best(&self, made: &Made, quality: i64) -> i64 {
        let best = (quality + self.hand_bonus).min(MAX_QUALITY);
        if made.design.class != Class::ShipPart {
            return best;
        }
        let (a, b, c) = self.grades;
        [c, b, a].into_iter().find(|s| *s > quality).map_or(best, |next| best.min(next - 1))
    }
}

impl Made {
    /// Credits a new one costs in a shop, for this quality.
    pub fn price_at(&self, quality: i64, grades: GradeSteps) -> i64 {
        match self.design.makes {
            Blueprint::ShipPart { size, maker, .. } => ship_part(size, maker, ship_grade(quality, grades)).map_or(self.design.price, |p| p.price()),
            _ => self.design.price,
        }
    }

    pub fn licence_at(&self, quality: i64, grades: GradeSteps) -> i64 {
        (self.price_at(quality, grades) * self.licence + 99) / 100
    }
}

impl Data {
    fn made(&self, design: Design) -> Result<Made, String> {
        let err = |what: &str| format!("{}: {what}", design.key);
        let r = self.recipes.iter().find(|r| r.class == design.class).ok_or_else(|| err("no recipe for its class"))?;
        let rule = match design.maker {
            Some(m) => Some(self.makers.iter().find(|x| x.maker == m).ok_or_else(|| err("its maker is not listed"))?),
            None => None,
        };
        let shares: i64 = r.takes.iter().map(|t| t.1).sum();
        if shares != 100 || r.takes.iter().any(|t| t.1 <= 0) || r.waste < 0 || r.minutes.0 <= 0 || r.minutes.1 < 0 {
            return Err(err("shares must be above 0 and add up to 100"));
        }
        let grams = design.weight_g * (100 + r.waste) / 100;
        let mut takes: BTreeMap<String, i64> = BTreeMap::new();
        for (stuff, share) in &r.takes {
            let good = match (stuff, rule) {
                (Stuff::Good(g), _) => g.clone(),
                (Stuff::Body, Some(m)) => m.body.clone(),
                (Stuff::Body, None) => return Err(err("has no maker to pick a body material")),
            };
            // In grams here, whole kilograms below. The ledger has no smaller unit.
            *takes.entry(good).or_default() += grams * share / 100;
        }
        let takes = takes.into_iter().map(|(g, n)| (g, (n + 999) / 1000)).collect();
        let trust = step(&self.trust_steps, design.price).min(5);
        let apart = self.take_apart_at_least + u32::from(trust) - 1;
        Ok(Made {
            plan: Plan {
                item: design.key.clone(),
                maker: design.maker.map_or("Any maker", Maker::name).into(),
                takes,
                minutes: r.minutes.0 + r.minutes.1 * design.price / 1000,
                teaches: FULL_PLAN.div_ceil(apart),
            },
            bench: step(&self.bench_steps, design.price).min(3),
            trust,
            licence: rule.map_or(self.any_maker_licence, |m| m.licence),
            plan_price: design.price * self.plan_price / 100,
            design,
        })
    }
}
