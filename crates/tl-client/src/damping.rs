//! What the interface shows of dampers: who is drawing at our flame, whether we could draw at somebody
//! else's, and how that goes. See `docs/WICK_DRIVE.md`.

use crate::view::View;
use glam::DVec3;
use serde_json::{json, Value};
use std::collections::BTreeMap;
use tl_core::{msg::{EntityState, GameEvent}, EntityId};
use tl_flight::damper::{fits, DamperSpec};

/// The server speaks of a damper that is on twice a second. Silent for this long, it is off.
const SILENT: f64 = 1.6;

#[derive(Default)]
pub struct Damping {
    fits: BTreeMap<String, DamperSpec>,
    /// How dark each ship was last, and whether it was getting darker: warming, and not just arrived.
    lights: BTreeMap<EntityId, (f32, bool)>,
    /// Who has hold of whom.
    holds: BTreeMap<EntityId, EntityId>,
    /// The last of our own: what it holds, metres to her, her grip, and when that was.
    ours: Option<(Option<EntityId>, f32, f32, f64)>,
}

impl Damping {
    pub fn hear(&mut self, e: &GameEvent, now: f64) {
        match *e {
            GameEvent::Damper { by, on: Some(on) } => drop(self.holds.insert(by, on)),
            GameEvent::Damper { by, on: None } => drop(self.holds.remove(&by)),
            GameEvent::Damping { on, far, grip } => self.ours = Some((on, far, grip, now)),
            _ => {}
        }
    }

    pub fn see(&mut self, s: &EntityState) {
        let Some(ship) = &s.ship else { return };
        if ship.dimmed <= 0.0 {
            self.lights.remove(&s.id);
            return;
        }
        let was = self.lights.get(&s.id).copied().unwrap_or((ship.dimmed, false));
        let rising = if ship.dimmed == was.0 { was.1 } else { ship.dimmed > was.0 };
        self.lights.insert(s.id, (ship.dimmed, rising));
    }

    pub fn forget(&mut self, id: EntityId) {
        self.lights.remove(&id);
        self.holds.retain(|by, on| *by != id && *on != id);
    }

    /// Adds `damper` for a ship that has one, and to `wick` who is damping it. `me` is the ship we fly.
    pub fn show(&mut self, view: &View, me: EntityId, model: &str, into: &mut Value) {
        if self.fits.is_empty() {
            self.fits = fits();
        }
        let Some(own) = view.latest(me).map(|s| s.pose) else { return };
        let gap = |id: EntityId| view.seen_from(view.latest(id)?.pose, own.frame).map(|p| p.pos - own.pos);
        if into["wick"].is_object() {
            let by: Vec<_> = self.holds.iter().filter(|(_, on)| **on == me).map(|(by, _)| json!({ "id": by.0, "far": gap(*by).map(DVec3::length) })).collect();
            into["wick"]["damped_by"] = by.into();
        }
        let Some(spec) = self.fits.get(model) else { return };
        let ours = self.ours.filter(|o| view.now() - o.3 < SILENT);
        let aim = |id: EntityId| gap(id).map(|g| (g.length(), own.forward().angle_between(g)));
        let mut d = json!({ "on": ours.is_some(), "range": spec.range, "holds": ours.and_then(|o| o.0).map(|i| i.0), "far": ours.map(|o| o.1), "grip": ours.map(|o| o.2) });
        // The one nearest the nose, whether or not she is in reach yet, so that the pilot can get there.
        let warming = self.lights.iter().filter(|(id, l)| l.1 && **id != me).filter_map(|(id, l)| Some((*id, l.0, aim(*id)?)));
        let near = warming.filter(|w| w.2 .0 < spec.range * 2.0).min_by(|a, b| a.2 .1.total_cmp(&b.2 .1));
        if let Some((id, dimmed, (far, off))) = near {
            d["prey"] = json!({ "id": id.0, "far": far, "off": off.to_degrees(), "warmed": dimmed, "reaches": spec.force_on(&own, gap(id).unwrap_or_default()).is_some() });
        }
        into["damper"] = d;
    }

    /// Marks the ship that damps us, and the one that we could damp, so that the pilot can find them.
    pub fn mark(&self, view: &View, into: &mut Value) {
        let mut found: Vec<(Value, &str)> = into["wick"]["damped_by"].as_array().into_iter().flatten().map(|d| (d.clone(), "Damper")).collect();
        if let Some(prey) = into["damper"]["prey"].as_object() {
            found.push((prey.clone().into(), "Lighting a Wick"));
        }
        let Some(all) = into.get_mut("markers").and_then(Value::as_array_mut) else { return };
        for (ship, name) in found {
            let Some((at, _)) = ship["id"].as_u64().and_then(|id| view.drawn(EntityId(id))) else { continue };
            all.insert(0, json!({ "name": name, "position": { "Vector3": [at.x, at.y, at.z] }, "distance": ship["far"], "tone": "attention", "goal": true }));
        }
    }
}
