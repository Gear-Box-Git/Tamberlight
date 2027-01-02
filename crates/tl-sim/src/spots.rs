//! Every place that someone in a test world can jump to. The client lists them, the server takes
//! people there. Outposts are among them once they are open.

use crate::{frame_for, ground_under, pad_list, pads, ports, scene, step_ship, AllDoors, Built};
use glam::{DQuat, DVec3};
use tl_core::{ship::{Assists, FlightMode, PilotInput}, FrameId, Pose, Tick, Velocity, TICK_HZ};
use tl_flight::{state::level, ShipSpec, ShipState};
use tl_world::{body, data::Kind, ground, Environment, World};

/// A natural place in `data/world/places.json`. Heading is clockwise from north, in degrees. `air`
/// means that the ground is too rough to stand a ship on. In the belt the body is -1, and `foot` is
/// what a ship there looks at.
#[derive(serde::Deserialize)]
struct Wild {
    id: String,
    group: String,
    name: String,
    body: i32,
    foot: DVec3,
    ship: DVec3,
    heading: f64,
    air: bool,
}

pub struct Spot {
    /// What a player asks for.
    pub id: String,
    pub name: String,
    /// Heading it is listed under.
    pub group: &'static str,
    /// Where someone on foot stands.
    pub foot: Option<Pose>,
    pub ship: Option<Berth>,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Berth {
    /// Down on a pad of this station, or on the next free one.
    Pad { station: u16, pad: u16 },
    /// Metres out from this station's docking port, looking at it.
    OffPort { station: u16, out: f64 },
    /// Metres from the middle of Corrin Ring, looking at it.
    NearRing(f64),
    /// In open space between Corrin Ring and Oru, this share of the way.
    Between(f64),
    /// Over a town, going north on wings: metres up and metres a second.
    Over { town: u16, up: f64, speed: f64 },
    /// Over a moon or giant at a latitude and longitude, going east.
    High { body: u16, lat: f64, lon: f64, up: f64, speed: f64, mode: FlightMode },
    /// Ten kilometres short of Cutter's Shelf, where raiders wait (`data/combat/raiders.ron`).
    Raiders,
    /// Out in the country of a moon, in its frame: heading in degrees, and whether it hovers.
    Wild { body: u16, at: DVec3, heading: f64, air: bool },
    /// Lying still among the rocks of the belt, looking at a place.
    Belt { at: DVec3, look: DVec3 },
    /// Over the middle of a moon's storm, metres up. It moves.
    Storm { body: u16, up: f64 },
    /// Lying still just there, outside any ship.
    There(Pose),
}

/// Half a pad's longer side has to be more than this for a Tern, metres.
const TERN: f64 = 10.0;

const RING: &str = "Corrin Ring";
const VANTRY: &str = "Vantry";
const MINE: &str = "Hale mine";
const FLYING: &str = "In flight";

fn spot(id: impl Into<String>, name: impl Into<String>, group: &'static str) -> Spot {
    Spot { id: id.into(), name: name.into(), group, foot: None, ship: None }
}

/// All of them, for the world this program plays in.
pub fn spots(world: &World) -> Vec<Spot> {
    let mut all = Vec::new();
    let find = |name: &str| scene().iter().find(|b| b.name == name);
    let mut inside = |b: Option<&Built>, group, rooms: &[(&str, &str)]| {
        let Some(b) = b else { return };
        for (point, name) in rooms {
            if let Some(foot) = standing(b, point) {
                all.push(Spot { foot: Some(foot), ..spot(format!("{}/{point}", b.name), *name, group) });
            }
        }
    };
    inside(
        find("corrin_hangar"),
        RING,
        &[("hangar", "Hangar floor"), ("term_jobs", "Job board"), ("term_ship", "Ship terminal")],
    );
    inside(
        find("corrin_hall"),
        RING,
        &[("hall", "Arrivals hall"), ("term_call_1", "Ship desk"), ("arrive_1", "Lodgings"), ("term_guns", "Gun wall"), ("term_wardrobe", "Wardrobe"), ("long_table", "The Long Table"), ("term_jobs_1", "Hiring wall"), ("term_port_1", "Ring Stores")],
    );
    inside(
        find("vantry"),
        VANTRY,
        &[("arrive_1", "Port"), ("npc_street_1", "Street"), ("term_jobs_vantry", "Job board"), ("term_clinic", "Clinic"), ("term_gunsmith", "Gunsmith"), ("term_outfitter", "Suits and armour"), ("term_port", "Port desk"), ("seam_1", "Mining cutting"), ("term_fuel", "Fuel pump"), ("tram_1", "Tram, Port"), ("tram_2", "Tram, Old Town"), ("tram_3", "Tram, East Wall"), ("tram_4", "Tram, The Towers"), ("taxi_1", "Taxi, Port"), ("taxi_2", "Taxi, Old Town"), ("taxi_3", "Taxi, East Wall"), ("taxi_4", "Taxi, The Towers")],
    );
    inside(
        find("hale_prison"),
        MINE,
        &[("arrive_1", "The gate"), ("post_hall_1", "Hall and weigh gate"), ("ore_1", "Digging face of block A"), ("mend_1", "Pump room"), ("post_lift_1", "The lift"), ("watch_g1", "Great chamber"), ("watch_g2", "Old workings"), ("vent_1", "First air shaft"), ("vent_2", "Second air shaft"), ("vent_3", "Third air shaft")],
    );
    inside(find("corrin_hall"), RING, &[("term_ships", "Ships and rovers for sale")]);
    inside(find("gorge_camp"), VANTRY, &[("arrive_1", "The robbers' gorge")]);
    inside(find("firing_range"), VANTRY, &[("arrive_1", "Firing range")]);
    inside(find("harrow_garage"), "Outposts on Oru", &[("term_shop", "Harrow garage, the shop"), ("term_repair", "Harrow garage, repairs")]);
    inside(find("ostrell_dust_clinic"), "Outposts on Oru", &[("bed_med_1", "Leeward, the clinic")]);
    for (place, name) in [
        ("harrow_refinery", "Harrow refinery, ship hall"),
        ("ostrell_bastion", "Ostrell Bastion, ship hall"),
        ("stackhouse", "Stackhouse, ship hall"),
        ("lantern_drum_two", "Lantern Gardens, ship hall"),
        ("reefwright_shell", "Reefwright shell, ship hall"),
        ("odd_lot", "Odd Lot, ship hall"),
        ("burrow", "Burrow, ship hall"),
    ] {
        inside(find(place), "Stations in space", &[("arrive_1", name)]);
    }
    for (station, group) in [(body::CORRIN, RING), (body::VANTRY, VANTRY)] {
        for (pad, p) in pad_list(station).iter().enumerate() {
            let (name, pad) = (if p.bay.is_some() { "Hangar" } else { "Pad" }, pad as u16);
            all.push(Spot { ship: Some(Berth::Pad { station, pad }), ..spot(format!("pad/{station}/{pad}"), format!("{name} {}", pad + 1), group) });
        }
    }
    let air = |body, lat, lon, up, speed| Berth::High { body, lat, lon, up, speed, mode: FlightMode::Air };
    for (id, name, berth) in [
        ("near", "Outside Corrin Ring", Berth::NearRing(3_000.0)),
        ("out", "Where guns work, off Corrin Ring", Berth::NearRing(12_000.0)),
        ("far", "Open space off Corrin Ring", Berth::NearRing(60_000.0)),
        ("raiders", "Where raiders wait", Berth::Raiders),
        ("between", "Half way to Oru", Berth::Between(0.5)),
        ("vantry", "Coming in over Vantry", Berth::Over { town: body::VANTRY, up: 3_000.0, speed: 160.0 }),
        ("entry", "Falling into Oru's air", Berth::High { body: body::ORU, lat: 8.0, lon: 0.0, up: 92_000.0, speed: 900.0, mode: FlightMode::Work }),
        // Flat ground to put down on whatever has gone wrong, 24 km north-east of Vantry: see `tl_world::ground`.
        ("salt", "Over a salt flat near Vantry", air(body::ORU, 16.65, 5.69, 3_000.0, 90.0)),
        ("storm", "Over Oru's dust storm", Berth::Storm { body: body::ORU, up: 4_000.0 }),
        ("ice_storm", "In Sill's ice storm", Berth::Storm { body: body::SILL, up: 1_500.0 }),
        ("metal_storm", "In Hale's metal storm", Berth::Storm { body: body::HALE, up: 600.0 }),
        ("sill", "Over Sill", air(body::SILL, 20.0, 10.0, 4_000.0, 180.0)),
        ("hale", "Over Hale", air(body::HALE, 30.0, 10.0, 4_000.0, 180.0)),
        ("ondra", "Ondra's cloud tops", air(body::ONDRA, 10.0, 90.0, 150_000.0, 250.0)),
    ] {
        all.push(Spot { ship: Some(berth), ..spot(format!("flight/{id}"), name, FLYING) });
    }
    for b in world.bodies() {
        let Some(built) = b.scene.as_deref().and_then(find) else { continue };
        let group = match world.anchor(b.id).map(|a| a.frame) {
            Some(FrameId::Body(body::ORU)) => "Outposts on Oru",
            Some(FrameId::Body(body::SILL)) => "Outposts on Sill",
            Some(FrameId::Body(body::HALE)) => "Outposts on Hale",
            _ if b.kind == Kind::Station => "Stations in space",
            _ => continue,
        };
        // The builders' first mark for people is where a visitor comes in.
        let rooms: Vec<_> = built.place.spawns.iter().filter(|s| for_people(&s.name)).collect();
        let foot = rooms.first().and_then(|s| standing(built, &s.name));
        // False Bottom's pad is too small for a Tern, so nothing larger than a Wren gets in there.
        let room = built.place.volumes("pad").next().is_some_and(|v| v.half.x.max(v.half.z) > TERN);
        let port = ports().iter().any(|p| p.pose.frame == FrameId::Body(b.id)).then_some(Berth::OffPort { station: b.id, out: 400.0 });
        let ship = room.then_some(Berth::Pad { station: b.id, pad: 0 }).or(port);
        all.push(Spot { foot, ship, ..spot(built.name, b.name.as_str(), group) });
    }
    let wild: Vec<Wild> = serde_json::from_str(include_str!("../../../data/world/places.json")).expect("built-in places are valid");
    for w in wild {
        let Ok(body) = u16::try_from(w.body) else {
            all.push(Spot { ship: Some(Berth::Belt { at: w.ship, look: w.foot }), ..spot(format!("wild/{}", w.id), w.name, "The belt") });
            continue;
        };
        let group = match w.group.as_str() {
            "Oru" => "Out on Oru",
            "Sill" => "Out on Sill",
            _ => "Out on Hale",
        };
        let foot = Pose { frame: FrameId::Body(body), pos: w.foot, rot: facing(w.foot, w.heading) };
        let ship = Berth::Wild { body, at: w.ship, heading: w.heading, air: w.air };
        all.push(Spot { foot: Some(foot), ship: Some(ship), ..spot(format!("wild/{}", w.id), w.name, group) });
    }
    all
}

pub fn find_spot(world: &World, id: &str) -> Option<Spot> {
    spots(world).into_iter().find(|s| s.id == id)
}

/// Any place at all, for checking the country, which has far more of them than the list. On a moon by body, latitude and
/// longitude in degrees, metres up and heading: `at/2/13.5/-4`, `at/3/20/10/400/90`. In a cave by its number and metres in
/// its own frame: `cave/0/-23/0/13`. And `storm`, in the middle of Oru's dust storm, wherever that is now, or `storm/3` for another moon's.
pub fn anywhere(world: &World, tick: Tick, id: &str) -> Option<Spot> {
    let mut words = id.split('/');
    let kind = words.next()?;
    let n: Vec<f64> = words.map(|w| w.parse().ok().filter(|n: &f64| n.is_finite())).collect::<Option<_>>()?;
    let whole = |n: f64| (n.fract() == 0.0 && (0.0..1000.0).contains(&n)).then_some(n as u16);
    let on = |body: u16, dir: DVec3, up: f64, heading: f64| {
        let b = world.body(body)?;
        let at = dir * (b.radius + world.surface(body, dir)?.0 + up.max(0.02));
        let ship = Berth::Wild { body, at, heading, air: up > 0.0 };
        Some(Spot { foot: Some(Pose { frame: FrameId::Body(body), pos: at, rot: facing(at, heading) }), ship: Some(ship), ..spot(id, id, FLYING) })
    };
    match (kind, n.as_slice()) {
        ("at", [body, lat, lon, rest @ ..]) => on(whole(*body)?, ground::direction(*lat, *lon), rest.first().copied().unwrap_or(0.0), rest.get(1).copied().unwrap_or(0.0)),
        ("storm", []) => on(body::ORU, world.storm_tracks(body::ORU, tick).first()?.0, 0.0, 0.0),
        ("storm", [body]) => on(whole(*body)?, world.storm_tracks(whole(*body)?, tick).first()?.0, 0.0, 0.0),
        ("cave", [k, x, y, z]) => {
            let cave = world.open_caves().all().get(usize::from(whole(*k)?))?;
            let pos = cave.body(DVec3::new(*x, *y, *z));
            Some(Spot { foot: Some(Pose { frame: FrameId::Body(cave.on), pos, rot: facing(pos, 0.0) }), ..spot(id, id, FLYING) })
        }
        _ => None,
    }
}

/// Upright on a moon, looking this many degrees clockwise from north.
fn facing(at: DVec3, heading: f64) -> DQuat {
    let up = at.normalize();
    let ((east, north), (s, c)) = (ground::compass(up), heading.to_radians().sin_cos());
    level(north * c + east * s, up)
}

/// Where visitors come into built places: free to stand on, and with a way on from there.
pub fn ways_in() -> Vec<Pose> {
    // A hub's marks for ships float in space, and a cell is no place to be put.
    let good = |name: &str| for_people(name) && !name.starts_with("hangar_approach") && !name.starts_with("cell");
    scene().iter().flat_map(|b| b.place.spawns.iter().filter(move |s| good(&s.name)).map(|s| b.out(s.at, s.rot()))).collect()
}

fn for_people(spawn: &str) -> bool {
    !["ship_", "pad_", "crate", "npc_", "watch_", "post_", "queue", "hangar_origin", "rim_floor"].iter().any(|p| spawn.starts_with(p))
}

/// Standing at a builder's mark, or in front of something to use and facing it.
fn standing(b: &Built, name: &str) -> Option<Pose> {
    if let Some(s) = b.place.spawn(name) {
        return Some(b.out(s.at, s.rot()));
    }
    let p = b.place.point(name)?;
    // A seam is marked by its middle, a metre up the rock.
    let up = if p.kind == "seam" { 1.0 } else { 0.0 };
    Some(b.out(p.at - DVec3::Y * up, DQuat::from_rotation_y(p.yaw.to_radians())))
}

impl Berth {
    /// Whether a ship of this size can be there.
    pub fn fits(&self, spec: &ShipSpec) -> bool {
        !matches!(self, Self::Pad { station, .. } if !crate::pad_fits(*station, spec))
    }

    /// A new ship there, fuelled and whole, in the frame that ships there use. `None` if that pad
    /// does not exist.
    pub fn ship(&self, world: &World, spec: &ShipSpec, tick: Tick) -> Option<ShipState> {
        let still = Velocity::default();
        let (pose, ahead, mode) = match *self {
            Self::Pad { station, pad } => {
                let on = *pads(station).get(usize::from(pad))?;
                // The legs a little into the floor, or some ships would hang a hair above it on their thrusters.
                let mut s = ShipState::new(Pose { pos: on.pos + on.up() * (spec.standing_height() - 0.05), ..on }, spec);
                settle(world, &mut s, tick);
                return Some(s);
            }
            Self::OffPort { station, out } => {
                let port = ports().iter().find(|p| p.pose.frame == FrameId::Body(station))?.pose;
                (Pose { pos: port.pos + port.forward() * out, rot: level(-port.forward(), port.up()), ..port }, 0.0, FlightMode::Work)
            }
            Self::NearRing(away) => (Pose { frame: FrameId::Body(body::CORRIN), pos: DVec3::NEG_Z * away, rot: level(DVec3::Z, DVec3::Y) }, 0.0, FlightMode::Work),
            Self::Belt { at, look } => (Pose { frame: FrameId::System, pos: at, rot: level(look - at, DVec3::Y) }, 0.0, FlightMode::Work),
            Self::Wild { body, at, heading, air } => {
                let mut s = ShipState::new(Pose { frame: FrameId::Body(body), pos: at, rot: facing(at, heading) }, spec);
                if !air {
                    upright(world, &mut s, spec, tick);
                    // On rough ground no leg may reach it yet, and thrusters would hold her there.
                    let let_go = PilotInput { gear_down: true, assists: Assists { hold_velocity: false, ..Assists::default() }, ..PilotInput::default() };
                    for _ in 0..3 * TICK_HZ {
                        step_ship(&mut s, &let_go, spec, world, &AllDoors::default(), tick);
                    }
                    s.fuel = spec.fuel_capacity;
                }
                s.visible.gear = if air { 0.0 } else { 1.0 };
                settle(world, &mut s, tick);
                return Some(s);
            }
            Self::There(pose) => (pose, 0.0, FlightMode::Work),
            Self::Raiders => (Pose { frame: FrameId::Body(body::CORRIN), pos: DVec3::new(0.0, 9_000.0, -16_000.0), rot: DQuat::IDENTITY }, 0.0, FlightMode::Work),
            Self::Between(share) => {
                let (from, to) = (world.body_pose(body::CORRIN, tick).pos, world.body_pose(body::ORU, tick).pos);
                (Pose { frame: FrameId::System, pos: from.lerp(to, share), rot: level(to - from, DVec3::Y) }, 0.0, FlightMode::Work)
            }
            // A town's own north is +Z.
            Self::Over { town, up, speed } => (Pose { frame: FrameId::Body(town), pos: DVec3::new(0.0, up, -6_000.0), rot: level(DVec3::Z, DVec3::Y) }, speed, FlightMode::Air),
            Self::High { body, lat, lon, up, speed, mode } => (over(world, body, ground::direction(lat, lon), up)?, speed, mode),
            Self::Storm { body, up } => (over(world, body, world.storm_tracks(body, tick).first()?.0, up)?, 180.0, FlightMode::Air),
        };
        let mut s = ShipState::new(pose, spec);
        s.vel = Velocity { linear: pose.forward() * ahead, ..still };
        s.visible.gear = 0.0;
        (s.visible.mode, s.mode_wanted, s.on_wings) = (mode, mode, mode == FlightMode::Air && spec.wing.is_some());
        s.visible.throttle = if mode == FlightMode::Air { 0.6 } else { 0.0 };
        settle(world, &mut s, tick);
        Some(s)
    }
}

/// Into the frame that ships there use, or its first tick would do it.
fn settle(world: &World, s: &mut ShipState, tick: Tick) {
    let to = frame_for(world, &s.pose, false, tick);
    crate::change_ship_frame(world, s, to, tick);
}

/// Level over a moon, `up` metres above the ground, or above the datum of one that has none.
fn over(world: &World, id: u16, dir: DVec3, up: f64) -> Option<Pose> {
    let b = world.body(id)?;
    let (east, _) = ground::compass(dir);
    Some(Pose { frame: FrameId::Body(id), pos: dir * (b.radius + world.height(id, dir) + up), rot: level(east, dir) })
}

/// More than this above its legs' reach, a ship is flying, not lying about.
const LOW: f64 = 5.0;

/// Level again, and on its legs if it lies on something: for a ship on its back or stuck.
pub fn upright(world: &World, s: &mut ShipState, spec: &ShipSpec, tick: Tick) {
    let down = world.sample(&s.pose, tick).gravity;
    let up = ground_under(world, &s.pose, tick).map(|g| g.normal).filter(|_| down.length() < 0.5).unwrap_or(-down).normalize_or(s.pose.up());
    s.pose.rot = level(s.pose.forward(), up);
    s.vel = Velocity::default();
    s.burn = None;
    if let Some(g) = ground_under(world, &s.pose, tick) {
        let off = spec.standing_height() - g.height;
        s.pose.pos += up * if off > -LOW { off } else { 0.0 };
    }
    s.visible.gear = 1.0;
}
