use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};
use tl_jobs::Good;

/// Everything in `data/bases/rules.ron`, plus the modules.
#[derive(Clone, Debug)]
pub struct Rules {
    pub base: BaseRules,
    pub modules: BTreeMap<String, ModuleSpec>,
    /// Every loose good there is, for counting what a store holds.
    pub goods: Vec<String>,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct BaseRules {
    pub plot_cells: i32,
    pub legs: f64,
    pub person: Limit,
    pub company: Limit,
    pub claim_fee: i64,
    pub rent: i64,
    pub most_days_ahead: i64,
    pub free_days: i64,
    pub grace_days: i64,
    pub from_places: f64,
    pub from_bases: f64,
    pub least_rock: f64,
    pub yard: i64,
    pub returns: i64,
    pub broken: i64,
    pub ruin: i64,
    pub storm_wear: i64,
    pub calm_wear: i64,
    pub mend: i64,
    pub mend_plate: i64,
    pub pad_tank: i64,
    pub grounds: Vec<MoonGround>,
    pub belt: GroundRules,
    pub raids: RaidRules,
}

#[derive(Clone, Copy, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Limit {
    pub bases: usize,
    pub plots: usize,
}

#[derive(Clone, Copy, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct GroundRules {
    pub water: i64,
    pub ore: i64,
    pub reserve: (i64, i64),
    pub quality: (i64, i64),
    pub danger: i64,
}

#[derive(Clone, Copy, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct MoonGround {
    pub body: u16,
    pub water: i64,
    pub ore: i64,
    pub reserve: (i64, i64),
    pub quality: (i64, i64),
    pub danger: i64,
}

#[derive(Clone, Copy, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct RaidRules {
    pub settled_days: i64,
    pub quiet_days: i64,
    pub strength: (i64, i64),
    pub most_taken: i64,
    pub damage: i64,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ModuleSpec {
    pub key: String,
    pub name: String,
    pub line: String,
    pub size: (i32, i32),
    pub height: f64,
    pub sealed: bool,
    /// Of no use yet, so nobody can build it. Those that stand already stay.
    #[serde(default)]
    pub later: bool,
    pub order: u8,
    pub most: usize,
    pub levels: Vec<Level>,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Deserialize)]
pub enum Power {
    #[default]
    None,
    Wind(i64),
    Sun(i64),
    /// Watts, and grams of fuel an hour.
    Fuel(i64, i64),
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Deserialize)]
pub enum From {
    Nothing,
    /// The ground, or core ice from the store where the ground is dry.
    Water,
    /// The ground, until it gives out.
    Ore,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Gun {
    pub damage: i64,
    pub per_minute: i64,
    pub reach: i64,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Level {
    pub cost: Vec<(String, i64)>,
    pub minutes: i64,
    pub hp: i64,
    #[serde(default)]
    pub uses: i64,
    #[serde(default)]
    pub power: Power,
    /// Watt hours.
    #[serde(default)]
    pub battery: i64,
    #[serde(default)]
    pub store: i64,
    #[serde(default)]
    pub racks: usize,
    #[serde(default)]
    pub beds: u32,
    #[serde(default)]
    pub bench: u8,
    #[serde(default)]
    pub drones: u32,
    #[serde(default)]
    pub vehicles: u32,
    #[serde(default)]
    pub pads: u32,
    #[serde(default)]
    pub refuels: bool,
    #[serde(default)]
    pub feeds: Vec<(String, i64)>,
    #[serde(default)]
    pub gives: Option<(String, i64, From)>,
    #[serde(default)]
    pub guard: i64,
    /// Metres at which it notices ships and people.
    #[serde(default)]
    pub sees: i64,
    #[serde(default)]
    pub gun: Option<Gun>,
    /// Hundredths of storm and raid damage it keeps off the whole base.
    #[serde(default)]
    pub shelter: i64,
}

/// Burned by generators.
pub const FUEL: &str = "ondra_fuel";
/// Melted by water works on dry ground.
pub const ICE: &str = "core_ice";
/// Used by drones to mend.
pub const PLATE: &str = "hull_plate";

impl Rules {
    /// The rules that ship with the game.
    pub fn standard() -> Self {
        let goods = [
            include_str!("../../../data/goods/goods.ron"),
            include_str!("../../../data/goods/market.ron"),
        ];
        Self::new(include_str!("../../../data/bases/rules.ron"), include_str!("../../../data/bases/modules.ron"), &goods).unwrap_or_else(|e| panic!("data/bases: {e}"))
    }

    pub fn new(rules: &str, modules: &str, goods: &[&str]) -> Result<Self, String> {
        let base: BaseRules = ron::from_str(rules).map_err(|e| format!("rules.ron: {e}"))?;
        let list: Vec<ModuleSpec> = ron::from_str(modules).map_err(|e| format!("modules.ron: {e}"))?;
        let mut names = BTreeSet::new();
        for text in goods {
            let table: BTreeMap<String, Good> = ron::from_str(text).map_err(|e| format!("goods: {e}"))?;
            names.extend(table.into_keys());
        }
        let r = &base;
        let percents = [r.returns, r.broken, r.ruin, r.raids.most_taken, r.raids.damage];
        if percents.iter().any(|p| !(0..=100).contains(p)) || r.ruin >= r.broken || r.plot_cells <= 0 || r.pad_tank <= 0 || r.rent <= 0 || r.raids.strength.0 > r.raids.strength.1 {
            return Err("rules.ron: a number is out of range".into());
        }
        let mut out = BTreeMap::new();
        for m in list {
            let err = |what: &str| Err(format!("{}: {what}", m.key));
            if m.size.0 <= 0 || m.size.1 <= 0 || m.size.0.max(m.size.1) > r.plot_cells || m.levels.is_empty() || m.most == 0 {
                return err("impossible size, or no levels");
            }
            let mut hp = 0;
            for l in &m.levels {
                let mut all = l.cost.iter().chain(&l.feeds).map(|x| (&x.0, x.1)).chain(l.gives.iter().map(|g| (&g.0, g.1)));
                if l.cost.is_empty() || all.any(|(g, n)| !names.contains(g) || n <= 0) {
                    return err("needs a cost, known goods and amounts above 0");
                }
                if l.minutes <= 0 || l.hp <= hp || l.uses < 0 || !(0..=100).contains(&l.shelter) {
                    return err("each level needs time and must be stronger than the last");
                }
                if l.gives.is_some() && l.uses == 0 {
                    return err("whatever makes goods must use power");
                }
                hp = l.hp;
            }
            if let Some(old) = out.insert(m.key.clone(), m) {
                return Err(format!("{} listed twice", old.key));
            }
        }
        Ok(Self { base, modules: out, goods: names.into_iter().collect() })
    }
}
