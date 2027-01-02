use crate::combat::Combat;
use crate::damping::Damping;
use crate::deals::Deals;
use crate::doors::{Buildings, Crates, Ships};
use crate::engineering;
use crate::events::Events;
use crate::facts;
use crate::fight::Fight;
use crate::jobs::Jobs;
use crate::map;
use crate::link::{Hosted, HostedOptions, Incoming, Link, Net};
use crate::homes::Homes;
use crate::nav::{self, Nav};
use crate::people::{vec, People};
use crate::pilot::{trips_from, Pilot};
use crate::rovers::{Driver, Rovers};
use crate::social::Friends;
use crate::tales::Tales;
use crate::variant::{from_dict, to_dict, to_variant};
use crate::view::View;
use crate::walker::{Nearby, Walker};
use crate::way::{in_town, Parked, WayOnFoot};
use crate::wire;
use glam::{DQuat, DVec3};
use godot::classes::{Os, ProjectSettings};
use godot::prelude::*;
use serde_json::{json, Value};
use std::collections::HashMap;
use std::path::{Path, PathBuf};
use std::time::{Duration, Instant};
use tl_core::msg::{Action, Channel, Control, EntityState, FootInput, GameEvent, InputFrame, PlaceNow, Snapshot, ToClient, TowerLine, OPEN_CHANNELS};
use tl_core::person::{PersonOwn, Stance};
use tl_core::rover::DriveInput;
use tl_core::ship::{PilotInput, ShipOwn};
use tl_core::social::{Marked, SocialAsk, SocialNews};
use tl_core::war::WarNews;
use tl_core::{EntityId, FrameId, Pose, Tick, Velocity, TICK_DT};
use tl_foot::PersonRig;
use tl_jobs::marks::{By, Look, Mark};
use tl_net::voice::{loudness, Microphone, Over, Voices};
use tl_speech::Scribe;
use tl_net::InputClock;
use tl_sim::{first_hit, Own};

/// The one door between scripts and the game. See `docs/CLIENT.md`.
/// Points of a job further off than this are not drawn, metres.
const MARKS_SEEN: f64 = 20_000.0;

#[derive(GodotClass)]
#[class(init, base=Node, rename=GameLink)]
pub struct Game {
    base: Base<Node>,
    link: Option<Box<dyn Link>>,
    /// The world being played, or last played, is the single-player one.
    solo: bool,
    /// Unfinished features for worlds started from here.
    previews: Vec<String>,
    /// Those that are on in the world being played.
    switched_on: Vec<String>,
    /// New players in a world started here begin in the pilot's seat of a Tern. For checks and pictures.
    #[var]
    start_seated: bool,
    /// The same, but they begin in the flat beside her.
    #[var]
    start_at_home: bool,
    view: View,
    you: Option<EntityId>,
    own_ship: Option<ShipOwn>,
    own_person: Option<PersonOwn>,
    pilot: PilotInput,
    foot: FootInput,
    wheel: DriveInput,
    /// Where whoever drives looks, from straight ahead: yaw to the left and pitch up, radians.
    wheel_look: (f64, f64),
    rovers: Rovers,
    driving: Option<Driver>,
    /// A quick tap can begin and end between two ticks, so it is kept until one is sent.
    jump_tapped: bool,
    trigger_tapped: bool,
    clock: Option<InputClock>,
    /// One of these at most, whichever the server says this player controls.
    flying: Option<Pilot>,
    walking: Option<Walker>,
    jobs: Jobs,
    fight: Fight,
    deals: Deals,
    friends: Friends,
    map_news: Vec<PlaceNow>,
    /// `Friends::shown`, made once for each change.
    friends_shown: VarDictionary,
    /// `Deals::shown`, made once for each change because it is read every frame.
    deals_shown: VarDictionary,
    tales: Tales,
    /// `Tales::shown`, made once for each change.
    tales_shown: VarDictionary,
    events: Events,
    /// `Events::shown`, made once for each change.
    events_shown: VarDictionary,
    nav: Nav,
    homes: Homes,
    /// The body last chosen on the map, until you land there.
    chosen: Option<u16>,
    way: WayOnFoot,
    mine: Parked,
    combat: Combat,
    damping: std::cell::RefCell<Damping>,
    buildings: Buildings,
    crates: Crates,
    ships: Ships,
    followers: HashMap<EntityId, Vec<InstanceId>>,
    people: People,
    microphone: Option<(f64, Microphone)>,
    /// What the player's speech goes out on.
    over: Over,
    /// Writes down what the player says, when they want that.
    scribe: Option<Scribe<Over>>,
    voices: Voices,
    /// Things standing on a body or station, by its id.
    fixed: Vec<(u16, InstanceId)>,
    health: Health,
}

/// How well guessing ahead of the server goes, and what it costs, since the log last asked.
#[derive(Default)]
struct Health {
    snapshots: u32,
    /// Snapshots saying that our keys came too late for their tick.
    late: u32,
    corrections: u32,
    /// Metres the player's own body or ship was off by, at most.
    worst_off: f64,
    frames: u32,
    spent: Duration,
    worst: Duration,
}

impl Health {
    fn corrected(&mut self, off: Option<f64>) {
        if let Some(off) = off {
            self.corrections += 1;
            self.worst_off = self.worst_off.max(off);
        }
    }

    fn frame(&mut self, took: Duration) {
        self.frames += 1;
        self.spent += took;
        self.worst = self.worst.max(took);
    }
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
        match Deals::load(&folders().1) {
            Ok(d) => self.deals = d,
            Err(e) => godot_error!("The shops have no words: {e}"),
        }
        match Tales::load(&folders().1) {
            Ok(t) => self.tales = t,
            Err(e) => godot_error!("The stories have no words: {e}"),
        }
    }

    fn process(&mut self, dt: f64) {
        let began = Instant::now();
        self.catch_up(dt);
        self.health.frame(began.elapsed());
    }
}

impl Game {
    /// Sends what the scribe has written. Somebody who spoke both aloud and by radio is read on both.
    fn pass_on_words(&mut self) {
        while let Some(wrote) = self.scribe.as_mut().and_then(|s| s.poll()) {
            let (over, text) = match wrote {
                Ok(w) => w,
                Err(e) => {
                    godot_warn!("{e}");
                    return;
                }
            };
            let Some(link) = &mut self.link else { continue };
            // As long as a typed message may be.
            let text: String = text.chars().take(240).collect();
            for channel in over.near.then_some(Channel::Nearby).into_iter().chain(over.radio) {
                link.request(Action::Spoke { channel, text: text.clone() });
            }
        }
    }

    fn catch_up(&mut self, dt: f64) {
        self.view.advance(dt);
        self.combat.advance(dt);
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
        while let Some(heard) = self.link.as_mut().and_then(|l| l.poll_voice()) {
            self.voices.hear(heard);
        }
        self.pass_on_words();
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
    /// The player is on foot from now on. Count `yaw` and `pitch` in `set_foot` from these.
    #[signal]
    fn look_from(yaw: f64, pitch: f64);
    /// The player drives a rover from now on, with its lamps as they stand: 0 off, 1 or 2.
    #[signal]
    fn took_wheel(lamps: i64);
    /// The player flies from now on, with the levers as the ship has them: `PilotInput` fields.
    #[signal]
    fn took_levers(levers: VarDictionary);
    /// Something to draw or hear in a ship fight: `Fired`, `Hit`, `Happened`, `Decoy` or
    /// `MissileGone` under `type`. See `combat.rs`. Never comes with combat switched off.
    #[signal]
    fn combat(news: VarDictionary);
    /// Every drawn position moved together. Anything that keeps world positions must be reset.
    #[signal]
    fn origin_moved();

    /// For the frame rate log: what happened since this was last called.
    #[func]
    fn take_health(&mut self) -> VarDictionary {
        let h = std::mem::take(&mut self.health);
        to_dict(&json!({
            "snapshots": h.snapshots,
            "late": h.late,
            "corrections": h.corrections,
            "worst_off": h.worst_off,
            "ms": h.spent.as_secs_f64() * 1000.0 / f64::from(h.frames.max(1)),
            "worst_ms": h.worst.as_secs_f64() * 1000.0,
        }))
    }

    /// Switches on an unfinished feature in every world started from here on.
    #[func]
    fn preview(&mut self, name: GString) {
        self.previews.push(name.to_string());
    }

    /// Plays alone on this computer. The same game, but its world and the player's identity in it
    /// have a folder of their own, so nothing passes between it and any multiplayer world.
    #[func]
    fn play_solo(&mut self, player_name: GString) {
        self.start_here(&user_folder().join("solo"), player_name, true);
    }

    /// Plays alone in the test world, where `Test` requests are answered and everything unfinished
    /// is on. It has a folder of its own too. `fresh` throws the old one away first.
    #[func]
    fn play_test(&mut self, player_name: GString, fresh: bool) {
        self.leave();
        let folder = user_folder().join("test");
        if fresh {
            if let Err(e) = std::fs::remove_dir_all(folder.join("world")) {
                if e.kind() != std::io::ErrorKind::NotFound {
                    self.signals().disconnected().emit(format!("The old test world could not be removed ({e}).").as_str());
                    return;
                }
            }
        }
        self.solo = true;
        let (program, data) = folders();
        self.join(Hosted::start(&program, &data, &folder, &player_name.to_string(), HostedOptions { test: true, seated: self.start_seated, ..Default::default() }));
    }

    /// Whether `Test` requests are answered in this world.
    #[func]
    fn is_testing(&self) -> bool {
        self.has_preview("test".into())
    }

    /// Whether an unfinished feature is on in this world, by its `--preview` name.
    #[func]
    fn has_preview(&self, name: GString) -> bool {
        self.switched_on.iter().any(|p| name == p.as_str())
    }

    /// Every place a test world can take you: `id`, `name`, `group`, and whether you can go on `foot`
    /// or by `ship`.
    #[func]
    fn test_places(&self) -> VarArray {
        let all = tl_sim::spots::spots(self.view.world());
        all.iter().map(|s| to_dict(&json!({ "id": s.id, "name": s.name, "group": s.group, "foot": s.foot.is_some(), "ship": s.ship.is_some() })).to_variant()).collect()
    }

    /// Ships that can be boarded and flown: `model`, `name` and `maker`, by maker.
    #[func]
    fn test_ships(&self) -> VarArray {
        let files = std::fs::read_dir(folders().1.join("ships")).into_iter().flatten().flatten().map(|f| f.path());
        let mut all: Vec<(String, String, String)> = files
            .filter_map(|f| {
                let model = f.file_stem()?.to_str()?.to_owned();
                tl_sim::cabin::cabin(&model)?;
                let spec = tl_flight::ShipSpec::from_ron(&std::fs::read_to_string(&f).ok()?).ok()?;
                Some((spec.maker, spec.name, model))
            })
            .collect();
        all.sort();
        all.iter().map(|(maker, name, model)| to_dict(&json!({ "model": model, "name": name, "maker": maker })).to_variant()).collect()
    }

    /// Jobs that a test world can start: `key`, `title`, `line`, `about`, the port it starts at as
    /// `station`, `seated` if it starts at the controls, and `fights` if it needs ship combat.
    #[func]
    fn test_jobs(&self) -> VarArray {
        self.jobs.for_tests().iter().map(|j| to_dict(j).to_variant()).collect()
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
        let tower = if let Action::HailTower { station } = action { Some(station) } else { None };
        let make = if let Action::Make(ask) = &action { Some(ask.clone()) } else { None };
        let seq = self.link.as_mut().and_then(|l| l.request(action));
        if let Some(ask) = make {
            self.homes.asked(&ask, seq);
        }
        if let Some(station) = tower {
            self.nav.asked(station, seq);
        }
        seq.map_or(-1, i64::from)
    }

    /// Asks something of the ship you are in, shaped like `tl_combat::Ask`, such as
    /// `{"type": "Target", "value": id}`. Answers like `request`.
    #[func]
    fn ship_order(&mut self, ask: VarDictionary) -> i64 {
        match wire::from_script::<tl_combat::Ask>(from_dict(&ask)) {
            Ok(a) => self.link.as_mut().and_then(|l| l.request(Action::Combat(tl_combat::encode(&a)))).map_or(-1, i64::from),
            Err(e) => {
                godot_error!("Game.ship_order: {e}");
                -1
            }
        }
    }

    /// What the dock sells for the ship you are in: `bays` and `mounts`, each with `rows`, whose `what` goes
    /// into `{"type": "Refit", "value": what}` for `ship_order`. Empty away from a dock.
    #[func]
    fn refit_offers(&self) -> VarDictionary {
        to_dict(&self.you.map_or(serde_json::Value::Null, |y| self.combat.offers(&self.view, y)))
    }

    /// How the ship you are in flies, by the server's own rules: as she is for an empty `what`, or with that
    /// change made. Empty if it cannot be made.
    #[func]
    fn refit_flies(&self, what: VarDictionary) -> VarDictionary {
        let what = if what.is_empty() { None } else { match engineering::read(from_dict(&what)) {
            Ok(w) => Some(w),
            Err(e) => {
                godot_error!("Game.refit_flies: {e}");
                return VarDictionary::new();
            }
        } };
        to_dict(&self.you.map_or(serde_json::Value::Null, |y| self.combat.flies(&self.view, y, what)))
    }

    /// Where the hub of a pirate net is drawn, or null for one we have not been told of.
    #[func]
    fn net_at(&self, id: i64) -> Variant {
        self.combat.nets.get(&EntityId(id as u64)).and_then(|p| self.view.draw_pose(*p)).map_or(Variant::nil(), |(at, _)| Vector3::new(at.x as f32, at.y as f32, at.z as f32).to_variant())
    }

    /// Where each manned turret of a ship points, by name, in the ship's axes.
    #[func]
    fn turrets_of(&self, ship: i64) -> VarDictionary {
        self.combat.turrets(EntityId(ship as u64)).into_iter().map(|(n, a)| (n.to_variant(), Vector3::new(a[0], a[1], a[2]).to_variant())).collect()
    }

    /// Where speech goes from now on: to people near, and out on a radio channel, which is `Party`,
    /// `Company`, `Radio` with its number, or empty for none. The server decides whom that reaches.
    #[func]
    fn talk_over(&mut self, near: bool, channel: GString, number: i64) {
        let radio = match channel.to_string().as_str() {
            "Party" => Some(Channel::Party),
            "Company" => Some(Channel::Company),
            "Radio" => u16::try_from(number).ok().filter(|n| OPEN_CHANNELS.contains(n)).map(Channel::Radio),
            _ => None,
        };
        self.over = Over { near, radio };
    }

    /// Says what the microphone heard, on what `talk_over` chose. Call with everything it hears, `rate`
    /// frames a second, while the player wants to talk. Whether any of it was loud enough to send.
    #[func]
    fn talk(&mut self, sound: PackedVector2Array, rate: f64) -> bool {
        let Some(link) = &mut self.link else { return false };
        if !self.over.near && self.over.radio.is_none() {
            return false;
        }
        if self.microphone.as_ref().is_none_or(|(r, _)| *r != rate) {
            match Microphone::new(rate) {
                Ok(m) => self.microphone = Some((rate, m)),
                Err(e) => {
                    godot_error!("Game.talk: {e}");
                    return false;
                }
            }
        }
        let Some((_, microphone)) = &mut self.microphone else { return false };
        let sound: Vec<f32> = sound.as_slice().iter().map(|s| (s.x + s.y) / 2.0).collect();
        let spoken = microphone.push(&sound);
        spoken.iter().for_each(|s| link.say_aloud(s, self.over));
        if let Some(s) = &mut self.scribe {
            s.push(self.over, &sound, rate);
        }
        !spoken.is_empty()
    }

    /// Call when the player lets go of the talk key.
    #[func]
    fn stop_talking(&mut self) {
        if let Some((_, m)) = &mut self.microphone {
            m.stop();
        }
        if let Some(s) = &mut self.scribe {
            s.finish();
        }
    }

    /// Whether this copy of the game can write down what the player says: the model for it came along.
    #[func]
    fn can_write_speech() -> bool {
        tl_speech::FILES.iter().all(|f| speech_folder().join(f).exists())
    }

    /// Writes down what the player says from now on, on this computer, and sends the words to whoever
    /// hears them. It takes about 150 MB of memory while it is on.
    #[func]
    fn write_speech(&mut self, on: bool) {
        if on != self.scribe.is_some() {
            self.scribe = (on && Self::can_write_speech()).then(|| Scribe::start(&speech_folder()));
        }
    }

    /// Everyone who is heard talking now, near or by radio.
    #[func]
    fn talkers(&self) -> PackedInt64Array {
        self.voices.talking().map(|id| id.0 as i64).collect()
    }

    /// How somebody who talks reaches us: `Nearby`, `Party`, `Company`, or the number of a channel.
    /// Empty when they are not talking.
    #[func]
    fn heard_on(&self, id: i64) -> GString {
        let name = match self.voices.on(EntityId(id as u64)) {
            None => String::new(),
            Some(Channel::Radio(n)) => n.to_string(),
            Some(c) => format!("{c:?}"),
        };
        name.as_str().into()
    }

    /// The next `frames` of what this person says, at 48,000 a second. Silence in pauses.
    #[func]
    fn voice_of(&mut self, id: i64, frames: i64) -> PackedVector2Array {
        let mut out = vec![0.0; frames.clamp(0, 48_000) as usize];
        self.voices.play(EntityId(id as u64), &mut out);
        out.into_iter().map(|s| Vector2::new(s, s)).collect()
    }

    /// How loud a voice is from this many metres away, 0 to 1.
    #[func]
    fn voice_level(metres: f64) -> f32 {
        loudness(metres)
    }

    /// Lasts until one of you leaves.
    #[func]
    fn mute_person(&mut self, id: i64, muted: bool) {
        self.voices.mute(EntityId(id as u64), muted);
    }

    /// Plots a long burn to a place on the map, such as `oru`, `corrin` or the number of an outpost from
    /// `places`, and marks it until you land there, however near it is. Empty clears both. Answers like `request`.
    #[func]
    fn set_course(&mut self, place: GString) -> i64 {
        let place = place.to_string();
        let to = self.view.body_named(&place);
        if to.is_none() && !place.is_empty() {
            return -1;
        }
        self.homes.forget_course();
        self.chosen = to.map(nav::meant);
        self.link.as_mut().and_then(|l| l.request(Action::PlotBurn { to })).map_or(-1, i64::from)
    }

    /// Plots a crossing with the Wick drive, for a ship that carries one. Works like `set_course`, and
    /// takes the place of any burn, as a burn does of a crossing.
    #[func]
    fn set_crossing(&mut self, place: GString) -> i64 {
        let place = place.to_string();
        let to = self.view.body_named(&place);
        if to.is_none() && !place.is_empty() {
            return -1;
        }
        self.chosen = to.map(nav::meant);
        self.link.as_mut().and_then(|l| l.request(Action::PlotWick { to })).map_or(-1, i64::from)
    }

    /// Turns the damper of the ship you fly on or off. Answers like `request`.
    #[func]
    fn set_damper(&mut self, on: bool) -> i64 {
        self.link.as_mut().and_then(|l| l.request(Action::Damp { on })).map_or(-1, i64::from)
    }

    /// Marks a place as `set_course` does, without asking for a course. For when it is near, or you are not flying.
    #[func]
    fn head_for(&mut self, place: GString) -> bool {
        self.chosen = self.view.body_named(&place.to_string()).map(nav::meant);
        self.chosen.is_some()
    }

    /// Every town, outpost and station: `[{"body", "name", "at": the id on the map of its moon, or its own}]`.
    #[func]
    fn places(&self) -> Array<VarDictionary> {
        nav::places(&self.view).as_array().into_iter().flatten().map(to_dict).collect()
    }

    /// Minutes and fuel to each place on the map, for the ship you are flying or else the one you left, and the
    /// weather, the law and who is there. Plots every trip, so ask now and then, not every frame.
    #[func]
    fn trips(&self) -> VarDictionary {
        let tick = Tick((self.view.now() / TICK_DT) as u64);
        let parked = || self.mine.stands(&self.view).map(|(model, at)| trips_from(self.view.world(), model, at, tick));
        let mut trips = self.flying.as_ref().map(|p| p.trips(tick)).or_else(parked).unwrap_or_else(|| json!({}));
        map::fill(&self.view, &self.map_news, self.friends.there(&self.view), &mut trips);
        to_dict(&trips)
    }

    /// Marks for the party where the player is now. Answers like `request`.
    #[func]
    fn mark_here(&mut self, label: GString) -> i64 {
        let at = self.you.and_then(|y| self.view.pose(y)).and_then(|p| self.view.outside(p, 0));
        let Some(at) = at else { return -1 };
        let ask = SocialAsk::Mark(Some(Marked { at, label: label.to_string() }));
        self.link.as_mut().and_then(|l| l.request(Action::Social(ask))).map_or(-1, i64::from)
    }

    /// Any `PilotInput` fields. Fields left out keep their value.
    #[func]
    fn set_pilot(&mut self, input: VarDictionary) {
        match wire::merged(&self.pilot, from_dict(&input)) {
            Ok(p) => self.pilot = p,
            Err(e) => godot_error!("Game.set_pilot: {e}"),
        }
    }

    /// Any `DriveInput` fields, and `look`: where the driver looks from straight ahead, x to the left, y up.
    #[func]
    fn set_wheel(&mut self, input: VarDictionary) {
        if let Some(look) = input.get("look").and_then(|v| v.try_to::<Vector2>().ok()) {
            self.wheel_look = (look.x.into(), look.y.into());
        }
        let mut input = input.duplicate_shallow();
        input.remove("look");
        match wire::merged(&self.wheel, from_dict(&input)) {
            Ok(w) => self.wheel = w,
            Err(e) => godot_error!("Game.set_wheel: {e}"),
        }
    }

    /// How a rover is to be drawn: `wheels` pushed up, metres, `steer`, radians, `speed`, `lamps` and `charge`. Empty once gone.
    #[func]
    fn rover_look(&self, id: i64) -> VarDictionary {
        let near = Nearby { doors: &self.buildings.doors, ships: &self.ships, crates: &self.crates, rovers: &self.rovers, view: &self.view };
        let look = self.rovers.look(EntityId(id as u64), self.driving.as_ref(), &near, self.view.world(), self.view.newest());
        look.map_or_else(VarDictionary::new, |l| to_dict(&l))
    }

    /// Whether a rover lies on its side or roof.
    #[func]
    fn rover_over(&self, id: i64) -> bool {
        let near = Nearby { doors: &self.buildings.doors, ships: &self.ships, crates: &self.crates, rovers: &self.rovers, view: &self.view };
        self.rovers.is_over(EntityId(id as u64), &near, self.view.world(), self.view.newest())
    }

    /// Any `FootInput` fields. Fields left out keep their value.
    #[func]
    fn set_foot(&mut self, input: VarDictionary) {
        match wire::merged(&self.foot, from_dict(&input)) {
            Ok(f) => {
                self.jump_tapped |= f.jump;
                self.trigger_tapped |= f.trigger;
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

    /// Moves and animates `rig` as the person `id`. Its parent is moved too, so give it one of its own.
    #[func]
    fn follow_person(&mut self, id: i64, rig: Gd<PersonRig>) {
        self.people.add(EntityId(id as u64), &rig);
        self.place_followers();
    }

    /// How much of `way` a ball can go before a wall near the player stops it, 0 to 1. All global.
    #[func]
    fn clear_way(&self, from: Vector3, way: Vector3, radius: f32) -> f32 {
        let Some(w) = &self.walking else { return 1.0 };
        let zero = Pose { frame: w.state().frame, pos: DVec3::ZERO, rot: DQuat::IDENTITY };
        let Some((at, turn)) = self.view.draw_pose(zero) else { return 1.0 };
        let back = turn.inverse();
        let start = Pose { pos: back * (dvec(from) - at), ..zero };
        self.feel(start, back * dvec(way), radius.into()).map_or(1.0, |h| h.fraction as f32)
    }

    /// The same for the space round a ship, with nothing of that ship itself in the way. `start` is
    /// measured from its middle.
    #[func]
    fn clear_outside(&self, start: Vector3, way: Vector3, radius: f32, ship: i64) -> f32 {
        // `first_hit` only looks around its starting point, so a long way is felt in pieces.
        const PIECE: f64 = 3.0;
        let ship = EntityId(ship as u64);
        let Some(from) = self.view.pose(ship) else { return 1.0 };
        let zero = Pose { pos: DVec3::ZERO, rot: DQuat::IDENTITY, ..from };
        let Some((_, turn)) = self.view.draw_pose(zero) else { return 1.0 };
        let (way, first) = (turn.inverse() * dvec(way), from.pos + turn.inverse() * dvec(start));
        let near = Nearby { doors: &self.buildings.doors, ships: &self.ships, crates: &self.crates, rovers: &self.rovers, view: &self.view };
        let mut around = near.at(self.view.world(), Tick((self.view.now() / TICK_DT) as u64));
        around.ships.retain(|s| s.id != ship);
        let pieces = (way.length() / PIECE).ceil().max(1.0);
        let piece = way / pieces;
        for i in 0..pieces as u32 {
            let start = Pose { pos: first + piece * f64::from(i), rot: from.rot, ..zero };
            if let Some(h) = first_hit(&around, &start, piece, radius.into()) {
                return ((f64::from(i) + h.fraction) / pieces) as f32;
            }
        }
        1.0
    }

    /// The floor under a foot of the person `id`, for `PersonRig.set_ground_probe`.
    #[func]
    fn floor_under(&self, from: Vector3, way: Vector3, id: i64) -> VarDictionary {
        let mut out = VarDictionary::new();
        let Some(floor) = self.people.floor(EntityId(id as u64)) else { return out };
        let start = Pose { pos: floor.pos + dvec(from), ..floor };
        if let Some(h) = self.feel(start, dvec(way), 0.0) {
            out.set("position", vec(h.point - floor.pos));
            out.set("normal", vec(h.normal));
        }
        out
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

    /// The lights to follow to a pad or away from it, for `client/places/guide_lamps.gd`: the `body` they hang by, whether
    /// the ship is `leaving`, and where they are from its middle: `rows` left and right by turns, the pad's end first, and
    /// `edge` round the pad. Ask when `lamps` of `local_state` changes. Empty when that is 0.
    #[func]
    fn guide_lamps(&self) -> VarDictionary {
        let Some((body, leaving, l)) = self.nav.lights() else { return VarDictionary::new() };
        let put = |all: Vec<DVec3>| all.into_iter().map(|p| Vector3::new(p.x as f32, p.y as f32, p.z as f32)).collect::<PackedVector3Array>();
        let mut d = VarDictionary::new();
        d.set("body", i64::from(body));
        d.set("leaving", leaving);
        d.set("rows", &put(l.rows.into_iter().flatten().collect()));
        d.set("edge", &put(l.edge));
        d
    }

    /// Whether a frame is an outpost's: something that is built when it comes into view.
    #[func]
    fn is_outpost(&self, body: i64) -> bool {
        self.view.is_outpost(body)
    }

    /// The building of a station or outpost: its `file`, and the `marks` in it where its hangars stand.
    /// Both are empty for a body without one.
    #[func]
    fn port_of(&self, body: i64) -> VarDictionary {
        let at = u16::try_from(body).ok().map(FrameId::Body);
        let port = tl_sim::scene().iter().find(|b| Some(b.pose.frame) == at && b.bay.is_none());
        let marks = port.into_iter().flat_map(|p| &p.place.spawns).filter(|s| s.name.contains("_origin_"));
        let marks: Vec<Value> = marks.map(|s| json!({"name": s.name, "at": s.at.to_array(), "yaw": s.yaw})).collect();
        to_dict(&json!({"file": port.map_or("", |p| p.name), "marks": marks}))
    }

    /// Whether a body is a town or outpost on a moon, not one in open space.
    #[func]
    fn is_on_ground(&self, body: i64) -> bool {
        self.view.is_on_ground(body)
    }

    /// The door of a ship that is on a station's port, or "" if she is not docked.
    #[func]
    fn docked_door(&self, ship: i64) -> GString {
        let id = EntityId(ship as u64);
        let docked = self.ships.aboard(&self.view).into_iter().find(|s| s.id == id).and_then(|s| s.docked());
        docked.unwrap_or("").into()
    }

    /// How `id` turns and goes at the moment that is drawn: `rot`, and `vel` as in `state_changed`. Empty if it is gone.
    /// What `state_changed` tells is a tenth of a second ahead of the body on screen.
    #[func]
    fn motion_of(&self, id: i64) -> VarDictionary {
        let mut out = VarDictionary::new();
        let id = EntityId(id as u64);
        if let (Some(at), Some(v)) = (self.view.pose(id), self.view.motion(id)) {
            let three = |v: DVec3| varray![v.x, v.y, v.z];
            out.set("rot", &varray![at.rot.x, at.rot.y, at.rot.z, at.rot.w]);
            out.set("vel", &vdict! { "linear" => &three(v.linear), "angular" => &three(v.angular) });
        }
        out
    }

    /// Where `id` is drawn this frame.
    #[func]
    fn transform_of(&self, id: i64) -> Transform3D {
        self.view.drawn(EntityId(id as u64)).map_or(Transform3D::IDENTITY, transform)
    }

    /// Everyone and everything a story puts near the player. Ask now and then; `story_poses` says where
    /// each is drawn, in the same order, every frame. Those with a key in `keep` stay until left out of it.
    #[func]
    fn story_scene(&mut self, keep: PackedStringArray) -> VarArray {
        let keep: Vec<_> = keep.as_slice().iter().map(ToString::to_string).collect();
        let found = self.you.map(|me| self.tales.gather(&self.view, me, &keep)).unwrap_or_default();
        found.iter().map(|v| to_dict(v).to_variant()).collect()
    }

    #[func]
    fn story_poses(&mut self) -> Array<Transform3D> {
        self.tales.walk(&self.view, self.you);
        self.tales.poses(&self.view).into_iter().map(transform).collect()
    }

    /// For each of the last `story_scene`, in the same order: null, or for someone who walks about
    /// [their building, where in it, how they stand and face (a Basis), velocity, whether they stand where they belong].
    #[func]
    fn story_strolls(&self) -> VarArray {
        let v3 = |v: DVec3| Vector3::new(v.x as f32, v.y as f32, v.z as f32);
        let one = |s: Option<crate::tales::Stroll>| match s {
            Some((base, s, there)) => varray![transform(base), v3(s.at), transform((DVec3::ZERO, s.rot())).basis, v3(s.vel), there].to_variant(),
            None => Variant::nil(),
        };
        self.tales.strolls(&self.view).into_iter().map(one).collect()
    }

    /// The way on foot to a drawn point, through doors and up ramps: `distance` to walk, `trail` of spots on
    /// the floor, and, where it is not straight ahead, `position` of the next corner and `note` on what is there.
    /// Empty when no way is known, or none yet. Ask every frame, for one place.
    #[func]
    fn way_to(&mut self, drawn: Vector3) -> VarDictionary {
        let mut out = VarDictionary::new();
        let (frame, origin) = self.view.origin();
        let Some(me) = self.you.and_then(|y| self.view.pose(y)).and_then(|p| self.view.outside(p, 0)).and_then(|p| in_town(&self.view, p)) else { return out };
        let moved = |pos: DVec3, from: FrameId, to: FrameId| self.view.seen_from(Pose { frame: from, pos, rot: glam::DQuat::IDENTITY }, to).map(|p| p.pos);
        let Some(goal) = moved(origin + dvec(drawn), frame, me.frame) else { return out };
        let Some(leg) = self.way.next(&self.view, me, goal, &self.ships.aboard(&self.view)) else { return out };
        let drawn = |p: DVec3| moved(p, me.frame, frame).map(|p| vec(p - origin));
        out.set("distance", leg.far);
        out.set("note", leg.words());
        if let Some(next) = leg.next.and_then(drawn) {
            out.set("position", next);
        }
        let trail: PackedVector3Array = leg.trail.iter().filter_map(|p| drawn(*p)).collect();
        out.set("trail", &trail);
        out
    }

    /// Marks the way to whoever begins this story. Empty for none.
    #[func]
    fn seek_story(&mut self, id: GString) {
        self.tales.seek(&id.to_string());
        self.tales_shown = to_dict(&self.tales.shown());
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

    /// Metres from the floor of the base `id` down to the ground at `x`, `z` in its own axes.
    #[func]
    fn depth_under_base(&self, id: i64, x: f64, z: f64) -> f64 {
        let base = self.view.latest(EntityId(id as u64));
        base.and_then(|b| tl_sim::base::depth(self.view.world(), &b.pose, x, z)).unwrap_or(1.5)
    }

    /// Ship the player is inside, or -1.
    #[func]
    fn ship_of(&self, id: i64) -> i64 {
        match self.view.latest(EntityId(id as u64)).map(|s| s.pose.frame) {
            Some(FrameId::Interior(ship)) => ship.0 as i64,
            _ => -1,
        }
    }

    /// Things thrown and not yet gone off: `[{"id", "kind", "place": Vector3}]`.
    #[func]
    fn thrown(&self) -> VarArray {
        let part = self.clock.as_ref().map_or(1.0, |c| c.fraction());
        to_variant(&self.fight.thrown(&self.view, part)).to()
    }

    /// What there is to know about a gun in `data/gear`, or `{}`.
    #[func]
    fn gun(&self, id: GString, parts: PackedStringArray) -> VarDictionary {
        let parts: Vec<_> = parts.as_slice().iter().map(|p| p.to_string()).collect();
        self.fight.gun(&id.to_string(), &parts)
    }

    /// A drawn direction in the axes that `id` is measured in.
    #[func]
    fn way_from(&self, id: i64, way: Vector3) -> Vector3 {
        let frame = self.view.latest(EntityId(id as u64)).map(|s| s.pose.frame);
        let turn = frame.and_then(|frame| self.view.draw_pose(Pose { frame, pos: DVec3::ZERO, rot: DQuat::IDENTITY }));
        turn.map_or(way, |(_, t)| vec(t.inverse() * dvec(way)))
    }

    /// How far off the middle sights are right now that wander `sway` degrees: right and up, in degrees.
    #[func]
    fn sway(&self, sway: f64) -> Vector2 {
        let now = self.clock.as_ref().map_or(0.0, |c| (c.next().0 as f64 + c.fraction()) * TICK_DT);
        let (right, up) = tl_gear::hold::drift(sway, now);
        Vector2::new(right as f32, up as f32)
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
            "testing": self.is_testing(),
            "open_port": self.link.as_ref().and_then(|l| l.open_port()).unwrap_or(0),
            "context": if self.driving.is_some() { "drive" } else if seat.is_some() { "pilot" } else { "foot" },
            "id": me.id.0,
            "pose": wire::to_script(&me.pose),
            "vel": wire::to_script(&me.vel),
            "person": wire::to_script(&me.person),
            "time": self.view.now(),
            "tram_time": self.view.tram_time(),
            "clock": facts::clock(self.view.now()),
            "ping_ms": self.link.as_ref().map_or(0.0, |l| l.ping()) * 1000.0,
            "pilot": wire::to_script(&self.pilot),
            "own_ship": wire::to_script(&self.own_ship),
            "own_person": wire::to_script(&self.own_person),
            "combat": {},
        });
        v["rover"] = self.rovers.show(me.id, self.driving.as_ref(), &self.view).unwrap_or_else(|| json!({}));
        let inside = seat.and_then(|s| self.view.latest(s));
        if let Some(ship) = inside {
            v["ship_visible"] = wire::to_script(&ship.ship);
            v["ship"] = json!({ "speed": ship.vel.linear.length() });
            v["ship"]["height"] = json!(self.view.surroundings(ship.pose).and_then(|(_, h)| h));
        }
        if let Some(p) = &self.flying {
            let (ship, burn) = p.instruments(self.view.newest());
            let over_land = v["ship"]["height"].take();
            v["ship"] = ship;
            if p.spec().lift.as_ref().is_none_or(|l| l.reserve <= 0.0) {
                v["ship"]["reserve_kg"] = Value::Null; // None to run low on.
            }
            // Close to the ground, from its feet to whatever they would touch.
            let tick = Tick((self.view.now() / TICK_DT) as u64);
            v["ship"]["height"] = if over_land.is_null() { over_land } else { p.clearance(tick).map_or(over_land, Value::from) };
            v["burn"] = burn;
            // A burn that only goes round something is one half of the course that was asked for.
            let to = self.homes.moon().or(self.chosen).and_then(|b| self.view.world().body(b));
            if let Some(to) = to.filter(|_| v["burn"]["round"].is_string()) {
                v["burn"]["to"] = to.name.clone().into();
            }
            v["ship"]["parts"] = facts::parts(p.state(), p.spec());
            if let Some((speed, from)) = self.view.pose(p.ship()).and_then(|at| facts::wind(&self.view, at)) {
                v["ship"]["wind_speed"] = speed.into();
                v["ship"]["wind_from"] = from.into();
            }
            if let Some(c) = self.ships.model(p.ship()).and_then(tl_sim::cabin::cabin) {
                v["ship"]["cargo"] = facts::cargo(p.state(), p.spec(), self.crates.aboard(&self.view, p.ship()), c.crates.len());
            }
            if let Some(wick) = p.wick(self.view.newest()) {
                v["wick"] = wick;
            }
            if self.switched_on.iter().any(|p| p == "wick") {
                let model = self.ships.model(p.ship()).unwrap_or_default();
                self.damping.borrow_mut().show(&self.view, p.ship(), model, &mut v);
            }
            // A trip ends over a moon, but you are going to the town on it.
            if let Some(chosen) = self.chosen.and_then(|c| nav::place(&self.view, c)) {
                for how in ["burn", "wick"] {
                    if v[how]["to"].as_str().is_some_and(|to| nav::map_id(to) == chosen["at"]) {
                        v[how]["to"] = chosen["name"].clone();
                    }
                }
            }
        }
        // Aboard, whether in a seat or not.
        if let FrameId::Interior(ship) = me.pose.frame {
            if let Some(words) = self.view.pose(ship).and_then(|at| facts::standing(&self.view, at)) {
                v["ship"]["docked"] = words.into();
            }
        }
        self.nav.show(&self.view, seat.unwrap_or(me.id), seat.map(|s| self.ships.model(s).unwrap_or_default()), &mut v);
        if let Some(p) = self.flying.as_ref().filter(|_| v["landing"].get("state").is_none()) {
            v["landing"] = nav::open_ground(&self.view, p.state());
        }
        if let Some(at) = seat.or(Some(me.id)).and_then(|id| self.view.pose(id)).and_then(|p| self.view.outside(p, 0)) {
            self.homes.show(&self.view, at, &mut v);
        }
        self.combat.show(&self.view, me.id, &mut v);
        self.jobs.show(&mut v);
        self.show_marks(seat.unwrap_or(me.id), &mut v);
        self.damping.borrow().mark(&self.view, &mut v);
        let job = self.jobs.bound_for().and_then(|key| nav::port(&self.view, key));
        // A step at the other port comes first, wherever the job itself goes.
        let elsewhere = self.jobs.done_at().and_then(|key| nav::port(&self.view, key)).filter(|b| nav::is_abroad(&self.view, me.id, *b));
        if let Some(name) = elsewhere.and_then(|b| self.view.name(b)) {
            Jobs::first_fly_to(name, &mut v);
        }
        let job = elsewhere.or(job);
        nav::mark_the_way(&self.view, seat.unwrap_or(me.id), self.chosen, job, &mut v);
        v["destination"] = self.chosen.and_then(|b| nav::place(&self.view, b)).unwrap_or_else(|| json!({}));
        v["mine"] = self.mine.show(&self.view, me.id).unwrap_or_else(|| json!({}));
        // With its crates to load right here, where a job goes is where they go.
        let onward = || self.jobs.loading_for().and_then(|key| nav::port(&self.view, key)).filter(|_| job.is_some_and(|b| !nav::is_far(&self.view, me.id, b)));
        v["job_to"] = onward().or(job).and_then(|b| nav::place(&self.view, b)).unwrap_or_else(|| json!({}));
        v["job_far"] = job.is_some_and(|b| nav::is_far(&self.view, me.id, b)).into();
        self.friends.show(&self.view, me.id, &mut v);
        self.friends.show_foes(&self.view, me.id, &mut v);
        self.tales.show(&self.view, me.id, seat.is_some(), &mut v);
        let mut state = to_dict(&v);
        state.set("deals", &self.deals_shown);
        state.set("social", &self.friends_shown);
        state.set("story", &self.tales_shown);
        state.set("news", &self.events_shown);
        state
    }
}

impl Game {
    fn start_here(&mut self, folder: &Path, player_name: GString, solo: bool) {
        self.leave();
        self.solo = solo;
        let (program, data) = folders();
        self.join(Hosted::start(&program, &data, folder, &player_name.to_string(), HostedOptions { solo, test: false, open: !solo, seated: self.start_seated, at_home: self.start_at_home, previews: self.previews.clone() }));
    }

    fn join<L: Link + 'static>(&mut self, link: Result<L, String>) {
        match link {
            Ok(l) => self.link = Some(Box::new(l)),
            Err(why) => self.signals().disconnected().emit(why.as_str()),
        }
    }

    fn feel(&self, from: Pose, way: DVec3, radius: f64) -> Option<tl_foot::Hit> {
        let near = Nearby { doors: &self.buildings.doors, ships: &self.ships, crates: &self.crates, rovers: &self.rovers, view: &self.view };
        first_hit(&near.at(self.view.world(), Tick((self.view.now() / TICK_DT) as u64)), &from, way, radius)
    }

    fn close(&mut self, why: &str) {
        self.link = None;
        self.forget_world();
        self.signals().disconnected().emit(why);
    }

    fn forget_world(&mut self) {
        let ids = self.view.ids();
        self.view = View::default();
        self.voices.clear();
        self.jobs.clear();
        self.deals.clear();
        self.deals_shown = VarDictionary::new();
        self.friends = Friends::default();
        self.map_news.clear();
        self.friends_shown = VarDictionary::new();
        self.tales.forget();
        self.tales_shown = VarDictionary::new();
        self.events = Events::default();
        self.events_shown = VarDictionary::new();
        self.nav = Nav::default();
        self.homes = Homes::default();
        self.chosen = None;
        self.way = WayOnFoot::default();
        self.mine = Parked::default();
        self.combat = Combat::default();
        self.damping = Default::default();
        self.buildings = Buildings::default();
        self.crates = Crates::default();
        self.ships = Ships::default();
        self.you = None;
        self.own_ship = None;
        self.own_person = None;
        self.fight = Fight::default();
        self.flying = None;
        self.walking = None;
        self.driving = None;
        self.rovers = Rovers::default();
        self.clock = None;
        self.followers.clear();
        self.people.clear();
        for id in ids {
            self.signals().despawned().emit(id.0 as i64);
        }
    }

    fn on_message(&mut self, m: ToClient) {
        self.buildings.hear(&m, self.view.world());
        self.crates.hear(&m, |good| self.jobs.crate_edge(good));
        self.ships.hear(&m);
        self.rovers.hear(&m, &self.crates);
        for news in self.combat.hear(&m) {
            self.signals().combat().emit(&to_dict(&news));
        }
        match m {
            ToClient::Welcome { you, tick, previews } => {
                let outposts = previews.iter().any(|p| p == "outposts");
                if outposts != tl_world::outposts_open() {
                    tl_world::set_outposts(outposts);
                    self.view = View::default();
                    self.buildings = Buildings::default();
                }
                self.switched_on = previews;
                self.you = Some(you);
                self.view.heard(tick);
                self.signals().connected().emit(you.0 as i64);
            }
            ToClient::Spawn { id, item, kind, pose } => {
                let state = EntityState { id, pose, vel: Velocity::default(), ship: None, person: None };
                self.view.spawn(state, self.view.newest());
                self.tales.spawned(id, &kind);
                let mut info = json!({ "kind": wire::to_script(&kind) });
                if let FrameId::Body(b) = pose.frame {
                    info["body"] = b.into();
                }
                if let Some(item) = item {
                    info["item"] = item.0.to_string().into();
                }
                // Which of many alike hangars this is, the scenes tell by where it stands. A station covers
                // a hundred metres between two pictures, so everything has to be where it is now.
                if matches!(kind, tl_core::msg::EntityKind::Place { .. }) {
                    self.place_followers();
                }
                self.signals().spawned().emit(id.0 as i64, &to_dict(&info));
            }
            ToClient::Despawn { id } => {
                self.view.despawn(id);
                self.damping.get_mut().forget(id);
                self.tales.despawned(id);
                self.voices.forget(id);
                self.followers.remove(&id);
                self.people.remove(id);
                self.signals().despawned().emit(id.0 as i64);
            }
            ToClient::Reply { seq, result } => {
                if result.is_err() {
                    self.nav.refused(seq);
                    self.homes.refused(seq);
                }
                let refusal = result.err().map_or(String::new(), |r| format!("{r:?}"));
                self.signals().replied().emit(i64::from(seq), refusal.as_str());
            }
            ToClient::Event(GameEvent::Deal(news)) => {
                let now = self.deals.hear(&news);
                self.deals_shown = to_dict(self.deals.shown());
                if let Some(now) = now {
                    self.signals().event().emit(&to_dict(&now));
                }
            }
            ToClient::Event(GameEvent::Social(news)) => {
                self.friends.hear(&news);
                self.friends_shown = to_dict(&self.friends.shown());
                if let SocialNews::Asked { .. } | SocialNews::CompanyChanged | SocialNews::CrewSaid { .. } | SocialNews::FirmSaid { .. } | SocialNews::Called { .. } | SocialNews::Lesson(_) | SocialNews::Loan(_) | SocialNews::Wears { .. } | SocialNews::War(WarNews::Told { .. }) = news {
                    self.signals().event().emit(&to_dict(&wire::to_script(&news)));
                }
            }
            ToClient::Event(GameEvent::Story(news)) => {
                let now = self.tales.hear(&news);
                self.tales_shown = to_dict(&self.tales.shown());
                if let Some(now) = now {
                    self.signals().event().emit(&to_dict(&now));
                }
            }
            ToClient::Event(GameEvent::Local(news)) => {
                if let Some(now) = self.tales.hear_local(news) {
                    self.signals().event().emit(&to_dict(&now));
                }
            }
            ToClient::Event(GameEvent::Map(news)) => self.map_news = news,
            ToClient::Event(GameEvent::World(news)) => {
                let now = self.events.hear(news, self.view.now());
                self.events_shown = to_dict(&self.events.shown());
                if let Some(now) = now {
                    self.signals().event().emit(&to_dict(&now));
                }
            }
            ToClient::Event(e) => {
                self.jobs.hear(&e);
                self.nav.hear(&e);
                if let GameEvent::Make(news) = &e {
                    self.homes.hear(news);
                }
                self.damping.get_mut().hear(&e, self.view.now());
                self.mine.hear(&e);
                if let GameEvent::OwnShip { .. } = e {
                    return;
                }
                if let GameEvent::Tower { station, line: TowerLine::Landed } = e {
                    self.chosen = self.chosen.filter(|c| *c != station);
                }
                let speech = match &e {
                    GameEvent::Guide { line } => self.jobs.speech(line),
                    _ => None,
                };
                let mut told = speech.unwrap_or_else(|| wire::to_script(&e));
                wire::annotate(&e, &mut told);
                if let GameEvent::Fight(f) = &e {
                    let near = Nearby { doors: &self.buildings.doors, ships: &self.ships, crates: &self.crates, rovers: &self.rovers, view: &self.view };
                    let tick = Tick((self.view.now() / TICK_DT) as u64);
                    self.fight.hear(f, &near.at(self.view.world(), tick), &self.view, &mut told);
                }
                self.signals().event().emit(&to_dict(&told));
            }
            ToClient::Combat(_) => {}
        }
    }

    /// The next points of a job, nearest in turn: `marks` for drawing them, and a marker that leads
    /// to the first. The people of an investigation are always there, under markers with their names when
    /// it is time to name one.
    fn show_marks(&self, me: EntityId, into: &mut serde_json::Value) {
        into["marks"] = json!([]);
        let Some((eye, _)) = self.view.latest(me).and_then(|s| self.view.draw_pose(s.pose)) else { return };
        let mut shown = Vec::new();
        let mut markers = Vec::new();
        let marker = |name: String, at: DVec3| {
            // Far off, a point would be lost to rounding, so mark the way there instead.
            let to = at - eye;
            let mark = eye + to.normalize_or(DVec3::NEG_Z) * to.length().min(10_000.0);
            json!({ "name": name, "tone": "good", "goal": true, "distance": to.length(), "position": { "Vector3": [mark.x, mark.y, mark.z] } })
        };
        for (name, pose) in self.jobs.spots() {
            if let Some((at, _)) = self.view.draw_pose(*pose) {
                markers.push(marker(name.clone(), self.combat.live(&self.view, name, at).unwrap_or(at)));
            }
        }
        let suspects = self.jobs.suspects();
        for (i, (name, m)) in suspects.iter().flat_map(|s| &s.0).enumerate() {
            let naming = suspects.as_ref().is_some_and(|s| s.1);
            let Some((at, rot)) = self.view.draw_pose(m.aim()) else { return };
            if naming {
                markers.push(marker((*name).to_owned(), at));
            }
            if at.distance(eye) < MARKS_SEEN {
                shown.push(self.mark(me, m, i, rot * DVec3::Z, naming, true));
            }
        }
        if let Some((marks, done, of)) = self.jobs.marks() {
            for (i, m) in marks.iter().enumerate().take(3) {
                // A gate faces the way through it: on from the last one, or towards the next.
                let way = marks.get(i + 1).map(|n| n.pose().pos - m.pose().pos).or_else(|| Some(m.pose().pos - marks.get(i.checked_sub(1)?)?.pose().pos));
                let facing = Pose { rot: DQuat::from_rotation_arc(DVec3::Z, way.and_then(DVec3::try_normalize).unwrap_or(DVec3::Z)), ..m.pose() };
                let aboard = self.part_aboard(me, m);
                let (Some((_, rot)), Some((at, _))) = (self.view.draw_pose(aboard.unwrap_or(facing)), self.view.draw_pose(aboard.unwrap_or_else(|| m.aim()))) else { break };
                let unseen = m.hides.is_some_and(|near| at.distance(eye) > near);
                if i == 0 {
                    let n = done as usize;
                    let name = suspects.as_ref().filter(|_| m.look == Some(Look::Person)).and_then(|s| s.0.get(n)).map(|s| s.0);
                    let mut first = marker(name.map_or_else(|| format!("{} of {of}", done + 1), str::to_owned), at);
                    first["landed"] = (m.by == By::Landed).into();
                    if unseen && m.by != By::Ship {
                        // Only about where it is, always to the same side of it.
                        let off = DVec3::new(f64::from(done * 7 + 3).sin(), 0.0, f64::from(done * 5 + 1).cos()) * m.hides.unwrap_or(0.0) * 0.8;
                        let about = Pose { pos: m.pose().pos + m.pose().rot * off, ..m.pose() };
                        first = marker(format!("Look around here, {} of {of}", done + 1), self.view.draw_pose(about).map_or(at, |p| p.0));
                    }
                    if !(unseen && m.by == By::Ship) {
                        markers.insert(0, first);
                    }
                }
                // Nothing to see where only the landing counts.
                if at.distance(eye) > MARKS_SEEN || m.by == By::Landed || unseen {
                    break;
                }
                // Suspects are drawn above.
                let body = suspects.is_none() || m.look != Some(Look::Person);
                let mut it = self.mark(me, m, done as usize + i, rot * DVec3::Z, true, body);
                it["next"] = json!(i == 0);
                shown.push(it);
            }
        }
        for (i, (name, m)) in self.jobs.choices().iter().enumerate() {
            let pose = self.part_aboard(me, m).unwrap_or_else(|| m.aim());
            let Some((at, rot)) = self.view.draw_pose(pose) else { continue };
            markers.push(marker((*name).to_owned(), at));
            if at.distance(eye) < MARKS_SEEN {
                shown.push(self.mark(me, m, i, rot * DVec3::Z, true, true));
            }
        }
        into["eyes"] = self.eyes(eye);
        into["riders"] = self.riders(me);
        // On foot, client/boot/boot.gd puts these after its own.
        into["leads"] = markers.clone().into();
        // Asked for with `get_mut`, because an index would put a null where there is nothing.
        if let Some(all) = into.get_mut("markers").and_then(Value::as_array_mut) {
            all.splice(0..0, markers);
        }
        into["marks"] = shown.into();
    }

    /// Where a point aboard the ship that `me` is in, or flies, is. `None` for one anywhere else.
    fn part_aboard(&self, me: EntityId, m: &Mark) -> Option<Pose> {
        let spot = m.near.aboard()?;
        let ship = self.ship_around(me)?;
        let (words, seat) = spot.find();
        let pos = tl_sim::cabin::cabin(self.ships.model(ship)?)?.spot(words, seat) + DVec3::from(m.at);
        Some(Pose { frame: FrameId::Interior(ship), pos, rot: DQuat::IDENTITY })
    }

    fn ship_around(&self, me: EntityId) -> Option<EntityId> {
        if self.ships.model(me).is_some() {
            return Some(me);
        }
        if let FrameId::Interior(ship) = self.view.latest(me)?.pose.frame { Some(ship) } else { None }
    }

    /// Whoever the job in hand has to stay out of sight of, where they are now and how far they see.
    fn eyes(&self, from: DVec3) -> Value {
        let Some((watch, _)) = self.jobs.twist().and_then(|(t, stage)| Some((t.watch.as_ref()?, stage))).filter(|(w, stage)| w.on(*stage)) else { return json!([]) };
        let one = |e: &tl_jobs::twists::Eye| {
            let (pose, way) = e.at(self.view.now());
            let (at, rot) = self.view.draw_pose(pose)?;
            let (way, up) = (rot * way, rot * DVec3::Y);
            let people = e.sees == tl_jobs::twists::Sees::People;
            let near = at.distance(from) < if people { 400.0 } else { MARKS_SEEN * 2.0 };
            near.then(|| json!({ "name": e.name, "people": people, "moves": e.speed, "reach": e.reach, "quiet": e.quiet, "distance": at.distance(from), "position": { "Vector3": [at.x, at.y, at.z] }, "way": { "Vector3": [way.x, way.y, way.z] }, "up": { "Vector3": [up.x, up.y, up.z] } }))
        };
        watch.eyes.iter().filter_map(one).collect()
    }

    /// The people who travel aboard on the job in hand, by the seats they have.
    fn riders(&self, me: EntityId) -> Value {
        let Some((care, _)) = self.jobs.twist().and_then(|(t, stage)| Some((t.care.as_ref()?, stage))).filter(|(c, stage)| c.on(*stage)) else { return json!([]) };
        let Some((ship, cabin)) = self.ship_around(me).and_then(|s| Some((s, tl_sim::cabin::cabin(self.ships.model(s)?)?))) else { return json!([]) };
        let seats = cabin.passengers().take(care.riders.into());
        seats.enumerate().filter_map(|(i, s)| {
            let (at, rot) = self.view.draw_pose(Pose { frame: FrameId::Interior(ship), pos: s.pos, rot: DQuat::from_rotation_arc(DVec3::NEG_Z, s.faces.normalize_or(DVec3::NEG_Z)) })?;
            let (way, up) = (rot * DVec3::NEG_Z, rot * DVec3::Y);
            Some(json!({ "who": i, "seat": s.name, "position": { "Vector3": [at.x, at.y, at.z] }, "way": { "Vector3": [way.x, way.y, way.z] }, "up": { "Vector3": [up.x, up.y, up.z] } }))
        }).collect()
    }

    /// One point as `JobMarks` draws it. `who` tells people apart. Without `body` there is only the ring.
    fn mark(&self, me: EntityId, m: &Mark, who: usize, way: DVec3, ring: bool, body: bool) -> serde_json::Value {
        let aboard = self.part_aboard(me, m);
        let (at, rot) = self.view.draw_pose(aboard.unwrap_or_else(|| m.pose())).unwrap_or_default();
        let up = rot * DVec3::Y;
        let (aim, _) = self.view.draw_pose(aboard.unwrap_or_else(|| m.aim())).unwrap_or_default();
        let tool = if let By::Tool(t) = m.by { json!(t) } else { Value::Null };
        let look = m.look.filter(|_| body).map(|l| format!("{l:?}")).unwrap_or_default();
        json!({
            "position": { "Vector3": [at.x, at.y, at.z] }, "aim": { "Vector3": [aim.x, aim.y, aim.z] }, "way": { "Vector3": [way.x, way.y, way.z] }, "up": { "Vector3": [up.x, up.y, up.z] },
            "radius": m.tall.unwrap_or(m.radius), "ship": m.by == By::Ship && m.seconds == 0.0, "hold": m.by == By::Ship && m.seconds > 0.0, "tool": tool,
            "look": look, "over": if m.look == Some(Look::Person) { 2.1 } else { 0.0 }, "who": who, "ring": ring, "next": ring,
        })
    }

    fn on_snapshot(&mut self, s: Snapshot, own: Option<Vec<u8>>, margin: i32) {
        self.view.heard(s.tick);
        self.health.snapshots += 1;
        self.health.late += u32::from(margin < 0);
        if let Some(c) = &mut self.clock {
            c.feedback(s.tick, margin);
        }
        if s.own_ship.is_some() {
            self.own_ship = s.own_ship;
        }
        if s.own_person.is_some() {
            self.own_person = s.own_person;
        }
        for e in &s.entities {
            self.damping.get_mut().see(e);
            if self.view.update(e, s.tick) {
                let state = to_dict(&script_state(e, &self.view));
                self.signals().state_changed().emit(e.id.0 as i64, &state);
            }
        }
        let ship = self.seat();
        if ship.is_none() {
            self.own_ship = None;
        }
        if let Some(p) = &mut self.flying {
            let others = self.ships.others(p.ship(), &self.view);
            self.buildings.doors.2.clone_from(&others);
            p.sees(others);
        }
        if self.flying.as_ref().map(Pilot::ship) != ship {
            if let Some(old) = self.flying.take() {
                self.view.predict(old.ship(), None);
            }
        }
        match own.and_then(|b| Own::from_bytes(&b)) {
            Some(Own::Rover { id, state }) => {
                self.walking = None;
                let near = Nearby { doors: &self.buildings.doors, ships: &self.ships, crates: &self.crates, rovers: &self.rovers, view: &self.view };
                match &mut self.driving {
                    Some(d) if d.id == id => self.health.corrected(d.correct(s.tick, *state, &near)),
                    _ => {
                        let Some(spec) = self.rovers.spec(id) else { return };
                        self.wheel = DriveInput { lamps: state.lamps, ..Default::default() };
                        self.wheel_look = (0.0, 0.0);
                        self.driving = Some(Driver::new(id, spec, *state));
                        self.signals().took_wheel().emit(i64::from(state.lamps));
                    }
                }
            }
            Some(Own::Ship { id, state, wick }) => {
                self.let_go();
                if let (Some(_), Some(you)) = (self.walking.take(), self.you) {
                    self.view.predict_person(you, None);
                }
                if self.seat() != Some(id) {
                    return;
                }
                if self.is_testing() && self.flying.as_ref().is_some_and(|p| p.moved_away(&state, s.tick)) {
                    // Its levers are not where the player left them, either.
                    self.view.predict(id, None);
                    self.flying = None;
                }
                match &mut self.flying {
                    Some(p) => self.health.corrected(p.correct(s.tick, *state, wick.map(|w| *w), &self.buildings.doors)),
                    None => {
                        // Take the levers as they stand, or the ship would jump to where the last ones were.
                        let v = state.visible;
                        self.pilot = PilotInput {
                            throttle: v.throttle.into(),
                            mode: v.mode,
                            gear_down: v.gear > 0.5,
                            panels_open: v.panels > 0.5,
                            lift_engines: v.lift > 0.01,
                            ..Default::default()
                        };
                        let model = self.ships.model(id).unwrap_or_default();
                        self.flying = Some(Pilot::new(id, model, *state, wick.map(|w| *w)));
                        let levers = to_dict(&wire::to_script(&self.pilot));
                        self.signals().took_levers().emit(&levers);
                    }
                }
            }
            Some(Own::Person { state, .. }) => {
                self.let_go();
                if let Some(old) = self.flying.take() {
                    self.view.predict(old.ship(), None);
                }
                let near = Nearby { doors: &self.buildings.doors, ships: &self.ships, crates: &self.crates, rovers: &self.rovers, view: &self.view };
                match &mut self.walking {
                    Some(w) => self.health.corrected(w.correct(s.tick, *state, &near)),
                    None => {
                        // Only changes in the angles count, so go on from where they were.
                        let (yaw, pitch) = (state.last_input_yaw, state.last_input_pitch);
                        (self.foot.yaw, self.foot.pitch) = (yaw, pitch);
                        self.walking = Some(Walker::new(*state));
                        self.signals().look_from().emit(yaw, pitch);
                    }
                }
            }
            None => {}
        }
    }

    /// No longer at the wheel of a rover.
    fn let_go(&mut self) {
        if let (Some(old), Some(you)) = (self.driving.take(), self.you) {
            self.view.predict(old.id, None);
            self.view.predict_person(you, None);
        }
    }

    /// The ship this player flies. Its passengers have seats too, but the server treats them as on foot.
    fn seat(&self) -> Option<EntityId> {
        if self.walking.is_some() || self.driving.is_some() {
            return None;
        }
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
        let (part, next) = (clock.fraction(), clock.next());
        self.view.set_tram_time((next.0 as f64 - 1.0 + part) * TICK_DT);
        let seated = self.seat().is_some();
        let gunning = self.you.is_some_and(|y| self.combat.gunning(&self.view, y));
        let Some(link) = self.link.as_mut() else { return };
        let seen = Tick((self.view.now() / TICK_DT).max(0.0) as u64);
        for tick in ticks {
            let jump = self.foot.jump | std::mem::take(&mut self.jump_tapped);
            let trigger = self.foot.trigger | std::mem::take(&mut self.trigger_tapped);
            let foot = FootInput { jump, trigger, seen, ..self.foot };
            let control = match &self.flying {
                _ if self.driving.is_some() => Control::Drive(self.wheel),
                None if !gunning && seated => Control::None, // The levers are not known yet. The ship keeps them as they are.
                None if !gunning => Control::Foot(foot),
                _ => Control::Pilot(self.combat.aimed(&self.view, self.you, self.pilot, tick)),
            };
            link.send_input(InputFrame { tick, control });
            self.buildings.step();
            self.ships.step();
            if let Some(w) = &mut self.walking {
                w.predict(tick, foot, &Nearby { doors: &self.buildings.doors, ships: &self.ships, crates: &self.crates, rovers: &self.rovers, view: &self.view });
            }
            self.fight.step(&Nearby { doors: &self.buildings.doors, ships: &self.ships, crates: &self.crates, rovers: &self.rovers, view: &self.view }.at(self.view.world(), tick));
            if let Some(d) = &mut self.driving {
                d.predict(tick, self.wheel, &Nearby { doors: &self.buildings.doors, ships: &self.ships, crates: &self.crates, rovers: &self.rovers, view: &self.view });
            }
            if let Some(p) = &mut self.flying {
                p.predict(tick, self.pilot, &self.buildings.doors);
            }
        }
        if let Some(p) = &mut self.flying {
            let pose = p.drawn(part, dt, next, self.pilot, &self.buildings.doors);
            self.view.predict(p.ship(), Some(pose));
        }
        if let (Some(d), Some(you)) = (&mut self.driving, self.you) {
            let near = Nearby { doors: &self.buildings.doors, ships: &self.ships, crates: &self.crates, rovers: &self.rovers, view: &self.view };
            let pose = d.drawn(part, dt, next, self.wheel, &near);
            self.view.predict(d.id, Some(pose));
            self.view.predict_person(you, Some((pose, Driver::driver(self.wheel_look))));
        }
        if let (Some(w), Some(you)) = (&mut self.walking, self.you) {
            let near = Nearby { doors: &self.buildings.doors, ships: &self.ships, crates: &self.crates, rovers: &self.rovers, view: &self.view };
            let drawn = w.drawn(part, dt, next, FootInput { jump: self.foot.jump | self.jump_tapped, ..self.foot }, &near);
            self.view.predict_person(you, Some(drawn));
        }
        self.rovers.seat_all(&mut self.view);
    }

    fn place_followers(&mut self) {
        if self.you.is_some_and(|y| self.view.centre_on(y)) {
            self.signals().origin_moved().emit();
        }
        for (id, nodes) in &mut self.followers {
            let Some(at) = self.view.drawn(*id).map(transform) else { continue };
            nodes.retain(|n| put(*n, at));
        }
        self.people.place(&self.view);
        let view = &self.view;
        self.fixed.retain(|(body, n)| match view.draw_pose(View::body_origin(*body)) {
            Some(at) => put(*n, transform(at)),
            None => true,
        });
    }
}

fn dvec(v: Vector3) -> DVec3 {
    DVec3::new(v.x.into(), v.y.into(), v.z.into())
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

/// The model that writes speech down. See `tools/build/speech_model.py`.
fn speech_folder() -> PathBuf {
    let data = folders().1;
    if Os::singleton().has_feature("editor") { data.with_file_name("build").join("speech") } else { data.with_file_name("speech") }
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

pub fn transform((p, r): (DVec3, DQuat)) -> Transform3D {
    let q = Quaternion::new(r.x as f32, r.y as f32, r.z as f32, r.w as f32).normalized();
    Transform3D::new(Basis::from_quaternion(q), Vector3::new(p.x as f32, p.y as f32, p.z as f32))
}
