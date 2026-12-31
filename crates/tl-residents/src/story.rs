//! Stories as written in `data/stories`, and one player's way through one of them.
//!
//! A run belongs to one player. The server reports what happened, the run answers with
//! [`Notice`]s, and the server carries them out. Nothing here can take property away: failing
//! a beat only means trying it again.

use crate::{Character, Deed, Line, Setting};
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};

/// Two hours, give or take a quarter of an hour, whichever way the player goes. These are the
/// writer's estimates until somebody plays them with a clock.
pub const MINUTES: std::ops::RangeInclusive<u32> = 105..=135;
/// In [`Money`], stands for whoever is playing.
pub const PLAYER: &str = "player";

/// The seventeen jobs.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Serialize, Deserialize)]
pub enum JobKind {
    Racing,
    Hauling,
    Courier,
    Trading,
    Surveying,
    FuelSkimming,
    Smuggling,
    Mining,
    Salvage,
    Repair,
    BountyHunting,
    Escort,
    Piracy,
    Soldier,
    Passengers,
    MedicalRescue,
    Investigation,
}

/// What the player has to do. Each is something the server can check for itself.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Verb {
    Talk,
    Reach,
    Deliver,
    Find,
    Scan,
    Fix,
    Cut,
    Treat,
    Rescue,
    Protect,
    Disable,
    Arrest,
    Race,
}

/// Verb, target, how many.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct Goal(pub Verb, pub String, pub u32);

/// Lines spoken in order. With `only_if`, just for players whose story holds that fact.
#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Speech {
    #[serde(default)]
    pub only_if: Option<String>,
    pub lines: Vec<Line>,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub enum Target {
    Beat(String),
    End(String),
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Money {
    /// `player` or a character id. A character pays from their own ledger account.
    pub from: String,
    pub to: String,
    pub credits: i64,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Choice {
    pub id: String,
    pub text: String,
    pub to: Target,
    pub facts: Vec<String>,
    pub regard: Vec<(String, i32)>,
    #[serde(default)]
    pub money: Option<Money>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
pub enum Next {
    To(String),
    Choice(String, Vec<Choice>),
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Beat {
    pub id: String,
    pub title: String,
    pub place: String,
    pub minutes: u32,
    pub goal: Goal,
    pub objective: String,
    pub say: Vec<Speech>,
    pub done: Vec<Speech>,
    /// Shown when an attempt fails. Every beat that can go wrong has one.
    #[serde(default)]
    pub retry: Option<String>,
    pub next: Next,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Ending {
    pub id: String,
    pub title: String,
    pub text: String,
    /// For the player's own News app.
    pub news: String,
    pub regard: Vec<(String, i32)>,
    pub remember: Vec<(String, Deed)>,
}

#[derive(Clone, Debug, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Story {
    pub id: String,
    pub title: String,
    /// The one person this story is about.
    pub person: String,
    pub job: JobKind,
    /// Ledger account that pays at the end.
    pub paid_by: String,
    pub pay: i64,
    /// Facts that lose the player the pay.
    pub no_pay_if: Vec<String>,
    pub summary: String,
    /// For writers. Never send this to a client.
    pub truth: String,
    pub start: String,
    pub beats: Vec<Beat>,
    pub endings: Vec<Ending>,
}

/// What the server should now do.
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum Notice {
    Say(Line),
    Objective { beat: String, place: String, text: String, done: u32, of: u32 },
    Ask { prompt: String, options: Vec<(String, String)> },
    Regard { who: String, by: i32 },
    Remember { who: String, deed: Deed },
    /// Ask the ledger to move money. `key` is the same every time for the same player's same
    /// moment in the story, so build the `TxId` from it and the account.
    Pay { key: String, money: Money },
    Retry(String),
    Ended { ending: String, title: String, text: String, news: String },
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ChoiceError {
    NothingAsked,
    NoSuchOption,
    CannotAfford,
    /// The save names a beat this version of the story no longer has.
    OutOfDate,
}

/// One player's progress. Save this.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct StoryRun {
    pub story: String,
    pub beat: String,
    pub progress: u32,
    /// Tasks of the beat's stage already done, and crates brought for the one in hand. See
    /// [`crate::stage`].
    #[serde(default)]
    pub step: u32,
    #[serde(default)]
    pub brought: u32,
    /// The beat's opening lines have been spoken.
    #[serde(default)]
    pub heard: bool,
    pub asking: bool,
    pub facts: BTreeSet<String>,
    pub ended: Option<String>,
}

impl StoryRun {
    pub fn start(story: &Story) -> (Self, Vec<Notice>) {
        let mut run = StoryRun {
            story: story.id.clone(),
            beat: String::new(),
            progress: 0,
            step: 0,
            brought: 0,
            heard: false,
            asking: false,
            facts: BTreeSet::new(),
            ended: None,
        };
        let mut out = Vec::new();
        run.enter(story, &story.start, &mut out);
        (run, out)
    }

    /// Where the player is, unless the story is over.
    pub fn beat<'a>(&self, story: &'a Story) -> Option<&'a Beat> {
        if self.ended.is_some() || self.story != story.id { None } else { story.beat(&self.beat) }
    }

    fn enter(&mut self, story: &Story, id: &str, out: &mut Vec<Notice>) {
        self.beat = id.to_owned();
        self.progress = 0;
        self.step = 0;
        self.brought = 0;
        self.heard = false;
        self.asking = false;
        if let Some(beat) = story.beat(id) {
            out.push(self.objective(beat));
        }
    }

    /// The beat's opening lines, once. Call it when the player gets there. `did` says them itself if
    /// nobody has.
    pub fn arrive(&mut self, story: &Story) -> Vec<Notice> {
        let mut out = Vec::new();
        if let Some(beat) = self.beat(story).filter(|_| !self.heard) {
            self.heard = true;
            self.speak(&beat.say, &mut out);
        }
        out
    }

    fn speak(&self, speeches: &[Speech], out: &mut Vec<Notice>) {
        for speech in speeches {
            if speech.only_if.as_ref().is_none_or(|fact| self.facts.contains(fact)) {
                out.extend(speech.lines.iter().cloned().map(Notice::Say));
            }
        }
    }

    fn objective(&self, beat: &Beat) -> Notice {
        Notice::Objective {
            beat: beat.id.clone(),
            place: beat.place.clone(),
            text: beat.objective.clone(),
            done: self.progress,
            of: beat.goal.2,
        }
    }

    /// A run standing at the start of `chapter`, the way the first route there leads. For tests and for
    /// the test mode.
    pub fn at_chapter(story: &Story, chapter: &str) -> Option<Self> {
        let route = story.routes(&mut Vec::new()).into_iter().find(|r| r.beats.iter().any(|b| b == chapter))?;
        let mut run = Self::start(story).0;
        let mut choices = route.choices.iter();
        while run.beat != chapter {
            if run.asking {
                run.choose(story, choices.next()?, i64::MAX).ok()?;
            } else {
                let Goal(verb, target, count) = &run.beat(story)?.goal;
                run.did(story, *verb, target, *count);
            }
        }
        Some(run)
    }

    /// What to show again after a reconnect. Speaks nothing and changes nothing.
    pub fn resume(&self, story: &Story) -> Vec<Notice> {
        match self.beat(story) {
            Some(beat) if self.asking => ask(beat).into_iter().collect(),
            Some(beat) => vec![self.objective(beat)],
            None => Vec::new(),
        }
    }

    /// Something the server saw this player do. Anything that is not the current goal is ignored,
    /// so the server may report everything.
    pub fn did(&mut self, story: &Story, verb: Verb, target: &str, count: u32) -> Vec<Notice> {
        let mut out = Vec::new();
        let Some(beat) = self.beat(story) else { return out };
        if self.asking || count == 0 || beat.goal.0 != verb || beat.goal.1 != target {
            return out;
        }
        out.extend(self.arrive(story));
        self.progress = self.progress.saturating_add(count).min(beat.goal.2);
        out.push(self.objective(beat));
        if self.progress < beat.goal.2 {
            return out;
        }
        self.speak(&beat.done, &mut out);
        match &beat.next {
            Next::To(id) => self.enter(story, id, &mut out),
            Next::Choice(..) => {
                self.asking = true;
                out.extend(ask(beat));
            }
        }
        out
    }

    /// An attempt went wrong: a crash, a lost race, a death. What is already done stays done.
    pub fn failed(&self, story: &Story) -> Vec<Notice> {
        let Some(beat) = self.beat(story).filter(|_| !self.asking) else { return Vec::new() };
        beat.retry.iter().cloned().map(Notice::Retry).chain([self.objective(beat)]).collect()
    }

    /// `balance` is what the player has now, for options that cost money. The ledger still has
    /// the last word when the payment is applied.
    pub fn choose(&mut self, story: &Story, option: &str, balance: i64) -> Result<Vec<Notice>, ChoiceError> {
        if !self.asking {
            return Err(ChoiceError::NothingAsked);
        }
        let Some(Beat { id: beat, next: Next::Choice(_, options), .. }) = self.beat(story) else {
            return Err(ChoiceError::OutOfDate);
        };
        let choice = options.iter().find(|o| o.id == option).ok_or(ChoiceError::NoSuchOption)?;
        let mut out = Vec::new();
        if let Some(money) = &choice.money {
            if money.from == PLAYER && balance < money.credits {
                return Err(ChoiceError::CannotAfford);
            }
            out.push(Notice::Pay { key: format!("story/{}/{beat}/{option}", story.id), money: money.clone() });
        }
        out.extend(choice.regard.iter().map(|(who, by)| Notice::Regard { who: who.clone(), by: *by }));
        self.facts.extend(choice.facts.iter().cloned());
        match &choice.to {
            Target::Beat(id) => self.enter(story, id, &mut out),
            Target::End(id) => self.end(story, id, &mut out),
        }
        Ok(out)
    }

    fn end(&mut self, story: &Story, id: &str, out: &mut Vec<Notice>) {
        self.asking = false;
        self.ended = Some(id.to_owned());
        if !story.no_pay_if.iter().any(|fact| self.facts.contains(fact)) {
            let money = Money { from: story.paid_by.clone(), to: PLAYER.into(), credits: story.pay };
            out.push(Notice::Pay { key: format!("story/{}/pay", story.id), money });
        }
        let Some(end) = story.endings.iter().find(|e| e.id == id) else { return };
        out.extend(end.regard.iter().map(|(who, by)| Notice::Regard { who: who.clone(), by: *by }));
        out.extend(end.remember.iter().map(|(who, deed)| Notice::Remember { who: who.clone(), deed: *deed }));
        out.push(Notice::Ended {
            ending: end.id.clone(),
            title: end.title.clone(),
            text: end.text.clone(),
            news: end.news.clone(),
        });
    }
}

fn ask(beat: &Beat) -> Option<Notice> {
    let Next::Choice(prompt, options) = &beat.next else { return None };
    let options = options.iter().map(|o| (o.id.clone(), o.text.clone())).collect();
    Some(Notice::Ask { prompt: prompt.clone(), options })
}

impl Story {
    pub fn beat(&self, id: &str) -> Option<&Beat> {
        self.beats.iter().find(|b| b.id == id)
    }

    pub fn lines(&self) -> impl Iterator<Item = &Line> {
        self.beats.iter().flat_map(|b| b.say.iter().chain(&b.done)).flat_map(|s| &s.lines)
    }

    /// Every way through: minutes, facts gathered and ending reached. Problems go in `errors`.
    pub fn routes(&self, errors: &mut Vec<String>) -> Vec<Route> {
        let mut routes = Vec::new();
        self.walk(&self.start, &Route::default(), &mut routes, errors);
        routes
    }

    fn walk(&self, id: &str, so_far: &Route, routes: &mut Vec<Route>, errors: &mut Vec<String>) {
        let Some(beat) = self.beat(id) else {
            errors.push(format!("story {}: there is no beat {id}", self.id));
            return;
        };
        if so_far.beats.iter().any(|b| b == id) {
            errors.push(format!("story {}: beat {id} leads back to itself", self.id));
            return;
        }
        let mut route = so_far.clone();
        route.beats.push(id.to_owned());
        route.minutes += beat.minutes;
        match &beat.next {
            Next::To(next) => self.walk(next, &route, routes, errors),
            Next::Choice(_, options) => {
                for option in options {
                    let mut route = route.clone();
                    route.facts.extend(option.facts.iter().cloned());
                    route.choices.push(option.id.clone());
                    match &option.to {
                        Target::Beat(next) => self.walk(next, &route, routes, errors),
                        Target::End(end) => {
                            route.ending = end.clone();
                            routes.push(route);
                        }
                    }
                }
            }
        }
    }

    pub(crate) fn check(&self, cast: &BTreeMap<String, Character>, setting: &Setting, errors: &mut Vec<String>) {
        let mut found = Vec::new();
        let routes = self.routes(errors);
        let mut bad = |what: String| found.push(format!("story {}: {what}", self.id));

        for route in &routes {
            if !MINUTES.contains(&route.minutes) {
                bad(format!("{} takes {} minutes", route.choices.join(" > "), route.minutes));
            }
        }
        let visited: BTreeSet<_> = routes.iter().flat_map(|r| &r.beats).collect();
        let endings: BTreeSet<_> = routes.iter().map(|r| &r.ending).collect();
        let facts: BTreeSet<_> = routes.iter().flat_map(|r| &r.facts).collect();
        if !cast.contains_key(&self.person) {
            bad(format!("is about {}, who is not in the cast", self.person));
        }
        if self.pay <= 0 {
            bad("must pay something".into());
        }
        if self.endings.len() < 2 {
            bad("needs at least two endings".into());
        }
        for fact in &self.no_pay_if {
            if !facts.contains(fact) {
                bad(format!("nothing sets the fact {fact}"));
            }
        }
        let mut ids = BTreeSet::new();
        for beat in &self.beats {
            if !ids.insert(&beat.id) {
                bad(format!("beat {} is there twice", beat.id));
            }
            if !visited.contains(&beat.id) {
                bad(format!("no route reaches beat {}", beat.id));
            }
            if !setting.has_address(&beat.place) {
                bad(format!("beat {} is at unknown place {}", beat.id, beat.place));
            }
            let Goal(verb, target, count) = &beat.goal;
            if *count == 0 || (*verb == Verb::Talk && *count != 1) {
                bad(format!("beat {} has an impossible count", beat.id));
            }
            if matches!(verb, Verb::Talk | Verb::Arrest) && !cast.contains_key(target) {
                bad(format!("beat {} needs {target}, who is not in the cast", beat.id));
            }
            let speeches = || beat.say.iter().chain(&beat.done);
            if !speeches().any(|s| s.only_if.is_none() && !s.lines.is_empty()) {
                bad(format!("beat {} has nothing everyone hears", beat.id));
            }
            for speech in speeches() {
                if speech.only_if.as_ref().is_some_and(|f| !facts.contains(f)) {
                    bad(format!("beat {} waits for a fact nothing sets", beat.id));
                }
                for line in &speech.lines {
                    if !cast.contains_key(&line.who) {
                        bad(format!("line {} is spoken by unknown {}", line.id, line.who));
                    }
                }
            }
            if let Next::Choice(_, options) = &beat.next {
                let names: BTreeSet<_> = options.iter().map(|o| &o.id).collect();
                if options.len() < 2 || names.len() != options.len() {
                    bad(format!("beat {} needs two or more different options", beat.id));
                }
                for option in options {
                    for (who, _) in &option.regard {
                        if !cast.contains_key(who) {
                            bad(format!("option {} matters to unknown {who}", option.id));
                        }
                    }
                    if let Some(m) = &option.money {
                        let known = |who: &String| who == PLAYER || cast.contains_key(who);
                        if m.credits <= 0 || m.from == m.to || !known(&m.from) || !known(&m.to) {
                            bad(format!("option {} moves money wrongly", option.id));
                        }
                    }
                }
            }
        }
        for ending in &self.endings {
            if !endings.contains(&ending.id) {
                bad(format!("no route reaches ending {}", ending.id));
            }
            let people = ending.regard.iter().map(|(w, _)| w).chain(ending.remember.iter().map(|(w, _)| w));
            for who in people {
                if !cast.contains_key(who) {
                    bad(format!("ending {} matters to unknown {who}", ending.id));
                }
            }
        }
        for id in endings {
            if !self.endings.iter().any(|e| &e.id == id) {
                bad(format!("there is no ending {id}"));
            }
        }
        errors.extend(found);
    }
}

#[derive(Clone, Debug, Default)]
pub struct Route {
    pub beats: Vec<String>,
    pub choices: Vec<String>,
    pub facts: BTreeSet<String>,
    pub minutes: u32,
    pub ending: String,
}
