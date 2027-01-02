//! What a client works out by itself about a fight: where each shot went, and where thrown things
//! are. The server says who fired and who was hit; none of this decides anything.

use crate::variant::to_dict;
use crate::view::View;
use glam::{DQuat, DVec3};
use godot::prelude::*;
use serde_json::{json, Value};
use std::collections::HashMap;
use tl_core::fight::FightEvent;
use tl_core::{EntityId, FrameId, Pose, TICK_DT};
use tl_gear::catalogue::{Catalogue, FireMode, GunSpec};
use tl_gear::gun::pellets;
use tl_gear::hold::turned;
use tl_gear::stats::fit;
use tl_gear::thrown::{Contact, Flying};
use tl_sim::Around;

/// A server that never says a thrown thing went off is not waited for longer than this, seconds.
const LOST: f64 = 40.0;

struct Tossed {
    kind: String,
    frame: FrameId,
    was: DVec3,
    fly: Flying,
}

/// Numbers of flares among the marks of calls.
const FLARES: u64 = 1 << 62;

pub struct Fight {
    /// The server has fighting switched on: it has said something about it.
    pub on: bool,
    cat: Catalogue,
    guns: HashMap<EntityId, String>,
    tossed: HashMap<u64, Tossed>,
    /// Where marshals were called to, and for how many seconds more. Kept as the server's pose,
    /// because it is minutes long and what is drawn moves.
    calls: HashMap<u64, (Pose, f64)>,
}

impl Default for Fight {
    fn default() -> Self {
        Self { on: false, cat: Catalogue::builtin(), guns: HashMap::new(), tossed: HashMap::new(), calls: HashMap::new() }
    }
}

impl Fight {
    /// Adds to `told`, the event as scripts get it, what has to be worked out here.
    pub fn hear(&mut self, e: &FightEvent, around: &Around, view: &View, told: &mut Value) {
        self.on = true;
        match e {
            FightEvent::Holding { who, gun, .. } => {
                self.guns.remove(who);
                if let Some((id, _)) = gun {
                    self.guns.insert(*who, id.clone());
                }
            }
            FightEvent::Shots { who, burst } => {
                let Some(spec) = self.guns.get(who).and_then(|g| self.cat.gun(g)) else { return };
                let Some(frame) = view.latest(*who).map(|s| s.pose.frame) else { return };
                for (i, s) in burst.shots.iter().enumerate() {
                    let aim = Pose { frame, pos: burst.from, rot: DQuat::from_rotation_arc(DVec3::NEG_Z, s.dir()) };
                    told["value"]["burst"]["shots"][i]["paths"] = paths(spec, burst.seed(i), f64::from(burst.cone), &aim, around, view);
                }
            }
            FightEvent::Thrown { id, kind, at, vel } => {
                let fly = Flying { pos: at.pos, vel: *vel, age: 0.0, fuse: None, stuck: false };
                told["value"]["place"] = place(view, *at);
                self.tossed.insert(*id, Tossed { kind: kind.clone(), frame: at.frame, was: at.pos, fly });
            }
            FightEvent::Stung { from, .. } => told["value"]["place"] = place(view, *from),
            FightEvent::Call { id, at, seconds, .. } => {
                self.calls.insert(*id, (*at, f64::from(*seconds)));
            }
            FightEvent::Flare { id, at, seconds, .. } => {
                // Marked like a call, under a number no call has.
                self.calls.insert(*id | FLARES, (*at, f64::from(*seconds)));
                told["value"]["id"] = json!(*id | FLARES);
            }
            FightEvent::Answered { id } => {
                self.calls.remove(id);
            }
            FightEvent::Went { id, at, .. } => {
                self.tossed.remove(id);
                told["value"]["place"] = place(view, *at);
            }
            _ => {}
        }
    }

    pub fn step(&mut self, around: &Around) {
        let Self { cat, tossed, calls, .. } = self;
        calls.retain(|_, c| {
            c.1 -= TICK_DT;
            c.1 > 0.0
        });
        tossed.retain(|_, t| {
            t.was = t.fly.pos;
            let Some(spec) = cat.thrown.iter().find(|s| s.id == t.kind) else { return false };
            let gravity = around.weight(t.frame, t.fly.pos);
            let ray = |a: DVec3, b: DVec3| around.struck(t.frame, a, b - a).map(|s| Contact { point: a + (b - a) * s.part, normal: s.normal });
            t.fly.step(spec, gravity, 0.004, &ray, TICK_DT);
            t.fly.age < LOST
        });
    }

    /// Thrown things in the air or on the ground, `part` of the way to the next tick, and the places
    /// of open calls, which have the kind `call` and their own numbers.
    pub fn thrown(&self, view: &View, part: f64) -> Value {
        let one = |(id, t): (&u64, &Tossed)| json!({ "id": id, "kind": t.kind, "place": place(view, Pose { frame: t.frame, pos: t.was.lerp(t.fly.pos, part), rot: DQuat::IDENTITY }) });
        let call = |(id, c): (&u64, &(Pose, f64))| json!({ "id": id, "kind": "call", "place": place(view, c.0) });
        self.tossed.iter().map(one).chain(self.calls.iter().map(call)).collect()
    }

    /// What scripts need to know to draw and feel a gun with these parts, or an empty dictionary.
    pub fn gun(&self, id: &str, parts: &[String]) -> VarDictionary {
        let Some(g) = self.cat.gun(id) else { return VarDictionary::new() };
        let Ok(s) = fit(&self.cat, g, parts, 0) else { return VarDictionary::new() };
        let feel = g.kind.feel();
        let modes: Vec<_> = g.modes.iter().map(|m| mode(*m)).collect();
        to_dict(&json!({
            "name": g.name, "maker": g.maker.name(), "kind": format!("{:?}", g.kind), "gap": 60.0 / g.rpm.max(1.0),
            "modes": modes, "kick": s.kick, "aim_s": s.aim_s, "zoom": s.zoom, "flash": s.flash, "energy": format!("{:?}", g.ammo.energy()), "noise": s.noise_m, "speed": g.speed,
            "raise_s": s.raise_s, "loose": feel.loose, "back": feel.back, "settle_s": feel.settle_s, "shove": feel.shove, "lag_s": feel.lag_s,
            "burst": g.modes.iter().find_map(|m| if let FireMode::Burst(n) = m { Some(*n) } else { None }).unwrap_or(0),
            "feed": format!("{:?}", g.feed), "ammo": format!("{:?}", g.ammo), "reload": s.reload, "pellets": g.pellets,
            "slots": g.slots.iter().map(|s| format!("{s:?}")).collect::<Vec<_>>(),
        }))
    }
}

/// Words for the lever on the side of a gun.
pub fn mode(m: FireMode) -> &'static str {
    match m {
        FireMode::Single => "Single",
        FireMode::Burst(_) => "Burst",
        FireMode::Auto => "Auto",
        FireMode::Charge(_) => "Charge",
        FireMode::Hold => "Hold",
        FireMode::Pump | FireMode::Lever | FireMode::Bolt => "By hand",
    }
}

fn paths(spec: &GunSpec, seed: u64, cone: f64, aim: &Pose, around: &Around, view: &View) -> Value {
    let Some(p) = around.pose_in(aim, around.open_frame(aim)) else { return json!([]) };
    let far = spec.far * 1.6;
    let one = |(right, up)| {
        let along = p.rot * turned(right, up) * DVec3::NEG_Z * far;
        let met = around.struck(p.frame, p.pos, along);
        let end = Pose { pos: p.pos + along * met.map_or(1.0, |m| m.part), ..p };
        let mut out = json!({ "from": place(view, p), "to": place(view, end) });
        if let Some(m) = met {
            let (_, turn) = view.draw_pose(p)?;
            out["normal"] = vector(turn * p.rot.inverse() * m.normal);
        }
        Some(out)
    };
    pellets(seed, spec.pellets, cone).into_iter().filter_map(one).collect()
}

/// A drawn position, as a Godot vector.
fn place(view: &View, at: Pose) -> Value {
    view.draw_pose(at).map_or(Value::Null, |(p, _)| vector(p))
}

fn vector(v: DVec3) -> Value {
    json!({ "Vector3": [v.x, v.y, v.z] })
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::doors::{Crates, Ships};
    use crate::walker::Nearby;
    use tl_core::fight::{Burst, Fired};
    use tl_core::msg::EntityState;
    use tl_core::{Tick, Velocity};
    use tl_sim::{scene, AllDoors};
    use tl_world::World;

    #[test]
    fn a_shot_at_the_floor_ends_on_it_and_a_thrown_thing_stays_above_it() {
        let hangar = scene().iter().find(|b| b.name == "corrin_hangar").unwrap();
        let spot = hangar.place.point("bed_1").unwrap().at;
        let feet = Pose { pos: hangar.pose.pos + hangar.pose.rot * (spot + DVec3::Y * 1.0), ..hangar.pose };
        let who = EntityId(1);
        let mut view = View::default();
        view.spawn(EntityState { id: who, pose: feet, vel: Velocity::default(), ship: None, person: None }, Tick(0));
        view.centre_on(who);
        let (doors, ships, world) = (AllDoors::default(), Ships::default(), World::tamber());
        let near = Nearby { doors: &doors, ships: &ships, crates: &Crates::default(), rovers: &crate::rovers::Rovers::default(), view: &view };
        let around = near.at(&world, Tick(0));

        let mut f = Fight::default();
        let mut none = Value::Null;
        f.hear(&FightEvent::Holding { who, gun: Some(("ostrell_p9".into(), vec![])), hold: Default::default() }, &around, &view, &mut none);
        let down = hangar.pose.rot * DVec3::NEG_Y;
        let shot = FightEvent::Shots { who, burst: Burst { round: Default::default(), kick: 1.0, cone: 0.1, seed: u64::MAX, from: feet.pos, shots: vec![Fired::new(0, down)] } };
        let mut told = json!({ "type": "Fight", "value": { "burst": { "shots": [{}] } } });
        f.hear(&shot, &around, &view, &mut told);
        let path = &told["value"]["burst"]["shots"][0]["paths"][0];
        let (from, to) = (path["from"]["Vector3"][1].as_f64().unwrap(), path["to"]["Vector3"][1].as_f64().unwrap());
        assert!((0.2..3.0).contains(&(from - to)), "{path}");
        assert!(path["normal"].is_object());

        f.hear(&FightEvent::Thrown { id: 7, kind: "dray_smoke".into(), at: feet, vel: DVec3::ZERO }, &around, &view, &mut none);
        (0..90).for_each(|_| f.step(&around));
        let at = f.thrown(&view, 1.0)[0]["place"]["Vector3"][1].as_f64().unwrap();
        assert!((at - to).abs() < 0.2, "{at} {to}");

        f.hear(&FightEvent::Call { id: 3, crime: "Assault".into(), by: "Sam".into(), area: "Corrin".into(), at: feet, seconds: 5.0 }, &around, &view, &mut none);
        let call = |f: &Fight| f.thrown(&view, 1.0).as_array().unwrap().iter().find(|t| t["kind"] == "call").cloned();
        assert!(call(&f).unwrap()["place"].is_object());
        (0..(6.0 / TICK_DT) as usize).for_each(|_| f.step(&around));
        assert!(call(&f).is_none(), "a call does not outlast its time");
    }
}
