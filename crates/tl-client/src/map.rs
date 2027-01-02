//! What the map's card says of each place besides the way there: the weather, the law and who is there.

use glam::DVec3;
use crate::{nav, social::Spots, view::View};
use serde_json::{json, Map, Value};
use tl_core::msg::{PlaceNow, Watched};
use tl_core::{FrameId, Pose, Tick, TICK_DT, TICK_HZ};
use tl_world::data::{Body, Kind};
use tl_world::{body, Environment, StormKind, World};

/// Weaker than this, a storm is not worth a word.
const SOME: f64 = 0.15;
const BAD: f64 = 0.6;
/// Wind over the ground, m/s.
const LIGHT: f64 = 5.0;
const STRONG: f64 = 12.0;
/// Air thinner than this is hardly any, pascals.
const THIN: f64 = 5_000.0;
/// Gusts are evened out over this many seconds.
const MINUTE: u64 = 60;

/// Adds to `places`, by their ids on the map. Outposts and stations are there by their number as well.
/// `who` is where the party is, if there is one, and the friends in sight.
pub fn fill(view: &View, news: &[PlaceNow], who: (Option<Spots>, Spots), places: &mut Value) {
    let Value::Object(places) = places else { return };
    let tick = Tick((view.now() / TICK_DT) as u64);
    let (party, friends) = who;
    for b in view.bodies().iter().filter(|b| b.kind != Kind::Star && b.id != body::CORRIN_RIM) {
        let mut one = Map::new();
        if let Some((words, tone)) = weather(view.world(), b, tick) {
            one.insert("weather".into(), words.into());
            one.insert("weather_tone".into(), tone.into());
        }
        // Those in a town or an outpost are on its moon as well.
        let names = |all: &[(u16, String)]| all.iter().filter(|(at, _)| *at == b.id || nav::moon(view, *at) == Some(b.id)).map(|(_, name)| name.clone()).collect::<Vec<_>>();
        if let Some(all) = &party {
            one.insert("crew".into(), json!(names(all)));
        }
        one.insert("friends".into(), json!(names(&friends)));
        let now = news.iter().find(|n| n.body == b.id);
        one.insert("people".into(), now.map_or(0, |n| n.people).into());
        if let Some(law) = now.and_then(|n| n.law) {
            one.insert("threat".into(), if let Watched::At(level) = law { format!("{level:?}").into() } else { Value::Null });
        }
        let marked = (b.kind != Kind::Site || b.id == body::VANTRY).then(|| nav::map_id(&b.name));
        let numbered = matches!(b.kind, Kind::Site | Kind::Station).then(|| b.id.to_string());
        for key in marked.into_iter().chain(numbered) {
            if let Value::Object(all) = places.entry(key).or_insert_with(|| json!({})) {
                all.extend(one.clone());
            }
        }
    }
}

/// In words, and their tone. Nothing for a place in open space, where there is none.
fn weather(world: &World, b: &Body, tick: Tick) -> Option<(String, &'static str)> {
    if b.kind == Kind::Site {
        let at = world.anchor(b.id)?;
        let FrameId::Body(moon) = at.frame else { return None };
        world.body(moon)?.air?;
        return Some(match world.weather(moon, at.pos, tick).storm {
            s if s > BAD => (format!("In {}", a_storm(world, moon, at.pos, tick)), "danger"),
            s if s > SOME => (format!("Edge of {}", a_storm(world, moon, at.pos, tick)), "attention"),
            // Only the city is known well enough to speak of its wind.
            _ if b.id == body::VANTRY => (format!("Clear, {}", wind(world, at, tick)), ""),
            _ => ("Clear".into(), ""),
        });
    }
    let air = b.air?;
    let words = match world.storm_tracks(b.id, tick).len() {
        0 if b.kind == Kind::Giant => "Strong wind in the clouds".into(),
        0 if air.pressure < THIN => "No storms, and hardly any air".into(),
        0 => "No storms".into(),
        1 => a_storm(world, b.id, DVec3::Y * b.radius, tick).replacen('a', "A", 1),
        n => format!("{n} {}s", kind_of_storm(world, b.id, DVec3::Y * b.radius, tick)),
    };
    Some((words, ""))
}

/// What the nearest storm of a moon carries. All storms of one moon carry the same.
fn kind_of_storm(world: &World, moon: u16, pos: DVec3, tick: Tick) -> &'static str {
    match world.nearest_storm(moon, pos, tick).map(|s| s.kind) {
        Some(StormKind::Ice) => "ice storm",
        Some(StormKind::Metal) => "metal-dust storm",
        _ => "dust storm",
    }
}

fn a_storm(world: &World, moon: u16, pos: DVec3, tick: Tick) -> String {
    let kind = kind_of_storm(world, moon, pos, tick);
    format!("{} {kind}", if kind.starts_with('i') { "an" } else { "a" })
}

fn wind(world: &World, at: Pose, tick: Tick) -> &'static str {
    let steps = 0..6;
    let blows = |i: u64| world.sample(&at, Tick(tick.0 + i * MINUTE / 6 * u64::from(TICK_HZ))).wind.length();
    match steps.clone().map(blows).sum::<f64>() / steps.count() as f64 {
        w if w < LIGHT => "light wind",
        w if w < STRONG => "windy",
        _ => "strong wind",
    }
}
