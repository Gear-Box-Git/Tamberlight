//! Small facts for the slate, the map and the cockpit's screens: the time, the weather, the wind, and what a ship
//! carries and is made of.

use crate::{nav, view::View};
use glam::DVec3;
use serde_json::{json, Map, Value};
use tl_core::{FrameId, Pose, Tick, TICK_DT};
use tl_flight::{ShipSpec, ShipState};
use tl_sim::pads;
use tl_world::{body, StormKind};

/// The world begins at eight in the morning, by the clock that everyone in the system keeps.
const BEGINS: f64 = 8.0 * 3600.0;
/// A ship this near to the middle of a pad stands on it, metres.
const ON_PAD: f64 = 25.0;
/// Weaker than this, a storm is not worth a word.
const SOME: f64 = 0.15;
const BAD: f64 = 0.6;
/// A load this far from the ship's middle, as a share of her length, is as far off as the screen shows.
const OFF: f64 = 0.12;

/// Ship time, as `14:22`.
pub fn clock(seconds: f64) -> String {
    let minutes = ((BEGINS + seconds.max(0.0)) / 60.0) as u64;
    format!("{:02}:{:02}", minutes / 60 % 24, minutes % 60)
}

/// The pad or hangar a ship stands in: `Corrin Ring, hangar 1`. Nothing when she is not on one.
pub fn standing(view: &View, ship: Pose) -> Option<String> {
    let at = view.outside(ship, 0)?;
    view.bodies().iter().map(|b| b.id).find_map(|b| {
        let near = view.seen_from(at, FrameId::Body(b))?;
        let away = |p: &Pose| p.pos.distance(near.pos);
        let (n, _) = pads(b).iter().enumerate().filter(|(_, p)| away(p) < ON_PAD).min_by(|a, b| away(a.1).total_cmp(&away(b.1)))?;
        Some(format!("{}, {} {}", view.name(b)?, if tl_sim::pad_list(b)[n].bay.is_some() { "hangar" } else { "pad" }, n + 1))
    })
}

/// Adds the weather of each moon that has storms, and of the city, to `trips`, by their ids on the map.
pub fn weather(view: &View, trips: &mut Value) {
    let Value::Object(trips) = trips else { return };
    let tick = Tick((view.now() / TICK_DT) as u64);
    let mut put = |id: &str, words: String, tone: &str| {
        let one = trips.entry(id).or_insert_with(|| Value::Object(Map::new()));
        one["weather"] = words.into();
        one["weather_tone"] = tone.into();
    };
    for b in view.bodies() {
        let Some(storm) = view.world().nearest_storm(b.id, DVec3::Y * b.radius, tick) else { continue };
        let words = match (view.world().storm_tracks(b.id, tick).len(), storm.kind) {
            (1, StormKind::Dust) => "A dust storm",
            (1, StormKind::Ice) => "An ice storm",
            (1, StormKind::Metal) => "A metal-dust storm",
            _ => "Several storms",
        };
        put(&nav::map_id(&b.name), words.into(), "");
    }
    // The storms are out in the desert most of the time, so the city has its own line.
    if let Some(city) = view.world().anchor(body::VANTRY) {
        if let FrameId::Body(moon) = city.frame {
            let storm = view.world().weather(moon, city.pos, tick).storm;
            let (words, tone) = match storm {
                s if s > BAD => ("In a dust storm", "danger"),
                s if s > SOME => ("Edge of a dust storm", "attention"),
                _ => ("Clear", ""),
            };
            put("vantry", words.into(), tone);
        }
    }
}

/// How hard the wind blows on a ship and which way it comes from, in degrees as on the compass. Nothing where
/// there is no air.
pub fn wind(view: &View, ship: Pose) -> Option<(f64, f64)> {
    let at = view.outside(ship, 0)?;
    let FrameId::Body(b) = at.frame else { return None };
    let (env, _) = view.surroundings(ship)?;
    if env.air_density <= 0.0 {
        return None;
    }
    // A town has axes of its own: +Y up and +Z north.
    let town = view.world().body(b)?.kind == tl_world::data::Kind::Site;
    let (up, pole) = if town { (DVec3::Y, DVec3::Z) } else { (at.pos.normalize_or(DVec3::Y), DVec3::Y) };
    let north = (pole - up * up.dot(pole)).try_normalize()?;
    let east = north.cross(up);
    let from = f64::atan2(-env.wind.dot(east), -env.wind.dot(north)).to_degrees();
    Some((env.wind.length(), from.rem_euclid(360.0)))
}

/// What is in the hold. `crates` is how many stand there, `room` how many fit.
pub fn cargo(ship: &ShipState, spec: &ShipSpec, crates: usize, room: usize) -> Value {
    // The nose is towards -Z.
    let off = -ship.cargo.at.z * ship.cargo.mass / ship.mass(spec) / (spec.size.x * OFF).max(1.0);
    json!({ "crates": crates, "room": room.max(crates), "kg": ship.cargo.mass, "balance": off.clamp(-1.0, 1.0) })
}

/// What the ship is made of and how it does, for as long as nothing knows better: where ship combat is on, its own
/// list takes the place of this one. `plain` ones have warnings of their own on the HUD.
pub fn parts(ship: &ShipState, spec: &ShipSpec) -> Value {
    let (f, c) = (&ship.faults, &ship.condition);
    let engine = |share: f64| if f.engines_dead { 0.0 } else { share.clamp(0.0, 1.0) };
    let whole = |lost: bool| if lost { 0.0 } else { 1.0 };
    let one = |name: &str, state: f64, note: &str| json!({ "name": name, "state": state, "note": if state > 0.0 { "" } else { note }, "plain": true });
    let mut all = vec![one("Main engines", engine(c.main), "Dead")];
    if spec.lift.is_some() {
        all.push(one("Lift engines", engine(c.lift), "Dead"));
    }
    all.push(one("Thrusters", engine(c.thrusters), "Dead"));
    all.push(one("Long drive", whole(f.engines_dead || !c.drive_ready), "Dead"));
    all.push(one("Heat panels", whole(f.panels_lost), "Torn off"));
    all.push(one("Landing gear", whole(f.gear_lost), "Torn off"));
    if spec.wing.is_some() {
        all.push(one("Left flap", whole(f.flap_jam[0].is_some()), "Stuck"));
        all.push(one("Right flap", whole(f.flap_jam[1].is_some()), "Stuck"));
    }
    all.into()
}

#[cfg(test)]
mod tests {
    use super::*;
    use glam::DQuat;
    use tl_core::{msg::EntityState, EntityId, Velocity};

    fn at(pose: Pose) -> View {
        let mut v = View::default();
        v.spawn(EntityState { id: EntityId(1), pose, vel: Velocity::default(), ship: None, person: None }, Tick(0));
        v.heard(Tick(0));
        v.centre_on(EntityId(1));
        v
    }

    #[test]
    fn the_clock_goes_round() {
        assert_eq!(["08:00", "08:01", "00:00", "08:00"], [0.0, 61.0, 16.0 * 3600.0, 86_400.0].map(clock).each_ref().map(String::as_str));
    }

    #[test]
    fn a_ship_on_a_pad_says_which() {
        let pad = pads(body::VANTRY)[1];
        assert_eq!(standing(&at(pad), pad).as_deref(), Some("Vantry, pad 2"));
        let up = Pose { pos: pad.pos + DVec3::Y * 300.0, ..pad };
        assert_eq!(standing(&at(up), up), None, "above it is not on it");
        assert_eq!(standing(&at(up), pads(body::CORRIN)[0]).as_deref(), Some("Corrin Ring, hangar 1"));
    }

    /// The map said "Weather: Not known" of every place there is.
    #[test]
    fn the_map_has_weather_where_there_is_any() {
        let v = at(pads(body::VANTRY)[0]);
        let mut trips = json!({ "oru": { "trip_min": 3.0 }, "corrin": {} });
        weather(&v, &mut trips);
        assert_eq!(trips["oru"]["trip_min"], 3.0);
        assert!(trips["oru"]["weather"].as_str().unwrap().contains("dust storm"), "{trips}");
        assert_eq!([&trips["sill"]["weather"], &trips["hale"]["weather"]], ["An ice storm", "A metal-dust storm"]);
        assert!(trips["vantry"]["weather"].is_string() && trips["corrin"].get("weather").is_none(), "{trips}");
    }

    #[test]
    fn wind_blows_from_somewhere_in_air_only() {
        let high = Pose { frame: FrameId::Body(body::VANTRY), pos: DVec3::Y * 2_000.0, rot: DQuat::IDENTITY };
        let v = at(high);
        let (speed, from) = wind(&v, high).unwrap();
        assert!(speed > 0.1 && (0.0..360.0).contains(&from), "{speed} from {from}");
        // The same spot, measured from the moon instead of from the town.
        let (far, way) = wind(&v, v.seen_from(high, FrameId::Body(body::ORU)).unwrap()).unwrap();
        let apart = (way - from + 540.0).rem_euclid(360.0) - 180.0;
        assert!((far - speed).abs() < 0.5 && apart.abs() < 3.0, "{far} from {way}, not {speed} from {from}");
        let dock = pads(body::CORRIN)[0];
        assert_eq!(wind(&at(dock), dock), None);
    }

    #[test]
    fn screens_know_the_load_and_what_is_broken() {
        let spec = ShipSpec::tern();
        let mut s = ShipState::new(pads(body::CORRIN)[0], &spec);
        assert_eq!(cargo(&s, &spec, 0, 24), json!({ "crates": 0, "room": 24, "kg": 0.0, "balance": 0.0 }));
        s.cargo = tl_flight::Load { mass: 9_000.0, at: DVec3::new(0.0, 0.0, 8.0) };
        let c = cargo(&s, &spec, 3, 24);
        assert!(c["balance"].as_f64().unwrap() < -0.1, "behind the middle, so heavy in the tail: {c}");
        let bad = |s: &ShipState| parts(s, &spec).as_array().unwrap().iter().filter(|p| p["state"] != 1.0).map(|p| format!("{}: {}", p["name"], p["note"])).collect::<Vec<_>>();
        assert!(bad(&s).is_empty(), "{:?}", bad(&s));
        s.faults.gear_lost = true;
        assert_eq!(bad(&s), ["\"Landing gear\": \"Torn off\""]);
    }
}
