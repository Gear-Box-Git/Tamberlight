//! The ship's bays as the player sees them: what each hatch hides, what can be done there, what lies
//! loose, and what a dock would sell and how she would fly with it.

use crate::combat::{job_order, job_words, part, room_words, vec3};
use glam::DVec3;
use serde_json::{json, Value};
use tl_core::EntityId;
use tl_systems::{
    crew::{fix_first, fix_here},
    guns::{stats, Catalogue},
    parts::{Consumer, Grade, Maker},
    spec::{Gun, Hardpoint},
    state::PartState,
    Job, Part, PartKind, Refit, Role, Systems, SystemsSpec, FUSE_TEMP, PART_TEMP,
};

const MAKERS: [Maker; 7] = [Maker::Harrow, Maker::Ostrell, Maker::Reefwright, Maker::Dray, Maker::Calloway, Maker::Halloran, Maker::Patchwork];
const GRADES: [Grade; 4] = [Grade::A, Grade::B, Grade::C, Grade::D];

/// A maker's name as people say it.
fn maker(m: Maker) -> &'static str {
    match m {
        Maker::Harrow => "Harrow",
        Maker::Ostrell => "Ostrell",
        Maker::Reefwright => "Reefwright",
        Maker::Dray => "Dray & Sons",
        Maker::Calloway => "Calloway & Finch",
        Maker::Halloran => "Halloran Volt",
        Maker::Patchwork => "Patchwork",
    }
}

/// What a maker's parts are like, in a few words.
fn manner(m: Maker) -> &'static str {
    match m {
        Maker::Harrow => "Heavy, and lasts",
        Maker::Ostrell => "Takes a beating",
        Maker::Reefwright => "Hard to see on a scanner",
        Maker::Dray => "Plain and honest",
        Maker::Calloway => "Fine work, cool and dear",
        Maker::Halloran => "Strong and light, runs hot",
        Maker::Patchwork => "Cheap, and feels it",
    }
}

/// One part, for a row in a list or the plate on its front.
fn shown(k: PartKind, p: &Part) -> Value {
    let t = p.traits();
    json!({
        "maker": format!("{:?}", p.maker), "by": maker(p.maker), "grade": format!("{:?}", p.grade), "size": p.size, "kg": p.mass(k), "price": p.price(),
        "output": t.output, "tough": t.toughness, "heat": t.heat, "noise": t.noise, "heavy": !p.swappable_in_flight(), "manner": manner(p.maker),
    })
}

fn start(j: Job) -> Value {
    json!({ "text": job_words(j), "order": job_order(j) })
}

/// What `you` can do at a bay from where their feet are, the likeliest first. Never more than two.
fn acts(s: &Systems, spec: &SystemsSpec, you: EntityId, k: PartKind, room: usize) -> Vec<Value> {
    let bay = spec.bay(k);
    let Some(me) = s.person(you).filter(|_| bay.room == room) else { return Vec::new() };
    let taken = |j: Job| s.people.iter().any(|p| p.id != you && p.room == room && p.task().is_some_and(|t| t.0 == j));
    if me.task().is_some() {
        return Vec::new();
    }
    let mut jobs: Vec<Job> = Vec::new();
    if s.carried_by(you).is_none() {
        // Mending comes first, the worst of it before the rest.
        jobs.extend(fix_here(s, spec, room).iter().map(|f| f.job).filter(|j| j.part() == Some(k)));
    }
    jobs.extend([Job::FitPart(k), Job::OpenBay(k), Job::PullPart(k), Job::ShutBay(k)]);
    let mut out: Vec<Job> = Vec::new();
    for j in jobs {
        if out.len() < 2 && !out.contains(&j) && !taken(j) && j.can(s, spec, you, room) {
            out.push(j);
        }
    }
    out.into_iter().map(start).collect()
}

/// Everything about bays, loose units, heat and the order to mend things in, for `combat`.
pub fn show(s: &Systems, spec: &SystemsSpec, ship: EntityId, you: EntityId, feet: Option<DVec3>, into: &mut Value) {
    let me = s.person(you);
    let room = me.map(|p| p.room);
    let seat = me.and_then(|p| p.seat()).map(|i| spec.seats[i].role);
    let bays: Vec<_> = PartKind::ALL
        .into_iter()
        .map(|k| {
            let (p, bay) = (s.part(k), spec.bay(k));
            let near = feet.is_some_and(|at| Job::OpenBay(k).in_reach(spec, at, false, 0.0));
            let acts = if near && seat.is_none() { room.map(|r| acts(s, spec, you, k, r)).unwrap_or_default() } else { Vec::new() };
            let hatch = bay.hatch.map(|h| json!({ "at": vec3(h.at), "faces": vec3(h.faces), "wide": h.wide, "deep": h.deep, "foot": h.foot, "up": vec3(h.up) }));
            let heat = heat_words(p);
            json!({
                "kind": format!("{k:?}"), "name": part(k), "room": room_words(&spec.rooms[bay.room].name), "here": room == Some(bay.room), "at": vec3(bay.at), "hatch": hatch, "reach": bay.reach,
                "near": near, "acts": acts, "open": p.open, "out": p.out, "fuses": p.fuses, "temp": p.temp - 273.15, "warm": ((p.temp - tl_systems::state::AMBIENT) / (FUSE_TEMP - tl_systems::state::AMBIENT)).clamp(0.0, 1.5),
                "heat": heat.0, "tone": heat.1, "health": p.health, "patched": p.patched, "spent": p.spent, "limit": bay.size, "part": shown(k, &p.part), "power": s.output(spec, k),
            })
        })
        .collect();
    let loose: Vec<_> = s
        .loose
        .iter()
        .map(|u| {
            json!({
                "id": u.id, "kind": format!("{:?}", u.kind), "name": part(u.kind), "at": vec3(u.at), "held": u.held.map(|h| h.0), "mine": u.held == Some(you), "carry": tl_combat::carry_id(ship, u.id).0,
                "health": u.state.health, "patched": u.state.patched, "part": shown(u.kind, &u.state.part), "worth": s.refit_price(spec, Refit::Sell { unit: u.id }).map_or(0, |p| -p),
                "order": json!({ "type": "Order", "value": { "type": "Take", "value": u.id } }),
            })
        })
        .collect();
    let first: Vec<_> = fix_first(s, spec, room.unwrap_or(0))
        .iter()
        .take(6)
        .map(|f| json!({ "text": job_words(f.job), "room": room_words(&spec.rooms[f.room].name), "far": f.distance, "here": room == Some(f.room), "urgent": f.urgency }))
        .collect();
    let most = spec.half * DVec3::new(0.02, 0.0, 0.03);
    into["bays"] = bays.into();
    into["loose"] = loose.into();
    into["first"] = first.into();
    into["carried"] = s.carried_by(you).map(|u| json!({ "id": u.id, "name": part(u.kind), "kind": format!("{:?}", u.kind) })).unwrap_or(Value::Null);
    into["heat"] = tl_systems::heat_share(s).into();
    into["focus"] = json!(s.shield.focus);
    into["trim"] = json!({ "x": s.trim.x, "z": s.trim.z, "most_x": most.x, "most_z": most.z });
    into["supply"] = s.supply(spec).into();
    // Full strength of one shield side, which is what `ShiftShield` counts in.
    into["shield_strength"] = spec.shield.strength.into();
    // Who has the fine controls, by the same rule as `tl_systems::order`: a ship without an engineer's seat leaves them to the pilot.
    into["fine"] = (seat == Some(Role::Engineer) || seat == Some(Role::Pilot) && !spec.has_role(Role::Engineer)).into();
}

/// How warm a part runs, in a word, with its tone.
fn heat_words(p: &PartState) -> (&'static str, &'static str) {
    match p.temp {
        t if t >= PART_TEMP => ("Cooking", "danger"),
        t if t >= FUSE_TEMP => ("Blowing fuses", "danger"),
        t if t >= FUSE_TEMP - 15.0 => ("Hot", "attention"),
        t if t >= tl_systems::state::AMBIENT + 30.0 => ("Warm", ""),
        _ => ("Cool", ""),
    }
}

fn gun_words(h: &Hardpoint) -> Value {
    let Some((g, s)) = h.fitted.as_ref().zip(stats(h)) else { return Value::Null };
    gun_row(g, &s)
}

fn gun_row(g: &Gun, s: &tl_systems::guns::GunStats) -> Value {
    let by = Catalogue::builtin().gun(&g.model).map_or("", |m| m.maker.as_str());
    json!({
        "model": g.model, "by": by, "size": g.size, "kg": s.mass, "price": g.price(), "kind": crate::combat::kind(s.kind), "shape": format!("{:?}", s.shape),
        "each_second": s.damage * s.rate * f64::from(s.pellets), "range": s.range, "rounds": s.rounds,
    })
}

/// What the dock here sells for her and what is on her now: eight bays, her mounts and her loose parts.
pub fn offers(s: &Systems, spec: &SystemsSpec) -> Value {
    let price = |what: Refit| s.refit_price(spec, what).ok();
    let bays: Vec<_> = PartKind::ALL
        .into_iter()
        .map(|k| {
            let (p, bay) = (s.part(k), spec.bay(k));
            let mut rows = Vec::new();
            for size in bay.size.saturating_sub(1)..=bay.size {
                for m in MAKERS {
                    for grade in GRADES {
                        let new = Part { maker: m, grade, size };
                        let what = Refit::Part { kind: k, part: new, fit: true };
                        let mut row = shown(k, &new);
                        row["price"] = json!(price(what));
                        row["power"] = new.output_in(bay.size).into();
                        row["what"] = crate::wire::to_script(&what);
                        row["spare"] = crate::wire::to_script(&Refit::Part { kind: k, part: new, fit: false });
                        rows.push(row);
                    }
                }
            }
            json!({ "kind": format!("{k:?}"), "name": part(k), "limit": bay.size, "at": vec3(bay.hatch.map_or(bay.at, |h| h.at)), "now": (!p.out).then(|| shown(k, &p.part)), "health": p.health, "patched": p.patched, "power": s.output(spec, k), "rows": rows })
        })
        .collect();
    let guns = &Catalogue::builtin().guns;
    let mounts: Vec<_> = spec
        .hardpoints
        .iter()
        .enumerate()
        .map(|(i, h)| {
            let limit = h.size.saturating_sub(h.mount.size_cost());
            let mut rows = Vec::new();
            for (n, g) in guns.iter().enumerate() {
                for size in g.sizes.0..=g.sizes.1.min(limit) {
                    let what = Refit::Gun { mount: i as u8, gun: Some((n as u8, size)) };
                    let mut row = gun_row(&Gun { model: g.name.clone(), size }, &g.at(size));
                    row["price"] = json!(price(what));
                    row["what"] = crate::wire::to_script(&what);
                    rows.push(row);
                }
            }
            let off = Refit::Gun { mount: i as u8, gun: None };
            json!({ "name": h.name, "limit": limit, "at": vec3(h.at), "turret": h.mount.is_turret(), "now": gun_words(h), "rows": rows, "off": crate::wire::to_script(&off), "off_price": price(off) })
        })
        .collect();
    json!({ "ship": spec.name, "half": vec3(spec.half), "bays": bays, "mounts": mounts })
}

/// How she will fly as she is, or with one change made. Everything is worked out by the rules the server uses.
/// `None` if the change cannot be made.
pub fn flies(s: &Systems, spec: &SystemsSpec, model: &str, what: Option<Refit>) -> Option<Value> {
    let (mut s, mut spec) = (s.clone(), spec.clone());
    if let Some(w) = what {
        s.refit(&mut spec, w, DVec3::ZERO).ok()?;
    }
    let flight = tl_sim::cabin::ship_spec(model)?;
    let stock = SystemsSpec::named(model)?;
    // Everyday flying, so that whoever fights with the power screen now does not change the picture.
    s.use_preset(&spec, tl_systems::spec::Preset::Work);
    let extra = s.extra_mass(&spec) + spec.guns_mass() - stock.guns_mass();
    let kg = flight.dry_mass + extra;
    let full = kg + flight.fuel_capacity;
    let c = s.condition(&spec);
    let normal: u32 = spec.power.normal.iter().map(|b| u32::from(*b)).sum();
    let turning = c.thrusters * (flight.dry_mass + flight.fuel_capacity) / full;
    let push = flight.main.thrust * c.main / full;
    let guns: f64 = spec.hardpoints.iter().filter_map(stats).map(|g| g.damage * g.rate * f64::from(g.pellets)).sum();
    let (armour, most): (f64, f64) = (s.plates.iter().sum(), spec.plates.iter().map(|p| p.hp).sum());
    let shield = s.effect(&spec, Consumer::Shield);
    let cool = s.effect(&spec, Consumer::Cooling) / s.part(PartKind::Reactor).part.traits().heat;
    let scan = spec.scan_range * s.output(&spec, PartKind::Scanner) * if s.supply(&spec) > 0.0 { 1.0 } else { 0.0 };
    let empty = PartKind::ALL.into_iter().find(|k| s.part(*k).out);
    let words = match empty {
        Some(PartKind::Scanner | PartKind::LongDrive | PartKind::AirPlant | PartKind::Shield) if c.engines_dead => "She will not fly like this.".to_owned(),
        Some(k) => format!("The {} bay is empty.", part(k).to_lowercase()),
        None if c.engines_dead => "She will not fly like this.".into(),
        None if s.supply(&spec) + 0.5 < f64::from(normal) => "The reactor cannot feed everything at once.".into(),
        None if cool < 0.85 => "She runs hot. Long fights will blow fuses.".into(),
        None if !c.drive_ready => "No long burns like this.".into(),
        None if push > 1.08 * flight.main.thrust / (flight.dry_mass + flight.fuel_capacity) => "Quicker than she was built to be.".into(),
        None if turning < 0.93 => "Heavy. She will be slow to turn.".into(),
        None => "She flies as she should.".into(),
    };
    Some(json!({
        "kg": kg, "full": full, "power": s.supply(&spec), "needs": normal, "push": push, "turning": turning, "armour": if most > 0.0 { armour / most } else { 0.0 }, "plates": armour,
        "cargo": flight.cargo_capacity, "shield": spec.shield.strength * spec.shield.sides as f64 * s.shield_ceiling(), "charge": spec.shield.regen * shield, "cooling": cool, "scan": scan, "guns": guns, "words": words, "drive": c.drive_ready,
    }))
}

/// Asks for it again at the dock. Scripts send back what [`offers`] gave them.
pub fn read(what: Value) -> Result<Refit, String> {
    crate::wire::from_script(what)
}

#[cfg(test)]
mod tests {
    use super::*;
    use tl_combat::Ask;
    use tl_systems::Order;

    /// The very requests that `client/combat/systems_screen.gd` and `client/engineering/fitting_screen.gd` send.
    #[test]
    fn the_engineers_screens_ask_in_words_the_server_knows() {
        let order = |v: Value| match crate::wire::from_script::<Ask>(json!({ "type": "Order", "value": v })) {
            Ok(Ask::Order(o)) => o,
            other => panic!("{other:?}"),
        };
        assert_eq!(order(json!({ "type": "ShiftShield", "from": 1, "to": 0, "amount": 100.0 })), Order::ShiftShield { from: 1, to: 0, amount: 100.0 });
        assert_eq!(order(json!({ "type": "FocusShield", "value": 1 })), Order::FocusShield(Some(1)));
        assert_eq!(order(json!({ "type": "FocusShield", "value": null })), Order::FocusShield(None));
        assert_eq!(order(json!({ "type": "Trim", "value": [0.1, 0.0, -0.2] })), Order::Trim(DVec3::new(0.1, 0.0, -0.2)));
        assert_eq!(order(json!({ "type": "MoveBlock", "from": null, "to": "LongDrive" })), Order::MoveBlock { from: None, to: Some(Consumer::LongDrive) });
        assert!(matches!(crate::wire::from_script::<Ask>(json!({ "type": "Refit", "value": { "type": "Sell", "unit": 3 } })), Ok(Ask::Refit(Refit::Sell { unit: 3 }))));
        let spec = SystemsSpec::named("tern").unwrap();
        let all = offers(&Systems::new(&spec, 1), &spec);
        for slot in all["bays"].as_array().unwrap().iter().chain(all["mounts"].as_array().unwrap()) {
            let rows = slot["rows"].as_array().unwrap();
            assert!(rows.len() > 7, "{} offers {}", slot["name"], rows.len());
            for what in rows.iter().flat_map(|r| [&r["what"], &r["spare"]]).chain([&slot["off"]]).filter(|w| !w.is_null()) {
                read(what.clone()).unwrap();
            }
        }
    }
}
