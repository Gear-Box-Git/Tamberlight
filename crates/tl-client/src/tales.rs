//! The stories in the interface's words: what to do next, who is where, and the journal.
//! The server decides everything; the words and places come from `data/stories`.

use crate::social::marker;
use crate::strolls::{Due, Shown, Strolls};
use crate::view::View;
use glam::{DQuat, DVec3};
use serde_json::{json, Value};
use std::{collections::HashMap, path::Path};
use tl_core::msg::EntityKind;
use tl_core::story::{Local, LocalNews, Said, StoryCard, StoryNews};
use tl_core::{EntityId, FrameId, Pose, Tick, TICK_DT};
use tl_residents::crowd::looks;
use tl_residents::stage::{Act, How, Spot, Stage, Stages};
use tl_residents::story::{Next, Verb, PLAYER};
use tl_residents::{Library, Story};

/// People and small things nearer than this are drawn, metres.
const PEOPLE_SEEN: f64 = 100.0;
/// No more of them than this, nearest first.
const MOST_PEOPLE: usize = 16;
/// The same for the many residents, who come after the named characters.
const LOCALS_SEEN: f64 = 45.0;
const MOST_LOCALS: usize = 12;
/// How scripts call a resident, before their number.
const RESIDENT: &str = "resident:";
/// Rings to fly through are drawn from this far, and those round things to do on foot from `NEAR`.
const FAR: f64 = 20_000.0;
const NEAR: f64 = 150.0;
/// A marker for something nearer than this only gets in the way, metres.
const HERE: f64 = 2.0;
/// Crates left inside a ship this near to where they go still need carrying out, metres.
const UNLOAD: f64 = 250.0;
/// Rings round something to do on foot, metres.
const TOUCH: f64 = 0.22;
const STAND: f64 = 0.8;
/// Offered this much nearer than the server asks for, so that it always agrees, metres.
const SURE: f64 = 0.15;

/// Someone who walks about: where their building is drawn, where they are in it, and whether they stand
/// where they belong.
pub type Stroll = ((DVec3, DQuat), Shown, bool);

#[derive(Default)]
pub struct Tales {
    words: Option<(Library, Stages)>,
    open: bool,
    following: Option<String>,
    cards: Vec<StoryCard>,
    clock: Option<Tick>,
    /// A story whose first person the player looks for.
    seeking: Option<String>,
    crates: HashMap<EntityId, String>,
    /// Those of them that are the player's own.
    yours: Vec<EntityId>,
    /// The residents who are about near the player.
    locals: Vec<Local>,
    /// The player has only just come among them, so they are where they are.
    fresh: bool,
    strolls: Strolls,
    /// What scripts were told of each of those who walk about.
    faces: HashMap<String, Value>,
    /// Of the towns' clock.
    hour: u32,
    /// Each thing of the last `gather`: its key, where it is, and what scripts were told.
    scene: Vec<(String, Pose, Value)>,
}

impl Tales {
    pub fn load(data: &Path) -> Result<Self, String> {
        let library = Library::load(data).map_err(|e| e.to_string())?;
        let stages = Stages::load(data, &library).map_err(|e| e.to_string())?;
        let strolls = Strolls::start(&library.setting.stands, &stages);
        Ok(Self { words: Some((library, stages)), strolls, hour: 12, ..Self::default() })
    }

    /// Everything the last server said.
    pub fn forget(&mut self) {
        self.strolls.forget();
        *self = Self { words: self.words.take(), strolls: std::mem::take(&mut self.strolls), hour: 12, ..Self::default() };
    }

    pub fn spawned(&mut self, id: EntityId, kind: &EntityKind) {
        if let EntityKind::Crate { good } = kind {
            if good.starts_with(tl_residents::STORY_GOOD) {
                self.crates.insert(id, good.clone());
            }
        }
    }

    pub fn despawned(&mut self, id: EntityId) {
        self.crates.remove(&id);
    }

    pub fn seek(&mut self, story: &str) {
        self.seeking = Some(story.to_string()).filter(|s| !s.is_empty());
    }

    /// What scripts hear of it. A change of the journal is in `shown` instead.
    pub fn hear(&mut self, news: &StoryNews) -> Option<Value> {
        match news {
            StoryNews::Journal { following, stories, clock } => {
                self.open = true;
                self.following.clone_from(following);
                self.cards.clone_from(stories);
                self.clock = *clock;
                if self.seeking.as_ref().is_some_and(|s| self.card(s).is_some()) {
                    self.seeking = None;
                }
                None
            }
            StoryNews::Crates { yours } => {
                self.yours.clone_from(yours);
                None
            }
            StoryNews::Talk { who, lines, offer } => {
                let story = offer.as_ref().and_then(|o| self.words.as_ref()?.0.stories.get(o));
                let offer = story.map(|s| json!({ "id": s.id, "title": s.title, "summary": s.summary, "begun": self.card(&s.id).is_some() }));
                Some(json!({ "type": "StoryTalk", "who": self.name(who), "lines": self.lines(lines), "offer": offer }))
            }
            StoryNews::Heard { lines } => Some(json!({ "type": "StoryHeard", "lines": self.lines(lines) })),
            StoryNews::Found { text } => Some(json!({ "type": "StoryFound", "text": text })),
            StoryNews::Again { text } => Some(json!({ "type": "StoryAgain", "text": text })),
            StoryNews::Ended { story, ending } => {
                let s = self.words.as_ref()?.0.stories.get(story)?;
                let e = s.endings.iter().find(|e| e.id == *ending)?;
                Some(json!({ "type": "StoryEnded", "title": s.title, "ending": e.title, "text": e.text }))
            }
        }
    }

    /// The same for the residents.
    pub fn hear_local(&mut self, news: LocalNews) -> Option<Value> {
        match news {
            LocalNews::Here { people } => {
                self.fresh |= !people.iter().any(|p| self.locals.iter().any(|l| l.id == p.id));
                self.locals = people;
                None
            }
            LocalNews::Says { name, line } => {
                let lines = [json!({ "who": name, "text": line.text, "line": line.id })];
                Some(json!({ "type": "StoryTalk", "who": name, "lines": lines, "offer": null }))
            }
        }
    }

    /// Where each of the residents about here should be, and what scripts need to know of them.
    fn residents(&self, at: impl Fn(&Spot) -> Option<Pose>) -> Vec<(Due, Value)> {
        let Some((library, _)) = &self.words else { return Vec::new() };
        let setting = &library.setting;
        let all = self.locals.iter().filter_map(|l| {
            let key = format!("{RESIDENT}{}", l.id);
            let stand = setting.stands.get(usize::from(l.spot))?;
            let (body, wear, dye) = looks(setting, l.id, &l.name);
            let v = json!({ "kind": "person", "key": key, "resident": l.id, "spot": l.spot, "name": l.name, "body": body, "wear": wear, "dye": dye, "how": "Stand", "busy": format!("{:?}", stand.busy), "place": place(&stand.spot) });
            Some((Due { key, spot: stand.spot.clone(), at: at(&stand.spot)?, passing: true }, v))
        });
        all.collect()
    }

    fn lines(&self, lines: &[Said]) -> Vec<Value> {
        lines.iter().map(|l| json!({ "who": self.name(&l.who), "text": l.text, "line": l.id })).collect()
    }

    fn name(&self, who: &str) -> String {
        let known = self.words.as_ref().and_then(|(l, _)| l.characters.get(who));
        known.map_or_else(|| if who == PLAYER { "You".into() } else { who.to_string() }, |c| c.name.clone())
    }

    fn card(&self, story: &str) -> Option<&StoryCard> {
        self.cards.iter().find(|c| c.story == story)
    }

    /// The story being followed, how far it is, and the stage of its beat.
    fn now(&self) -> Option<(&Story, &StoryCard, &Stage)> {
        let (library, stages) = self.words.as_ref()?;
        let card = self.card(self.following.as_ref()?)?;
        Some((library.stories.get(&card.story)?, card, stages.of(&card.story, &card.beat)?))
    }

    fn cast(&self) -> Vec<(&str, &Spot, How)> {
        let Some((library, stages)) = self.words.as_ref().filter(|_| self.open) else { return Vec::new() };
        let mut cast = stages.cast(self.now().map(|(_, card, stage)| (stage, card.step)));
        for (who, spot, _) in &mut cast {
            if !self.has_part(who) && self.is_usual(who, spot) {
                *spot = stages.usual(library, who, self.hour).unwrap_or(spot);
            }
        }
        cast
    }

    /// Whoever has one in this chapter stays for it, even where they work and past the end of the shift.
    fn has_part(&self, who: &str) -> bool {
        self.now().is_some_and(|(_, _, stage)| stage.people.iter().any(|p| p.who == who))
    }

    /// Whether that is where they are when no story needs them.
    fn is_usual(&self, who: &str, spot: &Spot) -> bool {
        let looks = self.words.as_ref().and_then(|(_, stages)| stages.looks.get(who));
        looks.is_some_and(|l| l.home.as_ref() == Some(spot) || l.evening.as_ref() == Some(spot))
    }

    /// Who the story waits for a word with, now that everything else in the chapter is done.
    fn awaited(&self) -> Option<String> {
        let (story, card, stage) = self.now()?;
        let goal = &story.beat(&card.beat)?.goal;
        (goal.0 == Verb::Talk && card.step as usize >= stage.tasks.len()).then(|| goal.1.clone())
    }

    fn standing(&self, whom: &str) -> Option<&Spot> {
        self.cast().into_iter().find(|(who, ..)| *who == whom).map(|(_, spot, _)| spot)
    }

    /// `UiState.story`: every story that can be played, those begun first. Empty while the server has
    /// them switched off.
    pub fn shown(&self) -> Value {
        let Some((library, stages)) = self.words.as_ref().filter(|_| self.open) else { return json!({}) };
        let playable = library.stories.values().filter(|s| stages.beats.contains_key(&s.id));
        let all: Vec<_> = playable.map(|s| self.entry(s, stages)).collect();
        json!({ "open": true, "following": self.following, "seeking": self.seeking, "stories": all })
    }

    fn entry(&self, s: &Story, stages: &Stages) -> Value {
        let card = self.card(&s.id);
        let beat = s.beat(card.map_or(&s.start, |c| &c.beat));
        let stage = beat.and_then(|b| stages.of(&s.id, &b.id));
        let ending = card.and_then(|c| c.ended.as_ref()).and_then(|e| s.endings.iter().find(|x| x.id == *e));
        let mut v = json!({
            "id": s.id, "title": s.title, "summary": s.summary,
            "state": if ending.is_some() { "ended" } else if card.is_some() { "on" } else { "new" },
            "starts_with": s.beat(&s.start).map(|b| self.name(&b.goal.1)),
            "chapter": beat.map(|b| &b.title), "objective": beat.map(|b| &b.objective), "way": stage.map(|s| &s.way),
            "notes": card.map(|c| &c.notes),
            "ending": ending.map(|e| json!({ "title": e.title, "text": e.text })),
            "ask": null,
        });
        if let Some(Next::Choice(question, options)) = beat.filter(|_| card.is_some_and(|c| c.asking)).map(|b| &b.next) {
            let options = options.iter().map(|o| json!({ "id": o.id, "text": o.text, "cost": o.money.as_ref().filter(|m| m.from == PLAYER).map(|m| m.credits) }));
            v["ask"] = json!({ "question": question, "options": options.collect::<Vec<_>>() });
        }
        v
    }

    /// Adds to `objective`, `markers` and `marks`. A job in hand stays on the list below the story.
    pub fn show(&self, view: &View, me: EntityId, flying: bool, into: &mut Value) {
        let Some(from) = view.pose(me).and_then(|p| view.outside(p, 0)) else { return };
        let tick = Tick((view.now() / TICK_DT) as u64);
        let place = |s: &Spot| s.pose(view.world(), &from, tick);
        // Above someone's head.
        let over = |s: &Spot| place(s).map(|p| Pose { pos: p.pos + p.up() * 1.9, ..p });
        let mut lead: Option<(Pose, String)> = None;
        if let Some((story, card, stage)) = self.now() {
            let beat = story.beat(&card.beat);
            let mut steps: Vec<_> = stage.tasks.iter().take(card.step as usize).map(|t| json!({ "text": t.text, "done": true })).collect();
            let task = stage.tasks.get(card.step as usize).filter(|_| !card.asking);
            let mut now = match (task, beat.map(|b| &b.next)) {
                (Some(t), _) => t.text.clone(),
                (None, Some(Next::Choice(question, _))) if card.asking => question.clone(),
                _ => beat.map(|b| b.objective.clone()).unwrap_or_default(),
            };
            if let Some(t) = task {
                let mut at = place(&t.spot);
                if let Act::Bring { good, crates, from: store } = &t.act {
                    now = format!("{now}, {} of {crates}", card.brought);
                    if !self.loaded(view, me, good, at) {
                        at = self.loose(view, me, good).or_else(|| place(store));
                    }
                }
                let marks = self.marks(view, me, stage, card.step, at, flying);
                push(into, "marks", marks);
                lead = at.filter(|_| t.act != Act::Aboard).map(|p| (p, story.title.clone()));
            } else if let Some(who) = beat.filter(|b| !card.asking && b.goal.0 == Verb::Talk).map(|b| b.goal.1.as_str()) {
                lead = self.standing(who).and_then(over).map(|p| (p, self.name(who)));
            }
            let left = self.clock.map(|end| (end.0 as f64 * TICK_DT - view.now()).max(0.0).ceil() as u64);
            let time = left.map(|s| format!("{}:{:02} left", s / 60, s % 60)).or_else(|| {
                let job = into["objective"]["time"].as_str().filter(|t| !t.is_empty())?;
                Some(format!("Job: {job}"))
            });
            steps.push(json!({ "text": now, "done": false }));
            // A job in hand stays in sight below.
            if let Some(job) = into["objective"]["steps"][0]["text"].as_str() {
                steps.push(json!({ "text": format!("Job: {job}"), "done": false }));
            }
            let hint = if card.asking { "" } else { stage.way.as_str() };
            into["errand"] = json!({ "aboard": task.is_some_and(|t| t.act == Act::Aboard) });
            into["objective"] = json!({ "title": story.title, "steps": steps, "hint": hint, "time": time });
        }
        let sought = self.seeking.as_ref().and_then(|s| self.words.as_ref()?.0.stories.get(s));
        if let Some(who) = sought.and_then(|s| s.beat(&s.start)).map(|b| b.goal.1.as_str()) {
            lead = self.standing(who).and_then(over).map(|p| (p, self.name(who))).or(lead);
        }
        if let Some(mut m) = lead.and_then(|(p, name)| marker(view, me, p, &name, "best", HERE)) {
            m["goal"] = true.into();
            match into.get_mut("markers").and_then(Value::as_array_mut) {
                Some(all) => all.insert(0, m),
                None => into["markers"] = json!([m]),
            }
        }
    }

    fn story_crates<'a>(&'a self, good: &'a str) -> impl Iterator<Item = EntityId> + 'a {
        self.crates.iter().filter(move |(id, g)| *g == good && self.yours.contains(id)).map(|(id, _)| *id)
    }

    /// Everything to bring is with the player, so the next place is where it goes.
    fn loaded(&self, view: &View, me: EntityId, good: &str, to: Option<Pose>) -> bool {
        let Some(mine) = view.pose(me) else { return false };
        let held = view.latest(me).and_then(|s| s.person).and_then(|p| p.carrying);
        if held.is_some_and(|h| self.crates.get(&h).is_some_and(|g| g == good)) {
            return true;
        }
        let near = to.and_then(|t| Some(view.seen_from(mine, t.frame)?.pos.distance(t.pos) < UNLOAD)).unwrap_or(false);
        let aboard = matches!(mine.frame, FrameId::Interior(_));
        let mut all = self.story_crates(good).filter_map(|id| view.pose(id)).peekable();
        aboard && !near && all.peek().is_some() && all.all(|p| p.frame == mine.frame)
    }

    /// The nearest crate that nobody holds.
    fn loose(&self, view: &View, me: EntityId, good: &str) -> Option<Pose> {
        let mine = view.pose(me)?;
        let free = self.story_crates(good).filter(|id| view.carrier(*id).is_none());
        let all = free.filter_map(|id| {
            let p = view.pose(id)?;
            Some((view.seen_from(mine, p.frame)?.pos.distance(p.pos), p))
        });
        all.min_by(|a, b| a.0.total_cmp(&b.0)).map(|(_, p)| p)
    }

    /// Rings for the task in hand at `at`, and for the next gate of a race.
    fn marks(&self, view: &View, me: EntityId, stage: &Stage, step: u32, at: Option<Pose>, flying: bool) -> Vec<Value> {
        let (Some(at), Some((eye, _))) = (at, view.pose(me).and_then(|p| view.draw_pose(p))) else { return Vec::new() };
        let tick = Tick((view.now() / TICK_DT) as u64);
        let drawn = |i: usize| {
            let t = stage.tasks.get(i).filter(|t| t.act == Act::Fly)?;
            Some((t, view.draw_pose(t.spot.pose(view.world(), &at, tick)?)?.0))
        };
        let mut out = Vec::new();
        let i = step as usize;
        let task = &stage.tasks[i];
        if task.act == Act::Fly {
            for n in [i, i + 1] {
                let Some((t, here)) = drawn(n).filter(|(_, p)| flying && p.distance(eye) < FAR) else { break };
                // A gate faces the way through it: towards the next, or on from the last.
                let next = drawn(n + 1).map(|(_, p)| p - here).or_else(|| Some(here - drawn(n.checked_sub(1)?)?.1));
                let way = next.filter(|_| t.seconds == 0.0).unwrap_or(here - eye).normalize_or(DVec3::Z);
                out.push(json!({ "position": { "Vector3": here.to_array() }, "aim": { "Vector3": here.to_array() }, "way": { "Vector3": way.to_array() }, "up": { "Vector3": way.to_array() }, "over": 0.0, "radius": t.radius, "ship": true, "hold": false, "tool": null, "look": "", "who": 0, "ring": true, "next": n == i, "act": "Fly" }));
            }
            return out;
        }
        let Some((here, rot)) = view.draw_pose(at) else { return out };
        let up = rot * DVec3::Y;
        let (act, tool, size) = match &task.act {
            Act::Tool(head) => ("Tool", json!(head), TOUCH),
            Act::Look => ("Look", Value::Null, TOUCH),
            Act::Bring { .. } => ("Bring", Value::Null, STAND),
            Act::Go => ("Go", Value::Null, task.radius.min(STAND * 2.0)),
            Act::Fly | Act::Aboard => return out,
        };
        if here.distance(eye) < NEAR {
            out.push(json!({ "position": { "Vector3": here.to_array() }, "aim": { "Vector3": here.to_array() }, "way": { "Vector3": up.to_array() }, "up": { "Vector3": up.to_array() }, "over": 0.0, "radius": task.radius - SURE, "size": size, "ship": false, "hold": false, "tool": tool, "look": "", "who": 0, "ring": true, "next": true, "act": act, "text": task.text }));
        }
        out
    }

    /// What a story puts near the player now. `poses` gives where each is. Those in `keep` are in the
    /// player's sight, so they stay a while when the story has no more use for them there.
    pub fn gather(&mut self, view: &View, me: EntityId, keep: &[String]) -> Vec<Value> {
        let before = std::mem::take(&mut self.scene);
        let Some(from) = view.pose(me).and_then(|p| view.outside(p, 0)) else { return Vec::new() };
        let tick = Tick((view.now() / TICK_DT) as u64);
        let near = |spot: &Spot, seen: f64| {
            let p = spot.pose(view.world(), &from, tick)?;
            let away = view.seen_from(from, p.frame)?.pos.distance(p.pos);
            (away < seen).then_some((away, p))
        };
        let (mut people, mut walkers, mut placed) = (Vec::new(), Vec::new(), Vec::new());
        let awaited = self.awaited();
        for (who, spot, how) in self.cast() {
            let looks = &self.words.as_ref().expect("has a cast").1.looks;
            let (Some((away, p)), Some(look)) = (near(spot, PEOPLE_SEEN), looks.get(who)) else { continue };
            let v = json!({ "kind": "person", "key": who, "name": self.name(who), "body": look.body, "wear": look.wear, "dye": look.dye, "how": format!("{how:?}"), "busy": format!("{:?}", look.busy), "awaited": awaited.as_deref() == Some(who), "place": place(spot) });
            if how == How::Stand && !self.has_part(who) && self.is_usual(who, spot) {
                walkers.push((Due { key: who.into(), spot: spot.clone(), at: p, passing: false }, v));
            } else {
                placed.push(who.to_string());
                people.push((away, p, v));
            }
        }
        walkers.extend(self.residents(|s| s.pose(view.world(), &from, tick)));
        placed.iter().for_each(|who| self.strolls.leave_be(who));
        let (due, faces): (Vec<_>, Vec<_>) = walkers.into_iter().unzip();
        self.faces.extend(due.iter().map(|d| d.key.clone()).zip(faces));
        let fresh = std::mem::take(&mut self.fresh);
        let about = self.strolls.sync(view, &from, &due, keep, fresh);
        let mut many = Vec::new();
        for key in &about {
            let (Some(s), Some(mut v)) = (self.strolls.shown(key), self.faces.get(key).cloned()) else { continue };
            let p = s.pose();
            let Some(away) = view.seen_from(from, p.frame).map(|f| f.pos.distance(p.pos)) else { continue };
            if due.iter().all(|d| d.key != *key) {
                v["gone"] = true.into();
            }
            if !key.starts_with(RESIDENT) { people.push((away, p, v)) } else if away < LOCALS_SEEN { many.push((away, p, v)) }
        }
        self.faces.retain(|k, _| about.contains(k) || due.iter().any(|d| d.key == *k));
        people.sort_by(|a, b| a.0.total_cmp(&b.0));
        people.truncate(MOST_PEOPLE);
        many.sort_by(|a, b| a.0.total_cmp(&b.0));
        many.truncate(MOST_LOCALS);
        people.extend(many);
        let on = self.now();
        let props = on.iter().flat_map(|(_, card, stage)| stage.props.iter().filter(|p| (p.from..=p.until).contains(&card.step)));
        for prop in props {
            let seen = match prop.model.as_str() {
                m if m.starts_with("ship:") => 12_000.0,
                "buoy" => 6_000.0,
                "door" | "smoke" => 300.0,
                _ => PEOPLE_SEEN,
            };
            let Some((away, mut p)) = near(&prop.spot, seen) else { continue };
            p.rot *= DQuat::from_rotation_x(prop.tilt.0.to_radians()) * DQuat::from_rotation_z(prop.tilt.1.to_radians());
            let key = format!("{} {:?} {}", prop.model, prop.spot.at, prop.spot.yaw);
            people.push((away, p, json!({ "kind": "prop", "key": key, "model": prop.model, "size": prop.size, "place": place(&prop.spot) })));
        }
        self.scene = people.into_iter().map(|(_, p, v)| (v["key"].as_str().unwrap_or_default().to_string(), p, v)).collect();
        for (key, p, mut v) in before {
            if keep.contains(&key) && !about.contains(&key) && self.scene.iter().all(|(k, ..)| *k != key) {
                v["gone"] = true.into();
                self.scene.push((key, p, v));
            }
        }
        self.scene.iter().map(|s| s.2.clone()).collect()
    }

    /// Everyone walks on to where they are due. Call it every frame.
    pub fn walk(&mut self, view: &View, me: Option<EntityId>) {
        self.hour = tl_residents::clock::hour(Tick((view.now() / TICK_DT) as u64));
        let me = me.and_then(|me| view.outside(view.pose(me)?, 0));
        self.strolls.step(view, me.as_ref(), view.now());
        for (key, p, _) in &mut self.scene {
            if let Some(s) = self.strolls.shown(key) {
                *p = s.pose();
            }
        }
    }

    pub fn poses(&self, view: &View) -> Vec<(DVec3, DQuat)> {
        self.scene.iter().map(|(_, p, _)| view.draw_pose(*p).unwrap_or((DVec3::ZERO, DQuat::IDENTITY))).collect()
    }

    /// For each of the last `gather` who walks about: where their building is drawn, where in it they are, and
    /// whether they stand where they can be talked to.
    pub fn strolls(&self, view: &View) -> Vec<Option<Stroll>> {
        let one = |key: &String| {
            let s = self.strolls.shown(key)?;
            Some((view.draw_pose(s.base)?, s, self.strolls.is_there(key)))
        };
        self.scene.iter().map(|(key, ..)| one(key)).collect()
    }
}

/// The file of the place a spot is in, or empty.
fn place(spot: &Spot) -> &str {
    match &spot.near {
        tl_residents::stage::Near::Place(name) => name,
        tl_residents::stage::Near::Body(_) => "",
    }
}

fn push(into: &mut Value, key: &str, more: Vec<Value>) {
    match into[key].as_array_mut() {
        Some(all) => all.extend(more),
        None => into[key] = more.into(),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tl_core::msg::EntityState;
    use tl_core::Velocity;

    const ME: EntityId = EntityId(1);

    fn tales() -> Tales {
        let _held = crate::nav::tests::outposts(true);
        Tales::load(&Path::new(env!("CARGO_MANIFEST_DIR")).join("../../data")).unwrap()
    }
    fn journal(beat: &str, step: u32, asking: bool) -> StoryNews {
        let card = StoryCard { story: "slow_lorry".into(), beat: beat.into(), step, brought: 2, asking, ended: None, notes: vec!["A note.".into()] };
        StoryNews::Journal { following: Some("slow_lorry".into()), stories: vec![card], clock: None }
    }
    fn put(v: &mut View, id: u64, pose: Pose) {
        v.spawn(EntityState { id: EntityId(id), pose, vel: Velocity::default(), ship: None, person: None }, Tick(0));
        v.heard(Tick(0));
        v.centre_on(ME);
    }
    fn spot(t: &Tales, beat: &str, task: usize) -> Spot {
        t.words.as_ref().unwrap().1.of("slow_lorry", beat).unwrap().tasks[task].spot.clone()
    }
    fn at(v: &View, s: &Spot) -> Pose {
        s.pose(v.world(), &Pose { frame: FrameId::System, pos: DVec3::ZERO, rot: DQuat::IDENTITY }, Tick(0)).unwrap()
    }

    #[test]
    fn nothing_shows_until_the_server_speaks_of_stories() {
        let mut t = tales();
        assert_eq!(t.shown(), json!({}));
        t.hear(&StoryNews::Journal { following: None, stories: vec![], clock: None });
        assert_eq!(t.shown()["stories"].as_array().unwrap().len(), 6);
        t.forget();
        assert_eq!(t.shown(), json!({}));
    }

    #[test]
    fn a_question_is_shown_with_its_answers_and_their_price() {
        let mut t = tales();
        let (library, _) = t.words.as_ref().unwrap();
        let (story, beat) = library.stories.values().find_map(|s| {
            let costs = |b: &&tl_residents::story::Beat| matches!(&b.next, Next::Choice(_, o) if o.iter().any(|o| o.money.as_ref().is_some_and(|m| m.from == PLAYER)));
            Some((s.id.clone(), s.beats.iter().find(costs)?.id.clone()))
        }).expect("a choice that costs");
        let card = StoryCard { story: story.clone(), beat, step: 0, brought: 0, asking: true, ended: None, notes: vec![] };
        t.hear(&StoryNews::Journal { following: Some(story.clone()), stories: vec![card], clock: None });
        let shown = t.shown();
        let mine = shown["stories"].as_array().unwrap().iter().find(|s| s["id"] == json!(story)).unwrap();
        assert!(mine["ask"]["options"].as_array().unwrap().iter().any(|o| o["cost"].as_i64().unwrap_or(0) > 0), "{mine}");
    }

    #[test]
    fn a_scene_at_somebodys_desk_keeps_them_there_in_the_evening() {
        let mut t = tales();
        let (library, stages) = t.words.as_ref().unwrap();
        let mut scenes = Vec::new();
        for (story, beats) in &stages.beats {
            for (beat, stage) in beats {
                let parts = stage.present(0).filter(|p| stages.looks.get(&p.who).is_some_and(|l| l.evening.is_some() && l.home.as_ref() == Some(&p.spot)));
                scenes.extend(parts.map(|p| (story.clone(), beat.clone(), p.who.clone(), p.spot.clone())));
            }
        }
        let late: Vec<_> = scenes.iter().map(|(.., who, spot)| (0..24).find(|h| stages.usual(library, who, *h) != Some(spot)).expect("an evening")).collect();
        assert!(!scenes.is_empty());
        for ((story, beat, who, spot), hour) in scenes.into_iter().zip(late) {
            t.hour = hour;
            t.hear(&journal(&beat, 0, false));
            t.cards[0].story = story.clone();
            t.following = Some(story.clone());
            assert_eq!(t.cast().into_iter().find(|(w, ..)| *w == who).map(|(_, s, _)| s), Some(&spot), "{who} left {story}/{beat}");
        }
    }

    #[test]
    fn a_marker_is_added_where_the_state_has_none_or_null() {
        let mut t = tales();
        t.hear(&journal("refinery", 1, false));
        let mut v = View::default();
        let here = at(&v, &spot(&t, "refinery", 1));
        put(&mut v, 1, Pose { pos: here.pos + here.rot * DVec3::X * 90.0, ..here });
        for mut state in [json!({}), json!({ "markers": null, "marks": null })] {
            t.show(&v, ME, false, &mut state);
            assert_eq!(state["markers"].as_array().map(Vec::len), Some(1), "{state}");
            assert!(state["objective"]["steps"].to_string().contains("2 of 6"), "{state}");
        }
    }

    #[test]
    fn only_your_own_crates_lead_the_way() {
        let mut t = tales();
        t.hear(&journal("refinery", 1, false));
        let mut v = View::default();
        let here = at(&v, &spot(&t, "refinery", 1));
        put(&mut v, 1, here);
        for (id, x) in [(2, 3.0), (3, 9.0)] {
            put(&mut v, id, Pose { pos: here.pos + here.rot * DVec3::X * x, ..here });
            t.spawned(EntityId(id), &EntityKind::Crate { good: "story_hull_plate".into() });
        }
        assert_eq!(t.loose(&v, ME, "story_hull_plate"), None);
        t.hear(&StoryNews::Crates { yours: vec![EntityId(3)] });
        assert_eq!(t.loose(&v, ME, "story_hull_plate"), v.pose(EntityId(3)));
        t.despawned(EntityId(3));
        assert_eq!(t.loose(&v, ME, "story_hull_plate"), None);
    }

    #[test]
    fn someone_in_sight_stays_until_you_look_away() {
        let mut t = tales();
        t.hear(&StoryNews::Journal { following: None, stories: vec![], clock: None });
        let mut v = View::default();
        let home = t.standing("vex").unwrap().clone();
        let here = at(&v, &home);
        put(&mut v, 1, here);
        let keys = |all: Vec<Value>| all.iter().map(|i| i["key"].as_str().unwrap().to_string()).collect::<Vec<_>>();
        assert!(keys(t.gather(&v, ME, &[])).contains(&"vex".to_string()));
        t.open = false;
        let kept = t.gather(&v, ME, &["vex".into()]);
        assert_eq!((kept.len(), &kept[0]["gone"]), (1, &json!(true)));
        assert_eq!(t.poses(&v).len(), 1);
        assert!(t.gather(&v, ME, &[]).is_empty());
    }

    /// What the game does between two pictures, for so many seconds. Nobody may jump.
    fn live(t: &mut Tales, v: &mut View, seconds: f64, keep: &[&str]) -> Vec<Value> {
        let keep: Vec<String> = keep.iter().map(ToString::to_string).collect();
        let mut all = t.gather(v, ME, &keep);
        for i in 0..(seconds * 30.0) as u64 {
            let was: HashMap<String, DVec3> = t.scene.iter().map(|(k, p, _)| (k.clone(), p.pos)).collect();
            v.advance(1.0 / 30.0);
            t.walk(v, Some(ME));
            for (k, p, _) in &t.scene {
                assert!(was.get(k).is_none_or(|w| w.distance(p.pos) < 0.06), "{k} jumped");
            }
            if i % 12 == 0 {
                all = t.gather(v, ME, &keep);
                // The ways are worked out beside the game.
                std::thread::sleep(std::time::Duration::from_millis(5));
            }
        }
        all
    }

    #[test]
    fn residents_walk_to_where_they_are_due_and_out_while_watched() {
        let mut t = tales();
        let stands = t.words.as_ref().unwrap().0.setting.stands.clone();
        let bar: Vec<u16> = (0u16..).zip(&stands).filter(|(_, s)| s.address == "vantry/ice_bar").map(|(i, _)| i).collect();
        let tea = (0u16..).zip(&stands).find(|(_, s)| s.address == "vantry/tea_house").unwrap().0;
        let local = |id: u32, spot: u16| Local { id, name: format!("Ida {id}"), spot };
        let mut v = View::default();
        let there = at(&v, &stands[usize::from(bar[0])].spot);
        put(&mut v, ME.0, there);
        t.hear_local(LocalNews::Here { people: vec![local(7, bar[0]), local(8, bar[1])] });
        let gone = |all: &[Value]| all.iter().filter(|x| x["resident"].is_u64()).map(|x| (x["resident"].as_u64().unwrap(), x["gone"] == json!(true))).collect::<std::collections::BTreeMap<_, _>>();
        let both = ["resident:7", "resident:8"];
        assert_eq!(gone(&live(&mut t, &mut v, 1.0, &both)), [(7, false), (8, false)].into());
        // 8 is due at the tea house, and 7 nowhere.
        t.hear_local(LocalNews::Here { people: vec![local(8, tea)] });
        // The first way in a building takes its time.
        for _ in 0..200 {
            live(&mut t, &mut v, 0.1, &both);
            if t.strolls.shown("resident:8").unwrap().vel.length() > 0.1 {
                break;
            }
            std::thread::sleep(std::time::Duration::from_millis(50));
        }
        assert!(!t.strolls.is_there("resident:8"), "nobody can be talked to on their way");
        let all = live(&mut t, &mut v, 60.0, &both);
        assert!(t.strolls.is_there("resident:8"), "{:?}", t.strolls.shown("resident:8"));
        assert_eq!(t.strolls.shown("resident:8").unwrap().at, DVec3::from(stands[usize::from(tea)].spot.at));
        assert_eq!(gone(&all).get(&7), Some(&true), "still watched");
        assert!(t.strolls.shown("resident:7").unwrap().at.distance(stands[usize::from(bar[0])].spot.at.into()) > 3.0, "walked out");
        live(&mut t, &mut v, 0.1, &[]);
        assert!(t.strolls.shown("resident:7").is_none(), "gone once nobody looks");
        // Going to another building, everyone is just there.
        t.hear_local(LocalNews::Here { people: vec![local(9, bar[0]), local(10, bar[1])] });
        assert!(t.gather(&v, ME, &["resident:8".into()]).iter().any(|x| x["resident"] == 9));
        assert!(t.strolls.is_there("resident:9") && t.strolls.is_there("resident:10"));
        let says = t.hear_local(LocalNews::Says { name: "Ida 9".into(), line: Said { id: "res_any_01".into(), who: "resident".into(), text: "Morning.".into() } }).unwrap();
        assert_eq!((&says["type"], &says["lines"][0]["who"]), (&json!("StoryTalk"), &json!("Ida 9")));
    }
}
