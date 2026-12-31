use crate::link::{Demo, Incoming, Link};
use crate::variant::{from_dict, to_dict};
use crate::view::View;
use crate::wire;
use glam::{DQuat, DVec3};
use godot::prelude::*;
use serde_json::{json, Value};
use std::collections::HashMap;
use tl_core::msg::{Action, Control, EntityState, FootInput, InputFrame, Request, Snapshot, ToClient};
use tl_core::ship::{PilotInput, ShipOwn};
use tl_core::{EntityId, Tick, Velocity, TICK_DT};

/// The one door between scripts and the game. See `docs/CLIENT.md`.
#[derive(GodotClass)]
#[class(init, base=Node, rename=GameLink)]
pub struct Game {
    base: Base<Node>,
    link: Option<Box<dyn Link>>,
    view: View,
    you: Option<EntityId>,
    own_ship: Option<ShipOwn>,
    pilot: PilotInput,
    foot: FootInput,
    input_tick: u64,
    input_owed: f64,
    next_seq: u32,
    followers: HashMap<EntityId, Vec<InstanceId>>,
}

#[godot_api]
impl INode for Game {
    fn ready(&mut self) {
        // Everything else reads positions after this node has moved them.
        self.base_mut().set_process_priority(-100);
    }

    fn process(&mut self, dt: f64) {
        self.view.advance(dt);
        let Some(link) = &mut self.link else { return };
        let incoming = link.poll(dt);
        for m in incoming {
            match m {
                Incoming::Message(m) => self.on_message(m),
                Incoming::Snapshot(s) => self.on_snapshot(s),
                Incoming::Closed(why) => {
                    self.close(&why);
                    return;
                }
            }
        }
        self.send_inputs(dt);
        self.place_followers();
    }
}

#[godot_api]
impl Game {
    /// The server accepted us. `you` is the id of the player's own body.
    #[signal]
    fn connected(you: i64);
    /// `reason` is empty when the player chose to leave.
    #[signal]
    fn disconnected(reason: GString);
    /// `info` has `kind` and, for saved objects, `item` as text.
    #[signal]
    fn spawned(id: i64, info: VarDictionary);
    #[signal]
    fn despawned(id: i64);
    #[signal]
    fn state_changed(id: i64, state: VarDictionary);
    #[signal]
    fn event(event: VarDictionary);
    /// `refusal` is empty when the server agreed.
    #[signal]
    fn replied(seq: i64, refusal: GString);
    /// Every drawn position moved together. Anything that keeps world positions must be reset.
    #[signal]
    fn origin_moved();

    #[func]
    fn host_local(&mut self, _player_name: GString) {
        self.leave();
        self.link = Some(Box::<Demo>::default());
    }

    #[func]
    fn connect_to(&mut self, _address: GString, _player_name: GString) {
        self.leave();
        self.signals().disconnected().emit("Joining a server is not built yet.");
    }

    #[func]
    fn leave(&mut self) {
        if self.link.is_some() {
            self.close("");
        }
    }

    /// Returns the number that `replied` will carry, or -1 if the request makes no sense.
    #[func]
    fn request(&mut self, action: VarDictionary) -> i64 {
        let action = match wire::from_script::<Action>(from_dict(&action)) {
            Ok(a) => a,
            Err(e) => {
                godot_error!("Game.request: {e}");
                return -1;
            }
        };
        let Some(link) = &mut self.link else { return -1 };
        self.next_seq += 1;
        link.request(Request { seq: self.next_seq, action });
        self.next_seq.into()
    }

    /// Any `PilotInput` fields. Fields left out keep their value.
    #[func]
    fn set_pilot(&mut self, input: VarDictionary) {
        match wire::merged(&self.pilot, from_dict(&input)) {
            Ok(p) => self.pilot = p,
            Err(e) => godot_error!("Game.set_pilot: {e}"),
        }
    }

    /// Any `FootInput` fields. Fields left out keep their value.
    #[func]
    fn set_foot(&mut self, input: VarDictionary) {
        match wire::merged(&self.foot, from_dict(&input)) {
            Ok(f) => self.foot = f,
            Err(e) => godot_error!("Game.set_foot: {e}"),
        }
    }

    /// Moves `node` with the thing `id` every frame until either is gone.
    #[func]
    fn follow(&mut self, id: i64, node: Gd<Node3D>) {
        self.followers.entry(EntityId(id as u64)).or_default().push(node.instance_id());
        self.place_followers();
    }

    /// Where `id` is drawn this frame.
    #[func]
    fn transform_of(&self, id: i64) -> Transform3D {
        self.view.drawn(EntityId(id as u64)).map_or(Transform3D::IDENTITY, transform)
    }

    /// Ship the player is inside, or -1.
    #[func]
    fn ship_of(&self, id: i64) -> i64 {
        match self.view.latest(EntityId(id as u64)).map(|s| s.pose.frame) {
            Some(tl_core::FrameId::Interior(ship)) => ship.0 as i64,
            _ => -1,
        }
    }

    #[func]
    fn local_state(&self) -> VarDictionary {
        let Some(state) = self.you.and_then(|y| self.view.latest(y)) else {
            return to_dict(&json!({ "connected": self.link.is_some() }));
        };
        let mut v = script_state(state);
        v["connected"] = true.into();
        v["id"] = state.id.0.into();
        v["time"] = self.view.now().into();
        v["own_ship"] = wire::to_script(&self.own_ship);
        v["pilot"] = wire::to_script(&self.pilot);
        to_dict(&v)
    }
}

impl Game {
    fn close(&mut self, why: &str) {
        self.link = None;
        self.view = View::default();
        self.you = None;
        self.own_ship = None;
        self.followers.clear();
        self.signals().disconnected().emit(why);
    }

    fn on_message(&mut self, m: ToClient) {
        match m {
            ToClient::Welcome { you, tick } => {
                self.you = Some(you);
                self.input_tick = tick.0;
                self.view.heard(tick);
                self.signals().connected().emit(you.0 as i64);
            }
            ToClient::Spawn { id, item, kind, pose } => {
                let state = EntityState { id, pose, vel: Velocity::default(), ship: None, person: None };
                self.view.spawn(state, Tick(0));
                let mut info = json!({ "kind": wire::to_script(&kind) });
                if let Some(item) = item {
                    info["item"] = item.0.to_string().into();
                }
                self.signals().spawned().emit(id.0 as i64, &to_dict(&info));
            }
            ToClient::Despawn { id } => {
                self.view.despawn(id);
                self.followers.remove(&id);
                self.signals().despawned().emit(id.0 as i64);
            }
            ToClient::Reply { seq, result } => {
                let refusal = result.err().map_or(String::new(), |r| format!("{r:?}"));
                self.signals().replied().emit(i64::from(seq), refusal.as_str());
            }
            ToClient::Event(e) => {
                let e = to_dict(&wire::to_script(&e));
                self.signals().event().emit(&e);
            }
        }
    }

    fn on_snapshot(&mut self, s: Snapshot) {
        self.view.heard(s.tick);
        self.own_ship = s.own_ship;
        for e in &s.entities {
            if self.view.update(e, s.tick) {
                self.signals().state_changed().emit(e.id.0 as i64, &to_dict(&script_state(e)));
            }
        }
    }

    fn send_inputs(&mut self, dt: f64) {
        let Some(you) = self.you else { return };
        let seated = self.view.latest(you).and_then(|s| s.person).is_some_and(|p| p.stance == tl_core::person::Stance::Seated);
        let control = if seated { Control::Pilot(self.pilot) } else { Control::Foot(self.foot) };
        // After a long stall, skip ahead instead of sending a burst of old input.
        self.input_owed = (self.input_owed + dt).min(TICK_DT * 5.0);
        while self.input_owed >= TICK_DT {
            self.input_owed -= TICK_DT;
            self.input_tick += 1;
            if let Some(link) = &mut self.link {
                link.send_input(InputFrame { tick: Tick(self.input_tick), control: control.clone() });
            }
        }
    }

    fn place_followers(&mut self) {
        if self.you.is_some_and(|y| self.view.centre_on(y)) {
            self.signals().origin_moved().emit();
        }
        for (id, nodes) in &mut self.followers {
            let Some(at) = self.view.drawn(*id).map(transform) else { continue };
            nodes.retain(|n| match Gd::<Node3D>::try_from_instance_id(*n) {
                Ok(mut node) => {
                    if node.is_inside_tree() {
                        node.set_global_transform(at);
                    }
                    true
                }
                Err(_) => false,
            });
        }
    }
}

fn script_state(s: &EntityState) -> Value {
    json!({
        "pose": wire::to_script(&s.pose),
        "vel": wire::to_script(&s.vel),
        "speed": s.vel.linear.length(),
        "ship": wire::to_script(&s.ship),
        "person": wire::to_script(&s.person),
        // Filled in when the world crate is joined up.
        "air_density": 0.0,
        "height": 0.0,
    })
}

fn transform((p, r): (DVec3, DQuat)) -> Transform3D {
    let q = Quaternion::new(r.x as f32, r.y as f32, r.z as f32, r.w as f32).normalized();
    Transform3D::new(Basis::from_quaternion(q), Vector3::new(p.x as f32, p.y as f32, p.z as f32))
}
