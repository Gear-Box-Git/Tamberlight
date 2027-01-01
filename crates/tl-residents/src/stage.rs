//! Where a story happens in the built world, from `data/stories/stage`: who stands where, and what
//! there is to do at each beat. `data/stories/README.md` explains how to write one.
//!
//! The server and the client both read these files. The server decides when something is done.

use crate::{read_file, story::Verb, DataErrors, Library};
use glam::{DQuat, DVec3};
use serde::Deserialize;
use std::{collections::BTreeMap, path::Path};
use tl_core::{person::ToolHead, FrameId, Pose, Tick, Velocity};
use tl_world::World;

/// Near enough to talk, metres. The client offers it a little nearer.
pub const TALK: f64 = 4.0;
/// Near enough to hear a beat's opening lines, unless the stage says otherwise.
const EARSHOT: f64 = 25.0;

#[derive(Clone, Debug, PartialEq, Deserialize)]
pub enum Near {
    /// A file in `client/assets/places`. Where there are several, such as Corrin's hangars, it is the
    /// one nearest to the player.
    Place(String),
    /// A moon, station or site by its name in `data/world`.
    Body(String),
}

#[derive(Clone, Debug, PartialEq, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Spot {
    pub near: Near,
    /// Metres, in that place's own axes.
    pub at: (f64, f64, f64),
    /// Degrees, anticlockwise from above. 0 faces the place's -Z.
    #[serde(default)]
    pub yaw: f64,
}

impl Spot {
    /// Where it is for someone at `from`. `None` if the place is not in this world.
    pub fn pose(&self, world: &World, from: &Pose, tick: Tick) -> Option<Pose> {
        let at = DVec3::from(self.at);
        let turn = DQuat::from_rotation_y(self.yaw.to_radians());
        match &self.near {
            Near::Body(name) => {
                let body = world.bodies().iter().find(|b| b.name == *name)?;
                Some(Pose { frame: FrameId::Body(body.id), pos: at, rot: turn })
            }
            Near::Place(name) => {
                let here = |p: &Pose| world.change_frame(from, &Velocity::default(), p.frame, tick).map_or(f64::INFINITY, |(f, _)| f.pos.distance(p.pos));
                let all = tl_sim::scene().iter().filter(|b| b.name == name).map(|b| (b, b.out(at, b.place.tilt(at) * turn)));
                all.min_by(|a, b| here(&a.1).total_cmp(&here(&b.1))).map(|(_, p)| p)
            }
        }
    }
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Deserialize)]
pub enum How {
    #[default]
    Stand,
    /// On something about 45 cm high.
    Sit,
    /// On their back, head towards -Z. For someone hurt.
    Lie,
}

/// What somebody who stands is busy with. Two who face each other talk instead. For show only:
/// `client/places/manners.gd` draws it.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, Deserialize)]
pub enum Busy {
    /// Arms folded, a hand on a hip, a look round.
    #[default]
    Wait,
    /// At the slate on their arm.
    Read,
    /// A mug in hand.
    Drink,
    /// Both hands at something about 1 m high, 0.4 m in front of them.
    Work,
    /// Against a wall 0.36 m behind them.
    Lean,
}

fn whole() -> f64 {
    1.0
}

fn last() -> u32 {
    u32::MAX
}

/// Someone who is there for this beat.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Stand {
    pub who: String,
    pub spot: Spot,
    #[serde(default)]
    pub how: How,
    /// Only while the player is on these tasks, both included, counting from 0. The talk at the end
    /// counts as one more.
    #[serde(default)]
    pub from: u32,
    #[serde(default = "last")]
    pub until: u32,
}

/// Something to look at. Not solid, so put it where nobody walks.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Prop {
    /// `ship:<model>`, from `client/assets/ships`, or one of the small things in
    /// `client/story/props.gd`.
    pub model: String,
    pub spot: Spot,
    /// Degrees about X and Z, after the spot's yaw. For wrecks.
    #[serde(default)]
    pub tilt: (f64, f64),
    /// How large, beside its usual size.
    #[serde(default = "whole")]
    pub size: f64,
    #[serde(default)]
    pub from: u32,
    #[serde(default = "last")]
    pub until: u32,
}

#[derive(Clone, Debug, PartialEq, Deserialize)]
pub enum Act {
    /// The ship the player flies passes within the radius, or stays inside it for `seconds`.
    Fly,
    /// The player gets there, on foot or in a ship.
    Go,
    /// Hold this head of the hand tool on it for `seconds`, from within the radius.
    Tool(ToolHead),
    /// Walk up and press the button.
    Look,
    /// Be inside any ship, wherever the spot is.
    Aboard,
    /// Bring this many crates of a story good from one spot and set them down at the other. The crates
    /// wait at `from`.
    Bring { good: String, crates: u32, from: Spot },
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Task {
    /// What to do, on the HUD: `Seal the first joint`.
    pub text: String,
    pub act: Act,
    pub spot: Spot,
    /// How near counts, metres.
    pub radius: f64,
    #[serde(default)]
    pub seconds: f64,
    /// What the player finds, written in their journal and shown when it is done.
    #[serde(default)]
    pub found: Option<String>,
}

/// One beat in the world. All its tasks are done in order, then the talk if its goal is one.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Stage {
    /// Which way to go, for the journal: `The race office is by pad 1 at Vantry.`
    pub way: String,
    /// Somewhere to stand at the start of it, on a floor with room round it. The opening lines are heard
    /// from here.
    pub spot: Spot,
    /// How far off they are heard, metres.
    #[serde(default)]
    pub heard: Option<f64>,
    /// They come over the radio at once, wherever the player is.
    #[serde(default)]
    pub radio: bool,
    #[serde(default)]
    pub people: Vec<Stand>,
    #[serde(default)]
    pub props: Vec<Prop>,
    #[serde(default)]
    pub tasks: Vec<Task>,
    /// Seconds from the end of the first task to the end of the last. Too slow, and it starts again.
    #[serde(default)]
    pub clock: Option<u32>,
}

impl Stage {
    pub fn earshot(&self) -> f64 {
        self.heard.unwrap_or(EARSHOT)
    }
    /// Those present while `step` tasks are done.
    pub fn present(&self, step: u32) -> impl Iterator<Item = &Stand> {
        self.people.iter().filter(move |s| (s.from..=s.until).contains(&step))
    }
}

/// What a named character looks like until each has a body of their own, and where they usually are.
#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Looks {
    /// `m`, `f`, `m2` or `f2`: `client/assets/character/body_<body>.glb`.
    pub body: String,
    /// `work` or `dray`.
    pub wear: String,
    pub dye: String,
    #[serde(default)]
    pub home: Option<Spot>,
    /// What they do there.
    #[serde(default)]
    pub busy: Busy,
    /// Where to find them when their shift is over, in the same building. At home if there is none.
    #[serde(default)]
    pub evening: Option<Spot>,
}

#[derive(Clone, Debug)]
pub struct Stages {
    /// By story, then beat.
    pub beats: BTreeMap<String, BTreeMap<String, Stage>>,
    pub looks: BTreeMap<String, Looks>,
}

impl Stages {
    pub fn load(data: &Path, library: &Library) -> Result<Self, DataErrors> {
        let mut errors = Vec::new();
        let folder = data.join("stories/stage");
        let looks = read_file(&folder.join("people.ron"), &mut errors).unwrap_or_default();
        let mut beats = BTreeMap::new();
        for id in library.stories.keys() {
            let path = folder.join(format!("{id}.ron"));
            // A story without a stage cannot be played yet.
            if path.exists() {
                beats.extend(read_file(&path, &mut errors).map(|b| (id.clone(), b)));
            }
        }
        let stages = Self { beats, looks };
        stages.check(library, &mut errors);
        if errors.is_empty() { Ok(stages) } else { Err(DataErrors(errors)) }
    }

    /// Where everyone is for a player who is on `step` of a beat, if on any: those the beat needs where it
    /// needs them, and the rest at home.
    pub fn cast<'a>(&'a self, on: Option<(&'a Stage, u32)>) -> Vec<(&'a str, &'a Spot, How)> {
        let mut all: Vec<_> = on.into_iter().flat_map(|(stage, step)| stage.present(step)).map(|s| (s.who.as_str(), &s.spot, s.how)).collect();
        let busy: Vec<&str> = on.into_iter().flat_map(|(stage, _)| &stage.people).map(|s| s.who.as_str()).collect();
        let homes = self.looks.iter().filter(|(who, _)| !busy.contains(&who.as_str()));
        all.extend(homes.filter_map(|(who, l)| Some((who.as_str(), l.home.as_ref()?, How::Stand))));
        all
    }

    /// Where somebody whom no beat needs just now is at this hour of the towns' clock.
    pub fn usual(&self, library: &Library, who: &str, hour: u32) -> Option<&Spot> {
        let looks = self.looks.get(who)?;
        let works = library.characters.get(who).is_none_or(|c| c.shift.covers(hour));
        looks.evening.as_ref().filter(|_| !works).or(looks.home.as_ref())
    }

    pub fn of(&self, story: &str, beat: &str) -> Option<&Stage> {
        self.beats.get(story)?.get(beat)
    }

    /// Every spot that has to be somewhere, and what it is for.
    pub fn spots(&self) -> impl Iterator<Item = (String, &Spot)> {
        let homes = self.looks.iter().filter_map(|(who, l)| Some((format!("home of {who}"), l.home.as_ref()?)));
        let homes = homes.chain(self.looks.iter().filter_map(|(who, l)| Some((format!("evening of {who}"), l.evening.as_ref()?))));
        let stages = self.beats.iter().flat_map(|(s, all)| all.iter().map(move |(b, stage)| (format!("{s}/{b}"), stage)));
        homes.chain(stages.flat_map(|(name, stage)| {
            let people = stage.people.iter().map(|s| (&s.who, &s.spot));
            let props = stage.props.iter().map(|p| (&p.model, &p.spot));
            let from = stage.tasks.iter().filter_map(|t| if let Act::Bring { from, .. } = &t.act { Some((&t.text, from)) } else { None });
            let tasks = stage.tasks.iter().map(|t| (&t.text, &t.spot)).chain(from);
            let named: Vec<_> = people.chain(props).chain(tasks).map(|(what, spot)| (format!("{name}: {what}"), spot)).collect();
            named.into_iter().chain([(name, &stage.spot)])
        }))
    }

    /// Every spot whose place is not in `world`.
    pub fn missing(&self, world: &World) -> Vec<String> {
        let from = Pose { frame: FrameId::System, pos: DVec3::ZERO, rot: DQuat::IDENTITY };
        self.spots().filter(|(_, s)| s.pose(world, &from, Tick(0)).is_none()).map(|(what, s)| format!("{what}: {:?} is not in the world", s.near)).collect()
    }

    fn check(&self, library: &Library, errors: &mut Vec<String>) {
        let mut bad = |what: String| errors.push(format!("stage {what}"));
        for (who, look) in &self.looks {
            let known = ["m", "f", "m2", "f2"].contains(&look.body.as_str()) && ["work", "dray"].contains(&look.wear.as_str());
            if !library.characters.contains_key(who) || !known {
                bad(format!("people.ron: {who} is unknown or has an unknown look"));
            }
        }
        for who in library.characters.keys().filter(|c| !self.looks.contains_key(*c)) {
            bad(format!("people.ron: {who} is missing"));
        }
        for (id, beats) in &self.beats {
            let story = &library.stories[id];
            for beat in story.beats.iter().filter(|b| !beats.contains_key(&b.id)) {
                bad(format!("{id}: beat {} is missing", beat.id));
            }
            for (name, stage) in beats {
                let Some(beat) = story.beat(name) else {
                    bad(format!("{id}: there is no beat {name}"));
                    continue;
                };
                let mut bad = |what: String| bad(format!("{id}/{name}: {what}"));
                let steps = stage.tasks.len() as u32;
                let goal = &beat.goal;
                if goal.0 == Verb::Talk {
                    if !stage.present(steps).any(|s| s.who == goal.1) {
                        bad(format!("{} is not there to talk to", goal.1));
                    }
                } else if stage.tasks.is_empty() {
                    bad("has nothing to do".into());
                }
                for s in &stage.people {
                    if !library.characters.contains_key(&s.who) {
                        bad(format!("unknown {}", s.who));
                    }
                }
                if stage.way.is_empty() || stage.way.len() > 160 {
                    bad("`way` must be 1 to 160 characters".into());
                }
                if stage.clock.is_some() && (beat.retry.is_none() || steps < 2 || goal.0 == Verb::Talk) {
                    bad("a clock needs two tasks, a `retry` in the story and a goal other than `Talk`".into());
                }
                for t in &stage.tasks {
                    let held = matches!(t.act, Act::Tool(_));
                    let texts = !t.text.is_empty() && t.text.len() <= 80 && t.found.as_ref().is_none_or(|f| (1..=240).contains(&f.len()));
                    if !texts || t.radius <= 0.0 || (held && t.seconds <= 0.0) || t.radius > 6.0 && matches!(t.act, Act::Look | Act::Tool(_)) {
                        bad(format!("task `{}` has impossible words or numbers", t.text));
                    }
                    if t.act == Act::Tool(ToolHead::Beam) {
                        bad(format!("task `{}`: the light does no work", t.text));
                    }
                    if let Act::Bring { good, crates, .. } = &t.act {
                        if !good.starts_with(crate::STORY_GOOD) || !(1..=16).contains(crates) {
                            bad(format!("task `{}` brings the wrong thing", t.text));
                        }
                    }
                }
            }
        }
    }
}
