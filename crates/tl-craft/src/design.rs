//! Everything that can be made, with a key that is safe to save.

use serde::{Deserialize, Serialize};
use tl_gear::armour::{Piece, PieceSlot, Weight};
use tl_gear::catalogue::{Catalogue, Maker, Slot};
use tl_systems::{Grade, Part, PartKind};

/// Picks the recipe.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum Class {
    Gun,
    GunPart,
    /// Sights and lights that need circuits.
    GunOptic,
    Blade,
    Thrown,
    Tool,
    Suit,
    Armour,
    ShipPart,
}

/// What the finished thing is, for the track that owns it to build.
#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum Blueprint {
    Gun(String),
    GunPart(String),
    Blade(String),
    Thrown(String),
    Tool,
    /// Armour, and the two soft layers under it.
    Wear { maker: Maker, weight: Weight, slot: PieceSlot },
    ShipPart { kind: PartKind, size: u8, maker: Maker },
}

#[derive(Clone, Debug, PartialEq)]
pub struct Design {
    /// Saved with knowledge and with finished things, so never change an existing spelling.
    pub key: String,
    pub name: String,
    /// `None` for parts that fit anyone's gun.
    pub maker: Option<Maker>,
    pub class: Class,
    pub weight_g: i64,
    /// Credits, new, at standard quality.
    pub price: i64,
    pub makes: Blueprint,
}

/// Makers of ship parts. Kettle & Pike only makes guns.
pub fn ship_maker(maker: Maker) -> Option<tl_systems::Maker> {
    use tl_systems::Maker as S;
    Some(match maker {
        Maker::Harrow => S::Harrow,
        Maker::Ostrell => S::Ostrell,
        Maker::Reefwright => S::Reefwright,
        Maker::Dray => S::Dray,
        Maker::Calloway => S::Calloway,
        Maker::Halloran => S::Halloran,
        Maker::Patchwork => S::Patchwork,
        Maker::Kettle => return None,
    })
}

pub fn ship_part(size: u8, maker: Maker, grade: Grade) -> Option<Part> {
    Some(Part { maker: ship_maker(maker)?, grade, size })
}

/// Kilograms of an ordinary size 1 part.
#[derive(Clone, Copy, Debug, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ShipPartKg {
    pub reactor: i64,
    pub cooler: i64,
    pub shield: i64,
    pub long_drive: i64,
    pub air_plant: i64,
    pub scanner: i64,
    pub engines: i64,
    pub tanks: i64,
}

impl ShipPartKg {
    fn of(&self, kind: PartKind) -> (i64, &'static str) {
        match kind {
            PartKind::Reactor => (self.reactor, "reactor"),
            PartKind::Cooler => (self.cooler, "cooler"),
            PartKind::Shield => (self.shield, "shield"),
            PartKind::LongDrive => (self.long_drive, "long drive"),
            PartKind::AirPlant => (self.air_plant, "air plant"),
            PartKind::Scanner => (self.scanner, "scanner"),
            PartKind::Engines => (self.engines, "engines"),
            PartKind::Tanks => (self.tanks, "tanks"),
        }
    }
}

fn word(x: impl std::fmt::Debug) -> String {
    format!("{x:?}").to_lowercase()
}

/// Everything in the game that has a plan.
pub(crate) fn all(gear: &Catalogue, ship_kg: &ShipPartKg) -> Vec<Design> {
    let mut out = Vec::new();
    let g = |w: f64| w.round().max(1.0) as i64;
    for x in &gear.guns {
        out.push(Design { key: format!("gun.{}", x.id), name: x.name.clone(), maker: Some(x.maker), class: Class::Gun, weight_g: g(x.weight_g), price: x.price, makes: Blueprint::Gun(x.id.clone()) });
    }
    for x in &gear.parts {
        let class = if x.powered || x.slot == Slot::Sight { Class::GunOptic } else { Class::GunPart };
        // Parts that lighten a gun list less than nothing. The part itself still weighs something.
        let weight_g = g(x.weight_g.abs().max(40.0));
        out.push(Design { key: format!("part.{}", x.id), name: x.name.clone(), maker: None, class, weight_g, price: x.price, makes: Blueprint::GunPart(x.id.clone()) });
    }
    for x in &gear.blades {
        out.push(Design { key: format!("blade.{}", x.id), name: x.name.clone(), maker: Some(x.maker), class: Class::Blade, weight_g: g(x.weight_g), price: x.price, makes: Blueprint::Blade(x.id.clone()) });
    }
    for x in &gear.thrown {
        out.push(Design { key: format!("thrown.{}", x.id), name: x.name.clone(), maker: Some(x.maker), class: Class::Thrown, weight_g: g(x.weight_g), price: x.price, makes: Blueprint::Thrown(x.id.clone()) });
    }
    let tool = tl_gear::tool::ToolSpec::builtin();
    out.push(Design { key: "tool".into(), name: tool.name, maker: Some(Maker::Dray), class: Class::Tool, weight_g: g(tool.weight_g.into()), price: TOOL_PRICE, makes: Blueprint::Tool });

    for l in &gear.armour.layers {
        for (slot, name, weight, price) in [(PieceSlot::Skin, &l.skin.name, l.skin.weight_g, l.skin.price), (PieceSlot::Pressure, &l.pressure.name, l.pressure.weight_g, l.pressure.price)] {
            // Soft layers come in one weight, so this one is only a filler.
            let makes = Blueprint::Wear { maker: l.maker, weight: Weight::Light, slot };
            out.push(Design { key: format!("suit.{}.{}", word(l.maker), word(slot)), name: name.clone(), maker: Some(l.maker), class: Class::Suit, weight_g: g(weight), price, makes });
        }
    }
    for s in &gear.armour.sets {
        for p in &s.pieces {
            let makes = Blueprint::Wear { maker: s.maker, weight: s.weight, slot: p.slot };
            let key = format!("armour.{}.{}.{}", word(s.maker), word(s.weight), word(p.slot));
            out.push(Design { key, name: p.name.clone(), maker: Some(s.maker), class: Class::Armour, weight_g: g(p.weight_g), price: p.price, makes });
        }
    }
    for kind in PartKind::ALL {
        for maker in Maker::ALL {
            for size in 0..=4u8 {
                let Some(part) = ship_part(size, maker, Grade::C) else { continue };
                let (kg, name) = ship_kg.of(kind);
                let grams = kg as f64 * 1000.0 * 3f64.powi(i32::from(size) - 1) * part.traits().mass;
                out.push(Design {
                    key: format!("ship.{}.{}.{size}", name.replace(' ', "_"), word(maker)),
                    name: format!("{} {name}, size {size}", maker.name()),
                    maker: Some(maker),
                    class: Class::ShipPart,
                    weight_g: g(grams),
                    price: part.price(),
                    makes: Blueprint::ShipPart { kind, size, maker },
                });
            }
        }
    }
    out
}

/// The hand tool is given to every new player and has no price in its own file.
const TOOL_PRICE: i64 = 900;

impl Blueprint {
    /// A new piece of armour or clothing from this plan.
    pub fn piece(&self) -> Option<Piece> {
        match self {
            Blueprint::Wear { maker, weight, slot } => Some(Piece::new(*maker, *weight, *slot)),
            _ => None,
        }
    }
}
