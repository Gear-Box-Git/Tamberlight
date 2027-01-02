//! Where you are, what is near, and how a landing is going, in the interface's words.

use crate::view::View;
use glam::DVec3;
use std::cell::{Cell, RefCell};
use serde_json::{json, Value};
use tl_core::msg::{GameEvent, TowerLine};
use tl_core::{EntityId, FrameId, Pose, Tick, TICK_DT};
use tl_flight::ShipState;
use tl_sim::lamps::{lamps, Lamps};
use tl_sim::{berths, mated, pad_frame, pad_list, pads, ship_docks};
use tl_world::body;
use tl_world::data::{Body, Kind};

/// Closer to a place than this, its marker is only in the way.
const HERE: f64 = 1_500.0;
/// The same for a town, whose pads are at its edge.
const IN_TOWN: f64 = 400.0;
/// From a home hangar's pad to clear space outside its door, metres along the pad's own axes.
const WAY_OUT: DVec3 = DVec3::new(0.0, 6.0, -150.0);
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

/// The gates, markers and ships of jobs are all nearer to their port than this, metres.
const ABROAD: f64 = 60_000.0;
/// The same for a whole world: how high over it.
const OVER_A_WORLD: f64 = 200_000.0;

/// Nobody walks further than this from the middle of a town or station, metres.
const ON_FOOT: f64 = 2_000.0;

/// The lights to follow, and what they were lit for.
struct Lit {
    station: u16,
    pad: u16,
    leaving: bool,
    /// Where the ship was, from the station.
    from: DVec3,
    /// Another one whenever they change.
    number: u32,
    lamps: Lamps,
}

/// Lights over land and round a station lead in from the side a ship comes from. Further off than this, metres, they
/// move to the side it is on now, once that is this far round from where it was, as an angle.
const MOVE_OVER: f64 = 3_500.0;
const OTHER_SIDE: f64 = 0.9;

#[derive(Default)]
pub struct Nav {
    told: Cell<Option<Told>>,
    lit: RefCell<Option<Lit>>,
    lit_before: Cell<u32>,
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
        into["lamps"] = self.light(view, at, flying, &into["landing"]).into();
        into["tower"] = tower_at(view, &here).into();
        into["place"] = place.into();
        into["here"] = here.into();
        // On foot, client/boot/guide.gd points the way.
        if flying.is_some() {
            into["markers"] = markers(view, at);
        }
    }

    /// Lights the way a tower has cleared, or puts it out. Gives its number, 0 for none.
    fn light(&self, view: &View, at: Pose, flying: Option<&str>, landing: &Value) -> u32 {
        let mut lit = self.lit.borrow_mut();
        let leaving = landing["state"] == "leaving";
        let on = (leaving || landing["state"] == "cleared") && landing["opening"] != true;
        let wanted = self.told.get().filter(|_| on).and_then(|t| Some((t.station, t.pad?, flying?)));
        let Some((station, pad, model)) = wanted else {
            *lit = None;
            return 0;
        };
        let Some(from) = view.seen_from(at, FrameId::Body(station)).map(|p| p.pos) else { return 0 };
        let stays = |l: &Lit| {
            let moved = from.length() > MOVE_OVER && !leaving && from.angle_between(l.from) > OTHER_SIDE;
            (l.station, l.pad, l.leaving) == (station, pad, leaving) && !moved
        };
        if let Some(l) = lit.as_ref().filter(|l| stays(l)) {
            return l.number;
        }
        let half = tl_sim::cabin::ship_spec(model).map_or(0.0, |s| s.size.z / 2.0);
        let number = self.lit_before.get() + 1;
        self.lit_before.set(number);
        *lit = lamps(view.world(), station, pad, from, half, leaving).map(|lamps| Lit { station, pad, leaving, from, number, lamps });
        lit.as_ref().map_or(0, |l| l.number)
    }

    /// The lights that `lamps` is the number of, in the frame of the body they hang by.
    pub fn lights(&self) -> Option<(u16, bool, Lamps)> {
        self.lit.borrow().as_ref().map(|l| (l.station, l.leaving, l.lamps.clone()))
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
        // In a long hangar a ship may have rolled far towards the door before that is open.
        let at_home = |p: u16| {
            let inside = || Some(pad_list(t.station).get(usize::from(p))?.has_in_it(&view.seen_from(at, FrameId::Body(t.station))?));
            from(p).is_some_and(|f| f.length() < ON_PAD) || inside() == Some(true)
        };
        // Asked while standing on a pad: the tower answers once the door is open.
        let on = (0..pads(t.station).len() as u16).find(|p| at_home(*p));
        let opening = t.state == "asked" && on.is_some();
        if opening {
            (t.state, t.pad) = ("leaving", on);
        }
        if std::mem::take(&mut t.fresh) && t.pad.is_some_and(at_home) {
            t.state = "leaving";
        }
        let from = t.pad.and_then(from);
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
        if tl_sim::pad_list(t.station).get(usize::from(pad)).is_some_and(|p| p.bay.is_some()) {
            v["hangar"] = true.into();
        }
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

/// The `landing` key for a ship that no tower has given a pad. `open` where the landing computer could
/// put it down on open ground, with how far that is once it is on its way, and `down` once it stands.
pub fn open_ground(view: &View, ship: &ShipState) -> Value {
    if ship.is_down() {
        return json!({ "state": "down" });
    }
    let near = || view.outside(ship.pose, 0).and_then(|p| pad_frame(view.world(), &p, Tick((view.now() / TICK_DT) as u64)));
    if ship.burn.is_some() || near().is_none() {
        return json!({});
    }
    let mut v = json!({ "state": "open" });
    if let Some(to) = ship.landing {
        v["distance"] = to.pos.distance(ship.pose.pos).into();
        v["height"] = (ship.pose.pos - to.pos).dot(to.up).max(0.0).into();
    }
    v
}

/// The body whose tower answers here, or -1.
fn tower_at(view: &View, here: &str) -> i64 {
    let named = |id: &u16| view.name(*id).is_some() && on_map(view, *id) == here;
    tl_sim::towers().iter().copied().find(named).map_or(-1, i64::from)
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
    let id = body_at(view, at);
    let Some(name) = id.and_then(|b| view.name(b)) else { return ("Open space".into(), String::new()) };
    (name.into(), on_map(view, id.unwrap_or_default()))
}

/// The town, outpost, station or moon that somebody is at.
pub fn body_at(view: &View, at: Pose) -> Option<u16> {
    let at = at_port(view, at);
    match view.outside(at, 0).map(|p| p.frame) {
        Some(FrameId::Body(body::CORRIN_RIM)) => Some(body::CORRIN),
        Some(FrameId::Body(b)) => Some(b),
        _ => view.pulled_by(at),
    }
}

/// The same, but a ship on or close above a town's pads is at the town, though it is measured from the moon.
pub fn town_at(view: &View, at: Pose) -> Option<u16> {
    let b = body_at(view, at)?;
    let town = view.bodies().iter().filter(|t| moon(view, t.id) == Some(b)).map(|t| t.id);
    let near = |t: &u16| view.seen_from(at, FrameId::Body(*t)).is_some_and(|p| p.pos.length() < HERE);
    Some(town.into_iter().find(near).unwrap_or(b))
}

/// A body's id on the map, where a town or an outpost on a moon is part of that moon.
fn on_map(view: &View, body: u16) -> String {
    map_id(view.name(moon(view, body).unwrap_or(body)).unwrap_or_default())
}

/// The id on the map of a place with this name. The belt's one port is the belt.
pub fn map_id(name: &str) -> String {
    let key = match name {
        "False Bottom" => "Grindstone",
        "Wreck of the Patience" => "Patience",
        _ => name,
    };
    key.to_lowercase().split(' ').next().unwrap_or_default().into()
}

/// The body of a port, a moon or an outpost, by its key in `data/jobs`.
pub fn port(view: &View, key: &str) -> Option<u16> {
    let named = |b: &&Body| match b.id {
        body::CORRIN => key == "corrin",
        _ => b.name.to_lowercase() == key.replace('_', " "),
    };
    let built = || tl_sim::scene().iter().find(|b| b.name == key).map(|b| b.pose.frame);
    view.bodies().iter().find(named).map(|b| b.id).or_else(|| if let FrameId::Body(b) = built()? { Some(b) } else { None })
}

/// The moon a town or an outpost stands on.
pub fn moon(view: &View, body: u16) -> Option<u16> {
    let b = view.world().body(body).filter(|b| b.kind == Kind::Site)?;
    view.world().anchor(b.id).and_then(|a| if let FrameId::Body(m) = a.frame { Some(m) } else { None })
}

/// What setting a course to a place means: Oru has one port, so that is where people going there want to be.
pub fn meant(body: u16) -> u16 {
    if body == body::ORU { body::VANTRY } else { body }
}

/// A place to go to, as the interface has it: `at` is its moon's id on the map, or its own.
pub fn place(view: &View, body: u16) -> Option<Value> {
    let name = view.name(body)?;
    let on = moon(view, body).and_then(|m| Some(map_id(view.name(m)?)));
    Some(json!({ "body": body, "name": name, "at": on.unwrap_or_else(|| map_id(name)) }))
}

/// Whether someone at `subject` would have to fly to a place.
pub fn is_far(view: &View, subject: EntityId, body: u16) -> bool {
    let away = view.pose(subject).and_then(|p| view.seen_from(p, FrameId::Body(body))).map(|p| p.pos.length());
    away.is_some_and(|d| d > ON_FOOT)
}

/// Whether a place is further off than anything its jobs do around it, so that the next step is the flight there.
/// A world is as near as its ground or its clouds, not its middle.
pub fn is_abroad(view: &View, subject: EntityId, body: u16) -> bool {
    let world = view.bodies().iter().find(|b| b.id == body && matches!(b.kind, Kind::Giant | Kind::Moon)).map_or(0.0, |b| b.radius);
    let away = view.pose(subject).and_then(|p| view.seen_from(p, FrameId::Body(body))).map(|p| p.pos.length() - world);
    away.is_some_and(|d| d > if world > 0.0 { OVER_A_WORLD } else { ABROAD })
}

/// Every town, outpost and station there is, for the map.
pub fn places(view: &View) -> Value {
    view.bodies().iter().filter(|b| matches!(b.kind, Kind::Site | Kind::Station) && b.id != body::CORRIN_RIM).filter_map(|b| place(view, b.id)).collect()
}

/// Puts where the job in hand goes, then the place chosen on the map, before the nearest places in `into`,
/// however many are nearer. With a pad given there, it is the pad.
pub fn mark_the_way(view: &View, subject: EntityId, chosen: Option<u16>, job: Option<u16>, into: &mut Value) {
    let Some(at) = view.pose(subject) else { return };
    let here = where_is(view, at).1;
    let landing = &into["landing"];
    let (station, pad) = (landing["station"].as_str().unwrap_or_default().to_owned(), landing["pad"].as_u64());
    let (leaving, down) = (landing["leaving"] == true, landing["state"] == "landed");
    let mut way: Vec<Value> = vec![];
    let mut add = |name: String, tone: &str, to: Pose, near: f64| {
        let Some(mut it) = marker(view, at, to, near).map(|m| m.1) else { return };
        it["name"] = name.into();
        it["tone"] = tone.into();
        it["goal"] = true.into();
        way.push(it);
    };
    let berth = |id: u16| berths(id).get(pad? as usize).copied();
    // Out of a hangar there is one way, and it is behind a door until the tower opens it.
    let from = view.world().bodies().iter().find(|b| leaving && b.name == station).map(|b| b.id);
    if let Some((from, pad)) = from.zip(pad) {
        let front = tl_sim::pad_list(from).get(pad as usize).is_some_and(|p| p.bay.is_some() && !p.is_pit());
        if let Some(p) = berth(from).filter(|_| front) {
            add("Way out".into(), "good", Pose { pos: p.pos + p.rot * WAY_OUT, ..p }, 40.0);
        }
    }
    let mut wanted: Vec<u16> = job.into_iter().chain(chosen).collect();
    wanted.dedup();
    for id in &wanted {
        let Some(b) = view.world().body(*id) else { continue };
        let tone = if job == Some(*id) { "good" } else { "" };
        if b.name == station && !leaving {
            if let (Some(p), false) = (berth(*id), down) {
                let n = pad.unwrap_or_default();
                let word = if tl_sim::pad_list(*id).get(n as usize).is_some_and(|p| p.bay.is_some()) { "hangar" } else { "pad" };
                add(format!("{}, {word} {}", b.name, n + 1), tone, p, 30.0);
                continue;
            }
        }
        add(b.name.clone(), tone, View::body_origin(*id), if b.kind == Kind::Site { IN_TOWN } else { HERE });
    }
    // From another world a town and its moon are one point in the sky, so one name is enough.
    let hosts: Vec<_> = wanted.iter().filter_map(|id| moon(view, *id)).filter_map(|m| view.name(m)).filter(|n| map_id(n) != here).collect();
    let Some(all) = into.get_mut("markers").and_then(Value::as_array_mut) else { return };
    let named = |m: &Value| wanted.iter().any(|id| view.name(*id) == m["name"].as_str()) || hosts.iter().any(|n| m["name"] == *n);
    all.retain(|m| !named(m));
    all.splice(0..0, way);
}

/// Where a spot is and how far. Nothing when it is nearer than `near`.
fn marker(view: &View, at: Pose, to: Pose, near: f64) -> Option<(f64, Value)> {
    let away = view.seen_from(at, to.frame)?.pos.distance(to.pos);
    if away < near {
        return None;
    }
    let ((pos, _), (eye, _)) = (view.draw_pose(to)?, view.draw_pose(at)?);
    // A point 100 million km off would be lost to rounding, so mark the way there instead.
    let mark = eye + (pos - eye).normalize_or(DVec3::NEG_Z) * away.min(10_000.0);
    let (mark, away) = view.over_the_horizon(at, to).unwrap_or((mark, away));
    Some((away, json!({ "distance": away, "position": { "Vector3": [mark.x, mark.y, mark.z] } })))
}

/// Ports, outposts and moons, nearest first. Those on a moon show only once you are at it, and it does not.
fn markers(view: &View, at: Pose) -> Value {
    let (_, here) = where_is(view, at);
    let wanted = |b: &&Body| match b.kind {
        Kind::Moon => on_map(view, b.id) != here,
        Kind::Station => b.id != body::CORRIN_RIM,
        Kind::Site => on_map(view, b.id) == here,
        Kind::Star | Kind::Giant => false,
    };
    let one = |b: &Body| {
        let (away, mut it) = marker(view, at, View::body_origin(b.id), HERE)?;
        it["name"] = b.name.as_str().into();
        it["tone"] = "".into();
        it["distance"] = (it["distance"].as_f64()? - surface(b.kind, b.radius)).max(0.0).into();
        Some((b.kind, (away, it)))
    };
    let mut found: Vec<_> = view.bodies().iter().filter(wanted).filter_map(one).collect();
    found.sort_by(|a, b| a.1.0.total_cmp(&b.1.0));
    // In space there is always a world among them, however many small stations are nearer.
    let world = found.iter().position(|f| f.0 == Kind::Moon).filter(|n| !is_moon(view, &here) && *n >= MOST);
    if let Some(n) = world {
        let moon = found.remove(n);
        found.insert(MOST - 1, moon);
    }
    found.into_iter().take(MOST).map(|f| f.1.1).collect()
}

/// Whether an id on the map is a moon's.
fn is_moon(view: &View, id: &str) -> bool {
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
pub mod tests {
    use super::*;
    use glam::DQuat;
    use tl_core::msg::EntityState;
    use tl_core::Velocity;

    /// Whether the outposts are there is one switch for the whole program, and tests run side by side. Hold on to what
    /// this gives for as long as it matters.
    pub fn outposts(open: bool) -> std::sync::MutexGuard<'static, ()> {
        static ONE: std::sync::Mutex<()> = std::sync::Mutex::new(());
        let held = ONE.lock().unwrap_or_else(|e| e.into_inner());
        tl_world::set_outposts(open);
        held
    }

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
        let _held = outposts(false);
        let out = shown(&Nav::default(), &ship_at(body::CORRIN, DVec3::Z * 700.0));
        assert_eq!((&out["place"], &out["here"]), (&json!("Corrin Ring"), &json!("corrin")));
        let names: Vec<_> = out["markers"].as_array().unwrap().iter().map(|m| m["name"].as_str().unwrap()).collect();
        // Tests beside this one put the outposts in the world, and then five places are nearer than Oru.
        let oru = names.contains(&"Oru") || tl_world::outposts_open();
        assert!(oru && !names.contains(&"Vantry") && !names.contains(&"Corrin Ring"), "{names:?}");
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

    /// "Follow the lights", said the towers, and there were none.
    #[test]
    fn a_tower_lights_the_way_it_clears() {
        let mut nav = Nav::default();
        let v = ship_at(body::VANTRY, DVec3::new(3_000.0, 900.0, 0.0));
        assert_eq!((&shown(&nav, &v)["lamps"], nav.lights().is_none()), (&json!(0), true));
        nav.asked(body::VANTRY, Some(1));
        assert_eq!(shown(&nav, &v)["lamps"], 0, "not before the tower has answered");
        nav.hear(&GameEvent::Tower { station: body::VANTRY, line: TowerLine::Cleared { pad: 1 } });
        let first = shown(&nav, &v)["lamps"].clone();
        assert!(first != 0);
        let (station, leaving, l) = nav.lights().unwrap();
        assert_eq!((station, leaving), (body::VANTRY, false));
        assert!(l.edge.iter().all(|e| e.distance(pads(body::VANTRY)[1].pos) < 30.0));
        // They hang still while the ship comes in, and move over only for one that went round to the other side.
        assert_eq!(shown(&nav, &ship_at(body::VANTRY, DVec3::new(1_000.0, 500.0, 900.0)))["lamps"], first);
        let other = shown(&nav, &ship_at(body::VANTRY, DVec3::new(-6_000.0, 900.0, 0.0)))["lamps"].clone();
        assert!(other != first && other != 0);
        nav.hear(&GameEvent::Tower { station: body::VANTRY, line: TowerLine::Landed });
        assert_eq!(shown(&nav, &ship_at(body::VANTRY, pads(body::VANTRY)[1].pos))["lamps"], 0, "down, so out");
    }

    #[test]
    fn a_ship_that_leaves_her_hangar_is_lit_the_way_out() {
        let mut nav = Nav::default();
        let v = ship_at(body::CORRIN, pads(body::CORRIN)[2].pos);
        nav.asked(body::CORRIN, Some(1));
        assert_eq!(shown(&nav, &v)["lamps"], 0, "the door is still shut");
        nav.hear(&GameEvent::Tower { station: body::CORRIN, line: TowerLine::Cleared { pad: 2 } });
        assert!(shown(&nav, &v)["lamps"] != 0);
        assert!(nav.lights().unwrap().1, "out, not in");

        // One that rolled up to the door while it opened was taken for one that wants to come in.
        let pad = pads(body::CORRIN)[2];
        let mut nav = Nav::default();
        nav.hear(&GameEvent::Tower { station: body::CORRIN, line: TowerLine::Cleared { pad: 2 } });
        let out = shown(&nav, &ship_at(body::CORRIN, pad.pos + pad.up() * 3.0 + pad.forward() * 27.0));
        assert_eq!(out["landing"]["state"], "leaving");
    }

    /// Five stations are nearer to Corrin than Oru is, and a player who had set a course to Oru saw no mark for it.
    /// Jobs in the clouds of Ondra told their pilots to fly to Ondra.
    #[test]
    fn whoever_is_in_the_clouds_of_a_world_is_there() {
        let ondra = View::default().bodies().iter().find(|b| b.kind == Kind::Giant).map(|b| (b.id, b.radius)).unwrap();
        let over = |up: f64| is_abroad(&ship_at(ondra.0, DVec3::X * (ondra.1 + up)), EntityId(1), ondra.0);
        assert_eq!([over(-20_000.0), over(14_000.0), over(150_000.0), over(1.0e6)], [false, false, false, true]);
    }

    #[test]
    fn where_you_are_going_is_marked_however_far() {
        let _held = outposts(true);
        let v = ship_at(body::CORRIN, DVec3::Z * 15_000.0);
        let seen = |job: Option<&str>, course: &str| {
            let mut out = shown(&Nav::default(), &v);
            mark_the_way(&v, EntityId(1), v.body_named(course).map(meant), job.and_then(|k| port(&v, k)), &mut out);
            let all = out["markers"].as_array().unwrap();
            assert!((3..=6).contains(&all.len()));
            let goals = all.iter().filter(|m| m["goal"] == true);
            goals.map(|m| m["name"].as_str().unwrap().to_owned()).collect::<Vec<_>>()
        };
        assert_eq!(seen(None, ""), [""; 0]);
        assert_eq!(seen(None, "oru"), ["Vantry"], "its only port");
        assert_eq!(seen(None, "harrow"), ["Harrow refinery"], "not the pithead");
        assert_eq!(seen(None, "grindstone"), ["False Bottom"], "the port in the middle of the belt");
        assert_eq!(seen(None, "patience"), ["Wreck of the Patience"]);
        // Every mark in client/ui/screens/map_view.gd leads somewhere. Two of them said "Not open yet".
        for mark in ["ondra", "oru", "vantry", "sill", "hale", "corrin", "lantern", "ostrell", "patience", "reefwright", "harrow", "grindstone"] {
            assert!(v.body_named(mark).is_some(), "{mark}");
        }
        assert_eq!(seen(None, "9"), ["High Watch"]);
        assert_eq!(seen(Some("vantry"), ""), ["Vantry"], "with no course at all");
        assert_eq!(seen(Some("vantry"), "hale"), ["Vantry", "Hale"]);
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
            let moon = v.name(moon(&v, b.id).unwrap()).unwrap().to_lowercase();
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

    /// From orbit to the pad, and from the far side of the moon, where the straight way is through the ground.
    #[test]
    fn a_town_is_marked_down_to_its_pad() {
        let mut nav = Nav::default();
        let seen = |nav: &Nav, v: &View| {
            let mut out = shown(nav, v);
            mark_the_way(v, EntityId(1), Some(body::VANTRY), None, &mut out);
            let m = out["markers"][0].clone();
            assert!(out["markers"].as_array().unwrap().iter().filter(|m| m["name"].as_str().unwrap().starts_with("Vantry")).count() <= 1);
            let at = DVec3::from_array(serde_json::from_value(m["position"]["Vector3"].clone()).unwrap());
            (m["name"].as_str().unwrap().to_owned(), m["distance"].as_f64().unwrap(), at)
        };
        let above = ship_at(body::VANTRY, DVec3::Y * 20_000.0);
        let (name, away, at) = seen(&nav, &above);
        assert_eq!((name.as_str(), away.round()), ("Vantry", 20_000.0));
        assert!(at.normalize().dot(DVec3::NEG_Y) > 0.99, "straight down: {at}");

        let far = above.seen_from(Pose { frame: FrameId::Body(body::VANTRY), pos: DVec3::ZERO, rot: DQuat::IDENTITY }, FrameId::Body(body::ORU)).unwrap().pos;
        let side = far.normalize().any_orthonormal_vector();
        let v = ship_at(body::ORU, (DQuat::from_axis_angle(side, 2.5) * far) * 1.1);
        let (_, away, at) = seen(&nav, &v);
        assert!((500_000.0..540_000.0).contains(&away), "round the moon: {away}");
        let up = (v.pose(EntityId(1)).unwrap().pos).normalize();
        assert!(at.normalize().dot(up).abs() < 0.01, "at the horizon, not underfoot");

        nav.asked(body::VANTRY, Some(1));
        nav.hear(&GameEvent::Tower { station: body::VANTRY, line: TowerLine::Cleared { pad: 1 } });
        let pad = pads(body::VANTRY)[1];
        let v = ship_at(body::VANTRY, pad.pos + DVec3::Y * 200.0);
        let (name, away, _) = seen(&nav, &v);
        assert_eq!((name.as_str(), away.round()), ("Vantry, pad 2", 200.0));
    }

    #[test]
    fn a_ship_over_a_moon_may_land_on_open_ground() {
        let v = ship_at(body::ORU, DVec3::Y * 300_000.0);
        let mut s = ShipState::new(v.pose(EntityId(1)).unwrap(), &tl_flight::ShipSpec::tern());
        assert_eq!(open_ground(&v, &s), json!({ "state": "open" }));
        s.landing = Some(tl_flight::LandingTarget::open(DVec3::Y * 200_000.0, DVec3::Y, DVec3::Z));
        assert_eq!(open_ground(&v, &s), json!({ "state": "open", "distance": 100_000.0, "height": 100_000.0 }));
        s.telemetry.feet_down = 3;
        assert_eq!(open_ground(&v, &s), json!({ "state": "down" }));
        let far = ship_at(body::CORRIN, DVec3::Z * 700.0);
        let s = ShipState::new(far.pose(EntityId(1)).unwrap(), &tl_flight::ShipSpec::tern());
        assert_eq!(open_ground(&far, &s), json!({}), "nothing to stand on");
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
