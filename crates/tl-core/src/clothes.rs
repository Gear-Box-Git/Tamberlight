//! Everyday clothes: what a player has on when the suit is off. Like a look, they change nothing about how
//! anyone moves, breathes or is hurt. The game shows them only while the helmet is off, no armour heavier than light is worn and
//! the player has chosen to go in clothes; the server just keeps and tells them.

use crate::EntityId;
use serde::{Deserialize, Serialize};
use std::collections::BTreeMap;

/// One thing of each kind can be worn at a time.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Kind {
    Eyewear,
    Footwear,
    Gloves,
    Headgear,
    Legwear,
    Outerwear,
    Shirt,
    Belt,
    Patch,
}

impl Kind {
    pub const ALL: [Kind; 9] = [Kind::Eyewear, Kind::Footwear, Kind::Gloves, Kind::Headgear, Kind::Legwear, Kind::Outerwear, Kind::Shirt, Kind::Belt, Kind::Patch];
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Worn {
    /// Key into `data/clothes/clothes.ron`.
    pub id: String,
    /// Which of that item's colours, from 0.
    pub colour: u8,
}

#[derive(Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct Outfit {
    /// Goes in clothes rather than in the suit, whenever that is possible.
    pub on: bool,
    pub worn: BTreeMap<Kind, Worn>,
}

impl Outfit {
    /// The same outfit without anything that does not exist, is of another kind or is not owned. A colour
    /// the item does not come in becomes its first. Outfits that come from players go through this.
    pub fn cleaned(mut self, all: &Catalogue, owns: impl Fn(&str) -> bool) -> Self {
        self.worn.retain(|kind, w| match all.item(&w.id) {
            Some(item) if item.kind == *kind && owns(&w.id) => {
                if usize::from(w.colour) >= item.colours.len() {
                    w.colour = 0;
                }
                true
            }
            _ => false,
        });
        self
    }
}

#[derive(Clone, Debug, PartialEq, Serialize, Deserialize)]
pub enum ClothesAction {
    /// What this counter sells. Answered with `GameEvent::Wardrobe`.
    Browse { target: EntityId, point: String },
    /// Answered as [`ClothesAction::Browse`] is.
    Buy { target: EntityId, point: String, id: String },
    /// Anywhere, for nothing. Answered with `GameEvent::Clothes`.
    Wear { outfit: Outfit },
}

/// Something on sale.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct ClothesRow {
    pub id: String,
    pub kind: Kind,
    pub name: String,
    pub line: String,
    pub price: i64,
}

/// Everything in `data/clothes/clothes.ron`.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Catalogue {
    pub shops: Vec<Shop>,
    /// What everyone owns from the start.
    pub free: Vec<String>,
    pub items: Vec<Item>,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Shop {
    pub place: String,
    pub point: String,
    pub name: String,
    pub style: String,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Item {
    pub id: String,
    pub kind: Kind,
    pub name: String,
    pub line: String,
    pub price: i64,
    /// Each a name and `#rrggbb`.
    pub colours: Vec<(String, String)>,
    /// The places of the shops that sell it.
    pub shops: Vec<String>,
}

impl Catalogue {
    pub fn item(&self, id: &str) -> Option<&Item> {
        self.items.iter().find(|i| i.id == id)
    }
    pub fn is_free(&self, id: &str) -> bool {
        self.free.iter().any(|f| f == id)
    }
    pub fn sold_at<'a>(&'a self, shop: &'a Shop) -> impl Iterator<Item = &'a Item> {
        self.items.iter().filter(|i| i.shops.contains(&shop.place))
    }

    /// Whether the file makes sense by itself. That the counters exist is for whoever knows the places.
    pub fn check(&self) -> Result<(), String> {
        let hex = |c: &str| c.strip_prefix('#').is_some_and(|h| h.len() == 6 && h.chars().all(|c| c.is_ascii_hexdigit()));
        for (n, i) in self.items.iter().enumerate() {
            let fault = |what: &str| Err(format!("{}: {what}", i.id));
            if i.id.is_empty() || i.name.is_empty() || i.line.is_empty() {
                return fault("has no id, name or line");
            }
            if self.items[..n].iter().any(|o| o.id == i.id) {
                return fault("is there twice");
            }
            if i.price <= 0 {
                return fault("costs nothing");
            }
            if !(1..=usize::from(u8::MAX)).contains(&i.colours.len()) || i.colours.iter().any(|(name, c)| name.is_empty() || !hex(c)) {
                return fault("has no colours, or one that is not #rrggbb");
            }
            if let Some(s) = i.shops.iter().find(|s| !self.shops.iter().any(|x| x.place == **s)) {
                return fault(&format!("no shop in {s}"));
            }
        }
        if let Some(f) = self.free.iter().find(|f| self.item(f).is_none()) {
            return Err(format!("no such thing to give away: {f}"));
        }
        for s in &self.shops {
            if let Some(k) = Kind::ALL.iter().find(|k| !self.sold_at(s).any(|i| i.kind == **k && !self.is_free(&i.id))) {
                return Err(format!("{} has no {k:?} to buy", s.name));
            }
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn item(id: &str, kind: Kind, colours: usize) -> Item {
        Item { id: id.into(), kind, name: id.into(), line: "x".into(), price: 10, colours: vec![("Grey".into(), "#808080".into()); colours], shops: vec!["here".into()] }
    }
    fn shop() -> Catalogue {
        let items = Kind::ALL.iter().map(|k| item(&format!("{k:?}"), *k, 2)).collect();
        Catalogue { shops: vec![Shop { place: "here".into(), point: "p".into(), name: "Shop".into(), style: "x".into() }], free: Vec::new(), items }
    }
    fn worn(id: &str, colour: u8) -> Worn {
        Worn { id: id.into(), colour }
    }

    #[test]
    fn only_what_exists_fits_and_is_owned_stays_on() {
        let all = shop();
        let worn = BTreeMap::from([
            (Kind::Shirt, worn("Shirt", 1)),
            (Kind::Belt, worn("Belt", 2)),
            (Kind::Gloves, worn("Shirt", 0)),
            (Kind::Patch, worn("Patch", 0)),
            (Kind::Headgear, worn("crown", 0)),
        ]);
        let tame = Outfit { on: true, worn }.cleaned(&all, |id| id != "Patch");
        assert_eq!(tame.worn, BTreeMap::from([(Kind::Shirt, self::worn("Shirt", 1)), (Kind::Belt, self::worn("Belt", 0))]));
        assert!(tame.on);
        assert_eq!(tame.clone().cleaned(&all, |id| id != "Patch"), tame);
    }

    #[test]
    fn an_outfit_crosses_the_network_and_the_save() {
        let o = Outfit { on: true, worn: BTreeMap::from([(Kind::Shirt, worn("tee", 3))]) };
        let text = serde_json::to_string(&o).unwrap();
        assert_eq!(text, r#"{"on":true,"worn":{"shirt":{"id":"tee","colour":3}}}"#);
        assert_eq!(serde_json::from_str::<Outfit>(&text).unwrap(), o);
        assert_eq!(postcard::from_bytes::<Outfit>(&postcard::to_allocvec(&o).unwrap()).unwrap(), o);
    }

    #[test]
    fn a_catalogue_with_a_fault_in_it_is_refused() {
        type Break = fn(&mut Catalogue);
        assert_eq!(shop().check(), Ok(()));
        let faults: [(&str, Break); 8] = [
            ("twice", |c| c.items.push(c.items[0].clone())),
            ("costs nothing", |c| c.items[0].price = 0),
            ("no colours", |c| c.items[0].colours.clear()),
            ("rrggbb", |c| c.items[0].colours[0].1 = "#12345g".into()),
            ("no shop in", |c| c.items[0].shops.push("nowhere".into())),
            ("give away", |c| c.free.push("crown".into())),
            ("no Patch to buy", |c| drop(c.items.pop())),
            ("no Patch to buy", |c| c.free.push("Patch".into())),
        ];
        for (says, spoil) in faults {
            let mut c = shop();
            spoil(&mut c);
            assert!(c.check().unwrap_err().contains(says), "{says}: {:?}", c.check());
        }
    }
}
