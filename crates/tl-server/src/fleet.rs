//! Ships on loan, for trying out hulls that nobody can buy yet: `--preview ships`, then say
//! `/ship NAME`, or `/ship NAME fly` to begin at the controls. They stand on open ground near Vantry, are never saved, and jobs never hear of
//! them.

use glam::{DQuat, DVec3};
use std::{collections::BTreeMap, f64::consts::TAU};
use tl_core::{AccountId, EntityId, FrameId, ItemId, Pose, Tick, Velocity};
use tl_flight::ShipSpec;
use tl_ledger::derive_id;
use tl_sim::{cabin::Cabin, pads};
use tl_world::{body, World};

/// What a player says to borrow a ship.
pub const COMMAND: &str = "/ship";
/// Said after the name, it puts them in the pilot's seat.
pub const FLY: &str = "fly";
/// Metres from the middle of Vantry. Nearer are its roofs; further, and people leave its frame.
const NEAR: f64 = 700.0;
const FAR: f64 = 2_600.0;
/// Between one ship's outline and the next, metres.
const GAP: f64 = 40.0;
/// Ground this level, in metres off flat under a ship, is good enough to stop looking.
const LEVEL: f64 = 0.1;
/// Steps out from the foot of the ramp.
const BACK: f64 = 1.5;

/// Who has which ship.
#[derive(Default)]
pub struct Fleet(pub BTreeMap<AccountId, EntityId>);

/// The item a borrowed ship goes by. It is not in the books.
pub fn item(who: AccountId, ship: EntityId) -> ItemId {
    ItemId(derive_id("borrowed_ship", &[who.0, ship.0.into()]))
}

/// How far a ship reaches from its middle, metres.
pub fn reach(spec: &ShipSpec) -> f64 {
    spec.size.x.hypot(spec.size.z) / 2.0
}

/// Someone on the ground at the foot of the way in, facing it, in the ship's own axes.
pub fn doorstep(cabin: &Cabin) -> Option<Pose> {
    let entry = cabin.entries.iter().find(|e| cabin.way_in(e).is_some())?;
    let door = cabin.way_in(entry)?;
    let out = (entry.pos - door.pos).with_y(0.0).try_normalize()?;
    let rot = DQuat::from_rotation_y(out.x.atan2(out.z));
    Some(Pose { frame: FrameId::System, pos: entry.pos + out * BACK, rot })
}

/// The levellest free ground near Vantry for a ship to stand on. `taken` holds the ships there
/// already and how far each reaches.
pub fn spot(world: &World, tick: Tick, spec: &ShipSpec, cabin: &Cabin, taken: &[(Pose, f64)]) -> Option<Pose> {
    let frame = FrameId::Body(body::ORU);
    let here = |p: &Pose| world.change_frame(p, &Velocity::default(), frame, tick).map(|(p, _)| p);
    let town = here(pads(body::VANTRY).first()?)?;
    let taken: Vec<_> = taken.iter().filter_map(|(p, r)| Some((here(p)?.pos, *r))).collect();
    let (reach, stands) = (reach(spec), spec.standing_height());
    let mut under: Vec<DVec3> = cabin.entries.iter().map(|e| e.pos).collect();
    under.extend(doorstep(cabin).map(|p| p.pos));
    for x in -2..=2 {
        for z in -3..=3 {
            under.push(DVec3::new(f64::from(x) * spec.size.z / 4.0, -stands, f64::from(z) * spec.size.x / 6.0));
        }
    }
    let mut best: Option<(f64, Pose)> = None;
    let mut far = NEAR + reach;
    while far < FAR {
        let around = (TAU * far / 60.0).ceil() as u32;
        for i in 0..around {
            let way = DQuat::from_rotation_y(TAU * f64::from(i) / f64::from(around)) * DVec3::X;
            let up = (town.pos + town.rot * way * far).normalize();
            let Some((land, _)) = world.surface(body::ORU, up * town.pos.length()) else { continue };
            let radius = world.body(body::ORU)?.radius;
            let pose = Pose { frame, pos: up * (radius + land + stands), rot: DQuat::from_rotation_arc(town.up(), up) * town.rot };
            if taken.iter().any(|(at, r)| at.distance(pose.pos) < r + reach + GAP) {
                continue;
            }
            let worst = best.as_ref().map_or(f64::INFINITY, |b| b.0);
            let mut off: f64 = 0.0;
            for p in &under {
                let at = pose.pos + pose.rot * *p;
                let land = world.surface(body::ORU, at).map_or(f64::INFINITY, |s| s.0);
                off = off.max((at.length() - radius - land).abs());
                if off >= worst {
                    break;
                }
            }
            if off < worst {
                best = Some((off, pose));
                if off < LEVEL {
                    return best.map(|b| b.1);
                }
            }
        }
        far += 60.0;
    }
    best.map(|b| b.1)
}
