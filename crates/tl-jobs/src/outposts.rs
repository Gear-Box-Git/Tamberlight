//! What the outposts in `data/world/sites.ron` are called and which frame each has, for the points of jobs.

use serde::{de::Error, Deserialize, Deserializer};
use std::sync::OnceLock;

/// One outpost, named in data by its scene, such as `harrow_depot`.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Outpost {
    /// Its frame is `FrameId::Body(id)`.
    pub id: u16,
    pub scene: &'static str,
    pub name: &'static str,
    /// How far its walls and pads go from its middle, metres.
    pub reach: f64,
}

pub fn all() -> &'static [Outpost] {
    #[derive(Deserialize)]
    struct Row {
        id: u16,
        name: String,
        scene: String,
        radius: f64,
    }
    #[derive(Deserialize)]
    struct Sites {
        bodies: Vec<Row>,
    }
    static ALL: OnceLock<Vec<Outpost>> = OnceLock::new();
    ALL.get_or_init(|| {
        let sites: Sites = ron::from_str(include_str!("../../../data/world/sites.ron")).expect("built-in world data is valid");
        let keep = |s: String| &*Box::leak(s.into_boxed_str());
        sites.bodies.into_iter().map(|r| Outpost { id: r.id, scene: keep(r.scene), name: keep(r.name), reach: r.radius }).collect()
    })
}

pub fn named(scene: &str) -> Option<Outpost> {
    all().iter().find(|o| o.scene == scene).copied()
}

impl<'de> Deserialize<'de> for Outpost {
    fn deserialize<D: Deserializer<'de>>(d: D) -> Result<Self, D::Error> {
        let scene = String::deserialize(d)?;
        named(&scene).ok_or_else(|| D::Error::custom(format!("no outpost {scene} in data/world/sites.ron")))
    }
}
