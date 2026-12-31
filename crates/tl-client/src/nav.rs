//! Where you are, what is near, and how a landing is going, in the interface's words.

use crate::view::View;
use glam::DVec3;
use std::cell::Cell;
use serde_json::{json, Value};
use tl_core::msg::{GameEvent, TowerLine};
use tl_core::{EntityId, FrameId, Pose};
use tl_sim::{berths, mated, pads, ports, ship_docks};
use tl_world::body;
use tl_world::data::Kind;

/// Closer to a place than this, its marker is only in the way.
const HERE: f64 = 1_500.0;
/// Further than this from a landing pad, the pad's height and side mean nothing.
const APPROACH: f64 = 20_000.0;
/// Cleared this near the pad, a ship is standing on it and wants to leave.
const ON_PAD: f64 = 25.0;
/// Once this far away again after landing, the landing is over.
const GONE: f64 = 300.0;

/// What a tower last told this player.
#[derive(Clone, Copy)]
struct Told {
    station: u16,
    pad: Option<u16>,
    queue: Option<u16>,
    state: &'static str,
    /// Cleared, but not yet known whether to land or to leave.
    fresh: bool,
}

#[derive(Default)]
pub struct Nav {
    told: Cell<Option<Told>>,
    /// The number of the last call to a tower.
    call: Option<u32>,
}

impl Nav {
    /// A tower said no, so there is nothing to wait for.
    pub fn refused(&mut self, call: u32) {
        if self.call == Some(call) && self.told.get().is_some_and(|t| t.state == "asked") {
            self.told.set(None);
        }
    }

    pub fn asked(&mut self, station: u16, call: Option<u32>) {
        self.call = call;
        if self.told.get().is_none_or(|t| t.station != station || matches!(t.state, "landed" | "leaving")) {
            self.told.set(Some(Told { station, pad: None, queue: None, state: "asked", fresh: false }));
        }
    }

    pub fn hear(&mut self, e: &GameEvent) {
        let GameEvent::Tower { station, line } = *e else { return };
        let before = self.told.get().filter(|t| t.station == station);
        let pad = before.and_then(|t| t.pad);
        let (pad, queue, state) = match line {
            TowerLine::Cleared { pad } => (Some(pad), None, "cleared"),
            TowerLine::Queue { place } => (None, Some(place), "queued"),
            TowerLine::Landed => (pad, None, "landed"),
            TowerLine::TooFast => return,
        };
        self.told.set(Some(Told { station, pad, queue, state, fresh: state == "cleared" }));
    }

    /// The `place`, `here`, `tower`, `markers` and `landing` keys. `subject` is your ship, or you.
    /// `flying` is what kind of ship it is.
    pub fn show(&self, view: &View, subject: EntityId, flying: Option<&str>, into: &mut Value) {
        let Some(at) = view.pose(subject) else { return };
        let (place, here) = where_is(view, at);
        into["landing"] = self.landing(view, at, &here, flying.unwrap_or_default()).unwrap_or_else(|| json!({}));
        into["tower"] = tower_at(view, &here).into();
        into["place"] = place.into();
        into["here"] = here.into();
        // On foot, client/boot/guide.gd points the way.
        if flying.is_some() {
            into["markers"] = markers(view, at);
        }
    }

    fn landing(&self, view: &View, at: Pose, here: &str, model: &str) -> Option<Value> {
        // A clearance ends when you leave: the next tower must be asked afresh.
        let mut t = self.told.get().filter(|t| t.state != "cleared" || here == map_id(t.station, view.name(t.station).unwrap_or("")))?;
        // Along the pad's own axes: x to its right, y above it.
        let from = |p: u16| {
            let there = *berths(t.station).get(usize::from(p))?;
            let mut ship = view.seen_from(at, there.frame)?;
            if usize::from(p) >= pads(t.station).len() {
                // It is her door that has to be there, not her middle.
                ship.pos += ship.rot * ship_docks(model).first()?.pos;
            }
            Some(there.rot.inverse() * (ship.pos - there.pos))
        };
        // Asked while standing on a pad: the tower answers once the door is open.
        let on = (0..pads(t.station).len() as u16).find(|p| from(*p).is_some_and(|f| f.length() < ON_PAD));
        let opening = t.state == "asked" && on.is_some();
        if opening {
            (t.state, t.pad) = ("leaving", on);
        }
        let from = t.pad.and_then(from);
        if std::mem::take(&mut t.fresh) && from.is_some_and(|f| f.length() < ON_PAD) {
            t.state = "leaving";
        }
        if !opening {
            self.told.set(Some(t));
        }
        let mut v = json!({ "station": view.name(t.station)?, "state": t.state });
        if opening {
            v["opening"] = true.into();
        }
        if let Some(q) = t.queue {
            v["queue"] = q.into();
        }
        let Some(pad) = t.pad else { return Some(v) };
        v["pad"] = pad.into();
        if usize::from(pad) >= pads(t.station).len() {
            v["dock"] = true.into();
            let there = berths(t.station).get(usize::from(pad))?.frame;
            let mating = view.seen_from(at, there).is_some_and(|ship| mated(model, &ship).is_some());
            v["leaving"] = (matches!(t.state, "cleared" | "leaving") && mating).into();
        }
        let from = from?;
        if matches!(t.state, "landed" | "leaving") && from.length() > GONE {
            return None;
        }
        v["distance"] = from.length().into();
        if from.length() < APPROACH {
            if t.state != "leaving" {
                v["height"] = from.y.into();
            }
            v["side"] = from.x.into();
        }
        Some(v)
    }
}

/// The body whose tower answers here, or -1.
fn tower_at(view: &View, here: &str) -> i64 {
    let named = |id: &u16| view.name(*id).is_some_and(|n| map_id(*id, n) == here);
    let docks = ports().iter().filter_map(|p| if let FrameId::Body(b) = p.pose.frame { Some(b) } else { None });
    [body::CORRIN, body::VANTRY].into_iter().chain(docks).find(named).map_or(-1, i64::from)
}

/// Its name, and its id on the map.
pub fn where_is(view: &View, at: Pose) -> (String, String) {
    let frame = view.outside(at, 0).map(|p| p.frame);
    let id = match frame {
        Some(FrameId::Body(body::CORRIN_RIM)) => Some(body::CORRIN),
        Some(FrameId::Body(b)) => Some(b),
        _ => view.pulled_by(at),
    };
    let Some(name) = id.and_then(|b| view.name(b)) else { return ("Open space".into(), String::new()) };
    (name.into(), map_id(id.unwrap_or_default(), name))
}

/// A place's id on the map, where a town is part of its moon.
pub fn map_id(body: u16, name: &str) -> String {
    let key = if body == body::VANTRY { "Oru" } else { name };
    key.to_lowercase().split(' ').next().unwrap_or_default().into()
}

/// Ports and moons, nearest first. A port shows only once you are at its moon.
fn markers(view: &View, at: Pose) -> Value {
    let (_, here) = where_is(view, at);
    let mut found: Vec<(f64, Value)> = vec![];
    for b in view.bodies() {
        let wanted = match b.kind {
            Kind::Moon => b.id != body::ORU || here != "oru",
            Kind::Station => b.id != body::CORRIN_RIM,
            Kind::Site => here == "oru",
            Kind::Star | Kind::Giant => false,
        };
        let Some(from) = view.seen_from(at, FrameId::Body(b.id)) else { continue };
        let away = from.pos.length();
        if !wanted || away < HERE {
            continue;
        }
        let Some((pos, _)) = view.draw_pose(View::body_origin(b.id)) else { continue };
        // A point 100 million km off would be lost to rounding, so mark the way there instead.
        let Some((eye, _)) = view.draw_pose(at) else { continue };
        let way = (pos - eye).normalize_or(DVec3::NEG_Z) * away.min(10_000.0);
        let mark = eye + way;
        found.push((away, json!({ "name": b.name, "tone": "", "distance": (away - surface(b.kind, b.radius)).max(0.0), "position": { "Vector3": [mark.x, mark.y, mark.z] } })));
    }
    found.sort_by(|a, b| a.0.total_cmp(&b.0));
    found.into_iter().take(4).map(|f| f.1).collect()
}

/// Distance to a moon means to its ground.
fn surface(kind: Kind, radius: f64) -> f64 {
    if kind == Kind::Moon {
        radius
    } else {
        0.0
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use glam::DQuat;
    use tl_core::msg::EntityState;
    use tl_core::{Tick, Velocity};

    fn ship_at(frame: u16, pos: DVec3) -> View {
        let mut v = View::default();
        let pose = Pose { frame: FrameId::Body(frame), pos, rot: DQuat::IDENTITY };
        v.spawn(EntityState { id: EntityId(1), pose, vel: Velocity::default(), ship: None, person: None }, Tick(0));
        v.heard(Tick(0));
        v.centre_on(EntityId(1));
        v
    }

    fn shown(nav: &Nav, v: &View) -> Value {
        let mut out = json!({});
        nav.show(v, EntityId(1), Some("tern"), &mut out);
        out
    }

    #[test]
    fn names_the_place_and_marks_the_rest() {
        let out = shown(&Nav::default(), &ship_at(body::CORRIN, DVec3::Z * 700.0));
        assert_eq!((&out["place"], &out["here"]), (&json!("Corrin Ring"), &json!("corrin")));
        let names: Vec<_> = out["markers"].as_array().unwrap().iter().map(|m| m["name"].as_str().unwrap()).collect();
        assert!(names.contains(&"Oru") && !names.contains(&"Vantry") && !names.contains(&"Corrin Ring"), "{names:?}");
        let out = shown(&Nav::default(), &ship_at(body::VANTRY, DVec3::new(0.0, 4_000.0, 0.0)));
        assert_eq!((&out["place"], &out["here"], &out["markers"][0]["name"]), (&json!("Vantry"), &json!("oru"), &json!("Vantry")));
    }

    #[test]
    fn a_landing_runs_from_the_call_to_the_pad() {
        let mut nav = Nav::default();
        nav.asked(body::VANTRY, Some(1));
        let pad = pads(body::VANTRY)[1];
        let v = ship_at(body::VANTRY, pad.pos + pad.rot * DVec3::new(5.0, 200.0, 0.0));
        assert_eq!(shown(&nav, &v)["landing"]["state"], "asked");
        nav.refused(9);
        assert_eq!(shown(&nav, &v)["landing"]["state"], "asked", "something else was refused");
        nav.refused(1);
        assert!(shown(&nav, &v)["landing"].get("state").is_none(), "nothing to wait for");
        nav.hear(&GameEvent::Tower { station: body::VANTRY, line: TowerLine::Cleared { pad: 1 } });
        let l = shown(&nav, &v)["landing"].clone();
        assert_eq!((&l["pad"], l["height"].as_f64().unwrap().round(), l["side"].as_f64().unwrap().round()), (&json!(1), 200.0, 5.0));
        let gone = ship_at(body::CORRIN, DVec3::Z * 700.0);
        assert_eq!(shown(&nav, &gone)["landing"], json!({}), "Vantry's clearance means nothing at Corrin");
        nav.hear(&GameEvent::Tower { station: body::VANTRY, line: TowerLine::Landed });
        assert_eq!(shown(&nav, &v)["landing"]["state"], "landed");
        assert_eq!(shown(&nav, &ship_at(body::CORRIN, DVec3::ZERO))["landing"], json!({}));
    }

    #[test]
    fn a_ship_cleared_on_its_pad_is_leaving_until_it_has_gone() {
        let mut nav = Nav::default();
        let pad = pads(body::CORRIN)[0];
        let at = |out: f64| ship_at(body::CORRIN, pad.pos + pad.rot * DVec3::new(3.0, 5.0, -out));
        let cleared = GameEvent::Tower { station: body::CORRIN, line: TowerLine::Cleared { pad: 0 } };
        nav.asked(body::CORRIN, Some(1));
        let l = shown(&nav, &at(0.0))["landing"].clone();
        assert_eq!((&l["state"], &l["opening"], &l["pad"]), (&json!("leaving"), &json!(true), &json!(0)), "waiting for the door");
        nav.hear(&cleared);
        assert_eq!(shown(&nav, &at(0.0))["landing"].get("opening"), None);
        for out in [0.0, 34.0, 200.0] {
            let l = shown(&nav, &at(out))["landing"].clone();
            assert_eq!((&l["state"], l.get("height"), l["side"].as_f64().unwrap().round()), (&json!("leaving"), None, 3.0));
        }
        assert_eq!(shown(&nav, &at(400.0))["landing"], json!({}));
        // Back again, this is a landing.
        nav.asked(body::CORRIN, Some(1));
        assert_eq!(shown(&nav, &at(900.0))["landing"]["state"], "asked");
        nav.hear(&cleared);
        assert_eq!(shown(&nav, &at(900.0))["landing"]["state"], "cleared");
        assert_eq!(shown(&nav, &at(5.0))["landing"]["state"], "cleared");
    }
}
