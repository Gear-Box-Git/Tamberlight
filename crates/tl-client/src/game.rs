use crate::doors::Buildings;
use crate::jobs::Jobs;
use crate::link::{Hosted, HostedOptions, Incoming, Link, Net};
use crate::nav::Nav;
use crate::pilot::Pilot;
use crate::variant::{from_dict, to_dict};
use crate::view::View;
use crate::wire;
use glam::{DQuat, DVec3};
use godot::classes::{Os, ProjectSettings};
use godot::prelude::*;
use serde_json::{json, Value};
use std::collections::HashMap;
use std::path::{Path, PathBuf};
use tl_core::msg::{Action, Control, EntityState, FootInput, GameEvent, InputFrame, Snapshot, ToClient};
use tl_core::person::Stance;
use tl_core::ship::{PilotInput, ShipOwn};
use tl_core::{EntityId, FrameId, Tick, Velocity};
use tl_net::InputClock;
use tl_sim::Own;

/// The one door between scripts and the game. See `docs/CLIENT.md`.
#[derive(GodotClass)]
#[class(init, base=Node, rename=GameLink)]
pub struct Game {
    base: Base<Node>,
    link: Option<Box<dyn Link>>,
    /// The world being played, or last played, is the single-player one.
    solo: bool,
    view: View,
    you: Option<EntityId>,
    own_ship: Option<ShipOwn>,
    pilot: PilotInput,
    foot: FootInput,
    /// A quick tap can begin and end between two ticks, so it is kept until one is sent.
    jump_tapped: bool,
    clock: Option<InputClock>,
    flying: Option<Pilot>,
    jobs: Jobs,
    nav: Nav,
    buildings: Buildings,
    followers: HashMap<EntityId, Vec<InstanceId>>,
    /// Things standing on a body or station, by its id.
    fixed: Vec<(u16, InstanceId)>,
}

#[godot_api]
impl INode for Game {
    fn ready(&mut self) {
        // Everything else reads positions after this node has moved them.
        self.base_mut().set_process_priority(-100);
        match Jobs::load(&folders().1) {
            Ok(j) => self.jobs = j,
            Err(e) => godot_error!("The job board has no words: {e}"),
        }
    }

    fn process(&mut self, dt: f64) {
        self.view.advance(dt);
        // A handler may leave or join another server, so look at the link again every time.
        while let Some(m) = self.link.as_mut().and_then(|l| l.poll()) {
            match m {
                Incoming::Connected { tick, rtt } => {
                    self.forget_world();
                    self.clock = Some(InputClock::new(tick, rtt));
                }
                Incoming::Message(m) => self.on_message(m),
                Incoming::Snapshot { snap, own, margin } => self.on_snapshot(snap, own, margin),
                Incoming::Lost => self.signals().connection_lost().emit(),
                Incoming::Closed(why) => {
                    self.close(&why);
                    return;
                }
            }
        }
        self.run_ticks(dt);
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
    /// The connection dropped and is being retried. `connected` follows if it comes back, after
    /// a `despawned` for everything.
    #[signal]
    fn connection_lost();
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

    /// Plays alone on this computer. The same game, but its world and the player's identity in it
    /// have a folder of their own, so nothing passes between it and any multiplayer world.
    #[func]
    fn play_solo(&mut self, player_name: GString) {
        self.start_here(&user_folder().join("solo"), player_name, true);
    }

    /// Starts a multiplayer world on this computer and joins it. It is saved and stopped on leaving.
    #[func]
    fn host_local(&mut self, player_name: GString) {
        self.start_here(&user_folder(), player_name, false);
    }

    /// `address` may leave out the port. Answers with `connected` or `disconnected`.
    #[func]
    fn connect_to(&mut self, address: GString, player_name: GString) {
        self.leave();
        self.solo = false;
        let link = Net::connect(&address.to_string(), &player_name.to_string(), &user_folder(), None);
        self.join(link);
    }

    #[func]
    fn leave(&mut self) {
        if self.link.is_some() {
            self.close("");
        }
    }

    /// Returns the number that `replied` will carry, or -1 if it could not be sent.
    #[func]
    fn request(&mut self, action: VarDictionary) -> i64 {
        let action = match wire::from_script::<Action>(from_dict(&action)) {
            Ok(a) => a,
            Err(e) => {
                godot_error!("Game.request: {e}");
                return -1;
            }
        };
        if let Action::HailTower { station } = action {
            self.nav.asked(station);
        }
        self.link.as_mut().and_then(|l| l.request(action)).map_or(-1, i64::from)
    }

    /// Plots a long burn to a place on the map, such as `oru` or `corrin`. Empty clears it.
    /// Answers like `request`.
    #[func]
    fn set_course(&mut self, place: GString) -> i64 {
        let place = place.to_string();
        let to = self.view.body_named(&place);
        if to.is_none() && !place.is_empty() {
            return -1;
        }
        self.link.as_mut().and_then(|l| l.request(Action::PlotBurn { to })).map_or(-1, i64::from)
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
            Ok(f) => {
                self.jump_tapped |= f.jump;
                self.foot = f;
            }
            Err(e) => godot_error!("Game.set_foot: {e}"),
        }
    }

    /// Moves `node` with the thing `id` every frame until either is gone.
    #[func]
    fn follow(&mut self, id: i64, node: Gd<Node3D>) {
        self.followers.entry(EntityId(id as u64)).or_default().push(node.instance_id());
        self.place_followers();
    }

    /// Keeps `node` at the origin of a body or station from `data/world`, for as long as it exists.
    /// Works before joining a game, and survives leaving one.
    #[func]
    fn follow_body(&mut self, body: i64, node: Gd<Node3D>) {
        if let Ok(b) = u16::try_from(body) {
            self.fixed.push((b, node.instance_id()));
            self.place_followers();
        }
    }

    /// Where `id` is drawn this frame.
    #[func]
    fn transform_of(&self, id: i64) -> Transform3D {
        self.view.drawn(EntityId(id as u64)).map_or(Transform3D::IDENTITY, transform)
    }

    /// Where a drawn point really is: frame (a body id, or -1 for the star system), x, y, z and the
    /// server time in seconds. Made for `World.set_view`.
    #[func]
    fn true_place(&self, drawn: Vector3) -> VarArray {
        let (frame, origin) = self.view.origin();
        let at = origin + DVec3::new(drawn.x.into(), drawn.y.into(), drawn.z.into());
        let frame = if let FrameId::Body(b) = frame { i64::from(b) } else { -1 };
        varray![frame, at.x, at.y, at.z, self.view.now()]
    }

    /// Ship the player is inside, or -1.
    #[func]
    fn ship_of(&self, id: i64) -> i64 {
        match self.view.latest(EntityId(id as u64)).map(|s| s.pose.frame) {
            Some(FrameId::Interior(ship)) => ship.0 as i64,
            _ => -1,
        }
    }

    /// What the interface and cockpit show now. Keys are listed in `client/ui/model/ui_state.gd`;
    /// anything not known is left out.
    #[func]
    fn local_state(&self) -> VarDictionary {
        let Some(me) = self.you.and_then(|y| self.view.latest(y)) else {
            return to_dict(&json!({ "connected": false, "context": "menu" }));
        };
        let seat = self.seat();
        let mut v = json!({
            "connected": true,
            "solo": self.solo,
            "context": if seat.is_some() { "pilot" } else { "foot" },
            "id": me.id.0,
            "pose": wire::to_script(&me.pose),
            "vel": wire::to_script(&me.vel),
            "person": wire::to_script(&me.person),
            "time": self.view.now(),
            "ping_ms": self.link.as_ref().map_or(0.0, |l| l.ping()) * 1000.0,
            "pilot": wire::to_script(&self.pilot),
            "own_ship": wire::to_script(&self.own_ship),
        });
        let inside = seat.and_then(|s| self.view.latest(s));
        if let Some(ship) = inside {
            v["ship_visible"] = wire::to_script(&ship.ship);
            v["ship"] = json!({ "speed": ship.vel.linear.length() });
            v["ship"]["height"] = json!(self.view.surroundings(ship.pose).and_then(|(_, h)| h));
        }
        if let Some(p) = &self.flying {
            let (ship, burn) = p.instruments();
            let height = v["ship"]["height"].take();
            v["ship"] = ship;
            v["ship"]["height"] = height;
            v["burn"] = burn;
        }
        self.nav.show(&self.view, seat.unwrap_or(me.id), seat.is_some(), &mut v);
        self.jobs.show(&mut v);
        to_dict(&v)
    }
}

impl Game {
    fn start_here(&mut self, folder: &Path, player_name: GString, solo: bool) {
        self.leave();
        self.solo = solo;
        let (program, data) = folders();
        self.join(Hosted::start(&program, &data, folder, &player_name.to_string(), HostedOptions { solo }));
    }

    fn join<L: Link + 'static>(&mut self, link: Result<L, String>) {
        match link {
            Ok(l) => self.link = Some(Box::new(l)),
            Err(why) => self.signals().disconnected().emit(why.as_str()),
        }
    }

    fn close(&mut self, why: &str) {
        self.link = None;
        self.forget_world();
        self.signals().disconnected().emit(why);
    }

    fn forget_world(&mut self) {
        let ids = self.view.ids();
        self.view = View::default();
        self.jobs.clear();
        self.nav = Nav::default();
        self.buildings = Buildings::default();
        self.you = None;
        self.own_ship = None;
        self.flying = None;
        self.clock = None;
        self.followers.clear();
        for id in ids {
            self.signals().despawned().emit(id.0 as i64);
        }
    }

    fn on_message(&mut self, m: ToClient) {
        self.buildings.hear(&m);
        match m {
            ToClient::Welcome { you, tick } => {
                self.you = Some(you);
                self.view.heard(tick);
                self.signals().connected().emit(you.0 as i64);
            }
            ToClient::Spawn { id, item, kind, pose } => {
                let state = EntityState { id, pose, vel: Velocity::default(), ship: None, person: None };
                self.view.spawn(state, self.view.newest());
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
                self.jobs.hear(&e);
                self.nav.hear(&e);
                let speech = match &e {
                    GameEvent::Guide { line } => self.jobs.speech(line),
                    _ => None,
                };
                self.signals().event().emit(&to_dict(&speech.unwrap_or_else(|| wire::to_script(&e))));
            }
        }
    }

    fn on_snapshot(&mut self, s: Snapshot, own: Option<Vec<u8>>, margin: i32) {
        self.view.heard(s.tick);
        if let Some(c) = &mut self.clock {
            c.feedback(s.tick, margin);
        }
        if s.own_ship.is_some() {
            self.own_ship = s.own_ship;
        }
        for e in &s.entities {
            if self.view.update(e, s.tick) {
                let state = to_dict(&script_state(e, &self.view));
                self.signals().state_changed().emit(e.id.0 as i64, &state);
            }
        }
        let ship = self.seat();
        if ship.is_none() {
            self.own_ship = None;
        }
        if self.flying.as_ref().map(Pilot::ship) != ship {
            if let Some(old) = self.flying.take() {
                self.view.predict(old.ship(), None);
            }
        }
        let Some(Own::Ship { id, state }) = own.and_then(|b| Own::from_bytes(&b)) else { return };
        if Some(id) != ship {
            return;
        }
        match &mut self.flying {
            Some(p) => p.correct(s.tick, *state, &self.buildings.doors),
            None => self.flying = Some(Pilot::new(id, *state)),
        }
    }

    /// The ship this player is seated in.
    fn seat(&self) -> Option<EntityId> {
        let me = self.view.latest(self.you?)?;
        match me.pose.frame {
            FrameId::Interior(ship) if me.person?.stance == Stance::Seated => Some(ship),
            _ => None,
        }
    }

    fn run_ticks(&mut self, dt: f64) {
        let Some(clock) = &mut self.clock else { return };
        if self.you.is_none() {
            return;
        }
        let ticks: Vec<Tick> = clock.advance(dt).collect();
        let part = clock.fraction();
        let seated = self.seat().is_some();
        let Some(link) = self.link.as_mut() else { return };
        for tick in ticks {
            let jump = self.foot.jump | std::mem::take(&mut self.jump_tapped);
            let control = if seated { Control::Pilot(self.pilot) } else { Control::Foot(FootInput { jump, ..self.foot }) };
            link.send_input(InputFrame { tick, control });
            self.buildings.step();
            if let Some(p) = &mut self.flying {
                p.predict(tick, self.pilot, &self.buildings.doors);
            }
        }
        if let Some(p) = &mut self.flying {
            let pose = p.drawn(part, dt);
            self.view.predict(p.ship(), Some(pose));
        }
    }

    fn place_followers(&mut self) {
        if self.you.is_some_and(|y| self.view.centre_on(y)) {
            self.signals().origin_moved().emit();
        }
        for (id, nodes) in &mut self.followers {
            let Some(at) = self.view.drawn(*id).map(transform) else { continue };
            nodes.retain(|n| put(*n, at));
        }
        let view = &self.view;
        self.fixed.retain(|(body, n)| match view.draw_pose(View::body_origin(*body)) {
            Some(at) => put(*n, transform(at)),
            None => true,
        });
    }
}

/// False once the node is gone.
fn put(node: InstanceId, at: Transform3D) -> bool {
    let Ok(mut node) = Gd::<Node3D>::try_from_instance_id(node) else { return false };
    if node.is_inside_tree() {
        node.set_global_transform(at);
    }
    true
}

/// Where the server program and the `data` folder are.
fn folders() -> (PathBuf, PathBuf) {
    let settings = ProjectSettings::singleton();
    // Beside the game once exported, inside the project while working on it.
    let (program, data) = if Os::singleton().has_feature("editor") {
        (settings.globalize_path("res://bin"), settings.globalize_path("res://../data"))
    } else {
        let here = Os::singleton().get_executable_path().get_base_dir();
        (here.clone(), here.path_join("data"))
    };
    (program.to_string().into(), data.to_string().into())
}

fn user_folder() -> PathBuf {
    Os::singleton().get_user_data_dir().to_string().into()
}

fn script_state(s: &EntityState, view: &View) -> Value {
    let (env, height) = view.surroundings(s.pose).unwrap_or_default();
    let mut state = json!({
        "pose": wire::to_script(&s.pose),
        "vel": wire::to_script(&s.vel),
        "speed": s.vel.linear.length(),
        "ship": wire::to_script(&s.ship),
        "person": wire::to_script(&s.person),
        "air_density": env.air_density,
    });
    if let Some(h) = height {
        state["height"] = h.into();
    }
    state
}

fn transform((p, r): (DVec3, DQuat)) -> Transform3D {
    let q = Quaternion::new(r.x as f32, r.y as f32, r.z as f32, r.w as f32).normalized();
    Transform3D::new(Basis::from_quaternion(q), Vector3::new(p.x as f32, p.y as f32, p.z as f32))
}
