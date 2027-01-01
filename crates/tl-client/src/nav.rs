//! Where you are, what is near, and how a landing is going, in the interface's words.

use crate::view::View;
use glam::DVec3;
use std::cell::Cell;
use serde_json::{json, Value};
use tl_core::msg::{GameEvent, TowerLine};
use tl_core::{EntityId, FrameId, Pose, Tick, TICK_DT};
use tl_sim::{berths, mated, pads, ports, ship_docks};
use tl_world::body;
use tl_world::data::Kind;

/// Closer to a place than this, its marker is only in the way.
const HERE: f64 = 1_500.0;
/// Further than this from a landing pad, the pad's height and side mean nothing.
const APPROACH: f64 = 20_000.0;
/// Cleared this near the pad, a ship is standing on it and wants to leave.
const ON_PAD: f64 = 25.0;
/// Places marked besides those you are going to.
const MOST: usize = 4;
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
        let mut t = self.told.get().filter(|t| t.state != "cleared" || here == on_map(view, t.station))?;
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
    let named = |id: &u16| view.name(*id).is_some() && on_map(view, *id) == here;
    let docks = ports().iter().filter_map(|p| if let FrameId::Body(b) = p.pose.frame { Some(b) } else { None });
    [body::CORRIN, body::VANTRY].into_iter().chain(docks).find(named).map_or(-1, i64::from)
}

/// A ship with a course set is measured from the star, even in her hangar. For names, towers and pads she is
/// still at the port.
fn at_port(view: &View, at: Pose) -> Pose {
    if at.frame != FrameId::System {
        return at;
    }
    let near = tl_sim::frame_for(view.world(), &at, false, Tick((view.now() / TICK_DT) as u64));
    view.seen_from(at, near).unwrap_or(at)
}

/// Its name, and its id on the map.
pub fn where_is(view: &View, at: Pose) -> (String, String) {
    let at = at_port(view, at);
    let frame = view.outside(at, 0).map(|p| p.frame);
    let id = match frame {
        Some(FrameId::Body(body::CORRIN_RIM)) => Some(body::CORRIN),
        Some(FrameId::Body(b)) => Some(b),
        _ => view.pulled_by(at),
    };
    let Some(name) = id.and_then(|b| view.name(b)) else { return ("Open space".into(), String::new()) };
    (name.into(), on_map(view, id.unwrap_or_default()))
}

/// A body's id on the map, where a town or an outpost on a moon is part of that moon.
fn on_map(view: &View, body: u16) -> String {
    map_id(view.name(moon_of(view, body).unwrap_or(body)).unwrap_or_default())
}

/// The moon a town or an outpost stands on.
fn moon_of(view: &View, body: u16) -> Option<u16> {
    match view.world().anchor(body)?.frame {
        FrameId::Body(moon) => Some(moon),
        _ => None,
    }
}

/// The id on the map of a place with this name.
pub fn map_id(name: &str) -> String {
    name.to_lowercase().split(' ').next().unwrap_or_default().into()
}

/// The body of a port, a moon or an outpost, by its key in `data/jobs`.
fn port(view: &View, key: &str) -> Option<u16> {
    let named = |b: &&tl_world::data::Body| match b.id {
        body::CORRIN => key == "corrin",
        _ => b.name.to_lowercase() == key.replace('_', " "),
    };
    let built = || tl_sim::scene().iter().find(|b| b.name == key).map(|b| b.pose.frame);
    view.bodies().iter().find(named).map(|b| b.id).or_else(|| if let FrameId::Body(b) = built()? { Some(b) } else { None })
}

/// Puts where the job in hand goes, then the course, before the nearest places in `all`, however many are
/// nearer. `course` is the name of a body, and `job` the key of a port.
pub fn mark_the_way(view: &View, at: Pose, course: Option<&str>, job: Option<&str>, all: &mut Vec<Value>) {
    let job = job.and_then(|key| port(view, key));
    let course = course.and_then(|n| view.bodies().iter().find(|b| b.name == n)).map(|b| b.id);
    // From another world a town and its moon are one point in the sky, so one name is enough.
    let same = job == Some(body::VANTRY) && where_is(view, at).1 != "oru";
    let mut way: Vec<Value> = vec![];
    for b in view.bodies().iter().filter(|b| [job, course].contains(&Some(b.id))) {
        let Some((_, mut it)) = marker(view, at, b).filter(|_| !(same && b.id == body::ORU)) else { continue };
        it["goal"] = true.into();
        if job == Some(b.id) {
            it["tone"] = "good".into();
        }
        way.insert(if job == Some(b.id) { 0 } else { way.len() }, it);
    }
    all.retain(|m| !(same && m["name"] == "Oru") && way.iter().all(|w| w["name"] != m["name"]));
    all.splice(0..0, way);
}

/// Where a body is and how far. Nothing when it is right here.
fn marker(view: &View, at: Pose, b: &tl_world::data::Body) -> Option<(f64, Value)> {
    let away = view.seen_from(at, FrameId::Body(b.id))?.pos.length();
    if away < HERE {
        return None;
    }
    let (pos, _) = view.draw_pose(View::body_origin(b.id))?;
    // A point 100 million km off would be lost to rounding, so mark the way there instead.
    let (eye, _) = view.draw_pose(at)?;
    let mark = eye + (pos - eye).normalize_or(DVec3::NEG_Z) * away.min(10_000.0);
    Some((away, json!({ "name": b.name, "tone": "", "distance": (away - surface(b.kind, b.radius)).max(0.0), "position": { "Vector3": [mark.x, mark.y, mark.z] } })))
}

/// Ports, outposts and moons, nearest first. Those on a moon show only once you are at it, and it does not.
fn markers(view: &View, at: Pose) -> Value {
    let (_, here) = where_is(view, at);
    let wanted = |b: &&tl_world::data::Body| match b.kind {
        Kind::Moon => on_map(view, b.id) != here,
        Kind::Station => b.id != body::CORRIN_RIM,
        Kind::Site => on_map(view, b.id) == here,
        Kind::Star | Kind::Giant => false,
    };
    let mut found: Vec<_> = view.bodies().iter().filter(wanted).filter_map(|b| Some((b.kind, marker(view, at, b)?))).collect();
    found.sort_by(|a, b| a.1.0.total_cmp(&b.1.0));
    // In space there is always a world among them, however many small stations are nearer.
    let world = found.iter().position(|f| f.0 == Kind::Moon).filter(|n| !moon(view, &here) && *n >= MOST);
    if let Some(n) = world {
        let moon = found.remove(n);
        found.insert(MOST - 1, moon);
    }
    found.into_iter().take(MOST).map(|f| f.1.1).collect()
}

/// Whether an id on the map is a moon's.
fn moon(view: &View, id: &str) -> bool {
    view.bodies().iter().any(|b| b.kind == Kind::Moon && map_id(&b.name) == id)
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
    use tl_core::Velocity;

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

    /// Setting a course in the hangar took the tower away, and with it the only way out.
    #[test]
    fn a_ship_with_a_course_can_still_call_the_tower() {
        let mut v = ship_at(body::CORRIN, DVec3::Z * 700.0);
        let at = v.seen_from(v.pose(EntityId(1)).unwrap(), FrameId::System).unwrap();
        v.spawn(EntityState { id: EntityId(1), pose: at, vel: Velocity::default(), ship: None, person: None }, Tick(0));
        let mut nav = Nav::default();
        let out = shown(&nav, &v);
        assert_eq!((&out["place"], &out["here"], &out["tower"]), (&json!("Corrin Ring"), &json!("corrin"), &json!(5)));
        nav.asked(body::CORRIN, Some(1));
        nav.hear(&GameEvent::Tower { station: body::CORRIN, line: TowerLine::Cleared { pad: 0 } });
        assert_eq!(shown(&nav, &v)["landing"]["state"], "cleared");
    }

    /// Five stations are nearer to Corrin than Oru is, and a player who had set a course to Oru saw no mark for it.
    #[test]
    fn where_you_are_going_is_marked_however_far() {
        tl_world::set_outposts(true);
        let v = ship_at(body::CORRIN, DVec3::Z * 15_000.0);
        let seen = |job: Option<&str>, course: &str| {
            let mut out = shown(&Nav::default(), &v);
            let all = out["markers"].as_array_mut().unwrap();
            mark_the_way(&v, v.pose(EntityId(1)).unwrap(), Some(course), job, all);
            assert!((4..=6).contains(&all.len()));
            let goals = all.iter().filter(|m| m["goal"] == true);
            goals.map(|m| m["name"].as_str().unwrap().to_owned()).collect::<Vec<_>>()
        };
        assert_eq!(seen(None, ""), [""; 0]);
        assert_eq!(seen(None, "Oru"), ["Oru"]);
        assert_eq!(seen(Some("vantry"), ""), ["Vantry"], "with no course at all");
        assert_eq!(seen(Some("vantry"), "Hale"), ["Vantry", "Hale"]);
        for (key, name) in [("corrin", "Corrin Ring"), ("ostrell_picket", "Picket 9"), ("ostrell_bastion", "Ostrell Bastion"), ("hale", "Hale")] {
            assert_eq!(seen(Some(key), ""), [name]);
        }
    }

    /// The garages and farms on Oru share their builders' names with stations in space. Standing at one, the map
    /// said that you were at the station, and a course to the station led to the garage.
    #[test]
    fn outposts_on_a_moon_are_part_of_it_on_the_map() {
        tl_world::set_outposts(true);
        let v = ship_at(body::CORRIN, DVec3::Z * 15_000.0);
        for (id, name) in [("reefwright", "Reefwright shell"), ("harrow", "Harrow refinery"), ("stackhouse", "Stackhouse"), ("ostrell", "Ostrell Bastion"), ("lantern", "Lantern Gardens"), ("picket", "Picket 9"), ("oru", "Oru"), ("corrin", "Corrin Ring")] {
            assert_eq!(v.name(v.body_named(id).unwrap()), Some(name));
        }
        for b in v.bodies().iter().filter(|b| b.kind == Kind::Site) {
            let at = ship_at(b.id, DVec3::Y * 2.0);
            let moon = v.name(moon_of(&v, b.id).unwrap()).unwrap().to_lowercase();
            assert_eq!(where_is(&at, at.pose(EntityId(1)).unwrap()), (b.name.clone(), moon));
        }
    }

    /// Over Hale and Sill no outpost was marked, only other worlds.
    #[test]
    fn the_nearest_outposts_of_the_moon_you_are_at_are_marked() {
        tl_world::set_outposts(true);
        for (moon, near) in [(body::ORU, "Rimwatch"), (body::SILL, "Last Light"), (body::HALE, "Motor Pool 3")] {
            let w = tl_world::World::with_sites();
            let site = w.bodies().iter().find(|b| b.name == near).unwrap();
            let at = w.anchor(site.id).unwrap().pos;
            let out = shown(&Nav::default(), &ship_at(moon, at + at.normalize() * 8_000.0));
            let all = out["markers"].as_array().unwrap();
            assert_eq!((&all[0]["name"], all.len()), (&json!(near), 4), "{all:?}");
            let site = |m: &Value| w.bodies().iter().any(|b| b.kind == Kind::Site && m["name"] == b.name.as_str());
            assert!(all.iter().all(site), "{all:?}");
        }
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
